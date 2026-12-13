"""Step 1 (V4.0 Focused Body & Handguard Edition): Author A762 Legendary "Arcane Amethyst Energy System"
in Blender 5.1 — FOCUSED 100% ON RECEIVER (Body) + BARREL/HANDGUARD (Handguard) + GOLD CONTROLS + AMETHYST CRYSTALS!
(Factory A762 V2.0 grip, stock, magazine & muzzle are preserved verbatim on UE import — zero unrelated part bloat!)
"""
import json
import math
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762Amethyst_20261209")
SRC_DIR = PROD / "Source"
EXP_DIR = PROD / "Exports"
BAKE_DIR = PROD / "Bake"
VFX_DIR = PROD / "VFX"
for d in (SRC_DIR, EXP_DIR, BAKE_DIR, VFX_DIR):
    d.mkdir(parents=True, exist_ok=True)

FRAMES_PATH = Path(r"D:\FPS3D\FPSGAME\SourceAssets\A762ReceiverGrip20261001\Input\frames.json")
FRAMES = json.loads(FRAMES_PATH.read_text(encoding="utf-8"))

# Exact A762 WPN_root metres contracts (100% parity with V2.2 & EM-Rail!)
CX = 0.00056
BARREL_Z = 0.05440
GAS_Z = 0.08040
RAIL_TOP_Z = 0.09950
MUZZLE_Y = -0.51736
REAR_SIGHT_Y = 0.05576
REAR_SIGHT_Z = 0.10650
FRONT_SIGHT_Y = -0.49144
FRONT_SIGHT_Z = 0.09350

SLOT_BODY = "M_A762_Body"
SLOT_HG = "M_A762_Handguard"
SLOT_GRIP = "M_A762_FactoryRearGrip"
SLOT_STOCK_M = "M_A762_FactoryStock_Metal"
SLOT_STOCK_R = "M_A762_FactoryStock_Rubber"
SLOT_MAG = "M_A762_Magazine"
SLOT_MUZZLE = "M_A762_Flash_Hider"
SLOT_GOLD = "M_A762_Amethyst_Gold"
SLOT_CRYSTAL = "M_A762_Amethyst_Crystal"

# Part-IDs (encoded into vertex/corner attribute for exact PBR + v3.2 relief height synthesis!)
PID_WHITE_CERAMIC   = 20   # Matte pearl-white ceramic tactical armor panels
PID_WHITE_HEX_GRIP  = 30   # Pearl-white ceramic with v3.2 micro-POM hexagonal grip knurling!
PID_WHITE_RIBS      = 40   # Crisp pearl-white armor exo-cage / cheek-rest / palm panel
PID_VIOLET_METAL    = 60   # Deep satin royal-violet anodized aluminum chassis / rail / stock frame
PID_VIOLET_POLY     = 75   # Deep matte dark-violet polymer grip / rubber buttpad
PID_DARK_CAVITY     = 90   # Deep jet-indigo recessed vent cavities & bolt channel
PID_BOLT_STEEL      = 105  # Satin titanium-lavender machined bolt carrier
PID_CHAMFER_GOLD    = 140  # Brushed champagne-gold hardware (also dedicated SLOT_GOLD!)
PID_GOLD_CONDUCTION = 155  # Magwell champagne-gold conduction collar (pulses on reload!)
PID_MAG_AMETHYST    = 185  # Translucent amethyst-purple curved magazine body (responds to MagEnergy!)
PID_MAG_BRASS_CORE  = 195  # Subtle internal stacked cartridge glow inside translucent mag
PID_CRYSTAL_CORE    = 220  # Receiver side faceted amethyst crystal core (OverloadAlpha + ConductionWave!)
PID_CRYSTAL_HG      = 235  # Handguard elongated faceted amethyst crystal cluster (OverloadAlpha!)

ALL_PARTS = []
MAT_CACHE = {}


def get_mat(slot_name):
    if slot_name not in MAT_CACHE:
        m = bpy.data.materials.new(slot_name)
        m.use_nodes = True
        MAT_CACHE[slot_name] = m
    return MAT_CACHE[slot_name]


def set_part_id(ob, pid):
    me = ob.data
    if "part_id" in me.attributes:
        me.attributes.remove(me.attributes["part_id"])
    attr = me.attributes.new(name="part_id", type="FLOAT", domain="CORNER")
    attr.data.foreach_set("value", [float(pid) / 255.0] * len(me.loops))


def register_part(ob, slot_name, bone="WPN_root", pid=PID_WHITE_CERAMIC):
    ob["slot"] = slot_name
    ob["bone"] = bone
    ob.data.materials.clear()
    ob.data.materials.append(get_mat(slot_name))
    set_part_id(ob, pid)
    ALL_PARTS.append(ob)
    return ob


def make_obj(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def apply_bevel(ob, width=0.00075, segs=2, angle_deg=30.0):
    if width <= 0.0:
        return
    m = ob.modifiers.new("Bevel", "BEVEL")
    m.width = width
    m.segments = segs
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle_deg)
    m.harden_normals = False
    m.use_clamp_overlap = True
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=m.name)


def finalize_mesh(ob, smooth=True, angle_deg=34.0, weighted_normals=True):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        try:
            mod = ob.modifiers.new("EdgeSplit", "EDGE_SPLIT")
            mod.use_edge_angle = True
            mod.split_angle = math.radians(angle_deg)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass
        if weighted_normals:
            try:
                wn = ob.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
                wn.mode = "FACE_AREA_WITH_ANGLE"
                wn.weight = 100
                wn.keep_sharp = True
                bpy.context.view_layer.objects.active = ob
                bpy.ops.object.modifier_apply(modifier=wn.name)
            except Exception:
                pass
    else:
        me.polygons.foreach_set("use_smooth", [False] * len(me.polygons))


def bool_cut(target, cutter):
    mod = target.modifiers.new("BoolCut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def make_box(name, x0, x1, y0, y1, z0, z1, bevel_w=0.0006, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_WHITE_CERAMIC, register=True):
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
        apply_bevel(ob, bevel_w, segs, 30.0)
    finalize_mesh(ob, True, 34.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_prism_y(name, pts_xz, y0, y1, bevel_w=0.00065, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_WHITE_CERAMIC, register=True):
    n = len(pts_xz)
    verts = [(x, y0, z) for x, z in pts_xz] + [(x, y1, z) for x, z in pts_xz]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, j + n, i + n))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs, 30.0)
    finalize_mesh(ob, True, 34.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_prism_x(name, pts_yz, x0, x1, bevel_w=0.00055, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_WHITE_CERAMIC, register=True):
    n = len(pts_yz)
    verts = [(x0, y, z) for y, z in pts_yz] + [(x1, y, z) for y, z in pts_yz]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i + n, j + n, j))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs, 30.0)
    finalize_mesh(ob, True, 34.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_cyl_raw(name, p0, p1, r0, r1, segs=24, cap=True):
    v0, v1 = Vector(p0), Vector(p1)
    axis = v1 - v0
    z_dir = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(z_dir.z) < 0.9 else Vector((1, 0, 0))
    x_dir = ref.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()
    verts = []
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        verts.append(tuple(v0 + (x_dir * ca + y_dir * sa) * r0))
    for k in range(segs):
        a = 2.0 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        verts.append(tuple(v1 + (x_dir * ca + y_dir * sa) * r1))
    faces = []
    for k in range(segs):
        kn = (k + 1) % segs
        faces.append((k, kn, kn + segs, k + segs))
    if cap:
        faces.append(tuple(reversed(range(segs))))
        faces.append(tuple(range(segs, 2 * segs)))
    return make_obj(name, verts, faces)


def make_cyl(name, p0, p1, r0, r1, segs=24, bevel_w=0.00035, slot=SLOT_BODY, bone="WPN_root", pid=PID_VIOLET_METAL, register=True):
    ob = make_cyl_raw(name, p0, p1, r0, r1, segs, True)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, 1, 34.0)
    finalize_mesh(ob, True, 38.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_lathe_x(name, x_r_pairs, y_c, z_c, segs=24, slot=SLOT_GOLD, bone="WPN_root", pid=PID_CHAMFER_GOLD, register=True):
    verts, faces = [], []
    n_r = len(x_r_pairs)
    for x, r in x_r_pairs:
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            verts.append((x, y_c + r * math.cos(a), z_c + r * math.sin(a)))
    for i in range(n_r - 1):
        b0, b1 = i * segs, (i + 1) * segs
        for k in range(segs):
            kn = (k + 1) % segs
            faces.append((b0 + k, b0 + kn, b1 + kn, b1 + k))
    faces.append(tuple(reversed(range(segs))))
    faces.append(tuple(range((n_r - 1) * segs, n_r * segs)))
    ob = make_obj(name, verts, faces)
    finalize_mesh(ob, True, 40.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_lathe_y(name, y_r_pairs, x_c, z_c, segs=28, slot=SLOT_GOLD, bone="WPN_root", pid=PID_CHAMFER_GOLD):
    verts, faces = [], []
    n_r = len(y_r_pairs)
    for y, r in y_r_pairs:
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            verts.append((x_c + r * math.cos(a), y, z_c + r * math.sin(a)))
    for i in range(n_r - 1):
        b0, b1 = i * segs, (i + 1) * segs
        for k in range(segs):
            kn = (k + 1) % segs
            faces.append((b0 + k, b0 + kn, b1 + kn, b1 + k))
    faces.append(tuple(reversed(range(segs))))
    faces.append(tuple(range((n_r - 1) * segs, n_r * segs)))
    ob = make_obj(name, verts, faces)
    finalize_mesh(ob, True, 40.0)
    register_part(ob, slot, bone, pid)
    return ob


def make_loft(name, rings, cap_start=True, cap_end=True, bevel_w=0.0, segs=1, slot=SLOT_BODY, bone="WPN_root", pid=PID_WHITE_CERAMIC, register=True, split_angle=24.0):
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
        faces.append(tuple(range((n_r - 1) * n_p, n_r * n_p)))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs, 28.0)
    finalize_mesh(ob, True, split_angle, weighted_normals=True)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_micro_screw(name, pos, normal, r=0.0014, h=0.00055, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD):
    p = Vector(pos)
    n = Vector(normal).normalized()
    make_cyl(name, p - n * 0.0003, p + n * h, r, r * 0.88, segs=6, bevel_w=0.00012, slot=slot, pid=pid)


def chamfer_rect_2d(length, height, corner=0.00055):
    hx, hz = length * 0.5, height * 0.5
    c = min(corner, hx * 0.35, hz * 0.35)
    return [
        ( hx - c, -hz), ( hx, -hz + c), ( hx, hz - c), ( hx - c, hz),
        (-hx + c,  hz), (-hx,  hz - c), (-hx, -hz + c), (-hx + c, -hz),
    ]


def stadium_2d(length, width, n_arc=8):
    """Exact factory A762 V2 2D stadium/oblong slot contour for the 5-port cylindrical compensator."""
    r = width * 0.5
    half_straight = max(1e-5, length * 0.5 - r)
    pts = []
    for i in range(n_arc + 1):
        a = -math.pi * 0.5 + math.pi * (i / n_arc)
        pts.append(( half_straight + r * math.cos(a), r * math.sin(a)))
    for i in range(n_arc + 1):
        a = math.pi * 0.5 + math.pi * (i / n_arc)
        pts.append((-half_straight + r * math.cos(a), r * math.sin(a)))
    return pts


def slanted_rect_yz(yc, zc, length, width, tilt_deg, corner=0.00045):
    raw = chamfer_rect_2d(length, width, corner)
    rad = math.radians(tilt_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return [(yc + u * ca - v * sa, zc + u * sa + v * ca) for u, v in raw]


def eval_cubic_bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (
        u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0],
        u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1],
    )


def make_countersunk_bolt(name, pos, normal, r=0.0017, h=0.0005, slot=SLOT_BODY, pid=PID_VIOLET_METAL, base_slot=SLOT_BODY):
    """Real 3D CNC countersunk fastener: dark bezel collar + chamfered hex/torx socket head."""
    p = Vector(pos)
    n = Vector(normal).normalized()
    make_cyl(f"{name}_Collar", p - n * 0.0004, p + n * (h * 0.35), r * 1.24, r * 1.15, segs=12, bevel_w=0.00010, slot=base_slot, pid=PID_DARK_CAVITY)
    make_cyl(f"{name}_Head",   p + n * (h * 0.10), p + n * h, r, r * 0.86, segs=6, bevel_w=0.00012, slot=slot, pid=pid)
    make_cyl(f"{name}_Socket", p + n * (h * 0.85), p + n * (h + 0.00012), r * 0.44, r * 0.40, segs=6, bevel_w=0.0, slot=base_slot, pid=PID_DARK_CAVITY)


def make_gem_prism(name, center, half_y, half_z, depth_x, outward_sign, yaw_deg=0.0, pitch_deg=0.0, asym=0.0, slot=SLOT_CRYSTAL, pid=PID_CRYSTAL_CORE):
    """Build a razor-sharp 18-facet asymmetric gem-cut amethyst crystal prism (strictly flat-shaded for true gemstone sparkle!)."""
    cx, cy, cz = center
    s = float(outward_sign)
    # 8-vertex cut girdle (elongated crisp octagonal gem silhouette)
    g_local = [
        (0.0, -half_y,        -half_z * (0.14 - asym * 0.10)),
        (0.0, -half_y * 0.62, -half_z * (0.96 + asym * 0.06)),
        (0.0,  half_y * 0.05, -half_z * 1.00),
        (0.0,  half_y * 0.68, -half_z * (0.88 - asym * 0.08)),
        (0.0,  half_y,         half_z * (0.08 + asym * 0.12)),
        (0.0,  half_y * 0.58,  half_z * (0.94 + asym * 0.06)),
        (0.0, -half_y * 0.08,  half_z * 1.00),
        (0.0, -half_y * 0.66,  half_z * (0.86 - asym * 0.06)),
    ]
    # Elevated sharp angular crystal table/ridge crown (4 crisp stepped ridge vertices -> faceted jewel bevels!)
    c_local = [
        (s * depth_x * 0.72, -half_y * 0.56,  half_z * (0.04 + asym * 0.16)),
        (s * depth_x * 1.00, -half_y * 0.06,  half_z * (0.20 - asym * 0.12)),
        (s * depth_x * 0.94,  half_y * 0.34, -half_z * (0.12 + asym * 0.10)),
        (s * depth_x * 0.64,  half_y * 0.58,  half_z * (0.08 - asym * 0.08)),
    ]
    # Recessed pavilion anchor back inside the dark crystal cavity
    b_local = [(p[0] - s * 0.0032, p[1] * 0.92, p[2] * 0.92) for p in g_local]

    # Subtle crystal cleavage rotation around X (pitch in YZ plane) and Z (yaw into flank)
    ry = math.radians(yaw_deg * s)
    rp = math.radians(pitch_deg)
    cyw, syw = math.cos(ry), math.sin(ry)
    cp, sp = math.cos(rp), math.sin(rp)

    def xform(pt):
        lx, ly, lz = pt
        # Rotate in YZ (pitch_deg)
        ly1 = ly * cp - lz * sp
        lz1 = ly * sp + lz * cp
        # Rotate in XY (yaw_deg)
        lx2 = lx * cyw - ly1 * syw
        ly2 = lx * syw + ly1 * cyw
        return (cx + lx2, cy + ly2, cz + lz1)

    verts = [xform(p) for p in (b_local + g_local + c_local)]
    # Indices: 0..7 back, 8..15 girdle, 16..19 crown ridge
    faces = []
    for i in range(8):
        j = (i + 1) % 8
        faces.append((i, j, 8 + j, 8 + i))
    # Crisp triangular & trapezoidal jewel facets (zero smooth pillow!)
    faces += [
        (8, 9, 16),
        (9, 10, 17, 16),
        (10, 11, 18, 17),
        (11, 12, 19, 18),
        (12, 13, 19),
        (13, 14, 17, 19),
        (14, 15, 16, 17),
        (15, 8, 16),
        (16, 17, 18),
        (17, 19, 18),
    ]
    ob = make_obj(name, verts, faces)
    finalize_mesh(ob, smooth=False)
    register_part(ob, slot, "WPN_root", pid)
    return ob


def make_faceted_amethyst_gem(name, center, half_y, half_z, depth_x, outward_sign, slot=SLOT_CRYSTAL, pid=PID_CRYSTAL_CORE):
    """Wrapper invoking crisp asymmetric gem-cut prism + nested daughter cleavage shard."""
    return make_gem_prism(name, center, half_y, half_z, depth_x, outward_sign, yaw_deg=0.0, pitch_deg=0.0, asym=0.15, slot=slot, pid=pid)


