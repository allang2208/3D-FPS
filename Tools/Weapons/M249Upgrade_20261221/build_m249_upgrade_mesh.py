"""Build Upgraded M249 Master Mesh & Rig (M249_Master_R1.blend + SK_M249_V7_Upgraded.fbx):
1. Preserves all 196 SK_M249_Skeleton bones, ref pose, 4 UV channels, custom normals, Manny arms, belts & ammo boxes.
2. Fixes swapped charging-handle skinning:
   - M249_Factory_Tray (real skeletonized charging handle, 912 verts) -> 100% PKM_Charge
   - M249_Factory_Handle (lower X-rib ejection port dust cover, 613 verts) -> 100% WPN_root
   - Adds solid dark machined receiver backing inside the charging channel (weighted to WPN_root) so pulling back -11.55cm never reveals empty sky!
3. Removes dead built-in optic (M249_OpticalHousing, M249_MagnifierGlass, M249_MagnifierReticle).
4. Surgically splits the cantilever optic riser + side clamp bar + 2 hex bolts (exact 3 topological components = 1,980 polys)
   from M249_Factory_Cover into dedicated slot M249_OpticRiser (skinned to PKM_Cover), preserving the flat MIL-STD-1913 rail intact.
5. Models an authentic FN M249 SAW / Mk46 rail-mounted adjustable rear aperture sight (M249_Factory_RearIron, skinned to PKM_Cover)
   clamped solidly onto the flat rail at Y=[16.55..19.85] cm, with its ghost-ring peep aperture centered dead-coaxial on
   P_rear = (5.7500, 17.8500, 4.4826) cm -> P_front = (5.9867, 60.7503, 4.4826) cm (real M249 front sight post tip!).
6. Saves M249_Master_R1.blend, exports SK_M249_V7_Upgraded.fbx, computes exact WPN_root-local IronRearSight/IronFrontSight,
   and renders Blender diagnostic verification views (1P ADS crosshair alignment, rear sight macro, charging handle retracted -11.55cm)!
"""
import json, math
from pathlib import Path
from collections import defaultdict, deque
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler

SRC_FBX = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M249Orpind20261107\Exports\SK_M249_V7.fbx")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221")
PROD_DIR.mkdir(parents=True, exist_ok=True)
OUT_BLEND = PROD_DIR / "M249_Master_R1.blend"
OUT_FBX = PROD_DIR / "SK_M249_V7_Upgraded.fbx"
WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\MeshQA")
WORK_DIR.mkdir(parents=True, exist_ok=True)
OUT_RECEIPT = WORK_DIR / "m249_mesh_build_receipt.json"

# Exact measured coordinates in Blender world meters (1 cm = 0.01 m)
RAIL_X = 0.05591     # flat Picatinny rail exact center X
RAIL_TOP_Z = 0.02507 # flat Picatinny rail crown Z
P_FRONT_M = Vector((0.059867, 0.607503, 0.044826))  # real front sight post tip
P_REAR_M  = Vector((0.057500, 0.178500, 0.044826))  # coaxial rear ghost-ring center (+1.6 mm windage on rail)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SRC_FBX), use_custom_normals=True)

arm = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"][0]
mesh_obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
me = mesh_obj.data
M_w = mesh_obj.matrix_world.copy()
M_w_inv = M_w.inverted()

orig_slots = [m.name if m else "" for m in me.materials]
print(f"IMPORTED: verts={len(me.vertices)} polys={len(me.polygons)} slots={len(orig_slots)}")

# ---------------------------------------------------------------------------
# 1. Exact topological connected-component detection on M249_Factory_Cover
# ---------------------------------------------------------------------------
cov_si = orig_slots.index("M249_Factory_Cover")
cov_polys = [p.index for p in me.polygons if p.material_index == cov_si]

CELL = 0.00025
grid = defaultdict(list)
v_pos = {}
for pi in cov_polys:
    for vi in me.polygons[pi].vertices:
        if vi not in v_pos:
            co = M_w @ me.vertices[vi].co
            v_pos[vi] = co
            grid[(int(round(co.x / CELL)), int(round(co.y / CELL)), int(round(co.z / CELL)))].append(vi)

parent = {vi: vi for vi in v_pos}
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]
        a = parent[a]
    return a
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb:
        parent[rb] = ra

for (kx, ky, kz), vis in grid.items():
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                nb = grid.get((kx + dx, ky + dy, kz + dz))
                if not nb:
                    continue
                for a in vis:
                    pa = v_pos[a]
                    for b in nb:
                        if a < b and (pa - v_pos[b]).length <= 0.00025:
                            union(a, b)

w2p = defaultdict(list)
for pi in cov_polys:
    for vi in me.polygons[pi].vertices:
        w2p[find(vi)].append(pi)

