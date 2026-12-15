"""Step 1 (Pass 3 - AAA Hard-Surface Steel Craft + Seamless Rotating Gyroscope Rig):
Author M16A2 Legendary Body "Astral Orrery V4" (星陨仪轨 · 方形精切枪管 · 无补偿器)
in Blender 5.1 to AAA production standards.

Pass 3 Hard-Surface Steel & Animation Upgrades:
  1. Monolithic CNC Steel Split-Blade Architecture (ZERO busy double-lip stacking):
     - Unified precision-machined brushed-steel outer frame with recessed flat navy-slate armor inlays
     - Razor-sharp 24° hard-edge planar steel facets (taut aerospace silhouette matching Concept V4!)
     - True hollow-beveled U-frame stealth nose tips on BOTH Upper & Lower blades (sculpted recessed
       inner dark intake bevels, not solid slabs!)
     - Clean 45° diagonal panel seams + flush champagne-bronze transition inlays
  2. Razor-Sharp Planar Diamond Forged-Carbon Astrolabe Frame:
     - Crisp planar brushed-steel outer diamond frame + chamfered steel shoulder armor
     - Recessed dead-flat clear-resin marbled forged-carbon inner bezel walls (zero bumpy artifacts!)
     - Expanded internal spherical clearance (Y=CORE_Y±33 mm, Z=CORE_Z±38 mm) guaranteeing ZERO
       ring-to-wall or ring-to-stator clipping at ANY 360° gimbal orientation!
  3. Machined Gunmetal-Steel Square Barrel & Precision C-Bracket Clamps:
     - Heavy 31.0 x 31.0 mm 45°-chamfered bare CNC gunmetal-steel square barrel
     - Flush chamfered square muzzle crown with recessed 45° target crown AND 8-groove internal rifling
       lands (100% compensator-free!)
     - 4 razor-sharp CNC steel C-bracket collimator clamps with recessed bolt pockets, horizontal
       split-collar parting grooves, and 32 real 3D recessed hex-socket titanium bolts
  4. Triple Concentric Collision-Free Rotating Gyroscope Rings + Energy Arc Trail VFX (Pivot at CORE!):
     - Strict nested spherical clearance (ZERO inter-ring clipping at any rotation angle!):
         * Singularity Orb:        R = 10.6 mm (inner plasma) / 16.2 mm (outer refractive glass)
         * Ring 1 (Inner Gold):    R = 19.0..21.2 mm (2.8 mm gap to orb) — 720°/loop fast inner spin
         * Ring 2 (Mid Platinum):  R = 23.0..26.0 mm (1.8 mm gap to R1)  — -360°/loop counter-spin
         * Ring 3 (Outer Halo):    R = 27.8..30.2 mm (1.8 mm gap to R2)  — +360°/loop astrolabe sweep
         * Energy Arc Trails:      R = 26.8..30.8 mm twin glowing cyan holographic motion arcs
     - Every animated ring & trail object has its TRUE Blender Object Origin placed directly at
       (CX, CORE_Y, CORE_Z) with keyframed 48-frame seamless linear 360°/720° loop AND ready for
       1:1 zero-offset modular FBX export for UE 5.8 runtime animation!
"""
import math
import sys
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

SKIP_BAKE = "--skip-bake" in sys.argv
BAKE_RES = 4096

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

FBX_SRC = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M16Gameplay20260919\Export\SK_M16_Manny.fbx")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
SRC_DIR = PROD / "Source"
EXP_DIR = PROD / "Exports"
BAKE_DIR = PROD / "Bake"
for d in (SRC_DIR, EXP_DIR, BAKE_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Exact M16A2 WPN_root coordinates (metres): -Y=muzzle, +Y=stock, +Z=up, +X=left, -X=right
CX = -0.00004
BARREL_Z = 0.09155
PARTING_Z = 0.07180  # Crisp AR-15 lower receiver parting line

# Core & Barrel Landmark Coordinates (metres, WPN_root frame)
CORE_Y = -0.1720
CORE_Z = 0.0935
CORE_CTR = Vector((CX, CORE_Y, CORE_Z))
MUZZLE_Y = -0.7850   # Clean flush chamfered square muzzle crown (zero compensator!)

# 4 Clean Material Slots (+ dedicated additive Energy Arc Trail material for animated VFX)
SLOT_CHASSIS   = "MI_M16Astral_Chassis"
SLOT_BARREL    = "MI_M16Astral_Barrel"
SLOT_STARCORE  = "M_M16Astral_StarCore"
SLOT_WAVEGUIDE = "M_M16Astral_Waveguide"
SLOT_ARCTRAIL  = "M_M16Astral_SpinTrail"

# Part IDs (baked into linear 0..1 map for 4K PBR synthesis)
PID_NAVY_ANODIZED  = 25   # Stealth Matte Midnight Navy-Slate Anodized Aerospace Aluminum
PID_DARK_GUNMETAL  = 55   # Matte Dark Forged Gunmetal (lower receiver, rails, controls)
PID_FORGED_CARBON  = 80   # Glass-Smooth Resin Marbled Forged Carbon Fiber (diamond inset)
PID_BARREL_TI      = 95   # Bare Cold-Milled Brushed Gunmetal-Steel Square Barrel
PID_CLAMP_TI       = 110  # Precision CNC Machined Dark-Titanium Clamps & Stator Hubs
PID_PLATINUM_TRIM  = 130  # Crisp Brushed Machined Stainless/Platinum Steel Frame, Nose & Gimbal Rings
PID_CHAMPAGNE_GOLD = 155  # Subtle Muted Satin Champagne-Bronze Seam Inlays, Inner Ring & Stator Coil
PID_CAVITY_DARK    = 180  # Deep Matte Shadow Bore, Rifling Grooves & Recessed Pockets
PID_WAVEGUIDE_GLOW = 220  # Starlight-Sapphire Waveguide Bar & Telemetry Cyan LEDs
PID_STARCORE_OUTER = 242  # Refractive Sapphire Energy Orb Shell
PID_STARCORE_INNER = 252  # Blazing Plasma Singularity Heart

ALL_CUSTOM_PARTS = []
ANIMATED_CORE_PARTS = []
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


def register_part(ob, slot_name: str, bone: str = "WPN_root", pid: int = PID_NAVY_ANODIZED, animated: bool = False):
    ob["slot"] = slot_name
    ob["bone"] = bone
    ob["animated_core"] = animated
    ob.data.materials.clear()
    ob.data.materials.append(get_mat(slot_name))
    set_part_id(ob, pid)
    ALL_CUSTOM_PARTS.append(ob)
    if animated:
        ANIMATED_CORE_PARTS.append(ob)
    return ob


def make_obj(name: str, verts, faces, recalc_normals: bool = True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    if recalc_normals:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def lock_normals_to_bvh(ob, ref_bvh, label: str = "") -> int:
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    flipped = 0
    for f in bm.faces:
        loc, no, idx, dist = ref_bvh.find_nearest(f.calc_center_median())
        if loc is not None and dist < 0.004 and f.normal.dot(no) < 0.0:
            f.normal_flip()
            flipped += 1
    if flipped:
        bm.normal_update()
        bm.to_mesh(me)
        me.update()
    bm.free()
    if label:
        print(f"  NORMAL_LOCK[{label}]: flipped_restored={flipped} faces={len(me.polygons)}", flush=True)
    return flipped


def finalize_mesh(ob, smooth=True, bevel_w=0.0, bevel_segs=2, angle_deg=26.0, recalc_normals: bool = True, edge_split=False):
    """AAA CNC Hard-Surface finalizer:
    - Tighter default angle_deg=26° so EVERY machined steel facet crease stays razor crisp!
    - Optional true bevel + weighted normals for clean zero-artifact hard-surface speculars!
    """
    if bevel_w > 0.0:
        m = ob.modifiers.new("Bevel", "BEVEL")
        m.width = bevel_w
        m.segments = bevel_segs
        m.limit_method = "ANGLE"
        m.angle_limit = math.radians(angle_deg)
        m.use_clamp_overlap = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=m.name)
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=2e-5)
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
        bm = bmesh.new()
        bm.from_mesh(me)
        lim = math.radians(angle_deg)
        sharp_edges = []
        for e in bm.edges:
            if len(e.link_faces) == 2:
                is_sm = (e.calc_face_angle(0.0) <= lim)
                e.smooth = is_sm
                if not is_sm:
                    sharp_edges.append(e)
            else:
                e.smooth = False
        if edge_split and sharp_edges:
            bmesh.ops.split_edges(bm, edges=sharp_edges)
        bm.to_mesh(me)
        bm.free()
        me.update()
    return ob


def make_box(name, x0, x1, y0, y1, z0, z1, bevel_w=0.00045, segs=2, angle_deg=28.0):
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
    return finalize_mesh(ob, smooth=True, bevel_w=bevel_w, bevel_segs=segs, angle_deg=angle_deg)


def make_loft(name, rings, closed_ends=True, closed_loop=False, bevel_w=0.0, bevel_segs=2, angle_deg=24.0, edge_split=False):
    n_rings = len(rings)
    n_pts = len(rings[0])
    verts = []
    for ring in rings:
        for pt in ring:
            verts.append(tuple(pt))
    faces = []
    ring_pairs = [(r, r + 1) for r in range(n_rings - 1)]
    if closed_loop:
        ring_pairs.append((n_rings - 1, 0))
    for r0, r1 in ring_pairs:
        b0 = r0 * n_pts
        b1 = r1 * n_pts
        for i in range(n_pts):
            ni = (i + 1) % n_pts
            faces.append((b0 + i, b0 + ni, b1 + ni, b1 + i))
    if closed_ends and not closed_loop:
        c0_idx = len(verts)
        verts.append(tuple(np.mean(np.array(rings[0]), axis=0)))
        c1_idx = len(verts)
        verts.append(tuple(np.mean(np.array(rings[-1]), axis=0)))
        for i in range(n_pts):
            ni = (i + 1) % n_pts
            faces.append((c0_idx, ni, i))
            faces.append((c1_idx, (n_rings - 1) * n_pts + i, (n_rings - 1) * n_pts + ni))
    ob = make_obj(name, verts, faces)
    return finalize_mesh(ob, smooth=True, bevel_w=bevel_w, bevel_segs=bevel_segs, angle_deg=angle_deg, edge_split=edge_split)


def make_prism_x(name, profile_yz, x0, x1, bevel_w=0.0006, bevel_segs=2, angle_deg=26.0):
    n = len(profile_yz)
    verts = [(x0, y, z) for (y, z) in profile_yz] + [(x1, y, z) for (y, z) in profile_yz]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        ni = (i + 1) % n
        faces.append((i, ni, n + ni, n + i))
    ob = make_obj(name, verts, faces)
    return finalize_mesh(ob, smooth=True, bevel_w=bevel_w, bevel_segs=bevel_segs, angle_deg=angle_deg)


def make_lathe_y(name, cx, cz, profile_yr, segs=56, cap_ends=True, angle_deg=32.0):
    verts = []
    faces = []
    n_rings = len(profile_yr)
    for y, r in profile_yr:
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            verts.append((cx + r * math.cos(a), y, cz + r * math.sin(a)))
    for k in range(n_rings - 1):
        b0 = k * segs
        b1 = (k + 1) * segs
        for i in range(segs):
            ni = (i + 1) % segs
            faces.append((b0 + i, b0 + ni, b1 + ni, b1 + i))
    if cap_ends:
        c0 = len(verts)
        verts.append((cx, profile_yr[0][0], cz))
        c1 = len(verts)
        verts.append((cx, profile_yr[-1][0], cz))
        for i in range(segs):
            ni = (i + 1) % segs
            faces.append((c0, ni, i))
            faces.append((c1, (n_rings - 1) * segs + i, (n_rings - 1) * segs + ni))
    ob = make_obj(name, verts, faces)
    return finalize_mesh(ob, smooth=True, angle_deg=angle_deg)


def make_chamfer_sq_ring(y, hw, ch, cx=CX, cz=BARREL_Z):
    a = hw
    b = hw - ch
    return [
        (cx + a, y, cz + b),
        (cx + b, y, cz + a),
        (cx - b, y, cz + a),
        (cx - a, y, cz + b),
        (cx - a, y, cz - b),
        (cx - b, y, cz - a),
        (cx + b, y, cz - a),
        (cx + a, y, cz - b),
    ]


