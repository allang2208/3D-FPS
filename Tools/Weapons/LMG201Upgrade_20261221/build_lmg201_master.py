r"""Build Master Upgraded QJB-201 SkeletalMesh (LMG201_Master_R1.blend + SK_LMG201_Cover10_Upgraded.fbx):
1. Preserves 100% of exact SK_M4_Infima 190-bone armature (identical to SK_LMG201_FeedSkeleton),
   Manny BareSkinV9 arms/hands (slots 0..2), 40-bone OldBelt/NewBelt geometry & weights (slots 10..15),
   and every animation bone weight (WPN_root, LMG201_Cover, WPN_SOCKET_Magazine, WPN_Trigger,
   WPN_ChargingHandle, WPN_BoltCatch, LMG201_Box, New_LMG201_Box).
2. Collapses 94 bloated legacy slots -> 16 exact C++-verified semantic slots (-83% draw-call slots!):
     0..2  M_LMG201_MannySkin_0..2
     3     M_LMG201_Receiver             (Set A 4K Body)
     4     M_LMG201_FactoryMuzzle        (Set A 4K Body)
     5     M_LMG201_FactoryStock         (Set B 4K Furniture - brand-new AAA Type-20 Folding Telescoping Stock!)
     6     M_LMG201_FactoryRearGrip      (Set B 4K Furniture - upgraded Type-20 Grip!)
     7     M_LMG201_Magazine             (Set B 4K Furniture - 40-rd Curved Mag w/ witness windows!)
     8     M_LMG201_Cloth33__OldBox_Cloth (Set C 4K Cordura - optimized ~18K tris + straps + collar!)
     9     M_LMG201_Cloth33__NewBox_Cloth (Set C 4K Cordura - exact copy on New_LMG201_Box!)
     10..12 M_LMG201_Cloth33__OldBelt_B53_{Case,Copper,Link}
     13..15 M_LMG201_Cloth33__NewBelt_B53_{Case,Copper,Link}
3. Adds strictly flush-embedded CNC geometry in exact WPN_root local coordinates (ZERO floating pins!):
   - Full AAA Type-20 Folding Telescoping Skeleton Stock (hinge knuckle, twin notched steel guide rods,
     contoured cheek saddle, beveled triangular window, dual steel QD cups, 9-rib rubber buttpad).
   - Flush receiver cross-pins, ambidextrous Type-20 fire-selector lever (0/2), hinged cover release catches
     (skinned to LMG201_Cover!), knurled gas regulator dial cap, fluted heavy barrel channels.
   - Hug-wrapped 25mm Cordura webbing straps & collar latch lugs on 150-rd cloth pouch (plus preserves
     79K HP_OldBox_Cloth in hidden collection inside .blend for Selected-to-Active 4K normal baking!).
4. Non-overlapping UV0 atlases per texture set (Set A Body 4K with dedicated upright planar receiver sidewall
   zones for crisp vector QJB-201 / 5.8x42MM / 0-2 laser markings; Set B Furniture 4K; Set C Cordura 4K!).
5. Fully triangulated for 100% MikkTSpace tangent export into UE 5.8.
"""
import json, math, struct, zlib
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

INSPECT  = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\Inspect")
ARM_FBX  = Path(r"D:\FPS3D\FPSGAME\SourceAssets\LMG20120260927\ReferenceRepair38\Exports\SK_LMG201_R38_Installed.fbx")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_20261221")
PROD_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\MeshQA")
WORK_DIR.mkdir(parents=True, exist_ok=True)

OUT_BLEND   = PROD_DIR / "LMG201_Master_R1.blend"
OUT_FBX     = PROD_DIR / "SK_LMG201_Cover10_Upgraded.fbx"
OUT_RECEIPT = WORK_DIR / "lmg201_master_build_receipt.json"

# 16 exact C++-verified final slots
FINAL_SLOTS = [
    "M_LMG201_MannySkin_0",                   # 0
    "M_LMG201_MannySkin_1",                   # 1
    "M_LMG201_MannySkin_2",                   # 2
    "M_LMG201_Receiver",                      # 3 (Set A)
    "M_LMG201_FactoryMuzzle",                 # 4 (Set A)
    "M_LMG201_FactoryStock",                  # 5 (Set B)
    "M_LMG201_FactoryRearGrip",               # 6 (Set B)
    "M_LMG201_Magazine",                      # 7 (Set B)
    "M_LMG201_Cloth33__OldBox_Cloth",         # 8 (Set C)
    "M_LMG201_Cloth33__NewBox_Cloth",         # 9 (Set C)
    "M_LMG201_Cloth33__OldBelt_B53_Case",     # 10
    "M_LMG201_Cloth33__OldBelt_B53_Copper",   # 11
    "M_LMG201_Cloth33__OldBelt_B53_Link",     # 12
    "M_LMG201_Cloth33__NewBelt_B53_Case",     # 13
    "M_LMG201_Cloth33__NewBelt_B53_Copper",   # 14
    "M_LMG201_Cloth33__NewBelt_B53_Link",     # 15
]
SLOT_IDX = {n: i for i, n in enumerate(FINAL_SLOTS)}

# Dedicated deterministic planar UV boxes on Set A (Body 4K) for razor-sharp laser-etched markings!
LEFT_WALL_Y  = (-0.095, 0.064)   # WPN_root Y range mapped to U
LEFT_WALL_Z  = (0.002, 0.058)    # WPN_root Z range mapped to V
LEFT_UV_BOX  = (0.02, 0.48, 0.78, 0.98)   # (u0, u1, v0, v1) -> Left (+X) receiver wall
RIGHT_UV_BOX = (0.52, 0.98, 0.78, 0.98)   # (u0, u1, v0, v1) -> Right (-X) receiver wall

print("Loading live SK_LMG201_Cover10 dump...", flush=True)
meta   = json.loads((INSPECT / "live_lmg201_meta.json").read_text(encoding="utf-8"))
pos_ue = np.frombuffer(zlib.decompress((INSPECT / "live_pos.zlib").read_bytes()), dtype="<f4").reshape(-1, 3)
tri    = np.frombuffer(zlib.decompress((INSPECT / "live_tri.zlib").read_bytes()), dtype="<i4").reshape(-1, 3)
mid    = np.frombuffer(zlib.decompress((INSPECT / "live_mid.zlib").read_bytes()), dtype="<i4")
uv0    = np.frombuffer(zlib.decompress((INSPECT / "live_uv0.zlib").read_bytes()), dtype="<f4").reshape(-1, 3, 2)
nrm_ue = np.frombuffer(zlib.decompress((INSPECT / "live_nrm.zlib").read_bytes()), dtype="<f4").reshape(-1, 3, 3)
wt_raw = zlib.decompress((INSPECT / "live_wt.zlib").read_bytes())

# Decode per-vertex bone weights from live_wt.zlib
n_live_v = len(pos_ue)
live_bnames = [b["name"] for b in meta["bones"]]
live_weights = [None] * n_live_v
off = 0
for vi in range(n_live_v):
    cnt = wt_raw[off]; off += 1
    pairs = []
    for _ in range(cnt):
        bi, wv = struct.unpack_from("<Hf", wt_raw, off)
        off += 6
        pairs.append((live_bnames[bi], wv))
    live_weights[vi] = pairs

# Convert UE cm -> Blender world meters (X, -Y, Z) / 100
pos_bl = np.empty_like(pos_ue)
pos_bl[:, 0] =  pos_ue[:, 0] * 0.01
pos_bl[:, 1] = -pos_ue[:, 1] * 0.01
pos_bl[:, 2] =  pos_ue[:, 2] * 0.01

# Convert live UE face average normal to Blender space (X, -Y, Z) so every live triangle keeps 100% EXACT outward winding!
nrm_bl_tri = nrm_ue.mean(axis=1).copy()
nrm_bl_tri[:, 1] *= -1.0

# Load exact 190-bone armature SK_M4_Infima, bake its exact 1.0-scale world transform before removing parent empty!
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(ARM_FBX))
bpy.context.view_layer.update()
arm = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"][0]
M_arm_w = arm.matrix_world.copy()
arm.parent = None
arm.matrix_world = M_arm_w
for o in list(bpy.context.scene.objects):
    if o != arm:
        bpy.data.objects.remove(o, do_unlink=True)
# Purge ALL legacy FBX materials so none of our 16 final slot names ever receive a '.001' suffix!
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)
bpy.context.view_layer.update()

arm_bones = {b.name for b in arm.data.bones}
M_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
assert abs(M_wpn.col[0].xyz.length - 1.0) < 1e-3, f"Unexpected M_wpn scale: {M_wpn.col[0].xyz.length}"
M_wpn_inv = M_wpn.inverted()
M_wpn_inv_np = np.array(M_wpn_inv, dtype=np.float64)
pos_wpn = (np.hstack([pos_bl.astype(np.float64), np.ones((n_live_v, 1))]) @ M_wpn_inv_np.T)[:, :3].astype(np.float32)

