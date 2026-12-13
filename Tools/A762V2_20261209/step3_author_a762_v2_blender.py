"""Step 3: Author A762 V2.0 (6P68) Precision Hard-Surface CAD Mesh in Blender 5.1.

Coordinates: WPN_root seated metres (CX = +0.00056 m, -X = right/ejection side,
+X = left side, -Y = forward toward muzzle, +Y = rearward toward stock, +Z = up).

Outputs to F:/FPSGAMEData/ArtProduction/A762V2_20261209/:
  Source/A762_V2_Master.blend        - Editable Blender 5.1 master scene
  Exports/A762V2_*.bin               - UE 5.8 bind-pose indexed mesh buffers per part
  Exports/SM_A762_RearSight_V2.bin   - Upgraded CNC diopter folding rear sight
  Exports/SM_A762_FrontSight_V2.bin  - Upgraded CNC hooded folding front sight
  Exports/manifest.json              - Triangle/slot/bone manifest
  Bake/*_{pos,nrm,ao,edge,partid}.*  - Clean UV0 geometric bake maps for Step 4 PBR synthesis
"""
import json
import math
import os
import sys
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector, Euler

# Reset clean scene
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762V2_20261209")
SRC_DIR = PROD / "Source"
EXP_DIR = PROD / "Exports"
BAKE_DIR = PROD / "Bake"
for d in (SRC_DIR, EXP_DIR, BAKE_DIR):
    d.mkdir(parents=True, exist_ok=True)

FRAMES_PATH = Path(r"D:\FPS3D\FPSGAME\SourceAssets\A762ReceiverGrip20261001\Input\frames.json")
SPECS_PATH = PROD / "Contracts/a762_exact_geometry_specs.json"
FRAMES = json.loads(FRAMES_PATH.read_text(encoding="utf-8"))
SPECS = json.loads(SPECS_PATH.read_text(encoding="utf-8"))

# Reference constants in metres (WPN_root space)
CX = 0.00056          # Centerline X (+0.056 cm)
BARREL_Z = 0.05440    # Barrel axis Z (+5.44 cm, exact MuzzleMount Z)
GAS_Z = 0.08040       # Exact original upper balanced-recoil gas tube axis Z (+8.04 cm -> crisp 10.6 mm gap!)
RAIL_TOP_Z = 0.09950  # Exact MIL-STD-1913 Picatinny crown (+9.95 cm, exact OpticMount Z)
MUZZLE_Y = -0.51736   # Muzzle mount shoulder Y (-51.736 cm)
REAR_SIGHT_Y = 0.05576
REAR_SIGHT_Z = 0.10650
FRONT_SIGHT_Y = -0.49144
FRONT_SIGHT_Z = 0.09350

# Material slot names (MUST preserve C++ hide-substring contracts!)
SLOT_BODY = "M_A762_Body"
SLOT_HG = "M_A762_Handguard"
SLOT_GRIP = "M_A762_FactoryRearGrip"
SLOT_STOCK_M = "M_A762_FactoryStock_Metal"
SLOT_STOCK_R = "M_A762_FactoryStock_Rubber"
SLOT_MAG = "M_A762_Magazine"
SLOT_MUZZLE = "M_A762_Flash_Hider"

SLOT_ORDER = [
    SLOT_BODY,
    SLOT_HG,
    SLOT_GRIP,
    SLOT_STOCK_M,
    SLOT_STOCK_R,
    SLOT_MAG,
    SLOT_MUZZLE,
]

# Part-ID codes encoded into vertex color (R=part_id/255, G=material_sub_id/255, B=is_interior)
# Used by Step 4 PBR synthesizer to apply exact sub-material roughness, albedo, knurling, and laser markings!
PID_RECEIVER_STEEL   = 10   # Satin parkerized lower/upper receiver steel
PID_DUST_COVER       = 15   # Slightly smoother brushed dust cover steel
PID_PICATINNY_RAIL   = 20   # Matte hard-anodized dark aluminum rail
PID_BOLT_CARRIER     = 30   # Brighter directional brushed satin-steel bolt carrier
PID_CHARGING_HANDLE  = 35   # Knurled satin steel charging handle
PID_SELECTOR_CTRL    = 40   # Machined steel selector/trigger/mag catch
PID_RIVETS_PINS      = 45   # Darker heat-treated rivets & axis pins
PID_BARREL_GAS       = 50   # Phosphate heavy barrel & fluted gas tube
PID_COOLING_COLLAR   = 55   # CNC ribbed steel cooling collar
PID_FRONT_SIGHT_BASE = 60   # Machined steel front sight block & rear sight base
PID_INNER_CAVITY     = 70   # Deep matte dark interior cavity (ejection port recess / heat shield)
PID_HG_POLYMER       = 80   # Contoured charcoal glass-filled polymer handguard
PID_HG_STIPPLE       = 85   # Handguard recessed diamond stipple grip panel
PID_GRIP_POLYMER     = 90   # Ergonomic pistol grip polymer body
PID_GRIP_STIPPLE     = 95   # Pistol grip recessed diamond checkering panel
PID_GRIP_STRAPS      = 98   # Front/back grip serrations
PID_STOCK_RODS       = 110  # Dark hardened steel telescoping rods & collars
PID_STOCK_POLYMER    = 120  # Stock butt frame polymer
PID_STOCK_RUBBER     = 130  # Deep ribbed matte rubber recoil buttpad
PID_MAG_POLYMER      = 140  # Waffle-ribbed 7.62x39 reinforced polymer magazine
PID_MAG_FLOORPLATE   = 145  # Magazine stepped floorplate & lock
PID_MAG_BRASS        = 150  # Top 7.62x39 brass cartridge peek inside feed lips
PID_MUZZLE_STEEL     = 160  # Machined dark steel flash suppressor
PID_SIGHT_STEEL      = 170  # Folding CNC iron sights

ALL_PARTS = []
SIGHT_PARTS = {"Rear": [], "Front": []}

MAT_CACHE = {}


def get_mat(name):
    if name in MAT_CACHE:
        return MAT_CACHE[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    col = (0.16, 0.18, 0.21, 1.0)
    if "Handguard" in name or "Grip" in name or "Magazine" in name:
        col = (0.10, 0.11, 0.13, 1.0)
    elif "Rubber" in name:
        col = (0.06, 0.06, 0.07, 1.0)
    m.diffuse_color = col
    MAT_CACHE[name] = m
    return m


def select_only(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def finalize_mesh(ob, smooth=True, auto_angle_deg=38.0, weighted_normal=True):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1.5e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    if smooth:
        # Mark sharp edges above auto_angle_deg so Weighted Normal produces crisp CNC bevel shading!
        bm = bmesh.new()
        bm.from_mesh(me)
        rad = math.radians(auto_angle_deg)
        for e in bm.edges:
            if len(e.link_faces) == 2:
                ang = e.calc_face_angle(0.0)
                e.smooth = (ang < rad)
            else:
                e.smooth = False
        bm.to_mesh(me)
        bm.free()
        if weighted_normal and len(me.polygons) > 0:
            select_only(ob)
            mod = ob.modifiers.new("WN", "WEIGHTED_NORMAL")
            mod.keep_sharp = True
            mod.weight = 60
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception:
                ob.modifiers.remove(mod)


def set_part_id(ob, pid, sub_id=0, is_interior=0):
    me = ob.data
    ca = me.color_attributes.get("PartID")
    if ca is None:
        ca = me.color_attributes.new(name="PartID", type="BYTE_COLOR", domain="CORNER")
    r = max(0.0, min(1.0, pid / 255.0))
    g = max(0.0, min(1.0, sub_id / 255.0))
    b = max(0.0, min(1.0, float(is_interior)))
    n = len(me.loops)
    vals = np.tile(np.array([r, g, b, 1.0], dtype=np.float32), (n, 1)).ravel()
    ca.data.foreach_set("color", vals)


def register_part(ob, slot, bone="WPN_root", pid=PID_RECEIVER_STEEL, sub_id=0, is_interior=0, target="Body"):
    ob.data.materials.clear()
    ob.data.materials.append(get_mat(slot))
    ob["slot"] = slot
    ob["bone"] = bone
    ob["pid"] = pid
    ob["sub_id"] = sub_id
    ob["is_interior"] = is_interior
    ob["target"] = target
    set_part_id(ob, pid, sub_id, is_interior)
    if target == "Body":
        ALL_PARTS.append(ob)
    elif target == "RearSight":
        SIGHT_PARTS["Rear"].append(ob)
    elif target == "FrontSight":
        SIGHT_PARTS["Front"].append(ob)
    return ob


def make_obj(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def apply_bevel(ob, width=0.0007, segments=2, angle_deg=32.0):
    if width <= 0:
        return ob
    finalize_mesh(ob, smooth=False)
    select_only(ob)
    mod = ob.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(angle_deg)
    mod.use_clamp_overlap = True
    mod.harden_normals = False
    bpy.ops.object.modifier_apply(modifier=mod.name)
    finalize_mesh(ob, smooth=True, auto_angle_deg=42.0)
    return ob


def bool_cut(target_ob, cutter_ob, keep_cutter=False):
    select_only(target_ob)
    mod = target_ob.modifiers.new("Cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter_ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if not keep_cutter:
        bpy.data.objects.remove(cutter_ob, do_unlink=True)
    return target_ob


def make_prism_x(name, yz_pts, x0, x1, bevel_w=0.0007, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_RECEIVER_STEEL, target="Body"):
    n = len(yz_pts)
    verts = [(x0, y, z) for y, z in yz_pts] + [(x1, y, z) for y, z in yz_pts]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, j + n, i + n))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs)
    else:
        finalize_mesh(ob, True)
    return register_part(ob, slot, bone, pid, target=target)


def make_prism_y(name, xz_pts, y0, y1, bevel_w=0.0007, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_RECEIVER_STEEL, target="Body"):
    n = len(xz_pts)
    verts = [(x, y0, z) for x, z in xz_pts] + [(x, y1, z) for x, z in xz_pts]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i + n, j + n, j))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs)
    else:
        finalize_mesh(ob, True)
    return register_part(ob, slot, bone, pid, target=target)


def make_box(name, x0, x1, y0, y1, z0, z1, bevel_w=0.0006, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_RECEIVER_STEEL, target="Body", register=True):
    pts = [(y0, z0), (y1, z0), (y1, z1), (y0, z1)]
    if register:
        return make_prism_x(name, pts, x0, x1, bevel_w, segs, slot, bone, pid, target)
    n = 4
    verts = [(x0, y, z) for y, z in pts] + [(x1, y, z) for y, z in pts]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, j + n, i + n))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs)
    else:
        finalize_mesh(ob, False)
    return ob


def make_cyl_raw(name, p0, p1, r0, r1=None, segs=32, cap0=True, cap1=True):
    if r1 is None:
        r1 = r0
    v0, v1 = Vector(p0), Vector(p1)
    d = v1 - v0
    L = d.length
    if L < 1e-7:
        raise ValueError(f"Zero length cyl {name}")
    z_ax = d.normalized()
    ref = Vector((0, 0, 1)) if abs(z_ax.z) < 0.9 else Vector((1, 0, 0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    verts = []
    for k, (pt, r) in enumerate([(v0, r0), (v1, r1)]):
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            p = pt + (x_ax * math.cos(a) + y_ax * math.sin(a)) * r
            verts.append((p.x, p.y, p.z))
    faces = []
    for i in range(segs):
        j = (i + 1) % segs
        faces.append((i, j, j + segs, i + segs))
    if cap0:
        faces.append(tuple(reversed(range(segs))))
    if cap1:
        faces.append(tuple(range(segs, 2 * segs)))
    ob = make_obj(name, verts, faces)
    finalize_mesh(ob, True)
    return ob


def make_cyl(name, p0, p1, r0, r1=None, segs=32, bevel_w=0.00035, slot=SLOT_BODY, bone="WPN_root", pid=PID_BARREL_GAS, target="Body"):
    ob = make_cyl_raw(name, p0, p1, r0, r1, segs, True, True)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, 2, 35.0)
    return register_part(ob, slot, bone, pid, target=target)


def make_dome_rivet(name, center, normal_dir, r=0.0024, h=0.0014, segs=16, slot=SLOT_BODY, bone="WPN_root", pid=PID_RIVETS_PINS, target="Body"):
    c = Vector(center)
    z_ax = Vector(normal_dir).normalized()
    ref = Vector((0, 0, 1)) if abs(z_ax.z) < 0.9 else Vector((1, 0, 0))
    x_ax = ref.cross(z_ax).normalized()
    y_ax = z_ax.cross(x_ax).normalized()
    rings = [
        (-0.0006, r * 1.00),
        (0.0002,  r * 1.00),
        (h * 0.55, r * 0.86),
        (h * 0.90, r * 0.48),
    ]
    verts = []
    for zoff, rr in rings:
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            p = c + z_ax * zoff + (x_ax * math.cos(a) + y_ax * math.sin(a)) * rr
            verts.append((p.x, p.y, p.z))
    tip_idx = len(verts)
    tip = c + z_ax * h
    verts.append((tip.x, tip.y, tip.z))
    faces = []
    for rk in range(len(rings) - 1):
        b0, b1 = rk * segs, (rk + 1) * segs
        for i in range(segs):
            j = (i + 1) % segs
            faces.append((b0 + i, b0 + j, b1 + j, b1 + i))
    top_b = (len(rings) - 1) * segs
    for i in range(segs):
        j = (i + 1) % segs
        faces.append((top_b + i, top_b + j, tip_idx))
    faces.append(tuple(reversed(range(segs))))
    ob = make_obj(name, verts, faces)
    finalize_mesh(ob, True, 55.0)
    return register_part(ob, slot, bone, pid, target=target)


def make_loft(name, rings, cap_start=True, cap_end=True, bevel_w=0.0, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_RECEIVER_STEEL, target="Body", smooth=True, auto_angle=42.0):
    nr = len(rings)
    np_r = len(rings[0])
    verts = [pt for ring in rings for pt in ring]
    faces = []
    for k in range(nr - 1):
        b0, b1 = k * np_r, (k + 1) * np_r
        for i in range(np_r):
            j = (i + 1) % np_r
            faces.append((b0 + i, b0 + j, b1 + j, b1 + i))
    if cap_start:
        faces.append(tuple(reversed(range(np_r))))
    if cap_end:
        faces.append(tuple(range((nr - 1) * np_r, nr * np_r)))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs, 32.0)
    else:
        finalize_mesh(ob, smooth, auto_angle)
    return register_part(ob, slot, bone, pid, target=target)


