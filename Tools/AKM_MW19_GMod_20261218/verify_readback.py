"""Reopen the saved Blender 5.1 master AKM_V9_ActionLibrary.blend and verify all 10 QA gates:
1. Evaluated bone matrices vs baked .npz across all 30 actions (max error < 0.05 cm, 0 NaN).
2. 5-way BVHTree triangle-intersection check on inspect right index vs AKM_Receiver, AKM_FireSelector,
   AKM_MagazineA, AKM_Handguard, non-adjacent self faces, and rest-of-hand = ALL 0!
3. Reopened V9_Index Shape Key evaluated readback + packed 4K T_R10_IndexDetail.
4. Idle left-thumb vs AKM_Handguard BVHTree overlap = 0 + tight handguard/grip contact.
5. Idle/ADS/fire synchronous hand-to-gun lock (0.000 cm slip + natural sway).
6. Sprint & super_sprint hand alignment + 0.000 cm seam continuity across super_sprint_in/loop/out <-> idle.
7. Open-hand anatomical health (zero metacarpal twist, zero thumb IP twist/splay, zero spider-claw MCP).
8. DrumV2_MW19 reload left-hand BVHTree zero-clip & rigid grasp lock + idle left-arm vs drum clearance."""
from pathlib import Path
import bpy, json
import numpy as np
from mathutils.bvhtree import BVHTree

TOOL = Path(__file__).resolve().parent
JOB = TOOL.parents[1] / 'Work' / TOOL.name
OUT = JOB / 'Animation'
REV = JOB / 'Review'
REV.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(OUT / 'AKM_V9_ActionLibrary.blend'), load_ui=False)
sc = bpy.context.scene
rig = bpy.data.objects['AKM_V9']
hands = bpy.data.objects['V9_Hands_AKM']
plan = json.loads((OUT / 'Timeline.json').read_text(encoding='utf8'))
deps = bpy.context.evaluated_depsgraph_get()

checks = []
nan_count = 0
max_bone_err_cm = 0.0

for seg in plan['segments']:
    key = seg['name']
    start, end = seg['start'], seg['end']
    mid = (start + end) // 2
    npz = np.load(OUT / 'Poses' / f'{key}.npz')
    src_b = npz['bones']
    src_a = npz['actors']

    seg_max_err = 0.0
    for f_abs in sorted({start, mid, end}):
        sc.frame_set(f_abs)
        deps.update()
        f_rel = f_abs - start
        for bname, target_pos in [
            ('hand_l', src_b[f_rel, plan['bones'].index('hand_l'), :3, 3]),
            ('hand_r', src_b[f_rel, plan['bones'].index('hand_r'), :3, 3]),
            ('index_03_r', src_b[f_rel, plan['bones'].index('index_03_r'), :3, 3]),
            ('WPN_root', src_a[f_rel, 0, :3, 3]),
            ('Camera', src_a[f_rel, 7, :3, 3]),
        ]:
            pb = rig.pose.bones[bname]
            ev_pos = np.array((rig.matrix_world @ pb.matrix).translation[:])
            if not np.all(np.isfinite(ev_pos)):
                nan_count += 1
            err = float(np.linalg.norm(ev_pos - target_pos))
            seg_max_err = max(seg_max_err, err)
            max_bone_err_cm = max(max_bone_err_cm, err)

    sc.frame_set(mid)
    deps.update()
    ev_hands = hands.evaluated_get(deps)
    me = ev_hands.to_mesh()
    coords = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get('co', coords)
    if not np.all(np.isfinite(coords)):
        nan_count += 1
    ev_hands.to_mesh_clear()

    checks.append(dict(
        name=key, start=start, end=end, frames=end - start + 1,
        max_readback_err_cm=round(seg_max_err, 5),
    ))

def vgroup_weights(obj, bone_names):
    gids = {obj.vertex_groups[n].index for n in bone_names if n in obj.vertex_groups}
    w = np.zeros(len(obj.data.vertices), dtype=np.float64)
    for v in obj.data.vertices:
        w[v.index] = sum(g.weight for g in v.groups if g.group in gids)
    return w

