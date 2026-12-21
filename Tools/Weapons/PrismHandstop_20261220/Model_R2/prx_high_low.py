"""Prism Handstop (PRX-7H) Model R2 | Step 1: High-Poly & Game-Ready Low-Poly LOD0 CAD Authoring.
Single 1-draw-call 4K PBR asset (millimeters, scale_length=0.001, +X forward/muzzle, +Y port/1P, +Z up, Z=0 saddle top):
  - Exact approved Concept R2 elongated & structurally refined silhouette (`64.80 x 27.26 x 76.50 mm`):
    * Low-profile octagonal MIL-STD-1913 Billet 7075-T6 + Smoked-Titanium clamp (12.4 mm tall, 64.8 mm long)
    * Strictly coaxial twin stainless threaded cross-bolts (30.0 mm = exact 3x Picatinny slot pitch) at Z=-5.0 mm
    * Integrated tapered Prism throat collar with weight-relief pockets & symmetrical 5-ribbed Ordnance Bronze core
    * Gracefully elongated 61.9 mm swept Nylon-66 handbrake blade with real -0.30 mm recessed stipple pocket + UVStipple
    * Bolt-on Smoked-Titanium faceted Prism backstrap (5 CNC relief flutes) + dual flush structural cross-pins
    * Conformal curved Smoked-Titanium barricade nose shoe (3 machined traction grooves)
    * Industrial cut-stencil decals (`/// PRX-7H`, `7075-T6`, `MIL-STD-1913`, `HEX 4.0NM`) — 0 tris on Low-Poly (4K baked!)

Outputs:
  - <work>/high.npz, high.json
  - <work>/low.npz,  low.json (includes per-tri-corner `uv_stip` for exact 4K tangent-space organic stipple baking!)
  - <dst>/PRX7H_High.blend
"""
from math import cos, hypot, pi, radians, sin, tau
from pathlib import Path
import json, sys, time
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sup_tools = Path(__file__).resolve().parents[2] / 'Suppressors_20261220'
sys.path.insert(0, str(sup_tools))
from industrial_font import layout_word

X, Y, Z = 0, 1, 2

# Material IDs (1..12) — synced 1:1 with prx_bake.py PALETTE
MAT_ALUM_GUNM   = 1   # Satin anodized gunmetal 7075-T6 clamp saddle
MAT_TITAN_CLM   = 2   # Smoked dark titanium (clamp jaw, Prism backstrap, barricade nose shoe)
MAT_TITAN_ACC   = 3   # Bright satin titanium accents (bronze bezel rings, structural pin collars)
MAT_ALUM_MAIN   = 4   # Matte anodized graphite aluminum (integrated Prism throat collar)
MAT_DLC_DARK    = 5   # Deep dark DLC coating (recessed nameplate plaques, deep hex sockets)
MAT_POLY_PEAK   = 6   # Nylon-66 satin polymer frame & stipple plateaus
MAT_POLY_VALLEY = 7   # Nylon-66 deep jet-black laser-etched labyrinth valleys (applied in prx_bake.py!)
MAT_BRONZE      = 8   # Ordnance Bronze (5-ribbed neck core & horizontal torque witness dots)
MAT_STEEL_HW    = 9   # Machined stainless steel (threaded cross-bolts, hex cap screws, barrel nuts, lock pins)
MAT_AMBER       = 10  # Amber-bronze lead slash & HEX 4.0NM tactical accent
MAT_ETCH_WHT    = 11  # Razor-white laser cut-stencil
MAT_ETCH_MUTE   = 12  # Muted technical laser etch (7075-T6)
MAT_ADAPTER     = 13  # Reserved top 256px strip for dark-anodized CNC handguard/rail adapters

def xyz(axis, d, u, v):
    return (d, u, v) if axis == X else (u, d, v) if axis == Y else (u, v, d)

def circle_pts(cx, cy, r, n=36, phase=0.0):
    return [(cx + r * cos(i * tau / n + phase), cy + r * sin(i * tau / n + phase)) for i in range(n)]

def rounded_rect(cx, cy, w, h, r, segs=4):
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