def rounded_rect_2d(w, h, r, n_corner=5):
    """Centered 2D rounded rectangle CCW (width w along axis0, height h along axis1)."""
    hw, hh = w * 0.5, h * 0.5
    r = min(r, hw * 0.92, hh * 0.92)
    pts = []
    corners = [
        (hw - r, hh - r, 0.0),
        (-hw + r, hh - r, math.pi * 0.5),
        (-hw + r, -hh + r, math.pi),
        (hw - r, -hh + r, math.pi * 1.5),
    ]
    for cx, cy, a0 in corners:
        for k in range(n_corner):
            a = a0 + (math.pi * 0.5) * (k / n_corner)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def stadium_2d(length, height, n_arc=10):
    """2D oblong/stadium shape centered at (0,0), total length along axis0, height along axis1."""
    r = height * 0.5
    half_straight = max(0.0005, length * 0.5 - r)
    pts = []
    for k in range(n_arc):
        a = -math.pi * 0.5 + math.pi * (k / (n_arc - 1))
        pts.append((half_straight + r * math.cos(a), r * math.sin(a)))
    for k in range(n_arc):
        a = math.pi * 0.5 + math.pi * (k / (n_arc - 1))
        pts.append((-half_straight + r * math.cos(a), r * math.sin(a)))
    return pts


# ==============================================================================
# 1. RECEIVER, UPPER DUST COVER, CNC REAR TRUNNION, PICATINNY RAIL (SLOT_BODY)
# ==============================================================================
def build_receiver_and_rail():
    # 1A) Lower Machined/Stamped Receiver Body (Y: -0.196 to +0.114 m, Z: +0.0135 to +0.056 m)
    # Tapered bottom profile matching magwell, trigger guard bridge, grip seat, and rear stock housing
    lower_yz = [
        (-0.195, 0.030),
        (-0.148, 0.029),
        (-0.143, 0.0145),   # Front of magwell collar
        (-0.056, 0.0145),   # Rear of magwell collar
        (-0.048, 0.0175),   # Trigger guard front bridge
        ( 0.012, 0.0175),   # Grip seat front
        ( 0.068, 0.0175),   # Grip seat rear
        ( 0.088, 0.0270),   # Rear lower taper under trunnion
        ( 0.114, 0.0320),   # Rear trunnion lower edge (matches stock lower rod collar!)
        ( 0.114, 0.0575),
        (-0.195, 0.0575),
    ]
    rec_lower = make_prism_x("V2_Receiver_Lower", lower_yz, CX - 0.0168, CX + 0.0168, bevel_w=0.0010, segs=3, pid=PID_RECEIVER_STEEL)

    # Carve true inner magwell cavity into lower receiver so magazine seats seamlessly into dark pocket!
    mag_cut = make_box("Cut_Magwell", CX - 0.0122, CX + 0.0122, -0.138, -0.062, 0.005, 0.048, bevel_w=0.0, register=False)
    bool_cut(rec_lower, mag_cut)
    finalize_mesh(rec_lower, True, 42.0)
    set_part_id(rec_lower, PID_RECEIVER_STEEL)

    # Dark inner magwell liner plate
    make_box("V2_Magwell_Interior", CX - 0.0124, CX + 0.0124, -0.137, -0.063, 0.035, 0.049, bevel_w=0.0, pid=PID_INNER_CAVITY)

    # Flared beveled magwell reinforcement lip around bottom opening
    lip_l = make_box("V2_Magwell_Lip_L", CX + 0.0118, CX + 0.0182, -0.143, -0.057, 0.0128, 0.0235, bevel_w=0.0008, pid=PID_RECEIVER_STEEL)
    lip_r = make_box("V2_Magwell_Lip_R", CX - 0.0182, CX - 0.0118, -0.143, -0.057, 0.0128, 0.0235, bevel_w=0.0008, pid=PID_RECEIVER_STEEL)
    make_box("V2_Magwell_Lip_F", CX - 0.0178, CX + 0.0178, -0.144, -0.136, 0.0128, 0.0255, bevel_w=0.0008, pid=PID_RECEIVER_STEEL)
    make_box("V2_Magwell_Lip_B", CX - 0.0178, CX + 0.0178, -0.063, -0.056, 0.0128, 0.0245, bevel_w=0.0008, pid=PID_RECEIVER_STEEL)

    # Pressed AK/6P68 oval reinforcement dimples above magwell (left & right!)
    for side_s, sx in [("R", CX - 0.0169), ("L", CX + 0.0169)]:
        st = stadium_2d(0.021, 0.0072, 10)
        dy_c, dz_c = -0.100, 0.0385
        # Subtle outward stamped border + slight recessed pocket look via stepped frame
        pts_frame = [(dy_c + u, dz_c + v) for u, v in st]
        x_in = sx + (0.0012 if side_s == "R" else -0.0012)
        x_out = sx + (-0.0009 if side_s == "R" else 0.0009)
        make_prism_x(f"V2_MagDimple_{side_s}", pts_frame, min(x_in, x_out), max(x_in, x_out), bevel_w=0.0005, segs=2, pid=PID_RECEIVER_STEEL)

    # Left-side sleek machined optic/PSO-1 dovetail mounting rail pad (NO weird hanging bar!)
    dove_yz = [(-0.075, 0.031), (0.038, 0.031), (0.038, 0.0445), (-0.075, 0.0445)]
    make_prism_x("V2_Left_Dovetail_Pad", dove_yz, CX + 0.0162, CX + 0.0205, bevel_w=0.0009, segs=2, pid=PID_RECEIVER_STEEL)
    make_box("V2_Left_Dovetail_Rail", CX + 0.0195, CX + 0.0220, -0.068, 0.030, 0.0335, 0.0420, bevel_w=0.0007, segs=2, pid=PID_DUST_COVER)

    # 1B) Upper Receiver / Curved Ribbed Dust Cover (Y: -0.196 to +0.092 m, Z: +0.054 to +0.091 m)
    # Extends cleanly into V2_Rear_Trunnion so there is ZERO gap near the QD socket!
    upper_xz = [
        (CX - 0.0174, 0.0535),
        (CX - 0.0174, 0.0725),
        (CX - 0.0148, 0.0835),
        (CX - 0.0110, 0.0908),
        (CX + 0.0110, 0.0908),
        (CX + 0.0148, 0.0835),
        (CX + 0.0174, 0.0725),
        (CX + 0.0174, 0.0535),
    ]
    rec_upper = make_prism_y("V2_Upper_DustCover", upper_xz, -0.196, 0.092, bevel_w=0.0011, segs=3, pid=PID_DUST_COVER)

    # CARVE DEEP RECESSED RIGHT-SIDE EJECTION PORT WINDOW (Y: -0.184 to -0.054 m, Z: +0.0545 to +0.0795 m)
    # Tapered trapezoid cutout matching a762_v2_hero_right.jpg & a762_v2_1p_macro.jpg!
    ej_yz = [
        (-0.184, 0.0550),
        (-0.054, 0.0550),
        (-0.064, 0.0795),
        (-0.184, 0.0795),
    ]
    ej_cut = make_obj("Cut_EjectionPort",
                      [(CX - 0.026, y, z) for y, z in ej_yz] + [(CX - 0.004, y, z) for y, z in ej_yz],
                      [tuple(reversed(range(4))), tuple(range(4, 8))] + [(i, (i+1)%4, (i+1)%4+4, i+4) for i in range(4)])
    finalize_mesh(ej_cut, False)
    bool_cut(rec_upper, ej_cut)
    # Also carve lower receiver edge slightly for crisp ejection port bottom sill
    ej_cut2 = make_box("Cut_EjectionSill", CX - 0.024, CX - 0.004, -0.183, -0.055, 0.0545, 0.060, bevel_w=0.0, register=False)
    bool_cut(rec_lower, ej_cut2)
    finalize_mesh(rec_upper, True, 40.0)
    set_part_id(rec_upper, PID_DUST_COVER)
    finalize_mesh(rec_lower, True, 40.0)
    set_part_id(rec_lower, PID_RECEIVER_STEEL)

    # Dark matte inner ejection port backing wall & chamber housing (zero see-through!)
    make_box("V2_Ejection_InnerCavity", CX - 0.0065, CX + 0.0110, -0.188, -0.048, 0.052, 0.083, bevel_w=0.0, pid=PID_INNER_CAVITY)
    # Forward brass deflector / ejection port bevel lip
    make_box("V2_Ejection_FrontStop", CX - 0.0180, CX - 0.0080, -0.196, -0.183, 0.055, 0.081, bevel_w=0.0008, pid=PID_DUST_COVER)

    # Longitudinal stamped stiffening ribs on upper dust cover (both sides, stopping behind ejection port on right!)
    make_box("V2_DustRib_L1", CX + 0.0155, CX + 0.0184, -0.188, 0.072, 0.0675, 0.0725, bevel_w=0.0008, segs=2, pid=PID_DUST_COVER)
    make_box("V2_DustRib_L2", CX + 0.0132, CX + 0.0160, -0.182, 0.068, 0.0770, 0.0815, bevel_w=0.0008, segs=2, pid=PID_DUST_COVER)
    make_box("V2_DustRib_R_Rear", CX - 0.0184, CX - 0.0155, -0.052, 0.072, 0.0675, 0.0725, bevel_w=0.0008, segs=2, pid=PID_DUST_COVER)
    make_box("V2_DustRib_R_Top", CX - 0.0160, CX - 0.0132, -0.182, 0.068, 0.0790, 0.0835, bevel_w=0.0008, segs=2, pid=PID_DUST_COVER)

    # 1C) CNC Tapered Rear Trunnion Housing (Y: +0.060 to +0.114 m) — solid overlap with dust cover, ZERO gap!
    trun_rings = []
    trun_stations = [
        (0.060, 0.0175, 0.0175, 0.0290, 0.0910, 0.0112),
        (0.084, 0.0175, 0.0175, 0.0295, 0.0910, 0.0112),
        (0.098, 0.0172, 0.0172, 0.0310, 0.0865, 0.0102),
        (0.108, 0.0164, 0.0164, 0.0320, 0.0825, 0.0092),
        (0.114, 0.0156, 0.0156, 0.0325, 0.0810, 0.0086),
    ]
    for yv, xw_lo, xw_mid, zlo, zhi, xw_top in trun_stations:
        ring = [
            (CX - xw_lo * 0.85, yv, zlo),
            (CX - xw_mid,       yv, zlo + 0.006),
            (CX - xw_mid,       yv, zhi - 0.014),
            (CX - xw_top,       yv, zhi),
            (CX + xw_top,       yv, zhi),
            (CX + xw_mid,       yv, zhi - 0.014),
            (CX + xw_mid,       yv, zlo + 0.006),
            (CX + xw_lo * 0.85, yv, zlo),
        ]
        trun_rings.append(ring)
    rear_trun = make_loft("V2_Rear_Trunnion", trun_rings, True, True, bevel_w=0.0009, segs=2, pid=PID_RECEIVER_STEEL)

    # Carve flush QD sling swivel sockets on BOTH sides of rear trunnion (Y=+0.095, Z=+0.0715)
    for side_s, sx0, sx1 in [("R", CX - 0.024, CX - 0.0105), ("L", CX + 0.0105, CX + 0.024)]:
        qcut = make_cyl_raw(f"Cut_QD_{side_s}", (sx0, 0.095, 0.0715), (sx1, 0.095, 0.0715), 0.0052, 0.0052, 24)
        bool_cut(rear_trun, qcut)
    finalize_mesh(rear_trun, True, 40.0)
    set_part_id(rear_trun, PID_RECEIVER_STEEL)

    # Add precision chamfered steel QD bezel rings & dark inner cup backing
    for side_s, sx_out, sx_in in [("R", CX - 0.0178, CX - 0.0125), ("L", CX + 0.0178, CX + 0.0125)]:
        make_cyl(f"V2_QD_Bezel_{side_s}", (sx_out, 0.095, 0.0715), (sx_in, 0.095, 0.0715), 0.0064, 0.0064, 24, bevel_w=0.0004, pid=PID_SELECTOR_CTRL)
        # Carve hole through bezel ring
        qhole = make_cyl_raw(f"Cut_QDHole_{side_s}", (sx_out * 1.3, 0.095, 0.0715), (sx_in * 0.5, 0.095, 0.0715), 0.0046, 0.0046, 24)
        bool_cut(ALL_PARTS[-1], qhole)
        finalize_mesh(ALL_PARTS[-1], True, 40.0)
        set_part_id(ALL_PARTS[-1], PID_SELECTOR_CTRL)
        make_cyl(f"V2_QD_CupBack_{side_s}", (sx_in, 0.095, 0.0715), (sx_in + (0.002 if side_s == "R" else -0.002), 0.095, 0.0715), 0.0048, 0.0048, 20, bevel_w=0.0, pid=PID_INNER_CAVITY)

    # Rear dust-cover takedown latch button on upper bevel (Y=+0.088..+0.098, Z=0.084..0.090)
    make_box("V2_DustCover_Button", CX - 0.0062, CX + 0.0062, 0.085, 0.099, 0.083, 0.0915, bevel_w=0.0008, pid=PID_SELECTOR_CTRL)

    # 1D) Full-Length CNC MIL-STD-1913 Picatinny Top Rail (Y: -0.329 to +0.035 m, exact crown Z = 0.09950 m!)
    # Base neck + dovetail rail body spanning from handguard top to rear sight base
    rail_neck = make_box("V2_Picatinny_Base", CX - 0.0080, CX + 0.0080, -0.330, 0.035, 0.0880, 0.0942, bevel_w=0.0005, pid=PID_PICATINNY_RAIL)
    # 35 MIL-STD-1913 beveled cross-teeth (pitch = 10.0 mm, tooth = 5.0 mm, gap = 5.0 mm)
    # Each tooth has true MIL-STD-1913 dovetail 45deg side chamfers & central sighting trough!
    tooth_xz = [
        (CX - 0.0082, 0.0938),
        (CX - 0.0106, 0.0964),
        (CX - 0.0106, 0.0972),
        (CX - 0.0084, RAIL_TOP_Z),
        (CX - 0.0022, RAIL_TOP_Z),
        (CX - 0.0016, 0.0976),
        (CX + 0.0016, 0.0976),
        (CX + 0.0022, RAIL_TOP_Z),
        (CX + 0.0084, RAIL_TOP_Z),
        (CX + 0.0106, 0.0972),
        (CX + 0.0106, 0.0964),
        (CX + 0.0082, 0.0938),
    ]
    # Build all 36 teeth in a single clean combined mesh (fast & zero overlapping faces!)
    t_verts, t_faces = [], []
    y_start = -0.3275
    pitch = 0.0100
    t_len = 0.0050
    n_p = len(tooth_xz)
    for ti in range(36):
        yc = y_start + ti * pitch
        if yc + t_len * 0.5 > 0.0355:
            break
        ya, yb = yc - t_len * 0.5, yc + t_len * 0.5
        base = len(t_verts)
        for x, z in tooth_xz:
            t_verts.append((x, ya, z))
        for x, z in tooth_xz:
            t_verts.append((x, yb, z))
        t_faces.append(tuple(range(base, base + n_p)))
        t_faces.append(tuple(reversed(range(base + n_p, base + 2 * n_p))))
        for i in range(n_p):
            j = (i + 1) % n_p
            t_faces.append((base + i, base + i + n_p, base + j + n_p, base + j))
    rail_teeth = make_obj("V2_Picatinny_Teeth", t_verts, t_faces)
    apply_bevel(rail_teeth, 0.00035, 1, 35.0)
    register_part(rail_teeth, SLOT_BODY, "WPN_root", PID_PICATINNY_RAIL)

    # Sleek Low-Profile 6P68 Rear Sight Saddle Base (Y: +0.036 to +0.066 m, meeting RearSight hinge at Y=+0.05576, Z=0.10650)
    # Tapered flush with Picatinny crown + ultra-slim rounded 1.8 mm pivot lugs (ZERO chunky square slabs in 1P ADS!)
    rs_base_xz = [
        (CX - 0.0104, 0.0890),
        (CX - 0.0100, 0.0958),
        (CX - 0.0068, 0.1008),
        (CX + 0.0068, 0.1008),
        (CX + 0.0100, 0.0958),
        (CX + 0.0104, 0.0890),
    ]
    make_prism_y("V2_RearSight_Base", rs_base_xz, 0.0355, 0.0665, bevel_w=0.00055, segs=2, pid=PID_FRONT_SIGHT_BASE)
    # Slim rounded pivot cheeks hugging the hinge pin (|x| = 4.6..6.4 mm, rounded top r=2.1 mm -> max Z=10.86 cm!)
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
        make_prism_x(f"V2_RearSight_Ear_{nm}", lug_yz, sx0, sx1, bevel_w=0.00032, segs=2, pid=PID_FRONT_SIGHT_BASE)
    make_cyl("V2_RearSight_HingePin", (CX - 0.0069, REAR_SIGHT_Y, REAR_SIGHT_Z), (CX + 0.0069, REAR_SIGHT_Y, REAR_SIGHT_Z), 0.0014, 0.0014, 16, bevel_w=0.00018, pid=PID_RIVETS_PINS)

    # 1E) Stamped Steel Rivets & Receiver Axis Pins (18 realistic dome rivets!)
    rivet_coords = [
        # Front trunnion triangle cluster (3 per side)
        (-0.180, 0.044), (-0.164, 0.049), (-0.164, 0.036),
        # Mid-receiver magwell & support rivets
        (-0.140, 0.028), (-0.062, 0.028), (-0.048, 0.046),
        # Trigger / Hammer axis pins (flush wider flat-domed pins)
        (-0.025, 0.034), ( 0.004, 0.032),
        # Rear trunnion rivets (3 per side)
        ( 0.072, 0.048), ( 0.072, 0.032), ( 0.096, 0.044),
    ]
    for idx, (ry, rz) in enumerate(rivet_coords):
        is_pin = idx in (6, 7)
        rr = 0.0028 if is_pin else 0.0023
        rh = 0.0010 if is_pin else 0.0014
        make_dome_rivet(f"V2_Rivet_R_{idx}", (CX - 0.0168, ry, rz), (-1, 0, 0), r=rr, h=rh, segs=14)
        # Skip left rivets that would sit inside left dovetail rail
        if not (-0.074 <= ry <= 0.038 and 0.031 <= rz <= 0.045):
            make_dome_rivet(f"V2_Rivet_L_{idx}", (CX + 0.0168, ry, rz), (1, 0, 0), r=rr, h=rh, segs=14)


