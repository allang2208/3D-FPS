"""Vertical Foregrips Model R2 | Step 1: High-Poly & Clean Game-Ready Low-Poly LOD0 CAD Authoring.
Two independent 1-draw-call 4K PBR assets (millimeters, scale_length=0.001, +X forward, +Y shooter-left, +Z up):
  Slot 0 : VGR-90S (`vertical_foregrip`, 36.00 x 32.76 x 103.30 mm) — Heavy Straight-Tube QD Mil-Spec Grip
  Slot 1 : SVF-4K  (`tactical_vertical_foregrip`, 50.80 x 30.48 x 107.75 mm) — Pinched-Neck Quick-ADS Tactical Grip

Outputs:
  - <work>/high.npz, high.json
  - <work>/low.npz,  low.json
  - <dst>/VerticalGrips_High.blend
"""
from math import cos, pi, radians, sin, tau
from pathlib import Path
import json, sys, time
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sup_tools = Path(__file__).resolve().parents[2] / 'Suppressors_20261220'
sys.path.insert(0, str(sup_tools))
from industrial_font import layout_word

X, Y, Z = 0, 1, 2

# Material IDs (1..15) — synced 1:1 with vg_bake.py PALETTE
MAT_ALUM_MAIN    = 1   # Matte charcoal anodized 7075-T6 aluminum
MAT_ALUM_PARK    = 2   # Parkerized ordnance grey-charcoal aluminum/steel
MAT_ALUM_GUNM    = 3   # Satin anodized gunmetal
MAT_TITAN_CLM    = 4   # Bright satin titanium-gunmetal CNC billet clamp (SVF-4K)
MAT_DLC_DARK     = 5   # Deep dark DLC coating (plaques, recoil lugs, lower traction grooves)
MAT_BRONZE       = 6   # Satin ordnance bronze collar, QD latch & cap detent (VGR-90S)
MAT_POLY_NYLON   = 7   # Glass-filled matte Nylon-66 polymer chassis (SVF-4K)
MAT_POLY_PEAK    = 8   # Satin polymer / rubber overmold grip crowns (waffle & micro-diamond)
MAT_POLY_VALLEY  = 9   # Deep darker matte polymer / rubber grip valleys (assigned via dh in baker)
MAT_STEEL_HW     = 10  # Machined stainless steel hardware (QD pivot, star-nut, Torx bolts, hex nuts, pins)
MAT_ORING        = 11  # Matte black EPDM waterproof O-ring seal
MAT_AMBER        = 12  # Amber-gold lead slash (VGR-90S)
MAT_CRIMSON      = 13  # Crimson lead slash & neck witness bar (SVF-4K)
MAT_ETCH_WHT     = 14  # Razor-white laser cut-stencil
MAT_ETCH_MUTE    = 15  # Muted technical laser etch
MAT_ADAP_VGR     = 16  # Reserved top 256px strip for VGR-90S dark parkerized CNC handguard adapters
MAT_ADAP_SVF     = 17  # Reserved top 256px strip for SVF-4K dark gunmetal CNC handguard adapters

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
        if (not cap_ends) and axis == Z:
            stations = sorted(stations, key=lambda s: s[0])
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
        return self._mk(name, verts, faces, recalc=cap_ends or axis != Z)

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

    def _finish(self, ob, bevel=0.12, segs=3, angle=28.0, low_bevel=True):
        for p in ob.data.polygons:
            p.use_smooth = True
        bpy.context.view_layer.objects.active = ob
        if bevel > 0.0 and (self.is_high or low_bevel):
            use_segs = segs if self.is_high else 1
            use_w = bevel if self.is_high else bevel * 0.85
            if use_w >= 0.045 or self.is_high:
                m = ob.modifiers.new('Bevel', 'BEVEL')
                m.width = use_w; m.segments = use_segs
                m.limit_method = 'ANGLE'; m.angle_limit = radians(angle)
                m.harden_normals = False
                bpy.ops.object.modifier_apply(modifier=m.name)
        w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
        w.keep_sharp = True; w.weight = 100
        bpy.ops.object.modifier_apply(modifier=w.name)
        return ob

    def reg(self, ob, name, slot, mat_id, decal=0, cyl=None, bevel=0.0, segs=3, angle=28.0, flat=False, low_bevel=True):
        if bevel >= 0.0 and decal == 0 and not flat:
            self._finish(ob, bevel, segs, angle, low_bevel=low_bevel)
        elif flat:
            for p in ob.data.polygons:
                p.use_smooth = False
        ob.name = name
        self.parts.append((ob, {'name': name, 'slot': slot, 'mat': mat_id, 'decal': decal, 'cyl': cyl}))
        return ob

    def add_stencil_decal(self, name, text, height, slot, mat_id, mat4, depth=0.09, tracking=0.16):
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
        for p in ob.data.polygons:
            p.use_smooth = False
        return self.reg(ob, name, slot, mat_id, decal=1, bevel=-1.0)

    def add_slashes(self, prefix, xs, slot, mat4_fn, mat_lead, mat_rest, h=0.92):
        if not self.is_high:
            return
        for k, kx in enumerate(xs):
            pts = [(-0.22, -h), (0.24, -h), (0.74, h), (0.28, h)]
            cu = bpy.data.curves.new(f'{prefix}_{k}', 'CURVE')
            cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.extrude = 0.05
            sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
            for idx, (px, py) in enumerate(pts): sp.points[idx].co = (px, py, 0.0, 1.0)
            sp.use_cyclic_u = True
            ob = bpy.data.objects.new(f'{prefix}_{k}', cu); bpy.context.scene.collection.objects.link(ob)
            ob.matrix_world = mat4_fn(kx)
            bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = ob; ob.select_set(True)
            bpy.ops.object.convert(target='MESH'); ob.select_set(False)
            self.reg(ob, f'{prefix}_{k}', slot, mat_lead if k == 0 else mat_rest, decal=1, bevel=-1.0, flat=True)

    # ==========================================================================
    # SLOT 0: VGR-90S (`vertical_foregrip` · 垂直握把)
    # ==========================================================================
    def build_vgr90s(self):
        H = self.is_high
        S = 0
        n_cyl = 48 if H else 28
        n_sml = 32 if H else 18

        def r_vg(z):
            zs = np.array([-93.0, -84.0, -76.0, -68.0, -60.0, -52.0, -44.0, -36.0, -28.0, -18.0])
            rr = np.array([ 13.30, 13.68, 13.68, 13.58, 13.65, 13.08, 12.68, 12.05, 11.22, 11.22])
            return float(np.interp(z, zs, rr))

        # A) Heavy Mil-Spec Picatinny Saddle & Floating Clamp Jaw
        saddle_prof = [
            (-15.8, -15.4), (-14.2, -15.8), (14.4, -15.8), (15.8, -14.2),
            ( 15.8,   0.0), ( 14.9,   0.7), (11.1,   0.7), (10.5,  -1.8),
            ( 12.1,  -3.6), ( 10.6,  -5.6), (10.6,  -6.5), (-8.2,  -6.5),
            ( -8.2, -15.4),
        ]
        saddle = self._extr('VGR_RailSaddle', X, saddle_prof, -18.0, 18.0)
        for sx in (-1, 1):
            self._bool(saddle, self._slab(f'__vgc_{sx}', Y, sx * 18.2, -15.8, 3.4, 3.4, 0.2, -18.0, 18.0))
        self._bool(saddle, self._slab('__vg_np', Y, 0.0, -3.5, 31.2, 4.6, 0.65, 14.95, 18.0))
        self._bool(saddle, self._slab('__vg_qdp', Y, -2.5, -11.0, 26.5, 5.4, 1.0, 13.5, 18.0))
        self._bool(saddle, self._cyl('__vg_piv', Y, 11.2, -11.0, 3.4, -18.0, 18.0, 20 if H else 12))
        self._bool(saddle, self._cyl('__vg_piv2', Y, -10.5, -11.0, 2.8, -18.0, 18.0, 16 if H else 10))
        self.reg(saddle, 'VGR_RailSaddle', S, MAT_ALUM_PARK, bevel=0.14, segs=3)

        pplate = self._slab('VGR_PortPlate', Y, 0.0, -3.5, 30.2, 3.9, 0.5, 14.90, 15.65)
        self.reg(pplate, 'VGR_PortPlate', S, MAT_DLC_DARK, bevel=0.06, segs=2, low_bevel=False)

        jaw_prof = [
            (-16.2, -14.2), (-15.2, -15.4), (-8.5, -15.4), (-8.5, -6.5),
            (-10.6,  -6.5), (-10.6,  -5.6), (-12.1, -3.6), (-10.5, -1.8),
            (-11.1,   0.7), (-15.2,   0.7), (-16.2,  0.0),
        ]
        jaw = self._extr('VGR_ClampJaw', X, jaw_prof, -17.8, 17.8)
        self._bool(jaw, self._cyl('__vg_j1', Y,  11.2, -11.0, 4.4, -18.0, -13.4, 24 if H else 14))
        self._bool(jaw, self._cyl('__vg_j2', Y, -10.5, -11.0, 3.8, -18.0, -13.6, 20 if H else 12))
        self._bool(jaw, self._slab('__vg_jplq', Y, 0.0, -3.5, 29.0, 4.0, 0.6, -18.0, -15.65))
        self.reg(jaw, 'VGR_ClampJaw', S, MAT_ALUM_GUNM, bevel=0.12, segs=3)

        lug = self._slab('VGR_RecoilLug', Z, 0.0, 0.0, 4.8, 21.0, 0.35, -6.7, -2.5)
        self.reg(lug, 'VGR_RecoilLug', S, MAT_DLC_DARK, bevel=0.08, segs=2, low_bevel=False)

        # QD Pivot, Cam Throw Lever & Bronze Latch
        qd_piv = self._cyl('VGR_QDPivot', Y, 11.2, -11.0, 3.8, 13.0, 16.40, 24 if H else 16)
        self._bool(qd_piv, self._cyl('__qd_hx', Y, 11.2, -11.0, 1.8, 15.2, 17.0, 6))
        self.reg(qd_piv, 'VGR_QDPivot', S, MAT_STEEL_HW, bevel=0.07, segs=2, low_bevel=False)

        lev_pts = [(11.2, -13.2), (-14.5, -13.5), (-16.2, -12.4), (-16.2, -9.6), (-14.5, -8.5), (11.2, -8.8)]
        lever = self._extr('VGR_QDLever', Y, lev_pts, 13.6, 16.35)
        for rx in (-13.6, -11.8, -10.0):
            self._bool(lever, self._slab(f'__qds_{rx}', Y, rx, -11.0, 0.85, 4.6, 0.15 if H else 0.0, 15.6, 17.0))
        self.reg(lever, 'VGR_QDLever', S, MAT_ALUM_GUNM, bevel=0.10, segs=2, low_bevel=False)

        latch = self._slab('VGR_QDLatch', Y, -2.0, -11.0, 5.2, 2.8, 0.45, 15.6, 16.48)
        self.reg(latch, 'VGR_QDLatch', S, MAT_BRONZE, bevel=0.05, segs=2, low_bevel=False)

        sn_pts = [((4.10 if i % 2 == 0 else 3.35) * cos(i * tau / 16.0) + 11.2,
                   (4.10 if i % 2 == 0 else 3.35) * sin(i * tau / 16.0) - 11.0) for i in range(16)]
        starnut = self._extr('VGR_StarNut', Y, sn_pts, -16.25, -13.5)
        self._bool(starnut, self._cyl('__sn_c', Y, 11.2, -11.0, 1.65, -17.0, -15.0, 14 if H else 10))
        self.reg(starnut, 'VGR_StarNut', S, MAT_STEEL_HW, bevel=0.06, segs=2, low_bevel=False)

        sbolt = self._cyl('VGR_StbdBolt', Y, -10.5, -11.0, 3.55, -16.0, -13.6, 20 if H else 14)
        self._bool(sbolt, self._cyl('__sb_h', Y, -10.5, -11.0, 1.85, -16.6, -14.8, 6))
        self.reg(sbolt, 'VGR_StbdBolt', S, MAT_STEEL_HW, bevel=0.06, segs=2, low_bevel=False)

        # B) Octagonal Turret Neck & Ordnance Bronze Collar Ring (closed manifold solids for Exact Boolean!)
        oct8 = circle_pts(0, 0, 11.20, 8, pi / 8.0)
        oct16 = []
        for i in range(8):
            a, b = oct8[i], oct8[(i + 1) % 8]
            oct16.extend([a, ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5)])
        neck = self._sweep('VGR_NeckTurret', Z, [
            (-28.0, circle_pts(0, 0, 11.15, 16, pi / 8.0)),
            (-26.8, oct16), (-17.5, oct16),
            (-15.2, circle_pts(0, 0, 11.30, 16, pi / 8.0)),
        ], cap_ends=True)
        for k in range(4):
            a = k * tau / 4.0 + pi / 4.0
            self._bool(neck, self._cyl(f'__vnf_{k}', Z, 11.9 * cos(a), 11.9 * sin(a), 1.65, -26.2, -18.0, 12 if H else 8))
        self.reg(neck, 'VGR_NeckTurret', S, MAT_ALUM_PARK, cyl=[Z, 0.0, 0.0], bevel=0.09, segs=2, low_bevel=False)

        n_br = 36 if H else 24
        b_ring = self._sweep('VGR_BronzeCollar', Z, [
            (-33.6, circle_pts(0, 0, 11.35, n_br)),
            (-32.8, circle_pts(0, 0, 11.75, n_br)),
            (-28.6, circle_pts(0, 0, 11.55, n_br)),
            (-27.8, circle_pts(0, 0, 11.15, n_br)),
        ], cap_ends=True)
        if H:
            for k in range(12):
                a = k * tau / 12.0
                self._bool(b_ring, self._cyl(f'__brn_{k}', Z, 12.25 * cos(a), 12.25 * sin(a), 0.72, -33.8, -27.5, 10))
        self.reg(b_ring, 'VGR_BronzeCollar', S, MAT_BRONZE, cyl=[Z, 0.0, 0.0], bevel=0.06, segs=2, low_bevel=False)

        # C) Inner Core, Front/Rear Billet Guard Spines, 3D Waffle Rubber Sleeve (Baked!), 4 Ordnance Rings
        core_zs = [-90.5, -80.0, -66.0, -52.0, -40.0, -33.0]
        core = self._sweep('VGR_AlumCore', Z, [(z, circle_pts(0, 0, r_vg(z) - 0.65, 32 if H else 20)) for z in core_zs], cap_ends=True)
        self.reg(core, 'VGR_AlumCore', S, MAT_ALUM_PARK, cyl=[Z, 0.0, 0.0], bevel=0.05, segs=1, low_bevel=False)

        for sx, tag, mat_use in ((1, 'Front', MAT_ALUM_GUNM), (-1, 'Rear', MAT_ALUM_PARK)):
            rst = []
            for z in (-33.5, -36.0, -44.0, -54.0, -62.0, -72.0, -82.0, -87.5):
                rr = r_vg(z)
                hw = 3.5 if sx > 0 else 3.1
                x0, x1 = sorted((sx * (rr - 2.3), sx * rr))
                rst.append((z, [(x0, -hw), (x1, -hw * 0.74), (x1, hw * 0.74), (x0, hw)]))
            rib = self._sweep(f'VGR_Spine_{tag}', Z, rst)
            for zn in range(-38, -86, -5):
                self._bool(rib, self._slab(f'__vsp_{tag}_{zn}', Z, sx * (r_vg(zn) + 0.15), 0.0, 2.2, 8.8, 0.25 if H else 0.0, zn - 0.9, zn + 0.9))
            self.reg(rib, f'VGR_Spine_{tag}', S, mat_use, bevel=0.07, segs=2, low_bevel=False)

        # HIGH: True 3D Military Waffle + Pressure-Switch Channels (~10K tris)
        # LOW:  Smooth contoured open cylinder (32 x 6 = 384 tris!) receiving full 4K normal/AO/valley bake!
        z0, z1 = -66.5, -33.8
        L = z1 - z0
        if H:
            n_c, n_z = 20, 7
            nc, nz = n_c * 5, n_z * 5
            verts = []
            for j in range(nz + 1):
                t = j / nz; z = z0 + t * L; rb = r_vg(z)
                ez = min(1.0, min(t, 1.0 - t) / 0.06)
                for i in range(nc):
                    th = i * tau / nc
                    erib = float(np.clip((abs(sin(th)) - 0.26) / 0.12, 0.0, 1.0))
                    in_ch = float(np.clip((abs(cos(th)) - 0.14) / 0.10, 0.0, 1.0))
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
            waffle = self._mk('VGR_WafflePolymer', verts, faces, recalc=False)
            self.reg(waffle, 'VGR_WafflePolymer', S, MAT_POLY_PEAK, cyl=[Z, 0.0, 0.0], bevel=-1.0, flat=True)
        else:
            w_st = [(z, circle_pts(0, 0, r_vg(z) - 0.22, 32)) for z in np.linspace(z0, z1, 7)]
            waffle = self._sweep('VGR_WafflePolymer', Z, w_st, cap_ends=True)
            self.reg(waffle, 'VGR_WafflePolymer', S, MAT_POLY_PEAK, cyl=[Z, 0.0, 0.0], bevel=0.0, segs=1, low_bevel=False)

        rpts = [(-88.0, r_vg(-88.0) - 0.68)]
        for k in range(4):
            za = -86.8 + k * 5.0
            rm = r_vg(za + 2.0) - 0.18
            rpts.extend([(za, rm - 0.85), (za + 0.55, rm), (za + 3.25, rm), (za + 3.80, rm - 0.85)])
        rpts.append((-66.0, r_vg(-66.0) - 0.68))
        rings = self._sweep('VGR_LowerRings', Z, [(z, circle_pts(0, 0, r, n_cyl)) for z, r in rpts], cap_ends=True)
        for sy in (-1, 1):
            self._bool(rings, self._slab(f'__vrf_{sy}', Y, 0.0, -76.8, 5.2, 23.0, 0.8 if H else 0.0, sy * 12.3, sy * 16.0))
        self.reg(rings, 'VGR_LowerRings', S, MAT_DLC_DARK, cyl=[Z, 0.0, 0.0], bevel=0.07, segs=2, low_bevel=False)

        # D) Flared Base Collar, Lanyard Pin, EPDM O-Ring & 12-Flute CR123 Cap
        bfl = self._sweep('VGR_BaseCollar', Z, [
            (-93.8, circle_pts(0, 0, 11.20, n_cyl)),
            (-92.2, circle_pts(0, 0, 13.35, n_cyl)),
            (-88.8, circle_pts(0, 0, 13.45, n_cyl)),
            (-87.8, circle_pts(0, 0, 12.70, n_cyl)),
        ])
        for k in range(6):
            a = k * tau / 6.0 + pi / 6.0
            self._bool(bfl, self._cyl(f'__vbc_{k}', Z, 14.3 * cos(a), 14.3 * sin(a), 1.9, -94.5, -87.0, 14 if H else 10))
        self.reg(bfl, 'VGR_BaseCollar', S, MAT_ALUM_GUNM, cyl=[Z, 0.0, 0.0], bevel=0.08, segs=2, low_bevel=False)

        lpin = self._cyl('VGR_LanyardPin', X, 0.0, -90.5, 1.45, -13.15, 13.15, 16 if H else 10)
        self.reg(lpin, 'VGR_LanyardPin', S, MAT_STEEL_HW, bevel=0.05, segs=2, low_bevel=False)

        oring = self._sweep('VGR_ORing', Z, [
            (-94.3, circle_pts(0, 0, 9.7, n_sml)),
            (-93.8, circle_pts(0, 0, 10.45, n_sml)),
            (-93.3, circle_pts(0, 0, 9.7, n_sml)),
        ], cap_ends=True)
        self.reg(oring, 'VGR_ORing', S, MAT_ORING, cyl=[Z, 0.0, 0.0], bevel=0.0, segs=1, low_bevel=False)

        nf = 24
        cpts = [((10.05 if i % 2 == 0 else 9.15) * cos(i * tau / nf),
                 (10.05 if i % 2 == 0 else 9.15) * sin(i * tau / nf)) for i in range(nf)]
        cap = self._sweep('VGR_BatteryCap', Z, [
            (-102.6, circle_pts(0, 0, 8.70, nf)),
            (-101.0, cpts), (-95.0, cpts),
            ( -94.2, circle_pts(0, 0, 9.55, nf)),
        ])
        self._bool(cap, self._cyl('__vcap_r', Z, 0.0, 0.0, 7.1, -104.0, -101.8, 28 if H else 18))
        self._bool(cap, self._slab('__vcap_s', Z, 0.0, 0.0, 11.2, 2.3, 0.45 if H else 0.0, -104.0, -100.0))
        self.reg(cap, 'VGR_BatteryCap', S, MAT_ALUM_PARK, cyl=[Z, 0.0, 0.0], bevel=0.08, segs=2, low_bevel=False)

        cstud = self._cyl('VGR_CapDetent', Z, 0.0, 0.0, 2.1, -100.5, -99.2, 18 if H else 10)
        self.reg(cstud, 'VGR_CapDetent', S, MAT_BRONZE, bevel=0.05, segs=1, low_bevel=False)

        # E) High-Poly Solid Cut-Stencil Decals (0 tris on Low-Poly!)
        self.add_slashes('VGR_Slash', [11.2, 10.05, 8.90], S, lambda kx: port_mat(kx, -3.5, 15.68), MAT_AMBER, MAT_ETCH_WHT, h=0.90)
        self.add_stencil_decal('VGR_Dec_PortHero', 'VGR-90S',      1.80, S, MAT_ETCH_WHT,  port_mat(-2.2, -3.5, 15.68), tracking=0.18)
        self.add_stencil_decal('VGR_Dec_QD',       'QD',           1.15, S, MAT_ETCH_WHT,  port_mat( 4.0, -11.0, 16.38), tracking=0.16)
        self.add_stencil_decal('VGR_Dec_Mil',      'MIL-STD-1913', 1.28, S, MAT_ETCH_WHT,  stbd_mat( 0.0, -3.5, -15.68), tracking=0.15)
        self.add_stencil_decal('VGR_Dec_Spec',     'HD-7075',      1.05, S, MAT_ETCH_MUTE, stbd_mat( 0.0, -11.0, -16.23), tracking=0.14)

    # ==========================================================================
    # SLOT 1: SVF-4K (`tactical_vertical_foregrip` · 战术垂直握把)
    # ==========================================================================
    def build_svf4k(self):
        H = self.is_high
        S = 1
        n_ov = 48 if H else 28

        def oval_env(z):
            zs  = np.array([-103.2, -96.0, -84.0, -72.0, -60.0, -48.0, -36.0, -28.0, -20.0, -14.0])
            rxs = np.array([ 19.70, 19.85, 19.75, 19.45, 19.05, 18.75, 17.75, 16.20, 20.60, 23.60])
            rys = np.array([ 11.75, 11.65, 11.45, 11.30, 11.15, 10.95, 10.45,  9.95, 11.55, 13.80])
            cxs = np.array([  0.00,  0.15,  0.22,  0.25,  0.28,  0.22,  0.10,  0.00,  0.00,  0.00])
            return float(np.interp(z, zs, rxs)), float(np.interp(z, zs, rys)), float(np.interp(z, zs, cxs))

        # A) 51.4 mm Satin Titanium-Gunmetal Rail Clamp & Charcoal Jaw
        clamp_prof = [
            (-14.4, -13.6), (-13.2, -14.2), (13.4, -14.2), (14.5, -13.2),
            ( 14.5,  -5.5), ( 15.2,  -4.4), (15.2,   2.8), (13.6,   4.35),
            ( 11.0,   4.35),( 10.5,   2.0), (12.0,   0.0), (10.6,  -2.2),
            ( 10.6,  -4.0), ( -7.8,  -4.0), (-7.8, -13.6),
        ]
        clamp = self._extr('SVF_ClampMain', X, clamp_prof, -25.4, 25.4)
        for sx in (-1, 1):
            self._bool(clamp, self._slab(f'__svc2_{sx}', Y, sx * 25.8, -14.2, 4.6, 4.6, 0.2, -18.0, 18.0))
        for bx in (-18.6, 18.6):
            self._bool(clamp, self._cyl(f'__svbh2_{bx}', Y, bx, -9.2, 2.9, -17.0, 17.0, 20 if H else 12))
            self._bool(clamp, self._cyl(f'__svnh2_{bx}', Y, bx, -9.2, 3.8, 12.3, 17.0, 6))
        self._bool(clamp, self._slab('__sv_pnp2', Y, 0.0, -9.2, 26.8, 5.2, 0.8, 13.7, 17.0))
        self._bool(clamp, self._slab('__sv_ear2', Y, 0.0, -0.4, 41.0, 2.4, 0.5, 14.4, 17.0))
        self.reg(clamp, 'SVF_ClampMain', S, MAT_TITAN_CLM, bevel=0.13, segs=3)

        pplate = self._slab('SVF_PortPlate', Y, 0.0, -9.2, 25.8, 4.4, 0.65, 13.65, 14.42)
        self.reg(pplate, 'SVF_PortPlate', S, MAT_DLC_DARK, bevel=0.06, segs=2, low_bevel=False)

        jaw_prof = [
            (-14.5, -13.0), (-13.5, -14.2), (-8.1, -14.2), (-8.1, -4.0),
            (-10.6,  -4.0), (-10.6,  -2.2), (-12.0,  0.0), (-10.5,  2.0),
            (-11.0,   4.35),(-13.6,   4.35),(-15.2,  2.8), (-15.2, -4.4),
            (-14.5,  -5.5),
        ]
        jaw = self._extr('SVF_ClampJaw', X, jaw_prof, -25.2, 25.2)
        for sx in (-1, 1):
            self._bool(jaw, self._slab(f'__svjc_{sx}', Y, sx * 25.6, -14.2, 4.4, 4.4, 0.2, -18.0, -7.0))
        for bx in (-18.6, 18.6):
            self._bool(jaw, self._cyl(f'__svjcb_{bx}', Y, bx, -9.2, 4.15, -17.0, -12.0, 24 if H else 14))
            self._bool(jaw, self._cyl(f'__svjbh_{bx}', Y, bx, -9.2, 2.65, -17.0,  -6.0, 16 if H else 10))
        for rx in (-6.0, -2.0, 2.0, 6.0):
            self._bool(jaw, self._slab(f'__svjr_{rx}', Y, rx, -8.4, 1.5, 4.6, 0.35 if H else 0.0, -17.0, -13.75))
        self.reg(jaw, 'SVF_ClampJaw', S, MAT_ALUM_MAIN, bevel=0.12, segs=3)

        lug = self._slab('SVF_RecoilLug', Z, 0.0, 0.0, 5.0, 21.0, 0.35, -4.2, 0.2)
        self.reg(lug, 'SVF_RecoilLug', S, MAT_DLC_DARK, bevel=0.08, segs=2, low_bevel=False)

        # Twin Stainless Torx T25 Cross-Bolts (High: true 6-lobe star; Low: clean flat face for distortion-free 4K bake!)
        for idx, bx in enumerate((-18.6, 18.6)):
            bolt = self._cyl(f'SVF_TorxBolt_{idx}', Y, bx, -9.2, 3.80, -14.45, -12.0, 26 if H else 16)
            if H:
                star = [((bx + (2.05 if k % 2 == 0 else 1.32) * cos(k * tau / 12.0)),
                         (-9.2 + (2.05 if k % 2 == 0 else 1.32) * sin(k * tau / 12.0))) for k in range(12)]
                self._bool(bolt, self._extr(f'__svst_{idx}', Y, star, -15.2, -13.2))
            self.reg(bolt, f'SVF_TorxBolt_{idx}', S, MAT_STEEL_HW, bevel=0.06, segs=2, low_bevel=False)

            nut = self._cyl(f'SVF_HexNut_{idx}', Y, bx, -9.2, 3.55, 12.2, 14.35, 6)
            self._bool(nut, self._cyl(f'__svnhc_{idx}', Y, bx, -9.2, 1.75, 13.2, 15.0, 14 if H else 10))
            self.reg(nut, f'SVF_HexNut_{idx}', S, MAT_STEEL_HW, bevel=0.07, segs=2, low_bevel=False)

        # B) Pinched-Neck Metal Reinforcement Collar + Crimson Bar + Stainless Lock Pin
        n_st = []
        for z in (-13.8, -16.2, -19.5, -23.0, -26.2):
            rx, ry, cx = oval_env(z)
            n_st.append((z, superellipse_pts(cx, 0.0, rx - 0.15, ry - 0.10, n_ov, p=2.8 if z > -18 else 2.3)))
        neck_sh = self._sweep('SVF_NeckBridge', Z, n_st, cap_ends=False)
        for sy in (-1, 1):
            self._bool(neck_sh, self._slab(f'__svnp_{sy}', Y, 0.0, -19.0, 24.0, 4.6, 1.1, sy * 10.6, sy * 15.0))
        self.reg(neck_sh, 'SVF_NeckBridge', S, MAT_ALUM_GUNM, cyl=[Z, 0.0, 0.0], bevel=0.09, segs=2, low_bevel=False)

        cpip = self._slab('SVF_CrimsonIndex', Y, 0.0, -19.0, 10.5, 1.45, 0.25, 10.55, 11.45)
        self.reg(cpip, 'SVF_CrimsonIndex', S, MAT_CRIMSON, bevel=0.04, segs=1, low_bevel=False)

        npin = self._cyl('SVF_NeckPin', Y, 0.0, -25.2, 1.85, -10.2, 10.2, 16 if H else 10)
        self.reg(npin, 'SVF_NeckPin', S, MAT_STEEL_HW, bevel=0.05, segs=2, low_bevel=False)

        # C) Pinched-Neck Oval Matte Nylon-66 Body + Baked 3D Micro-Diamond Flank Panels!
        body_zs = [-96.8, -92.0, -82.0, -70.0, -58.0, -46.0, -36.0, -30.5, -27.5, -24.8]
        body_st = [(z, superellipse_pts(oval_env(z)[2], 0.0, oval_env(z)[0] - 0.10, oval_env(z)[1] - 0.05, n_ov, p=2.35)) for z in body_zs]
        body = self._sweep('SVF_PolymerBody', Z, body_st, cap_ends=False)
        for sy in (-1, 1):
            self._bool(body, self._slab(f'__svfp_{sy}', Y, 0.2, -64.0, 21.5, 52.0, 1.8, sy * 9.85, sy * 14.0))
        for sx in (-1, 1):
            for zn in range(-36, -93, -4):
                rx, ry, cx = oval_env(zn)
                self._bool(body, self._slab(f'__svfr_{sx}_{zn}', Z, cx + sx * (rx + 0.15), 0.0, 2.3, 13.5, 0.35 if H else 0.0, zn - 0.85, zn + 0.85))
        self.reg(body, 'SVF_PolymerBody', S, MAT_POLY_NYLON, cyl=[Z, 0.0, 0.0], bevel=0.08, segs=2, low_bevel=False)

        # HIGH: True 3D micro-diamond panels (9,216 quads x 2 sides = 18.4K tris!)
        # LOW:  Clean 2-triangle flat recessed panel per side (4 tris total!) receiving full 4K normal/AO/valley bake!
        z0, z1 = -88.2, -39.8
        Lz = z1 - z0
        x0, x1 = -8.9, 9.3
        Lx = x1 - x0
        for sy, side_nm in ((1, 'Port'), (-1, 'Stbd')):
            if H:
                nx, nz = 12 * 4, 24 * 4
                verts = []
                for j in range(nz + 1):
                    tz = j / nz; z = z0 + tz * Lz
                    ez = min(1.0, min(tz, 1.0 - tz) / 0.06)
                    for i in range(nx + 1):
                        tx = i / nx; x = x0 + tx * Lx
                        ex = min(1.0, min(tx, 1.0 - tx) / 0.08)
                        g1 = abs(((tx * 12.0 + tz * 24.0) % 1.0) - 0.5) * 2.0
                        g2 = abs(((tx * 12.0 - tz * 24.0) % 1.0) - 0.5) * 2.0
                        dh = float(np.clip(min(g1, g2) * 2.2 - 0.25, 0.0, 1.0)) * ex * ez
                        mid_bar = 1.0 if abs(z - (-56.0 + (x * 0.25))) < 1.35 else 0.0
                        y_val = sy * (9.78 + 0.68 * max(dh, mid_bar * 0.92 * ex))
                        verts.append((x, y_val, z))
                faces = []
                stride = nx + 1
                for j in range(nz):
                    p0, p1 = j * stride, (j + 1) * stride
                    for i in range(nx):
                        if sy > 0:
                            faces.append((p0 + i, p1 + i, p1 + i + 1, p0 + i + 1))
                        else:
                            faces.append((p0 + i, p0 + i + 1, p1 + i + 1, p1 + i))
                panel = self._mk(f'SVF_DiamondPanel_{side_nm}', verts, faces, recalc=False)
                self.reg(panel, f'SVF_DiamondPanel_{side_nm}', S, MAT_POLY_PEAK, bevel=-1.0, flat=True)
            else:
                # Water-tight 5-quad (10-tri) raised pad seated into pocket floor (y=+/-9.78) with clean outward front at y=+/-10.14!
                yi, yo = sy * 9.78, sy * 10.14
                b = 0.30
                verts = [
                    (x0 - b, yi, z0 - b), (x1 + b, yi, z0 - b), (x1 + b, yi, z1 + b), (x0 - b, yi, z1 + b),
                    (x0,     yo, z0),     (x1,     yo, z0),     (x1,     yo, z1),     (x0,     yo, z1),
                ]
                raw_q = [(4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
                faces = raw_q if sy > 0 else [tuple(reversed(q)) for q in raw_q]
                panel = self._mk(f'SVF_DiamondPanel_{side_nm}', verts, faces, recalc=False)
                self.reg(panel, f'SVF_DiamondPanel_{side_nm}', S, MAT_POLY_PEAK, bevel=-1.0, flat=True)

        # D) Beveled Satin Titanium-Gunmetal Quick-Latch Oval Baseplate
        bp_st = [
            (-103.4, superellipse_pts(0.0, 0.0, 18.6, 10.6, n_ov, p=2.5)),
            (-102.0, superellipse_pts(0.0, 0.0, 19.75, 11.75, n_ov, p=2.5)),
            ( -97.6, superellipse_pts(0.0, 0.0, 19.85, 11.70, n_ov, p=2.5)),
            ( -96.4, superellipse_pts(0.0, 0.0, 19.30, 11.40, n_ov, p=2.5)),
        ]
        bplate = self._sweep('SVF_BasePlate', Z, bp_st)
        self._bool(bplate, self._slab('__svbp_r', Z, 0.0, 0.0, 26.0, 13.5, 3.2, -104.5, -102.3))
        self._bool(bplate, self._slab('__svbp_t', Z, -9.5, 0.0, 5.2, 7.2, 1.0, -104.5, -100.8))
        self._bool(bplate, self._slab('__svbp_l', Y, -16.8, -99.8, 3.6, 3.4, 0.7, -14.0, 14.0))
        self.reg(bplate, 'SVF_BasePlate', S, MAT_TITAN_CLM, cyl=[Z, 0.0, 0.0], bevel=0.08, segs=2, low_bevel=False)

        blatch = self._slab('SVF_BaseLatch', Z, -9.5, 0.0, 4.2, 6.2, 0.8, -102.7, -101.2)
        self.reg(blatch, 'SVF_BaseLatch', S, MAT_DLC_DARK, bevel=0.05, segs=1, low_bevel=False)

        # E) High-Poly Solid Cut-Stencil Decals (0 tris on Low-Poly!)
        self.add_slashes('SVF_Slash', [9.6, 8.45, 7.30], S, lambda kx: port_mat(kx, -9.2, 14.45), MAT_CRIMSON, MAT_ETCH_WHT, h=0.95)
        self.add_stencil_decal('SVF_Dec_PortHero', 'SVF-4K',       1.92, S, MAT_ETCH_WHT,  port_mat(-2.4, -9.2, 14.45), tracking=0.18)
        self.add_stencil_decal('SVF_Dec_Poly',     'POLY-7075',    1.15, S, MAT_ETCH_MUTE, port_mat( 0.0, -32.2, 10.22), tracking=0.14)
        self.add_stencil_decal('SVF_Dec_Mil',      'MIL-STD-1913', 1.32, S, MAT_ETCH_WHT,  stbd_mat( 0.0,  -1.2, -15.23), tracking=0.15)
        self.add_stencil_decal('SVF_Dec_Trq',      'T25 3.5NM',    1.05, S, MAT_ETCH_WHT,  stbd_mat( 0.0, -11.95, -14.53), tracking=0.14)

    def export_npz(self, npz_path, json_path):
        deps = bpy.context.evaluated_depsgraph_get()
        all_p, all_f, all_n, all_m, all_i, all_s = [], [], [], [], [], []
        meta = []
        v_off = 0
        flat_sharp_parts = {
            'VGR_RailSaddle', 'VGR_ClampJaw', 'VGR_QDLever', 'VGR_QDPivot', 'VGR_StarNut', 'VGR_StbdBolt', 'VGR_NeckTurret',
            'SVF_ClampMain', 'SVF_ClampJaw', 'SVF_NeckBridge', 'SVF_TorxBolt_0', 'SVF_TorxBolt_1', 'SVF_HexNut_0', 'SVF_HexNut_1',
        }
        for oi_idx, (ob, info) in enumerate(self.parts):
            ev = ob.evaluated_get(deps)
            me = ev.to_mesh()
            bm = bmesh.new(); bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
            bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-4)
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            if info['decal'] == 0 and ('Waffle' not in info['name']) and ('DiamondPanel' not in info['name']):
                bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
                thr = 0.36 if info['name'] in flat_sharp_parts else 0.56
                for e in bm.edges:
                    if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > thr:
                        e.smooth = False
            bm.to_mesh(me); bm.free()
            me.transform(ob.matrix_world)
            me.update()
            n_v, n_p = len(me.vertices), len(me.polygons)
            if n_p == 0:
                ev.to_mesh_clear()
                continue
            pts = np.empty(n_v * 3, dtype='f'); me.vertices.foreach_get('co', pts); pts = pts.reshape(-1, 3)
            tris = np.empty(n_p * 3, dtype='i'); me.polygons.foreach_get('vertices', tris); tris = tris.reshape(-1, 3) + v_off
            lnorm = np.empty(n_p * 9, dtype='f'); me.corner_normals.foreach_get('vector', lnorm); lnorm = lnorm.reshape(-1, 3, 3)

            all_p.append(pts)
            all_f.append(tris)
            all_n.append(lnorm)
            all_m.append(np.full(n_p, info['mat'], dtype=np.uint8))
            all_i.append(np.full(n_p, oi_idx, dtype=np.int32))
            all_s.append(np.full(n_p, info['slot'], dtype=np.uint8))
            meta.append(info)
            v_off += n_v
            ev.to_mesh_clear()

        np.savez(
            npz_path,
            p=np.concatenate(all_p, axis=0),
            f=np.concatenate(all_f, axis=0),
            n=np.concatenate(all_n, axis=0),
            m=np.concatenate(all_m, axis=0),
            i=np.concatenate(all_i, axis=0),
            s=np.concatenate(all_s, axis=0),
        )
        json_path.write_text(json.dumps(meta, indent=2), encoding='utf-8')
        return [sum(len(x) for x, s in zip(all_f, all_s) if s[0] == k) for k in (0, 1)]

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
        b.build_vgr90s()
        b.build_svf4k()
        c0, c1 = b.export_npz(work / f'{tag}.npz', work / f'{tag}.json')
        print(f'VG_{tag.upper()}_DONE | VGR-90S={c0} | SVF-4K={c1} | {time.time()-t0:.1f}s', flush=True)
        if is_high:
            bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'VerticalGrips_High.blend'))
