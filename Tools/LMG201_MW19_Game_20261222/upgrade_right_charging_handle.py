"""Upgrade QJB-201 (`LMG201_Wave2_Master.blend` & `SK_LMG201_Cover10_Wave2.fbx`) Right Receiver Side — V2 Museum-Grade CNC Polish:
1. Deletes misplaced legacy `WPN_ChargingHandle` (315v) & `WPN_BoltCatch` (1818v) blocks floating behind cloth pouch.
2. Surgically opens & recesses the right-side Ejection Port (`Y_r6=[11.6,16.5] cm`, `Z_r6=[2.40,3.92] cm`) with a
   razor-crisp flat-beveled CNC bezel, deep matte chamber cavity, chamber breech barrel extension & feed ramp,
   angled rear brass deflector lug, and dust-cover hinge pin (`WPN_root`).
3. Builds a genuine CNC machined bare-steel reciprocating Bolt Carrier (`WPN_bolt`, previously 0 verts!) seated
   inside the open ejection port: crisp CNC-chamfered steel body, recessed cam-pin track + cam boss, beveled
   extractor claw + pivot pin, and twin horizontal lightening flutes.
4. Surgically carves an unbroken 130 mm right-side Charging Track (`Y_r6=[6.6,20.1] cm`, `Z_r6=[0.80,2.04] cm` —
   100% seated ON the solid forward receiver wall `Z >= 0.76 cm` with ZERO bottom overhang!), removing rear rib
   obstructions (`x_min=2.45`), with deep jet-black channel, continuous internal bright steel guide rod (Ø4.2mm),
   chamfered upper/lower CNC guide rails, rear buffer block, and 5 recessed hex-socket mounting bolts (`WPN_root`).
5. Builds the precision CNC 2-part folding charging handle AT EXACT TRUE REST POSITION (`L_ref` identity in UE!):
     - `WPN_ChargingHandle`: steel internal guide shoe + chamfered gunmetal external shuttle + twin beveled CNC
       clevis ears centered on exact hinge `hinge_r6 = (+3.55, +18.40, +1.42) cm` + bright stainless vertical
       hinge pin + top/bottom retaining E-clips + front dust wiper.
     - `WPN_BoltCatch`: forged CNC folding lever arm hinged cleanly between the clevis ears, sweeping rearward
       flush outside the `+3.20 cm` rail (`X_r6=[3.36,4.62] cm`) with a recessed oval weight-relief pocket and a
       bold ergonomic rear finger-hook knob (`Y_r6=[14.1,16.1] cm`, protruding `15 mm` proud of the wall!) with
       6 razor-crisp vertical CNC anti-slip serration ribs on BOTH inner finger-hook & outer thumb faces!
6. Crisp zero-pillow CNC shading (flat-shaded 45° CNC chamfers on machined blocks; smooth cylinder barrels with
   flat end caps -> zero pillow artifacts in Blender AND UE 5.8 FBX!), preserves exact 17 material slots & 190
   armature bones (191 in UE), exports `SK_LMG201_Cover10_Wave2.fbx`, and renders 2-panel studio QA closeups!
"""
import bpy, bmesh, math, shutil
from pathlib import Path
from mathutils import Vector, Matrix, Euler

GAME_R1 = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201_MW19_GMod_20261222\Game_R1")
MASTER_BLEND = GAME_R1 / "LMG201_Wave2_Master.blend"
BACKUP_BLEND = GAME_R1 / "LMG201_Wave2_Master_preHandle.blend"
OUT_FBX = GAME_R1 / "SK_LMG201_Cover10_Wave2.fbx"
QA_OUT = Path(r"d:\FPS3D\FPSGAME\Work\LMG201_MW19_Game_20261222\QA_RightSide_Upgraded.png")
QA_OUT.parent.mkdir(parents=True, exist_ok=True)

# Exact uniform 4K PBR UV tiles verified inside T_LMG201_V3_Receiver_{BaseColor,Roughness,Metallic}_4K.png
UV_CAVITY   = (0.047, 0.266)  # Base=0.049, Rough=0.908, Met=0.203 (deep matte interior cavity)
UV_GUNMETAL = (0.203, 0.547)  # Base=0.173, Rough=0.525, Met=0.800 (anodized dark receiver alloy)
UV_DARK_STL = (0.703, 0.203)  # Base=0.223, Rough=0.405, Met=0.883 (clean uniform dark machined steel)
UV_STEEL    = (0.453, 0.891)  # Base=0.443, Rough=0.246, Met=0.963 (bright CNC bare steel bolt/pin/rod)

