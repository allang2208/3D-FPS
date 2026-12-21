"""Suppressors Model R2 | Step 1: High-Poly & Clean Low-Poly LOD0 CAD Mesh Authoring.
Three independent 1-draw-call 4K PBR suppressors (millimeters, scale_length=0.001, -X forward, -Y port, +Z up):
  Slot 0 : M_NT4S_Suppressor_4K      — NT4-S (`suppressor`, 191.0 x Ø41.0 mm)
  Slot 1 : M_KESTREL9K_Suppressor_4K — KESTREL-9K (`tactical_suppressor`, 190.2 x Ø37.6 mm, 3D diamond knurl baked into 4K!)
  Slot 2 : M_VEX30M_Heavy_4K         — VEX-30M Heavy (NEW Legendary Universal Suppressor, 204.0 x Ø43.2 mm, Flow-Through + thermal vents)

Outputs:
  - <work>/high.npz, high.json
  - <work>/low.npz,  low.json
  - <dst>/Suppressors_High.blend
"""
from math import cos, pi, radians, sin, tau
from pathlib import Path
import json, sys, time
import bpy, bmesh, numpy as np

sys.dont_write_bytecode = True
parent_tools = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(parent_tools))
from industrial_font import layout_word

X, Y, Z = 0, 1, 2

# Material IDs (1..24) — synced 1:1 with sup_bake.py PALETTE
MAT_NT_STEEL      = 1   # Parkerized 4140 ordnance steel tube
MAT_NT_WELD       = 2   # Orbital laser-weld seam ribs (bright satin gunmetal)
MAT_NT_DLC        = 3   # Deep DLC graphite front cap & hex rear mount
MAT_NT_STAINLESS  = 4   # Stainless QD gate ring & retention pins
MAT_CARBON_BORE   = 5   # Matte carbon-fouled bore liner
MAT_CRIMSON       = 6   # Tactical crimson TDC / unlock witness mark
MAT_ETCH_WHT      = 7   # Razor-white laser cut-stencil
MAT_ETCH_MUTE     = 8   # Muted technical laser etch
MAT_NT_ADAPTER    = 9   # Reserved strip: parkerized steel barrel collar

MAT_KS_CORE       = 10  # Deep charcoal matte inner core / V-groove valleys / QD collar
MAT_KS_KNURL      = 11  # Machined gunmetal 3D diagonal diamond knurl ridges
MAT_KS_BAND       = 12  # Satin gunmetal armor band & stabilizer rings
MAT_KS_LATCH      = 13  # Bright spring-steel QD latch lever & spanner collars
MAT_KS_ADAPTER    = 14  # Reserved strip: satin gunmetal barrel collar

MAT_VX_TI_RAW     = 15  # Bright brushed aerospace Ti-6Al-4V octagonal core
MAT_VX_TI_SATIN   = 16  # Bead-blasted satin Ti-6Al-4V HUB nut & recessed pockets
MAT_VX_DLC        = 17  # Deep DLC slotted cooling armor shroud & rear barrel collar
MAT_VX_TIN_GOLD   = 18  # Champagne-TiN HUB ring, axial inlay rails & legendary trim
MAT_VX_HEAT_TI    = 19  # Heat-anodized burnt titanium vortex core & diffuser (X-ramp in baker!)
MAT_VX_COBALT     = 20  # Cobalt-blue lead stripe
MAT_VX_ETCH_DRK   = 21  # Deep dark laser etch on raw titanium bevel
MAT_VX_ADAPTER    = 22  # Reserved strip: DLC/Ti barrel adapter collar

def xyz(axis, d, u, v):
    return (d, u, v) if axis == X else (u, d, v) if axis == Y else (u, v, d)

def circle_pts(cx, cy, r, n=48, phase=0.0):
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

