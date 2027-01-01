"""Use the optimized four-part Deadeye master and standard 7-round donor directly. Adapted from step10a."""
import json
import math
from pathlib import Path
import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from hg_inputs import workspace
REF_DIR, OUT_ROOT, SRC_BAKED, MAG_BLEND = workspace("deadeye")
OUT_FBX_RIGS = OUT_ROOT / "FBX_Rigs"
OUT_FBX_GRIP = OUT_ROOT / "FBX_Grip"
OUT_FBX_RIGS.mkdir(parents=True, exist_ok=True)
OUT_FBX_GRIP.mkdir(parents=True, exist_ok=True)

OPT_MASTER_BLEND = OUT_ROOT / "M1911_DE_OptMaster.blend"
OPT_GRIP_BLEND = OUT_ROOT / "SM_M1911_DeadeyeGrip_Opt_Editable.blend"
DONOR_BLEND = OUT_ROOT / "DeadeyeBounty_OptParts_Donor.blend"


def tri_count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def apply_mod(obj, mod):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def triangulate_keep_normals(obj):
    if all(len(p.vertices) == 3 for p in obj.data.polygons):
        return
    mt = obj.modifiers.new("TriKeepN", "TRIANGULATE")
    mt.quad_method = "BEAUTY"
    mt.ngon_method = "BEAUTY"
    mt.keep_custom_normals = True
    apply_mod(obj, mt)


def build_hp_bvh(hp_obj):
    hm = hp_obj.data
    hm.calc_loop_triangles()
    hp_cn = hm.corner_normals
    hp_uv = hm.uv_layers[0].data if hm.uv_layers else None
    verts_h = [v.co.copy() for v in hm.vertices]
    tris_h = []
    tri_norms = []
    tri_cns = []
    tri_uvs = []
    for lt in hm.loop_triangles:
        v0, v1, v2 = lt.vertices
        l0, l1, l2 = lt.loops
        tris_h.append((v0, v1, v2))
        tri_norms.append(lt.normal.copy())
        tri_cns.append((hp_cn[l0].vector.copy(), hp_cn[l1].vector.copy(), hp_cn[l2].vector.copy()))
        if hp_uv:
            tri_uvs.append((hp_uv[l0].uv.copy(), hp_uv[l1].uv.copy(), hp_uv[l2].uv.copy()))
        else:
            tri_uvs.append(None)
    bvh = BVHTree.FromPolygons(verts_h, tris_h)
    return bvh, verts_h, tris_h, tri_norms, tri_cns, tri_uvs


def bary_weights(loc, a, b, c):
    v0v1 = b - a
    v0v2 = c - a
    v0p = loc - a
    d00 = v0v1.dot(v0v1)
    d01 = v0v1.dot(v0v2)
    d11 = v0v2.dot(v0v2)
    d20 = v0p.dot(v0v1)
    d21 = v0p.dot(v0v2)
    denom = d00 * d11 - d01 * d01
    if abs(denom) > 1e-18:
        bw = (d11 * d20 - d01 * d21) / denom
        cw = (d00 * d21 - d01 * d20) / denom
        aw = 1.0 - bw - cw
        aw = max(0.0, min(1.0, aw))
        bw = max(0.0, min(1.0, bw))
        cw = max(0.0, min(1.0, cw))
        s = aw + bw + cw
        if s > 1e-9:
            return aw / s, bw / s, cw / s
    return 1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0