def make_beveled_frustum_x(name, poly_yz, x_in, x_mid, x_out, expand_out):
    """Build a watertight 2-stage 45-deg beveled boolean cutter along X:
    straight inner pocket [x_in..x_mid] + 45-deg flared outer bevel [x_mid..x_out].
    Uses exact signed-area CCW/CW outward edge normals -> 100% accurate on both convex AND concave polygons!
    """
    n = len(poly_yz)
    area2 = sum(poly_yz[i][0] * poly_yz[(i + 1) % n][1] - poly_yz[(i + 1) % n][0] * poly_yz[i][1] for i in range(n))
    ccw = 1.0 if area2 >= 0.0 else -1.0
    exp_pts = []
    for i in range(n):
        p_prev = poly_yz[(i - 1) % n]
        p_cur  = poly_yz[i]
        p_next = poly_yz[(i + 1) % n]
        e1y, e1z = p_cur[0] - p_prev[0], p_cur[1] - p_prev[1]
        e2y, e2z = p_next[0] - p_cur[0], p_next[1] - p_cur[1]
        l1 = math.hypot(e1y, e1z) + 1e-9
        l2 = math.hypot(e2y, e2z) + 1e-9
        e1y, e1z = e1y / l1, e1z / l1
        e2y, e2z = e2y / l2, e2z / l2
        # Exact right-hand outward normal for CCW polygon (or left-hand for CW) — works on concave corners!
        n1y, n1z = ccw * e1z, -ccw * e1y
        n2y, n2z = ccw * e2z, -ccw * e2y
        by, bz = n1y + n2y, n1z + n2z
        bl = math.hypot(by, bz) + 1e-9
        by, bz = by / bl, bz / bl
        cos_h = max(0.65, by * n1y + bz * n1z)
        step = min(expand_out / cos_h, expand_out * 1.50)
        exp_pts.append((p_cur[0] + by * step, p_cur[1] + bz * step))

    ring_in  = [(x_in,  p[0], p[1]) for p in poly_yz]
    ring_mid = [(x_mid, p[0], p[1]) for p in poly_yz]
    ring_out = [(x_out, p[0], p[1]) for p in exp_pts]
    if x_in > x_out:
        rings = [ring_out, ring_mid, ring_in]
    else:
        rings = [ring_in, ring_mid, ring_out]
    return make_loft(name, rings, cap_start=True, cap_end=True, bevel_w=0.0, register=False, split_angle=45.0)


def make_crowned_sculpted_x(name, poly_yz, x_base, x_shoulder, x_crown, inset_crown=0.0011, slot=SLOT_GOLD, bone="WPN_root", pid=PID_CHAMFER_GOLD):
    """Build a true 3D crowned, 38-deg beveled CNC forged-gold component along X (exact signed-area inward bevel for convex & concave polygons!):
    Station 0 (x_base): full anchor silhouette
    Station 1 (x_shoulder): proud vertical chamfer catch shoulder
    Station 2 (x_crown): inward-inset sculpted 3D crown catching dramatic dark-to-bright metallic curvature!
    """
    n = len(poly_yz)
    # Exact signed area in YZ -> global CCW (+1) vs CW (-1), 100% accurate even on concave dogleg levers!
    area2 = sum(poly_yz[i][0] * poly_yz[(i + 1) % n][1] - poly_yz[(i + 1) % n][0] * poly_yz[i][1] for i in range(n))
    ccw = 1.0 if area2 >= 0.0 else -1.0
    crown_pts = []
    for i in range(n):
        p_prev = poly_yz[(i - 1) % n]
        p_cur  = poly_yz[i]
        p_next = poly_yz[(i + 1) % n]
        e1y, e1z = p_cur[0] - p_prev[0], p_cur[1] - p_prev[1]
        e2y, e2z = p_next[0] - p_cur[0], p_next[1] - p_cur[1]
        l1 = math.hypot(e1y, e1z) + 1e-9
        l2 = math.hypot(e2y, e2z) + 1e-9
        e1y, e1z = e1y / l1, e1z / l1
        e2y, e2z = e2y / l2, e2z / l2
        # Exact left-hand inward normal for CCW polygon (or right-hand for CW)
        n1y, n1z = -ccw * e1z, ccw * e1y
        n2y, n2z = -ccw * e2z, ccw * e2y
        by, bz = n1y + n2y, n1z + n2z
        bl = math.hypot(by, bz) + 1e-9
        by, bz = by / bl, bz / bl
        cos_h = max(0.68, by * n1y + bz * n1z)
        step = min(inset_crown / cos_h, inset_crown * 1.45)
        crown_pts.append((p_cur[0] + by * step, p_cur[1] + bz * step))

    ring0 = [(x_base,     p[0], p[1]) for p in poly_yz]
    ring1 = [(x_shoulder, p[0], p[1]) for p in poly_yz]
    ring2 = [(x_crown,    p[0], p[1]) for p in crown_pts]
    rings = [ring2, ring1, ring0] if x_crown < x_base else [ring0, ring1, ring2]
    return make_loft(name, rings, cap_start=True, cap_end=True, bevel_w=0.00022, segs=2, slot=slot, bone=bone, pid=pid, split_angle=26.0)


