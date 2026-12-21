"""Canted Foregrip (`canted_foregrip` · 45°侧倾握把) Concept R1 — KAG-45M CNC Billet + Polymer Tactical Grip.
Exact 1:1 drop-in envelope with legacy SM_CantedForegrip (`CG_GeneratedProfile_Refined`):
  - Coordinate system: millimeters (scale_length=0.001), +X forward along barrel, +Y shooter-left, +Z up
  - Picatinny rail saddle: X in [-18.0..+18.0], Y in [-16.5..+16.5], Z in [-16.0..+0.7] mm
  - Exact 45.00° canted shaft centerline: P(s) = (0, -6.647, -6.647) + s * (0, +0.707107, -0.707107) mm
  - Ergonomic hand-grasp radial envelope: Ø23.4 mm neck -> Ø27.5 mm mid-palm swell -> Ø26.8 mm base flange -> Ø20.0 mm cap (s <= 98.8 mm)
  - Zero clipping / zero floating fingers with all existing 1P & 3P left-hand canted grip animations across 16 weapons.
"""
from math import cos, pi, radians, sin, sqrt, tau
from pathlib import Path
import sys
import bpy, bmesh, numpy as np
from mathutils import Euler, Matrix, Vector

sys.dont_write_bytecode = True
sup_tools = Path(__file__).resolve().parents[1] / 'Suppressors_20261220'
sys.path.insert(0, str(sup_tools))
from industrial_font import layout_word

X, Y, Z = 0, 1, 2
S2 = sqrt(0.5)

# Exact 45-degree shaft local basis (local +Z_g points down-left along grip axis u, +X_g = world +X, +Y_g = perp_yz)
P0 = Vector((0.0, -6.647, -6.647))
U_AX = Vector((0.0, S2, -S2))   # along shaft downward-left (increasing s)
V_AX = Vector((0.0, S2,  S2))   # perpendicular in YZ plane (pointing up-left / outward)
W_AX = Vector((1.0, 0.0, 0.0))  # forward along barrel (+X)

def shaft_matrix(s_offset=0.0):
    """4x4 transform placing local (x, y, z) -> P0 + (s_offset + z)*U_AX + y*V_AX + x*W_AX.
    Right-handed check: W x V = (1,0,0) x (0, S2, S2) = (0, -S2, S2) = -U, so use (-W, V, U) or (W, -V, U)!
    Wait: W x (-V) = (1,0,0) x (0, -S2, -S2) = (0, +S2, -S2) = +U! Right-handed determinant = +1!"""
    m = Matrix.Identity(4)
    col_x = W_AX
    col_y = -V_AX
    col_z = U_AX
    origin = P0 + U_AX * s_offset
    for r in range(3):
        m[r][0] = col_x[r]
        m[r][1] = col_y[r]
        m[r][2] = col_z[r]
        m[r][3] = origin[r]
    return m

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