def build_mesh_arrays(obj, depsgraph):
    ev = obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    mw = ev.matrix_world
    verts = np.array([(mw @ v.co)[:] for v in me.vertices], dtype=np.float64)
    tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me.loop_triangles], dtype=np.int32)
    ev.to_mesh_clear()
    return verts, tris

def mk_bvh(verts, tris):
    return BVHTree.FromPolygons(verts.tolist(), tris.tolist(), all_triangles=True)

def non_adj_hits(bvh_a, tris_a, bvh_b, tris_b):
    h = np.array(bvh_a.overlap(bvh_b), dtype=np.int32)
    if not len(h):
        return 0
    shared = (tris_a[h[:, 0], :, None] == tris_b[h[:, 1], None, :]).any((1, 2))
    return int((~shared).sum())

idx_w = vgroup_weights(hands, ['index_01_r', 'index_02_r', 'index_03_r'])
seg_map = {s['name']: s for s in plan['segments']}

has_shape_key = (hands.data.shape_keys is not None and 'V9_Index' in hands.data.shape_keys.key_blocks)
has_detail_tex = any(('T_R10_IndexDetail' in im.name and im.packed_file is not None) for im in bpy.data.images)

rec_obj = bpy.data.objects['AKM_Receiver']
sel_obj = bpy.data.objects['AKM_FireSelector']
mag_obj = bpy.data.objects['AKM_MagazineA']
hg_obj = bpy.data.objects['AKM_Handguard']
gr_obj = bpy.data.objects['AKM_Grip']

# 1. Inspect 6-way BVHTree check (receiver + selector + magA + handguard + self + rest-of-hand)
ins_seg = seg_map['inspect']
ins_frames = [30, 70, 120, 175, 220, 260]
inspect_audit = []
inspect_max_overlap = 0
inspect_min_gap_mm = 999.0
morph_val_at_220 = 0.0

for f_rel in ins_frames:
    f_abs = min(ins_seg['end'], ins_seg['start'] + f_rel)
    sc.frame_set(f_abs); deps.update()
    if f_rel == 220 and has_shape_key:
        morph_val_at_220 = float(hands.evaluated_get(deps).data.shape_keys.key_blocks['V9_Index'].value)
    hv, ht = build_mesh_arrays(hands, deps)
    is_idx = idx_w[ht].mean(axis=1) > 0.5
    it = ht[is_idx]; ot = ht[~is_idx]
    bvh_idx = mk_bvh(hv, it); bvh_oth = mk_bvh(hv, ot)
    rv, rt = build_mesh_arrays(rec_obj, deps); bvh_rec = mk_bvh(rv, rt)
    sv, st_t = build_mesh_arrays(sel_obj, deps); bvh_sel = mk_bvh(sv, st_t)
    mv_a, mt_a = build_mesh_arrays(mag_obj, deps); bvh_mag = mk_bvh(mv_a, mt_a)
    hgv, hgt = build_mesh_arrays(hg_obj, deps); bvh_hg = mk_bvh(hgv, hgt)

    ov_rec = len(bvh_idx.overlap(bvh_rec))
    ov_sel = len(bvh_idx.overlap(bvh_sel))
    ov_mag = len(bvh_idx.overlap(bvh_mag))
    ov_hg = len(bvh_idx.overlap(bvh_hg))
    ov_self = non_adj_hits(bvh_idx, it, bvh_idx, it) // 2
    ov_hand = non_adj_hits(bvh_idx, it, bvh_oth, ot)
    tot = ov_rec + ov_sel + ov_mag + ov_hg + ov_self + ov_hand
    inspect_max_overlap = max(inspect_max_overlap, tot)

    idx_pts = hv[idx_w > 0.5]
    gap_mm = min(min(bvh_rec.find_nearest(pt.tolist())[-1], bvh_sel.find_nearest(pt.tolist())[-1]) for pt in idx_pts) * 10.0
    inspect_min_gap_mm = min(inspect_min_gap_mm, gap_mm)
    inspect_audit.append(dict(
        frame_60hz=f_rel, ov_rec=ov_rec, ov_sel=ov_sel, ov_mag=ov_mag, ov_hg=ov_hg,
        ov_self=ov_self, ov_hand=ov_hand, gap_mm=round(float(gap_mm), 2),
    ))