def cut_cnc_v_groove_x(target_ob, name, y_center, z_min, z_max, x_surface, outward_sign, depth=0.0011, half_w=0.00068, tilt_deg=0.0):
    """Mill a crisp 60-deg CNC V-shaped serration groove directly into a raised 3D gold control surface!"""
    s = float(outward_sign)
    a = math.radians(tilt_deg)
    ca, sa = math.cos(a), math.sin(a)
    zc = 0.5 * (z_min + z_max)
    hz = 0.5 * (z_max - z_min)
    # Build sharp triangular V-cutter prism extending from z_min to z_max (tilted cleanly in YZ!)
    x_out = x_surface + s * 0.0008
    x_in  = x_surface - s * depth
    # Local 3-vertex triangle in (x, y_local) swept along z_local
    v_prof = [(x_out, -half_w), (x_out, half_w), (x_in, 0.0)]
    verts = []
    for dz in (-hz, hz):
        for xv, dy in v_prof:
            yr = y_center + dy * ca - dz * sa
            zr = zc + dy * sa + dz * ca
            verts.append((xv, yr, zr))
    faces = [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
    cutter = make_obj(name, verts, faces)
    bool_cut(target_ob, cutter)


def make_solid_faceted_crystal_panel(name, y0, y1, z_bot, z_top, x_back, x_base, ridge_h, outward_sign, segments=14, end_taper=0.012, slot=SLOT_CRYSTAL, pid=PID_CRYSTAL_CORE):
    """Build ONE 100% wall-to-wall, watertight, V4.4 high-density multi-tier jewel-cut royal-amethyst crystal cluster!
    5-row longitudinal crystal lattice (top_edge -> top_crown -> staggered center_ridge -> bot_crown -> bot_edge)
    with asymmetric alternating steep & shallow crystal facets so light catches dozens of genuine cut gemstone
    planes at distinct refraction angles — ZERO low-poly mosaic flatness and ZERO bezel gaps!
    """
    s = float(outward_sign)
    zm = 0.5 * (z_bot + z_top)
    hz = 0.5 * (z_top - z_bot)
    ys_inner = [y0 + end_taper + (y1 - y0 - 2.0 * end_taper) * (k / float(segments)) for k in range(segments + 1)]
    verts = [
        (x_base, y0, zm),                       # 0 front tip
        (x_base, y1, zm),                       # 1 rear tip
        (x_back, y0, zm),                       # 2 back front tip
        (x_back, y1, zm),                       # 3 back rear tip
        (x_base + s * ridge_h * 0.42, y0 + end_taper * 0.52, zm),  # 4 front inner bevel apex
        (x_base + s * ridge_h * 0.42, y1 - end_taper * 0.52, zm),  # 5 rear inner bevel apex
    ]

    # Multi-frequency deterministic natural amethyst cleavage height & Z modulation (non-repeating crystalline rhythm)
    h_pat  = (0.96, 0.62, 0.88, 0.54, 1.00, 0.70, 0.92, 0.58, 0.86, 0.64, 0.98)
    ht_pat = (0.58, 0.80, 0.44, 0.72, 0.50, 0.82, 0.46, 0.76, 0.54)
    hb_pat = (0.74, 0.48, 0.78, 0.52, 0.68, 0.44, 0.80, 0.56, 0.70)
    z_pat  = (0.20, -0.24, 0.14, -0.18, 0.26, -0.12, 0.18, -0.26, 0.10, -0.16, 0.22)

    top_front, top_crown, mid_ridge, bot_crown, bot_front = [], [], [], [], []
    top_back, bot_back = [], []
    for k, yv in enumerate(ys_inner):
        is_end = (k == 0 or k == segments)
        end_scl = 0.62 if is_end else 1.0
        y_jit_m = (0.0018 * math.sin(k * 2.15 + 0.4)) if not is_end else 0.0
        y_jit_t = (0.0014 * math.cos(k * 1.75 + 1.1)) if not is_end else 0.0
        y_jit_b = (0.0014 * math.sin(k * 1.90 + 2.3)) if not is_end else 0.0

        z_mid = zm + hz * z_pat[k % len(z_pat)] * (0.42 if is_end else 1.0)
        z_tc  = zm + hz * (0.54 + 0.12 * math.sin(k * 1.65))
        z_bc  = zm - hz * (0.54 + 0.12 * math.cos(k * 1.85))

        h_m = ridge_h * h_pat[k % len(h_pat)] * end_scl
        h_t = ridge_h * ht_pat[k % len(ht_pat)] * end_scl
        h_b = ridge_h * hb_pat[k % len(hb_pat)] * end_scl
        dx_top = s * (ridge_h * (0.16 if k % 2 == 1 else 0.04))
        dx_bot = s * (ridge_h * (0.15 if k % 2 == 0 else 0.04))

        top_front.append(len(verts)); verts.append((x_base + dx_top, yv, z_top))
        top_crown.append(len(verts)); verts.append((x_base + s * h_t, yv + y_jit_t, z_tc))
        mid_ridge.append(len(verts)); verts.append((x_base + s * h_m, yv + y_jit_m, z_mid))
        bot_crown.append(len(verts)); verts.append((x_base + s * h_b, yv + y_jit_b, z_bc))
        bot_front.append(len(verts)); verts.append((x_base + dx_bot, yv, z_bot))
        top_back.append(len(verts));  verts.append((x_back, yv, z_top))
        bot_back.append(len(verts));  verts.append((x_back, yv, z_bot))

    faces = []
    def add_tri(a, b, c):
        va, vb, vc = Vector(verts[a]), Vector(verts[b]), Vector(verts[c])
        nx = (vb - va).cross(vc - va).x
        faces.append((a, b, c) if nx * s >= 0.0 else (a, c, b))

    # Multi-facet pointed hexagonal gem tips (front tip 0 -> inner apex 4; rear tip 1 -> inner apex 5)
    add_tri(0, bot_front[0], 4)
    add_tri(0, 4, top_front[0])
    add_tri(4, bot_front[0], bot_crown[0])
    add_tri(4, bot_crown[0], mid_ridge[0])
    add_tri(4, mid_ridge[0], top_crown[0])
    add_tri(4, top_crown[0], top_front[0])

    add_tri(1, 5, bot_front[-1])
    add_tri(1, top_front[-1], 5)
    add_tri(5, bot_crown[-1], bot_front[-1])
    add_tri(5, mid_ridge[-1], bot_crown[-1])
    add_tri(5, top_crown[-1], mid_ridge[-1])
    add_tri(5, top_front[-1], top_crown[-1])

    # 4 longitudinal crystal facet bands with alternating diagonal cleavage orientations!
    bands = [
        (top_front, top_crown),
        (top_crown, mid_ridge),
        (mid_ridge, bot_crown),
        (bot_crown, bot_front),
    ]
    for b_idx, (row_u, row_l) in enumerate(bands):
        for k in range(segments):
            u0, u1 = row_u[k], row_u[k + 1]
            l0, l1 = row_l[k], row_l[k + 1]
            if (k + b_idx) % 2 == 0:
                add_tri(u0, l0, u1)
                add_tri(u1, l0, l1)
            else:
                add_tri(u0, l0, l1)
                add_tri(u0, l1, u1)

    for k in range(segments):
        faces.append((top_front[k], top_front[k + 1], top_back[k + 1], top_back[k]))
        faces.append((bot_front[k + 1], bot_front[k], bot_back[k], bot_back[k + 1]))
    faces.append((0, top_front[0], top_back[0], 2))
    faces.append((bot_front[0], 0, 2, bot_back[0]))
    faces.append((top_front[-1], 1, 3, top_back[-1]))
    faces.append((1, bot_front[-1], bot_back[-1], 3))

    ob = make_obj(name, verts, faces)
    finalize_mesh(ob, smooth=False)  # Razor-sharp flat jewel facets!
    register_part(ob, slot, "WPN_root", pid)
    return ob


def build_receiver_and_crystal_core():
    """1. V3.0 Monolithic CNC Porcelain Ceramic & Royal-Violet Receiver + Wall-to-Wall Cut Amethyst Core + Serrated Gold Controls.
    STRICT NON-OVERLAP CONSTRUCTION: Zero coplanar overlapping prisms, zero floating bezel strips, zero jagged purple tears!
    """
    # 1A) MONOLITHIC DARK ROYAL-VIOLET LOWER CHASSIS + REAR TRUNNION (single clean body!)
    # Forward of Y=0.044: recessed cleanly INSIDE the white shell (hw=0.0148 << 0.0196 -> zero poke-through!).
    # Rear of Y=0.044: cleanly exposed BELOW the diagonal white armor cut (hw=0.0176 -> crisp 2.0mm deliberate CNC step!).
    mag_cav = [
        [(CX - 0.0154, -0.1462, -0.004), (CX + 0.0154, -0.1462, -0.004), (CX + 0.0154, -0.0650, -0.004), (CX - 0.0154, -0.0650, -0.004)],
        [(CX - 0.0134, -0.1438,  0.007), (CX + 0.0134, -0.1438,  0.007), (CX + 0.0134, -0.0590,  0.007), (CX - 0.0134, -0.0590,  0.007)],
        [(CX - 0.0134, -0.1368,  0.032), (CX + 0.0134, -0.1368,  0.032), (CX + 0.0134, -0.0590,  0.032), (CX - 0.0134, -0.0590,  0.032)],
    ]
    core_xz = [
        (CX - 0.0136, 0.0165), (CX - 0.0144, 0.0200), (CX - 0.0144, 0.0620), (CX - 0.0132, 0.0642),
        (CX + 0.0132, 0.0642), (CX + 0.0144, 0.0620), (CX + 0.0144, 0.0200), (CX + 0.0136, 0.0165),
    ]
    core = make_prism_y("AM_InnerChassis", core_xz, -0.180, 0.044, bevel_w=0.0004, segs=1, pid=PID_VIOLET_METAL)
    front_ramp_yz = [(-0.195, -0.010), (-0.152, -0.010), (-0.152, 0.0165), (-0.166, 0.0225), (-0.184, 0.0320), (-0.195, 0.0340)]
    bool_cut(core, make_prism_x("Cut_CoreFront", front_ramp_yz, CX - 0.025, CX + 0.025, bevel_w=0.0, register=False))
    bool_cut(core, make_loft("Cut_CoreMag", mag_cav, True, True, bevel_w=0.0, register=False))
    finalize_mesh(core, True, 32.0, weighted_normals=True)
    set_part_id(core, PID_VIOLET_METAL)

    # 1B) SINGLE MONOLITHIC SCULPTED PORCELAIN-WHITE CERAMIC RECEIVER SHELL (Y=-0.184 .. +0.104!)
    # 8-point CNC cross-section with integrated upper shoulder chamfer (ZERO floating AM_UpperArmorBrow ear flaps!).
    # Bottom edge runs cleanly straight over trigger/selector (Z=0.0158), then rises along a mathematically straight
    # diagonal CNC line from Y=0.046 -> Y=0.104, cleanly revealing the monolithic dark-violet rear trunnion below!
    upper_stations = [
        # (y,     hwb,    hwm,    hwsh,   hwt,    zb,     zmw,    zsh,    zt)
        (-0.184, 0.0176, 0.0190, 0.0184, 0.0110, 0.0320, 0.0790, 0.0846, 0.0912),
        (-0.158, 0.0188, 0.0198, 0.0192, 0.0112, 0.0200, 0.0795, 0.0852, 0.0914),
        (-0.062, 0.0188, 0.0198, 0.0192, 0.0112, 0.0158, 0.0795, 0.0852, 0.0914),
        ( 0.046, 0.0188, 0.0198, 0.0192, 0.0112, 0.0158, 0.0795, 0.0852, 0.0914),
        ( 0.064, 0.0184, 0.0194, 0.0188, 0.0110, 0.0284, 0.0792, 0.0846, 0.0912),
        ( 0.084, 0.0168, 0.0180, 0.0172, 0.0102, 0.0425, 0.0762, 0.0808, 0.0868),  # Smooth sloped rear crown!
        ( 0.104, 0.0132, 0.0144, 0.0136, 0.0086, 0.0565, 0.0725, 0.0762, 0.0815),  # Sleek porcelain tail cap over hinge!
    ]
    sh_rings = []
    for yv, hwb, hwm, hwsh, hwt, zb, zmw, zs, zt in upper_stations:
        sh_rings.append([
            (CX - hwb, yv, zb), (CX - hwm, yv, zmw), (CX - hwsh, yv, zs), (CX - hwt, yv, zt),
            (CX + hwt, yv, zt), (CX + hwsh, yv, zs), (CX + hwm, yv, zmw), (CX + hwb, yv, zb),
        ])
    shell = make_loft("AM_WhiteExoShell", sh_rings, True, True, bevel_w=0.00075, segs=2, pid=PID_WHITE_CERAMIC, split_angle=26.0)

    # Right beveled ejection port + Left redesigned stepped charging-handle dock & sliding track (both 45-deg CNC chamfered!)
    ej_yz = [(-0.146, 0.0680), (-0.020, 0.0680), (-0.014, 0.0740), (-0.020, 0.0802), (-0.146, 0.0802), (-0.152, 0.0740)]
    bool_cut(shell, make_beveled_frustum_x("Cut_AMEjectR", ej_yz, CX - 0.0060, CX - 0.0176, CX - 0.0228, expand_out=0.0018))
    l_slot_yz = [
        (-0.1465, 0.0752), (-0.1415, 0.0704), (-0.1245, 0.0704), (-0.1185, 0.0722),
        (-0.0240, 0.0722), (-0.0170, 0.0752), (-0.0240, 0.0782), (-0.1185, 0.0782),
        (-0.1245, 0.0800), (-0.1415, 0.0800),
    ]
    bool_cut(shell, make_beveled_frustum_x("Cut_AMLeftUpperTrack", l_slot_yz, CX + 0.0132, CX + 0.0178, CX + 0.0228, expand_out=0.0015))

    # TRUE 45-DEG CHAMFERED STRICTLY-SYMMETRIC HEXAGONAL SIDE AMETHYST CRYSTAL BAY CUT DIRECTLY INTO MONOLITHIC WHITE SHELL!
    core_win_yz = [
        (-0.074, 0.0542), (-0.055, 0.0448), (0.005, 0.0448),
        ( 0.024, 0.0542), ( 0.005, 0.0636), (-0.055, 0.0636),
    ]
    bool_cut(shell, make_beveled_frustum_x("Cut_CoreBay_R", core_win_yz, CX - 0.0110, CX - 0.0170, CX - 0.0225, expand_out=0.0022))
    bool_cut(shell, make_beveled_frustum_x("Cut_CoreBay_L", core_win_yz, CX + 0.0110, CX + 0.0170, CX + 0.0225, expand_out=0.0022))

    # TRUE CHAMFERED RECESSED POCKET FOR BOLT-RELEASE PADDLE (deeper dark pocket -> dramatic 3D gold relief!)
    bc_pocket_yz = [(-0.062, 0.0268), (-0.009, 0.0268), (-0.005, 0.0322), (-0.009, 0.0398), (-0.062, 0.0398), (-0.066, 0.0334)]
    bool_cut(shell, make_beveled_frustum_x("Cut_BoltCatchPocket_R", bc_pocket_yz, CX - 0.0156, CX - 0.0184, CX - 0.0225, expand_out=0.0017))
    bool_cut(shell, make_beveled_frustum_x("Cut_BoltCatchPocket_L", bc_pocket_yz, CX + 0.0156, CX + 0.0184, CX + 0.0225, expand_out=0.0017))

    # TRUE CHAMFERED CIRCULAR DETENT DISH FOR FIRE SELECTOR (2-stage beveled frustum!)
    sel_circ = [(0.029 + 0.0078 * math.cos(a), 0.0322 + 0.0078 * math.sin(a)) for a in [2 * math.pi * i / 24 for i in range(24)]]
    bool_cut(shell, make_beveled_frustum_x("Cut_SelectorDish_R", sel_circ, CX - 0.0170, CX - 0.0184, CX - 0.0225, expand_out=0.0016))
    bool_cut(shell, make_beveled_frustum_x("Cut_SelectorDish_L", sel_circ, CX + 0.0170, CX + 0.0184, CX + 0.0225, expand_out=0.0016))

    # CLEAN RECESSED HEX CHEEK POCKET (carved cleanly into monolithic shell — zero floating hex border strip!)
    hex_yz = [(-0.150, 0.0450), (-0.083, 0.0450), (-0.077, 0.0538), (-0.085, 0.0620), (-0.146, 0.0620)]
    bool_cut(shell, make_beveled_frustum_x("Cut_HexRecess_R", hex_yz, CX - 0.0180, CX - 0.0190, CX - 0.0225, expand_out=0.0014))
    bool_cut(shell, make_beveled_frustum_x("Cut_HexRecess_L", hex_yz, CX + 0.0180, CX + 0.0190, CX + 0.0225, expand_out=0.0014))

    # 5 CRISP SLANTED UPPER-REAR COOLING VENTS (clean uninterrupted white surface — ZERO blurry lines crossing vents!)
    for k in range(5):
        yc = 0.029 + k * 0.0074
        vent_yz = slanted_rect_yz(yc, 0.0695, length=0.0112, width=0.0028, tilt_deg=56.0, corner=0.0004)
        for s_nm, x0, x1 in [("R", CX - 0.026, CX - 0.0130), ("L", CX + 0.0130, CX + 0.026)]:
            bool_cut(shell, make_prism_x(f"Cut_UpperVent_{k}_{s_nm}", vent_yz, x0, x1, bevel_w=0.0, register=False))

    # SCULPTED 3D PHYSICAL CNC PANEL GROOVES (real crisp beveled channels matching concept armor layering — ZERO painted texture lines!)
    # 1) Concept angled upper-rear armor seam line terminating cleanly at uniform depth before rear taper (ZERO fading groove tail!)
    rear_groove_yz = [(0.028, 0.0492), (0.044, 0.0492), (0.071, 0.0568), (0.071, 0.0583), (0.043, 0.0507), (0.028, 0.0507)]
    bool_cut(shell, make_beveled_frustum_x("Cut_RearPanelGroove_R", rear_groove_yz, CX - 0.0181, CX - 0.0189, CX - 0.0225, expand_out=0.00075))
    bool_cut(shell, make_beveled_frustum_x("Cut_RearPanelGroove_L", rear_groove_yz, CX + 0.0181, CX + 0.0189, CX + 0.0225, expand_out=0.00075))
    # 2) Concept sculpted lower-front chamfered waist groove separating upper crystal deck from magwell skirt
    waist_groove_yz = [(-0.168, 0.0402), (-0.078, 0.0402), (-0.072, 0.0418), (-0.168, 0.0418)]
    bool_cut(shell, make_beveled_frustum_x("Cut_WaistGroove_R", waist_groove_yz, CX - 0.0182, CX - 0.0190, CX - 0.0225, expand_out=0.0007))
    bool_cut(shell, make_beveled_frustum_x("Cut_WaistGroove_L", waist_groove_yz, CX + 0.0182, CX + 0.0190, CX + 0.0225, expand_out=0.0007))
    # 3) Redesigned Left & Right Upper Charging-Track Architectural Contour Groove (cradles charging handle dock & bridges to crystal deck!)
    track_groove_yz = [
        (-0.172, 0.0658), (-0.121, 0.0658), (-0.113, 0.0676), (-0.015, 0.0676), (0.004, 0.0742),
        ( 0.002, 0.0754), (-0.016, 0.0688), (-0.114, 0.0688), (-0.122, 0.0670), (-0.172, 0.0670),
    ]
    bool_cut(shell, make_beveled_frustum_x("Cut_TrackStepGroove_L", track_groove_yz, CX + 0.0183, CX + 0.0191, CX + 0.0225, expand_out=0.00065))
    track_groove_r_yz = [
        (-0.172, 0.0652), (-0.016, 0.0652), (0.004, 0.0736),
        ( 0.002, 0.0748), (-0.017, 0.0664), (-0.172, 0.0664),
    ]
    bool_cut(shell, make_beveled_frustum_x("Cut_TrackStepGroove_R", track_groove_r_yz, CX - 0.0183, CX - 0.0191, CX - 0.0225, expand_out=0.00065))

    # Carve magazine passage cleanly through lower white skirt
    bool_cut(shell, make_loft("Cut_ShellMag", mag_cav, True, True, bevel_w=0.0, register=False))
    finalize_mesh(shell, True, 28.0, weighted_normals=True)
    set_part_id(shell, PID_WHITE_CERAMIC)

    # Flush hex panel, 4 champagne-gold crystal claws, inner cavity backing & physical 3D selector detent dots
    for s_nm, sgn in [("R", -1.0), ("L", 1.0)]:
        # Clean flush hex honeycomb panel seated directly inside Cut_HexRecess (v3.2 Micro-POM!)
        hxa, hxb = (CX - 0.0193, CX - 0.0178) if sgn < 0 else (CX + 0.0178, CX + 0.0193)
        make_prism_x(f"AM_HexPanel_{s_nm}", hex_yz, hxa, hxb, bevel_w=0.00025, segs=1, pid=PID_WHITE_HEX_GRIP)

        # 4 Horology-Grade 3D Crowned Sculpted Champagne-Gold Jewel Retention Clasps (replaces flat cubes!)
        for ci, (cy_p, cz_p, is_top) in enumerate([
            (-0.052, 0.0446, False), (0.002, 0.0446, False),
            ( 0.002, 0.0638, True),  (-0.052, 0.0638, True),
        ]):
            # Trapezoidal jewel talon: wider anchored outer foot on ceramic bevel, tapered beveled claw gripping crystal!
            dz_in = -1.0 if is_top else 1.0
            claw_yz = [
                (cy_p - 0.0033, cz_p - dz_in * 0.0019),
                (cy_p + 0.0033, cz_p - dz_in * 0.0019),
                (cy_p + 0.0026, cz_p + dz_in * 0.0006),
                (cy_p + 0.0018, cz_p + dz_in * 0.0021),
                (cy_p - 0.0018, cz_p + dz_in * 0.0021),
                (cy_p - 0.0026, cz_p + dz_in * 0.0006),
            ]
            make_crowned_sculpted_x(
                f"AM_CoreGoldClaw_{s_nm}_{ci}", claw_yz,
                CX + sgn * 0.0160, CX + sgn * 0.0204, CX + sgn * 0.0215,
                inset_crown=0.00065, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD,
            )
            # Micro-countersunk dark-violet retaining pin seated cleanly on outer foot of each gold clasp!
            make_cyl(
                f"AM_CoreClawPin_{s_nm}_{ci}",
                (CX + sgn * 0.0209, cy_p, cz_p - dz_in * 0.0008),
                (CX + sgn * 0.0218, cy_p, cz_p - dz_in * 0.0008),
                0.00068, 0.00058, 8, bevel_w=0.0, pid=PID_DARK_CAVITY,
            )

        # Deep jet-indigo pocket backing behind bolt catch & royal-violet circular dish behind fire selector
        bxa, bxb = (CX - 0.0164, CX - 0.0148) if sgn < 0 else (CX + 0.0148, CX + 0.0164)
        make_prism_x(f"AM_BoltCatchCavityBack_{s_nm}", bc_pocket_yz, bxa, bxb, bevel_w=0.0, pid=PID_DARK_CAVITY)
        sxa, sxb = (CX - 0.0174, CX - 0.0156) if sgn < 0 else (CX + 0.0156, CX + 0.0174)
        make_cyl(f"AM_SelDishBack_{s_nm}", (sxa, 0.029, 0.0322), (sxb, 0.029, 0.0322), 0.0080, 0.0080, 24, bevel_w=0.0, pid=PID_DARK_CAVITY)

        # 3 crisp physical micro-machined recessed detent indicator dots along selector forward arc (ZERO blurry texture dots!)
        for di, (dy_s, dz_s) in enumerate([(-0.0115, 0.0062), (-0.0124, -0.0004), (-0.0102, -0.0068)]):
            make_cyl(f"AM_SelDot_{s_nm}_{di}", (CX + sgn * 0.0188, 0.029 + dy_s, 0.0322 + dz_s),
                     (CX + sgn * 0.0199, 0.029 + dy_s, 0.0322 + dz_s), 0.00085, 0.00075, 10, bevel_w=0.0, pid=PID_DARK_CAVITY)

        if sgn > 0:
            # Left redesigned charging track interior: deep cavity + twin precision anodized royal-violet guide rails!
            make_box("AM_LeftTrackBack", CX + 0.0122, CX + 0.0142, -0.150, -0.015, 0.0695, 0.0810, bevel_w=0.0, pid=PID_DARK_CAVITY)
            make_box("AM_LeftTrackRailBot", CX + 0.0138, CX + 0.0168, -0.144, -0.021, 0.0706, 0.0724, bevel_w=0.00022, segs=1, pid=PID_VIOLET_METAL)
            make_box("AM_LeftTrackRailTop", CX + 0.0138, CX + 0.0168, -0.144, -0.021, 0.0780, 0.0798, bevel_w=0.00022, segs=1, pid=PID_VIOLET_METAL)

    # Deep dark-indigo interior backing for ejection channel & upper vents
    make_box("AM_EjectBack", CX - 0.0082, CX - 0.0052, -0.152, -0.014, 0.0655, 0.0815, bevel_w=0.0, pid=PID_DARK_CAVITY)
    for s_nm, sx0, sx1 in [("R", CX - 0.0138, CX - 0.0110), ("L", CX + 0.0110, CX + 0.0138)]:
        make_box(f"AM_VentBack_{s_nm}", sx0, sx1, 0.020, 0.070, 0.0600, 0.0770, bevel_w=0.0, pid=PID_DARK_CAVITY)

    # 1D) RED CIRCLE #3 — V4.4 HIGH-DENSITY 0.00mm ZERO-GAP MULTI-TIER FACETED ROYAL-AMETHYST SIDE CORE!
    # Skirt extends +5mm in Y & +2.0mm in Z strictly behind solid porcelain wall (x_mid=0.0170) -> ZERO gap from ANY angle!
    for s_nm, sgn in [("R", -1.0), ("L", 1.0)]:
        make_solid_faceted_crystal_panel(
            f"AM_SideCrys_Monolith_{s_nm}",
            y0=-0.079, y1=0.029, z_bot=0.0428, z_top=0.0656,
            x_back=CX + sgn * 0.0130, x_base=CX + sgn * 0.0161, ridge_h=0.0036,
            outward_sign=sgn, segments=14, end_taper=0.019, pid=PID_CRYSTAL_CORE,
        )

    # 1E) RED CIRCLE #6 (MAGWELL) — CONCEPT SWEPT-ANGLE (~20°) FLARED WHITE MAGWELL + CHAMPAGNE-GOLD COLLAR!
    # Top station strictly tucked inside white receiver (hw=0.0168 < 0.0188), flaring cleanly outward below Z=0.0168!
    mw_stations = [
        (0.0245, 0.0220, 0.0168, 0.0022, -0.1415, -0.0565),
        (0.0170, 0.0145, 0.0192, 0.0026, -0.1462, -0.0574),
        (0.0148, 0.0092, 0.0198, 0.0028, -0.1482, -0.0588),
        (0.0135, 0.0068, 0.0204, 0.0030, -0.1492, -0.0600),
    ]
    mw_rings = []
    for zf, zb, hw, ch, yf, yb in mw_stations:
        mw_rings.append([
            (CX - hw + ch, yf, zf), (CX - hw, yf + ch, zf), (CX - hw, yb - ch, zb), (CX - hw + ch, yb, zb),
            (CX + hw - ch, yb, zb), (CX + hw, yb - ch, zb), (CX + hw, yf + ch, zf), (CX + hw - ch, yf, zf),
        ])
    mw = make_loft("AM_Magwell_White", mw_rings, True, True, bevel_w=0.0005, segs=2, pid=PID_WHITE_CERAMIC, split_angle=24.0)
    mw_in = [
        [(CX - 0.0156, -0.1462, 0.0005), (CX + 0.0156, -0.1462, 0.0005), (CX + 0.0156, -0.0650, 0.0005), (CX - 0.0156, -0.0650, 0.0005)],
        [(CX - 0.0134, -0.1438, 0.0095), (CX + 0.0134, -0.1438, 0.0095), (CX + 0.0134, -0.0590, 0.0095), (CX - 0.0134, -0.0590, 0.0095)],
        [(CX - 0.0134, -0.1368, 0.0300), (CX + 0.0134, -0.1368, 0.0300), (CX + 0.0134, -0.0590, 0.0300), (CX - 0.0134, -0.0590, 0.0300)],
    ]
    bool_cut(mw, make_loft("Cut_AMMWInner", mw_in, True, True, bevel_w=0.0, register=False))
    finalize_mesh(mw, True, 24.0, weighted_normals=True)
    set_part_id(mw, PID_WHITE_CERAMIC)

    gold_mw_stations = [
        (0.0142, 0.0074, 0.0204, 0.0030, -0.1496, -0.0600),
        (0.0110, 0.0044, 0.0212, 0.0032, -0.1508, -0.0612),
        (0.0086, 0.0024, 0.0192, 0.0028, -0.1490, -0.0626),
    ]
    gmw_rings = []
    for zf, zb, hw, ch, yf, yb in gold_mw_stations:
        gmw_rings.append([
            (CX - hw + ch, yf, zf), (CX - hw, yf + ch, zf), (CX - hw, yb - ch, zb), (CX - hw + ch, yb, zb),
            (CX + hw - ch, yb, zb), (CX + hw, yb - ch, zb), (CX + hw, yf + ch, zf), (CX + hw - ch, yf, zf),
        ])
    gmw = make_loft("AM_Magwell_GoldRim", gmw_rings, True, True, bevel_w=0.0004, segs=2, slot=SLOT_GOLD, pid=PID_GOLD_CONDUCTION, split_angle=24.0)
    bool_cut(gmw, make_loft("Cut_AMGoldMWIn", mw_in, True, True, bevel_w=0.0, register=False))
    finalize_mesh(gmw, True, 24.0, weighted_normals=True)
    set_part_id(gmw, PID_GOLD_CONDUCTION)

    # V4.4 Magwell Inner Amethyst Conduit Ring (SLOT_CRYSTAL, Z < 0.025 -> UV1.x = 1.0!):
    # Nested cleanly along the chamfered lower gold magwell collar lip (strictly clear of standard/ext/drum mags!),
    # dims on MagOut (MagEnergy->0.12) & surges bright royal-violet on MagInsert before sending ConductionWave upward!
    cnd_stations = [
        (0.0094, 0.0032, 0.0200, 0.0029, -0.1498, -0.0618),
        (0.0078, 0.0017, 0.0205, 0.0030, -0.1502, -0.0626),
        (0.0068, 0.0009, 0.0190, 0.0027, -0.1486, -0.0634),
    ]
    cnd_rings = []
    for zf, zb, hw, ch, yf, yb in cnd_stations:
        cnd_rings.append([
            (CX - hw + ch, yf, zf), (CX - hw, yf + ch, zf), (CX - hw, yb - ch, zb), (CX - hw + ch, yb, zb),
            (CX + hw - ch, yb, zb), (CX + hw, yb - ch, zb), (CX + hw, yf + ch, zf), (CX + hw - ch, yf, zf),
        ])
    cnd = make_loft("AM_Magwell_CrystalConduit", cnd_rings, True, True, bevel_w=0.00025, segs=1, slot=SLOT_CRYSTAL, pid=PID_CRYSTAL_CORE, split_angle=28.0)
    bool_cut(cnd, make_loft("Cut_AMCondMWIn", mw_in, True, True, bevel_w=0.0, register=False))
    finalize_mesh(cnd, False)
    set_part_id(cnd, PID_CRYSTAL_CORE)

    gusset_rings = [
        [(CX - 0.0156, -0.1445, 0.0142), (CX - 0.0182, -0.1445, 0.0235), (CX - 0.0182, -0.1445, 0.0305),
         (CX + 0.0182, -0.1445, 0.0305), (CX + 0.0182, -0.1445, 0.0235), (CX + 0.0156, -0.1445, 0.0142)],
        [(CX - 0.0136, -0.1585, 0.0195), (CX - 0.0172, -0.1585, 0.0255), (CX - 0.0172, -0.1585, 0.0315),
         (CX + 0.0172, -0.1585, 0.0315), (CX + 0.0172, -0.1585, 0.0255), (CX + 0.0136, -0.1585, 0.0195)],
        [(CX - 0.0114, -0.1780, 0.0275), (CX - 0.0154, -0.1780, 0.0305), (CX - 0.0154, -0.1780, 0.0338),
         (CX + 0.0154, -0.1780, 0.0338), (CX + 0.0154, -0.1780, 0.0305), (CX + 0.0114, -0.1780, 0.0275)],
    ]
    make_loft("AM_FrontChinGusset", gusset_rings, True, True, bevel_w=0.00048, segs=2, pid=PID_WHITE_CERAMIC, split_angle=24.0)

    # 1F) FULL-COVERAGE 2-TIER HOROLOGY-GRADE 18K CHAMPAGNE-GOLD BOLT-RELEASE MODULE & FIRE SELECTOR!
    # Tier 1: Sculpted chamfered 18K gold hexagonal housing plate covering the ENTIRE recessed pocket (0.55mm precision hairline gap, ZERO dead black corner voids!)
    # Tier 2: Bold proud 3D crowned dogleg release arm + 5-V-groove sculpted thumb paddle rising directly out of the gold housing!
    for s_nm, sgn in [("R", -1.0), ("L", 1.0)]:
        # Tier 1: Full-footprint sculpted 18K gold escutcheon plate covering entire Cut_BoltCatchPocket cleanly!
        bc_base_yz = [
            (-0.0616, 0.0273), (-0.0094, 0.0273), (-0.0056, 0.0333),
            (-0.0094, 0.0393), (-0.0616, 0.0393), (-0.0654, 0.0333),
        ]
        bc_plate = make_crowned_sculpted_x(
            f"AM_GoldBoltCatch_BasePlate_{s_nm}", bc_base_yz,
            CX + sgn * 0.0156, CX + sgn * 0.0189, CX + sgn * 0.0205,
            inset_crown=0.00095, slot=SLOT_GOLD, pid=PID_GOLD_CONDUCTION,
        )
        # Subtle CNC machined perimeter step-groove accents on the lower-left & upper-right quadrants of the baseplate!
        cut_ll = make_beveled_frustum_x(
            f"Cut_BCPlateAccentLL_{s_nm}",
            [(-0.0565, 0.0290), (-0.0395, 0.0290), (-0.0365, 0.0306), (-0.0580, 0.0306)],
            CX + sgn * 0.0195, CX + sgn * 0.0201, CX + sgn * 0.0228, expand_out=0.00045,
        )
        cut_ur = make_beveled_frustum_x(
            f"Cut_BCPlateAccentUR_{s_nm}",
            [(-0.0345, 0.0364), (-0.0135, 0.0364), (-0.0120, 0.0380), (-0.0365, 0.0380)],
            CX + sgn * 0.0195, CX + sgn * 0.0201, CX + sgn * 0.0228, expand_out=0.00045,
        )
        bool_cut(bc_plate, cut_ll)
        bool_cut(bc_plate, cut_ur)
        finalize_mesh(bc_plate, True, 28.0, weighted_normals=True)
        set_part_id(bc_plate, PID_GOLD_CONDUCTION)
        # Micro-countersunk dark-violet housing lock pin on upper-right baseplate corner for real mechanical assembly detail
        make_countersunk_bolt(f"AM_BoltCatchPlatePin_{s_nm}", (CX + sgn * 0.0204, -0.0155, 0.0372), (sgn, 0, 0), r=0.00095, h=0.00032, slot=SLOT_BODY, pid=PID_VIOLET_METAL)

        # Tier 2: Bold sculpted 3D crowned dogleg release arm rising proudly out of the full-coverage gold housing!
        arm_yz = [
            (-0.0612, 0.0344), (-0.0586, 0.0324), (-0.0425, 0.0324), (-0.0375, 0.0306),
            (-0.0315, 0.0282), (-0.0276, 0.0278), (-0.0102, 0.0278), (-0.0076, 0.0304),
            (-0.0076, 0.0348), (-0.0102, 0.0364), (-0.0268, 0.0364), (-0.0312, 0.0370),
            (-0.0372, 0.0388), (-0.0418, 0.0394), (-0.0586, 0.0394), (-0.0612, 0.0374),
        ]
        make_crowned_sculpted_x(
            f"AM_GoldBoltCatch_Arm_{s_nm}", arm_yz,
            CX + sgn * 0.0196, CX + sgn * 0.0224, CX + sgn * 0.0239,
            inset_crown=0.00105, slot=SLOT_GOLD, pid=PID_GOLD_CONDUCTION,
        )
        # Bold sculpted 3D crowned raised thumb paddle with 5 REAL CNC-milled V-grooves!
        pad_yz = [(-0.0276, 0.0278), (-0.0098, 0.0278), (-0.0076, 0.0302), (-0.0076, 0.0350), (-0.0098, 0.0364), (-0.0276, 0.0364)]
        bc_pad = make_crowned_sculpted_x(
            f"AM_GoldBoltCatch_Pad_{s_nm}", pad_yz,
            CX + sgn * 0.0216, CX + sgn * 0.0242, CX + sgn * 0.0258,
            inset_crown=0.00115, slot=SLOT_GOLD, pid=PID_GOLD_CONDUCTION,
        )
        for k in range(5):
            yk = -0.0244 + k * 0.00315
            cut_cnc_v_groove_x(bc_pad, f"Cut_BCVGroove_{s_nm}_{k}", yk, 0.0270, 0.0372, CX + sgn * 0.0258, sgn, depth=0.00125, half_w=0.00072, tilt_deg=0.0)
        assert len(bc_pad.data.polygons) >= 20, f"AM_GoldBoltCatch_Pad_{s_nm} boolean collapsed!"
        finalize_mesh(bc_pad, True, 28.0, weighted_normals=True)
        set_part_id(bc_pad, PID_GOLD_CONDUCTION)
        make_countersunk_bolt(f"AM_BoltCatchPivot_{s_nm}", (CX + sgn * 0.0238, -0.0550, 0.0362), (sgn, 0, 0), r=0.00145, h=0.00048, slot=SLOT_BODY, pid=PID_VIOLET_METAL)

        # Sculpted 3D Fire Selector: deep dark-violet circular recess + lathe-turned domed stepped gold boss + 38-deg crowned V-grooved blade!
        make_cyl(f"AM_SelDetentRing_{s_nm}", (CX + sgn * 0.0164, 0.029, 0.0322), (CX + sgn * 0.0194, 0.029, 0.0322), 0.0076, 0.0071, 28, bevel_w=0.00030, pid=PID_VIOLET_METAL)
        # Lathe-turned 3D stepped domed champagne-gold hub (sweeps smooth gleaming circular highlights!)
        hub_prof = [
            (CX + sgn * 0.0182, 0.0060),
            (CX + sgn * 0.0204, 0.0059),
            (CX + sgn * 0.0214, 0.0053),
            (CX + sgn * 0.0226, 0.0046),
            (CX + sgn * 0.0236, 0.0034),
            (CX + sgn * 0.0240, 0.0018),
        ]
        if sgn < 0:
            hub_prof = list(reversed(hub_prof))
        make_lathe_x(f"AM_GoldSelHub_{s_nm}", hub_prof, 0.029, 0.0322, segs=28, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD)

        # 3D Crowned Sculpted Selector Blade (strictly non-self-intersecting 38-deg bevels + pointed nose + 4 real CNC V-grooves!)
        sel_yz = [
            (0.0196, 0.0338), (0.0238, 0.0354), (0.0315, 0.0352), (0.0480, 0.0312),
            (0.0500, 0.0294), (0.0492, 0.0260), (0.0462, 0.0248), (0.0310, 0.0288),
            (0.0238, 0.0290), (0.0196, 0.0306),
        ]
        sel_blade = make_crowned_sculpted_x(
            f"AM_GoldSelLever_{s_nm}", sel_yz,
            CX + sgn * 0.0196, CX + sgn * 0.0230, CX + sgn * 0.0252,
            inset_crown=0.00090, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD,
        )
        for k in range(4):
            yk = 0.0365 + k * 0.0028
            cut_cnc_v_groove_x(sel_blade, f"Cut_SelVGroove_{s_nm}_{k}", yk, 0.0240, 0.0355, CX + sgn * 0.0252, sgn, depth=0.00120, half_w=0.00066, tilt_deg=13.0)
        assert len(sel_blade.data.polygons) >= 20, f"AM_GoldSelLever_{s_nm} boolean collapsed!"
        finalize_mesh(sel_blade, True, 28.0, weighted_normals=True)
        set_part_id(sel_blade, PID_CHAMFER_GOLD)

    # 12 Clean 3D Countersunk Receiver Fasteners (placed cleanly on solid smooth white armor, zero edge collisions!)
    for py, pz, use_gold, x_hw in [
        ( 0.075, 0.0595, True,  0.0186),  # Clean rear panel-groove terminus gold pin!
        ( 0.082, 0.0685, True,  0.0176),  # Rear upper crown gold pin
        ( 0.004, 0.0200, False, 0.0193),  # Trigger housing front pin
        (-0.040, 0.0200, False, 0.0193),  # Magwell rear pin
        (-0.142, 0.0340, False, 0.0193),  # Magwell front pin
        (-0.168, 0.0520, True,  0.0190),  # Front receiver trunnion gold bolt
    ]:
        sl = SLOT_GOLD if use_gold else SLOT_BODY
        pd = PID_CHAMFER_GOLD if use_gold else PID_VIOLET_METAL
        make_countersunk_bolt(f"AM_RecBoltR_{py:.3f}", (CX - x_hw, py, pz), (-1, 0, 0), r=0.00145, h=0.00046, slot=sl, pid=pd)
        make_countersunk_bolt(f"AM_RecBoltL_{py:.3f}", (CX + x_hw, py, pz), ( 1, 0, 0), r=0.00145, h=0.00046, slot=sl, pid=pd)

    # 1G) SINGLE MONOLITHIC DARK ROYAL-VIOLET REAR TRUNNION & CLEAN FLAT BULKHEAD (EXACT FACTORY A762 V2 Y=+0.114m STOCK INTERFACE!)
    # Protruding stock-rod sleeves REMOVED per user directive -> clean flush rear mounting bulkhead for seamless factory/modular stock attachment!
    tr_stations = [
        # (y,     hwb,    hwm,    hwt,    zb,     zm,     zt) — terminates cleanly at exact factory A762 V2 rear face (Y=0.114m)!
        (0.044, 0.0138, 0.0154, 0.0146, 0.0125, 0.0150, 0.0178),
        (0.064, 0.0140, 0.0166, 0.0158, 0.0125, 0.0215, 0.0304),
        (0.084, 0.0134, 0.0152, 0.0144, 0.0225, 0.0340, 0.0445),
        (0.100, 0.0122, 0.0138, 0.0124, 0.0325, 0.0460, 0.0565),
        (0.106, 0.0118, 0.0132, 0.0094, 0.0332, 0.0580, 0.0806),  # Flush handoff right behind white tail cap (Z=0.0815)!
        (0.114, 0.0116, 0.0128, 0.0088, 0.0335, 0.0580, 0.0808),  # Exact factory A762 V2 flat rear stock-mount bulkhead (ZERO protruding sleeves!)
    ]
    tr_rings = []
    for yv, hwb, hwm, hwt, zb, zm, zt in tr_stations:
        tr_rings.append([
            (CX - hwb, yv, zb), (CX - hwm, yv, zm), (CX - hwt, yv, zt),
            (CX + hwt, yv, zt), (CX + hwm, yv, zm), (CX + hwb, yv, zb),
        ])
    make_loft("AM_VioletRearTrunnion", tr_rings, True, True, bevel_w=0.00055, segs=2, pid=PID_VIOLET_METAL, split_angle=22.0)
    # Recessed dark-violet structural cross-pin boss + countersunk Torx gold axle bolt (strictly ahead of Y=0.114 bulkhead!)
    make_cyl("AM_StockHinge_PinBoss", (CX - 0.0136, 0.107, 0.057), (CX + 0.0136, 0.107, 0.057), 0.0034, 0.0034, 20, bevel_w=0.00028, pid=PID_VIOLET_METAL)
    make_countersunk_bolt("AM_StockHinge_BoltR", (CX - 0.0136, 0.107, 0.057), (-1, 0, 0), r=0.0021, h=0.00045, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD)
    make_countersunk_bolt("AM_StockHinge_BoltL", (CX + 0.0136, 0.107, 0.057), ( 1, 0, 0), r=0.0021, h=0.00045, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD)

    # Clean dark-violet ergonomic grip tang socket seated strictly narrower than rear trunnion -> ZERO side seam!
    gt_stations = [
        (0.0108, 0.0132, 0.0022, 0.0072, 0.0620),
        (0.0145, 0.0144, 0.0024, 0.0056, 0.0620),
        (0.0172, 0.0148, 0.0022, 0.0050, 0.0620),
    ]
    gt_rings = []
    for zv, hw, ch, yf, yb in gt_stations:
        gt_rings.append([
            (CX - hw + ch, yf, zv), (CX - hw, yf + ch, zv), (CX - hw, yb - ch, zv), (CX - hw + ch, yb, zv),
            (CX + hw - ch, yb, zv), (CX + hw, yb - ch, zv), (CX + hw, yf + ch, zv), (CX + hw - ch, yf, zv),
        ])
    make_loft("AM_GripTangSocket", gt_rings, True, True, bevel_w=0.0004, segs=2, pid=PID_VIOLET_METAL, split_angle=24.0)

    # 1H) DARK ROYAL-VIOLET TOP PICATINNY RAIL (EXACT Z=0.09950 m!) + SLIM REAR SIGHT SADDLE (Z=11.104 cm ADS parity!)
    rail_base_xz = [
        (CX - 0.0094, 0.0890), (CX - 0.0112, 0.0928), (CX - 0.0112, 0.0956),
        (CX + 0.0112, 0.0956), (CX + 0.0112, 0.0928), (CX + 0.0094, 0.0890),
    ]
    make_prism_y("AM_Picatinny_Base", rail_base_xz, -0.466, 0.036, bevel_w=0.00035, segs=1, pid=PID_VIOLET_METAL)
    lug_prof = [
        (CX - 0.0086, 0.0942), (CX - 0.0106, 0.0968), (CX - 0.0094, RAIL_TOP_Z),
        (CX + 0.0094, RAIL_TOP_Z), (CX + 0.0106, 0.0968), (CX + 0.0086, 0.0942),
    ]
    t_verts, t_faces = [], []
    n_p = len(lug_prof)
    for idx in range(51):
        yc = -0.462 + idx * 0.0100
        if yc > 0.031:
            break
        ya, yb = yc - 0.0024, yc + 0.0024
        base = len(t_verts)
        for x, z in lug_prof:
            t_verts.append((x, ya, z))
        for x, z in lug_prof:
            t_verts.append((x, yb, z))
        t_faces.append(tuple(range(base, base + n_p)))
        t_faces.append(tuple(reversed(range(base + n_p, base + 2 * n_p))))
        for i in range(n_p):
            j = (i + 1) % n_p
            t_faces.append((base + i, base + i + n_p, base + j + n_p, base + j))
    rail_teeth = make_obj("AM_Picatinny_Teeth", t_verts, t_faces)
    apply_bevel(rail_teeth, 0.0003, 1, 35.0)
    finalize_mesh(rail_teeth, True, 35.0)
    register_part(rail_teeth, SLOT_BODY, "WPN_root", PID_VIOLET_METAL)

    # Slim Rear Sight Saddle (exact V2.2 Z=11.104cm ADS parity!)
    rs_base_xz = [
        (CX - 0.0104, 0.0890), (CX - 0.0100, 0.0958), (CX - 0.0068, 0.1008),
        (CX + 0.0068, 0.1008), (CX + 0.0100, 0.0958), (CX + 0.0104, 0.0890),
    ]
    make_prism_y("AM_RearSight_Base", rs_base_xz, 0.0355, 0.0665, bevel_w=0.0005, segs=2, pid=PID_VIOLET_METAL)
    lug_yz = [
        (REAR_SIGHT_Y - 0.0042, 0.0995), (REAR_SIGHT_Y + 0.0042, 0.0995),
        (REAR_SIGHT_Y + 0.0024, REAR_SIGHT_Z + 0.0005), (REAR_SIGHT_Y + 0.0015, REAR_SIGHT_Z + 0.0019),
        (REAR_SIGHT_Y,          REAR_SIGHT_Z + 0.0021), (REAR_SIGHT_Y - 0.0015, REAR_SIGHT_Z + 0.0019),
        (REAR_SIGHT_Y - 0.0024, REAR_SIGHT_Z + 0.0005),
    ]
    for sx0, sx1, nm in [(CX - 0.0064, CX - 0.0046, "R"), (CX + 0.0046, CX + 0.0064, "L")]:
        make_prism_x(f"AM_RearSight_Ear_{nm}", lug_yz, sx0, sx1, bevel_w=0.0003, segs=2, pid=PID_VIOLET_METAL)
    make_cyl("AM_RearSight_GoldPin", (CX - 0.0069, REAR_SIGHT_Y, REAR_SIGHT_Z), (CX + 0.0069, REAR_SIGHT_Y, REAR_SIGHT_Z), 0.0014, 0.0014, 16, bevel_w=0.00018, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD)

    # (Note: Removed protruding AK side dovetail bar that collided with concept left-side serrated gold bolt catch!)

    # 1I) SCULPTED MODULAR CNC TRUNNION COLLAR & SEAMLESS RECEIVER-TO-HANDGUARD TRANSITION!
    # Deliberate dark-violet anodized takedown trunnion collar + twin champagne-gold cross-lock bolts eliminates pinched white crease!
    trun_stations = [
        (-0.1815, 0.0160, 0.0186, 0.0108, 0.0315, 0.0394, 0.0645, 0.0908),
        (-0.1845, 0.0148, 0.0196, 0.0108, 0.0310, 0.0396, 0.0655, 0.0908),
        (-0.1945, 0.0132, 0.0204, 0.0107, 0.0308, 0.0398, 0.0665, 0.0908),
        (-0.1975, 0.0124, 0.0198, 0.0106, 0.0310, 0.0400, 0.0665, 0.0906),
    ]
    trun_rings = []
    for yv, hwb, hww, hwt, zb, zcb, zsh, zt in trun_stations:
        trun_rings.append([
            (CX - hwb, yv, zb), (CX - hww, yv, zcb), (CX - hww, yv, zsh), (CX - hwt, yv, zt),
            (CX + hwt, yv, zt), (CX + hww, yv, zsh), (CX + hww, yv, zcb), (CX + hwb, yv, zb),
        ])
    make_loft("AM_MidTrunnion_Violet", trun_rings, True, True, bevel_w=0.00045, segs=2, pid=PID_VIOLET_METAL, split_angle=22.0)
    # Twin precision countersunk champagne-gold trunnion cross-lock bolts on both flanks
    for s_nm, sgn in [("R", -1.0), ("L", 1.0)]:
        make_countersunk_bolt(f"AM_TrunLockBot_{s_nm}", (CX + sgn * 0.0200, -0.1895, 0.0490), (sgn, 0, 0), r=0.0017, h=0.0005, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD)
        make_countersunk_bolt(f"AM_TrunLockTop_{s_nm}", (CX + sgn * 0.0192, -0.1895, 0.0715), (sgn, 0, 0), r=0.0015, h=0.00045, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD)
    # Crisp pearl-white ceramic handguard rear collar mating cleanly into handguard at Y=-0.200..-0.207
    br_stations = [
        (-0.1955, 0.0118, 0.0212, 0.0106, 0.0310, 0.0398, 0.0670, 0.0908),
        (-0.2015, 0.0112, 0.0219, 0.0106, 0.0310, 0.0399, 0.0675, 0.0909),
        (-0.2070, 0.0110, 0.0221, 0.0105, 0.0312, 0.0400, 0.0675, 0.0908),
    ]
    br_rings = []
    for yv, hwb, hww, hwt, zb, zcb, zsh, zt in br_stations:
        br_rings.append([
            (CX - hwb, yv, zb), (CX - hww, yv, zcb), (CX - hww, yv, zsh), (CX - hwt, yv, zt),
            (CX + hwt, yv, zt), (CX + hww, yv, zsh), (CX + hww, yv, zcb), (CX + hwb, yv, zb),
        ])
    make_loft("AM_MidBridge_White", br_rings, True, True, bevel_w=0.00045, segs=2, pid=PID_WHITE_CERAMIC, split_angle=24.0)


def build_sculpted_gold_charging_handle(side_nm, sgn, ch_y, ch_z):
    """Horology-grade CNC-sculpted 18K champagne-gold charging handle (SLOT_GOLD, bone=WPN_bolt):
    Stepped retaining collar + dark-violet compression bushing + sculpted concave waist +
    flared grip barrel with 3 real 0.9mm deep circumferential V-grooves + 6 real longitudinal CNC flutes
    + recessed dark-cavity hollow bore tip!
    """
    # 1) Dark-violet anodized machined compression collar bushing seated cleanly at sled-to-handle junction!
    make_cyl(
        f"AM_ChargeBushing_{side_nm}",
        (CX + sgn * 0.0168, ch_y, ch_z),
        (CX + sgn * 0.0208, ch_y, ch_z),
        0.0055, 0.0051, 24, bevel_w=0.00022, bone="WPN_bolt", pid=PID_VIOLET_METAL,
    )
    # 2) Precision 23-station lathe-turned 18K champagne-gold charging handle with 3 deep circumferential V-rings!
    dx_r = [
        (0.0172, 0.0048),  # Internal anchor inside sled
        (0.0204, 0.0050),  # Stepped gold collar lip emerging cleanly from dark bushing
        (0.0216, 0.0049),
        (0.0224, 0.0042),  # 45-deg chamfer into concave waist
        (0.0242, 0.0038),  # Ergonomic hourglass neck
        (0.0260, 0.0043),  # Flare shoulder
        (0.0272, 0.0057),  # Barrel front bevel crest
        (0.0286, 0.0059),  # Land 1
        (0.0291, 0.0050),  # CNC Circumferential V-Groove 1
        (0.0296, 0.0059),  # Land 2
        (0.0312, 0.0059),
        (0.0317, 0.0050),  # CNC Circumferential V-Groove 2
        (0.0322, 0.0059),  # Land 3
        (0.0338, 0.0059),
        (0.0343, 0.0050),  # CNC Circumferential V-Groove 3
        (0.0348, 0.0059),  # Land 4
        (0.0368, 0.0059),  # Outer crown land
        (0.0378, 0.0057),  # Outer lip
        (0.0390, 0.0047),  # Crisp 45-deg tip chamfer
        (0.0392, 0.0034),  # Recessed bore inner rim
        (0.0368, 0.0032),  # Recessed hollow bore depth
    ]
    prof = [(CX + sgn * dx, r) for dx, r in dx_r]
    if sgn < 0:
        prof = list(reversed(prof))
    ch_ob = make_lathe_x(
        f"AM_GoldChargeHandle_{side_nm}", prof, ch_y, ch_z,
        segs=32, slot=SLOT_GOLD, bone="WPN_bolt", pid=PID_CHAMFER_GOLD, register=False,
    )
    # 3) Mill 6 real longitudinal CNC grip flutes around the barrel circumference (matches V-grooved gold control craft!)
    x_fa = CX + sgn * 0.0278
    x_fb = CX + sgn * 0.0366
    for fi in range(6):
        ang = math.radians(fi * 60.0 + 30.0)
        fy = ch_y + 0.00635 * math.cos(ang)
        fz = ch_z + 0.00635 * math.sin(ang)
        cutter = make_cyl_raw(f"Cut_CHFlute_{side_nm}_{fi}", (x_fa, fy, fz), (x_fb, fy, fz), 0.00105, 0.00105, segs=12, cap=True)
        bool_cut(ch_ob, cutter)
    assert len(ch_ob.data.polygons) >= 120, f"AM_GoldChargeHandle_{side_nm} boolean collapsed!"
    finalize_mesh(ch_ob, True, 36.0, weighted_normals=True)
    register_part(ch_ob, SLOT_GOLD, "WPN_bolt", PID_CHAMFER_GOLD)
    # 4) Deep dark-indigo inner bore cap seated inside tip recess
    make_cyl(
        f"AM_ChargeHandle_Bore_{side_nm}",
        (CX + sgn * 0.0364, ch_y, ch_z),
        (CX + sgn * 0.0375, ch_y, ch_z),
        0.0031, 0.0031, 18, bevel_w=0.0, bone="WPN_bolt", pid=PID_DARK_CAVITY,
    )


def build_bolt_trigger_and_catch():
    """2. Sculpted Fluted Bolt Carrier + Left Sliding Bolt Sled + Unified Ambidextrous 18K Gold Charging Handles (WPN_bolt) + Trigger."""
    CH_Y = -0.134
    # 2A) RIGHT-SIDE (-X) Sculpted Chamfered Satin Titanium-Lavender Bolt Carrier with real CNC lightening flute (WPN_bolt!)
    bc_xz = [
        (CX - 0.0176, 0.0688), (CX - 0.0180, 0.0715), (CX - 0.0180, 0.0772),
        (CX - 0.0160, 0.0796), (CX - 0.0072, 0.0796), (CX - 0.0072, 0.0688),
    ]
    bolt_r = make_prism_y("AM_BoltCarrier_R", bc_xz, -0.146, -0.022, bevel_w=0.00045, segs=2, bone="WPN_bolt", pid=PID_BOLT_STEEL, register=False)
    flute_r = make_beveled_frustum_x(
        "Cut_BoltFlute_R",
        [(-0.116, 0.0724), (-0.034, 0.0724), (-0.030, 0.0744), (-0.034, 0.0764), (-0.116, 0.0764), (-0.120, 0.0744)],
        CX - 0.0158, CX - 0.0172, CX - 0.0210, expand_out=0.0009,
    )
    bool_cut(bolt_r, flute_r)
    finalize_mesh(bolt_r, True, 30.0, weighted_normals=True)
    register_part(bolt_r, SLOT_BODY, "WPN_bolt", PID_BOLT_STEEL)

    # 2B) LEFT-SIDE (+X) Precision Sliding Mechanical Bolt Sled seated cleanly inside redesigned stepped charging track (WPN_bolt!)
    sled_l = make_box(
        "AM_LeftBoltSled", CX + 0.0142, CX + 0.0184, -0.145, -0.072, 0.0725, 0.0779,
        bevel_w=0.00035, segs=2, bone="WPN_bolt", pid=PID_BOLT_STEEL, register=False,
    )
    flute_l = make_beveled_frustum_x(
        "Cut_LeftSledFlute",
        [(-0.118, 0.0738), (-0.078, 0.0738), (-0.076, 0.0752), (-0.078, 0.0766), (-0.118, 0.0766), (-0.120, 0.0752)],
        CX + 0.0164, CX + 0.0176, CX + 0.0210, expand_out=0.0007,
    )
    bool_cut(sled_l, flute_l)
    finalize_mesh(sled_l, True, 30.0, weighted_normals=True)
    register_part(sled_l, SLOT_BODY, "WPN_bolt", PID_BOLT_STEEL)
    # Raised chamfered octagonal anchor boss on the left sled centering inside the forward lock-dock pocket!
    dock_boss_yz = [
        (CH_Y - 0.0068, 0.0752), (CH_Y - 0.0046, 0.0714), (CH_Y + 0.0046, 0.0714), (CH_Y + 0.0068, 0.0752),
        (CH_Y + 0.0046, 0.0790), (CH_Y - 0.0046, 0.0790),
    ]
    make_prism_x("AM_LeftSledBoss", dock_boss_yz, CX + 0.0148, CX + 0.0192, bevel_w=0.00035, segs=2, bone="WPN_bolt", pid=PID_BOLT_STEEL)

    # 2C) UNIFIED AMBIDEXTROUS HOROLOGY-GRADE 18K CHAMPAGNE-GOLD CHARGING HANDLES (LEFT +X CONCEPT HERO & RIGHT -X FACTORY BOLT!)
    build_sculpted_gold_charging_handle("L",  1.0, CH_Y, 0.0752)
    build_sculpted_gold_charging_handle("R", -1.0, CH_Y, 0.0748)

    # Rounded dark-violet trigger guard + rounded trigger blade (WPN_Trigger) + gold mag catch paddle!
    tg_pts = []
    segs_c = 16
    for i in range(segs_c):
        tg_pts.append(eval_cubic_bezier((-0.052, 0.0145), (-0.052, -0.0085), (-0.045, -0.0270), (-0.023, -0.0285), i / segs_c))
    for i in range(segs_c):
        tg_pts.append(eval_cubic_bezier((-0.023, -0.0285), (-0.002, -0.0285), (0.012, -0.0215), (0.018, -0.0040), i / segs_c))
    for i in range(segs_c + 1):
        tg_pts.append(eval_cubic_bezier((0.018, -0.0040), (0.021, 0.0035), (0.022, 0.0100), (0.022, 0.0145), i / segs_c))
    half_t = 0.00145
    outer_pts, inner_pts = [], []
    for k, (py, pz) in enumerate(tg_pts):
        p0, p1 = tg_pts[max(0, k - 1)], tg_pts[min(len(tg_pts) - 1, k + 1)]
        dy, dz = p1[0] - p0[0], p1[1] - p0[1]
        ln = math.hypot(dy, dz) + 1e-9
        ny, nz = dz / ln, -dy / ln
        outer_pts.append((py + ny * half_t, pz + nz * half_t))
        inner_pts.append((py - ny * half_t, pz - nz * half_t))
    make_prism_x("AM_TriggerGuard", outer_pts + list(reversed(inner_pts)), CX - 0.0046, CX + 0.0046, bevel_w=0.00038, segs=2, pid=PID_VIOLET_METAL)

    f_pts = [eval_cubic_bezier((-0.009, 0.0140), (-0.010, 0.0020), (-0.014, -0.0095), (-0.022, -0.0175), i / 20) for i in range(21)]
    b_pts = [eval_cubic_bezier((-0.022, -0.0175), (-0.016, -0.0165), (-0.005, -0.0050), (-0.001, 0.0140), i / 20) for i in range(1, 21)]
    make_prism_x("AM_TriggerBlade", f_pts + b_pts, CX - 0.0026, CX + 0.0026, bevel_w=0.00035, segs=2, bone="WPN_Trigger", pid=PID_VIOLET_METAL)

    # RED CIRCLE #6 — Compact Sculpted Ergonomic Champagne-Gold Mag-Release Paddle + Clevis Housing!
    # Dual dark-violet clevis pivot ears anchored between angled magwell heel and trigger guard
    for s_nm, sx0, sx1 in [("R", CX - 0.0074, CX - 0.0048), ("L", CX + 0.0048, CX + 0.0074)]:
        ear_yz = [(-0.0615, 0.0125), (-0.0528, 0.0125), (-0.0528, 0.0020), (-0.0562, -0.0008), (-0.0608, 0.0008)]
        make_prism_x(f"AM_MagCatchClevis_{s_nm}", ear_yz, sx0, sx1, bevel_w=0.00028, segs=1, pid=PID_VIOLET_METAL)
    make_cyl("AM_MagCatchPivotPin", (CX - 0.0080, -0.0570, 0.0045), (CX + 0.0080, -0.0570, 0.0045), 0.0016, 0.0016, 14, bevel_w=0.00018, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD)
    # Compact contoured curved champagne-gold thumb lever (sleek, tucked neatly in front of trigger guard!)
    mc_yz = [
        (-0.0602,  0.0108), (-0.0546,  0.0108), (-0.0538,  0.0020), (-0.0528, -0.0068),
        (-0.0518, -0.0112), (-0.0558, -0.0128), (-0.0586, -0.0102), (-0.0596, -0.0025),
    ]
    mc_ob = make_prism_x("AM_GoldMagCatch", mc_yz, CX - 0.0045, CX + 0.0045, bevel_w=0.00038, segs=2, slot=SLOT_GOLD, pid=PID_GOLD_CONDUCTION, register=False)
    # 4 crisp CNC-milled horizontal thumb V-grooves on rear actuation face (matches bolt catch & selector!)
    for k in range(4):
        zk = -0.0098 + k * 0.0025
        v_cut = make_prism_x(
            f"Cut_MCVGroove_{k}",
            [(-0.0512, zk - 0.00065), (-0.0512, zk + 0.00065), (-0.0532, zk)],
            CX - 0.0052, CX + 0.0052, bevel_w=0.0, register=False,
        )
        bool_cut(mc_ob, v_cut)
    finalize_mesh(mc_ob, True, 28.0, weighted_normals=True)
    register_part(mc_ob, SLOT_GOLD, "WPN_root", PID_GOLD_CONDUCTION)


def build_handguard_and_amethyst_vein():
    """3. Sculpted Pearl-White Ceramic Handguard + 5 Slanted Front Louvers + Faceted Amethyst Vein + Factory 6P68 Front-End in Amethyst Style!"""
    # 3A) EXACT FACTORY A762 V2 (6P68) FRONT BARREL, GAS BLOCK, GAS REGULATOR PLUG, BAYONET LUG & THREAD SHOULDER IN AMETHYST STYLE!
    # Main barrel + exposed neck ahead of FSB + exact factory stepped muzzle thread shoulder (Y=-0.5174..-0.504)
    make_cyl("AM_BarrelCore",          (CX, -0.5060, BARREL_Z), (CX, -0.190, BARREL_Z), 0.0076, 0.0094, 26, bevel_w=0.0003, slot=SLOT_HG, pid=PID_VIOLET_METAL)
    make_cyl("AM_Barrel_MuzShoulder",  (CX, MUZZLE_Y, BARREL_Z), (CX, -0.5040, BARREL_Z), 0.0098, 0.0094, 28, bevel_w=0.00035, slot=SLOT_HG, pid=PID_VIOLET_METAL)
    # Sleek upper gas tube + exact factory Front Gas Boss + Iconic 6P68 Knurled 18K Champagne-Gold Gas-Regulator Plug!
    make_cyl("AM_UpperGasTube",        (CX, -0.4840, GAS_Z),    (CX, -0.193, GAS_Z),    0.0074, 0.0074, 24, bevel_w=0.0002, slot=SLOT_HG, pid=PID_DARK_CAVITY)
    make_cyl("AM_GasTube_FrontBoss",   (CX, -0.4930, GAS_Z),    (CX, -0.4750, GAS_Z),   0.0088, 0.0086, 28, bevel_w=0.00035, slot=SLOT_HG, pid=PID_VIOLET_METAL)
    reg_prof = [
        (-0.5032, 0.0056), (-0.5024, 0.0066), (-0.5004, 0.0068), (-0.4998, 0.0061),
        (-0.4992, 0.0069), (-0.4968, 0.0072), (-0.4930, 0.0074),
    ]
    make_lathe_y("AM_GasRegulator_Plug", reg_prof, CX, GAS_Z, segs=24, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD)
    make_cyl("AM_GasRegulator_Bore",   (CX, -0.5035, GAS_Z),    (CX, -0.5020, GAS_Z),   0.0032, 0.0032, 6,  bevel_w=0.0, slot=SLOT_HG, pid=PID_DARK_CAVITY)
    # Exact factory angled Front Sight Gas Block + Barrel Clamp + Compact Lower Bayonet Lug + 3 Gold Cross Pins!
    make_cyl("AM_FSB_Clamp",           (CX, -0.5000, BARREL_Z), (CX, -0.4810, BARREL_Z), 0.0096, 0.0096, 26, bevel_w=0.0004, slot=SLOT_HG, pid=PID_VIOLET_METAL)
    fsb_yz = [(-0.499, 0.0565), (-0.480, 0.0565), (-0.483, 0.0860), (-0.484, 0.0935), (-0.499, 0.0935), (-0.500, 0.0840)]
    fsb_ob = make_prism_x("AM_FrontSightBlock", fsb_yz, CX - 0.0080, CX + 0.0080, bevel_w=0.00055, segs=2, slot=SLOT_HG, pid=PID_VIOLET_METAL, register=False)
    fsb_pkt = [(-0.4955, 0.0635), (-0.4845, 0.0635), (-0.4858, 0.0725), (-0.4962, 0.0725)]
    bool_cut(fsb_ob, make_beveled_frustum_x("Cut_FSBPkt_R", fsb_pkt, CX - 0.0062, CX - 0.0072, CX - 0.0110, expand_out=0.0008))
    bool_cut(fsb_ob, make_beveled_frustum_x("Cut_FSBPkt_L", fsb_pkt, CX + 0.0062, CX + 0.0072, CX + 0.0110, expand_out=0.0008))
    finalize_mesh(fsb_ob, True, 30.0, weighted_normals=True)
    register_part(fsb_ob, SLOT_HG, "WPN_root", PID_VIOLET_METAL)
    # Exact factory lower bayonet lug & 3 champagne-gold cross pins (2 clamp pins + FrontSight hinge pin!)
    make_box("AM_FSB_BayoLug", CX - 0.0038, CX + 0.0038, -0.4970, -0.4850, 0.0375, 0.0465, bevel_w=0.00045, slot=SLOT_HG, pid=PID_VIOLET_METAL)
    for py_p, pz_p in [(-0.4950, 0.0475), (-0.4860, 0.0475), (FRONT_SIGHT_Y, FRONT_SIGHT_Z)]:
        make_cyl(f"AM_FSB_GoldPin_{py_p:.3f}", (CX - 0.0088, py_p, pz_p), (CX + 0.0088, py_p, pz_p), 0.0016, 0.0016, 14, bevel_w=0.0002, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD)

    # Sculpted Angular Pearl-White Ceramic Handguard Exo-Shroud (zsh raised to 0.0675 so crystal bay sits on crisp flat flank!)
    hg_stations = [
        # (y,     hwb,    hww,    hwt,    zb,     zcb,    zsh,    zt)
        (-0.478, 0.0090, 0.0175, 0.0096, 0.0365, 0.0445, 0.0668, 0.0888),  # Swept 30-deg aerodynamic nose!
        (-0.456, 0.0110, 0.0222, 0.0108, 0.0315, 0.0400, 0.0675, 0.0908),
        (-0.206, 0.0112, 0.0222, 0.0106, 0.0310, 0.0398, 0.0675, 0.0910),
        (-0.200, 0.0106, 0.0216, 0.0104, 0.0315, 0.0402, 0.0675, 0.0908),
    ]
    hg_rings = []
    for yv, hwb, hww, hwt, zb, zcb, zsh, zt in hg_stations:
        hg_rings.append([
            (CX - hwb, yv, zb), (CX - hww, yv, zcb), (CX - hww, yv, zsh), (CX - hwt, yv, zt),
            (CX + hwt, yv, zt), (CX + hww, yv, zsh), (CX + hww, yv, zcb), (CX + hwb, yv, zb),
        ])
    hg = make_loft("AM_Handguard_White", hg_rings, True, True, bevel_w=0.00065, segs=2, slot=SLOT_HG, pid=PID_WHITE_CERAMIC, split_angle=24.0)

    # Hollow interior channel inside handguard
    cav_xz = [
        (CX - 0.0110, 0.0410), (CX - 0.0168, 0.0470), (CX - 0.0168, 0.0675), (CX - 0.0085, 0.0865),
        (CX + 0.0085, 0.0865), (CX + 0.0168, 0.0675), (CX + 0.0168, 0.0470), (CX + 0.0110, 0.0410),
    ]
    bool_cut(hg, make_prism_y("Cut_AMHGCav", cav_xz, -0.470, -0.198, bevel_w=0.0, register=False))

    # 1) STRICTLY SYMMETRIC 45-DEG CHAMFERED ELONGATED AMETHYST CRYSTAL BAY WINDOW (perfectly centered at Z=0.0590!)
    bay_yz = [(-0.449, 0.0590), (-0.435, 0.0522), (-0.236, 0.0522), (-0.222, 0.0590), (-0.236, 0.0658), (-0.435, 0.0658)]
    bool_cut(hg, make_beveled_frustum_x("Cut_HGCrystalBay_R", bay_yz, CX - 0.009, CX - 0.0196, CX - 0.0246, expand_out=0.0020))
    bool_cut(hg, make_beveled_frustum_x("Cut_HGCrystalBay_L", bay_yz, CX + 0.009, CX + 0.0196, CX + 0.0246, expand_out=0.0020))

    # 2) 5 Bold Slanted Front Upper-Shoulder Cooling Louvers (exact concept front white louvers!)
    for k in range(5):
        yc = -0.442 + k * 0.0108
        g_yz = slanted_rect_yz(yc, 0.0755, length=0.0135, width=0.0038, tilt_deg=56.0, corner=0.00045)
        for s_nm, x0, x1 in [("R", CX - 0.026, CX - 0.006), ("L", CX + 0.006, CX + 0.026)]:
            bool_cut(hg, make_prism_x(f"Cut_HGFrontLouver_{k}_{s_nm}", g_yz, x0, x1, bevel_w=0.0, register=False))

    # 3) Upper-mid horizontal recessed dark violet rail vent slots (CENTERED at (ya+yb)/2 -> 100% clear of all 5 front louvers!)
    for idx, (ya, yb) in enumerate([(-0.378, -0.312), (-0.298, -0.232)]):
        yc_sl = 0.5 * (ya + yb)
        sl_yz = [(yc_sl + u, 0.0765 + v) for u, v in chamfer_rect_2d((yb - ya), 0.0060, corner=0.0012)]
        for s_nm, x0, x1 in [("R", CX - 0.024, CX - 0.006), ("L", CX + 0.006, CX + 0.024)]:
            bool_cut(hg, make_prism_x(f"Cut_HGUpperSlot_{idx}_{s_nm}", sl_yz, x0, x1, bevel_w=0.0, register=False))

    # 4) Lower horizontal M-LOK / tactical vent slots beneath the crystal bay
    for idx, yc in enumerate((-0.410, -0.340, -0.270)):
        lo_yz = [(yc + u, 0.0445 + v) for u, v in chamfer_rect_2d(0.046, 0.0044, corner=0.0009)]
        for s_nm, x0, x1 in [("R", CX - 0.028, CX - 0.012), ("L", CX + 0.012, CX + 0.028)]:
            bool_cut(hg, make_prism_x(f"Cut_HGLowerSlot_{idx}_{s_nm}", lo_yz, x0, x1, bevel_w=0.0, register=False))

    finalize_mesh(hg, True, 26.0, weighted_normals=True)
    set_part_id(hg, PID_WHITE_CERAMIC)

    # Dark-violet recessed backing trough behind handguard crystal bay + bottom Picatinny foregrip rail!
    make_box("AM_HGUnderRail", CX - 0.0088, CX + 0.0088, -0.452, -0.214, 0.0294, 0.0324, bevel_w=0.0003, slot=SLOT_HG, pid=PID_VIOLET_METAL)
    for k in range(18):
        yc = -0.442 + k * 0.0120
        make_box(f"AM_HGUnderLug_{k}", CX - 0.0094, CX + 0.0094, yc - 0.0024, yc + 0.0024, 0.0280, 0.0300, bevel_w=0.0002, slot=SLOT_HG, pid=PID_VIOLET_METAL)

    # Sculpted concept upper-shoulder exposed dark-violet gas-tube clamp housing centered cleanly inside first upper slot!
    make_cyl("AM_HG_GasClamp", (CX, -0.360, 0.0765), (CX, -0.330, 0.0765), 0.0110, 0.0110, 20, bevel_w=0.00035, slot=SLOT_HG, pid=PID_VIOLET_METAL)
    make_countersunk_bolt("AM_HG_GasBolt_R", (CX - 0.0152, -0.345, 0.0765), (-1, 0, 0), r=0.0018, h=0.0005, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD, base_slot=SLOT_HG)
    make_countersunk_bolt("AM_HG_GasBolt_L", (CX + 0.0152, -0.345, 0.0765), ( 1, 0, 0), r=0.0018, h=0.0005, slot=SLOT_GOLD, pid=PID_CHAMFER_GOLD, base_slot=SLOT_HG)

    # Dark interior backing plate behind crystal bay (monolithic lower handguard stays sleek with unobstructed M-LOK vents!)
    make_box("AM_HGCrystalBack", CX - 0.0145, CX + 0.0145, -0.452, -0.220, 0.0505, 0.0675, bevel_w=0.0, slot=SLOT_HG, pid=PID_DARK_CAVITY)

    # RED CIRCLE #1 & #2 — 0.00mm ZERO-GAP OVERSIZED-FLANGE DEEP-FACETED CUT AMETHYST VEIN + FLUSH INTEGRATED PORCELAIN CAGE RIBS!
    # Oversized perimeter (y=-0.454..-0.217, z=0.0504..0.0674) seals 100% behind solid porcelain frame wall -> ZERO corner/tip gaps!
    for s_nm, sgn in [("R", -1.0), ("L", 1.0)]:
        make_solid_faceted_crystal_panel(
            f"AM_HG_CrysMonolith_{s_nm}",
            y0=-0.454, y1=-0.217, z_bot=0.0504, z_top=0.0674,
            x_back=CX + sgn * 0.0156, x_base=CX + sgn * 0.0185, ridge_h=0.0034,
            outward_sign=sgn, segments=24, end_taper=0.015, pid=PID_CRYSTAL_HG,
        )
        # Flush monolithic diagonal porcelain armor ribs spanning symmetrically inside window (ZERO overhang!)
        cxa, cxb = (CX - 0.0221, CX - 0.0190) if sgn < 0 else (CX + 0.0190, CX + 0.0221)
        for ci, (yc_br, dy_slope) in enumerate([(-0.402, 0.0105), (-0.356, -0.0105), (-0.310, 0.0105), (-0.264, -0.0105)]):
            hw_rib = 0.0020
            rib_yz = [
                (yc_br - dy_slope * 0.5 - hw_rib, 0.0510),
                (yc_br - dy_slope * 0.5 + hw_rib, 0.0510),
                (yc_br + dy_slope * 0.5 + hw_rib, 0.0670),
                (yc_br + dy_slope * 0.5 - hw_rib, 0.0670),
            ]
            make_prism_x(f"AM_HG_CageStrut_{s_nm}_{ci}", rib_yz, cxa, cxb, bevel_w=0.00028, segs=1, slot=SLOT_HG, pid=PID_WHITE_CERAMIC)

        # Countersunk CNC mounting screws along handguard armor seams (exact concept detail!)
        for y_sc, z_sc, gld in [(-0.442, 0.0445, False), (-0.382, 0.0684, True), (-0.288, 0.0684, True), (-0.226, 0.0450, False)]:
            make_countersunk_bolt(f"AM_HGBolt_{s_nm}_{y_sc:.3f}", (CX + sgn * 0.0221, y_sc, z_sc), (sgn, 0, 0), r=0.0014, h=0.00045,
                                  slot=SLOT_GOLD if gld else SLOT_HG, pid=PID_CHAMFER_GOLD if gld else PID_VIOLET_METAL, base_slot=SLOT_HG)


def build_concept_grip_stock_mag_muzzle():
    """4. Concept-Faithful Custom Slots 2..6 preserving exact A762 bone/hand/shoulder/socket contracts!"""

    # --- SLOT 2: CONCEPT PISTOL GRIP (Dark-violet sculpted frame + pearl-white hex palm panel + gold floorplate!) ---
    # Exact A762 grip envelope: X=[CX±0.0158], Y=[+0.0090..+0.0998], Z=[-0.0998..+0.0190]
    grip_stations = [
        # (z,      y_f,    y_b,    hw_f,   hw_b)
        ( 0.0185, 0.0095, 0.0630, 0.0124, 0.0132),
        ( 0.0040, 0.0145, 0.0645, 0.0126, 0.0138),
        (-0.0200, 0.0235, 0.0725, 0.0132, 0.0148),
        (-0.0480, 0.0345, 0.0830, 0.0138, 0.0154),
        (-0.0760, 0.0455, 0.0925, 0.0136, 0.0150),
        (-0.0955, 0.0525, 0.0975, 0.0128, 0.0140),
    ]
    gr_rings = []
    for zv, yf, yb, hwf, hwb in grip_stations:
        ym = (yf + yb) * 0.5
        hm = max(hwf, hwb)
        gr_rings.append([
            (CX - hwf * 0.65, yf, zv), (CX - hwf, yf + 0.005, zv), (CX - hm, ym, zv),
            (CX - hwb, yb - 0.005, zv), (CX - hwb * 0.68, yb, zv),
            (CX + hwb * 0.68, yb, zv), (CX + hwb, yb - 0.005, zv), (CX + hm, ym, zv),
            (CX + hwf, yf + 0.005, zv), (CX + hwf * 0.65, yf, zv),
        ])
    make_loft("AM_Grip_VioletCore", gr_rings, True, True, bevel_w=0.0006, segs=2, slot=SLOT_GRIP, pid=PID_VIOLET_POLY, split_angle=32.0)

    # Concept Pearl-White Ceramic Ergonomic Palm Inlay Panels (strictly +1.4mm proud across every corner -> ZERO purple tear!)
    palm_stations = [
        (-0.0160, 0.0365, 0.0675, 0.0156),
        (-0.0400, 0.0455, 0.0775, 0.0166),
        (-0.0680, 0.0550, 0.0870, 0.0166),
        (-0.0890, 0.0615, 0.0920, 0.0156),
    ]
    p_rings = []
    for zv, yf, yb, hw in palm_stations:
        p_rings.append([
            (CX - hw * 0.96, yf, zv), (CX - hw, yf + 0.004, zv), (CX - hw, yb - 0.004, zv), (CX - hw * 0.96, yb, zv),
            (CX + hw * 0.96, yb, zv), (CX + hw, yb - 0.004, zv), (CX + hw, yf + 0.004, zv), (CX + hw * 0.96, yf, zv),
        ])
    make_loft("AM_Grip_WhitePalmInlay", p_rings, True, True, bevel_w=0.00045, segs=2, slot=SLOT_GRIP, pid=PID_WHITE_HEX_GRIP, split_angle=26.0)

    # Champagne-gold tactical grip baseplate cap (exact concept!)
    gb_rings = [
        [(CX - 0.0128, 0.0520, -0.0940), (CX - 0.0142, 0.0740, -0.0940), (CX - 0.0132, 0.0975, -0.0940),
         (CX + 0.0132, 0.0975, -0.0940), (CX + 0.0142, 0.0740, -0.0940), (CX + 0.0128, 0.0520, -0.0940)],
        [(CX - 0.0114, 0.0540, -0.0995), (CX - 0.0128, 0.0745, -0.0995), (CX - 0.0118, 0.0965, -0.0995),
         (CX + 0.0118, 0.0965, -0.0995), (CX + 0.0128, 0.0745, -0.0995), (CX + 0.0114, 0.0540, -0.0995)],
    ]
    make_loft("AM_Grip_GoldFloorplate", gb_rings, True, True, bevel_w=0.0004, segs=2, slot=SLOT_GRIP, pid=PID_CHAMFER_GOLD, split_angle=26.0)

    # --- SLOT 3 & 4: MONOLITHIC CNC-MILLED SKELETONIZED DARK-VIOLET STOCK + WHITE CHEEK REST + GOLD SLING GUSSET! ---
    # Exact A762 stock envelope: Y=[+0.1100..+0.3260], Z=[-0.0450..+0.0820]
    # ONE monolithic contoured CNC frame milled with 3 crisp geometric lightening windows (ZERO glued sticks!)
    stock_body_yz = [
        (0.110, 0.0365), (0.272, 0.0180), (0.308, -0.0410),
        (0.312, 0.0790), (0.110, 0.0790),
    ]
    st_frame = make_prism_x("AM_Stock_CNCFrame", stock_body_yz, CX - 0.0102, CX + 0.0102, bevel_w=0.00065, segs=2, slot=SLOT_STOCK_M, pid=PID_VIOLET_METAL)
    # Mill 3 sleek diagonal truss skeleton pockets straight through the monolithic stock arm & buttplate (concept angled truss!)
    st_cut1 = [(0.119, 0.0450), (0.188, 0.0370), (0.198, 0.0635), (0.129, 0.0675)]
    st_cut2 = [(0.202, 0.0350), (0.260, 0.0290), (0.266, 0.0535), (0.212, 0.0605)]
    st_cut3 = [(0.276, 0.0220), (0.298, -0.0140), (0.298, 0.0280)]
    for ci, cut_poly in enumerate([st_cut1, st_cut2, st_cut3]):
        bool_cut(st_frame, make_beveled_frustum_x(f"Cut_StockPocket_{ci}_R", cut_poly, CX + 0.001, CX - 0.0086, CX - 0.0130, expand_out=0.0014))
        bool_cut(st_frame, make_beveled_frustum_x(f"Cut_StockPocket_{ci}_L", cut_poly, CX - 0.001, CX + 0.0086, CX + 0.0130, expand_out=0.0014))
    finalize_mesh(st_frame, True, 28.0, weighted_normals=True)
    set_part_id(st_frame, PID_VIOLET_METAL)

    # Iconic Pearl-White Ceramic Sloped Cheek-Rest Saddle riding seamlessly on top of the monolithic CNC stock!
    cr_stations = [
        (0.146, 0.0114, 0.0132, 0.0078, 0.0620, 0.0760, 0.0815),
        (0.172, 0.0128, 0.0146, 0.0086, 0.0590, 0.0750, 0.0816),
        (0.262, 0.0126, 0.0142, 0.0084, 0.0545, 0.0710, 0.0785),
        (0.292, 0.0108, 0.0118, 0.0072, 0.0540, 0.0680, 0.0750),
    ]
    cr_rings = []
    for yv, hwb, hwm, hwt, zb, zs, zt in cr_stations:
        cr_rings.append([
            (CX - hwb, yv, zb), (CX - hwm, yv, zs), (CX - hwt, yv, zt),
            (CX + hwt, yv, zt), (CX + hwm, yv, zs), (CX + hwb, yv, zb),
        ])
    make_loft("AM_Stock_WhiteCheekRest", cr_rings, True, True, bevel_w=0.00055, segs=2, slot=SLOT_STOCK_M, pid=PID_WHITE_RIBS, split_angle=26.0)

    # Iconic Champagne-Gold Rear Triangular QD Sling Loop Gusset cleanly integrated under cheek rest!
    gold_gusset_yz = [(0.244, 0.0435), (0.296, 0.0360), (0.296, 0.0585), (0.260, 0.0585)]
    gg = make_prism_x("AM_Stock_GoldSlingGusset", gold_gusset_yz, CX - 0.0114, CX + 0.0114, bevel_w=0.00045, segs=2, slot=SLOT_STOCK_M, pid=PID_CHAMFER_GOLD)
    bool_cut(gg, make_cyl_raw("Cut_GoldSlingEye", (CX - 0.016, 0.276, 0.0475), (CX + 0.016, 0.276, 0.0475), 0.0052, 0.0052, 18, True))
    finalize_mesh(gg, True, 28.0, weighted_normals=True)
    set_part_id(gg, PID_CHAMFER_GOLD)

    # Deep Dark-Violet Ribbed Tactical Rubber Buttpad (SLOT_STOCK_R, exact shoulder contact Y=+0.326!)
    bp_yz = [(0.306, -0.0445), (0.324, -0.0425), (0.326, 0.0180), (0.322, 0.0815), (0.306, 0.0815)]
    make_prism_x("AM_Stock_RubberButtpad", bp_yz, CX - 0.0136, CX + 0.0136, bevel_w=0.0008, segs=2, slot=SLOT_STOCK_R, pid=PID_VIOLET_POLY)
    for k in range(8):
        zr = -0.032 + k * 0.0145
        make_box(f"AM_ButtRib_{k}", CX - 0.0128, CX + 0.0128, 0.323, 0.327, zr - 0.0028, zr + 0.0028, bevel_w=0.00025, slot=SLOT_STOCK_R, pid=PID_VIOLET_POLY)

    # --- SLOT 5: CONCEPT TRANSLUCENT AMETHYST CURVED MAGAZINE + WHITE DIAGONAL EXO-CAGE + GOLD FLOORPLATE! ---
    # Bound strictly to WPN_SOCKET_Magazine! Follows exact measured V2.0 curved mag arc!
    # Arc stations along Z from +0.032 (inside magwell) down to -0.144 (floorplate)
    mag_arc = [
        # (z,      y_f,     y_b,     hw)
        ( 0.0320, -0.1338, -0.0720, 0.0108),
        ( 0.0150, -0.1380, -0.0615, 0.0114),
        ( 0.0000, -0.1445, -0.0705, 0.0120),
        (-0.0220, -0.1520, -0.0755, 0.0122),
        (-0.0520, -0.1635, -0.0850, 0.0123),
        (-0.0840, -0.1775, -0.0980, 0.0123),
        (-0.1160, -0.1930, -0.1140, 0.0123),
        (-0.1415, -0.2045, -0.1285, 0.0124),
    ]
    mag_rings = []
    for zv, yf, yb, hw in mag_arc:
        c = 0.0024
        mag_rings.append([
            (CX - hw + c, yf, zv), (CX - hw, yf + c, zv), (CX - hw, yb - c, zv), (CX - hw + c, yb, zv),
            (CX + hw - c, yb, zv), (CX + hw, yb - c, zv), (CX + hw, yf + c, zv), (CX + hw - c, yf, zv),
        ])
    make_loft("AM_Mag_AmethystCore", mag_rings, True, True, bevel_w=0.0005, segs=2, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_MAG_AMETHYST, split_angle=28.0)

    # Concept Pearl-White Geometric Diagonal Exo-Cage Armor Ribs wrapping the curved translucent amethyst magazine!
    # Vertical front & rear spine rails + 3 crisp diagonal X/chevron white armor straps!
    spine_f_rings, spine_b_rings = [], []
    for zv, yf, yb, hw in mag_arc[2:]:
        w_s = hw + 0.0012
        spine_f_rings.append([
            (CX - w_s + 0.002, yf - 0.0012, zv), (CX - w_s, yf + 0.0085, zv),
            (CX + w_s, yf + 0.0085, zv), (CX + w_s - 0.002, yf - 0.0012, zv),
        ])
        spine_b_rings.append([
            (CX - w_s, yb - 0.0075, zv), (CX - w_s + 0.002, yb + 0.0012, zv),
            (CX + w_s - 0.002, yb + 0.0012, zv), (CX + w_s, yb - 0.0075, zv),
        ])
    make_loft("AM_Mag_WhiteFrontSpine", spine_f_rings, True, True, bevel_w=0.00035, segs=1, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_WHITE_RIBS, split_angle=26.0)
    make_loft("AM_Mag_WhiteRearSpine",  spine_b_rings, True, True, bevel_w=0.00035, segs=1, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_WHITE_RIBS, split_angle=26.0)

    # Diagonal pearl-white armor exo-ribs across both magazine sides (exact concept pattern!)
    for idx, (i0, i1) in enumerate([(2, 3), (3, 5), (5, 6)]):
        z0, yf0, yb0, hw0 = mag_arc[i0]
        z1, yf1, yb1, hw1 = mag_arc[i1]
        # Angled forward-sloping strap
        rib_yz = [(yf0 + 0.002, z0 + 0.003), (yb1 - 0.002, z1 + 0.004), (yb1 - 0.002, z1 - 0.003), (yf0 + 0.002, z0 - 0.004)]
        make_prism_x(f"AM_Mag_WhiteDiagA_{idx}", rib_yz, CX - 0.0135, CX + 0.0135, bevel_w=0.0003, segs=1, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_WHITE_RIBS)
    # Central vertical spine strut splitting the amethyst crystal window cleanly (exact concept!)
    mid_strut_rings = []
    for zv, yf, yb, hw in mag_arc[2:]:
        ym = (yf + yb) * 0.50
        w_m = hw + 0.0011
        mid_strut_rings.append([
            (CX - w_m, ym - 0.0032, zv), (CX - w_m, ym + 0.0032, zv),
            (CX + w_m, ym + 0.0032, zv), (CX + w_m, ym - 0.0032, zv),
        ])
    make_loft("AM_Mag_WhiteMidStrut", mid_strut_rings, True, True, bevel_w=0.0003, segs=1, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_WHITE_RIBS, split_angle=26.0)

    # Champagne-Gold Tactical Magazine Basepad / Floorplate (exact concept!)
    fp_rings = [
        [(CX - 0.0136, -0.2050, -0.1370), (CX - 0.0136, -0.1255, -0.1370), (CX + 0.0136, -0.1255, -0.1370), (CX + 0.0136, -0.2050, -0.1370)],
        [(CX - 0.0140, -0.2075, -0.1430), (CX - 0.0140, -0.1265, -0.1430), (CX + 0.0140, -0.1265, -0.1430), (CX + 0.0140, -0.2075, -0.1430)],
        [(CX - 0.0124, -0.2060, -0.1470), (CX - 0.0124, -0.1280, -0.1470), (CX + 0.0124, -0.1280, -0.1470), (CX + 0.0124, -0.2060, -0.1470)],
    ]
    make_loft("AM_Mag_GoldFloorplate", fp_rings, True, True, bevel_w=0.00045, segs=2, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_CHAMFER_GOLD, split_angle=26.0)

    # --- SLOT 6: CONCEPT DARK-VIOLET MULTI-PORT TACTICAL BRAKE + BRUSHED CHAMPAGNE-GOLD BASE COLLAR! ---
    # Exact A762 muzzle envelope: Y=[-0.5865 .. -0.5174], center Z = BARREL_Z (0.05440)!
    # Prominent brushed champagne-gold collar ring right at the barrel shoulder (exact concept!)
    make_cyl("AM_Muzzle_GoldCollar", (CX, -0.5310, BARREL_Z), (CX, -0.5174, BARREL_Z), 0.0124, 0.0120, 26, bevel_w=0.00045, slot=SLOT_MUZZLE, pid=PID_CHAMFER_GOLD)
    make_cyl("AM_Muzzle_GoldGroove", (CX, -0.5340, BARREL_Z), (CX, -0.5305, BARREL_Z), 0.0108, 0.0112, 24, bevel_w=0.00025, slot=SLOT_MUZZLE, pid=PID_VIOLET_METAL)
    # Sculpted dark-violet multi-chamber angular compensator body
    mb = make_cyl_raw("AM_Muzzle_VioletBrake", (CX, -0.5862, BARREL_Z), (CX, -0.5335, BARREL_Z), 0.0118, 0.0124, 26, True)
    # Hollow muzzle bore + 2 crisp lateral rectangular blast baffle ports + top gas port!
    bool_cut(mb, make_cyl_raw("Cut_MuzzleBore", (CX, -0.592, BARREL_Z), (CX, -0.525, BARREL_Z), 0.0062, 0.0062, 20, True))
    for yc in (-0.548, -0.568):
        p_yz = [(yc + u, BARREL_Z + v) for u, v in chamfer_rect_2d(0.0135, 0.0095, corner=0.0014)]
        bool_cut(mb, make_prism_x(f"Cut_MuzzlePort_{yc:.3f}", p_yz, CX - 0.018, CX + 0.018, bevel_w=0.0, register=False))
    apply_bevel(mb, 0.00035, 1, 35.0)
    finalize_mesh(mb, True, 34.0, weighted_normals=True)
    register_part(mb, SLOT_MUZZLE, "WPN_root", PID_VIOLET_METAL)


def export_angular_muzzle_flash_fbx():
    """Author & export V4.4 realistic multi-layered asymmetric crystalline violet/champagne-gold muzzle flash StaticMesh
    (SM_A762Amethyst_MuzzleFlash.fbx) matching the 5-slot 6P68 compensator ports + detached floating crystal shards!"""
    verts, faces, uvs = [], [], []

    def add_segmented_shard(length_cm, r_base_cm, r_mid_cm, angle_deg, radial_tilt_deg, base_x=0.0, twist_deg=0.0, sides=5, uv_u0=0.0):
        a = math.radians(angle_deg)
        rt = math.radians(radial_tilt_deg)
        ca, sa = math.cos(a), math.sin(a)
        dir_v = Vector((math.cos(rt), math.sin(rt) * ca, math.sin(rt) * sa)).normalized()
        up_v = Vector((-math.sin(rt), math.cos(rt) * ca, math.cos(rt) * sa)).normalized()
        side_v = dir_v.cross(up_v).normalized()
        origin = Vector((base_x, 0.0, 0.0))

        # 3 axial stations -> stepped jagged crystalline lance (organic fracture taper, zero uniform star!)
        stations = [
            (0.00, r_base_cm, 0.0, uv_u0),
            (0.24, r_mid_cm,  0.35 * twist_deg, uv_u0 + (1.0 - uv_u0) * 0.28),
            (0.62, r_mid_cm * 0.56, 0.75 * twist_deg, uv_u0 + (1.0 - uv_u0) * 0.68),
        ]
        rings = []
        bi = len(verts)
        for t_ax, rad, tw, _ in stations:
            ctr = origin + dir_v * (length_cm * t_ax)
            ring = []
            for k in range(sides):
                ka = math.radians(tw) + 2.0 * math.pi * k / float(sides)
                # Asymmetric jagged crystal cross-section
                asym = 1.0 + 0.24 * math.sin(k * 2.4 + angle_deg * 0.07)
                p = ctr + (up_v * math.cos(ka) + side_v * math.sin(ka)) * (rad * asym)
                ring.append(len(verts))
                verts.append(tuple(p))
            rings.append(ring)
        tip_i = len(verts)
        verts.append(tuple(origin + dir_v * length_cm))

        for r_i in range(len(rings) - 1):
            u_a = stations[r_i][3]
            u_b = stations[r_i + 1][3]
            for k in range(sides):
                kn = (k + 1) % sides
                v_a = 0.15 + 0.70 * (k / float(sides))
                v_b = 0.15 + 0.70 * ((k + 1) / float(sides))
                faces.append((rings[r_i][k], rings[r_i][kn], rings[r_i + 1][kn], rings[r_i + 1][k]))
                uvs.append([(u_a, v_a), (u_a, v_b), (u_b, v_b), (u_b, v_a)])
        u_last = stations[-1][3]
        for k in range(sides):
            kn = (k + 1) % sides
            faces.append((rings[-1][k], rings[-1][kn], tip_i))
            uvs.append([(u_last, 0.2), (u_last, 0.8), (1.0, 0.5)])

    # 1) Blazing champagne-gold inner plasma spear + jagged forward crystalline lance
    add_segmented_shard(15.5, 1.35, 3.2, 0.0, 0.0, base_x=0.2, twist_deg=18.0, sides=5, uv_u0=0.0)
    add_segmented_shard(24.0, 0.90, 2.5, 22.0, 2.5, base_x=0.6, twist_deg=-26.0, sides=5, uv_u0=0.06)
    add_segmented_shard(19.5, 0.75, 1.9, 198.0, 4.5, base_x=1.2, twist_deg=32.0, sides=4, uv_u0=0.14)

    # 2) 5 asymmetric 6P68 compensator port jets (aligned with exact 5-slot brake angles 18 + k*72 deg!)
    port_lens = (14.2, 11.4, 15.6, 12.2, 13.4)
    port_tilts = (52.0, 44.0, 56.0, 48.0, 42.0)
    for k in range(5):
        ang = 18.0 + k * 72.0 + (-5.0 if k % 2 else 6.0)
        add_segmented_shard(port_lens[k], 0.75, 2.05, ang, port_tilts[k], base_x=1.4 + (k % 2) * 0.6, twist_deg=20.0 * (1 if k % 2 else -1), sides=4, uv_u0=0.08)

    # 3) 4 razor-thin secondary forward-angled crystalline plasma tongues
    for ang, ln, tilt in [(55.0, 11.0, 24.0), (145.0, 9.6, 28.0), (235.0, 12.0, 22.0), (320.0, 10.2, 30.0)]:
        add_segmented_shard(ln, 0.45, 1.25, ang, tilt, base_x=2.4, twist_deg=15.0, sides=4, uv_u0=0.22)

    # 4) 6 detached floating diamond crystal spark shards ahead of muzzle blast (realistic crystalline energy spall!)
    for idx, (sx, sy, sz, slen, srad, sang) in enumerate([
        (12.5,  3.8,  2.2, 3.6, 0.55, 18.0),
        (16.0, -4.2,  3.1, 4.2, 0.52, -22.0),
        (14.0,  2.4, -4.5, 3.4, 0.48, 35.0),
        (19.5, -2.1, -2.6, 4.0, 0.46, -15.0),
        (21.8,  1.6,  1.8, 3.2, 0.42, 12.0),
        (11.2, -5.0, -1.2, 2.9, 0.48, -32.0),
    ]):
        # Simple 6-face sharp octahedron crystal splinter
        p0 = Vector((sx, sy, sz))
        dv = Vector((1.0, sy * 0.04, sz * 0.04)).normalized()
        uv_a = Vector((0.0, -dv.z, dv.y)).normalized()
        sv_a = dv.cross(uv_a).normalized()
        bi = len(verts)
        verts.append(tuple(p0 - dv * (slen * 0.35)))
        for k in range(4):
            ka = math.radians(sang) + k * math.pi * 0.5
            verts.append(tuple(p0 + (uv_a * math.cos(ka) + sv_a * math.sin(ka)) * srad))
        verts.append(tuple(p0 + dv * (slen * 0.65)))
        u_spark = 0.16 if (idx % 3 == 0) else 0.52  # 1/3 champagne-gold sparks, 2/3 vivid violet crystal sparks!
        for k in range(4):
            kn = (k + 1) % 4
            faces.append((bi, bi + 1 + kn, bi + 1 + k))
            uvs.append([(u_spark, 0.5), (u_spark + 0.18, 0.25), (u_spark + 0.18, 0.75)])
            faces.append((bi + 1 + k, bi + 1 + kn, bi + 5))
            uvs.append([(u_spark + 0.18, 0.25), (u_spark + 0.18, 0.75), (min(0.95, u_spark + 0.36), 0.5)])

    me = bpy.data.meshes.new("SM_A762Amethyst_MuzzleFlash")
    me.from_pydata(verts, [], faces)
    me.uv_layers.new(name="UV0")
    uv_data = me.uv_layers[0].data
    for p_idx, poly in enumerate(me.polygons):
        for li, uv_pt in zip(poly.loop_indices, uvs[p_idx]):
            uv_data[li].uv = uv_pt
    me.polygons.foreach_set("use_smooth", [False] * len(me.polygons))
    me.update()
    ob = bpy.data.objects.new("SM_A762Amethyst_MuzzleFlash", me)
    bpy.context.collection.objects.link(ob)

    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    fbx_path = VFX_DIR / "SM_A762Amethyst_MuzzleFlash.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        global_scale=0.01,  # Blender 1m=100cm -> export raw cm cleanly into UE!
        apply_unit_scale=True,
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
    )
    bpy.data.objects.remove(ob, do_unlink=True)
    print(f"EXPORTED_MUZZLE_FLASH_FBX: {fbx_path} (polys={len(faces)})", flush=True)