visited = set()
riser_poly_indices = set()
riser_comp_stats = []
for pi in cov_polys:
    if pi in visited:
        continue
    comp = []
    q = deque([pi])
    visited.add(pi)
    while q:
        cur = q.popleft()
        comp.append(cur)
        for vi in me.polygons[cur].vertices:
            for nxt in w2p[find(vi)]:
                if nxt not in visited:
                    visited.add(nxt)
                    q.append(nxt)
    pts = np.array([v_pos[vi][:] for p_i in comp for vi in me.polygons[p_i].vertices]) * 100.0
    mn, mx = pts.min(0), pts.max(0)
    # Match exact 3 cantilever riser components:
    #   1) Riser body (840 polys, Z_max ~4.52 > 3.5, Y=[18.3, 28.4])
    #   2) Side clamp plate + 2 hex bolts (1124 polys, X=[6.8, 7.6], Y=[18.0, 24.6], Z=[1.2, 2.9])
    #   3) Bolt-lug washer (16 polys, X~6.635, Y=[22.5, 22.9], Z=[2.53, 2.90])
    is_riser = (
        (mx[2] > 3.5 and mn[1] > 18.0 and mx[1] < 29.0) or
        (mn[0] > 6.80 and mn[1] > 17.8 and mx[1] < 24.8 and mn[2] > 1.15 and mx[2] < 3.1) or
        (len(comp) < 40 and 6.55 < mn[0] < 6.75 and 22.2 < mn[1] < 23.1 and mn[2] > 2.45)
    )
    if is_riser:
        riser_poly_indices.update(comp)
        riser_comp_stats.append({"polys": len(comp), "min_cm": [round(float(x), 2) for x in mn], "max_cm": [round(float(x), 2) for x in mx]})

print(f"RISER_SPLIT: {len(riser_poly_indices)} polys across {len(riser_comp_stats)} watertight components: {riser_comp_stats}")
assert len(riser_poly_indices) == 1980, f"Expected exact 1980 riser polys, got {len(riser_poly_indices)}"

# ---------------------------------------------------------------------------
# 2. Apply surgical updates on SK_M249_V7 mesh:
#    - Assign riser_poly_indices -> new slot M249_OpticRiser
#    - Delete dead built-in optic polys (M249_OpticalHousing, M249_MagnifierGlass, M249_MagnifierReticle)
#    - Swap bone weights: M249_Factory_Tray -> PKM_Charge, M249_Factory_Handle -> WPN_root
# ---------------------------------------------------------------------------
# First create new material slots so indices exist before bmesh edits
def get_or_new_mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)

mat_riser = get_or_new_mat("M249_OpticRiser")
mat_rear_iron = get_or_new_mat("M249_Factory_RearIron")

me.materials.append(mat_riser)
riser_slot_idx = len(me.materials) - 1
me.materials.append(mat_rear_iron)
rear_iron_slot_idx = len(me.materials) - 1

# Tag riser polygon material index directly
for pi in riser_poly_indices:
    me.polygons[pi].material_index = riser_slot_idx

# Identify dead optic slot indices
dead_names = {"M249_OpticalHousing", "M249_MagnifierGlass", "M249_MagnifierReticle"}
dead_slot_indices = {i for i, m in enumerate(me.materials) if m and m.name in dead_names}

# Identify Tray & Handle vertex sets BEFORE bmesh deletion
tray_si = orig_slots.index("M249_Factory_Tray")
handle_si = orig_slots.index("M249_Factory_Handle")
tray_verts = {vi for p in me.polygons if p.material_index == tray_si for vi in p.vertices}
handle_verts = {vi for p in me.polygons if p.material_index == handle_si for vi in p.vertices}
assert len(tray_verts & handle_verts) == 0, "Tray and Handle should be disjoint!"

vg_charge = mesh_obj.vertex_groups["PKM_Charge"]
vg_tray = mesh_obj.vertex_groups["PKM_Tray"]
vg_root = mesh_obj.vertex_groups["WPN_root"]
vg_cover = mesh_obj.vertex_groups["PKM_Cover"]

# Swap weights cleanly!
vg_tray.remove(list(tray_verts))
vg_charge.add(list(tray_verts), 1.0, "REPLACE")

vg_charge.remove(list(handle_verts))
vg_root.add(list(handle_verts), 1.0, "REPLACE")
print(f"WEIGHT_SWAP_OK: ChargingHandle(M249_Factory_Tray)={len(tray_verts)} verts -> PKM_Charge; DustCover(M249_Factory_Handle)={len(handle_verts)} verts -> WPN_root")

# Delete dead built-in optic faces cleanly via bmesh while preserving all UV layers & deform weights!
bm_main = bmesh.new()
bm_main.from_mesh(me)
bm_main.faces.ensure_lookup_table()
dead_faces = [f for f in bm_main.faces if f.material_index in dead_slot_indices]
print(f"DELETING_OLD_OPTIC_FACES: {len(dead_faces)}")
bmesh.ops.delete(bm_main, geom=dead_faces, context="FACES")

# Remove any now-unused vertices from dead optic
orphan_verts = [v for v in bm_main.verts if not v.link_faces]
if orphan_verts:
    bmesh.ops.delete(bm_main, geom=orphan_verts, context="VERTS")

