r"""Lossless Dual-Preservation Merge (Blender 5.1) for the 4 assets shared with RearGripUGR2_Rifles:
  1. SK_AKM_BlackFalcon_FactoryIrons: keeps UGR-2 forged guard + 76/76 morphs + [4,5] arm slots
     + applies our V4 spotless Soviet top-rail sight trim (10.5<=Y<=26.0, Z>7.20cm -> ZERO 1mm sliver!).
  2. SK_M16_DawnVerdict_Manny: merges our V4 pearl-ivory+gold 48-seg front sight (`MI_LegIron_M16Dawn`)
     into UGR-2 DawnVerdict (72/72 morphs + [8,9] arm slots + [10] MI_LegIron_M16Dawn + [11] M_UGR2_TriggerGuard).
  3. SM_AKM_RedRidge_Exterior: starts from our V4/V5 Exterior FBX (15.5mm flush clamp + solid copper accents)
     and merges UGR-2 trigger guard (`MI_UGR2_AKM_FireLance`).
  4. SM_AKM_RedRidge_OpticClear: starts from our V4/V5 OpticClear FBX and merges UGR-2 trigger guard.
"""
import re, sys
from pathlib import Path
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

UGR_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\RearGripUGR2_Rifles")
sys.path.insert(0, str(UGR_TOOLS))
from step2_build_all18_rifles_blender import (
    L_HW_REAR, L_HW_FRONT, L_Y_REAR,
    compose_mount, sample_tapered_d_2d, load_source_grip_fbx, export_ue_bin,
)
from ugr2_cnc_guard_builder_v2 import build_refined_ugr2_guard_and_bake

UGR_FBX_DIR = Path(r"D:\FPS3D\FPSGAME\Work\RearGripUGR2_Rifles\ModifiedFBX")
IRON_FBX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryIronSightAudit_20261225\FBX")
OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\LegendaryIronSightAudit_20261225\Merged4")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ── 1. SK_AKM_BlackFalcon_FactoryIrons (UGR-2 + V4 Z>7.20cm Spotless Top Rail + 76/76 Morphs) ──
print("=== [1/4] Merging SK_AKM_BlackFalcon_FactoryIrons (UGR-2 + V4 Z>7.20cm Clean Rail) ===", flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(UGR_FBX_DIR / "akm_aegis_ugr2.fbx"), use_anim=False)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
ob  = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
me  = ob.data
sk_before = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
bm_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
loc_w, rot_w, _ = bm_wpn.decompose()
wpn_ortho = rot_w.to_matrix().to_4x4(); wpn_ortho.translation = loc_w
ob_to_wpn = wpn_ortho.inverted() @ ob.matrix_world

pbr_idx = next(i for i, m in enumerate(me.materials) if "receiver" in m.name.lower() or "soviet_pbr" in m.name.lower())
bm = bmesh.new(); bm.from_mesh(me)
to_del = []
for f in bm.faces:
    if f.material_index != pbr_idx:
        continue
    pts = [ob_to_wpn @ v.co for v in f.verts]
    ys_cm = [-p.y * 100.0 for p in pts]
    zs_cm = [ p.z * 100.0 for p in pts]
    cy = sum(ys_cm) / len(ys_cm); mxz = max(zs_cm)
    # V4 tightened rear-tangent trim (7.20cm) removes the 1mm black sliver completely!
    if (10.5 <= cy <= 26.0 and mxz > 7.20) or (-6.5 <= cy <= 42.0 and mxz > 8.85) or (cy > 53.0 and mxz > 5.80):
        to_del.append(f)
bmesh.ops.delete(bm, geom=to_del, context="FACES")
bm.to_mesh(me); bm.free(); me.update()
sk_after = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
assert sk_after == sk_before, f"AEGIS morph loss: {sk_after} != {sk_before}"
for o in bpy.data.objects: o.select_set(False)
arm.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = arm
aegis_out = OUT_DIR / "akm_aegis_v4_ugr2_merged.fbx"
bpy.ops.export_scene.fbx(
    filepath=str(aegis_out), use_selection=True, object_types={"ARMATURE", "MESH"},
    use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
    bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
)
print(f"  AEGIS_V4_MERGED: stripped={len(to_del)} morphs={sk_after}/{sk_before} mats={[m.name for m in me.materials]}", flush=True)

