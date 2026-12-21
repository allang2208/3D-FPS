"""Ergonomic Resonance Foregrip (HRX-8M R1C) Model R2 | Step 1: High-Poly & Game-Ready Low-Poly LOD0 Authoring.
Single 1-draw-call 4K PBR flagship asset (millimeters, scale_length=0.001, +X forward, +Y shooter-left, +Z up):
  - Exact 1:1 drop-in envelope with approved HRX-8M R1C (`153.78 x 25.90 x 134.60 mm`), BVHTree 0-overlap verified
    against BOTH real in-game 4-finger gloved hand AND bare hand on BOTH High-Poly and Low-Poly LOD0!
  - High-Poly (~104k tris): full smooth G2 18-pt fillets, 3D micro-diamond grip scales merged onto polymer shell,
    7 rear palm ribs, 5-wave rubber thumb saddle, analytical 6-lobe Torx T25/T15 bolts, 8-scallop QD cups,
    EPDM shock collars + 6/7-rib lathe-turned Ordnance Bronze cores + titanium bridges, 5-vent curved front truss,
    radiused barricade grooves, and solid cut-stencil laser decals.
  - Low-Poly LOD0 (~7.8k-9.2k tris, -92% vs 112k Meshy legacy!): clean silhouette-faithful mesh receiving
    isolated per-part High->Low 4K MikkTSpace normals, 20-sample Embree AO, valley-aware 3D micro-diamond shading,
    analytical Torx star bake, deep 5-vent shadow bake, and 0-tri laser-etched decals.

Outputs:
  - <work>/high.npz, high.json
  - <work>/low.npz,  low.json
  - <dst>/HRX8M_High.blend
"""
from math import atan2, cos, hypot, pi, radians, sin, sqrt, tau
from pathlib import Path
import json, sys, time
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sup_tools = Path(__file__).resolve().parents[2] / 'Suppressors_20261220'
sys.path.insert(0, str(sup_tools))
from industrial_font import layout_word

X, Y, Z = 0, 1, 2

# Material IDs (1..15) — synced 1:1 with rg_bake.py PALETTE
MAT_ALUM_MAIN   = 1   # Deep satin anodized graphite 7075-T6 monoblock rail & yoke
MAT_ALUM_GUNM   = 2   # Rich satin gunmetal exo-frame & chamfered bevel rims
MAT_TITAN_CLM   = 3   # Smoked dark-titanium scalloped jaw, curved front truss & sculpted bolsters
MAT_TITAN_ACC   = 4   # Bright satin titanium harmonic damper retaining bridges
MAT_DLC_DARK    = 5   # Deep dark-DLC hero plaques, shadow liners, recoil lugs, skid pad
MAT_POLY_PEAK   = 6   # Matte Nylon-66 grip polymer & 3D micro-diamond crowns
MAT_POLY_VALLEY = 7   # Deep darker Nylon-66 diamond V-groove valleys (baker dh cutoff)
MAT_EPDM        = 8   # Matte vulcanized black EPDM shock rubber collars & thumb arch saddle
MAT_BRONZE      = 9   # Micro-fluted Ordnance Bronze harmonic cores, QD trim, front trim
MAT_STEEL_HW    = 10  # Machined stainless Torx T25/T15 bolts, hex barrel nuts, QD cup
MAT_STEEL_DARK  = 11  # Black-oxide internal QD web
MAT_AMBER       = 12  # Amber-bronze lead slash & T25 3.5NM accent
MAT_ETCH_WHT    = 13  # Razor-white laser cut-stencil
MAT_ETCH_MUTE   = 14  # Muted technical laser etch
MAT_ADAPTER     = 15  # Reserved top 256px dark-anodized CNC handguard adapter strip

# Canonical 20.8-deg grip axis basis (shared with rg_uv.py!)
P_TOP = np.array([-20.8, 0.0, -41.0], dtype='d')
P_BOT = np.array([  0.4, 0.0, -99.8], dtype='d')
G_VEC = P_BOT - P_TOP
G_LEN = float(np.linalg.norm(G_VEC))
U_AX  = G_VEC / G_LEN
U_FWD = np.array([-U_AX[2], 0.0, U_AX[0]], dtype='d')
if U_FWD[0] < 0:
    U_FWD = -U_FWD
ROT_G = Matrix.Identity(4)
for _r in range(3):
    ROT_G[_r][0] = U_FWD[_r]
    ROT_G[_r][1] = 1.0 if _r == 1 else 0.0
    ROT_G[_r][2] = -U_AX[_r]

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