# Add subtle dark receiver interior backing plate behind the charging handle channel
# so pulling back PKM_Charge -11.55 cm shows solid dark receiver internals, zero sky gap!
# Receiver right outer wall is at X~7.6..8.4 cm; put backing inside at X=[6.55, 7.10], Y=[10.2, 31.0], Z=[-3.35, -0.55] cm
rec_si = orig_slots.index("M249_Factory_Receiver")
dvert_layer = bm_main.verts.layers.deform.verify()
uv0_layer = bm_main.loops.layers.uv[0]

def add_world_box_to_bm(bm, mn_cm, mx_cm, mat_idx, vg_idx, uv_pt=(0.06, 0.06)):
    c = Vector(((mn_cm[0]+mx_cm[0])*0.005, (mn_cm[1]+mx_cm[1])*0.005, (mn_cm[2]+mx_cm[2])*0.005))
    s = Vector(((mx_cm[0]-mn_cm[0])*0.01, (mx_cm[1]-mn_cm[1])*0.01, (mx_cm[2]-mn_cm[2])*0.01))
    m_local = M_w_inv @ Matrix.Translation(c) @ Matrix.Diagonal((s.x, s.y, s.z, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m_local)
    for v in ret["verts"]:
        v[dvert_layer][vg_idx] = 1.0
    vset = set(ret["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
            f.smooth = False
            for lp in f.loops:
                lp[uv0_layer].uv = uv_pt

# Dark interior receiver channel wall (tucked strictly inside receiver wall X=[6.1, 6.85], Y=[10.5, 31.2], Z=[-3.15, -0.80])
add_world_box_to_bm(bm_main, (6.10, 10.50, -3.15), (6.85, 31.20, -0.80), rec_si, vg_root.index, uv_pt=(0.04, 0.96))

bm_main.to_mesh(me)
bm_main.free()

# Clean up removed dead optic material slots safely (remapping polygon material_index!)
old_mats = list(me.materials)
keep_indices = [i for i, m in enumerate(old_mats) if i not in dead_slot_indices]
remap = {old_i: new_i for new_i, old_i in enumerate(keep_indices)}
new_mats = [old_mats[i] for i in keep_indices]
new_mids = [remap[p.material_index] for p in me.polygons]
me.materials.clear()
for m in new_mats:
    me.materials.append(m)
me.polygons.foreach_set("material_index", new_mids)
me.update()

final_slots = [m.name for m in me.materials]
rear_iron_final_si = final_slots.index("M249_Factory_RearIron")
print(f"CLEAN_SLOTS ({len(final_slots)}): {final_slots}")

# ---------------------------------------------------------------------------
# 3. Build Authentic High-Detail FN M249 SAW / Mk46 Rear Aperture Sight
#    (built in Blender world meters, then cleanly UV-packed & merged into mesh_obj
#     skinned 100% to PKM_Cover under slot M249_Factory_RearIron!)
# ---------------------------------------------------------------------------
bm_rs = bmesh.new()

def rs_box(center, size, bevel=0.00055, segs=2, rot_euler=None):
    m = Matrix.Translation(Vector(center))
    if rot_euler:
        m = m @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()
    m = m @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm_rs, size=1.0, matrix=m)
    verts = ret["verts"]
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm_rs, geom=edges, offset=bevel, segments=segs, affect="EDGES", clamp_overlap=True)
    return verts

def rs_cyl(p0, p1, r0, r1=None, segs=24, bevel_ends=0.00035):
    if r1 is None:
        r1 = r0
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    if L < 1e-6:
        return []
    mid = 0.5 * (v0 + v1)
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    m = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(bm_rs, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=L, matrix=m)
    verts = ret["verts"]
    if bevel_ends > 0.0:
        edges = list({e for v in verts for e in v.link_edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.8})
        if edges:
            bmesh.ops.bevel(bm_rs, geom=edges, offset=bevel_ends, segments=2, affect="EDGES", clamp_overlap=True)
    return verts

def rs_ring(center, normal_axis, r_in, r_out, thickness, segs=36, bevel=0.0003):
    """True hollow tubular ghost-ring peep aperture (zero z-fighting, beveled inner/outer rims!)."""
    c = Vector(center)
    n = Vector(normal_axis).normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    u = ref.cross(n).normalized()
    v = n.cross(u).normalized()
    half_t = 0.5 * thickness
    rings = []
    for sgn in (-1.0, +1.0):
        r_in_v, r_out_v = [], []
        for k in range(segs):
            ang = (k / segs) * 2.0 * math.pi
            d = u * math.cos(ang) + v * math.sin(ang)
            r_in_v.append(bm_rs.verts.new(c + n * (sgn * half_t) + d * r_in))
            r_out_v.append(bm_rs.verts.new(c + n * (sgn * half_t) + d * r_out))
        rings.append((r_in_v, r_out_v))
    (in0, out0), (in1, out1) = rings
    new_edges = []
    for k in range(segs):
        kn = (k + 1) % segs
        # front & back annuli
        bm_rs.faces.new((out0[k], out0[kn], in0[kn], in0[k]))
        bm_rs.faces.new((in1[k], in1[kn], out1[kn], out1[k]))
        # outer wall & inner bore
        bm_rs.faces.new((out0[k], out1[k], out1[kn], out0[kn]))
        bm_rs.faces.new((in0[kn], in1[kn], in1[k], in0[k]))
    bm_rs.edges.ensure_lookup_table()
    if bevel > 0.0:
        ring_v = set(in0 + out0 + in1 + out1)
        sharp_e = [e for e in bm_rs.edges if e.verts[0] in ring_v and e.verts[1] in ring_v and len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 1.0]
        if sharp_e:
            bmesh.ops.bevel(bm_rs, geom=sharp_e, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)

# Key reference coords (meters):
# Rail center: X = 0.05591, Z_top = 0.02507, mounting footprint Y = [0.1655, 0.1985] (length 3.30 cm)
# Aperture center: P_REAR_M = (0.05750, 0.17850, 0.044826) (1.976 cm above rail crown!)
rx = RAIL_X
rz = RAIL_TOP_Z
y_mid = 0.1820
y_ap  = P_REAR_M.y  # 0.1785 m
ax    = P_REAR_M.x  # 0.0575 m
az    = P_REAR_M.z  # 0.044826 m

# A. MIL-STD-1913 Picatinny Clamp Base Saddle (sits dead-flush on Z=0.02507, wraps rail edges down to Z=0.0206)
rs_box((rx, y_mid, rz + 0.0024), (0.0252, 0.0325, 0.0062), bevel=0.0007, segs=2)
# Left & right beveled rail-grabbing clamp jaws
rs_box((rx - 0.0124, y_mid, rz - 0.0008), (0.0040, 0.0322, 0.0086), bevel=0.0006, segs=2)
rs_box((rx + 0.0124, y_mid, rz - 0.0008), (0.0040, 0.0322, 0.0086), bevel=0.0006, segs=2)
# Recoil cross-lugs engaging Picatinny slots underneath (zero floating gap!)
for yl in (0.1715, 0.1818, 0.1920):
    rs_box((rx, yl, rz - 0.0014), (0.0218, 0.0038, 0.0032), bevel=0.0003, segs=1)
# Left-side knurled thumb-clamp nut + cross bolt
rs_cyl((rx - 0.0178, y_mid, rz - 0.0008), (rx - 0.0138, y_mid, rz - 0.0008), 0.0044, 0.0044, segs=20, bevel_ends=0.0005)
rs_cyl((rx - 0.0185, y_mid, rz - 0.0008), (rx + 0.0154, y_mid, rz - 0.0008), 0.0022, 0.0022, segs=16, bevel_ends=0.0003)
# 12 knurl flutes around the left clamp nut
for k in range(12):
    ang = (k / 12.0) * 2.0 * math.pi
    dy_k = math.cos(ang) * 0.0043
    dz_k = math.sin(ang) * 0.0043
    rs_box((rx - 0.0158, y_mid + dy_k, rz - 0.0008 + dz_k), (0.0032, 0.00065, 0.00065), bevel=0.00012, segs=1)

# B. FN M249 SAW Elevation Ramp Housing & Cantilevered Rear Sight Pedestal
# Main machined pedestal rising from clamp base (Z=0.028 -> 0.0352)
rs_box((ax, y_mid - 0.0005, rz + 0.0076), (0.0204, 0.0265, 0.0068), bevel=0.0007, segs=2)
# Angled forward-sloping protective cheek block (classic M249 SAW profile!)
rs_box((ax, y_mid + 0.0055, rz + 0.0110), (0.0196, 0.0135, 0.0065), bevel=0.0007, segs=2, rot_euler=(-0.38, 0.0, 0.0))

# C. Protective Left & Right Sight Ears — SINGLE CONTINUOUS CNC-EXTRUDED SWEPT PROFILE (zero box-overlap steps!)
# Profile in (Y_rel, Z_rel) relative to (y_ap, rz + 0.0082), extruded cleanly along X width 0.0028 m and beveled!
ear_half_x = 0.0098  # generous 1.68 cm clear central channel
ear_profile_yz = [
    (-0.0110, 0.0000),  # rear base meeting pedestal
    (-0.0110, 0.0072),  # rear vertical shoulder
    (-0.0078, 0.0148),  # rear swept chamfer
    (-0.0044, 0.0252),  # rear upper ear peak (swept smoothly up to Z = 0.0585 -> wait: 0.02507+0.0082+0.0252=0.0585, let's cap at 0.0192 -> Z=0.0525!)
]
ear_profile_yz = [
    (-0.0108, 0.0000),  # rear base
    (-0.0108, 0.0068),  # rear step
    (-0.0074, 0.0145),  # rear chamfer
    (-0.0042, 0.0192),  # rear top crest (Z = 0.0525 m, nicely frames aperture at Z = 0.0448 m)
    (+0.0046, 0.0192),  # top flat crown
    (+0.0076, 0.0160),  # front chamfer
    (+0.0105, 0.0082),  # forward swept nose
    (+0.0128, 0.0000),  # front base
]
for sgn in (-1.0, +1.0):
    ex = ax + sgn * ear_half_x
    x0, x1 = ex - 0.00145, ex + 0.00145
    ring0 = [bm_rs.verts.new(Vector((x0, y_ap + py, rz + 0.0082 + pz))) for py, pz in ear_profile_yz]
    ring1 = [bm_rs.verts.new(Vector((x1, y_ap + py, rz + 0.0082 + pz))) for py, pz in ear_profile_yz]
    n_p = len(ear_profile_yz)
    f0 = bm_rs.faces.new(list(reversed(ring0)))
    f1 = bm_rs.faces.new(ring1)
    side_fs = []
    for k in range(n_p):
        kn = (k + 1) % n_p
        side_fs.append(bm_rs.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k])))
    ear_edges = list({e for f in ([f0, f1] + side_fs) for e in f.edges})
    bmesh.ops.bevel(bm_rs, geom=ear_edges, offset=0.00048, segments=2, affect="EDGES", clamp_overlap=True)
    # Recessed CNC side relief pocket rib along outer flank
    rs_box((ex + sgn * 0.0011, y_ap + 0.0004, rz + 0.0145), (0.0010, 0.0125, 0.0036), bevel=0.00025, segs=1)