def build_factory_style_amethyst_muzzle():
    """4. EXACT Factory A762 V2 (6P68) Cylindrical 5-Slot Compensator geometry reused verbatim in Amethyst Style!
    Strictly 100% on SLOT_MUZZLE (M_A762_Flash_Hider) so UE Gunsmith muzzle attachments cleanly hide/replace it with ZERO floating parts!
    """
    # 1) Brushed 18K Champagne-Gold Rear Locking Collar (exact factory V2_Muzzle_LockCollar: Y=-0.5260..MUZZLE_Y!)
    make_cyl("AM_Muzzle_LockCollar", (CX, -0.5260, BARREL_Z), (CX, MUZZLE_Y, BARREL_Z), 0.0112, 0.0108, 28, bevel_w=0.0004, slot=SLOT_MUZZLE, pid=PID_CHAMFER_GOLD)
    # 2) Dark Royal-Violet Anodized Step Cone (exact factory V2_Muzzle_StepCone: Y=-0.5340..-0.5255!)
    make_cyl("AM_Muzzle_StepCone",   (CX, -0.5340, BARREL_Z), (CX, -0.5255, BARREL_Z), 0.0130, 0.0112, 32, bevel_w=0.0004, slot=SLOT_MUZZLE, pid=PID_VIOLET_METAL)
    # 3) Sleek Elongated Dark Royal-Violet Cylindrical Expansion Chamber (exact factory V2_Muzzle_Body: Y=-0.5865..-0.5335!)
    muz_body = make_cyl("AM_Muzzle_Body", (CX, -0.5865, BARREL_Z), (CX, -0.5335, BARREL_Z), 0.0131, 0.0132, 32, bevel_w=0.00065, slot=SLOT_MUZZLE, pid=PID_VIOLET_METAL)
    # 4) Twin Brushed 18K Champagne-Gold Radial Heat-Dissipation Ring Bands + Subtle Front Crown Gold Rim (exact factory band positions!)
    for gy in (-0.5385, -0.5430):
        make_cyl(f"AM_Muzzle_GoldBand_{gy:.4f}", (CX, gy - 0.00125, BARREL_Z), (CX, gy + 0.00125, BARREL_Z), 0.0136, 0.0136, 32, bevel_w=0.00025, slot=SLOT_MUZZLE, pid=PID_CHAMFER_GOLD)
    # Crisp 18K gold front muzzle crown lip ring (hollowed cleanly with bore cut!)
    crown_ring = make_cyl("AM_Muzzle_GoldCrown", (CX, -0.5868, BARREL_Z), (CX, -0.5832, BARREL_Z), 0.0130, 0.0133, 32, bevel_w=0.00028, slot=SLOT_MUZZLE, pid=PID_CHAMFER_GOLD)
    bool_cut(crown_ring, make_cyl_raw("Cut_MuzCrownBore", (CX, -0.592, BARREL_Z), (CX, -0.580, BARREL_Z), 0.0079, 0.0079, 24))
    finalize_mesh(crown_ring, True, 36.0, weighted_normals=True)
    set_part_id(crown_ring, PID_CHAMFER_GOLD)

    # 5) Carve deep central bore + exact factory 5 CNC elongated oblong compensator slots (Y=-0.579..-0.551, 18 + k*72 deg!)
    bool_cut(muz_body, make_cyl_raw("Cut_AMMuzBore", (CX, -0.592, BARREL_Z), (CX, -0.532, BARREL_Z), 0.0078, 0.0072, 24))
    slot_2d = stadium_2d(0.0245, 0.0048, 8)
    for k in range(5):
        ang = math.radians(18.0 + k * 72.0)
        dx, dz = math.cos(ang), math.sin(ang)
        tx, tz = -dz, dx
        v_in, v_out = [], []
        for u_y, u_t in slot_2d:
            v_in.append((CX + dx * 0.003 + tx * u_t, -0.565 + u_y, BARREL_Z + dz * 0.003 + tz * u_t))
            v_out.append((CX + dx * 0.019 + tx * u_t, -0.565 + u_y, BARREL_Z + dz * 0.019 + tz * u_t))
        ns = len(slot_2d)
        pc = make_obj(
            f"Cut_AMMuzSlot_{k}", v_in + v_out,
            [tuple(reversed(range(ns))), tuple(range(ns, 2 * ns))]
            + [(i, (i + 1) % ns, (i + 1) % ns + ns, i + ns) for i in range(ns)],
        )
        finalize_mesh(pc, False)
        bool_cut(muz_body, pc)
    finalize_mesh(muz_body, True, 38.0, weighted_normals=True)
    set_part_id(muz_body, PID_VIOLET_METAL)
    make_cyl("AM_Muzzle_BorePlug", (CX, -0.538, BARREL_Z), (CX, -0.532, BARREL_Z), 0.0074, 0.0074, 20, bevel_w=0.0, slot=SLOT_MUZZLE, pid=PID_DARK_CAVITY)