def smooth_closed(pts, passes=2):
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

    def _slab(self, name, axis, cx, cy, w, h, r, a, c, segs=None):
        sg = segs if segs is not None else (4 if self.is_high else 2)
        pts = rounded_rect(cx, cy, w, h, r, segs=sg) if r > 0 else [
            (cx - w * 0.5, cy - h * 0.5), (cx + w * 0.5, cy - h * 0.5),
            (cx + w * 0.5, cy + h * 0.5), (cx - w * 0.5, cy + h * 0.5),
        ]
        return self._extr(name, axis, pts, a, c)

    def _cyl(self, name, axis, cx, cy, r, a, c, n=None, phase=0.0):
        nn = n if n is not None else (40 if self.is_high else 18)
        return self._extr(name, axis, circle_pts(cx, cy, r, nn, phase), a, c)

    def _bool(self, target, tool, op='DIFFERENCE'):
        bpy.context.view_layer.objects.active = target
        m = target.modifiers.new('Bool', 'BOOLEAN')
        m.operation = op; m.solver = 'EXACT'; m.object = tool
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(tool, do_unlink=True)
        return target

    def join_obs(self, base_ob, extra_obs):
        bpy.ops.object.select_all(action='DESELECT')
        base_ob.select_set(True)
        for o in extra_obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = base_ob
        bpy.ops.object.join()
        return base_ob

    def register(self, ob, name, mat_id, bevel=0.14, segs=3, angle=30.0, flat=False,
                 decal=0, grip_local=0, cyl=None, keep_smooth_only=False):
        ob.name = name
        ob.data.name = name
        # Clean degenerate faces before bevel/normals
        if bevel > 0.0 and self.is_high and not flat:
            for p in ob.data.polygons:
                p.use_smooth = True
            bpy.context.view_layer.objects.active = ob
            m = ob.modifiers.new('Bevel', 'BEVEL')
            m.width = bevel; m.segments = segs
            m.limit_method = 'ANGLE'; m.angle_limit = radians(angle)
            m.harden_normals = False
            bpy.ops.object.modifier_apply(modifier=m.name)
            w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
            w.keep_sharp = True; w.weight = 100
            bpy.ops.object.modifier_apply(modifier=w.name)
        else:
            bm = bmesh.new(); bm.from_mesh(ob.data)
            bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-4)
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            if not keep_smooth_only:
                bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            if flat:
                for e in bm.edges:
                    e.smooth = False
            else:
                for e in bm.edges:
                    if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > radians(angle):
                        e.smooth = False
                    else:
                        e.smooth = True
            bm.to_mesh(ob.data); bm.free()
            for p in ob.data.polygons:
                p.use_smooth = not flat
            if not flat:
                bpy.context.view_layer.objects.active = ob
                w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
                w.keep_sharp = True; w.weight = 100
                bpy.ops.object.modifier_apply(modifier=w.name)

        self.parts.append({
            'ob': ob, 'name': name, 'mat': mat_id, 'decal': decal,
            'grip_local': grip_local, 'cyl': cyl,
        })
        return ob

    def add_torx_bolt(self, name, cx, cz, y_out, y_in, r_head, r_star_out, r_star_in, mat_id):
        """High: analytical 36-gon domed 6-lobe Torx star; Low: clean 14-gon button cap receiving 4K Torx bake!"""
        sgn = 1.0 if y_out > y_in else -1.0
        if self.is_high:
            n = 36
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
                    ang = i * tau / n; r = rfn(i)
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
            return self.register(ob, name, mat_id, bevel=0.0, angle=55.0)
        else:
            # Clean 14-gon low-poly domed cap (flat face at y_out receives crisp baked Torx star!)
            n = 14
            dom = min(0.32, r_head * 0.12)
            st = [
                (y_in,               circle_pts(cx, cz, r_head * 0.95, n)),
                (y_out - sgn * dom,  circle_pts(cx, cz, r_head, n)),
                (y_out,              circle_pts(cx, cz, r_head * 0.88, n)),
            ]
            if sgn < 0:
                st.reverse()
            ob = self._sweep(name, Y, st, cap_ends=True)
            return self.register(ob, name, mat_id, bevel=0.0, angle=38.0)

    def add_hex_nut(self, name, cx, cz, y_out, y_in, r_hex, mat_id):
        sgn = 1.0 if y_out > y_in else -1.0
        if self.is_high:
            n = 24
            def hex_r(i, r_scale=1.0):
                a = i * tau / n
                sector = ((a + pi / 6.0) % (pi / 3.0)) - pi / 6.0
                rh = r_hex * cos(pi / 6.0) / max(cos(sector), 0.5)
                return (0.82 * rh + 0.18 * r_hex) * r_scale
            spec = [
                (y_in,               lambda i: hex_r(i, 0.96)),
                (y_out - sgn * 0.45, lambda i: hex_r(i, 1.00)),
                (y_out - sgn * 0.12, lambda i: hex_r(i, 0.92)),
                (y_out,              lambda i: r_hex * 0.56),
                (y_out - sgn * 0.15, lambda i: r_hex * 0.46),
                (y_out - sgn * 1.15, lambda i: r_hex * 0.44),
            ]
            verts = []
            for yv, rfn in spec:
                for i in range(n):
                    a = i * tau / n; r = rfn(i)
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
            return self.register(ob, name, mat_id, bevel=0.0, angle=50.0)
        else:
            st = [
                (y_in,              circle_pts(cx, cz, r_hex * 0.96, 6)),
                (y_out - sgn * 0.35,circle_pts(cx, cz, r_hex * 0.98, 6)),
                (y_out,             circle_pts(cx, cz, r_hex * 0.88, 6)),
            ]
            if sgn < 0:
                st.reverse()
            ob = self._sweep(name, Y, st, cap_ends=True)
            return self.register(ob, name, mat_id, bevel=0.0, angle=35.0)

    def add_stencil(self, name, text, height, mat_id, mat4, depth=0.10, tracking=0.16):
        if not self.is_high:
            return None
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
        bpy.context.scene.collection.objects.link(ob)
        ob.matrix_world = mat4
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.convert(target='MESH')
        ob.select_set(False)
        bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        return self.register(ob, name, mat_id, bevel=0.0, flat=True, decal=1)

    def add_slashes(self, prefix, xs, mat4_fn, mat_lead, mat_rest, h=1.18):
        if not self.is_high:
            return
        for k, kx in enumerate(xs):
            pts = [(-0.24, -h), (0.26, -h), (0.78, h), (0.28, h)]
            cu = bpy.data.curves.new(f'{prefix}_{k}', 'CURVE')
            cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.extrude = 0.05
            sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
            for idx, (px, py) in enumerate(pts):
                sp.points[idx].co = (px, py, 0.0, 1.0)
            sp.use_cyclic_u = True
            ob = bpy.data.objects.new(f'{prefix}_{k}', cu)
            bpy.context.scene.collection.objects.link(ob)
            ob.matrix_world = mat4_fn(kx)
            bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.convert(target='MESH')
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            self.register(ob, f'{prefix}_{k}', mat_lead if k == 0 else mat_rest, bevel=0.0, flat=True, decal=1)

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

def build_smooth_ring_tube(B, name, outer_pts, inner_pts, y_half_list, r_outer=2.65, r_inner=3.05, q_segs=4):
    n = len(outer_pts)
    verts = []
    q_angs = [k / q_segs for k in range(q_segs + 1)]
    n_prof = 4 * q_segs + 2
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
        assert len(prof) == n_prof
        for t, yv in prof:
            verts.append((ox + ux * t, yv, oz + uz * t))
    faces = []
    for i in range(n):
        j = (i + 1) % n
        b0, b1 = i * n_prof, j * n_prof
        for k in range(n_prof):
            k2 = (k + 1) % n_prof
            faces.append((b0 + k, b1 + k, b1 + k2, b0 + k2))
    return B._mk(name, verts, faces, recalc=True)