# ── 2. SK_M16_DawnVerdict_Manny (V4 Pearl-Ivory+Gold Front Sight + UGR-2 Guard + 72/72 Morphs) ──
print("=== [2/4] Merging SK_M16_DawnVerdict_Manny (V4 Ivory+Gold Tower + UGR-2 Guard) ===", flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(IRON_FBX_DIR / "SK_M16_DawnVerdict_Manny_V2.fbx"), use_anim=False)
v2_arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
v2_ob  = next(o for o in bpy.data.objects if o.type == "MESH" and any("MI_LegIron_M16Dawn" in m.name for m in o.data.materials))
v2_wpn = v2_arm.matrix_world @ v2_arm.data.bones["WPN_root"].matrix_local
loc2, rot2, _ = v2_wpn.decompose()
wpn2_o = rot2.to_matrix().to_4x4(); wpn2_o.translation = loc2
v2_to_wpn = wpn2_o.inverted() @ v2_ob.matrix_world
v2_me = v2_ob.data; v2_me.calc_loop_triangles()
v2_uv0 = v2_me.uv_layers[0].data
v2_slot_names = [re.sub(r"[._]\d{3}$", "", m.name) for m in v2_me.materials]
leg_idx = v2_slot_names.index("MI_LegIron_M16Dawn")

leg_verts_map, leg_verts_list, leg_faces_list = {}, [], []
for poly in v2_me.polygons:
    if poly.material_index != leg_idx:
        continue
    fvs, fuvs = [], []
    for vi, li in zip(poly.vertices, poly.loop_indices):
        if vi not in leg_verts_map:
            leg_verts_map[vi] = len(leg_verts_list)
            leg_verts_list.append(v2_to_wpn @ v2_me.vertices[vi].co)
        fvs.append(leg_verts_map[vi])
        fuvs.append(tuple(v2_uv0[li].uv))
    leg_faces_list.append((fvs, fuvs, poly.use_smooth))
leg_pts_ue = np.array([(p.x*100.0, -p.y*100.0, p.z*100.0) for p in leg_verts_list])
# Build exact BVHTree across ALL intact non-front-sight DawnVerdict mesh objects in V2 (where all 9 old tower objects were stripped!)
v2_keep_verts = []
v2_keep_polys = []
for mo in bpy.data.objects:
    if mo.type != "MESH" or mo == v2_ob:
        continue
    m_to_wpn = wpn2_o.inverted() @ mo.matrix_world
    m_me = mo.data
    v_off = len(v2_keep_verts)
    for v in m_me.vertices:
        p = m_to_wpn @ v.co
        v2_keep_verts.append(Vector((p.x*100.0, -p.y*100.0, p.z*100.0)))
    for poly in m_me.polygons:
        vs = [vi + v_off for vi in poly.vertices]
        if len(vs) == 3:
            v2_keep_polys.append(tuple(vs))
        elif len(vs) == 4:
            v2_keep_polys.append((vs[0], vs[1], vs[2]))
            v2_keep_polys.append((vs[0], vs[2], vs[3]))
assert len(v2_keep_polys) > 10000, f"Expected intact DawnVerdict body polys > 10000, got {len(v2_keep_polys)}"
v2_keep_bvh = BVHTree.FromPolygons(v2_keep_verts, v2_keep_polys)
print(f"  V4 MI_LegIron_M16Dawn: verts={len(leg_verts_list)} faces={len(leg_faces_list)} Y=[{leg_pts_ue[:,1].min():.2f},{leg_pts_ue[:,1].max():.2f}] Z=[{leg_pts_ue[:,2].min():.2f},{leg_pts_ue[:,2].max():.2f}] keep_bvh_polys={len(v2_keep_polys)}", flush=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(UGR_FBX_DIR / "m16a2_dawn_ugr2.fbx"), use_anim=False)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
ob  = max([o for o in bpy.data.objects if o.type == "MESH"], key=lambda o: len(o.data.vertices))
me  = ob.data
sk_before = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
bm_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
loc_w, rot_w, _ = bm_wpn.decompose()
wpn_ortho = rot_w.to_matrix().to_4x4(); wpn_ortho.translation = loc_w
ob_to_wpn = wpn_ortho.inverted() @ ob.matrix_world
wpn_to_ob = ob_to_wpn.inverted()
wr_i = ob.vertex_groups["WPN_root"].index