print("BUILDING V4.3 FOCUSED A762 AMETHYST BODY + HANDGUARD/BARREL + FACTORY-STYLE AMETHYST MUZZLE + SCULPTED GOLD + CRYSTAL...", flush=True)
build_receiver_and_crystal_core()
build_bolt_trigger_and_catch()
build_handguard_and_amethyst_vein()
build_factory_style_amethyst_muzzle()
# Note: Factory A762 V2.0 grip, stock & magazine remain preserved verbatim on UE import.


def join_objects(name, objs, slot, bone):
    if len(objs) == 1:
        ob = objs[0]
        ob.name = name
        ob["slot"] = slot
        ob["bone"] = bone
        return ob
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob["slot"] = slot
    ob["bone"] = bone
    return ob


def unwrap_slot_group(objs, island_margin=0.004, angle_deg=48.0):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        if not ob.data.uv_layers:
            ob.data.uv_layers.new(name="UV0")
        ob.data.uv_layers.active = ob.data.uv_layers[0]
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle_deg), island_margin=island_margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=island_margin)
    bpy.ops.object.mode_set(mode="OBJECT")


def assign_planar_world_uvs(objs, is_crystal=False):
    """For SLOT_CRYSTAL & SLOT_GOLD: clean planar world-space UV0 + UV1(tag_or_Y, Z_norm) for upward ConductionWave!
    On SLOT_CRYSTAL: UV1.x = 1.0 strictly for AM_Magwell_CrystalConduit (Z < 0.025m) so MagEnergy dims/surges it
    during reload while receiver/handguard cores (UV1.x = 0.0) track OverloadAlpha cleanly!
    """
    for ob in objs:
        me = ob.data
        while len(me.uv_layers) < 2:
            me.uv_layers.new(name=f"UV{len(me.uv_layers)}")
        uv0 = me.uv_layers[0].data
        uv1 = me.uv_layers[1].data
        for poly in me.polygons:
            for li in poly.loop_indices:
                v = me.vertices[me.loops[li].vertex_index].co
                # UV0: clean world-cm tiled coordinates for crystal internal parallax & brushed gold grain
                uv0[li].uv = ((v.y + 0.55) * 4.2, (v.z + 0.15) * 4.2)
                # UV1: (is_mag_conduit on crystal else Y_norm, Z_height_for_conduction_wave)
                yn = (1.0 if v.z < 0.025 else 0.0) if is_crystal else max(0.0, min(1.0, (v.y + 0.52) / 0.68))
                zn = max(0.0, min(1.0, (v.z - 0.002) / 0.072))
                uv1[li].uv = (yn, zn)