def project_same_facing_uvs(dst_obj, hp_pack, search_r=0.0025):
    """For uniform/micro-primitive parts collapsed directly: project EVERY face's loop UVs onto the
    single nearest same-facing HP triangle's UV island so zero triangle can ever bridge two atlas islands."""
    bvh, verts_h, tris_h, tri_norms, _, tri_uvs = hp_pack
    dm = dst_obj.data
    if not dm.uv_layers:
        return
    d_uv = dm.uv_layers[0].data
    for p in dm.polygons:
        pn = p.normal
        # Pick best same-facing HP triangle for the polygon centroid
        hits = bvh.find_nearest_range(p.center, search_r)
        best_t = None
        best_sc = 1e9
        for loc, _, tidx, dist in hits:
            dn = pn.dot(tri_norms[tidx])
            if dn < 0.25:
                continue
            sc = dist + (1.0 - dn) * 0.0005
            if sc < best_sc:
                best_sc = sc
                best_t = tidx
        if best_t is None:
            loc, _, tidx, _ = bvh.find_nearest(p.center)
            best_t = tidx
        if best_t is None or tri_uvs[best_t] is None:
            continue
        i0, i1, i2 = tris_h[best_t]
        a, b, c = verts_h[i0], verts_h[i1], verts_h[i2]
        u0, u1, u2 = tri_uvs[best_t]
        # Project each vertex onto triangle plane (clamped inside the single HP triangle's UV!)
        for li in p.loop_indices:
            vco = dm.vertices[dm.loops[li].vertex_index].co
            aw, bw, cw = bary_weights(vco, a, b, c)
            d_uv[li].uv = u0 * aw + u1 * bw + u2 * cw


def same_facing_normal_transfer(dst_obj, hp_pack, search_r=0.0015, check_uv=True, sharp_deg=36.0, inward_m=0.00015, min_dot=0.84):
    """Exact same-facing BVH barycentric custom-normal transfer with guaranteed dot(p.normal, loop_n) > 0."""
    bvh, verts_h, tris_h, tri_norms, tri_cns, tri_uvs = hp_pack
    dm = dst_obj.data
    for p in dm.polygons:
        p.use_smooth = True
    d_uv = dm.uv_layers[0].data if (check_uv and dm.uv_layers) else None
    out_normals = [None] * len(dm.loops)
    cos_sharp = math.cos(math.radians(sharp_deg))

    v2p = [[] for _ in range(len(dm.vertices))]
    for pi, p in enumerate(dm.polygons):
        for vi in p.vertices:
            v2p[vi].append(pi)

    for p in dm.polygons:
        pn = p.normal
        pc = p.center
        for li in p.loop_indices:
            vi = dm.loops[li].vertex_index
            vco = dm.vertices[vi].co
            if inward_m > 0.0:
                to_c = pc - vco
                to_len = to_c.length
                q = vco + to_c * (min(inward_m, to_len * 0.25) / to_len) if to_len > 1e-8 else vco
            else:
                q = vco
            uv_d = d_uv[li].uv if d_uv else None
            hits = bvh.find_nearest_range(q, search_r)
            best_n = None
            best_score = 1e9
            for loc, _, tidx, dist in hits:
                hn = tri_norms[tidx]
                dn = pn.dot(hn)
                if dn < min_dot:
                    continue
                uv_pen = 0.0
                if uv_d is not None and tri_uvs[tidx] is not None:
                    u0, u1, u2 = tri_uvs[tidx]
                    uc = (u0 + u1 + u2) / 3.0
                    du = (uv_d - uc).length
                    if du > 0.14:
                        continue
                    uv_pen = du * 0.002
                score = dist + uv_pen + (1.0 - dn) * 0.0005
                if score < best_score:
                    i0, i1, i2 = tris_h[tidx]
                    aw, bw, cw = bary_weights(loc, verts_h[i0], verts_h[i1], verts_h[i2])
                    n0, n1, n2 = tri_cns[tidx]
                    ni = n0 * aw + n1 * bw + n2 * cw
                    if ni.length > 1e-6:
                        ni.normalize()
                        if ni.dot(pn) >= max(0.45, min_dot - 0.04):
                            best_score = score
                            best_n = ni
            if best_n is not None:
                out_normals[li] = best_n
            else:
                acc = Vector((0.0, 0.0, 0.0))
                for npi in v2p[vi]:
                    np = dm.polygons[npi]
                    if np.normal.dot(pn) >= cos_sharp:
                        acc += np.normal * max(np.area, 1e-9)
                n_fb = acc.normalized() if acc.length > 1e-9 else pn.copy()
                if n_fb.dot(pn) < max(0.45, min_dot - 0.04):
                    n_fb = pn.copy()
                out_normals[li] = n_fb
    dm.normals_split_custom_set(out_normals)
    # Post-verify: guarantee zero negative dot products even on micro-sliver vertices
    cn = dm.corner_normals
    fix = False
    for p in dm.polygons:
        pn = p.normal
        if pn.length < 1e-6:
            continue
        for li in p.loop_indices:
            if pn.dot(cn[li].vector) < 0.05:
                p.use_smooth = False
                out_normals[li] = pn.copy()
                fix = True
    if fix:
        dm.normals_split_custom_set(out_normals)