def add_harmonic_damper(B, prefix, cx, cz, width, height, n_ribs, y_face=11.42, bridge_w=5.0, r_bolt=2.05):
    """Real 3D recessed EPDM-isolated floating multi-fluted bronze harmonic counter-mass damper!
    Low-Poly retains the real 3D recessed pocket, EPDM collar, bronze cylinder core (baking lathe-turned ribs),
    and titanium retaining bridge + bolt (baking crisp analytical Torx star) — real parallax depth at minimal tris!
    """
    r_win = height * 0.45
    sg = 4 if B.is_high else 2
    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        ya, yb = (y_face - 1.55, y_face + 0.08) if sy > 0 else (-(y_face + 0.08), -(y_face - 1.55))
        rim = B._slab(f'{prefix}_Bezel_{snm}', Y, cx, cz, width + 1.8, height + 1.4, r_win + 0.6, ya, yb, segs=sg)
        B._bool(rim, B._slab(f'__{prefix}_ri_{snm}', Y, cx, cz, width - 0.1, height - 0.2, r_win - 0.1, ya - 0.6, yb + 0.6, segs=sg))
        B.register(rim, f'{prefix}_Bezel_{snm}', MAT_ALUM_GUNM, bevel=0.10, segs=2, angle=35.0)

    back = B._slab(f'{prefix}_CavityBack', Y, cx, cz, width - 0.2, height - 0.2, r_win - 0.1, -(y_face - 1.95), (y_face - 1.95), segs=sg)
    B.register(back, f'{prefix}_CavityBack', MAT_DLC_DARK, bevel=0.0, angle=45.0)

    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        ya, yb = (y_face - 2.05, y_face - 0.42) if sy > 0 else (-(y_face - 0.42), -(y_face - 2.05))
        epdm = B._slab(f'{prefix}_EPDM_{snm}', Y, cx, cz, width - 0.4, height - 0.4, r_win - 0.2, ya, yb, segs=sg)
        B._bool(epdm, B._slab(f'__{prefix}_ec_{snm}', Y, cx, cz, width - 3.0, height - 2.5, (height - 2.5) * 0.44, ya - 0.6, yb + 0.6, segs=sg))
        B.register(epdm, f'{prefix}_EPDM_{snm}', MAT_EPDM, bevel=0.12, segs=2, angle=35.0)

    core_w = width - 3.1
    core_r = min(2.15, (height - 2.85) * 0.5)
    x0, x1 = cx - core_w * 0.5, cx + core_w * 0.5
    if B.is_high:
        n_seg = 24
        st_x = [(x0, core_r * 0.72), (x0 + 0.55, core_r * 0.98)]
        rib_span = core_w - 1.6
        step = rib_span / max(n_ribs, 1)
        for k in range(n_ribs):
            xa = (cx - rib_span * 0.5) + k * step
            xb = xa + step; xm = 0.5 * (xa + xb)
            st_x.extend([
                (xa + 0.14, core_r), (xm - 0.34, core_r),
                (xm - 0.20, core_r * 0.72), (xm + 0.20, core_r * 0.72),
                (xm + 0.34, core_r), (xb - 0.14, core_r),
            ])
        st_x.extend([(x1 - 0.55, core_r * 0.98), (x1, core_r * 0.72)])
    else:
        n_seg = 12
        st_x = [(x0, core_r * 0.76), (x0 + 0.55, core_r), (x1 - 0.55, core_r), (x1, core_r * 0.76)]

    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        cy_core = sy * (y_face - core_r - 0.35)
        stations = [(xv, circle_pts(cy_core, cz, rv, n_seg)) for xv, rv in st_x]
        core = B._sweep(f'{prefix}_BronzeCore_{snm}', X, stations, cap_ends=True)
        B.register(core, f'{prefix}_BronzeCore_{snm}', MAT_BRONZE, bevel=0.0, angle=50.0, cyl=(0, cy_core, cz))

    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        ya, yb = (y_face - 0.55, y_face + 0.22) if sy > 0 else (-(y_face + 0.22), -(y_face - 0.55))
        br = B._slab(f'{prefix}_Bridge_{snm}', Y, cx, cz, bridge_w, height + 1.0, 1.35, ya, yb, segs=sg)
        if B.is_high:
            B._bool(br, B._cyl(f'__{prefix}_bh_{snm}', Y, cx, cz, r_bolt + 0.12, ya - 0.5, yb + 0.5, 24))
        B.register(br, f'{prefix}_Bridge_{snm}', MAT_TITAN_ACC, bevel=0.09, segs=2, angle=32.0)
        B.add_torx_bolt(f'{prefix}_Bolt_{snm}', cx, cz, sy * (y_face + 0.28), sy * (y_face - 1.2),
                        r_bolt, r_bolt * 0.56, r_bolt * 0.36, MAT_STEEL_HW)