grouped = {}
for ob in ALL_PARTS:
    grouped.setdefault((ob["slot"], ob["bone"]), []).append(ob)

JOINED = []
SLOT_TO_OBJS = {}
for (slot, bone), obs in grouped.items():
    short = slot.replace("M_A762_", "") + "_" + bone.replace("WPN_", "")
    j = join_objects(f"A762Amethyst_{short}", obs, slot, bone)
    JOINED.append(j)
    SLOT_TO_OBJS.setdefault(slot, []).append(j)

# Unwrap Body (4K), Handguard (2K) & Amethyst Factory-Style Compensator (1K Flash_Hider)
BAKE_SLOTS = [
    ("Body", SLOT_BODY, 4096),
    ("Handguard", SLOT_HG, 2048),
    ("Flash_Hider", SLOT_MUZZLE, 1024),
]
for short_nm, slot_k, _ in BAKE_SLOTS:
    if slot_k in SLOT_TO_OBJS:
        unwrap_slot_group(SLOT_TO_OBJS[slot_k], island_margin=0.004)
        # Write UV1 = (Y_norm, Z_conduction_norm) on every baked slot too!
        for ob in SLOT_TO_OBJS[slot_k]:
            me = ob.data
            if len(me.uv_layers) < 2:
                me.uv_layers.new(name="UV1")
            uv1 = me.uv_layers[1].data
            for poly in me.polygons:
                for li in poly.loop_indices:
                    v = me.vertices[me.loops[li].vertex_index].co
                    yn = max(0.0, min(1.0, (v.y + 0.52) / 0.68))
                    zn = max(0.0, min(1.0, (v.z - 0.002) / 0.072))
                    uv1[li].uv = (yn, zn)