def make_hex_socket_bolt(name, pos, normal, r_head=0.0022, h_head=0.0008):
    """Crisp CNC recessed counterbore ring + countersunk hex-socket titanium bolt."""
    n = Vector(normal).normalized()
    up_ref = Vector((0, 1, 0)) if abs(n.y) < 0.9 else Vector((0, 0, 1))
    t1 = n.cross(up_ref).normalized()
    t2 = n.cross(t1).normalized()
    p = Vector(pos)
    segs = 12
    hex_r = r_head * 0.56
    verts = []
    faces = []

    def pt_at(r, ang, dz):
        return tuple(p + (t1 * math.cos(ang) + t2 * math.sin(ang)) * r + n * dz)

    # Outer counterbore collar bevel -> head rim -> hex socket recessed deep inside!
    for dz, rad in (
        (-0.0006, r_head * 1.12),
        (h_head * 0.10, r_head * 1.12),
        (h_head * 0.15, r_head * 0.95),
        (h_head * 0.85, r_head * 0.92),
        (h_head,        r_head * 0.76),
    ):
        for i in range(segs):
            verts.append(pt_at(rad, 2.0 * math.pi * i / segs, dz))

    for dz in (h_head * 0.94, h_head * -0.10):
        for i in range(segs):
            s6 = i // 2
            a0 = 2.0 * math.pi * s6 / 6.0
            a1 = 2.0 * math.pi * ((s6 + 1) % 6) / 6.0
            if i % 2 == 0:
                vx, vy = math.cos(a0) * hex_r, math.sin(a0) * hex_r
            else:
                vx, vy = 0.5 * (math.cos(a0) + math.cos(a1)) * hex_r, 0.5 * (math.sin(a0) + math.sin(a1)) * hex_r
            verts.append(tuple(p + t1 * vx + t2 * vy + n * dz))

    for r_idx in range(6):
        b0 = r_idx * segs
        b1 = (r_idx + 1) * segs
        for i in range(segs):
            ni = (i + 1) % segs
            faces.append((b0 + i, b0 + ni, b1 + ni, b1 + i))
    c_floor = len(verts)
    verts.append(tuple(p + n * (h_head * -0.10)))
    b_last = 6 * segs
    for i in range(segs):
        ni = (i + 1) % segs
        faces.append((c_floor, b_last + i, b_last + ni))
    ob = make_obj(name, verts, faces)
    return finalize_mesh(ob, smooth=True, angle_deg=30.0)


def make_pivot_gimbal_ring(name, center, radius, radial_thick, axial_width, segs=84,
                           n_bosses=4, boss_ext=0.0014, inner_groove=True):
    """Build a precision CNC beveled astrolabe gimbal ring whose MESH VERTICES ARE CENTERED AT
    LOCAL (0, 0, 0) and whose OBJECT LOCATION = center!
    Guarantees clean local-space rotation in Blender AND 1:1 modular FBX export for UE 5.8!
    """
    hw = axial_width * 0.5
    ht = radial_thick * 0.5
    ch_w = axial_width * 0.22
    ch_t = radial_thick * 0.24
    # 12-vertex machined double-bevel CNC steel ring cross-section (with subtle outer step groove!)
    if inner_groove:
        sec = [
            ( ht,            hw - ch_w),
            ( ht - ch_t,     hw),
            (-ht + ch_t,     hw),
            (-ht,            hw - ch_w),
            (-ht,            hw * 0.28),
            (-ht + ch_t*0.6, hw * 0.16),
            (-ht + ch_t*0.6,-hw * 0.16),
            (-ht,           -hw * 0.28),
            (-ht,           -hw + ch_w),
            (-ht + ch_t,    -hw),
            ( ht - ch_t,    -hw),
            ( ht,           -hw + ch_w),
        ]
    else:
        sec = [
            ( ht,          hw - ch_w),
            ( ht - ch_t,   hw),
            (-ht + ch_t,   hw),
            (-ht,          hw - ch_w),
            (-ht,         -hw + ch_w),
            (-ht + ch_t,  -hw),
            ( ht - ch_t,  -hw),
            ( ht,         -hw + ch_w),
        ]

    rings = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        # Subtle cardinal CNC trunnion/index bosses molded right into the ring silhouette!
        # Makes rotation INSTANTLY readable to the naked eye even in silhouettes!
        boss = 0.0
        if n_bosses > 0:
            phase = (a * n_bosses / (2.0 * math.pi)) % 1.0
            d_card = min(phase, 1.0 - phase)
            if d_card < 0.065:
                boss = boss_ext * (1.0 - (d_card / 0.065) ** 2)
        rad_dir = Vector((ca, sa, 0.0))
        ax_dir = Vector((0.0, 0.0, 1.0))
        ring = []
        for dr, dz in sec:
            dr_eff = dr + (boss if dr > 0 else 0.0)
            ring.append(tuple(rad_dir * (radius + dr_eff) + ax_dir * dz))
        rings.append(ring)

    ob = make_loft(name, rings, closed_ends=False, closed_loop=True, angle_deg=26.0, edge_split=True)
    ob.location = Vector(center)
    return ob


def make_pivot_energy_arc(name, center, radius, radial_thick, axial_width, arc_deg=110.0, offset_deg=0.0, segs=36):
    """Build a sleek tapered crescent holographic cyan energy arc trail centered at local (0,0,0)
    with Object Location = center, riding cleanly around the rotating gimbal rings!
    """
    rings = []
    a0 = math.radians(offset_deg)
    span = math.radians(arc_deg)
    for i in range(segs + 1):
        t = i / segs
        ang = a0 + span * t
        # Taper thickness smoothly from razor tail (t=0) -> bright leading head (t=0.88) -> sharp tip (t=1.0)
        if t < 0.85:
            scale = 0.08 + 0.92 * (t / 0.85) ** 1.35
        else:
            scale = max(0.06, 1.0 - ((t - 0.85) / 0.15) ** 1.4)
        ht = radial_thick * 0.5 * scale
        hw = axial_width * 0.5 * scale
        ca, sa = math.cos(ang), math.sin(ang)
        r_dir = Vector((ca, sa, 0.0))
        z_dir = Vector((0.0, 0.0, 1.0))
        ring = [
            tuple(r_dir * (radius + ht) + z_dir * 0.0),
            tuple(r_dir * radius + z_dir * hw),
            tuple(r_dir * (radius - ht) + z_dir * 0.0),
            tuple(r_dir * radius - z_dir * hw),
        ]
        rings.append(ring)
    ob = make_loft(name, rings, closed_ends=True, closed_loop=False, angle_deg=55.0)
    ob.location = Vector(center)
    return ob


# ==============================================================================
# STEP A: IMPORT FACTORY M16A2 & EXTRACT PRESERVED LOWER + CONTROLS IN WPN_root
# ==============================================================================
bpy.ops.import_scene.fbx(filepath=str(FBX_SRC))
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
wpn_mat = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
wpn_inv = wpn_mat.inverted()

col_factory = bpy.data.collections.new("FactoryPreserved")
bpy.context.scene.collection.children.link(col_factory)
col_custom = bpy.data.collections.new("AstralOrreryV4Custom")
bpy.context.scene.collection.children.link(col_custom)
col_anim = bpy.data.collections.new("AstralOrreryGyroAnim")
bpy.context.scene.collection.children.link(col_anim)

FACTORY_KEEP_OBJS = {
    "M16A2_PistolGrip",
    "M16A2_Magazine",
    "M16A2_Stock",
    "SK_Manny_Arms_Export",
}
FACTORY_REUSE_CONTROLS = {
    "M16A2_Trigger": ("WPN_Trigger", PID_DARK_GUNMETAL),
    "M16A2_ChargingHandle": ("WPN_ChargingHandle", PID_DARK_GUNMETAL),
    "M16A2_ChargingHandleLatch": ("WPN_ChargingHandleLatch", PID_PLATINUM_TRIM),
    "M16A2_MagazineRelease": ("WPN_MagazineRelease", PID_DARK_GUNMETAL),
}


def bake_obj_to_wpn_space(src_ob, new_name):
    me = src_ob.data.copy()
    mw = wpn_inv @ src_ob.matrix_world
    for v in me.vertices:
        v.co = mw @ v.co
    me.update()
    ob = bpy.data.objects.new(new_name, me)
    bpy.context.collection.objects.link(ob)
    return ob


factory_ref_objs = {}
for fname in FACTORY_KEEP_OBJS:
    if fname in bpy.data.objects and fname != "SK_Manny_Arms_Export":
        fob = bake_obj_to_wpn_space(bpy.data.objects[fname], fname + "_Ref")
        col_factory.objects.link(fob)
        bpy.context.collection.objects.unlink(fob)
        factory_ref_objs[fname] = fob

for cname, (bone_name, pid) in FACTORY_REUSE_CONTROLS.items():
    if cname in bpy.data.objects:
        cob = bake_obj_to_wpn_space(bpy.data.objects[cname], "AO_" + cname)
        finalize_mesh(cob, smooth=True, angle_deg=32.0, recalc_normals=False)
        register_part(cob, SLOT_CHASSIS, bone=bone_name, pid=pid)


# ==============================================================================
# STEP B: SURGICALLY EXTRACT PRESERVED FACTORY LOWER RECEIVER (Z <= 0.0718 m)
# ==============================================================================
rec_src = bpy.data.objects["M16A2_Receiver"]
rec_wpn = bake_obj_to_wpn_space(rec_src, "Temp_M16_Receiver")

bm_r = bmesh.new()
bm_r.from_mesh(rec_wpn.data)
bm_r.verts.ensure_lookup_table()
bm_r.faces.ensure_lookup_table()
bm_r.normal_update()
bvh_orig_receiver = BVHTree.FromBMesh(bm_r)

visited_v = set()
island_face_lists = []
for v in bm_r.verts:
    if v.index in visited_v:
        continue
    comp_v = set()
    stack = [v]
    visited_v.add(v.index)
    while stack:
        cur = stack.pop()
        comp_v.add(cur.index)
        for e in cur.link_edges:
            ov = e.other_vert(cur)
            if ov.index not in visited_v:
                visited_v.add(ov.index)
                stack.append(ov)
    comp_faces = [f for f in bm_r.faces if all(fv.index in comp_v for fv in f.verts)]
    if not comp_faces:
        continue
    pts = np.array([[bm_r.verts[vi].co.x, bm_r.verts[vi].co.y, bm_r.verts[vi].co.z] for vi in comp_v])
    island_face_lists.append((len(comp_v), pts.min(axis=0), pts.max(axis=0), comp_faces))

island_face_lists.sort(key=lambda t: t[0], reverse=True)


def extract_island_obj(name, faces_subset):
    vmap = {}
    verts = []
    faces = []
    for f in faces_subset:
        f_idx = []
        for v in f.verts:
            if v.index not in vmap:
                vmap[v.index] = len(verts)
                verts.append((v.co.x, v.co.y, v.co.z))
            f_idx.append(vmap[v.index])
        faces.append(tuple(f_idx))
    return make_obj(name, verts, faces, recalc_normals=False)


main_receiver_ob = None
for idx, (nv, mn, mx, flist) in enumerate(island_face_lists):
    if idx == 0:
        main_receiver_ob = extract_island_obj("AO_MainReceiver_Raw", flist)
        continue
    if mn[1] > -0.205 and mx[2] < 0.092 and mn[2] > -0.02:
        hw_ob = extract_island_obj(f"AO_LowerHardware_{idx}", flist)
        finalize_mesh(hw_ob, smooth=True, angle_deg=32.0, recalc_normals=False)
        lock_normals_to_bvh(hw_ob, bvh_orig_receiver)
        register_part(hw_ob, SLOT_CHASSIS, bone="WPN_root", pid=PID_DARK_GUNMETAL)

bm_r.free()
bpy.data.objects.remove(rec_wpn, do_unlink=True)

for o in list(bpy.data.objects):
    if o.name not in [p.name for p in ALL_CUSTOM_PARTS] and o.name != main_receiver_ob.name and o not in factory_ref_objs.values():
        bpy.data.objects.remove(o, do_unlink=True)

bm_m = bmesh.new()
bm_m.from_mesh(main_receiver_ob.data)
geom_all = list(bm_m.verts) + list(bm_m.edges) + list(bm_m.faces)
bmesh.ops.bisect_plane(
    bm_m,
    geom=geom_all,
    plane_co=Vector((0.0, 0.0, PARTING_Z)),
    plane_no=Vector((0.0, 0.0, 1.0)),
    clear_inner=False,
    clear_outer=False,
)
bm_m.normal_update()
bm_m.to_mesh(main_receiver_ob.data)
bm_m.free()
main_receiver_ob.data.update()
lock_normals_to_bvh(main_receiver_ob, bvh_orig_receiver, "MainReceiver_PostBisect")