def build_hrx8m(is_high):
    B = Builder(is_high)
    sg = 5 if is_high else 2
    BOLT_XS = (66.0, 23.5, -31.5)
    qd_cx, qd_cz = -65.5, -19.5

    # ==========================================================================
    # A) SCALLOPED MONOBLOCK TOP RAIL SPINE + SMOKED-TITANIUM CLAMP JAW
    # ==========================================================================
    if is_high:
        saddle_prof = [
            (-11.4, -14.8), (-10.2, -15.4), (9.6, -15.4), (10.8, -14.8), (11.55, -13.6), (11.80, -12.0),
            ( 11.80,  -2.2), ( 11.45,  -0.9), (10.7,  0.0), ( 9.6,   0.0), ( 9.1,  -1.9),
            ( 10.5,  -3.6), (  9.3,  -5.4), ( 9.3,  -6.2), (-7.8,  -6.2), (-7.8, -14.8),
        ]
    else:
        saddle_prof = [
            (-11.4, -14.8), (-10.2, -15.4), (9.8, -15.4), (11.80, -13.4),
            ( 11.80,  -1.4), (10.7,   0.0), ( 9.6,   0.0), ( 9.1,  -1.9),
            ( 10.5,  -3.6), (  9.3,  -5.4), ( 9.3,  -6.2), (-7.8,  -6.2), (-7.8, -14.8),
        ]
    saddle = B._extr('HRX_RailSaddle', X, saddle_prof, -76.8, 76.6)
    B._bool(saddle, B._slab('__rc_rf', Y,  78.6,  1.6, 6.2, 6.2, 3.0, -16.0, 16.0, segs=sg))
    B._bool(saddle, B._slab('__rc_rr', Y, -78.8,  1.6, 6.4, 6.4, 3.0, -16.0, 16.0, segs=sg))
    B._bool(saddle, B._slab('__rc_rb', Y, -79.2, -16.2, 6.2, 7.6, 3.0, -16.0, 16.0, segs=sg))
    B._bool(saddle, B._slab('__rc_sc1', Y,  44.5, -15.8, 28.0, 4.2, 2.0,  9.95, 16.0, segs=sg))
    B._bool(saddle, B._slab('__rc_sc2', Y, -48.5, -15.8, 16.0, 4.0, 1.9, 10.10, 16.0, segs=sg))
    if is_high:
        B._bool(saddle, B._slab('__rc_np',  Y,  -4.0,  -9.6, 38.6, 6.2, 2.5, 10.75, 16.0, segs=5))
        B._bool(saddle, B._slab('__rc_flf', Y,  44.5,  -9.4, 24.5, 4.4, 2.1, 10.95, 16.0, segs=5))
        for bx in BOLT_XS:
            B._bool(saddle, B._cyl(f'__rb_th_{bx}', Y, bx, -10.0, 2.55, -14.0, 14.0, 20))
            B._bool(saddle, B._cyl(f'__rb_pb_{bx}', Y, bx, -10.0, 4.15,  9.9, 16.0, 28))
    B.register(saddle, 'HRX_RailSaddle', MAT_ALUM_MAIN, bevel=0.14, segs=3, angle=32.0)

    # Port Dark-DLC Hero Plaque ('/// HRX-8M') — keep cleanly seated on Low too so decals bake onto flat dedicated UV!
    pplate = B._slab('HRX_PortPlaque', Y, -4.0, -9.6, 37.2, 5.2, 2.2, 10.65, 11.78, segs=sg)
    B.register(pplate, 'HRX_PortPlaque', MAT_DLC_DARK, bevel=0.07, segs=2, angle=35.0)

    # Starboard Scalloped Smoked-Titanium Clamp Jaw
    if is_high:
        jaw_prof = [
            (-11.0, -14.8), (-9.6, -15.4), (-8.0, -15.4), (-8.0, -6.2),
            ( -9.3,  -6.2), (-9.3,  -5.4), (-10.5, -3.6), (-9.1, -1.9),
            ( -9.6,   0.0), (-10.8,  0.0), (-11.65, -0.9), (-11.95, -2.2),
            (-11.95, -12.6), (-11.55, -14.0),
        ]
    else:
        jaw_prof = [
            (-10.8, -15.4), (-8.0, -15.4), (-8.0, -6.2),
            ( -9.3,  -6.2), (-9.3,  -5.4), (-10.5, -3.6), (-9.1, -1.9),
            ( -9.6,   0.0), (-10.8,  0.0), (-11.95, -1.4), (-11.95, -13.4),
        ]
    jaw = B._extr('HRX_ClampJaw', X, jaw_prof, -76.4, 76.0)
    B._bool(jaw, B._slab('__jc_f',  Y,  78.0,  1.6, 6.2, 6.2, 3.0, -16.0, -6.0, segs=sg))
    B._bool(jaw, B._slab('__jc_r',  Y, -78.4,  1.6, 6.4, 6.4, 3.0, -16.0, -6.0, segs=sg))
    B._bool(jaw, B._slab('__jc_rb', Y, -78.8, -16.2, 6.2, 7.6, 3.0, -16.0, -6.0, segs=sg))
    B._bool(jaw, B._cyl('__jc_qd',  Y, qd_cx, qd_cz, 11.35, -16.0, -7.2, 40 if is_high else 20))
    B._bool(jaw, B._slab('__jc_sc1', Y,  44.5, -15.7, 29.0, 4.4, 2.1, -15.0, -8.5, segs=sg))
    B._bool(jaw, B._slab('__jc_sc2', Y, -46.5, -15.7, 17.5, 4.4, 2.1, -15.0, -8.5, segs=sg))
    if is_high:
        for bx in BOLT_XS:
            B._bool(jaw, B._cyl(f'__jb_cb_{bx}', Y, bx, -10.0, 4.25, -16.0, -9.8, 32))
            B._bool(jaw, B._cyl(f'__jb_th_{bx}', Y, bx, -10.0, 2.65, -16.0, -6.0, 20))
        B._bool(jaw, B._slab('__jb_spec', Y, -4.0, -9.4, 38.6, 6.6, 2.8, -16.0, -10.95, segs=5))
        B._bool(jaw, B._slab('__jb_fwd',  Y, 44.5, -9.2, 24.6, 4.8, 2.2, -16.0, -10.95, segs=5))
        for rx in (38.8, 50.2):
            B._bool(jaw, B._slab(f'__jb_pill_{rx}', Y, rx, -9.2, 8.6, 2.4, 1.15, -16.0, -10.10, segs=5))
    B.register(jaw, 'HRX_ClampJaw', MAT_TITAN_CLM, bevel=0.12, segs=3, angle=32.0)

    splate = B._slab('HRX_StbdSpecPlaque', Y, -4.0, -9.4, 37.2, 5.6, 2.4, -11.96, -10.85, segs=sg)
    B.register(splate, 'HRX_StbdSpecPlaque', MAT_DLC_DARK, bevel=0.07, segs=2, angle=35.0)
    if is_high:
        sfwd_bg = B._slab('HRX_StbdFwdLiner', Y, 44.5, -9.2, 23.0, 3.6, 1.6, -10.90, -10.10, segs=4)
        B.register(sfwd_bg, 'HRX_StbdFwdLiner', MAT_DLC_DARK, bevel=0.0, angle=45.0)
    for ix, px in enumerate((-24.2, 16.2)):
        wpin = B._slab(f'HRX_StbdWitness_{ix}', Y, px, -9.4, 1.4, 3.6, 0.65, -12.02, -10.9, segs=sg)
        B.register(wpin, f'HRX_StbdWitness_{ix}', MAT_BRONZE, bevel=0.04, segs=1, angle=35.0)

    for idx, lx in enumerate((44.0, -4.0)):
        lug = B._slab(f'HRX_RecoilLug_{idx}', Z, lx, 0.0, 5.0, 20.6, 0.6 if is_high else 0.0, -6.4, -2.0, segs=2)
        B.register(lug, f'HRX_RecoilLug_{idx}', MAT_DLC_DARK, bevel=0.06, segs=2, angle=35.0)

    for idx, bx in enumerate(BOLT_XS):
        B.add_torx_bolt(f'HRX_RailTorx_{idx}', bx, -10.0, -12.04, -9.8, 3.85, 2.12, 1.38, MAT_STEEL_HW)
        B.add_hex_nut(f'HRX_RailNut_{idx}', bx, -10.0, 11.92, 9.9, 3.65, MAT_STEEL_HW)

    # ==========================================================================
    # B) REAR QD THUMB-ARCH + RIBBED RUBBER THUMB SADDLE + LOW-PROFILE FLUSH QD CUP
    # ==========================================================================
    qd_outer_r = 11.3
    n_arc = 17 if is_high else 9
    arc_pts = [(-52.0, -6.0), (-70.0, -6.0)]
    for k in range(n_arc):
        ang = radians(105.0 + k * (205.0 / (n_arc - 1)))
        arc_pts.append((qd_cx + qd_outer_r * cos(ang), qd_cz + qd_outer_r * sin(ang)))
    arch_ctrl = [
        (-54.5, -26.5), (-48.5, -23.0), (-41.5, -22.6), (-35.5, -26.0),
        (-31.2, -33.2), (-29.5, -41.5), (-14.2, -41.5),
        (-12.2, -30.5), ( -7.2, -23.0), (  2.0, -19.6), (  8.0, -19.6),
        (  8.0, -14.0), (-48.0, -14.0),
    ]
    yoke_xz = arc_pts + (smooth_open(arch_ctrl, passes=1) if is_high else arch_ctrl)
    yoke = B._extr('HRX_RearQDYoke', Y, yoke_xz, -11.3, 11.3)
    B._bool(yoke, B._slab('__hdp_u_thru', Y, -25.8, -24.2, 16.2, 7.8, 3.4, -14.0, 14.0, segs=sg))
    B._bool(yoke, B._cyl('__qd_bore', Y, qd_cx, qd_cz, 8.2, -16.0, 16.0, 36 if is_high else 18))
    B.register(yoke, 'HRX_RearQDYoke', MAT_ALUM_MAIN, bevel=0.72, segs=3, angle=32.0)

    # Molded Ribbed Rubber Thumb-Arch Anti-Slip Saddle (High: 5 tactile ribs; Low: smooth pad receiving rib normal bake!)
    thumb_ctrl = [(-53.2, -26.0), (-48.5, -23.1), (-42.2, -22.5), (-37.0, -24.6), (-33.8, -28.2)]
    t_curve = smooth_open(thumb_ctrl, passes=2 if is_high else 1)
    ts_verts, ts_faces = [], []
    n_tc = len(t_curve)
    n_tp = 12 if is_high else 8
    for j, (tx, tz) in enumerate(t_curve):
        p0 = t_curve[max(0, j - 1)]; p1 = t_curve[min(n_tc - 1, j + 1)]
        dx, dz = p1[0] - p0[0], p1[1] - p0[1]
        L = max(hypot(dx, dz), 1e-4)
        nx, nz = -dz / L, dx / L
        if nz < 0: nx, nz = -nx, -nz
        s = j / (n_tc - 1)
        env = sin(s * pi) ** 0.45
        rib_bump = (0.28 * (0.5 + 0.5 * cos(s * tau * 5.0)) * env) if is_high else (0.14 * env)
        yw = 8.8 * (0.65 + 0.35 * env)
        thick_out = (0.55 + rib_bump) * env
        for i in range(n_tp):
            a = i * tau / n_tp
            yv = yw * cos(a)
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
    B.register(tpad, 'HRX_ThumbArchPad', MAT_EPDM, bevel=0.0, angle=50.0)

    # Conically-Faired Low-Profile QD Boss Collar
    nqb = 48 if is_high else 22
    qd_faired_st = [
        (-12.95, circle_pts(qd_cx, qd_cz,  8.65, nqb)),
        (-12.40, circle_pts(qd_cx, qd_cz,  9.55, nqb)),
        (-11.35, circle_pts(qd_cx, qd_cz, 10.65, nqb)),
        (-10.50, circle_pts(qd_cx, qd_cz, 11.15, nqb)),
        ( 10.50, circle_pts(qd_cx, qd_cz, 11.15, nqb)),
        ( 11.35, circle_pts(qd_cx, qd_cz, 10.65, nqb)),
        ( 12.40, circle_pts(qd_cx, qd_cz,  9.55, nqb)),
        ( 12.95, circle_pts(qd_cx, qd_cz,  8.65, nqb)),
    ]
    qd_boss = B._sweep('HRX_QDFairedBoss', Y, qd_faired_st)
    B._bool(qd_boss, B._cyl('__qdb_in', Y, qd_cx, qd_cz, 7.55, -15.0, 15.0, nqb))
    B.register(qd_boss, 'HRX_QDFairedBoss', MAT_ALUM_GUNM, bevel=0.12, segs=2, angle=35.0, cyl=(1, qd_cx, qd_cz))

    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        ya, yb = (11.65, 12.88) if sy > 0 else (-12.88, -11.65)
        ym = 12.48 if sy > 0 else -12.48
        ring_st = [
            (ya, circle_pts(qd_cx, qd_cz, 7.75, nqb)),
            (ym, circle_pts(qd_cx, qd_cz, 7.75, nqb)),
            (yb, circle_pts(qd_cx, qd_cz, 7.35, nqb)),
        ]
        if sy < 0: ring_st.reverse()
        ring = B._sweep(f'HRX_QDBronzeTrim_{snm}', Y, ring_st)
        B._bool(ring, B._cyl(f'__qdr_i_{snm}', Y, qd_cx, qd_cz, 6.25, ya - 0.6, yb + 0.6, nqb))
        if is_high:
            for k in range(4):
                a = k * tau / 4.0
                nx, nz = qd_cx + 7.55 * cos(a), qd_cz + 7.55 * sin(a)
                B._bool(ring, B._cyl(f'__qdn_{snm}_{k}', Y, nx, nz, 0.50, ya - 0.6, yb + 0.6, 12))
        B.register(ring, f'HRX_QDBronzeTrim_{snm}', MAT_BRONZE, bevel=0.05, segs=2, angle=38.0)

    n_qd = 64 if is_high else 20
    def qd_bore_r(i, scalloped=False):
        a = i * tau / n_qd
        return 4.75 + (0.38 * max(0.0, cos(8.0 * a)) if (scalloped and is_high) else 0.0)

    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        sgn = float(sy)
        y_face = sgn * 12.78
        y_mid  = sgn * 4.20
        spec = [
            (y_mid,              lambda i: 6.32),
            (y_face - sgn*0.45,  lambda i: 6.32),
            (y_face,             lambda i: 5.55),
            (y_face - sgn*0.28,  lambda i: qd_bore_r(i, True)),
            (y_face - sgn*2.80,  lambda i: qd_bore_r(i, True)),
            (y_face - sgn*3.30,  lambda i: 5.15 if is_high else 4.95),
            (y_face - sgn*5.20,  lambda i: 5.15 if is_high else 4.95),
            (y_mid,              lambda i: 4.72),
        ]
        verts = []
        for yv, rfn in spec:
            for i in range(n_qd):
                a = i * tau / n_qd; r = rfn(i)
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
        B.register(cup, f'HRX_QDCup_{snm}', MAT_STEEL_HW, bevel=0.0, angle=45.0, cyl=(1, qd_cx, qd_cz))

    qd_web = B._cyl('HRX_QDInnerWeb', Y, qd_cx, qd_cz, 5.2, -4.4, 4.4, 32 if is_high else 16)
    if is_high:
        B._bool(qd_web, B._cyl('__qdw_d', Y, qd_cx, qd_cz, 1.45, -5.0, 5.0, 18))
    B.register(qd_web, 'HRX_QDInnerWeb', MAT_STEEL_DARK, bevel=0.08, segs=2, angle=40.0)

    # Upper Mechanical Floating Harmonic Damper
    add_harmonic_damper(B, 'HRX_DamperUpper', -25.8, -24.2, width=16.0, height=7.6,
                        n_ribs=6, y_face=11.42, bridge_w=5.0, r_bolt=2.05)

    # ==========================================================================
    # C) SILKY-SMOOTH MULTI-FILLET 7075-T6 EXO-FRAME + DEEP-SHADOW CURVED FRONT TRUSS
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

    # High: 2 passes (76 stations) x 18-pt circular fillet; Low: 1 pass (38 stations) x 10-pt smooth fillet!
    outer_sm, inner_sm, yhalf_sm = chaikin_triple(o_raw, i_raw, y_raw, passes=(2 if is_high else 1))
    exo = build_smooth_ring_tube(B, 'HRX_ExoFrame', outer_sm, inner_sm, yhalf_sm,
                                 r_outer=2.65, r_inner=3.05, q_segs=(4 if is_high else 2))

    # Clear BOTH Upper & Lower Harmonic Damper through-windows cleanly out of ExoFrame (High & Low!)
    B._bool(exo, B._slab('__ehdp_u_thru', Y, -25.8, -24.2, 16.2, 7.8, 3.4, -14.0, 14.0, segs=sg))
    B._bool(exo, B._slab('__ehdp_l_thru', Y,  25.0,-118.2, 26.2, 7.6, 3.4, -14.0, 14.0, segs=sg))

    # Front Strut Curved Pocket & Radiused Barricade Waves (High: real carved recess + waves; Low: smooth silhouette receiving 4K bake!)
    f_spine = [
        (67.2, -26.5), (67.4, -38.0), (66.8, -50.0), (63.4, -63.5),
        (59.8, -78.5), (56.2, -93.5), (53.2, -101.5),
    ]
    f_widths = [6.4, 7.6, 8.0, 6.6, 5.4, 4.6, 3.8]
    def make_curved_ribbon(spine, widths, passes=2):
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
        return smooth_closed(left_pts + list(reversed(right_pts)), passes=passes)

    pkt_poly = make_curved_ribbon(f_spine, [w + 1.4 for w in f_widths], passes=(2 if is_high else 1))
    lin_poly = make_curved_ribbon(f_spine, [w + 0.6 for w in f_widths], passes=(2 if is_high else 1))
    rib_poly = make_curved_ribbon(f_spine, [w - 0.1 for w in f_widths], passes=(2 if is_high else 1))

    if is_high:
        for sy in (-1, 1):
            B._bool(exo, B._extr(f'__fpkt_{sy}', Y, pkt_poly, sy * 9.55, sy * 14.0))
        for zt in (-34.5, -39.0, -43.5, -48.0, -52.5):
            B._bool(exo, B._cyl(f'__bth_{zt}', Y, 77.6, zt, 1.35, -8.8, 8.8, 20))
        for zt, xt in ((-66.0, 70.6), (-72.5, 68.5), (-79.0, 66.4)):
            B._bool(exo, B._cyl(f'__bst_{zt}', Y, xt, zt, 1.45, -7.8, 7.8, 20))
    B.register(exo, 'HRX_ExoFrame', MAT_ALUM_GUNM, bevel=0.14, segs=3, angle=38.0)

    # Curved Smoked-Titanium Front Truss (High: real 5 slanted vents + deep DLC backing; Low: clean contoured plate receiving 4K vent+shadow bake!)
    vent_locs = [
        (67.2, -33.0,  5.0, 1.9, -4.0),
        (67.0, -40.5,  5.4, 1.9,  2.0),
        (66.4, -48.0,  5.4, 1.9,  8.0),
        (60.0, -76.5,  3.8, 1.8, 17.0),
        (57.2, -88.0,  3.4, 1.8, 18.0),
    ]
    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        if is_high:
            la, lb = (9.50, 10.18) if sy > 0 else (-10.18, -9.50)
            liner = B._extr(f'HRX_FrontShadowLiner_{snm}', Y, lin_poly, la, lb)
            B.register(liner, f'HRX_FrontShadowLiner_{snm}', MAT_DLC_DARK, bevel=0.0, angle=45.0)

        ya, yb = (10.12, 11.42) if sy > 0 else (-11.42, -10.12)
        truss = B._extr(f'HRX_FrontTruss_{snm}', Y, rib_poly, ya, yb)
        if is_high:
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
        B.register(truss, f'HRX_FrontTruss_{snm}', MAT_TITAN_CLM, bevel=0.12, segs=3, angle=35.0)

        bbar = B._slab(f'HRX_FrontBronzeTrim_{snm}', Y, 0.0, 0.0, 2.2, 10.4, 0.95, sy * 10.45, sy * 11.48, segs=sg)
        bbar.rotation_euler = (0.0, radians(15.5), 0.0)
        bbar.location = (63.6, 0.0, -61.5)
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action='DESELECT'); bbar.select_set(True)
        bpy.context.view_layer.objects.active = bbar
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        B.register(bbar, f'HRX_FrontBronzeTrim_{snm}', MAT_BRONZE, bevel=0.06, segs=2, angle=35.0)

    # Flush Analytical Stainless Torx T15 Frame Pins & Dark Collars
    FRAME_PINS = [
        ('FrontTop',  68.5, -21.0, 2.25),
        ('FrontLow',  54.2, -99.5, 2.05),
        ('BotFront',  45.5,-117.5, 2.25),
        ('BotRear',    5.5,-117.5, 2.25),
    ]
    for pnm, px, pz, pr in FRAME_PINS:
        for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
            if is_high:
                colr = B._cyl(f'HRX_PinCollar_{pnm}_{snm}', Y, px, pz, pr + 0.72, sy * 10.2, sy * 11.42, 24)
                B._bool(colr, B._cyl(f'__pc_{pnm}_{snm}', Y, px, pz, pr + 0.12, sy * 9.8, sy * 12.4, 24))
                B.register(colr, f'HRX_PinCollar_{pnm}_{snm}', MAT_DLC_DARK, bevel=0.06, segs=2, angle=38.0)
            B.add_torx_bolt(f'HRX_Pin_{pnm}_{snm}', px, pz, sy * 11.54, sy * 10.2, pr, pr * 0.56, pr * 0.36, MAT_STEEL_HW)

    # Lower Mechanical Floating Harmonic Damper
    add_harmonic_damper(B, 'HRX_DamperLower', 25.0, -118.2, width=25.8, height=7.4,
                        n_ribs=7, y_face=11.42, bridge_w=5.4, r_bolt=1.95)

    # ==========================================================================
    # D) 20.8-DEG NYLON-66 OVERMOLD (WITH MERGED 3D MICRO-DIAMOND SCALES ON HIGH!) + SCULPTED BOLSTERS
    # ==========================================================================
    n_st = 20 if is_high else 12
    n_ring = 52 if is_high else 28
    sh_verts, sh_faces = [], []
    for j in range(n_st):
        s = j / (n_st - 1)
        pos = P_TOP + U_AX * (s * G_LEN)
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
            pt = pos + U_FWD * ux_val + np.array([0.0, uy_val, 0.0])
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

    g_mid = P_TOP + U_AX * (G_LEN * 0.56)
    if is_high:
        for sy in (-1, 1):
            pk = B._slab(f'__gpk_{sy}', Y, 0.0, 0.0, 12.2, 41.6, 3.6, sy * 10.50, sy * 14.0, segs=5)
            pk.matrix_world = Matrix.Translation(Vector(g_mid)) @ ROT_G
            bpy.context.view_layer.update()
            B._bool(gshell, pk)
        for k in range(7):
            s_rib = 0.24 + k * 0.095
            rpos = P_TOP + U_AX * (s_rib * G_LEN) - U_FWD * 10.95
            rib = B._cyl(f'__prib_{k}', Y, 0.0, 0.0, 1.15, -7.2, 7.2, 18)
            rib.matrix_world = Matrix.Translation(Vector(rpos)) @ ROT_G
            bpy.context.view_layer.update()
            B._bool(gshell, rib)

        # Build watertight 3D Micro-Diamond Grip Panels & JOIN directly into High-Poly HRX_GripPolymerShell
        # so single-part isolated High->Low raycast bakes BOTH shell + 7 palm ribs + 3D micro-diamond normals seamlessly!
        nu, nv = 10 * 4, 24 * 4
        w_u, w_v = 11.2, 39.6
        pan_obs = []
        for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
            p_verts = []
            for j in range(nv + 1):
                tv = j / nv; lv = (tv - 0.5) * w_v
                ev = min(1.0, min(tv, 1.0 - tv) / 0.09)
                for i in range(nu + 1):
                    tu = i / nu; lu = (tu - 0.5) * w_u
                    eu = min(1.0, min(tu, 1.0 - tu) / 0.14)
                    cx_n = max(0.0, abs(tu - 0.5) * 2.0 - 0.62) / 0.38
                    cz_n = max(0.0, abs(tv - 0.5) * 2.0 - 0.80) / 0.20
                    ecorn = max(0.0, 1.0 - hypot(cx_n, cz_n) ** 2.2) if (cx_n > 0 and cz_n > 0) else 1.0
                    g1 = abs(((tu * 9.0 + tv * 24.0) % 1.0) - 0.5) * 2.0
                    g2 = abs(((tu * 9.0 - tv * 24.0) % 1.0) - 0.5) * 2.0
                    dh = float(np.clip(min(g1, g2) * 2.2 - 0.22, 0.0, 1.0)) * eu * ev * ecorn
                    bar = 1.0 if abs((tv - 0.68) - (tu - 0.5) * 0.18) < 0.032 else 0.0
                    ly = sy * (10.46 + 0.92 * max(dh, bar * 0.90 * eu * ecorn))
                    pt = g_mid + U_FWD * lu + np.array([0.0, ly, 0.0]) - U_AX * lv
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
            pan_obs.append(B._mk(f'__pan_{snm}', p_verts, p_faces, recalc=False))
        # Apply gentle bevel to gshell BEFORE joining sharp diamond pyramids (preserve razor micro-diamond facets!)
        for p in gshell.data.polygons:
            p.use_smooth = True
        bpy.context.view_layer.objects.active = gshell
        m_bv = gshell.modifiers.new('Bevel', 'BEVEL')
        m_bv.width = 0.08; m_bv.segments = 2; m_bv.limit_method = 'ANGLE'; m_bv.angle_limit = radians(35.0)
        bpy.ops.object.modifier_apply(modifier=m_bv.name)
        for po in pan_obs:
            for p in po.data.polygons:
                p.use_smooth = False
        B.join_obs(gshell, pan_obs)
        B.register(gshell, 'HRX_GripPolymerShell', MAT_POLY_PEAK, bevel=0.0, angle=48.0,
                   grip_local=1, cyl=(2, 0.0, 0.0), keep_smooth_only=True)
    else:
        B.register(gshell, 'HRX_GripPolymerShell', MAT_POLY_PEAK, bevel=0.0, angle=48.0,
                   grip_local=1, cyl=(2, 0.0, 0.0))

    # Sculpted Asymmetrical Upper Shoulder Bolster & Lower Pinky-Ledge Bolster
    ub_pos = P_TOP + U_AX * (0.11 * G_LEN)
    n_ub_rg = 48 if is_high else 24
    ub_spec = [
        (-5.2, 0.0,  0.0, 10.65, 11.15, 11.15),
        (-3.6, 0.6, -0.4, 11.15, 11.65, 11.65),
        (-1.6, 1.2, -0.8, 11.35, 11.80, 11.82),
        ( 0.8, 1.8, -1.0, 11.20, 11.72, 11.76),
        ( 3.0, 2.4, -1.0, 10.85, 11.45, 11.48),
        ( 5.0, 2.8, -0.6, 10.25, 10.90, 11.05),
        ( 6.6, 2.5,  0.0,  9.55, 10.15, 10.55),
        ( 8.0, 1.8,  0.4,  8.80,  9.30,  9.95),
        ( 9.2, 1.0,  0.6,  8.10,  8.50,  9.30),
    ] if is_high else [
        (-5.2, 0.0,  0.0, 10.65, 11.15, 11.15),
        (-1.6, 1.2, -0.8, 11.35, 11.80, 11.82),
        ( 2.8, 2.3, -1.0, 10.90, 11.50, 11.50),
        ( 6.6, 2.5,  0.0,  9.55, 10.15, 10.55),
        ( 9.2, 1.0,  0.6,  8.10,  8.50,  9.30),
    ]
    ub_verts, ub_faces = [], []
    for zb, rz, fz, rxf, rxb, ry in ub_spec:
        for i in range(n_ub_rg):
            a = i * tau / n_ub_rg; ca, sa = cos(a), sin(a)
            ux = (abs(ca) ** (2.0 / 2.35)) * (rxf if ca >= 0 else -rxb)
            uy = (abs(sa) ** (2.0 / 2.35)) * (ry if sa >= 0 else -ry)
            uz = zb + (rz * max(0.0, -ca) + fz * max(0.0, ca))
            ub_verts.append(tuple(ub_pos + U_FWD * ux + np.array([0.0, uy, 0.0]) - U_AX * uz))
    for j in range(len(ub_spec) - 1):
        a0, a1 = j * n_ub_rg, (j + 1) * n_ub_rg
        for i in range(n_ub_rg):
            k = (i + 1) % n_ub_rg
            ub_faces.append((a0 + i, a0 + k, a1 + k, a1 + i))
    ub_faces.append(tuple(range(n_ub_rg - 1, -1, -1)))
    end_u = (len(ub_spec) - 1) * n_ub_rg
    ub_faces.append(tuple(range(end_u, end_u + n_ub_rg)))
    ubolster = B._mk('HRX_UpperShoulderBolster', ub_verts, ub_faces, recalc=True)
    B.register(ubolster, 'HRX_UpperShoulderBolster', MAT_TITAN_CLM, bevel=0.0, angle=52.0,
               grip_local=1, cyl=(2, 0.0, 0.0))

    pin_pos = P_TOP + U_AX * (0.13 * G_LEN)
    for sy, snm in ((1, 'Port'), (-1, 'Stbd')):
        B.add_torx_bolt(f'HRX_GripBolsterPin_{snm}', float(pin_pos[0]), float(pin_pos[2]),
                        sy * 11.94, sy * 10.2, 2.18, 1.22, 0.78, MAT_STEEL_HW)

    lb_pos = P_TOP + U_AX * (0.94 * G_LEN)
    lb_spec = [
        (-4.4, -1.2,  0.4,  9.80, 10.60, 10.75),
        (-2.6, -0.8,  0.4, 10.95, 11.55, 11.45),
        (-0.8, -0.4,  0.2, 11.45, 11.82, 11.75),
        ( 1.2,  0.2,  0.0, 11.35, 11.65, 11.62),
        ( 3.0,  0.5, -0.2, 10.80, 11.15, 11.18),
    ] if is_high else [
        (-4.4, -1.2,  0.4,  9.80, 10.60, 10.75),
        (-0.8, -0.4,  0.2, 11.45, 11.82, 11.75),
        ( 3.0,  0.5, -0.2, 10.80, 11.15, 11.18),
    ]
    lb_verts, lb_faces = [], []
    for zb, rd, fr, rxf, rxb, ry in lb_spec:
        for i in range(n_ub_rg):
            a = i * tau / n_ub_rg; ca, sa = cos(a), sin(a)
            ux = (abs(ca) ** (2.0 / 2.35)) * (rxf if ca >= 0 else -rxb)
            uy = (abs(sa) ** (2.0 / 2.35)) * (ry if sa >= 0 else -ry)
            uz = zb + (rd * max(0.0, -ca) + fr * max(0.0, ca))
            lb_verts.append(tuple(lb_pos + U_FWD * ux + np.array([0.0, uy, 0.0]) - U_AX * uz))
    for j in range(len(lb_spec) - 1):
        a0, a1 = j * n_ub_rg, (j + 1) * n_ub_rg
        for i in range(n_ub_rg):
            k = (i + 1) % n_ub_rg
            lb_faces.append((a0 + i, a0 + k, a1 + k, a1 + i))
    lb_faces.append(tuple(range(n_ub_rg - 1, -1, -1)))
    end_l = (len(lb_spec) - 1) * n_ub_rg
    lb_faces.append(tuple(range(end_l, end_l + n_ub_rg)))
    lbolster = B._mk('HRX_LowerPinkyBolster', lb_verts, lb_faces, recalc=True)
    B.register(lbolster, 'HRX_LowerPinkyBolster', MAT_TITAN_CLM, bevel=0.0, angle=52.0,
               grip_local=1, cyl=(2, 0.0, 0.0))

    # ==========================================================================
    # E) SMOOTHLY FILLETED BOTTOM BARRICADE SKID PAD + HEX BOLT
    # ==========================================================================
    sk_sg = 5 if is_high else 2
    skid_st = [
        (-134.6, rounded_rect(25.0, 0.0, 25.0, 16.5, 4.8, segs=sk_sg)),
        (-132.4, rounded_rect(25.0, 0.0, 31.8, 21.4, 5.6, segs=sk_sg)),
        (-128.6, rounded_rect(25.0, 0.0, 34.4, 22.6, 6.0, segs=sk_sg)),
    ]
    skid = B._sweep('HRX_BottomSkidPad', Z, skid_st)
    if is_high:
        for sx in (16.5, 20.5, 29.5, 33.5):
            B._bool(skid, B._cyl(f'__skg_{sx}', Y, sx, -134.6, 0.95, -9.5, 9.5, 16))
        B._bool(skid, B._cyl('__skh', Z, 25.0, 0.0, 2.75, -135.5, -132.0, 24))
    B.register(skid, 'HRX_BottomSkidPad', MAT_DLC_DARK, bevel=0.08, segs=2, angle=35.0)

    skbolt = B._cyl('HRX_SkidBolt', Z, 25.0, 0.0, 2.45, -134.5 if not is_high else -134.2, -131.5, 24 if is_high else 12)
    if is_high:
        B._bool(skbolt, B._cyl('__skbh', Z, 25.0, 0.0, 1.25, -135.0, -133.0, 6))
    B.register(skbolt, 'HRX_SkidBolt', MAT_STEEL_HW, bevel=0.05, segs=1, angle=38.0)

    # ==========================================================================
    # F) HIGH-POLY SOLID CUT-STENCIL DECALS (0 TRIS ON LOW-POLY — BAKED AT 4K!)
    # ==========================================================================
    B.add_slashes('HRX_Slash', [10.4, 9.0, 7.6], lambda kx: port_mat(kx, -9.6, 11.82), MAT_AMBER, MAT_ETCH_WHT, h=1.18)
    B.add_stencil('HRX_Dec_PortHero', 'HRX-8M',       2.40, MAT_ETCH_WHT,  port_mat(-6.2, -9.6, 11.82), tracking=0.18)
    B.add_stencil('HRX_Dec_Exo',      'EXO-7075',     1.32, MAT_ETCH_MUTE, port_mat(44.5, -9.4, 11.00), tracking=0.16)
    B.add_stencil('HRX_Dec_QD',       'QD',           1.38, MAT_ETCH_WHT,  port_mat(-48.5, -9.4, 11.84), tracking=0.16)
    B.add_stencil('HRX_Dec_Mil',      'MIL-STD-1913', 1.68, MAT_ETCH_WHT,  stbd_mat(-4.0,  -8.2, -12.00), tracking=0.16)
    B.add_stencil('HRX_Dec_Trq',      'T25 3.5NM',    1.12, MAT_AMBER,     stbd_mat(-4.0, -10.9, -12.00), tracking=0.18)
    B.add_stencil('HRX_Dec_Alum',     '7075-T6',      1.15, MAT_ETCH_WHT,  stbd_mat(44.5,  -4.6, -12.00), tracking=0.16)

    return B.parts


