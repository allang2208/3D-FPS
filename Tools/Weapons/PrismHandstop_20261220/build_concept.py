"""Prism Handstop Concept R2 — PRX-7H (`prism_handstop` · 棱镜阻手器).
Elongated & Structurally Refined Flagship Concept (64.8 x 27.2 x 76.5 mm):
  1) Sleek low-profile elongated MIL-STD-1913 octagonal clamp (64.8 mm long, 12.4 mm tall — zero top-heavy brick!)
     with twin COAXIAL visible stainless threaded cross-bolts (30.0 mm = exact 3x Picatinny slot pitch)
     and flush analytical Hex Cap Screws (Port) / Hex Barrel Nuts (Stbd) at Z=-5.0 mm + horizontal bronze witness dots.
  2) Integrated tapered Prism throat collar (Z=-11.6..-15.8 mm) with sculpted weight-relief side bevels and
     100% symmetrical 5-ribbed Ordnance Bronze indexing windows milled flush on both Port & Starboard.
  3) Gracefully elongated swept Nylon-66 handbrake blade (61.7 mm swept curve, total 76.5 mm height — +36% longer
     blade than R1, matching Emissary Handbrake aspect ratio & A762 78.7 mm equipped prism clearance!) with
     24-deg upward-swept pinky hook, bold 2K organic-labyrinth laser stipple inside a real -0.30 mm recessed pocket,
     and 3 subtle lower-nose titanium barricade traction steps.
  4) True bolt-on Smoked-Titanium faceted "Prism" structural backstrap originating from the clamp underside with
     5 angled CNC relief flutes, anchored by dual flush-seated structural cross-pins (upper shoulder & lower heel)
     computed on the exact superellipse cheek (zero silhouette protrusion).
"""
from math import atan2, cos, hypot, pi, radians, sin, sqrt, tau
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
        bp.inputs['Distance'].default_value = 0.05
        nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])
        nt.links.new(ns.outputs['Fac'], bp.inputs['Height'])
        nt.links.new(bp.outputs['Normal'], bsdf.inputs['Normal'])
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m

def make_stipple_polymer_mat(tex_dir):
    """Photo-real 2K bold organic-labyrinth laser-stippled Nylon-66 shader (Bump + Deep-Valley Albedo & Roughness)."""
    m = bpy.data.materials.new('M_PRX_StippleNylon66')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Metallic'].default_value = 0.0

    uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'UVStipple'

    img_h = bpy.data.images.load(str(tex_dir / 'stipple_height_2k.png'), check_existing=True)
    img_h.colorspace_settings.name = 'Non-Color'
    th = nt.nodes.new('ShaderNodeTexImage'); th.image = img_h
    nt.links.new(uvn.outputs['UV'], th.inputs['Vector'])

    img_v = bpy.data.images.load(str(tex_dir / 'stipple_valley_2k.png'), check_existing=True)
    img_v.colorspace_settings.name = 'Non-Color'
    tv = nt.nodes.new('ShaderNodeTexImage'); tv.image = img_v
    nt.links.new(uvn.outputs['UV'], tv.inputs['Vector'])

    # Crisp contrast between satin Nylon-66 ridges and deep jet-black laser-etched labyrinth valleys
    mc = nt.nodes.new('ShaderNodeMix'); mc.data_type = 'RGBA'
    mc.inputs[6].default_value = (0.038, 0.042, 0.049, 1.0)
    mc.inputs[7].default_value = (0.006, 0.007, 0.009, 1.0)
    nt.links.new(tv.outputs['Color'], mc.inputs['Factor'])
    nt.links.new(mc.outputs[2], bsdf.inputs['Base Color'])

    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.0; mr.inputs['From Max'].default_value = 1.0
    mr.inputs['To Min'].default_value = 0.48;  mr.inputs['To Max'].default_value = 0.88
    nt.links.new(tv.outputs['Color'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], bsdf.inputs['Roughness'])

    bp = nt.nodes.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = 1.0
    bp.inputs['Distance'].default_value = 0.68
    nt.links.new(th.outputs['Color'], bp.inputs['Height'])
    nt.links.new(bp.outputs['Normal'], bsdf.inputs['Normal'])

    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m