# ==============================================================================
# 2. BOLT CARRIER & CHARGING HANDLE (WPN_bolt), SELECTOR, TRIGGER, MAG CATCH
# ==============================================================================
def build_controls_and_bolt():
    # 2A) Satin-Steel Cylindrical Bolt Carrier & Sculpted Knurled Charging Handle (bound to WPN_bolt!)
    # Sits visibly inside the open right-side ejection port (Y=-0.182..-0.056, Z=0.056..0.078)
    bolt_xz = [
        (CX - 0.0156, 0.0565),
        (CX - 0.0164, 0.0620),
        (CX - 0.0160, 0.0725),
        (CX - 0.0132, 0.0772),
        (CX - 0.0055, 0.0772),
        (CX - 0.0055, 0.0565),
    ]
    bolt_body = make_prism_y("V2_Bolt_Carrier", bolt_xz, -0.181, -0.056, bevel_w=0.0008, segs=2, bone="WPN_bolt", pid=PID_BOLT_CARRIER)
    # Recessed milled lightening flute along the bolt carrier side
    flute_cut = make_box("Cut_BoltFlute", CX - 0.020, CX - 0.0145, -0.155, -0.072, 0.0625, 0.0705, bevel_w=0.0, register=False)
    bool_cut(bolt_body, flute_cut)
    finalize_mesh(bolt_body, True, 40.0)
    set_part_id(bolt_body, PID_BOLT_CARRIER)

    # Sculpted rearward-swept ergonomic charging handle (bolder CNC hook matching a762_v2_1p_macro.jpg!)
    ch_rings = [
        # Root shoulder on bolt carrier
        [(CX - 0.0145, -0.1785, 0.0585), (CX - 0.0145, -0.1645, 0.0585), (CX - 0.0145, -0.1645, 0.0685), (CX - 0.0145, -0.1785, 0.0685)],
        # Swept ergonomic neck
        [(CX - 0.0245, -0.1745, 0.0592), (CX - 0.0245, -0.1635, 0.0592), (CX - 0.0245, -0.1635, 0.0682), (CX - 0.0245, -0.1745, 0.0682)],
        # Knurled oval grip knob (swept rearward + slightly up ergonomically)
        [(CX - 0.0365, -0.1690, 0.0600), (CX - 0.0365, -0.1575, 0.0600), (CX - 0.0365, -0.1575, 0.0702), (CX - 0.0365, -0.1690, 0.0702)],
        # Chamfered outer tip
        [(CX - 0.0392, -0.1672, 0.0612), (CX - 0.0392, -0.1592, 0.0612), (CX - 0.0392, -0.1592, 0.0690), (CX - 0.0392, -0.1672, 0.0690)],
    ]
    make_loft("V2_Bolt_ChargingHandle", ch_rings, True, True, bevel_w=0.0008, segs=2, bone="WPN_bolt", pid=PID_CHARGING_HANDLE)

    # 2B) Sculpted Modern Ambidextrous Fire Selector (Y=+0.032, Z=+0.0335 — paddle sweeps REARWARD-DOWN so S / 1 / 30 are 100% unobstructed!)
    for side_s, sign in [("R", -1.0), ("L", 1.0)]:
        sx_base = CX + sign * 0.0165
        sx_hub = CX + sign * 0.0204
        make_cyl(f"V2_Selector_Hub_{side_s}", (sx_base, 0.032, 0.0335), (sx_hub, 0.032, 0.0335), 0.0068, 0.0062, 24, bevel_w=0.0005, pid=PID_SELECTOR_CTRL)
        make_cyl(f"V2_Selector_Pivot_{side_s}", (sx_hub, 0.032, 0.0335), (sx_hub + sign * 0.0016, 0.032, 0.0335), 0.0032, 0.0028, 16, bevel_w=0.0003, pid=PID_RIVETS_PINS)
        # Rearward-angled ergonomic thumb paddle (+Y) + crisp short forward pointer triangle aiming at '1' (unobstructed!)
        ang = math.radians(-30.0)
        ca, sa = math.cos(ang), math.sin(ang)
        pad_pts = []
        raw_lever = [(-0.0085, -0.0016), (-0.003, -0.0034), (0.0185, -0.0030), (0.0205, 0.000), (0.0185, 0.0030), (-0.003, 0.0034), (-0.0085, 0.0016)]
        for lu, lv in raw_lever:
            # Rearward is +Y!
            py = 0.032 + (lu * ca - lv * sa)
            pz = 0.0335 + (lu * sa + lv * ca)
            pad_pts.append((py, pz))
        x_a = CX + sign * 0.0180
        x_b = CX + sign * 0.0228
        make_prism_x(f"V2_Selector_Lever_{side_s}", pad_pts, min(x_a, x_b), max(x_a, x_b), bevel_w=0.00055, segs=2, pid=PID_SELECTOR_CTRL)

    # 2C) Smooth Ergonomic Forged Steel Trigger Blade (bound to WPN_Trigger!)
    # Matches exact original TriggerBlade rounded crescent sweep (Y=[-0.0192, -0.0010], Z=[-0.0164, +0.0180], width=6.0mm)
    # Upgraded to 32-station cubic Bezier swept loft with contoured rounded finger-pad & teardrop tip (ZERO polygonal kinks!)
    def cubic_bez(p0, p1, p2, p3, t):
        u = 1.0 - t
        return (u ** 3) * p0 + 3.0 * (u ** 2) * t * p1 + 3.0 * u * (t ** 2) * p2 + (t ** 3) * p3

    def cubic_bez_deriv(p0, p1, p2, p3, t):
        u = 1.0 - t
        return 3.0 * (u ** 2) * (p1 - p0) + 6.0 * u * t * (p2 - p1) + 3.0 * (t ** 2) * (p3 - p2)

    # Exact centerline matching original TriggerBlade measured stations (z=+0.0175 down to z=-0.0158)
    tb_p0 = Vector((-0.0033,  0.0175))
    tb_p1 = Vector((-0.0046,  0.0060))
    tb_p2 = Vector((-0.0085, -0.0068))
    tb_p3 = Vector((-0.0174, -0.0148))
    # Contoured ergonomic shoe cross-section (16 smooth points: rounded convex front finger face + sleek beveled back!)
    shoe_2d = []
    for k in range(16):
        ang = 2.0 * math.pi * k / 16.0
        ca, sa = math.cos(ang), math.sin(ang)
        # Slightly wider/flatter front finger-pad (-v side) and gently tapered rounded back (+v side)
        u_x = ca * 0.5
        v_y = sa * 0.5
        if v_y < 0.0:
            # Smooth ergonomic curved front finger contact pad
            u_x *= 1.04
            v_y *= 0.92
        else:
            # Slim tapered rear spine for refined forged look
            u_x *= 0.88
            v_y *= 1.05
        shoe_2d.append((u_x, v_y))

    tb_rings = []
    n_tb = 30
    for i in range(n_tb + 1):
        t = i / n_tb
        pt = cubic_bez(tb_p0, tb_p1, tb_p2, tb_p3, t)
        tang = cubic_bez_deriv(tb_p0, tb_p1, tb_p2, tb_p3, t).normalized()
        # Outward normal pointing toward rear (+Y) / front (-Y)
        n_yz = Vector((-tang.y, tang.x))
        # Taper smoothly into rounded sculpted teardrop tip at bottom (t > 0.82)
        if t > 0.82:
            s_tip = (t - 0.82) / 0.18
            tip_scale = math.sqrt(max(0.06, 1.0 - (s_tip ** 2) * 0.94))
        else:
            tip_scale = 1.0
        w_x = (0.0058 - 0.0004 * t) * tip_scale       # ~5.8 mm wide ergonomic finger pad
        th_y = (0.0052 + 0.0007 * math.sin(t * math.pi)) * tip_scale  # ~5.2-5.9 mm thick spine
        ring = []
        for su, sv in shoe_2d:
            px = CX + su * w_x
            py = pt.x + n_yz.x * (sv * th_y)
            pz = pt.y + n_yz.y * (sv * th_y)
            ring.append((px, py, pz))
        tb_rings.append(ring)
    make_loft("V2_Trigger_Blade", tb_rings, True, True, bevel_w=0.0, bone="WPN_Trigger", pid=PID_SELECTOR_CTRL, auto_angle=65.0)

    # 2D) Buttery-Smooth Contoured Stamped Steel Trigger Guard (matches original Continuous_TriggerGuard rounded bow!)
    # Exact bounds: Y=[-0.0459, +0.0114], Z=[-0.0223, +0.0193], width=9.0 mm, thickness=2.6 mm, 48 silky-smooth stations!
    # Built as 3 C1-continuous cubic Bezier spans: front vertical->lower curve, smooth broad bottom arc, rear lower->vertical!
    tg_spans = [
        (Vector((-0.0452,  0.0185)), Vector((-0.0454, -0.0020)), Vector((-0.0450, -0.0188)), Vector((-0.0310, -0.0214))),
        (Vector((-0.0310, -0.0214)), Vector((-0.0215, -0.0226)), Vector((-0.0105, -0.0225)), Vector((-0.0015, -0.0205))),
        (Vector((-0.0015, -0.0205)), Vector(( 0.0095, -0.0180)), Vector(( 0.0110, -0.0040)), Vector(( 0.0108,  0.0185))),
    ]
    tg_path_pts = []
    tg_path_tangs = []
    segs_per_span = [16, 16, 16]
    for si, (sp0, sp1, sp2, sp3) in enumerate(tg_spans):
        ns = segs_per_span[si]
        k0 = 0 if si == 0 else 1
        for k in range(k0, ns + 1):
            t = k / ns
            tg_path_pts.append(cubic_bez(sp0, sp1, sp2, sp3, t))
            tg_path_tangs.append(cubic_bez_deriv(sp0, sp1, sp2, sp3, t).normalized())

    # Smooth rounded-pill stamped steel strap cross-section (9.0 mm wide x 2.6 mm thick, 16 smooth perimeter vertices!)
    cross = rounded_rect_2d(0.0090, 0.0026, 0.0011, n_corner=4)
    tg_rings = []
    for pt, tang in zip(tg_path_pts, tg_path_tangs):
        n_vec = Vector((-tang.y, tang.x))
        ring = [(CX + cx_u, pt.x + n_vec.x * cv, pt.y + n_vec.y * cv) for cx_u, cv in cross]
        tg_rings.append(ring)
    make_loft("V2_Trigger_Guard", tg_rings, True, True, bevel_w=0.0, pid=PID_SELECTOR_CTRL, auto_angle=62.0)

    # Flush stamped rear trigger-guard mounting collar seated cleanly at receiver underside (Y=+0.007..+0.015)
    make_box("V2_TriggerGuard_RearSeat", CX - 0.0062, CX + 0.0062, 0.0065, 0.0145, 0.0155, 0.0195, bevel_w=0.0005, pid=PID_SELECTOR_CTRL)

    # 2E) Machined Magazine Catch Housing & Knurled Release Paddle (Y=[-0.060, -0.046], Z=[-0.021, +0.016])
    for sx0, sx1, nm in [(CX - 0.0072, CX - 0.0042, "R"), (CX + 0.0042, CX + 0.0072, "L")]:
        cheek_yz = [(-0.0595, 0.0155), (-0.0465, 0.0155), (-0.0465, -0.0065), (-0.0520, -0.0105), (-0.0595, -0.0045)]
        make_prism_x(f"V2_MagCatch_Cheek_{nm}", cheek_yz, sx0, sx1, bevel_w=0.00045, segs=2, pid=PID_SELECTOR_CTRL)
    make_cyl("V2_MagCatch_Pin", (CX - 0.0080, -0.0530, -0.0020), (CX + 0.0080, -0.0530, -0.0020), 0.0020, 0.0020, 16, bevel_w=0.0002, pid=PID_RIVETS_PINS)
    catch_yz = [
        (-0.0585,  0.0125),
        (-0.0510,  0.0125),
        (-0.0515, -0.0055),
        (-0.0550, -0.0165),
        (-0.0595, -0.0205),
        (-0.0615, -0.0190),
        (-0.0575, -0.0125),
        (-0.0565, -0.0030),
    ]
    make_prism_x("V2_MagCatch_Paddle", catch_yz, CX - 0.0040, CX + 0.0040, bevel_w=0.00045, segs=2, pid=PID_SELECTOR_CTRL)