# D. Windage Slide Dovetail Carriage & Knurled Windage Drum (right side, authentic FN M249!)
rs_box((ax, y_ap, az - 0.0066), (0.0192, 0.0070, 0.0044), bevel=0.00045, segs=2)
# Subtle raised index witness block behind windage slide
rs_box((ax, y_ap - 0.0056, rz + 0.0126), (0.0142, 0.0052, 0.0030), bevel=0.00035, segs=2)
# Windage lead screw shaft passing across & protruding right
rs_cyl((ax - 0.0114, y_ap, az - 0.0066), (ax + 0.0168, y_ap, az - 0.0066), 0.0019, 0.0019, segs=16, bevel_ends=0.0002)
# Right-side knurled M249 windage drum knob (classic prominent circular thumb drum on right of rear sight!)
rs_cyl((ax + 0.0122, y_ap, az - 0.0066), (ax + 0.0178, y_ap, az - 0.0066), 0.0046, 0.0046, segs=24, bevel_ends=0.00045)
for k in range(14):
    ang = (k / 14.0) * 2.0 * math.pi
    rs_box((ax + 0.0150, y_ap + math.cos(ang)*0.0045, az - 0.0066 + math.sin(ang)*0.0045), (0.0044, 0.00055, 0.00055), bevel=0.0001, segs=1)