def make_mats(tex_dir):
    return {
        'ALUM_GUNM':   make_pbr('M_PRX_Gunmetal',      (0.165, 0.180, 0.200), metallic=0.97, roughness=0.27, bump=0.020, bump_scale=300.0),
        'TITAN_CLM':   make_pbr('M_PRX_DarkTitanium',  (0.114, 0.126, 0.142), metallic=0.97, roughness=0.29, bump=0.024, bump_scale=310.0),
        'TITAN_ACC':   make_pbr('M_PRX_SatinAccent',   (0.215, 0.232, 0.252), metallic=0.98, roughness=0.24, bump=0.016, bump_scale=280.0),
        'ALUM_MAIN':   make_pbr('M_PRX_AnodGraphite',  (0.062, 0.069, 0.080), metallic=0.94, roughness=0.34, bump=0.028, bump_scale=340.0),
        'DLC_DARK':    make_pbr('M_PRX_DLC_Dark',      (0.018, 0.021, 0.026), metallic=0.90, roughness=0.37, bump=0.024, bump_scale=320.0),
        'POLY_STIP':   make_stipple_polymer_mat(tex_dir),
        'BRONZE':      make_pbr('M_PRX_OrdnanceBronze',(0.460, 0.312, 0.144), metallic=0.96, roughness=0.25, bump=0.016, bump_scale=260.0),
        'STEEL_HW':    make_pbr('M_PRX_Stainless',     (0.450, 0.470, 0.495), metallic=1.00, roughness=0.20, bump=0.012, bump_scale=240.0),
        'AMBER':       make_pbr('M_PRX_AmberBronze',   (0.740, 0.415, 0.058), metallic=0.30, roughness=0.25),
        'ETCH_WHT':    make_pbr('M_PRX_Etch_White',    (0.815, 0.840, 0.870), metallic=0.05, roughness=0.40),
        'ETCH_MUTE':   make_pbr('M_PRX_Etch_Muted',    (0.530, 0.560, 0.595), metallic=0.05, roughness=0.44),
    }