bpy.ops.wm.open_mainfile(filepath=str(SRC_BAKED), load_ui=False, use_scripts=False)
walnut = bpy.data.objects["DE_Walnut_Merged"]
grip_copy = walnut.copy()
grip_copy.data = walnut.data.copy()
grip_copy.name = "SM_M1911_DeadeyeGrip"
bpy.context.collection.objects.link(grip_copy)

m_iv = bpy.data.materials.get("M_N9DE_Ivory") or bpy.data.materials.new("M_N9DE_Ivory")
grip_copy.data.materials.clear()
grip_copy.data.materials.append(m_iv)
for p in grip_copy.data.polygons:
    p.material_index = 0
grip_copy.vertex_groups.clear()

bpy.ops.object.select_all(action="DESELECT")
grip_copy.select_set(True)
bpy.context.view_layer.objects.active = grip_copy
bpy.data.libraries.write(str(OPT_GRIP_BLEND), {grip_copy}, fake_user=True)

grip_hp_pack = build_hp_bvh(grip_copy)
grip_lods = []
for li, r in enumerate([1.0, 0.50, 0.25, 0.125]):
    lod_obj = grip_copy.copy()
    lod_obj.data = grip_copy.data.copy()
    lod_obj.name = f"SM_M1911_DeadeyeGrip_LOD{li}"
    bpy.context.collection.objects.link(lod_obj)
    if r < 0.99:
        md = lod_obj.modifiers.new("LODDec", "DECIMATE")
        md.decimate_type = "COLLAPSE"
        md.ratio = r
        md.use_collapse_triangulate = True
        apply_mod(lod_obj, md)
        triangulate_keep_normals(lod_obj)
        project_same_facing_uvs(lod_obj, grip_hp_pack, search_r=0.004)
        same_facing_normal_transfer(lod_obj, grip_hp_pack, search_r=0.003, check_uv=False, sharp_deg=40.0, inward_m=0.0, min_dot=0.45)
    out_fbx = OUT_FBX_GRIP / f"SM_M1911_DeadeyeGrip_LOD{li}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    lod_obj.select_set(True)
    bpy.context.view_layer.objects.active = lod_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx), use_selection=True, object_types={"MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE",
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    t_cnt = tri_count(lod_obj)
    grip_lods.append({"lod": li, "tris": t_cnt, "file": str(out_fbx)})
    print(f"[GRIP LOD{li}] tris={t_cnt} -> {out_fbx.name}", flush=True)
    bpy.data.objects.remove(lod_obj, do_unlink=True)

bpy.data.objects.remove(grip_copy, do_unlink=True)

# Rename optimized donor objects cleanly for pristine 6-rig transplant
SLOT_MAP = {
    "DE_Crown_Merged": "M_N9_Crown",
    "DE_Chassis_Merged": "M_N9_Chassis",
    "DE_Walnut_Merged": "M_N9_Walnut",
    "DE_Pips_Merged": "M_N9_DeadeyePips",
}
donor_names = []
for src_nm, slot_nm in SLOT_MAP.items():
    o = bpy.data.objects[src_nm]
    o.name = f"DE_OPT_{slot_nm}"
    donor_names.append(o.name)
bpy.data.libraries.write(str(DONOR_BLEND), {bpy.data.objects[n] for n in donor_names}, fake_user=True)

# =============================================================================
# 3. Rebuild ALL 6 Deadeye Bounty SkeletalMesh FBXs from Pristine UE RefExport Rigs
#    + 19.20-deg Coaxial M1911_Native7_Aligned Magazine
#    + EXACT UV.x = (k+0.5)/7.0 Tally Pip Encoding (CRITICAL for M_N9DE_TallyPips!)
# =============================================================================
def root_matrix(arm, name="WPN_root"):
    b = arm.data.bones.get(name)
    return arm.matrix_world @ b.matrix_local


DE_RIGS = [
    ("SK_N9_DeadeyeBounty_Manny",       REF_DIR / "SK_N9_Manny.fbx"),
    ("SK_N9_DeadeyeBounty_Left",        REF_DIR / "SK_N9_Left.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_r",      REF_DIR / "SK_Dual_N9_r.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_l",      REF_DIR / "SK_Dual_N9_l.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_r", REF_DIR / "SK_Dual_N9_MW19_r.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_l", REF_DIR / "SK_Dual_N9_MW19_l.fbx"),
]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(DE_RIGS[0][1]), use_custom_normals=True, ignore_leaf_bones=False)
arm0 = next(o for o in bpy.data.objects if o.type == "ARMATURE")
ROOT_SINGLE = root_matrix(arm0).copy()