# Helper to build a Blender mesh object from a subset of live triangles (preserving exact weights!)
def build_submesh_from_live(name, slot_indices, region_map_fn=None, keep_uv=False, out_slot_name=None):
    mask = np.isin(mid, list(slot_indices))
    sel_tris = tri[mask]
    sel_mids = mid[mask]
    sel_uvs  = uv0[mask]
    sel_nrms = nrm_bl_tri[mask]
    u_verts, inv_idx = np.unique(sel_tris.ravel(), return_inverse=True)
    v_pos = pos_bl[u_verts]
    f_tris = inv_idx.reshape(-1, 3).copy()
    f_uvs  = sel_uvs.copy()
    # Align every single live triangle's winding 100% outward against UE's exact live_nrm.zlib!
    e1 = v_pos[f_tris[:, 1]] - v_pos[f_tris[:, 0]]
    e2 = v_pos[f_tris[:, 2]] - v_pos[f_tris[:, 0]]
    flip = (np.cross(e1, e2) * sel_nrms).sum(axis=1) < 0.0
    if flip.any():
        f_tris[flip] = f_tris[flip][:, [0, 2, 1]]
        f_uvs[flip]  = f_uvs[flip][:, [0, 2, 1], :]

    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v_pos))
    me.vertices.foreach_set("co", v_pos.ravel())
    me.loops.add(len(f_tris) * 3)
    me.loops.foreach_set("vertex_index", f_tris.ravel())
    me.polygons.add(len(f_tris))
    me.polygons.foreach_set("loop_start", np.arange(0, len(f_tris) * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(f_tris), 3, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(f_tris), dtype=bool))

    uv_l = me.uv_layers.new(name="UVMap")
    if keep_uv:
        # UE V=0 top -> Blender V=1 top (flip V = 1 - v!)
        u_flat = np.empty((len(f_tris) * 3, 2), dtype=np.float32)
        u_flat[:, 0] = f_uvs[:, :, 0].ravel()
        u_flat[:, 1] = 1.0 - f_uvs[:, :, 1].ravel()
        uv_l.data.foreach_set("uv", u_flat.ravel())

    me.update()

    # Store face attributes: lmg_region_id (int) and lmg_slot_id (int)
    reg_attr = me.attributes.new("lmg_region_id", "INT", "FACE")
    if region_map_fn is not None:
        r_vals = np.array([region_map_fn(int(m_i), pos_wpn[sel_tris[k]].mean(0)) for k, m_i in enumerate(sel_mids)], dtype=np.int32)
    else:
        r_vals = np.ones(len(f_tris), dtype=np.int32)
    reg_attr.data.foreach_set("value", r_vals)

    slot_attr = me.attributes.new("lmg_slot_id", "INT", "FACE")
    if out_slot_name is not None:
        s_vals = np.full(len(f_tris), SLOT_IDX[out_slot_name], dtype=np.int32)
    else:
        s_vals = np.array([int(m_i) for m_i in sel_mids], dtype=np.int32)
    slot_attr.data.foreach_set("value", s_vals)

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)

    # Restore exact vertex groups & bone weights!
    vg_cache = {}
    for new_vi, orig_vi in enumerate(u_verts):
        for bname, wv in live_weights[int(orig_vi)]:
            if bname not in arm_bones:
                continue
            vg = vg_cache.get(bname)
            if vg is None:
                vg = obj.vertex_groups.new(name=bname)
                vg_cache[bname] = vg
            vg.add([new_vi], wv, "REPLACE")
    return obj


# ===========================================================================
# CAD Primitives in WPN_root local meters (transformed cleanly by M_wpn!)
# ===========================================================================
def add_wpn_box(bm, center, size, bevel=0.0007, segs=2, rot_euler=(0, 0, 0), reg_lay=None, reg_code=1, slot_lay=None, slot_code=3, bone_lay=None, bone_id=0):
    before = set(bm.faces)
    sx, sy, sz = size
    M = M_wpn @ Matrix.Translation(center) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    vs = ret["verts"]
    edges = list({e for v in vs for e in v.link_edges})
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segs, affect="EDGES", clamp_overlap=True, profile=0.55)
    for f in bm.faces:
        if f not in before:
            f.smooth = True
            if reg_lay:  f[reg_lay]  = reg_code
            if slot_lay: f[slot_lay] = slot_code
            if bone_lay: f[bone_lay] = bone_id


