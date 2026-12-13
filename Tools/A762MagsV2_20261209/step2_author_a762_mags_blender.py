"""Step 2: Author AAA V2.0 A762 Aftermarket & Workbench Magazines in Blender 5.1.

Builds 3 high-detail CAD magazine assets in exact UE WPN_SOCKET_Magazine coordinates:
  1. SM_A762_ext_mag (40-Round Extended Reinforced Waffle + Witness-Window + Brass Rounds + Tactical Bumper)
  2. SM_A762_drum    (60-Round Stamped-Steel Russian 6P68 Drum: Ribbed Steel Neck, Concentric Stamped Ribs,
                      Front Knurled Winding Key & Brass Witness Window, Rear Hinged Door + Dual Latches + Round Window)
  3. SM_GA_a762_magazine (Workbench 30-Round V2.0 Waffle Mag laying flat in exact original [-8.52..+8.52]x[-7.62..+7.62]x[-1.28..+1.28] cm)

Coordinate convention (proven 100% from Step 1 socket_transform):
  In Blender authoring space (metres, -Y = muzzle, +Y = stock, +Z = up, -X = right side):
    Export to UE StaticMesh cm (which attaches to WPN_SOCKET_Magazine with Identity rot & 0.01 scale):
      x_ue_cm =  x_bl * 100.0
      y_ue_cm = -y_bl * 100.0   (so Blender -Y = muzzle becomes UE +Y = muzzle!)
      z_ue_cm =  z_bl * 100.0
    Normal transform: (nx, -ny, nz); UV: (u, 1-v); triangle winding unchanged (Y-flip maps RH CCW -> LH CW outward!).

Outputs to F:/FPSGAMEData/ArtProduction/A762MagsV2_20261209/{Source,Bake,Exports}/.
"""
import array
import json
import math
from pathlib import Path
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762MagsV2_20261209")
SRC_DIR = PROD / "Source"
BAKE_DIR = PROD / "Bake"
EXP_DIR = PROD / "Exports"
for d in (SRC_DIR, BAKE_DIR, EXP_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Exact center X in WPN_SOCKET_Magazine metres (matches bbox_min_x=-1.262, max_x=+1.358 -> CX=+0.00048 m!)
CX_EXT = 0.00048
CX_DRUM = 0.00076

# Part-ID codes encoded into vertex color (R=pid/255) for Step 3 PBR synthesizer
PID_MAG_POLYMER   = 140  # Matte dark charcoal glass-filled tactical polymer
PID_MAG_STIPPLE   = 85   # Diamond stipple / anti-slip grip zone
PID_MAG_BUMPER    = 145  # Heavy reinforced polymer bumper / floorplate / rubber pad
PID_MAG_STEEL     = 10   # Parkerized dark charcoal stamped steel (drum shell / feed tower / feed lips)
PID_MAG_STEEL_BR  = 15   # Satin brushed / stamped steel rib & hub accent
PID_MAG_KNURL     = 35   # Knurled steel winding key / latches / pins
PID_MAG_RIVET     = 45   # Darker heat-treated rivets & hex bolts
PID_MAG_BRASS     = 150  # Gleaming 7.62x39mm brass cartridge cases
PID_MAG_COPPER    = 155  # Copper-jacketed 7.62x39mm bullets
PID_INNER_CAVITY  = 70   # Deep matte dark interior cavity backing

PARTS = []  # list of dict(obj, asset, slot, pid)


def finalize_mesh(obj, smooth=True, auto_angle_deg=42.0):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = smooth
    bm.to_mesh(me)
    bm.free()
    me.update()
    if smooth and auto_angle_deg < 179.0:
        mod = obj.modifiers.new("EdgeSplitAuto", "EDGE_SPLIT")
        mod.split_angle = math.radians(auto_angle_deg)
        mod.use_edge_angle = True
        mod.use_edge_sharp = True
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)


def set_part_id(obj, pid: int):
    me = obj.data
    ca = me.color_attributes.get("PartID")
    if ca is None:
        ca = me.color_attributes.new(name="PartID", type="BYTE_COLOR", domain="CORNER")
    r = max(0.0, min(1.0, pid / 255.0))
    is_int = 1.0 if pid == PID_INNER_CAVITY else 0.0
    col = (r, 0.5, is_int, 1.0)
    for item in ca.data:
        item.color = col


def make_obj(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def apply_bevel(obj, width=0.0006, segs=2, angle_deg=32.0):
    if width <= 0.0:
        return
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segs
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(angle_deg)
    mod.harden_normals = False
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)


def bool_cut(target, cutter):
    mod = target.modifiers.new("BoolCut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    target.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    target.select_set(False)
    bpy.data.objects.remove(cutter, do_unlink=True)


def register_part(obj, asset, slot, pid, smooth=True, auto_angle=42.0):
    finalize_mesh(obj, smooth, auto_angle)
    set_part_id(obj, pid)
    obj["mag_asset"] = asset
    PARTS.append({"obj": obj, "asset": asset, "slot": slot, "pid": pid})
    return obj


def make_box(name, x0, x1, y0, y1, z0, z1, bevel_w=0.0006, segs=2,
             asset="ExtMag", slot="Polymer", pid=PID_MAG_POLYMER, register=True):
    verts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (2, 3, 7, 6),
        (1, 2, 6, 5), (3, 0, 4, 7),
    ]
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs)
    if register:
        return register_part(ob, asset, slot, pid)
    finalize_mesh(ob, False)
    return ob


def make_cyl_raw(name, p0, p1, r0, r1, segs=32):
    p0, p1 = Vector(p0), Vector(p1)
    axis = p1 - p0
    length = axis.length
    z_ax = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(z_ax.z) < 0.9 else Vector((1, 0, 0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    verts = []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        verts.append(tuple(p0 + (x_ax * ca + y_ax * sa) * r0))
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        verts.append(tuple(p1 + (x_ax * ca + y_ax * sa) * r1))
    faces = [tuple(reversed(range(segs))), tuple(range(segs, 2 * segs))]
    for k in range(segs):
        kn = (k + 1) % segs
        faces.append((k, kn, kn + segs, k + segs))
    ob = make_obj(name, verts, faces)
    finalize_mesh(ob, False)
    return ob


def make_cyl(name, p0, p1, r0, r1, segs=32, bevel_w=0.0004, bevel_segs=2,
             asset="Drum", slot="Steel", pid=PID_MAG_STEEL, auto_angle=45.0):
    ob = make_cyl_raw(name, p0, p1, r0, r1, segs)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, bevel_segs, 35.0)
    return register_part(ob, asset, slot, pid, True, auto_angle)


def make_loft(name, rings, cap_start=True, cap_end=True, bevel_w=0.0, segs=2,
              asset="ExtMag", slot="Polymer", pid=PID_MAG_POLYMER, auto_angle=45.0):
    n_r = len(rings)
    n_p = len(rings[0])
    verts = [pt for ring in rings for pt in ring]
    faces = []
    for r in range(n_r - 1):
        b0, b1 = r * n_p, (r + 1) * n_p
        for i in range(n_p):
            j = (i + 1) % n_p
            faces.append((b0 + i, b0 + j, b1 + j, b1 + i))
    if cap_start:
        faces.append(tuple(reversed(range(n_p))))
    if cap_end:
        b = (n_r - 1) * n_p
        faces.append(tuple(range(b, b + n_p)))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs)
    return register_part(ob, asset, slot, pid, True, auto_angle)


