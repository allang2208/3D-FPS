"""Step 1 (V2 Sculpted CNC Redesign): Author A762 Legendary "Electromagnetic Accelerator Rail
Receiver & Bolt System" (SK_A762_EMRail_Manny) in Blender 5.1 with full architectural fidelity
to the user-approved V2 Wire-Free Concept:

  - Multi-tiered sculpted CNC titanium-gunmetal upper receiver (NO flat boxy side walls!):
      * Beveled rear sloped capacitor/telemetry pod with 45-deg forward shoulder step-down
      * Raised chamfered OLED bezel frame + 4 corner micro-torx screws + deep 2.2mm recessed screen
      * 3 diagonally stepped counterbored warm-amber LED bezels following rear armor slope
      * Sculpted stepped mid-receiver armor cheek with recessed CNC milling pocket & lower-receiver bosses
      * Deeply recessed 3D chamfered ejection port hood + 5-ring segmented EM linear-actuator bolt
        + lathe-turned hourglass cobalt-anodized titanium charging handle (strictly on WPN_bolt)
  - Unified Industrial Cooling Louver Standard (standardized 32-deg rounded stadium vents):
      * 5 chunky beveled 32-deg stadium cooling louvers inside recessed receiver CNC pocket (L & R)
      * Matching 6 standardized 32-deg shoulder cooling gills along upper 45-deg handguard bevel (L & R)
      * Standardized beveled M-LOK stadium flux slots on lower handguard (L & R)
  - Split Interlocking Mid-Bridge + Concept-Faithful Asymmetric Two-Tier Carbon/Copper EM Shroud:
      * Machined mid-trunnion rail clamp breaking the straight top line + 45-deg diagonal armor strut
      * Rear-mid recessed horizontal glowing cyan Lorentz chamber window + lower M-LOK flux slots
      * Heavy stepped mid-shroud bridge clamp -> front open-shoulder exposed wound bare-copper coil bays
        (split into dedicated M_A762_EMRail_Copper Metallic=0.94 slot by step1b!)
      * Front-lower bolted 6-slot side Picatinny micro-rails (L & R)
  - 100% ZERO external wires/cables anywhere; 100% untouched factory V2.0 5-slot cylindrical flash hider;
    exact V2.2 slim rear sight saddle & Z=9.95cm Picatinny / Z=11.104cm ADS sightline parity!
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

PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762EMRail_20261209")
V2_PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762V2_20261209")
SRC_DIR = PROD / "Source"
EXP_DIR = PROD / "Exports"
BAKE_DIR = PROD / "Bake"
for d in (SRC_DIR, EXP_DIR, BAKE_DIR):
    d.mkdir(parents=True, exist_ok=True)

FRAMES_PATH = Path(r"D:\FPS3D\FPSGAME\SourceAssets\A762ReceiverGrip20261001\Input\frames.json")
FRAMES = json.loads(FRAMES_PATH.read_text(encoding="utf-8"))

# Exact A762 WPN_root metres constants (bit-identical to V2.2!)
CX = 0.00056
BARREL_Z = 0.05440
GAS_Z = 0.08040
RAIL_TOP_Z = 0.09950
MUZZLE_Y = -0.51736
REAR_SIGHT_Y = 0.05576
REAR_SIGHT_Z = 0.10650
FRONT_SIGHT_Y = -0.49144
FRONT_SIGHT_Z = 0.09350

# Exact OLED screen bounds (shared with assign_emissive_uvs for 1:1 planar text sharpness!)
OLED_Y0, OLED_Y1 = 0.0155, 0.0585
OLED_Z0, OLED_Z1 = 0.0688, 0.0826

SLOT_BODY = "M_A762_Body"
SLOT_HG = "M_A762_Handguard"
SLOT_EMISSIVE = "M_A762_EMRail_Emissive"

# Part-IDs
PID_RECEIVER_STEEL   = 10   # Dark parkerized gunmetal lower receiver
PID_DUST_COVER       = 15   # Satin machined titanium-gunmetal upper armor shell
PID_PICATINNY_RAIL   = 20   # Hard-anodized dark Picatinny rails
PID_BOLT_STEEL       = 30   # Brushed machined bolt carrier steel
PID_CONTROLS         = 40   # Fire selector, trigger, mag catch
PID_RIVETS_PINS      = 45   # Recessed aerospace hex/torx fasteners & structural pins
PID_BARREL_GAS       = 50   # Inner barrel & gas tube
PID_COOLING_COLLAR   = 55   # Lighter satin titanium clamps, bezels, armor ribs, trunnion bridge
PID_FRONT_SIGHT_BASE = 60   # Sight bases & gas block
PID_INNER_CAVITY     = 70   # Deep matte dark interior cavity / cooling vent backing
PID_RAIL_PADS        = 85   # Matte tactical side pads
PID_CARBON_SHROUD    = 180  # 2x2 twill matte woven carbon-fiber EM shroud
PID_EM_COBALT        = 185  # Anodized cobalt-blue titanium charging handle
PID_EM_COPPER        = 190  # Exposed wound bare-copper electromagnetic coils (split to slot 10!)

# Emissive zone IDs
PID_EM_CYAN_RAIL     = 210  # Electric cyan Lorentz accelerator rail core
PID_EM_CYAN_SEAM     = 215  # Flush recessed cyan energy waveguide under top rail
PID_EM_AMBER_LED     = 220  # 3 warm amber diagonal capacitor status LEDs
PID_EM_OLED_SCREEN   = 230  # Recessed rear cyan OLED voltage/waveform telemetry screen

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


def register_part(ob, slot_name, bone="WPN_root", pid=PID_RECEIVER_STEEL):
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


def apply_bevel(ob, width=0.0008, segs=2, angle_deg=32.0):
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


def finalize_mesh(ob, smooth=True, angle_deg=42.0, weighted_normals=False):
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


def make_box(name, x0, x1, y0, y1, z0, z1, bevel_w=0.0007, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_RECEIVER_STEEL, register=True):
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
        apply_bevel(ob, bevel_w, segs, 32.0)
    finalize_mesh(ob, True, 42.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_prism_y(name, pts_xz, y0, y1, bevel_w=0.0007, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_RECEIVER_STEEL, register=True):
    n = len(pts_xz)
    verts = [(x, y0, z) for x, z in pts_xz] + [(x, y1, z) for x, z in pts_xz]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, j + n, i + n))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs, 32.0)
    finalize_mesh(ob, True, 42.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_prism_x(name, pts_yz, x0, x1, bevel_w=0.0006, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_RECEIVER_STEEL, register=True):
    n = len(pts_yz)
    verts = [(x0, y, z) for y, z in pts_yz] + [(x1, y, z) for y, z in pts_yz]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i + n, j + n, j))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs, 32.0)
    finalize_mesh(ob, True, 42.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_cyl_raw(name, p0, p1, r0, r1, segs=24, cap=True):
    v0, v1 = Vector(p0), Vector(p1)
    axis = v1 - v0
    if axis.length < 1e-7:
        raise ValueError(f"Zero-length cyl {name}")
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


def make_cyl(name, p0, p1, r0, r1, segs=24, bevel_w=0.0004, slot=SLOT_BODY, bone="WPN_root", pid=PID_RECEIVER_STEEL, register=True):
    ob = make_cyl_raw(name, p0, p1, r0, r1, segs, True)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, 1, 35.0)
    finalize_mesh(ob, True, 42.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_lathe_x(name, x_r_pairs, y_c, z_c, segs=26, slot=SLOT_BODY, bone="WPN_root", pid=PID_EM_COBALT):
    """Build a crisp CNC lathe-turned solid of revolution along the X axis (for hourglass charging handle!)."""
    verts = []
    faces = []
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
    finalize_mesh(ob, True, 44.0)
    register_part(ob, slot, bone, pid)
    return ob


def make_torus_y(name, center, major_r, minor_r, maj_segs=26, min_segs=10, slot=SLOT_HG, bone="WPN_root", pid=PID_EM_COPPER):
    """Crisp 3D toroidal wound copper solenoid coil ring wrapped around the Y barrel axis."""
    cx, cy, cz = center
    verts, faces = [], []
    for i in range(maj_segs):
        th = 2.0 * math.pi * i / maj_segs
        ct, st = math.cos(th), math.sin(th)
        for j in range(min_segs):
            ph = 2.0 * math.pi * j / min_segs
            cp, sp = math.cos(ph), math.sin(ph)
            rr = major_r + minor_r * cp
            verts.append((cx + rr * ct, cy + minor_r * sp, cz + rr * st))
    for i in range(maj_segs):
        in_ = (i + 1) % maj_segs
        for j in range(min_segs):
            jn = (j + 1) % min_segs
            faces.append((i * min_segs + j, in_ * min_segs + j, in_ * min_segs + jn, i * min_segs + jn))
    ob = make_obj(name, verts, faces)
    finalize_mesh(ob, True, 55.0)
    register_part(ob, slot, bone, pid)
    return ob


def make_loft(name, rings, cap_start=True, cap_end=True, bevel_w=0.0, segs=1, slot=SLOT_BODY, bone="WPN_root", pid=PID_RECEIVER_STEEL, register=True, split_angle=26.0):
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


def make_counterbored_hex_bolt(name, pos, normal, boss_r=0.0030, bolt_r=0.0019, boss_h=0.0009, slot=SLOT_BODY, pid=PID_RIVETS_PINS):
    """Aerospace machined circular counterbore collar + recessed hex socket fastener."""
    p = Vector(pos)
    n = Vector(normal).normalized()
    make_cyl(f"{name}_Collar", p - n * 0.0004, p + n * boss_h, boss_r, boss_r * 0.88, segs=14, bevel_w=0.00018, slot=slot, pid=PID_COOLING_COLLAR)
    make_cyl(f"{name}_Head",   p + n * (boss_h - 0.0002), p + n * (boss_h + 0.0006), bolt_r, bolt_r * 0.90, segs=6, bevel_w=0.00015, slot=slot, pid=pid)


def make_micro_screw(name, pos, normal, r=0.0012, h=0.0006, slot=SLOT_BODY, pid=PID_RIVETS_PINS):
    p = Vector(pos)
    n = Vector(normal).normalized()
    make_cyl(name, p - n * 0.0003, p + n * h, r, r * 0.90, segs=6, bevel_w=0.0001, slot=slot, pid=pid)


def stadium_2d(length, height, arc_segs=6):
    r = height * 0.5
    dx = max(0.0004, length * 0.5 - r)
    pts = []
    for i in range(arc_segs + 1):
        a = -math.pi * 0.5 + math.pi * i / arc_segs
        pts.append((dx + r * math.cos(a), r * math.sin(a)))
    for i in range(arc_segs + 1):
        a = math.pi * 0.5 + math.pi * i / arc_segs
        pts.append((-dx + r * math.cos(a), r * math.sin(a)))
    return pts


def chamfer_rect_2d(length, height, corner=0.0005):
    """Hard-surface tactical rectangle with crisp micro-chamfered 45-deg corners (NO soft round pills!)."""
    hx = length * 0.5
    hz = height * 0.5
    c = min(corner, hx * 0.35, hz * 0.35)
    return [
        ( hx - c, -hz),
        ( hx,     -hz + c),
        ( hx,      hz - c),
        ( hx - c,  hz),
        (-hx + c,  hz),
        (-hx,      hz - c),
        (-hx,     -hz + c),
        (-hx + c, -hz),
    ]


def slanted_rect_yz(yc, zc, length, width, tilt_deg, corner=0.00045):
    """Hard-surface oblique rectangular cooling louver (crisp parallel walls + tiny 45-deg corner chamfers)."""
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


def build_em_receiver_and_armor():
    """1. Sculpted Multi-Tiered Aerospace CNC Titanium-Gunmetal Receiver (Concept-Matched Layering & Standardized Louvers)."""

    # 1A) Core Lower Steel Receiver (V2.3: exact curved rear grip/beavertail clearance, front chin ramp & raked magwell!)
    rec_xz = [
        (CX - 0.0156, 0.0130),
        (CX - 0.0172, 0.0175),
        (CX - 0.0172, 0.0615),
        (CX - 0.0152, 0.0645),
        (CX + 0.0152, 0.0645),
        (CX + 0.0172, 0.0615),
        (CX + 0.0172, 0.0175),
        (CX + 0.0156, 0.0130),
    ]
    rec = make_prism_y("EM_Receiver_Core", rec_xz, -0.180, 0.078, bevel_w=0.0008, segs=2, pid=PID_RECEIVER_STEEL)
    # Sculpted curved rear-underside sweep starting cleanly BEHIND grip top (+0.066 vs grip rear +0.0635 -> 0 mm air gap!)
    rear_cut_yz = [
        (0.066,  0.0110),
        (0.072,  0.0145),
        (0.082,  0.0205),
        (0.090,  0.0245),
        (0.090, -0.0100),
        (0.066, -0.0100),
    ]
    bool_cut(rec, make_prism_x("Cut_RearUnder", rear_cut_yz, CX - 0.025, CX + 0.025, bevel_w=0.0, register=False))
    # Sculpted 30-deg diagonal lower-front chin ramp sweeping smoothly up from magwell gusset into mid-bridge belly!
    front_ramp_yz = [
        (-0.195, -0.0100),
        (-0.154, -0.0100),
        (-0.154,  0.0132),
        (-0.166,  0.0195),
        (-0.184,  0.0285),
        (-0.195,  0.0315),
    ]
    bool_cut(rec, make_prism_x("Cut_FrontLowerRamp", front_ramp_yz, CX - 0.025, CX + 0.025, bevel_w=0.0, register=False))
    # Exact raked magazine insertion cavity matching measured V2.0 curved waffle magazine (0 clipping, 0 overhang!)
    mag_cav_rings = [
        [(CX - 0.0156, -0.1488, -0.004), (CX + 0.0156, -0.1488, -0.004), (CX + 0.0156, -0.0650, -0.004), (CX - 0.0156, -0.0650, -0.004)],
        [(CX - 0.0135, -0.1462,  0.007), (CX + 0.0135, -0.1462,  0.007), (CX + 0.0135, -0.0585,  0.007), (CX - 0.0135, -0.0585,  0.007)],
        [(CX - 0.0135, -0.1375,  0.032), (CX + 0.0135, -0.1375,  0.032), (CX + 0.0135, -0.0585,  0.032), (CX - 0.0135, -0.0585,  0.032)],
    ]
    bool_cut(rec, make_loft("Cut_MagWell", mag_cav_rings, True, True, bevel_w=0.0, register=False))
    # Deep dark louver backing cavity carved directly into Receiver Core (ensures 100% pitch-dark recessed cooling louvers!)
    bool_cut(rec, make_box("Cut_RecLouverCavR", CX - 0.020, CX - 0.0130, -0.095, -0.022, 0.0420, 0.0585, bevel_w=0.0, register=False))
    bool_cut(rec, make_box("Cut_RecLouverCavL", CX + 0.0130, CX + 0.020, -0.095, -0.022, 0.0495, 0.0660, bevel_w=0.0, register=False))
    finalize_mesh(rec, True, 40.0)
    set_part_id(rec, PID_RECEIVER_STEEL)

    # V2.3 SCULPTED FLARED CNC MAGWELL FUNNEL (razor-tight hug around curved waffle magazine + 45-deg speed-reload flare!)
    mw_stations = [
        # (z,      hw,     ch,     y_front,  y_back)
        (0.0270, 0.0172, 0.0024, -0.1415,  -0.0560),  # Seamless flush merge into lower receiver walls
        (0.0205, 0.0176, 0.0026, -0.1436,  -0.0564),  # Upper CNC shoulder bevel
        (0.0130, 0.0184, 0.0028, -0.1462,  -0.0578),  # Mid raked contour following magazine curve (~20 deg)
        (0.0062, 0.0195, 0.0032, -0.1488,  -0.0616),  # Flared ergonomic speed-reload funnel lip!
        (0.0034, 0.0181, 0.0028, -0.1476,  -0.0630),  # Crisp 45-deg lower mouth bevel!
    ]
    mw_rings = []
    for zv, hw, ch, yf, yb in mw_stations:
        mw_rings.append([
            (CX - hw + ch, yf,      zv),
            (CX - hw,      yf + ch, zv),
            (CX - hw,      yb - ch, zv),
            (CX - hw + ch, yb,      zv),
            (CX + hw - ch, yb,      zv),
            (CX + hw,      yb - ch, zv),
            (CX + hw,      yf + ch, zv),
            (CX + hw - ch, yf,      zv),
        ])
    mw = make_loft("EM_Magwell_Sculpted", mw_rings, True, True, bevel_w=0.0005, segs=2, pid=PID_DUST_COVER, split_angle=24.0)
    # Carve true 45-deg beveled internal speed-reload funnel matching exact curved magazine (+0.6mm crisp tolerance!)
    mw_in_rings = [
        [(CX - 0.0156, -0.1462, 0.0015), (CX + 0.0156, -0.1462, 0.0015), (CX + 0.0156, -0.0650, 0.0015), (CX - 0.0156, -0.0650, 0.0015)],
        [(CX - 0.0134, -0.1438, 0.0072), (CX + 0.0134, -0.1438, 0.0072), (CX + 0.0134, -0.0590, 0.0072), (CX - 0.0134, -0.0590, 0.0072)],
        [(CX - 0.0134, -0.1368, 0.0300), (CX + 0.0134, -0.1368, 0.0300), (CX + 0.0134, -0.0590, 0.0300), (CX - 0.0134, -0.0590, 0.0300)],
    ]
    bool_cut(mw, make_loft("Cut_MWInner", mw_in_rings, True, True, bevel_w=0.0, register=False))
    finalize_mesh(mw, True, 24.0, weighted_normals=True)
    set_part_id(mw, PID_DUST_COVER)

    # Sleek tapered CNC front magwell-to-chin gusset ramp (replaces empty rectangular forward overhang!)
    gusset_rings = [
        [(CX - 0.0148, -0.1422, 0.0110), (CX - 0.0168, -0.1422, 0.0215), (CX - 0.0168, -0.1422, 0.0285),
         (CX + 0.0168, -0.1422, 0.0285), (CX + 0.0168, -0.1422, 0.0215), (CX + 0.0148, -0.1422, 0.0110)],
        [(CX - 0.0132, -0.1560, 0.0160), (CX - 0.0166, -0.1560, 0.0228), (CX - 0.0166, -0.1560, 0.0290),
         (CX + 0.0166, -0.1560, 0.0290), (CX + 0.0166, -0.1560, 0.0228), (CX + 0.0132, -0.1560, 0.0160)],
        [(CX - 0.0118, -0.1715, 0.0230), (CX - 0.0154, -0.1715, 0.0268), (CX - 0.0154, -0.1715, 0.0310),
         (CX + 0.0154, -0.1715, 0.0310), (CX + 0.0154, -0.1715, 0.0268), (CX + 0.0118, -0.1715, 0.0230)],
        [(CX - 0.0108, -0.1840, 0.0280), (CX - 0.0136, -0.1840, 0.0306), (CX - 0.0136, -0.1840, 0.0335),
         (CX + 0.0136, -0.1840, 0.0335), (CX + 0.0136, -0.1840, 0.0306), (CX + 0.0108, -0.1840, 0.0280)],
    ]
    make_loft("EM_Magwell_FrontGusset", gusset_rings, True, True, bevel_w=0.00045, segs=2, pid=PID_RECEIVER_STEEL, split_angle=24.0)

    # V2.3 SCULPTED BEVELED PISTOL-GRIP TANG SOCKET & CURVED ERGONOMIC BEAVERTAIL (zero gap over grip top +0.009..+0.0635!)
    gt_stations = [
        # (z,      hw,     ch,     y_front, y_back)
        (0.0108, 0.0136, 0.0024, 0.0072,  0.0652),  # Crisp chamfered lip hugging polymer grip top collar!
        (0.0138, 0.0154, 0.0026, 0.0056,  0.0668),  # Machined flange bevel
        (0.0185, 0.0170, 0.0024, 0.0050,  0.0672),  # Flush blend into lower receiver flank!
    ]
    gt_rings = []
    for zv, hw, ch, yf, yb in gt_stations:
        gt_rings.append([
            (CX - hw + ch, yf,      zv),
            (CX - hw,      yf + ch, zv),
            (CX - hw,      yb - ch, zv),
            (CX - hw + ch, yb,      zv),
            (CX + hw - ch, yb,      zv),
            (CX + hw,      yb - ch, zv),
            (CX + hw,      yf + ch, zv),
            (CX + hw - ch, yf,      zv),
        ])
    make_loft("EM_Grip_TangSocket", gt_rings, True, True, bevel_w=0.0004, segs=2, pid=PID_DUST_COVER)

    # Smooth ergonomic CNC Beavertail arch flowing seamlessly from grip rear (+0.062) into sculpted rear stock trunnion (+0.110)!
    bt_stations = [
        # (y,     hw_b,   hw_t,   z_bot,  z_top)
        (0.062, 0.0136, 0.0168, 0.0114, 0.0245),
        (0.072, 0.0134, 0.0168, 0.0152, 0.0285),
        (0.083, 0.0130, 0.0164, 0.0212, 0.0345),
        (0.095, 0.0124, 0.0156, 0.0278, 0.0395),
        (0.107, 0.0112, 0.0138, 0.0328, 0.0430),
        (0.114, 0.0102, 0.0122, 0.0342, 0.0445),
    ]
    bt_rings = []
    for yv, hwb, hwt, zb, zt in bt_stations:
        zm = (zb + zt) * 0.5
        bt_rings.append([
            (CX - hwb * 0.72, yv, zb),
            (CX - hwb,        yv, zb + 0.0022),
            (CX - hwt,        yv, zm),
            (CX - hwt,        yv, zt),
            (CX + hwt,        yv, zt),
            (CX + hwt,        yv, zm),
            (CX + hwb,        yv, zb + 0.0022),
            (CX + hwb * 0.72, yv, zb),
        ])
    make_loft("EM_Grip_Beavertail", bt_rings, True, True, bevel_w=0.00045, segs=2, pid=PID_RECEIVER_STEEL)

    # Subtle recessed lower-receiver milling pocket (adds sculpted CNC depth right above magwell/selector!)
    lower_rib_yz = [
        (-0.172, 0.0275), (-0.066, 0.0275), (-0.052, 0.0385), (0.012, 0.0385),
        ( 0.026, 0.0465), ( 0.074, 0.0465), ( 0.074, 0.0525), (-0.172, 0.0525),
    ]
    make_prism_x("EM_LowerStep_R", lower_rib_yz, CX - 0.0185, CX - 0.0168, bevel_w=0.00045, segs=2, pid=PID_RECEIVER_STEEL)

    # 1B) SCULPTED MULTI-TIER UPPER RECEIVER SHELL (breaks monotonous straight box into 3 stepped aerospace zones!)
    # Lofted variable cross-section along Y:
    #   Rear telemetry pod (+0.074..+0.006) seamlessly hands off to EM_RearTrunnion_Sculpted ->
    #   Sharp 45-deg waisted shoulder step (+0.006..-0.022) ->
    #   Sculpted mid-ejection housing (-0.022..-0.178) ->
    #   Clean handoff into EM_MidBridge_Loft (-0.182)!
    upper_stations = [
        # (y,     half_w_bot, half_w_mid, half_w_top, z_bot,  z_shld, z_top)
        (-0.182,  0.0174,     0.0174,     0.0106,     0.0600, 0.0830, 0.0910),
        (-0.174,  0.0186,     0.0184,     0.0110,     0.0600, 0.0835, 0.0912),
        (-0.022,  0.0186,     0.0184,     0.0110,     0.0600, 0.0835, 0.0912),
        (-0.006,  0.0172,     0.0168,     0.0102,     0.0600, 0.0828, 0.0908),  # 45-deg architectural waist notch!
        ( 0.006,  0.0196,     0.0196,     0.0114,     0.0600, 0.0842, 0.0914),  # Rear OLED telemetry pod flare!
        ( 0.074,  0.0196,     0.0196,     0.0114,     0.0600, 0.0842, 0.0914),  # Exact flush join to RearTrunnion!
    ]
    dc_rings = []
    for yv, hwb, hwm, hwt, zb, zs, zt in upper_stations:
        dc_rings.append([
            (CX - hwb, yv, zb),
            (CX - hwm, yv, zs),
            (CX - hwt, yv, zt),
            (CX + hwt, yv, zt),
            (CX + hwm, yv, zs),
            (CX + hwb, yv, zb),
        ])
    dc = make_loft("EM_DustCover_Sculpted", dc_rings, True, True, bevel_w=0.00075, segs=2, pid=PID_DUST_COVER)

    # Carve DEEP sculpted angled ejection port window (-X right side, chamfered trapezoid matching concept!)
    ej_yz = [
        (-0.148, 0.0630),
        (-0.022, 0.0630),
        (-0.016, 0.0705),
        (-0.022, 0.0818),
        (-0.148, 0.0818),
        (-0.154, 0.0730),
    ]
    bool_cut(dc, make_prism_x("Cut_EjectionPort", ej_yz, CX - 0.026, CX - 0.0040, bevel_w=0.0, register=False))
    finalize_mesh(dc, True, 28.0, weighted_normals=True)
    set_part_id(dc, PID_DUST_COVER)

    # Dark deep interior ejection cavity backing + dual internal guide ledges
    make_box("EM_EjectCavity_Back", CX - 0.0066, CX - 0.0036, -0.155, -0.015, 0.0610, 0.0830, bevel_w=0.0, pid=PID_INNER_CAVITY)

    # Prominent 3D Sculpted Chamfered Ejection Port Perimeter Hood & Lower Rail Lip (breaks flat line!)
    hood_yz = [
        (-0.162, 0.0810), (-0.012, 0.0810), (-0.004, 0.0858),
        (-0.016, 0.0882), (-0.156, 0.0882), (-0.168, 0.0846),
    ]
    make_prism_x("EM_EjectHood_Top", hood_yz, CX - 0.0208, CX - 0.0125, bevel_w=0.00055, segs=2, pid=PID_COOLING_COLLAR)

    lip_yz = [
        (-0.160, 0.0588), (-0.014, 0.0588), (-0.008, 0.0632), (-0.154, 0.0632),
    ]
    make_prism_x("EM_EjectLip_Bot", lip_yz, CX - 0.0206, CX - 0.0140, bevel_w=0.00045, segs=2, pid=PID_COOLING_COLLAR)

    # Rear & front angled vertical buttress bridges flanking the ejection port (exact concept stepping!)
    butt_rear_yz = [(-0.022, 0.0585), (-0.006, 0.0585), (-0.002, 0.0865), (-0.018, 0.0865)]
    make_prism_x("EM_EjectButtress_Rear", butt_rear_yz, CX - 0.0210, CX - 0.0162, bevel_w=0.0005, segs=2, pid=PID_COOLING_COLLAR)
    butt_front_yz = [(-0.170, 0.0585), (-0.150, 0.0585), (-0.146, 0.0865), (-0.166, 0.0865)]
    make_prism_x("EM_EjectButtress_Front", butt_front_yz, CX - 0.0210, CX - 0.0162, bevel_w=0.0005, segs=2, pid=PID_COOLING_COLLAR)

    # 1C) SCULPTED STEPPED CNC SIDE ARMOR CHEEK + STANDARDIZED 32-DEG STADIUM COOLING LOUVERS (RIGHT & LEFT!)
    # Concept-matched dogleg armor frame wrapping under OLED pod, stepping down around louver bay, rising to front coupler!
    cheek_r_yz = [
        (-0.178, 0.0440),
        (-0.106, 0.0440),
        (-0.094, 0.0398),   # Stepped downward contour under louver pocket!
        (-0.018, 0.0398),
        ( 0.004, 0.0480),   # Bold 45-deg angular climb beneath OLED pod!
        ( 0.076, 0.0480),
        ( 0.082, 0.0585),   # Clean tapered handoff before rear stock trunnion & QD socket!
        ( 0.076, 0.0845),
        ( 0.008, 0.0855),
        (-0.006, 0.0605),
        (-0.182, 0.0605),
    ]
    cheek_r = make_prism_x("EM_ArmorCheek_R", cheek_r_yz, CX - 0.0204, CX - 0.0162, bevel_w=0.0006, segs=2, pid=PID_DUST_COVER)

    # Step 1: Mill a crisp chamfered recessed CNC louver pocket on Right cheek!
    pocket_r_yz = [
        (-0.098, 0.0430), (-0.024, 0.0430), (-0.016, 0.0578), (-0.090, 0.0578),
    ]
    bool_cut(cheek_r, make_prism_x("Cut_LouverPocketR", pocket_r_yz, CX - 0.0215, CX - 0.0188, bevel_w=0.0, register=False))

    # Step 2: Cut 5 HARD-SURFACE OBLIQUE RECTANGULAR COOLING LOUVERS inside the recessed pocket!
    # Crisp parallel straight walls + micro 0.45mm corner chamfers (exact concept hard-surface treatment!)
    for k in range(5):
        yc = -0.074 + k * 0.0076
        rect_yz = slanted_rect_yz(yc, 0.0504, length=0.0124, width=0.0031, tilt_deg=58.0, corner=0.00045)
        bool_cut(cheek_r, make_prism_x(f"Cut_StdLouverR_{k}", rect_yz, CX - 0.0225, CX - 0.0155, bevel_w=0.0, register=False))

    # Also cut crisp forward recess accent slot under front ejection port (breaks flat horizontal expanse!)
    fwd_slot_yz = [(-0.166, 0.0468), (-0.114, 0.0468), (-0.110, 0.0542), (-0.162, 0.0542)]
    bool_cut(cheek_r, make_prism_x("Cut_FwdPocketR", fwd_slot_yz, CX - 0.0215, CX - 0.0188, bevel_w=0.0, register=False))
    finalize_mesh(cheek_r, True, 40.0)
    set_part_id(cheek_r, PID_DUST_COVER)

    # Deep dark recessed backing + subtle recessed dark steel vane behind Right louvers (sits 3.2mm deep inside carved Receiver Core!)
    make_box("EM_LouverBack_R", CX - 0.0148, CX - 0.0132, -0.096, -0.021, 0.0415, 0.0590, bevel_w=0.0, pid=PID_INNER_CAVITY)
    make_box("EM_LouverFin_R",  CX - 0.0160, CX - 0.0150, -0.088, -0.032, 0.0499, 0.0509, bevel_w=0.0, pid=PID_RECEIVER_STEEL)

    # Raised chamfered louver-bay border frame rib (catches bright metallic specular along the recessed louver bay!)
    make_box("EM_LouverRimTop_R", CX - 0.0209, CX - 0.0190, -0.096, -0.020, 0.0574, 0.0596, bevel_w=0.0003, pid=PID_COOLING_COLLAR)

    # Flush recessed cyan busbar hairline right under the ejection-port lip (subtle, high-tech, zero bloat!)
    make_box("EM_BusbarGlow_R", CX - 0.0202, CX - 0.0188, -0.146, -0.026, 0.0604, 0.0616, bevel_w=0.0001, slot=SLOT_EMISSIVE, pid=PID_EM_CYAN_SEAM)

    # Symmetrical Sculpted Left (+X) Stepped CNC Cheek + Matching 5 Standardized 32-deg Stadium Cooling Louvers!
    cheek_l_yz = [
        (-0.178, 0.0475),
        ( 0.076, 0.0475),
        ( 0.082, 0.0585),
        ( 0.076, 0.0845),
        ( 0.006, 0.0855),
        (-0.008, 0.0810),
        (-0.024, 0.0855),
        (-0.182, 0.0855),
    ]
    cheek_l = make_prism_x("EM_ArmorCheek_L", cheek_l_yz, CX + 0.0162, CX + 0.0202, bevel_w=0.0006, segs=2, pid=PID_DUST_COVER)
    # Recessed upper & lower CNC pockets on Left side (eliminates flat slab look on Left side too!)
    pocket_l_yz = [(-0.098, 0.0505), (-0.024, 0.0505), (-0.016, 0.0655), (-0.090, 0.0655)]
    bool_cut(cheek_l, make_prism_x("Cut_LouverPocketL", pocket_l_yz, CX + 0.0186, CX + 0.0215, bevel_w=0.0, register=False))
    upper_ch_l_yz = [(-0.168, 0.0705), (-0.028, 0.0705), (-0.020, 0.0795), (-0.160, 0.0795)]
    bool_cut(cheek_l, make_prism_x("Cut_UpperChannelL", upper_ch_l_yz, CX + 0.0184, CX + 0.0215, bevel_w=0.0, register=False))
    for k in range(5):
        yc = -0.074 + k * 0.0076
        rect_yz = slanted_rect_yz(yc, 0.0580, length=0.0124, width=0.0031, tilt_deg=58.0, corner=0.00045)
        bool_cut(cheek_l, make_prism_x(f"Cut_StdLouverL_{k}", rect_yz, CX + 0.0155, CX + 0.0225, bevel_w=0.0, register=False))
    finalize_mesh(cheek_l, True, 40.0)
    set_part_id(cheek_l, PID_DUST_COVER)
    make_box("EM_LouverBack_L", CX + 0.0132, CX + 0.0148, -0.096, -0.021, 0.0490, 0.0665, bevel_w=0.0, pid=PID_INNER_CAVITY)
    make_box("EM_LouverFin_L",  CX + 0.0150, CX + 0.0160, -0.088, -0.032, 0.0575, 0.0585, bevel_w=0.0, pid=PID_RECEIVER_STEEL)
    # Left side matching subtle cyan waveguide bar inside upper milled channel
    make_box("EM_LeftWaveguide", CX + 0.0178, CX + 0.0190, -0.156, -0.032, 0.0742, 0.0758, bevel_w=0.0001, slot=SLOT_EMISSIVE, pid=PID_EM_CYAN_SEAM)

    # 1D) REAR TELEMETRY POD: CHAMFERED OLED BEZEL + 4 CORNER TORX SCREWS + DIAGONAL 3 AMBER LEDs!
    # Outer proud beveled aluminum bezel frame (+2.2 mm proud, 45-deg chamfered inner window!)
    bezel_yz = [
        (OLED_Y0 - 0.0040, OLED_Z0 - 0.0034),
        (OLED_Y1 + 0.0040, OLED_Z0 - 0.0034),
        (OLED_Y1 + 0.0040, OLED_Z1 + 0.0034),
        (OLED_Y0 - 0.0040, OLED_Z1 + 0.0034),
    ]
    oled_bezel = make_prism_x("EM_OLED_Bezel_R", bezel_yz, CX - 0.0222, CX - 0.0170, bevel_w=0.0006, segs=2, pid=PID_COOLING_COLLAR)
    # Stepped chamfered inner screen aperture (outer bevel step + deep screen cavity)
    bool_cut(oled_bezel, make_box("Cut_OLEDInner", CX - 0.0235, CX - 0.0198, OLED_Y0, OLED_Y1, OLED_Z0, OLED_Z1, bevel_w=0.0, register=False))
    finalize_mesh(oled_bezel, True, 40.0)
    set_part_id(oled_bezel, PID_COOLING_COLLAR)

    # 4 crisp corner micro-torx screws around OLED bezel (exact concept macro detail!)
    for sy in (OLED_Y0 - 0.0020, OLED_Y1 + 0.0020):
        for sz in (OLED_Z0 - 0.0017, OLED_Z1 + 0.0017):
            make_micro_screw(f"EM_OLEDScrew_{sy:.3f}_{sz:.3f}", (CX - 0.0220, sy, sz), (-1, 0, 0), r=0.00095, h=0.00045)

    # Deeply recessed planar OLED Telemetry Screen (strictly below Z=9.95 cm Picatinny -> 0% ADS obstruction!)
    oled_panel = make_box("EM_OLED_Screen_R", CX - 0.0205, CX - 0.0196, OLED_Y0 + 0.0004, OLED_Y1 - 0.0004, OLED_Z0 + 0.0004, OLED_Z1 - 0.0004, bevel_w=0.0, slot=SLOT_EMISSIVE, pid=PID_EM_OLED_SCREEN)
    oled_panel["is_oled"] = True

    # 3 Diagonally Stepped Warm-Amber Circular LEDs following the rear armor angle + counterbored steel bezels!
    led_coords = [(0.0725, 0.0815), (0.0702, 0.0754), (0.0678, 0.0693)]
    for idx, (ly, lz) in enumerate(led_coords):
        make_cyl(f"EM_LED_Housing_{idx}", (CX - 0.0216, ly, lz), (CX - 0.0184, ly, lz), 0.0021, 0.0023, 16, bevel_w=0.00022, pid=PID_COOLING_COLLAR)
        make_cyl(f"EM_LED_Amber_{idx}",   (CX - 0.0218, ly, lz), (CX - 0.0206, ly, lz), 0.00125, 0.00125, 14, bevel_w=0.0, slot=SLOT_EMISSIVE, pid=PID_EM_AMBER_LED)
    # Recessed micro-bolt right below the 3 amber LEDs (exact concept detail!)
    make_counterbored_hex_bolt("EM_LED_LowerPin", (CX - 0.0203, 0.0758, 0.0635), (-1, 0, 0), boss_r=0.0023, bolt_r=0.0013, boss_h=0.0007)

    # Rear aerodynamic sloped capacitor indicator (flush inset along sloped upper spine of RearTrunnion!)
    make_box("EM_RearCap_LED", CX - 0.0048, CX + 0.0048, 0.100, 0.110, 0.0830, 0.0855, bevel_w=0.00015, slot=SLOT_EMISSIVE, pid=PID_EM_CYAN_SEAM)

    # 1E) V2.3 SCULPTED MULTI-STATION ORGANIC LOFT MID-BRIDGE (replaces stiff rectangular brick!
    #     Smoothly morphs sculpted receiver cross-section into the narrow-top / wide-bottom carbon shroud!)
    bridge_stations = [
        # (y,      hwb,    hww,    hwt,    zb,     zcb,    zsh,    zt)
        (-0.172,  0.0148, 0.0196, 0.0110, 0.0235, 0.0385, 0.0620, 0.0910),  # Flush feather into sculpted receiver
        (-0.181,  0.0132, 0.0208, 0.0112, 0.0278, 0.0390, 0.0622, 0.0912),  # Beveled front-receiver trunnion flare
        (-0.189,  0.0118, 0.0198, 0.0108, 0.0302, 0.0394, 0.0623, 0.0908),  # Machined CNC coupling waist groove!
        (-0.196,  0.0113, 0.0221, 0.0108, 0.0308, 0.0395, 0.0625, 0.0908),  # Swept mating collar matching shroud slope
        (-0.205,  0.0108, 0.0226, 0.0106, 0.0308, 0.0395, 0.0625, 0.0908),  # 1:1 exact flush trapezoidal shroud section!
        (-0.213,  0.0102, 0.0216, 0.0102, 0.0316, 0.0402, 0.0625, 0.0905),  # Tucked cleanly inside carbon shroud lip!
    ]
    br_rings = []
    for yv, hwb, hww, hwt, zb, zcb, zsh, zt in bridge_stations:
        br_rings.append([
            (CX - hwb, yv, zb),
            (CX - hww, yv, zcb),
            (CX - hww, yv, zsh),
            (CX - hwt, yv, zt),
            (CX + hwt, yv, zt),
            (CX + hww, yv, zsh),
            (CX + hww, yv, zcb),
            (CX + hwb, yv, zb),
        ])
    make_loft("EM_MidBridge_Loft", br_rings, True, True, bevel_w=0.00055, segs=2, pid=PID_DUST_COVER)
    # Sleek 45-deg ramped dark top rail coupling clamps bridging Receiver & Handguard Picatinny spines!
    clamp_yz = [(-0.203, 0.0906), (-0.181, 0.0906), (-0.185, 0.0968), (-0.199, 0.0968)]
    for s_nm, sx0, sx1 in [("R", CX - 0.0124, CX - 0.0090), ("L", CX + 0.0090, CX + 0.0124)]:
        make_prism_x(f"EM_BridgeTopClamp_{s_nm}", clamp_yz, sx0, sx1, bevel_w=0.00035, segs=2, pid=PID_PICATINNY_RAIL)
        make_micro_screw(f"EM_BridgeClampBolt_{s_nm}", (sx0 if s_nm == "R" else sx1, -0.1920, 0.0942), (-1 if s_nm == "R" else 1, 0, 0), r=0.0012, h=0.00045)

    # 1F) TWO-SECTION TOP MIL-STD-1913 PICATINNY RAIL (Z = 0.09950 m EXACT!) + RECESSED CYAN ENERGY WAVEGUIDE!
    # Receiver Rail Section (-0.182 .. +0.036) + Forward Handguard Rail Section (-0.468 .. -0.204)
    rail_base_xz = [
        (CX - 0.0094, 0.0890),
        (CX - 0.0112, 0.0928),
        (CX - 0.0112, 0.0956),
        (CX + 0.0112, 0.0956),
        (CX + 0.0112, 0.0928),
        (CX + 0.0094, 0.0890),
    ]
    make_prism_y("EM_Picatinny_Base_Rec", rail_base_xz, -0.182, 0.036, bevel_w=0.00035, segs=1, pid=PID_PICATINNY_RAIL)
    make_prism_y("EM_Picatinny_Base_HG",  rail_base_xz, -0.468, -0.202, bevel_w=0.00035, segs=1, pid=PID_PICATINNY_RAIL)

    # Deep V-channel backing + Razor-crisp recessed cyan energy waveguide under BOTH sides of Receiver Top Rail!
    for side_s, sx0, sx1, bx0, bx1 in [
        ("R", CX - 0.0124, CX - 0.0108, CX - 0.0116, CX - 0.0096),
        ("L", CX + 0.0108, CX + 0.0124, CX + 0.0096, CX + 0.0116),
    ]:
        make_box(f"EM_TopWaveguideSlot_{side_s}", bx0, bx1, -0.184, 0.068, 0.0898, 0.0936, bevel_w=0.0, pid=PID_INNER_CAVITY)
        make_box(f"EM_TopRail_CyanSeam_{side_s}", sx0, sx1, -0.182, 0.066, 0.0912, 0.0927, bevel_w=0.0001, slot=SLOT_EMISSIVE, pid=PID_EM_CYAN_SEAM)

    # Crisp MIL-STD-1913 cross lugs across Receiver & Handguard (skipping mid-bridge clamp -0.202..-0.182 for crisp silhouette break!)
    lug_prof = [
        (CX - 0.0086, 0.0942),
        (CX - 0.0106, 0.0968),
        (CX - 0.0094, RAIL_TOP_Z),
        (CX + 0.0094, RAIL_TOP_Z),
        (CX + 0.0106, 0.0968),
        (CX + 0.0086, 0.0942),
    ]
    t_verts, t_faces = [], []
    n_p = len(lug_prof)
    for idx in range(51):
        yc = -0.464 + idx * 0.0100
        if yc > 0.031:
            break
        if -0.203 < yc < -0.181:  # Clean architectural rail split at mid-bridge clamp!
            continue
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
    rail_teeth = make_obj("EM_Picatinny_Teeth", t_verts, t_faces)
    apply_bevel(rail_teeth, 0.00032, 1, 35.0)
    register_part(rail_teeth, SLOT_BODY, "WPN_root", PID_PICATINNY_RAIL)

    # 1G) Exact V2.2 Slim Low-Profile Rear Sight Saddle & Rounded 1.8mm Pivot Lugs (100% V2.2 ADS Z=11.104cm Parity!)
    rs_base_xz = [
        (CX - 0.0104, 0.0890),
        (CX - 0.0100, 0.0958),
        (CX - 0.0068, 0.1008),
        (CX + 0.0068, 0.1008),
        (CX + 0.0100, 0.0958),
        (CX + 0.0104, 0.0890),
    ]
    make_prism_y("EM_RearSight_Base", rs_base_xz, 0.0355, 0.0665, bevel_w=0.00055, segs=2, pid=PID_FRONT_SIGHT_BASE)
    lug_yz = [
        (REAR_SIGHT_Y - 0.0042, 0.0995),
        (REAR_SIGHT_Y + 0.0042, 0.0995),
        (REAR_SIGHT_Y + 0.0024, REAR_SIGHT_Z + 0.0005),
        (REAR_SIGHT_Y + 0.0015, REAR_SIGHT_Z + 0.0019),
        (REAR_SIGHT_Y,          REAR_SIGHT_Z + 0.0021),
        (REAR_SIGHT_Y - 0.0015, REAR_SIGHT_Z + 0.0019),
        (REAR_SIGHT_Y - 0.0024, REAR_SIGHT_Z + 0.0005),
    ]
    for sx0, sx1, nm in [(CX - 0.0064, CX - 0.0046, "R"), (CX + 0.0046, CX + 0.0064, "L")]:
        make_prism_x(f"EM_RearSight_Ear_{nm}", lug_yz, sx0, sx1, bevel_w=0.00032, segs=2, pid=PID_FRONT_SIGHT_BASE)
    make_cyl("EM_RearSight_HingePin", (CX - 0.0069, REAR_SIGHT_Y, REAR_SIGHT_Z), (CX + 0.0069, REAR_SIGHT_Y, REAR_SIGHT_Z), 0.0014, 0.0014, 16, bevel_w=0.00018, pid=PID_RIVETS_PINS)

    # 1H) Left-Side Classic 6P68 Dovetail Side Mount Rail (keeps PSO-1 compatibility!)
    dt_xz = [(CX + 0.0168, 0.0320), (CX + 0.0204, 0.0342), (CX + 0.0204, 0.0432), (CX + 0.0168, 0.0454)]
    make_prism_y("EM_Dovetail_Left", dt_xz, -0.072, 0.036, bevel_w=0.00035, segs=1, pid=PID_PICATINNY_RAIL)

    # 1I) Prominent Machined Counterbored Structural Pivot Bosses & Hex Fasteners (Concept-Matched!)
    # Bold circular counterbored bosses at key structural junctions
    boss_pts_r = [
        ( 0.068, 0.056),   # Rear pod lower-rear pivot boss (exact concept!)
        (-0.002, 0.054),   # Mid-receiver cheek anchor boss
        (-0.175, 0.052),   # Front trunnion anchor boss
        (-0.026, 0.032),   # Lower-receiver trigger axis pin
        (-0.072, 0.032),   # Lower-receiver magwell rear pin
    ]
    for i, (by, bz) in enumerate(boss_pts_r):
        sx = CX - 0.0204 if bz >= 0.046 else CX - 0.0172
        make_counterbored_hex_bolt(f"EM_BossR_{i}", (sx, by, bz), (-1, 0, 0), boss_r=0.0028, bolt_r=0.0017, boss_h=0.00085)
    boss_pts_l = [
        ( 0.068, 0.056),
        (-0.002, 0.054),
        (-0.175, 0.052),
        (-0.140, 0.034),
    ]
    for i, (by, bz) in enumerate(boss_pts_l):
        sx = CX + 0.0202 if bz >= 0.048 else CX + 0.0172
        make_counterbored_hex_bolt(f"EM_BossL_{i}", (sx, by, bz), (1, 0, 0), boss_r=0.0028, bolt_r=0.0017, boss_h=0.00085)

    # 1J) V2.3 SCULPTED AERODYNAMIC REAR STOCK TRUNNION TRANSITION + TWIN ROD-GUIDE SLEEVES!
    # Pure quad-loft topology with Weighted Normals (ZERO boolean n-gon starburst streaks on tapered flanks!)
    rear_tr_stations = [
        # (y,     hwb,    hwm,    hwt,    z_bot,  z_low,  z_shld, z_top)
        (0.072, 0.0168, 0.0196, 0.0114, 0.0195, 0.0310, 0.0842, 0.0914),  # Exact flush blend from rear OLED pod
        (0.083, 0.0156, 0.0188, 0.0108, 0.0242, 0.0350, 0.0812, 0.0888),  # Swept aerodynamic shoulder curve
        (0.095, 0.0138, 0.0170, 0.0102, 0.0298, 0.0385, 0.0788, 0.0858),  # Tapered flank carrying proud CNC QD boss
        (0.107, 0.0118, 0.0142, 0.0094, 0.0332, 0.0405, 0.0772, 0.0836),  # Precision collar wrap around stock base
        (0.117, 0.0100, 0.0114, 0.0086, 0.0340, 0.0410, 0.0764, 0.0828),  # Tight octagonal chamfer hugging stock mount
        (0.123, 0.0092, 0.0102, 0.0082, 0.0344, 0.0412, 0.0760, 0.0824),  # Flush crown over Z=[0.0349..0.0816] stock collar!
    ]
    tr_rings = []
    for yv, hwb, hwm, hwt, zb, zl, zs, zt in rear_tr_stations:
        tr_rings.append([
            (CX - hwb, yv, zb),
            (CX - hwm, yv, zl),
            (CX - hwm, yv, zs),
            (CX - hwt, yv, zt),
            (CX + hwt, yv, zt),
            (CX + hwm, yv, zs),
            (CX + hwm, yv, zl),
            (CX + hwb, yv, zb),
        ])
    make_loft("EM_RearTrunnion_Sculpted", tr_rings, True, True, bevel_w=0.00055, segs=2, pid=PID_DUST_COVER, split_angle=22.0)

    # Clean non-boolean proud machined QD sling socket collars + deeply recessed pitch-black cup (100% artifact-free flank shading!)
    for s_nm, x_out, x_in, x_cup in [
        ("R", CX - 0.0184, CX - 0.0150, CX - 0.0170),
        ("L", CX + 0.0184, CX + 0.0150, CX + 0.0170),
    ]:
        qd_ring = make_cyl_raw(f"EM_QD_Ring_{s_nm}", (x_out, 0.095, 0.058), (x_in, 0.095, 0.058), 0.0061, 0.0066, 20, True)
        bool_cut(qd_ring, make_cyl_raw(f"Cut_QDHole_{s_nm}", (x_out + (-0.002 if s_nm == "R" else 0.002), 0.095, 0.058), (x_in, 0.095, 0.058), 0.0040, 0.0040, 20, True))
        apply_bevel(qd_ring, 0.00025, 1, 35.0)
        finalize_mesh(qd_ring, True, 35.0, weighted_normals=True)
        register_part(qd_ring, SLOT_BODY, "WPN_root", PID_RIVETS_PINS)
        make_cyl(f"EM_QD_Back_{s_nm}", (x_cup, 0.095, 0.058), (x_in, 0.095, 0.058), 0.0039, 0.0039, 16, bevel_w=0.0, pid=PID_INNER_CAVITY)

    # Twin sculpted chamfered CNC cylindrical stock-rod guide sleeves sheathing the twin telescoping stock rods (Z=0.0730 & 0.0435)!
    for idx_r, rz in enumerate((0.0730, 0.0435)):
        make_cyl(f"EM_StockRodSleeve_{idx_r}", (CX, 0.120, rz), (CX, 0.136, rz), 0.0086, 0.0070, 22, bevel_w=0.00035, pid=PID_COOLING_COLLAR)
        make_cyl(f"EM_StockRodLip_{idx_r}",    (CX, 0.135, rz), (CX, 0.141, rz), 0.0068, 0.0061, 20, bevel_w=0.00025, pid=PID_RIVETS_PINS)


def build_em_controls_and_bolt():
    """2. Multi-Ring Segmented EM Linear-Actuator Bolt + Sculpted Hourglass Cobalt Charging Handle (WPN_bolt) + Rounded Trigger."""
    # 2A) Sleeker Precision Segmented EM Linear-Actuator Bolt Assembly (bound strictly to WPN_bolt!)
    # Slimmer inner steel/plasma core (r=4.6mm) with crisp machined dark titanium actuator rings matching concept proportions!
    make_cyl("EM_BoltCore_Steel", (CX - 0.0098, -0.146, 0.0725), (CX - 0.0098, -0.022, 0.0725), 0.0056, 0.0056, 22, bevel_w=0.00025, bone="WPN_bolt", pid=PID_BOLT_STEEL)
    for idx, (ya, yb, r_glow) in enumerate([
        (-0.136, -0.116, 0.0044),
        (-0.106, -0.088, 0.0047),
        (-0.076, -0.056, 0.0047),
        (-0.048, -0.028, 0.0043),
    ]):
        make_cyl(f"EM_BoltGlowSeg_{idx}", (CX - 0.0118, ya, 0.0725), (CX - 0.0118, yb, 0.0725), r_glow, r_glow, 20, bevel_w=0.00012, slot=SLOT_EMISSIVE, bone="WPN_bolt", pid=PID_EM_CYAN_RAIL)
    for idx, (yc, hw, r_col, pid_c) in enumerate([
        (-0.140, 0.0042, 0.0066, PID_RECEIVER_STEEL),
        (-0.111, 0.0048, 0.0070, PID_DUST_COVER),
        (-0.082, 0.0058, 0.0074, PID_BOLT_STEEL),
        (-0.079, 0.0014, 0.0078, PID_COOLING_COLLAR),
        (-0.052, 0.0042, 0.0068, PID_DUST_COVER),
        (-0.025, 0.0034, 0.0064, PID_RECEIVER_STEEL),
    ]):
        make_cyl(f"EM_BoltRing_{idx}", (CX - 0.0114, yc - hw, 0.0725), (CX - 0.0114, yc + hw, 0.0725), r_col, r_col, 22, bevel_w=0.00025, bone="WPN_bolt", pid=pid_c)

    # Sculpted Lathe-Turned Hourglass Anodized Cobalt-Blue Titanium Charging Handle (exact concept silhouette!)
    handle_profile = [
        (CX - 0.0130, 0.0048),  # Root mount into bolt carrier
        (CX - 0.0190, 0.0044),  # Machined stem
        (CX - 0.0215, 0.0058),  # Inner flange step
        (CX - 0.0245, 0.0062),  # Inner flared shoulder
        (CX - 0.0295, 0.0050),  # Concave hourglass ergonomic grip waist!
        (CX - 0.0345, 0.0064),  # Outer flared tactile bell!
        (CX - 0.0378, 0.0064),  # Outer rim land
        (CX - 0.0388, 0.0054),  # Chamfered nose lip
    ]
    make_lathe_x("EM_ChargeHandle_Cobalt", handle_profile, -0.135, 0.0725, segs=24, bone="WPN_bolt", pid=PID_EM_COBALT)
    # Recessed darkened hollow bore on outer tip of charging handle (exact concept macro detail!)
    make_cyl("EM_ChargeTip_Bore", (CX - 0.0391, -0.135, 0.0725), (CX - 0.0368, -0.135, 0.0725), 0.0034, 0.0034, 18, bevel_w=0.00012, bone="WPN_bolt", pid=PID_INNER_CAVITY)

    # 2B) Ambidextrous 6P68 Selector (S / 1 / 30)
    make_cyl("EM_SelBoss_R", (CX - 0.0215, 0.030, 0.036), (CX - 0.0165, 0.030, 0.036), 0.0062, 0.0068, 20, bevel_w=0.00035, pid=PID_CONTROLS)
    make_cyl("EM_SelBoss_L", (CX + 0.0165, 0.030, 0.036), (CX + 0.0210, 0.030, 0.036), 0.0058, 0.0064, 20, bevel_w=0.00035, pid=PID_CONTROLS)
    lever_yz = [(0.028, 0.039), (0.049, 0.033), (0.051, 0.028), (0.047, 0.026), (0.027, 0.033)]
    make_prism_x("EM_SelLever_R", lever_yz, CX - 0.0242, CX - 0.0195, bevel_w=0.00035, segs=2, pid=PID_CONTROLS)
    make_prism_x("EM_SelLever_L", lever_yz, CX + 0.0195, CX + 0.0238, bevel_w=0.00035, segs=2, pid=PID_CONTROLS)

    # 2C) Smooth Rounded V2.0 Forged Trigger (WPN_Trigger) & 48-seg Rounded Trigger Guard (V2.3 exact clearance with flared magwell & grip tang!)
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
        p_prev = tg_pts[max(0, k - 1)]
        p_next = tg_pts[min(len(tg_pts) - 1, k + 1)]
        dy, dz = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        ln = math.hypot(dy, dz) + 1e-9
        ny, nz = dz / ln, -dy / ln
        outer_pts.append((py + ny * half_t, pz + nz * half_t))
        inner_pts.append((py - ny * half_t, pz - nz * half_t))
    make_prism_x("EM_TriggerGuard", outer_pts + list(reversed(inner_pts)), CX - 0.0046, CX + 0.0046, bevel_w=0.00038, segs=2, pid=PID_CONTROLS)

    f_pts = [eval_cubic_bezier((-0.009, 0.0140), (-0.010, 0.0020), (-0.014, -0.0095), (-0.022, -0.0175), i / 20) for i in range(21)]
    b_pts = [eval_cubic_bezier((-0.022, -0.0175), (-0.016, -0.0165), (-0.005, -0.0050), (-0.001, 0.0140), i / 20) for i in range(1, 21)]
    make_prism_x("EM_TriggerBlade", f_pts + b_pts, CX - 0.0026, CX + 0.0026, bevel_w=0.00035, segs=2, bone="WPN_Trigger", pid=PID_CONTROLS)

    # Ergonomic swept paddle magazine catch nestled cleanly directly behind the sculpted magwell rear lip (-0.0628..-0.0545, zero mag collision!)
    mc_yz = [(-0.0635, 0.0145), (-0.0550, 0.0145), (-0.0535, -0.0125), (-0.0590, -0.0145), (-0.0620, 0.0015)]
    make_prism_x("EM_MagCatch", mc_yz, CX - 0.0052, CX + 0.0052, bevel_w=0.0004, segs=2, pid=PID_CONTROLS)


def build_em_carbon_shroud_and_coils():
    """3. Concept-Matched Sculpted Two-Tier Carbon-Fiber EM Accelerator Shroud:
       - 45-deg forward-raked diagonal titanium armor strut & mid-shroud clamp bridge
       - Rear-mid horizontal glowing cyan Lorentz accelerator chamber + standardized 32-deg shoulder cooling gills
       - Front open-shoulder wound bare-copper induction coil bays (Metallic=0.94 copper slot!)
       - Standardized beveled M-LOK lower slots + bolted 6-slot side Picatinny micro-rails
       - 100% untouched factory V2.0 5-slot cylindrical flash hider & exact FrontSight gas block!
    """
    # 3A) Inner Heavy Barrel + Electromagnetic Lorentz Guide Core
    make_cyl("EM_Barrel_Core", (CX, -0.506, BARREL_Z), (CX, -0.192, BARREL_Z), 0.0074, 0.0092, 26, bevel_w=0.0003, pid=PID_BARREL_GAS)
    make_cyl("EM_Barrel_MuzzleShoulder", (CX, MUZZLE_Y, BARREL_Z), (CX, -0.503, BARREL_Z), 0.0098, 0.0094, 26, bevel_w=0.00035, pid=PID_COOLING_COLLAR)
    make_cyl("EM_Upper_CoreTube", (CX, -0.486, GAS_Z), (CX, -0.193, GAS_Z), 0.0066, 0.0066, 24, bevel_w=0.0002, pid=PID_INNER_CAVITY)
    make_cyl("EM_GasRegulator_Plug", (CX, -0.5025, GAS_Z), (CX, -0.492, GAS_Z), 0.0064, 0.0072, 22, bevel_w=0.00035, pid=PID_COOLING_COLLAR)

    # 3B) Exact Original-Proportion V2.0 Front Sight Gas Block (exact FrontSight hinge Z=9.35 cm!)
    make_cyl("EM_FSB_BarrelClamp", (CX, -0.500, BARREL_Z), (CX, -0.481, BARREL_Z), 0.0096, 0.0096, 26, bevel_w=0.0004, pid=PID_FRONT_SIGHT_BASE)
    fsb_web_yz = [(-0.499, 0.0565), (-0.480, 0.0565), (-0.483, 0.0860), (-0.484, 0.0935), (-0.499, 0.0935), (-0.500, 0.0840)]
    make_prism_x("EM_FrontSight_GasBlock", fsb_web_yz, CX - 0.0080, CX + 0.0080, bevel_w=0.0006, segs=2, pid=PID_FRONT_SIGHT_BASE)
    make_box("EM_FrontSight_BayoLug", CX - 0.0038, CX + 0.0038, -0.497, -0.485, 0.0375, 0.0465, bevel_w=0.00045, pid=PID_FRONT_SIGHT_BASE)
    for py, pz in [(-0.495, 0.0475), (-0.486, 0.0475), (FRONT_SIGHT_Y, FRONT_SIGHT_Z)]:
        make_cyl(f"EM_FSB_Pin_{py:.3f}", (CX - 0.0088, py, pz), (CX + 0.0088, py, pz), 0.0016, 0.0016, 14, bevel_w=0.0002, pid=PID_RIVETS_PINS)

    # 3C) MONOLITHIC TRAPEZOIDAL "NARROW-TOP / WIDE-BOTTOM" (上窄下宽) 2x2 CARBON-FIBER EM SHROUD (SLOT_HG!)
    # Exact Image-2 concept cross-section:
    #   - Narrow upper crown (half_w = 0.0106 m at Z = 0.0908 m, hugging the Picatinny spine!)
    #   - Bold continuous 48-deg outward-sloping upper facet descending from Z=0.0908 -> Z=0.0620 m (half_w 0.0106 -> 0.0226 m!)
    #     -> Both the rear Lorentz plasma chamber & front open copper coil windows sit DIRECTLY on this angled face!
    #   - Widest architectural horizontal shoulder crease at Z=0.0620 m (half_w = 0.0226 m!)
    #   - Clean vertical wide lower cheek (Z=0.0620 -> 0.0390 m, half_w = 0.0226 m) carrying hard-chamfered M-LOK slots & dark 5-slot micro-rail
    #   - Crisp 45-deg undercut belly tapering inward to narrow bottom Picatinny rail (half_w = 0.0105 m at Z=0.0308 m)
    #   - ZERO redundant protruding gray metal plates! All dividers are flush monolithic carbon-fiber ribs!
    shroud_stations = [
        # (y,     hw_belly, hw_wide, hw_top,  z_bot,  z_ch_b, z_shld, z_top)
        (-0.474,  0.0092,   0.0196,  0.0098,  0.0340, 0.0415, 0.0625, 0.0898),
        (-0.460,  0.0108,   0.0226,  0.0106,  0.0308, 0.0395, 0.0625, 0.0908),
        (-0.208,  0.0108,   0.0226,  0.0106,  0.0308, 0.0395, 0.0625, 0.0908),
        (-0.203,  0.0105,   0.0222,  0.0104,  0.0312, 0.0398, 0.0625, 0.0906),
    ]
    rings = []
    for yv, hwb, hww, hwt, zb, zcb, zsh, zt in shroud_stations:
        ring = [
            (CX - hwb, yv, zb),    # Narrow flat belly for bottom rail
            (CX - hww, yv, zcb),   # 45-deg undercut cheek bottom
            (CX - hww, yv, zsh),   # WIDEST crisp horizontal shoulder crease (上窄下宽!)
            (CX - hwt, yv, zt),    # Long 48-deg inward-sloping upper facet up to narrow crown!
            (CX + hwt, yv, zt),
            (CX + hww, yv, zsh),
            (CX + hww, yv, zcb),
            (CX + hwb, yv, zb),
        ]
        rings.append(ring)
    shroud = make_loft("EM_Carbon_Shroud", rings, True, True, bevel_w=0.00075, segs=2, slot=SLOT_HG, pid=PID_CARBON_SHROUD)

    # Hollow out interior channel following the trapezoidal envelope so internal rails & copper coils sit openly in deep 3D cavities!
    cav_xz = [
        (CX - 0.0110, 0.0410),
        (CX - 0.0168, 0.0470),
        (CX - 0.0168, 0.0620),
        (CX - 0.0085, 0.0865),
        (CX + 0.0085, 0.0865),
        (CX + 0.0168, 0.0620),
        (CX + 0.0168, 0.0470),
        (CX + 0.0110, 0.0410),
    ]
    bool_cut(shroud, make_prism_y("Cut_ShroudCav", cav_xz, -0.468, -0.198, bevel_w=0.0, register=False))

    # --- REAR-MID SLOPED UPPER FACET (Y = -0.214..-0.348): Hard-Edged Plasma Chamber + Serrated Upper Micro-Gills! ---
    # 1) Crisp hard-chamfered rectangular Lorentz plasma window sitting cleanly on the 48-deg sloped upper facet!
    ch_pts = [(-0.281 + u, 0.0708 + v) for u, v in chamfer_rect_2d(0.114, 0.0106, corner=0.0014)]
    for s_nm, x0, x1 in [("R", CX - 0.028, CX - 0.008), ("L", CX + 0.008, CX + 0.028)]:
        bool_cut(shroud, make_prism_x(f"Cut_PlasmaChamber_{s_nm}", ch_pts, x0, x1, bevel_w=0.0, register=False))

    # 2) Crisp hard-edged angled rectangular cooling gills milled along upper crown shoulder directly beneath Picatinny!
    for k in range(6):
        yc = -0.326 + k * 0.0170
        g_yz = slanted_rect_yz(yc, 0.0836, length=0.0108, width=0.0034, tilt_deg=58.0, corner=0.00045)
        for s_nm, x0, x1 in [("R", CX - 0.022, CX - 0.006), ("L", CX + 0.006, CX + 0.022)]:
            bool_cut(shroud, make_prism_x(f"Cut_ShldGill_{k}_{s_nm}", g_yz, x0, x1, bevel_w=0.0, register=False))

    # --- FRONT SLOPED UPPER FACET (Y = -0.362..-0.464): 2 Clean Monolithic Carbon Open Copper-Coil Windows (ZERO protruding gray straps!) ---
    front_coil_ys = [-0.392, -0.440]
    for idx, yc in enumerate(front_coil_ys):
        # Hard-edged chamfered-corner trapezoidal window opening directly onto the bare-copper toroidal coils!
        bay_pts = [(yc + u, 0.0758 + v) for u, v in chamfer_rect_2d(0.035, 0.0205, corner=0.0018)]
        for s_nm, x0, x1 in [("R", CX - 0.028, CX - 0.006), ("L", CX + 0.006, CX + 0.028)]:
            bool_cut(shroud, make_prism_x(f"Cut_CopperBay_{idx}_{s_nm}", bay_pts, x0, x1, bevel_w=0.0, register=False))

    # --- WIDE LOWER VERTICAL CHEEK (Z = 0.0395..0.0625): 2x2 Hard-Chamfered Rectangular M-LOK / Flux Slots (Exact Image 2!) ---
    for row_idx, rz in enumerate((0.0558, 0.0458)):
        for col_idx, yc in enumerate((-0.248, -0.312)):
            slot_pts = [(yc + u, rz + v) for u, v in chamfer_rect_2d(0.046, 0.0062, corner=0.0011)]
            for s_nm, x0, x1 in [("R", CX - 0.028, CX - 0.012), ("L", CX + 0.012, CX + 0.028)]:
                bool_cut(shroud, make_prism_x(f"Cut_MLok_{row_idx}_{col_idx}_{s_nm}", slot_pts, x0, x1, bevel_w=0.0, register=False))

    finalize_mesh(shroud, True, 40.0)
    set_part_id(shroud, PID_CARBON_SHROUD)

    # 3D) CLEAN DARK HARD-ANODIZED DETAILS ONLY (NO PROTRUDING GRAY METAL PLATES ANYWHERE!)
    # 1) Recessed flush micro-fasteners on the monolithic carbon sloped divider ribs (exact 48-deg surface normal, zero protruding blocks!)
    for s_nm, sx, nx in [("R", CX - 0.0191, -1), ("L", CX + 0.0191, 1)]:
        make_micro_screw(f"EM_CarbonPin_Rear_{s_nm}", (sx, -0.214, 0.0705), (nx * 0.92, 0, 0.39), r=0.0011, h=0.0004, slot=SLOT_HG)
        make_micro_screw(f"EM_CarbonPin_Mid_{s_nm}",  (sx, -0.354, 0.0705), (nx * 0.92, 0, 0.39), r=0.0011, h=0.0004, slot=SLOT_HG)

    # 2) Compact dark hard-anodized 5-slot Front-Lower Side Picatinny Micro-Rail (flush on wide lower cheek, exact Image 2!)
    for s_nm, sx0, sx1 in [("R", CX - 0.0246, CX - 0.0218), ("L", CX + 0.0218, CX + 0.0246)]:
        make_box(f"EM_SideRailBase_{s_nm}", sx0, sx1, -0.448, -0.376, 0.0455, 0.0568, bevel_w=0.00035, slot=SLOT_HG, pid=PID_PICATINNY_RAIL)
        # Rear compact hex mounting boss on micro-rail (exact Image 2 detail!)
        make_micro_screw(f"EM_SideRailBolt_{s_nm}", (sx0 - 0.0004 if s_nm == "R" else sx1 + 0.0004, -0.384, 0.0512), (-1 if s_nm == "R" else 1, 0, 0), r=0.0015, h=0.0005, slot=SLOT_HG)
        for k in range(5):
            yk = -0.440 + k * 0.0108
            make_box(f"EM_SideRailLug_{s_nm}_{k}", sx0 - (0.0011 if s_nm == "R" else 0.0), sx1 + (0.0011 if s_nm == "L" else 0.0), yk - 0.0025, yk + 0.0025, 0.0468, 0.0556, bevel_w=0.0002, slot=SLOT_HG, pid=PID_PICATINNY_RAIL)

    # 3) Bottom continuous low-profile foregrip Picatinny rail with crisp cross-lugs (Z = 0.0295..0.0322 -> 100% foregrip parity!)
    make_box("EM_UnderRail_Base", CX - 0.0086, CX + 0.0086, -0.448, -0.215, 0.0295, 0.0322, bevel_w=0.0003, slot=SLOT_HG, pid=PID_PICATINNY_RAIL)

    # 3E) EXPOSED WOUND BARE-COPPER SOLENOID COIL BAYS (Split to dedicated Metallic=0.94 M_A762_EMRail_Copper slot!)
    # Tightly wound bare-copper toroidal coils cleanly framed inside the 2 monolithic carbon windows (aligned inside trapezoidal envelope!)
    for b_idx, yc in enumerate(front_coil_ys):
        for t_idx in range(6):
            yt = yc - 0.0145 + t_idx * 0.0058
            make_torus_y(f"EM_FrontCopperCoil_{b_idx}_{t_idx}", (CX, yt, GAS_Z - 0.0040), major_r=0.0114, minor_r=0.0023, maj_segs=26, min_segs=10, slot=SLOT_HG, pid=PID_EM_COPPER)
    # Subtle rear coils glimpsed behind the 6 upper shoulder cooling gills
    for b_idx, yc in enumerate((-0.256, -0.308)):
        for t_idx in range(4):
            yt = yc - 0.0105 + t_idx * 0.0070
            make_torus_y(f"EM_RearCopperCoil_{b_idx}_{t_idx}", (CX, yt, GAS_Z - 0.0022), major_r=0.0094, minor_r=0.0019, maj_segs=22, min_segs=8, slot=SLOT_HG, pid=PID_EM_COPPER)

    # 3F) INTERNAL GLOWING CYAN LORENTZ ACCELERATOR CHAMBER & DUAL LOWER SUB-RAILS!
    for s_nm, sx_sign in [("R", -1.0), ("L", 1.0)]:
        # Main glowing cyan Lorentz plasma core rail centered cleanly behind the sloped horizontal chamber window!
        make_cyl(f"EM_MainLorentzCore_{s_nm}", (CX + sx_sign * 0.0118, -0.340, 0.0708), (CX + sx_sign * 0.0118, -0.222, 0.0708), 0.0031, 0.0031, 16, bevel_w=0.0, slot=SLOT_EMISSIVE, pid=PID_EM_CYAN_RAIL)
        # Forward electric core glowing cleanly through the center of the bare-copper solenoid windings!
        make_cyl(f"EM_FrontCoilCore_{s_nm}", (CX + sx_sign * 0.0078, -0.460, GAS_Z - 0.0040), (CX + sx_sign * 0.0078, -0.368, GAS_Z - 0.0040), 0.0027, 0.0027, 14, bevel_w=0.0, slot=SLOT_EMISSIVE, pid=PID_EM_CYAN_RAIL)
        # Twin stacked lower flux guide rails peeking through the 2x2 hard-chamfered M-LOK cutouts!
        for r_i, rz in enumerate((0.0558, 0.0458)):
            make_cyl(f"EM_LowerLorentzRail_{s_nm}_{r_i}", (CX + sx_sign * 0.0145, -0.344, rz),
                     (CX + sx_sign * 0.0145, -0.218, rz), 0.0019, 0.0019, 12, bevel_w=0.0, slot=SLOT_EMISSIVE, pid=PID_EM_CYAN_RAIL)


print("BUILDING A762 LEGENDARY EM-RAIL V2 SCULPTED CNC GEOMETRY (ZERO WIRES)...", flush=True)
build_em_receiver_and_armor()
build_em_controls_and_bolt()
build_em_carbon_shroud_and_coils()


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


def assign_emissive_uvs(em_objs):
    for ob in em_objs:
        me = ob.data
        if not me.uv_layers:
            me.uv_layers.new(name="UV0")
        uv_layer = me.uv_layers[0].data
        pid_attr = me.attributes["part_id"].data
        y0, y1 = OLED_Y0 + 0.0004, OLED_Y1 - 0.0004
        z0, z1 = OLED_Z0 + 0.0004, OLED_Z1 - 0.0004
        for poly in me.polygons:
            pid = int(round(pid_attr[poly.loop_indices[0]].value * 255.0))
            for li in poly.loop_indices:
                v = me.vertices[me.loops[li].vertex_index].co
                if pid == PID_EM_OLED_SCREEN:
                    u = 0.04 + ((y1 - v.y) / (y1 - y0)) * 0.42
                    vv = 0.15 + ((v.z - z0) / (z1 - z0)) * 0.70
                    uv_layer[li].uv = (max(0.02, min(0.48, u)), max(0.05, min(0.95, vv)))
                elif pid == PID_EM_AMBER_LED:
                    uv_layer[li].uv = (0.75, 0.25)
                else:
                    u = 0.56 + max(0.0, min(1.0, (v.y + 0.47) / 0.58)) * 0.38
                    uv_layer[li].uv = (u, 0.75 if pid == PID_EM_CYAN_RAIL else 0.62)


grouped = {}
for ob in ALL_PARTS:
    grouped.setdefault((ob["slot"], ob["bone"]), []).append(ob)

JOINED = []
SLOT_TO_OBJS = {}
for (slot, bone), obs in grouped.items():
    short = slot.replace("M_A762_", "") + "_" + bone.replace("WPN_", "")
    j = join_objects(f"A762EM_{short}", obs, slot, bone)
    JOINED.append(j)
    SLOT_TO_OBJS.setdefault(slot, []).append(j)

unwrap_slot_group(SLOT_TO_OBJS[SLOT_BODY], island_margin=0.0035)
unwrap_slot_group(SLOT_TO_OBJS[SLOT_HG], island_margin=0.005)
assign_emissive_uvs(SLOT_TO_OBJS[SLOT_EMISSIVE])

master_blend = SRC_DIR / "A762_EMRail_Master.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
print(f"SAVED_EM_MASTER_BLEND: {master_blend}", flush=True)

# Cycles bake for Body (4K) & Handguard (2K)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 28
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 2
scene.cycles.diffuse_bounces = 1
scene.render.bake.margin = 12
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
        ao.samples = 16
        ao.inputs["Distance"].default_value = 0.045
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        bevel = nt.nodes.new("ShaderNodeBevel")
        bevel.samples = 8
        bevel.inputs["Radius"].default_value = 0.0022
        vsub = nt.nodes.new("ShaderNodeVectorMath")
        vsub.operation = "DISTANCE"
        nt.links.new(geom.outputs["Normal"], vsub.inputs[0])
        nt.links.new(bevel.outputs["Normal"], vsub.inputs[1])
        mran = nt.nodes.new("ShaderNodeMapRange")
        mran.inputs["From Min"].default_value = 0.02
        mran.inputs["From Max"].default_value = 0.38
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
        print(f"BAKED_EM_V2: {out_p.name} ({res}px)", flush=True)
    for o, ms in orig_mats.items():
        o.data.materials.clear()
        for m in ms:
            o.data.materials.append(m)


bake_slot_maps("Body", SLOT_TO_OBJS[SLOT_BODY], 4096)
bake_slot_maps("Handguard", SLOT_TO_OBJS[SLOT_HG], 2048)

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
    channels = [uv0, uv0.copy(), np.zeros_like(uv0), np.zeros_like(uv0)]

    fname = f"{ob.name}.bin"
    head = {
        "name": ob.name,
        "file": fname,
        "slot": ob["slot"],
        "bone": bone,
        "vertices": int(len(co)),
        "triangles": int(len(tris)),
        "uv_sets": 4,
    }
    with (EXP_DIR / fname).open("wb") as f:
        f.write((json.dumps(head) + "\n").encode("utf-8"))
        co.astype(np.float32).tofile(f)
        tris.astype(np.int32).tofile(f)
        nn[loops].astype(np.float32).tofile(f)
        for ch in channels:
            ch.astype(np.float32).tofile(f)
    return head


v2_manifest = json.loads((V2_PROD / "Exports/manifest.json").read_text(encoding="utf-8"))
reused_slots = {"M_A762_FactoryRearGrip", "M_A762_FactoryStock_Metal", "M_A762_FactoryStock_Rubber", "M_A762_Magazine", "M_A762_Flash_Hider"}

manifest = {"em_parts": [], "reused_v2_parts": []}
em_tris = 0
for ob in JOINED:
    h = export_ue_bin(ob)
    manifest["em_parts"].append(h)
    em_tris += h["triangles"]
    print(f"EXPORTED_EM_V2: {h['name']:34s} slot={h['slot']:26s} bone={h['bone']:16s} tris={h['triangles']:6d}", flush=True)

reused_tris = 0
for p in v2_manifest["body_parts"]:
    if p["slot"] in reused_slots:
        entry = dict(p)
        entry["abs_file"] = str(V2_PROD / "Exports" / p["file"])
        manifest["reused_v2_parts"].append(entry)
        reused_tris += p["triangles"]

manifest["em_tris"] = em_tris
manifest["reused_tris"] = reused_tris
manifest["total_gun_tris"] = em_tris + reused_tris
(EXP_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"A762_EM_V2_BLENDER_COMPLETE: em_tris={em_tris} reused_v2_tris={reused_tris} total_gun_tris={em_tris + reused_tris}", flush=True)