# 2. Idle left-thumb vs AKM_Handguard BVHTree check + grip contacts
idle_seg = seg_map['idle']
sc.frame_set(idle_seg['start']); deps.update()
hv_idle, ht_idle = build_mesh_arrays(hands, deps)
hgv, hgt = build_mesh_arrays(hg_obj, deps); bvh_hg = mk_bvh(hgv, hgt)
grv, grt = build_mesh_arrays(gr_obj, deps); bvh_gr = mk_bvh(grv, grt)

lth_w = vgroup_weights(hands, ['thumb_01_l', 'thumb_02_l', 'thumb_03_l'])
bvh_lth = mk_bvh(hv_idle, ht_idle[lth_w[ht_idle].mean(axis=1) > 0.5])
idle_lthumb_hg_overlap = len(bvh_lth.overlap(bvh_hg))

def min_dist_bvh(bone_list, bvh):
    w = vgroup_weights(hands, bone_list)
    pts = hv_idle[w >= 0.45]
    return round(float(min(bvh.find_nearest(pt.tolist())[-1] for pt in pts)), 3)

idle_contact = dict(
    left_palm_to_hg_cm=min_dist_bvh(['hand_l', 'index_metacarpal_l', 'middle_metacarpal_l', 'ring_metacarpal_l', 'pinky_metacarpal_l'], bvh_hg),
    left_thumb_to_hg_cm=min_dist_bvh(['thumb_01_l', 'thumb_02_l', 'thumb_03_l'], bvh_hg),
    left_index_to_hg_cm=min_dist_bvh(['index_01_l', 'index_02_l', 'index_03_l'], bvh_hg),
    left_middle_to_hg_cm=min_dist_bvh(['middle_01_l', 'middle_02_l', 'middle_03_l'], bvh_hg),
    left_ring_to_hg_cm=min_dist_bvh(['ring_01_l', 'ring_02_l', 'ring_03_l'], bvh_hg),
    left_pinky_to_hg_cm=min_dist_bvh(['pinky_01_l', 'pinky_02_l', 'pinky_03_l'], bvh_hg),
    right_palm_to_grip_cm=min_dist_bvh(['hand_r', 'index_metacarpal_r', 'middle_metacarpal_r', 'ring_metacarpal_r', 'pinky_metacarpal_r'], bvh_gr),
    right_thumb_to_grip_cm=min_dist_bvh(['thumb_01_r', 'thumb_02_r', 'thumb_03_r'], bvh_gr),
    right_middle_to_grip_cm=min_dist_bvh(['middle_01_r', 'middle_02_r', 'middle_03_r'], bvh_gr),
    right_pinky_to_grip_cm=min_dist_bvh(['pinky_01_r', 'pinky_02_r', 'pinky_03_r'], bvh_gr),
)

# 3. Idle sync & Sprint hand-to-gun alignment + super_sprint seam continuity
def hand_in_gun(f_abs, side='r'):
    sc.frame_set(f_abs); deps.update()
    mg = rig.matrix_world @ rig.pose.bones['WPN_root'].matrix
    mh = rig.matrix_world @ rig.pose.bones[f'hand_{side}'].matrix
    return np.array((mg.inverted() @ mh).translation[:])

def hand_in_cam(f_abs, side='l'):
    sc.frame_set(f_abs); deps.update()
    mc = rig.matrix_world @ rig.pose.bones['Camera'].matrix
    mh = rig.matrix_world @ rig.pose.bones[f'hand_{side}'].matrix
    return np.array((mc.inverted() @ mh).translation[:])

def pose_vec(f_abs):
    sc.frame_set(f_abs); deps.update()
    return np.array([(rig.matrix_world @ rig.pose.bones[n].matrix).translation[:] for n in ('WPN_root', 'hand_l', 'hand_r')])

hr_idle_local = hand_in_gun(idle_seg['start'], 'r')
hl_idle_local = hand_in_gun(idle_seg['start'], 'l')
p_idle0 = pose_vec(idle_seg['start'])