# Exact R6 cm hinge & knob constants (synced 1:1 with charge_rack.py!)
HINGE_R6 = Vector((3.55, 18.40, 1.42))  # (+X right, +Y fwd, +Z up) cm

if not BACKUP_BLEND.exists():
    shutil.copy2(MASTER_BLEND, BACKUP_BLEND)
    print(f"Backed up original blend to {BACKUP_BLEND}", flush=True)

bpy.ops.wm.open_mainfile(filepath=str(BACKUP_BLEND))

arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
main_o = next(o for o in bpy.data.objects if o.name == "SK_LMG201_Cover10")
me = main_o.data

M_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
M_mesh_to_wpn = M_wpn.inverted() @ main_o.matrix_world
M_wpn_to_mesh = M_mesh_to_wpn.inverted()

def r6_to_mesh(x_cm, y_cm, z_cm):
    return M_wpn_to_mesh @ Vector((-x_cm * 0.01, -y_cm * 0.01, z_cm * 0.01))

def mesh_to_r6(co):
    p = M_mesh_to_wpn @ co
    return Vector((-p.x * 100.0, -p.y * 100.0, p.z * 100.0))

O_mesh = r6_to_mesh(0.0, 0.0, 0.0)
Ex = r6_to_mesh(1.0, 0.0, 0.0) - O_mesh
Ey = r6_to_mesh(0.0, 1.0, 0.0) - O_mesh
Ez = r6_to_mesh(0.0, 0.0, 1.0) - O_mesh
M_r6_to_mesh = Matrix((
    (Ex.x, Ey.x, Ez.x, O_mesh.x),
    (Ex.y, Ey.y, Ez.y, O_mesh.y),
    (Ex.z, Ey.z, Ez.z, O_mesh.z),
    (0.0,  0.0,  0.0,  1.0),
))
assert M_r6_to_mesh.determinant() > 0.0

MAT_RECEIVER = next(i for i, m in enumerate(me.materials) if m and m.name == "M_LMG201_Receiver")
for vgn in ("WPN_root", "WPN_bolt", "WPN_ChargingHandle", "WPN_BoltCatch"):
    if vgn not in main_o.vertex_groups:
        main_o.vertex_groups.new(name=vgn)
VG_ROOT   = main_o.vertex_groups["WPN_root"].index
VG_BOLT   = main_o.vertex_groups["WPN_bolt"].index
VG_HANDLE = main_o.vertex_groups["WPN_ChargingHandle"].index
VG_LEVER  = main_o.vertex_groups["WPN_BoltCatch"].index

bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()
deform_layer = bm.verts.layers.deform.verify()
uv_layer = bm.loops.layers.uv.verify()

# ---------------------------------------------------------------------------
# 1. Delete misplaced legacy WPN_ChargingHandle & WPN_BoltCatch blocks
# ---------------------------------------------------------------------------
del_verts = [
    v for v in bm.verts
    if (VG_HANDLE in v[deform_layer] and v[deform_layer][VG_HANDLE] > 0.5)
    or (VG_LEVER in v[deform_layer] and v[deform_layer][VG_LEVER] > 0.5)
]
bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()
print(f"Deleted {len(del_verts)} misplaced legacy charging handle verts", flush=True)

# ---------------------------------------------------------------------------
# 2. Surgically open sealed right-wall faces behind Ejection Port & Track Slot
# ---------------------------------------------------------------------------
def open_right_wall_window(y0, y1, z0, z1, x_min=2.40):
    cand_faces = []
    for f in bm.faces:
        if f.material_index != MAT_RECEIVER:
            continue
        if not all(VG_ROOT in v[deform_layer] and v[deform_layer][VG_ROOT] > 0.5 for v in f.verts):
            continue
        pts = [mesh_to_r6(v.co) for v in f.verts]
        xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
        if max(xs) < x_min:
            continue
        if max(ys) < y0 - 0.1 or min(ys) > y1 + 0.1 or max(zs) < z0 - 0.1 or min(zs) > z1 + 0.1:
            continue
        if min(xs) >= x_min - 0.50:
            cand_faces.append(f)

    if not cand_faces:
        return 0

    def get_geom(faces):
        es = set(); vs = set()
        for f in faces:
            if not f.is_valid:
                continue
            for e in f.edges:
                es.add(e)
            for v in f.verts:
                vs.add(v)
        return list(faces) + list(es) + list(vs)

    planes = [
        (r6_to_mesh(3.0, y0, 2.0), Ey.normalized()),
        (r6_to_mesh(3.0, y1, 2.0), Ey.normalized()),
        (r6_to_mesh(3.0, 14.0, z0), Ez.normalized()),
        (r6_to_mesh(3.0, 14.0, z1), Ez.normalized()),
    ]
    cur_faces = set(cand_faces)
    for pt, no in planes:
        geom = get_geom([f for f in cur_faces if f.is_valid])
        if not geom:
            break
        res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=pt, plane_no=no, use_snap_center=False)
        for g in res["geom"]:
            if isinstance(g, bmesh.types.BMFace):
                cur_faces.add(g)

    to_del = []
    for f in cur_faces:
        if not f.is_valid:
            continue
        c = mesh_to_r6(f.calc_center_median())
        if c.x >= x_min and (y0 + 0.02) < c.y < (y1 - 0.02) and (z0 + 0.02) < c.z < (z1 - 0.02):
            to_del.append(f)
    bmesh.ops.delete(bm, geom=to_del, context="FACES")
    return len(to_del)