# Keep [8,9]=MI_Manny_01/02, [10]=MI_LegIron_M16Dawn, [11]=M_UGR2_TriggerGuard!
ugr_mat = me.materials[10]
leg_mat = bpy.data.materials.new("MI_LegIron_M16Dawn")
me.materials[10] = leg_mat
me.materials.append(ugr_mat)

bm = bmesh.new(); bm.from_mesh(me)
dvert_lay = bm.verts.layers.deform.verify()
uv_layers = list(bm.loops.layers.uv); sk_layers = list(bm.verts.layers.shape)
y_lo_fs = float(leg_pts_ue[:,1].min()) - 1.0
y_hi_fs = float(leg_pts_ue[:,1].max()) + 1.0
del_old_fs = []
for f in bm.faces:
    if f.material_index == 10:
        f.material_index = 11
        continue
    if f.material_index in (4, 5):
        pts = [ob_to_wpn @ v.co for v in f.verts]
        cx = sum( p.x*100.0 for p in pts)/len(pts)
        cy = sum(-p.y*100.0 for p in pts)/len(pts)
        cz = sum( p.z*100.0 for p in pts)/len(pts)
        if y_lo_fs <= cy <= y_hi_fs and abs(cx) < 2.2:
            _, _, _, dist = v2_keep_bvh.find_nearest(Vector((cx, cy, cz)))
            if dist is None or dist > 0.12:
                del_old_fs.append(f)
if del_old_fs:
    bmesh.ops.delete(bm, geom=del_old_fs, context="FACES")

vmap = {}
for idx, p_wpn in enumerate(leg_verts_list):
    co_ob = wpn_to_ob @ p_wpn
    nv = bm.verts.new(co_ob); nv[dvert_lay][wr_i] = 1.0
    for skl in sk_layers: nv[skl] = co_ob
    vmap[idx] = nv
add_leg = 0
for fvs, fuvs, sm_flag in leg_faces_list:
    try:
        nf = bm.faces.new([vmap[vi] for vi in fvs])
        nf.material_index = 10; nf.smooth = sm_flag
        for lp, uvv in zip(nf.loops, fuvs):
            for uvl in uv_layers: lp[uvl].uv = uvv
        add_leg += 1
    except ValueError:
        pass
bm.to_mesh(me); bm.free(); me.update()
sk_after = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
assert sk_after == sk_before, f"Dawn morph loss: {sk_after} != {sk_before}"
for o in bpy.data.objects: o.select_set(False)
arm.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = arm
dawn_out = OUT_DIR / "m16a2_dawn_v4_ugr2_merged.fbx"
bpy.ops.export_scene.fbx(
    filepath=str(dawn_out), use_selection=True, object_types={"ARMATURE", "MESH"},
    use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
    bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
)
print(f"  DAWN_V4_MERGED: del_old_fs={len(del_old_fs)} add_leg={add_leg} morphs={sk_after}/{sk_before} mats={[m.name for m in me.materials]}", flush=True)