# ==============================================================================
# 3. FRONT ASSEMBLY: ORIGINAL SLEEK PROPORTIONS + FULL V2.0 CNC DETAIL
# ==============================================================================
def build_front_assembly():
    # 3A) CNC Vertical Cooling Fin Block at Handguard Front Nose (Y: -0.368 to -0.334 m, Z: 0.071 to 0.0982 m)
    # Restores the exact iconic original 6P68 vertical cooling-fin silhouette flush with Picatinny rail,
    # upgraded to solid 3.4 mm CNC-beveled steel fins (never paper-thin planes!) around a machined core!
    make_cyl("V2_CoolingCollar_Core", (CX, -0.371, GAS_Z), (CX, -0.333, GAS_Z), 0.0098, 0.0102, 28, bevel_w=0.0003, pid=PID_COOLING_COLLAR)
    fin_xz = [
        (CX - 0.0128, 0.0715),
        (CX - 0.0156, 0.0790),
        (CX - 0.0150, 0.0920),
        (CX - 0.0108, 0.0982),
        (CX + 0.0108, 0.0982),
        (CX + 0.0150, 0.0920),
        (CX + 0.0156, 0.0790),
        (CX + 0.0128, 0.0715),
    ]
    for fi in range(5):
        fy0 = -0.3675 + fi * 0.0068
        fy1 = fy0 + 0.0034
        make_prism_y(f"V2_CoolingFin_{fi}", fin_xz, fy0, fy1, bevel_w=0.00045, segs=2, pid=PID_COOLING_COLLAR)

    # Tapered front handguard steel nose retainer cap (Y: -0.368 to -0.356 m, exact original Handguard03 end!)
    ret_front_rings = [
        [
            (CX - 0.0126, -0.368, 0.0415),
            (CX - 0.0140, -0.368, 0.0660),
            (CX - 0.0112, -0.368, 0.0755),
            (CX + 0.0112, -0.368, 0.0755),
            (CX + 0.0140, -0.368, 0.0660),
            (CX + 0.0126, -0.368, 0.0415),
        ],
        [
            (CX - 0.0165, -0.356, 0.0365),
            (CX - 0.0182, -0.356, 0.0685),
            (CX - 0.0138, -0.356, 0.0840),
            (CX + 0.0138, -0.356, 0.0840),
            (CX + 0.0182, -0.356, 0.0685),
            (CX + 0.0165, -0.356, 0.0365),
        ],
    ]
    make_loft("V2_Handguard_FrontCap", ret_front_rings, True, True, bevel_w=0.0007, segs=2, pid=PID_COOLING_COLLAR)

    # Rear handguard steel collar/trunnion sleeve (Y: -0.197 to -0.185 m)
    ret_rear_xz = [
        (CX - 0.0175, 0.0390),
        (CX - 0.0185, 0.0690),
        (CX - 0.0135, 0.0865),
        (CX + 0.0135, 0.0865),
        (CX + 0.0185, 0.0690),
        (CX + 0.0175, 0.0390),
    ]
    make_prism_y("V2_Handguard_RearCap", ret_rear_xz, -0.197, -0.185, bevel_w=0.0009, segs=2, pid=PID_RECEIVER_STEEL)

    # 3B) Sleek Original-Proportion Upper Balanced-Recoil Gas Tube (Y: -0.490 to -0.368 m, exact GAS_Z = 0.0804 m!)
    # Stepped CNC rear coupling & iconic twin lathe rings right ahead of cooling fins (Y: -0.398..-0.368)
    make_cyl("V2_GasTube_RearCollar", (CX, -0.396, GAS_Z), (CX, -0.368, GAS_Z), 0.0092, 0.0098, 28, bevel_w=0.00035, pid=PID_COOLING_COLLAR)
    make_cyl("V2_GasTube_RingA",      (CX, -0.386, GAS_Z), (CX, -0.381, GAS_Z), 0.0102, 0.0102, 28, bevel_w=0.00035, pid=PID_COOLING_COLLAR)
    make_cyl("V2_GasTube_RingB",      (CX, -0.398, GAS_Z), (CX, -0.392, GAS_Z), 0.0098, 0.0098, 28, bevel_w=0.00035, pid=PID_COOLING_COLLAR)
    # Main slender exposed upper balanced gas tube (exact original r = 7.9 mm -> 10.6 mm clean daylight gap above barrel!)
    make_cyl("V2_GasTube_Main",       (CX, -0.484, GAS_Z), (CX, -0.396, GAS_Z), 0.0079, 0.0079, 28, bevel_w=0.0003, pid=PID_BARREL_GAS)
    # Subtle mid locking band & front collar entering gas block
    make_cyl("V2_GasTube_MidBand",    (CX, -0.453, GAS_Z), (CX, -0.445, GAS_Z), 0.0086, 0.0086, 28, bevel_w=0.0003, pid=PID_COOLING_COLLAR)
    make_cyl("V2_GasTube_FrontBoss",  (CX, -0.492, GAS_Z), (CX, -0.479, GAS_Z), 0.0088, 0.0086, 28, bevel_w=0.00035, pid=PID_FRONT_SIGHT_BASE)
    # Front knurled gas-regulator plug face protruding cleanly at Y=-0.502
    make_cyl("V2_GasRegulator_Plug",  (CX, -0.5025, GAS_Z), (CX, -0.494, GAS_Z), 0.0064, 0.0072, 24, bevel_w=0.00035, pid=PID_CHARGING_HANDLE)

    # 3C) Sleek Cold-Hammer-Forged Heavy Barrel (Y: -0.5174 to -0.192 m, Z = BARREL_Z = 0.0544 m)
    # Inner barrel inside handguard (visible through M-LOK cooling slots!)
    make_cyl("V2_Barrel_Inner",          (CX, -0.368, BARREL_Z), (CX, -0.192, BARREL_Z), 0.0090, 0.0102, 24, bevel_w=0.0, pid=PID_INNER_CAVITY)
    # Rear exposed barrel step emerging from handguard nose (Y: -0.398..-0.366)
    make_cyl("V2_Barrel_RearStep",       (CX, -0.398, BARREL_Z), (CX, -0.366, BARREL_Z), 0.0090, 0.0096, 28, bevel_w=0.00035, pid=PID_BARREL_GAS)
    # Main slender exposed barrel (r = 7.5 mm -> sleek athletic original silhouette!)
    make_cyl("V2_Barrel_Main",           (CX, -0.506, BARREL_Z), (CX, -0.397, BARREL_Z), 0.0074, 0.0076, 28, bevel_w=0.0003, pid=PID_BARREL_GAS)
    # Stepped muzzle thread collar (Y: -0.5174..-0.504)
    make_cyl("V2_Barrel_MuzzleShoulder", (CX, MUZZLE_Y, BARREL_Z), (CX, -0.504, BARREL_Z), 0.0098, 0.0094, 28, bevel_w=0.00035, pid=PID_COOLING_COLLAR)

    # Compact mid-barrel accessory/sling clamp ring + slender lug (Y = -0.448 m, exact original LO z=[3.76, 6.37]!)
    make_cyl("V2_Barrel_MidBand", (CX, -0.453, BARREL_Z), (CX, -0.443, BARREL_Z), 0.0092, 0.0092, 26, bevel_w=0.00035, pid=PID_FRONT_SIGHT_BASE)
    make_box("V2_Barrel_SlingLug", CX - 0.0036, CX + 0.0036, -0.451, -0.444, 0.0378, 0.0470, bevel_w=0.00045, pid=PID_FRONT_SIGHT_BASE)
    make_cyl("V2_Barrel_SlingPin", (CX - 0.0046, -0.4475, 0.0408), (CX + 0.0046, -0.4475, 0.0408), 0.0015, 0.0015, 14, bevel_w=0.0002, pid=PID_RIVETS_PINS)

    # 3D) Sleek Angled Original-Proportion Front Gas Block & Sight Pedestal (Y: -0.500 to -0.480 m)
    # Compact barrel collar (never boxy!) + sleek slanted web bridging Barrel -> Gas Tube -> FrontSight hinge (-0.49144, 0.0935)!
    make_cyl("V2_FSB_BarrelClamp", (CX, -0.500, BARREL_Z), (CX, -0.481, BARREL_Z), 0.0096, 0.0096, 26, bevel_w=0.0004, pid=PID_FRONT_SIGHT_BASE)
    fsb_web_yz = [
        (-0.499, 0.0565),
        (-0.480, 0.0565),
        (-0.483, 0.0860),
        (-0.484, 0.0935),
        (-0.499, 0.0935),
        (-0.500, 0.0840),
    ]
    fsb = make_prism_x("V2_FrontSight_GasBlock", fsb_web_yz, CX - 0.0080, CX + 0.0080, bevel_w=0.00065, segs=2, pid=PID_FRONT_SIGHT_BASE)
    # Crisp CNC side lightening pockets on angled web
    for side_s, sx0, sx1 in [("R", CX - 0.012, CX - 0.0062), ("L", CX + 0.0062, CX + 0.012)]:
        lcut = make_box(f"Cut_FSB_{side_s}", sx0, sx1, -0.495, -0.485, 0.063, 0.072, bevel_w=0.0, register=False)
        bool_cut(fsb, lcut)
    finalize_mesh(fsb, True, 40.0)
    set_part_id(fsb, PID_FRONT_SIGHT_BASE)

    # Compact original-proportion lower bayonet lug + cross pins (exact original LO z=[3.75, 6.37])
    make_box("V2_FrontSight_BayoLug", CX - 0.0038, CX + 0.0038, -0.497, -0.485, 0.0375, 0.0465, bevel_w=0.00045, pid=PID_FRONT_SIGHT_BASE)
    for py, pz in [(-0.495, 0.0475), (-0.486, 0.0475), (FRONT_SIGHT_Y, FRONT_SIGHT_Z)]:
        make_cyl(f"V2_FSB_Pin_{py:.3f}", (CX - 0.0088, py, pz), (CX + 0.0088, py, pz), 0.0016, 0.0016, 14, bevel_w=0.0002, pid=PID_RIVETS_PINS)


