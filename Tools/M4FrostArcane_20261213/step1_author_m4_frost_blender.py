"""Step 1 (Pass 2 — 100% V2 Concept Fidelity Edition): Author M4A1 Legendary "Frost Arcane"
(霜穹秘仪枪身系统 · V2) in Blender 5.1 with full AAA CNC hard-surface craftsmanship.

Upgrades locked against Concept_V2_01..04:
  1. Monolithic CNC Octagonal Barrel Shroud extruded seamlessly to Y=-0.392 with integral forward-swept
     split frost-silver shroud fangs (ZERO step seam!) + recessed 3D triangular arcane glyph pockets.
  2. Exact swept-back chevron vent slant (bottom-forward -> top-rearward) matching Concept_V2_01..04:
     - 5 upper 45-deg hexagonal-chamfered CNC cryo-cooling gill louvers (showing fluted barrel + dark steel gas tube)
     - 4 mid-flank swept angled rhomboid cooling windows (showing recessed segmented glowing sapphire-cyan cryo-core)
     - 4 lower 45-deg angled cooling vents + recessed dark steel inner shroud cage.
  3. Two-tone top rail language: Frost-silver brushed handguard rail flanks + deep Midnight Cryo-Slate
     receiver Picatinny rail + razor-crisp flush glowing glacial-cyan under-rail light seam (X=+-0.0098, Z=0.0982).
  4. High-craft sculpted Front & Rear Folding Sight Bases (side-eared clamp + recessed U-channel hinge pocket + bolts).
  5. Multi-tiered sculpted Upper & Lower Receiver:
     - Upper front chamfered "M" crest relief + recessed CNC lower-receiver & magwell billet armor pockets
     - True 24-facet multi-tiered jewel-cut Hexagonal Arcane Frost Crystal Core strictly flush inside a heavy
       double-beveled CNC frost-silver hexagonal bezel + 4 corner claw brackets (left upper receiver)
     - 3 slanted glowing rear-shoulder micro cryo-cooling vents (left & right — right side positioned cleanly above
       forward assist for hero 1P visibility matching Concept_V2_03!)
     - Wrap-around diagonal-swept 3-tier glowing front magwell cryo-gills + refined 35-deg chamfered magwell collar
     - Sleek tucked sculpted Brass Deflector + compact contoured Forward Assist + recessed-panel beveled Dust Cover
     - Sculpted Frost-Wing T-Charging Handle with circular outer lightening bores & dark latch (WPN_ChargingHandle)
     - Ambidextrous rear QD sling loop ring + CNC castle nut + ribbed BoltCatch (WPN_BoltCatch) + flat Trigger (WPN_Trigger)
     - ZERO protruding ice chunks anywhere; 100% exact SK_M4_FoldingSights_HK416 hardpoint & bone contracts!

Usage:
  blender -b --factory-startup --python-exit-code 1 -P step1_author_m4_frost_blender.py [-- --skip-bake]
"""
import json
import math
import sys
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector

SKIP_BAKE = "--skip-bake" in sys.argv

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213")
SRC_DIR = PROD / "Source"
EXP_DIR = PROD / "Exports"
BAKE_DIR = PROD / "Bake"
CONTRACTS_PATH = PROD / "Contracts" / "m4_exact_contracts.json"
for d in (SRC_DIR, EXP_DIR, BAKE_DIR):
    d.mkdir(parents=True, exist_ok=True)

CONTRACTS = json.loads(CONTRACTS_PATH.read_text(encoding="utf-8"))
WPN_ROOT_MAT = np.array(CONTRACTS["wpn_root_matrix_world"], dtype=np.float64)

# Exact M4A1 WPN_root metres contracts (-Y=muzzle, +Y=stock, +Z=up, +X=left, -X=right)
CX = -0.00004
BARREL_Z = 0.07213
GAS_Z = 0.08840
RAIL_TOP_Z = 0.10413
RAIL_BOT_Z = 0.04536
HG_Y0 = -0.3965       # V3.2: Razor-tapered bifurcated shroud claw tips framing the exposed fluted barrel (Concept_V2_04!)
HG_RAIL_Y0 = -0.3560  # Top rail front termination cleanly behind front sight & brow arch cutout
HG_Y1 = -0.1665       # Meets upper receiver trunnion cleanly
SIDE_RAIL_Y0 = -0.3565
SIDE_RAIL_Y1 = -0.2965
SIDE_RAIL_X = 0.02605

SLOT_HG = "Keymod_material_001"
SLOT_BODY = "Body_001"
SLOT_CRYSTAL = "M_M4Frost_Crystal"
SLOT_EMISSIVE = "M_M4Frost_Emissive"

PID_FROST_TITANIUM = 25   # Brushed satin Glacial Frost-Silver CNC outer armor
PID_FROST_BRIGHT   = 40   # Brighter machined cryo-silver bezels, fangs, handguard rail edges, collars
PID_CRYO_SLATE     = 65   # Deep Midnight Cryo-Slate Gunmetal (receiver rail, side/bot rails, controls)
PID_BARREL_STEEL   = 80   # Dark cryo-parkerized fluted heavy barrel & inner gas hardware
PID_INNER_CAVITY   = 95   # Deep matte dark interior cavity walls / recess liners
PID_BOLT_SILVER    = 115  # Frosted satin machined silver-steel fluted bolt carrier
PID_BRASS_TITANIUM = 135  # Subtle warm titanium-champagne brass deflector accent (Concept_V2_03!)
PID_RUNE_PANEL     = 160  # Frost-titanium sculpted receiver/trunnion panel carrying 4K micro-POM arcane runes
PID_EMISSIVE_CORE  = 210  # Recessed handguard cryo-conduit core tube (rich sapphire-to-ice-cyan glow)
PID_EMISSIVE_SEAM  = 225  # Under-rail fine glacial light seam, rear 3 micro-vents & magwell 3 cryo-gills
PID_CRYSTAL_HEX    = 240  # Flush-recessed left receiver 24-facet Arcane Frost Crystal prism

ALL_PARTS = []
MAT_CACHE = {}


def get_mat(slot_name: str):
    if slot_name not in MAT_CACHE:
        m = bpy.data.materials.new(slot_name)
        m.use_nodes = True
        MAT_CACHE[slot_name] = m
    return MAT_CACHE[slot_name]


def set_part_id(ob, pid: int):
    me = ob.data
    if "part_id" in me.attributes:
        me.attributes.remove(me.attributes["part_id"])
    attr = me.attributes.new(name="part_id", type="FLOAT", domain="CORNER")
    attr.data.foreach_set("value", [float(pid) / 255.0] * len(me.loops))


def register_part(ob, slot_name: str, bone: str = "WPN_root", pid: int = PID_FROST_TITANIUM):
    ob["slot"] = slot_name
    ob["bone"] = bone
    ob.data.materials.clear()
    ob.data.materials.append(get_mat(slot_name))
    set_part_id(ob, pid)
    ALL_PARTS.append(ob)
    return ob


def make_obj(name: str, verts, faces):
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


def apply_bevel(ob, width=0.00065, segs=2, angle_deg=30.0):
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
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=4e-5)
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


def make_box(name, x0, x1, y0, y1, z0, z1, bevel_w=0.00050, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_FROST_TITANIUM, register=True):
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