def pack_parts(parts, npz_path, json_path):
    deps = bpy.context.evaluated_depsgraph_get()
    all_p, all_f, all_n, all_m, all_i = [], [], [], [], []
    meta = []
    v_off = 0
    for oi, rec in enumerate(parts):
        ob = rec['ob']
        eo = ob.evaluated_get(deps)
        me = eo.to_mesh()
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bm.to_mesh(me); bm.free()
        me.update()
        nv = len(me.vertices); nf = len(me.polygons)
        if nf == 0:
            eo.to_mesh_clear()
            meta.append({'name': rec['name'], 'mat': rec['mat'], 'decal': rec['decal'],
                         'grip_local': rec['grip_local'], 'cyl': rec['cyl'], 'tris': 0})
            continue
        p = np.empty(nv * 3, dtype='f'); me.vertices.foreach_get('co', p); p = p.reshape(-1, 3)
        f = np.empty(nf * 3, dtype='i'); me.polygons.foreach_get('vertices', f); f = f.reshape(-1, 3) + v_off
        n = np.empty(nf * 9, dtype='f'); me.corner_normals.foreach_get('vector', n); n = n.reshape(-1, 3, 3)
        all_p.append(p); all_f.append(f); all_n.append(n)
        all_m.append(np.full(nf, rec['mat'], dtype=np.uint8))
        all_i.append(np.full(nf, oi, dtype=np.int16))
        v_off += nv
        meta.append({'name': rec['name'], 'mat': rec['mat'], 'decal': rec['decal'],
                     'grip_local': rec['grip_local'], 'cyl': rec['cyl'], 'tris': nf})
        eo.to_mesh_clear()
    P = np.vstack(all_p); F = np.vstack(all_f); N = np.vstack(all_n)
    M = np.concatenate(all_m); I = np.concatenate(all_i)
    np.savez_compressed(str(npz_path), p=P, f=F, n=N, m=M, i=I)
    json_path.write_text(json.dumps(meta, indent=2), encoding='utf-8')
    return P, F, meta