def body_station(t):
    """Exact approved Concept R2 elongated handbrake profile (64.8 x 27.2 x 76.5 mm)."""
    z_base = -14.6 - 61.9 * t
    z_rear_lift = 7.4 * (t ** 2.45)

    brow_flare  = 12.6 * (max(0.0, 1.0 - t / 0.22) ** 2.25)
    concave_mid = -2.4 * sin(pi * min(1.0, max(0.0, (t - 0.06) / 0.72)))
    pinky_hook  = 7.6 * (max(0.0, (t - 0.40) / 0.53) ** 1.85) if t < 0.93 else 7.6
    tip_round_f = -3.0 * (max(0.0, (t - 0.90) / 0.10) ** 2.2)
    x_front = 11.2 + brow_flare + concave_mid + pinky_hook + tip_round_f

    rear_brow   = -2.8 * (max(0.0, 1.0 - t / 0.15) ** 2.1)
    tip_round_b = 11.8 * (max(0.0, (t - 0.85) / 0.15) ** 2.1)
    x_back = -22.6 + 18.0 * t + rear_brow + tip_round_b

    neck_w = 2.0 * (max(0.0, 1.0 - t / 0.18) ** 2.0)
    tip_w  = -2.3 * (max(0.0, (t - 0.90) / 0.10) ** 2.0)
    y_half = 9.1 - 2.6 * t + neck_w + tip_w

    p_exp = 2.38 - 0.36 * t
    return z_base, z_rear_lift, x_front, x_back, y_half, p_exp