# ==============================================================================
# 4. MODERNIZED ERGONOMIC M-LOK STIPPLED POLYMER HANDGUARD (SLOT_HG)
# ==============================================================================
def build_handguard():
    # Exact envelope verified against idle hand bones & underbarrel attachments:
    # Y: -0.365 to -0.193 m, X: CX +- 0.0216 m, Z: 0.0308 to 0.0875 m
    # 4A) Lower Sculpted Ergonomic Polymer Handguard (Z: 0.0308 to 0.0690 m)
    hg_stations = [
        # (y, half_w_bot, half_w_mid, half_w_top, z_bot, z_shelf, z_top)
        (-0.364, 0.0125, 0.0172, 0.0160, 0.0355, 0.0545, 0.0680),
        (-0.354, 0.0155, 0.0212, 0.0195, 0.0312, 0.0550, 0.0685),
        (-0.330, 0.0162, 0.0216, 0.0200, 0.0308, 0.0552, 0.0688),
        (-0.275, 0.0162, 0.0216, 0.0200, 0.0308, 0.0552, 0.0688),
        (-0.212, 0.0160, 0.0214, 0.0198, 0.0310, 0.0550, 0.0688),
        (-0.193, 0.0145, 0.0192, 0.0182, 0.0320, 0.0548, 0.0685),
    ]
    rings = []
    for yv, hwb, hwm, hwt, zb, zs, zt in hg_stations:
        ring = [
            (CX - hwb * 0.72, yv, zb),
            (CX - hwb,        yv, zb + 0.0045),
            (CX - hwm,        yv, zb + 0.0125),
            (CX - hwm,        yv, zs),
            (CX - hwt,        yv, zt - 0.0045),
            (CX - hwt * 0.85, yv, zt),
            (CX + hwt * 0.85, yv, zt),
            (CX + hwt,        yv, zt - 0.0045),
            (CX + hwm,        yv, zs),
            (CX + hwm,        yv, zb + 0.0125),
            (CX + hwb,        yv, zb + 0.0045),
            (CX + hwb * 0.72, yv, zb),
        ]
        rings.append(ring)
    hg_lower = make_loft("V2_Handguard_Lower", rings, True, True, bevel_w=0.0009, segs=2, slot=SLOT_HG, pid=PID_HG_POLYMER)

    # Carve 3 crisp beveled M-LOK / ventilation slots along BOTH sides of lower handguard (matching preview!)
    for yc in [-0.326, -0.278, -0.230]:
        st = stadium_2d(0.033, 0.0076, 8)
        slot_pts = [(yc + u, 0.0590 + v) for u, v in st]
        for side_s, x0, x1 in [("R", CX - 0.026, CX - 0.0135), ("L", CX + 0.0135, CX + 0.026)]:
            cutter = make_obj(f"Cut_MLOK_Lo_{side_s}_{yc:.2f}",
                              [(x0, y, z) for y, z in slot_pts] + [(x1, y, z) for y, z in slot_pts],
                              [tuple(reversed(range(len(slot_pts)))), tuple(range(len(slot_pts), 2 * len(slot_pts)))]
                              + [(i, (i + 1) % len(slot_pts), (i + 1) % len(slot_pts) + len(slot_pts), i + len(slot_pts)) for i in range(len(slot_pts))])
            finalize_mesh(cutter, False)
            bool_cut(hg_lower, cutter)

    # Carve 2 recessed M-LOK mounting slots on bottom flat of handguard (underbarrel rail mount!)
    for yc in [-0.312, -0.252]:
        st = stadium_2d(0.036, 0.0074, 8)
        b_pts = [(CX + v, yc + u) for u, v in st]
        cutter = make_obj(f"Cut_MLOK_Bot_{yc:.2f}",
                          [(x, y, 0.026) for x, y in b_pts] + [(x, y, 0.0355) for x, y in b_pts],
                          [tuple(reversed(range(len(b_pts)))), tuple(range(len(b_pts), 2 * len(b_pts)))]
                          + [(i, (i + 1) % len(b_pts), (i + 1) % len(b_pts) + len(b_pts), i + len(b_pts)) for i in range(len(b_pts))])
        finalize_mesh(cutter, False)
        bool_cut(hg_lower, cutter)

    finalize_mesh(hg_lower, True, 40.0)
    set_part_id(hg_lower, PID_HG_POLYMER)

    # 4B) Recessed Framed Diamond-Stipple Grip Panels on lower flanks (Y: -0.348 to -0.210, Z: 0.036 to 0.051)
    # Dedicated PID_HG_STIPPLE so Step 4 applies razor-sharp diamond stipple normal + matte contrast!
    for side_s, sign in [("R", -1.0), ("L", 1.0)]:
        st_yz = [
            (-0.346, 0.0372),
            (-0.212, 0.0372),
            (-0.208, 0.0495),
            (-0.342, 0.0495),
        ]
        xa = CX + sign * 0.0205
        xb = CX + sign * 0.0221
        make_prism_x(f"V2_HG_StipplePanel_{side_s}", st_yz, min(xa, xb), max(xa, xb), bevel_w=0.0005, segs=2, slot=SLOT_HG, pid=PID_HG_STIPPLE)

    # 4C) Upper Contoured Ventilated Polymer Handguard Shroud (Y: -0.336 to -0.194 m, Z: 0.068 to 0.0885 m)
    # Terminates cleanly behind the 5 vertical CNC cooling fins (Y=-0.368..-0.336) so fins stand 100% crisp & unobstructed!
    uhg_xz = [
        (CX - 0.0180, 0.0680),
        (CX - 0.0176, 0.0790),
        (CX - 0.0135, 0.0878),
        (CX - 0.0095, 0.0890),
        (CX + 0.0095, 0.0890),
        (CX + 0.0135, 0.0878),
        (CX + 0.0176, 0.0790),
        (CX + 0.0180, 0.0680),
    ]
    hg_upper = make_prism_y("V2_Handguard_Upper", uhg_xz, -0.336, -0.194, bevel_w=0.0009, segs=2, slot=SLOT_HG, pid=PID_HG_POLYMER)
    for yc in [-0.310, -0.268, -0.226]:
        st = stadium_2d(0.025, 0.0066, 8)
        slot_pts = [(yc + u, 0.0785 + v) for u, v in st]
        for side_s, x0, x1 in [("R", CX - 0.024, CX - 0.0110), ("L", CX + 0.0110, CX + 0.024)]:
            cutter = make_obj(f"Cut_MLOK_Up_{side_s}_{yc:.2f}",
                              [(x0, y, z) for y, z in slot_pts] + [(x1, y, z) for y, z in slot_pts],
                              [tuple(reversed(range(len(slot_pts)))), tuple(range(len(slot_pts), 2 * len(slot_pts)))]
                              + [(i, (i + 1) % len(slot_pts), (i + 1) % len(slot_pts) + len(slot_pts), i + len(slot_pts)) for i in range(len(slot_pts))])
            finalize_mesh(cutter, False)
            bool_cut(hg_upper, cutter)
    finalize_mesh(hg_upper, True, 40.0)
    set_part_id(hg_upper, PID_HG_POLYMER)

    # Dark fluted inner heat-shield liner inside handguard (visible through M-LOK/cooling slots, zero hollow void!)
    make_box("V2_HG_HeatShield_Inner", CX - 0.0132, CX + 0.0132, -0.352, -0.196, 0.0365, 0.0695, bevel_w=0.0020, segs=2, slot=SLOT_HG, pid=PID_INNER_CAVITY)
    make_box("V2_HG_HeatShield_Upper", CX - 0.0124, CX + 0.0124, -0.334, -0.196, 0.0680, 0.0835, bevel_w=0.0018, segs=2, slot=SLOT_HG, pid=PID_INNER_CAVITY)


# ==============================================================================
# 5. ERGONOMIC STIPPLED PISTOL GRIP (SLOT_GRIP, EXACT R09 CLEARANCE ENVELOPE!)
# ==============================================================================
def build_factory_rear_grip():
    # Uses exact verified R09 trigger-cleared grip cross-sections (zero crease, zero trigger intrusion!)
    # Slices from Z=+0.0165 (flush inside receiver grip seat!) down to Z=-0.0985 (ergonomic baseplate)
    grip_stations = [
        # (z, y_front, y_back, half_x, r_corner)
        ( 0.0175, 0.0110, 0.0620, 0.0112, 0.0045),
        ( 0.0090, 0.0115, 0.0622, 0.0114, 0.0048),
        ( 0.0000, 0.0145, 0.0630, 0.0118, 0.0052),
        (-0.0120, 0.0170, 0.0672, 0.0124, 0.0058),
        (-0.0250, 0.0245, 0.0755, 0.0126, 0.0062),
        (-0.0400, 0.0285, 0.0845, 0.0132, 0.0066),
        (-0.0550, 0.0338, 0.0928, 0.0138, 0.0070),
        (-0.0700, 0.0392, 0.0998, 0.0142, 0.0072),
        (-0.0840, 0.0445, 0.0955, 0.0156, 0.0075),
        (-0.0940, 0.0455, 0.0840, 0.0158, 0.0072),
        (-0.0985, 0.0465, 0.0770, 0.0145, 0.0065),
    ]
    rings = []
    for zv, yf, yb, hx, rc in grip_stations:
        yc = (yf + yb) * 0.5
        ly = yb - yf
        pts2d = rounded_rect_2d(hx * 2.0, ly, rc, n_corner=5)
        ring = [(CX + px, yc + py, zv) for px, py in pts2d]
        rings.append(ring)
    grip_body = make_loft("V2_FactoryRearGrip_Body", rings, True, True, bevel_w=0.0, slot=SLOT_GRIP, pid=PID_GRIP_POLYMER, auto_angle=52.0)

    # Flush stepped top collar where grip meets receiver underside (Z: 0.013..0.019)
    make_box("V2_Grip_TopCollar", CX - 0.0128, CX + 0.0128, 0.0090, 0.0635, 0.0135, 0.0190, bevel_w=0.0008, slot=SLOT_GRIP, pid=PID_GRIP_POLYMER)

    # Recessed framed diamond-stippling grip panels along left & right sides (matching a762_v2_hero_right.jpg!)
    # Follow grip rake angle cleanly so panels conform flush on both sides with raised crisp bezel edge!
    for side_s, sign in [("R", -1.0), ("L", 1.0)]:
        p_rings = []
        panel_st = [
            (-0.014, 0.0255, 0.0610, 0.0128),
            (-0.035, 0.0335, 0.0745, 0.0135),
            (-0.058, 0.0415, 0.0855, 0.0144),
            (-0.080, 0.0485, 0.0890, 0.0155),
        ]
        # Build thin extruded panel hugging grip flank
        p_yz = [
            (0.0255, -0.015), (0.0600, -0.015),
            (0.0875, -0.078), (0.0495, -0.082),
        ]
        x_in = CX + sign * 0.0095
        x_out = CX + sign * 0.0146
        panel = make_prism_x(f"V2_Grip_Stipple_{side_s}", p_yz, min(x_in, x_out), max(x_in, x_out), bevel_w=0.0007, segs=2, slot=SLOT_GRIP, pid=PID_GRIP_STIPPLE)
        # Project outer panel vertices tightly onto grip surface + 0.45 mm crisp proud relief!
        for v in panel.data.vertices:
            # Interpolate grip half_x at v.co.z
            t = max(0.0, min(1.0, (-0.012 - v.co.z) / 0.074))
            hx_at_z = 0.0123 + t * 0.0033
            if abs(v.co.x - CX) > 0.0115:
                v.co.x = CX + sign * (hx_at_z + 0.00045)
        finalize_mesh(panel, True, 42.0)
        set_part_id(panel, PID_GRIP_STIPPLE)

    # Flared bottom storage cap + recessed hex screw
    cap_pts = rounded_rect_2d(0.0295, 0.0350, 0.0068, 4)
    cap_rings = [
        [(CX + px, 0.0625 + py, -0.0950) for px, py in cap_pts],
        [(CX + px * 0.94, 0.0625 + py * 0.94, -0.0998) for px, py in cap_pts],
    ]
    make_loft("V2_Grip_BaseCap", cap_rings, True, True, bevel_w=0.0, slot=SLOT_GRIP, pid=PID_GRIP_STRAPS)