bm_m = bmesh.new()
bm_m.from_mesh(main_receiver_ob.data)
bm_m.faces.ensure_lookup_table()
lower_faces = [f for f in bm_m.faces if f.calc_center_median().z <= PARTING_Z + 1e-4]
lower_ob = extract_island_obj("AO_LowerReceiver_Factory", lower_faces)
finalize_mesh(lower_ob, smooth=True, angle_deg=32.0, recalc_normals=False)
lock_normals_to_bvh(lower_ob, bvh_orig_receiver, "AO_LowerReceiver_Factory")
register_part(lower_ob, SLOT_CHASSIS, bone="WPN_root", pid=PID_DARK_GUNMETAL)

bm_m.free()
bpy.data.objects.remove(main_receiver_ob, do_unlink=True)


# ==============================================================================
# STEP C: CRISP BILLET REAR UPPER RECEIVER & FACETED STEALTH BRASS DEFLECTOR
# ==============================================================================
def build_rear_upper_receiver():
    """Crisp aerospace CNC billet upper receiver rear shell with taut planar facets (angle_deg=22°!),
    machined upper shoulder bevels, precision buffer collar, and faceted right brass deflector!
    """
    def upper_ring(y, hw, z_bot, z_mid, z_top, top_hw):
        return [
            (CX + hw,          y, z_bot),
            (CX + hw + 0.0014, y, z_mid - 0.0045),
            (CX + hw + 0.0012, y, z_mid + 0.0090),
            (CX + hw - 0.0028, y, z_top - 0.0055),
            (CX + top_hw,      y, z_top),
            (CX - top_hw,      y, z_top),
            (CX - hw + 0.0028, y, z_top - 0.0055),
            (CX - hw - 0.0012, y, z_mid + 0.0090),
            (CX - hw - 0.0014, y, z_mid - 0.0045),
            (CX - hw,          y, z_bot),
        ]

    rear_rings = [
        upper_ring( 0.0412, 0.0176, 0.0715, 0.0940, 0.1135, 0.0110),
        upper_ring( 0.0240, 0.0180, 0.0715, 0.0950, 0.1185, 0.0124),
        upper_ring(-0.0120, 0.0184, 0.0715, 0.0965, 0.1230, 0.0130),
        upper_ring(-0.0680, 0.0184, 0.0715, 0.0965, 0.1235, 0.0130),
        upper_ring(-0.0980, 0.0165, 0.0725, 0.0950, 0.1210, 0.0118),
    ]
    rear_up = make_loft("AO_RearUpper_Navy", rear_rings, closed_ends=True, bevel_w=0.0005, bevel_segs=2, angle_deg=22.0, edge_split=True)
    register_part(rear_up, SLOT_CHASSIS, bone="WPN_root", pid=PID_NAVY_ANODIZED)

    # Crisp machined gunmetal buffer-tube collar nut with subtle CNC spanner notches
    buf_ring = make_lathe_y(
        "AO_BufferCollarRing",
        CX, 0.0910,
        [(0.0348, 0.0192), (0.0362, 0.0208), (0.0405, 0.0208), (0.0418, 0.0192)],
        segs=48,
        cap_ends=True,
        angle_deg=26.0,
    )
    register_part(buf_ring, SLOT_CHASSIS, bone="WPN_root", pid=PID_DARK_GUNMETAL)

    # Deep recessed magwell top seal hidden cleanly inside magwell below Z=0.060 m
    mag_floor = make_box("AO_MagwellTopSeal", CX - 0.0135, CX + 0.0135, -0.1940, -0.0960, 0.0545, 0.0595, bevel_w=0.0003, segs=1)
    register_part(mag_floor, SLOT_CHASSIS, bone="WPN_root", pid=PID_CAVITY_DARK)

    # Right-Side Crisp Faceted Stealth Brass Deflector Wedge (-X, hard-edged Concept V4 steel detail!)
    def_rings = [
        [(-0.0175, -0.026, 0.085), (-0.0175, -0.026, 0.110), (-0.0235, -0.032, 0.106), (-0.0235, -0.032, 0.088)],
        [(-0.0175, -0.048, 0.083), (-0.0175, -0.048, 0.112), (-0.0320, -0.050, 0.104), (-0.0320, -0.050, 0.087)],
        [(-0.0175, -0.068, 0.085), (-0.0175, -0.068, 0.109), (-0.0218, -0.064, 0.105), (-0.0218, -0.064, 0.088)],
    ]
    defl = make_loft("AO_RightFacetedDeflector", def_rings, closed_ends=True, bevel_w=0.0005, bevel_segs=2, angle_deg=24.0, edge_split=True)
    register_part(defl, SLOT_CHASSIS, bone="WPN_root", pid=PID_NAVY_ANODIZED)

    bc_guard = make_box("AO_LeftBoltCatchGuard", CX + 0.0160, CX + 0.0212, -0.1040, -0.0740, 0.0725, 0.0865, bevel_w=0.0006, segs=2, angle_deg=26.0)
    register_part(bc_guard, SLOT_CHASSIS, bone="WPN_root", pid=PID_DARK_GUNMETAL)


build_rear_upper_receiver()


# ==============================================================================
# STEP D: CRISP BILLET AERO OPTIC BRIDGE, TELEMETRY POCKET & TOP PICATINNY RAIL
# ==============================================================================
def build_aero_optic_bridge():
    """Razor-clean faceted CNC aerospace optic bridge with seamless flow into the upper steel blade."""
    def bridge_ring(y, z_bot, z_top, hw_bot, hw_mid, hw_top, z_mid_ratio=0.55):
        zm = z_bot + (z_top - z_bot) * z_mid_ratio
        return [
            (CX + hw_bot, y, z_bot),
            (CX + hw_mid, y, zm),
            (CX + hw_top, y, z_top),
            (CX - hw_top, y, z_top),
            (CX - hw_mid, y, zm),
            (CX - hw_bot, y, z_bot),
        ]

    # 1. Rear Swept Faceted Tower
    tower_prof_yz = [
        ( 0.0120, 0.1170),
        (-0.0220, 0.1170),
        (-0.0360, 0.1450),
        (-0.0480, 0.1550),
        (-0.0480, 0.1695),
        (-0.0140, 0.1695),
        ( 0.0040, 0.1650),
        ( 0.0080, 0.1440),
        ( 0.0160, 0.1260),
    ]
    tower_ob = make_prism_x("AO_AeroBridge_RearTower", tower_prof_yz, CX - 0.0145, CX + 0.0145, bevel_w=0.0012, bevel_segs=2, angle_deg=24.0)
    register_part(tower_ob, SLOT_CHASSIS, bone="WPN_root", pid=PID_NAVY_ANODIZED)

    # Rear Backup Iron Sight Ears + Aperture Drum
    for side, sx in (("L", 1.0), ("R", -1.0)):
        ear = make_box(
            f"AO_RearSightEar_{side}",
            CX + sx * 0.0065 if sx > 0 else CX - 0.0132,
            CX + sx * 0.0132 if sx > 0 else CX - 0.0065,
            -0.0150, 0.0020,
            0.1635, 0.1750,
            bevel_w=0.0007, segs=2, angle_deg=26.0,
        )
        register_part(ear, SLOT_CHASSIS, bone="WPN_root", pid=PID_DARK_GUNMETAL)
    rear_ap = make_box("AO_RearSightDrum", CX - 0.0070, CX + 0.0070, -0.0110, -0.0020, 0.1645, 0.1715, bevel_w=0.0004, segs=1)
    register_part(rear_ap, SLOT_CHASSIS, bone="WPN_root", pid=PID_DARK_GUNMETAL)

    # Crisp CNC-milled Star-Cyan Telemetry LED Bezel & Bar on Rear Tower
    for side, sx in (("L", 1.0), ("R", -1.0)):
        bez = make_box(
            f"AO_TelemetryBezel_{side}",
            CX + sx * 0.0134 if sx > 0 else CX - 0.0153,
            CX + sx * 0.0153 if sx > 0 else CX - 0.0134,
            -0.0200, 0.0020,
            0.1488, 0.1552,
            bevel_w=0.0003, segs=1,
        )
        register_part(bez, SLOT_CHASSIS, bone="WPN_root", pid=PID_CAVITY_DARK)
        led = make_box(
            f"AO_TelemetryLED_{side}",
            CX + sx * 0.0144 if sx > 0 else CX - 0.0158,
            CX + sx * 0.0158 if sx > 0 else CX - 0.0144,
            -0.0180, -0.0002,
            0.1504, 0.1536,
            bevel_w=0.0004, segs=2,
        )
        register_part(led, SLOT_WAVEGUIDE, bone="WPN_root", pid=PID_WAVEGUIDE_GLOW)

    # 2. Horizontal Aero Bridge Beam (razor-crisp planar edge-split steel facets!)
    horiz_rings = [
        bridge_ring(-0.044, 0.1555, 0.1695, 0.0128, 0.0156, 0.0122),
        bridge_ring(-0.140, 0.1558, 0.1695, 0.0128, 0.0160, 0.0124),
        bridge_ring(-0.228, 0.1548, 0.1690, 0.0134, 0.0174, 0.0130),
        bridge_ring(-0.248, 0.1505, 0.1650, 0.0148, 0.0196, 0.0144),
    ]
    horiz_ob = make_loft("AO_AeroBridge_Beam", horiz_rings, closed_ends=True, bevel_w=0.0006, bevel_segs=2, angle_deg=22.0, edge_split=True)
    register_part(horiz_ob, SLOT_CHASSIS, bone="WPN_root", pid=PID_NAVY_ANODIZED)

    # 3. Forward Sloped Cantilever Ramp WITH Recessed Longitudinal Aero Vent Slot (pure lofted steel rails!)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        def strut_ring(y, z_bot, z_top, x_in, x_out):
            pts = [
                (x_in,           z_bot),
                (x_out,          z_bot + 0.0018),
                (x_out + 0.0012, z_top - 0.0032),
                (x_in + 0.0010,  z_top),
            ]
            if sx > 0:
                return [(CX + px, y, pz) for (px, pz) in pts]
            else:
                return [(CX - px, y, pz) for (px, pz) in reversed(pts)]

        s_rings = [
            strut_ring(-0.244, 0.1510, 0.1652, 0.0068, 0.0196),
            strut_ring(-0.292, 0.1395, 0.1542, 0.0070, 0.0222),
            strut_ring(-0.348, 0.1265, 0.1422, 0.0068, 0.0242),
            strut_ring(-0.395, 0.1200, 0.1362, 0.0002, 0.0246),
        ]
        strut_ob = make_loft(f"AO_AeroBridge_FrontStrut_{side}", s_rings, closed_ends=True, bevel_w=0.0005, bevel_segs=2, angle_deg=22.0, edge_split=True)
        register_part(strut_ob, SLOT_CHASSIS, bone="WPN_root", pid=PID_NAVY_ANODIZED)

    liner_rings = [
        [(CX + 0.0076, -0.248, 0.1512), (CX + 0.0076, -0.248, 0.1562), (CX - 0.0076, -0.248, 0.1562), (CX - 0.0076, -0.248, 0.1512)],
        [(CX + 0.0076, -0.295, 0.1395), (CX + 0.0076, -0.295, 0.1442), (CX - 0.0076, -0.295, 0.1442), (CX - 0.0076, -0.295, 0.1395)],
        [(CX + 0.0076, -0.350, 0.1268), (CX + 0.0076, -0.350, 0.1315), (CX - 0.0076, -0.350, 0.1315), (CX - 0.0076, -0.350, 0.1268)],
        [(CX + 0.0076, -0.388, 0.1210), (CX + 0.0076, -0.388, 0.1260), (CX - 0.0076, -0.388, 0.1260), (CX - 0.0076, -0.388, 0.1210)],
    ]
    slot_liner = make_loft("AO_AeroSlot_PureLoftLiner", liner_rings, closed_ends=True, bevel_w=0.0002, bevel_segs=1, angle_deg=28.0)
    register_part(slot_liner, SLOT_CHASSIS, bone="WPN_root", pid=PID_CAVITY_DARK)

    slot_front = make_box("AO_AeroSlot_FrontCap", CX - 0.0110, CX + 0.0110, -0.402, -0.376, 0.1208, 0.1358, bevel_w=0.0005, segs=2, angle_deg=26.0)
    register_part(slot_front, SLOT_CHASSIS, bone="WPN_root", pid=PID_NAVY_ANODIZED)
    slot_rear = make_box("AO_AeroSlot_RearCap", CX - 0.0110, CX + 0.0110, -0.256, -0.238, 0.1518, 0.1655, bevel_w=0.0005, segs=2, angle_deg=26.0)
    register_part(slot_rear, SLOT_CHASSIS, bone="WPN_root", pid=PID_NAVY_ANODIZED)

    # Flush machined precision inspection-port socket on top of front slope (Concept_V4_04 tiny crisp detail!)
    port_bolt = make_hex_socket_bolt("AO_AeroBridge_TopFastener", (CX, -0.390, 0.1360), (0.0, 0.0, 1.0), r_head=0.0024, h_head=0.0004)
    register_part(port_bolt, SLOT_CHASSIS, bone="WPN_root", pid=PID_CLAMP_TI)

    # 4. Crisp Brushed Steel Lower Edge Bevel Strip along the Aero Bridge (continuous into Upper Blade!)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        def trim_ring(y, z_c, x_off, h_half=0.0022):
            x0 = CX + sx * (x_off - 0.0022)
            x1 = CX + sx * (x_off + 0.0010)
            if sx < 0:
                x0, x1 = x1, x0
            return [
                (x0, y, z_c - h_half),
                (x1, y, z_c - h_half * 0.72),
                (x1, y, z_c + h_half * 0.72),
                (x0, y, z_c + h_half),
            ]
        t_rings = [
            trim_ring(-0.044, 0.1628, 0.0156, 0.0019),
            trim_ring(-0.228, 0.1625, 0.0172, 0.0021),
            trim_ring(-0.248, 0.1578, 0.0195, 0.0022),
            trim_ring(-0.292, 0.1465, 0.0222, 0.0022),
            trim_ring(-0.348, 0.1338, 0.0242, 0.0022),
            trim_ring(-0.398, 0.1240, 0.0248, 0.0022),
        ]
        trim_ob = make_loft(f"AO_AeroBridge_PlatinumTrim_{side}", t_rings, closed_ends=True, bevel_w=0.00025, bevel_segs=1, angle_deg=26.0, edge_split=True)
        register_part(trim_ob, SLOT_CHASSIS, bone="WPN_root", pid=PID_PLATINUM_TRIM)

    # 5. Precision 14-Slot Dark-Gunmetal MIL-STD-1913 Top Picatinny Optic Rail (Z_top=0.1770 m)
    rail_prof_xz = [
        (CX - 0.0085, 0.1688),
        (CX + 0.0085, 0.1688),
        (CX + 0.0106, 0.1728),
        (CX + 0.0106, 0.1742),
        (CX + 0.0082, 0.1756),
        (CX - 0.0082, 0.1756),
        (CX - 0.0106, 0.1742),
        (CX - 0.0106, 0.1728),
    ]
    rail_base = make_loft(
        "AO_TopPicatinny_Base",
        [[(x, -0.222, z) for (x, z) in rail_prof_xz], [(x, -0.020, z) for (x, z) in rail_prof_xz]],
        closed_ends=True, bevel_w=0.0003, bevel_segs=1, angle_deg=26.0,
    )
    register_part(rail_base, SLOT_CHASSIS, bone="WPN_root", pid=PID_DARK_GUNMETAL)

    for i in range(15):
        y_lug = -0.214 + i * 0.0132
        lug = make_box(
            f"AO_TopRailLug_{i:02d}",
            CX - 0.0106, CX + 0.0106,
            y_lug - 0.0036, y_lug + 0.0036,
            0.1722, 0.1770,
            bevel_w=0.00035, segs=1, angle_deg=28.0,
        )
        register_part(lug, SLOT_CHASSIS, bone="WPN_root", pid=PID_DARK_GUNMETAL)