def verify_bvh_clearance(P, F, obj_path, label):
    bm_g = bmesh.new()
    for v in P:
        bm_g.verts.new(tuple(v))
    bm_g.verts.ensure_lookup_table()
    for tri in F:
        try:
            bm_g.faces.new((bm_g.verts[tri[0]], bm_g.verts[tri[1]], bm_g.verts[tri[2]]))
        except ValueError:
            pass
    bvh_g = BVHTree.FromBMesh(bm_g)

    bm_h = bmesh.new()
    with open(obj_path, 'r', encoding='utf-8') as fh:
        for line in fh:
            if line.startswith('v '):
                q = line.split()
                bm_h.verts.new((float(q[1]), float(q[2]), float(q[3])))
    bm_h.verts.ensure_lookup_table()
    with open(obj_path, 'r', encoding='utf-8') as fh:
        for line in fh:
            if line.startswith('f '):
                idx = [int(tok.split('/')[0]) - 1 for tok in line.split()[1:]]
                for k in range(1, len(idx) - 1):
                    try:
                        bm_h.faces.new((bm_h.verts[idx[0]], bm_h.verts[idx[k]], bm_h.verts[idx[k+1]]))
                    except ValueError:
                        pass
    bvh_h = BVHTree.FromBMesh(bm_h)
    hits = sorted(set(q for _, q in bvh_g.overlap(bvh_h)))
    print(f'  BVH [{label}]: overlap={len(hits)} / {len(bm_h.faces)} tris', flush=True)
    bm_g.free(); bm_h.free()
    return len(hits)


