"""M7-3B & KRS-42 Model R2 | Step 1: High-Poly & Clean Low-Poly LOD0 CAD Mesh Authoring.
Canonical coordinate system (millimeters, scale_length=0.001, matching Concept R1 1:1):
  -X : Muzzle outlet (forward downrange)
  +X : Barrel rear thread collar (inlet)
  -Y : Port (left side of weapon facing hero camera)
  +Z : Top (12 o'clock TDC vents / tuning strip)

Exports two independent PBR slots (so each muzzle brake is a single 1-draw-call 4K PBR asset):
  Slot 0 : M_M73B_Brake_4K (M7-3B Tactical 3-Chamber Muzzle Brake, `brake`)
  Slot 1 : M_KRS42_Comp_4K (KRS-42 Competition Ti-6Al-4V Brake, `titanium_brake`)

Outputs:
  - <work>/high.npz, high.json
  - <work>/low.npz,  low.json
  - <dst>/MuzzleBrakes_High.blend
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

# Material IDs (1..18) — synced 1:1 with mb_bake.py PALETTE
MAT_M7_STEEL      = 1   # Nitrided 4140 ordnance steel
MAT_M7_DLC        = 2   # Deep DLC graphite crown & rear collar
MAT_M7_GUNMETAL   = 3   # Bright gunmetal CNC chamber ribs & knurl
MAT_M7_SCORCH     = 4   # Scorched internal gas deflector vanes
MAT_M7_CARBON     = 5   # Matte carbon-fouled bore throat
MAT_M7_STAINLESS  = 6   # Machined stainless crush washer
MAT_M7_CRIMSON    = 7   # Tactical crimson TDC index stripe
MAT_M7_ETCH_WHT   = 8   # Bright white laser cut-stencil ('M7-3B')
MAT_M7_ETCH_MUTE  = 9   # Muted technical laser etch ('TACTICAL / MULTI-CAL')
MAT_M7_ADAPTER    = 10  # Reserved strip: nitrided barrel adapter collar

MAT_KRS_TI_RAW    = 11  # Raw CNC-machined Ti-6Al-4V titanium prism
MAT_KRS_TI_SATIN  = 12  # Bead-blasted satin titanium crown & jam nut
MAT_KRS_DLC_RIM   = 13  # Dark-DLC interlocking port bezels & top tuning bar
MAT_KRS_TIN_GOLD  = 14  # Champagne-TiN lock ring, hex grub screws & rim accents
MAT_KRS_HEAT_TI   = 15  # Heat-anodized titanium baffles & crown lip (X-gradient in baker!)
MAT_KRS_COBALT    = 16  # Heat-cobalt accent lead stripe
MAT_KRS_ETCH_DRK  = 17  # Deep dark laser etch on raw titanium ('KRS-42 TI-6AL-4V COMP 3G')
MAT_KRS_ADAPTER   = 18  # Reserved strip: satin Ti-6Al-4V barrel adapter collar

# ==============================================================================
# Parametric Solid CAD Helpers (identical geometry math to Concept R1!)
# ==============================================================================
def xyz(axis, d, u, v):
    return (d, u, v) if axis == X else (u, d, v) if axis == Y else (u, v, d)

def circle_pts(cx, cy, r, n=64, phase=0.0):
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

def mb_oct_sec(rx, rz, ch):
    return [
        (-rx + ch, -rz), ( rx - ch, -rz),
        ( rx, -rz + ch), ( rx,  rz - ch),
        ( rx - ch,  rz), (-rx + ch,  rz),
        (-rx,  rz - ch), (-rx, -rz + ch),
    ]

def cb_prism_sec(rx, rz, top_w, side_h):
    return [
        (-top_w, -rz), ( top_w, -rz),
        ( rx, -side_h), ( rx,  side_h),
        ( top_w,  rz), (-top_w,  rz),
        (-rx,  side_h), (-rx, -side_h),
    ]

class Builder:
    def __init__(self, is_high):
        self.is_high = is_high
        self.parts = []  # (ob, meta_dict)

    def _mk_mesh(self, name, verts, faces):
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    def _finish(self, ob, bevel=0.14, segs=3, angle=28.0):
        for p in ob.data.polygons:
            p.use_smooth = True
        bpy.context.view_layer.objects.active = ob
        if bevel > 0.0:
            # Low-poly keeps single-segment chamfer bevel (clean silhouette, low tri count);
            # High-poly gets full smooth 3-segment CNC bevel!
            use_segs = segs if self.is_high else 1
            use_w = bevel if self.is_high else bevel * 0.85
            if use_w >= 0.045 or self.is_high:
                m = ob.modifiers.new('Bevel', 'BEVEL')
                m.width = use_w
                m.segments = use_segs
                m.limit_method = 'ANGLE'
                m.angle_limit = radians(angle)
                m.harden_normals = False
                bpy.ops.object.modifier_apply(modifier=m.name)
        w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
        w.keep_sharp = True
        w.weight = 100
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
        hole = self._cyl('__h', axis, cx, cy, r_in, a - 1.0, c + 1.0, n)
        self._bool(o, hole, 'DIFFERENCE')
        return o

    def reg(self, ob, name, slot, mat_id, decal=0, cyl=None, bevel=0.0, segs=3, angle=28.0):
        if bevel >= 0.0 and decal == 0:
            self._finish(ob, bevel, segs, angle)
        ob.name = name
        self.parts.append((ob, {
            'name': name,
            'slot': slot,
            'mat': mat_id,
            'decal': decal,
            'cyl': cyl,
        }))
        return ob

    def add_stencil_decal(self, name, text, cx, height, slot, mat_id, plane='top',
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
        elif plane == 'top':
            ob.rotation_euler = (0.0, 0.0, radians(rot_z))
            ob.location = (cx, cy_or_z, d_surf + depth * 0.35)
        bpy.ops.object.select_all(action='DESELECT')
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.convert(target='MESH')
        ob.select_set(False)
        for p in ob.data.polygons:
            p.use_smooth = False
        self.parts.append((ob, {'name': name, 'slot': slot, 'mat': mat_id, 'decal': 1, 'cyl': None}))
        return ob

    def build_m73b(self):
        """Slot 0: M7-3B Tactical 3-Chamber Muzzle Brake (X in [-68.0 .. +10.0] mm, Ø 32.4 mm)."""
        S = 0
        n_cyl = 48 if self.is_high else 32
        n_sm  = 24 if self.is_high else 16

        # 1) Main Octagonal-Sculpted Tactical Body
        body = self._sweep('M73B_MainBody', X, [
            (-63.2, mb_oct_sec(14.5, 13.8, 4.4)),
            (-61.2, mb_oct_sec(16.1, 15.2, 4.8)),
            (-11.5, mb_oct_sec(16.2, 15.2, 4.8)),
            ( -7.5, mb_oct_sec(15.2, 14.5, 4.4)),
            ( -4.2, mb_oct_sec(13.8, 13.8, 4.1)),
        ])
        for idx, xc in enumerate((-51.0, -35.8, -20.6)):
            outer_p = [
                (xc - 6.0, -8.8), (xc + 5.2, -8.8),
                (xc + 6.4, -7.2), (xc + 6.4,  7.2),
                (xc + 5.2,  8.8), (xc - 6.0,  8.8),
                (xc - 6.8,  7.2), (xc - 6.8, -7.2),
            ]
            for sgn in (-1, 1):
                self._bool(body, self._extr(f'__mr_{idx}_{sgn}', Y, outer_p, sgn * 14.3, sgn * 18.0))
            w_ch, h_ch = (9.4 if idx < 2 else 8.8), 14.4
            port_pts = [
                (xc - w_ch * 0.5 + 1.0, -h_ch * 0.5), (xc + w_ch * 0.5 - 1.0, -h_ch * 0.5),
                (xc + w_ch * 0.5, -h_ch * 0.5 + 1.2), (xc + w_ch * 0.5,  h_ch * 0.5 - 1.2),
                (xc + w_ch * 0.5 - 1.0,  h_ch * 0.5), (xc - w_ch * 0.5 + 1.0,  h_ch * 0.5),
                (xc - w_ch * 0.5,  h_ch * 0.5 - 1.2), (xc - w_ch * 0.5, -h_ch * 0.5 + 1.2),
            ]
            self._bool(body, self._extr(f'__mp_{idx}', Y, port_pts, -20.0, 20.0))

        # 6 Top anti-muzzle-rise compensator ports
        for vx in (-51.0, -35.8, -20.6):
            for vy in (-3.6, 3.6):
                self._bool(body, self._cyl(f'__mtv_{vx}_{vy}', Z, vx, vy, 1.55, 4.0, 18.0, n_sm))

        # Twin lower side lightening flutes
        for sgn in (-1, 1):
            fl = self._slab(f'__mfl_{sgn}', Z, -35.8, 0.0, 42.0, 2.4, 0.5, -2.5, 2.5)
            fl.location = (0.0, sgn * 13.8, -12.8)
            fl.rotation_euler = (radians(-sgn * 45.0), 0.0, 0.0)
            self._bool(body, fl)

        # Central bullet bore
        self._bool(body, self._cyl('__mbore', X, 0.0, 0.0, 5.70, -70.0, 14.0, n_cyl))
        self.reg(body, 'M73B_MainBody', S, MAT_M7_STEEL, bevel=0.14, segs=3)

        # 2) Swept Internal Gas Deflector Vanes & Bore Dividers
        for idx, xc in enumerate((-51.0, -35.8, -20.6)):
            for sgn in (-1, 1):
                vane = self._extr(f'M73B_Vane_{idx}_{sgn}', Z, [
                    (xc - 4.7, sgn * 6.2), (xc - 3.3, sgn * 6.2),
                    (xc - 1.5, sgn * 13.4), (xc - 3.0, sgn * 13.8),
                ], -6.6, 6.6)
                self.reg(vane, f'M73B_Vane_{idx}_{sgn}', S, MAT_M7_SCORCH, bevel=0.06, segs=2)
            if idx < 2:
                div = self._ring_tube(f'M73B_Divider_{idx}', X, 0.0, 0.0, 8.2, 5.72, xc + 4.4, xc + 7.2, n_sm)
                self.reg(div, f'M73B_Divider_{idx}', S, MAT_M7_SCORCH, cyl=[X, 0.0, 0.0], bevel=0.05, segs=2)

        # 3) Machined Gunmetal Chamber Bridge Cheek Ribs (frame the 3 lateral ports cleanly below Z=+9.6mm so upper bevel & top ID stay 100% unbroken!)
        for idx, bx in enumerate((-58.2, -43.4, -28.2, -13.4)):
            rib = self._sweep(f'M73B_Rib_{idx}', X, [
                (bx - 1.15, mb_oct_sec(16.28, 15.28, 4.82)),
                (bx + 1.15, mb_oct_sec(16.28, 15.28, 4.82)),
            ])
            self._bool(rib, self._cyl(f'__rb_{idx}', X, 0.0, 0.0, 14.6, bx - 2.0, bx + 2.0, n_cyl))
            self._bool(rib, self._slab(f'__rtop_{idx}', Z, bx, 0.0, 6.0, 38.0, 0.0, 9.8, 20.0))
            self.reg(rib, f'M73B_Rib_{idx}', S, MAT_M7_GUNMETAL, bevel=0.05, segs=2)

        # 4) Tactical 4-Prong Stand-Off Muzzle Crown (2 orthogonal diametral cuts carve 4 clean prongs with zero coplanar overlap!)
        crown = self._ring_tube('M73B_Crown', X, 0.0, 0.0, 14.6, 7.6, -68.0, -62.2, n_cyl)
        for ang_d in (45, 135):
            nb = self._slab(f'__cn_{ang_d}', X, 0.0, 0.0, 6.4, 34.0, 0.8, -69.0, -65.2)
            nb.rotation_euler = (radians(ang_d), 0.0, 0.0)
            self._bool(crown, nb)
        self.reg(crown, 'M73B_Crown', S, MAT_M7_DLC, cyl=[X, 0.0, 0.0], bevel=0.10, segs=3)

        throat = self._ring_tube('M73B_CrownThroat', X, 0.0, 0.0, 8.8, 5.75, -67.2, -62.5, n_cyl)
        self.reg(throat, 'M73B_CrownThroat', S, MAT_M7_CARBON, cyl=[X, 0.0, 0.0], bevel=0.06, segs=2)

        # 5) 36-Tooth Micro-Knurled Index Band (High has true 72-pt teeth; Low has clean 36-gon drum so normal+height bakes crisp!)
        if self.is_high:
            n_k = 72
            k_pts = [((14.25 if i % 2 == 0 else 13.70) * cos(i * tau / n_k),
                      (14.25 if i % 2 == 0 else 13.70) * sin(i * tau / n_k)) for i in range(n_k)]
            knurl = self._extr('M73B_IndexKnurl', X, k_pts, -5.8, -1.6)
            self._bool(knurl, self._cyl('__mkh', X, 0.0, 0.0, 6.2, -7.0, 0.0, n_cyl))
            self.reg(knurl, 'M73B_IndexKnurl', S, MAT_M7_GUNMETAL, cyl=[X, 0.0, 0.0], bevel=0.04, segs=2)
        else:
            knurl = self._ring_tube('M73B_IndexKnurl', X, 0.0, 0.0, 14.08, 6.2, -5.8, -1.6, 36)
            self.reg(knurl, 'M73B_IndexKnurl', S, MAT_M7_GUNMETAL, cyl=[X, 0.0, 0.0], bevel=0.06, segs=1)

        # 6) Rear Stepped Barrel Mount Collar with Wrench Flats
        collar = self._sweep('M73B_RearCollar', X, [
            (-1.8, circle_pts(0.0, 0.0, 12.6, n_cyl)),
            ( 0.6, circle_pts(0.0, 0.0, 13.9, n_cyl)),
            ( 7.6, circle_pts(0.0, 0.0, 13.9, n_cyl)),
            ( 9.2, circle_pts(0.0, 0.0, 12.6, n_cyl)),
        ])
        for sgn in (-1, 1):
            self._bool(collar, self._slab(f'__mwf_{sgn}', Y, 4.1, 0.0, 6.4, 28.0, 0.6, sgn * 12.2, sgn * 16.0))
        self._bool(collar, self._cyl('__mch', X, 0.0, 0.0, 6.1, -3.0, 11.0, n_cyl))
        self.reg(collar, 'M73B_RearCollar', S, MAT_M7_DLC, cyl=[X, 0.0, 0.0], bevel=0.10, segs=3)

        washer = self._ring_tube('M73B_CrushWasher', X, 0.0, 0.0, 13.1, 7.2, 9.1, 10.0, n_cyl)
        self.reg(washer, 'M73B_CrushWasher', S, MAT_M7_STAINLESS, cyl=[X, 0.0, 0.0], bevel=0.05, segs=2)

        # 7) High-Poly Solid Cut-Stencil Markings & Crimson TDC Index (baked razor-sharp into 4K PBR!)
        if self.is_high:
            # Upper-port 45-deg bevel markings: midpoint (-13.8, +12.8), normal (-0.7071, +0.7071)
            for k in range(3):
                kx = -55.2 + k * 1.15
                st = self._extr(f'M73B_PortStripe_{k}', Z,
                                [(kx, -0.82), (kx + 0.46, -0.82), (kx + 1.02, 0.82), (kx + 0.56, 0.82)],
                                -0.04, 0.14)
                st.rotation_euler = (radians(45.0), 0.0, 0.0)
                st.location = (0.0, -13.8, 12.8)
                self.reg(st, f'M73B_PortStripe_{k}', S, MAT_M7_CRIMSON if k == 0 else MAT_M7_ETCH_WHT, decal=1, bevel=-1)

            b_loc = lambda cx: (cx, -13.8 - 0.7071 * 0.08, 12.8 + 0.7071 * 0.08)
            self.add_stencil_decal('M73B_Dec_ID',   'M7-3B',     -45.5, 2.05, S, MAT_M7_ETCH_WHT,  rot_x=45.0, loc_override=b_loc(-45.5), tracking=0.22)
            self.add_stencil_decal('M73B_Dec_Spec', 'TACTICAL',  -29.8, 1.38, S, MAT_M7_ETCH_MUTE, rot_x=45.0, loc_override=b_loc(-29.8), tracking=0.18)
            self.add_stencil_decal('M73B_Dec_Cal',  'MULTI-CAL', -16.8, 1.18, S, MAT_M7_ETCH_MUTE, rot_x=45.0, loc_override=b_loc(-16.8), tracking=0.16)

            # Starboard upper 45-deg bevel subtle mirrored designation so both left & right sides look complete!
            s_loc = lambda cx: (cx, 13.8 + 0.7071 * 0.08, 12.8 + 0.7071 * 0.08)
            self.add_stencil_decal('M73B_Dec_StbdID', 'M7-3B',   -35.8, 1.85, S, MAT_M7_ETCH_MUTE, rot_x=45.0, rot_z=180.0, loc_override=s_loc(-35.8), tracking=0.22)

            # Top 12 o'clock crimson TDC index stripe + 'M7-3B • 3C'
            tdc = self._slab('M73B_Dec_TDC', Z, -9.8, 0.0, 1.3, 5.2, 0.25, 15.10, 15.36)
            self.reg(tdc, 'M73B_Dec_TDC', S, MAT_M7_CRIMSON, decal=1, bevel=-1)
            self.add_stencil_decal('M73B_Dec_Top', 'M7-3B • 3C', -28.2, 1.55, S, MAT_M7_ETCH_WHT, plane='top', cy_or_z=0.0, d_surf=15.22, tracking=0.18)

    def build_krs42(self):
        """Slot 1: KRS-42 Competition Ti-6Al-4V Brake (X in [-72.5 .. +2.0] mm, W 36.4 x H 32.0 mm)."""
        S = 1
        n_cyl = 48 if self.is_high else 32
        n_sm  = 24 if self.is_high else 16
        cb_chambers = (-56.4, -39.6, -22.8)

        # 1) Multi-Faceted Aerospace Raw Titanium Prism Body
        body = self._sweep('KRS42_TitaniumPrism', X, [
            (-68.2, cb_prism_sec(16.6, 14.6,  8.6,  8.2)),
            (-65.8, cb_prism_sec(18.1, 15.9,  9.8,  9.2)),
            (-13.0, cb_prism_sec(18.2, 16.0,  9.8,  9.2)),
            ( -9.2, cb_prism_sec(16.2, 14.8,  8.6,  8.4)),
        ])
        for idx, xc in enumerate(cb_chambers):
            bezel_rec = [
                (xc - 7.1, -9.2), (xc + 6.3, -9.2),
                (xc + 7.4, -7.8), (xc + 7.4,  7.8),
                (xc + 6.3,  9.2), (xc - 7.1,  9.2),
                (xc - 7.8,  7.8), (xc - 7.8, -7.8),
            ]
            for sgn in (-1, 1):
                self._bool(body, self._extr(f'__kbr_{idx}_{sgn}', Y, bezel_rec, sgn * 15.2, sgn * 20.0))
            port_in = [
                (xc - 5.4, -7.6), (xc + 4.8, -7.6),
                (xc + 5.8, -6.4), (xc + 5.8,  6.4),
                (xc + 4.8,  7.6), (xc - 5.4,  7.6),
                (xc - 6.1,  6.4), (xc - 6.1, -6.4),
            ]
            self._bool(body, self._extr(f'__kp_{idx}', Y, port_in, -22.0, 22.0))
            for sgn_y in (-1, 1):
                cf = self._slab(f'__ksh_{idx}_{sgn_y}', Z, xc - 0.3, 0.0, 11.4, 4.4, 0.8, -2.8, 2.8)
                cf.location = (0.0, sgn_y * 14.0, -12.6)
                cf.rotation_euler = (radians(sgn_y * 39.0), 0.0, 0.0)
                self._bool(body, cf)

        self._bool(body, self._slab('__ktop', Z, -39.6, 0.0, 48.0, 7.6, 1.4, 14.7, 17.5))
        self._bool(body, self._cyl('__kbore', X, 0.0, 0.0, 6.0, -75.0, 6.0, n_cyl))
        self.reg(body, 'KRS42_TitaniumPrism', S, MAT_KRS_TI_RAW, bevel=0.14, segs=3)

        # 2) Signature Dark-DLC Interlocking Perimeter Port-Frame Bezels ("嵌边围住侧向排气孔"!)
        for idx, xc in enumerate(cb_chambers):
            out_b = [
                (xc - 7.0, -9.05), (xc + 6.2, -9.05),
                (xc + 7.25, -7.70), (xc + 7.25,  7.70),
                (xc + 6.2,  9.05), (xc - 7.0,  9.05),
                (xc - 7.65,  7.70), (xc - 7.65, -7.70),
            ]
            in_b = [
                (xc - 5.3, -7.45), (xc + 4.7, -7.45),
                (xc + 5.7, -6.25), (xc + 5.7,  6.25),
                (xc + 4.7,  7.45), (xc - 5.3,  7.45),
                (xc - 6.0,  6.25), (xc - 6.0, -6.25),
            ]
            for sgn in (-1, 1):
                y0, y1 = (15.1, 18.42) if sgn > 0 else (-18.42, -15.1)
                bz = self._extr(f'KRS42_Bezel_{idx}_{sgn}', Y, out_b, y0, y1)
                self._bool(bz, self._extr(f'__kbh_{idx}_{sgn}', Y, in_b, y0 - 1.0, y1 + 1.0))
                self.reg(bz, f'KRS42_Bezel_{idx}_{sgn}', S, MAT_KRS_DLC_RIM, bevel=0.11, segs=3)

                # Champagne-TiN micro inlay bars on High (baked cleanly onto the DLC bezel lip!)
                if self.is_high:
                    yt0, yt1 = (17.55, 18.50) if sgn > 0 else (-18.50, -17.55)
                    for sz in (-1, 1):
                        inlay = self._slab(f'KRS42_Dec_Rim_{idx}_{sgn}_{sz}', Y, xc - 0.3, sz * 8.25, 8.8, 0.54, 0.12, yt0, yt1)
                        self.reg(inlay, f'KRS42_Dec_Rim_{idx}_{sgn}_{sz}', S, MAT_KRS_TIN_GOLD, decal=1, bevel=-1)

        # 3) Heat-Anodized Swept-Chevron Internal Competition Baffle Blades & Dividers
        for idx, xc in enumerate(cb_chambers):
            for sgn in (-1, 1):
                vane = self._extr(f'KRS42_Baffle_{idx}_{sgn}', Z, [
                    (xc - 5.2, sgn * 6.4), (xc - 3.6, sgn * 6.4),
                    (xc - 0.8, sgn * 14.8), (xc - 2.6, sgn * 15.2),
                ], -7.3, 7.3)
                self.reg(vane, f'KRS42_Baffle_{idx}_{sgn}', S, MAT_KRS_HEAT_TI, bevel=0.07, segs=2)
            if idx < 2:
                core = self._ring_tube(f'KRS42_Core_{idx}', X, 0.0, 0.0, 8.8, 6.02, xc + 5.2, xc + 8.6, n_sm)
                self.reg(core, f'KRS42_Core_{idx}', S, MAT_KRS_HEAT_TI, cyl=[X, 0.0, 0.0], bevel=0.05, segs=2)

        # 4) Top Competition 4-Port Adjustable Gas Tuning Strip + 4 Hex-Socket TiN Grub Screws
        tbar = self._slab('KRS42_TopTuningBar', Z, -39.6, 0.0, 47.4, 7.1, 1.2, 14.5, 15.45)
        self.reg(tbar, 'KRS42_TopTuningBar', S, MAT_KRS_DLC_RIM, bevel=0.06, segs=2)
        for ti, tx in enumerate((-56.4, -45.2, -34.0, -22.8)):
            tr = self._ring_tube(f'KRS42_TuneRing_{ti}', Z, tx, 0.0, 2.55, 1.80, 15.30, 15.65, n_sm)
            self.reg(tr, f'KRS42_TuneRing_{ti}', S, MAT_KRS_TI_SATIN, cyl=[Z, tx, 0.0], bevel=0.04, segs=2)
            # High has true recessed hex socket; Low has clean cylindrical grub screw cap so normal+AO bakes crisp!
            if self.is_high:
                gr = self._cyl(f'KRS42_TuneGrub_{ti}', Z, tx, 0.0, 1.72, 14.35, 15.80, 24)
                hx = self._extr(f'__khx_{ti}', Z, circle_pts(tx, 0.0, 0.96, 6, pi / 6.0), 14.90, 16.20)
                self._bool(gr, hx)
                self.reg(gr, f'KRS42_TuneGrub_{ti}', S, MAT_KRS_TIN_GOLD, cyl=[-1, tx, 0.0], bevel=0.03, segs=2)
            else:
                gr = self._cyl(f'KRS42_TuneGrub_{ti}', Z, tx, 0.0, 1.72, 15.25, 15.72, 16)
                self.reg(gr, f'KRS42_TuneGrub_{ti}', S, MAT_KRS_TIN_GOLD, cyl=[-1, tx, 0.0], bevel=0.04, segs=1)

        # 5) Multi-Stepped Faceted Competition Muzzle Crown (X = -72.5 .. -67.8 mm)
        crown = self._sweep('KRS42_CompCrown', X, [
            (-72.5, cb_prism_sec(14.8, 13.0, 7.6, 7.2)),
            (-71.2, cb_prism_sec(16.2, 14.3, 8.4, 8.0)),
            (-68.0, cb_prism_sec(16.6, 14.6, 8.6, 8.2)),
        ])
        self._bool(crown, self._cyl('__kcup', X, 0.0, 0.0, 10.6, -73.5, -70.6, n_cyl))
        self._bool(crown, self._cyl('__kcb', X, 0.0, 0.0, 6.0, -74.0, -66.0, n_cyl))
        self.reg(crown, 'KRS42_CompCrown', S, MAT_KRS_TI_SATIN, bevel=0.10, segs=3)

        cring = self._ring_tube('KRS42_CrownRing', X, 0.0, 0.0, 10.5, 6.1, -71.2, -68.2, n_cyl)
        self.reg(cring, 'KRS42_CrownRing', S, MAT_KRS_HEAT_TI, cyl=[X, 0.0, 0.0], bevel=0.06, segs=2)
        cbore = self._ring_tube('KRS42_CrownBore', X, 0.0, 0.0, 6.8, 6.02, -70.8, -67.8, n_cyl)
        self.reg(cbore, 'KRS42_CrownBore', S, MAT_M7_CARBON, cyl=[X, 0.0, 0.0], bevel=0.03, segs=1)

        # 6) Champagne-TiN Lock Ring (4 spanner holes) & 10-Faceted Competition Jam Nut
        tlock = self._ring_tube('KRS42_TiN_LockCollar', X, 0.0, 0.0, 15.35, 11.0, -9.6, -6.4, n_cyl)
        if self.is_high:
            for ang_d in (0, 90, 180, 270):
                sh = self._cyl(f'__ksh_{ang_d}', Z, -8.0, 0.0, 1.15, 12.0, 17.0, 16)
                sh.rotation_euler = (radians(ang_d), 0.0, 0.0)
                self._bool(tlock, sh)
        self.reg(tlock, 'KRS42_TiN_LockCollar', S, MAT_KRS_TIN_GOLD, cyl=[X, 0.0, 0.0], bevel=0.06, segs=2)

        nut = self._sweep('KRS42_FacetJamNut', X, [
            (-6.5, circle_pts(0.0, 0.0, 14.0, 10, pi / 10.0)),
            (-5.2, circle_pts(0.0, 0.0, 15.1, 10, pi / 10.0)),
            ( 0.6, circle_pts(0.0, 0.0, 15.1, 10, pi / 10.0)),
            ( 2.0, circle_pts(0.0, 0.0, 13.6, 10, pi / 10.0)),
        ])
        self._bool(nut, self._cyl('__knh', X, 0.0, 0.0, 11.0, -8.0, 3.5, n_cyl))
        self.reg(nut, 'KRS42_FacetJamNut', S, MAT_KRS_TI_SATIN, cyl=[X, 0.0, 0.0], bevel=0.10, segs=3)

        # 7) High-Poly Cut-Stencil Markings on Upper-Port 39-deg Raw Titanium Bevel (baked into 4K!)
        if self.is_high:
            for k in range(3):
                kx = -60.5 + k * 1.25
                st = self._extr(f'KRS42_Dec_Stripe_{k}', Z,
                                [(kx, -0.95), (kx + 0.52, -0.95), (kx + 1.18, 0.95), (kx + 0.66, 0.95)],
                                -0.04, 0.14)
                st.rotation_euler = (radians(39.0), 0.0, 0.0)
                st.location = (0.0, -14.0, 12.6)
                self.reg(st, f'KRS42_Dec_Stripe_{k}', S, MAT_KRS_COBALT if k == 0 else MAT_KRS_DLC_RIM, decal=1, bevel=-1)

            k_loc = lambda cx: (cx, -14.0 - 0.629 * 0.08, 12.6 + 0.777 * 0.08)
            self.add_stencil_decal('KRS42_Dec_ID',   'KRS-42',    -48.5, 2.28, S, MAT_KRS_ETCH_DRK, rot_x=39.0, loc_override=k_loc(-48.5), tracking=0.20)
            self.add_stencil_decal('KRS42_Dec_Mat',  'TI-6AL-4V', -30.5, 1.60, S, MAT_KRS_ETCH_DRK, rot_x=39.0, loc_override=k_loc(-30.5), tracking=0.18)
            self.add_stencil_decal('KRS42_Dec_Comp', 'COMP 3G',   -16.2, 1.32, S, MAT_KRS_ETCH_DRK, rot_x=39.0, loc_override=k_loc(-16.2), tracking=0.18)

            # Starboard upper 39-deg bevel mirrored ID
            ks_loc = lambda cx: (cx, 14.0 + 0.629 * 0.08, 12.6 + 0.777 * 0.08)
            self.add_stencil_decal('KRS42_Dec_StbdID', 'KRS-42', -39.6, 2.05, S, MAT_KRS_ETCH_DRK, rot_x=39.0, rot_z=180.0, loc_override=ks_loc(-39.6), tracking=0.20)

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
            if info['decal'] == 0:
                bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
                # Mark >32 deg creases sharp so flat CNC top/bevel decks around circular vent holes never pinch!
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
            pts = np.empty(n_v * 3, dtype='f')
            me.vertices.foreach_get('co', pts)
            pts = pts.reshape(-1, 3)

            tris = np.empty(n_p * 3, dtype='i')
            me.polygons.foreach_get('vertices', tris)
            tris = tris.reshape(-1, 3) + v_off

            lnorm = np.empty(n_p * 9, dtype='f')
            me.corner_normals.foreach_get('vector', lnorm)
            lnorm = lnorm.reshape(-1, 3, 3)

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
        s0 = sum(len(x) for x, s in zip(all_f, all_s) if s[0] == 0)
        s1 = sum(len(x) for x, s in zip(all_f, all_s) if s[0] == 1)
        return s0, s1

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
        b.build_m73b()
        b.build_krs42()
        s0, s1 = b.export_npz(work / f'{tag}.npz', work / f'{tag}.json')
        print(f'MB_{tag.upper()}_DONE | M7-3B={s0} tris | KRS-42={s1} tris | {time.time()-t0:.1f}s', flush=True)
        if is_high:
            bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'MuzzleBrakes_High.blend'))

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    dst, work = Path(args[0]).resolve(), Path(args[1]).resolve()
    dst.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    run_build(dst, work)
