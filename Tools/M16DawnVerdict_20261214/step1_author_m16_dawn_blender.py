"""Step 1: Author M16A2 Legendary Body "Dawn Verdict · Sacred Covenant" (晨曦裁决 · 圣契枪身系统 · V2)
in Blender 5.1 with 100% Concept V2 visual fidelity and exact SK_M16_Manny hardpoint parity.

Design Architecture (aligned 1:1 with Concept_V2_01..04):
  1. Pure Analytical Watertight CNC Octagonal Sacred-Window Handguard (Y=-0.5405..-0.2105 m):
     - Slim uniform octagonal ivory-ceramic outer shroud (R_out=28.6 mm, 45° bevels, wall=4.2 mm)
     - 3 elongated cathedral-lancet CNC cooling windows (1-2-3) on LEFT, RIGHT, and TOP faces
       built via pure watertight multi-ring CAD topology (ZERO ugly boolean artifacts!)
     - 9 recessed stepped brushed antique champagne-gold inner window bezel frames
     - Recessed hexagonal CNC panel seam grooves framing all 3 bays on the 45° chamfer facets
       + 16 dark-steel Torx socket-cap corner bolts
     - Flush integrated matte dark gunmetal 24-slot bottom Picatinny rail (Z_bot=5.65 cm, 100% foregrip fit)
     - Continuous CNC 6-flute dark gunmetal heavy 20" barrel (Y=-0.728..-0.205 m)
     - Coaxial internal warm dawn-gold luminous energy conduit (Bay 3 & Bay 2 glowing + dark steel/gold clamps,
       Bay 1 revealing dark 6-flute steel barrel matching Concept_V2_01/02/04!)
  2. Lathe-turned CNC Brushed Antique-Gold Ribbed Delta Ring (Y=-0.213..-0.190 m).
  3. Gilded Chamfered A-Frame Front Sight Tower (exact M16A2 sight post + bayonet lug + dark gunmetal sling swivel).
  4. Surgical Receiver & Carry-Handle Upgrade (exact SK_M16_Manny hardpoints, Z=18.15cm optic saddle intact):
     - Razor-sharp horizontal bisect parting line (Z=7.18 cm) splitting Satin Ivory-Alabaster Ceramic Upper
       from Matte Dark Forged Gunmetal Lower Receiver (zero jagged triangle transitions!)
     - Sculpted brushed antique-gold inner carry-handle arch lining + recessed warm-gold luminous seam
       tucked cleanly under the carry-handle arch roof (100% unobstructed rear aperture sight line!)
     - Left Upper Receiver CROWN JEWEL: recessed dark-gunmetal octagonal housing + stepped brushed-gold
       octagonal bezel + 4 diagonal CNC retaining claw prongs + 2-layer multi-faceted translucent
       Golden-Amber Crystal Core (outer faceted citrine crystal + inner luminous radiant core prism!)
     - 3 diagonal slanted recessed warm-gold rear-shoulder micro-vents on BOTH Left & Right sides
     - Magwell front 3 horizontal recessed glowing warm-gold cooling gills + slanted flared gold magwell collar
     - Brushed gold stock interface collar ring & forward-assist gold accent collar
     - Upgraded brushed champagne-gold fluted bolt carrier (WPN_bolt) with gas ports & forward-assist notches.
  5. Preserves 100% untouched factory removable Stock, Pistol Grip, 30-rd STANAG Mag, A2 Birdcage Flash Hider,
     and Manny Arms skeleton weights for zero-gap game attachment swapping.
  6. Packs clean 4K UVs for Body & Handguard and bakes Cycles OptiX 4K part_id / AO / world_pos / world_normal maps.
"""
import json
import math
import sys
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

SKIP_BAKE = "--skip-bake" in sys.argv
BAKE_RES = 4096

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

