"""Canted Foregrip (KAG-45M) Model R2 | Step 1: High-Poly & Clean Game-Ready Low-Poly LOD0 CAD Authoring.
Single 1-draw-call 4K PBR asset (millimeters, scale_length=0.001, +X forward, +Y shooter-left / 45deg cant, +Z up):
  - Exact 1:1 ergonomic drop-in envelope with legacy SM_CantedForegrip (`36.00 x 85.69 x 83.11 mm`).
  - High-Poly: full 3-seg CNC bevels, true 3D double-helical diamond-stippled Nylon-66 sleeve (~14K tris), solid cut-stencil decals.
  - Low-Poly LOD0 (~7.5K-9.5K tris): clean silhouette geometry + smooth contoured polymer sleeve receiving 4K baked 3D diamond normals/AO/roughness + 0-tri baked decals.

Outputs:
  - <work>/high.npz, high.json
  - <work>/low.npz,  low.json
  - <dst>/KAG45M_High.blend
"""
from math import cos, pi, radians, sin, sqrt, tau
from pathlib import Path
import json, sys, time
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sup_tools = Path(__file__).resolve().parents[2] / 'Suppressors_20261220'
sys.path.insert(0, str(sup_tools))
from industrial_font import layout_word

X, Y, Z = 0, 1, 2
S2 = sqrt(0.5)

# Exact 45.00-deg shaft basis matching Legacy_Canted_MM.blend
P0   = Vector((0.0, -6.647, -6.647))
U_AX = Vector((0.0,  S2, -S2))   # along grip shaft downward-left (local +Z_g)
V_AX = Vector((0.0,  S2,  S2))   # perpendicular outward up-left (local -Y_g)
W_AX = Vector((1.0, 0.0, 0.0))   # forward along barrel (local +X_g)

def shaft_matrix(s_offset=0.0):
    m = Matrix.Identity(4)
    col_x, col_y, col_z = W_AX, -V_AX, U_AX
    orig = P0 + U_AX * s_offset
    for r in range(3):
        m[r][0], m[r][1], m[r][2], m[r][3] = col_x[r], col_y[r], col_z[r], orig[r]
    return m

M45 = shaft_matrix(0.0)

# Material IDs (1..10) — synced 1:1 with cg_bake.py PALETTE
MAT_ALUM_MAIN   = 1   # Matte charcoal anodized 7075-T6 aluminum
MAT_ALUM_GUNM   = 2   # Satin anodized gunmetal (clamp jaw, collar, front spine, pinky flange)
MAT_DLC_DARK    = 3   # Deep dark DLC coating (nameplates, recoil lug, lower traction rings)
MAT_POLY_PEAK   = 4   # Glass-filled matte Nylon-66 polymer diamond crowns
MAT_POLY_VALLEY = 5   # Deeper darker matte Nylon-66 stipple valleys (assigned in baker via dh)
MAT_STEEL_HW    = 6   # Stainless steel Torx T25 bolts, hex nuts, roll-pin, cap detent
MAT_ORING       = 7   # Matte black EPDM waterproof O-ring seal
MAT_CRIMSON     = 8   # Crimson tactical lead slash & neck witness bar
MAT_ETCH_WHT    = 9   # Razor-white laser cut-stencil
MAT_ETCH_MUTE   = 10  # Muted technical laser etch
MAT_ADAPTER     = 11  # Reserved top 256px strip for dark-anodized CNC rail adapters

def xyz(axis, d, u, v):
    return (d, u, v) if axis == X else (u, d, v) if axis == Y else (u, v, d)

def circle_pts(cx, cy, r, n=48, phase=0.0):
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

def resample_loop(pts, n=24):
    pts = list(pts)
    seg_l = [sqrt((pts[(i+1)%len(pts)][0]-pts[i][0])**2 + (pts[(i+1)%len(pts)][1]-pts[i][1])**2) for i in range(len(pts))]
    tot = sum(seg_l)
    out = []
    for k in range(n):
        target = (k / n) * tot
        acc = 0.0
        for i, sl in enumerate(seg_l):
            if acc + sl >= target - 1e-9 or i == len(seg_l) - 1:
                f = (target - acc) / max(1e-9, sl)
                a, b = pts[i], pts[(i+1)%len(pts)]
                out.append((a[0] + (b[0]-a[0])*f, a[1] + (b[1]-a[1])*f))
                break
            acc += sl
    return out