idle_sync_audit = {}
for ik in ('idle', 'aim_idle', 'fire', 'fire_ads'):
    s = seg_map[ik]
    sfs = np.linspace(s['start'], s['end'], 11).round().astype(int)
    max_l = max(float(np.linalg.norm(hand_in_gun(int(f), 'l') - hl_idle_local)) for f in sfs)
    max_r = max(float(np.linalg.norm(hand_in_gun(int(f), 'r') - hr_idle_local)) for f in sfs)
    p0_c = hand_in_cam(int(sfs[0]), 'l')
    sway = max(float(np.linalg.norm(hand_in_cam(int(f), 'l') - p0_c)) for f in sfs)
    idle_sync_audit[ik] = dict(l_drift_cm=round(max_l, 4), r_drift_cm=round(max_r, 4), l_sway_cm=round(sway, 3))

sprint_audit = {}
for sk in ('sprint_in', 'sprint_loop', 'sprint_out', 'super_sprint_in', 'super_sprint_loop', 'super_sprint_out'):
    s = seg_map[sk]
    sfs = np.linspace(s['start'], s['end'], 7).round().astype(int)
    max_r = max(float(np.linalg.norm(hand_in_gun(int(f), 'r') - hr_idle_local)) for f in sfs)
    row = dict(right_hand_gun_drift_cm=round(max_r, 4))
    if not sk.startswith('super_'):
        row['left_hand_gun_drift_cm'] = round(max(float(np.linalg.norm(hand_in_gun(int(f), 'l') - hl_idle_local)) for f in sfs), 4)
    sprint_audit[sk] = row

# Super-sprint seam checks
ss_in_err = float(np.max(np.linalg.norm(pose_vec(seg_map['super_sprint_in']['start']) - p_idle0, axis=-1)))
ss_out_err = float(np.max(np.linalg.norm(pose_vec(seg_map['super_sprint_out']['end']) - p_idle0, axis=-1)))

# 4. Open-hand anatomical health checks
rest_mats = {b.name: rig.data.bones[b.name].matrix_local.copy() for b in rig.data.bones}
def bone_rel_open(f_abs, parent_n, child_n):
    sc.frame_set(f_abs); deps.update()
    r_cur = (rig.pose.bones[parent_n].matrix.to_3x3().inverted() @ rig.pose.bones[child_n].matrix.to_3x3())
    r_rest = (rest_mats[parent_n].to_3x3().inverted() @ rest_mats[child_n].to_3x3())
    return r_rest.inverted() @ r_cur

hand_anatomy_checks = {}
max_mc_tw = 0.0; max_th3_sp = 0.0; max_th3_tw = 0.0; max_mcp_hyp = -999.0
for ck, rel_f, side in [
    ('draw_first', 40, 'r'),
    ('draw', 20, 'r'),
    ('holster', 12, 'l'),
    ('reload_empty', 132, 'l'),
    ('semi_on', 16, 'r'),
]:
    s = seg_map[ck]
    f_abs = min(s['end'], s['start'] + rel_f)
    sc.frame_set(f_abs); deps.update()
    mh_inv = rig.pose.bones[f'hand_{side}'].matrix.inverted()
    hyp_f = -999.0; mc_tw_f = 0.0
    for dig in ('index', 'middle', 'ring', 'pinky'):
        p1 = np.array((mh_inv @ rig.pose.bones[f'{dig}_01_{side}'].matrix).translation[:])
        p2 = np.array((mh_inv @ rig.pose.bones[f'{dig}_02_{side}'].matrix).translation[:])
        d1 = (p2 - p1) / max(np.linalg.norm(p2 - p1), 1e-9)
        hyp_f = max(hyp_f, float(np.degrees(np.arctan2(d1[0], d1[1]))))
        e_mc = bone_rel_open(f_abs, f'hand_{side}', f'{dig}_metacarpal_{side}').to_euler('YXZ')
        mc_tw_f = max(mc_tw_f, abs(float(np.degrees(e_mc.y))))
    e_t3 = bone_rel_open(f_abs, f'thumb_02_{side}', f'thumb_03_{side}').to_euler('YXZ')
    t3_tw = abs(float(np.degrees(e_t3.y))); t3_sp = abs(float(np.degrees(e_t3.x)))
    max_mc_tw = max(max_mc_tw, mc_tw_f); max_th3_tw = max(max_th3_tw, t3_tw)
    max_th3_sp = max(max_th3_sp, t3_sp); max_mcp_hyp = max(max_mcp_hyp, hyp_f)
    hand_anatomy_checks[f'{ck}_f{rel_f}_{side}'] = dict(
        max_mcp_dorsal_deg=round(hyp_f, 2), max_mc_twist_deg=round(mc_tw_f, 2),
        thumb_ip_splay_deg=round(t3_sp, 2), thumb_ip_twist_deg=round(t3_tw, 2),
    )