# ── 3 & 4. SM_AKM_RedRidge_Exterior & OpticClear (V4/V5 Sights + UGR-2 Guard) ──
def merge_firelance(v5_fbx: Path, bin_name: str, out_slots: list):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = load_source_grip_fbx(str(v5_fbx), Path(bin_name).stem)
    me = ob.data; me.calc_loop_triangles()
    pts_ue = np.array([(v.co.x*100.0, -v.co.y*100.0, v.co.z*100.0) for v in me.vertices], dtype=np.float64)
    del_idx = set()
    recv_verts = [Vector((float(x), float(y), float(z))) for x, y, z in pts_ue]
    recv_polys = []
    for p in me.polygons:
        vs = list(p.vertices)
        fc = pts_ue[vs].mean(axis=0)
        is_blade = (-0.49 <= fc[0] <= 0.49) and (1.15 <= fc[1] <= 3.95) and (-1.48 <= fc[2] <= 1.20)
        is_old_guard_or_skirt = (not is_blade) and (-4.15 <= fc[1] <= 5.15) and (fc[2] <= 0.76) and (abs(fc[0]) <= 1.62)
        if is_old_guard_or_skirt:
            del_idx.add(p.index)
        else:
            if len(vs) == 3: recv_polys.append(tuple(vs))
            elif len(vs) == 4: recv_polys.append((vs[0], vs[1], vs[2])); recv_polys.append((vs[0], vs[2], vs[3]))
    recv_bvh = BVHTree.FromPolygons(recv_verts, recv_polys)
    fl_spec = {
        "key": Path(bin_name).stem, "guard_arch": "ar_billet", "force_rebake": False,
        "guard_style": "akm_firelance", "tex_key": "akm_firelance", "mat_name": "MI_UGR2_AKM_FireLance",
        "mount": compose_mount(+0.08, -0.35, +0.84, sx=1.00, sy=1.00, sz=1.00),
        "guard_y_front": 5.45, "guard_z_top": 0.42, "guard_z_bot": -3.43, "seal_ceiling": True,
    }
    g_ob, _ = build_refined_ugr2_guard_and_bake(fl_spec, recv_bvh, sample_tapered_d_2d, L_HW_REAR, L_HW_FRONT, L_Y_REAR)
    me.calc_loop_triangles()
    orig_n = [Vector(n.vector).normalized() for n in me.corner_normals]
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    lnx = bm.loops.layers.float.new("cnx"); lny = bm.loops.layers.float.new("cny"); lnz = bm.loops.layers.float.new("cnz")
    li = 0
    for f in bm.faces:
        for lp in f.loops:
            nv = orig_n[li]; lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z; li += 1
    del_faces = [bm.faces[fi] for fi in del_idx if fi < len(bm.faces)]
    if del_faces: bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    ugr_mat = bpy.data.materials.get("MI_UGR2_AKM_FireLance") or bpy.data.materials.new("MI_UGR2_AKM_FireLance")
    me.materials.append(ugr_mat); ugr_mi = len(me.materials) - 1
    uv_layers = list(bm.loops.layers.uv)
    pme = g_ob.data; pme.calc_loop_triangles()
    puv = pme.uv_layers[0].data
    pn  = [Vector(n.vector).normalized() for n in pme.corner_normals]
    vmap = {vi: bm.verts.new(pv.co) for vi, pv in enumerate(pme.vertices)}
    added = 0
    for poly in pme.polygons:
        try:
            nf = bm.faces.new([vmap[vi] for vi in poly.vertices])
            nf.material_index = ugr_mi; nf.smooth = True
            for lp, lidx in zip(nf.loops, poly.loop_indices):
                nv = pn[lidx]; lp[lnx], lp[lny], lp[lnz] = nv.x, nv.y, nv.z
                for uvl in uv_layers: lp[uvl].uv = puv[lidx].uv
            added += 1
        except ValueError:
            pass
    bpy.data.objects.remove(g_ob, do_unlink=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="BEAUTY", ngon_method="BEAUTY")
    out_n = []
    for f in bm.faces:
        f.smooth = True
        for lp in f.loops:
            vv = Vector((lp[lnx], lp[lny], lp[lnz]))
            out_n.append(vv.normalized() if vv.length > 1e-5 else f.normal.normalized())
    bm.loops.layers.float.remove(lnx); bm.loops.layers.float.remove(lny); bm.loops.layers.float.remove(lnz)
    bm.to_mesh(me); bm.free(); me.update(); me.normals_split_custom_set(out_n)
    export_ue_bin(ob, OUT_DIR / bin_name, out_slots)
    print(f"  FL_V4_MERGED {bin_name}: src_mats={[m.name for m in me.materials]} del={len(del_faces)} add={added}", flush=True)

print("=== [3/4] Merging SM_AKM_RedRidge_Exterior (V4/V5 Sights + UGR-2 Guard) ===", flush=True)
merge_firelance(
    IRON_FBX_DIR / "SM_AKM_RedRidge_Exterior_V5_LOD0.fbx",
    "SM_AKM_RedRidge_Exterior_V5_UGR2.bin",
    ["M_FL_R25_EmberBody", "M_FL_R25_CNCHardware", "MI_LegIron_AKMFireLance", "M_UGR2_TriggerGuard"],
)
print("=== [4/4] Merging SM_AKM_RedRidge_OpticClear (V4/V5 + UGR-2 Guard) ===", flush=True)
merge_firelance(
    IRON_FBX_DIR / "SM_AKM_RedRidge_OpticClear_V5_LOD0.fbx",
    "SM_AKM_RedRidge_OpticClear_V5_UGR2.bin",
    ["M_FL_R25_EmberBody", "M_FL_R25_CNCHardware", "M_UGR2_TriggerGuard"],
)
print("SYNC_4_SHARED_BLENDER_DONE", flush=True)