for special_slot in (SLOT_GOLD, SLOT_CRYSTAL):
    if special_slot in SLOT_TO_OBJS:
        assign_planar_world_uvs(SLOT_TO_OBJS[special_slot], is_crystal=(special_slot == SLOT_CRYSTAL))

master_blend = SRC_DIR / "A762_Amethyst_Master.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
print(f"SAVED_AMETHYST_MASTER_BLEND: {master_blend}", flush=True)

# Export standalone angular muzzle flash mesh before baking
export_angular_muzzle_flash_fbx()

# Cycles bake POS/NRM/PID/AOEDGE for all 7 baked slots!
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 24
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 2
scene.cycles.diffuse_bounces = 1
scene.render.bake.margin = 10
scene.render.bake.margin_type = "EXTEND"
scene.render.bake.use_clear = True


def make_bake_image(name, res, is_float=False):
    img = bpy.data.images.new(name, width=res, height=res, alpha=False, float_buffer=is_float)
    img.colorspace_settings.name = "Non-Color"
    return img


def setup_emit_bake_mat(name, mode, bake_img):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = bake_img
    nt.nodes.active = tex_node
    if mode == "POS":
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(geom.outputs["Position"], emit.inputs["Color"])
    elif mode == "NRM":
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        vmath = nt.nodes.new("ShaderNodeVectorMath")
        vmath.operation = "MULTIPLY_ADD"
        vmath.inputs[1].default_value = (0.5, 0.5, 0.5)
        vmath.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(geom.outputs["Normal"], vmath.inputs[0])
        nt.links.new(vmath.outputs["Vector"], emit.inputs["Color"])
    elif mode == "PID":
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "part_id"
        nt.links.new(attr.outputs["Fac"], emit.inputs["Color"])
    elif mode == "AOEDGE":
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.samples = 14
        ao.inputs["Distance"].default_value = 0.042
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        bevel = nt.nodes.new("ShaderNodeBevel")
        bevel.samples = 6
        bevel.inputs["Radius"].default_value = 0.0020
        vsub = nt.nodes.new("ShaderNodeVectorMath")
        vsub.operation = "DISTANCE"
        nt.links.new(geom.outputs["Normal"], vsub.inputs[0])
        nt.links.new(bevel.outputs["Normal"], vsub.inputs[1])
        mran = nt.nodes.new("ShaderNodeMapRange")
        mran.inputs["From Min"].default_value = 0.02
        mran.inputs["From Max"].default_value = 0.40
        nt.links.new(vsub.outputs["Value"], mran.inputs["Value"])
        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(ao.outputs["AO"], comb.inputs["Red"])
        nt.links.new(mran.outputs["Result"], comb.inputs["Green"])
        nt.links.new(ao.outputs["AO"], comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], emit.inputs["Color"])
    return mat