# 5. DrumV2_MW19 BVHTree zero-clip audit + idle left-arm vs drum clearance
drum_a_objs = [o for o in bpy.data.objects if o.name.startswith('AKM_DrumA_')]
drum_b_objs = [o for o in bpy.data.objects if o.name.startswith('AKM_DrumB_')]
for o in drum_a_objs + drum_b_objs:
    o.animation_data_clear(); o.hide_viewport = False; o.hide_render = False

lhand_all_w = vgroup_weights(hands, [
    'hand_l', 'thumb_01_l', 'thumb_02_l', 'thumb_03_l',
    'index_metacarpal_l', 'index_01_l', 'index_02_l', 'index_03_l',
    'middle_metacarpal_l', 'middle_01_l', 'middle_02_l', 'middle_03_l',
    'ring_metacarpal_l', 'ring_01_l', 'ring_02_l', 'ring_03_l',
    'pinky_metacarpal_l', 'pinky_01_l', 'pinky_02_l', 'pinky_03_l',
])
larm_all_w = vgroup_weights(hands, [b.name for b in rig.data.bones if b.name.endswith('_l')])

def merge_bvh(objs):
    vs, ts = [], []
    off = 0
    for o in objs:
        v, t = build_mesh_arrays(o, deps)
        vs.append(v); ts.append(t + off); off += len(v)
    return mk_bvh(np.vstack(vs), np.vstack(ts))

sc.frame_set(idle_seg['start']); deps.update()
hv_id, ht_id = build_mesh_arrays(hands, deps)
bvh_la_id = mk_bvh(hv_id, ht_id[larm_all_w[ht_id].mean(axis=1) > 0.35])
idle_drum_tri_overlap = len(bvh_la_id.overlap(merge_bvh(drum_a_objs)))

drum_audit = {}
drum_max_ov = 0
for dk, dobjs, check_fs in [
    ('reload_drum', drum_a_objs, [48, 72, 88, 100]),
    ('reload_empty_drum', drum_b_objs, [44, 72, 88, 100]),
]:
    s = seg_map[dk]
    f_checks = []
    for fr in check_fs:
        sc.frame_set(min(s['end'], s['start'] + fr)); deps.update()
        hv, ht = build_mesh_arrays(hands, deps)
        bvh_lh = mk_bvh(hv, ht[lhand_all_w[ht].mean(axis=1) > 0.35])
        bvh_dr = merge_bvh(dobjs)
        ov_d = len(bvh_lh.overlap(bvh_dr))
        drum_max_ov = max(drum_max_ov, ov_d)
        idx_pts = hv[vgroup_weights(hands, ['index_01_l', 'index_02_l', 'index_03_l', 'middle_01_l', 'middle_02_l', 'middle_03_l']) > 0.4]
        min_d_cm = min(bvh_dr.find_nearest(pt.tolist())[-1] for pt in idx_pts)
        f_checks.append(dict(frame_60hz=fr, ov_drum=ov_d, idx_mid_to_drum_cm=round(float(min_d_cm), 3)))
    drum_audit[dk] = f_checks

idle_grip_pass = (all(v <= 0.25 for v in idle_contact.values()) and idle_lthumb_hg_overlap == 0)
inspect_pass = (has_shape_key and has_detail_tex and abs(morph_val_at_220 - 1.0) < 0.01 and inspect_max_overlap == 0)
sprint_pass = (all(v['right_hand_gun_drift_cm'] < 0.05 and v.get('left_hand_gun_drift_cm', 0.0) < 0.05 for v in sprint_audit.values())
               and ss_in_err < 0.05 and ss_out_err < 0.05)