class Builder:
    def __init__(self, is_high):
        self.is_high = is_high
        self.parts = []

    def _mk_mesh(self, name, verts, faces):
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    def _finish(self, ob, bevel=0.12, segs=3, angle=28.0):
        for p in ob.data.polygons:
            p.use_smooth = True
        bpy.context.view_layer.objects.active = ob
        if bevel > 0.0:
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

    def _bool(self, target, tool, op='DIFFERENCE'):
        bpy.context.view_layer.objects.active = target
        m = target.modifiers.new('Bool', 'BOOLEAN')
        m.operation = op; m.solver = 'EXACT'; m.object = tool
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(tool, do_unlink=True)
        return target

    def _sweep(self, name, axis, stations):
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
        return self._mk_mesh(name, verts, faces)

    def _extr(self, name, axis, pts, a, c):
        return self._sweep(name, axis, [(a, pts), (c, pts)])

    def _slab(self, name, axis, cx, cy, w, h, ch, a, c):
        pts = chamfer_rect(cx, cy, w, h, ch) if ch > 0 else [
            (cx - w * 0.5, cy - h * 0.5), (cx + w * 0.5, cy - h * 0.5),
            (cx + w * 0.5, cy + h * 0.5), (cx - w * 0.5, cy + h * 0.5),
        ]
        return self._extr(name, axis, pts, a, c)

    def _cyl(self, name, axis, cx, cy, r, a, c, n=48, phase=0.0):
        return self._extr(name, axis, circle_pts(cx, cy, r, n, phase), a, c)

    def _ring_tube(self, name, axis, cx, cy, r_out, r_in, a, c, n=48):
        o = self._cyl(name, axis, cx, cy, r_out, a, c, n)
        self._bool(o, self._cyl('__h', axis, cx, cy, r_in, a - 1.0, c + 1.0, n))
        return o

    def reg(self, ob, name, slot, mat_id, decal=0, cyl=None, bevel=0.0, segs=3, angle=28.0, flat=False):
        if bevel >= 0.0 and decal == 0 and not flat:
            self._finish(ob, bevel, segs, angle)
        elif flat:
            for p in ob.data.polygons:
                p.use_smooth = False
        ob.name = name
        self.parts.append((ob, {'name': name, 'slot': slot, 'mat': mat_id, 'decal': decal, 'cyl': cyl}))
        return ob

    def add_stencil_decal(self, name, text, cx, height, slot, mat_id, plane='port',
                          cy_or_z=0.0, d_surf=0.0, depth=0.10, tracking=0.20, rot_x=0.0, rot_z=0.0,
                          loc_override=None):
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
        if loc_override is not None:
            ob.rotation_euler = (radians(rot_x), 0.0, radians(rot_z))
            ob.location = loc_override
        elif plane == 'port':
            ob.rotation_euler = (radians(90.0), 0.0, radians(rot_z))
            ob.location = (cx, d_surf - depth * 0.35, cy_or_z)
        elif plane == 'starboard':
            ob.rotation_euler = (radians(90.0), 0.0, radians(180.0))
            ob.location = (cx, d_surf + depth * 0.35, cy_or_z)
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.convert(target='MESH')
        ob.select_set(False)
        for p in ob.data.polygons:
            p.use_smooth = False
        self.parts.append((ob, {'name': name, 'slot': slot, 'mat': mat_id, 'decal': 1, 'cyl': None}))
        return ob

    def _make_helical_diamond_high(self, name, x0, x1, r_base, r_peak, n_circ=22, n_ax=9):
        """High-res crisp 3D double-helical diamond knurl sleeve for High-Poly baking!
        Stores per-face material (MAT_KS_KNURL on raised diamond flats vs MAT_KS_CORE in deep V-grooves!)."""
        na = n_ax * 6
        nc = n_circ * 6
        L = x1 - x0
        k_th = float(n_circ)
        verts = []
        v_h = []
        for j in range(na + 1):
            t = j / na
            x = x0 + t * L
            env = min(1.0, min(t, 1.0 - t) / 0.05)
            for i in range(nc):
                th = i * tau / nc
                g1 = abs(((th * k_th / tau + (x - x0) * (n_ax / L)) % 1.0) - 0.5) * 2.0
                g2 = abs(((th * k_th / tau - (x - x0) * (n_ax / L)) % 1.0) - 0.5) * 2.0
                h = float(np.clip(min(g1, g2) * 2.2 - 0.30, 0.0, 1.0)) * env
                r = r_base + (r_peak - r_base) * h
                verts.append((x, r * cos(th), r * sin(th)))
                v_h.append(h)
        faces = []
        for j in range(na):
            p0, p1 = j * nc, (j + 1) * nc
            for i in range(nc):
                k = (i + 1) % nc
                faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
        ob = self._mk_mesh(name, verts, faces)
        # Tag diamond peak vs V-groove valley using radial height in export_npz (handled cleanly by baker via radial height!)
        return ob

    # ==========================================================================
    # SLOT 0 | NT4-S MILITARY WELDED SUPPRESSOR (`suppressor`, 191.0 x Ø41.0 mm)
    # ==========================================================================
    def build_nt4s(self):
        S = 0
        nc = 56 if self.is_high else 40
        ns = 24 if self.is_high else 16

        # 1) Main Parkerized Ordnance Steel Tube
        tube = self._sweep('NT4S_MainTube', X, [
            (-179.0, circle_pts(0, 0, 19.6, nc)),
            (-176.8, circle_pts(0, 0, 20.5, nc)),
            (-160.0, circle_pts(0, 0, 20.5, nc)),
            (-158.6, circle_pts(0, 0, 19.8, nc)),
            (-155.2, circle_pts(0, 0, 19.8, nc)),
            (-153.8, circle_pts(0, 0, 20.5, nc)),
            ( -31.0, circle_pts(0, 0, 20.5, nc)),
            ( -29.6, circle_pts(0, 0, 19.8, nc)),
            ( -26.2, circle_pts(0, 0, 19.8, nc)),
            ( -24.8, circle_pts(0, 0, 20.5, nc)),
            ( -16.5, circle_pts(0, 0, 20.5, nc)),
            ( -13.5, circle_pts(0, 0, 18.6, nc)),
        ])
        self._bool(tube, self._slab('__ntf', Y, -92.0, 0.0, 88.0, 11.5, 1.2, -23.0, -19.65))
        self._bool(tube, self._cyl('__ntb', X, 0, 0, 6.2, -190.0, 10.0, nc))
        self.reg(tube, 'NT4S_MainTube', S, MAT_NT_STEEL, cyl=[X, 0.0, 0.0], bevel=0.12, segs=3)

        # 2) Five Orbital Laser-Weld Baffle Seam Ribs
        for idx, wx in enumerate((-166.0, -148.0, -130.0, -54.0, -36.0)):
            wb = self._sweep(f'NT4S_WeldRib_{idx}', X, [
                (wx - 1.35, circle_pts(0, 0, 20.4, nc)),
                (wx - 0.55, circle_pts(0, 0, 20.95, nc)),
                (wx + 0.55, circle_pts(0, 0, 20.95, nc)),
                (wx + 1.35, circle_pts(0, 0, 20.4, nc)),
            ])
            self._bool(wb, self._cyl(f'__wbh_{idx}', X, 0, 0, 18.0, wx - 2.0, wx + 2.0, nc))
            self.reg(wb, f'NT4S_WeldRib_{idx}', S, MAT_NT_WELD, cyl=[X, 0.0, 0.0], bevel=0.05, segs=2)

        # Port serialization plaque
        plq = self._slab('NT4S_IDFrame', Y, -92.0, 0.0, 66.0, 8.8, 0.8, -19.95, -19.40)
        self.reg(plq, 'NT4S_IDFrame', S, MAT_NT_DLC, bevel=0.06, segs=2)

        # 3) Front 6-Prong Tactical Flash-Hider Endcap + 6 Stainless Pins
        cap = self._sweep('NT4S_FrontCap', X, [
            (-186.0, circle_pts(0, 0, 17.6, nc)),
            (-184.5, circle_pts(0, 0, 19.6, nc)),
            (-178.5, circle_pts(0, 0, 19.8, nc)),
        ])
        self._bool(cap, self._cyl('__ntc_cup', X, 0, 0, 12.6, -187.0, -182.0, nc))
        self._bool(cap, self._cyl('__ntc_b', X, 0, 0, 6.2, -187.5, -176.0, nc))
        for k in range(3):
            sl = self._slab(f'__ntcn_{k}', X, 0, 0, 4.0, 42.0, 0.5, -187.0, -182.8)
            sl.rotation_euler = (radians(k * 60.0 + 30.0), 0, 0)
            self._bool(cap, sl)
        self.reg(cap, 'NT4S_FrontCap', S, MAT_NT_DLC, cyl=[X, 0.0, 0.0], bevel=0.10, segs=3)

        liner = self._ring_tube('NT4S_BoreLiner', X, 0, 0, 7.6, 5.8, -183.6, -177.0, nc)
        self.reg(liner, 'NT4S_BoreLiner', S, MAT_CARBON_BORE, cyl=[X, 0.0, 0.0], bevel=0.04, segs=1)

        for k in range(6):
            a = k * tau / 6.0
            pin = self._cyl(f'NT4S_CapPin_{k}', X, 15.6 * cos(a), 15.6 * sin(a), 1.35, -185.1, -183.0, ns)
            self.reg(pin, f'NT4S_CapPin_{k}', S, MAT_NT_STAINLESS, cyl=[X, 15.6 * cos(a), 15.6 * sin(a)], bevel=0.04, segs=2)

        # 4) Rear Military QD Ratchet Collar (High has 24 teeth; Low has clean 32-gon band for 4K normal baking!), Stainless Gate & Hex Hub
        if self.is_high:
            n_r = 48
            r_pts = [((19.5 if i % 2 == 0 else 18.4) * cos(i * tau / n_r),
                      (19.5 if i % 2 == 0 else 18.4) * sin(i * tau / n_r)) for i in range(n_r)]
            rat = self._extr('NT4S_QDRatchet', X, r_pts, -14.2, -7.8)
            self._bool(rat, self._cyl('__ntr', X, 0, 0, 11.0, -16.0, -6.0, nc))
            self.reg(rat, 'NT4S_QDRatchet', S, MAT_NT_DLC, cyl=[X, 0.0, 0.0], bevel=0.05, segs=2)
        else:
            rat = self._ring_tube('NT4S_QDRatchet', X, 0, 0, 19.15, 11.0, -14.2, -7.8, 36)
            self.reg(rat, 'NT4S_QDRatchet', S, MAT_NT_DLC, cyl=[X, 0.0, 0.0], bevel=0.06, segs=1)

        gate = self._ring_tube('NT4S_QDGateRing', X, 0, 0, 18.2, 11.5, -7.8, -3.4, nc)
        self.reg(gate, 'NT4S_QDGateRing', S, MAT_NT_STAINLESS, cyl=[X, 0.0, 0.0], bevel=0.06, segs=2)
        tab = self._slab('NT4S_QDGateTab', X, 0.0, -18.2, 11.0, 4.8, 0.8, -7.5, -3.7)
        self.reg(tab, 'NT4S_QDGateTab', S, MAT_NT_STAINLESS, bevel=0.08, segs=2)

        hub = self._sweep('NT4S_RearHexMount', X, [
            (-3.6, circle_pts(0, 0, 16.2, 6, pi / 6.0)),
            (-2.2, circle_pts(0, 0, 16.8, 6, pi / 6.0)),
            ( 3.6, circle_pts(0, 0, 16.8, 6, pi / 6.0)),
            ( 5.0, circle_pts(0, 0, 14.8, 6, pi / 6.0)),
        ])
        self._bool(hub, self._cyl('__nth', X, 0, 0, 9.5, -5.0, 6.5, nc))
        self.reg(hub, 'NT4S_RearHexMount', S, MAT_NT_DLC, cyl=[X, 0.0, 0.0], bevel=0.12, segs=3)

        # 5) High-Poly Solid Cut-Stencil Decals (baked into 4K!)
        if self.is_high:
            tdc = self._slab('NT4S_Dec_TDC', Z, -11.0, 0.0, 4.8, 1.4, 0.25, 19.0, 19.85)
            self.reg(tdc, 'NT4S_Dec_TDC', S, MAT_CRIMSON, decal=1, bevel=-1)
            for k in range(3):
                kx = -121.0 + k * 1.45
                st = self._extr(f'NT4S_Dec_St_{k}', Y,
                                [(kx, -1.6), (kx + 0.58, -1.6), (kx + 1.32, 1.6), (kx + 0.74, 1.6)],
                                -20.14, -19.85)
                self.reg(st, f'NT4S_Dec_St_{k}', S, MAT_CRIMSON if k == 0 else MAT_ETCH_WHT, decal=1, bevel=-1)
            self.add_stencil_decal('NT4S_Dec_ID',   'NT4-S',     -104.5, 3.40, S, MAT_ETCH_WHT,  'port',  0.0, -19.95, tracking=0.20)
            self.add_stencil_decal('NT4S_Dec_Cal',  '5.56/7.62',  -81.0, 1.85, S, MAT_ETCH_MUTE, 'port',  1.3, -19.95, tracking=0.16)
            self.add_stencil_decal('NT4S_Dec_Spec', 'MIL-SPEC',   -81.0, 1.65, S, MAT_ETCH_MUTE, 'port', -1.5, -19.95, tracking=0.18)

    # ==========================================================================
    # SLOT 1 | KESTREL-9K TACTICAL DIAGONAL-KNURL SUPPRESSOR (`tactical_suppressor`, 190.2 x Ø37.6 mm)
    # ==========================================================================
    def build_kestrel9k(self):
        S = 1
        nc = 56 if self.is_high else 40
        ns = 24 if self.is_high else 16

        # 1) Inner Core Tube
        core = self._sweep('KS9K_CoreTube', X, [
            (-180.0, circle_pts(0, 0, 17.5, nc)),
            (-175.0, circle_pts(0, 0, 18.0, nc)),
            ( -20.0, circle_pts(0, 0, 18.0, nc)),
            ( -16.0, circle_pts(0, 0, 17.2, nc)),
        ])
        self._bool(core, self._cyl('__ksb', X, 0, 0, 6.0, -190.0, 8.0, nc))
        self.reg(core, 'KS9K_CoreTube', S, MAT_KS_CORE, cyl=[X, 0.0, 0.0], bevel=0.08, segs=2)

        # 2) Signature 3D Precision Helical Diagonal-Knurl Sleeves!
        # High has razor-sharp 132x54 true 3D diamond pyramids; Low has clean 48-seg cylinder for crisp 4K Normal/AO/Color bake!
        if self.is_high:
            kf = self._make_helical_diamond_high('KS9K_DiagKnurl_Front', -170.0, -108.0, 17.65, 18.88, 22, 9)
            self.reg(kf, 'KS9K_DiagKnurl_Front', S, MAT_KS_KNURL, cyl=[X, 0.0, 0.0], bevel=-1, flat=True)
            kr = self._make_helical_diamond_high('KS9K_DiagKnurl_Rear',   -70.0,  -24.0, 17.65, 18.88, 22, 7)
            self.reg(kr, 'KS9K_DiagKnurl_Rear',  S, MAT_KS_KNURL, cyl=[X, 0.0, 0.0], bevel=-1, flat=True)
        else:
            kf = self._ring_tube('KS9K_DiagKnurl_Front', X, 0, 0, 18.42, 16.0, -170.0, -108.0, 48)
            self.reg(kf, 'KS9K_DiagKnurl_Front', S, MAT_KS_KNURL, cyl=[X, 0.0, 0.0], bevel=0.06, segs=1)
            kr = self._ring_tube('KS9K_DiagKnurl_Rear',  X, 0, 0, 18.42, 16.0,  -70.0,  -24.0, 48)
            self.reg(kr, 'KS9K_DiagKnurl_Rear',  S, MAT_KS_KNURL, cyl=[X, 0.0, 0.0], bevel=0.06, segs=1)

        # 3) Center CNC Armor Band with Flat Port/Starboard Nameplate Flanks & Top/Bottom Mirage Grooves
        mid = self._sweep('KS9K_CenterArmorBand', X, [
            (-108.5, circle_pts(0, 0, 18.3, nc)),
            (-106.5, circle_pts(0, 0, 19.0, nc)),
            ( -71.5, circle_pts(0, 0, 19.0, nc)),
            ( -69.5, circle_pts(0, 0, 18.3, nc)),
        ])
        for sgn in (-1, 1):
            self._bool(mid, self._slab(f'__ksmf_{sgn}', Y, -89.0, 0.0, 35.0, 10.6, 1.0, sgn * 17.85, sgn * 22.0))
            self._bool(mid, self._slab(f'__ksmt_{sgn}', Z, -89.0, 0.0, 31.0,  4.4, 0.6, sgn * 18.15, sgn * 22.0))
        self._bool(mid, self._cyl('__ksmh', X, 0, 0, 15.0, -110.0, -68.0, nc))
        self.reg(mid, 'KS9K_CenterArmorBand', S, MAT_KS_BAND, cyl=[X, 0.0, 0.0], bevel=0.12, segs=3)

        # Front & Rear Gunmetal Stabilizer Rings with 8 Cooling Dimples
        for idx, (xa, xb) in enumerate(((-178.0, -169.5), (-24.5, -17.5))):
            sr = self._sweep(f'KS9K_StabRing_{idx}', X, [
                (xa, circle_pts(0, 0, 18.2, nc)),
                (xa + 1.2, circle_pts(0, 0, 18.95, nc)),
                (xb - 1.2, circle_pts(0, 0, 18.95, nc)),
                (xb, circle_pts(0, 0, 18.2, nc)),
            ])
            if self.is_high:
                for k in range(8):
                    dm = self._slab(f'__ksd_{idx}_{k}', Z, (xa + xb) * 0.5, 0.0, 3.6, 2.2, 0.4, 18.3, 21.0)
                    dm.rotation_euler = (radians(k * 45.0), 0, 0)
                    self._bool(sr, dm)
            self._bool(sr, self._cyl(f'__ksrh_{idx}', X, 0, 0, 15.0, xa - 1.0, xb + 1.0, nc))
            self.reg(sr, f'KS9K_StabRing_{idx}', S, MAT_KS_BAND, cyl=[X, 0.0, 0.0], bevel=0.08, segs=2)

        # 4) Low-Vis 4-Vane Recessed Swirl Endcap
        cap = self._sweep('KS9K_SwirlEndcap', X, [
            (-186.2, circle_pts(0, 0, 16.5, nc)),
            (-184.6, circle_pts(0, 0, 18.3, nc)),
            (-178.0, circle_pts(0, 0, 18.3, nc)),
        ])
        self._bool(cap, self._cyl('__kscc', X, 0, 0, 12.2, -187.0, -183.2, nc))
        self._bool(cap, self._cyl('__kscb', X, 0, 0, 5.8, -187.5, -176.0, nc))
        for k in range(4):
            sn = self._slab(f'__kssw_{k}', X, 0, 0, 3.0, 26.0, 0.4, -187.0, -183.6)
            sn.rotation_euler = (radians(k * 90.0 + 22.5), 0, 0)
            self._bool(cap, sn)
        self.reg(cap, 'KS9K_SwirlEndcap', S, MAT_KS_CORE, cyl=[X, 0.0, 0.0], bevel=0.09, segs=3)

        thrt = self._ring_tube('KS9K_BoreThroat', X, 0, 0, 7.2, 5.6, -184.2, -178.0, nc)
        self.reg(thrt, 'KS9K_BoreThroat', S, MAT_CARBON_BORE, cyl=[X, 0.0, 0.0], bevel=0.04, segs=1)
        for k in range(4):
            a = k * tau / 4.0
            sp = self._ring_tube(f'KS9K_CapSpanner_{k}', X, 14.3 * cos(a), 14.3 * sin(a), 1.55, 0.9, -185.4, -183.5, ns)
            self.reg(sp, f'KS9K_CapSpanner_{k}', S, MAT_KS_LATCH, cyl=[X, 14.3 * cos(a), 14.3 * sin(a)], bevel=0.03, segs=2)

        # 5) Scalloped DLC QD Collar + Bright Spring Latch Lever + Rear Tapered Collar
        if self.is_high:
            n_sc = 48
            sc_pts = [((18.6 if i % 2 == 0 else 17.5) * cos(i * tau / n_sc),
                       (18.6 if i % 2 == 0 else 17.5) * sin(i * tau / n_sc)) for i in range(n_sc)]
            qd = self._extr('KS9K_QDCollar', X, sc_pts, -17.6, -5.8)
            self._bool(qd, self._cyl('__ksqh', X, 0, 0, 11.0, -19.0, -4.0, nc))
            self.reg(qd, 'KS9K_QDCollar', S, MAT_KS_CORE, cyl=[X, 0.0, 0.0], bevel=0.06, segs=2)
        else:
            qd = self._ring_tube('KS9K_QDCollar', X, 0, 0, 18.25, 11.0, -17.6, -5.8, 36)
            self.reg(qd, 'KS9K_QDCollar', S, MAT_KS_CORE, cyl=[X, 0.0, 0.0], bevel=0.06, segs=1)

        latch = self._slab('KS9K_QDLatchArm', Y, -11.5, -6.5, 11.2, 4.6, 0.7, -19.8, -16.8)
        self.reg(latch, 'KS9K_QDLatchArm', S, MAT_KS_LATCH, bevel=0.08, segs=2)
        lpin = self._cyl('KS9K_QDLatchPin', Y, -15.2, -6.5, 1.35, -20.1, -16.5, ns)
        self.reg(lpin, 'KS9K_QDLatchPin', S, MAT_KS_CORE, cyl=[Y, -15.2, -6.5], bevel=0.04, segs=2)

        rear = self._sweep('KS9K_RearCollar', X, [
            (-6.0, circle_pts(0, 0, 17.2, nc)),
            (-4.2, circle_pts(0, 0, 16.0, nc)),
            ( 2.4, circle_pts(0, 0, 15.6, nc)),
            ( 4.0, circle_pts(0, 0, 14.2, nc)),
        ])
        self._bool(rear, self._cyl('__ksrh', X, 0, 0, 9.2, -7.0, 5.5, nc))
        self.reg(rear, 'KS9K_RearCollar', S, MAT_KS_BAND, cyl=[X, 0.0, 0.0], bevel=0.10, segs=3)

        # 6) High-Poly Cut-Stencil Decals
        if self.is_high:
            uk = self._slab('KS9K_Dec_Unlock', Y, -7.8, 0.0, 2.2, 5.2, 0.3, -18.95, -18.0)
            self.reg(uk, 'KS9K_Dec_Unlock', S, MAT_CRIMSON, decal=1, bevel=-1)
            for k in range(3):
                kx = -104.2 + k * 0.95
                st = self._extr(f'KS9K_Dec_St_{k}', Y,
                                [(kx, -1.1), (kx + 0.38, -1.1), (kx + 0.85, 1.1), (kx + 0.47, 1.1)],
                                -18.08, -17.80)
                self.reg(st, f'KS9K_Dec_St_{k}', S, MAT_CRIMSON if k == 0 else MAT_ETCH_WHT, decal=1, bevel=-1)
            self.add_stencil_decal('KS9K_Dec_ID',   'KESTREL-9K',  -87.0, 2.25, S, MAT_ETCH_WHT,  'port',  1.75, -17.88, tracking=0.16)
            self.add_stencil_decal('KS9K_Dec_Spec', 'TACTICAL QD', -87.0, 1.48, S, MAT_ETCH_MUTE, 'port', -0.95, -17.88, tracking=0.16)
            self.add_stencil_decal('KS9K_Dec_Stbd', 'KESTREL-9K',  -89.0, 2.05, S, MAT_ETCH_MUTE, 'starboard', 0.0, 17.88, tracking=0.16)

    # ==========================================================================
    # SLOT 2 | VEX-30M HEAVY — NEW LEGENDARY UNIVERSAL SUPPRESSOR (204.0 x Ø43.2 mm!)
    # Upgraded Heavy proportions (X in [-200.0 .. +4.0] mm, Ø43.2 mm octagonal Ti-6Al-4V + DLC cooling armor)
    # + Twin forward side thermal bleed vents exposing burnt-titanium diffuser + 12-port Flow-Through open muzzle
    # + Champagne-TiN HUB collar & 12-facet lock nut + '/// VEX-30M  HEAVY  FLOW-THRU'
    # ==========================================================================
    def build_vex30m_heavy(self):
        S = 2
        nc = 56 if self.is_high else 40
        ns = 20 if self.is_high else 14

        # 1) Heavy Multi-Faceted Aerospace Ti-6Al-4V Octagonal Core Body (X = -192.0 .. -15.5 mm, max Ø 43.2 mm!)
        core = self._sweep('VX30_TiCore', X, [
            (-192.0, oct_pts(19.8, 19.8, 6.4)),
            (-188.5, oct_pts(21.4, 21.4, 6.8)),
            ( -19.5, oct_pts(21.4, 21.4, 6.8)),
            ( -15.5, oct_pts(19.6, 19.6, 6.2)),
        ])
        for sgn in (-1, 1):
            # Port & Starboard armor recess pockets (X=-174..-28)
            self._bool(core, self._slab(f'__vxsp_{sgn}', Y, -101.0, 0.0, 146.0, 18.2, 2.0, sgn * 18.8, sgn * 24.0))
            # Top & Bottom flat spine channels (X=-176..-30)
            self._bool(core, self._slab(f'__vxtp_{sgn}', Z, -103.0, 0.0, 146.0, 13.6, 1.8, sgn * 19.0, sgn * 24.0))
            # NEW LEGENDARY HEAVY FEATURE: Forward side thermal bleed diffuser vent window (X=-186..-176.5) revealing burnt-titanium inner chamber!
            self._bool(core, self._slab(f'__vxbv_{sgn}', Y, -181.2, 0.0, 8.2, 12.0, 1.4, sgn * 15.5, sgn * 24.0))
        # 3 Lower-shoulder CNC cooling lightening pockets (keeps upper-port 45-deg Ti bevel 100% clean for '/// VEX-30M HEAVY'!)
        for xc in (-150.0, -101.0, -52.0):
            for sy in (-1, 1):
                lp = self._slab(f'__vxlp_{xc}_{sy}', Z, xc, 0.0, 32.0, 4.8, 1.0, -2.6, 2.6)
                lp.location = (0.0, sy * 18.0, -18.0)
                lp.rotation_euler = (radians(sy * 45.0), 0.0, 0.0)
                self._bool(core, lp)
        self._bool(core, self._cyl('__vxb', X, 0, 0, 7.6, -204.0, 8.0, nc))
        # Deep flow-through plenum behind the 12 front ports so the burnt-titanium diffuser shines through instead of flat silver core!
        self._bool(core, self._cyl('__vxpl', X, 0, 0, 14.6, -193.0, -187.2, nc))
        self.reg(core, 'VX30_TiCore', S, MAT_VX_TI_RAW, bevel=0.14, segs=3)

        # Inner Burnt-Titanium Thermal Diffuser Drum visible through the forward bleed vent windows!
        diff = self._ring_tube('VX30_BurnDiffuser', X, 0, 0, 16.4, 7.8, -187.5, -175.0, nc)
        self.reg(diff, 'VX30_BurnDiffuser', S, MAT_VX_HEAT_TI, cyl=[X, 0.0, 0.0], bevel=0.05, segs=2)

        # 2) Interlocking Dark-DLC Slotted Cooling Armor Shroud Plates + Champagne-TiN Axial Inlay Rails
        for sgn in (-1, 1):
            y0, y1 = (18.7, 21.65) if sgn > 0 else (-21.65, -18.7)
            plate = self._slab(f'VX30_DLC_SideArmor_{sgn}', Y, -101.0, 0.0, 144.8, 17.6, 1.8, y0, y1)
            for idx, xc in enumerate((-148.0, -101.0, -54.0)):
                for sz in (-1, 1):
                    self._bool(plate, self._slab(f'__vxs_{sgn}_{idx}_{sz}', Y, xc, sz * 4.3, 34.0, 3.6, 1.0, y0 - 1.0, y1 + 1.0))
            self.reg(plate, f'VX30_DLC_SideArmor_{sgn}', S, MAT_VX_DLC, bevel=0.10, segs=3)

            yt0, yt1 = (20.9, 21.74) if sgn > 0 else (-21.74, -20.9)
            rail = self._slab(f'VX30_TiN_SideRail_{sgn}', Y, -101.0, 0.0, 134.0, 1.45, 0.28, yt0, yt1)
            self.reg(rail, f'VX30_TiN_SideRail_{sgn}', S, MAT_VX_TIN_GOLD, bevel=0.04, segs=2)

            z0, z1 = (18.9, 21.60) if sgn > 0 else (-21.60, -18.9)
            tp = self._slab(f'VX30_DLC_Spine_{sgn}', Z, -103.0, 0.0, 144.8, 13.0, 1.6, z0, z1)
            for xc in (-158.0, -137.0, -116.0, -95.0, -74.0, -53.0):
                self._bool(tp, self._slab(f'__vxt_{sgn}_{xc}', Z, xc, 0.0, 11.6, 6.8, 1.1, z0 - 1.0, z1 + 1.0))
            self.reg(tp, f'VX30_DLC_Spine_{sgn}', S, MAT_VX_DLC, bevel=0.09, segs=2)

        # 3) Signature Heavy 12-Port Flow-Through Open Muzzle Cap & Burnt-Titanium Vortex Fins! (X = -200.0 .. -191.5 mm)
        cap = self._sweep('VX30_FlowThruCap', X, [
            (-200.0, oct_pts(17.4, 17.4, 5.5)),
            (-197.6, oct_pts(19.6, 19.6, 6.2)),
            (-191.5, oct_pts(19.9, 19.9, 6.4)),
        ])
        self._bool(cap, self._cyl('__vxcc', X, 0, 0, 15.6, -201.0, -197.8, nc))
        for k in range(12):
            a = k * tau / 12.0
            self._bool(cap, self._cyl(f'__vxfp_{k}', X, 12.3 * cos(a), 12.3 * sin(a), 1.95, -201.5, -190.5, ns))
        self._bool(cap, self._cyl('__vxcb', X, 0, 0, 7.2, -201.5, -188.0, nc))
        self.reg(cap, 'VX30_FlowThruCap', S, MAT_VX_TI_RAW, bevel=0.10, segs=3)

        oring = self._ring_tube('VX30_HeatOuterCupRing', X, 0, 0, 15.7, 14.6, -199.4, -197.0, nc)
        self.reg(oring, 'VX30_HeatOuterCupRing', S, MAT_VX_HEAT_TI, cyl=[X, 0.0, 0.0], bevel=0.05, segs=2)
        inoz = self._ring_tube('VX30_HeatInnerNozzle', X, 0, 0, 9.7, 7.25, -199.2, -194.2, nc)
        self.reg(inoz, 'VX30_HeatInnerNozzle', S, MAT_VX_HEAT_TI, cyl=[X, 0.0, 0.0], bevel=0.06, segs=2)
        bln = self._ring_tube('VX30_OpenBoreLiner', X, 0, 0, 7.6, 7.10, -198.6, -191.0, nc)
        self.reg(bln, 'VX30_OpenBoreLiner', S, MAT_CARBON_BORE, cyl=[X, 0.0, 0.0], bevel=0.03, segs=1)

        for k in range(6):
            a = k * tau / 6.0 + pi / 12.0
            fin = self._slab(f'VX30_VortexFin_{k}', X, 0.0, 0.0, 1.25, 5.0, 0.16, -199.0, -196.8)
            fin.location = (0.0, 12.1 * cos(a), 12.1 * sin(a))
            fin.rotation_euler = (a + radians(15.0), 0.0, 0.0)
            self.reg(fin, f'VX30_VortexFin_{k}', S, MAT_VX_HEAT_TI, bevel=0.03, segs=1)

        # 4) Rear Champagne-TiN 6-Hole HUB Ring + 12-Faceted Heavy Lock Nut + Barrel Seat Collar (X = -16.0 .. +4.0 mm)
        hub_tin = self._ring_tube('VX30_TiN_HUB_Ring', X, 0, 0, 20.4, 12.5, -16.0, -10.5, nc)
        if self.is_high:
            for ang_d in (0, 60, 120, 180, 240, 300):
                sh = self._cyl(f'__vxsh_{ang_d}', Z, -13.25, 0.0, 1.45, 15.0, 22.0, 16)
                sh.rotation_euler = (radians(ang_d), 0, 0)
                self._bool(hub_tin, sh)
        self.reg(hub_tin, 'VX30_TiN_HUB_Ring', S, MAT_VX_TIN_GOLD, cyl=[X, 0.0, 0.0], bevel=0.06, segs=2)

        nut = self._sweep('VX30_HUB_FacetNut', X, [
            (-10.6, circle_pts(0, 0, 19.2, 12, pi / 12.0)),
            ( -9.0, circle_pts(0, 0, 20.6, 12, pi / 12.0)),
            ( -3.0, circle_pts(0, 0, 20.6, 12, pi / 12.0)),
            ( -1.4, circle_pts(0, 0, 18.4, 12, pi / 12.0)),
        ])
        self._bool(nut, self._cyl('__vxnh', X, 0, 0, 11.5, -12.0, 0.0, nc))
        self.reg(nut, 'VX30_HUB_FacetNut', S, MAT_VX_TI_SATIN, cyl=[X, 0.0, 0.0], bevel=0.10, segs=3)

        seat = self._sweep('VX30_BarrelSeatCollar', X, [
            (-1.6, circle_pts(0, 0, 17.6, nc)),
            ( 2.4, circle_pts(0, 0, 16.6, nc)),
            ( 4.0, circle_pts(0, 0, 14.8, nc)),
        ])
        self._bool(seat, self._cyl('__vxs2', X, 0, 0, 10.5, -3.0, 5.5, nc))
        self.reg(seat, 'VX30_BarrelSeatCollar', S, MAT_VX_DLC, cyl=[X, 0.0, 0.0], bevel=0.08, segs=2)

        # 5) High-Poly Dark Laser-Etched Markings on Gleaming Upper-Port 45-deg Titanium Bevel!
        # Upper-port bevel of oct_pts(21.4, 21.4, 6.8): midpoint (-18.0, +18.0), normal (-0.7071, +0.7071)!
        if self.is_high:
            for k in range(3):
                kx = -170.0 + k * 1.65
                st = self._extr(f'VX30_Dec_St_{k}', Z,
                                [(kx, -1.35), (kx + 0.66, -1.35), (kx + 1.55, 1.35), (kx + 0.89, 1.35)],
                                -0.04, 0.14)
                st.rotation_euler = (radians(45.0), 0.0, 0.0)
                st.location = (0.0, -18.0, 18.0)
                col_m = MAT_VX_COBALT if k == 0 else (MAT_VX_TIN_GOLD if k == 1 else MAT_VX_DLC)
                self.reg(st, f'VX30_Dec_St_{k}', S, col_m, decal=1, bevel=-1)

            v_loc = lambda cx: (cx, -18.0 - 0.7071 * 0.08, 18.0 + 0.7071 * 0.08)
            self.add_stencil_decal('VX30_Dec_ID',    'VEX-30M',   -142.0, 3.40, S, MAT_VX_ETCH_DRK, rot_x=45.0, loc_override=v_loc(-142.0), tracking=0.20)
            self.add_stencil_decal('VX30_Dec_Heavy', 'HEAVY',      -94.0, 2.55, S, MAT_VX_ETCH_DRK, rot_x=45.0, loc_override=v_loc(-94.0),  tracking=0.22)
            self.add_stencil_decal('VX30_Dec_Flow',  'FLOW-THRU',  -48.0, 2.15, S, MAT_VX_ETCH_DRK, rot_x=45.0, loc_override=v_loc(-48.0),  tracking=0.16)

            # Starboard mirrored ID
            vs_loc = lambda cx: (cx, 18.0 + 0.7071 * 0.08, 18.0 + 0.7071 * 0.08)
            self.add_stencil_decal('VX30_Dec_Stbd',  'VEX-30M',   -101.0, 3.10, S, MAT_VX_ETCH_DRK, rot_x=45.0, rot_z=180.0, loc_override=vs_loc(-101.0), tracking=0.20)

    def export_npz(self, npz_path, json_path):
        dg = bpy.context.evaluated_depsgraph_get()
        all_p, all_f, all_n, all_m, all_i, all_s = [], [], [], [], [], []
        v_off = 0
        meta = []
        for oi_idx, (ob, info) in enumerate(self.parts):
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            bm = bmesh.new(); bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
            bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-4)
            bmesh.ops.triangulate(bm, faces=list(bm.faces))
            if info['decal'] == 0 and 'DiagKnurl' not in info['name']:
                bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
                for e in bm.edges:
                    if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.56:
                        e.smooth = False
            bm.to_mesh(me); bm.free()
            me.transform(ob.matrix_world)
            me.update()
            n_v = len(me.vertices)
            n_p = len(me.polygons)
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
        counts = [sum(len(x) for x, s in zip(all_f, all_s) if s[0] == k) for k in (0, 1, 2)]
        return counts

def run_build(dst, work):
    t0 = time.time()
    for is_high, tag in ((True, 'high'), (False, 'low')):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.preferences.filepaths.save_version = 0
        sc = bpy.context.scene
        sc.unit_settings.system = 'METRIC'
        sc.unit_settings.scale_length = 0.001
        sc.unit_settings.length_unit = 'MILLIMETERS'

        b = Builder(is_high=is_high)
        b.build_nt4s()
        b.build_kestrel9k()
        b.build_vex30m_heavy()
        c0, c1, c2 = b.export_npz(work / f'{tag}.npz', work / f'{tag}.json')
        print(f'SUP_{tag.upper()}_DONE | NT4-S={c0} | KESTREL-9K={c1} | VEX-30M_Heavy={c2} | {time.time()-t0:.1f}s', flush=True)
        if is_high:
            bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'Suppressors_High.blend'))

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    dst, work = Path(args[0]).resolve(), Path(args[1]).resolve()
    dst.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    run_build(dst, work)