def make_prism_x(name, pts_yz, x0, x1, bevel_w=0.0005, segs=2,
                 asset="Drum", slot="Steel", pid=PID_MAG_STEEL, register=True):
    n = len(pts_yz)
    verts = [(x0, y, z) for y, z in pts_yz] + [(x1, y, z) for y, z in pts_yz]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, j + n, i + n))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs)
    if register:
        return register_part(ob, asset, slot, pid)
    finalize_mesh(ob, False)
    return ob


def make_prism_y(name, pts_xz, y0, y1, bevel_w=0.0005, segs=2,
                 asset="Drum", slot="Steel", pid=PID_MAG_STEEL, register=True):
    n = len(pts_xz)
    verts = [(x, y0, z) for x, z in pts_xz] + [(x, y1, z) for x, z in pts_xz]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i + n, j + n, j))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs)
    if register:
        return register_part(ob, asset, slot, pid)
    finalize_mesh(ob, False)
    return ob


def make_dome_rivet(name, center, normal_dir, r=0.0022, h=0.0012, segs=14,
                    asset="Drum", slot="Steel", pid=PID_MAG_RIVET):
    c = Vector(center)
    n_ax = Vector(normal_dir).normalized()
    ref = Vector((0, 0, 1)) if abs(n_ax.z) < 0.9 else Vector((1, 0, 0))
    u_ax = ref.cross(n_ax).normalized()
    v_ax = n_ax.cross(u_ax).normalized()
    verts = []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        verts.append(tuple(c + (u_ax * math.cos(a) + v_ax * math.sin(a)) * r))
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        verts.append(tuple(c + n_ax * (h * 0.65) + (u_ax * math.cos(a) + v_ax * math.sin(a)) * (r * 0.72)))
    tip_idx = len(verts)
    verts.append(tuple(c + n_ax * h))
    faces = [tuple(reversed(range(segs)))]
    for k in range(segs):
        kn = (k + 1) % segs
        faces.append((k, kn, kn + segs, k + segs))
        faces.append((k + segs, kn + segs, tip_idx))
    ob = make_obj(name, verts, faces)
    return register_part(ob, asset, slot, pid, True, 65.0)


def rounded_rect_2d(w, h, r, n_corner=4):
    hw, hh = w * 0.5, h * 0.5
    r = min(r, hw * 0.9, hh * 0.9)
    pts = []
    corners = [
        (hw - r, hh - r, 0.0),
        (-hw + r, hh - r, math.pi * 0.5),
        (-hw + r, -hh + r, math.pi),
        (hw - r, -hh + r, math.pi * 1.5),
    ]
    for cx, cy, a0 in corners:
        for i in range(n_corner):
            a = a0 + (math.pi * 0.5) * (i / max(1, n_corner - 1))
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def stadium_2d(length, height, n_arc=8):
    r = height * 0.5
    dx = max(0.0005, length * 0.5 - r)
    pts = []
    for i in range(n_arc + 1):
        a = -math.pi * 0.5 + math.pi * (i / n_arc)
        pts.append((dx + math.cos(a) * r, math.sin(a) * r))
    for i in range(n_arc + 1):
        a = math.pi * 0.5 + math.pi * (i / n_arc)
        pts.append((-dx + math.cos(a) * r, math.sin(a) * r))
    return pts