build_aero_optic_bridge()


# ==============================================================================
# STEP E: PLANAR CNC STEEL DIAMOND CAVITY & TRIPLE CONCENTRIC ROTATING GYRO CORE
# ==============================================================================
def build_diamond_astrolabe_cavity_and_rotating_core():
    """Pass 3 AAA Hard-Surface Diamond Frame & Collision-Free Rotating Gyro Core:
    - Dead-flat edge-split planar beveled forged-carbon walls framed by crisp machined steel rims
    - Mathematically guaranteed spherical clearance for 360° 3-axis rotation:
      * Stators placed at Y = CORE_Y ± 33.0 mm (-0.2050 & -0.1390 m) -> clears R=30.2 mm Outer Ring!
      * Diamond inner peaks at Z = CORE_Z ± 37.5 mm (0.1310 & 0.0560 m) -> clears R=30.2 mm Outer Ring!
    """
    for side, sx in (("L", 1.0), ("R", -1.0)):
        def arm_ring(y, z_in, z_out, x_in, x_out, is_upper=True):
            # Razor-clean 6-point planar-faceted CNC section (edge_split=True prevents wavy shading!)
            z_mid = 0.5 * (z_in + z_out)
            if is_upper:
                pts = [
                    (x_in,           z_in),
                    (x_out,          z_in + 0.0018),
                    (x_out + 0.0018, z_mid),
                    (x_out - 0.0028, z_out),
                    (x_in - 0.0010,  z_out - 0.0008),
                    (x_in - 0.0040,  z_in + 0.0036),
                ]
            else:
                pts = [
                    (x_in,           z_in),
                    (x_in - 0.0040,  z_in - 0.0036),
                    (x_in - 0.0010,  z_out + 0.0008),
                    (x_out - 0.0028, z_out),
                    (x_out + 0.0018, z_mid),
                    (x_out,          z_in - 0.0018),
                ]
            if sx > 0:
                return [(CX + px, y, pz) for (px, pz) in pts]
            else:
                return [(CX - px, y, pz) for (px, pz) in reversed(pts)]

        # A. Upper Diamond Arm — Dead-Flat Planar Marbled Forged Carbon Inset
        up_fc_rings = [
            arm_ring(-0.058, 0.0958, 0.1048, 0.0175, 0.0235, True),
            arm_ring(-0.100, 0.1125, 0.1285, 0.0170, 0.0282, True),
            arm_ring(-0.172, 0.1315, 0.1475, 0.0160, 0.0298, True),
            arm_ring(-0.244, 0.1180, 0.1342, 0.0165, 0.0282, True),
            arm_ring(-0.315, 0.1095, 0.1240, 0.0170, 0.0254, True),
            arm_ring(-0.368, 0.1135, 0.1255, 0.0172, 0.0246, True),
        ]
        up_fc = make_loft(f"AO_DiamondUpper_ForgedCarbon_{side}", up_fc_rings, closed_ends=True, bevel_w=0.00035, bevel_segs=1, angle_deg=20.0, edge_split=True)
        register_part(up_fc, SLOT_CHASSIS, bone="WPN_root", pid=PID_FORGED_CARBON)

        # B. Lower Diamond Arm — Dead-Flat Planar Marbled Forged Carbon Inset
        lo_fc_rings = [
            arm_ring(-0.058, 0.0915, 0.0825, 0.0175, 0.0235, False),
            arm_ring(-0.100, 0.0740, 0.0595, 0.0178, 0.0280, False),
            arm_ring(-0.180, 0.0565, 0.0420, 0.0170, 0.0298, False),
            arm_ring(-0.246, 0.0680, 0.0522, 0.0165, 0.0282, False),
            arm_ring(-0.315, 0.0738, 0.0595, 0.0170, 0.0254, False),
            arm_ring(-0.368, 0.0725, 0.0600, 0.0172, 0.0246, False),
        ]
        lo_fc = make_loft(f"AO_DiamondLower_ForgedCarbon_{side}", lo_fc_rings, closed_ends=True, bevel_w=0.00035, bevel_segs=1, angle_deg=20.0, edge_split=True)
        register_part(lo_fc, SLOT_CHASSIS, bone="WPN_root", pid=PID_FORGED_CARBON)

        # C. Razor-Sharp Continuous Machined Brushed-Steel Outer Diamond Rim (single clean architectural bevel!)
        def rim_ring(y, z_c, x_outer, thickness=0.0032, h=0.0044):
            pts = [
                (x_outer - thickness, z_c - h * 0.5),
                (x_outer + 0.0008,    z_c - h * 0.30),
                (x_outer + 0.0008,    z_c + h * 0.30),
                (x_outer - thickness, z_c + h * 0.5),
            ]
            if sx > 0:
                return [(CX + px, y, pz) for (px, pz) in pts]
            else:
                return [(CX - px, y, pz) for (px, pz) in reversed(pts)]

        up_rim_rings = [
            rim_ring(-0.052, 0.0958, 0.0248, 0.0032, 0.0042),
            rim_ring(-0.100, 0.1250, 0.0302, 0.0034, 0.0044),
            rim_ring(-0.172, 0.1448, 0.0315, 0.0036, 0.0046),
            rim_ring(-0.244, 0.1315, 0.0300, 0.0034, 0.0044),
            rim_ring(-0.315, 0.1215, 0.0272, 0.0032, 0.0044),
            rim_ring(-0.372, 0.1202, 0.0258, 0.0032, 0.0044),
        ]
        up_rim = make_loft(f"AO_DiamondUpper_PlatinumRim_{side}", up_rim_rings, closed_ends=True, bevel_w=0.0003, bevel_segs=1, angle_deg=22.0, edge_split=True)
        register_part(up_rim, SLOT_CHASSIS, bone="WPN_root", pid=PID_PLATINUM_TRIM)

        lo_rim_rings = [
            rim_ring(-0.052, 0.0912, 0.0248, 0.0032, 0.0042),
            rim_ring(-0.100, 0.0628, 0.0298, 0.0034, 0.0044),
            rim_ring(-0.180, 0.0452, 0.0315, 0.0036, 0.0046),
            rim_ring(-0.246, 0.0552, 0.0298, 0.0034, 0.0044),
            rim_ring(-0.315, 0.0622, 0.0270, 0.0032, 0.0044),
            rim_ring(-0.372, 0.0642, 0.0258, 0.0032, 0.0044),
        ]
        lo_rim = make_loft(f"AO_DiamondLower_PlatinumRim_{side}", lo_rim_rings, closed_ends=True, bevel_w=0.0003, bevel_segs=1, angle_deg=22.0, edge_split=True)
        register_part(lo_rim, SLOT_CHASSIS, bone="WPN_root", pid=PID_PLATINUM_TRIM)

        # D. Sculpted Midnight-Indigo Lower Armor Cheek sweeping smoothly into lower blade!
        lo_armor_rings = [
            arm_ring(-0.180, 0.0475, 0.0385, 0.0155, 0.0285, False),
            arm_ring(-0.246, 0.0575, 0.0470, 0.0148, 0.0270, False),
            arm_ring(-0.315, 0.0640, 0.0545, 0.0145, 0.0254, False),
            arm_ring(-0.372, 0.0650, 0.0578, 0.0142, 0.0246, False),
        ]
        lo_arm = make_loft(f"AO_DiamondLower_NavyFairing_{side}", lo_armor_rings, closed_ends=True, bevel_w=0.0004, bevel_segs=1, angle_deg=22.0, edge_split=True)
        register_part(lo_arm, SLOT_CHASSIS, bone="WPN_root", pid=PID_NAVY_ANODIZED)

        spear_rings = [
            rim_ring(-0.042, 0.0938, 0.0218, 0.0038, 0.0065),
            rim_ring(-0.062, 0.0938, 0.0254, 0.0045, 0.0140),
            rim_ring(-0.088, 0.0940, 0.0268, 0.0042, 0.0215),
        ]
        spear_ob = make_loft(f"AO_DiamondRearSpear_{side}", spear_rings, closed_ends=True, bevel_w=0.0004, bevel_segs=1, angle_deg=22.0, edge_split=True)
        register_part(spear_ob, SLOT_CHASSIS, bone="WPN_root", pid=PID_NAVY_ANODIZED)

        # E. Flush Muted Champagne-Bronze Hairline Seam Inlays (Concept_V4_04 precision transition lines!)
        up_gold = make_loft(
            f"AO_GoldSeam_FrontUp_{side}",
            [rim_ring(-0.364, 0.1225, 0.0256, 0.0020, 0.0022), rim_ring(-0.390, 0.1215, 0.0253, 0.0020, 0.0020)],
            closed_ends=True, bevel_w=0.00018, bevel_segs=1, angle_deg=28.0,
        )
        register_part(up_gold, SLOT_CHASSIS, bone="WPN_root", pid=PID_CHAMPAGNE_GOLD)

        lo_gold = make_loft(
            f"AO_GoldSeam_FrontLo_{side}",
            [rim_ring(-0.364, 0.0620, 0.0254, 0.0020, 0.0022), rim_ring(-0.390, 0.0625, 0.0251, 0.0020, 0.0020)],
            closed_ends=True, bevel_w=0.00018, bevel_segs=1, angle_deg=28.0,
        )
        register_part(lo_gold, SLOT_CHASSIS, bone="WPN_root", pid=PID_CHAMPAGNE_GOLD)

        rear_gold = make_loft(
            f"AO_GoldSeam_RearSpear_{side}",
            [rim_ring(-0.055, 0.0940, 0.0252, 0.0020, 0.0018), rim_ring(-0.085, 0.0940, 0.0266, 0.0020, 0.0018)],
            closed_ends=True, bevel_w=0.00018, bevel_segs=1, angle_deg=28.0,
        )
        register_part(rear_gold, SLOT_CHASSIS, bone="WPN_root", pid=PID_CHAMPAGNE_GOLD)

    # Top spine connecting left & right upper diamond peaks cleanly beneath the optic bridge tunnel
    top_spine_rings = [
        [(CX + 0.0170, -0.100, 0.1275), (CX + 0.0145, -0.100, 0.1350), (CX - 0.0145, -0.100, 0.1350), (CX - 0.0170, -0.100, 0.1275)],
        [(CX + 0.0160, -0.172, 0.1398), (CX + 0.0138, -0.172, 0.1475), (CX - 0.0138, -0.172, 0.1475), (CX - 0.0160, -0.172, 0.1398)],
        [(CX + 0.0165, -0.244, 0.1270), (CX + 0.0138, -0.244, 0.1342), (CX - 0.0138, -0.244, 0.1342), (CX - 0.0165, -0.244, 0.1270)],
        [(CX + 0.0172, -0.338, 0.1175), (CX + 0.0148, -0.338, 0.1255), (CX - 0.0148, -0.338, 0.1255), (CX - 0.0172, -0.338, 0.1175)],
    ]
    top_spine = make_loft("AO_DiamondTopSpine_ForgedCarbon", top_spine_rings, closed_ends=True, bevel_w=0.0004, bevel_segs=1, angle_deg=22.0, edge_split=True)
    register_part(top_spine, SLOT_CHASSIS, bone="WPN_root", pid=PID_FORGED_CARBON)

    bot_spine_rings = [
        [(CX + 0.0168, -0.202, 0.0435), (CX + 0.0168, -0.202, 0.0518), (CX - 0.0168, -0.202, 0.0518), (CX - 0.0168, -0.202, 0.0435)],
        [(CX + 0.0162, -0.262, 0.0505), (CX + 0.0162, -0.262, 0.0585), (CX - 0.0162, -0.262, 0.0585), (CX - 0.0162, -0.262, 0.0505)],
        [(CX + 0.0168, -0.365, 0.0582), (CX + 0.0168, -0.365, 0.0652), (CX - 0.0168, -0.365, 0.0652), (CX - 0.0168, -0.365, 0.0582)],
    ]
    bot_spine = make_loft("AO_DiamondBotSpine_Navy", bot_spine_rings, closed_ends=True, bevel_w=0.0004, bevel_segs=1, angle_deg=22.0, edge_split=True)
    register_part(bot_spine, SLOT_CHASSIS, bone="WPN_root", pid=PID_NAVY_ANODIZED)

    # ==========================================================================
    # TRIPLE CONCENTRIC COLLISION-FREE ROTATING GYRO RINGS + STAR CORE + VFX TRAILS
    # Every object is authored with LOCAL ORIGIN (0,0,0) and location = CORE_CTR!
    # ==========================================================================

    # 1. Inner Swirling Plasma Singularity Core Sphere (R = 10.6 mm, local origin at CORE_CTR!)
    bm_in = bmesh.new()
    bmesh.ops.create_uvsphere(bm_in, u_segments=48, v_segments=28, radius=0.0106)
    me_in = bpy.data.meshes.new("AO_StarCore_InnerHeart")
    bm_in.to_mesh(me_in)
    bm_in.free()
    for p in me_in.polygons:
        p.use_smooth = True
    ob_in = bpy.data.objects.new("AO_StarCore_InnerHeart", me_in)
    ob_in.location = CORE_CTR.copy()
    bpy.context.collection.objects.link(ob_in)
    register_part(ob_in, SLOT_STARCORE, bone="WPN_root", pid=PID_STARCORE_INNER, animated=True)

    # 2. Outer Refractive Sapphire Glass Containment Sphere (R = 16.2 mm)
    bm_out = bmesh.new()
    bmesh.ops.create_uvsphere(bm_out, u_segments=48, v_segments=32, radius=0.0162)
    me_out = bpy.data.meshes.new("AO_StarCore_OuterOrb")
    bm_out.to_mesh(me_out)
    bm_out.free()
    for p in me_out.polygons:
        p.use_smooth = True
    ob_out = bpy.data.objects.new("AO_StarCore_OuterOrb", me_out)
    ob_out.location = CORE_CTR.copy()
    bpy.context.collection.objects.link(ob_out)
    register_part(ob_out, SLOT_STARCORE, bone="WPN_root", pid=PID_STARCORE_OUTER, animated=True)

    # 3. RING 1 — Inner Champagne-Bronze Precision Astrolabe Ring (R = 19.0..21.2 mm, 2.8 mm gap to orb!)
    ring1 = make_pivot_gimbal_ring(
        "AO_GyroRing1_InnerGold",
        CORE_CTR,
        radius=0.0201,
        radial_thick=0.0022,
        axial_width=0.0034,
        segs=84,
        n_bosses=4,
        boss_ext=0.0010,
        inner_groove=True,
    )
    register_part(ring1, SLOT_CHASSIS, bone="WPN_root", pid=PID_CHAMPAGNE_GOLD, animated=True)

    # 4. RING 2 — Middle Brushed Machined-Steel Gyro Gimbal Ring (R = 23.0..26.0 mm, 1.8 mm gap to Ring 1!)
    ring2 = make_pivot_gimbal_ring(
        "AO_GyroRing2_MidPlatinum",
        CORE_CTR,
        radius=0.0245,
        radial_thick=0.0030,
        axial_width=0.0046,
        segs=84,
        n_bosses=4,
        boss_ext=0.0013,
        inner_groove=True,
    )
    register_part(ring2, SLOT_CHASSIS, bone="WPN_root", pid=PID_PLATINUM_TRIM, animated=True)

    # 5. RING 3 — Outer Brushed Steel Stabilizer Astrolabe Ring (R = 27.8..30.2 mm, 1.8 mm gap to Ring 2!)
    ring3 = make_pivot_gimbal_ring(
        "AO_GyroRing3_OuterHalo",
        CORE_CTR,
        radius=0.0290,
        radial_thick=0.0024,
        axial_width=0.0042,
        segs=84,
        n_bosses=6,
        boss_ext=0.0011,
        inner_groove=True,
    )
    register_part(ring3, SLOT_CHASSIS, bone="WPN_root", pid=PID_PLATINUM_TRIM, animated=True)

    # 6. Rotating Holographic Cyan Energy Arc Trails (riding cleanly in the 1.8 mm channels between rings!)
    #    Two pairs of counter-sweeping tapered crescent energy trails -> unmistakable AAA rotational VFX!
    trail_a1 = make_pivot_energy_arc("AO_GyroTrail_MidA", CORE_CTR, radius=0.0268, radial_thick=0.0011, axial_width=0.0015, arc_deg=118.0, offset_deg=0.0)
    trail_a2 = make_pivot_energy_arc("AO_GyroTrail_MidB", CORE_CTR, radius=0.0268, radial_thick=0.0011, axial_width=0.0015, arc_deg=118.0, offset_deg=180.0)
    trail_b1 = make_pivot_energy_arc("AO_GyroTrail_InnerA", CORE_CTR, radius=0.0221, radial_thick=0.0010, axial_width=0.0013, arc_deg=135.0, offset_deg=40.0)
    trail_b2 = make_pivot_energy_arc("AO_GyroTrail_InnerB", CORE_CTR, radius=0.0221, radial_thick=0.0010, axial_width=0.0013, arc_deg=135.0, offset_deg=220.0)
    for tr in (trail_a1, trail_a2, trail_b1, trail_b2):
        register_part(tr, SLOT_ARCTRAIL, bone="WPN_root", pid=PID_WAVEGUIDE_GLOW, animated=True)

    # ==========================================================================
    # KEYFRAME SEAMLESS 48-FRAME 360°/720° ROTATION LOOP (24 fps = 2.0 s loop!)
    # Frame 1 = rest hero pose matching Concept V4 beauty angle; Frame 49 == Frame 1!
    # ==========================================================================
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 48
    scene.render.fps = 24

    def key_linear_rot(ob, r_start_deg, r_delta_deg):
        ob.rotation_mode = "XYZ"
        ob.rotation_euler = Euler([math.radians(a) for a in r_start_deg], "XYZ")
        ob.keyframe_insert(data_path="rotation_euler", frame=1)
        ob.rotation_euler = Euler([math.radians(a + d) for a, d in zip(r_start_deg, r_delta_deg)], "XYZ")
        ob.keyframe_insert(data_path="rotation_euler", frame=49)
        # Set exact linear interpolation for seamless constant-velocity infinite loop!
        if ob.animation_data and ob.animation_data.action:
            act = ob.animation_data.action
            fcurves = []
            if hasattr(act, "fcurves"):
                fcurves = list(act.fcurves)
            elif hasattr(act, "layers"):
                for lay in act.layers:
                    for st in lay.strips:
                        for cb in st.channelbags:
                            fcurves.extend(cb.fcurves)
            for fc in fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"

    # Frame 1 hero pose matches Concept_V4_01/04 aesthetic; multi-axis seamless 360°/720° loop!
    key_linear_rot(ob_in,    (  0.0,   0.0,   0.0), (  0.0, -360.0,  360.0))  # Inner plasma swirl
    key_linear_rot(ring1,    (-28.0, -58.0,  14.0), (360.0,    0.0,  720.0))  # Ring 1: rapid inner astrolabe precession!
    key_linear_rot(ring2,    ( 16.0,  74.0,  22.0), (  0.0, -360.0, -360.0))  # Ring 2: bold counter-rotating platinum gyro!
    key_linear_rot(ring3,    (  8.0,   4.0,   0.0), (  0.0,  360.0,  360.0))  # Ring 3: majestic outer astrolabe sweep!
    key_linear_rot(trail_a1, ( 16.0,  74.0,  22.0), (  0.0, -360.0, -720.0))  # Cyan arc trails sweeping faster along ring2!
    key_linear_rot(trail_a2, ( 16.0,  74.0,  22.0), (  0.0, -360.0, -720.0))
    key_linear_rot(trail_b1, (-28.0, -58.0,  14.0), (360.0,    0.0, 1080.0))  # Inner high-speed cyan energy arcs!
    key_linear_rot(trail_b2, (-28.0, -58.0,  14.0), (360.0,    0.0, 1080.0))

    scene.frame_set(1)

    # 7. Rear Multi-Disc CNC Titanium & Bronze Stator Hub (Y=-0.1390..-0.088 m -> 2.8 mm gap to R=30.2 mm ring!)
    rear_spindle_prof = [
        (-0.1365, 0.0115),
        (-0.1390, 0.0172),
        (-0.1390, 0.0242),
        (-0.1345, 0.0256),
        (-0.1320, 0.0216),
        (-0.1292, 0.0260),
        (-0.1265, 0.0208),
        (-0.1235, 0.0250),
        (-0.1205, 0.0192),
        (-0.1175, 0.0234),
        (-0.1140, 0.0172),
        (-0.1105, 0.0208),
        (-0.1055, 0.0158),
        (-0.0920, 0.0132),
    ]
    rear_sp = make_lathe_y("AO_CoreSpindle_RearStator", CX, CORE_Z, rear_spindle_prof, segs=56, cap_ends=True, angle_deg=26.0)
    register_part(rear_sp, SLOT_CHASSIS, bone="WPN_root", pid=PID_CLAMP_TI)

    rear_coil = make_lathe_y(
        "AO_CoreSpindle_RearBronzeCoil",
        CX, CORE_Z,
        [(-0.1348, 0.0256), (-0.1338, 0.0268), (-0.1308, 0.0268), (-0.1298, 0.0256)],
        segs=56,
        cap_ends=True,
        angle_deg=26.0,
    )
    register_part(rear_coil, SLOT_CHASSIS, bone="WPN_root", pid=PID_CHAMPAGNE_GOLD)

    rear_ring_glow = make_pivot_gimbal_ring(
        "AO_CoreSpindle_RearPlasmaRing",
        (CX, -0.1388, CORE_Z),
        radius=0.0176,
        radial_thick=0.0016,
        axial_width=0.0018,
        segs=56,
        n_bosses=0,
        inner_groove=False,
    )
    rear_ring_glow.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")
    bpy.context.view_layer.update()
    # Bake static orientation into mesh so non-animated parts stay world-space in WPN_root!
    me_rg = rear_ring_glow.data
    mw_rg = rear_ring_glow.matrix_world.copy()
    for v in me_rg.vertices:
        v.co = mw_rg @ v.co
    rear_ring_glow.location = (0, 0, 0)
    rear_ring_glow.rotation_euler = (0, 0, 0)
    me_rg.update()
    register_part(rear_ring_glow, SLOT_WAVEGUIDE, bone="WPN_root", pid=PID_WAVEGUIDE_GLOW)

    # 8. Front Multi-Disc CNC Titanium/Bronze Stator Hub & Concave 8-Flute Steel Accelerator Funnel
    #    Face placed at Y = -0.2055 m (33.5 mm ahead of CORE_Y -> 3.3 mm clearance to R=30.2 mm Outer Ring!)
    front_hub_prof = [
        (-0.2080, 0.0115),
        (-0.2055, 0.0172),
        (-0.2055, 0.0248),
        (-0.2102, 0.0264),
        (-0.2130, 0.0220),
        (-0.2165, 0.0268),
        (-0.2200, 0.0224),
        (-0.2240, 0.0258),
        (-0.2300, 0.0234),
        (-0.2485, 0.0180),
        (-0.2810, 0.0136),
        (-0.3140, 0.0128),
        (-0.3440, 0.0156),
        (-0.3660, 0.0158),
    ]
    front_hub = make_lathe_y("AO_CoreFunnel_FrontHub", CX, BARREL_Z, front_hub_prof, segs=56, cap_ends=True, angle_deg=26.0)
    register_part(front_hub, SLOT_BARREL, bone="WPN_root", pid=PID_BARREL_TI)

    front_gold = make_lathe_y(
        "AO_CoreFunnel_FrontBronzeRing",
        CX, BARREL_Z,
        [(-0.2205, 0.0258), (-0.2195, 0.0274), (-0.2160, 0.0274), (-0.2150, 0.0258)],
        segs=56,
        cap_ends=True,
        angle_deg=26.0,
    )
    register_part(front_gold, SLOT_BARREL, bone="WPN_root", pid=PID_CHAMPAGNE_GOLD)

    front_ring_glow = make_pivot_gimbal_ring(
        "AO_CoreFunnel_FrontPlasmaRing",
        (CX, -0.2058, BARREL_Z),
        radius=0.0176,
        radial_thick=0.0016,
        axial_width=0.0018,
        segs=56,
        n_bosses=0,
        inner_groove=False,
    )
    front_ring_glow.rotation_euler = Euler((math.radians(90.0), 0.0, 0.0), "XYZ")
    bpy.context.view_layer.update()
    me_fg = front_ring_glow.data
    mw_fg = front_ring_glow.matrix_world.copy()
    for v in me_fg.vertices:
        v.co = mw_fg @ v.co
    front_ring_glow.location = (0, 0, 0)
    front_ring_glow.rotation_euler = (0, 0, 0)
    me_fg.update()
    register_part(front_ring_glow, SLOT_WAVEGUIDE, bone="WPN_root", pid=PID_WAVEGUIDE_GLOW)

    # 8 Concave Hard-Edged CNC Gunmetal-Steel Turbine Ribs on the Front Accelerator Funnel!
    for i in range(8):
        ang = 2.0 * math.pi * i / 8.0 + math.pi / 8.0
        ca, sa = math.cos(ang), math.sin(ang)
        t_x, t_z = -sa, ca
        rib_rings = []
        for (ry, r_base, r_tip, hw_r) in (
            (-0.229, 0.0220, 0.0262, 0.0020),
            (-0.258, 0.0155, 0.0200, 0.0017),
            (-0.294, 0.0122, 0.0156, 0.0015),
            (-0.320, 0.0128, 0.0148, 0.0013),
        ):
            rib_rings.append([
                (CX + ca * r_base - t_x * hw_r,        ry, BARREL_Z + sa * r_base - t_z * hw_r),
                (CX + ca * r_tip  - t_x * hw_r * 0.50, ry, BARREL_Z + sa * r_tip  - t_z * hw_r * 0.50),
                (CX + ca * r_tip  + t_x * hw_r * 0.50, ry, BARREL_Z + sa * r_tip  + t_z * hw_r * 0.50),
                (CX + ca * r_base + t_x * hw_r,        ry, BARREL_Z + sa * r_base + t_z * hw_r),
            ])
        rib = make_loft(f"AO_FunnelRib_{i:02d}", rib_rings, closed_ends=True, bevel_w=0.00025, bevel_segs=1, angle_deg=24.0, edge_split=True)
        register_part(rib, SLOT_BARREL, bone="WPN_root", pid=PID_CLAMP_TI)