REPLACED_SLOTS = ("M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_Magazine")
EXPECTED_PIP_UVX = [round((k + 0.5) / 7.0, 3) for k in range(7)]
rig_receipts = {}

for out_stem, src_fbx in DE_RIGS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx), use_custom_normals=True, ignore_leaf_bones=False)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    ref = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    bones = {b.name for b in arm.data.bones}
    morphs_before = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0

    live_slots = [
        "M_N9_Manny_UpperArm", "M_N9_Manny_Forearm", "M_N9_Manny_Hand",
        "M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_Magazine", "M_N9_ReserveMagazine",
    ][:len(ref.data.materials)]
    for i, m in enumerate(ref.data.materials):
        if m is not None and i < len(live_slots):
            m.name = live_slots[i]
    mat_by_slot = {m.name: m for m in ref.data.materials if m}

    # Remove factory gun faces (keep pristine arms + 40/8 MorphTargets + ReserveMagazine!)
    bpy.ops.object.select_all(action="DESELECT")
    ref.select_set(True)
    bpy.context.view_layer.objects.active = ref
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bme = bmesh.from_edit_mesh(ref.data)
    kill_idx = {i for i, m in enumerate(ref.data.materials) if m and m.name in REPLACED_SLOTS}
    for f in bme.faces:
        f.select = (f.material_index in kill_idx)
    bmesh.update_edit_mesh(ref.data)
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_loose()
    bpy.ops.mesh.delete(type="VERT")
    bpy.ops.object.mode_set(mode="OBJECT")

    em = bpy.data.materials.new("M_N9_DeadeyePips")
    mat_by_slot["M_N9_DeadeyePips"] = em
    ref.data.materials.append(em)

    ref_uv0 = ref.data.uv_layers[0].name if ref.data.uv_layers else "UVMap"
    M_map = root_matrix(arm) @ ROOT_SINGLE.inverted()
    mirrored = M_map.to_3x3().determinant() < 0
    inv_ref = ref.matrix_world.inverted()

    joins = []
    with bpy.data.libraries.load(str(DONOR_BLEND), link=False) as (sd, dd):
        dd.objects = list(donor_names)
    for o in dd.objects:
        bpy.context.collection.objects.link(o)
        sname = o.name.replace("DE_OPT_", "")
        o.data.materials.clear()
        o.data.materials.append(mat_by_slot[sname])
        for p in o.data.polygons:
            p.material_index = 0
        if not o.data.uv_layers:
            o.data.uv_layers.new(name=ref_uv0)
        else:
            o.data.uv_layers[0].name = ref_uv0
        while len(o.data.uv_layers) > len(ref.data.uv_layers):
            o.data.uv_layers.remove(o.data.uv_layers[-1])

        # CRITICAL: Encode sequential tally index 0..6 (front -> rear) in UV.x for M_N9DE_TallyPips!
        if sname == "M_N9_DeadeyePips":
            tally = [-98.5 + i * 11.4 for i in range(7)]
            uvl = o.data.uv_layers[0].data
            for poly in o.data.polygons:
                for li in poly.loop_indices:
                    y_mm = (o.matrix_world @ o.data.vertices[o.data.loops[li].vertex_index].co).y * 1000.0
                    k = min(range(7), key=lambda i: abs(tally[i] - y_mm))
                    uvl[li].uv = ((k + 0.5) / 7.0, 0.5)
            got_uvx = sorted({round(uvl[li].uv.x, 3) for poly in o.data.polygons for li in poly.loop_indices})
            assert got_uvx == EXPECTED_PIP_UVX, f"{out_stem} Pips UV.x mismatch: {got_uvx} != {EXPECTED_PIP_UVX}"

        for vg in list(o.vertex_groups):
            if vg.name not in bones:
                root_vg = o.vertex_groups.get("WPN_root") or o.vertex_groups.new(name="WPN_root")
                for v in o.data.vertices:
                    for g in v.groups:
                        if g.group == vg.index and g.weight > 0:
                            root_vg.add([v.index], g.weight, "ADD")
                o.vertex_groups.remove(vg)
        o.data.transform(inv_ref @ M_map @ o.matrix_world)
        if mirrored:
            o.data.flip_normals()
        o.matrix_world = ref.matrix_world.copy()
        joins.append(o)

    # Append 19.20-deg aligned M1911_Native7_Aligned magazine!
    with bpy.data.libraries.load(str(MAG_BLEND), link=False) as (sd, dd):
        dd.objects = ["M1911_Native7_Aligned"]
    nat = dd.objects[0]
    bpy.context.collection.objects.link(nat)
    nat.data.materials.clear()
    nat.data.materials.append(mat_by_slot["M_N9_Magazine"])
    for p in nat.data.polygons:
        p.material_index = 0
    nat.data.uv_layers[0].name = ref_uv0
    nat.vertex_groups.clear()
    vg_mag = nat.vertex_groups.new(name="WPN_SOCKET_Magazine")
    vg_mag.add(list(range(len(nat.data.vertices))), 1.0, "REPLACE")
    triangulate_keep_normals(nat)
    nat.data.transform(inv_ref @ M_map @ nat.matrix_world)
    if mirrored:
        nat.data.flip_normals()
    nat.matrix_world = ref.matrix_world.copy()
    joins.append(nat)

    bpy.ops.object.select_all(action="DESELECT")
    for o in joins:
        o.select_set(True)
    ref.select_set(True)
    bpy.context.view_layer.objects.active = ref
    bpy.ops.object.join()

    non_tris = sum(1 for p in ref.data.polygons if len(p.vertices) != 3)
    morphs_after = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0
    assert non_tris == 0 and morphs_after == morphs_before, (out_stem, non_tris, morphs_before, morphs_after)

    # Hard-verify Pips UV.x survived join() intact!
    pip_mi = next(i for i, m in enumerate(ref.data.materials) if m and m.name == "M_N9_DeadeyePips")
    uvl_j = ref.data.uv_layers[0].data
    pip_uvx_joined = sorted({round(uvl_j[li].uv.x, 3) for p in ref.data.polygons if p.material_index == pip_mi for li in p.loop_indices})
    assert pip_uvx_joined == EXPECTED_PIP_UVX, f"{out_stem} joined Pips UV.x corrupted: {pip_uvx_joined}"

    orig_parent = arm.parent
    root_name = orig_parent.name if orig_parent else arm.name.split(".")[0]
    arm_mw, ob_mw = arm.matrix_world.copy(), ref.matrix_world.copy()
    if orig_parent is not None:
        arm.parent = None
        arm.matrix_world = arm_mw
        ref.matrix_world = ob_mw
        bpy.data.objects.remove(orig_parent, do_unlink=True)
    ref.name = f"{root_name}_Mesh"
    arm.name = root_name
    arm.data.name = f"{root_name}_ArmData"

    out_fbx = OUT_FBX_RIGS / f"{out_stem}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    ref.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx), use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    t_rig = tri_count(ref)
    rig_receipts[out_stem] = {
        "fbx": str(out_fbx),
        "tris": t_rig,
        "verts": len(ref.data.vertices),
        "bones": len(bones),
        "morphs": morphs_after,
        "pip_uvx": pip_uvx_joined,
        "slots": [m.name for m in ref.data.materials if m],
    }
    print(f"[RIG OK] {out_stem}: tris={t_rig} verts={len(ref.data.vertices)} bones={len(bones)} morphs={morphs_after} pip_uvx=7/7", flush=True)

manifest = {"rigs":rig_receipts,"grip_lods":grip_lods}
(OUT_ROOT / "opt_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
print("STEP10A_DEADEYE_OPT_V3_COMPLETE", flush=True)