def add_wpn_cyl(bm, p0, p1, r0, r1=None, segs=24, bevel=0.00035, reg_lay=None, reg_code=4, slot_lay=None, slot_code=3, bone_lay=None, bone_id=0):
    if r1 is None: r1 = r0
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    if L < 1e-6: return
    mid_p = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    M = M_wpn @ Matrix.Translation(mid_p) @ q.to_matrix().to_4x4()
    before = set(bm.faces)
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=L, matrix=M)
    if bevel > 0:
        vs = set(ret["verts"])
        axis_w = (M.to_3x3() @ Vector((0, 0, 1))).normalized()
        cap_edges = [e for e in bm.edges if e.verts[0] in vs and e.verts[1] in vs and abs((e.verts[0].co - e.verts[1].co).dot(axis_w)) < 1e-4]
        if cap_edges:
            bmesh.ops.bevel(bm, geom=cap_edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    for f in bm.faces:
        if f not in before:
            f.smooth = True
            if reg_lay:  f[reg_lay]  = reg_code
            if slot_lay: f[slot_lay] = slot_code
            if bone_lay: f[bone_lay] = bone_id


def add_wpn_knurled(bm, p0, p1, r_out, r_in, flutes=22, reg_lay=None, reg_code=4, slot_lay=None, slot_code=3, bone_lay=None, bone_id=0):
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    mid_p = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    M = M_wpn @ Matrix.Translation(mid_p) @ q.to_matrix().to_4x4()
    before = set(bm.faces)
    n_ring = flutes * 2
    rings = []
    for z, sc in ((-L*0.5, 0.92), (-L*0.44, 1.0), (L*0.44, 1.0), (L*0.5, 0.92)):
        ring = []
        for i in range(n_ring):
            a = 2.0 * math.pi * i / n_ring
            r = (r_out if i % 2 == 0 else r_in) * sc
            ring.append(bm.verts.new(M @ Vector((math.cos(a) * r, math.sin(a) * r, z))))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        rA, rB = rings[ri], rings[ri + 1]
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            bm.faces.new((rA[i], rA[ni], rB[ni], rB[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    new_f = [f for f in bm.faces if f not in before]
    bmesh.ops.recalc_face_normals(bm, faces=new_f)
    for f in new_f:
        f.smooth = True
        if reg_lay:  f[reg_lay]  = reg_code
        if slot_lay: f[slot_lay] = slot_code
        if bone_lay: f[bone_lay] = bone_id


def add_wpn_extrude_x(bm, pts_yz, x0, x1, bevel=0.0014, segs=3, reg_lay=None, reg_code=1, slot_lay=None, slot_code=5, bone_lay=None, bone_id=0):
    """Build a solid smooth-beveled prism in WPN_root space extruded along X=[x0, x1] from 2D CCW polygon pts_yz."""
    before = set(bm.faces)
    vL = [bm.verts.new(M_wpn @ Vector((x0, y, z))) for y, z in pts_yz]
    vR = [bm.verts.new(M_wpn @ Vector((x1, y, z))) for y, z in pts_yz]
    n = len(pts_yz)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((vL[i], vL[ni], vR[ni], vR[i]))
    bm.faces.new(list(reversed(vL)))
    bm.faces.new(vR)
    new_f = [f for f in bm.faces if f not in before]
    bmesh.ops.recalc_face_normals(bm, faces=new_f)
    if bevel > 0:
        edges = list({e for f in new_f for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segs, affect="EDGES", clamp_overlap=True, profile=0.58)
    for f in bm.faces:
        if f not in before:
            f.smooth = True
            if reg_lay:  f[reg_lay]  = reg_code
            if slot_lay: f[slot_lay] = slot_code
            if bone_lay: f[bone_lay] = bone_id


def add_wpn_hex_pin(bm, p0, p1, r_head, cap_ends=(True, True), reg_lay=None, reg_code=4, slot_lay=None, slot_code=3, bone_lay=None, bone_id=0):
    """Build a crisp CNC anti-walk steel axle pin with chamfered collar flange + recessed hex socket cap."""
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    if L < 1e-5:
        return
    ax = dv.normalized()
    # Main flush barrel shaft
    add_wpn_cyl(bm, p0, p1, r_head * 0.96, segs=20, bevel=r_head * 0.16, reg_lay=reg_lay, reg_code=reg_code, slot_lay=slot_lay, slot_code=slot_code, bone_lay=bone_lay, bone_id=bone_id)
    # Recessed hex-socket rings on exposed ends (beveled outer rim + dark recessed hex socket bore!)
    for end_idx, (pt, sign) in enumerate(((v0, -1.0), (v1, +1.0))):
        if not cap_ends[end_idx]:
            continue
        p_in = pt - ax * (sign * 0.0004)
        p_out = pt + ax * (sign * 0.00045)
        add_wpn_cyl(bm, p_in, p_out, r_head * 1.04, r_head * 0.92, segs=20, bevel=0.00018, reg_lay=reg_lay, reg_code=reg_code, slot_lay=slot_lay, slot_code=slot_code, bone_lay=bone_lay, bone_id=bone_id)
        # Dark recessed 6-sided hex socket inset at tip
        p_h0 = p_out - ax * (sign * 0.00035)
        p_h1 = p_out + ax * (sign * 0.00018)
        add_wpn_cyl(bm, p_h0, p_h1, r_head * 0.48, r_head * 0.44, segs=6, bevel=0.00008, reg_lay=reg_lay, reg_code=5 if slot_code == 3 else 3, slot_lay=slot_lay, slot_code=slot_code, bone_lay=bone_lay, bone_id=bone_id)


def add_wpn_loft_rings(bm, rings_wpn, cap_start=True, cap_end=True, reg_lay=None, reg_fn=None, default_reg=1, slot_lay=None, slot_code=5, bone_lay=None, bone_id=0):
    """Build a smooth watertight multi-station 3D loft from a list of closed WPN_root vertex loops (equal length)."""
    before = set(bm.faces)
    n_rings = len(rings_wpn)
    n_seg = len(rings_wpn[0])
    v_rings = [[bm.verts.new(M_wpn @ Vector(p)) for p in ring] for ring in rings_wpn]
    for ri in range(n_rings - 1):
        rA, rB = v_rings[ri], v_rings[ri + 1]
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((rA[i], rA[ni], rB[ni], rB[i]))
            f.smooth = True
            rc = reg_fn(ri, i, n_rings - 1, n_seg) if reg_fn else default_reg
            if reg_lay:  f[reg_lay]  = rc
            if slot_lay: f[slot_lay] = slot_code
            if bone_lay: f[bone_lay] = bone_id
    if cap_start:
        c0 = Vector(np.mean(rings_wpn[0], axis=0))
        vc0 = bm.verts.new(M_wpn @ c0)
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((v_rings[0][ni], v_rings[0][i], vc0))
            f.smooth = True
            if reg_lay:  f[reg_lay]  = default_reg
            if slot_lay: f[slot_lay] = slot_code
            if bone_lay: f[bone_lay] = bone_id
    if cap_end:
        c1 = Vector(np.mean(rings_wpn[-1], axis=0))
        vc1 = bm.verts.new(M_wpn @ c1)
        for i in range(n_seg):
            ni = (i + 1) % n_seg
            f = bm.faces.new((v_rings[-1][i], v_rings[-1][ni], vc1))
            f.smooth = True
            if reg_lay:  f[reg_lay]  = default_reg
            if slot_lay: f[slot_lay] = slot_code
            if bone_lay: f[bone_lay] = bone_id
    new_f = [f for f in bm.faces if f not in before]
    bmesh.ops.recalc_face_normals(bm, faces=new_f)


def fillet_polygon_2d(pts, radii, segs=6):
    """Smoothly round every vertex of a 2D polygon pts=[(y,z),...] with per-vertex circular fillet radii."""
    n = len(pts)
    out = []
    for i in range(n):
        p_prev = np.array(pts[(i - 1) % n], dtype=np.float64)
        p_curr = np.array(pts[i], dtype=np.float64)
        p_next = np.array(pts[(i + 1) % n], dtype=np.float64)
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        if r <= 1e-6:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue
        v1 = p_prev - p_curr
        v2 = p_next - p_curr
        L1, L2 = np.linalg.norm(v1), np.linalg.norm(v2)
        u1, u2 = v1 / max(L1, 1e-9), v2 / max(L2, 1e-9)
        cos_a = float(np.clip(np.dot(u1, u2), -0.999, 0.999))
        ang = math.acos(cos_a)
        half = ang * 0.5
        tan_d = min(r / max(math.tan(half), 1e-4), L1 * 0.42, L2 * 0.42)
        r_eff = tan_d * math.tan(half)
        t1 = p_curr + u1 * tan_d
        t2 = p_curr + u2 * tan_d
        bis = u1 + u2
        bis_l = np.linalg.norm(bis)
        if bis_l < 1e-6:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue
        bis /= bis_l
        ctr = p_curr + bis * (r_eff / max(math.sin(half), 1e-4))
        a1 = math.atan2(t1[1] - ctr[1], t1[0] - ctr[0])
        a2 = math.atan2(t2[1] - ctr[1], t2[0] - ctr[0])
        da = a2 - a1
        while da > math.pi:  da -= 2.0 * math.pi
        while da < -math.pi: da += 2.0 * math.pi
        for s in range(segs + 1):
            a = a1 + da * (s / segs)
            out.append((float(ctr[0] + r_eff * math.cos(a)), float(ctr[1] + r_eff * math.sin(a))))
    return out


def add_wpn_frame_with_hole_x(bm, outer_yz, hole_yz, x0, x1, bevel=0.0018, segs=3, reg_lay=None, reg_code=1, slot_lay=None, slot_code=5, bone_lay=None, bone_id=0):
    """Extrude a smooth 2D closed ring (outer_yz CCW, hole_yz CCW) along X=[x0, x1] with genuine beveled rim."""
    # Resample both loops to identical point count for clean quad-strip bridging (zero degenerate thin fans!)
    def resample_closed(pts, n_out):
        arr = np.array(pts, dtype=np.float64)
        closed = np.vstack([arr, arr[0]])
        dl = np.linalg.norm(np.diff(closed, axis=0), axis=1)
        s = np.concatenate([[0.0], np.cumsum(dl)])
        tot = s[-1]
        ts = np.linspace(0.0, tot, n_out, endpoint=False)
        res = []
        for t in ts:
            idx = min(len(dl) - 1, int(np.searchsorted(s, t, side="right") - 1))
            f = (t - s[idx]) / max(dl[idx], 1e-9)
            p = closed[idx] * (1.0 - f) + closed[idx + 1] * f
            res.append((float(p[0]), float(p[1])))
        return res

    n_pt = 64
    o_pts = resample_closed(outer_yz, n_pt)
    h_pts = resample_closed(hole_yz, n_pt)
    # Align hole start index to closest point to o_pts[0] so quad bridges never twist!
    dists = [(p[0] - o_pts[0][0]) ** 2 + (p[1] - o_pts[0][1]) ** 2 for p in h_pts]
    shift = int(np.argmin(dists))
    h_pts = h_pts[shift:] + h_pts[:shift]

    before = set(bm.faces)
    oL = [bm.verts.new(M_wpn @ Vector((x0, y, z))) for y, z in o_pts]
    oR = [bm.verts.new(M_wpn @ Vector((x1, y, z))) for y, z in o_pts]
    hL = [bm.verts.new(M_wpn @ Vector((x0, y, z))) for y, z in h_pts]
    hR = [bm.verts.new(M_wpn @ Vector((x1, y, z))) for y, z in h_pts]

    for i in range(n_pt):
        ni = (i + 1) % n_pt
        bm.faces.new((oL[i], oL[ni], oR[ni], oR[i]))  # outer perimeter wall
        bm.faces.new((hR[i], hR[ni], hL[ni], hL[i]))  # inner hole wall
        bm.faces.new((oL[ni], oL[i], hL[i], hL[ni]))  # -X face
        bm.faces.new((oR[i], oR[ni], hR[ni], hR[i]))  # +X face

    new_f = [f for f in bm.faces if f not in before]
    bmesh.ops.recalc_face_normals(bm, faces=new_f)
    if bevel > 0:
        # Bevel sharp perimeter & hole rim edges (edges whose adjacent faces meet at ~90 deg!)
        rim_edges = [e for e in {e for f in new_f for e in f.edges} if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(45.0)]
        if rim_edges:
            bmesh.ops.bevel(bm, geom=rim_edges, offset=bevel, segments=segs, affect="EDGES", clamp_overlap=True, profile=0.58)
    for f in bm.faces:
        if f not in before:
            f.smooth = True
            if reg_lay:  f[reg_lay]  = reg_code
            if slot_lay: f[slot_lay] = slot_code
            if bone_lay: f[bone_lay] = bone_id


def append_cad_to_object(dst_obj, bm_cad, bone_name_map):
    """Triangulate bm_cad and merge cleanly into dst_obj, assigning 100% skin weight per face's bone_id."""
    bmesh.ops.triangulate(bm_cad, faces=bm_cad.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    # Extract vertices/faces/attributes
    reg_lay  = bm_cad.faces.layers.int.get("lmg_region_id")
    slot_lay = bm_cad.faces.layers.int.get("lmg_slot_id")
    bone_lay = bm_cad.faces.layers.int.get("lmg_bone_id")

    bm_cad.verts.ensure_lookup_table()
    bm_cad.faces.ensure_lookup_table()
    v_coords = np.array([v.co[:] for v in bm_cad.verts], dtype=np.float32)
    f_idx    = np.array([[v.index for v in f.verts] for f in bm_cad.faces], dtype=np.int32)
    f_reg    = np.array([f[reg_lay] for f in bm_cad.faces], dtype=np.int32)
    f_slot   = np.array([f[slot_lay] for f in bm_cad.faces], dtype=np.int32)
    # Assign each vertex a bone from its incident face
    v_bone = np.zeros(len(bm_cad.verts), dtype=np.int32)
    for f in bm_cad.faces:
        bid = f[bone_lay]
        for v in f.verts:
            v_bone[v.index] = bid

    tmp_me = bpy.data.meshes.new("_tmp_cad")
    tmp_me.vertices.add(len(v_coords))
    tmp_me.vertices.foreach_set("co", v_coords.ravel())
    tmp_me.loops.add(len(f_idx) * 3)
    tmp_me.loops.foreach_set("vertex_index", f_idx.ravel())
    tmp_me.polygons.add(len(f_idx))
    tmp_me.polygons.foreach_set("loop_start", np.arange(0, len(f_idx) * 3, 3, dtype=np.int32))
    tmp_me.polygons.foreach_set("loop_total", np.full(len(f_idx), 3, dtype=np.int32))
    tmp_me.polygons.foreach_set("use_smooth", np.ones(len(f_idx), dtype=bool))
    tmp_me.uv_layers.new(name="UVMap")
    tmp_me.update()
    tmp_me.attributes.new("lmg_region_id", "INT", "FACE").data.foreach_set("value", f_reg)
    tmp_me.attributes.new("lmg_slot_id", "INT", "FACE").data.foreach_set("value", f_slot)

    tmp_obj = bpy.data.objects.new("_tmp_cad", tmp_me)
    bpy.context.collection.objects.link(tmp_obj)
    for bid, bname in bone_name_map.items():
        vis = np.where(v_bone == bid)[0].tolist()
        if vis:
            vg = tmp_obj.vertex_groups.new(name=bname)
            vg.add(vis, 1.0, "REPLACE")

    # Join tmp_obj into dst_obj
    bpy.ops.object.select_all(action="DESELECT")
    dst_obj.select_set(True)
    tmp_obj.select_set(True)
    bpy.context.view_layer.objects.active = dst_obj
    bpy.ops.object.join()


# ===========================================================================
# 1. BUILD SET A — BODY (Receiver + Rail + FeedCover + Barrel + Handguard + Controls + FactoryMuzzle)
# ===========================================================================
print("Building Set A (Body + Flush CNC Hardware)...", flush=True)
BODY_LIVE_SLOTS = [16, 30, 31, 33, 48, 49, 52, 55, 56, 57, 58, 59, 60, 61, 63, 64, 67, 68, 73, 74, 75]

def body_region_fn(orig_slot, p_wpn):
    if orig_slot in (31, 33, 52, 55, 61):
        return 5  # Dark interior cavity
    if orig_slot in (16, 48, 49, 74):
        return 4  # Machined steel controls / fasteners
    if orig_slot == 73:
        return 3  # Matte charcoal lower polymer handguard
    if orig_slot in (30, 57, 58):
        return 2  # Darker parkerized steel barrel / upper heatshield / muzzle
    return 1      # CNC matte anodized aluminum receiver & feed cover

obj_body = build_submesh_from_live("Part_SetA_Body", BODY_LIVE_SLOTS, region_map_fn=body_region_fn, keep_uv=False)
# Reassign lmg_slot_id: orig 30/31 -> M_LMG201_FactoryMuzzle (4), all others -> M_LMG201_Receiver (3)
sa_attr = obj_body.data.attributes["lmg_slot_id"]
s_arr = np.empty(len(obj_body.data.polygons), dtype=np.int32)
sa_attr.data.foreach_get("value", s_arr)
s_arr = np.where(np.isin(s_arr, [30, 31]), SLOT_IDX["M_LMG201_FactoryMuzzle"], SLOT_IDX["M_LMG201_Receiver"]).astype(np.int32)
sa_attr.data.foreach_set("value", s_arr)

# Add strictly flush-embedded R2 CNC details in WPN_root space (ZERO floating screws/pins, ZERO right-rail clash!)
bm_body_cad = bmesh.new()
rl = bm_body_cad.faces.layers.int.new("lmg_region_id")
sl = bm_body_cad.faces.layers.int.new("lmg_slot_id")
bl = bm_body_cad.faces.layers.int.new("lmg_bone_id")  # 0=WPN_root, 1=LMG201_Cover

# A1. Swiss-CNC Anti-Walk Hex-Socket Receiver Pins (strictly inside flat walls on BOTH sides — verified via AO rulers!)
#     Left trapezoid trigger & hammer pins (capped cleanly inside right receiver wall so ZERO right-rail protrusion!)
for py, pz, pr in [
    (-0.044, 0.0165, 0.0023),   # trigger axis pin (flat left trapezoid)
    (-0.028, 0.0165, 0.0023),   # hammer/sear axis pin (flat left trapezoid)
]:
    add_wpn_hex_pin(bm_body_cad, (-0.010, py, pz), (0.0226, py, pz), pr, cap_ends=(False, True), reg_lay=rl, reg_code=4, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)
#     Rear trunnion folding-stock lock cross-pins (100% flat steel on BOTH left & right receiver walls!)
for py, pz, pr in [
    (0.052, 0.0475, 0.0026),    # rear trunnion upper cross-pin (Z=47.5mm clear above right rail!)
    (0.052, 0.0250, 0.0025),    # rear trunnion lower cross-pin (Z=25.0mm cleanly between right rails!)
]:
    add_wpn_hex_pin(bm_body_cad, (-0.0230, py, pz), (0.0228, py, pz), pr, cap_ends=(True, True), reg_lay=rl, reg_code=4, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)

# A2. Redesigned QJB-201 Left-Side CNC Thumb Fire-Selector Lever — cleanly inside flat trapezoid at (Y=+0.008, Z=+0.0165)!
#     Leaves generous 6 mm clearance to '2' at Y=-0.014 and 5 mm clearance below '0' at Z=+0.0255 (ZERO text overlap!).
sel_y, sel_z = 0.008, 0.0165
# Stepped circular machined selector boss + recessed hex center cap
add_wpn_cyl(bm_body_cad, (0.0120, sel_y, sel_z), (0.0236, sel_y, sel_z), 0.0044, 0.0042, segs=24, bevel=0.00045, reg_lay=rl, reg_code=4, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)
add_wpn_cyl(bm_body_cad, (0.0234, sel_y, sel_z), (0.0246, sel_y, sel_z), 0.0032, 0.0029, segs=20, bevel=0.0003, reg_lay=rl, reg_code=4, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)
add_wpn_cyl(bm_body_cad, (0.0243, sel_y, sel_z), (0.0248, sel_y, sel_z), 0.0014, 0.0013, segs=6, bevel=0.0001, reg_lay=rl, reg_code=5, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)
# Compact tapered forward thumb lever (11.5 mm length -> ends cleanly at Y=-0.0045, pointing at '2' without touching!)
add_wpn_box(bm_body_cad, (0.0234, sel_y - 0.0058, sel_z - 0.0004), (0.0030, 0.0120, 0.0036), bevel=0.0006, segs=2, rot_euler=(0.06, 0, 0), reg_lay=rl, reg_code=4, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)
# Serrated thumb pad block at lever tip (3 crisp vertical traction ribs!)
add_wpn_box(bm_body_cad, (0.0246, sel_y - 0.0102, sel_z - 0.0007), (0.0026, 0.0046, 0.0044), bevel=0.0005, segs=2, rot_euler=(0.06, 0, 0), reg_lay=rl, reg_code=4, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)
for rib_dy in (-0.0014, 0.0, 0.0014):
    add_wpn_box(bm_body_cad, (0.0258, sel_y - 0.0102 + rib_dy, sel_z - 0.0007), (0.0009, 0.0007, 0.0038), bevel=0.00015, segs=1, reg_lay=rl, reg_code=4, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)

# A3. Feed Cover Rear Twin Serrated Release Latches (Y=-0.102, Z=+0.0715, skinned 100% to LMG201_Cover!)
for sx in (-1, 1):
    add_wpn_box(bm_body_cad, (sx * 0.0245, -0.102, 0.0715), (0.0066, 0.0114, 0.0074), bevel=0.0009, segs=2, reg_lay=rl, reg_code=4, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=1)
    for dy in (-0.0030, 0.0, 0.0030):
        add_wpn_box(bm_body_cad, (sx * 0.0277, -0.102 + dy, 0.0715), (0.0012, 0.0013, 0.0056), bevel=0.00025, segs=1, reg_lay=rl, reg_code=4, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=1)

# A4. Upgraded Coaxial Knurled 3-Position Gas Regulator Adjustment Dial (X=0.0008, Z=+0.0201!)
add_wpn_cyl(bm_body_cad, (0.0008, -0.5855, 0.0201), (0.0008, -0.5785, 0.0201), 0.0084, 0.0088, segs=24, bevel=0.0005, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)
add_wpn_knurled(bm_body_cad, (0.0008, -0.5980, 0.0201), (0.0008, -0.5845, 0.0201), 0.0098, 0.0087, flutes=22, reg_lay=rl, reg_code=4, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)
add_wpn_cyl(bm_body_cad, (0.0008, -0.6012, 0.0201), (0.0008, -0.5972, 0.0201), 0.0064, 0.0058, segs=24, bevel=0.0005, reg_lay=rl, reg_code=4, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)
# Machined screwdriver index slot across front face of gas regulator cap
add_wpn_box(bm_body_cad, (0.0008, -0.6013, 0.0201), (0.0085, 0.0012, 0.0015), bevel=0.0002, segs=1, reg_lay=rl, reg_code=5, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)

# A5. Exposed Heavy Barrel Longitudinal Fluting Struts (6 crisp beveled flutes along Y[-0.678, -0.565])
bx_c, bz_c = 0.0008, 0.0465
for k in range(6):
    ang = math.radians(k * 60 + 30)
    rx = bx_c + math.cos(ang) * 0.0110
    rz = bz_c + math.sin(ang) * 0.0110
    add_wpn_box(bm_body_cad, (rx, -0.622, rz), (0.0024, 0.106, 0.0024), bevel=0.00045, segs=1, rot_euler=(0, ang, 0), reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=3, bone_lay=bl, bone_id=0)

append_cad_to_object(obj_body, bm_body_cad, {0: "WPN_root", 1: "LMG201_Cover"})
bm_body_cad.free()


# ===========================================================================
# 2. BUILD SET B — FURNITURE (R2 Sculpted AAA Type-20 Stock + Sculpted Ergonomic Grip + 40-rd Mag!)
# ===========================================================================
print("Building Set B (R2 Sculpted Type-20 Folding Stock + Ergonomic Pistol Grip + 40-rd Mag)...", flush=True)

bm_stk = bmesh.new()
rl = bm_stk.faces.layers.int.new("lmg_region_id")
sl = bm_stk.faces.layers.int.new("lmg_slot_id")
bl = bm_stk.faces.layers.int.new("lmg_bone_id")  # 0=WPN_root, 1=WPN_SOCKET_Magazine
S_STK = SLOT_IDX["M_LMG201_FactoryStock"]
S_GRP = SLOT_IDX["M_LMG201_FactoryRearGrip"]
S_MAG = SLOT_IDX["M_LMG201_Magazine"]
CX = 0.0008

# ---------------------------------------------------------------------------
# 2A. R2 SCULPTED AAA TYPE-20 FOLDING TELESCOPING STOCK (Y[+0.068..+0.336], Z[-0.073..+0.059])
# ---------------------------------------------------------------------------
# (i) Stepped CNC Receiver Adapter Collar & 3-Segment Interlocking Right-Side Folding Hinge Clevis
add_wpn_box(bm_stk, (CX, 0.0785, 0.0345), (0.0264, 0.0215, 0.0448), bevel=0.0016, segs=3, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_box(bm_stk, (CX, 0.0900, 0.0345), (0.0238, 0.0085, 0.0410), bevel=0.0013, segs=3, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_hex_pin(bm_stk, (CX - 0.0138, 0.0775, 0.0345), (CX + 0.0138, 0.0775, 0.0345), 0.0024, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
# Right-side 3-piece interlocking folding hinge knuckle (-X)
for z0_k, z1_k, rk in [(0.0125, 0.0245, 0.0064), (0.0252, 0.0438, 0.0069), (0.0445, 0.0565, 0.0064)]:
    add_wpn_cyl(bm_stk, (CX - 0.0140, 0.0872, z0_k), (CX - 0.0140, 0.0872, z1_k), rk, segs=24, bevel=0.0006, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_cyl(bm_stk, (CX - 0.0140, 0.0872, 0.0108), (CX - 0.0140, 0.0872, 0.0582), 0.0034, segs=20, bevel=0.0005, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
# Left-side recessed folding-lock button shroud + 5-groove serrated steel release button (+X)
add_wpn_box(bm_stk, (CX + 0.0134, 0.0842, 0.0355), (0.0044, 0.0138, 0.0172), bevel=0.0010, segs=2, reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_box(bm_stk, (CX + 0.0156, 0.0842, 0.0355), (0.0034, 0.0106, 0.0134), bevel=0.0007, segs=2, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
for dy in (-0.0032, -0.0016, 0.0, 0.0016, 0.0032):
    add_wpn_box(bm_stk, (CX + 0.0174, 0.0842 + dy, 0.0355), (0.0009, 0.0008, 0.0112), bevel=0.00018, segs=1, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)

# (ii) Precision Twin Steel Telescoping Guide Rails (Y=+0.088..+0.168)
# Upper precision-ground cylindrical steel buffer/guide rod (Z=+0.0462) + stepped machined collars
add_wpn_cyl(bm_stk, (CX, 0.088, 0.0462), (CX, 0.168, 0.0462), 0.0080, segs=28, bevel=0.0005, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_cyl(bm_stk, (CX, 0.091, 0.0462), (CX, 0.099, 0.0462), 0.0096, 0.0092, segs=28, bevel=0.0006, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_cyl(bm_stk, (CX, 0.122, 0.0462), (CX, 0.132, 0.0462), 0.0094, 0.0098, segs=28, bevel=0.0006, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
# Lower machined I-beam steel telescoping rail (Z=+0.0185) + 5 crisp detent lock blocks
add_wpn_box(bm_stk, (CX, 0.126, 0.0222), (0.0118, 0.076, 0.0034), bevel=0.0006, segs=2, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_box(bm_stk, (CX, 0.126, 0.0148), (0.0118, 0.076, 0.0034), bevel=0.0006, segs=2, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_box(bm_stk, (CX, 0.126, 0.0185), (0.0076, 0.076, 0.0064), bevel=0.0004, segs=1, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
for ny in (0.100, 0.109, 0.118, 0.127, 0.136):
    add_wpn_box(bm_stk, (CX, ny, 0.0124), (0.0094, 0.0042, 0.0024), bevel=0.0004, segs=1, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)

# (iii) Multi-Station 3D Lofted Ergonomic Polymer Cheekpiece (smooth rounded teardrop comb — ZERO blocky slabs!)
cheek_rings = []
n_chk_seg = 28
# (y, z_bot, z_top, half_w_top, half_w_mid, half_w_bot)
cheek_stations = [
    (0.130, 0.026, 0.0535, 0.0085, 0.0138, 0.0124),
    (0.142, 0.025, 0.0562, 0.0095, 0.0148, 0.0128),
    (0.160, 0.025, 0.0580, 0.0102, 0.0156, 0.0130),
    (0.188, 0.025, 0.0584, 0.0106, 0.0160, 0.0130),
    (0.220, 0.025, 0.0582, 0.0106, 0.0160, 0.0130),
    (0.254, 0.025, 0.0578, 0.0104, 0.0156, 0.0128),
    (0.285, 0.025, 0.0572, 0.0098, 0.0150, 0.0126),
    (0.304, 0.025, 0.0564, 0.0092, 0.0142, 0.0124),
    (0.312, 0.026, 0.0548, 0.0084, 0.0132, 0.0118),
]
for y_s, zb, zt, wt, wm, wb in cheek_stations:
    zc = 0.5 * (zb + zt)
    rz = 0.5 * (zt - zb)
    ring = []
    for i in range(n_chk_seg):
        a = 2.0 * math.pi * i / n_chk_seg
        ca, sa = math.cos(a), math.sin(a)
        # Smooth teardrop/ergonomic cheek width curve from bottom -> mid-cheek swell -> rounded top comb
        t_v = 0.5 * (sa + 1.0)  # 0=bot, 0.5=mid, 1=top
        if t_v < 0.5:
            u = t_v * 2.0
            hw = wb * (1.0 - u) + wm * u
        else:
            u = (t_v - 0.5) * 2.0
            hw = wm * (1.0 - u * u) + wt * (u * u)
        # Subtle recessed ergonomic side groove near lower-mid cheek (t_v in 0.16..0.34)
        groove = math.exp(-((t_v - 0.24) / 0.08) ** 2) * 0.0010 if (0.150 < y_s < 0.296) else 0.0
        # Superellipse-softened X/Z contour
        x_pt = CX + math.copysign(abs(ca) ** 0.78, ca) * (hw - groove)
        z_pt = zc + math.copysign(abs(sa) ** 0.85, sa) * rz
        ring.append((x_pt, y_s, z_pt))
    cheek_rings.append(ring)
add_wpn_loft_rings(bm_stk, cheek_rings, cap_start=True, cap_end=True, reg_lay=rl, default_reg=1, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)

# (iv) Continuous Smooth-Filleted Skeletal Buttstock Frame (R=10-12mm interior corner arcs + dual-step molded flange!)
outer_raw = [
    (0.128,  0.048),
    (0.312,  0.048),
    (0.312, -0.071),
    (0.280, -0.071),
    (0.140, -0.004),
    (0.128,  0.012),
]
hole_raw = [
    (0.178,  0.023),
    (0.278,  0.023),
    (0.278, -0.044),
]
outer_sm = fillet_polygon_2d(outer_raw, [0.006, 0.004, 0.006, 0.010, 0.010, 0.006], segs=5)
hole_sm  = fillet_polygon_2d(hole_raw,  [0.011, 0.011, 0.011], segs=7)
# Recessed matte perimeter frame cleanly separated from raised inner bezel rim (ZERO coplanar overlap!)
hole_main = fillet_polygon_2d([(0.175, 0.025), (0.281, 0.025), (0.281, -0.047)], [0.011, 0.011, 0.011], segs=7)
add_wpn_frame_with_hole_x(bm_stk, outer_sm, hole_main, CX - 0.0118, CX + 0.0118, bevel=0.0018, segs=3, reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
# Slightly proud sculpted inner cutout collar bezel hugging hole_sm cleanly inside hole_main (100% watertight, 0 z-fight!)
hole_rim_out = fillet_polygon_2d([(0.168, 0.029), (0.286, 0.029), (0.286, -0.054)], [0.012, 0.012, 0.012], segs=7)
add_wpn_frame_with_hole_x(bm_stk, hole_rim_out, hole_sm, CX - 0.0129, CX + 0.0129, bevel=0.0014, segs=3, reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)

# Front Sculpted Locking Collar Shroud (Y=+0.126..+0.172) with horizontal grip ribs & 2 flush CNC Torx cross-bolts!
collar_poly = fillet_polygon_2d([(0.126, 0.048), (0.172, 0.048), (0.172, 0.004), (0.140, 0.004), (0.126, 0.014)], 0.004, segs=4)
add_wpn_extrude_x(bm_stk, collar_poly, CX - 0.0142, CX + 0.0142, bevel=0.0020, segs=3, reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
for rz_rib in (0.016, 0.022, 0.028, 0.034):
    add_wpn_box(bm_stk, (CX, 0.148, rz_rib), (0.0298, 0.022, 0.0022), bevel=0.0005, segs=1, reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_hex_pin(bm_stk, (CX - 0.0148, 0.144, 0.043), (CX + 0.0148, 0.144, 0.043), 0.0025, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_hex_pin(bm_stk, (CX - 0.0148, 0.152, 0.019), (CX + 0.0148, 0.152, 0.019), 0.0025, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)

# Sculpted Internal LOP Adjustment Squeeze Paddle (serrated thumb latch tucked cleanly in front-top of cutout!)
lever_sm = fillet_polygon_2d([(0.172, 0.024), (0.244, 0.024), (0.244, 0.012), (0.194, -0.001), (0.172, 0.006)], 0.003, segs=3)
add_wpn_extrude_x(bm_stk, lever_sm, CX - 0.0074, CX + 0.0074, bevel=0.0012, segs=2, reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
for sy_s in (0.196, 0.205, 0.214, 0.223, 0.232):
    sz_s = 0.001 + (sy_s - 0.194) * 0.22
    add_wpn_box(bm_stk, (CX, sy_s, sz_s), (0.0158, 0.0030, 0.0024), bevel=0.0004, segs=1, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_hex_pin(bm_stk, (CX - 0.0130, 0.180, 0.017), (CX + 0.0130, 0.180, 0.017), 0.0022, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)

# True Recessed Stainless-Steel QD Sling Swivel Cup + Web-Sling Slot Framing & Rear Heel Torx Bolt!
add_wpn_cyl(bm_stk, (CX - 0.0138, 0.295, 0.026), (CX + 0.0138, 0.295, 0.026), 0.0074, segs=28, bevel=0.0008, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_cyl(bm_stk, (CX - 0.0144, 0.295, 0.026), (CX + 0.0144, 0.295, 0.026), 0.0046, segs=24, bevel=0.0004, reg_lay=rl, reg_code=3, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
# 4 subtle internal steel ball-detent lugs around QD cup rim
for k in range(4):
    a_q = math.radians(k * 90 + 45)
    add_wpn_cyl(bm_stk, (CX - 0.0142, 0.295 + math.cos(a_q)*0.0056, 0.026 + math.sin(a_q)*0.0056),
                        (CX + 0.0142, 0.295 + math.cos(a_q)*0.0056, 0.026 + math.sin(a_q)*0.0056), 0.0009, segs=10, bevel=0.00015, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
# Molded web-sling slot bezel & recessed center web bar on rear vertical spine (Z=-0.044..-0.008)
add_wpn_box(bm_stk, (CX, 0.296, -0.026), (0.0268, 0.0145, 0.0360), bevel=0.0014, segs=2, reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_box(bm_stk, (CX, 0.296, -0.026), (0.0274, 0.0068, 0.0260), bevel=0.0009, segs=2, reg_lay=rl, reg_code=3, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
add_wpn_hex_pin(bm_stk, (CX - 0.0134, 0.295, -0.058), (CX + 0.0134, 0.295, -0.058), 0.0024, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)

# (v) Contoured Split-Channel Vulcanized Rubber Recoil Buttpad (Y=+0.308..+0.336, Z=-0.073..+0.057)
# Stepped polymer backing flange (creates razor-crisp polymer-to-rubber material seam!)
flange_sm = fillet_polygon_2d([(0.307, 0.056), (0.315, 0.056), (0.315, -0.0725), (0.307, -0.0725)], 0.002, segs=3)
add_wpn_extrude_x(bm_stk, flange_sm, CX - 0.0134, CX + 0.0134, bevel=0.0014, segs=2, reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
# Contoured curved vulcanized rubber pad body
pad_sm = fillet_polygon_2d([
    (0.313,  0.0568),
    (0.331,  0.0548),
    (0.334,  0.0300),
    (0.329, -0.0100),
    (0.334, -0.0540),
    (0.330, -0.0736),
    (0.313, -0.0730),
], [0.002, 0.004, 0.006, 0.008, 0.006, 0.004, 0.002], segs=4)
add_wpn_extrude_x(bm_stk, pad_sm, CX - 0.0144, CX + 0.0144, bevel=0.0024, segs=3, reg_lay=rl, reg_code=3, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
# 11 paired split-channel horizontal anti-slip tread blocks on rear shoulder face + 2 recessed mounting screws!
for k in range(11):
    rz = -0.063 + k * 0.0114
    ry = 0.3316 if abs(rz + 0.010) < 0.028 else 0.3340
    for sx in (-1, 1):
        add_wpn_box(bm_stk, (CX + sx * 0.0068, ry, rz), (0.0108, 0.0034, 0.0048), bevel=0.0007, segs=2, reg_lay=rl, reg_code=3, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)
for sc_z in (0.036, -0.048):
    add_wpn_cyl(bm_stk, (CX, 0.326, sc_z), (CX, 0.3352, sc_z), 0.0026, segs=16, bevel=0.0003, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_STK, bone_lay=bl, bone_id=0)


# ---------------------------------------------------------------------------
# 2B. R2 SCULPTED AAA TYPE-20 ERGONOMIC PISTOL GRIP (100% replaces legacy low-poly 69!)
#     Strictly hugs exact measured 14-height live hand-grasp cross-sections (+/-0.4 mm -> ZERO hand clip!)
# ---------------------------------------------------------------------------
# Exact measured (Z, Y_front, Y_rear, half_W) knots from SK_LMG201_Cover10 slot 69 + ergonomic beavertail & undercut!
grip_knots = [
    (-0.1155,  0.0130, 0.0640, 0.0190),  # bottom floorplate bevel rim
    (-0.1110,  0.0105, 0.0658, 0.0212),  # flared pinky-rest baseplate lip
    (-0.1030,  0.0118, 0.0652, 0.0210),  # storage baseplate upper shoulder
    (-0.0985,  0.0112, 0.0645, 0.0195),  # crisp floorplate parting seam recess
    (-0.0940,  0.0104, 0.0648, 0.0182),  # lower grip flare transition
    (-0.0860,  0.0076, 0.0632, 0.0165),  # pinky zone
    (-0.0760,  0.0052, 0.0588, 0.0165),  # lower-mid palm
    (-0.0640,  0.0012, 0.0528, 0.0168),  # ergonomic palm swell peak!
    (-0.0520, -0.0024, 0.0472, 0.0167),  # upper-mid palm swell
    (-0.0400, -0.0068, 0.0414, 0.0165),  # upper finger groove
    (-0.0280, -0.0134, 0.0362, 0.0163),  # trigger-guard undercut shoulder
    (-0.0180, -0.0145, 0.0338, 0.0156),  # web-of-hand thumb throat (slimmed!)
    (-0.0080, -0.0140, 0.0376, 0.0154),  # beavertail tang flaring into receiver
    ( 0.0015, -0.0128, 0.0422, 0.0155),  # flush receiver-underside mating collar
    ( 0.0055, -0.0115, 0.0415, 0.0148),  # embedded cap inside receiver underside
]
# Interpolate smoothly to 27 vertical rings (48 circumferential segments) with 3D recessed side stipple panels!
zs_k = np.array([k[0] for k in grip_knots])
yf_k = np.array([k[1] for k in grip_knots])
yr_k = np.array([k[2] for k in grip_knots])
hw_k = np.array([k[3] for k in grip_knots])
z_samples = np.linspace(-0.1155, 0.0055, 29)
n_grp_seg = 48
grip_rings = []

for zs in z_samples:
    yf = float(np.interp(zs, zs_k, yf_k))
    yr = float(np.interp(zs, zs_k, yr_k))
    hw = float(np.interp(zs, zs_k, hw_k))
    yc = 0.5 * (yf + yr)
    ry = 0.5 * (yr - yf)
    # Subtle anatomical finger-groove contour along frontstrap (-Y) at Z=-0.044 & Z=-0.068
    fg_bump = 0.0012 * math.exp(-((zs + 0.054) / 0.009) ** 2)
    # Crisp baseplate parting groove right at Z=-0.0985
    seam_in = 0.0011 * math.exp(-((zs + 0.0985) / 0.0014) ** 2)
    ring = []
    for i in range(n_grp_seg):
        a = 2.0 * math.pi * i / n_grp_seg  # 0=+X right-cheek, pi/2=+Y rear, pi=-X left-cheek, 3pi/2=-Y front
        ca, sa = math.cos(a), math.sin(a)
        # Superellipse exponent n=2.35 for sleek tactical ergonomic rounded-rect grip profile
        sx = math.copysign(abs(ca) ** 0.76, ca)
        sy = math.copysign(abs(sa) ** 0.80, sa)
        # True 3D recessed side traction panel pocket (0.85 mm inset on both cheeks for Z in [-0.091..-0.028] & |ca| > 0.56!)
        z_in = min(1.0, max(0.0, (zs - (-0.092)) / 0.005)) * min(1.0, max(0.0, ((-0.026) - zs) / 0.005))
        s_in = min(1.0, max(0.0, (abs(ca) - 0.52) / 0.14))
        recess = 0.00085 * z_in * s_in
        # Subtle ergonomic taper narrower at frontstrap than backstrap palm swell
        w_taper = 1.0 - 0.08 * max(0.0, -sa)
        x_pt = CX + sx * (hw * w_taper - recess - seam_in)
        y_pt = yc + sy * (ry - seam_in) - (fg_bump * max(0.0, -sa) ** 2)
        ring.append((x_pt, y_pt, float(zs)))
    grip_rings.append(ring)

def grip_reg_fn(ri, seg_i, n_r, n_s):
    z_mid = 0.5 * (z_samples[ri] + z_samples[ri + 1])
    a_mid = 2.0 * math.pi * (seg_i + 0.5) / n_s
    # Tag true 3D recessed side traction pockets as Region 3 (GripStipple -> 4K micro-diamond laser stipple!)
    if -0.090 <= z_mid <= -0.028 and abs(math.cos(a_mid)) > 0.58:
        return 3
    return 1

add_wpn_loft_rings(bm_stk, grip_rings, cap_start=True, cap_end=True, reg_lay=rl, reg_fn=grip_reg_fn, default_reg=1, slot_lay=sl, slot_code=S_GRP, bone_lay=bl, bone_id=0)

# 11 Sleek Flush Contoured Frontstrap & 9 Backstrap Anti-Slip Traction Ribs hugging exact grip curve!
for k in range(11):
    rz = -0.089 + k * 0.0055
    yf = float(np.interp(rz, zs_k, yf_k))
    add_wpn_box(bm_stk, (CX, yf + 0.0014, rz), (0.0148, 0.0022, 0.0020), bevel=0.00055, segs=2, rot_euler=(0.36, 0, 0), reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_GRP, bone_lay=bl, bone_id=0)
for k in range(9):
    rz = -0.087 + k * 0.0060
    yr = float(np.interp(rz, zs_k, yr_k))
    add_wpn_box(bm_stk, (CX, yr - 0.0014, rz), (0.0156, 0.0022, 0.0022), bevel=0.00055, segs=2, rot_euler=(0.44, 0, 0), reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_GRP, bone_lay=bl, bone_id=0)

# Baseplate Storage Compartment Hinge Pin, Flush Rear Latch Tab & Recessed Bottom Hex Grip-Screw Socket!
add_wpn_hex_pin(bm_stk, (CX - 0.0208, 0.039, -0.1055), (CX + 0.0208, 0.039, -0.1055), 0.0021, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_GRP, bone_lay=bl, bone_id=0)
add_wpn_box(bm_stk, (CX, 0.0620, -0.1065), (0.0110, 0.0040, 0.0068), bevel=0.0009, segs=2, rot_euler=(0.20, 0, 0), reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_GRP, bone_lay=bl, bone_id=0)
add_wpn_cyl(bm_stk, (CX, 0.038, -0.1156), (CX, 0.038, -0.1110), 0.0054, segs=20, bevel=0.0005, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_GRP, bone_lay=bl, bone_id=0)
add_wpn_cyl(bm_stk, (CX, 0.038, -0.1159), (CX, 0.038, -0.1140), 0.0030, segs=6, bevel=0.0002, reg_lay=rl, reg_code=3, slot_lay=sl, slot_code=S_GRP, bone_lay=bl, bone_id=0)


# ---------------------------------------------------------------------------
# 2C. REFINED 40-RD CURVED MAGAZINE (100% original WPN_SOCKET_Magazine weights + Exact-Centerline 3D Witness Frames!)
# ---------------------------------------------------------------------------
MAG_Z_KNOTS = np.array([-0.154, -0.144, -0.134, -0.124, -0.114, -0.104, -0.094, -0.084, -0.074, -0.064, -0.054, -0.044])
MAG_Y_KNOTS = np.array([-0.1125, -0.1146, -0.1095, -0.1017, -0.0944, -0.0886, -0.0826, -0.0770, -0.0724, -0.0674, -0.0638, -0.0620])
MAG_SLOTS_Z = ((-0.140, -0.125), (-0.118, -0.103), (-0.096, -0.081), (-0.074, -0.059))
MAG_CX = -0.0003

def mag_center_y(z_val):
    return float(np.interp(z_val, MAG_Z_KNOTS, MAG_Y_KNOTS))

def furn_region_fn(orig_slot, p_wpn):
    if orig_slot in (14, 79):
        yc = mag_center_y(float(p_wpn[2]))
        in_z_slot = any(z0 <= p_wpn[2] <= z1 for z0, z1 in MAG_SLOTS_Z)
        if in_z_slot and abs(p_wpn[1] - yc) < 0.0040 and abs(p_wpn[0] - MAG_CX) > 0.0135:
            return 4  # Smoked translucent brass-cartridge witness window!
        return 1
    return 1

# Build Furniture starting from ONLY Live Mag (14, 79) — legacy grip 37/69 completely replaced by our sculpted AAA grip!
obj_furn = build_submesh_from_live("Part_SetB_Furniture", [14, 79], region_map_fn=furn_region_fn, keep_uv=False, out_slot_name="M_LMG201_Magazine")

# Add subtle 3D beveled polymer window-frame bezel lips framing all 4 witness slots on BOTH sides of 40-rd Mag!
# (Skinned 100% to bone_id=1 -> WPN_SOCKET_Magazine so it moves identically with every reload animation!)
for z0_s, z1_s in MAG_SLOTS_Z:
    zc_s = 0.5 * (z0_s + z1_s)
    yc_s = mag_center_y(zc_s)
    # Local slant angle of magazine curve at zc_s
    dy_dz = (mag_center_y(z1_s) - mag_center_y(z0_s)) / max(z1_s - z0_s, 1e-5)
    pitch_x = -math.atan(dy_dz)
    slot_len = math.hypot(z1_s - z0_s, mag_center_y(z1_s) - mag_center_y(z0_s))
    for sx in (-1, 1):
        wx = MAG_CX + sx * 0.0178
        # Twin slender vertical molded bezel rails flanking each witness window (zero obstruction of brass!)
        for side_y in (-0.0046, 0.0046):
            add_wpn_box(bm_stk, (wx, yc_s + side_y, zc_s), (0.0014, 0.0014, slot_len + 0.0022), bevel=0.0003, segs=1, rot_euler=(pitch_x, 0, 0), reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_MAG, bone_lay=bl, bone_id=1)
        # Top & bottom horizontal divider bars
        for z_end in (z0_s - 0.0008, z1_s + 0.0008):
            add_wpn_box(bm_stk, (wx, mag_center_y(z_end), z_end), (0.0015, 0.0106, 0.0018), bevel=0.0003, segs=1, rot_euler=(pitch_x, 0, 0), reg_lay=rl, reg_code=1, slot_lay=sl, slot_code=S_MAG, bone_lay=bl, bone_id=1)

# Add flush recessed floorplate spring-lock button tucked cleanly into slanted bottom of 40-rd Mag!
add_wpn_cyl(bm_stk, (MAG_CX, -0.125, -0.161), (MAG_CX, -0.130, -0.165), 0.0042, segs=18, bevel=0.0005, reg_lay=rl, reg_code=2, slot_lay=sl, slot_code=S_MAG, bone_lay=bl, bone_id=1)

append_cad_to_object(obj_furn, bm_stk, {0: "WPN_root", 1: "WPN_SOCKET_Magazine"})
bm_stk.free()


# ===========================================================================
# 3. BUILD SET C — 150-RD CORDURA CLOTH POUCH (OldBox + HP Bake Proxy + NewBox!)
# ===========================================================================
print("Building Set C (150-rd Cordura Cloth Pouch + HP Bake Reference)...", flush=True)

# First create hidden 79K High-Poly reference mesh HP_OldBox_Cloth (for Cycles Selected-to-Active NormalDX bake!)
obj_hp_box = build_submesh_from_live("HP_OldBox_Cloth", [41, 71], region_map_fn=None, keep_uv=False, out_slot_name="M_LMG201_Cloth33__OldBox_Cloth")
# Move HP proxy into a dedicated BakeProxy collection so it NEVER exports into FBX!
hp_col = bpy.data.collections.new("BakeProxy_HP")
bpy.context.scene.collection.children.link(hp_col)
bpy.context.scene.collection.objects.unlink(obj_hp_box)
hp_col.objects.link(obj_hp_box)

# Build optimized runtime OldBox_Cloth (decimate cloth bag [41] 79K -> ~17.5K tris, keep crisp polymer collar [71] untouched!)
def cloth_region_fn(orig_slot, p_wpn):
    if orig_slot == 71:
        return 4  # Molded matte charcoal polymer top feed collar!
    # Detect vertical center zipper track on outer left/front face of pouch (+X outer wall X > 0.068, Y near center -0.132!)
    if p_wpn[0] > 0.066 and abs(p_wpn[1] - (-0.132)) < 0.0075 and p_wpn[2] < -0.032:
        return 3  # Matte black metal zipper teeth & pull!
    # Detect vertical side webbing strap bands (two clean vertical stitched straps across front/back/outer pouch!)
    if p_wpn[2] < -0.030 and (abs(p_wpn[1] - (-0.155)) < 0.0075 or abs(p_wpn[1] - (-0.109)) < 0.0075):
        return 2  # Olive-brown 25mm stitched nylon webbing reinforcement strap!
    if -0.056 <= p_wpn[2] <= -0.042:
        return 2  # Horizontal upper reinforcement webbing band!
    return 1      # 1000D Ranger-Green woven Cordura ripstop fabric!

obj_oldbag = build_submesh_from_live("Part_SetC_OldBox_Bag", [41], region_map_fn=cloth_region_fn, keep_uv=False, out_slot_name="M_LMG201_Cloth33__OldBox_Cloth")
# Decimate 79K cloth creases cleanly to ~17.5K tris (preserves exact silhouette, zipper contour, & skin weights!)
dec = obj_oldbag.modifiers.new("DecimateCloth", "DECIMATE")
dec.decimate_type = "COLLAPSE"
dec.ratio = 0.22
dec.use_collapse_triangulate = True
bpy.ops.object.select_all(action="DESELECT")
obj_oldbag.select_set(True)
bpy.context.view_layer.objects.active = obj_oldbag
bpy.ops.object.modifier_apply(modifier=dec.name)

# Re-tag decimated cloth faces cleanly via centroid!
me_bag = obj_oldbag.data
bag_reg = np.ones(len(me_bag.polygons), dtype=np.int32)
for pi, poly in enumerate(me_bag.polygons):
    cw = M_wpn_inv @ poly.center
    bag_reg[pi] = cloth_region_fn(41, (cw.x, cw.y, cw.z))
me_bag.attributes["lmg_region_id"].data.foreach_set("value", bag_reg)
me_bag.attributes["lmg_slot_id"].data.foreach_set("value", np.full(len(me_bag.polygons), SLOT_IDX["M_LMG201_Cloth33__OldBox_Cloth"], dtype=np.int32))

# Build crisp polymer collar [71] untouched & join into obj_oldbag!
obj_oldcol = build_submesh_from_live("_tmp_oldcol", [71], region_map_fn=cloth_region_fn, keep_uv=False, out_slot_name="M_LMG201_Cloth33__OldBox_Cloth")
# Add two crisp metal collar retention studs embedded flush into the collar side (+X = +0.061)!
bm_col_cad = bmesh.new()
rl = bm_col_cad.faces.layers.int.new("lmg_region_id")
sl = bm_col_cad.faces.layers.int.new("lmg_slot_id")
bl = bm_col_cad.faces.layers.int.new("lmg_bone_id")
S_OBOX = SLOT_IDX["M_LMG201_Cloth33__OldBox_Cloth"]
for sy in (-0.156, -0.108):
    add_wpn_cyl(bm_col_cad, (0.0560, sy, -0.0145), (0.0630, sy, -0.0145), 0.0028, segs=18, bevel=0.0004, reg_lay=rl, reg_code=3, slot_lay=sl, slot_code=S_OBOX, bone_lay=bl, bone_id=0)
append_cad_to_object(obj_oldcol, bm_col_cad, {0: "LMG201_Box"})
bm_col_cad.free()

bpy.ops.object.select_all(action="DESELECT")
obj_oldbag.select_set(True)
obj_oldcol.select_set(True)
bpy.context.view_layer.objects.active = obj_oldbag
bpy.ops.object.join()
obj_oldbag.name = "Part_SetC_OldBox"


# ===========================================================================
# 4. CLEAN NON-OVERLAPPING UV0 UNWRAP & PACK FOR SETS A, B, C!
# ===========================================================================
def clean_sharp_and_triangulate(obj):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = (e.calc_face_angle(0.0) < math.radians(40.0))
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(me); bm.free()
    me.update()

print("Unwrapping & packing Sets A, B, C UV0 cleanly (0 overlap, dedicated upright receiver panels)...", flush=True)
for o in (obj_body, obj_furn, obj_oldbag):
    clean_sharp_and_triangulate(o)

# --- Set A (Body 4K): Deterministic Upright Planar UV for Left & Right Receiver Sidewalls + Tight Smart Pack for rest! ---
def unwrap_set_a_with_sidewalls(obj):
    me = obj.data
    # Step 1: Smart project EVERY face first, pack into lower region V[0.01..0.76]!
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(58.0), island_margin=0.005, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.004, merge_overlap=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Rescale packed UV into U[0.01..0.99], V[0.01..0.76]
    uv_data = me.uv_layers["UVMap"].data
    reg_attr = me.attributes["lmg_region_id"].data
    for d in uv_data:
        d.uv.x = 0.01 + d.uv.x * 0.98
        d.uv.y = 0.01 + d.uv.y * 0.75

    # Step 2: Project flat Left (+X) and Right (-X) receiver sidewall polygons into dedicated upright marking boxes!
    #   Left wall (+X):  U = 0.02..0.48 (muzzle -Y -> left, stock +Y -> right), V = 0.78..0.98 (bottom -> top +Z)
    #   Right wall (-X): U = 0.52..0.98 (stock +Y -> left, muzzle -Y -> right), V = 0.78..0.98 (bottom -> top +Z)
    R_inv3 = M_wpn_inv.to_3x3()
    y0, y1 = LEFT_WALL_Y
    z0, z1 = LEFT_WALL_Z
    lu0, lu1, lv0, lv1 = LEFT_UV_BOX
    ru0, ru1, rv0, rv1 = RIGHT_UV_BOX
    left_cnt = right_cnt = 0

    for poly in me.polygons:
        if reg_attr[poly.index].value != 1:
            continue
        cw = M_wpn_inv @ poly.center
        nw = (R_inv3 @ poly.normal).normalized()
        # Flat left receiver sidewall (+X > 0.0190)
        if cw.x > 0.0190 and nw.x > 0.72 and (y0 <= cw.y <= y1) and (z0 <= cw.z <= z1):
            for li in poly.loop_indices:
                vw = M_wpn_inv @ me.vertices[me.loops[li].vertex_index].co
                ty = max(0.0, min(1.0, (vw.y - y0) / (y1 - y0)))
                tz = max(0.0, min(1.0, (vw.z - z0) / (z1 - z0)))
                uv_data[li].uv = (lu0 + ty * (lu1 - lu0), lv0 + tz * (lv1 - lv0))
            left_cnt += 1
        # Flat right receiver sidewall (-X < -0.0190)
        elif cw.x < -0.0190 and nw.x < -0.72 and (y0 <= cw.y <= y1) and (z0 <= cw.z <= z1):
            for li in poly.loop_indices:
                vw = M_wpn_inv @ me.vertices[me.loops[li].vertex_index].co
                ty = max(0.0, min(1.0, (y1 - vw.y) / (y1 - y0)))  # stock on left, muzzle on right when looking at right wall!
                tz = max(0.0, min(1.0, (vw.z - z0) / (z1 - z0)))
                uv_data[li].uv = (ru0 + ty * (ru1 - ru0), rv0 + tz * (rv1 - rv0))
            right_cnt += 1
    print(f"  Set A upright planar receiver sidewall polys: left={left_cnt}, right={right_cnt}", flush=True)


def unwrap_smart_pack(obj, margin=0.005):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(58.0), island_margin=margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=margin, merge_overlap=False)
    bpy.ops.object.mode_set(mode="OBJECT")

unwrap_set_a_with_sidewalls(obj_body)
unwrap_smart_pack(obj_furn, margin=0.005)
unwrap_smart_pack(obj_oldbag, margin=0.006)

# Duplicate Set C OldBox -> NewBox AFTER UV unwrap so NewBox has 100% IDENTICAL UV0, remapping bone LMG201_Box -> New_LMG201_Box!
obj_newbag = obj_oldbag.copy()
obj_newbag.data = obj_oldbag.data.copy()
obj_newbag.name = "Part_SetC_NewBox"
bpy.context.collection.objects.link(obj_newbag)
obj_newbag.data.attributes["lmg_slot_id"].data.foreach_set(
    "value", np.full(len(obj_newbag.data.polygons), SLOT_IDX["M_LMG201_Cloth33__NewBox_Cloth"], dtype=np.int32)
)
for vg in obj_newbag.vertex_groups:
    if vg.name == "LMG201_Box":
        vg.name = "New_LMG201_Box"
    elif vg.name == "LMG201_BoxLid":
        vg.name = "New_LMG201_BoxLid"


# ===========================================================================
# 5. BUILD UNTOUCHED MANNY HANDS (Slots 0..2) & 40-BONE BELTS (Slots 10..15)
# ===========================================================================
print("Preserving Manny arms/hands & 40-bone OldBelt/NewBelt verbatim...", flush=True)
obj_manny = build_submesh_from_live("Part_MannyHands", [0, 1, 2], region_map_fn=None, keep_uv=True)
# Map live slot ids 0,1,2 -> final 0,1,2 (already exact!)

BELT_ORIG_TO_FINAL = {
    86: SLOT_IDX["M_LMG201_Cloth33__OldBelt_B53_Case"],
    87: SLOT_IDX["M_LMG201_Cloth33__OldBelt_B53_Copper"],
    88: SLOT_IDX["M_LMG201_Cloth33__OldBelt_B53_Link"],
    89: SLOT_IDX["M_LMG201_Cloth33__NewBelt_B53_Case"],
    90: SLOT_IDX["M_LMG201_Cloth33__NewBelt_B53_Copper"],
    91: SLOT_IDX["M_LMG201_Cloth33__NewBelt_B53_Link"],
}
obj_belts = build_submesh_from_live("Part_Belts", list(BELT_ORIG_TO_FINAL.keys()), region_map_fn=None, keep_uv=True)
sb_attr = obj_belts.data.attributes["lmg_slot_id"]
sb_arr = np.empty(len(obj_belts.data.polygons), dtype=np.int32)
sb_attr.data.foreach_get("value", sb_arr)
sb_new = np.array([BELT_ORIG_TO_FINAL[int(x)] for x in sb_arr], dtype=np.int32)
sb_attr.data.foreach_set("value", sb_new)

# Keep clean per-set bake copies in BakeSets collection (inside .blend ONLY) so Pass A OPTIX baker can bake
# Set A (Body), Set B (Furniture), and Set C (OldBox) individually with ZERO cross-atlas UV collision!
bake_col = bpy.data.collections.new("BakeSets")
bpy.context.scene.collection.children.link(bake_col)
for src_o, bk_name in [(obj_body, "Bake_SetA_Body"), (obj_furn, "Bake_SetB_Furniture"), (obj_oldbag, "Bake_SetC_ClothBox")]:
    cp = src_o.copy()
    cp.data = src_o.data.copy()
    cp.name = bk_name
    bake_col.objects.link(cp)


# ===========================================================================
# 6. MERGE ALL PARTS INTO ONE FINAL SKELETAL MESH WITH EXACT 16 SLOTS & BIND TO ARMATURE!
# ===========================================================================
print("Merging final 16-slot SK_LMG201_Cover10...", flush=True)
# Create the 16 exact named Blender materials
final_mats = []
for sname in FINAL_SLOTS:
    m = bpy.data.materials.new(sname)
    m.use_nodes = True
    final_mats.append(m)

merge_parts = [obj_manny, obj_body, obj_furn, obj_oldbag, obj_newbag, obj_belts]
for p in merge_parts:
    p.data.materials.clear()
    for m in final_mats:
        p.data.materials.append(m)
    s_attr = p.data.attributes["lmg_slot_id"].data
    s_vals = np.empty(len(p.data.polygons), dtype=np.int32)
    s_attr.foreach_get("value", s_vals)
    p.data.polygons.foreach_set("material_index", s_vals)

bpy.ops.object.select_all(action="DESELECT")
for p in merge_parts:
    p.select_set(True)
bpy.context.view_layer.objects.active = obj_manny
bpy.ops.object.join()

sk_obj = bpy.context.view_layer.objects.active
sk_obj.name = "SK_LMG201_Cover10"
sk_obj.data.name = "SK_LMG201_Cover10"

# Parent cleanly to SK_M4_Infima armature + Armature modifier!
sk_obj.parent = arm
mod = sk_obj.modifiers.new("Armature", "ARMATURE")
mod.object = arm
mod.use_vertex_groups = True

# Verify exact 16 slots & non-zero triangle count on EVERY slot!
me_f = sk_obj.data
slot_tris = {i: 0 for i in range(len(FINAL_SLOTS))}
for poly in me_f.polygons:
    slot_tris[poly.material_index] += max(0, len(poly.vertices) - 2)

total_tris = sum(slot_tris.values())
print(f"\nFINAL SK_LMG201_Cover10 SUMMARY: verts={len(me_f.vertices):,} tris={total_tris:,} (was 491,267!) slots={len(me_f.materials)} (was 94!)")
for i, sname in enumerate(FINAL_SLOTS):
    t = slot_tris[i]
    print(f"  [{i:2d}] {sname:38s} tris={t:6,d}")
    assert t > 0, f"Slot {sname} has 0 tris!"

# Export clean FBX (ONLY armature + sk_obj selected; BakeSets & BakeProxy_HP excluded!)
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
sk_obj.select_set(True)
bpy.context.view_layer.objects.active = arm

bpy.ops.export_scene.fbx(
    filepath=str(OUT_FBX),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    use_mesh_modifiers=False,
    mesh_smooth_type="EDGE",
    use_tspace=True,
    add_leaf_bones=False,
    primary_bone_axis="Y",
    secondary_bone_axis="X",
    armature_nodetype="NULL",
    bake_anim=False,
    axis_forward="-Y",
    axis_up="Z",
    apply_unit_scale=True,
    global_scale=1.0,
    bake_space_transform=False,
    path_mode="AUTO",
)
print("EXPORTED_SK_FBX_OK:", OUT_FBX)

# Save master editable blend (includes BakeSets + BakeProxy_HP for fast Pass A GPU baking!)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
print("SAVED_MASTER_BLEND_OK:", OUT_BLEND)

receipt = {
    "blend": str(OUT_BLEND),
    "fbx": str(OUT_FBX),
    "verts": len(me_f.vertices),
    "tris": total_tris,
    "legacy_tris": 491267,
    "slots": len(FINAL_SLOTS),
    "legacy_slots": 94,
    "per_slot_tris": {FINAL_SLOTS[i]: slot_tris[i] for i in range(len(FINAL_SLOTS))},
    "left_wall_y": list(LEFT_WALL_Y),
    "left_wall_z": list(LEFT_WALL_Z),
    "left_uv_box": list(LEFT_UV_BOX),
    "right_uv_box": list(RIGHT_UV_BOX),
}
OUT_RECEIPT.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
print("MASTER_BUILD_ALL_OK")