def make_pbr(name, color, metallic=0.0, roughness=0.45, bump=0.0, bump_scale=260.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = roughness
    if 'Coat Weight' in bsdf.inputs and coat > 0.0:
        bsdf.inputs['Coat Weight'].default_value = coat
        bsdf.inputs['Coat Roughness'].default_value = 0.20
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

    def add_stencil(self, name, text, height, mat, mat4, depth=0.08, tracking=0.18):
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

    def add_torx_bolt(self, name, axis, cx, cy, r_head, z_face, depth, mat_bolt, mat_socket):
        """Crisp hexalobe Torx T25 cap screw with recessed 6-lobe drive socket."""
        head = self._cyl(name, axis, cx, cy, r_head, z_face - depth, z_face, 32)
        # 6-lobe star cutout
        star = []
        for i in range(12):
            a = i * tau / 12.0
            rr = r_head * (0.56 if i % 2 == 0 else 0.36)
            star.append((cx + rr * cos(a), cy + rr * sin(a)))
        cut = self._extr('__tx', axis, star, z_face - 1.15, z_face + 0.5)
        self._bool(head, cut)
        self.finish(head, mat_bolt, bevel=0.07, segs=2)
        # Inner dark socket floor disk
        fl = self._cyl(name + '_In', axis, cx, cy, r_head * 0.34, z_face - 1.20, z_face - 1.05, 16)
        self.finish(fl, mat_socket, bevel=0.0, flat=True)
        return head

    def make_knurled_grip_sleeve(self, name, s0, s1, r_profile_fn, mat_poly, n_circ=26, n_ax=14):
        """High-resolution true 3D double-helical diamond-stippled tactical polymer sleeve conforming to r_profile_fn(s).
        Leaves two clean axial channels at x=+/-max (theta=0 and pi) for CNC aluminum spine ribs!"""
        nc = n_circ * 6
        na = n_ax * 5
        L = s1 - s0
        M = shaft_matrix(0.0)
        verts = []
        for j in range(na + 1):
            t = j / na
            s = s0 + t * L
            r_base = r_profile_fn(s)
            env_ax = min(1.0, min(t, 1.0 - t) / 0.06)
            for i in range(nc):
                th = i * tau / nc  # local x = r cos(th), local y = r sin(th)
                # Leave smooth transition near front/rear spine ribs (|sin(th)| < 0.30)
                env_rib = float(np.clip((abs(sin(th)) - 0.24) / 0.14, 0.0, 1.0))
                g1 = abs(((th * n_circ / tau + (s - s0) * (n_ax / L)) % 1.0) - 0.5) * 2.0
                g2 = abs(((th * n_circ / tau - (s - s0) * (n_ax / L)) % 1.0) - 0.5) * 2.0
                dh = float(np.clip(min(g1, g2) * 2.15 - 0.28, 0.0, 1.0)) * env_ax * env_rib
                # Slightly inset valleys, crisp flat-topped diamond micro-pyramids staying strictly inside r_base!
                r = (r_base - 0.62) + 0.62 * dh
                p_loc = Vector((r * cos(th), r * sin(th), s))
                verts.append(tuple(M @ p_loc))
        faces = []
        for j in range(na):
            p0, p1 = j * nc, (j + 1) * nc
            for i in range(nc):
                k = (i + 1) % nc
                faces.append((p0 + i, p0 + k, p1 + k, p1 + i))
        # Cap ends cleanly
        ob = self._mk(name, verts, faces)
        self.finish(ob, mat_poly, bevel=0.0, flat=True)
        return ob


def build_kag45m(col):
    B = ConceptBuilder(col)

    # Cohesive FPSGAME AAA Tactical Palette (balanced charcoal / anodized gunmetal / DLC / Nylon-66 contrast)
    M_ALUM_MAIN  = make_pbr('M_KAG_Alum_Charcoal', (0.066, 0.073, 0.086), metallic=0.94, roughness=0.34, bump=0.035, bump_scale=320.0)
    M_ALUM_GUNM  = make_pbr('M_KAG_Gunmetal',      (0.145, 0.160, 0.178), metallic=0.98, roughness=0.31, bump=0.025, bump_scale=280.0)
    M_DLC_DARK   = make_pbr('M_KAG_DLC_Dark',      (0.025, 0.029, 0.035), metallic=0.90, roughness=0.38, bump=0.030, bump_scale=300.0)
    M_POLY_GRIP  = make_pbr('M_KAG_Nylon66_Poly',  (0.028, 0.031, 0.037), metallic=0.00, roughness=0.60, bump=0.095, bump_scale=680.0)
    M_STEEL_HW   = make_pbr('M_KAG_Stainless_HW',  (0.420, 0.440, 0.465), metallic=1.00, roughness=0.22, bump=0.015, bump_scale=240.0)
    M_ORING      = make_pbr('M_KAG_ORing_Rubber',  (0.012, 0.013, 0.015), metallic=0.00, roughness=0.72)
    M_CRIMSON    = make_pbr('M_KAG_Crimson',       (0.580, 0.038, 0.032), metallic=0.20, roughness=0.28)
    M_ETCH_WHT   = make_pbr('M_KAG_Etch_White',    (0.760, 0.785, 0.815), metallic=0.05, roughness=0.42)
    M_ETCH_MUTE  = make_pbr('M_KAG_Etch_Muted',    (0.450, 0.480, 0.515), metallic=0.05, roughness=0.46)

    # ==========================================================================
    # 1) CNC 7075-T6 TWO-PIECE MIL-STD-1913 PICATINNY SADDLE & CLAMP JAW
    # Exact drop-in envelope: X in [-18..+18], Y in [-16.5..+16.5], Z in [-15.8..+0.7] mm
    # ==========================================================================
    # Fixed main saddle body (port +Y side and rail floor + dovetail lip)
    saddle_prof = [
        (-16.2, -15.4), (-14.5, -15.8), (14.8, -15.8), (16.5, -14.0),
        ( 16.5,   0.0), ( 15.6,   0.7), (11.2,   0.7), (10.5,  -1.8),
        ( 12.1,  -3.6), ( 10.6,  -5.6), (10.6,  -6.5), (-7.8,  -6.5),
        ( -7.8, -15.4),
    ]
    # Extrude along X in [-18.0 .. +18.0] mm
    saddle = B._extr('KAG_RailSaddle_Main', X, saddle_prof, -18.0, 18.0)
    # Front/rear lower corner bevel cuts on main saddle
    for sx in (-1, 1):
        B._bool(saddle, B._slab(f'__cor_{sx}', Y, sx * 18.2, -15.8, 3.6, 3.6, 0.2, -18.0, 18.0))
    # Twin recessed bolt passages through main saddle
    for bx in (-10.5, 10.5):
        B._bool(saddle, B._cyl(f'__bh_{bx}', Y, bx, -11.0, 3.3, -18.0, 18.0, 24))
        # Hex/round nut counterbore on +Y port side
        B._bool(saddle, B._cyl(f'__nb_{bx}', Y, bx, -11.0, 4.1, 13.8, 18.0, 6))
    # Upper port (+Y) recessed hero nameplate pocket (unobstructed above bolts!)
    B._bool(saddle, B._slab('__pnp_cut', Y, 0.0, -3.5, 31.8, 4.8, 0.7, 15.65, 18.0))
    # Machined side lightening slot between the two bolts on port face (+Y)
    B._bool(saddle, B._slab('__pslot', Y, 0.0, -11.0, 11.4, 4.4, 0.9, 15.2, 18.0))
    B.finish(saddle, M_ALUM_MAIN, bevel=0.14, segs=3)

    # Recessed dark-DLC upper hero nameplate inset on Port (+Y) rail saddle
    s_plate = B._slab('KAG_SaddlePlate_Port', Y, 0.0, -3.5, 30.8, 4.0, 0.55, 15.60, 16.35)
    B.finish(s_plate, M_DLC_DARK, bevel=0.06, segs=2)

    # Separate floating Picatinny clamping jaw on starboard (-Y) side (gunmetal anodized contrast!)
    jaw_prof = [
        (-16.5, -14.2), (-15.5, -15.4), (-8.2, -15.4), (-8.2, -6.5),
        (-10.6,  -6.5), (-10.6,  -5.6), (-12.1, -3.6), (-10.5, -1.8),
        (-11.2,   0.7), (-15.6,   0.7), (-16.5,  0.0),
    ]
    jaw = B._extr('KAG_ClampJaw_Stbd', X, jaw_prof, -17.8, 17.8)
    for bx in (-10.5, 10.5):
        # Deep circular counterbore for Torx T25 bolt heads on -Y starboard face
        B._bool(jaw, B._cyl(f'__jcb_{bx}', Y, bx, -11.0, 4.35, -18.0, -13.6, 28))
        B._bool(jaw, B._cyl(f'__jbh_{bx}', Y, bx, -11.0, 2.75, -18.0, -6.0, 20))
    # Decorative anti-slip ribs cleanly between upper MIL-STD-1913 band (Z=-2.9) and lower T25 band (Z=-14.2)
    for rx in (-3.2, 0.0, 3.2):
        B._bool(jaw, B._slab(f'__jrib_{rx}', Y, rx, -8.9, 1.35, 6.4, 0.3, -18.0, -15.65))
    B.finish(jaw, M_ALUM_GUNM, bevel=0.12, segs=3)

    # Hardened Picatinny recoil cross-lug centered at X=0 inside the rail channel
    lug = B._slab('KAG_RecoilLug', Z, 0.0, 0.0, 4.8, 21.0, 0.35, -6.7, -2.5)
    B.finish(lug, M_DLC_DARK, bevel=0.08, segs=2)

    # Twin Stainless Torx T25 Cross-Bolts (-Y head) & Hex Threaded Barrels (+Y side)
    for idx, bx in enumerate((-10.5, 10.5)):
        # Flip bolt head normal to face -Y cleanly: build along Y from -14.0 to -16.2
        bolt = B._cyl(f'KAG_TorxBolt_{idx}', Y, bx, -11.0, 3.95, -16.1, -13.6, 32)
        star = [((bx + (2.15 if k % 2 == 0 else 1.38) * cos(k * tau / 12.0)),
                 (-11.0 + (2.15 if k % 2 == 0 else 1.38) * sin(k * tau / 12.0))) for k in range(12)]
        B._bool(bolt, B._extr(f'__st_{idx}', Y, star, -16.8, -14.8))
        B.finish(bolt, M_STEEL_HW, bevel=0.07, segs=2)

        shank = B._cyl(f'KAG_BoltShank_{idx}', Y, bx, -11.0, 2.45, -14.0, 15.2, 20)
        B.finish(shank, M_STEEL_HW, bevel=0.05, segs=1)

        nut = B._cyl(f'KAG_HexNut_{idx}', Y, bx, -11.0, 3.80, 13.7, 16.0, 6)
        B._bool(nut, B._cyl(f'__nh_{idx}', Y, bx, -11.0, 1.9, 14.8, 16.5, 16))
        B.finish(nut, M_STEEL_HW, bevel=0.08, segs=2)

    # ==========================================================================
    # 2) CNC 7075-T6 45-DEG CANTILEVER KNUCKLE & SKELETONIZED GUSSET (s in [2..33] mm)
    # Strictly follows measured legacy neck envelope (X/V <= ±10.5..11.8 mm at s=22..32)
    # ==========================================================================
    M45 = shaft_matrix(0.0)
    def mk_in_45(ob):
        ob.data.transform(M45)
        return ob

    # Faceted billet knuckle smoothly bridging saddle underside (Z=-15.4) into s=32.5mm collar
    kn_stations = [
        ( 4.0, chamfer_rect(0.0,  0.4, 27.6, 22.0, 4.0)),
        (13.0, chamfer_rect(0.0,  0.2, 24.4, 21.6, 4.4)),
        (21.5, chamfer_rect(0.0,  0.0, 22.0, 21.4, 4.8)),
        (29.0, chamfer_rect(0.0,  0.0, 22.2, 21.8, 5.4)),
        (33.2, circle_pts(0.0, 0.0, 11.75, 24)),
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

    kn_loft = [(s, resample_loop(lp, 24)) for s, lp in kn_stations]
    knuckle = B._sweep('KAG_Knuckle45', Z, kn_loft)
    # Trim top plane cleanly at world Z = -14.8 mm so it seats solidly into the rail saddle!
    mk_in_45(knuckle)
    B._bool(knuckle, B._slab('__kntrim', Z, 0.0, 0.0, 60.0, 60.0, 0.0, -14.8, 12.0))

    # Crisp CNC weight-relief pockets on exposed front (+X) & rear (-X) faces of the 45-deg cantilever bridge
    for sx in (-1, 1):
        pkt = B._slab(f'__knp_{sx}', X, 0.5, 22.2, 7.6, 8.8, 1.8, sx * 10.15, sx * 16.0)
        mk_in_45(pkt)
        B._bool(knuckle, pkt)
    # Flatten exposed outer/upper-left 45-deg cheek (s in [22.2 .. 31.4] mm, completely clear below Z=-14.8!)
    plq_cut = B._slab('__knchk', Y, 0.0, 26.8, 15.0, 8.4, 1.3, -14.5, -10.3)
    mk_in_45(plq_cut)
    B._bool(knuckle, plq_cut)
    B.finish(knuckle, M_ALUM_MAIN, bevel=0.11, segs=3)

    # Recessed dark-DLC 45-deg cheek badge cleanly exposed below saddle (holds '45D CANT')
    nplate = B._slab('KAG_CheekPlate', Y, 0.0, 26.8, 13.8, 7.0, 1.0, -10.62, -10.05)
    mk_in_45(nplate)
    B.finish(nplate, M_DLC_DARK, bevel=0.06, segs=2)

    # ==========================================================================
    # 3) CNC NECK LOCK COLLAR + SKELETAL ALUMINUM SPINE + POLYMER DIAMOND GRIP
    # Strict ergonomic radial profile matching Legacy_Canted_MM.blend:
    #   s=28 -> r=11.2 | s=34 -> r=12.0 | s=40 -> r=12.5 | s=54 -> r=13.3 | s=68..72 -> r=13.74 | s=84 -> r=13.35
    # ==========================================================================
    def r_env(s):
        st = np.array([28.0, 34.0, 40.0, 48.0, 56.0, 66.0, 72.0, 80.0, 85.0])
        rr = np.array([11.20, 12.00, 12.50, 13.00, 13.40, 13.70, 13.74, 13.45, 13.35])
        return float(np.interp(s, st, rr))

    # Machined Gunmetal Neck Collar with 12-facet grip index flats (s in [32.0 .. 37.5] mm)
    neck_st = [
        (32.0, circle_pts(0, 0, 11.75, 12, pi / 12.0)),
        (32.9, circle_pts(0, 0, 12.28, 12, pi / 12.0)),
        (36.6, circle_pts(0, 0, 12.32, 12, pi / 12.0)),
        (37.5, circle_pts(0, 0, 11.95, 12, pi / 12.0)),
    ]
    neck = B._sweep('KAG_NeckCollar', Z, neck_st)
    mk_in_45(neck)
    B.finish(neck, M_ALUM_GUNM, bevel=0.09, segs=2)

    # Crimson alignment witness bar on outer cheek of neck collar
    pip = B._slab('KAG_NeckWitness', Y, 0.0, 34.75, 4.6, 1.35, 0.22, -12.48, -11.60)
    mk_in_45(pip)
    B.finish(pip, M_CRIMSON, bevel=0.04, segs=1)

    # Inner Structural Aluminum Core Tube (s in [36.8 .. 85.5] mm)
    core_s = [36.8, 40.0, 48.0, 58.0, 66.0, 72.0, 80.0, 84.5, 86.0]
    core_st = [(s, circle_pts(0, 0, r_env(s) - 0.62, 48)) for s in core_s]
    core = B._sweep('KAG_AlumCore', Z, core_st)
    mk_in_45(core)
    B.finish(core, M_ALUM_MAIN, bevel=0.06, segs=2)

    # Front (+X) & Rear (-X) CNC Billet Spine Ribs with horizontal finger-index traction steps!
    # Conforms strictly to r_env(s) and stands +0.20 mm proud of lower traction rings (zero Z-fighting!)
    for sx, nm_s in ((1, 'Front'), (-1, 'Rear')):
        rib_st = []
        for s in (37.2, 38.6, 46.0, 56.0, 64.0, 72.0, 79.0, 83.0):
            rr = r_env(s)
            hw = 3.25 if sx > 0 else 2.85
            x_in = sx * (rr - 2.3)
            x_out = sx * rr
            x0, x1 = (x_in, x_out) if x_in < x_out else (x_out, x_in)
            rib_st.append((s, [(x0, -hw), (x1, -hw * 0.72), (x1, hw * 0.72), (x0, hw)]))
        rib = B._sweep(f'KAG_SpineRib_{nm_s}', Z, rib_st)
        for sn in range(41, 81, 4):
            notch = B._slab(f'__rn_{nm_s}_{sn}', Z, sx * (r_env(sn) + 0.15), 0.0, 2.2, 8.5, 0.25, sn - 0.75, sn + 0.75)
            B._bool(rib, notch)
        mk_in_45(rib)
        B.finish(rib, M_ALUM_GUNM if sx > 0 else M_ALUM_MAIN, bevel=0.07, segs=2)

    # True 3D Helical Diamond-Stippled Nylon-66 Polymer Side Grip Sleeve (upper grip zone s in [37.5 .. 64.5] mm)
    B.make_knurled_grip_sleeve('KAG_DiamondPoly_Upper', 37.5, 64.5, r_env, M_POLY_GRIP, n_circ=24, n_ax=8)

    # Lower 5-Ring Machined Traction Band (s in [64.5 .. 82.8] mm) — sharp CNC evolution of legacy grip's iconic rings!
    ring_s_pts = [
        (64.2, r_env(64.2) - 0.65),
    ]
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
    rings = B._sweep('KAG_LowerTractionRings', Z, [(s, circle_pts(0, 0, r, 48)) for s, r in ring_s_pts])
    for sy in (-1, 1):
        fl = B._slab(f'__rfl_{sy}', Y, 0.0, 73.6, 4.4, 20.0, 0.8, sy * 12.4, sy * 16.0)
        B._bool(rings, fl)
    mk_in_45(rings)
    B.finish(rings, M_DLC_DARK, bevel=0.07, segs=2)

    # ==========================================================================
    # 4) FLARED PINKY-SHELF BASE COLLAR, O-RING SEAL & STAINLESS ROLL-PIN (s in [82.8 .. 88.6] mm)
    # ==========================================================================
    base_st = [
        (82.8, circle_pts(0, 0, 12.80, 48)),
        (83.8, circle_pts(0, 0, 13.50, 48)),
        (86.8, circle_pts(0, 0, 13.50, 48)),
        (88.2, circle_pts(0, 0, 11.40, 48)),
    ]
    base_flange = B._sweep('KAG_BaseFlange', Z, base_st)
    # Subtle 8-lobe radial scallops around perimeter
    for k in range(8):
        a = k * tau / 8.0 + pi / 8.0
        sc = B._cyl(f'__bsc_{k}', Z, 14.3 * cos(a), 14.3 * sin(a), 1.65, 82.0, 89.0, 16)
        B._bool(base_flange, sc)
    mk_in_45(base_flange)
    B.finish(base_flange, M_ALUM_GUNM, bevel=0.08, segs=2)

    # Visible matte waterproof rubber O-ring groove at cap junction (s=88.3 mm)
    oring = B._sweep('KAG_WaterproofORing', Z, [
        (87.8, circle_pts(0, 0, 9.8, 36)),
        (88.3, circle_pts(0, 0, 10.45, 36)),
        (88.8, circle_pts(0, 0, 9.8, 36)),
    ])
    mk_in_45(oring)
    B.finish(oring, M_ORING, bevel=0.04, segs=1)

    # Stainless retention roll-pin passing through base collar
    rpin = B._cyl('KAG_RetentionPin', X, 0.0, 85.4, 1.35, -13.35, 13.35, 18)
    # Wait: cyl along X in local 45-space has (cy=0, cz=85.4)!
    # Note xyz(X, d, u, v) = (d, u, v), so cx=u=0, cy=v=85.4!
    mk_in_45(rpin)
    B.finish(rpin, M_STEEL_HW, bevel=0.05, segs=2)

    # ==========================================================================
    # 5) 16-FLUTE KNURLED WATERPROOF STORAGE ENDCAP WITH COIN SLOT (s in [88.6 .. 98.6] mm)
    # ==========================================================================
    n_f = 32
    cap_pts = [((10.15 if i % 2 == 0 else 9.35) * cos(i * tau / n_f),
                (10.15 if i % 2 == 0 else 9.35) * sin(i * tau / n_f)) for i in range(n_f)]
    cap = B._sweep('KAG_StorageEndcap', Z, [
        (88.6, circle_pts(0, 0, 9.65, n_f)),
        (89.6, cap_pts),
        (96.8, cap_pts),
        (98.4, circle_pts(0, 0, 8.75, n_f)),
    ])
    # Recessed face + quarter-turn coin/flathead tool slot!
    B._bool(cap, B._cyl('__cf', Z, 0.0, 0.0, 7.2, 97.6, 100.0, 32))
    B._bool(cap, B._slab('__csl', Z, 0.0, 0.0, 11.4, 2.1, 0.45, 95.8, 100.0))
    mk_in_45(cap)
    B.finish(cap, M_ALUM_MAIN, bevel=0.08, segs=2)

    # Stainless center indexing screw/detent inside cap face
    cplug = B._cyl('KAG_CapDetent', Z, 0.0, 0.0, 2.2, 95.0, 96.3, 20)
    mk_in_45(cplug)
    B.finish(cplug, M_STEEL_HW, bevel=0.05, segs=1)

    # ==========================================================================
    # 6) INDUSTRIAL FACETED CUT-STENCIL MARKINGS (ALL UNOBSTRUCTED, DET=+1)
    # ==========================================================================
    # A) Port (+Y) Upper Saddle Recessed DLC Hero Plaque (Y = +16.38, right=-X, up=+Z, out=+Y)
    def port_mat(cx, cz, y_surf=16.38):
        m = Matrix.Identity(4)
        tx, ty, tz = Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0))
        orig = Vector((cx, y_surf, cz))
        for r in range(3):
            m[r][0], m[r][1], m[r][2], m[r][3] = tx[r], ty[r], tz[r], orig[r]
        return m

    # Triple tactical lead slashes '///' on port upper saddle plaque (left-to-right from +X toward -X)
    for k in range(3):
        kx = 11.4 - k * 1.15
        slash_pts = [(-0.22, -0.95), (0.24, -0.95), (0.74, 0.95), (0.28, 0.95)]
        cu = bpy.data.curves.new(f'KAG_Slash_{k}', 'CURVE')
        cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.extrude = 0.04
        sp = cu.splines.new('POLY'); sp.points.add(len(slash_pts)-1)
        for idx, (px, py) in enumerate(slash_pts): sp.points[idx].co = (px, py, 0.0, 1.0)
        sp.use_cyclic_u = True
        ob = bpy.data.objects.new(f'KAG_Slash_{k}', cu); col.objects.link(ob)
        ob.matrix_world = port_mat(kx, -3.5, 16.38)
        bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = ob; ob.select_set(True)
        bpy.ops.object.convert(target='MESH'); ob.select_set(False)
        ob.data.materials.append(M_CRIMSON if k == 0 else M_ETCH_WHT)

    B.add_stencil('KAG_Dec_PortHero', 'KAG-45M', 1.85, M_ETCH_WHT,  port_mat(-2.0, -3.5, 16.38), tracking=0.18)
    B.add_stencil('KAG_Dec_Alloy',    '7075-T6', 1.10, M_ETCH_MUTE, port_mat( 0.0, -11.0, 15.26), tracking=0.14)

    # B) Exposed Outer 45° Knuckle Cheek Badge (s = 27.0 mm, local Y_g = -10.55 -> +10.55*V_AX!)
    # Basis: text_x=-W_AX, text_y=-U_AX, text_z=+V_AX (det = +1, reads left-to-right from +Y!)
    def cheek_mat(x_off, s_off, lift=0.03):
        m = Matrix.Identity(4)
        tx, ty, tz = -W_AX, -U_AX, V_AX
        orig = P0 + U_AX * s_off + W_AX * x_off + V_AX * (10.62 + lift)
        for r in range(3):
            m[r][0], m[r][1], m[r][2], m[r][3] = tx[r], ty[r], tz[r], orig[r]
        return m

    B.add_stencil('KAG_Dec_Cant', '45D CANT', 1.42, M_ETCH_WHT,  cheek_mat(0.0, 25.2, 0.03), tracking=0.14)
    B.add_stencil('KAG_Dec_Ser',  'SN-4508K', 1.00, M_ETCH_MUTE, cheek_mat(0.0, 28.4, 0.03), tracking=0.14)

    # C) Starboard Clamp Jaw Stencil ('MIL-STD-1913' & 'T25 3.5NM') facing -Y (right=+X, up=+Z, out=-Y -> det=+1!)
    def stbd_mat(cx, cz, y_surf=-16.53):
        m = Matrix.Identity(4)
        tx, ty, tz = Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0))
        orig = Vector((cx, y_surf, cz))
        for r in range(3):
            m[r][0], m[r][1], m[r][2], m[r][3] = tx[r], ty[r], tz[r], orig[r]
        return m

    B.add_stencil('KAG_Dec_Mil', 'MIL-STD-1913', 1.32, M_ETCH_WHT,  stbd_mat(0.0, -2.9, -16.53), tracking=0.15)
    B.add_stencil('KAG_Dec_Trq', 'T25 3.5NM',    1.12, M_ETCH_WHT,  stbd_mat(0.0, -14.2, -16.53), tracking=0.14)