class ConceptBuilder:
    def __init__(self, col, mats):
        self.col = col
        self.mats = mats
        self.obs = []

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

    def _cyl(self, name, axis, cx, cy, r, a, c, n=36, phase=0.0):
        return self._extr(name, axis, circle_pts(cx, cy, r, n, phase), a, c)

    def _bool(self, target, cutter, op='DIFFERENCE'):
        bpy.context.view_layer.objects.active = target
        m = target.modifiers.new('B', 'BOOLEAN')
        m.operation = op
        m.solver = 'EXACT'
        m.object = cutter
        bpy.ops.object.modifier_apply(modifier=m.name)
        me = cutter.data
        bpy.data.objects.remove(cutter, do_unlink=True)
        bpy.data.meshes.remove(me)

    def finish(self, ob, mat_key, bevel=0.0, segs=3, angle=35.0, flat=False):
        ob.data.materials.clear()
        ob.data.materials.append(self.mats[mat_key])
        if flat:
            for p in ob.data.polygons:
                p.use_smooth = False
            self.obs.append(ob)
            return ob
        bpy.context.view_layer.objects.active = ob
        if bevel > 0.0:
            bm = ob.modifiers.new('BV', 'BEVEL')
            bm.width = bevel; bm.segments = segs
            bm.limit_method = 'ANGLE'; bm.angle_limit = radians(angle)
            bm.harden_normals = False
            bpy.ops.object.modifier_apply(modifier=bm.name)
        bm = bmesh.new(); bm.from_mesh(ob.data)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        for e in bm.edges:
            if len(e.link_faces) == 2:
                e.smooth = (e.calc_face_angle(0.0) < radians(angle))
        bm.to_mesh(ob.data); bm.free()
        for p in ob.data.polygons:
            p.use_smooth = True
        w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL'); w.keep_sharp = True
        bpy.ops.object.modifier_apply(modifier=w.name)
        self.obs.append(ob)
        return ob

    def add_hex_socket_bolt(self, name, cx, cz, y_outer, y_inner, r_head, r_hex, depth_hex, mat_key='STEEL_HW'):
        sgn = 1.0 if y_outer > y_inner else -1.0
        n_ring = 36
        r_cham = r_head - 0.30
        y_head_in = y_outer - sgn * 1.15
        y_face    = y_outer
        y_ch_in   = y_outer - sgn * 0.28
        y_bot     = y_outer - sgn * depth_hex
        def hex_r(a):
            sector = ((a + pi / 6.0) % (pi / 3.0)) - pi / 6.0
            return (r_hex * cos(pi / 6.0)) / max(0.5, cos(sector))
        rings = [
            (y_inner,            lambda a: r_head * 0.72),
            (y_head_in,          lambda a: r_head * 0.72),
            (y_head_in,          lambda a: r_head),
            (y_ch_in,            lambda a: r_head),
            (y_face,             lambda a: r_cham),
            (y_face,             lambda a: hex_r(a) + 0.18),
            (y_face - sgn*0.14,  lambda a: hex_r(a)),
            (y_bot,              lambda a: hex_r(a)),
        ]
        verts, faces = [], []
        for yv, rfn in rings:
            for i in range(n_ring):
                a = i * tau / n_ring; r = rfn(a)
                verts.append((cx + r * cos(a), yv, cz + r * sin(a)))
        for j in range(len(rings) - 1):
            p0, p1 = j * n_ring, (j + 1) * n_ring
            for i in range(n_ring):
                k = (i + 1) % n_ring
                faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
        c_bot = len(verts); verts.append((cx, y_bot, cz))
        b_start = (len(rings) - 1) * n_ring
        for i in range(n_ring):
            faces.append((b_start + i, b_start + (i + 1) % n_ring, c_bot))
        c_in = len(verts); verts.append((cx, y_inner, cz))
        for i in range(n_ring):
            faces.append((i, c_in, (i + 1) % n_ring))
        ob = self._mk(name, verts, faces, recalc=True)
        return self.finish(ob, mat_key, bevel=0.0, angle=38.0)

    def add_hex_barrel_nut(self, name, cx, cz, y_outer, y_inner, r_outer, mat_key='STEEL_HW'):
        sgn = 1.0 if y_outer > y_inner else -1.0
        n_ring = 24
        y_face = y_outer; y_ch = y_outer - sgn * 0.26; y_bot = y_outer - sgn * 1.05
        def hex_r(a):
            sector = ((a + pi / 6.0) % (pi / 3.0)) - pi / 6.0
            return (r_outer * cos(pi / 6.0)) / max(0.5, cos(sector))
        rings = [
            (y_inner, lambda a: r_outer * 0.85),
            (y_ch,    lambda a: hex_r(a)),
            (y_face,  lambda a: hex_r(a) * 0.90),
            (y_face,  lambda a: r_outer * 0.48),
            (y_bot,   lambda a: r_outer * 0.44),
        ]
        verts, faces = [], []
        for yv, rfn in rings:
            for i in range(n_ring):
                a = i * tau / n_ring; r = rfn(a)
                verts.append((cx + r * cos(a), yv, cz + r * sin(a)))
        for j in range(len(rings) - 1):
            p0, p1 = j * n_ring, (j + 1) * n_ring
            for i in range(n_ring):
                k = (i + 1) % n_ring
                faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
        c_b = len(verts); verts.append((cx, y_bot, cz))
        b0 = (len(rings) - 1) * n_ring
        for i in range(n_ring):
            faces.append((b0 + i, b0 + (i + 1) % n_ring, c_b))
        c_i = len(verts); verts.append((cx, y_inner, cz))
        for i in range(n_ring):
            faces.append((i, c_i, (i + 1) % n_ring))
        ob = self._mk(name, verts, faces, recalc=True)
        return self.finish(ob, mat_key, bevel=0.0, angle=36.0)

    def add_stencil(self, name, text, height, mat_key, mat4, tracking=0.18, thick=0.06):
        polys = layout_word(text, height=height, tracking=tracking)
        if not polys:
            return None
        cu = bpy.data.curves.new(name, 'CURVE')
        cu.dimensions = '2D'; cu.fill_mode = 'BOTH'
        cu.extrude = thick * 0.5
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
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        ob.select_set(False)
        return self.finish(ob, mat_key, flat=True)

    def add_slashes(self, prefix, xs, mat_fn, lead_mat, rest_mat, h=0.90, w=0.30, sl=0.28):
        for k, kx in enumerate(xs):
            m = mat_fn(kx)
            pts2 = [(-w*0.5-sl*0.5, -h*0.5), (w*0.5-sl*0.5, -h*0.5), (w*0.5+sl*0.5, h*0.5), (-w*0.5+sl*0.5, h*0.5)]
            verts = [tuple(m @ Vector((px, py, zv))) for zv in (0.0, 0.06) for px, py in pts2]
            faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
            ob = self._mk(f'{prefix}_{k}', verts, faces, recalc=True)
            self.finish(ob, lead_mat if k == 0 else rest_mat, flat=True)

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