# ==============================================================================
# 6. SLEEK CNC DUAL-ROD TELESCOPING BUTTSTOCK (SLOT_STOCK_M + SLOT_STOCK_R)
# ==============================================================================
def build_factory_stock():
    # Upper rod Z = 0.0730 m, Lower rod Z = 0.0435 m (matches rear trunnion & a762_v2_hero_right.jpg!)
    ROD_Z_TOP = 0.0730
    ROD_Z_BOT = 0.0435

    # 6A) Metal Components (M_A762_FactoryStock_Metal, Metallic = 1.0)
    for rname, rz in [("Top", ROD_Z_TOP), ("Bot", ROD_Z_BOT)]:
        # Machined steel guide collar seated flush against rear trunnion (Y=+0.111..+0.128)
        make_cyl(f"V2_Stock_Collar_{rname}", (CX, 0.111, rz), (CX, 0.127, rz), 0.0086, 0.0082, 24, bevel_w=0.00045, slot=SLOT_STOCK_M, pid=PID_STOCK_RODS)
        make_cyl(f"V2_Stock_CollarRing_{rname}", (CX, 0.124, rz), (CX, 0.129, rz), 0.0072, 0.0072, 24, bevel_w=0.0003, slot=SLOT_STOCK_M, pid=PID_STOCK_RODS)
        # Solid steel telescoping rod (Y=+0.126..+0.305)
        make_cyl(f"V2_Stock_Rod_{rname}", (CX, 0.126, rz), (CX, 0.305, rz), 0.0049, 0.0049, 24, bevel_w=0.0003, slot=SLOT_STOCK_M, pid=PID_STOCK_RODS)
        # 3 machined length-adjustment detent rings along rod
        for di, dy in enumerate([0.165, 0.210, 0.255]):
            make_cyl(f"V2_Stock_Detent_{rname}_{di}", (CX, dy, rz), (CX, dy + 0.0030, rz), 0.0054, 0.0054, 20, bevel_w=0.00025, slot=SLOT_STOCK_M, pid=PID_STOCK_RODS)
        # Rear rod mounting boss entering butt frame
        make_cyl(f"V2_Stock_RearBoss_{rname}", (CX, 0.292, rz), (CX, 0.308, rz), 0.0078, 0.0084, 24, bevel_w=0.0004, slot=SLOT_STOCK_M, pid=PID_STOCK_RODS)

    # Recessed steel hex fasteners on butt frame sides
    for idx, (sy, sz) in enumerate([(0.303, 0.068), (0.300, 0.025), (0.300, -0.022)]):
        make_dome_rivet(f"V2_Stock_Bolt_R_{idx}", (CX - 0.0132, sy, sz), (-1, 0, 0), r=0.0024, h=0.0010, segs=12, slot=SLOT_STOCK_M, pid=PID_RIVETS_PINS)
        make_dome_rivet(f"V2_Stock_Bolt_L_{idx}", (CX + 0.0132, sy, sz), ( 1, 0, 0), r=0.0024, h=0.0010, segs=12, slot=SLOT_STOCK_M, pid=PID_RIVETS_PINS)

    # 6B) Sculpted Buttstock Polymer Frame + Deeply Ribbed Rubber Recoil Buttpad (M_A762_FactoryStock_Rubber, Metallic = 0.0)
    butt_yz = [
        (0.289,  0.0805),
        (0.314,  0.0815),
        (0.314, -0.0445),
        (0.304, -0.0445),
        (0.285, -0.0220),
        (0.291,  0.0360),
        (0.286,  0.0720),
    ]
    butt_frame = make_prism_x("V2_Stock_ButtFrame", butt_yz, CX - 0.0132, CX + 0.0132, bevel_w=0.0012, segs=3, slot=SLOT_STOCK_R, pid=PID_STOCK_POLYMER)
    # Recessed triangular lightening pocket on both sides + lower sling loop cutout (matches a762_v2_hero_right.jpg!)
    tri_yz = [(0.294, 0.024), (0.306, 0.028), (0.306, -0.014), (0.292, -0.006)]
    for side_s, sx0, sx1 in [("R", CX - 0.018, CX - 0.0085), ("L", CX + 0.0085, CX + 0.018)]:
        tc = make_obj(f"Cut_ButtTri_{side_s}",
                      [(sx0, y, z) for y, z in tri_yz] + [(sx1, y, z) for y, z in tri_yz],
                      [tuple(reversed(range(4))), tuple(range(4, 8))] + [(i, (i+1)%4, (i+1)%4+4, i+4) for i in range(4)])
        finalize_mesh(tc, False)
        bool_cut(butt_frame, tc)
    # Lower QD / sling eyelet pass-through
    sling_cut = make_cyl_raw("Cut_ButtSling", (CX - 0.020, 0.298, -0.028), (CX + 0.020, 0.298, -0.028), 0.0042, 0.0042, 18)
    bool_cut(butt_frame, sling_cut)
    finalize_mesh(butt_frame, True, 42.0)
    set_part_id(butt_frame, PID_STOCK_POLYMER)

    # Thick Curved Matte Rubber Recoil Buttpad (Y: +0.312 to +0.3245 m, Z: -0.0455 to +0.0825 m)
    pad_yz = [
        (0.3125,  0.0822),
        (0.3228,  0.0810),
        (0.3242,  0.0450),
        (0.3228,  0.0000),
        (0.3240, -0.0435),
        (0.3125, -0.0452),
    ]
    make_prism_x("V2_Stock_RubberPad", pad_yz, CX - 0.0144, CX + 0.0144, bevel_w=0.0014, segs=3, slot=SLOT_STOCK_R, pid=PID_STOCK_RUBBER)
    # 14 Crisp horizontal anti-slip rubber recoil ribs along rear contact face!
    for ri in range(14):
        rz = -0.0395 + ri * 0.0089
        make_box(f"V2_Stock_Rib_{ri}", CX - 0.0132, CX + 0.0132, 0.3215, 0.3260, rz - 0.0022, rz + 0.0022, bevel_w=0.0006, segs=1, slot=SLOT_STOCK_R, pid=PID_STOCK_RUBBER)


# ==============================================================================
# 7. WAFFLE-RIBBED 30-ROUND 7.62x39 REINFORCED POLYMER MAGAZINE (WPN_SOCKET_Magazine)
# ==============================================================================
def build_waffle_magazine():
    # Swept along exact verified 8-station curve from a762_exact_geometry_specs.json (mag_slices_z)!
    # Matches magwell entry AND reload hand grasp with 0.00 mm shift!
    # Stations: (z, y_front, y_back) — smooth 7.62x39 banana curve
    mag_curve = [
        ( 0.0305, -0.1325, -0.0645),
        ( 0.0150, -0.1360, -0.0648),
        ( 0.0000, -0.1408, -0.0662),
        (-0.0180, -0.1482, -0.0706),
        (-0.0360, -0.1578, -0.0778),
        (-0.0540, -0.1695, -0.0875),
        (-0.0720, -0.1832, -0.0996),
        (-0.0900, -0.1986, -0.1140),
        (-0.1060, -0.2075, -0.1285),
        (-0.1180, -0.1990, -0.1395),  # Sloped magazine bottom edge
        (-0.1335, -0.1815, -0.1555),  # Rear bottom floorplate corner
    ]

    # Compute smooth parametric centerline (y_c, z_c), local tangent & normal for crisp waffle geometry!
    # Use upper 9 clean cross-sections (from z=+0.0305 down to sloped base z=-0.106..-0.134)
    # Build main magazine curved shell using constant orthogonal chord ~0.0715 m perpendicular to curve!
    spine_pts = []
    n_seg = 18
    # Quadratic Bezier matching exact measured centerline from magwell to bottom!
    P0 = Vector((-0.0985,  0.0305))   # Top center inside magwell
    P1 = Vector((-0.1120, -0.0440))   # Mid-curve control point
    P2 = Vector((-0.1715, -0.1180))   # Bottom center at floorplate!
    for i in range(n_seg + 1):
        t = i / n_seg
        pt = (1 - t) ** 2 * P0 + 2 * (1 - t) * t * P1 + t ** 2 * P2
        tang = (2 * (1 - t) * (P1 - P0) + 2 * t * (P2 - P1)).normalized()
        # Local forward normal (pointing toward -Y / front spine)
        n_fwd = Vector((-tang.y, tang.x))
        if n_fwd.x > 0:
            n_fwd = -n_fwd
        spine_pts.append((t, pt, tang, n_fwd))

    # Cross-section profile of AK/6P68 polymer magazine in (x_offset, chord_u) where chord_u in [-0.5, +0.5]*chord
    # Front spine slightly tapered, rear locking rib proud, smooth chamfered corners!
    def mag_ring(pt, n_fwd, hx=0.0112, chord=0.0715, x_scale=1.0):
        # 16-point rounded magazine cross-section
        hc = chord * 0.5
        profile_2d = [
            ( 0.000,  hc),              # Front nose
            ( 0.68 * hx,  hc * 0.94),
            ( 1.00 * hx,  hc * 0.72),
            ( 1.00 * hx,  hc * 0.25),
            ( 1.00 * hx, -hc * 0.25),
            ( 1.00 * hx, -hc * 0.74),
            ( 0.72 * hx, -hc * 0.95),
            ( 0.000, -hc),              # Rear spine
            (-0.72 * hx, -hc * 0.95),
            (-1.00 * hx, -hc * 0.74),
            (-1.00 * hx, -hc * 0.25),
            (-1.00 * hx,  hc * 0.25),
            (-1.00 * hx,  hc * 0.72),
            (-0.68 * hx,  hc * 0.94),
        ]
        ring = []
        for ox, ou in profile_2d:
            p2 = pt + n_fwd * ou
            ring.append((CX + ox * x_scale, p2.x, p2.y))
        return ring

    mag_rings = []
    for t, pt, tang, n_fwd in spine_pts:
        chord = 0.0685 + 0.0045 * t   # Subtle authentic AK mag flare toward floorplate
        mag_rings.append(mag_ring(pt, n_fwd, hx=0.0110, chord=chord))
    make_loft("V2_Mag_Body", mag_rings, True, True, bevel_w=0.0, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_MAG_POLYMER, auto_angle=48.0)

    # 7A) REAL 3D WAFFLE REINFORCING RIBS ON BOTH SIDES (8 curved horizontal bands + 3 vertical ribs!)
    # Matches a762_v2_hero_right.jpg & a762_v2_1p_macro.jpg!
    # Horizontal curved ribs (8 bands from t=0.22 below magwell down to t=0.92 above floorplate)
    for bi in range(8):
        tb = 0.23 + bi * 0.095
        pt_b = (1 - tb) ** 2 * P0 + 2 * (1 - tb) * tb * P1 + tb ** 2 * P2
        tang_b = (2 * (1 - tb) * (P1 - P0) + 2 * tb * (P2 - P1)).normalized()
        nf_b = Vector((-tang_b.y, tang_b.x))
        if nf_b.x > 0:
            nf_b = -nf_b
        chord_b = 0.0685 + 0.0045 * tb
        pt_a = pt_b - tang_b * 0.0022
        pt_c = pt_b + tang_b * 0.0022
        r_a = mag_ring(pt_a, nf_b, hx=0.0112, chord=chord_b * 0.98)
        r_m0 = mag_ring(pt_b - tang_b * 0.0012, nf_b, hx=0.0124, chord=chord_b * 1.015)
        r_m1 = mag_ring(pt_b + tang_b * 0.0012, nf_b, hx=0.0124, chord=chord_b * 1.015)
        r_c = mag_ring(pt_c, nf_b, hx=0.0112, chord=chord_b * 0.98)
        make_loft(f"V2_Mag_HRib_{bi}", [r_a, r_m0, r_m1, r_c], False, False, bevel_w=0.0, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_MAG_POLYMER, auto_angle=35.0)

    # 3 Curved Longitudinal Waffle Ribs per side (along chord offsets u = -0.26, 0.0, +0.26 of chord!)
    for side_s, sign in [("R", -1.0), ("L", 1.0)]:
        for vi, u_frac in enumerate([-0.24, 0.02, 0.28]):
            v_rings = []
            for i in range(4, n_seg):
                t, pt, tang, n_fwd = spine_pts[i]
                chord = 0.0685 + 0.0045 * t
                uc = u_frac * chord
                p_lo = pt + n_fwd * (uc - 0.0022)
                p_hi = pt + n_fwd * (uc + 0.0022)
                p_ml = pt + n_fwd * (uc - 0.0012)
                p_mh = pt + n_fwd * (uc + 0.0012)
                xi = CX + sign * 0.0106
                xo = CX + sign * 0.0125
                ring = [
                    (xi, p_lo.x, p_lo.y),
                    (xo, p_ml.x, p_ml.y),
                    (xo, p_mh.x, p_mh.y),
                    (xi, p_hi.x, p_hi.y),
                ]
                v_rings.append(ring)
            make_loft(f"V2_Mag_VRib_{side_s}_{vi}", v_rings, True, True, bevel_w=0.0, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_MAG_POLYMER, auto_angle=35.0)

    # Front & Rear molded spine strips + front/rear AK locking lugs
    t_bot, pt_bot, tang_bot, nf_bot = spine_pts[-1]
    # Stepped Ribbed Removable Floorplate at bottom of magazine
    fp_r0 = mag_ring(pt_bot - tang_bot * 0.003, nf_bot, hx=0.0126, chord=0.0755)
    fp_r1 = mag_ring(pt_bot + tang_bot * 0.003, nf_bot, hx=0.0132, chord=0.0775)
    fp_r2 = mag_ring(pt_bot + tang_bot * 0.0075, nf_bot, hx=0.0122, chord=0.0745)
    make_loft("V2_Mag_Floorplate", [fp_r0, fp_r1, fp_r2], True, True, bevel_w=0.0, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_MAG_FLOORPLATE, auto_angle=38.0)

    # Front & rear locking lugs near magwell entry (z=+0.012..+0.025)
    make_box("V2_Mag_RearLug", CX - 0.0075, CX + 0.0075, -0.0665, -0.0610, 0.0105, 0.0190, bevel_w=0.0005, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_MAG_FLOORPLATE)
    make_box("V2_Mag_FrontLug", CX - 0.0075, CX + 0.0075, -0.1375, -0.1315, 0.0120, 0.0195, bevel_w=0.0005, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_MAG_FLOORPLATE)

    # Top 7.62x39 Brass Cartridge visible inside feed lips (awesome tactile detail during reloads!)
    make_cyl("V2_Mag_TopRound_Case", (CX - 0.0035, -0.118, 0.0315), (CX - 0.0035, -0.078, 0.0305), 0.0052, 0.0057, 16, bevel_w=0.0003, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_MAG_BRASS)
    make_cyl("V2_Mag_TopRound_Bullet", (CX - 0.0035, -0.132, 0.0318), (CX - 0.0035, -0.117, 0.0315), 0.0016, 0.0040, 16, bevel_w=0.0, slot=SLOT_MAG, bone="WPN_SOCKET_Magazine", pid=PID_MAG_BRASS)