n_ej = open_right_wall_window(11.65, 16.45, 2.48, 3.86, x_min=2.45)
n_tr = open_right_wall_window(6.85,  19.65, 1.06, 1.78, x_min=2.25)
print(f"Surgically opened right-wall windows: ejection_port={n_ej}, charging_track={n_tr}", flush=True)

# ---------------------------------------------------------------------------
# 3. Crisp Zero-Pillow CNC Primitive Helpers (flat-shaded 45° chamfers, smooth cyl sides!)
# ---------------------------------------------------------------------------
def _assign_attrs(verts, faces, vg_idx, uv_center, uv_span=0.004, smooth_fn=None):
    for v in verts:
        v[deform_layer].clear()
        v[deform_layer][vg_idx] = 1.0
    u0, v0 = uv_center
    for f in faces:
        f.material_index = MAT_RECEIVER
        f.smooth = bool(smooth_fn(f)) if smooth_fn is not None else False
        n = f.normal
        an = (abs(n.x), abs(n.y), abs(n.z))
        for lp in f.loops:
            p = mesh_to_r6(lp.vert.co)
            if an[0] >= an[1] and an[0] >= an[2]:
                s, t = p.y, p.z
            elif an[1] >= an[0] and an[1] >= an[2]:
                s, t = p.x, p.z
            else:
                s, t = p.x, p.y
            lp[uv_layer].uv = (u0 + (math.sin(s * 0.5) * 0.5) * uv_span,
                               v0 + (math.sin(t * 0.5) * 0.5) * uv_span)