# ==============================================================================
# GRACEFULLY ELONGATED SWEPT HANDBRAKE PROFILE (64.8 x 27.2 x 76.5 mm)
# Sleeker low-profile upper clamp + 61.7 mm swept organic-stippled blade (+36%!)
# ==============================================================================
def body_station(t):
    """Smooth elongated handbrake sweep from t=0 (throat Z=-14.6) to t=1 (pinky tip Z=-76.5).
    Returns (z_base, z_rear_lift, x_front, x_back, y_half, p_exp)."""
    z_base = -14.6 - 61.9 * t
    # Sleek 24-deg upward rear pinky heel sweep matching the reference photo's iconic angled lip!
    z_rear_lift = 7.4 * (t ** 2.45)

    # Concave sweeping front finger cradle (+X) flowing out of a sculpted brow into a confident pinky hook
    brow_flare  = 12.6 * (max(0.0, 1.0 - t / 0.22) ** 2.25)
    concave_mid = -2.4 * sin(pi * min(1.0, max(0.0, (t - 0.06) / 0.72)))
    pinky_hook  = 7.6 * (max(0.0, (t - 0.40) / 0.53) ** 1.85) if t < 0.93 else 7.6
    tip_round_f = -3.0 * (max(0.0, (t - 0.90) / 0.10) ** 2.2)
    x_front = 11.2 + brow_flare + concave_mid + pinky_hook + tip_round_f

    # Clean athletic angled rear palm spine (-X) merging smoothly into the raised pinky heel
    rear_brow   = -2.8 * (max(0.0, 1.0 - t / 0.15) ** 2.1)
    tip_round_b = 11.8 * (max(0.0, (t - 0.85) / 0.15) ** 2.1)
    x_back = -22.6 + 18.0 * t + rear_brow + tip_round_b

    # Sleek tapered ergonomic width (Y half-width: 11.2 -> 9.0 -> 6.4 -> 4.1 at tip)
    neck_w = 2.0 * (max(0.0, 1.0 - t / 0.18) ** 2.0)
    tip_w  = -2.3 * (max(0.0, (t - 0.90) / 0.10) ** 2.0)
    y_half = 9.1 - 2.6 * t + neck_w + tip_w

    p_exp = 2.38 - 0.36 * t
    return z_base, z_rear_lift, x_front, x_back, y_half, p_exp