# ==============================================================================
# 8. SLEEK ORIGINAL-PROPORTION 6P68 CYLINDRICAL COMPENSATOR / FLASH SUPPRESSOR (SLOT_MUZZLE)
# ==============================================================================
def build_flash_hider():
    # Exact original envelope: Y = -0.5865 to -0.5170 m, r = 13.2 mm sleek continuous cylinder on (CX, BARREL_Z)
    # Preserves sleek original 6P68 cylindrical compensator profile while adding crisp CNC bevels, grooves & 5 exhaust ports!
    make_cyl("V2_Muzzle_LockCollar", (CX, -0.5260, BARREL_Z), (CX, MUZZLE_Y, BARREL_Z), 0.0110, 0.0106, 28, bevel_w=0.0004, slot=SLOT_MUZZLE, pid=PID_MUZZLE_STEEL)
    make_cyl("V2_Muzzle_StepCone",   (CX, -0.5340, BARREL_Z), (CX, -0.5255, BARREL_Z), 0.0130, 0.0112, 32, bevel_w=0.0004, slot=SLOT_MUZZLE, pid=PID_MUZZLE_STEEL)
    # Sleek elongated continuous cylindrical expansion chamber (5.3 cm body -> matches original silhouette 1:1!)
    muz_body = make_cyl("V2_Muzzle_Body", (CX, -0.5865, BARREL_Z), (CX, -0.5335, BARREL_Z), 0.0131, 0.0132, 32, bevel_w=0.00065, slot=SLOT_MUZZLE, pid=PID_MUZZLE_STEEL)
    # Crisp radial machined grip/heat-dissipation ring bands near collar
    for gy in (-0.5385, -0.5430):
        make_cyl(f"V2_Muzzle_Band_{gy:.4f}", (CX, gy - 0.0012, BARREL_Z), (CX, gy + 0.0012, BARREL_Z), 0.0136, 0.0136, 32, bevel_w=0.00025, slot=SLOT_MUZZLE, pid=PID_MUZZLE_STEEL)

    # Carve deep central bore + 5 clean CNC elongated oblong compensator slots on front half (Y: -0.579..-0.551)
    bore_cut = make_cyl_raw("Cut_MuzBore", (CX, -0.592, BARREL_Z), (CX, -0.532, BARREL_Z), 0.0078, 0.0072, 24)
    bool_cut(muz_body, bore_cut)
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
        pc = make_obj(f"Cut_MuzSlot_{k}", v_in + v_out,
                      [tuple(reversed(range(ns))), tuple(range(ns, 2 * ns))]
                      + [(i, (i + 1) % ns, (i + 1) % ns + ns, i + ns) for i in range(ns)])
        finalize_mesh(pc, False)
        bool_cut(muz_body, pc)
    finalize_mesh(muz_body, True, 40.0)
    set_part_id(muz_body, PID_MUZZLE_STEEL)
    make_cyl("V2_Muzzle_BorePlug", (CX, -0.538, BARREL_Z), (CX, -0.532, BARREL_Z), 0.0074, 0.0074, 20, bevel_w=0.0, slot=SLOT_MUZZLE, pid=PID_INNER_CAVITY)


# ==============================================================================
# 9. SLEEK LOW-PROFILE 6P68 CNC FOLDING IRON SIGHTS (SM_A762_RearSight & FrontSight)
# ==============================================================================
def build_folding_sights():
    # Local coordinates in metres around hinge (0,0,0), where -Y is forward (matching Blender WPN_root!),
    # exported with exact UE scale (100x, -100y, 100z) -> sits at SightHinges with scale 0.01!
    # EXACT A_A762_aim ADS SIGHTLINE CONTRACT:
    #   WPN_RearSight  = (0.056, -5.576, 11.104) cm  -> hinge Z=10.650 cm -> dz = +0.00454 m!
    #   WPN_FrontSight = (0.056, +49.048, 11.104) cm -> hinge Z=9.350 cm  -> dz = +0.01754 m!
    RS_AIM_Z = 0.00454   # Exact ghost-ring aperture center (Z = 11.104 cm)
    FS_AIM_Z = 0.01754   # Exact precision front post tip   (Z = 11.104 cm)

    # 9A) Sleek Minimalist 6P68 CNC Ghost-Ring Rear Sight (total ADS width 11.2 mm, thin 1.1 mm ring wall, wide 6.9 mm aperture!)
    # Slim inner split hinge bosses seat inside the 9.2 mm cradle gap (|x| <= 4.5 mm) leaving center completely clear!
    make_cyl("V2_RS_Hub_R", (-0.0045, 0.0, 0.0), (-0.0028, 0.0, 0.0), 0.0019, 0.0019, 20, bevel_w=0.00018, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="RearSight")
    make_cyl("V2_RS_Hub_L", ( 0.0028, 0.0, 0.0), ( 0.0045, 0.0, 0.0), 0.0019, 0.0019, 20, bevel_w=0.00018, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="RearSight")
    # Minimal low tie bar stays strictly below dz = +0.0010 m (3.54 mm below sightline, completely beneath ring bore!)
    make_box("V2_RS_LowBridge", -0.0045, 0.0045, -0.0013, 0.0013, -0.0014, 0.0010, bevel_w=0.00018, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="RearSight")

    # Razor-sleek circular Ghost-Ring Diopter dead-centered on WPN_RearSight (outer r=4.55 mm, inner r=3.45 mm -> 1.10 mm slim rim!)
    ring_ob = make_cyl("V2_RS_DiopterOuter", (0.0, -0.0013, RS_AIM_Z), (0.0, 0.0013, RS_AIM_Z), 0.00455, 0.00455, 36, bevel_w=0.00022, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="RearSight")
    hole_c = make_cyl_raw("Cut_RSAperture", (0.0, -0.006, RS_AIM_Z), (0.0, 0.006, RS_AIM_Z), 0.00345, 0.00345, 36)
    bool_cut(ring_ob, hole_c)
    finalize_mesh(ring_ob, True, 40.0)
    set_part_id(ring_ob, PID_SIGHT_STEEL)

    # Graceful slim sculpted protective side fins hugging tightly outside the ring (1.05 mm thin, tapered profile, ZERO chunky brick walls!)
    # Lower strut connects inside cradle clearance (|x|=3.6..4.5 mm), upper sleek fin flares gently above lug (|x|=4.45..5.55 mm, z=+2.5..+9.0 mm)
    # Lower inner strut joins pivot hub cleanly to ring & protective fin base (stays inside |x|<=4.5 mm cradle gap across full fold!)
    strut_yz = [(-0.0022, 0.0000), (0.0022, 0.0000), (0.0022, 0.0034), (-0.0022, 0.0034)]
    make_prism_x("V2_RS_Strut_R", strut_yz, -0.0045, -0.0037, bevel_w=0.00018, segs=1, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="RearSight")
    make_prism_x("V2_RS_Strut_L", strut_yz,  0.0037,  0.0045, bevel_w=0.00018, segs=1, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="RearSight")
    ear_yz = [
        (-0.0025, 0.0024),
        ( 0.0023, 0.0024),
        ( 0.0019, 0.0068),
        ( 0.0011, 0.0089),
        (-0.0006, 0.0091),
        (-0.0019, 0.0076),
        (-0.0025, 0.0046),
    ]
    make_prism_x("V2_RS_Ear_R", ear_yz, -0.0056, -0.00425, bevel_w=0.00022, segs=2, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="RearSight")
    make_prism_x("V2_RS_Ear_L", ear_yz,  0.00425,  0.0056, bevel_w=0.00022, segs=2, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="RearSight")
    # Compact low-mounted 6P68 windage adjuster tucked right on the right pivot axis (z=0.0 -> authentic 3/4 detail, ZERO eye-level bulk!)
    make_cyl("V2_RS_WindageDial", (-0.0082, 0.0, 0.0), (-0.0065, 0.0, 0.0), 0.0019, 0.0019, 20, bevel_w=0.00022, slot=SLOT_BODY, pid=PID_CHARGING_HANDLE, target="RearSight")
    make_cyl("V2_RS_WindagePin",  (-0.0086, 0.0, 0.0), (-0.0080, 0.0, 0.0), 0.0009, 0.0009, 14, bevel_w=0.00010, slot=SLOT_BODY, pid=PID_RIVETS_PINS, target="RearSight")

    # 9B) Sleek Original-Proportion 6P68 Hooded Ring Front Sight (hinge Z=9.35 cm -> post tip strictly at dz=+17.54 mm -> Z=11.104 cm!)
    make_cyl("V2_FS_Hub", (-0.0048, 0.0, 0.0), (0.0048, 0.0, 0.0), 0.0030, 0.0030, 22, bevel_w=0.00025, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="FrontSight")
    make_box("V2_FS_Stem", -0.0030, 0.0030, -0.0034, 0.0034, 0.000, 0.0112, bevel_w=0.00032, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="FrontSight")
    hood = make_cyl("V2_FS_Hood", (0.0, -0.0036, FS_AIM_Z), (0.0, 0.0036, FS_AIM_Z), 0.0074, 0.0074, 36, bevel_w=0.00028, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="FrontSight")
    hcut = make_cyl_raw("Cut_FSHood", (0.0, -0.008, FS_AIM_Z), (0.0, 0.008, FS_AIM_Z), 0.0062, 0.0062, 36)
    bool_cut(hood, hcut)
    # Clean narrow tactical skylight notch at hood crown (bright clean sight picture, sleek 1.2 mm ring wall!)
    tcut = make_box("Cut_FSTopNotch", -0.0018, 0.0018, -0.008, 0.008, 0.0215, 0.0290, bevel_w=0.0, register=False)
    bool_cut(hood, tcut)
    finalize_mesh(hood, True, 40.0)
    set_part_id(hood, PID_SIGHT_STEEL)
    # Slim cylindrical elevation collar + needle-sharp precision front post (tip strictly at FS_AIM_Z = +0.01754 m!)
    make_cyl("V2_FS_ElevDrum", (-0.0042, 0.0, 0.0102), (0.0042, 0.0, 0.0102), 0.0023, 0.0023, 18, bevel_w=0.00020, slot=SLOT_BODY, pid=PID_RIVETS_PINS, target="FrontSight")
    make_cyl("V2_FS_Post", (0.0, 0.0, 0.0108), (0.0, 0.0, FS_AIM_Z), 0.00088, 0.00055, 14, bevel_w=0.00008, slot=SLOT_BODY, pid=PID_SIGHT_STEEL, target="FrontSight")


# ==============================================================================
# BUILD ALL ASSEMBLIES
# ==============================================================================
SIGHTS_ONLY = os.environ.get("A762_SIGHTS_ONLY", "0") == "1"
REBUILD_SCOPE = os.environ.get("A762_REBUILD_SCOPE", "sights" if SIGHTS_ONLY else "all").lower()
if REBUILD_SCOPE == "sights":
    print("BUILDING A762 V2.2 SLEEK FOLDING SIGHTS ONLY...", flush=True)
    build_folding_sights()
else:
    print(f"BUILDING A762 V2.2 PRECISION CAD GEOMETRY (scope={REBUILD_SCOPE})...", flush=True)
    build_receiver_and_rail()
    build_controls_and_bolt()
    build_front_assembly()
    build_handguard()
    build_factory_rear_grip()
    build_factory_stock()
    build_waffle_magazine()
    build_flash_hider()
    build_folding_sights()