def r_env(s):
    st = np.array([28.0, 34.0, 40.0, 48.0, 56.0, 66.0, 72.0, 80.0, 85.0])
    rr = np.array([11.20, 12.00, 12.50, 13.00, 13.40, 13.70, 13.74, 13.45, 13.35])
    return float(np.interp(s, st, rr))

class Builder:
    def __init__(self, is_high):
        self.is_high = is_high
        self.parts = []

    def _mk(self, name, verts, faces):
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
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

    def reg(self, ob, name, mat_id, decal=0, shaft=False, cyl=None, bevel=0.0, segs=3, angle=28.0, flat=False, low_bevel=True):
        if bevel >= 0.0 and decal == 0 and not flat:
            self._finish(ob, bevel, segs, angle, low_bevel=low_bevel)
        elif flat:
            for p in ob.data.polygons:
                p.use_smooth = False
        ob.name = name
        self.parts.append((ob, {
            'name': name, 'slot': 0, 'mat': mat_id, 'decal': decal,
            'shaft': 1 if shaft else 0, 'cyl': cyl,
        }))
        return ob

    def add_stencil_decal(self, name, text, height, mat_id, mat4, depth=0.09, tracking=0.16):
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
        return self.reg(ob, name, mat_id, decal=1, bevel=-1.0)

    def build_kag45m(self):
        H = self.is_high
        n_cyl = 48 if H else 28
        n_sml = 32 if H else 18

        def mk_in_45(ob):
            ob.data.transform(M45)
            return ob

        # ======================================================================
        # 1) CNC 7075-T6 TWO-PIECE MIL-STD-1913 PICATINNY SADDLE & CLAMP JAW
        # ======================================================================
        saddle_prof = [
            (-16.2, -15.4), (-14.5, -15.8), (14.8, -15.8), (16.5, -14.0),
            ( 16.5,   0.0), ( 15.6,   0.7), (11.2,   0.7), (10.5,  -1.8),
            ( 12.1,  -3.6), ( 10.6,  -5.6), (10.6,  -6.5), (-7.8,  -6.5),
            ( -7.8, -15.4),
        ]
        saddle = self._extr('KAG_RailSaddle_Main', X, saddle_prof, -18.0, 18.0)
        for sx in (-1, 1):
            self._bool(saddle, self._slab(f'__cor_{sx}', Y, sx * 18.2, -15.8, 3.6, 3.6, 0.2, -18.0, 18.0))
        for bx in (-10.5, 10.5):
            self._bool(saddle, self._cyl(f'__bh_{bx}', Y, bx, -11.0, 3.3, -18.0, 18.0, 24 if H else 12))
            self._bool(saddle, self._cyl(f'__nb_{bx}', Y, bx, -11.0, 4.1, 13.8, 18.0, 6))
        self._bool(saddle, self._slab('__pnp_cut', Y, 0.0, -3.5, 31.8, 4.8, 0.7, 15.65, 18.0))
        self._bool(saddle, self._slab('__pslot', Y, 0.0, -11.0, 11.4, 4.4, 0.9, 15.2, 18.0))
        self.reg(saddle, 'KAG_RailSaddle_Main', MAT_ALUM_MAIN, bevel=0.14, segs=3)

        s_plate = self._slab('KAG_SaddlePlate_Port', Y, 0.0, -3.5, 30.8, 4.0, 0.55, 15.60, 16.35)
        self.reg(s_plate, 'KAG_SaddlePlate_Port', MAT_DLC_DARK, bevel=0.06, segs=2, low_bevel=False)

        jaw_prof = [
            (-16.5, -14.2), (-15.5, -15.4), (-8.2, -15.4), (-8.2, -6.5),
            (-10.6,  -6.5), (-10.6,  -5.6), (-12.1, -3.6), (-10.5, -1.8),
            (-11.2,   0.7), (-15.6,   0.7), (-16.5,  0.0),
        ]
        jaw = self._extr('KAG_ClampJaw_Stbd', X, jaw_prof, -17.8, 17.8)
        for bx in (-10.5, 10.5):
            self._bool(jaw, self._cyl(f'__jcb_{bx}', Y, bx, -11.0, 4.35, -18.0, -13.6, 28 if H else 16))
            self._bool(jaw, self._cyl(f'__jbh_{bx}', Y, bx, -11.0, 2.75, -18.0, -6.0, 20 if H else 12))
        for rx in (-3.2, 0.0, 3.2):
            self._bool(jaw, self._slab(f'__jrib_{rx}', Y, rx, -8.5, 1.35, 6.0, 0.3, -18.0, -15.65))
        self.reg(jaw, 'KAG_ClampJaw_Stbd', MAT_ALUM_GUNM, bevel=0.12, segs=3)

        lug = self._slab('KAG_RecoilLug', Z, 0.0, 0.0, 4.8, 21.0, 0.35, -6.7, -2.5)
        self.reg(lug, 'KAG_RecoilLug', MAT_DLC_DARK, bevel=0.08, segs=2, low_bevel=False)

        # Twin Stainless Torx T25 Cross-Bolts (High: true 3D 6-lobe star; Low: clean flat face for distortion-free 4K star bake!) & Hex Nuts
        for idx, bx in enumerate((-10.5, 10.5)):
            bolt = self._cyl(f'KAG_TorxBolt_{idx}', Y, bx, -11.0, 3.95, -16.1, -13.6, n_sml)
            if H:
                star = [((bx + (2.15 if k % 2 == 0 else 1.38) * cos(k * tau / 12.0)),
                         (-11.0 + (2.15 if k % 2 == 0 else 1.38) * sin(k * tau / 12.0))) for k in range(12)]
                self._bool(bolt, self._extr(f'__st_{idx}', Y, star, -16.8, -14.8))
            self.reg(bolt, f'KAG_TorxBolt_{idx}', MAT_STEEL_HW, bevel=0.07, segs=2, low_bevel=False)

            nut = self._cyl(f'KAG_HexNut_{idx}', Y, bx, -11.0, 3.80, 13.7, 16.0, 6)
            self._bool(nut, self._cyl(f'__nh_{idx}', Y, bx, -11.0, 1.9, 14.8, 16.5, 16 if H else 10))
            self.reg(nut, f'KAG_HexNut_{idx}', MAT_STEEL_HW, bevel=0.08, segs=2, low_bevel=False)

        # ======================================================================
        # 2) CNC 7075-T6 45-DEG CANTILEVER KNUCKLE & CHEEK BADGE
        # ======================================================================
        n_kn = 24 if H else 16
        kn_stations = [
            ( 4.0, chamfer_rect(0.0,  0.4, 27.6, 22.0, 4.0)),
            (13.0, chamfer_rect(0.0,  0.2, 24.4, 21.6, 4.4)),
            (21.5, chamfer_rect(0.0,  0.0, 22.0, 21.4, 4.8)),
            (29.0, chamfer_rect(0.0,  0.0, 22.2, 21.8, 5.4)),
            (33.2, circle_pts(0.0, 0.0, 11.75, n_kn)),
        ]
        kn_loft = [(s, resample_loop(lp, n_kn)) for s, lp in kn_stations]
        knuckle = self._sweep('KAG_Knuckle45', Z, kn_loft)
        mk_in_45(knuckle)
        self._bool(knuckle, self._slab('__kntrim', Z, 0.0, 0.0, 60.0, 60.0, 0.0, -14.8, 12.0))
        for sx in (-1, 1):
            pkt = self._slab(f'__knp_{sx}', X, 0.5, 22.2, 7.6, 8.8, 1.8, sx * 10.15, sx * 16.0)
            mk_in_45(pkt)
            self._bool(knuckle, pkt)
        plq_cut = self._slab('__knchk', Y, 0.0, 26.8, 15.0, 8.4, 1.3, -14.5, -10.3)
        mk_in_45(plq_cut)
        self._bool(knuckle, plq_cut)
        self.reg(knuckle, 'KAG_Knuckle45', MAT_ALUM_MAIN, shaft=True, bevel=0.11, segs=3)

        nplate = self._slab('KAG_CheekPlate', Y, 0.0, 26.8, 13.8, 7.0, 1.0, -10.62, -10.05)
        mk_in_45(nplate)
        self.reg(nplate, 'KAG_CheekPlate', MAT_DLC_DARK, shaft=True, bevel=0.06, segs=2, low_bevel=False)

        # ======================================================================
        # 3) 12-FACET GUNMETAL NECK COLLAR + SKELETAL SPINE + 3D DIAMOND POLYMER
        # ======================================================================
        neck_st = [
            (32.0, circle_pts(0, 0, 11.75, 12, pi / 12.0)),
            (32.9, circle_pts(0, 0, 12.28, 12, pi / 12.0)),
            (36.6, circle_pts(0, 0, 12.32, 12, pi / 12.0)),
            (37.5, circle_pts(0, 0, 11.95, 12, pi / 12.0)),
        ]
        neck = self._sweep('KAG_NeckCollar', Z, neck_st)
        mk_in_45(neck)
        self.reg(neck, 'KAG_NeckCollar', MAT_ALUM_GUNM, shaft=True, cyl=[Z, 0.0, 0.0], bevel=0.09, segs=2)

        pip = self._slab('KAG_NeckWitness', Y, 0.0, 34.75, 4.6, 1.35, 0.22, -12.48, -11.60)
        mk_in_45(pip)
        self.reg(pip, 'KAG_NeckWitness', MAT_CRIMSON, shaft=True, bevel=0.04, segs=1, low_bevel=False)

        core_s = [36.8, 42.0, 52.0, 64.0, 74.0, 84.5, 86.0]
        core = self._sweep('KAG_AlumCore', Z, [(s, circle_pts(0, 0, r_env(s) - 0.62, 32 if H else 20)) for s in core_s], cap_ends=False)
        mk_in_45(core)
        self.reg(core, 'KAG_AlumCore', MAT_ALUM_MAIN, shaft=True, cyl=[Z, 0.0, 0.0], bevel=0.05, segs=1, low_bevel=False)

        # Front & Rear CNC Billet Spine Ribs (s in [37.2 .. 83.0] mm)
        for sx, nm_s, mid in ((1, 'Front', MAT_ALUM_GUNM), (-1, 'Rear', MAT_ALUM_MAIN)):
            rib_st = []
            for s in (37.2, 38.6, 46.0, 56.0, 64.0, 72.0, 79.0, 83.0):
                rr = r_env(s)
                hw = 3.25 if sx > 0 else 2.85
                x_in, x_out = sx * (rr - 2.3), sx * rr
                x0, x1 = (x_in, x_out) if x_in < x_out else (x_out, x_in)
                rib_st.append((s, [(x0, -hw), (x1, -hw * 0.72), (x1, hw * 0.72), (x0, hw)]))
            rib = self._sweep(f'KAG_SpineRib_{nm_s}', Z, rib_st)
            for sn in range(41, 81, 4):
                notch = self._slab(f'__rn_{nm_s}_{sn}', Z, sx * (r_env(sn) + 0.15), 0.0, 2.2, 8.5, 0.25 if H else 0.0, sn - 0.75, sn + 0.75)
                self._bool(rib, notch)
            mk_in_45(rib)
            self.reg(rib, f'KAG_SpineRib_{nm_s}', mid, shaft=True, bevel=0.07, segs=2, low_bevel=False)

        # Upper Polymer Grip Sleeve (`KAG_DiamondPoly_Upper`, s in [37.5 .. 64.5] mm)
        # HIGH-POLY: true 3D double-helical diamond micro-pyramids (144 x 40 grid = ~11.5K tris!)
        # LOW-POLY:  clean contoured cylinder (32 x 6 = 384 tris!) receiving razor 4K baked diamond normals & AO!
        s0, s1 = 37.5, 64.5
        L_poly = s1 - s0
        if H:
            n_circ, n_ax = 24, 8
            nc, na = n_circ * 6, n_ax * 5
            verts = []
            for j in range(na + 1):
                t = j / na; s = s0 + t * L_poly; r_base = r_env(s)
                env_ax = min(1.0, min(t, 1.0 - t) / 0.06)
                for i in range(nc):
                    th = i * tau / nc
                    env_rib = float(np.clip((abs(sin(th)) - 0.24) / 0.14, 0.0, 1.0))
                    g1 = abs(((th * n_circ / tau + (s - s0) * (n_ax / L_poly)) % 1.0) - 0.5) * 2.0
                    g2 = abs(((th * n_circ / tau - (s - s0) * (n_ax / L_poly)) % 1.0) - 0.5) * 2.0
                    dh = float(np.clip(min(g1, g2) * 2.15 - 0.28, 0.0, 1.0)) * env_ax * env_rib
                    r = (r_base - 0.62) + 0.62 * dh
                    verts.append(tuple(M45 @ Vector((r * cos(th), r * sin(th), s))))
            faces = []
            for j in range(na):
                p0, p1 = j * nc, (j + 1) * nc
                for i in range(nc):
                    k = (i + 1) % nc
                    faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
            poly_ob = self._mk('KAG_DiamondPoly_Upper', verts, faces)
            self.reg(poly_ob, 'KAG_DiamondPoly_Upper', MAT_POLY_PEAK, shaft=True, cyl=[Z, 0.0, 0.0], bevel=-1.0, flat=True)
        else:
            # Open cylindrical sleeve (both ends buried inside NeckCollar & TractionRings -> saves 12% wasted UV space!)
            p_st = [(s, circle_pts(0, 0, r_env(s) - 0.22, 32)) for s in np.linspace(s0, s1, 7)]
            poly_ob = self._sweep('KAG_DiamondPoly_Upper', Z, p_st, cap_ends=False)
            mk_in_45(poly_ob)
            self.reg(poly_ob, 'KAG_DiamondPoly_Upper', MAT_POLY_PEAK, shaft=True, cyl=[Z, 0.0, 0.0], bevel=0.0, segs=1, low_bevel=False)

        # Lower 5-Ring Machined DLC Traction Band (s in [64.2 .. 83.2] mm)
        ring_s_pts = [(64.2, r_env(64.2) - 0.65)]
        for k in range(5):
            ra = 64.9 + k * 3.55
            rm = r_env(ra + 1.3) - 0.20
            ring_s_pts.extend([
                (ra + 0.00, rm - 0.75),
                (ra + 0.50, rm + 0.00),
                (ra + 2.25, rm + 0.00),
                (ra + 2.75, rm - 0.75),
            ])
        ring_s_pts.append((83.2, r_env(83.2) - 0.65))
        rings = self._sweep('KAG_LowerTractionRings', Z, [(s, circle_pts(0, 0, r, n_cyl)) for s, r in ring_s_pts], cap_ends=False)
        for sy in (-1, 1):
            fl = self._slab(f'__rfl_{sy}', Y, 0.0, 73.6, 4.4, 20.0, 0.8 if H else 0.0, sy * 12.4, sy * 16.0)
            self._bool(rings, fl)
        mk_in_45(rings)
        self.reg(rings, 'KAG_LowerTractionRings', MAT_DLC_DARK, shaft=True, cyl=[Z, 0.0, 0.0], bevel=0.07, segs=2, low_bevel=False)

        # ======================================================================
        # 4) FLARED PINKY-SHELF BASE COLLAR, O-RING SEAL & STAINLESS ROLL-PIN
        # ======================================================================
        base_st = [
            (82.8, circle_pts(0, 0, 12.80, n_cyl)),
            (83.8, circle_pts(0, 0, 13.50, n_cyl)),
            (86.8, circle_pts(0, 0, 13.50, n_cyl)),
            (88.2, circle_pts(0, 0, 11.40, n_cyl)),
        ]
        base_flange = self._sweep('KAG_BaseFlange', Z, base_st)
        for k in range(8):
            a = k * tau / 8.0 + pi / 8.0
            sc = self._cyl(f'__bsc_{k}', Z, 14.3 * cos(a), 14.3 * sin(a), 1.65, 82.0, 89.0, 16 if H else 10)
            self._bool(base_flange, sc)
        mk_in_45(base_flange)
        self.reg(base_flange, 'KAG_BaseFlange', MAT_ALUM_GUNM, shaft=True, cyl=[Z, 0.0, 0.0], bevel=0.08, segs=2, low_bevel=False)

        oring = self._sweep('KAG_WaterproofORing', Z, [
            (87.8, circle_pts(0, 0, 9.8, n_sml)),
            (88.3, circle_pts(0, 0, 10.45, n_sml)),
            (88.8, circle_pts(0, 0, 9.8, n_sml)),
        ])
        mk_in_45(oring)
        self.reg(oring, 'KAG_WaterproofORing', MAT_ORING, shaft=True, cyl=[Z, 0.0, 0.0], bevel=0.0, segs=1, low_bevel=False)

        rpin = self._cyl('KAG_RetentionPin', X, 0.0, 85.4, 1.35, -13.35, 13.35, 18 if H else 10)
        mk_in_45(rpin)
        self.reg(rpin, 'KAG_RetentionPin', MAT_STEEL_HW, shaft=True, bevel=0.05, segs=2, low_bevel=False)

        # ======================================================================
        # 5) 16-FLUTE KNURLED WATERPROOF STORAGE ENDCAP WITH COIN SLOT
        # ======================================================================
        n_f = 32
        cap_pts = [((10.15 if i % 2 == 0 else 9.35) * cos(i * tau / n_f),
                    (10.15 if i % 2 == 0 else 9.35) * sin(i * tau / n_f)) for i in range(n_f)]
        cap = self._sweep('KAG_StorageEndcap', Z, [
            (88.6, circle_pts(0, 0, 9.65, n_f)),
            (89.6, cap_pts),
            (96.8, cap_pts),
            (98.4, circle_pts(0, 0, 8.75, n_f)),
        ])
        self._bool(cap, self._cyl('__cf', Z, 0.0, 0.0, 7.2, 97.6, 100.0, 32 if H else 20))
        self._bool(cap, self._slab('__csl', Z, 0.0, 0.0, 11.4, 2.1, 0.45 if H else 0.0, 95.8, 100.0))
        mk_in_45(cap)
        self.reg(cap, 'KAG_StorageEndcap', MAT_ALUM_MAIN, shaft=True, cyl=[Z, 0.0, 0.0], bevel=0.08, segs=2, low_bevel=False)

        cplug = self._cyl('KAG_CapDetent', Z, 0.0, 0.0, 2.2, 95.0, 96.3, 20 if H else 12)
        mk_in_45(cplug)
        self.reg(cplug, 'KAG_CapDetent', MAT_STEEL_HW, shaft=True, bevel=0.05, segs=1, low_bevel=False)

        # ======================================================================
        # 6) HIGH-POLY SOLID CUT-STENCIL DECALS (0 TRIS ON LOW-POLY -> 4K BAKED!)
        # ======================================================================
        if H:
            def port_mat(cx, cz, y_surf=16.38):
                m = Matrix.Identity(4)
                tx, ty, tz = Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0))
                orig = Vector((cx, y_surf, cz))
                for r in range(3):
                    m[r][0], m[r][1], m[r][2], m[r][3] = tx[r], ty[r], tz[r], orig[r]
                return m

            for k in range(3):
                kx = 11.4 - k * 1.15
                slash_pts = [(-0.22, -0.95), (0.24, -0.95), (0.74, 0.95), (0.28, 0.95)]
                cu = bpy.data.curves.new(f'KAG_Slash_{k}', 'CURVE')
                cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.extrude = 0.05
                sp = cu.splines.new('POLY'); sp.points.add(len(slash_pts)-1)
                for idx, (px, py) in enumerate(slash_pts): sp.points[idx].co = (px, py, 0.0, 1.0)
                sp.use_cyclic_u = True
                ob = bpy.data.objects.new(f'KAG_Slash_{k}', cu); bpy.context.scene.collection.objects.link(ob)
                ob.matrix_world = port_mat(kx, -3.5, 16.38)
                bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = ob; ob.select_set(True)
                bpy.ops.object.convert(target='MESH'); ob.select_set(False)
                self.reg(ob, f'KAG_Slash_{k}', MAT_CRIMSON if k == 0 else MAT_ETCH_WHT, decal=1, bevel=-1.0, flat=True)

            self.add_stencil_decal('KAG_Dec_PortHero', 'KAG-45M', 1.85, MAT_ETCH_WHT,  port_mat(-2.0, -3.5, 16.38), tracking=0.18)
            self.add_stencil_decal('KAG_Dec_Alloy',    '7075-T6', 1.10, MAT_ETCH_MUTE, port_mat( 0.0, -11.0, 15.26), tracking=0.14)

            def cheek_mat(x_off, s_off, lift=0.03):
                m = Matrix.Identity(4)
                tx, ty, tz = -W_AX, -U_AX, V_AX
                orig = P0 + U_AX * s_off + W_AX * x_off + V_AX * (10.62 + lift)
                for r in range(3):
                    m[r][0], m[r][1], m[r][2], m[r][3] = tx[r], ty[r], tz[r], orig[r]
                return m

            self.add_stencil_decal('KAG_Dec_Cant', '45D CANT', 1.42, MAT_ETCH_WHT,  cheek_mat(0.0, 25.2, 0.03), tracking=0.14)
            self.add_stencil_decal('KAG_Dec_Ser',  'SN-4508K', 1.00, MAT_ETCH_MUTE, cheek_mat(0.0, 28.4, 0.03), tracking=0.14)

            def stbd_mat(cx, cz, y_surf=-16.53):
                m = Matrix.Identity(4)
                tx, ty, tz = Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0))
                orig = Vector((cx, y_surf, cz))
                for r in range(3):
                    m[r][0], m[r][1], m[r][2], m[r][3] = tx[r], ty[r], tz[r], orig[r]
                return m

            self.add_stencil_decal('KAG_Dec_Mil', 'MIL-STD-1913', 1.32, MAT_ETCH_WHT, stbd_mat(0.0, -2.9, -16.53), tracking=0.15)
            self.add_stencil_decal('KAG_Dec_Trq', 'T25 3.5NM',    1.04, MAT_ETCH_WHT, stbd_mat(0.0, -13.15, -16.53), tracking=0.14)

    def export_npz(self, npz_path, json_path):
        deps = bpy.context.evaluated_depsgraph_get()
        all_p, all_f, all_n, all_m, all_i, all_s = [], [], [], [], [], []
        meta = []
        v_off = 0
        for oi_idx, (ob, info) in enumerate(self.parts):
            ev = ob.evaluated_get(deps)
            me = ev.to_mesh()
            bm = bmesh.new(); bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
            bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-4)
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            if info['decal'] == 0 and 'DiamondPoly' not in info['name']:
                bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
                sharp_thr = 0.36 if info['name'] in ('KAG_ClampJaw_Stbd', 'KAG_RailSaddle_Main', 'KAG_Knuckle45') else 0.56
                for e in bm.edges:
                    if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > sharp_thr:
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

        p_cat = np.concatenate(all_p, axis=0)
        f_cat = np.concatenate(all_f, axis=0)
        np.savez(
            npz_path,
            p=p_cat, f=f_cat,
            n=np.concatenate(all_n, axis=0),
            m=np.concatenate(all_m, axis=0),
            i=np.concatenate(all_i, axis=0),
            s=np.concatenate(all_s, axis=0),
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
        b.build_kag45m()
        tris, mn, mx = b.export_npz(work / f'{tag}.npz', work / f'{tag}.json')
        print(f'CG_{tag.upper()}_DONE | parts={len(b.parts)} | tris={tris} | size={(mx-mn).round(2)} mm | {time.time()-t0:.1f}s', flush=True)
        if is_high:
            bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'KAG45M_High.blend'))