def cubic_bez(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (u ** 3) * p0 + 3.0 * (u ** 2) * t * p1 + 3.0 * u * (t ** 2) * p2 + (t ** 3) * p3


def cubic_bez_deriv(p0, p1, p2, p3, t):
    u = 1.0 - t
    return 3.0 * (u ** 2) * (p1 - p0) + 6.0 * u * t * (p2 - p1) + 3.0 * (t ** 2) * (p3 - p2)


def add_cartridge(name, p_back, p_front, asset, slot, scale=1.0):
    """Build a crisp 3D 7.62x39mm brass casing + copper FMJ bullet."""
    pb, pf = Vector(p_back), Vector(p_front)
    d = pf - pb
    L = d.length
    u = d.normalized()
    p_rim = pb + u * (0.0022 * scale)
    p_sh = pb + u * (L * 0.64)
    p_neck = pb + u * (L * 0.72)
    # Brass case + extractor groove rim
    make_cyl(f"{name}_Rim", pb, p_rim, 0.0053 * scale, 0.0055 * scale, 16, bevel_w=0.0002, asset=asset, slot=slot, pid=PID_MAG_BRASS)
    make_cyl(f"{name}_Case", p_rim, p_sh, 0.0056 * scale, 0.0050 * scale, 16, bevel_w=0.0002, asset=asset, slot=slot, pid=PID_MAG_BRASS)
    make_cyl(f"{name}_Neck", p_sh, p_neck, 0.0050 * scale, 0.0041 * scale, 16, bevel_w=0.00015, asset=asset, slot=slot, pid=PID_MAG_BRASS)
    # Copper-jacketed tapered spitzer bullet
    make_cyl(f"{name}_Bullet", p_neck, pf, 0.0039 * scale, 0.0012 * scale, 16, bevel_w=0.0, asset=asset, slot=slot, pid=PID_MAG_COPPER)


# ==============================================================================
# 1. 40-ROUND EXTENDED REINFORCED WAFFLE & WITNESS-WINDOW MAGAZINE (SM_A762_ext_mag)
# ==============================================================================
def build_ext_mag():
    """Author 40rd extended magazine in WPN_SOCKET_Magazine Blender metres (-Y = muzzle).
    Exact measured UE bounds: X=[-1.26, +1.36] cm, Y_ue=[-8.38, +9.88] cm (Y_bl=[-0.0988, +0.0838] m), Z=[-11.47, +8.46] cm.
    """
    A = "ExtMag"
    # Measured centerline in Blender metres (y_bl = -y_ue/100, z_bl = z_ue/100):
    # Top feed entry: z=+0.0845 -> y_bl in [+0.0068, +0.0788], center y_bl=+0.0428
    # Upper mid:      z=+0.0347 -> y_bl in [-0.0062, +0.0729], center y_bl=+0.0334
    # Center:         z=-0.0151 -> y_bl in [-0.0430, +0.0477], center y_bl=+0.0023
    # Lower bend:     z=-0.0649 -> y_bl in [-0.0988, +0.0041], center y_bl=-0.0474
    # Bottom floor:   z=-0.0980 -> y_bl in [-0.0760, -0.0348] (sloped base down to z=-0.1147, y_bl=-0.0608!)
    P0 = Vector(( 0.0430,  0.0835))
    P1 = Vector(( 0.0320,  0.0120))
    P2 = Vector((-0.0080, -0.0480))
    P3 = Vector((-0.0565, -0.0965))

    n_seg = 26
    spine = []
    for i in range(n_seg + 1):
        t = i / n_seg
        pt = cubic_bez(P0, P1, P2, P3, t)
        tang = cubic_bez_deriv(P0, P1, P2, P3, t).normalized()
        # tang points downward along curve; n_fwd points toward muzzle (-Y_bl, -Z_bl)!
        n_fwd = Vector((tang.y, -tang.x)).normalized()
        if n_fwd.x > 0:
            n_fwd = -n_fwd
        spine.append((t, pt, tang, n_fwd))

    def ext_ring(pt, n_fwd, hx=0.0112, chord=0.0715):
        # Tapered front nose + beveled back spine matching authentic 7.62x39 AK/6P68 magazine cross-section
        hf = chord * 0.50
        hb = chord * 0.50
        prof = [
            ( hx * 0.62,  hf),
            ( hx * 0.94,  hf * 0.80),
            ( hx,         hf * 0.42),
            ( hx,        -hb * 0.58),
            ( hx * 0.86, -hb * 0.88),
            ( hx * 0.56, -hb),
            (-hx * 0.56, -hb),
            (-hx * 0.86, -hb * 0.88),
            (-hx,        -hb * 0.58),
            (-hx,         hf * 0.42),
            (-hx * 0.94,  hf * 0.80),
            (-hx * 0.62,  hf),
        ]
        # Note: +u_f is toward muzzle (n_fwd), -u_f is toward stock (-n_fwd)
        return [(CX_EXT + px, pt.x + n_fwd.x * pf, pt.y + n_fwd.y * pf) for px, pf in prof]

    # 1A) Main 40-Round Curved Polymer Shell (Polymer slot)
    shell_rings = []
    for t, pt, tang, nf in spine:
        hx = 0.0106 if t < 0.08 else (0.0113 + 0.0005 * t)
        chord = 0.0705 + 0.0038 * t
        shell_rings.append(ext_ring(pt, nf, hx=hx, chord=chord))
    mag_body = make_loft("V2_ExtMag_Body", shell_rings, True, True, bevel_w=0.0, asset=A, slot="Polymer", pid=PID_MAG_POLYMER, auto_angle=38.0)

    # Carve recessed side witness-window pockets on BOTH right & left sides (t in [0.42..0.72])
    # Shows 6 gleaming 7.62x39mm brass cartridges neatly stacked inside!
    win_ts = [0.46, 0.52, 0.58, 0.64, 0.70]
    w_pt0, w_nf0 = spine[11][1], spine[11][3]
    w_pt1, w_nf1 = spine[19][1], spine[19][3]
    # Build curved slot cutter following spine from index 11 to 19
    cut_rings_r, cut_rings_l = [], []
    back_rings = []
    for idx in range(11, 20):
        t, pt, tang, nf = spine[idx]
        # Window centered slightly rear of centerline so brass cartridge bodies gleam!
        p_a = pt + nf * (-0.0065)
        p_b = pt + nf * ( 0.0065)
        cut_rings_r.append([(CX_EXT - 0.016, p_a.x, p_a.y), (CX_EXT - 0.016, p_b.x, p_b.y), (CX_EXT - 0.0072, p_b.x, p_b.y), (CX_EXT - 0.0072, p_a.x, p_a.y)])
        cut_rings_l.append([(CX_EXT + 0.0072, p_a.x, p_a.y), (CX_EXT + 0.0072, p_b.x, p_b.y), (CX_EXT + 0.016, p_b.x, p_b.y), (CX_EXT + 0.016, p_a.x, p_a.y)])
        back_rings.append([(CX_EXT - 0.0086, p_a.x - nf.x*0.002, p_a.y - nf.y*0.002), (CX_EXT - 0.0086, p_b.x + nf.x*0.002, p_b.y + nf.y*0.002), (CX_EXT + 0.0086, p_b.x + nf.x*0.002, p_b.y + nf.y*0.002), (CX_EXT + 0.0086, p_a.x - nf.x*0.002, p_a.y - nf.y*0.002)])

    for side_s, crings in [("R", cut_rings_r), ("L", cut_rings_l)]:
        n_r = len(crings)
        verts = [p for r in crings for p in r]
        faces = [tuple(reversed(range(4))), tuple(range((n_r - 1) * 4, n_r * 4))]
        for r in range(n_r - 1):
            b0, b1 = r * 4, (r + 1) * 4
            for i in range(4):
                j = (i + 1) % 4
                faces.append((b0 + i, b0 + j, b1 + j, b1 + i))
        cutter = make_obj(f"Cut_ExtWin_{side_s}", verts, faces)
        finalize_mesh(cutter, False)
        bool_cut(mag_body, cutter)
    finalize_mesh(mag_body, True, 38.0)
    set_part_id(mag_body, PID_MAG_POLYMER)

    # Deep dark recessed backing inside witness slot
    make_loft("V2_ExtMag_WinBacking", back_rings, True, True, asset=A, slot="Polymer", pid=PID_INNER_CAVITY, auto_angle=35.0)

    # Sculpted 3D Brass 7.62x39mm Rounds visible right inside BOTH witness slots (7 staggered cartridges!)
    for ci, idx in enumerate([12, 13, 14, 15, 16, 17, 18]):
        t, pt, tang, nf = spine[idx]
        x_off = -0.0038 if (ci % 2 == 0) else 0.0038
        # Cartridge lies along n_fwd (rear brass rim toward stock, copper bullet toward muzzle)
        p_rear = (CX_EXT + x_off, pt.x - nf.x * 0.016, pt.y - nf.y * 0.016)
        p_fwd  = (CX_EXT + x_off, pt.x + nf.x * 0.014, pt.y + nf.y * 0.014)
        make_cyl(f"V2_ExtMag_WinRoundR_{ci}", (CX_EXT - 0.0045, p_rear[1], p_rear[2]), (CX_EXT - 0.0045, p_fwd[1], p_fwd[2]), 0.0047, 0.0044, 14, bevel_w=0.00015, asset=A, slot="Metal", pid=PID_MAG_BRASS)
        make_cyl(f"V2_ExtMag_WinRoundL_{ci}", (CX_EXT + 0.0045, p_rear[1], p_rear[2]), (CX_EXT + 0.0045, p_fwd[1], p_fwd[2]), 0.0047, 0.0044, 14, bevel_w=0.00015, asset=A, slot="Metal", pid=PID_MAG_BRASS)

    # 1B) 10 Curved Horizontal Reinforcement Ribs wrapping cleanly around 40-round body!
    for bi in range(4, n_seg - 1, 2):
        # Skip crossing over the witness window center by narrowing ribs subtly or wrapping cleanly above/below!
        t_b, pt_b, tang_b, nf_b = spine[bi]
        chord_b = 0.0710 + 0.0038 * t_b
        r_a = ext_ring(pt_b - tang_b * 0.0024, nf_b, hx=0.0114, chord=chord_b * 0.995)
        r_m0 = ext_ring(pt_b - tang_b * 0.0011, nf_b, hx=0.0124, chord=chord_b * 1.018)
        r_m1 = ext_ring(pt_b + tang_b * 0.0011, nf_b, hx=0.0124, chord=chord_b * 1.018)
        r_c = ext_ring(pt_b + tang_b * 0.0024, nf_b, hx=0.0114, chord=chord_b * 0.995)
        make_loft(f"V2_ExtMag_HRib_{bi}", [r_a, r_m0, r_m1, r_c], False, False, asset=A, slot="Polymer", pid=PID_MAG_POLYMER, auto_angle=35.0)

    # 1C) 2 Longitudinal Waffle Spine Ribs per side (flanking the witness window cleanly!)
    for side_s, sign in [("R", -1.0), ("L", 1.0)]:
        for vi, u_frac in enumerate([-0.26, 0.27]):
            v_rings = []
            for i in range(4, n_seg):
                t, pt, tang, nf = spine[i]
                chord = 0.0705 + 0.0038 * t
                uc = u_frac * chord
                p_lo = pt + nf * (uc - 0.0022)
                p_hi = pt + nf * (uc + 0.0022)
                p_ml = pt + nf * (uc - 0.0012)
                p_mh = pt + nf * (uc + 0.0012)
                xi = CX_EXT + sign * 0.0108
                xo = CX_EXT + sign * 0.0126
                v_rings.append([(xi, p_lo.x, p_lo.y), (xo, p_ml.x, p_ml.y), (xo, p_mh.x, p_mh.y), (xi, p_hi.x, p_hi.y)])
            make_loft(f"V2_ExtMag_VRib_{side_s}_{vi}", v_rings, True, True, asset=A, slot="Polymer", pid=PID_MAG_POLYMER, auto_angle=35.0)

        # Lower anti-slip diamond-stipple grasp strips (t in [0.74..0.94] — right where left hand grabs during reload!)
        s_rings = []
        for i in range(20, n_seg):
            t, pt, tang, nf = spine[i]
            p_lo = pt + nf * (-0.015)
            p_hi = pt + nf * ( 0.015)
            xi = CX_EXT + sign * 0.0110
            xo = CX_EXT + sign * 0.0124
            s_rings.append([(xi, p_lo.x, p_lo.y), (xo, p_lo.x, p_lo.y), (xo, p_hi.x, p_hi.y), (xi, p_hi.x, p_hi.y)])
        make_loft(f"V2_ExtMag_Stipple_{side_s}", s_rings, True, True, asset=A, slot="Polymer", pid=PID_MAG_STIPPLE, auto_angle=35.0)

    # 1D) Heavy Tactical Extended Floorplate / Bumper Pad with finger-pull relief grooves!
    t_bot, pt_bot, tang_bot, nf_bot = spine[-1]
    bp_r0 = ext_ring(pt_bot - tang_bot * 0.0035, nf_bot, hx=0.0124, chord=0.0755)
    bp_r1 = ext_ring(pt_bot + tang_bot * 0.0025, nf_bot, hx=0.0132, chord=0.0785)
    bp_r2 = ext_ring(pt_bot + tang_bot * 0.0135, nf_bot, hx=0.0134, chord=0.0800)
    bp_r3 = ext_ring(pt_bot + tang_bot * 0.0175, nf_bot, hx=0.0120, chord=0.0755)
    make_loft("V2_ExtMag_Bumper", [bp_r0, bp_r1, bp_r2, bp_r3], True, True, asset=A, slot="Polymer", pid=PID_MAG_BUMPER, auto_angle=38.0)

    # 1E) Reinforced Steel Feed Tower Collar, Steel Front/Rear AK Locking Lugs & Exposed Top 7.62x39 Brass Round! (Metal slot)
    # Top feed lip rails (z=+0.074..+0.0845, matching magwell entry!)
    for side_s, sign in [("R", -1.0), ("L", 1.0)]:
        xa = CX_EXT + sign * 0.0078
        xb = CX_EXT + sign * 0.0110
        make_box(f"V2_ExtMag_FeedLip_{side_s}", min(xa, xb), max(xa, xb), 0.0085, 0.0765, 0.0735, 0.0846, bevel_w=0.0004, asset=A, slot="Metal", pid=PID_MAG_STEEL)
    # Front & rear reinforced steel locking lugs (matching AK/A762 magwell catch!)
    make_box("V2_ExtMag_RearLug", CX_EXT - 0.0076, CX_EXT + 0.0076, 0.0740, 0.0815, 0.0645, 0.0745, bevel_w=0.0005, asset=A, slot="Metal", pid=PID_MAG_STEEL)
    make_box("V2_ExtMag_FrontLug", CX_EXT - 0.0076, CX_EXT + 0.0076, 0.0025, 0.0095, 0.0665, 0.0755, bevel_w=0.0005, asset=A, slot="Metal", pid=PID_MAG_STEEL)
    # Top exposed 7.62x39mm brass cartridge seated inside feed lips
    add_cartridge("V2_ExtMag_TopRound", (CX_EXT - 0.0026, 0.068, 0.0810), (CX_EXT - 0.0026, 0.012, 0.0835), asset=A, slot="Metal", scale=0.96)
    add_cartridge("V2_ExtMag_SubRound", (CX_EXT + 0.0030, 0.068, 0.0735), (CX_EXT + 0.0030, 0.013, 0.0760), asset=A, slot="Metal", scale=0.96)


# ==============================================================================
# 2. 60-ROUND STAMPED-STEEL RUSSIAN 6P68 DRUM MAGAZINE (SM_A762_drum)
# ==============================================================================
def build_drum_mag():
    """Author 60rd drum magazine in exact WPN_SOCKET_Magazine Blender metres (-Y = muzzle).
    Exact measured UE bounds:
      X=[-6.071, +6.222] cm -> center CX_DRUM = +0.00076 m, R = 0.0608 m
      Z=[-11.075, +8.946] cm -> drum center Z_c = -0.0505 m, feed neck top Z = +0.0894 m
      Y_ue=[-8.103, +2.323] cm -> Y_bl=[-0.0232, +0.0810] m
        Drum body span: Y_ue in [-5.82, +1.89] cm -> Y_bl in [-0.0189 (front/muzzle), +0.0582 (rear/shooter)]!
        Feed neck top (z=+8.95 cm): Y_ue in [-8.10, -0.86] cm -> Y_bl in [+0.0086, +0.0810]!
    """
    A = "Drum"
    CZ = -0.0505     # Drum circle center Z (m)
    R_DRUM = 0.0604  # Drum outer shell radius (m) -> diameter 12.08 cm, exact match to original 12.29 cm with rolled bead!
    YF = -0.0182     # Front drum wall (toward muzzle, -Y_bl)
    YR =  0.0575     # Rear drum wall (toward shooter, +Y_bl)

    # 2A) Smooth 48-Segment Stamped-Steel Drum Outer Shell + Rolled Flange Lips + 3 Circumferential Stiffening Beads
    make_cyl("V2_Drum_MainShell", (CX_DRUM, YF + 0.002, CZ), (CX_DRUM, YR - 0.002, CZ), R_DRUM, R_DRUM, 48, bevel_w=0.0012, bevel_segs=3, asset=A, slot="Steel", pid=PID_MAG_STEEL, auto_angle=48.0)
    # Rolled front & rear welded perimeter lip rings (signature Russian AK/RPK steel drum rim!)
    make_cyl("V2_Drum_FrontRim", (CX_DRUM, YF - 0.0005, CZ), (CX_DRUM, YF + 0.0042, CZ), R_DRUM + 0.0012, R_DRUM + 0.0012, 48, bevel_w=0.0008, bevel_segs=2, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR, auto_angle=48.0)
    make_cyl("V2_Drum_RearRim",  (CX_DRUM, YR - 0.0042, CZ), (CX_DRUM, YR + 0.0005, CZ), R_DRUM + 0.0012, R_DRUM + 0.0012, 48, bevel_w=0.0008, bevel_segs=2, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR, auto_angle=48.0)
    # 3 Crisp circumferential stamped stiffening ribs around drum belly!
    for ry in (0.001, 0.020, 0.039):
        make_cyl(f"V2_Drum_BellyRib_{ry:.3f}", (CX_DRUM, ry - 0.0022, CZ), (CX_DRUM, ry + 0.0022, CZ), R_DRUM + 0.0011, R_DRUM + 0.0011, 48, bevel_w=0.0006, bevel_segs=2, asset=A, slot="Steel", pid=PID_MAG_STEEL, auto_angle=48.0)

    # Lower tactical anti-slip polymer bumper/grip pads on left & right lower arcs (where left hand cradles the drum!)
    for side_s, ang0, ang1 in [("R", 198.0, 244.0), ("L", 296.0, 342.0)]:
        pad_rings = []
        for k in range(9):
            a = math.radians(ang0 + (ang1 - ang0) * (k / 8.0))
            ca, sa = math.cos(a), math.sin(a)
            r_in = R_DRUM - 0.0005
            r_out = R_DRUM + 0.0016
            pad_rings.append([
                (CX_DRUM + ca * r_in,  YF + 0.009, CZ + sa * r_in),
                (CX_DRUM + ca * r_out, YF + 0.011, CZ + sa * r_out),
                (CX_DRUM + ca * r_out, YR - 0.011, CZ + sa * r_out),
                (CX_DRUM + ca * r_in,  YR - 0.009, CZ + sa * r_in),
            ])
        make_loft(f"V2_Drum_GripPad_{side_s}", pad_rings, True, True, asset=A, slot="Polymer", pid=PID_MAG_STIPPLE, auto_angle=45.0)

    # 2B) FRONT FACE (YF = -0.0182, facing muzzle): Concentric Stamped Rings + Winding Key + Brass Witness Window!
    # Concentric stamped structural stepped plates
    make_cyl("V2_Drum_FrontDishOuter", (CX_DRUM, YF - 0.0018, CZ), (CX_DRUM, YF + 0.001, CZ), 0.0520, 0.0545, 48, bevel_w=0.0007, asset=A, slot="Steel", pid=PID_MAG_STEEL, auto_angle=48.0)
    make_cyl("V2_Drum_FrontDishMid",   (CX_DRUM, YF - 0.0026, CZ), (CX_DRUM, YF - 0.0005, CZ), 0.0345, 0.0365, 44, bevel_w=0.0006, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR, auto_angle=48.0)
    # Central machined rotor hub & folding CNC winding key (iconic Russian RPK drum front detail!)
    make_cyl("V2_Drum_WindHub",        (CX_DRUM, YF - 0.0062, CZ), (CX_DRUM, YF - 0.0015, CZ), 0.0135, 0.0155, 32, bevel_w=0.0006, asset=A, slot="Steel", pid=PID_MAG_KNURL, auto_angle=48.0)
    make_cyl("V2_Drum_WindNut",        (CX_DRUM, YF - 0.0082, CZ), (CX_DRUM, YF - 0.0055, CZ), 0.0062, 0.0068, 6,  bevel_w=0.0004, asset=A, slot="Steel", pid=PID_MAG_RIVET, auto_angle=30.0)
    # Sculpted steel winding key lever spanning diagonally across front hub
    wk_pts = [
        (CX_DRUM - 0.0052, CZ - 0.0065),
        (CX_DRUM + 0.0052, CZ - 0.0065),
        (CX_DRUM + 0.0044, CZ + 0.0255),
        (CX_DRUM + 0.0022, CZ + 0.0285),
        (CX_DRUM - 0.0022, CZ + 0.0285),
        (CX_DRUM - 0.0044, CZ + 0.0255),
    ]
    make_prism_y("V2_Drum_WindingKey", wk_pts, YF - 0.0068, YF - 0.0022, bevel_w=0.0006, segs=2, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR)
    # Front winding key thumb tab
    make_cyl("V2_Drum_WindTab", (CX_DRUM, YF - 0.0092, CZ + 0.0225), (CX_DRUM, YF - 0.0055, CZ + 0.0225), 0.0042, 0.0042, 18, bevel_w=0.0004, asset=A, slot="Steel", pid=PID_MAG_KNURL)

    # Front curved brass-round witness slot (bottom-right quadrant, angles -60..-10 deg)
    # Deep dark bezel + curved inner cavity + 5 gleaming 7.62x39mm brass cartridge tips pointing forward!
    for side_ang0, side_ang1, tag in [(-65.0, -15.0, "FR")]:
        w_rings = []
        for k in range(9):
            a = math.radians(side_ang0 + (side_ang1 - side_ang0) * (k / 8.0))
            ca, sa = math.cos(a), math.sin(a)
            r0, r1 = 0.0395, 0.0495
            w_rings.append([
                (CX_DRUM + ca * r0, YF - 0.0022, CZ + sa * r0),
                (CX_DRUM + ca * r1, YF - 0.0022, CZ + sa * r1),
                (CX_DRUM + ca * r1, YF - 0.0010, CZ + sa * r1),
                (CX_DRUM + ca * r0, YF - 0.0010, CZ + sa * r0),
            ])
        make_loft(f"V2_Drum_WinRecess_{tag}", w_rings, True, True, asset=A, slot="Polymer", pid=PID_INNER_CAVITY, auto_angle=35.0)
        for ri in range(5):
            a = math.radians(side_ang0 + 6.0 + (side_ang1 - side_ang0 - 12.0) * (ri / 4.0))
            rx, rz = CX_DRUM + math.cos(a) * 0.0445, CZ + math.sin(a) * 0.0445
            make_cyl(f"V2_Drum_FrontBullet_{ri}", (rx, YF - 0.0028, rz), (rx, YF - 0.0008, rz), 0.0022, 0.0038, 14, bevel_w=0.0002, asset=A, slot="Steel", pid=PID_MAG_COPPER)

    # 8 Perimeter rivets on front face
    for k in range(8):
        a = math.radians(22.5 + k * 45.0)
        make_dome_rivet(f"V2_Drum_FrontRivet_{k}", (CX_DRUM + math.cos(a) * 0.0555, YF - 0.0006, CZ + math.sin(a) * 0.0555), (0, -1, 0), r=0.0022, h=0.0013, asset=A, slot="Steel", pid=PID_MAG_RIVET)

    # 2C) REAR FACE (YR = +0.0575, facing shooter — ALWAYS visible in 1P & Rear 3/4!):
    # Hinged Russian RPK loading cover plate + heavy top hinge knuckles + twin side latch levers + rear brass cartridge rim window!
    make_cyl("V2_Drum_RearDoorOuter", (CX_DRUM, YR - 0.001, CZ), (CX_DRUM, YR + 0.0022, CZ), 0.0545, 0.0522, 48, bevel_w=0.0008, asset=A, slot="Steel", pid=PID_MAG_STEEL, auto_angle=48.0)
    make_cyl("V2_Drum_RearDoorRing",  (CX_DRUM, YR + 0.0012, CZ), (CX_DRUM, YR + 0.0034, CZ), 0.0365, 0.0345, 44, bevel_w=0.0006, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR, auto_angle=48.0)
    # Central stamped tension-release hub & push button on rear door
    make_cyl("V2_Drum_RearHub",       (CX_DRUM, YR + 0.0024, CZ), (CX_DRUM, YR + 0.0056, CZ), 0.0155, 0.0138, 32, bevel_w=0.0006, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR, auto_angle=48.0)
    make_cyl("V2_Drum_RearBtn",       (CX_DRUM, YR + 0.0048, CZ), (CX_DRUM, YR + 0.0076, CZ), 0.0078, 0.0072, 24, bevel_w=0.0005, asset=A, slot="Steel", pid=PID_MAG_KNURL, auto_angle=48.0)

    # Heavy twin hinge knuckles + steel hinge pin at top of rear door (Z = CZ + 0.0535 = +0.0030)
    for hx0, hx1, hn in [(CX_DRUM - 0.022, CX_DRUM - 0.012, "R"), (CX_DRUM + 0.012, CX_DRUM + 0.022, "L")]:
        make_box(f"V2_Drum_HingeKnuckle_{hn}", hx0, hx1, YR - 0.001, YR + 0.0068, CZ + 0.0485, CZ + 0.0585, bevel_w=0.0007, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR)
    make_cyl("V2_Drum_HingePin", (CX_DRUM - 0.0255, YR + 0.0038, CZ + 0.0535), (CX_DRUM + 0.0255, YR + 0.0038, CZ + 0.0535), 0.0026, 0.0026, 18, bevel_w=0.0003, asset=A, slot="Steel", pid=PID_MAG_RIVET)

    # Twin spring-loaded rear door clamping latches (left & right at Z = CZ + 0.008)
    for side_s, sign in [("R", -1.0), ("L", 1.0)]:
        lx = CX_DRUM + sign * 0.0520
        make_box(f"V2_Drum_LatchBase_{side_s}", lx - 0.0055, lx + 0.0055, YR - 0.0015, YR + 0.0052, CZ - 0.009, CZ + 0.009, bevel_w=0.0006, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR)
        make_box(f"V2_Drum_LatchTab_{side_s}",  lx - 0.0038, lx + 0.0038, YR + 0.0035, YR + 0.0078, CZ - 0.014, CZ + 0.004, bevel_w=0.0005, asset=A, slot="Steel", pid=PID_MAG_KNURL)
        make_cyl(f"V2_Drum_LatchPin_{side_s}", (lx, YR + 0.001, CZ + 0.0045), (lx, YR + 0.0068, CZ + 0.0045), 0.0022, 0.0022, 14, bevel_w=0.0002, asset=A, slot="Steel", pid=PID_MAG_RIVET)

    # Rear curved ammo witness window (left-lower quadrant, 130..185 deg -> gleams in 1P & Rear 3/4 view!)
    rw_rings = []
    for k in range(11):
        a = math.radians(205.0 + 70.0 * (k / 10.0))
        ca, sa = math.cos(a), math.sin(a)
        r0, r1 = 0.0390, 0.0495
        rw_rings.append([
            (CX_DRUM + ca * r0, YR + 0.0018, CZ + sa * r0),
            (CX_DRUM + ca * r1, YR + 0.0018, CZ + sa * r1),
            (CX_DRUM + ca * r1, YR + 0.0030, CZ + sa * r1),
            (CX_DRUM + ca * r0, YR + 0.0030, CZ + sa * r0),
        ])
    make_loft("V2_Drum_RearWinRecess", rw_rings, True, True, asset=A, slot="Polymer", pid=PID_INNER_CAVITY, auto_angle=35.0)
    # 7 Gleaming Brass 7.62x39mm Cartridge Case Heads (with primer dimples!) visible inside rear window!
    for ri in range(7):
        a = math.radians(212.0 + 56.0 * (ri / 6.0))
        rx, rz = CX_DRUM + math.cos(a) * 0.0442, CZ + math.sin(a) * 0.0442
        make_cyl(f"V2_Drum_RearBrass_{ri}", (rx, YR + 0.0016, rz), (rx, YR + 0.0038, rz), 0.0046, 0.0044, 16, bevel_w=0.0002, asset=A, slot="Steel", pid=PID_MAG_BRASS)
        make_cyl(f"V2_Drum_RearPrimer_{ri}", (rx, YR + 0.0036, rz), (rx, YR + 0.0041, rz), 0.0018, 0.0018, 12, bevel_w=0.0, asset=A, slot="Steel", pid=PID_MAG_COPPER)

    # 8 Perimeter rivets on rear door
    for k in range(8):
        a = math.radians(22.5 + k * 45.0)
        make_dome_rivet(f"V2_Drum_RearRivet_{k}", (CX_DRUM + math.cos(a) * 0.0555, YR + 0.0016, CZ + math.sin(a) * 0.0555), (0, 1, 0), r=0.0022, h=0.0013, asset=A, slot="Steel", pid=PID_MAG_RIVET)

    # 2D) HEAVY WELDED & RIBBED STAMPED-STEEL FEED TOWER (Replaces the 4-poly faceted stick!)
    # Measured exact feed neck stations from Step 1 (converted to Blender metres y_bl = -y_ue/100):
    #   z=+0.006 -> drum top saddle housing (x in [-0.0275, +0.0290], y_bl in [-0.0230, +0.0581])
    #   z=+0.023 -> stepped reinforcement collar (x in [-0.0262, +0.0278], y_bl in [-0.0145, +0.0539])
    #   z=+0.039 -> neck base (x in [-0.0119, +0.0132], y_bl in [-0.0085, +0.0605])
    #   z=+0.056 -> neck mid  (x in [-0.0118, +0.0130], y_bl in [-0.0028, +0.0673])
    #   z=+0.073 -> neck high (x in [-0.0118, +0.0128], y_bl in [+0.0029, +0.0742])
    #   z=+0.089 -> feed lips (x in [-0.0117, +0.0126], y_bl in [+0.0086, +0.0810])

    # Heavy cast/stamped top drum bridge saddle seamlessly joining round drum shell to feed tower!
    saddle_rings = [
        [(CX_DRUM + px, 0.0195 + py, 0.0020) for px, py in rounded_rect_2d(0.056, 0.077, 0.007, 4)],
        [(CX_DRUM + px, 0.0200 + py, 0.0135) for px, py in rounded_rect_2d(0.054, 0.075, 0.006, 4)],
        [(CX_DRUM + px, 0.0215 + py, 0.0225) for px, py in rounded_rect_2d(0.048, 0.068, 0.005, 4)],
        [(CX_DRUM + px, 0.0245 + py, 0.0275) for px, py in rounded_rect_2d(0.032, 0.066, 0.004, 4)],
    ]
    make_loft("V2_Drum_TopSaddle", saddle_rings, True, True, asset=A, slot="Steel", pid=PID_MAG_STEEL, auto_angle=40.0)
    # 4 Heavy structural saddle bolts
    for sx in (CX_DRUM - 0.021, CX_DRUM + 0.021):
        for sy in (-0.009, 0.048):
            make_dome_rivet(f"V2_Drum_SaddleBolt_{sx:.3f}_{sy:.3f}", (sx, sy, 0.0222), (0, 0, 1), r=0.0024, h=0.0014, asset=A, slot="Steel", pid=PID_MAG_RIVET)

    # Smooth multi-station sculpted steel feed tower with chamfered front/rear spines & twin vertical reinforcement ribs!
    neck_stations = [
        # (z, y_front_bl, y_back_bl, hx)
        (0.0230, -0.0125, 0.0545, 0.0138),
        (0.0320, -0.0102, 0.0578, 0.0124),
        (0.0450, -0.0060, 0.0628, 0.0120),
        (0.0600, -0.0012, 0.0688, 0.0119),
        (0.0750,  0.0038, 0.0752, 0.0118),
        (0.0894,  0.0086, 0.0810, 0.0114),
    ]
    neck_rings = []
    for zv, yf_b, yb_b, hx in neck_stations:
        ym = 0.5 * (yf_b + yb_b)
        ly = yb_b - yf_b
        pts2d = rounded_rect_2d(hx * 2.0, ly, 0.0032, n_corner=4)
        neck_rings.append([(CX_DRUM + px, ym + py, zv) for px, py in pts2d])
    make_loft("V2_Drum_FeedNeck", neck_rings, True, True, asset=A, slot="Steel", pid=PID_MAG_STEEL, auto_angle=40.0)

    # Twin crisp vertical stamped steel stiffening ribs on BOTH sides of feed tower (eliminates flat look 100%!)
    for side_s, sign in [("R", -1.0), ("L", 1.0)]:
        for rib_i, frac in enumerate([0.28, 0.72]):
            r_rings = []
            for zv, yf_b, yb_b, hx in neck_stations[:-1]:
                yc = yf_b + (yb_b - yf_b) * frac
                xi = CX_DRUM + sign * (hx - 0.0006)
                xo = CX_DRUM + sign * (hx + 0.0014)
                r_rings.append([
                    (xi, yc - 0.0036, zv),
                    (xo, yc - 0.0020, zv),
                    (xo, yc + 0.0020, zv),
                    (xi, yc + 0.0036, zv),
                ])
            make_loft(f"V2_Drum_NeckRib_{side_s}_{rib_i}", r_rings, True, True, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR, auto_angle=35.0)
        # Welded steel side gusset collar at feed-neck/saddle junction
        xa = CX_DRUM + sign * 0.0115
        xb = CX_DRUM + sign * 0.0165
        make_box(f"V2_Drum_NeckGusset_{side_s}", min(xa, xb), max(xa, xb), -0.013, 0.056, 0.0215, 0.0325, bevel_w=0.0010, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR)

    # Reinforced front/rear steel locking lugs + exposed top 7.62x39mm brass cartridge inside feed lips!
    make_box("V2_Drum_RearLug",  CX_DRUM - 0.0076, CX_DRUM + 0.0076, 0.0755, 0.0835, 0.0680, 0.0785, bevel_w=0.0005, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR)
    make_box("V2_Drum_FrontLug", CX_DRUM - 0.0076, CX_DRUM + 0.0076, 0.0030, 0.0105, 0.0700, 0.0790, bevel_w=0.0005, asset=A, slot="Steel", pid=PID_MAG_STEEL_BR)
    add_cartridge("V2_Drum_TopRound", (CX_DRUM - 0.0025, 0.072, 0.0865), (CX_DRUM - 0.0025, 0.016, 0.0888), asset=A, slot="Steel", scale=0.96)


# ==============================================================================
# 3. WORKBENCH ASSEMBLY 30-ROUND WAFFLE MAGAZINE (SM_GA_a762_magazine)
# ==============================================================================
def build_workbench_mag():
    """Import our exact V2.0 30-round waffle magazine from A762V2_20261209/Source/A762_V2_Master.blend,
    rotate to lay flat centered inside original SM_GA_a762_magazine bounds ([-8.52..+8.52]x[-7.62..+7.62]x[-1.28..+1.28] cm).
    """
    src_blend = Path(r"F:\FPSGAMEData\ArtProduction\A762V2_20261209\Source\A762_V2_Master.blend")
    if not src_blend.exists():
        print("WARN: A762_V2_Master.blend not found; skipping SM_GA_a762_magazine")
        return
    with bpy.data.libraries.load(str(src_blend), link=False) as (data_from, data_to):
        data_to.objects = [n for n in data_from.objects if n == "A762V2_Magazine_SOCKET_Magazine" or n.startswith("V2_Mag_")]

    mag_objs = [o for o in data_to.objects if o is not None]
    if not mag_objs:
        return
    for o in mag_objs:
        bpy.context.collection.objects.link(o)

    # Join into one clean mesh preserving existing UV0 (matches MI_A762V2_Magazine 1:1!)
    bpy.ops.object.select_all(action="DESELECT")
    for o in mag_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = mag_objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = "SM_GA_a762_magazine_V2"

    # Lay flat: rotate +90 deg around Y so original thin X axis (+-0.0128m) becomes Z axis (+-0.0128m!),
    # then center bounding box at (0,0,0) matching original [-8.52..+8.52]x[-7.62..+7.62]x[-1.28..+1.28] cm!
    rot_m = Matrix.Rotation(math.pi * 0.5, 4, "Y")
    for v in ob.data.vertices:
        v.co = rot_m @ v.co
    xs = [v.co.x for v in ob.data.vertices]
    ys = [v.co.y for v in ob.data.vertices]
    zs = [v.co.z for v in ob.data.vertices]
    cx, cy, cz = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))
    for v in ob.data.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= cz
    ob.data.update()
    finalize_mesh(ob, True, 42.0)
    ob["mag_asset"] = "WorkbenchMag"
    PARTS.append({"obj": ob, "asset": "WorkbenchMag", "slot": "Magazine", "pid": PID_MAG_POLYMER})
    print(f"BUILT_WORKBENCH_MAG: verts={len(ob.data.vertices)} tris={sum(len(p.vertices)-2 for p in ob.data.polygons)}")