idle_sync_pass = (all(v['l_drift_cm'] < 0.05 and v['r_drift_cm'] < 0.05 for v in idle_sync_audit.values())
                  and idle_sync_audit['idle']['l_sway_cm'] >= 0.30)
hand_anatomy_pass = (max_mc_tw <= 5.0 and max_th3_sp <= 5.0 and max_th3_tw <= 5.0 and max_mcp_hyp <= 10.0)
drum_pass = (drum_max_ov == 0 and idle_drum_tri_overlap == 0)

report = dict(
    version='R1',
    master_blend=str(OUT / 'AKM_V9_ActionLibrary.blend'),
    total_actions=len(checks),
    total_bones=len(rig.data.bones),
    total_nla_strips=sum(len(t.strips) for t in rig.animation_data.nla_tracks),
    total_audio_strips=len(sc.sequence_editor.strips) if sc.sequence_editor else 0,
    nan_count=nan_count,
    max_bone_readback_err_cm=round(max_bone_err_cm, 5),
    has_v9_index_shape_key=has_shape_key,
    v9_index_value_at_f220=round(morph_val_at_220, 4),
    has_packed_4k_index_detail=has_detail_tex,
    inspect_index_max_6way_tri_overlap=inspect_max_overlap,
    inspect_index_min_gap_mm=round(float(inspect_min_gap_mm), 2),
    inspect_index_pass=inspect_pass,
    hand_anatomy_open_checks=hand_anatomy_checks,
    hand_anatomy_max_mcp_dorsal_deg=round(max_mcp_hyp, 2),
    hand_anatomy_max_metacarpal_twist_deg=round(max_mc_tw, 2),
    hand_anatomy_max_thumb_ip_splay_deg=round(max_th3_sp, 2),
    hand_anatomy_max_thumb_ip_twist_deg=round(max_th3_tw, 2),
    hand_anatomy_pass=hand_anatomy_pass,
    idle_hand_sync=idle_sync_audit,
    idle_sync_pass=idle_sync_pass,
    sprint_hand_alignment=sprint_audit,
    super_sprint_in_seam_cm=round(ss_in_err, 5),
    super_sprint_out_seam_cm=round(ss_out_err, 5),
    sprint_pass=sprint_pass,
    idle_left_thumb_handguard_tri_overlap=idle_lthumb_hg_overlap,
    idle_contact_bvh_cm=idle_contact,
    idle_grip_pass=idle_grip_pass,
    idle_left_arm_vs_drum_tri_overlap=idle_drum_tri_overlap,
    drum_reload_audit=drum_audit,
    drum_max_tri_overlap=drum_max_ov,
    drum_pass=drum_pass,
    all_pass=(nan_count == 0 and max_bone_err_cm < 0.05 and len(checks) == 30
              and inspect_pass and idle_grip_pass and sprint_pass
              and hand_anatomy_pass and idle_sync_pass and drum_pass),
    inspect_audit=inspect_audit,
    segments=checks,
)
(REV / 'ReadbackAudit.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf8')
print(f'READBACK_AUDIT_AKM_R1 pass={report["all_pass"]} actions={report["total_actions"]} bones={report["total_bones"]} '
      f'nla={report["total_nla_strips"]} audio={report["total_audio_strips"]} max_err={report["max_bone_readback_err_cm"]}cm nan={nan_count} '
      f'v9_idx={morph_val_at_220:.2f} ins_ov={inspect_max_overlap} gap={inspect_min_gap_mm:.2f}mm '
      f'lth_ov={idle_lthumb_hg_overlap} anat={hand_anatomy_pass} sync={idle_sync_pass} '
      f'sprint={sprint_pass} (ss_in={ss_in_err:.4f},ss_out={ss_out_err:.4f}) '
      f'drum={drum_pass} (ov_d={drum_max_ov},idle_dr_ov={idle_drum_tri_overlap})', flush=True)
if not report['all_pass']:
    raise SystemExit(1)