def add_box(x0, x1, y0, y1, z0, z1, vg_idx, uv_c, chamfer_cm=0.0):
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = (x1 - x0), (y1 - y0), (z1 - z0)
    M_loc = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    tb = bmesh.new()
    bmesh.ops.create_cube(tb, size=1.0, matrix=M_loc)
    if chamfer_cm > 1e-4:
        # 1-segment 45 deg CNC chamfer + flat face normals -> razor-crisp metallic highlights, ZERO pillow shading!
        bmesh.ops.bevel(tb, geom=list(tb.edges), offset=chamfer_cm, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(tb, faces=list(tb.faces))
    bmesh.ops.transform(tb, matrix=M_r6_to_mesh, verts=list(tb.verts))
    vmap = {tv.index: bm.verts.new(tv.co) for tv in tb.verts}
    new_vs = list(vmap.values())
    new_fs = []
    for tf in tb.faces:
        try:
            new_fs.append(bm.faces.new([vmap[tv.index] for tv in tf.verts]))
        except ValueError:
            pass
    tb.free()
    _assign_attrs(new_vs, new_fs, vg_idx, uv_c, smooth_fn=None)
    return new_vs, new_fs

def add_cyl(p0_r6, p1_r6, radius_cm, vg_idx, uv_c, segs=24, chamfer_cm=0.0, cap_ends=True):
    p0 = Vector(p0_r6); p1 = Vector(p1_r6)
    dv = p1 - p0; length = dv.length; ax_r6 = dv.normalized()
    mid = 0.5 * (p0 + p1)
    q = Vector((0.0, 0.0, 1.0)).rotation_difference(ax_r6)
    M_loc = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    tb = bmesh.new()
    bmesh.ops.create_cone(
        tb, cap_ends=cap_ends, cap_tris=False, segments=segs,
        radius1=radius_cm, radius2=radius_cm, depth=length, matrix=M_loc,
    )
    if chamfer_cm > 1e-4 and cap_ends:
        cap_edges = [e for e in tb.edges if len(e.link_faces) == 2 and any(len(f.verts) > 4 for f in e.link_faces)]
        if cap_edges:
            bmesh.ops.bevel(tb, geom=cap_edges, offset=chamfer_cm, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(tb, faces=list(tb.faces))
    # Smooth ONLY barrel side quads (normals perpendicular to cylinder axis); keep caps & chamfers crisp flat!
    ax_mesh = (M_r6_to_mesh.to_3x3() @ ax_r6).normalized()
    bmesh.ops.transform(tb, matrix=M_r6_to_mesh, verts=list(tb.verts))
    vmap = {tv.index: bm.verts.new(tv.co) for tv in tb.verts}
    new_vs = list(vmap.values())
    new_fs = []
    for tf in tb.faces:
        try:
            nf = bm.faces.new([vmap[tv.index] for tv in tf.verts])
            new_fs.append(nf)
        except ValueError:
            pass
    tb.free()
    bm.normal_update()
    _assign_attrs(new_vs, new_fs, vg_idx, uv_c, smooth_fn=lambda f: len(f.verts) == 4 and abs(f.normal.dot(ax_mesh)) < 0.25)
    return new_vs, new_fs

def add_extruded_poly_z(pts_xy, z0, z1, vg_idx, uv_c, chamfer_cm=0.0):
    tb = bmesh.new()
    bot_vs = [tb.verts.new((x, y, z0)) for x, y in pts_xy]
    top_vs = [tb.verts.new((x, y, z1)) for x, y in pts_xy]
    tb.faces.new(list(reversed(bot_vs)))
    tb.faces.new(top_vs)
    n = len(pts_xy)
    for i in range(n):
        j = (i + 1) % n
        tb.faces.new([bot_vs[i], bot_vs[j], top_vs[j], top_vs[i]])
    bmesh.ops.recalc_face_normals(tb, faces=list(tb.faces))
    if chamfer_cm > 1e-4:
        bmesh.ops.bevel(tb, geom=list(tb.edges), offset=chamfer_cm, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(tb, faces=list(tb.faces))
    bmesh.ops.transform(tb, matrix=M_r6_to_mesh, verts=list(tb.verts))
    vmap = {tv.index: bm.verts.new(tv.co) for tv in tb.verts}
    new_vs = list(vmap.values())
    new_fs = []
    for tf in tb.faces:
        try:
            new_fs.append(bm.faces.new([vmap[tv.index] for tv in tf.verts]))
        except ValueError:
            pass
    tb.free()
    _assign_attrs(new_vs, new_fs, vg_idx, uv_c, smooth_fn=None)
    return new_vs, new_fs

# ---------------------------------------------------------------------------
# 4. EJECTION PORT + DARK CHAMBER CAVITY + CHAMBER BREECH + BRASS DEFLECTOR (WPN_root)
#    Z=[2.26, 4.08], Y=[11.35, 16.82] — crisp 2.2 mm receiver bridge above charging track!
# ---------------------------------------------------------------------------
# Deep jet-black interior chamber cavity (backplate at X=1.12 so recessed steel WPN_bolt X<=2.06 NEVER pokes rear wall X=2.17!)
add_box(1.05, 1.22, 11.40, 16.70, 2.34, 4.00, VG_ROOT, UV_CAVITY)    # backplate
add_box(1.18, 2.94, 11.40, 16.70, 3.86, 4.04, VG_ROOT, UV_CAVITY)    # ceiling
add_box(1.18, 2.94, 11.40, 16.70, 2.30, 2.48, VG_ROOT, UV_CAVITY)    # floor
add_box(1.18, 2.94, 11.40, 11.66, 2.34, 4.00, VG_ROOT, UV_CAVITY)    # rear wall
add_box(1.18, 2.94, 16.44, 16.70, 2.34, 4.00, VG_ROOT, UV_CAVITY)    # front wall

# Internal Chamber Breech Barrel Extension & Locking Star Recess (visible when bolt retracts, max X=1.92 < bolt 1.98!)
add_cyl((1.44, 15.60, 3.17), (1.44, 16.52, 3.17), 0.48, VG_ROOT, UV_DARK_STL, segs=20, chamfer_cm=0.04)
add_cyl((1.44, 15.54, 3.17), (1.44, 15.68, 3.17), 0.26, VG_ROOT, UV_CAVITY, segs=16)  # 5.8mm chamber bore!
# Internal feed tray guide rails inside chamber
add_box(1.22, 2.15, 11.66, 16.44, 3.68, 3.84, VG_ROOT, UV_DARK_STL, chamfer_cm=0.02)
add_box(1.22, 2.15, 11.66, 16.44, 2.48, 2.64, VG_ROOT, UV_DARK_STL, chamfer_cm=0.02)

# Razor-crisp flat-beveled exterior CNC ejection port frame (flush on X=2.90 wall)
add_box(2.74, 3.04, 11.35, 16.82, 3.86, 4.10, VG_ROOT, UV_GUNMETAL, chamfer_cm=0.045)  # upper lip
add_box(2.74, 3.04, 11.35, 16.82, 2.24, 2.48, VG_ROOT, UV_GUNMETAL, chamfer_cm=0.045)  # lower lip
add_box(2.74, 3.04, 16.44, 16.82, 2.42, 3.92, VG_ROOT, UV_GUNMETAL, chamfer_cm=0.045)  # front jamb
add_box(2.74, 3.04, 11.35, 11.66, 2.42, 3.92, VG_ROOT, UV_GUNMETAL, chamfer_cm=0.045)  # rear jamb

# Angled Rear Brass Deflector Lug (crisp faceted tactical CNC block aft of ejection port)
deflector_xy = [(2.86, 10.65), (3.46, 10.98), (3.48, 11.44), (3.02, 11.58), (2.86, 11.58)]
add_extruded_poly_z(deflector_xy, 2.46, 3.88, VG_ROOT, UV_DARK_STL, chamfer_cm=0.055)

# Dust-cover hinge tube & stainless hinge rod along lower port lip
add_cyl((3.04, 11.55, 2.28), (3.04, 16.65, 2.28), 0.11, VG_ROOT, UV_DARK_STL, segs=18, chamfer_cm=0.02)
add_cyl((3.04, 11.42, 2.28), (3.04, 16.78, 2.28), 0.05, VG_ROOT, UV_STEEL, segs=12)

# ---------------------------------------------------------------------------
# 5. RECIPROCATING CNC BARE-STEEL BOLT CARRIER (`WPN_bolt`)
#    Recessed strictly inside X <= 2.06 cm (< 2.17 cm rear receiver wall!) so retracting -10.2 cm
#    NEVER pokes through the narrower rear receiver wall!
# ---------------------------------------------------------------------------
add_box(1.30, 1.98, 11.72, 16.40, 2.54, 3.80, VG_BOLT, UV_STEEL, chamfer_cm=0.045)     # bare machined steel carrier
add_box(1.34, 1.90, 11.80, 16.32, 3.66, 3.84, VG_BOLT, UV_STEEL, chamfer_cm=0.02)      # upper locking step
# Front bolt head + beveled extractor claw + pivot pin
add_box(1.34, 2.04, 15.18, 16.38, 2.76, 3.58, VG_BOLT, UV_DARK_STL, chamfer_cm=0.03)
add_box(1.86, 2.06, 15.48, 16.30, 2.96, 3.38, VG_BOLT, UV_STEEL, chamfer_cm=0.02)
add_cyl((1.96, 15.66, 3.17), (2.07, 15.66, 3.17), 0.09, VG_BOLT, UV_DARK_STL, segs=16, chamfer_cm=0.015)
# Recessed dark cam-pin track + steel cam boss + twin horizontal lightening flutes
add_box(1.90, 2.00, 13.70, 14.95, 3.00, 3.34, VG_BOLT, UV_CAVITY, chamfer_cm=0.015)
add_cyl((1.88, 14.32, 3.17), (2.04, 14.32, 3.17), 0.12, VG_BOLT, UV_STEEL, segs=18, chamfer_cm=0.015)
add_box(1.92, 2.00, 12.00, 13.45, 3.34, 3.58, VG_BOLT, UV_DARK_STL, chamfer_cm=0.015)
add_box(1.92, 2.00, 12.00, 13.45, 2.76, 3.00, VG_BOLT, UV_DARK_STL, chamfer_cm=0.015)

# ---------------------------------------------------------------------------
# 6. UNBROKEN 130 MM RECESSED RIGHT-SIDE CHARGING TRACK + GUIDE ROD (WPN_root)
#    Z=[0.78, 2.06] -> sits 100% ON the solid forward receiver wall (Z >= 0.76cm, ZERO overhang!)
# ---------------------------------------------------------------------------
hx, hy, hz = HINGE_R6.x, HINGE_R6.y, HINGE_R6.z  # (3.55, 18.40, 1.42)

# Unbroken jet-black recessed slot channel (sits cleanly ahead of cut rear ribs at X=2.25..2.38!)
add_box(2.22, 2.40, 6.72, 19.95, 0.90, 1.94, VG_ROOT, UV_CAVITY)    # unbroken dark slot floor
add_box(2.34, 3.20, 6.72, 19.95, 1.72, 1.90, VG_ROOT, UV_CAVITY)    # upper slot ceiling
add_box(2.34, 3.20, 6.72, 19.95, 0.94, 1.12, VG_ROOT, UV_CAVITY)    # lower slot floor
add_box(2.34, 3.20, 6.65, 7.05,  0.96, 1.88, VG_ROOT, UV_CAVITY)    # rear slot wall
add_box(2.34, 3.20, 19.65, 20.02, 0.96, 1.88, VG_ROOT, UV_CAVITY)   # front slot wall

# Continuous Bright Machined Steel Guide Rod inside the open dark slot!
add_cyl((2.62, 7.00, hz), (2.62, 19.70, hz), 0.19, VG_ROOT, UV_STEEL, segs=24)

# Crisp Chamfered Upper & Lower CNC Steel Guide Rails + Front/Rear Stop Blocks
add_box(2.86, 3.22, 6.45, 20.26, 1.74, 2.06, VG_ROOT, UV_DARK_STL, chamfer_cm=0.05)   # upper guide rail
add_box(2.86, 3.22, 6.45, 20.26, 0.78, 1.10, VG_ROOT, UV_DARK_STL, chamfer_cm=0.05)   # lower guide rail
add_box(2.86, 3.24, 6.45, 7.06,  0.80, 2.04, VG_ROOT, UV_GUNMETAL, chamfer_cm=0.05)   # rear buffer stop
add_box(2.86, 3.24, 19.62, 20.26, 0.80, 2.04, VG_ROOT, UV_GUNMETAL, chamfer_cm=0.05)  # front detent stop

# 5 Recessed CNC Hex Socket Mounting Bolts along upper & lower guide rail flanges
for by in (7.38, 13.30, 19.30):
    add_cyl((3.14, by, 1.90), (3.26, by, 1.90), 0.13, VG_ROOT, UV_STEEL, segs=16, chamfer_cm=0.02)
    add_cyl((3.24, by, 1.90), (3.28, by, 1.90), 0.065, VG_ROOT, UV_CAVITY, segs=6)
for by in (7.38, 19.30):
    add_cyl((3.14, by, 0.94), (3.26, by, 0.94), 0.13, VG_ROOT, UV_STEEL, segs=16, chamfer_cm=0.02)
    add_cyl((3.24, by, 0.94), (3.28, by, 0.94), 0.065, VG_ROOT, UV_CAVITY, segs=6)

# ---------------------------------------------------------------------------
# 7. CHARGING CARRIER SHUTTLE + TWIN CLEVIS EARS + STAINLESS PIN (`WPN_ChargingHandle`)
# ---------------------------------------------------------------------------
add_box(2.46, 3.24, 17.05, 19.45, 1.14, 1.70, VG_HANDLE, UV_DARK_STL, chamfer_cm=0.03)  # internal steel guide shoe
add_box(3.18, 3.60, 16.90, 19.48, 0.96, 1.88, VG_HANDLE, UV_GUNMETAL, chamfer_cm=0.055) # external CNC shuttle block
wiper_xy = [(3.18, 19.42), (3.56, 19.42), (3.44, 19.80), (3.18, 19.80)]
add_extruded_poly_z(wiper_xy, 1.04, 1.80, VG_HANDLE, UV_DARK_STL, chamfer_cm=0.04)      # tapered dust wiper nose

# Twin Crisp Beveled CNC Clevis Ears centered at (hx=3.55, hy=18.40, hz=1.42)
ear_xy = [(3.20, hy - 0.56), (hx + 0.34, hy - 0.44), (hx + 0.44, hy), (hx + 0.34, hy + 0.44), (3.20, hy + 0.56)]
add_extruded_poly_z(ear_xy, hz + 0.25, hz + 0.54, VG_HANDLE, UV_DARK_STL, chamfer_cm=0.045)
add_extruded_poly_z(ear_xy, hz - 0.54, hz - 0.25, VG_HANDLE, UV_DARK_STL, chamfer_cm=0.045)

# Vertical Stainless Pivot Pin (Ø3.8mm) + Top/Bottom Retaining E-Clip Collars
add_cyl((hx, hy, hz - 0.60), (hx, hy, hz + 0.60), 0.19, VG_HANDLE, UV_STEEL, segs=24, chamfer_cm=0.025)
add_cyl((hx, hy, hz + 0.54), (hx, hy, hz + 0.62), 0.25, VG_HANDLE, UV_DARK_STL, segs=24, chamfer_cm=0.015)
add_cyl((hx, hy, hz - 0.62), (hx, hy, hz - 0.54), 0.25, VG_HANDLE, UV_DARK_STL, segs=24, chamfer_cm=0.015)
add_box(3.18, 3.44, 16.55, 16.98, 1.16, 1.68, VG_HANDLE, UV_DARK_STL, chamfer_cm=0.03)  # rear detent tab

# ---------------------------------------------------------------------------
# 8. FORGED CNC FOLDING CHARGING LEVER + 6-GROOVE SERRATED FINGER KNOB (`WPN_BoltCatch`)
# ---------------------------------------------------------------------------
# Central barrel knuckle fitting snugly between upper/lower clevis ears
add_cyl((hx, hy, hz - 0.23), (hx, hy, hz + 0.23), 0.36, VG_LEVER, UV_DARK_STL, segs=24, chamfer_cm=0.03)

# Forged tapered CNC folding arm sweeping rearward flush outside the +3.22cm rail
arm_xy = [(3.38, hy + 0.14), (3.92, hy + 0.08), (4.06, 16.05), (3.40, 16.05)]
add_extruded_poly_z(arm_xy, hz - 0.34, hz + 0.34, VG_LEVER, UV_GUNMETAL, chamfer_cm=0.06)
# Recessed CNC weight-reduction pocket on outer arm flank
add_box(3.96, 4.08, 16.35, 17.75, hz - 0.16, hz + 0.16, VG_LEVER, UV_CAVITY, chamfer_cm=0.02)

# Flared Ergonomic Rear Finger-Hook Knob (15 mm proud of receiver wall!)
knob_xy = [
    (3.38, 16.18),
    (4.08, 16.18),
    (4.46, 15.80),
    (4.56, 14.32),
    (4.28, 14.08),
    (3.42, 14.16),
    (3.36, 15.65),
]
add_extruded_poly_z(knob_xy, hz - 0.50, hz + 0.50, VG_LEVER, UV_DARK_STL, chamfer_cm=0.065)
# Top & bottom flared ergonomic finger-retention lips
lip_xy = [(3.48, 14.12), (4.54, 14.22), (4.62, 14.68), (3.44, 14.62)]
add_extruded_poly_z(lip_xy, hz + 0.36, hz + 0.54, VG_LEVER, UV_GUNMETAL, chamfer_cm=0.035)
add_extruded_poly_z(lip_xy, hz - 0.54, hz - 0.36, VG_LEVER, UV_GUNMETAL, chamfer_cm=0.035)

# 6 Crisp Vertical CNC Anti-Slip Serration Ribs on BOTH outer thumb face & inner finger-hook face!
for i in range(6):
    sy = 14.42 + i * 0.24
    add_box(4.46, 4.62, sy - 0.06, sy + 0.06, hz - 0.39, hz + 0.39, VG_LEVER, UV_STEEL, chamfer_cm=0.018)
    add_box(3.28, 3.42, sy - 0.06, sy + 0.06, hz - 0.37, hz + 0.37, VG_LEVER, UV_STEEL, chamfer_cm=0.018)

# ---------------------------------------------------------------------------
# 9. Commit mesh, verify integrity, save Master blend & export Wave 2 FBX!
# ---------------------------------------------------------------------------
bm.normal_update()
bm.to_mesh(me)
bm.free()
me.update()

def check_vg(name):
    idx = main_o.vertex_groups[name].index
    pts = [mesh_to_r6(v.co) for v in me.vertices if any(g.group == idx and g.weight > 0.5 for g in v.groups)]
    xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
    print(f"CHECK {name:20s}: verts={len(pts):5d} r6_X=[{min(xs):+.2f},{max(xs):+.2f}] Y=[{min(ys):+.2f},{max(ys):+.2f}] Z=[{min(zs):+.2f},{max(zs):+.2f}]", flush=True)

check_vg("WPN_bolt")
check_vg("WPN_ChargingHandle")
check_vg("WPN_BoltCatch")
print(f"FINAL MESH: verts={len(me.vertices)} polys={len(me.polygons)} mat_slots={len(me.materials)} bones={len(arm.data.bones)}", flush=True)
assert len(me.materials) == 17
assert len(arm.data.bones) == 190

bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
print(f"Saved upgraded {MASTER_BLEND}", flush=True)

bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True); main_o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.fbx(
    filepath=str(OUT_FBX),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    use_mesh_modifiers=False,
    add_leaf_bones=False,
    mesh_smooth_type="FACE",
    bake_anim=False,
    armature_nodetype="NULL",
    primary_bone_axis="Y",
    secondary_bone_axis="X",
    axis_forward="-Z",
    axis_up="Y",
    path_mode="AUTO",
)
print(f"Exported {OUT_FBX} ({OUT_FBX.stat().st_size // 1024} KB)", flush=True)

# ---------------------------------------------------------------------------
# 10. Studio Render Verification (realistic exposure showing dark gunmetal vs bright steel!)
# ---------------------------------------------------------------------------
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 1600
scene.render.resolution_y = 750
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"

if not scene.world:
    scene.world = bpy.data.worlds.new("QA_World")
bg = scene.world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.025, 0.03, 0.038, 1.0)
    bg.inputs[1].default_value = 0.35

def w_pos(x_cm, y_cm, z_cm):
    return M_wpn @ Vector((-x_cm * 0.01, -y_cm * 0.01, z_cm * 0.01))

for nm, pos_r6, energy, sz in [
    ("Key",  (30.0, 26.0, 20.0), 4.8, 0.28),
    ("Fill", (28.0, -4.0,  7.0), 2.0, 0.38),
    ("Rim",  (14.0, 12.0, -14.0), 1.6, 0.30),
]:
    ld = bpy.data.lights.new(nm, type="AREA")
    ld.energy = energy; ld.size = sz
    lo = bpy.data.objects.new(nm, ld)
    scene.collection.objects.link(lo)
    lo.location = w_pos(*pos_r6)
    lo.rotation_euler = (w_pos(3.2, 13.5, 2.2) - lo.location).to_track_quat("-Z", "Y").to_euler()

cam_d = bpy.data.cameras.new("QA_Cam"); cam_d.lens = 68.0
cam_o = bpy.data.objects.new("QA_Cam", cam_d)
scene.collection.objects.link(cam_o); scene.camera = cam_o

def aim_cam(eye_r6, tgt_r6):
    cam_o.location = w_pos(*eye_r6)
    cam_o.rotation_euler = (w_pos(*tgt_r6) - cam_o.location).to_track_quat("-Z", "Y").to_euler()

aim_cam((23.0, 8.0, 5.2), (2.8, 14.3, 2.2))
scene.render.filepath = str(QA_OUT.with_name("QA_RightSide_p1_folded.png"))
bpy.ops.render.render(write_still=True)

# Pose: 82 deg unfolded + pulled back -9.6 cm (shows breech barrel extension + open dark track + unfolded 6-rib knob!)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")
def set_bone_wpn_delta(bname, M_r6_delta):
    pb = arm.pose.bones[bname]; b = arm.data.bones[bname]
    S = Matrix.Diagonal((-0.01, -0.01, 0.01, 1.0))
    D_wpn = S @ M_r6_delta @ S.inverted()
    B_rest = arm.data.bones["WPN_root"].matrix_local.inverted() @ b.matrix_local
    pb.matrix_basis = B_rest.inverted() @ D_wpn @ B_rest

stroke = -9.6
M_slide = Matrix.Translation((0.0, stroke, 0.0))
R_un = Euler((0.0, 0.0, math.radians(82.0)), "XYZ").to_matrix().to_4x4()
M_lev = Matrix.Translation((0.0, stroke, 0.0)) @ Matrix.Translation(HINGE_R6) @ R_un @ Matrix.Translation(-HINGE_R6)
set_bone_wpn_delta("WPN_bolt", M_slide)
set_bone_wpn_delta("WPN_ChargingHandle", M_slide)
set_bone_wpn_delta("WPN_BoltCatch", M_lev)
bpy.context.view_layer.update()

aim_cam((24.5, 5.0, 5.8), (3.2, 12.2, 2.2))
scene.render.filepath = str(QA_OUT.with_name("QA_RightSide_p2_unfolded.png"))
bpy.ops.render.render(write_still=True)
print("BLENDER_RIGHT_HANDLE_V2_OK", flush=True)