def build_prx7h_concept(dst_blend, tex_dir):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = 'MILLIMETERS'

    col = bpy.data.collections.new('PRX7H_Concept')
    sc.collection.children.link(col)
    mats = make_mats(tex_dir)
    B = ConceptBuilder(col, mats)

    # Exact 3x MIL-STD-1913 Picatinny slot pitch (30.0 mm) + strictly COAXIAL cross-bolts & hex socket heads!
    BOLT_XS = (-15.0, 15.0)
    BOLT_Z  = -5.0

    # ==========================================================================
    # A) LOW-PROFILE ELONGATED OCTAGONAL BILLET 7075-T6 + TITANIUM CLAMP (64.8 x 27.2 x 12.4 mm)
    # ==========================================================================
    saddle_yz = [
        (-8.6, -12.4), (10.8, -12.4), (12.4, -11.0), (13.6, -9.4),
        (13.6,  -1.1), (12.5,  -0.3), (11.1,   0.0), ( 9.2,   0.0),
        ( 8.8,  -1.7), (10.55, -3.5), ( 9.25, -5.3), ( 9.25, -7.2),
        (-8.6,  -7.2),
    ]
    saddle = B._extr('PRX_ClampSaddle', X, saddle_yz, -32.4, 32.4)

    jaw_yz = [
        (-10.8, -12.4), (-8.8, -12.4), (-8.8, -7.2),
        ( -9.25, -7.2), (-9.25, -5.3), (-10.55, -3.5), (-8.8, -1.7),
        ( -9.2,   0.0), (-11.1,  0.0), (-12.5,  -0.3), (-13.6, -1.1),
        (-13.6,  -9.4), (-12.4, -11.0),
    ]
    jaw = B._extr('PRX_ClampJaw', X, jaw_yz, -32.1, 32.1)

    for tgt, nm in ((saddle, 'sd'), (jaw, 'jw')):
        # Elongated octagonal corner chamfers (sleek tapered prow & stern wings!)
        for sx in (-1, 1):
            for sy in (-1, 1):
                c = B._slab(f'__{nm}_c_{sx}_{sy}', Z, 0.0, 0.0, 13.0, 13.0, 0.0, -16.0, 3.0, segs=1)
                c.rotation_euler = (0.0, 0.0, radians(45.0))
                c.location = (sx * 33.8, sy * 15.6, 0.0)
                bpy.context.view_layer.update()
                B._bool(tgt, c)
        # Sculpted mid-waist relief between the twin clamp bolts
        waist = B._slab(f'__{nm}_w', Z, 0.0, 0.0, 14.0, 3.6, 1.7, -15.0, 2.0, segs=4)
        waist.location = (0.0, 14.7 if nm == 'sd' else -14.7, 0.0)
        bpy.context.view_layer.update()
        B._bool(tgt, waist)
        # Clean bottom-wing bevels (only softly chamfers lower wing corner Z=-9.5..-12.4, zero notch into rail dovetail!)
        for sx in (-1, 1):
            cut_end = B._slab(f'__{nm}_eb_{sx}', Y, 0.0, 0.0, 12.0, 7.0, 1.8, -16.0, 16.0, segs=4)
            cut_end.rotation_euler = (0.0, radians(sx * 36.0), 0.0)
            cut_end.location = (sx * 36.2, 0.0, -14.2)
            bpy.context.view_layer.update()
            B._bool(tgt, cut_end)

    for bx in BOLT_XS:
        # Strictly coaxial through-holes & counterbores at BOLT_Z=-5.0 (solid 0.65 mm CNC wall behind dovetail!)
        B._bool(saddle, B._cyl(f'__sb_th_{bx}', Y, bx, BOLT_Z, 2.25, -15.0, 15.0, 24))
        B._bool(saddle, B._cyl(f'__sb_cb_{bx}', Y, bx, BOLT_Z, 3.62, 11.20, 16.5, 32))
        B._bool(jaw,    B._cyl(f'__jb_th_{bx}', Y, bx, BOLT_Z, 2.35, -16.0, -6.0, 24))
        B._bool(jaw,    B._cyl(f'__jb_cb_{bx}', Y, bx, BOLT_Z, 3.58, -16.5, -11.20, 32))

    # Recessed center nameplate pockets (centered at Z=-5.4 so 7075-T6 fits cleanly above at Z=-2.0!)
    B._bool(saddle, B._slab('__sd_plq', Y, 0.0, -5.6, 12.8, 4.1, 1.5, 12.10, 16.0, segs=4))
    B._bool(jaw,    B._slab('__jw_plq', Y, 0.0, -5.6, 12.8, 4.1, 1.5, -16.0, -12.10, segs=4))

    # Silky G2 rounded bevels (0.48 mm, 4 segs) — tactile CNC edges, zero sharp corners!
    B.finish(saddle, 'ALUM_GUNM', bevel=0.48, segs=4, angle=32.0)
    B.finish(jaw,    'TITAN_CLM', bevel=0.45, segs=4, angle=32.0)

    p_plq = B._slab('PRX_PortPlaque', Y, 0.0, -5.6, 11.8, 3.4, 1.2, 11.90, 12.66, segs=4)
    B.finish(p_plq, 'DLC_DARK', bevel=0.07, segs=2, angle=35.0)
    s_plq = B._slab('PRX_StbdPlaque', Y, 0.0, -5.6, 11.8, 3.4, 1.2, -12.66, -11.90, segs=4)
    B.finish(s_plq, 'DLC_DARK', bevel=0.07, segs=2, angle=35.0)

    # ==========================================================================
    # B) TWIN COAXIAL VISIBLE STAINLESS THREADED CROSS-BOLTS + HEX SCREWS + BARREL NUTS
    # ==========================================================================
    for idx, bx in enumerate(BOLT_XS):
        st_b = [(-11.2, 2.02), (-1.2, 2.02)]
        for k in range(10):
            ya = -0.9 + k * 0.90
            st_b.extend([(ya, 2.02), (ya + 0.30, 1.56), (ya + 0.60, 1.56), (ya + 0.87, 2.02)])
        st_b.append((11.2, 2.02))
        bolt_bar = B._sweep(f'PRX_CrossBoltShaft_{idx}', Y, [(yv, circle_pts(bx, BOLT_Z, rv, 28)) for yv, rv in st_b])
        B.finish(bolt_bar, 'STEEL_HW', bevel=0.0, angle=48.0)

        B.add_hex_socket_bolt(f'PRX_HexScrew_Port_{idx}', bx, BOLT_Z, 13.34, 10.6, 3.32, 1.92, 1.95, 'STEEL_HW')
        B.add_hex_barrel_nut(f'PRX_HexNut_Stbd_{idx}',   bx, BOLT_Z, -13.24, -10.6, 3.18, 'STEEL_HW')
        # Recessed precision bronze torque witness dot cleanly positioned on flat vertical face (inner side of bolt)
        wx_dot = bx + (-4.35 if bx > 0 else 4.35)
        for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
            wp = B._cyl(f'PRX_Witness_{idx}_{snm}', Y, wx_dot, BOLT_Z, 0.38, sy * 12.8, sy * 13.63, 16)
            B.finish(wp, 'BRONZE', bevel=0.04, segs=1, angle=35.0)

    # ==========================================================================
    # C) INTEGRATED SLEEK TAPERED PRISM THROAT COLLAR (Z=-11.6..-16.2) + SYMMETRICAL BRONZE CORE
    #    Eliminates R1's thick double-brick stack -> fuses clamp directly into elongated blade!
    # ==========================================================================
    def prism_neck_loop(xf, xb, yh, ch=3.4):
        return [
            (xf, -yh + ch), (xf, yh - ch), (xf - ch, yh), (xb + ch, yh),
            (xb, yh - ch), (xb, -yh + ch), (xb + ch, -yh), (xf - ch, -yh),
        ]
    neck_st = [
        (-11.4, prism_neck_loop( 27.6, -27.4, 11.55, 3.6)),
        (-12.4, prism_neck_loop( 27.2, -27.0, 11.55, 3.6)),
        (-14.6, prism_neck_loop( 25.4, -25.8, 11.45, 3.6)),
        (-15.8, prism_neck_loop( 23.2, -24.4, 10.25, 3.3)),
        (-16.6, prism_neck_loop( 21.0, -23.4,  9.30, 3.0)),
    ]
    neck = B._sweep('PRX_PrismNeckCollar', Z, neck_st)
    # Sculpted weight-relief bevel pockets flanking front & rear of throat collar
    for sx, x_sc in ((1, 17.8), (-1, -18.8)):
        for sy in (1, -1):
            sc_cut = B._slab(f'__nk_sc_{sx}_{sy}', Y, x_sc, -13.9, 6.2, 2.2, 0.85, sy * 10.65, sy * 13.5, segs=3)
            B._bool(neck, sc_cut)
    B.finish(neck, 'ALUM_MAIN', bevel=0.38, segs=3, angle=30.0)

    # Symmetrical 5-ribbed Micro-Fluted Ordnance Bronze Indexing Core integrated cleanly at Z=-13.8!
    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        bez = B._slab(f'PRX_NeckBezel_{snm}', Y, -0.8, -13.8, 14.8, 2.65, 1.15, sy * 10.0, sy * 11.82, segs=4)
        B._bool(bez, B._slab(f'__nb_c_{snm}', Y, -0.8, -13.8, 12.8, 1.55, 0.70, sy * 9.2, sy * 12.6, segs=4))
        B.finish(bez, 'TITAN_ACC', bevel=0.07, segs=2, angle=35.0)
        br_st = []
        for k in range(5):
            xa = -6.4 + k * 2.25
            br_st.extend([(xa, 0.74), (xa + 0.44, 0.74), (xa + 0.72, 0.48), (xa + 1.15, 0.48), (xa + 1.42, 0.74), (xa + 2.05, 0.74)])
        bbar = B._sweep(f'PRX_NeckBronzeBar_{snm}', X, [(xv, circle_pts(sy * 11.24, -13.8, rv, 18)) for xv, rv in br_st])
        B.finish(bbar, 'BRONZE', bevel=0.0, angle=48.0)

    # ==========================================================================
    # D) GRACEFULLY ELONGATED SWEPT NYLON-66 HANDBRAKE BODY (61.9 mm SWEEP!)
    #    WITH REAL -0.30 mm 3D RECESSED POCKET + BOLD 2K ORGANIC-LABYRINTH STIPPLE
    # ==========================================================================
    n_t = 84
    n_a = 80
    b_verts = []
    b_uvs_per_vert = []

    for j in range(n_t + 1):
        t = j / n_t
        z_base, z_rlift, xf, xb, yh, p_exp = body_station(t)
        xc = 0.5 * (xf + xb)
        rx_f = xf - xc
        rx_b = xc - xb
        for i in range(n_a + 1):
            u_frac = i / n_a
            a = -pi + u_frac * tau
            ca, sa = cos(a), sin(a)
            ux = (abs(ca) ** (2.0 / p_exp)) * (rx_f if ca >= 0 else -rx_b)
            uy = (abs(sa) ** (2.0 / p_exp)) * (yh if sa >= 0 else -yh)
            rear_w = 0.5 * (1.0 - ca)
            pz = z_base + z_rlift * (rear_w ** 1.15)
            px = xc + ux
            py = uy

            # Real 3D recessed stipple pocket step (-0.30 mm) matching generate_stipple_map.py mask!
            a_lim = radians(118.0 - 20.0 * t)
            t_lo  = 0.050 + 0.018 * (abs(a) / pi)
            t_hi  = 0.880 - 0.066 * ((abs(a) / max(0.2, a_lim)) ** 1.7)
            in_u  = (a_lim - abs(a)) / radians(4.2)
            in_t0 = (t - t_lo) / 0.014
            in_t1 = (t_hi - t) / 0.016
            pm = float(np.clip(min(in_u, in_t0, in_t1), 0.0, 1.0))
            pm = pm * pm * (3.0 - 2.0 * pm)
            rn = max(hypot(ux, uy), 1e-4)
            disp = -0.30 * pm
            b_verts.append((px + (ux / rn) * disp, py + (uy / rn) * disp, pz))
            b_uvs_per_vert.append((u_frac, 1.0 - t))

    stride = n_a + 1
    b_faces = []
    for j in range(n_t):
        r0, r1 = j * stride, (j + 1) * stride
        for i in range(n_a):
            b_faces.append((r0 + i, r0 + i + 1, r1 + i + 1, r1 + i))

    c_top = len(b_verts)
    zb0, zr0, xf0, xb0, _, _ = body_station(0.0)
    b_verts.append((0.5 * (xf0 + xb0), 0.0, zb0))
    b_uvs_per_vert.append((0.02, 0.98))
    for i in range(n_a):
        b_faces.append((i, c_top, i + 1))

    c_bot = len(b_verts)
    zb1, zr1, xf1, xb1, _, _ = body_station(1.0)
    b_verts.append((0.5 * (xf1 + xb1) + 0.8, 0.0, zb1 + 0.38 * zr1 - 0.30))
    b_uvs_per_vert.append((0.02, 0.02))
    b_end = n_t * stride
    for i in range(n_a):
        b_faces.append((b_end + i, b_end + i + 1, c_bot))

    body = B._mk('PRX_PolymerStippleBody', b_verts, b_faces, recalc=True)
    uv_layer = body.data.uv_layers.new(name='UVStipple')
    for poly in body.data.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            vi = body.data.loops[li].vertex_index
            uv_layer.data[li].uv = b_uvs_per_vert[vi]
    body.data.materials.clear()
    body.data.materials.append(mats['POLY_STIP'])
    B.obs.append(body)

    # ==========================================================================
    # E) TRUE STRUCTURAL BOLT-ON SMOKED-TITANIUM "PRISM" BACKSTRAP + DUAL FLUSH LOCK PINS
    #    Originates cleanly from the rear billet clamp throat down to the heel lip!
    # ==========================================================================
    spine_st = []
    n_sp = 26
    for k in range(n_sp):
        frac = k / (n_sp - 1)
        t = 0.015 + frac * 0.815
        z_base, z_rlift, xf, xb, yh, p_exp = body_station(t)
        pz = z_base + z_rlift
        # Broad anchor shoulder at top (fuses into clamp), graceful taper into heel at bottom
        top_env = 1.0 if frac < 0.08 else 1.0
        bot_env = sin(min(1.0, (1.0 - frac) / 0.18) * (pi * 0.5)) ** 0.45
        w_sp = (5.0 - 1.5 * frac) * (0.52 + 0.48 * bot_env)
        proud = 0.52 * bot_env
        # True faceted 3-plane Prism silhouette wrapping forward into the polymer rear cheek
        loop = [
            (xb - proud,        -w_sp * 0.44),
            (xb - proud,         w_sp * 0.44),
            (xb - proud * 0.15,  w_sp * 0.92),
            (xb + 1.45,          w_sp * 1.10),
            (xb + 3.20,          w_sp * 0.86),
            (xb + 3.20,         -w_sp * 0.86),
            (xb + 1.45,         -w_sp * 1.10),
            (xb - proud * 0.15, -w_sp * 0.92),
        ]
        spine_st.append((pz, loop))
    rspine = B._sweep('PRX_RearPrismBackstrap', Z, spine_st)
    # 5 crisp CNC transverse palm-traction relief flutes along the rear Prism backstrap
    for tk in (0.20, 0.32, 0.44, 0.56, 0.68):
        zb, zr, _, xbk, _, _ = body_station(tk)
        fl = B._slab(f'__sp_fl_{tk}', Y, xbk - 0.58, zb + zr, 1.8, 3.4, 0.65, -7.0, 7.0, segs=3)
        fl.rotation_euler = (0.0, radians(-16.0), 0.0)
        bpy.context.view_layer.update()
        B._bool(rspine, fl)
    B.finish(rspine, 'TITAN_CLM', bevel=0.16, segs=2, angle=34.0)

    # Dual flush-seated structural cross-pins (upper shoulder & lower heel) locking Backstrap to Nylon-66 chassis!
    for p_idx, (t_pin, dx_rear, r_col, r_blt) in enumerate([(0.12, 5.2, 1.90, 1.38), (0.70, 5.4, 1.55, 1.12)]):
        zb_p, zr_p, xf_p, xb_p, yh_p, p_exp_p = body_station(t_pin)
        xc_p = 0.5 * (xf_p + xb_p)
        rx_b_p = xc_p - xb_p
        z_pin = zb_p + zr_p * 0.55
        x_pin = xb_p + dx_rear
        u_pin = min(0.88, abs(x_pin - xc_p) / max(1e-4, rx_b_p))
        y_flank = yh_p * ((1.0 - (u_pin ** p_exp_p)) ** (1.0 / p_exp_p))
        for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
            pcol = B._cyl(f'PRX_PinCollar_{p_idx}_{snm}', Y, x_pin, z_pin, r_col, sy * (y_flank - 2.2), sy * (y_flank - 0.04), 24)
            B._bool(pcol, B._cyl(f'__pcc_{p_idx}_{snm}', Y, x_pin, z_pin, r_blt + 0.08, sy * (y_flank - 2.6), sy * (y_flank + 0.5), 24))
            B.finish(pcol, 'TITAN_ACC', bevel=0.06, segs=2, angle=35.0)
            B.add_hex_socket_bolt(f'PRX_BodyPin_{p_idx}_{snm}', x_pin, z_pin, sy * (y_flank - 0.08), sy * (y_flank - 2.0),
                                  r_blt, r_blt * 0.54, 0.72, 'STEEL_HW')

    # ==========================================================================
    # F) CONFORMAL CURVED SMOKED-TITANIUM BARRICADE NOSE SHOE (ZERO BOXY PROTRUSION!)
    #    Wraps smoothly along the lower front prow with 3 crisp machined traction V-grooves!
    # ==========================================================================
    shoe_st = []
    n_sh = 16
    for k in range(n_sh):
        frac = k / (n_sh - 1)
        t = 0.79 + frac * 0.145
        z_base, z_rlift, xf, xb, yh, p_exp = body_station(t)
        env = sin(frac * pi) ** 0.42
        # Subtle grooved barricade teeth machined right into the conformal titanium nose contour!
        groove = 0.0
        for g_c in (0.28, 0.50, 0.72):
            d_g = abs(frac - g_c)
            if d_g < 0.055:
                groove = max(groove, (1.0 - d_g / 0.055) * 0.28)
        xc = 0.5 * (xf + xb); rx_f = xf - xc
        # Conformal curved wrap spanning a in [-34 deg, +34 deg] on the front prow!
        ang_max = radians(34.0 * (0.65 + 0.35 * env))
        outer_arc, inner_arc = [], []
        n_arc = 10
        for i in range(n_arc + 1):
            a = -ang_max + (2.0 * ang_max) * (i / n_arc)
            ca, sa = cos(a), sin(a)
            ux = (abs(ca) ** (2.0 / p_exp)) * rx_f
            uy = (abs(sa) ** (2.0 / p_exp)) * (yh if sa >= 0 else -yh)
            rn = max(hypot(ux, uy), 1e-4)
            # Edge feathering so the shoe blends smoothly into the curved polymer cheek!
            a_env = cos((a / max(1e-4, ang_max)) * (pi * 0.46)) ** 0.5
            proud = (0.36 * env - groove) * a_env
            outer_arc.append((xc + ux + (ux / rn) * proud, uy + (uy / rn) * proud))
            inner_arc.append((xc + ux - (ux / rn) * 1.40, uy * 0.78))
        loop = outer_arc + list(reversed(inner_arc))
        shoe_st.append((z_base + z_rlift * 0.04, loop))
    bshoe = B._sweep('PRX_BarricadeNoseShoe', Z, shoe_st)
    B.finish(bshoe, 'TITAN_CLM', bevel=0.0, angle=38.0)

    # ==========================================================================
    # G) INDUSTRIAL-FONT SOLID CUT-STENCIL DECALS (/// PRX-7H, 7075-T6, MIL-STD-1913, HEX 4.0NM)
    # ==========================================================================
    B.add_slashes('PRX_Slash', [4.3, 3.45, 2.6], lambda kx: port_mat(kx, -5.6, 12.68), 'AMBER', 'ETCH_WHT', h=0.88, w=0.29, sl=0.27)
    B.add_stencil('PRX_Dec_Hero', 'PRX-7H',       1.38, 'ETCH_WHT',  port_mat(-1.6, -5.6, 12.68), tracking=0.14)
    B.add_stencil('PRX_Dec_Alum', '7075-T6',      0.84, 'ETCH_MUTE', port_mat( 0.0, -2.25, 13.48), tracking=0.14)
    B.add_stencil('PRX_Dec_Mil',  'MIL-STD-1913', 0.98, 'ETCH_WHT',  stbd_mat( 0.0, -4.78, -12.68), tracking=0.12)
    B.add_stencil('PRX_Dec_Trq',  'HEX 4.0NM',    0.82, 'AMBER',     stbd_mat( 0.0, -6.48, -12.68), tracking=0.14)

    tot_tris = 0; all_pts = []
    deps = bpy.context.evaluated_depsgraph_get()
    for ob in B.obs:
        eo = ob.evaluated_get(deps); me = eo.to_mesh()
        tot_tris += sum(max(1, len(p.vertices) - 2) for p in me.polygons)
        all_pts.extend([eo.matrix_world @ v.co for v in me.vertices])
        eo.to_mesh_clear()
    arr = np.array([[p.x, p.y, p.z] for p in all_pts])
    print(f'PRX7H_R2_DONE | parts={len(B.obs)} | tris={tot_tris} | min={arr.min(0).round(2)} max={arr.max(0).round(2)} size={(arr.max(0)-arr.min(0)).round(2)} mm', flush=True)

    dst_blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(dst_blend))

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    build_prx7h_concept(Path(args[0]).resolve(), Path(args[1]).resolve())