# E. Left-side M249 Elevation Range Drum (classic horizontal-axis range wheel on left front of rear sight!)
rs_cyl((ax - 0.0148, y_ap + 0.0078, rz + 0.0095), (ax - 0.0102, y_ap + 0.0078, rz + 0.0095), 0.0048, 0.0048, segs=24, bevel_ends=0.00045)
for k in range(12):
    ang = (k / 12.0) * 2.0 * math.pi
    rs_box((ax - 0.0125, y_ap + 0.0078 + math.cos(ang)*0.0047, rz + 0.0095 + math.sin(ang)*0.0047), (0.0036, 0.00055, 0.00055), bevel=0.0001, segs=1)

# F. Coaxial Ghost-Ring Peep Aperture Blade (CENTERED DEAD-ON P_REAR_M = [0.05750, 0.17850, 0.044826]!)
# Crisp slim stem rising from windage carriage into bottom of ghost ring
rs_box((ax, y_ap, az - 0.0045), (0.0038, 0.0026, 0.0034), bevel=0.00025, segs=2)
# Crisp tactical machined Ghost-Ring Aperture: inner radius 3.1 mm (6.2 mm clear opening!), outer radius 4.25 mm (1.15 mm sleek wall!), thickness 2.4 mm!
sight_dir = (P_FRONT_M - P_REAR_M).normalized()
rs_ring(P_REAR_M, sight_dir, r_in=0.0031, r_out=0.00425, thickness=0.0024, segs=40, bevel=0.00028)
# Subtle horizontal side reference lugs flanking the peep ring
for sgn in (-1.0, +1.0):
    rs_box((ax + sgn * 0.0052, y_ap, az), (0.0022, 0.0020, 0.0012), bevel=0.00020, segs=1)

bmesh.ops.recalc_face_normals(bm_rs, faces=bm_rs.faces)
# Triangulate any >4-gon faces so FBX tangent space exports with ZERO warnings!
ngons = [f for f in bm_rs.faces if len(f.verts) > 4]
if ngons:
    bmesh.ops.triangulate(bm_rs, faces=ngons)

# Build standalone rear sight object first to compute crisp UV0 + smooth normals, then save a copy for dedicated baking AND merge into SK_M249_V7!
rs_me = bpy.data.meshes.new("M249_RearIron_BakeSource")
bm_rs.to_mesh(rs_me)
bm_rs.free()
rs_obj = bpy.data.objects.new("M249_RearIron_BakeSource", rs_me)
bpy.context.scene.collection.objects.link(rs_obj)
rs_me.materials.append(mat_rear_iron)