# ==============================================================================
# UV PACK, CYCLES FLOAT32 POSITION + AO/EDGE/NORMAL/PARTID BAKE & UE .BIN EXPORT
# ==============================================================================
def unwrap_and_bake_group(group_name, objs, res=2048):
    # Join objects per group temporarily? NO — keep them separate or join per (asset, slot)!
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    merged = bpy.context.view_layer.objects.active
    merged.name = f"M_{group_name}"

    # Smart UV Project cleanly with non-overlapping islands
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.008, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Configure Cycles CPU bake
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 16
    scene.render.bake.use_clear = True
    scene.render.bake.use_selected_to_active = False

    def bake_pass(tag, mat_builder, is_float32=False):
        img = bpy.data.images.new(f"{group_name}_{tag}", width=res, height=res, alpha=False, float_buffer=is_float32)
        img.colorspace_settings.name = "Non-Color"
        mat = bpy.data.materials.new(f"Bake_{group_name}_{tag}")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        em_n = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(em_n.outputs["Emission"], out_n.inputs["Surface"])
        mat_builder(nt, em_n)
        tex_n = nt.nodes.new("ShaderNodeTexImage")
        tex_n.image = img
        nt.nodes.active = tex_n

        merged.data.materials.clear()
        merged.data.materials.append(mat)
        bpy.ops.object.select_all(action="DESELECT")
        merged.select_set(True)
        bpy.context.view_layer.objects.active = merged
        bpy.ops.object.bake(type="EMIT")

        if is_float32:
            buf = np.empty(res * res * 4, dtype=np.float32)
            img.pixels.foreach_get(buf)
            # Flip vertically so row 0 is top (matching PIL PNG convention!)
            arr = buf.reshape((res, res, 4))[::-1, :, :3].copy()
            np.save(str(BAKE_DIR / f"{group_name}_{tag}.npy"), arr)
            print(f"BAKED: {group_name}_{tag}.npy ({res}px)", flush=True)
        else:
            img.filepath_raw = str(BAKE_DIR / f"{group_name}_{tag}.png")
            img.file_format = "PNG"
            scene.render.image_settings.color_mode = "RGB"
            scene.render.image_settings.color_depth = "8"
            img.save()
            print(f"BAKED: {group_name}_{tag}.png ({res}px)", flush=True)

        bpy.data.images.remove(img)
        bpy.data.materials.remove(mat)

    # 1) Exact IEEE-754 float32 world position (.npy)
    def build_pos(nt, em):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(g.outputs["Position"], em.inputs["Color"])

    # 2) World normal encoded 0..1
    def build_nrm(nt, em):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        m = nt.nodes.new("ShaderNodeVectorMath")
        m.operation = "MULTIPLY_ADD"
        m.inputs[1].default_value = (0.5, 0.5, 0.5)
        m.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(g.outputs["Normal"], m.inputs[0])
        nt.links.new(m.outputs["Vector"], em.inputs["Color"])

    # 3) PartID vertex color
    def build_pid(nt, em):
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = "PartID"
        nt.links.new(a.outputs["Color"], em.inputs["Color"])

    # 4) AO (B), Cavity (G), Edge/Pointiness (R)
    def build_aoedge(nt, em):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 16
        ao.inputs["Distance"].default_value = 0.032

        # Convex Edge from Pointiness (>0.505 -> 0..1)
        sub_e = nt.nodes.new("ShaderNodeMath")
        sub_e.operation = "SUBTRACT"
        sub_e.inputs[1].default_value = 0.502
        nt.links.new(g.outputs["Pointiness"], sub_e.inputs[0])
        mul_e = nt.nodes.new("ShaderNodeMath")
        mul_e.operation = "MULTIPLY"
        mul_e.inputs[1].default_value = 18.0
        mul_e.use_clamp = True
        nt.links.new(sub_e.outputs["Value"], mul_e.inputs[0])

        # Cavity from Pointiness (<0.498 -> 0..1) + short AO occlusion
        sub_c = nt.nodes.new("ShaderNodeMath")
        sub_c.operation = "SUBTRACT"
        sub_c.inputs[0].default_value = 0.498
        nt.links.new(g.outputs["Pointiness"], sub_c.inputs[1])
        mul_c = nt.nodes.new("ShaderNodeMath")
        mul_c.operation = "MULTIPLY"
        mul_c.inputs[1].default_value = 18.0
        mul_c.use_clamp = True
        nt.links.new(sub_c.outputs["Value"], mul_c.inputs[0])

        inv_ao = nt.nodes.new("ShaderNodeMath")
        inv_ao.operation = "SUBTRACT"
        inv_ao.inputs[0].default_value = 1.0
        nt.links.new(ao.outputs["AO"], inv_ao.inputs[1])

        cav_max = nt.nodes.new("ShaderNodeMath")
        cav_max.operation = "MAXIMUM"
        cav_max.use_clamp = True
        nt.links.new(mul_c.outputs["Value"], cav_max.inputs[0])
        nt.links.new(inv_ao.outputs["Value"], cav_max.inputs[1])

        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(mul_e.outputs["Value"], comb.inputs["Red"])
        nt.links.new(cav_max.outputs["Value"], comb.inputs["Green"])
        nt.links.new(ao.outputs["AO"], comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], em.inputs["Color"])

    bake_pass("pos", build_pos, is_float32=True)
    bake_pass("nrm", build_nrm, is_float32=False)
    bake_pass("pid", build_pid, is_float32=False)
    bake_pass("aoedge", build_aoedge, is_float32=False)
    return merged