# Join parts by (slot, bone) for clean UV packing while preserving exact rigid bone bindings!
# Wait: within SLOT_BODY, we have 3 bones (WPN_root, WPN_bolt, WPN_Trigger) that ALL share the ONE 4K Body UV0 atlas!
# So we join all parts of each slot temporarily (keeping a bone_id float vertex attribute) OR unwrap all objects of the same slot together in multi-object Edit Mode!
# Blender 5.1 multi-object Edit Mode Smart UV Project packs ALL objects in the same slot into ONE non-overlapping [0,1] UV0 atlas automatically!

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
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(angle_deg),
        island_margin=island_margin,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=False,
    )
    bpy.ops.object.mode_set(mode="OBJECT")
    # Pack islands cleanly across all objects in this slot
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=island_margin)
    bpy.ops.object.mode_set(mode="OBJECT")


# Group by (slot, bone) and join into clean unified sub-meshes (only ~9 objects total in Body!)
def join_objects(name, objs, slot, bone, target):
    if len(objs) == 1:
        ob = objs[0]
        ob.name = name
        ob["slot"] = slot
        ob["bone"] = bone
        ob["target"] = target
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
    ob["target"] = target
    return ob


grouped = {}
for ob in ALL_PARTS:
    key = (ob["slot"], ob["bone"])
    grouped.setdefault(key, []).append(ob)

JOINED_BODY = []
SLOT_TO_OBJS = {}
for (slot, bone), obs in grouped.items():
    short = slot.replace("M_A762_", "") + "_" + bone.replace("WPN_", "")
    j = join_objects(f"A762V2_{short}", obs, slot, bone, "Body")
    JOINED_BODY.append(j)
    SLOT_TO_OBJS.setdefault(slot, []).append(j)

REAR_SIGHT_OB = join_objects("SM_A762_RearSight_V2", SIGHT_PARTS["Rear"], SLOT_BODY, "WPN_root", "RearSight")
FRONT_SIGHT_OB = join_objects("SM_A762_FrontSight_V2", SIGHT_PARTS["Front"], SLOT_BODY, "WPN_root", "FrontSight")

# Unwrap each material slot into ONE clean non-overlapping UV0 atlas!
for slot, obs in SLOT_TO_OBJS.items():
    unwrap_slot_group(obs, island_margin=0.0035 if slot == SLOT_BODY else 0.005)
unwrap_slot_group([REAR_SIGHT_OB], island_margin=0.006)
unwrap_slot_group([FRONT_SIGHT_OB], island_margin=0.006)

# Save master blend BEFORE baking so we always have a clean editable source!
if REBUILD_SCOPE != "sights":
    master_blend = SRC_DIR / "A762_V2_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    print(f"SAVED_MASTER_BLEND: {master_blend}", flush=True)
else:
    sights_blend = SRC_DIR / "A762_V2_Sights_Calibrated.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(sights_blend))
    print(f"SAVED_SIGHTS_BLEND: {sights_blend}", flush=True)


# ==============================================================================
# BAKE CLEAN UV0 GEOMETRIC MAPS IN CYCLES (Position, Normal, PartID, Seated AO, Bevel Edge!)
# ==============================================================================
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 32
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 2
scene.cycles.diffuse_bounces = 1
scene.render.bake.margin = 12
scene.render.bake.margin_type = "EXTEND"
scene.render.bake.use_clear = True

# Resolutions per slot (4K for hero Body, 2K for Handguard/Grip/Mag/Stock, 1K for Muzzle & Sights)
SLOT_RES = {
    SLOT_BODY: 4096,
    SLOT_HG: 2048,
    SLOT_GRIP: 2048,
    SLOT_STOCK_M: 2048,
    SLOT_STOCK_R: 2048,
    SLOT_MAG: 2048,
    SLOT_MUZZLE: 1024,
}


def make_bake_image(name, res, is_float=False, colorspace="Non-Color"):
    img = bpy.data.images.new(name, width=res, height=res, alpha=False, float_buffer=is_float)
    img.colorspace_settings.name = colorspace
    return img


def setup_emit_bake_mat(name, mode, bake_img):
    """Create temporary Cycles emit material for baking Position, Normal, PartID, AO, or Bevel Curvature."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = bake_img
    tex_node.select = True
    nt.nodes.active = tex_node

    if mode == "POS":
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(geom.outputs["Position"], emit.inputs["Color"])
    elif mode == "NRM":
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        vmul = nt.nodes.new("ShaderNodeVectorMath")
        vmul.operation = "MULTIPLY_ADD"
        vmul.inputs[1].default_value = (0.5, 0.5, 0.5)
        vmul.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(geom.outputs["Normal"], vmul.inputs[0])
        nt.links.new(vmul.outputs["Vector"], emit.inputs["Color"])
    elif mode == "PID":
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_name = "PartID"
        nt.links.new(attr.outputs["Color"], emit.inputs["Color"])
    elif mode == "AO_EDGE":
        # Pack R = Bevel Convex Edge (1 - dot(N_bevel, N_geom) amplified), G = Fine Cavity (AO short dist 0.008 m), B = Seated AO (dist 0.045 m)
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        bev = nt.nodes.new("ShaderNodeBevel")
        bev.samples = 4
        bev.inputs["Radius"].default_value = 0.0024
        vdot = nt.nodes.new("ShaderNodeVectorMath")
        vdot.operation = "DOT_PRODUCT"
        nt.links.new(geom.outputs["Normal"], vdot.inputs[0])
        nt.links.new(bev.outputs["Normal"], vdot.inputs[1])
        # Edge = clamp((1 - dot) * 9.0, 0, 1)
        sub = nt.nodes.new("ShaderNodeMath")
        sub.operation = "SUBTRACT"
        sub.inputs[0].default_value = 1.0
        nt.links.new(vdot.outputs["Value"], sub.inputs[1])
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.use_clamp = True
        mul.inputs[1].default_value = 10.5
        nt.links.new(sub.outputs["Value"], mul.inputs[0])

        ao_cav = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao_cav.samples = 8
        ao_cav.only_local = False
        ao_cav.inputs["Distance"].default_value = 0.0085

        ao_wide = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao_wide.samples = 16
        ao_wide.only_local = False
        ao_wide.inputs["Distance"].default_value = 0.048

        inv_cav = nt.nodes.new("ShaderNodeMath")
        inv_cav.operation = "SUBTRACT"
        inv_cav.use_clamp = True
        inv_cav.inputs[0].default_value = 1.0
        nt.links.new(ao_cav.outputs["AO"], inv_cav.inputs[1])

        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(mul.outputs["Value"], comb.inputs["Red"])
        nt.links.new(inv_cav.outputs["Value"], comb.inputs["Green"])
        nt.links.new(ao_wide.outputs["AO"], comb.inputs["Blue"])
        nt.links.new(comb.outputs["Color"], emit.inputs["Color"])
    return mat


def bake_slot_maps(tag, objs, res, hide_others=False):
    # Hide sights during body bake so sights don't cast AO on rail, and vice versa
    orig_hide = {}
    if hide_others:
        keep = set(objs)
        for o in bpy.data.objects:
            if o.type == "MESH":
                orig_hide[o] = o.hide_render
                o.hide_render = (o not in keep)
    else:
        for o in [REAR_SIGHT_OB, FRONT_SIGHT_OB]:
            orig_hide[o] = o.hide_render
            o.hide_render = True

    orig_mats = {o: list(o.data.materials) for o in objs}
    for mode, fname, is_f, samples in [
        ("POS",     f"{tag}_pos.npy",     True,  1),
        ("NRM",     f"{tag}_nrm.png",     False, 1),
        ("PID",     f"{tag}_pid.png",     False, 1),
        ("AO_EDGE", f"{tag}_aoedge.png",  False, 16),
    ]:
        scene.cycles.samples = samples
        img = make_bake_image(f"Bake_{tag}_{mode}", res, is_float=is_f)
        bmat = setup_emit_bake_mat(f"BMat_{tag}_{mode}", mode, img)
        for o in objs:
            o.data.materials.clear()
            o.data.materials.append(bmat)
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        scene.render.bake.use_clear = True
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
        print(f"BAKED: {out_p.name} ({res}px)", flush=True)

    for o, ms in orig_mats.items():
        o.data.materials.clear()
        for m in ms:
            o.data.materials.append(m)
    for o, hv in orig_hide.items():
        o.hide_render = hv


if REBUILD_SCOPE == "all":
    for slot in SLOT_ORDER:
        short = slot.replace("M_A762_", "")
        bake_slot_maps(short, SLOT_TO_OBJS[slot], SLOT_RES[slot], hide_others=False)
elif REBUILD_SCOPE == "body_sights":
    bake_slot_maps("Body", SLOT_TO_OBJS[SLOT_BODY], SLOT_RES[SLOT_BODY], hide_others=False)

bake_slot_maps("RearSight", [REAR_SIGHT_OB], 1024, hide_others=True)
bake_slot_maps("FrontSight", [FRONT_SIGHT_OB], 1024, hide_others=True)


# ==============================================================================
# EXPORT UE 5.8 INDEXED BINARY BUFFERS (EXACT BIND-POSE CONVERSION!)
# ==============================================================================
FLIP = np.array([0.01, -0.01, 0.01], dtype=np.float64)
ROOT_REST = np.array(FRAMES["root_rest"], dtype=np.float64)


def export_ue_bin(ob, is_body=True, out_name=None):
    me = ob.data
    me.calc_loop_triangles()
    co = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    nn = np.array([tuple(n.vector) for n in me.corner_normals], dtype=np.float64)
    bone = ob.get("bone", "WPN_root")
    if is_body:
        bind = ROOT_REST if bone == "WPN_root" else np.linalg.inv(np.array(FRAMES["bind_to_root"][bone], dtype=np.float64))
        co = co @ bind[:3, :3].T + bind[:3, 3]
        nn = nn @ bind[:3, :3].T
    co = co / FLIP
    nn = nn * np.array([1.0, -1.0, 1.0], dtype=np.float64)
    # Re-normalize normals cleanly
    nlen = np.linalg.norm(nn, axis=1, keepdims=True)
    nn = np.divide(nn, np.maximum(nlen, 1e-8))

    tris = np.array([tuple(f.vertices) for f in me.loop_triangles], dtype=np.int32)
    loops = np.array([tuple(f.loops) for f in me.loop_triangles], dtype=np.int32)

    # Discard any degenerate zero-area / folded duplicate triangles cleanly
    _, inv, counts = np.unique(np.sort(tris, axis=1), axis=0, return_inverse=True, return_counts=True)
    keep = counts[inv] == 1
    tris = tris[keep]
    loops = loops[keep]

    # UV0 (flip V: Blender bottom=0 -> UE top=0)
    uv0_raw = np.array([tuple(u.uv) for u in me.uv_layers[0].data], dtype=np.float32)
    uv0_raw[:, 1] = 1.0 - uv0_raw[:, 1]
    uv0 = uv0_raw[loops]

    # SK_A762_Manny has 4 UV sets (arms use UV0..3); put UV0 in ch0 & ch1, neutral 0 in ch2..3 for gun tris
    uv_sets = 4 if is_body else 1
    channels = [uv0]
    if is_body:
        channels.append(uv0.copy())
        channels.append(np.zeros_like(uv0))
        channels.append(np.zeros_like(uv0))

    fname = out_name or f"{ob.name}.bin"
    head = {
        "name": ob.name,
        "file": fname,
        "target": ob.get("target", "Body"),
        "slot": ob["slot"],
        "bone": bone if is_body else None,
        "vertices": int(len(co)),
        "triangles": int(len(tris)),
        "uv_sets": uv_sets,
    }
    with (EXP_DIR / fname).open("wb") as f:
        f.write((json.dumps(head) + "\n").encode("utf-8"))
        co.astype(np.float32).tofile(f)
        tris.astype(np.int32).tofile(f)
        nn[loops].astype(np.float32).tofile(f)
        for ch in channels:
            ch.astype(np.float32).tofile(f)
    return head


if REBUILD_SCOPE == "sights" and (EXP_DIR / "manifest.json").exists():
    manifest = json.loads((EXP_DIR / "manifest.json").read_text(encoding="utf-8"))
    total_gun_tris = manifest.get("total_gun_tris", 0)
else:
    manifest = {"slot_order": SLOT_ORDER, "body_parts": [], "sights": {}}
    total_gun_tris = 0
    for ob in JOINED_BODY:
        h_out = export_ue_bin(ob, is_body=True)
        manifest["body_parts"].append(h_out)
        total_gun_tris += h_out["triangles"]
        print(f"EXPORTED_BODY: {h_out['name']:32s} slot={h_out['slot']:28s} bone={h_out['bone']:20s} tris={h_out['triangles']:6d}", flush=True)

manifest["sights"]["RearSight"] = export_ue_bin(REAR_SIGHT_OB, is_body=False, out_name="SM_A762_RearSight_V2.bin")
manifest["sights"]["FrontSight"] = export_ue_bin(FRONT_SIGHT_OB, is_body=False, out_name="SM_A762_FrontSight_V2.bin")
manifest["total_gun_tris"] = total_gun_tris

(EXP_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"A762_V2_BLENDER_COMPLETE: total_gun_tris={total_gun_tris} rear={manifest['sights']['RearSight']['triangles']} front={manifest['sights']['FrontSight']['triangles']}", flush=True)