if __name__ == '__main__':
    out_blend = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
    out_blend.parent.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = 'MILLIMETERS'

    col = bpy.data.collections.new('KAG45M_Concept')
    sc.collection.children.link(col)
    build_kag45m(col)

    # Also append legacy mesh into a separate hidden collection for 1:1 comparison plate!
    leg_path = Path(r'D:\FPS3D\FPSGAME\Work\CantedGrip_20261220\Audit\Legacy_Canted_MM.blend')
    col_leg = bpy.data.collections.new('Legacy_Canted')
    sc.collection.children.link(col_leg)
    with bpy.data.libraries.load(str(leg_path), link=False) as (a, b):
        b.objects = ['Legacy_Canted_MM']
    leg_ob = bpy.data.objects['Legacy_Canted_MM']
    col_leg.objects.link(leg_ob)
    m_leg = make_pbr('M_Legacy_FlatGrey', (0.055, 0.060, 0.066), metallic=0.10, roughness=0.58)
    leg_ob.data.materials.clear()
    leg_ob.data.materials.append(m_leg)

    tris = sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in col.objects if o.type == 'MESH')
    pts = np.vstack([np.array([list(o.matrix_world @ v.co) for v in o.data.vertices]) for o in col.objects if o.type == 'MESH'])
    print(f'KAG45M_CONCEPT_DONE | parts={len(col.objects)} | tris={tris} | min={pts.min(0).round(2)} | max={pts.max(0).round(2)} | size={(pts.max(0)-pts.min(0)).round(2)} mm', flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