def export_ue_bin(obj, bin_path: Path):
    """Export mesh in UE StaticMesh cm (x*100, -y*100, z*100; normal (nx,-ny,nz); uv (u,1-v))."""
    me = obj.data
    me.calc_loop_triangles()
    nv = len(me.vertices)
    nt = len(me.loop_triangles)
    uv_layer = me.uv_layers.active.data if me.uv_layers.active else None

    pos = array.array("f")
    for v in me.vertices:
        pos.extend((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0))

    tri = array.array("i")
    nrm = array.array("f")
    uv0 = array.array("f")
    for lt in me.loop_triangles:
        v0, v1, v2 = lt.vertices
        l0, l1, l2 = lt.loops
        tri.extend((v0, v1, v2))
        for li in (l0, l1, l2):
            no = me.loops[li].normal
            nrm.extend((no.x, -no.y, no.z))
            if uv_layer:
                uv = uv_layer[li].uv
                uv0.extend((uv.x, 1.0 - uv.y))
            else:
                uv0.extend((0.0, 0.0))

    head = {"vertices": nv, "triangles": nt, "uv_sets": 1}
    with bin_path.open("wb") as f:
        f.write((json.dumps(head) + "\n").encode("utf-8"))
        pos.tofile(f)
        tri.tofile(f)
        nrm.tofile(f)
        uv0.tofile(f)
    print(f"EXPORTED: {bin_path.name:36s} verts={nv:6d} tris={nt:6d}", flush=True)
    return head