def bake_slot_maps(short_name, objs, res):
    orig_mats = {o: list(o.data.materials) for o in objs}
    for mode, fname, is_flt in [
        ("POS", f"{short_name}_pos.npy", True),
        ("NRM", f"{short_name}_nrm.png", False),
        ("PID", f"{short_name}_pid.png", False),
        ("AOEDGE", f"{short_name}_aoedge.png", False),
    ]:
        img = make_bake_image(f"Bake_{short_name}_{mode}", res, is_float=is_flt)
        bmat = setup_emit_bake_mat(f"BakeMat_{short_name}_{mode}", mode, img)
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.data.materials.clear()
            o.data.materials.append(bmat)
            o.data.uv_layers.active = o.data.uv_layers[0]
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.bake(type="EMIT")
        out_p = BAKE_DIR / fname
        if mode == "POS":
            buf = np.empty(res * res * 4, dtype=np.float32)
            img.pixels.foreach_get(buf)
            np.save(out_p, buf.reshape(res, res, 4)[::-1, :, :3].copy())
        else:
            scene.render.image_settings.file_format = "PNG"
            scene.render.image_settings.color_mode = "RGB"
            scene.render.image_settings.color_depth = "8"
            img.save_render(str(out_p))
        bpy.data.images.remove(img)
        bpy.data.materials.remove(bmat)
        print(f"BAKED_AMETHYST: {out_p.name} ({res}px)", flush=True)
    for o, ms in orig_mats.items():
        o.data.materials.clear()
        for m in ms:
            o.data.materials.append(m)


for short_nm, slot_k, res in BAKE_SLOTS:
    if slot_k in SLOT_TO_OBJS:
        bake_slot_maps(short_nm, SLOT_TO_OBJS[slot_k], res)

FLIP = np.array([0.01, -0.01, 0.01], dtype=np.float64)
ROOT_REST = np.array(FRAMES["root_rest"], dtype=np.float64)


def export_ue_bin(ob):
    me = ob.data
    me.calc_loop_triangles()
    co = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    nn = np.array([tuple(n.vector) for n in me.corner_normals], dtype=np.float64)
    bone = ob.get("bone", "WPN_root")
    bind = ROOT_REST if bone == "WPN_root" else np.linalg.inv(np.array(FRAMES["bind_to_root"][bone], dtype=np.float64))
    co = co @ bind[:3, :3].T + bind[:3, 3]
    nn = nn @ bind[:3, :3].T
    co = co / FLIP
    nn = nn * np.array([1.0, -1.0, 1.0], dtype=np.float64)
    nn = np.divide(nn, np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-8))

    tris = np.array([tuple(f.vertices) for f in me.loop_triangles], dtype=np.int32)
    loops = np.array([tuple(f.loops) for f in me.loop_triangles], dtype=np.int32)
    _, inv, counts = np.unique(np.sort(tris, axis=1), axis=0, return_inverse=True, return_counts=True)
    keep = counts[inv] == 1
    tris = tris[keep]
    loops = loops[keep]

    uv0_raw = np.array([tuple(u.uv) for u in me.uv_layers[0].data], dtype=np.float32)
    uv0_raw[:, 1] = 1.0 - uv0_raw[:, 1]
    uv0 = uv0_raw[loops]
    uv1_raw = np.array([tuple(u.uv) for u in me.uv_layers[1].data], dtype=np.float32)
    uv1_raw[:, 1] = 1.0 - uv1_raw[:, 1]
    uv1 = uv1_raw[loops]
    # V4.4 Slim UV export: strictly 2 channels (UV0 + UV1) — eliminates 2 unused zero channels (~30% smaller vertex buffer!)
    channels = [uv0, uv1]

    fname = f"{ob.name}.bin"
    head = {
        "name": ob.name,
        "file": fname,
        "slot": ob["slot"],
        "bone": bone,
        "vertices": int(len(co)),
        "triangles": int(len(tris)),
        "uv_sets": 2,
    }
    with (EXP_DIR / fname).open("wb") as f:
        f.write((json.dumps(head) + "\n").encode("utf-8"))
        co.astype(np.float32).tofile(f)
        tris.astype(np.int32).tofile(f)
        nn[loops].astype(np.float32).tofile(f)
        for ch in channels:
            ch.astype(np.float32).tofile(f)
    return head


manifest = {"amethyst_parts": []}
total_tris = 0
for ob in JOINED:
    h = export_ue_bin(ob)
    manifest["amethyst_parts"].append(h)
    total_tris += h["triangles"]
    print(f"EXPORTED_AMETHYST: {h['name']:36s} slot={h['slot']:28s} bone={h['bone']:20s} tris={h['triangles']:6d}", flush=True)

manifest["total_gun_tris"] = total_tris
(EXP_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"A762_AMETHYST_BLENDER_COMPLETE: total_gun_tris={total_tris}", flush=True)