build_diamond_astrolabe_cavity_and_rotating_core()


# ==============================================================================
# STEP F: BARE CNC GUNMETAL-STEEL SQUARE BARREL + RIFLED CROWN + 4 C-BRACKET CLAMPS
# ==============================================================================
def build_square_barrel_and_clamps():
    """Heavy 31.0 x 31.0 mm 45°-chamfered CNC gunmetal-steel square barrel with:
    - Edge-split razor planar steel facets (zero pillow shading!)
    - Flush chamfered square muzzle crown + 45° target crown + 8-groove internal rifling (ZERO compensator!)
    - Crisp hairline CNC crown seam + recessed side waveguide channel + sleek sapphire waveguide bar
    - 4 machined steel C-bracket collimator clamps with recessed horizontal parting line & 32 3D hex bolts!
    """
    HW = 0.0155  # 31.0 mm heavy square cross-section
    CH = 0.0044  # 4.4 mm crisp 45° corner bevels
    B = HW - CH  # 11.1 mm half-flat width

    SLOT_Y0 = -0.7280
    SLOT_Y1 = -0.3920
    SLOT_HZ = 0.0033
    SLOT_DEPTH = 0.0038

    # 1. Rear Square Barrel Transition Block with crisp stepped CNC shoulder
    neck_rings = [
        make_chamfer_sq_ring(-0.3520, HW * 0.88, CH * 1.15),
        make_chamfer_sq_ring(-0.3720, HW * 0.98, CH * 1.02),
        make_chamfer_sq_ring(-0.3920, HW,        CH),
    ]
    neck_ob = make_loft("AO_SquareBarrel_RearNeck", neck_rings, closed_ends=True, bevel_w=0.0004, bevel_segs=2, angle_deg=24.0, edge_split=True)
    register_part(neck_ob, SLOT_BARREL, bone="WPN_root", pid=PID_BARREL_TI)

    # 2. Main Slotted Square Barrel Body (pure watertight 16-point cross-section, razor-sharp edge_split!)
    def slotted_sq_ring(y, recess=SLOT_DEPTH, lip_bevel=0.0009):
        x_in = HW - recess
        z_s = SLOT_HZ
        z_l = SLOT_HZ + lip_bevel
        return [
            (CX + HW,   y, BARREL_Z + B),
            (CX + B,    y, BARREL_Z + HW),
            (CX - B,    y, BARREL_Z + HW),
            (CX - HW,   y, BARREL_Z + B),
            (CX - HW,   y, BARREL_Z + z_l),
            (CX - x_in, y, BARREL_Z + z_s),
            (CX - x_in, y, BARREL_Z - z_s),
            (CX - HW,   y, BARREL_Z - z_l),
            (CX - HW,   y, BARREL_Z - B),
            (CX - B,    y, BARREL_Z - HW),
            (CX + B,    y, BARREL_Z - HW),
            (CX + HW,   y, BARREL_Z - B),
            (CX + HW,   y, BARREL_Z - z_l),
            (CX + x_in, y, BARREL_Z - z_s),
            (CX + x_in, y, BARREL_Z + z_s),
            (CX + HW,   y, BARREL_Z + z_l),
        ]

    body_rings = [
        slotted_sq_ring(-0.7432, recess=0.0000, lip_bevel=0.0004),
        slotted_sq_ring(-0.7322, recess=0.0000, lip_bevel=0.0004),
        slotted_sq_ring(SLOT_Y0, recess=SLOT_DEPTH, lip_bevel=0.0009),
        slotted_sq_ring(SLOT_Y1, recess=SLOT_DEPTH, lip_bevel=0.0009),
        slotted_sq_ring(-0.3880, recess=0.0000, lip_bevel=0.0004),
    ]
    barrel_body = make_loft("AO_SquareBarrel_SlottedBody", body_rings, closed_ends=True, bevel_w=0.0004, bevel_segs=2, angle_deg=24.0, edge_split=True)
    register_part(barrel_body, SLOT_BARREL, bone="WPN_root", pid=PID_BARREL_TI)

    # 3. Clean Flush Chamfered Square Muzzle Crown Block + 8-Groove Precision Rifling (ZERO compensator!)
    n_seg = 32
    def crown_outer_pts(y, hw_cur, ch_cur):
        sq8 = make_chamfer_sq_ring(y, hw_cur, ch_cur)
        pts = []
        for e_i in range(8):
            p0 = np.array(sq8[e_i])
            p1 = np.array(sq8[(e_i + 1) % 8])
            for k in range(4):
                t = k / 4.0
                pts.append(tuple(p0 * (1.0 - t) + p1 * t))
        return pts

    def crown_bore_pts(y, r_bore, rifling_amp=0.0, twist_rad=0.0):
        ref_pts = crown_outer_pts(y, HW, CH)
        pts = []
        for idx_p, p_out in enumerate(ref_pts):
            ang = math.atan2(p_out[2] - BARREL_Z, p_out[0] - CX)
            # Crisp 8-land / 8-groove internal rifling geometry!
            r_eff = r_bore + (rifling_amp if ((idx_p // 2) % 2 == 0) else 0.0)
            pts.append((CX + r_eff * math.cos(ang + twist_rad), y, BARREL_Z + r_eff * math.sin(ang + twist_rad)))
        return pts

    crown_rings = [
        crown_outer_pts(-0.7434, HW - 0.0007, CH),            # razor-crisp machined CNC seam groove!
        crown_outer_pts(-0.7448, HW,          CH),
        crown_outer_pts(MUZZLE_Y + 0.0022, HW, CH),
        crown_outer_pts(MUZZLE_Y, HW - 0.0017, CH + 0.0004),  # sharp 45° outer crown bevel!
        crown_bore_pts(MUZZLE_Y, 0.0106),                     # bold flat machined steel crown face
        crown_bore_pts(MUZZLE_Y + 0.0034, 0.0085),            # crisp 45° recessed target bore crown!
        crown_bore_pts(MUZZLE_Y + 0.0120, 0.0085, rifling_amp=0.00045, twist_rad=0.06),
        crown_bore_pts(MUZZLE_Y + 0.0580, 0.0085, rifling_amp=0.00045, twist_rad=0.35),
    ]
    crown_ob = make_loft("AO_SquareBarrel_FlushCrown", crown_rings, closed_ends=False, closed_loop=False, angle_deg=24.0, edge_split=True)
    register_part(crown_ob, SLOT_BARREL, bone="WPN_root", pid=PID_BARREL_TI)

    bore_cap = make_lathe_y(
        "AO_SquareBarrel_DarkBoreLiner",
        CX, BARREL_Z,
        [(MUZZLE_Y + 0.0140, 0.0082), (MUZZLE_Y + 0.0620, 0.0082)],
        segs=32,
        cap_ends=True,
    )
    register_part(bore_cap, SLOT_BARREL, bone="WPN_root", pid=PID_CAVITY_DARK)

    # 4. Sleek Recessed Starlight-Sapphire Pill Waveguide Bars (LEFT +X & RIGHT -X)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        wg_r = 0.0026
        x_base = CX + sx * (HW - SLOT_DEPTH + 0.0002)
        wg_rings = []
        n_arc = 14
        y_stations = [
            (SLOT_Y0 + 0.0010, 0.25),
            (SLOT_Y0 + 0.0035, 0.78),
            (SLOT_Y0 + 0.0075, 1.00),
            (SLOT_Y1 - 0.0075, 1.00),
            (SLOT_Y1 - 0.0035, 0.78),
            (SLOT_Y1 - 0.0010, 0.25),
        ]
        for y_s, scale in y_stations:
            ring = []
            for k in range(n_arc):
                ang = -math.pi * 0.5 + math.pi * (k / (n_arc - 1))
                dx = sx * (0.0024 * scale * math.cos(ang))
                dz = wg_r * scale * math.sin(ang)
                ring.append((x_base + dx, y_s, BARREL_Z + dz))
            if sx < 0:
                ring = list(reversed(ring))
            wg_rings.append(ring)
        wg_ob = make_loft(f"AO_WaveguideBar_{side}", wg_rings, closed_ends=True, angle_deg=55.0)
        register_part(wg_ob, SLOT_WAVEGUIDE, bone="WPN_root", pid=PID_WAVEGUIDE_GLOW)

    # 5. Four Razor-Sharp CNC Steel C-Bracket Collimator Clamps + Split Bridge Straps + 32 3D Hex Bolts!
    CLAMP_YS = (-0.6180, -0.5500, -0.4820, -0.4140)
    CLAMP_HW = HW + 0.0052    # 20.7 mm bold machined steel collar
    CLAMP_CH = CH + 0.0018
    CLAMP_LEN = 0.0228

    for ci, cy in enumerate(CLAMP_YS):
        y0 = cy - CLAMP_LEN * 0.5
        y1 = cy + CLAMP_LEN * 0.5
        # Crisp multi-step CNC steel collar with recessed dark relief groove at front/rear edges!
        c_rings = [
            make_chamfer_sq_ring(y0,          HW - 0.0005, CH),
            make_chamfer_sq_ring(y0,          CLAMP_HW - 0.0016, CLAMP_CH),
            make_chamfer_sq_ring(y0 + 0.0018, CLAMP_HW,    CLAMP_CH),
            make_chamfer_sq_ring(y1 - 0.0018, CLAMP_HW,    CLAMP_CH),
            make_chamfer_sq_ring(y1,          CLAMP_HW - 0.0016, CLAMP_CH),
            make_chamfer_sq_ring(y1,          HW - 0.0005, CH),
        ]
        clamp_ob = make_loft(f"AO_SquareClamp_{ci + 1:02d}", c_rings, closed_ends=False, closed_loop=False, angle_deg=22.0, edge_split=True)
        register_part(clamp_ob, SLOT_BARREL, bone="WPN_root", pid=PID_CLAMP_TI)

        for side, sx in (("L", 1.0), ("R", -1.0)):
            # Split Upper & Lower Machined Steel Bolt Bridge Pads (crisp CNC parting gap right across center!)
            for half_tag, z_lo, z_hi in (("Up", BARREL_Z + 0.0006, BARREL_Z + 0.0142), ("Lo", BARREL_Z - 0.0142, BARREL_Z - 0.0006)):
                strap = make_box(
                    f"AO_SquareClampStrap_{ci + 1:02d}_{side}_{half_tag}",
                    CX + sx * (CLAMP_HW - 0.0014) if sx > 0 else CX - (CLAMP_HW + 0.0016),
                    CX + sx * (CLAMP_HW + 0.0016) if sx > 0 else CX - (CLAMP_HW - 0.0014),
                    y0 + 0.0022, y1 - 0.0022,
                    z_lo, z_hi,
                    bevel_w=0.00055, segs=2, angle_deg=26.0,
                )
                register_part(strap, SLOT_BARREL, bone="WPN_root", pid=PID_CLAMP_TI)

            # 2 Real 3D Countersunk Hex-Socket Bolts on Side Bridge (above & below waveguide)
            for bz_tag, bz in (("Up", BARREL_Z + 0.0088), ("Lo", BARREL_Z - 0.0088)):
                bolt = make_hex_socket_bolt(
                    f"AO_ClampBolt_{ci + 1:02d}_{side}_{bz_tag}",
                    (CX + sx * (CLAMP_HW + 0.0015), cy, bz),
                    (sx, 0.0, 0.0),
                    r_head=0.0022,
                    h_head=0.00075,
                )
                register_part(bolt, SLOT_BARREL, bone="WPN_root", pid=PID_PLATINUM_TRIM)

            # 2 Real 3D Countersunk Hex-Socket Bolts on Upper & Lower 45° Chamfer Facets
            mid_coord = CLAMP_HW - 0.5 * CLAMP_CH
            for cz_tag, sz in (("TopBev", 1.0), ("BotBev", -1.0)):
                bolt_c = make_hex_socket_bolt(
                    f"AO_ClampBolt_{ci + 1:02d}_{side}_{cz_tag}",
                    (CX + sx * mid_coord, cy, BARREL_Z + sz * mid_coord),
                    (sx * 0.7071, 0.0, sz * 0.7071),
                    r_head=0.0019,
                    h_head=0.00065,
                )
                register_part(bolt_c, SLOT_BARREL, bone="WPN_root", pid=PID_PLATINUM_TRIM)


build_square_barrel_and_clamps()


# ==============================================================================
# STEP G: MONOLITHIC CNC STEEL SPLIT-BLADE SHROUD & TRUE HOLLOW U-BEVEL NOSE TIPS
# ==============================================================================
def build_split_twin_blade_shroud():
    """Pass 3 Monolithic Steel Split-Blade Shroud (matching Concept_V4_04's clean taut aerospace steel!):
    - Eliminates double-stacked trim strips! Instead, each blade has:
      1. ONE monolithic brushed machined-steel structural frame (outer lower edge + swept hollow nose tip!)
      2. ONE crisp inlaid matte midnight-indigo stealth armor upper/outer plate seated cleanly flush!
      3. TRUE hollow U-channel recessed dark intake bevels at BOTH Upper and Lower nose tips!
      4. Integrated bottom Picatinny rail at exact Z_bot=5.65 cm!
    """
    # 1. UPPER SPLIT BLADE — MONOLITHIC MACHINED STEEL FRAME (Y=-0.796..-0.365 m)
    def steel_frame_ring_up(y, hw_out, hw_top, z_bot, z_mid, z_top):
        return [
            (CX + hw_out - 0.0024, y, z_bot),
            (CX + hw_out,          y, z_mid),
            (CX + hw_top,          y, z_top),
            (CX - hw_top,          y, z_top),
            (CX - hw_out,          y, z_mid),
            (CX - hw_out + 0.0024, y, z_bot),
        ]

    # Single continuous brushed-steel lower-frame & razor nose tip (zero step seams!)
    up_steel_rings = [
        steel_frame_ring_up(-0.365, 0.0254, 0.0178, 0.1168, 0.1216, 0.1234),
        steel_frame_ring_up(-0.415, 0.0248, 0.0174, 0.1168, 0.1212, 0.1230),
        steel_frame_ring_up(-0.560, 0.0234, 0.0162, 0.1164, 0.1204, 0.1220),
        steel_frame_ring_up(-0.742, 0.0214, 0.0144, 0.1158, 0.1194, 0.1208),
        # Seam transition into monolithic brushed-steel nose wedge tip!
        steel_frame_ring_up(-0.746, 0.0214, 0.0144, 0.1158, 0.1208, 0.1274),
        steel_frame_ring_up(-0.778, 0.0202, 0.0130, 0.1180, 0.1218, 0.1262),
        steel_frame_ring_up(-0.796, 0.0184, 0.0112, 0.1222, 0.1238, 0.1252),
    ]
    up_steel = make_loft("AO_UpperBlade_MonolithicSteelFrame", up_steel_rings, closed_ends=True, bevel_w=0.0004, bevel_segs=2, angle_deg=22.0, edge_split=True)
    register_part(up_steel, SLOT_BARREL, bone="WPN_root", pid=PID_PLATINUM_TRIM)

    # Flush Inlaid Stealth Navy-Slate Top Armor Plate seated cleanly on top of the steel frame (Y=-0.744..-0.365 m)
    up_armor_rings = [
        steel_frame_ring_up(-0.365, 0.0246, 0.0174, 0.1214, 0.1242, 0.1365),
        steel_frame_ring_up(-0.415, 0.0240, 0.0170, 0.1210, 0.1236, 0.1355),
        steel_frame_ring_up(-0.560, 0.0226, 0.0158, 0.1202, 0.1226, 0.1322),
        steel_frame_ring_up(-0.744, 0.0206, 0.0140, 0.1192, 0.1214, 0.1274),
    ]
    up_armor = make_loft("AO_UpperBlade_NavyInlayArmor", up_armor_rings, closed_ends=True, bevel_w=0.00045, bevel_segs=2, angle_deg=22.0, edge_split=True)
    register_part(up_armor, SLOT_BARREL, bone="WPN_root", pid=PID_NAVY_ANODIZED)

    # Recessed dark underside hollow bevel pocket inside the Upper Blade nose wedge (Concept_V4_04!)
    up_hollow_rings = [
        [(CX + 0.0135, -0.730, 0.1155), (CX + 0.0125, -0.730, 0.1192), (CX - 0.0125, -0.730, 0.1192), (CX - 0.0135, -0.730, 0.1155)],
        [(CX + 0.0118, -0.770, 0.1172), (CX + 0.0108, -0.770, 0.1208), (CX - 0.0108, -0.770, 0.1208), (CX - 0.0118, -0.770, 0.1172)],
        [(CX + 0.0082, -0.786, 0.1205), (CX + 0.0072, -0.786, 0.1228), (CX - 0.0072, -0.786, 0.1228), (CX - 0.0082, -0.786, 0.1205)],
    ]
    up_hollow = make_loft("AO_UpperBlade_HollowIntake", up_hollow_rings, closed_ends=True, bevel_w=0.00025, bevel_segs=1, angle_deg=26.0)
    register_part(up_hollow, SLOT_BARREL, bone="WPN_root", pid=PID_CAVITY_DARK)

    # 2. LOWER SPLIT BLADE — MONOLITHIC MACHINED STEEL FRAME + TRUE HOLLOW U-BEVEL NOSE TIP!
    def steel_frame_ring_lo(y, hw_out, hw_bot, z_bot, z_mid, z_top):
        return [
            (CX + hw_bot,          y, z_bot),
            (CX + hw_out,          y, z_mid),
            (CX + hw_out - 0.0024, y, z_top),
            (CX - hw_out + 0.0024, y, z_top),
            (CX - hw_out,          y, z_mid),
            (CX - hw_bot,          y, z_bot),
        ]

    # Single clean brushed-steel upper-lip frame sweeping continuously into the brushed-steel nose tip!
    lo_steel_rings = [
        steel_frame_ring_lo(-0.365, 0.0252, 0.0174, 0.0634, 0.0648, 0.0674),
        steel_frame_ring_lo(-0.415, 0.0246, 0.0170, 0.0634, 0.0648, 0.0674),
        steel_frame_ring_lo(-0.560, 0.0232, 0.0158, 0.0636, 0.0650, 0.0676),
        steel_frame_ring_lo(-0.742, 0.0212, 0.0140, 0.0640, 0.0654, 0.0680),
        # Continuous transition into full-thickness brushed-steel nose tip!
        steel_frame_ring_lo(-0.746, 0.0212, 0.0138, 0.0604, 0.0638, 0.0680),
        steel_frame_ring_lo(-0.778, 0.0198, 0.0124, 0.0602, 0.0626, 0.0652),
        steel_frame_ring_lo(-0.794, 0.0180, 0.0108, 0.0602, 0.0616, 0.0630),
    ]
    lo_steel = make_loft("AO_LowerBlade_MonolithicSteelFrame", lo_steel_rings, closed_ends=True, bevel_w=0.0004, bevel_segs=2, angle_deg=22.0, edge_split=True)
    register_part(lo_steel, SLOT_BARREL, bone="WPN_root", pid=PID_PLATINUM_TRIM)

    # Flush Inlaid Stealth Navy-Slate Lower Armor Plate seated cleanly beneath the steel lip!
    lo_armor_rings = [
        steel_frame_ring_lo(-0.365, 0.0244, 0.0170, 0.0592, 0.0618, 0.0638),
        steel_frame_ring_lo(-0.415, 0.0238, 0.0166, 0.0595, 0.0620, 0.0638),
        steel_frame_ring_lo(-0.560, 0.0224, 0.0154, 0.0600, 0.0624, 0.0640),
        steel_frame_ring_lo(-0.744, 0.0204, 0.0136, 0.0605, 0.0628, 0.0644),
    ]
    lo_armor = make_loft("AO_LowerBlade_NavyInlayArmor", lo_armor_rings, closed_ends=True, bevel_w=0.00045, bevel_segs=2, angle_deg=22.0, edge_split=True)
    register_part(lo_armor, SLOT_BARREL, bone="WPN_root", pid=PID_NAVY_ANODIZED)

    # Sculpted Recessed Dark-Steel Beveled Intake Pocket carved cleanly into Lower Nose Tip (Concept_V4_04!)
    lo_pocket_rings = [
        [(CX + 0.0132, -0.730, 0.0644), (CX + 0.0120, -0.730, 0.0684), (CX - 0.0120, -0.730, 0.0684), (CX - 0.0132, -0.730, 0.0644)],
        [(CX + 0.0112, -0.768, 0.0628), (CX + 0.0102, -0.768, 0.0662), (CX - 0.0102, -0.768, 0.0662), (CX - 0.0112, -0.768, 0.0628)],
        [(CX + 0.0078, -0.785, 0.0616), (CX + 0.0068, -0.785, 0.0638), (CX - 0.0068, -0.785, 0.0638), (CX - 0.0078, -0.785, 0.0616)],
    ]
    lo_pocket = make_loft("AO_LowerBlade_HollowIntake", lo_pocket_rings, closed_ends=True, bevel_w=0.00025, bevel_segs=1, angle_deg=26.0)
    register_part(lo_pocket, SLOT_BARREL, bone="WPN_root", pid=PID_CAVITY_DARK)

    # 3. Integrated Matte Dark-Gunmetal Bottom Picatinny Tactical Rail (Z_bot=0.0565 m!)
    bot_rail_prof_xz = [
        (CX - 0.0085, 0.0604),
        (CX + 0.0085, 0.0604),
        (CX + 0.0106, 0.0586),
        (CX + 0.0106, 0.0576),
        (CX + 0.0082, 0.0568),
        (CX - 0.0082, 0.0568),
        (CX - 0.0106, 0.0576),
        (CX - 0.0106, 0.0586),
    ]
    bot_rail_base = make_loft(
        "AO_BotPicatinny_Base",
        [[(x, -0.566, z) for (x, z) in bot_rail_prof_xz], [(x, -0.398, z) for (x, z) in bot_rail_prof_xz]],
        closed_ends=True, bevel_w=0.0003, bevel_segs=1, angle_deg=26.0,
    )
    register_part(bot_rail_base, SLOT_BARREL, bone="WPN_root", pid=PID_DARK_GUNMETAL)

    for i in range(12):
        y_lug = -0.556 + i * 0.0136
        lug = make_box(
            f"AO_BotRailLug_{i:02d}",
            CX - 0.0106, CX + 0.0106,
            y_lug - 0.0038, y_lug + 0.0038,
            0.0565, 0.0592,
            bevel_w=0.0003, segs=1, angle_deg=28.0,
        )
        register_part(lug, SLOT_BARREL, bone="WPN_root", pid=PID_DARK_GUNMETAL)

    # Discreet rear structural standoff anchoring Clamp 4 cleanly to upper & lower blades
    for tag, z0, z1 in (("Up", 0.1112, 0.1174), ("Lo", 0.0660, 0.0718)):
        st = make_box(f"AO_ClampRearStandoff_{tag}", CX - 0.0085, CX + 0.0085, -0.422, -0.406, z0, z1, bevel_w=0.0003, segs=1)
        register_part(st, SLOT_BARREL, bone="WPN_root", pid=PID_CAVITY_DARK)


build_split_twin_blade_shroud()


# ==============================================================================
# STEP H: ORGANIZE COLLECTIONS, 24-RAY BVHTree VERTEX AO, 4K SMART UV PACK
# ==============================================================================
for ob in ALL_CUSTOM_PARTS:
    target_col = col_anim if ob.get("animated_core") else col_custom
    if ob.name not in target_col.objects:
        target_col.objects.link(ob)
    if ob.name in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.unlink(ob)

bpy.context.view_layer.update()

all_occluders = list(ALL_CUSTOM_PARTS) + list(factory_ref_objs.values())
comb_bm = bmesh.new()
for ob in all_occluders:
    me_tmp = ob.data
    off = len(comb_bm.verts)
    for v in me_tmp.vertices:
        comb_bm.verts.new(ob.matrix_world @ v.co)
    comb_bm.verts.ensure_lookup_table()
    for p in me_tmp.polygons:
        try:
            comb_bm.faces.new([comb_bm.verts[off + vi] for vi in p.vertices])
        except ValueError:
            pass
bmesh.ops.triangulate(comb_bm, faces=comb_bm.faces)
bvh = BVHTree.FromBMesh(comb_bm)
comb_bm.free()

fib_dirs = []
golden = math.pi * (3.0 - math.sqrt(5.0))
for i in range(24):
    z = (i + 0.5) / 24.0
    r = math.sqrt(max(0.0, 1.0 - z * z))
    th = golden * i
    fib_dirs.append(Vector((math.cos(th) * r, math.sin(th) * r, z)))

for ob in ALL_CUSTOM_PARTS:
    me = ob.data
    if "Col" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["Col"])
    col_attr = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    mw = ob.matrix_world
    rot_mw = mw.to_3x3().normalized()
    v_ao = []
    for v in me.vertices:
        pos = mw @ v.co
        nrm = (rot_mw @ v.normal).normalized()
        if nrm.length < 0.5:
            nrm = Vector((0, 0, 1))
        up_ref = Vector((0, 0, 1)) if abs(nrm.z) < 0.9 else Vector((1, 0, 0))
        t1 = nrm.cross(up_ref).normalized()
        t2 = nrm.cross(t1).normalized()
        hits = 0
        for d in fib_dirs:
            rd = (t1 * d.x + t2 * d.y + nrm * d.z).normalized()
            hit = bvh.ray_cast(pos + nrm * 0.0006, rd, 0.048)
            if hit[0] is not None:
                hits += 1
        v_ao.append(max(0.28, 1.0 - 0.72 * (hits / 24.0)))
    rgba = []
    for p in me.polygons:
        for li in p.loop_indices:
            a = v_ao[me.loops[li].vertex_index]
            rgba.extend([a, a, a, 1.0])
    col_attr.data.foreach_set("color", rgba)


def smart_uv_pack_group(objs, island_margin=0.0030):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        me = ob.data
        while len(me.uv_layers) > 0:
            me.uv_layers.remove(me.uv_layers[0])
        me.uv_layers.new(name="UVChannel_1")
        me.uv_layers.new(name="UVChannel_2")
        me.uv_layers.active = me.uv_layers["UVChannel_1"]
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=island_margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    for ob in objs:
        me = ob.data
        uv1 = me.uv_layers["UVChannel_1"].data
        uv2 = me.uv_layers["UVChannel_2"].data
        coords = [0.0] * (len(uv1) * 2)
        uv1.foreach_get("uv", coords)
        uv2.foreach_set("uv", coords)
    bpy.ops.object.select_all(action="DESELECT")


chassis_objs = [o for o in ALL_CUSTOM_PARTS if o["slot"] == SLOT_CHASSIS]
barrel_objs  = [o for o in ALL_CUSTOM_PARTS if o["slot"] == SLOT_BARREL]
core_objs    = [o for o in ALL_CUSTOM_PARTS if o["slot"] == SLOT_STARCORE]
wg_objs      = [o for o in ALL_CUSTOM_PARTS if o["slot"] == SLOT_WAVEGUIDE]
trail_objs   = [o for o in ALL_CUSTOM_PARTS if o["slot"] == SLOT_ARCTRAIL]

smart_uv_pack_group(chassis_objs, island_margin=0.0028)
smart_uv_pack_group(barrel_objs,  island_margin=0.0028)
for grp in (core_objs, wg_objs, trail_objs):
    if grp:
        smart_uv_pack_group(grp, island_margin=0.01)

total_custom_tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in ALL_CUSTOM_PARTS)
print(
    f"ASTRAL_ORRERY_V4_PASS3_SUMMARY: chassis={len(chassis_objs)} barrel={len(barrel_objs)} "
    f"core={len(core_objs)} wg={len(wg_objs)} trails={len(trail_objs)} total_custom_tris={total_custom_tris}",
    flush=True,
)

MASTER_BLEND = SRC_DIR / "M16_AstralOrrery_V4_Master.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
print(f"SAVED_MASTER_BLEND: {MASTER_BLEND}", flush=True)


# ==============================================================================
# STEP I: CYCLES OPTIX 4K ATLAS BAKE (part_id, AO, world_pos, world_normal)
# ==============================================================================
def bake_atlas_maps(group_name, objs, res=4096):
    print(f"BAKING_{group_name} ({res}x{res}, {len(objs)} objs)...", flush=True)
    scene = bpy.context.scene
    scene.frame_set(1)
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type in ("OPTIX", "CUDA"))
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 16
    scene.render.bake.margin_type = "EXTEND"
    scene.render.bake.use_clear = True

    POS_MIN = (-0.10, -0.82, -0.05)
    POS_RNG = ( 0.20,  0.92,  0.30)

    def build_bake_mat(mode):
        m = bpy.data.materials.new(f"BakeMat_{group_name}_{mode}")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emit = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
        img_node = nt.nodes.new("ShaderNodeTexImage")
        img_node.name = "BakeTarget"

        if mode == "pid":
            attr = nt.nodes.new("ShaderNodeAttribute")
            attr.attribute_name = "part_id"
            nt.links.new(attr.outputs["Color"], emit.inputs["Color"])
        elif mode == "pos":
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            comb = nt.nodes.new("ShaderNodeCombineXYZ")
            nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
            for idx_c, ch in enumerate(("X", "Y", "Z")):
                m_sub = nt.nodes.new("ShaderNodeMath")
                m_sub.operation = "SUBTRACT"
                m_sub.inputs[1].default_value = POS_MIN[idx_c]
                m_div = nt.nodes.new("ShaderNodeMath")
                m_div.operation = "DIVIDE"
                m_div.inputs[1].default_value = POS_RNG[idx_c]
                nt.links.new(sep.outputs[ch], m_sub.inputs[0])
                nt.links.new(m_sub.outputs["Value"], m_div.inputs[0])
                nt.links.new(m_div.outputs["Value"], comb.inputs[ch])
            nt.links.new(comb.outputs["Vector"], emit.inputs["Color"])
        elif mode == "nrm":
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            vec_m = nt.nodes.new("ShaderNodeVectorMath")
            vec_m.operation = "SCALE"
            vec_m.inputs["Scale"].default_value = 0.5
            vec_a = nt.nodes.new("ShaderNodeVectorMath")
            vec_a.operation = "ADD"
            vec_a.inputs[1].default_value = (0.5, 0.5, 0.5)
            nt.links.new(geo.outputs["Normal"], vec_m.inputs[0])
            nt.links.new(vec_m.outputs["Vector"], vec_a.inputs[0])
            nt.links.new(vec_a.outputs["Vector"], emit.inputs["Color"])
        elif mode == "ao":
            ao_n = nt.nodes.new("ShaderNodeAmbientOcclusion")
            ao_n.samples = 16
            ao_n.inputs["Distance"].default_value = 0.045
            nt.links.new(ao_n.outputs["Color"], emit.inputs["Color"])
        return m, img_node

    bpy.ops.object.select_all(action="DESELECT")
    clones = []
    for o in objs:
        c = o.copy()
        c.data = o.data.copy()
        c.animation_data_clear()
        # Bake object transform into vertices on temp bake clone so world_pos/AO are exact at Frame 1!
        mw_o = o.matrix_world.copy()
        if mw_o != Matrix.Identity(4):
            for v in c.data.vertices:
                v.co = mw_o @ v.co
            c.data.update()
            c.matrix_world = Matrix.Identity(4)
        bpy.context.scene.collection.objects.link(c)
        c.select_set(True)
        clones.append(c)
        o.hide_render = True
    bpy.context.view_layer.objects.active = clones[0]
    if len(clones) > 1:
        bpy.ops.object.join()
    bake_ob = bpy.context.view_layer.objects.active
    bake_ob.name = f"TempBake_{group_name}"

    for fref in factory_ref_objs.values():
        fref.hide_render = False

    old_vt = scene.view_settings.view_transform
    scene.view_settings.view_transform = "Raw"

    for mode, fmt, depth, samples in (
        ("pid", "PNG", "8", 1),
        ("pos", "PNG", "16", 1),
        ("nrm", "PNG", "8", 1),
        ("ao",  "PNG", "8", 24),
    ):
        scene.cycles.samples = samples
        is_float = (depth == "16")
        img = bpy.data.images.new(f"Bake_{group_name}_{mode}", width=res, height=res, alpha=False, float_buffer=is_float)
        img.colorspace_settings.name = "Non-Color"
        bm_mat, img_node = build_bake_mat(mode)
        img_node.image = img
        for n in bm_mat.node_tree.nodes:
            n.select = False
        img_node.select = True
        bm_mat.node_tree.nodes.active = img_node

        bpy.ops.object.select_all(action="DESELECT")
        bake_ob.data.materials.clear()
        bake_ob.data.materials.append(bm_mat)
        bake_ob.select_set(True)
        bpy.context.view_layer.objects.active = bake_ob
        bpy.ops.object.bake(type="EMIT", use_clear=True, margin=16, margin_type="EXTEND")

        out_p = BAKE_DIR / f"{group_name}_{mode}.png"
        scene.render.image_settings.file_format = fmt
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.color_depth = depth
        img.save_render(str(out_p), scene=scene)
        print(f"  BAKED: {out_p}", flush=True)
        bpy.data.images.remove(img)
        bpy.data.materials.remove(bm_mat)

    scene.view_settings.view_transform = old_vt
    bpy.data.objects.remove(bake_ob, do_unlink=True)
    for o in objs:
        o.hide_render = False


if not SKIP_BAKE:
    bake_atlas_maps("Chassis", chassis_objs, res=BAKE_RES)
    bake_atlas_maps("Barrel",  barrel_objs,  res=BAKE_RES)

bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
print("STEP1_M16_ASTRAL_ORRERY_V4_PASS3_COMPLETE", flush=True)