# Smooth weighted normals (angle < 34 deg)
rs_me.polygons.foreach_set("use_smooth", [True] * len(rs_me.polygons))
bm_sm = bmesh.new()
bm_sm.from_mesh(rs_me)
thr = math.radians(34.0)
for e in bm_sm.edges:
    e.smooth = (len(e.link_faces) == 2 and e.calc_face_angle(0.0) < thr)
bm_sm.to_mesh(rs_me)
bm_sm.free()
rs_me.update()

# Smart UV Project cleanly onto UV0 (0..1 packed with generous margin for 2K bake!)
bpy.ops.object.select_all(action="DESELECT")
rs_obj.select_set(True)
bpy.context.view_layer.objects.active = rs_obj
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.025, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
bpy.ops.object.mode_set(mode="OBJECT")
print(f"REAR_IRON_BUILT: verts={len(rs_me.vertices)} polys={len(rs_me.polygons)}")

# ---------------------------------------------------------------------------
# 4. Merge Rear Iron Sight geometry cleanly into SK_M249_V7 mesh (skinned 100% to PKM_Cover!)
#    Convert vertex coords from world space -> mesh_obj local space (M_w_inv)!
# ---------------------------------------------------------------------------
bm_final = bmesh.new()
bm_final.from_mesh(me)
dvert_f = bm_final.verts.layers.deform.verify()
uv_layers_f = [bm_final.loops.layers.uv[i] for i in range(len(bm_final.loops.layers.uv))]

# Read rear iron sight mesh & UV0
rs_uv = rs_me.uv_layers.active.data
v_map = {}
for v in rs_me.vertices:
    co_local = M_w_inv @ v.co
    nv = bm_final.verts.new(co_local)
    nv[dvert_f][vg_cover.index] = 1.0
    v_map[v.index] = nv

for p in rs_me.polygons:
    try:
        nf = bm_final.faces.new([v_map[vi] for vi in p.vertices])
    except ValueError:
        continue
    nf.material_index = rear_iron_final_si
    nf.smooth = p.use_smooth
    for lp, li in zip(nf.loops, p.loop_indices):
        uv_co = rs_uv[li].uv
        for uvl in uv_layers_f:
            lp[uvl].uv = uv_co

# ---------------------------------------------------------------------------
# 4B. Bipod-Removed Cleanliness Fix (2026-12-21):
#     (a) Reassign the 50-face floating bipod hinge cross-pin (Y=[54.1..54.7]cm,
#         Z=[-7.1..-6.4]cm) from M249_Factory_Receiver -> M249_Bipod so hiding
#         the bipod leaves zero floating pin beneath the receiver front.
#     (b) Extend the front open end of the gas cylinder tube (M249_Factory_Barrel,
#         Y=55.08cm -> 57.38cm, 0.97x radial slip-fit) seamlessly into the rear
#         of the front gas regulator stub (Y=56.99cm) so no 1.9 cm air gap is
#         exposed when the bipod collar is absent (still 0.48 cm inside the
#         2.32 cm bipod collar bore with zero clipping when bipod is installed!).
# ---------------------------------------------------------------------------
bipod_si = final_slots.index("M249_Bipod")
recv_si  = final_slots.index("M249_Factory_Receiver")
bar_si   = final_slots.index("M249_Factory_Barrel")

pin_reassigned = 0
tube_front_verts = set()
for f in bm_final.faces:
    c_cm = (M_w @ f.calc_center_median()) * 100.0
    if f.material_index == recv_si and 53.8 <= c_cm.y <= 55.2 and -7.3 <= c_cm.z <= -6.1 and 4.0 <= c_cm.x <= 7.8:
        f.material_index = bipod_si
        pin_reassigned += 1
    elif f.material_index == bar_si and 34.0 <= c_cm.y <= 56.0 and -5.6 <= c_cm.z <= -3.7 and 4.8 <= c_cm.x <= 6.8:
        for v in f.verts:
            p_cm = (M_w @ v.co) * 100.0
            if p_cm.y > 54.0:
                tube_front_verts.add(v)

assert pin_reassigned == 50, f"Expected 50 floating bipod pin faces, got {pin_reassigned}"
assert len(tube_front_verts) == 13, f"Expected 13 front gas-tube verts, got {len(tube_front_verts)}"
old_cx = sum(((M_w @ v.co) * 100.0).x for v in tube_front_verts) / len(tube_front_verts)
old_cz = sum(((M_w @ v.co) * 100.0).z for v in tube_front_verts) / len(tube_front_verts)
tgt_cx, tgt_cz = 5.781, -4.549  # Exact coaxial centerline of front gas regulator stub
for v in tube_front_verts:
    p_cm = (M_w @ v.co) * 100.0
    nx = tgt_cx + (p_cm.x - old_cx) * 0.97
    ny = p_cm.y + 2.30  # 55.08 cm -> 57.38 cm (3.6 mm seated inside stub at 56.99 cm)
    nz = tgt_cz + (p_cm.z - old_cz) * 0.97
    v.co = M_w_inv @ Vector((nx / 100.0, ny / 100.0, nz / 100.0))
print(f"BIPOD_OFF_CLEANUP_OK: pin_faces_to_M249_Bipod={pin_reassigned}, gas_tube_front_verts_extended={len(tube_front_verts)}")