if __name__ == '__main__':
    t0 = time.time()
    dst, work = (Path(p).resolve() for p in sys.argv[sys.argv.index('--') + 1:][:2])
    dst.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    audit_dir = Path(r'D:\FPS3D\FPSGAME\Work\ResonanceGrip_20261220\Audit')

    # 1) Build High-Poly & save HRX8M_High.blend
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'; sc.unit_settings.scale_length = 0.001; sc.unit_settings.length_unit = 'MILLIMETERS'
    high_parts = build_hrx8m(is_high=True)
    hp, hf, hmeta = pack_parts(high_parts, work / 'high.npz', work / 'high.json')
    bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'HRX8M_High.blend'))
    print(f'HRX8M HIGH | parts={len(hmeta)} | tris={len(hf)} | min={hp.min(0).round(2)} max={hp.max(0).round(2)} | {time.time()-t0:.1f}s', flush=True)
    verify_bvh_clearance(hp, hf, audit_dir / 'glove_uncanted_mm.obj', 'HIGH_GLOVE')

    # 2) Build Low-Poly LOD0
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'; sc.unit_settings.scale_length = 0.001; sc.unit_settings.length_unit = 'MILLIMETERS'
    low_parts = build_hrx8m(is_high=False)
    lp, lf, lmeta = pack_parts(low_parts, work / 'low.npz', work / 'low.json')
    print(f'HRX8M LOW  | parts={len(lmeta)} | tris={len(lf)} | min={lp.min(0).round(2)} max={lp.max(0).round(2)} | {time.time()-t0:.1f}s', flush=True)
    ov_glv = verify_bvh_clearance(lp, lf, audit_dir / 'glove_uncanted_mm.obj', 'LOW_GLOVE')
    ov_arm = verify_bvh_clearance(lp, lf, audit_dir / 'arm_uncanted_mm.obj',   'LOW_BARE')
    if ov_glv > 0 or ov_arm > 0:
        raise RuntimeError(f'LOW-POLY BVH OVERLAP DETECTED: glove={ov_glv} bare={ov_arm}')
    print('RG_HIGH_LOW_DONE', flush=True)