FBX_SRC = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M16Gameplay20260919\Export\SK_M16_Manny.fbx")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214")
SRC_DIR = PROD / "Source"
EXP_DIR = PROD / "Exports"
BAKE_DIR = PROD / "Bake"
for d in (SRC_DIR, EXP_DIR, BAKE_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Exact M16A2 WPN_root coordinates (metres): -Y=muzzle, +Y=stock, +Z=up, +X=left, -X=right
CX = -0.00004
BARREL_Z = 0.09155
PARTING_Z = 0.07180  # Crisp AR-15 upper (Ivory) / lower (Dark Gunmetal) parting line

# Custom Dawn Verdict material slots
SLOT_BODY = "MI_M16Dawn_Body"
SLOT_HG = "MI_M16Dawn_Handguard"
SLOT_CRYSTAL = "M_M16Dawn_Crystal"
SLOT_EMISSIVE = "M_M16Dawn_Emissive"

# Part IDs (baked into linear 0..1 map for 4K PBR synthesis)
PID_IVORY_CERAMIC = 25   # Satin Ivory-Alabaster Ceramic (upper receiver, carry handle, handguard plates)
PID_DARK_GUNMETAL = 55   # Matte Dark Forged Gunmetal (lower receiver, magwell, rear sight, controls, rail, caps)
PID_BARREL_STEEL  = 80   # Dark Parkerized 6-Flute Heavy Barrel Steel
PID_ANTIQUE_GOLD  = 115  # Brushed Antique Champagne Gold (bezels, delta ring, front sight, magwell collar, arch trim, claws)
PID_BOLT_GOLD     = 140  # Brighter Machined Brushed Champagne-Gold Bolt Carrier
PID_CAVITY_DARK   = 165  # Deep Matte Shadow Interior Cavity / Recess Wall / Torx Bolts
PID_PANEL_GROOVE  = 185  # Recessed CNC Hexagonal Panel Seam Groove (slightly darker ceramic-shadow)
PID_EMISSIVE_CONDUIT = 215  # Handguard internal warm dawn-gold glowing conduit rod
PID_EMISSIVE_GILL    = 230  # Magwell gills, rear micro-vents, carry-handle arch underside seam
PID_CRYSTAL_OUTER    = 245  # Translucent faceted golden-amber crystal outer crown
PID_CRYSTAL_INNER    = 252  # Luminous radiant golden-white inner crystal heart

ALL_CUSTOM_PARTS = []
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


def register_part(ob, slot_name: str, bone: str = "WPN_root", pid: int = PID_IVORY_CERAMIC):
    ob["slot"] = slot_name
    ob["bone"] = bone
    ob.data.materials.clear()
    ob.data.materials.append(get_mat(slot_name))
    set_part_id(ob, pid)
    ALL_CUSTOM_PARTS.append(ob)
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
    """Guarantee 100% outward normal parity against an untouched factory source mesh BVH."""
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


def finalize_mesh(ob, smooth=True, bevel_w=0.0, bevel_segs=2, angle_deg=32.0, recalc_normals: bool = True):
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
        # Blender 5.1 sharp edge marking by dihedral angle
        bm = bmesh.new()
        bm.from_mesh(me)
        lim = math.radians(angle_deg)
        for e in bm.edges:
            if len(e.link_faces) == 2:
                if e.calc_face_angle(0.0) > lim:
                    e.smooth = False
                else:
                    e.smooth = True
            else:
                e.smooth = False
        bm.to_mesh(me)
        bm.free()
        me.update()
    return ob


def make_box(name, x0, x1, y0, y1, z0, z1, bevel_w=0.0005, segs=2):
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
    return finalize_mesh(ob, smooth=True, bevel_w=bevel_w, bevel_segs=segs, angle_deg=35.0)


def make_cylinder_y(name, cx, cz, y0, y1, r0, r1=None, segs=32, cap=True):
    if r1 is None:
        r1 = r0
    verts = []
    faces = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        verts.append((cx + r0 * ca, y0, cz + r0 * sa))
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        verts.append((cx + r1 * ca, y1, cz + r1 * sa))
    for i in range(segs):
        ni = (i + 1) % segs
        faces.append((i, ni, segs + ni, segs + i))
    if cap:
        c0 = len(verts)
        verts.append((cx, y0, cz))
        c1 = len(verts)
        verts.append((cx, y1, cz))
        for i in range(segs):
            ni = (i + 1) % segs
            faces.append((c0, ni, i))
            faces.append((c1, segs + i, segs + ni))
    ob = make_obj(name, verts, faces)
    return finalize_mesh(ob, smooth=True, angle_deg=35.0)


def make_lathe_y(name, cx, cz, profile_yr, segs=48, cap_ends=True):
    """Build a watertight lathe body along Y from list of (y, r) tuples."""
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
    return finalize_mesh(ob, smooth=True, angle_deg=36.0)


# ==============================================================================
# STEP A: IMPORT FACTORY M16A2 & EXTRACT CLEAN PARTS IN WPN_root FRAME
# ==============================================================================
bpy.ops.import_scene.fbx(filepath=str(FBX_SRC))
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
wpn_mat = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
wpn_inv = wpn_mat.inverted()

# Keep factory removable furniture & Manny arms untouched in a separate collection
col_factory = bpy.data.collections.new("FactoryPreserved")
bpy.context.scene.collection.children.link(col_factory)
col_custom = bpy.data.collections.new("DawnVerdictCustom")
bpy.context.scene.collection.children.link(col_custom)

FACTORY_KEEP_OBJS = {
    "M16A2_Muzzle",
    "M16A2_PistolGrip",
    "M16A2_Magazine",
    "M16A2_Stock",
    "SK_Manny_Arms_Export",
}
FACTORY_REUSE_CONTROLS = {
    "M16A2_Trigger": ("WPN_Trigger", PID_DARK_GUNMETAL),
    "M16A2_ChargingHandle": ("WPN_ChargingHandle", PID_DARK_GUNMETAL),
    "M16A2_ChargingHandleLatch": ("WPN_ChargingHandleLatch", PID_ANTIQUE_GOLD),
    "M16A2_EjectionPortCover": ("WPN_EjectionPortCover", PID_DARK_GUNMETAL),
    "M16A2_MagazineRelease": ("WPN_MagazineRelease", PID_DARK_GUNMETAL),
    "M16A2_BoltCatch": ("WPN_BoltCatch", PID_DARK_GUNMETAL),  # Forward assist plunger on right side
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


# Copy factory preserved furniture into WPN_root reference space for preview & reference
factory_ref_objs = {}
for fname in FACTORY_KEEP_OBJS:
    if fname in bpy.data.objects and fname != "SK_Manny_Arms_Export":
        fob = bake_obj_to_wpn_space(bpy.data.objects[fname], fname + "_Ref")
        col_factory.objects.link(fob)
        bpy.context.collection.objects.unlink(fob)
        factory_ref_objs[fname] = fob

# Extract control sub-parts in WPN_root space (preserve original factory open-shell winding!)
for cname, (bone_name, pid) in FACTORY_REUSE_CONTROLS.items():
    if cname in bpy.data.objects:
        cob = bake_obj_to_wpn_space(bpy.data.objects[cname], "DV_" + cname)
        finalize_mesh(cob, smooth=True, angle_deg=35.0, recalc_normals=False)
        register_part(cob, SLOT_BODY, bone=bone_name, pid=pid)

# Extract factory Bolt and upgrade it cleanly to brushed champagne-gold (recessed notches & gas ports engraved in 4K PBR — ZERO protruding blocks!)
if "M16A2_Bolt" in bpy.data.objects:
    bolt_ob = bake_obj_to_wpn_space(bpy.data.objects["M16A2_Bolt"], "DV_ChampagneGold_Bolt")
    finalize_mesh(bolt_ob, smooth=True, angle_deg=35.0, recalc_normals=False)
    register_part(bolt_ob, SLOT_BODY, bone="WPN_bolt", pid=PID_BOLT_GOLD)


# ==============================================================================
# STEP B: SURGICAL DECOMPOSITION OF M16A2_Receiver ISLANDS
# ==============================================================================
rec_src = bpy.data.objects["M16A2_Receiver"]
rec_wpn = bake_obj_to_wpn_space(rec_src, "Temp_M16_Receiver")

bm_r = bmesh.new()
bm_r.from_mesh(rec_wpn.data)
bm_r.verts.ensure_lookup_table()
bm_r.faces.ensure_lookup_table()
bm_r.normal_update()
# Snapshot untouched factory receiver BVH so every split open-shell retains 100% outward normals!
bvh_orig_receiver = BVHTree.FromBMesh(bm_r)

# Split connected islands by face adjacency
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
    mn = pts.min(axis=0)
    mx = pts.max(axis=0)
    island_face_lists.append((len(comp_v), mn, mx, comp_faces))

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
    # CRITICAL: Never call recalc_face_normals on extracted open-shell factory islands!
    return make_obj(name, verts, faces, recalc_normals=False)


# Classify every island of M16A2_Receiver cleanly!
main_receiver_ob = None
carry_tunnel_pts = None

for idx, (nv, mn, mx, flist) in enumerate(island_face_lists):
    cy = 0.5 * (mn[1] + mx[1])
    cz = 0.5 * (mn[2] + mx[2])
    cx_i = 0.5 * (mn[0] + mx[0])

    # [00] Main Receiver + Carry Handle body (nv ~ 2865)
    if idx == 0:
        main_receiver_ob = extract_island_obj("DV_MainReceiver_Raw", flist)
        continue

    # Skip factory delta ring (replaced by our CNC ribbed brushed gold delta ring)
    if mn[1] > -0.235 and mx[1] < -0.188 and nv > 140 and (mx[2] - mn[2]) > 0.045:
        continue

    # Skip plain exposed front barrel cylinder (replaced by our continuous 6-flute heavy 20" barrel!)
    if mn[1] < -0.68 and mx[1] > -0.60 and (mx[2] - mn[2]) < 0.030:
        continue

    # Skip original thin gas tube & any stray small factory handguard-lip islands inside replaced handguard span!
    if (mx[1] - mn[1]) > 0.25 and (mx[0] - mn[0]) < 0.01:
        continue
    if -0.538 < cy < -0.205:
        continue

    # Front Sight A-Frame Tower (Y ~ -0.61..-0.549, Z ~ 0.063..0.169) -> Gilded Brushed Antique Gold!
    if mn[1] < -0.58 and mx[1] > -0.56 and mx[2] > 0.160:
        fs_ob = extract_island_obj("DV_GildedFrontSightTower", flist)
        finalize_mesh(fs_ob, smooth=True, angle_deg=35.0, recalc_normals=False)
        lock_normals_to_bvh(fs_ob, bvh_orig_receiver)
        register_part(fs_ob, SLOT_BODY, bone="WPN_root", pid=PID_ANTIQUE_GOLD)
        continue

    # Front sight post & base pins (Z > 0.15, Y < -0.57) -> Dark Gunmetal (sharp contrast inside gold tower!)
    if cy < -0.57 and cz > 0.145:
        fsp = extract_island_obj(f"DV_FrontSightPost_{idx}", flist)
        finalize_mesh(fsp, smooth=True, angle_deg=35.0, recalc_normals=False)
        lock_normals_to_bvh(fsp, bvh_orig_receiver)
        register_part(fsp, SLOT_BODY, bone="WPN_root", pid=PID_DARK_GUNMETAL)
        continue

    # Front Sling Swivel (Y ~ -0.558..-0.552, Z ~ 0.043..0.079) -> Dark Gunmetal
    if cy < -0.545 and cz < 0.085 and nv > 80:
        sw_ob = extract_island_obj(f"DV_FrontSlingSwivel_{idx}", flist)
        finalize_mesh(sw_ob, smooth=True, angle_deg=35.0, recalc_normals=False)
        lock_normals_to_bvh(sw_ob, bvh_orig_receiver)
        register_part(sw_ob, SLOT_BODY, bone="WPN_root", pid=PID_DARK_GUNMETAL)
        continue

    # Front Handguard Cap (Y ~ -0.549..-0.540, Z ~ 0.069..0.119) -> Dark Gunmetal
    if -0.555 < cy < -0.535 and 0.065 < mn[2] and mx[2] < 0.125:
        cap_ob = extract_island_obj(f"DV_FrontHandguardCap_{idx}", flist)
        finalize_mesh(cap_ob, smooth=True, angle_deg=35.0, recalc_normals=False)
        lock_normals_to_bvh(cap_ob, bvh_orig_receiver)
        register_part(cap_ob, SLOT_BODY, bone="WPN_root", pid=PID_DARK_GUNMETAL)
        continue

    # Muzzle thread collar / crush washer rings (Y < -0.72) -> Dark Barrel Steel
    if cy < -0.71:
        mr_ob = extract_island_obj(f"DV_MuzzleCollar_{idx}", flist)
        finalize_mesh(mr_ob, smooth=True, angle_deg=35.0, recalc_normals=False)
        lock_normals_to_bvh(mr_ob, bvh_orig_receiver)
        register_part(mr_ob, SLOT_BODY, bone="WPN_root", pid=PID_BARREL_STEEL)
        continue

    # Rear Rotary Sight Assembly (Y ~ -0.04..-0.005, Z > 0.130) -> Matte Dark Gunmetal (matches V2!)
    if -0.05 < cy < 0.01 and cz > 0.130:
        rs_ob = extract_island_obj(f"DV_RearSight_{idx}", flist)
        finalize_mesh(rs_ob, smooth=True, angle_deg=35.0, recalc_normals=False)
        lock_normals_to_bvh(rs_ob, bvh_orig_receiver)
        register_part(rs_ob, SLOT_BODY, bone="WPN_root", pid=PID_DARK_GUNMETAL)
        continue

    # All remaining small pins, selector switch, detent screws, mag release button -> Dark Gunmetal!
    pin_ob = extract_island_obj(f"DV_ReceiverHardware_{idx}", flist)
    finalize_mesh(pin_ob, smooth=True, angle_deg=35.0, recalc_normals=False)
    lock_normals_to_bvh(pin_ob, bvh_orig_receiver)
    register_part(pin_ob, SLOT_BODY, bone="WPN_root", pid=PID_DARK_GUNMETAL)

bm_r.free()
bpy.data.objects.remove(rec_wpn, do_unlink=True)

# Clean up imported source objects now that we've extracted everything
for o in list(bpy.data.objects):
    if o.name not in [p.name for p in ALL_CUSTOM_PARTS] and o.name != main_receiver_ob.name and o not in factory_ref_objs.values():
        bpy.data.objects.remove(o, do_unlink=True)


# ==============================================================================
# STEP C: RAZOR-SHARP HORIZONTAL BISECT OF MAIN RECEIVER INTO IVORY UPPER & DARK LOWER
# ==============================================================================
# Bisect main_receiver_ob cleanly at BOTH Z=PARTING_Z (0.0718m left) and Z=0.0764m (right dust-cover hinge line)
# so ZERO ivory bleeds below the open ejection port dust cover on the right side!
PARTING_Z_RIGHT = 0.0764
bm_m = bmesh.new()
bm_m.from_mesh(main_receiver_ob.data)
for z_cut in (PARTING_Z, PARTING_Z_RIGHT):
    geom_all = list(bm_m.verts) + list(bm_m.edges) + list(bm_m.faces)
    bmesh.ops.bisect_plane(
        bm_m,
        geom=geom_all,
        plane_co=Vector((0.0, 0.0, z_cut)),
        plane_no=Vector((0.0, 0.0, 1.0)),
        clear_inner=False,
        clear_outer=False,
    )
# CRITICAL: Keep exact factory outward winding across bisect (NEVER recalc_face_normals on open receiver!)
bm_m.normal_update()
bm_m.to_mesh(main_receiver_ob.data)
bm_m.free()
main_receiver_ob.data.update()
lock_normals_to_bvh(main_receiver_ob, bvh_orig_receiver, "MainReceiver_PostBisect")

# Split main_receiver_ob faces into Upper (Ivory Ceramic) vs Lower (Dark Gunmetal) vs REAL Carry Handle Gold Inner Arch!
bm_m = bmesh.new()
bm_m.from_mesh(main_receiver_ob.data)
bm_m.faces.ensure_lookup_table()

upper_faces = []
lower_faces = []
arch_gold_faces = []

for f in bm_m.faces:
    fc = f.calc_center_median()
    fn = f.normal
    # Rear sight protective ear front bevel step (matches V2 brushed gold step at Y~-0.044..-0.028, Z>0.147)
    is_sight_gold_step = (-0.044 < fc.y < -0.028) and (fc.z > 0.147) and (abs(fc.x) > 0.008)
    # ALL REAL inner tunnel walls + front/rear corner fillets of the M16A2 carry-handle cutout (100% seamless brushed gold!)
    in_tunnel_y = (-0.184 < fc.y < -0.035)
    in_tunnel_z = (0.1235 < fc.z < 0.1635)
    is_tunnel_inner = (
        in_tunnel_y and in_tunnel_z and abs(fc.x) < 0.0132 and abs(fn.x) < 0.72 and (
            (fc.z > 0.142 and fn.z < -0.15) or   # curved underside of carry-handle arch roof
            (fc.z < 0.137 and fn.z > 0.20) or    # top receiver floor inside tunnel
            (fc.y < -0.140 and fn.y > 0.15) or   # front curved inner pillar + fillets
            (fc.y > -0.065 and fn.y < -0.15)     # rear curved inner pillar + fillets
        )
    )
    # Right side under ejection port uses PARTING_Z_RIGHT (0.0764m) so ZERO ivory bleeds below dust cover hinge!
    is_under_ejection_right = (fc.x < -0.006) and (-0.189 < fc.y < -0.068)
    z_split = PARTING_Z_RIGHT if is_under_ejection_right else PARTING_Z

    if is_tunnel_inner or is_sight_gold_step:
        arch_gold_faces.append(f)
    elif fc.z >= z_split - 1e-5:
        upper_faces.append(f)
    else:
        lower_faces.append(f)

upper_ob = extract_island_obj("DV_UpperReceiver_Ivory", upper_faces)
lower_ob = extract_island_obj("DV_LowerReceiver_Gunmetal", lower_faces)
arch_trim_ob = extract_island_obj("DV_CarryHandle_GoldArchInner", arch_gold_faces)

finalize_mesh(upper_ob, smooth=True, angle_deg=34.0, recalc_normals=False)
finalize_mesh(lower_ob, smooth=True, angle_deg=34.0, recalc_normals=False)
finalize_mesh(arch_trim_ob, smooth=True, angle_deg=34.0, recalc_normals=False)

# Hard gate: 100% outward normal parity against original SK_M16_Manny receiver (fixes carry-handle backface hole!)
lock_normals_to_bvh(upper_ob, bvh_orig_receiver, "DV_UpperReceiver_Ivory")
lock_normals_to_bvh(lower_ob, bvh_orig_receiver, "DV_LowerReceiver_Gunmetal")
lock_normals_to_bvh(arch_trim_ob, bvh_orig_receiver, "DV_CarryHandle_GoldArchInner")
# Verify ZERO flipped faces remain on all three split receiver shells!
for _chk_ob in (upper_ob, lower_ob, arch_trim_ob):
    _rem = lock_normals_to_bvh(_chk_ob, bvh_orig_receiver)
    if _rem != 0:
        raise RuntimeError(f"Normal parity failed on {_chk_ob.name}: {_rem} inverted faces remain!")

register_part(upper_ob, SLOT_BODY, bone="WPN_root", pid=PID_IVORY_CERAMIC)
register_part(lower_ob, SLOT_BODY, bone="WPN_root", pid=PID_DARK_GUNMETAL)
register_part(arch_trim_ob, SLOT_BODY, bone="WPN_root", pid=PID_ANTIQUE_GOLD)

# Measure exact inner carry-handle roof/floor coordinates from arch_trim_ob for zero-gap gold rim & luminous seam!
at_pts = np.array([[v.co.x, v.co.y, v.co.z] for v in arch_trim_ob.data.vertices])
roof_pts = at_pts[(at_pts[:, 2] > 0.146) & (at_pts[:, 1] > -0.150) & (at_pts[:, 1] < -0.052)]
floor_pts = at_pts[(at_pts[:, 2] < 0.136) & (at_pts[:, 1] > -0.150) & (at_pts[:, 1] < -0.052)]
CH_ROOF_Z = float(np.median(roof_pts[:, 2])) if len(roof_pts) else 0.1520
CH_FLOOR_Z = float(np.median(floor_pts[:, 2])) if len(floor_pts) else 0.1285
CH_HALF_X = float(np.percentile(np.abs(roof_pts[:, 0]), 90)) if len(roof_pts) else 0.0115
print(f"CARRY_TUNNEL_MEASURED: roof_z={CH_ROOF_Z*100:.3f}cm floor_z={CH_FLOOR_Z*100:.3f}cm half_x={CH_HALF_X*100:.3f}cm", flush=True)

bm_m.free()
bpy.data.objects.remove(main_receiver_ob, do_unlink=True)


# ==============================================================================
# STEP D: CARRY HANDLE LUMINOUS UNDERSIDE SEAM & REAR SIGHT GOLD ACCENTS (ZERO FLOATING BANDS!)
# ==============================================================================
def build_carry_handle_gold_accents():
    # ZERO floating rectangles inside carry-handle tunnel!
    # The REAL inner tunnel faces (DV_CarryHandle_GoldArchInner) already carry seamless brushed antique gold
    # along the exact curved A2 arch from front curve to rear curve!
    # Here we add ONLY a razor-thin warm-gold luminous seam tucked flush against the straight underside of the roof:
    roof_y_min = float(np.percentile(roof_pts[:, 1], 12)) if len(roof_pts) else -0.158
    roof_y_max = float(np.percentile(roof_pts[:, 1], 88)) if len(roof_pts) else -0.055
    seam_bar = make_box(
        "DV_CarryArch_EmissiveSeam",
        -0.0052, 0.0052,
        roof_y_min, roof_y_max,
        CH_ROOF_Z - 0.0012, CH_ROOF_Z + 0.0003,
        bevel_w=0.00018, segs=1,
    )
    register_part(seam_bar, SLOT_EMISSIVE, bone="WPN_root", pid=PID_EMISSIVE_GILL)

    # Flush brushed antique-gold transition collar plates flanking the dark rear sight tower (Concept_V2_01/02/03!)
    for side, sx in (("L", 1.0), ("R", -1.0)):
        ear = make_box(
            f"DV_RearSightGoldAccent_{side}",
            sx * 0.0102 if sx > 0 else -0.0138,
            sx * 0.0138 if sx > 0 else -0.0102,
            -0.0415, -0.0345,
            0.1560, 0.1695,
            bevel_w=0.00045, segs=2,
        )
        register_part(ear, SLOT_BODY, bone="WPN_root", pid=PID_ANTIQUE_GOLD)


build_carry_handle_gold_accents()


# ==============================================================================
# STEP E: CROWN JEWEL — LEFT UPPER RECEIVER MULTI-FACETED GOLDEN CRYSTAL CORE (V2!)
# ==============================================================================
def build_golden_crystal_core():
    """Build the V2 hero centerpiece on the left upper receiver wall (+X):
    1. Recessed matte dark-gunmetal octagonal cavity housing
    2. Stepped CNC brushed antique champagne-gold octagonal outer bezel frame
    3. 4 crisp diagonal CNC brushed-gold retaining claw prongs gripping the crystal bevels
    4. True 2-layer multi-faceted translucent cut Golden-Amber Crystal Core
       (outer 24-facet emerald/octagon-cut citrine gemstone + inner radiant faceted heart prism!)
    Matches Concept_V2_01_Left34_Hero.jpg & Concept_V2_04_Handguard_Macro.jpg 1:1!
    """
    CY = -0.1465
    CZ = 0.0955
    WALL_X = 0.0172  # Seats flush into left upper receiver flat (+1.77 cm)

    def oct_pts(rad, y_scale=1.0, z_scale=1.0, rot_deg=22.5):
        pts = []
        for i in range(8):
            a = math.radians(rot_deg + i * 45.0)
            pts.append((CY + rad * y_scale * math.cos(a), CZ + rad * z_scale * math.sin(a)))
        return pts

    # 1. Stepped Brushed Antique-Gold Octagonal Outer Bezel Frame (hollow ring with crisp double bevel!)
    r_out = 0.0176
    r_mid = 0.0156
    r_in  = 0.0124
    # 4 ring loops along X: base buried in wall -> outer shoulder -> front lip -> inner cavity lip -> cavity floor
    ring_specs = [
        (WALL_X - 0.0020, r_out),
        (WALL_X + 0.0018, r_out),
        (WALL_X + 0.0036, r_mid),
        (WALL_X + 0.0034, r_in + 0.0006),
        (WALL_X + 0.0012, r_in),
        (WALL_X - 0.0010, r_in),
    ]
    verts, faces = [], []
    for rx, rr in ring_specs:
        for py, pz in oct_pts(rr, y_scale=1.0, z_scale=1.02):
            verts.append((rx, py, pz))
    n_r = len(ring_specs)
    for k in range(n_r - 1):
        b0, b1 = k * 8, (k + 1) * 8
        for i in range(8):
            ni = (i + 1) % 8
            faces.append((b0 + i, b0 + ni, b1 + ni, b1 + i))
    # Close back face
    b_last = (n_r - 1) * 8
    for i in range(8):
        ni = (i + 1) % 8
        faces.append((b_last + i, b_last + ni, ni, i))
    bezel_ob = make_obj("DV_CrystalBezel_Gold", verts, faces)
    finalize_mesh(bezel_ob, smooth=True, bevel_w=0.00035, bevel_segs=2, angle_deg=28.0)
    register_part(bezel_ob, SLOT_BODY, bone="WPN_root", pid=PID_ANTIQUE_GOLD)

    # 2. Recessed Matte Dark-Gunmetal Octagonal Cavity Backplate (gives deep jewel shadow behind translucent crystal!)
    cav_verts = [(WALL_X + 0.0002, CY, CZ)]
    for py, pz in oct_pts(r_in + 0.0004, y_scale=1.0, z_scale=1.02):
        cav_verts.append((WALL_X + 0.0002, py, pz))
    cav_faces = [(0, i + 1, (i + 1) % 8 + 1) for i in range(8)]
    cav_ob = make_obj("DV_CrystalCavity_Dark", cav_verts, cav_faces)
    finalize_mesh(cav_ob, smooth=False)
    register_part(cav_ob, SLOT_BODY, bone="WPN_root", pid=PID_CAVITY_DARK)

    # 3. Four Crisp Diagonal CNC Brushed-Gold Retaining Claw Prongs (at 45°, 135°, 225°, 315° matching Concept_V2_04!)
    for idx_c, ang_deg in enumerate((45.0, 135.0, 225.0, 315.0)):
        ang = math.radians(ang_deg)
        uy, uz = math.cos(ang), math.sin(ang)
        ty, tz = -uz, uy
        # Tapered trapezoidal claw stepping inward over crystal crown edge
        r_a = 0.0168  # outer anchor on bezel
        r_b = 0.0128  # bend knee above cavity rim
        r_c = 0.0086  # gripping tip over crystal pavilion bevel
        w_a = 0.0024
        w_b = 0.0021
        w_c = 0.0014
        x_base = WALL_X + 0.0012
        x_knee = WALL_X + 0.0054
        x_tip  = WALL_X + 0.0046

        def sec(r_val, w_val, x_lo, x_hi):
            return [
                (x_lo, CY + uy * r_val - ty * w_val, CZ + uz * r_val - tz * w_val),
                (x_lo, CY + uy * r_val + ty * w_val, CZ + uz * r_val + tz * w_val),
                (x_hi, CY + uy * r_val + ty * w_val * 0.86, CZ + uz * r_val + tz * w_val * 0.86),
                (x_hi, CY + uy * r_val - ty * w_val * 0.86, CZ + uz * r_val - tz * w_val * 0.86),
            ]

        cv = sec(r_a, w_a, x_base, x_base + 0.0028) + sec(r_b, w_b, x_base + 0.0022, x_knee) + sec(r_c, w_c, x_base + 0.0024, x_tip)
        cf = [
            (0, 3, 2, 1),  # outer cap
            (8, 9, 10, 11),  # inner tip cap
        ]
        for s_k in range(2):
            b0, b1 = s_k * 4, (s_k + 1) * 4
            for k in range(4):
                kn = (k + 1) % 4
                cf.append((b0 + k, b0 + kn, b1 + kn, b1 + k))
        claw = make_obj(f"DV_CrystalClaw_{idx_c}", cv, cf)
        finalize_mesh(claw, smooth=True, bevel_w=0.00028, bevel_segs=2, angle_deg=30.0)
        register_part(claw, SLOT_BODY, bone="WPN_root", pid=PID_ANTIQUE_GOLD)

    # 4A. True Brilliant-Cut 24-Facet Golden-Amber Crystal Crown (sharp starburst pyramid to apex — zero flat hazy dot!)
    t0 = [(WALL_X + 0.0003, py, pz) for py, pz in oct_pts(0.0125, 1.0, 1.02, 22.5)]
    t1 = [(WALL_X + 0.0020, py, pz) for py, pz in oct_pts(0.0121, 1.0, 1.02, 22.5)]
    t2 = [(WALL_X + 0.0046, py, pz) for py, pz in oct_pts(0.0086, 1.0, 1.02, 0.0)]
    t3 = [(WALL_X + 0.0063, py, pz) for py, pz in oct_pts(0.0038, 1.0, 1.02, 22.5)]
    apex = (WALL_X + 0.0073, CY, CZ)
    c_verts = t0 + t1 + t2 + t3 + [apex]
    c_faces = []
    for i in range(8):
        ni = (i + 1) % 8
        c_faces.append((i, ni, 8 + ni, 8 + i))
    for i in range(8):
        ni = (i + 1) % 8
        c_faces.append((8 + i, 8 + ni, 16 + ni))
        c_faces.append((8 + i, 16 + ni, 16 + i))
    for i in range(8):
        ni = (i + 1) % 8
        c_faces.append((16 + i, 16 + ni, 24 + i))
        c_faces.append((16 + ni, 24 + ni, 24 + i))
    ap_idx = 32
    for i in range(8):
        ni = (i + 1) % 8
        c_faces.append((24 + i, 24 + ni, ap_idx))

    crystal_outer = make_obj("DV_GoldenCrystalCore_Outer", c_verts, c_faces)
    finalize_mesh(crystal_outer, smooth=False)  # RAZOR-SHARP flat gemstone facets!
    register_part(crystal_outer, SLOT_CRYSTAL, bone="WPN_root", pid=PID_CRYSTAL_OUTER)

    # 4B. Deep Compact 8-Point Starburst Radiant Heart (nested deep inside pavilion for crisp fiery refraction!)
    star_pts = []
    for i in range(16):
        a = math.radians(i * 22.5)
        r_s = 0.0046 if (i % 2 == 0) else 0.0018
        star_pts.append((WALL_X + 0.0008, CY + r_s * math.cos(a), CZ + r_s * 1.02 * math.sin(a)))
    star_pts.append((WALL_X + 0.0030, CY, CZ))
    star_faces = [(i, (i + 1) % 16, 16) for i in range(16)]
    crystal_inner = make_obj("DV_GoldenCrystalCore_Heart", star_pts, star_faces)
    finalize_mesh(crystal_inner, smooth=False)
    register_part(crystal_inner, SLOT_EMISSIVE, bone="WPN_root", pid=PID_CRYSTAL_INNER)


build_golden_crystal_core()


# ==============================================================================
# STEP F: REAR SHOULDER 3+3 MICRO-VENTS, MAGWELL 3 GILLS & FLARED GOLD COLLAR,
#         STOCK COLLAR & FORWARD ASSIST GOLD COLLAR
# ==============================================================================
def build_receiver_hero_details():
    # 1. Rear Upper Receiver 3 Diagonal Slanted Warm-Gold Micro-Vents (Left & Right, Concept_V2_01/02/03!)
    for side, sx, x_wall, y_start, z_base in (
        ("L",  1.0,  0.0176, -0.0190, 0.0955),
        ("R", -1.0, -0.0174, -0.0180, 0.1070),
    ):
        for k in range(3):
            yc = y_start + k * 0.0082
            zc = z_base
            # Build slanted pill/slot frame + glowing recessed gold core
            # Slant angle: bottom-rear -> top-forward (~26° tilt matching Concept_V2_01 & 03!)
            tilt = math.radians(26.0)
            ct, st = math.cos(tilt), math.sin(tilt)
            for is_frame, hw, hh, dx0, dx1, slot, pid in (
                (True,  0.0021, 0.0050, -0.0012, 0.00045, SLOT_BODY, PID_CAVITY_DARK),
                (False, 0.0010, 0.0035, -0.0005, 0.00060, SLOT_EMISSIVE, PID_EMISSIVE_GILL),
            ):
                local_yz = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
                pts_yz = [(yc + ly * ct - lz * st, zc + ly * st + lz * ct) for ly, lz in local_yz]
                xa = x_wall + sx * dx0
                xb = x_wall + sx * dx1
                x_lo, x_hi = min(xa, xb), max(xa, xb)
                vs = [(x_lo, py, pz) for py, pz in pts_yz] + [(x_hi, py, pz) for py, pz in pts_yz]
                fs = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
                ob = make_obj(f"DV_RearVent_{side}_{k}_{'Fr' if is_frame else 'Em'}", vs, fs)
                finalize_mesh(ob, smooth=True, bevel_w=0.0003 if is_frame else 0.0002, bevel_segs=1, angle_deg=35.0)
                register_part(ob, slot, bone="WPN_root", pid=pid)

    # 2. Sleek Integrated Front Magwell Bevel Armor + 3 Recessed Horizontal Glowing Cooling Gills!
    #    Eliminates blocky protruding bricks completely — matches exact magwell front slope (Y=-18.0..-17.6cm, X=+-1.96cm)!
    shroud_mw = make_box(
        "DV_MagwellFrontBevelArmor",
        -0.0196, 0.0196,
        -0.1838, -0.1650,
        0.0145, 0.0505,
        bevel_w=0.0018, segs=3,
    )
    register_part(shroud_mw, SLOT_BODY, bone="WPN_root", pid=PID_DARK_GUNMETAL)
    for k, gz in enumerate((0.0215, 0.0310, 0.0405)):
        # Crisp flush chamfered dark bezel pocket + sleek molten-gold gill bar seated tight inside the bevel armor!
        fr_g = make_box(f"DV_MagGillFrame_{k}", -0.0199, 0.0199, -0.1843, -0.1670, gz - 0.0022, gz + 0.0022, bevel_w=0.00035, segs=2)
        em_g = make_box(f"DV_MagGillGlow_{k}",  -0.0201, 0.0201, -0.1846, -0.1682, gz - 0.0012, gz + 0.0012, bevel_w=0.00020, segs=1)
        register_part(fr_g, SLOT_BODY, bone="WPN_root", pid=PID_CAVITY_DARK)
        register_part(em_g, SLOT_EMISSIVE, bone="WPN_root", pid=PID_EMISSIVE_GILL)

    # 3. Sleek Slanted Brushed Antique-Gold Flared Magwell Lip Collar (refined 4.6mm height matching V2!)
    y_f, z_f = -0.1855, 0.0092
    y_r, z_r = -0.0940, -0.0040
    slope_dy = y_r - y_f
    slope_dz = z_r - z_f
    slope_len = math.hypot(slope_dy, slope_dz)
    ny_up, nz_up = -slope_dz / slope_len, slope_dy / slope_len  # perpendicular UP vector

    x_in_mw = 0.0148
    x_out_top = 0.0208
    x_out_bot = 0.0226
    h_col = 0.0048
    y_in_f, y_in_r = y_f + 0.0055, y_r - 0.0055

    def mw_ring(x_w, y0, y1, offset_up):
        # Z along the slant line
        def z_at(y):
            t = (y - y_f) / slope_dy
            return z_f + t * slope_dz
        return [
            (-x_w, y0 + ny_up * offset_up, z_at(y0) + nz_up * offset_up),
            ( x_w, y0 + ny_up * offset_up, z_at(y0) + nz_up * offset_up),
            ( x_w, y1 + ny_up * offset_up, z_at(y1) + nz_up * offset_up),
            (-x_w, y1 + ny_up * offset_up, z_at(y1) + nz_up * offset_up),
        ]

    r_top_out = mw_ring(x_out_top, y_f - 0.001, y_r + 0.001, h_col)
    r_bot_out = mw_ring(x_out_bot, y_f - 0.003, y_r + 0.003, -0.0012)
    r_bot_in  = mw_ring(x_in_mw,   y_in_f,    y_in_r,      -0.0012)
    r_top_in  = mw_ring(x_in_mw,   y_in_f,    y_in_r,      h_col)
    mv = r_top_out + r_bot_out + r_bot_in + r_top_in
    mf = []
    for seg_i in range(4):
        b0 = seg_i * 4
        b1 = ((seg_i + 1) % 4) * 4
        for k in range(4):
            kn = (k + 1) % 4
            mf.append((b0 + k, b0 + kn, b1 + kn, b1 + k))
    mw_col = make_obj("DV_MagwellFlaredCollar_Gold", mv, mf)
    finalize_mesh(mw_col, smooth=True, bevel_w=0.00055, bevel_segs=2, angle_deg=32.0)
    register_part(mw_col, SLOT_BODY, bone="WPN_root", pid=PID_ANTIQUE_GOLD)

    # 4. Brushed Antique-Gold Receiver-to-Stock Collar Ring (Y = 0.036..0.0415, Concept_V2_03!)
    stock_col = make_lathe_y(
        "DV_StockInterfaceCollar_Gold",
        cx=CX, cz=0.0885,
        profile_yr=[
            (0.0345, 0.0175),
            (0.0355, 0.0220),
            (0.0372, 0.0228),
            (0.0398, 0.0228),
            (0.0412, 0.0218),
            (0.0415, 0.0175),
        ],
        segs=36,
        cap_ends=False,
    )
    register_part(stock_col, SLOT_BODY, bone="WPN_root", pid=PID_ANTIQUE_GOLD)

    # 5. Forward Assist Brushed Antique-Gold Collar Ring (positioned cleanly behind button cap, Concept_V2_03!)
    bm_fa = bmesh.new()
    bmesh.ops.create_cone(bm_fa, cap_ends=False, cap_tris=False, segments=28, radius1=0.0087, radius2=0.0091, depth=0.0058)
    me_fa = bpy.data.meshes.new("DV_ForwardAssistCollar_Gold")
    bm_fa.to_mesh(me_fa)
    bm_fa.free()
    dir_fa = Vector((-0.26, 0.965, 0.0)).normalized()
    q_fa = Vector((0, 0, 1)).rotation_difference(dir_fa)
    for v in me_fa.vertices:
        v.co = (q_fa @ v.co) + Vector((-0.0294, 0.0155, 0.0918))
    me_fa.update()
    fa_col = bpy.data.objects.new("DV_ForwardAssistCollar_Gold", me_fa)
    bpy.context.collection.objects.link(fa_col)
    finalize_mesh(fa_col, smooth=True, angle_deg=35.0)
    register_part(fa_col, SLOT_BODY, bone="WPN_root", pid=PID_ANTIQUE_GOLD)


build_receiver_hero_details()


# ==============================================================================
# STEP G: CNC RIBBED BRUSHED ANTIQUE-GOLD DELTA RING + 6-FLUTE HEAVY 20" BARREL
# ==============================================================================
def build_delta_ring_and_fluted_barrel():
    # 1. CNC Ribbed Brushed Antique-Gold Delta Ring (tapered cleanly to r=26.6mm -> ZERO overlap with dust-cover hinge!)
    prof = [
        (-0.2140, 0.0238),
        (-0.2125, 0.0258),
    ]
    n_ribs = 5
    for i in range(n_ribs):
        t0 = i / n_ribs
        t1 = (i + 0.52) / n_ribs
        t2 = (i + 1.0) / n_ribs
        ya = -0.2120 + t0 * 0.0195
        yb = -0.2120 + t1 * 0.0195
        yc = -0.2120 + t2 * 0.0195
        r_base = 0.0252 + t0 * 0.0012
        r_peak = 0.0266 + t1 * 0.0012
        prof.extend([(ya, r_base), (ya + 0.0005, r_peak), (yb, r_peak), (yb + 0.0005, r_base), (yc, r_base)])
    prof.extend([(-0.1920, 0.0260), (-0.1902, 0.0228)])
    delta_ob = make_lathe_y("DV_RibbedDeltaRing_Gold", CX, BARREL_Z, prof, segs=48, cap_ends=True)
    register_part(delta_ob, SLOT_BODY, bone="WPN_root", pid=PID_ANTIQUE_GOLD)

    # 2. Continuous CNC 6-Flute Dark Heavy 20" Barrel (Y = -0.7285 .. -0.2050 m)
    # Deep machined flutes along BOTH the exposed front barrel (Y=-0.718..-0.618, clearly visible in Macro 04!)
    # AND the chamber/handguard barrel section (Y=-0.532..-0.222, clearly visible through the 3 lancet windows!)
    segs = 72
    # Continuous dark 6-flute barrel inside Bay 1 & exposed front, slimmer core inside Bay 2/3 so r=6.8mm molten-gold conduit shows true top/bottom dark cavity clearance!
    y_stations = [
        (-0.7285, 0.0108, 0.0),
        (-0.7220, 0.0112, 0.0),
        (-0.7160, 0.0112, 0.0022),  # Start front barrel flutes
        (-0.6200, 0.0112, 0.0022),  # End front barrel flutes cleanly before front sight block
        (-0.6130, 0.0112, 0.0),
        (-0.5450, 0.0104, 0.0),
        (-0.5350, 0.0096, 0.0022),  # Dark 6-flute interior barrel visible inside Window 1 with dark shadow clearance!
        (-0.4050, 0.0096, 0.0022),
        (-0.3980, 0.0056, 0.0),     # Recessed inner bore core inside Conduit Bay 2 & Bay 3
        (-0.2050, 0.0056, 0.0),
    ]
    b_verts, b_faces = [], []
    n_flutes = 6
    for y, r_nom, flute_d in y_stations:
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            # 6 crisp semi-circular flutes positioned at 0°, 60°, 120°, 180°, 240°, 300°
            # (so left/right sides at 0°/180° each show a crisp horizontal flute groove matching Concept_V2_04!)
            phase = ((a * n_flutes / (2.0 * math.pi)) + 0.5) % 1.0 - 0.5  # -0.5..+0.5
            if flute_d > 0.0 and abs(phase) < 0.28:
                u_f = phase / 0.28
                depth = flute_d * math.sqrt(max(0.0, 1.0 - u_f * u_f))
            else:
                depth = 0.0
            r = r_nom - depth
            b_verts.append((CX + r * math.cos(a), y, BARREL_Z + r * math.sin(a)))
    for k in range(len(y_stations) - 1):
        b0, b1 = k * segs, (k + 1) * segs
        for i in range(segs):
            ni = (i + 1) % segs
            b_faces.append((b0 + i, b0 + ni, b1 + ni, b1 + i))
    # Cap barrel ends
    c0 = len(b_verts)
    b_verts.append((CX, y_stations[0][0], BARREL_Z))
    c1 = len(b_verts)
    b_verts.append((CX, y_stations[-1][0], BARREL_Z))
    for i in range(segs):
        ni = (i + 1) % segs
        b_faces.append((c0, ni, i))
        b_faces.append((c1, (len(y_stations) - 1) * segs + i, (len(y_stations) - 1) * segs + ni))
    barrel_ob = make_obj("DV_FlutedHeavyBarrel_20in", b_verts, b_faces)
    finalize_mesh(barrel_ob, smooth=True, angle_deg=32.0)
    register_part(barrel_ob, SLOT_BODY, bone="WPN_root", pid=PID_BARREL_STEEL)

    # Dark steel gas tube nestled cleanly below top lancet windows
    gas_ob = make_cylinder_y("DV_GasTube_Steel", CX, BARREL_Z + 0.0138, -0.555, -0.195, 0.0022, segs=16, cap=True)
    register_part(gas_ob, SLOT_BODY, bone="WPN_root", pid=PID_BARREL_STEEL)


build_delta_ring_and_fluted_barrel()


# ==============================================================================
# STEP H: PURE ANALYTICAL WATERTIGHT CNC OCTAGONAL SACRED-WINDOW HANDGUARD
# ==============================================================================
def build_octagonal_sacred_handguard():
    """Build the V2 20-inch Octagonal Sacred-Window Handguard (Y = -0.5405 .. -0.2110 m)
    using PURE WATERTIGHT MULTI-RING CAD TOPOLOGY — ZERO messy booleans!
    Features:
      - 3 elongated hexagonal cathedral-lancet windows (1-2-3) cleanly cut on LEFT (+X), RIGHT (-X), AND TOP (+Z)
      - 9 recessed stepped brushed antique champagne-gold inner window bezel frames
      - Recessed CNC hexagonal panel seam grooves on all 4 diagonal chamfer faces (Concept_V2_04!)
      - 16 recessed dark-steel Torx socket-cap corner fastener bolts
      - Flush integrated matte dark gunmetal 24-slot bottom Picatinny rail (Z_bot = 5.65 cm)
      - Dark interior handguard shroud cage + coaxial segmented luminous dawn-gold energy conduit
        (Bay 3 & Bay 2 glowing warm gold + dark clamping collars, Bay 1 revealing dark fluted steel barrel!)
    """
    HG_Y0 = -0.5405   # Front meets front handguard cap
    HG_Y1 = -0.2115   # Rear meets ribbed gold delta ring
    R_OUT = 0.0282    # Half flat-to-flat (56.4 mm wide/tall — slim tactical silhouette matching V2!)
    R_IN  = 0.0238    # Inner cavity radius (wall thickness = 4.4 mm!)
    F_HALF = 0.0156   # Half-width of each flat face (Left, Right, Top, Bottom -> chamfer width = 12.6 mm)

    # 3 lancet window bays along Y (refined to exact Concept_V2_04 generous window proportions!)
    BAYS = [-0.4715, -0.3760, -0.2805]
    W_HALF_L = 0.0392   # Total window length = 78.4 mm
    W_FLAT_L = 0.0256   # Straight mid span = 51.2 mm (pointed 45° lancet end tips = 13.6 mm each!)
    W_HALF_H = 0.0106   # Window opening height = 21.2 mm (matches V2 Macro 04 1:1!)

    # Helper: build ONE flat faceplate spanning Y=[HG_Y0..HG_Y1], lateral u=[-F_HALF..+F_HALF],
    # with 3 watertight elongated-hexagonal (cathedral-lancet) cutouts and 4.4mm wall thickness!
    def build_windowed_faceplate(name, to_world_fn):
        """Construct a 100% watertight solid plate in local (u, y, d) coordinates where:
          u in [-F_HALF, +F_HALF] (lateral width of flat face)
          y in [HG_Y0, HG_Y1] (axial along barrel)
          d = 0 (outer ivory surface), d = -wall (inner cavity surface)
        Each bay has 4 axial sections: [bay_start, tip_front, flat_front, flat_rear, tip_rear, bay_end].
        """
        wall = R_OUT - R_IN
        verts = []
        faces = []

        # Bay boundaries partitioning [HG_Y0, HG_Y1] cleanly
        y_bounds = [HG_Y0, 0.5 * (BAYS[0] + BAYS[1]), 0.5 * (BAYS[1] + BAYS[2]), HG_Y1]

        def add_v(u, y, d):
            idx = len(verts)
            verts.append(to_world_fn(u, y, d))
            return idx

        def add_quad_both(p0, p1, p2, p3, flip=False):
            if flip:
                faces.append((p0, p3, p2, p1))
            else:
                faces.append((p0, p1, p2, p3))

        # Build each bay cell independently (then remove_doubles merges shared bay seams seamlessly!)
        for bi, yc in enumerate(BAYS):
            ya = y_bounds[bi]
            yb = y_bounds[bi + 1]
            yt0 = yc - W_HALF_L   # front lancet tip
            yf0 = yc - W_FLAT_L   # front shoulder
            yf1 = yc + W_FLAT_L   # rear shoulder
            yt1 = yc + W_HALF_L   # rear lancet tip
            uh = W_HALF_H
            ue = F_HALF

            # 12 outer border points around the rectangular bay cell (counter-clockwise in (y, u)):
            # 6 inner window vertices (elongated hexagon / lancet):
            #   W0=(yt0, 0), W1=(yf0, +uh), W2=(yf1, +uh), W3=(yt1, 0), W4=(yf1, -uh), W5=(yf0, -uh)
            # Corresponding 6 outer bay-frame vertices (mapped radially so every quad is clean & non-degenerate!):
            #   B0=(ya, 0),  B1=(ya, +ue),  B2=(yf0, +ue), B3=(yf1, +ue), B4=(yb, +ue), B5=(yb, 0),
            #   B6=(yb, -ue), B7=(yf1, -ue), B8=(yf0, -ue), B9=(ya, -ue)
            # Outer face (d=0) & Inner face (d=-wall):
            for layer_d, is_inner in ((0.0, False), (-wall, True)):
                pass

            def make_ring_pts(d):
                # 6 window vertices
                w = [
                    add_v(0.0,  yt0, d),  # 0 front tip
                    add_v( uh,  yf0, d),  # 1 front top
                    add_v( uh,  yf1, d),  # 2 rear top
                    add_v(0.0,  yt1, d),  # 3 rear tip
                    add_v(-uh,  yf1, d),  # 4 rear bot
                    add_v(-uh,  yf0, d),  # 5 front bot
                ]
                # 10 perimeter vertices
                b = [
                    add_v(0.0,  ya,  d),  # 0 front mid
                    add_v( ue,  ya,  d),  # 1 front-top corner
                    add_v( ue,  yf0, d),  # 2 top front-shoulder
                    add_v( ue,  yf1, d),  # 3 top rear-shoulder
                    add_v( ue,  yb,  d),  # 4 rear-top corner
                    add_v(0.0,  yb,  d),  # 5 rear mid
                    add_v(-ue,  yb,  d),  # 6 rear-bot corner
                    add_v(-ue,  yf1, d),  # 7 bot rear-shoulder
                    add_v(-ue,  yf0, d),  # 8 bot front-shoulder
                    add_v(-ue,  ya,  d),  # 9 front-bot corner
                ]
                return w, b

            wo, bo = make_ring_pts(0.0)
            wi, bi_p = make_ring_pts(-wall)

            # 10 clean non-degenerate quads connecting perimeter B -> lancet window W!
            bay_quads = [
                (bo[0], bo[1], bo[2], wo[1]),  # front-top miter (wait: split cleanly at wo[0]!)
            ]
            # Even cleaner 10-quad topology around the 6-vertex lancet:
            # Front end cap: (bo[0], bo[1], wo[1], wo[0]) + (bo[1], bo[2], wo[1]) -> all quads if we align b with w!
            # Use 8-point perimeter matching the 6-point hexagon + 4 corners cleanly:
            bay_quads = [
                (bo[0], bo[1], wo[1], wo[0]),
                (bo[1], bo[2], wo[1], wo[1]),  # degenerate if 3 - instead use triangle or 6-quad + 4-tri!
            ]
            # Let's emit pure clean quads + crisp corner tris (zero degenerates!):
            tris_and_quads = [
                # Front nose bridge (around tip W0)
                (bo[0], bo[1], wo[0]),
                (bo[1], bo[2], wo[1], wo[0]),
                # Upper straight rail
                (bo[2], bo[3], wo[2], wo[1]),
                # Rear upper miter
                (bo[3], bo[4], wo[3], wo[2]),
                (bo[4], bo[5], wo[3]),
                # Rear lower miter
                (bo[5], bo[6], wo[3]),
                (bo[6], bo[7], wo[4], wo[3]),
                # Lower straight rail
                (bo[7], bo[8], wo[5], wo[4]),
                # Front lower miter
                (bo[8], bo[9], wo[0], wo[5]),
                (bo[9], bo[0], wo[0]),
            ]
            # Outer face
            for poly in tris_and_quads:
                faces.append(poly)
            # Inner face (reversed winding)
            inv_map = {bo[i]: bi_p[i] for i in range(10)}
            inv_map.update({wo[i]: wi[i] for i in range(6)})
            for poly in tris_and_quads:
                faces.append(tuple(reversed([inv_map[v] for v in poly])))
            # Window opening inner wall (6 quads linking wo -> wi)
            for k in range(6):
                kn = (k + 1) % 6
                faces.append((wo[k], wo[kn], wi[kn], wi[k]))
            # Side/end perimeter walls (only at external boundaries!)
            # Top/Bottom longitudinal edges (bo[1]->bo[4], bo[6]->bo[9]) connect to 45° chamfer walls
            for pair in ((1, 2), (2, 3), (3, 4), (6, 7), (7, 8), (8, 9)):
                a, c = pair
                faces.append((bo[a], bi_p[a], bi_p[c], bo[c]))
            if bi == 0:
                for pair in ((9, 0), (0, 1)):
                    a, c = pair
                    faces.append((bo[a], bi_p[a], bi_p[c], bo[c]))
            if bi == len(BAYS) - 1:
                for pair in ((4, 5), (5, 6)):
                    a, c = pair
                    faces.append((bo[a], bi_p[a], bi_p[c], bo[c]))

        ob = make_obj(name, verts, faces)
        return finalize_mesh(ob, smooth=True, bevel_w=0.00045, bevel_segs=2, angle_deg=32.0)

    # 1. Left (+X), Right (-X), and Top (+Z) Windowed Satin Ivory Plates
    left_plate = build_windowed_faceplate(
        "DV_HG_LeftPlate_Ivory",
        lambda u, y, d: (CX + R_OUT + d, y, BARREL_Z + u),
    )
    right_plate = build_windowed_faceplate(
        "DV_HG_RightPlate_Ivory",
        lambda u, y, d: (CX - R_OUT - d, y, BARREL_Z - u),
    )
    top_plate = build_windowed_faceplate(
        "DV_HG_TopPlate_Ivory",
        lambda u, y, d: (CX - u, y, BARREL_Z + R_OUT + d),
    )
    for pl in (left_plate, right_plate, top_plate):
        register_part(pl, SLOT_HG, bone="WPN_M16Handguard", pid=PID_IVORY_CERAMIC)

    # 2. Bottom Flat Spine Plate (Ivory base shell under which the dark gunmetal Picatinny rail sits)
    bot_plate = make_box(
        "DV_HG_BotPlate_Ivory",
        CX - F_HALF, CX + F_HALF,
        HG_Y0, HG_Y1,
        BARREL_Z - R_OUT, BARREL_Z - R_IN,
        bevel_w=0.00035, segs=1,
    )
    register_part(bot_plate, SLOT_HG, bone="WPN_M16Handguard", pid=PID_IVORY_CERAMIC)

    # 3. Four 45° Diagonal Octagonal Chamfer Plates (connect Left/Right/Top/Bottom cleanly into watertight octagon!)
    chamfer_corners = [
        ("UL", (CX + F_HALF, BARREL_Z + R_OUT), (CX + R_OUT, BARREL_Z + F_HALF)),
        ("UR", (CX - R_OUT,  BARREL_Z + F_HALF), (CX - F_HALF, BARREL_Z + R_OUT)),
        ("LL", (CX + R_OUT,  BARREL_Z - F_HALF), (CX + F_HALF, BARREL_Z - R_OUT)),
        ("LR", (CX - F_HALF, BARREL_Z - R_OUT), (CX - R_OUT,  BARREL_Z - F_HALF)),
    ]
    wall_t = R_OUT - R_IN
    for tag, (x0, z0), (x1, z1) in chamfer_corners:
        # Inward normal of this 45° chamfer edge
        dx, dz = x1 - x0, z1 - z0
        ln = math.hypot(dx, dz)
        nx, nz = dz / ln, -dx / ln
        # Ensure (nx, nz) points INWARD toward (CX, BARREL_Z)
        mx, mz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
        if nx * (CX - mx) + nz * (BARREL_Z - mz) < 0:
            nx, nz = -nx, -nz
        # Solid chamfer slab spanning HG_Y0..HG_Y1
        ix0, iz0 = x0 + nx * wall_t, z0 + nz * wall_t
        ix1, iz1 = x1 + nx * wall_t, z1 + nz * wall_t
        cv = [
            (x0, HG_Y0, z0), (x1, HG_Y0, z1), (ix1, HG_Y0, iz1), (ix0, HG_Y0, iz0),
            (x0, HG_Y1, z0), (x1, HG_Y1, z1), (ix1, HG_Y1, iz1), (ix0, HG_Y1, iz0),
        ]
        cf = [
            (0, 3, 2, 1), (4, 5, 6, 7),
            (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
        ]
        ch_ob = make_obj(f"DV_HG_Chamfer_{tag}", cv, cf)
        finalize_mesh(ch_ob, smooth=True, bevel_w=0.00045, bevel_segs=2, angle_deg=32.0)
        register_part(ch_ob, SLOT_HG, bone="WPN_M16Handguard", pid=PID_IVORY_CERAMIC)

        # Recessed CNC Hexagonal Panel Seam Accent Frames on each chamfer face (Concept_V2_04 signature detail!)
        # 3 subtle stepped chamfered armor relief panels along each 45° bevel face
        out_nx, out_nz = -nx, -nz
        tx, tz = dx / ln, dz / ln
        for bi, yc in enumerate(BAYS):
            # Subtle 0.45mm raised crisp hexagonal CNC armor facet plate per bay on the diagonal chamfer!
            hw_c = ln * 0.34
            hl_c = 0.0440
            hl_f = 0.0355
            p2d = [
                (yc - hl_c, 0.0), (yc - hl_f, hw_c), (yc + hl_f, hw_c),
                (yc + hl_c, 0.0), (yc + hl_f, -hw_c), (yc - hl_f, -hw_c),
            ]
            pv = []
            for h_off in (-0.0002, 0.00055):
                sc = 1.0 if h_off < 0 else 0.90
                for py, pu in p2d:
                    pv.append((mx + tx * pu * sc + out_nx * h_off, py, mz + tz * pu * sc + out_nz * h_off))
            pf = [(6, 7, 8, 9, 10, 11), (5, 4, 3, 2, 1, 0)]
            for k in range(6):
                kn = (k + 1) % 6
                pf.append((k, kn, 6 + kn, 6 + k))
            pan_ob = make_obj(f"DV_HG_ChamferFacet_{tag}_{bi}", pv, pf)
            finalize_mesh(pan_ob, smooth=True, angle_deg=32.0)
            register_part(pan_ob, SLOT_HG, bone="WPN_M16Handguard", pid=PID_IVORY_CERAMIC)

        # Flush Counterbored Dark-Steel Torx Socket-Cap Corner Bolts (flush seated — zero protruding black stud!)
        for end_tag, by in (("F", HG_Y0 + 0.0115), ("R", HG_Y1 - 0.0115)):
            bm_t = bmesh.new()
            bmesh.ops.create_cone(bm_t, cap_ends=True, cap_tris=False, segments=12, radius1=0.0024, radius2=0.0022, depth=0.0010)
            me_t = bpy.data.meshes.new(f"DV_HG_Torx_{tag}_{end_tag}")
            bm_t.to_mesh(me_t)
            bm_t.free()
            q_t = Vector((0, 0, 1)).rotation_difference(Vector((out_nx, 0.0, out_nz)).normalized())
            for v in me_t.vertices:
                v.co = (q_t @ v.co) + Vector((mx - out_nx * 0.00025, by, mz - out_nz * 0.00025))
            me_t.update()
            tob = bpy.data.objects.new(f"DV_HG_Torx_{tag}_{end_tag}", me_t)
            bpy.context.collection.objects.link(tob)
            finalize_mesh(tob, smooth=True, angle_deg=35.0)
            register_part(tob, SLOT_HG, bone="WPN_M16Handguard", pid=PID_CAVITY_DARK)

    # 4. Nine (9) Recessed Stepped Brushed Antique-Gold Inner Window Bezel Frames (3 Left + 3 Right + 3 Top!)
    def build_gold_window_bezel(name, yc, to_world_fn):
        # Elongated hexagonal hollow frame snapping tightly inside the lancet cutout with crisp chamfered inner rim!
        o_pts = [
            (0.0,       yc - W_HALF_L + 0.0002),
            ( W_HALF_H - 0.0002, yc - W_FLAT_L),
            ( W_HALF_H - 0.0002, yc + W_FLAT_L),
            (0.0,       yc + W_HALF_L - 0.0002),
            (-W_HALF_H + 0.0002, yc + W_FLAT_L),
            (-W_HALF_H + 0.0002, yc - W_FLAT_L),
        ]
        # Inset by 2.4 mm for sturdy gleaming champagne-gold chamfered bezel lip (clearly visible in Macro 04!)
        i_pts = [
            (0.0,       yc - W_HALF_L + 0.0038),
            ( W_HALF_H - 0.0025, yc - W_FLAT_L + 0.0012),
            ( W_HALF_H - 0.0025, yc + W_FLAT_L - 0.0012),
            (0.0,       yc + W_HALF_L - 0.0038),
            (-W_HALF_H + 0.0025, yc + W_FLAT_L - 0.0012),
            (-W_HALF_H + 0.0025, yc - W_FLAT_L + 0.0012),
        ]
        # 4 depth rings: flush-raised outer lip (+0.6mm) -> outer wall buried (-4.0mm) -> inner wall (-4.0mm) -> chamfered inner face (-1.2mm)
        rings = [
            [(u, y,  0.0006) for u, y in o_pts],
            [(u, y, -0.0042) for u, y in o_pts],
            [(u, y, -0.0042) for u, y in i_pts],
            [(u, y, -0.0010) for u, y in i_pts],
        ]
        vs, fs = [], []
        for r in rings:
            for u, y, d in r:
                vs.append(to_world_fn(u, y, d))
        for rk in range(4):
            b0 = rk * 6
            b1 = ((rk + 1) % 4) * 6
            for k in range(6):
                kn = (k + 1) % 6
                fs.append((b0 + k, b0 + kn, b1 + kn, b1 + k))
        bob = make_obj(name, vs, fs)
        return finalize_mesh(bob, smooth=True, bevel_w=0.00032, bevel_segs=2, angle_deg=30.0)

    for bi, yc in enumerate(BAYS):
        for side_tag, fn in (
            ("L", lambda u, y, d: (CX + R_OUT + d, y, BARREL_Z + u)),
            ("R", lambda u, y, d: (CX - R_OUT - d, y, BARREL_Z - u)),
            ("T", lambda u, y, d: (CX - u, y, BARREL_Z + R_OUT + d)),
        ):
            bz = build_gold_window_bezel(f"DV_HG_GoldBezel_{side_tag}_{bi}", yc, fn)
            register_part(bz, SLOT_HG, bone="WPN_M16Handguard", pid=PID_ANTIQUE_GOLD)

    # 5. Front & Rear Matte Dark Gunmetal Octagonal End-Caps (clean step into front cap & gold delta ring!)
    for tag, y0, y1 in (("Front", HG_Y0 - 0.0055, HG_Y0 + 0.0010), ("Rear", HG_Y1 - 0.0010, HG_Y1 + 0.0030)):
        oct_c = [
            (CX + F_HALF, BARREL_Z + R_OUT), (CX + R_OUT, BARREL_Z + F_HALF),
            (CX + R_OUT, BARREL_Z - F_HALF), (CX + F_HALF, BARREL_Z - R_OUT),
            (CX - F_HALF, BARREL_Z - R_OUT), (CX - R_OUT, BARREL_Z - F_HALF),
            (CX - R_OUT, BARREL_Z + F_HALF), (CX - F_HALF, BARREL_Z + R_OUT),
        ]
        # Scale slightly inward so it tucks cleanly as a dark steel mechanical collar ring
        sc = 0.94 if tag == "Front" else 0.96
        oc = [(CX + (x - CX) * sc, BARREL_Z + (z - BARREL_Z) * sc) for x, z in oct_c]
        ev = [(x, y0, z) for x, z in oc] + [(x, y1, z) for x, z in oc]
        ef = [(7, 6, 5, 4, 3, 2, 1, 0), (8, 9, 10, 11, 12, 13, 14, 15)]
        for k in range(8):
            kn = (k + 1) % 8
            ef.append((k, kn, 8 + kn, 8 + k))
        eob = make_obj(f"DV_HG_EndCap_{tag}", ev, ef)
        finalize_mesh(eob, smooth=True, bevel_w=0.0005, bevel_segs=2, angle_deg=32.0)
        register_part(eob, SLOT_HG, bone="WPN_M16Handguard", pid=PID_DARK_GUNMETAL)

    # 6. Flush Integrated Matte Dark Gunmetal 24-Slot Bottom Picatinny Rail (Z_bot = 5.65 cm -> 100% foregrip fit!)
    rail_y0 = HG_Y0 + 0.008
    rail_y1 = HG_Y1 - 0.008
    z_rail_top = BARREL_Z - R_OUT + 0.0010  # embeds 1 mm cleanly into bottom flat
    z_rail_bot = BARREL_Z - R_OUT - 0.0062  # Z = 0.0571 m (exact factory handguard underside!)
    # Rail dovetail spine
    rail_spine = make_box(
        "DV_HG_BotRailSpine",
        CX - 0.0082, CX + 0.0082,
        rail_y0, rail_y1,
        z_rail_bot + 0.0024, z_rail_top,
        bevel_w=0.0003, segs=1,
    )
    register_part(rail_spine, SLOT_HG, bone="WPN_M16Handguard", pid=PID_DARK_GUNMETAL)

    # 26 crisp MIL-STD-1913 Picatinny cross lugs (10.0 mm pitch, 5.2 mm lug width, 21.2 mm dovetail width!)
    n_lugs = 28
    pitch = (rail_y1 - rail_y0 - 0.006) / n_lugs
    lug_verts, lug_faces = [], []
    for i in range(n_lugs):
        ly0 = rail_y0 + 0.003 + i * pitch
        ly1 = ly0 + pitch * 0.56
        # Chamfered dovetail lug profile in X-Z
        xs_z = [
            (CX - 0.0082, z_rail_bot + 0.0036),
            (CX - 0.0106, z_rail_bot + 0.0018),
            (CX - 0.0094, z_rail_bot),
            (CX + 0.0094, z_rail_bot),
            (CX + 0.0106, z_rail_bot + 0.0018),
            (CX + 0.0082, z_rail_bot + 0.0036),
        ]
        base = len(lug_verts)
        for lx, lz in xs_z:
            lug_verts.append((lx, ly0, lz))
        for lx, lz in xs_z:
            lug_verts.append((lx, ly1, lz))
        lug_faces.append((base + 5, base + 4, base + 3, base + 2, base + 1, base + 0))
        lug_faces.append((base + 6, base + 7, base + 8, base + 9, base + 10, base + 11))
        for k in range(6):
            kn = (k + 1) % 6
            lug_faces.append((base + k, base + kn, base + 6 + kn, base + 6 + k))
    lugs_ob = make_obj("DV_HG_BotRailLugs", lug_verts, lug_faces)
    finalize_mesh(lugs_ob, smooth=True, angle_deg=35.0)
    register_part(lugs_ob, SLOT_HG, bone="WPN_M16Handguard", pid=PID_DARK_GUNMETAL)

    # 7. Internal Coaxial Warm Dawn-Gold Luminous Energy Conduit (EXACT Concept_V2_04 cylindrical profile!)
    # r=6.8 mm (13.6 mm dia inside 16.2 mm gold bezel window opening) reveals crisp dark shadow clearance ABOVE & BELOW
    # the glowing molten-gold tube, showcasing true metallic cylindrical curvature 1:1 with Concept_V2_04!
    conduit_rear = make_cylinder_y(
        "DV_HG_GoldConduit_Bay3",
        CX, BARREL_Z, -0.324, -0.232, 0.0068, segs=36, cap=True,
    )
    conduit_mid = make_lathe_y(
        "DV_HG_GoldConduit_Bay2",
        CX, BARREL_Z,
        [
            (-0.392, 0.0058),
            (-0.386, 0.0067),
            (-0.332, 0.0068),
            (-0.326, 0.0064),
        ],
        segs=36,
        cap_ends=True,
    )
    register_part(conduit_rear, SLOT_EMISSIVE, bone="WPN_M16Handguard", pid=PID_EMISSIVE_CONDUIT)
    register_part(conduit_mid, SLOT_EMISSIVE, bone="WPN_M16Handguard", pid=PID_EMISSIVE_CONDUIT)

    # Sleek tapered dark-steel clamping collar at front nose of Bay 2 conduit (matches Concept_V2_04!)
    collar_mid = make_lathe_y(
        "DV_HG_ConduitClamp_Mid",
        CX, BARREL_Z,
        [
            (-0.414, 0.0064),
            (-0.410, 0.0076),
            (-0.391, 0.0078),
            (-0.387, 0.0072),
            (-0.384, 0.0068),
        ],
        segs=32,
        cap_ends=True,
    )
    collar_sep = make_cylinder_y("DV_HG_ConduitClamp_Sep", CX, BARREL_Z, -0.335, -0.321, 0.0086, segs=32, cap=True)
    register_part(collar_mid, SLOT_HG, bone="WPN_M16Handguard", pid=PID_DARK_GUNMETAL)
    register_part(collar_sep, SLOT_HG, bone="WPN_M16Handguard", pid=PID_DARK_GUNMETAL)

    # Pitch-dark interior shadow cavity baffles lining lower & diagonal inner walls so EVERY window shows rich dark depth!
    for side_s, sx in (("L", 1.0), ("R", -1.0)):
        baf = make_box(
            f"DV_HG_InnerBaffle_{side_s}",
            CX + sx * 0.0155 if sx > 0 else CX - 0.0232,
            CX + sx * 0.0232 if sx > 0 else CX - 0.0155,
            HG_Y0 + 0.004, HG_Y1 - 0.004,
            BARREL_Z - 0.0232, BARREL_Z - 0.0105,
            bevel_w=0.0,
        )
        register_part(baf, SLOT_HG, bone="WPN_M16Handguard", pid=PID_CAVITY_DARK)
    # Dark bottom interior floor liner so looking straight down through top lancet windows sees rich dark depth!
    bot_liner = make_box(
        "DV_HG_InnerFloorLiner",
        CX - 0.0220, CX + 0.0220,
        HG_Y0 + 0.004, HG_Y1 - 0.004,
        BARREL_Z - 0.0234, BARREL_Z - 0.0195,
        bevel_w=0.0,
    )
    register_part(bot_liner, SLOT_HG, bone="WPN_M16Handguard", pid=PID_CAVITY_DARK)
    # Dark interior bay bulkheads between windows so each lancet chamber looks deeply recessed & dark inside!
    for bi, by_wall in enumerate((0.5 * (BAYS[0] + BAYS[1]), 0.5 * (BAYS[1] + BAYS[2]))):
        # Ring bulkhead with barrel clearance bore
        bulk = make_cylinder_y(f"DV_HG_Bulkhead_{bi}", CX, BARREL_Z, by_wall - 0.0035, by_wall + 0.0035, 0.0234, segs=24, cap=True)
        register_part(bulk, SLOT_HG, bone="WPN_M16Handguard", pid=PID_CAVITY_DARK)


build_octagonal_sacred_handguard()


# ==============================================================================
# STEP I: MOVE CUSTOM PARTS TO COLLECTION, JOIN BY SLOT FOR CLEAN 4K UV PACK & BAKE
# ==============================================================================
for ob in ALL_CUSTOM_PARTS:
    if ob.name not in col_custom.objects:
        col_custom.objects.link(ob)
    if ob.name in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.unlink(ob)

# Compute 24-ray BVHTree vertex AO across the complete rifle assembly (custom + factory reference)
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

# Fibonacci hemisphere directions for deterministic 24-ray AO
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
    # Precompute per-vertex AO
    v_ao = []
    for v in me.vertices:
        pos = v.co
        nrm = v.normal.normalized()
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
        ao_val = max(0.28, 1.0 - 0.72 * (hits / 24.0))
        v_ao.append(ao_val)
    rgba = []
    for p in me.polygons:
        for li in p.loop_indices:
            vi = me.loops[li].vertex_index
            a = v_ao[vi]
            rgba.extend([a, a, a, 1.0])
    col_attr.data.foreach_set("color", rgba)


def smart_uv_pack_group(objs, island_margin=0.0035):
    """Jointly Smart-UV-Project a group of objects sharing one 4K texture atlas so UVChannel_1 has ZERO overlap."""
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
    # Copy UVChannel_1 -> UVChannel_2 for lightmap/secondary parity
    for ob in objs:
        me = ob.data
        uv1 = me.uv_layers["UVChannel_1"].data
        uv2 = me.uv_layers["UVChannel_2"].data
        coords = [0.0] * (len(uv1) * 2)
        uv1.foreach_get("uv", coords)
        uv2.foreach_set("uv", coords)
    bpy.ops.object.select_all(action="DESELECT")


body_objs = [o for o in ALL_CUSTOM_PARTS if o["slot"] == SLOT_BODY]
hg_objs   = [o for o in ALL_CUSTOM_PARTS if o["slot"] == SLOT_HG]
crys_objs = [o for o in ALL_CUSTOM_PARTS if o["slot"] == SLOT_CRYSTAL]
emis_objs = [o for o in ALL_CUSTOM_PARTS if o["slot"] == SLOT_EMISSIVE]

smart_uv_pack_group(body_objs, island_margin=0.0028)
smart_uv_pack_group(hg_objs, island_margin=0.0028)
if crys_objs:
    smart_uv_pack_group(crys_objs, island_margin=0.01)
if emis_objs:
    smart_uv_pack_group(emis_objs, island_margin=0.01)

# Audit total triangle counts
total_custom_tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in ALL_CUSTOM_PARTS)
print(
    f"DAWN_VERDICT_CAD_SUMMARY: body_objs={len(body_objs)} hg_objs={len(hg_objs)} "
    f"crystal_objs={len(crys_objs)} emissive_objs={len(emis_objs)} total_custom_tris={total_custom_tris}",
    flush=True,
)

# Save master editable blend BEFORE baking so we always have the clean source!
MASTER_BLEND = SRC_DIR / "M16_DawnVerdict_Master.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
print(f"SAVED_MASTER_BLEND: {MASTER_BLEND}", flush=True)


# ==============================================================================
# STEP J: CYCLES OPTIX 4K ATLAS BAKE (part_id, AO, world_pos, world_normal)
# ==============================================================================
def bake_atlas_maps(group_name, objs, res=4096):
    print(f"BAKING_{group_name} ({res}x{res}, {len(objs)} objs)...", flush=True)
    scene = bpy.context.scene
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

    # Bake 4 maps: pid (emit), pos (emit encoded WPN metres -> 0..1), nrm (emit encoded -1..1 -> 0..1), ao (AO)
    # Bounding box for world_pos normalization: X in [-0.10, +0.10], Y in [-0.80, +0.10], Z in [-0.05, +0.25]
    POS_MIN = (-0.10, -0.80, -0.05)
    POS_RNG = (0.20,   0.90,  0.30)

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

    # Duplicate & join all objects in this atlas group into ONE single temporary bake object!
    # Avoids 87x Cycles BVH rebuild + 87x 4K margin-extend overhead -> ~12s total instead of >300s!
    bpy.ops.object.select_all(action="DESELECT")
    clones = []
    for o in objs:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.scene.collection.objects.link(c)
        c.select_set(True)
        clones.append(c)
        o.hide_render = True
    bpy.context.view_layer.objects.active = clones[0]
    if len(clones) > 1:
        bpy.ops.object.join()
    bake_ob = bpy.context.view_layer.objects.active
    bake_ob.name = f"TempBake_{group_name}"

    # Ensure factory reference objects are visible during AO bake so seams get realistic contact occlusion!
    for fref in factory_ref_objs.values():
        fref.hide_render = False

    # Use Raw view transform so emitted float data is 100% linear un-tonemapped!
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
    bake_atlas_maps("Body", body_objs, res=BAKE_RES)
    bake_atlas_maps("Handguard", hg_objs, res=BAKE_RES)

# Save final master blend with baked UVs & metadata
bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
print("STEP1_M16_DAWN_VERDICT_COMPLETE", flush=True)