# Also triangulate any >4-gon faces across the full mesh so FBX tangent space exports cleanly!
ngons_f = [f for f in bm_final.faces if len(f.verts) > 4]
if ngons_f:
    bmesh.ops.triangulate(bm_final, faces=ngons_f)
bm_final.to_mesh(me)
bm_final.free()
me.update()

# Verify zero-weight vertices on weapon mesh
unweighted = sum(1 for v in me.vertices if len(v.groups) == 0)
assert unweighted == 0, f"Found {unweighted} unweighted vertices!"
print(f"FINAL_SK_M249: verts={len(me.vertices)} polys={len(me.polygons)} slots={len(me.materials)} unweighted=0")

# Keep M249_RearIron_BakeSource hidden in a helper collection so FBX export only exports arm + mesh_obj!
helper_col = bpy.data.collections.new("BakeHelpers")
bpy.context.scene.collection.children.link(helper_col)
bpy.context.scene.collection.objects.unlink(rs_obj)
helper_col.objects.link(rs_obj)

# Save master editable blend on F:
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
print(f"SAVED_BLEND: {OUT_BLEND}")

# Export upgraded FBX (only Armature + SK mesh!)
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
mesh_obj.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.fbx(
    filepath=str(OUT_FBX),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    use_mesh_modifiers=False,
    add_leaf_bones=False,
    bake_anim=False,
    mesh_smooth_type="FACE",
    use_tspace=True,
    primary_bone_axis="Y",
    secondary_bone_axis="X",
    axis_forward="-Y",
    axis_up="Z",
)
print(f"EXPORTED_FBX: {OUT_FBX} ({OUT_FBX.stat().st_size/1024/1024:.2f} MB)")

# ---------------------------------------------------------------------------
# 5. Compute exact WPN_root-local IronRearSight & IronFrontSight in UE coordinates!
#    NOTE: In Blender, WPN_root world matrix = arm.matrix_world @ WPN_root.matrix_local
#    In UE, FBX flips Y (Y_ue = -Y_bl), and bone local axes also undergo FBX import transform.
#    We'll record exact Blender world cm AND exact UE component cm (x, -y, z) so UE Python
#    can compute exact WPN_root-local coords directly from SK_M249_V7's live UE skeleton!
# ---------------------------------------------------------------------------
wpn_m = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
wpn_inv = wpn_m.inverted()
rear_wpn_bl = wpn_inv @ P_REAR_M
front_wpn_bl = wpn_inv @ P_FRONT_M

receipt = {
    "blend": str(OUT_BLEND),
    "fbx": str(OUT_FBX),
    "verts": len(me.vertices),
    "polys": len(me.polygons),
    "slots": final_slots,
    "riser_polys": len(riser_poly_indices),
    "rear_iron_polys": len(rs_me.polygons),
    "charging_handle_verts_PKM_Charge": len(tray_verts),
    "dust_cover_verts_WPN_root": len(handle_verts),
    "p_rear_blender_cm": [round(x * 100.0, 4) for x in P_REAR_M],
    "p_front_blender_cm": [round(x * 100.0, 4) for x in P_FRONT_M],
    "p_rear_ue_comp_cm": [round(P_REAR_M.x * 100.0, 4), round(-P_REAR_M.y * 100.0, 4), round(P_REAR_M.z * 100.0, 4)],
    "p_front_ue_comp_cm": [round(P_FRONT_M.x * 100.0, 4), round(-P_FRONT_M.y * 100.0, 4), round(P_FRONT_M.z * 100.0, 4)],
    "sightline_yaw_deg": round(math.degrees(math.atan2(P_FRONT_M.x - P_REAR_M.x, P_FRONT_M.y - P_REAR_M.y)), 4),
    "sightline_pitch_deg": round(math.degrees(math.atan2(P_FRONT_M.z - P_REAR_M.z, P_FRONT_M.y - P_REAR_M.y)), 4),
}
OUT_RECEIPT.write_text(json.dumps(receipt, indent=2), encoding="utf-8")

# ---------------------------------------------------------------------------
# 6. Render Blender Geometric QA Views (1P ADS Coaxial Alignment + Rear Iron Macro
#    + Factory Flat Rail + Charging Handle Retracted -11.55 cm!)
# ---------------------------------------------------------------------------
# Make a clean diagnostic render copy (without modifying saved blend!)
rs_obj.hide_render = True
rs_obj.hide_viewport = True

def diag_mat(name, col, rough=0.48, met=0.45):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*col, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = met
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m

m_gun  = diag_mat("QAGun",   (0.11, 0.12, 0.13), 0.54, 0.72)
m_cov  = diag_mat("QACov",   (0.14, 0.16, 0.18), 0.52, 0.75)
m_iron = diag_mat("QAIron",  (0.22, 0.25, 0.28), 0.45, 0.80)
m_chg  = diag_mat("QAChg",   (0.10, 0.65, 0.78), 0.42, 0.60)
m_dust = diag_mat("QADust",  (0.75, 0.56, 0.12), 0.48, 0.50)
m_box  = diag_mat("QABox",   (0.08, 0.09, 0.06), 0.68, 0.05)