def main():
    build_ext_mag()
    build_drum_mag()
    build_workbench_mag()

    # Save master CAD blend before destructive bake join
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC_DIR / "A762_Mags_V2_Master.blend"))

    # Group by (asset, slot) and bake + export
    manifest = {"ExtMag": [], "Drum": [], "WorkbenchMag": []}
    groups = {}
    for p in PARTS:
        key = (p["asset"], p["slot"])
        groups.setdefault(key, []).append(p["obj"])

    # Hide other assets during Cycles AO baking so ExtMag and Drum don't cast AO shadows on each other!
    for (asset, slot), objs in groups.items():
        if asset == "WorkbenchMag":
            # Reuses existing MI_A762V2_Magazine UV0 directly — no re-unwrap or bake needed!
            info = export_ue_bin(objs[0], EXP_DIR / "SM_GA_a762_magazine_V2.bin")
            manifest["WorkbenchMag"].append({"slot": "M_A762_Magazine", "file": "SM_GA_a762_magazine_V2.bin", **info})
            continue

        # Unhide only objects belonging to THIS asset so cross-slot AO (Polymer <-> Metal) bakes authentically!
        for o in list(bpy.data.objects):
            o.hide_render = (o.get("mag_asset") != asset)

        gname = f"{asset}_{slot}"
        merged = unwrap_and_bake_group(gname, objs, res=2048)
        merged["mag_asset"] = asset
        bname = f"SM_A762_{gname}_V2.bin"
        info = export_ue_bin(merged, EXP_DIR / bname)
        manifest[asset].append({"slot": f"M_A762V2_{gname}", "group": gname, "file": bname, **info})

    (EXP_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("A762_MAGS_V2_BLENDER_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