def make_prism_y(name, pts_xz, y0, y1, bevel_w=0.00055, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_FROST_TITANIUM, register=True, smooth=True):
    n = len(pts_xz)
    verts = [(x, y0, z) for x, z in pts_xz] + [(x, y1, z) for x, z in pts_xz]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, j + n, i + n))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs, 30.0)
    finalize_mesh(ob, smooth, 34.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_prism_x(name, pts_yz, x0, x1, bevel_w=0.00050, segs=2, slot=SLOT_BODY, bone="WPN_root", pid=PID_FROST_TITANIUM, register=True, smooth=True):
    n = len(pts_yz)
    verts = [(x0, y, z) for y, z in pts_yz] + [(x1, y, z) for y, z in pts_yz]
    faces = [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, i + n, j + n, j))
    ob = make_obj(name, verts, faces)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, segs, 30.0)
    finalize_mesh(ob, smooth, 34.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_chamfered_quad_yz(ya, yb, za, zb, shear_top, cham=0.0018):
    """8-vertex chamfered parallelogram in YZ for crisp aerospace CNC louvers (shear_top > 0 slants swept-back!)."""
    # Bottom edge: (ya, za) -> (yb, za); Top edge: (ya + shear_top, zb) -> (yb + shear_top, zb)
    dz = zb - za
    dy = shear_top
    L = math.hypot(dy, dz)
    uy, uz = dy / L, dz / L
    c_h = min(cham, (yb - ya) * 0.25)
    c_v = min(cham, L * 0.25)
    return [
        (ya + c_h, za),
        (yb - c_h, za),
        (yb + uy * c_v, za + uz * c_v),
        (yb + dy - uy * c_v, zb - uz * c_v),
        (yb + dy - c_h, zb),
        (ya + dy + c_h, zb),
        (ya + dy - uy * c_v, zb - uz * c_v),
        (ya + uy * c_v, za + uz * c_v),
    ]


def make_cyl_raw(name, p0, p1, r0, r1, segs=24, cap=True):
    v0, v1 = Vector(p0), Vector(p1)
    z_dir = (v1 - v0).normalized()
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


def make_cyl(name, p0, p1, r0, r1, segs=24, bevel_w=0.0003, slot=SLOT_BODY, bone="WPN_root", pid=PID_CRYO_SLATE, register=True):
    ob = make_cyl_raw(name, p0, p1, r0, r1, segs, True)
    if bevel_w > 0:
        apply_bevel(ob, bevel_w, 1, 34.0)
    finalize_mesh(ob, True, 38.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_lathe_y(name, y_r_pairs, x_c, z_c, segs=32, slot=SLOT_HG, bone="WPN_root", pid=PID_FROST_BRIGHT, register=True):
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
    finalize_mesh(ob, True, 38.0)
    if register:
        register_part(ob, slot, bone, pid)
    return ob


def make_torx_screw(name, center, axis_vec, r=0.0021, depth=0.0014, slot=SLOT_HG, pid=PID_CRYO_SLATE):
    c = Vector(center)
    ax = Vector(axis_vec).normalized()
    head = make_cyl_raw(name, c - ax * (depth * 0.5), c + ax * (depth * 0.5), r, r * 0.90, 12, True)
    sock = make_cyl_raw(name + "_hex", c + ax * (depth * 0.05), c + ax * (depth * 0.95), r * 0.48, r * 0.48, 6, True)
    bool_cut(head, sock)
    finalize_mesh(head, True, 36.0)
    register_part(head, slot, "WPN_root", pid)
    return head


def make_picatinny_rail_y(name, y_start, y_end, z_top, width_top=0.0163, tooth_h=0.0033, base_h=0.0024,
                          pitch=0.0102, tooth_len=0.0056, invert_z=False, skip_ranges=(),
                          slot=SLOT_HG, pid_spine=PID_CRYO_SLATE, pid_tooth=PID_CRYO_SLATE):
    sgn = -1.0 if invert_z else 1.0
    hw = width_top * 0.5
    hneck = hw * 0.72
    z0 = z_top - sgn * (tooth_h + base_h)
    z_neck = z_top - sgn * tooth_h
    z_mid = z_top - sgn * (tooth_h * 0.45)

    spine_pts = [
        (CX - hneck, z0), (CX + hneck, z0),
        (CX + hneck, z_neck), (CX - hneck, z_neck),
    ]
    if invert_z:
        spine_pts = list(reversed(spine_pts))
    make_prism_y(f"{name}_Spine", spine_pts, y_start, y_end, bevel_w=0.00025, segs=1, slot=slot, pid=pid_spine)

    tooth_pts = [
        (CX - hneck, z_neck), (CX + hneck, z_neck),
        (CX + hw, z_mid), (CX + hw * 0.88, z_top),
        (CX - hw * 0.88, z_top), (CX - hw, z_mid),
    ]
    if invert_z:
        tooth_pts = list(reversed(tooth_pts))

    y = y_start + 0.001
    idx = 0
    while y + tooth_len <= y_end + 0.0005:
        yc = y + tooth_len * 0.5
        if not any(a <= yc <= b for (a, b) in skip_ranges):
            make_prism_y(f"{name}_T{idx:02d}", tooth_pts, y, y + tooth_len, bevel_w=0.00028, segs=1, slot=slot, pid=pid_tooth)
        y += pitch
        idx += 1


def make_side_picatinny_rail(name, side_sgn, y_start, y_end, z_mid, x_inner, x_outer,
                             pitch=0.0102, tooth_len=0.0054, slot=SLOT_HG, pid=PID_CRYO_SLATE):
    h_tot = 0.0160
    h_neck = 0.0118
    x_neck = x_inner + side_sgn * 0.0024
    x_mid = x_inner + side_sgn * 0.0044

    make_box(f"{name}_Base", min(x_inner, x_neck), max(x_inner, x_neck), y_start, y_end,
             z_mid - h_tot * 0.46, z_mid + h_tot * 0.46, bevel_w=0.00045, segs=2, slot=slot, pid=pid)

    y = y_start + 0.0038
    idx = 0
    while y + tooth_len <= y_end - 0.0030:
        pts_xz = [
            (x_neck, z_mid - h_neck * 0.5),
            (x_mid, z_mid - h_tot * 0.5),
            (x_outer, z_mid - h_tot * 0.42),
            (x_outer, z_mid + h_tot * 0.42),
            (x_mid, z_mid + h_tot * 0.5),
            (x_neck, z_mid + h_neck * 0.5),
        ]
        if side_sgn < 0:
            pts_xz = list(reversed(pts_xz))
        make_prism_y(f"{name}_T{idx:02d}", pts_xz, y, y + tooth_len, bevel_w=0.00025, segs=1, slot=slot, pid=pid)
        y += pitch
        idx += 1

    for sy in (y_start + 0.0025, y_end - 0.0025):
        make_torx_screw(f"{name}_Screw_{sy:.3f}", (x_neck + side_sgn * 0.0008, sy, z_mid),
                        (side_sgn, 0, 0), r=0.0022, depth=0.0024, slot=slot, pid=PID_FROST_BRIGHT)


# =============================================================================
# PART 1: BARREL & MONOLITHIC 3-TIER CRYO-VENTED HANDGUARD SHROUD
# =============================================================================
def build_barrel_and_cryo_handguard():
    # --- 1A. HEAVY 6-FLUTE PARKERIZED BARREL + MACHINED STEP COLLAR & CRUSH WASHER (Concept_V2_04!) ---
    barrel_r = 0.00855
    barrel = make_cyl_raw("M4F_Barrel_Core", (CX, -0.4022, BARREL_Z), (CX, -0.1620, BARREL_Z),
                          barrel_r, barrel_r, segs=36, cap=True)
    # 6 bold deep longitudinal flutes clearly visible inside the open bifurcated muzzle jaw & upper 5 vents!
    for k in range(6):
        ang = math.radians(k * 60.0 + 30.0)
        fx = CX + math.cos(ang) * (barrel_r + 0.00025)
        fz = BARREL_Z + math.sin(ang) * (barrel_r + 0.00025)
        flute = make_cyl_raw(f"Cut_Flute_{k}", (fx, -0.3935, fz), (fx, -0.1880, fz), 0.00235, 0.00235, segs=14, cap=True)
        bool_cut(barrel, flute)
    finalize_mesh(barrel, True, 36.0)
    register_part(barrel, SLOT_HG, "WPN_root", PID_BARREL_STEEL)

    # Crisp machined gunmetal barrel shoulder + thin bright steel crush washer mating flush into factory flash hider!
    make_lathe_y("M4F_Barrel_StepCollar", [
        (-0.4022, 0.0084),
        (-0.4018, 0.0094),
        (-0.3992, 0.0094),
        (-0.3986, 0.0086),
        (-0.3965, 0.0086),
        (-0.3958, 0.0096),
        (-0.3935, 0.0096),
        (-0.3924, 0.0085),
    ], CX, BARREL_Z, segs=32, slot=SLOT_HG, pid=PID_BARREL_STEEL)
    make_lathe_y("M4F_Barrel_CrushWasher", [
        (-0.4022, 0.0086),
        (-0.4014, 0.0098),
        (-0.3996, 0.0098),
        (-0.3992, 0.0087),
    ], CX, BARREL_Z, segs=32, slot=SLOT_HG, pid=PID_FROST_BRIGHT)

    # Dark steel low-profile gas block + twin upper gas/coolant dark steel rails + heat-exchanger fins
    make_box("M4F_GasBlock", CX - 0.0088, CX + 0.0088, -0.352, -0.326, BARREL_Z - 0.0088, GAS_Z + 0.0046,
             bevel_w=0.0007, segs=2, slot=SLOT_HG, pid=PID_CRYO_SLATE)
    make_cyl("M4F_GasTube_Center", (CX, -0.352, GAS_Z + 0.0010), (CX, -0.162, GAS_Z + 0.0010),
             0.0038, 0.0038, segs=20, bevel_w=0.0, slot=SLOT_HG, pid=PID_BARREL_STEEL)
    for sgn in (-1.0, 1.0):
        make_cyl(f"M4F_GasRailRod_{'L' if sgn > 0 else 'R'}",
                 (CX + sgn * 0.0082, -0.350, GAS_Z - 0.0018), (CX + sgn * 0.0082, -0.184, GAS_Z - 0.0018),
                 0.0021, 0.0021, segs=16, bevel_w=0.0, slot=SLOT_HG, pid=PID_CRYO_SLATE)
    for k in range(10):
        fy = -0.336 + k * 0.0155
        make_box(f"M4F_GasFin_{k:02d}", CX - 0.0110, CX + 0.0110, fy, fy + 0.0028,
                 GAS_Z - 0.0045, GAS_Z + 0.0050, bevel_w=0.00022, segs=1, slot=SLOT_HG, pid=PID_CRYO_SLATE)

    # --- 1B. DEEPLY RECESSED INTERNAL CRYO-CONDUIT CORE TUBE (9.8mm INSIDE DARK HOLLOW CAGE — ZERO FLAT STICKER LOOK!) ---
    # Deep matte dark interior baffle & shadow-box cavity walls make the 3-tier cutouts read genuinely hollow!
    make_box("M4F_InnerBaffle_Upper", CX - 0.0142, CX + 0.0142, -0.346, -0.186,
             BARREL_Z + 0.0084, BARREL_Z + 0.0110, bevel_w=0.00022, segs=1, slot=SLOT_HG, pid=PID_INNER_CAVITY)
    for sgn in (-1.0, 1.0):
        for rz in (BARREL_Z + 0.0068, BARREL_Z - 0.0076):
            make_box(f"M4F_CoreCageRail_{'L' if sgn > 0 else 'R'}_{rz:.4f}",
                     min(CX + sgn * 0.0102, CX + sgn * 0.0142),
                     max(CX + sgn * 0.0102, CX + sgn * 0.0142),
                     -0.304, -0.190, rz - 0.0014, rz + 0.0014,
                     bevel_w=0.00022, segs=1, slot=SLOT_HG, pid=PID_CRYO_SLATE)

    # Deeply recessed continuous faceted cryo-conduit core cylinder (X=+-0.0112, 9.6mm behind outer wall!)
    for k in range(4):
        cy0 = -0.2945 + k * 0.0245 + 0.0016
        cy1 = cy0 + 0.0192
        for sgn in (-1.0, 1.0):
            pts_cell = [
                (CX + sgn * 0.0078, BARREL_Z - 0.0058),
                (CX + sgn * 0.0104, BARREL_Z - 0.0044),
                (CX + sgn * 0.0112, BARREL_Z - 0.0012),
                (CX + sgn * 0.0112, BARREL_Z + 0.0016),
                (CX + sgn * 0.0104, BARREL_Z + 0.0044),
                (CX + sgn * 0.0078, BARREL_Z + 0.0058),
            ]
            if sgn < 0:
                pts_cell = list(reversed(pts_cell))
            make_prism_y(f"M4F_CryoCell_{k}_{'L' if sgn > 0 else 'R'}", pts_cell, cy0, cy1,
                         bevel_w=0.00050, segs=1, slot=SLOT_EMISSIVE, pid=PID_EMISSIVE_CORE)
        make_box(f"M4F_CryoCellLo_{k}", CX - 0.0078, CX + 0.0078, cy0 + 0.0010, cy1 - 0.0010,
                 BARREL_Z - 0.0138, BARREL_Z - 0.0100, bevel_w=0.00035, segs=1,
                 slot=SLOT_EMISSIVE, pid=PID_EMISSIVE_CORE)

    # 5 Heavy dark anodized containment bulkheads separating the 4 recessed glowing cryo bays
    for k in range(5):
        ry = -0.2960 + k * 0.0245
        make_cyl(f"M4F_CoreBulkhead_{k}", (CX, ry - 0.0028, BARREL_Z), (CX, ry + 0.0028, BARREL_Z),
                 0.0142, 0.0142, segs=24, bevel_w=0.00025, slot=SLOT_HG, pid=PID_CRYO_SLATE)

    # --- 1C. MONOLITHIC OCTAGONAL CNC BARREL SHROUD + DRAMATIC BIFURCATED CLAW PRONGS (1:1 Concept_V2_04!) ---
    outer_oct = [
        (CX - 0.0108, 0.0994), (CX + 0.0108, 0.0994),
        (CX + 0.0208, 0.0860), (CX + 0.0208, 0.0604),
        (CX + 0.0112, 0.0494), (CX - 0.0112, 0.0494),
        (CX - 0.0208, 0.0604), (CX - 0.0208, 0.0860),
    ]
    shroud = make_prism_y("M4F_Handguard_Shroud", outer_oct, HG_Y0, HG_Y1, bevel_w=0.0, segs=1,
                          register=False, smooth=False)

    # Deep hollow interior bore leaving bold 4.6mm armored CNC walls
    inner_oct = [
        (CX - 0.0076, 0.0952), (CX + 0.0076, 0.0952),
        (CX + 0.0158, 0.0832), (CX + 0.0158, 0.0628),
        (CX + 0.0080, 0.0532), (CX - 0.0080, 0.0532),
        (CX - 0.0158, 0.0628), (CX - 0.0158, 0.0832),
    ]
    bore_cut = make_prism_y("Cut_HG_Bore", inner_oct, HG_Y0 - 0.005, HG_Y1 + 0.005,
                            bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(shroud, bore_cut)

    # V3.2 RAZOR-SHARP BIFURCATED CLAW MUZZLE SHROUD (1:1 Concept_V2_04: acute beveled spear tips + sculpted A-frame crown!)
    # 1) Deep wide side V/U-mouth opening cutting back cleanly to Y=-0.3555 (just ahead of front side rail!)
    vmouth_yz = [
        (-0.4020, 0.0884),   # acute upper claw underside converging toward razor spear tip
        (-0.3760, 0.0842),   # sleek inner sweep under upper prong
        (-0.3555, 0.0802),   # deep U-mouth upper rear corner
        (-0.3555, 0.0640),   # deep U-mouth lower rear corner
        (-0.3760, 0.0600),   # sleek inner sweep above lower prong
        (-0.4020, 0.0558),   # acute lower claw top converging toward razor spear tip
    ]
    vm_cut = make_prism_x("Cut_Shroud_VMouth", vmouth_yz, CX - 0.028, CX + 0.028,
                          bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(shroud, vm_cut)

    # 2) Acute downward-swept upper bayonet/claw profile tapering cleanly to a 1.4mm razor-beveled tip at Y=-0.3965!
    top_nose_yz = [
        (-0.4020, 0.1060), (-0.3555, 0.1060),
        (-0.3555, 0.0994), (-0.3765, 0.0956), (-0.4020, 0.0888),
    ]
    tn_cut = make_prism_x("Cut_Shroud_TopNose", top_nose_yz, CX - 0.028, CX + 0.028,
                          bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(shroud, tn_cut)

    # 3) Acute upward-swept lower chin claw profile mirroring upper claw to a 1.4mm razor-beveled tip at Y=-0.3965!
    bot_nose_yz = [
        (-0.4020, 0.0430), (-0.3555, 0.0430),
        (-0.3555, 0.0494), (-0.3765, 0.0522), (-0.4020, 0.0554),
    ]
    bn_cut = make_prism_x("Cut_Shroud_BotNose", bot_nose_yz, CX - 0.028, CX + 0.028,
                          bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(shroud, bn_cut)

    # 4) Tapered V-shaped A-frame bifurcated split between Left & Right claws + recessed top triangle pocket (Concept_V2_04!)
    def make_prism_z(name, pts_xy, z0, z1):
        n = len(pts_xy)
        vs = [(x, y, z0) for x, y in pts_xy] + [(x, y, z1) for x, y in pts_xy]
        fs = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        for i in range(n):
            j = (i + 1) % n
            fs.append((i, j, j + n, i + n))
        return make_obj(name, vs, fs)

    # Swept V-mouth crown opening starting behind tips at Y=-0.3665 -> widening cleanly to +-0.0112 at tip (solid A-frame arms!)
    crown_v = make_prism_z("Cut_FangCrownSplitV", [
        (CX - 0.0112, -0.4020), (CX + 0.0112, -0.4020),
        (CX + 0.0046, -0.3665), (CX - 0.0046, -0.3665),
    ], 0.0820, 0.1050)
    bool_cut(shroud, crown_v)
    # Recessed triangular CNC lightning pocket on the solid A-frame brow bridge right ahead of front sight (Concept_V2_04!)
    arch_tri = make_prism_z("Cut_FangTopArchTri", [
        (CX - 0.0052, -0.3660), (CX + 0.0052, -0.3660),
        (CX, -0.3568),
    ], 0.0956, 0.1045)
    bool_cut(shroud, arch_tri)

    # Matching swept V-mouth lower chin opening (keeps solid lower chin right up to Y=-0.3655!)
    chin_v = make_prism_z("Cut_FangChinSplitV", [
        (CX - 0.0110, -0.4020), (CX + 0.0110, -0.4020),
        (CX + 0.0044, -0.3655), (CX - 0.0044, -0.3655),
    ], 0.0440, 0.0620)
    bool_cut(shroud, chin_v)

    # NOTE V3.2: Front upper shroud cheeks stay flat & sleek (NO deep triangle hole) so the crisp nested
    # double-triangle CNC laser emblem prints razor-sharp on the beveled cheek exactly like Concept_V2_04!

    # --- CUT 1: 5 SWEPT-BACK CHEVRON UPPER CNC CRYO-COOLING LOUVERS (EXACT V2 SLANT!) ---
    # Bottom-forward -> Top-rearward (positive shear_top = +0.0068m -> exact match to Concept_V2_01..04!)
    n_upper = 5
    y_u0, y_u1 = -0.344, -0.198
    u_pitch = (y_u1 - y_u0) / n_upper  # 2.92 cm pitch
    u_win = 0.0185                     # 1.85 cm wide beveled hexagonal cutout, 1.07 cm thick armored CNC rib!
    u_shear = +0.0068                  # SWEPT BACKWARD going UP!
    for k in range(n_upper):
        ya = y_u0 + k * u_pitch + 0.0020
        yb = ya + u_win
        poly_yz = make_chamfered_quad_yz(ya, yb, 0.0858, 0.0962, u_shear, cham=0.0022)
        for sgn in (-1.0, 1.0):
            x_a = CX + sgn * 0.0062
            x_b = CX + sgn * 0.0250
            c_ob = make_prism_x(f"Cut_UpVent_{k}_{int(sgn)}", poly_yz, min(x_a, x_b), max(x_a, x_b),
                                bevel_w=0.0, segs=1, register=False, smooth=False)
            bool_cut(shroud, c_ob)

    # --- CUT 2: 4 SLEEK SWEPT-BACK MID-FLANK RHOMBOID CRYO-COOLING WINDOWS (ZERO PROTRUSION!) ---
    # Thick armored horizontal rail bar (Z=0.079..0.0858) cleanly separates upper & mid vents like Concept_V2_04!
    n_mid = 4
    y_m0, y_m1 = -0.296, -0.198
    m_pitch = (y_m1 - y_m0) / n_mid    # 2.45 cm pitch
    m_win = 0.0165                     # 1.65 cm window, 0.80 cm thick chamfered swept rib!
    m_shear = +0.0058                  # SWEPT BACKWARD going UP (parallel to upper louvers!)
    for k in range(n_mid):
        ya = y_m0 + k * m_pitch + 0.0018
        yb = ya + m_win
        poly_yz = make_chamfered_quad_yz(ya, yb, 0.0652, 0.0778, m_shear, cham=0.0018)
        c_ob = make_prism_x(f"Cut_MidVent_{k}", poly_yz, CX - 0.025, CX + 0.025,
                            bevel_w=0.0, segs=1, register=False, smooth=False)
        bool_cut(shroud, c_ob)

    # --- CUT 3: 4 MATCHING LOWER 45-DEG SWEPT COOLING VENTS (L & R!) ---
    for k in range(n_mid):
        ya = y_m0 + k * m_pitch + 0.0010
        yb = ya + m_win * 0.92
        poly_yz = make_chamfered_quad_yz(ya, yb, 0.0522, 0.0600, +0.0042, cham=0.0014)
        for sgn in (-1.0, 1.0):
            x_a = CX + sgn * 0.0070
            x_b = CX + sgn * 0.0250
            c_ob = make_prism_x(f"Cut_LoVent_{k}_{int(sgn)}", poly_yz, min(x_a, x_b), max(x_a, x_b),
                                bevel_w=0.0, segs=1, register=False, smooth=False)
            bool_cut(shroud, c_ob)

    # --- CUT 4: Rear Handguard Circular QD Sling Socket + Lower Barrel-Nut Clamp + Spine CNC Groove (Concept_V2_04!) ---
    for sgn in (-1.0, 1.0):
        gx0, gx1 = CX + sgn * 0.0196, CX + sgn * 0.0225
        sg_cut = make_box(f"Cut_SpineGroove_{int(sgn)}", min(gx0, gx1), max(gx0, gx1),
                          -0.352, -0.192, 0.0806, 0.0826, bevel_w=0.0, segs=1, register=False)
        bool_cut(shroud, sg_cut)
        # Circular countersunk QD sling socket bore right behind 4th cooling bay (exact Concept_V2_04 detail!)
        qd_cut = make_cyl_raw(f"Cut_HG_QDSocket_{int(sgn)}",
                              (CX + sgn * 0.0155, -0.1795, 0.0725), (CX + sgn * 0.0245, -0.1795, 0.0725),
                              0.0046, 0.0046, segs=20, cap=True)
        bool_cut(shroud, qd_cut)

    # Recessed under-rail hairline groove along BOTH upper shoulders (seats the razor-thin 0.95mm glowing cryo seam!)
    for sgn in (-1.0, 1.0):
        ux0, ux1 = CX + sgn * 0.0092, CX + sgn * 0.0114
        ur_cut = make_box(f"Cut_HG_UnderRailCh_{int(sgn)}", min(ux0, ux1), max(ux0, ux1),
                          -0.354, HG_Y1 + 0.002, 0.0974, 0.0996, bevel_w=0.0, segs=1, register=False)
        bool_cut(shroud, ur_cut)

    # Crisp CNC 0.55mm chamfer bevel across EVERY fang edge, louver wall, and outer octagon corner!
    apply_bevel(shroud, width=0.00055, segs=2, angle_deg=32.0)
    finalize_mesh(shroud, True, 35.0, weighted_normals=True)
    register_part(shroud, SLOT_HG, "WPN_root", PID_FROST_TITANIUM)

    # Countersunk dark steel QD sling bushing ring + twin lower barrel-nut Torx clamp bolts (Concept_V2_04!)
    for sgn in (-1.0, 1.0):
        qd_ring = make_cyl_raw(f"M4F_HG_QDRing_{int(sgn)}",
                               (CX + sgn * 0.0165, -0.1795, 0.0725), (CX + sgn * 0.0204, -0.1795, 0.0725),
                               0.0047, 0.0047, segs=20, cap=True)
        qd_in = make_cyl_raw(f"Cut_QDRingIn_{int(sgn)}",
                             (CX + sgn * 0.0145, -0.1795, 0.0725), (CX + sgn * 0.0225, -0.1795, 0.0725),
                             0.0034, 0.0034, segs=18, cap=True)
        bool_cut(qd_ring, qd_in)
        finalize_mesh(qd_ring, True, 36.0)
        register_part(qd_ring, SLOT_HG, "WPN_root", PID_CRYO_SLATE)
        # Lower barrel-nut clamp boss + twin recessed Torx bolts under the rear collar (Concept_V2_04!)
        make_box(f"M4F_HG_LowerClamp_{'L' if sgn > 0 else 'R'}",
                 min(CX + sgn * 0.0112, CX + sgn * 0.0156),
                 max(CX + sgn * 0.0112, CX + sgn * 0.0156),
                 -0.1880, -0.1680, 0.0505, 0.0580, bevel_w=0.00035, segs=1, slot=SLOT_HG, pid=PID_FROST_TITANIUM)
        for ty in (-0.1835, -0.1735):
            make_torx_screw(f"M4F_HG_ClampBolt_{'L' if sgn > 0 else 'R'}_{ty:.4f}",
                            (CX + sgn * 0.0156, ty, 0.0542), (sgn, 0, 0),
                            r=0.0018, depth=0.0014, slot=SLOT_HG, pid=PID_CRYO_SLATE)
        make_box(f"M4F_HG_AntiRotTab_{'L' if sgn > 0 else 'R'}",
                 min(CX + sgn * 0.0176, CX + sgn * 0.0202),
                 max(CX + sgn * 0.0176, CX + sgn * 0.0202),
                 -0.1710, -0.1615, 0.0822, 0.0882, bevel_w=0.00035, segs=2,
                 slot=SLOT_HG, pid=PID_FROST_TITANIUM)

    # --- 1D. TWO-TONE HANDGUARD TOP PICATINNY RAIL (FROST-TITANIUM TEETH OVER DARK SPINE — Concept_V2_01/04!) ---
    make_picatinny_rail_y("M4F_HG_TopRail", HG_RAIL_Y0, HG_Y1, RAIL_TOP_Z,
                          width_top=0.0163, tooth_h=0.0032, base_h=0.0022,
                          pitch=0.0102, tooth_len=0.0056, invert_z=False,
                          skip_ranges=[(-0.3545, -0.3315)], slot=SLOT_HG,
                          pid_spine=PID_CRYO_SLATE, pid_tooth=PID_FROST_TITANIUM)

    # Razor-thin 0.95mm tucked under-rail cryo fissure seam (subtle engineered glow — NOT chunky cyan plastic bar!)
    for sgn in (-1.0, 1.0):
        make_box(f"M4F_HG_UnderRailGlow_{'L' if sgn > 0 else 'R'}",
                 min(CX + sgn * 0.0094, CX + sgn * 0.0108),
                 max(CX + sgn * 0.0094, CX + sgn * 0.0108),
                 -0.352, HG_Y1, 0.0978, 0.09875, bevel_w=0.00010, segs=1,
                 slot=SLOT_EMISSIVE, pid=PID_EMISSIVE_SEAM)

    # Sleeker Low-Profile CNC Sculpted Front Folding Sight Base (twin beveled ears + hinge pocket!)
    fs_base = make_prism_y("M4F_FrontSight_Base", [
        (CX - 0.0104, 0.0994), (CX + 0.0104, 0.0994),
        (CX + 0.0104, 0.1044), (CX + 0.0078, 0.1088),
        (CX - 0.0078, 0.1088), (CX - 0.0104, 0.1044),
    ], -0.3550, -0.3325, bevel_w=0.0, segs=1, register=False, smooth=False)
    fs_slot = make_box("Cut_FS_U", CX - 0.0046, CX + 0.0046, -0.3525, -0.3290, 0.1045, 0.1120, bevel_w=0.0, segs=1, register=False)
    bool_cut(fs_base, fs_slot)
    fs_slope = make_prism_x("Cut_FS_Slope", [(-0.341, 0.112), (-0.328, 0.112), (-0.328, 0.1048)],
                            CX - 0.014, CX + 0.014, bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(fs_base, fs_slope)
    apply_bevel(fs_base, 0.00038, 2, 32.0)
    finalize_mesh(fs_base, True, 35.0)
    register_part(fs_base, SLOT_HG, "WPN_root", PID_CRYO_SLATE)
    make_torx_screw("M4F_FrontSight_BoltL", (CX + 0.0104, -0.3440, 0.1022), (1, 0, 0), r=0.0019, depth=0.0014, slot=SLOT_HG, pid=PID_FROST_BRIGHT)
    make_torx_screw("M4F_FrontSight_BoltR", (CX - 0.0104, -0.3440, 0.1022), (-1, 0, 0), r=0.0019, depth=0.0014, slot=SLOT_HG, pid=PID_FROST_BRIGHT)

    # Bottom full-length dark cryo-slate Picatinny rail fused flush into lower octagon flat (ZERO floating gap!)
    make_box("M4F_HG_BotRailBase", CX - 0.0102, CX + 0.0102, -0.3545, -0.1680,
             0.0480, 0.0522, bevel_w=0.00035, segs=1, slot=SLOT_HG, pid=PID_CRYO_SLATE)
    make_picatinny_rail_y("M4F_HG_BotRail", -0.3545, -0.1685, RAIL_BOT_Z,
                          width_top=0.0160, tooth_h=0.0031, base_h=0.0028,
                          pitch=0.0102, tooth_len=0.0056, invert_z=True,
                          slot=SLOT_HG, pid_spine=PID_CRYO_SLATE, pid_tooth=PID_CRYO_SLATE)

    # Front Left & Right Tactical Side Micro-Rails (exact DualFit20261008 hardpoints X=+-0.02605!)
    make_side_picatinny_rail("M4F_HG_SideRail_L", +1.0, SIDE_RAIL_Y0, SIDE_RAIL_Y1, 0.0718,
                             CX + 0.0204, CX + SIDE_RAIL_X, slot=SLOT_HG, pid=PID_CRYO_SLATE)
    make_side_picatinny_rail("M4F_HG_SideRail_R", -1.0, SIDE_RAIL_Y0, SIDE_RAIL_Y1, 0.0718,
                             CX - 0.0204, CX - SIDE_RAIL_X, slot=SLOT_HG, pid=PID_CRYO_SLATE)


# =============================================================================
# PART 2: MULTI-TIERED SCULPTED RECEIVER, 24-FACET FLUSH FROST CORE & CONTROLS
# =============================================================================
def build_receiver_and_frost_core():
    # --- 2A. UPPER RECEIVER SCULPTED BILLET SHELL (Y = -0.1665 .. +0.0235) ---
    up_prof = [
        (CX - 0.0106, 0.0994), (CX + 0.0106, 0.0994),
        (CX + 0.0176, 0.0886), (CX + 0.0186, 0.0842),
        (CX + 0.0186, 0.0586), (CX + 0.0168, 0.0532),
        (CX - 0.0168, 0.0532), (CX - 0.0186, 0.0586),
        (CX - 0.0186, 0.0842), (CX - 0.0176, 0.0886),
    ]
    upper = make_prism_y("M4F_UpperReceiver", up_prof, -0.1665, 0.0235,
                         bevel_w=0.0, segs=1, register=False, smooth=False)

    # Hollow bolt corridor
    bolt_cav = make_cyl_raw("Cut_BoltCorridor", (CX, -0.162, 0.0730), (CX, 0.018, 0.0730),
                            0.0112, 0.0112, segs=24, cap=True)
    bool_cut(upper, bolt_cav)

    # Right-side open ejection port (chamfered octagonal opening!)
    ej_pts = [
        (-0.143, 0.0642), (-0.067, 0.0642),
        (-0.063, 0.0685), (-0.063, 0.0792),
        (-0.067, 0.0835), (-0.143, 0.0835),
        (-0.147, 0.0792), (-0.147, 0.0685),
    ]
    ej_cut = make_prism_x("Cut_EjectionPort", ej_pts, CX - 0.026, CX - 0.006,
                          bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(upper, ej_cut)

    # Rear charging handle slot
    ch_cut = make_box("Cut_CH_Slot", CX - 0.0095, CX + 0.0095, -0.015, 0.029, 0.0885, 0.0985,
                      bevel_w=0.0, segs=1, register=False)
    bool_cut(upper, ch_cut)

    # Left-side recessed hexagonal Arcane Frost Core Pocket (4.8mm deep!)
    hex_pocket_yz = [
        (-0.0835, 0.0737),
        (-0.0705, 0.0836),
        (-0.0325, 0.0836),
        (-0.0195, 0.0737),
        (-0.0325, 0.0638),
        (-0.0705, 0.0638),
    ]
    hex_cut = make_prism_x("Cut_LeftFrostCorePocket", hex_pocket_yz, CX + 0.0125, CX + 0.024,
                           bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(upper, hex_cut)

    # 3 Deep-Cut Recessed Slanted Rear-Shoulder Cryo-Cooling Louver Slits (4.4mm deep dark CNC walls!)
    for k in range(3):
        ya_l = -0.0095 + k * 0.0066
        vent_l = make_chamfered_quad_yz(ya_l, ya_l + 0.0024, 0.0685, 0.0808, +0.0036, cham=0.00045)
        vl = make_prism_x(f"Cut_RearVentL_{k}", vent_l, CX + 0.0128, CX + 0.024,
                          bevel_w=0.0, segs=1, register=False, smooth=False)
        bool_cut(upper, vl)

        ya_r = -0.0145 + k * 0.0064
        vent_r = make_chamfered_quad_yz(ya_r, ya_r + 0.0023, 0.0778, 0.0876, +0.0032, cham=0.00042)
        vr = make_prism_x(f"Cut_RearVentR_{k}", vent_r, CX - 0.024, CX - 0.0128,
                          bevel_w=0.0, segs=1, register=False, smooth=False)
        bool_cut(upper, vr)

    # Subtle 3D CNC recessed upper-front cheek milling pocket on left side (frames the hairline arcane wave engraving!)
    lcheek_cut = make_prism_x("Cut_LeftFrontRecess", [
        (-0.159, 0.0600), (-0.104, 0.0600), (-0.094, 0.0680),
        (-0.094, 0.0815), (-0.159, 0.0815),
    ], CX + 0.0174, CX + 0.022, bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(upper, lcheek_cut)

    # Matching razor-thin under-rail hairline channel along upper receiver shoulders
    for sgn in (-1.0, 1.0):
        ux0, ux1 = CX + sgn * 0.0092, CX + sgn * 0.0114
        ur_cut = make_box(f"Cut_Body_UnderRailCh_{int(sgn)}", min(ux0, ux1), max(ux0, ux1),
                          -0.168, -0.006, 0.0974, 0.0996, bevel_w=0.0, segs=1, register=False)
        bool_cut(upper, ur_cut)

    apply_bevel(upper, width=0.00055, segs=2, angle_deg=32.0)
    finalize_mesh(upper, True, 35.0, weighted_normals=True)
    register_part(upper, SLOT_BODY, "WPN_root", PID_RUNE_PANEL)

    # Sculpted chamfered CNC upper-shoulder brow rib + 3D chamfered 'M' crest billet boss on left receiver (Concept_V2_01/04!)
    make_prism_y("M4F_LeftUpper_ShoulderRib", [
        (CX + 0.0148, 0.0865), (CX + 0.0188, 0.0838),
        (CX + 0.0188, 0.0856), (CX + 0.0156, 0.0884),
    ], -0.158, -0.090, bevel_w=0.00025, segs=1, slot=SLOT_BODY, pid=PID_FROST_TITANIUM)
    m_boss = make_prism_x("M4F_LeftUpper_MCrestBoss", [
        (-0.1355, 0.0806), (-0.1235, 0.0806),
        (-0.1215, 0.0872), (-0.1375, 0.0872),
    ], CX + 0.0160, CX + 0.0196, bevel_w=0.00038, segs=2, slot=SLOT_BODY, pid=PID_RUNE_PANEL)

    # --- 2B. DEEPLY RECESSED GLOWING FILAMENTS INSIDE REAR 3 VENTS + HAIRLINE UNDER-RAIL CRYO SEAM ---
    for k in range(3):
        ya_l = -0.0095 + k * 0.0066
        vl_g = make_chamfered_quad_yz(ya_l + 0.0003, ya_l + 0.0021, 0.0694, 0.0800, +0.0036, cham=0.0003)
        make_prism_x(f"M4F_RearVentGlowL_{k}", vl_g, CX + 0.0132, CX + 0.0149,
                     bevel_w=0.0, segs=1, slot=SLOT_EMISSIVE, pid=PID_EMISSIVE_SEAM)

        ya_r = -0.0145 + k * 0.0064
        vr_g = make_chamfered_quad_yz(ya_r + 0.0003, ya_r + 0.0020, 0.0785, 0.0868, +0.0032, cham=0.0003)
        make_prism_x(f"M4F_RearVentGlowR_{k}", vr_g, CX - 0.0149, CX - 0.0132,
                     bevel_w=0.0, segs=1, slot=SLOT_EMISSIVE, pid=PID_EMISSIVE_SEAM)

    # Razor-thin 0.95mm tucked under-rail glacial seam along upper receiver (matches Concept_V2_03!)
    for sgn in (-1.0, 1.0):
        make_box(f"M4F_Body_UnderRailGlow_{'L' if sgn > 0 else 'R'}",
                 min(CX + sgn * 0.0094, CX + sgn * 0.0108),
                 max(CX + sgn * 0.0094, CX + sgn * 0.0108),
                 -0.1665, -0.008, 0.0978, 0.09875, bevel_w=0.00010, segs=1,
                 slot=SLOT_EMISSIVE, pid=PID_EMISSIVE_SEAM)

    # --- 2C. LEFT UPPER RECEIVER · SLEEK FLUSH CHAMFERED ARMOR BEZEL + 24-FACET FROST CRYSTAL CORE (Concept_V2_01/04!) ---
    bez_out = [
        (-0.0885, 0.0737), (-0.0730, 0.0862), (-0.0300, 0.0862),
        (-0.0145, 0.0737), (-0.0300, 0.0612), (-0.0730, 0.0612),
    ]
    bez_in = [
        (-0.0815, 0.0737), (-0.0695, 0.0824), (-0.0335, 0.0824),
        (-0.0215, 0.0737), (-0.0335, 0.0650), (-0.0695, 0.0650),
    ]
    bezel = make_prism_x("M4F_FrostCore_Bezel", bez_out, CX + 0.0162, CX + 0.0202,
                         bevel_w=0.0, segs=1, register=False, smooth=False)
    bez_hole = make_prism_x("Cut_BezHole", bez_in, CX + 0.0130, CX + 0.024,
                            bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(bezel, bez_hole)
    apply_bevel(bezel, 0.00065, 2, 32.0)
    finalize_mesh(bezel, True, 35.0)
    register_part(bezel, SLOT_BODY, "WPN_root", PID_FROST_TITANIUM)

    # Deep dark cryo-slate inner socket liner framing the faceted sapphire-ice crystal
    bez_liner = make_prism_x("M4F_FrostCore_DarkLiner", bez_in, CX + 0.0128, CX + 0.0184,
                             bevel_w=0.0, segs=1, register=False, smooth=False)
    lin_in = [
        (-0.0785, 0.0737), (-0.0680, 0.0808), (-0.0350, 0.0808),
        (-0.0245, 0.0737), (-0.0350, 0.0666), (-0.0680, 0.0666),
    ]
    lin_hole = make_prism_x("Cut_LinHole", lin_in, CX + 0.0105, CX + 0.022,
                            bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(bez_liner, lin_hole)
    finalize_mesh(bez_liner, True, 35.0)
    register_part(bez_liner, SLOT_BODY, "WPN_root", PID_CRYO_SLATE)

    # Sleek flush top/bottom dark retention tabs (NO bulky square boxes sticking out!)
    for cz_m in (0.0836, 0.0638):
        make_box(f"M4F_CoreBridge_{cz_m:.4f}",
                 CX + 0.0180, CX + 0.0205, -0.0565, -0.0465,
                 cz_m - 0.0014, cz_m + 0.0014, bevel_w=0.00028, segs=1,
                 slot=SLOT_BODY, pid=PID_CRYO_SLATE)

    # Deeper multi-tiered 24-facet diamond-cut Glacial Crystal Lens strictly FLUSH inside bezel (X <= 0.0198!)
    # Steeper facet inclinations make every triangular facet catch dramatic sapphire-to-cyan specular glints!
    c_verts = [
        # Ring 0: deep base seated inside dark liner (X=0.0138)
        (CX + 0.0138, -0.0790, 0.0737), (CX + 0.0138, -0.0682, 0.0812),
        (CX + 0.0138, -0.0515, 0.0812), (CX + 0.0138, -0.0348, 0.0812),
        (CX + 0.0138, -0.0240, 0.0737), (CX + 0.0138, -0.0348, 0.0662),
        (CX + 0.0138, -0.0515, 0.0662), (CX + 0.0138, -0.0682, 0.0662),
        # Ring 1: steeply canted pavilion shoulder (X=0.0172..0.0178)
        (CX + 0.0172, -0.0730, 0.0737), (CX + 0.0175, -0.0645, 0.0788),
        (CX + 0.0180, -0.0515, 0.0792), (CX + 0.0175, -0.0385, 0.0788),
        (CX + 0.0172, -0.0300, 0.0737), (CX + 0.0175, -0.0385, 0.0686),
        (CX + 0.0180, -0.0515, 0.0682), (CX + 0.0175, -0.0645, 0.0686),
        # Ring 2: razor-peaked emerald-cut crystal crown ridge (flush X=0.0198 — zero protrusion!)
        (CX + 0.0194, -0.0622, 0.0737),
        (CX + 0.0198, -0.0515, 0.0752),
        (CX + 0.0194, -0.0408, 0.0737),
        (CX + 0.0198, -0.0515, 0.0722),
    ]
    c_faces = []
    for i in range(8):
        j = (i + 1) % 8
        c_faces.append((i, j, 8 + j, 8 + i))
    # Star-cut crown facets connecting 8-ring to 4-ridge
    c_faces += [
        (8, 9, 16), (9, 10, 17), (9, 17, 16), (10, 11, 17),
        (11, 12, 18), (11, 18, 17), (12, 13, 18), (13, 14, 19),
        (13, 19, 18), (14, 15, 19), (15, 8, 16), (15, 16, 19),
        (16, 17, 18), (16, 18, 19),
    ]
    crys = make_obj("M4F_Receiver_FrostCrystalCore", c_verts, c_faces)
    finalize_mesh(crys, smooth=False)  # Crisp jewel facets!
    register_part(crys, SLOT_CRYSTAL, "WPN_root", PID_CRYSTAL_HEX)

    # --- 2D. RECEIVER TOP PICATINNY RAIL, SLEEK REAR CAP & SCULPTED REAR FOLDING SIGHT BASE ---
    make_picatinny_rail_y("M4F_Body_TopRail", -0.1665, -0.0080, RAIL_TOP_Z,
                          width_top=0.0163, tooth_h=0.0032, base_h=0.0022,
                          pitch=0.0102, tooth_len=0.0056, invert_z=False,
                          skip_ranges=[(-0.0465, -0.0315)], slot=SLOT_BODY,
                          pid_spine=PID_CRYO_SLATE, pid_tooth=PID_CRYO_SLATE)

    # Sleek tapered frost-titanium rear receiver top cowl over charging handle (eliminates chunky dark brick!)
    cowl = make_prism_y("M4F_Body_RearTopCap", [
        (CX - 0.0094, 0.0982), (CX + 0.0094, 0.0982),
        (CX + 0.0074, 0.1014), (CX - 0.0074, 0.1014),
    ], -0.0085, 0.0195, bevel_w=0.0, segs=1, register=False, smooth=False)
    cowl_slope = make_prism_x("Cut_CowlSlope", [(0.006, 0.103), (0.024, 0.103), (0.024, 0.0986)],
                              CX - 0.012, CX + 0.012, bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(cowl, cowl_slope)
    apply_bevel(cowl, 0.00038, 2, 32.0)
    finalize_mesh(cowl, True, 35.0)
    register_part(cowl, SLOT_BODY, "WPN_root", PID_FROST_TITANIUM)

    # Sleeker Low-Profile CNC Rear Folding Sight Base (twin beveled guard ears + windage drum + cross-bolt!)
    rs_base = make_prism_y("M4F_RearSight_Base", [
        (CX - 0.0096, 0.0994), (CX + 0.0096, 0.0994),
        (CX + 0.0096, 0.1046), (CX + 0.0070, 0.1092),
        (CX - 0.0070, 0.1092), (CX - 0.0096, 0.1046),
    ], -0.0455, -0.0322, bevel_w=0.0, segs=1, register=False, smooth=False)
    rs_u = make_box("Cut_RS_U", CX - 0.0042, CX + 0.0042, -0.0475, -0.0345, 0.1046, 0.1120, bevel_w=0.0, segs=1, register=False)
    bool_cut(rs_base, rs_u)
    apply_bevel(rs_base, 0.00035, 2, 32.0)
    finalize_mesh(rs_base, True, 35.0)
    register_part(rs_base, SLOT_BODY, "WPN_root", PID_CRYO_SLATE)
    make_torx_screw("M4F_RearSight_BoltL", (CX + 0.0096, -0.0388, 0.1022), (1, 0, 0), r=0.0018, depth=0.0012, slot=SLOT_BODY, pid=PID_FROST_BRIGHT)
    make_cyl("M4F_RearSight_WindageDrumR", (CX - 0.0114, -0.0388, 0.1044), (CX - 0.0092, -0.0388, 0.1044),
             0.0026, 0.0026, segs=14, bevel_w=0.00025, slot=SLOT_BODY, pid=PID_CRYO_SLATE)

    # --- 2E. RIGHT-SIDE REALISTIC STAMPED DUST COVER, SMOKED-BRONZE DEFLECTOR & INTEGRATED BILLET FORWARD ASSIST (Concept_V2_02/03!) ---
    # 1) Sleek stamped-steel Dark Gunmetal Dust Cover with twin recessed panels & tiny dark steel detent (1:1 Concept_V2_03!)
    dc = make_box("M4F_DustCover_Panel", CX - 0.0214, CX - 0.0184, -0.1490, -0.0635,
                  0.0484, 0.0632, bevel_w=0.0, segs=1, register=False)
    for dy0, dy1 in ((-0.1445, -0.1115), (-0.1005, -0.0680)):
        dcp = make_box(f"Cut_DCPok_{dy0:.3f}", CX - 0.0235, CX - 0.0205, dy0, dy1, 0.0510, 0.0604,
                       bevel_w=0.0, segs=1, register=False)
        bool_cut(dc, dcp)
    apply_bevel(dc, 0.00038, 2, 32.0)
    finalize_mesh(dc, True, 34.0)
    register_part(dc, SLOT_BODY, "WPN_root", PID_CRYO_SLATE)
    make_cyl("M4F_DustCover_HingeRod", (CX - 0.0195, -0.1535, 0.0634), (CX - 0.0195, -0.0595, 0.0634),
             0.0013, 0.0013, segs=12, bevel_w=0.0, slot=SLOT_BODY, pid=PID_CRYO_SLATE)
    # Tiny authentic dark-steel spring detent latch (replaces cartoonish bright white square!)
    make_cyl("M4F_DustCover_Detent", (CX - 0.0222, -0.1060, 0.0558), (CX - 0.0202, -0.1060, 0.0558),
             0.0017, 0.0017, segs=12, bevel_w=0.00025, slot=SLOT_BODY, pid=PID_FROST_BRIGHT)

    # 2) Sharp 3-plane swept CNC Brass Deflector wedge (dark weathered smoked titanium-bronze per Concept_V2_03!)
    def_yz = [
        (-0.0615, 0.0668), (-0.0435, 0.0668),
        (-0.0405, 0.0822), (-0.0550, 0.0822),
    ]
    def_ob = make_prism_x("M4F_BrassDeflector", def_yz, CX - 0.0268, CX - 0.0176,
                          bevel_w=0.0, segs=1, register=False, smooth=False)
    def_taper = make_prism_y("Cut_DefTaper", [
        (CX - 0.032, 0.088), (CX - 0.018, 0.088), (CX - 0.0272, 0.074), (CX - 0.032, 0.074),
    ], -0.066, -0.036, bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(def_ob, def_taper)
    apply_bevel(def_ob, 0.00060, 2, 32.0)
    finalize_mesh(def_ob, True, 35.0)
    register_part(def_ob, SLOT_BODY, "WPN_root", PID_BRASS_TITANIUM)

    # 3) Integrated Sculpted Rounded-Billet Forward Assist Housing seamlessly blended into upper receiver (1:1 Concept_V2_03!)
    fa_boss = make_prism_y("M4F_ForwardAssist_Boss", [
        (CX - 0.0174, 0.0604), (CX - 0.0218, 0.0612), (CX - 0.0246, 0.0636),
        (CX - 0.0256, 0.0672), (CX - 0.0256, 0.0696), (CX - 0.0244, 0.0728),
        (CX - 0.0214, 0.0748), (CX - 0.0174, 0.0756),
    ], -0.0385, 0.0095, bevel_w=0.0, segs=1, register=False, smooth=False)
    # Sleek tapered front ramp merging the forward-assist blister smoothly into the receiver side wall!
    fa_ramp = make_prism_x("Cut_FA_Ramp", [
        (-0.043, 0.058), (-0.022, 0.058), (-0.043, 0.078),
    ], CX - 0.029, CX - 0.0185, bevel_w=0.0, segs=1, register=False, smooth=False)
    bool_cut(fa_boss, fa_ramp)
    fa_bore = make_cyl_raw("Cut_FA_Bore", (CX - 0.0234, 0.0045, 0.0680), (CX - 0.0234, 0.0130, 0.0680),
                           0.0042, 0.0042, segs=16, cap=True)
    bool_cut(fa_boss, fa_bore)
    apply_bevel(fa_boss, 0.00055, 2, 34.0)
    finalize_mesh(fa_boss, True, 44.0)
    register_part(fa_boss, SLOT_BODY, "WPN_root", PID_FROST_TITANIUM)
    # Dark parkerized stepped rounded thumb plunger seated cleanly in the billet boss!
    make_cyl("M4F_ForwardAssist_Plunger", (CX - 0.0228, 0.0065, 0.0680), (CX - 0.0254, 0.0155, 0.0680),
             0.0046, 0.0050, segs=18, bevel_w=0.00055, slot=SLOT_BODY, pid=PID_CRYO_SLATE)

    # --- 2F. SCULPTED LOWER RECEIVER (EXACT FACTORY GRIP SEAT Z=0.0195 + CONTOURED BEAVERTAIL TANG!) ---
    lo_yz = [
        (-0.086, 0.0195),
        (0.0115, 0.0195),
        (0.0245, 0.0365),
        (0.0315, 0.0448),
        (0.0315, 0.0548),
        (-0.086, 0.0548),
    ]
    lower = make_prism_x("M4F_LowerReceiver", lo_yz, CX - 0.0174, CX + 0.0174,
                         bevel_w=0.0, segs=1, register=False, smooth=False)
    # Sculpted CNC billet lightening pockets on left & right lower receiver flanks (breaks flat slab!)
    for sgn in (-1.0, 1.0):
        lx0, lx1 = CX + sgn * 0.0160, CX + sgn * 0.022
        lpok = make_prism_x(f"Cut_LowerPok_{int(sgn)}", [
            (-0.072, 0.0238), (-0.022, 0.0238), (-0.012, 0.0320),
            (-0.012, 0.0485), (-0.072, 0.0485),
        ], min(lx0, lx1), max(lx0, lx1), bevel_w=0.0, segs=1, register=False, smooth=False)
        bool_cut(lower, lpok)
    apply_bevel(lower, 0.00055, 2, 32.0)
    finalize_mesh(lower, True, 35.0, weighted_normals=True)
    register_part(lower, SLOT_BODY, "WPN_root", PID_RUNE_PANEL)

    # Contoured AR-15 Lower Receiver Rear Grip Tang Web (X=+-11.2mm matching Factory 11.33mm!
    # Zero air gap under balanced_reargrip curved beavertail AND flush seat for factory/416/stable/phantom grips!)
    tang_yz = [
        (0.0060, 0.0205),
        (0.0160, 0.0265),
        (0.0240, 0.0335),
        (0.0345, 0.0365),
        (0.0345, 0.0560),
        (0.0060, 0.0548),
    ]
    make_prism_x("M4F_Lower_GripTang", tang_yz, CX - 0.0112, CX + 0.0112,
                 bevel_w=0.00055, segs=2, slot=SLOT_BODY, pid=PID_FROST_TITANIUM)

    # Sculpted Billet Magwell with Chamfered Front Corners + 2-Step Side Armor Pockets + Tight Front-Face Cryo-Gills!
    mw_yz = [
        (-0.1685, 0.0550),
        (-0.0780, 0.0550),
        (-0.0780, -0.0132),
        (-0.1685, -0.0016),
    ]
    magwell = make_prism_x("M4F_Magwell_Shell", mw_yz, CX - 0.0186, CX + 0.0186,
                           bevel_w=0.0, segs=1, register=False, smooth=False)
    mw_hole = make_box("Cut_MagChute", CX - 0.0122, CX + 0.0122, -0.1585, -0.0855, -0.025, 0.062,
                       bevel_w=0.0, segs=1, register=False)
    bool_cut(magwell, mw_hole)

    # 45-deg CNC chamfer on magwell front-left & front-right edges (sleek aerospace silhouette matching Concept_V2_04!)
    for sgn in (-1.0, 1.0):
        ch_xy = [
            (CX + sgn * 0.0148, -0.1720), (CX + sgn * 0.0220, -0.1720),
            (CX + sgn * 0.0220, -0.1635),
        ]
        if sgn < 0:
            ch_xy = list(reversed(ch_xy))
        cv = [(x, y, -0.018) for x, y in ch_xy] + [(x, y, 0.058) for x, y in ch_xy]
        cf = [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
        ch_ob = make_obj(f"Cut_MagCham_{int(sgn)}", cv, cf)
        bool_cut(magwell, ch_ob)

    # Sculpted 3D CNC architectural stepped magwell side pockets (splits front cryo-gill armor from rear panel per Concept_V2_01/02!)
    for sgn in (-1.0, 1.0):
        mx0, mx1 = CX + sgn * 0.0168, CX + sgn * 0.023
        # Rear stepped CNC pocket (hosts subtle vertical Nordic spear filigree on right, clean forged armor on left!)
        mpok = make_prism_x(f"Cut_MagSidePok_{int(sgn)}", [
            (-0.138, 0.0065), (-0.088, 0.0010), (-0.088, 0.0435),
            (-0.114, 0.0485), (-0.138, 0.0445),
        ], min(mx0, mx1), max(mx0, mx1), bevel_w=0.0, segs=1, register=False, smooth=False)
        bool_cut(magwell, mpok)

    # 3 Bold Angled Recessed Front-Bevel & Side-Wrap Cryo-Gill Louver Channels (Concept_V2_01/02/04!)
    for k in range(3):
        z_f = 0.0098 + k * 0.0088
        gill_yz = [
            (-0.174, z_f), (-0.1605, z_f),
            (-0.1465, z_f + 0.0044), (-0.1465, z_f + 0.0074),
            (-0.1605, z_f + 0.0034), (-0.174, z_f + 0.0034),
        ]
        gc = make_prism_x(f"Cut_MagGill_{k}", gill_yz, CX - 0.023, CX + 0.023,
                          bevel_w=0.0, segs=1, register=False, smooth=False)
        bool_cut(magwell, gc)

    apply_bevel(magwell, 0.00055, 2, 32.0)
    finalize_mesh(magwell, True, 35.0, weighted_normals=True)
    register_part(magwell, SLOT_BODY, "WPN_root", PID_RUNE_PANEL)

    # Dark cryo-slate louver backing plate + 3 DEEPLY recessed frosty cryo-gill cores (3.0mm recessed inside dark metallic ribs!)
    make_box("M4F_MagGill_DarkBack", CX - 0.0144, CX + 0.0144, -0.1650, -0.1475,
             0.0075, 0.0370, bevel_w=0.0002, segs=1, slot=SLOT_BODY, pid=PID_INNER_CAVITY)
    for k in range(3):
        z_f = 0.0105 + k * 0.0088
        gill_g = [
            (-0.1648, z_f), (-0.1604, z_f),
            (-0.1480, z_f + 0.0039), (-0.1480, z_f + 0.0060),
            (-0.1604, z_f + 0.0021), (-0.1648, z_f + 0.0021),
        ]
        make_prism_x(f"M4F_MagGillGlow_{k}", gill_g, CX - 0.0156, CX + 0.0156,
                     bevel_w=0.0, segs=1, slot=SLOT_EMISSIVE, pid=PID_EMISSIVE_SEAM)

    # Monolithic Forged Frost-Titanium Flared Magwell Lip Collar (matches Concept_V2_01/02/04!)
    def mw_ring(y0, y1, z_f, z_r, hw):
        return [
            (CX - hw, y0, z_f), (CX + hw, y0, z_f),
            (CX + hw, y1, z_r), (CX - hw, y1, z_r),
        ]
    r_top = mw_ring(-0.1688, -0.0778, 0.0038, -0.0080, 0.0187)
    r_bot = mw_ring(-0.1712, -0.0762, -0.0018, -0.0136, 0.0205)
    r_inb = mw_ring(-0.1590, -0.0850, -0.0016, -0.0134, 0.0124)
    r_int = mw_ring(-0.1585, -0.0855, 0.0038, -0.0080, 0.0124)
    cv = r_top + r_bot + r_inb + r_int
    cf = []
    for i in range(4):
        j = (i + 1) % 4
        cf.append((i, j, 4 + j, 4 + i))
        cf.append((4 + i, 4 + j, 8 + j, 8 + i))
        cf.append((8 + i, 8 + j, 12 + j, 12 + i))
        cf.append((12 + i, 12 + j, j, i))
    collar = make_obj("M4F_Magwell_FlaredCollar", cv, cf)
    apply_bevel(collar, 0.00045, 2, 30.0)
    finalize_mesh(collar, True, 34.0)
    register_part(collar, SLOT_BODY, "WPN_root", PID_FROST_TITANIUM)

    # Slim Sculpted Chamfered Forged-Titanium Trigger Guard solidly anchored at BOTH front magwell & rear grip ear!
    tg_pts = [
        (-0.0825, 0.0035), (-0.0750, -0.0108), (-0.0328, -0.0108),
        (-0.0205, 0.0185), (-0.0245, 0.0195), (-0.0354, -0.0076),
        (-0.0724, -0.0076), (-0.0790, 0.0045),
    ]
    make_prism_x("M4F_TriggerGuard", tg_pts, CX - 0.0056, CX + 0.0056,
                 bevel_w=0.00045, segs=2, slot=SLOT_BODY, pid=PID_FROST_TITANIUM)

    # Rear Buffer-Tube Tower, Castle Nut, Coupler Neck & Tucked QD Sling Loop (EXACT Z=0.0722 / Y=0.0452 mating ALL 7 stocks!)
    make_cyl("M4F_BufferTower", (CX, 0.0160, 0.0720), (CX, 0.0355, 0.0720),
             0.0176, 0.0172, segs=28, bevel_w=0.00055, slot=SLOT_BODY, pid=PID_FROST_TITANIUM)
    cnut = make_cyl_raw("M4F_CastleNut", (CX, 0.0350, 0.0722), (CX, 0.0452, 0.0722),
                        0.0162, 0.0162, segs=24, cap=True)
    for k in range(4):
        ang = math.radians(k * 90.0 + 45.0)
        nx = CX + math.cos(ang) * 0.0166
        nz = 0.0722 + math.sin(ang) * 0.0166
        nb = make_box(f"Cut_CNut_{k}", nx - 0.0024, nx + 0.0024, 0.0395, 0.0470, nz - 0.0024, nz + 0.0024,
                      bevel_w=0.0, segs=1, register=False)
        bool_cut(cnut, nb)
    apply_bevel(cnut, 0.00030, 1, 34.0)
    finalize_mesh(cnut, True, 36.0)
    register_part(cnut, SLOT_BODY, "WPN_root", PID_CRYO_SLATE)
    # Precision dark-steel buffer tube coupling collar bridging Y=0.0430..0.0485 (r=12.0mm plugs flush into all aftermarket stocks!)
    make_cyl("M4F_BufferTube_Coupler", (CX, 0.0430, 0.0723), (CX, 0.0485, 0.0723),
             0.0120, 0.0120, segs=24, bevel_w=0.00025, slot=SLOT_BODY, pid=PID_BARREL_STEEL)

    # Clean rear receiver endplate seated cleanly ABOVE balanced_reargrip beavertail (Z=0.0448..0.0720)
    ep = make_box("M4F_EndPlate", CX - 0.0148, CX + 0.0148, 0.0275, 0.0355, 0.0448, 0.0720,
                  bevel_w=0.0, segs=1, register=False)
    for sgn in (-1.0, 1.0):
        # Compact ambidextrous QD sling loop tucked high & tight at Z=0.0555 (100% clear of balanced_reargrip & core/qr stocks!)
        ear = make_cyl_raw(f"M4F_SlingLoop_{int(sgn)}", (CX + sgn * 0.0135, 0.0315, 0.0555),
                           (CX + sgn * 0.0195, 0.0315, 0.0555), 0.0066, 0.0066, segs=18, cap=True)
        hole = make_cyl_raw(f"Cut_SlingHole_{int(sgn)}", (CX + sgn * 0.011, 0.0315, 0.0555),
                            (CX + sgn * 0.022, 0.0315, 0.0555), 0.0038, 0.0038, segs=16, cap=True)
        bool_cut(ear, hole)
        apply_bevel(ear, 0.00030, 1, 34.0)
        finalize_mesh(ear, True, 36.0)
        register_part(ear, SLOT_BODY, "WPN_root", PID_CRYO_SLATE)
    apply_bevel(ep, 0.00045, 2, 32.0)
    finalize_mesh(ep, True, 34.0)
    register_part(ep, SLOT_BODY, "WPN_root", PID_CRYO_SLATE)

    # Left & Right Controls (Sculpted Tapered AR Selector Levers, Low-Profile Mag Release Fence & Countersunk Dimpled Pins)
    for sgn in (-1.0, 1.0):
        make_cyl(f"M4F_Selector_Drum_{int(sgn)}", (CX + sgn * 0.0155, -0.0125, 0.0365),
                 (CX + sgn * 0.0198, -0.0125, 0.0365), 0.0044, 0.0041, segs=18, bevel_w=0.0003,
                 slot=SLOT_BODY, pid=PID_CRYO_SLATE)
        sel_yz = [(-0.0148, 0.0372), (-0.0102, 0.0372), (-0.0110, 0.0242), (-0.0140, 0.0242)]
        make_prism_x(f"M4F_Selector_Lever_{int(sgn)}", sel_yz,
                     min(CX + sgn * 0.0176, CX + sgn * 0.0216),
                     max(CX + sgn * 0.0176, CX + sgn * 0.0216),
                     bevel_w=0.00040, segs=2, slot=SLOT_BODY, pid=PID_CRYO_SLATE)

    # Right ribbed oval magazine release button tucked inside sculpted billet fence (Concept_V2_02!)
    make_prism_x("M4F_MagRel_Fence", [
        (-0.0975, 0.0368), (-0.0948, 0.0342), (-0.0802, 0.0342), (-0.0775, 0.0368),
        (-0.0775, 0.0442), (-0.0802, 0.0468), (-0.0948, 0.0468), (-0.0975, 0.0442),
    ], CX - 0.0195, CX - 0.0170, bevel_w=0.00045, segs=2, slot=SLOT_BODY, pid=PID_FROST_TITANIUM)
    mrel = make_prism_x("M4F_MagRelease_R", [
        (-0.0948, 0.0378), (-0.0930, 0.0360), (-0.0820, 0.0360), (-0.0802, 0.0378),
        (-0.0802, 0.0432), (-0.0820, 0.0450), (-0.0930, 0.0450), (-0.0948, 0.0432),
    ], CX - 0.0212, CX - 0.0188, bevel_w=0.0, segs=1, register=False, smooth=False)
    for k in range(4):
        ry_g = -0.0924 + k * 0.0031
        rg = make_box(f"Cut_MRelRib_{k}", CX - 0.0224, CX - 0.0205, ry_g, ry_g + 0.0010, 0.0355, 0.0455,
                      bevel_w=0.0, segs=1, register=False)
        bool_cut(mrel, rg)
    apply_bevel(mrel, 0.00022, 1, 32.0)
    finalize_mesh(mrel, True, 35.0)
    register_part(mrel, SLOT_BODY, "WPN_root", PID_CRYO_SLATE)

    # Countersunk beveled Takedown & Pivot Pins with realistic center dimples
    for py, pz in ((-0.1565, 0.0525), (0.0085, 0.0505)):
        pin = make_cyl_raw(f"M4F_RecPin_{py:.3f}", (CX - 0.0192, py, pz), (CX + 0.0192, py, pz),
                           0.0035, 0.0035, segs=18, cap=True)
        for sgn in (-1.0, 1.0):
            dimp = make_cyl_raw(f"Cut_PinDimple_{py:.3f}_{int(sgn)}",
                                (CX + sgn * 0.0176, py, pz), (CX + sgn * 0.0210, py, pz),
                                0.0014, 0.0014, segs=12, cap=True)
            bool_cut(pin, dimp)
        apply_bevel(pin, 0.00028, 1, 34.0)
        finalize_mesh(pin, True, 36.0)
        register_part(pin, SLOT_BODY, "WPN_root", PID_CRYO_SLATE)
    for py, pz in ((-0.0565, 0.0320), (-0.0285, 0.0315)):
        make_cyl(f"M4F_TrigPin_{py:.3f}", (CX - 0.0180, py, pz), (CX + 0.0180, py, pz),
                 0.0019, 0.0019, segs=14, bevel_w=0.00018, slot=SLOT_BODY, pid=PID_CRYO_SLATE)


# =============================================================================
# PART 3: MOVING MECHANICAL SUB-ASSEMBLIES ON EXACT M4A1 BONES
# =============================================================================
def build_moving_mechanisms():
    # 1) WPN_bolt: Dark oil-rubbed machined steel bolt carrier with 14 crisp vertical serrations + dual recessed gas ports
    bc = make_cyl_raw("M4F_BoltCarrier", (CX, -0.1540, 0.0728), (CX, -0.0420, 0.0728),
                      0.0098, 0.0098, segs=28, cap=True)
    for k in range(14):
        yn = -0.1090 + k * 0.0029
        nc = make_box(f"Cut_BoltSerr_{k}", CX - 0.0120, CX - 0.0076, yn, yn + 0.0013, 0.0684, 0.0772,
                      bevel_w=0.0, segs=1, register=False)
        bool_cut(bc, nc)
    for yp in (-0.129, -0.1215):
        pc = make_cyl_raw(f"Cut_BoltPort_{yp:.3f}", (CX - 0.012, yp, 0.0728), (CX - 0.0025, yp, 0.0728),
                          0.0017, 0.0017, segs=12, cap=True)
        bool_cut(bc, pc)
    fl = make_box("Cut_BoltFlat", CX - 0.0120, CX - 0.0086, -0.145, -0.112, 0.0692, 0.0764,
                  bevel_w=0.0, segs=1, register=False)
    bool_cut(bc, fl)
    finalize_mesh(bc, True, 36.0)
    register_part(bc, SLOT_BODY, "WPN_bolt", PID_BOLT_SILVER)

    # 2) WPN_ChargingHandle: Swept-Back Raptor Frost-Wing T-Charging Handle (sleek angled wings + lightening bores!)
    make_box("M4F_CH_Shaft", CX - 0.0068, CX + 0.0068, -0.0265, 0.0175, 0.0890, 0.0972,
             bevel_w=0.00035, segs=1, slot=SLOT_BODY, bone="WPN_ChargingHandle", pid=PID_CRYO_SLATE)

    # Swept-back raptor wing contour in XY extruded vertically (tapered sleek aerospace silhouette in 1P!)
    wing_xy = [
        (CX - 0.0242, 0.0148), (CX - 0.0085, 0.0108), (CX + 0.0085, 0.0108), (CX + 0.0242, 0.0148),
        (CX + 0.0242, 0.0224), (CX + 0.0185, 0.0248), (CX - 0.0185, 0.0248), (CX - 0.0242, 0.0224),
    ]
    def make_wing_slab(name, z0, z1):
        n = len(wing_xy)
        vs = [(x, y, z0) for x, y in wing_xy] + [(x, y, z1) for x, y in wing_xy]
        fs = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
        for i in range(n):
            j = (i + 1) % n
            fs.append((i, j, j + n, i + n))
        return make_obj(name, vs, fs)

    wing_top = make_wing_slab("M4F_CH_WingTop", 0.0954, 0.0986)
    for sgn in (-1.0, 1.0):
        hc = make_cyl_raw(f"Cut_CHHole_{int(sgn)}", (CX + sgn * 0.0182, 0.0188, 0.0930),
                          (CX + sgn * 0.0182, 0.0188, 0.1020), 0.0024, 0.0024, segs=14, cap=True)
        bool_cut(wing_top, hc)
    apply_bevel(wing_top, 0.00038, 2, 32.0)
    finalize_mesh(wing_top, True, 35.0)
    register_part(wing_top, SLOT_BODY, "WPN_ChargingHandle", PID_FROST_BRIGHT)

    wing_bot = make_wing_slab("M4F_CH_WingBot", 0.0890, 0.0920)
    apply_bevel(wing_bot, 0.00035, 2, 32.0)
    finalize_mesh(wing_bot, True, 35.0)
    register_part(wing_bot, SLOT_BODY, "WPN_ChargingHandle", PID_FROST_TITANIUM)

    make_box("M4F_CH_CenterBridge", CX - 0.0080, CX + 0.0080, 0.0115, 0.0245, 0.0892, 0.0982,
             bevel_w=0.00035, segs=1, slot=SLOT_BODY, bone="WPN_ChargingHandle", pid=PID_CRYO_SLATE)
    make_box("M4F_CH_LatchL", CX + 0.0075, CX + 0.0235, 0.0112, 0.0168, 0.0916, 0.0958,
             bevel_w=0.00030, segs=1, slot=SLOT_BODY, bone="WPN_ChargingHandle", pid=PID_CRYO_SLATE)

    # 3) WPN_BoltCatch: Ribbed CNC left-side bolt catch paddle (cleanly below Z=0.0610!)
    make_box("M4F_BoltCatch_Stem", CX + 0.0140, CX + 0.0195, -0.0968, -0.0902, 0.0395, 0.0604,
             bevel_w=0.00040, segs=2, slot=SLOT_BODY, bone="WPN_BoltCatch", pid=PID_CRYO_SLATE)
    up_pad = make_box("M4F_BoltCatch_UpperPad", CX + 0.0175, CX + 0.0212, -0.0982, -0.0888, 0.0522, 0.0604,
                      bevel_w=0.0, segs=1, register=False)
    for k in range(3):
        rz = 0.0536 + k * 0.0022
        rc = make_box(f"Cut_BCRib_{k}", CX + 0.0198, CX + 0.0225, -0.099, -0.088, rz, rz + 0.0009,
                      bevel_w=0.0, segs=1, register=False)
        bool_cut(up_pad, rc)
    apply_bevel(up_pad, 0.00028, 1, 32.0)
    finalize_mesh(up_pad, True, 35.0)
    register_part(up_pad, SLOT_BODY, "WPN_BoltCatch", PID_CRYO_SLATE)
    make_box("M4F_BoltCatch_LowerPad", CX + 0.0172, CX + 0.0206, -0.0975, -0.0895, 0.0396, 0.0462,
             bevel_w=0.00040, segs=2, slot=SLOT_BODY, bone="WPN_BoltCatch", pid=PID_CRYO_SLATE)

    # 4) WPN_Trigger: Sculpted flat-face tactical trigger
    trig_yz = [
        (-0.0522, 0.0245), (-0.0465, 0.0245),
        (-0.0480, -0.0048), (-0.0518, -0.0052),
        (-0.0530, 0.0020),
    ]
    make_prism_x("M4F_Trigger_Shoe", trig_yz, CX - 0.0032, CX + 0.0032,
                 bevel_w=0.00045, segs=2, slot=SLOT_BODY, bone="WPN_Trigger", pid=PID_CRYO_SLATE)


print("BUILDING M4A1 FROST ARCANE V2 PASS 2 (100% V2 CONCEPT FIDELITY)...", flush=True)
build_barrel_and_cryo_handguard()
build_receiver_and_frost_core()
build_moving_mechanisms()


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


def unwrap_slot_group(objs, island_margin=0.0035, angle_deg=48.0):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        if not ob.data.uv_layers:
            ob.data.uv_layers.new(name="UV0")
        ob.data.uv_layers.active = ob.data.uv_layers[0]
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle_deg), island_margin=island_margin,
                             area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=island_margin)
    bpy.ops.object.mode_set(mode="OBJECT")


def assign_world_uvs_special(objs):
    """For SLOT_CRYSTAL & SLOT_EMISSIVE: clean planar world-space UV0 + normalized UV1(Y_norm, Z_norm).
    On SLOT_EMISSIVE: UV1.x encodes zone (0.0=Handguard Core, 0.5=UnderRail Seam, 1.0=Magwell/Rear Slits)
    so UE shader can grade intensity per zone!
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
                uv0[li].uv = ((v.y + 0.42) * 6.0, (v.z + 0.05) * 6.0)
                if ob["slot"] == SLOT_EMISSIVE:
                    if v.z > 0.095:
                        zone = 0.5  # Under-rail seam
                    elif v.y < -0.185 and v.z > 0.045:
                        zone = 0.0  # Internal handguard cryo-conduit core
                    else:
                        zone = 1.0  # Magwell front cryo-gills & rear 3 micro-vents
                    zn = max(0.0, min(1.0, (v.z + 0.02) / 0.13))
                    uv1[li].uv = (zone, zn)
                else:
                    yn = max(0.0, min(1.0, (v.y + 0.40) / 0.45))
                    zn = max(0.0, min(1.0, (v.z + 0.02) / 0.13))
                    uv1[li].uv = (yn, zn)


grouped = {}
for ob in ALL_PARTS:
    grouped.setdefault((ob["slot"], ob["bone"]), []).append(ob)

JOINED = []
SLOT_TO_OBJS = {}
for (slot, bone), obs in grouped.items():
    short = slot.replace("_001", "").replace("M_M4Frost_", "") + "_" + bone.replace("WPN_", "")
    j = join_objects(f"M4Frost_{short}", obs, slot, bone)
    JOINED.append(j)
    SLOT_TO_OBJS.setdefault(slot, []).append(j)

BAKE_SLOTS = [
    ("Body", SLOT_BODY, 4096),
    ("Handguard", SLOT_HG, 2048),
]
for short_nm, slot_k, _ in BAKE_SLOTS:
    if slot_k in SLOT_TO_OBJS:
        unwrap_slot_group(SLOT_TO_OBJS[slot_k], island_margin=0.0035)
        for ob in SLOT_TO_OBJS[slot_k]:
            me = ob.data
            if len(me.uv_layers) < 2:
                me.uv_layers.new(name="UV1")
            uv1 = me.uv_layers[1].data
            for poly in me.polygons:
                for li in poly.loop_indices:
                    v = me.vertices[me.loops[li].vertex_index].co
                    yn = max(0.0, min(1.0, (v.y + 0.40) / 0.45))
                    zn = max(0.0, min(1.0, (v.z + 0.02) / 0.13))
                    uv1[li].uv = (yn, zn)

for special_slot in (SLOT_CRYSTAL, SLOT_EMISSIVE):
    if special_slot in SLOT_TO_OBJS:
        assign_world_uvs_special(SLOT_TO_OBJS[special_slot])

master_blend = SRC_DIR / "M4_FrostArcane_Master.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
print(f"SAVED_M4_FROST_MASTER_BLEND: {master_blend}", flush=True)

total_tris_est = 0
for ob in JOINED:
    ob.data.calc_loop_triangles()
    nt = len(ob.data.loop_triangles)
    total_tris_est += nt
    print(f"PART: {ob.name:36s} slot={ob['slot']:24s} bone={ob['bone']:20s} tris={nt:6d}", flush=True)
print(f"TOTAL_NEW_FROST_TRIS={total_tris_est}", flush=True)

if SKIP_BAKE:
    print("SKIP_BAKE=True -> ready for Pass 2 Cycles studio review!", flush=True)
    sys.exit(0)

# =============================================================================
# CYCLES OFFLINE BAKE (POS float32, NRM, PID, AOEDGE)
# =============================================================================
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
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
        ao.samples = 16
        ao.inputs["Distance"].default_value = 0.038
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        bevel = nt.nodes.new("ShaderNodeBevel")
        bevel.samples = 6
        bevel.inputs["Radius"].default_value = 0.0018
        vsub = nt.nodes.new("ShaderNodeVectorMath")
        vsub.operation = "DISTANCE"
        nt.links.new(geom.outputs["Normal"], vsub.inputs[0])
        nt.links.new(bevel.outputs["Normal"], vsub.inputs[1])
        mran = nt.nodes.new("ShaderNodeMapRange")
        mran.inputs["From Min"].default_value = 0.02
        mran.inputs["From Max"].default_value = 0.42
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
        print(f"BAKED_M4FROST: {out_p.name} ({res}px)", flush=True)
    for o, ms in orig_mats.items():
        o.data.materials.clear()
        for m in ms:
            o.data.materials.append(m)


for short_nm, slot_k, res in BAKE_SLOTS:
    if slot_k in SLOT_TO_OBJS:
        bake_slot_maps(short_nm, SLOT_TO_OBJS[slot_k], res)

FLIP = np.array([0.01, -0.01, 0.01], dtype=np.float64)


def export_ue_bin(ob):
    me = ob.data
    me.calc_loop_triangles()
    co = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    nn = np.array([tuple(n.vector) for n in me.corner_normals], dtype=np.float64)
    bone = ob.get("bone", "WPN_root")

    co = co @ WPN_ROOT_MAT[:3, :3].T + WPN_ROOT_MAT[:3, 3]
    nn = nn @ WPN_ROOT_MAT[:3, :3].T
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


manifest = {"frost_parts": []}
total_tris = 0
for ob in JOINED:
    h = export_ue_bin(ob)
    manifest["frost_parts"].append(h)
    total_tris += h["triangles"]
    print(f"EXPORTED_M4FROST: {h['name']:36s} slot={h['slot']:24s} bone={h['bone']:20s} tris={h['triangles']:6d}", flush=True)

manifest["total_new_tris"] = total_tris
(EXP_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"M4_FROST_BLENDER_COMPLETE: total_new_tris={total_tris}", flush=True)