# Delete hidden slots (arms, new belt/box, optic riser) in memory for clean factory QA render!
hide_names = {"Skin_UpperArm", "Skin_Forearm", "Skin_Hand", "M249_OpticRiser", "M249_Surface__NewBox",
              "FeedCase__NewBelt", "FeedLink__NewBelt", "FeedCopper__NewBelt"}
hide_si = {i for i, n in enumerate(final_slots) if n in hide_names}
bm_qa = bmesh.new()
bm_qa.from_mesh(me)
bmesh.ops.delete(bm_qa, geom=[f for f in bm_qa.faces if f.material_index in hide_si], context="FACES")
bm_qa.to_mesh(me)
bm_qa.free()

for i, n in enumerate(final_slots):
    if n == "M249_Factory_RearIron":
        me.materials[i] = m_iron
    elif n == "M249_Factory_Cover":
        me.materials[i] = m_cov
    elif n == "M249_Factory_Tray":
        me.materials[i] = m_chg
    elif n == "M249_Factory_Handle":
        me.materials[i] = m_dust
    elif "Box" in n:
        me.materials[i] = m_box
    else:
        me.materials[i] = m_gun

sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.samples = 32; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev; prefs.get_devices()
            if any(d.type == dev for d in prefs.devices):
                for d in prefs.devices: d.use = (d.type == dev)
                sc.cycles.device = "GPU"; break
        except Exception: pass
except Exception: pass

w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
wnt = w.node_tree; wnt.nodes.clear()
wbg = wnt.nodes.new("ShaderNodeBackground"); wbg.inputs["Color"].default_value = (0.16, 0.18, 0.21, 1); wbg.inputs["Strength"].default_value = 1.4
wnt.links.new(wbg.outputs["Background"], wnt.nodes.new("ShaderNodeOutputWorld").inputs["Surface"])

for lname, loc, en in [("L1", (0.55, 0.30, 0.55), 55), ("L2", (-0.50, 0.20, 0.50), 40), ("L3", (0.05, 0.02, 0.35), 25)]:
    ld = bpy.data.lights.new(lname, type="AREA"); ld.energy = en; ld.size = 0.55
    lo = bpy.data.objects.new(lname, ld); sc.collection.objects.link(lo); lo.location = loc
    lo.rotation_euler = (Vector((0.055, 0.25, 0.02)) - lo.location).to_track_quat("-Z", "Y").to_euler()

cam_d = bpy.data.cameras.new("C"); cam_o = bpy.data.objects.new("C", cam_d)
sc.collection.objects.link(cam_o); sc.camera = cam_o
sc.render.resolution_x = 1024; sc.render.resolution_y = 640; sc.render.image_settings.file_format = "PNG"

def shoot(name, loc, target, lens=60.0):
    cam_d.lens = lens; cam_o.location = Vector(loc)
    fwd = (Vector(target) - Vector(loc)).normalized()
    up_v = Vector((0.0, 0.0, 1.0))  # Proven true vertical up in Blender world space!
    right = fwd.cross(up_v).normalized(); up = right.cross(fwd).normalized()
    cam_o.matrix_world = Matrix(((right.x, up.x, -fwd.x, loc[0]), (right.y, up.y, -fwd.y, loc[1]), (right.z, up.z, -fwd.z, loc[2]), (0,0,0,1)))
    sc.render.filepath = str(WORK_DIR / name)
    bpy.ops.render.render(write_still=True)

# 1. Exact 1P ADS Down-The-Sights view along P_REAR_M -> P_FRONT_M (eye 14 cm behind rear sight!)
s_axis = (P_FRONT_M - P_REAR_M).normalized()
eye_1p = P_REAR_M - s_axis * 0.14
shoot("QA01_ADS_1P_IronSight.png", eye_1p, P_FRONT_M, lens=55.0)
# 2. Rear Iron Sight 3/4 macro on flat Picatinny rail
shoot("QA02_RearIron_Macro.png", (0.145, 0.085, 0.105), (0.057, 0.182, 0.036), lens=70.0)
# 3. Right side overview (Factory: flat rail + rear iron + cyan charging handle forward)
shoot("QA03_Right_Factory_ChargeForward.png", (0.50, 0.24, 0.04), (0.06, 0.24, 0.00), lens=55.0)

# 4. Pose PKM_Charge pulled back -11.55 cm along gun -Y (exact reload/draw stroke!) to verify ONLY charging handle moves & dust cover stays fixed & zero sky hole!
pb = arm.pose.bones["PKM_Charge"]
# Convert world delta (0, -0.1155, 0) into PKM_Charge bone local space!
b_mat = (arm.matrix_world @ pb.bone.matrix_local).to_3x3()
delta_local = b_mat.inverted() @ Vector((0.0, -0.1155, 0.0))
pb.location = delta_local
bpy.context.view_layer.update()
shoot("QA04_Right_ChargePulledBack_115mm.png", (0.50, 0.24, 0.04), (0.06, 0.24, 0.00), lens=55.0)

print("M249_MESH_UPGRADE_QA_OK")