class Builder:
    def __init__(self, is_high):
        self.is_high = is_high
        self.parts = []

    def _mk(self, name, verts, faces, recalc=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        if recalc:
            bm = bmesh.new(); bm.from_mesh(me)
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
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
        m.operation = op; m.solver = 'EXACT'; m.object = cutter
        bpy.ops.object.modifier_apply(modifier=m.name)
        me = cutter.data
        bpy.data.objects.remove(cutter, do_unlink=True)
        bpy.data.meshes.remove(me)

    def _finish(self, ob, bevel=0.0, segs=3, angle=32.0, low_bevel=True, low_segs=1):
        bpy.context.view_layer.objects.active = ob
        if bevel > 0.0 and (self.is_high or low_bevel):
            use_segs = segs if self.is_high else low_segs
            use_w = bevel if self.is_high else bevel * 0.88
            bm = ob.modifiers.new('BV', 'BEVEL')
            bm.width = use_w; bm.segments = use_segs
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
        w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
        w.keep_sharp = True; w.weight = 100
        bpy.ops.object.modifier_apply(modifier=w.name)
        return ob

    def reg(self, ob, name, mat_id, decal=0, cyl=None, bevel=0.0, segs=3, angle=32.0, flat=False, low_bevel=True, low_segs=1, is_stip=False):
        if bevel >= 0.0 and decal == 0 and not flat:
            self._finish(ob, bevel, segs, angle, low_bevel=low_bevel, low_segs=low_segs)
        elif flat:
            for p in ob.data.polygons:
                p.use_smooth = False
        ob.name = name
        self.parts.append((ob, {
            'name': name, 'slot': 0, 'mat': mat_id, 'decal': decal,
            'cyl': cyl, 'is_stip': 1 if is_stip else 0,
        }))
        return ob

    def add_hex_socket_bolt(self, name, cx, cz, y_outer, y_inner, r_head, r_hex, depth_hex, mat_id):
        H = self.is_high
        sgn = 1.0 if y_outer > y_inner else -1.0
        n_ring = 36 if H else 18
        if H:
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
        else:
            # Clean low-poly chamfered cap with flat face -> crisp distortion-free 4K baked hex recess!
            r_cham = r_head - 0.28
            y_head_in = y_outer - sgn * 1.15
            y_face    = y_outer
            y_ch_in   = y_outer - sgn * 0.28
            y_bot     = y_face
            rings = [
                (y_inner,    lambda a: r_head * 0.75),
                (y_head_in,  lambda a: r_head),
                (y_ch_in,    lambda a: r_head),
                (y_face,     lambda a: r_cham),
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
        return self.reg(ob, name, mat_id, bevel=0.0, angle=38.0, low_bevel=False)

    def add_hex_barrel_nut(self, name, cx, cz, y_outer, y_inner, r_outer, mat_id):
        H = self.is_high
        sgn = 1.0 if y_outer > y_inner else -1.0
        n_ring = 24 if H else 12
        y_face = y_outer; y_ch = y_outer - sgn * 0.26; y_bot = y_outer - sgn * 1.05
        def hex_r(a):
            sector = ((a + pi / 6.0) % (pi / 3.0)) - pi / 6.0
            return (r_outer * cos(pi / 6.0)) / max(0.5, cos(sector))
        if H:
            rings = [
                (y_inner, lambda a: r_outer * 0.85),
                (y_ch,    lambda a: hex_r(a)),
                (y_face,  lambda a: hex_r(a) * 0.90),
                (y_face,  lambda a: r_outer * 0.48),
                (y_bot,   lambda a: r_outer * 0.44),
            ]
        else:
            y_bot = y_face
            rings = [
                (y_inner, lambda a: r_outer * 0.85),
                (y_ch,    lambda a: hex_r(a)),
                (y_face,  lambda a: hex_r(a) * 0.90),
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
        return self.reg(ob, name, mat_id, bevel=0.0, angle=36.0, low_bevel=False)

    def add_stencil_decal(self, name, text, height, mat_id, mat4, tracking=0.14, thick=0.06):
        if not self.is_high:
            return None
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
        bpy.context.scene.collection.objects.link(ob)
        ob.matrix_world = mat4
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.convert(target='MESH')
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        ob.select_set(False)
        return self.reg(ob, name, mat_id, decal=1, bevel=-1.0, flat=True)

    def add_slashes_decal(self, prefix, xs, mat_fn, lead_mat, rest_mat, h=0.88, w=0.29, sl=0.27):
        if not self.is_high:
            return
        for k, kx in enumerate(xs):
            m = mat_fn(kx)
            pts2 = [(-w*0.5-sl*0.5, -h*0.5), (w*0.5-sl*0.5, -h*0.5), (w*0.5+sl*0.5, h*0.5), (-w*0.5+sl*0.5, h*0.5)]
            verts = [tuple(m @ Vector((px, py, zv))) for zv in (0.0, 0.06) for px, py in pts2]
            faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
            ob = self._mk(f'{prefix}_{k}', verts, faces, recalc=True)
            self.reg(ob, f'{prefix}_{k}', lead_mat if k == 0 else rest_mat, decal=1, bevel=-1.0, flat=True)

    def build_prx7h(self):
        H = self.is_high
        BOLT_XS = (-15.0, 15.0)
        BOLT_Z  = -5.0
        n_cb = 32 if H else 18
        n_th = 24 if H else 14
        r_segs = 4 if H else 2

        # ======================================================================
        # A) LOW-PROFILE ELONGATED OCTAGONAL BILLET 7075-T6 + TITANIUM CLAMP
        # ======================================================================
        saddle_yz = [
            (-8.6, -12.4), (10.8, -12.4), (12.4, -11.0), (13.6, -9.4),
            (13.6,  -1.1), (12.5,  -0.3), (11.1,   0.0), ( 9.2,   0.0),
            ( 8.8,  -1.7), (10.55, -3.5), ( 9.25, -5.3), ( 9.25, -7.2),
            (-8.6,  -7.2),
        ]
        saddle = self._extr('PRX_ClampSaddle', X, saddle_yz, -32.4, 32.4)

        jaw_yz = [
            (-10.8, -12.4), (-8.8, -12.4), (-8.8, -7.2),
            ( -9.25, -7.2), (-9.25, -5.3), (-10.55, -3.5), (-8.8, -1.7),
            ( -9.2,   0.0), (-11.1,  0.0), (-12.5,  -0.3), (-13.6, -1.1),
            (-13.6,  -9.4), (-12.4, -11.0),
        ]
        jaw = self._extr('PRX_ClampJaw', X, jaw_yz, -32.1, 32.1)

        for tgt, nm in ((saddle, 'sd'), (jaw, 'jw')):
            for sx in (-1, 1):
                for sy in (-1, 1):
                    c = self._slab(f'__{nm}_c_{sx}_{sy}', Z, 0.0, 0.0, 13.0, 13.0, 0.0, -16.0, 3.0, segs=1)
                    c.rotation_euler = (0.0, 0.0, radians(45.0))
                    c.location = (sx * 33.8, sy * 15.6, 0.0)
                    bpy.context.view_layer.update()
                    self._bool(tgt, c)
            waist = self._slab(f'__{nm}_w', Z, 0.0, 0.0, 14.0, 3.6, 1.7, -15.0, 2.0, segs=r_segs)
            waist.location = (0.0, 14.7 if nm == 'sd' else -14.7, 0.0)
            bpy.context.view_layer.update()
            self._bool(tgt, waist)
            for sx in (-1, 1):
                cut_end = self._slab(f'__{nm}_eb_{sx}', Y, 0.0, 0.0, 12.0, 7.0, 1.8, -16.0, 16.0, segs=r_segs)
                cut_end.rotation_euler = (0.0, radians(sx * 36.0), 0.0)
                cut_end.location = (sx * 36.2, 0.0, -14.2)
                bpy.context.view_layer.update()
                self._bool(tgt, cut_end)

        for bx in BOLT_XS:
            self._bool(saddle, self._cyl(f'__sb_th_{bx}', Y, bx, BOLT_Z, 2.25, -15.0, 15.0, n_th))
            self._bool(saddle, self._cyl(f'__sb_cb_{bx}', Y, bx, BOLT_Z, 3.62, 11.20, 16.5, n_cb))
            self._bool(jaw,    self._cyl(f'__jb_th_{bx}', Y, bx, BOLT_Z, 2.35, -16.0, -6.0, n_th))
            self._bool(jaw,    self._cyl(f'__jb_cb_{bx}', Y, bx, BOLT_Z, 3.58, -16.5, -11.20, n_cb))

        self._bool(saddle, self._slab('__sd_plq', Y, 0.0, -5.6, 12.8, 4.1, 1.5, 12.10, 16.0, segs=r_segs))
        self._bool(jaw,    self._slab('__jw_plq', Y, 0.0, -5.6, 12.8, 4.1, 1.5, -16.0, -12.10, segs=r_segs))

        self.reg(saddle, 'PRX_ClampSaddle', MAT_ALUM_GUNM, bevel=0.48, segs=4, angle=32.0, low_bevel=True, low_segs=1)
        self.reg(jaw,    'PRX_ClampJaw',    MAT_TITAN_CLM, bevel=0.45, segs=4, angle=32.0, low_bevel=True, low_segs=1)

        p_plq = self._slab('PRX_PortPlaque', Y, 0.0, -5.6, 11.8, 3.4, 1.2, 11.90, 12.66, segs=r_segs)
        self.reg(p_plq, 'PRX_PortPlaque', MAT_DLC_DARK, bevel=0.07, segs=2, angle=35.0, low_bevel=False)
        s_plq = self._slab('PRX_StbdPlaque', Y, 0.0, -5.6, 11.8, 3.4, 1.2, -12.66, -11.90, segs=r_segs)
        self.reg(s_plq, 'PRX_StbdPlaque', MAT_DLC_DARK, bevel=0.07, segs=2, angle=35.0, low_bevel=False)

        # ======================================================================
        # B) TWIN COAXIAL VISIBLE STAINLESS THREADED CROSS-BOLTS + HEX SCREWS + BARREL NUTS
        # ======================================================================
        for idx, bx in enumerate(BOLT_XS):
            if H:
                st_b = [(-11.2, 2.02), (-1.2, 2.02)]
                for k in range(10):
                    ya = -0.9 + k * 0.90
                    st_b.extend([(ya, 2.02), (ya + 0.30, 1.56), (ya + 0.60, 1.56), (ya + 0.87, 2.02)])
                st_b.append((11.2, 2.02))
                bolt_bar = self._sweep(f'PRX_CrossBoltShaft_{idx}', Y, [(yv, circle_pts(bx, BOLT_Z, rv, 28)) for yv, rv in st_b])
            else:
                # Smooth cylinder on low-poly -> 10-turn machined threads baked cleanly into 4K Normal + AO!
                bolt_bar = self._cyl(f'PRX_CrossBoltShaft_{idx}', Y, bx, BOLT_Z, 1.98, -11.2, 11.2, 16)
            self.reg(bolt_bar, f'PRX_CrossBoltShaft_{idx}', MAT_STEEL_HW, cyl=[Y, bx, BOLT_Z], bevel=0.0, angle=48.0, low_bevel=False)

            self.add_hex_socket_bolt(f'PRX_HexScrew_Port_{idx}', bx, BOLT_Z, 13.34, 10.6, 3.32, 1.92, 1.95, MAT_STEEL_HW)
            self.add_hex_barrel_nut(f'PRX_HexNut_Stbd_{idx}',   bx, BOLT_Z, -13.24, -10.6, 3.18, MAT_STEEL_HW)

            # High-poly raised witness dot -> baked cleanly on clamp wall in 4K (0 extra tris on Low!)
            if H:
                wx_dot = bx + (-4.35 if bx > 0 else 4.35)
                for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
                    wp = self._cyl(f'PRX_Witness_{idx}_{snm}', Y, wx_dot, BOLT_Z, 0.38, sy * 12.8, sy * 13.66, 16)
                    self.reg(wp, f'PRX_Witness_{idx}_{snm}', MAT_BRONZE, decal=1, bevel=0.04, segs=1, angle=35.0)

        # ======================================================================
        # C) INTEGRATED TAPERED PRISM THROAT COLLAR + SYMMETRICAL 5-RIBBED BRONZE CORE
        # ======================================================================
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
        neck = self._sweep('PRX_PrismNeckCollar', Z, neck_st)
        for sx, x_sc in ((1, 17.8), (-1, -18.8)):
            for sy in (1, -1):
                sc_cut = self._slab(f'__nk_sc_{sx}_{sy}', Y, x_sc, -13.9, 6.2, 2.2, 0.85, sy * 10.65, sy * 13.5, segs=r_segs)
                self._bool(neck, sc_cut)
        self.reg(neck, 'PRX_PrismNeckCollar', MAT_ALUM_MAIN, bevel=0.38, segs=3, angle=30.0, low_bevel=True, low_segs=1)

        for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
            bez = self._slab(f'PRX_NeckBezel_{snm}', Y, -0.8, -13.8, 14.8, 2.65, 1.15, sy * 10.0, sy * 11.82, segs=r_segs)
            self._bool(bez, self._slab(f'__nb_c_{snm}', Y, -0.8, -13.8, 12.8, 1.55, 0.70, sy * 9.2, sy * 12.6, segs=r_segs))
            self.reg(bez, f'PRX_NeckBezel_{snm}', MAT_TITAN_ACC, bevel=0.07, segs=2, angle=35.0, low_bevel=False)
            if H:
                br_st = []
                for k in range(5):
                    xa = -6.4 + k * 2.25
                    br_st.extend([(xa, 0.74), (xa + 0.44, 0.74), (xa + 0.72, 0.48), (xa + 1.15, 0.48), (xa + 1.42, 0.74), (xa + 2.05, 0.74)])
                bbar = self._sweep(f'PRX_NeckBronzeBar_{snm}', X, [(xv, circle_pts(sy * 11.24, -13.8, rv, 18)) for xv, rv in br_st])
            else:
                bbar = self._cyl(f'PRX_NeckBronzeBar_{snm}', X, sy * 11.24, -13.8, 0.72, -6.5, 4.9, 12)
            self.reg(bbar, f'PRX_NeckBronzeBar_{snm}', MAT_BRONZE, cyl=[X, sy * 11.24, -13.8], bevel=0.0, angle=48.0, low_bevel=False)

        # ======================================================================
        # D) ELONGATED SWEPT NYLON-66 HANDBRAKE BODY (61.9 mm SWEEP!)
        #    Both High & Low preserve the clean -0.30mm recessed pocket border & UVStipple!
        # ======================================================================
        n_t = 84 if H else 34
        n_a = 80 if H else 36
        b_verts, b_uvs_v = [], []
        for j in range(n_t + 1):
            t = j / n_t
            z_base, z_rlift, xf, xb, yh, p_exp = body_station(t)
            xc = 0.5 * (xf + xb)
            rx_f, rx_b = xf - xc, xc - xb
            for i in range(n_a + 1):
                u_frac = i / n_a
                a = -pi + u_frac * tau
                ca, sa = cos(a), sin(a)
                ux = (abs(ca) ** (2.0 / p_exp)) * (rx_f if ca >= 0 else -rx_b)
                uy = (abs(sa) ** (2.0 / p_exp)) * (yh if sa >= 0 else -yh)
                rear_w = 0.5 * (1.0 - ca)
                pz = z_base + z_rlift * (rear_w ** 1.15)
                px, py = xc + ux, uy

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
                b_uvs_v.append((u_frac, 1.0 - t))

        stride = n_a + 1
        b_faces = []
        for j in range(n_t):
            r0, r1 = j * stride, (j + 1) * stride
            for i in range(n_a):
                b_faces.append((r0 + i, r0 + i + 1, r1 + i + 1, r1 + i))
        c_top = len(b_verts)
        zb0, zr0, xf0, xb0, _, _ = body_station(0.0)
        b_verts.append((0.5 * (xf0 + xb0), 0.0, zb0)); b_uvs_v.append((0.02, 0.98))
        for i in range(n_a):
            b_faces.append((i, c_top, i + 1))
        c_bot = len(b_verts)
        zb1, zr1, xf1, xb1, _, _ = body_station(1.0)
        b_verts.append((0.5 * (xf1 + xb1) + 0.8, 0.0, zb1 + 0.38 * zr1 - 0.30)); b_uvs_v.append((0.02, 0.02))
        b_end = n_t * stride
        for i in range(n_a):
            b_faces.append((b_end + i, b_end + i + 1, c_bot))

        body = self._mk('PRX_PolymerStippleBody', b_verts, b_faces, recalc=True)
        uvl = body.data.uv_layers.new(name='UVStipple')
        for poly in body.data.polygons:
            poly.use_smooth = True
            for li in poly.loop_indices:
                vi = body.data.loops[li].vertex_index
                uvl.data[li].uv = b_uvs_v[vi]
        self.reg(body, 'PRX_PolymerStippleBody', MAT_POLY_PEAK, bevel=-1.0, is_stip=True)

        # ======================================================================
        # E) BOLT-ON SMOKED-TITANIUM "PRISM" BACKSTRAP + DUAL FLUSH LOCK PINS
        # ======================================================================
        spine_st = []
        n_sp = 26 if H else 16
        for k in range(n_sp):
            frac = k / (n_sp - 1)
            t = 0.015 + frac * 0.815
            z_base, z_rlift, xf, xb, yh, _ = body_station(t)
            pz = z_base + z_rlift
            bot_env = sin(min(1.0, (1.0 - frac) / 0.18) * (pi * 0.5)) ** 0.45
            w_sp = (5.0 - 1.5 * frac) * (0.52 + 0.48 * bot_env)
            proud = 0.52 * bot_env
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
        rspine = self._sweep('PRX_RearPrismBackstrap', Z, spine_st)
        for tk in (0.20, 0.32, 0.44, 0.56, 0.68):
            zb, zr, _, xbk, _, _ = body_station(tk)
            fl = self._slab(f'__sp_fl_{tk}', Y, xbk - 0.58, zb + zr, 1.8, 3.4, 0.65 if H else 0.0, -7.0, 7.0, segs=3)
            fl.rotation_euler = (0.0, radians(-16.0), 0.0)
            bpy.context.view_layer.update()
            self._bool(rspine, fl)
        self.reg(rspine, 'PRX_RearPrismBackstrap', MAT_TITAN_CLM, bevel=0.16, segs=2, angle=34.0, low_bevel=False)

        for p_idx, (t_pin, dx_rear, r_col, r_blt) in enumerate([(0.12, 5.2, 1.90, 1.38), (0.70, 5.4, 1.55, 1.12)]):
            zb_p, zr_p, xf_p, xb_p, yh_p, p_exp_p = body_station(t_pin)
            xc_p = 0.5 * (xf_p + xb_p); rx_b_p = xc_p - xb_p
            z_pin = zb_p + zr_p * 0.55; x_pin = xb_p + dx_rear
            u_pin = min(0.88, abs(x_pin - xc_p) / max(1e-4, rx_b_p))
            y_flank = yh_p * ((1.0 - (u_pin ** p_exp_p)) ** (1.0 / p_exp_p))
            for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
                pcol = self._cyl(f'PRX_PinCollar_{p_idx}_{snm}', Y, x_pin, z_pin, r_col, sy * (y_flank - 2.2), sy * (y_flank - 0.04), 24 if H else 14)
                self._bool(pcol, self._cyl(f'__pcc_{p_idx}_{snm}', Y, x_pin, z_pin, r_blt + 0.08, sy * (y_flank - 2.6), sy * (y_flank + 0.5), 24 if H else 14))
                self.reg(pcol, f'PRX_PinCollar_{p_idx}_{snm}', MAT_TITAN_ACC, bevel=0.06, segs=2, angle=35.0, low_bevel=False)
                self.add_hex_socket_bolt(f'PRX_BodyPin_{p_idx}_{snm}', x_pin, z_pin, sy * (y_flank - 0.08), sy * (y_flank - 2.0),
                                         r_blt, r_blt * 0.54, 0.72, MAT_STEEL_HW)

        # ======================================================================
        # F) CONFORMAL CURVED SMOKED-TITANIUM BARRICADE NOSE SHOE (3 GROOVES)
        # ======================================================================
        shoe_st = []
        n_sh = 18 if H else 10
        n_arc = 10 if H else 6
        for k in range(n_sh):
            frac = k / (n_sh - 1)
            t = 0.79 + frac * 0.145
            z_base, z_rlift, xf, xb, yh, p_exp = body_station(t)
            env = sin(frac * pi) ** 0.42
            groove = 0.0
            if H:
                for g_c in (0.28, 0.50, 0.72):
                    d_g = abs(frac - g_c)
                    if d_g < 0.055:
                        groove = max(groove, (1.0 - d_g / 0.055) * 0.28)
            xc = 0.5 * (xf + xb); rx_f = xf - xc
            ang_max = radians(34.0 * (0.65 + 0.35 * env))
            outer_arc, inner_arc = [], []
            for i in range(n_arc + 1):
                a = -ang_max + (2.0 * ang_max) * (i / n_arc)
                ca, sa = cos(a), sin(a)
                ux = (abs(ca) ** (2.0 / p_exp)) * rx_f
                uy = (abs(sa) ** (2.0 / p_exp)) * (yh if sa >= 0 else -yh)
                rn = max(hypot(ux, uy), 1e-4)
                a_env = cos((a / max(1e-4, ang_max)) * (pi * 0.46)) ** 0.5
                proud = (0.36 * env - groove) * a_env
                outer_arc.append((xc + ux + (ux / rn) * proud, uy + (uy / rn) * proud))
                inner_arc.append((xc + ux - (ux / rn) * 1.40, uy * 0.78))
            shoe_st.append((z_base + z_rlift * 0.04, outer_arc + list(reversed(inner_arc))))
        bshoe = self._sweep('PRX_BarricadeNoseShoe', Z, shoe_st)
        self.reg(bshoe, 'PRX_BarricadeNoseShoe', MAT_TITAN_CLM, bevel=0.0, angle=38.0, low_bevel=False)

        # ======================================================================
        # G) HIGH-POLY SOLID CUT-STENCIL DECALS (0 TRIS ON LOW-POLY -> 4K BAKED!)
        # ======================================================================
        self.add_slashes_decal('PRX_Slash', [4.3, 3.45, 2.6], lambda kx: port_mat(kx, -5.6, 12.68), MAT_AMBER, MAT_ETCH_WHT)
        self.add_stencil_decal('PRX_Dec_Hero', 'PRX-7H',       1.38, MAT_ETCH_WHT,  port_mat(-1.6, -5.6, 12.68), tracking=0.14)
        self.add_stencil_decal('PRX_Dec_Alum', '7075-T6',      0.84, MAT_ETCH_MUTE, port_mat( 0.0, -2.25, 12.93), tracking=0.14)
        self.add_stencil_decal('PRX_Dec_Mil',  'MIL-STD-1913', 0.98, MAT_ETCH_WHT,  stbd_mat( 0.0, -4.78, -12.68), tracking=0.12)
        self.add_stencil_decal('PRX_Dec_Trq',  'HEX 4.0NM',    0.82, MAT_AMBER,     stbd_mat( 0.0, -6.48, -12.68), tracking=0.14)

    def export_npz(self, npz_path, json_path):
        deps = bpy.context.evaluated_depsgraph_get()
        all_p, all_f, all_n, all_m, all_i, all_s, all_uvs = [], [], [], [], [], [], []
        meta = []
        v_off = 0
        for oi_idx, (ob, info) in enumerate(self.parts):
            ev = ob.evaluated_get(deps)
            me = ev.to_mesh()
            if not info.get('is_stip'):
                bm = bmesh.new(); bm.from_mesh(me)
                bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
                bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-4)
                bmesh.ops.triangulate(bm, faces=list(bm.faces))
                if info['decal'] == 0:
                    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
                    sharp_thr = 0.42 if info['name'] in ('PRX_ClampSaddle', 'PRX_ClampJaw', 'PRX_PrismNeckCollar') else 0.56
                    for e in bm.edges:
                        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > sharp_thr:
                            e.smooth = False
                bm.to_mesh(me); bm.free()
            else:
                # Preserve UVStipple during triangulation!
                bm = bmesh.new(); bm.from_mesh(me)
                bmesh.ops.triangulate(bm, faces=list(bm.faces))
                bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
                bm.to_mesh(me); bm.free()
                for p in me.polygons:
                    p.use_smooth = True
            me.transform(ob.matrix_world)
            me.update()
            n_v, n_p = len(me.vertices), len(me.polygons)
            if n_p == 0:
                ev.to_mesh_clear()
                continue
            pts = np.empty(n_v * 3, dtype='f'); me.vertices.foreach_get('co', pts); pts = pts.reshape(-1, 3)
            tris = np.empty(n_p * 3, dtype='i'); me.polygons.foreach_get('vertices', tris); tris = tris.reshape(-1, 3) + v_off
            lnorm = np.empty(n_p * 9, dtype='f'); me.corner_normals.foreach_get('vector', lnorm); lnorm = lnorm.reshape(-1, 3, 3)

            if info.get('is_stip') and 'UVStipple' in me.uv_layers:
                uvs = np.empty(n_p * 6, dtype='f')
                me.uv_layers['UVStipple'].data.foreach_get('uv', uvs)
                uvs = uvs.reshape(-1, 3, 2)
            else:
                uvs = np.zeros((n_p, 3, 2), dtype='f')

            all_p.append(pts)
            all_f.append(tris)
            all_n.append(lnorm)
            all_m.append(np.full(n_p, info['mat'], dtype=np.uint8))
            all_i.append(np.full(n_p, oi_idx, dtype=np.int32))
            all_s.append(np.full(n_p, info['slot'], dtype=np.uint8))
            all_uvs.append(uvs)
            meta.append(info)
            v_off += n_v
            ev.to_mesh_clear()

        p_cat = np.concatenate(all_p, axis=0)
        f_cat = np.concatenate(all_f, axis=0)
        np.savez(
            npz_path,
            p=p_cat, f=f_cat,
            n=np.concatenate(all_n, axis=0),
            m=np.concatenate(all_m, axis=0),
            i=np.concatenate(all_i, axis=0),
            s=np.concatenate(all_s, axis=0),
            uv_stip=np.concatenate(all_uvs, axis=0),
        )
        json_path.write_text(json.dumps(meta, indent=2), encoding='utf-8')
        return len(f_cat), p_cat.min(0), p_cat.max(0)

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    dst, work = Path(args[0]).resolve(), Path(args[1]).resolve()
    dst.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    for is_high, tag in ((True, 'high'), (False, 'low')):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version = 0
        sc = bpy.context.scene
        sc.unit_settings.system = 'METRIC'
        sc.unit_settings.scale_length = 0.001
        sc.unit_settings.length_unit = 'MILLIMETERS'
        b = Builder(is_high=is_high)
        b.build_prx7h()
        tris, mn, mx = b.export_npz(work / f'{tag}.npz', work / f'{tag}.json')
        print(f'PRX_{tag.upper()}_DONE | parts={len(b.parts)} | tris={tris} | min={mn.round(2)} max={mx.round(2)} size={(mx-mn).round(2)} mm | {time.time()-t0:.1f}s', flush=True)
        if is_high:
            bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'PRX7H_High.blend'))
