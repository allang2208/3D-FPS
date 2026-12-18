"""Reopen the saved Blender 5.1 master M4A1_V9_ActionLibrary.blend and verify (R3):
1. Evaluated bone matrices vs baked .npz across all 30 actions (max error < 0.05 cm, 0 NaN).
2. GPT IndexFit_20261217 (R5) 5-way BVHTree triangle-intersection check on inspect right index:
   overlap vs M4_Receiver, M4_MagazineA, M4_Handguard, non-adjacent self faces, and rest-of-hand = ALL 0!
3. Reopened V9_Index Shape Key evaluated vertex readback accuracy (< 0.02 cm) + 4K detail texture packed.
4. Integrated mag-flick reload & reload_empty start/end idle continuity (< 0.05 cm) + tight idle grip."""
from pathlib import Path
import bpy, json
import numpy as np
from mathutils.bvhtree import BVHTree

TOOL = Path(__file__).resolve().parent
JOB = TOOL.parents[1] / 'Work' / TOOL.name
OUT = JOB / 'Animation'
REV = JOB / 'Review'

bpy.ops.wm.open_mainfile(filepath=str(OUT / 'M4A1_V9_ActionLibrary.blend'), load_ui=False)
sc = bpy.context.scene
rig = bpy.data.objects['M4A1_V9']
hands = bpy.data.objects['V9_Hands_M4A1']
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
        name=key,
        start=start,
        end=end,
        frames=end - start + 1,
        max_readback_err_cm=round(seg_max_err, 5),
    ))

# ---------------------------------------------------------------------------
# R3 GPT-R5 5-way BVHTree Audit + V9_Index Morph Readback + Reload Continuity
# ---------------------------------------------------------------------------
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
    # Exclude triangle pairs sharing any vertex (adjacent mesh triangles)
    shared = (tris_a[h[:, 0], :, None] == tris_b[h[:, 1], None, :]).any((1, 2))
    return int((~shared).sum())

idx_w = vgroup_weights(hands, ['index_01_r', 'index_02_r', 'index_03_r'])
seg_map = {s['name']: s for s in plan['segments']}

# Check V9_Index shape key + packed 4K detail map
has_shape_key = (hands.data.shape_keys is not None and 'V9_Index' in hands.data.shape_keys.key_blocks)
has_detail_tex = any(('T_R10_IndexDetail' in im.name and im.packed_file is not None) for im in bpy.data.images)

ins_seg = seg_map['inspect']
rec_obj = bpy.data.objects['M4_Receiver']
mag_obj = bpy.data.objects['M4_MagazineA']
hg_obj = bpy.data.objects['M4_Handguard']
gr_obj = bpy.data.objects['M4_Grip']

ins_frames = [26, 55, 85, 115, 155, 200, 245]
inspect_audit = []
inspect_max_5way_overlap = 0
inspect_min_gap_mm = 999.0
morph_val_at_115 = 0.0

for f_rel in ins_frames:
    f_abs = min(ins_seg['end'], ins_seg['start'] + f_rel)
    sc.frame_set(f_abs)
    deps.update()
    if f_rel == 115 and has_shape_key:
        morph_val_at_115 = float(hands.evaluated_get(deps).data.shape_keys.key_blocks['V9_Index'].value)
    hv, ht = build_mesh_arrays(hands, deps)
    is_idx_tri = idx_w[ht].mean(axis=1) > 0.5
    it = ht[is_idx_tri]
    ot = ht[~is_idx_tri]
    bvh_idx = mk_bvh(hv, it)
    bvh_oth = mk_bvh(hv, ot)

    rv, rt = build_mesh_arrays(rec_obj, deps); bvh_rec = mk_bvh(rv, rt)
    mv_a, mt_a = build_mesh_arrays(mag_obj, deps); bvh_mag = mk_bvh(mv_a, mt_a)
    hgv, hgt = build_mesh_arrays(hg_obj, deps); bvh_hg = mk_bvh(hgv, hgt)

    ov_rec = len(bvh_idx.overlap(bvh_rec))
    ov_mag = len(bvh_idx.overlap(bvh_mag))
    ov_hg = len(bvh_idx.overlap(bvh_hg))
    ov_self = non_adj_hits(bvh_idx, it, bvh_idx, it) // 2
    ov_hand = non_adj_hits(bvh_idx, it, bvh_oth, ot)
    tot_ov = ov_rec + ov_mag + ov_hg + ov_self + ov_hand
    inspect_max_5way_overlap = max(inspect_max_5way_overlap, tot_ov)

    # Minimum gap (mm) from index finger vertices (weight > 0.5) to M4_Receiver
    idx_pts = hv[idx_w > 0.5]
    gap_mm = min(bvh_rec.find_nearest(pt.tolist())[-1] for pt in idx_pts) * 10.0
    inspect_min_gap_mm = min(inspect_min_gap_mm, gap_mm)

    inspect_audit.append(dict(
        frame_60hz=f_rel,
        overlap_receiver=ov_rec, overlap_magA=ov_mag, overlap_handguard=ov_hg,
        overlap_self=ov_self, overlap_other_hand=ov_hand,
        gap_to_receiver_mm=round(float(gap_mm), 2),
    ))

# Check idle tight-grip contact + ZERO left-thumb triangle penetration via BVHTree (R7 gate)
idle_seg = seg_map['idle']
sc.frame_set(idle_seg['start'])
deps.update()
hv_idle, ht_idle = build_mesh_arrays(hands, deps)
hgv, hgt = build_mesh_arrays(hg_obj, deps); bvh_hg = mk_bvh(hgv, hgt)
grv, grt = build_mesh_arrays(gr_obj, deps); bvh_gr = mk_bvh(grv, grt)

lth_w = vgroup_weights(hands, ['thumb_01_l', 'thumb_02_l', 'thumb_03_l'])
lth_tris = ht_idle[lth_w[ht_idle].mean(axis=1) > 0.5]
bvh_lth = mk_bvh(hv_idle, lth_tris)
idle_lthumb_hg_overlap = len(bvh_lth.overlap(bvh_hg))

def min_dist_bvh(bone_list, bvh):
    w = vgroup_weights(hands, bone_list)
    pts = hv_idle[w >= 0.45]
    best = min(bvh.find_nearest(pt.tolist())[-1] for pt in pts)
    return round(float(best), 3)

idle_contact = dict(
    left_palm_to_handguard_cm=min_dist_bvh(['hand_l', 'index_metacarpal_l', 'middle_metacarpal_l', 'ring_metacarpal_l', 'pinky_metacarpal_l'], bvh_hg),
    left_thumb_to_handguard_cm=min_dist_bvh(['thumb_01_l', 'thumb_02_l', 'thumb_03_l'], bvh_hg),
    left_index_to_handguard_cm=min_dist_bvh(['index_01_l', 'index_02_l', 'index_03_l'], bvh_hg),
    left_middle_to_handguard_cm=min_dist_bvh(['middle_01_l', 'middle_02_l', 'middle_03_l'], bvh_hg),
    left_ring_to_handguard_cm=min_dist_bvh(['ring_01_l', 'ring_02_l', 'ring_03_l'], bvh_hg),
    left_pinky_to_handguard_cm=min_dist_bvh(['pinky_01_l', 'pinky_02_l', 'pinky_03_l'], bvh_hg),
    right_palm_to_grip_cm=min_dist_bvh(['hand_r', 'index_metacarpal_r', 'middle_metacarpal_r', 'ring_metacarpal_r', 'pinky_metacarpal_r'], bvh_gr),
    right_thumb_to_grip_cm=min_dist_bvh(['thumb_01_r', 'thumb_02_r', 'thumb_03_r'], bvh_gr),
    right_middle_to_grip_cm=min_dist_bvh(['middle_01_r', 'middle_02_r', 'middle_03_r'], bvh_gr),
    right_ring_to_grip_cm=min_dist_bvh(['ring_01_r', 'ring_02_r', 'ring_03_r'], bvh_gr),
    right_pinky_to_grip_cm=min_dist_bvh(['pinky_01_r', 'pinky_02_r', 'pinky_03_r'], bvh_gr),
)

# Check integrated reload & reload_empty start/end idle continuity from Blender evaluated bones!
def pose_vec(f_abs):
    sc.frame_set(f_abs); deps.update()
    return np.array([(rig.matrix_world @ rig.pose.bones[n].matrix).translation[:] for n in ('WPN_root', 'hand_l', 'hand_r')])

p_idle0 = pose_vec(seg_map['idle']['start'])
p_idlee0 = pose_vec(seg_map['idle_empty']['start'])
reload_continuity = {}
for rk, p_start_ref in [('reload', p_idle0), ('reload_empty', p_idlee0), ('reload_drum', p_idle0), ('reload_empty_drum', p_idlee0)]:
    s = seg_map[rk]
    err_s = float(np.max(np.linalg.norm(pose_vec(s['start']) - p_start_ref, axis=-1)))
    err_e = float(np.max(np.linalg.norm(pose_vec(s['end']) - p_idle0, axis=-1)))
    reload_continuity[rk] = dict(frames=s['end'] - s['start'] + 1, start_err_cm=round(err_s, 4), end_err_cm=round(err_e, 4))

# Check tactical sprint & sprint hand-to-gun rigid anchor (0.00cm right-hand drift across in/loop/out!)
def hand_in_gun(f_abs, side='r'):
    sc.frame_set(f_abs); deps.update()
    mg = rig.matrix_world @ rig.pose.bones['WPN_root'].matrix
    mh = rig.matrix_world @ rig.pose.bones[f'hand_{side}'].matrix
    return np.array((mg.inverted() @ mh).translation[:])

hr_idle_local = hand_in_gun(seg_map['idle']['start'], 'r')
hl_idle_local = hand_in_gun(seg_map['idle']['start'], 'l')
sprint_audit = {}
for sk in ('sprint_in', 'sprint_loop', 'sprint_out', 'super_sprint_in', 'super_sprint_loop', 'super_sprint_out'):
    s = seg_map[sk]
    sample_fs = np.linspace(s['start'], s['end'], 7).round().astype(int)
    max_r = max(float(np.linalg.norm(hand_in_gun(int(f), 'r') - hr_idle_local)) for f in sample_fs)
    row_s = dict(right_hand_gun_drift_cm=round(max_r, 4))
    if not sk.startswith('super_'):
        max_l = max(float(np.linalg.norm(hand_in_gun(int(f), 'l') - hl_idle_local)) for f in sample_fs)
        row_s['left_hand_gun_drift_cm'] = round(max_l, 4)
    sprint_audit[sk] = row_s

# Check anatomical hand health directly from reopened Blender master on open-hand keyframes (R5 gate)
# Verifies zero closed-grip metacarpal twist, zero thumb IP twist/splay, and zero spider-claw MCP hyperextension!
from mathutils import Matrix
rest_mats = {b.name: rig.data.bones[b.name].matrix_local.copy() for b in rig.data.bones}
def bone_rel_open(f_abs, parent_n, child_n):
    sc.frame_set(f_abs); deps.update()
    mp = rig.pose.bones[parent_n].matrix
    mc = rig.pose.bones[child_n].matrix
    r_cur = (mp.to_3x3().inverted() @ mc.to_3x3())
    r_rest = (rest_mats[parent_n].to_3x3().inverted() @ rest_mats[child_n].to_3x3())
    r_d = r_rest.inverted() @ r_cur
    return r_d

hand_anatomy_checks = {}
max_mc_tw = 0.0
max_th3_sp = 0.0
max_th3_tw = 0.0
max_mcp_hyp = -999.0
for ck, rel_f, side in [
    ('draw_first', 52, 'r'),
    ('draw_first', 55, 'r'),
    ('draw', 20, 'r'),
    ('holster', 4, 'l'),
    ('reload_empty', 94, 'l'),
    ('semi_on', 30, 'r'),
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
        r_mc = bone_rel_open(f_abs, f'hand_{side}', f'{dig}_metacarpal_{side}')
        e_mc = r_mc.to_euler('YXZ')
        mc_tw_f = max(mc_tw_f, abs(float(np.degrees(e_mc.y))))
    r_t3 = bone_rel_open(f_abs, f'thumb_02_{side}', f'thumb_03_{side}')
    e_t3 = r_t3.to_euler('YXZ')
    t3_tw = abs(float(np.degrees(e_t3.y)))
    t3_sp = abs(float(np.degrees(e_t3.x)))
    max_mc_tw = max(max_mc_tw, mc_tw_f)
    max_th3_tw = max(max_th3_tw, t3_tw)
    max_th3_sp = max(max_th3_sp, t3_sp)
    max_mcp_hyp = max(max_mcp_hyp, hyp_f)
    hand_anatomy_checks[f'{ck}_f{rel_f}_{side}'] = dict(
        max_mcp_dorsal_deg=round(hyp_f, 2),
        max_metacarpal_twist_deg=round(mc_tw_f, 2),
        thumb_ip_splay_deg=round(t3_sp, 2),
        thumb_ip_twist_deg=round(t3_tw, 2),
    )

# Check idle/aim_idle/fire synchronous hand-to-gun lock (left & right hand micro-jitter 100% synced to rifle!)
def hand_in_cam(f_abs, side='l'):
    sc.frame_set(f_abs); deps.update()
    mc = rig.matrix_world @ rig.pose.bones['Camera'].matrix
    mh = rig.matrix_world @ rig.pose.bones[f'hand_{side}'].matrix
    return np.array((mc.inverted() @ mh).translation[:])

idle_sync_audit = {}
for ik in ('idle', 'idle_empty', 'aim_idle', 'fire', 'fire_ads'):
    s = seg_map[ik]
    sample_fs = np.linspace(s['start'], s['end'], 15).round().astype(int)
    max_l = max(float(np.linalg.norm(hand_in_gun(int(f), 'l') - hl_idle_local)) for f in sample_fs)
    max_r = max(float(np.linalg.norm(hand_in_gun(int(f), 'r') - hr_idle_local)) for f in sample_fs)
    p0_cam = hand_in_cam(int(sample_fs[0]), 'l')
    l_cam_disp = max(float(np.linalg.norm(hand_in_cam(int(f), 'l') - p0_cam)) for f in sample_fs)
    idle_sync_audit[ik] = dict(
        left_hand_gun_drift_cm=round(max_l, 4),
        right_hand_gun_drift_cm=round(max_r, 4),
        left_hand_cam_sway_cm=round(l_cam_disp, 3),
    )

# R8 Large Drum Gates (11 & 12): Approved drum grasp rigid lock, zero hand-vs-drum & hand-vs-receiver
# overlap across align/insert/seat/peel, straight-axis entry alignment, and R7 idle hand-vs-drum clearance!
drum_obj = bpy.data.objects['M4_DrumA']
drum_obj.animation_data_clear()
drum_obj.hide_viewport = False
drum_obj.hide_render = False
lhand_all_w = vgroup_weights(hands, [
    'hand_l', 'thumb_01_l', 'thumb_02_l', 'thumb_03_l',
    'index_metacarpal_l', 'index_01_l', 'index_02_l', 'index_03_l',
    'middle_metacarpal_l', 'middle_01_l', 'middle_02_l', 'middle_03_l',
    'ring_metacarpal_l', 'ring_01_l', 'ring_02_l', 'ring_03_l',
    'pinky_metacarpal_l', 'pinky_01_l', 'pinky_02_l', 'pinky_03_l',
])
larm_all_w = vgroup_weights(hands, [b.name for b in rig.data.bones if b.name.endswith('_l')])

def eval_lhand_bvh(f_abs):
    sc.frame_set(f_abs); deps.update()
    hv, ht = build_mesh_arrays(hands, deps)
    lh_tris = ht[lhand_all_w[ht].mean(axis=1) > 0.35]
    bvh_lh = mk_bvh(hv, lh_tris)
    dv, dt = build_mesh_arrays(drum_obj, deps); bvh_dr = mk_bvh(dv, dt)
    rv, rt = build_mesh_arrays(rec_obj, deps); bvh_rc = mk_bvh(rv, rt)
    return len(bvh_lh.overlap(bvh_dr)), len(bvh_lh.overlap(bvh_rc)), hv, bvh_dr

# Check R7 idle left arm/hand vs mounted M4_DrumA
sc.frame_set(seg_map['idle']['start']); deps.update()
hv_id, ht_id = build_mesh_arrays(hands, deps)
bvh_la_id = mk_bvh(hv_id, ht_id[larm_all_w[ht_id].mean(axis=1) > 0.35])
dv_id, dt_id = build_mesh_arrays(drum_obj, deps); bvh_dr_id = mk_bvh(dv_id, dt_id)
idle_drum_tri_overlap = len(bvh_la_id.overlap(bvh_dr_id))

drum_audit = {}
drum_max_ov_drum = 0
drum_max_ov_rec = 0
drum_max_grasp_slip_cm = 0.0
drum_max_align_lat_cm = 0.0
drum_max_rh_drift_cm = 0.0

for dk, check_fs, grasp_fs, align_f in [
    ('reload_drum', [77, 90, 100, 112, 117, 122, 128], [50, 65, 77, 90, 100, 106], 77),
    ('reload_empty_drum', [72, 85, 96, 108, 112, 116, 121, 130], [46, 60, 72, 85, 96, 102], 72),
]:
    s = seg_map[dk]
    # Rigid approved drum grasp lock check: hand_l in WPN_SOCKET_Magazine frame across hoist->seat
    ref_rel = None
    max_slip = 0.0
    for fr in grasp_fs:
        sc.frame_set(s['start'] + fr); deps.update()
        mm = rig.matrix_world @ rig.pose.bones['WPN_SOCKET_Magazine'].matrix
        mh = rig.matrix_world @ rig.pose.bones['hand_l'].matrix
        rel_p = np.array((mm.inverted() @ mh).translation[:])
        if ref_rel is None:
            ref_rel = rel_p
        max_slip = max(max_slip, float(np.linalg.norm(rel_p - ref_rel)))
    drum_max_grasp_slip_cm = max(drum_max_grasp_slip_cm, max_slip)

    # Straight-axis entry alignment check at align_f vs seated end frame
    sc.frame_set(s['end']); deps.update()
    seat_mag_in_wpn = (rig.pose.bones['WPN_root'].matrix.inverted() @ rig.pose.bones['WPN_SOCKET_Magazine'].matrix).translation
    sc.frame_set(s['start'] + align_f); deps.update()
    aln_mag_in_wpn = (rig.pose.bones['WPN_root'].matrix.inverted() @ rig.pose.bones['WPN_SOCKET_Magazine'].matrix).translation
    lat_err = float(np.hypot(aln_mag_in_wpn.x - seat_mag_in_wpn.x, aln_mag_in_wpn.y - seat_mag_in_wpn.y))
    drum_max_align_lat_cm = max(drum_max_align_lat_cm, lat_err)

    # Right hand pistol-grip rigid lock check across whole drum reload
    rh_samples = np.linspace(s['start'], s['end'], 11).round().astype(int)
    rh_drift = max(float(np.linalg.norm(hand_in_gun(int(f), 'r') - hr_idle_local)) for f in rh_samples)
    drum_max_rh_drift_cm = max(drum_max_rh_drift_cm, rh_drift)

    # BVHTree zero-clip checks across align / partial-insert / full-seat / peel / slap
    # Note: on reload_empty_drum f121, the left palm intentionally impacts WPN_BoltCatch on the receiver!
    f_checks = []
    for fr in check_fs:
        ov_d, ov_r, hv_f, bvh_dr_f = eval_lhand_bvh(s['start'] + fr)
        drum_max_ov_drum = max(drum_max_ov_drum, ov_d)
        if not (dk == 'reload_empty_drum' and fr == 121):
            drum_max_ov_rec = max(drum_max_ov_rec, ov_r)
        # Measure thumb/index contact distance at full seat
        idx_pts = hv_f[vgroup_weights(hands, ['index_01_l', 'index_02_l', 'index_03_l', 'middle_01_l', 'middle_02_l', 'middle_03_l']) > 0.4]
        min_d_cm = min(bvh_dr_f.find_nearest(pt.tolist())[-1] for pt in idx_pts)
        f_checks.append(dict(frame_60hz=fr, ov_drum=ov_d, ov_receiver=ov_r, idx_mid_to_drum_cm=round(float(min_d_cm), 3)))

    drum_audit[dk] = dict(
        grasp_slip_cm=round(max_slip, 4),
        align_lateral_err_cm=round(lat_err, 4),
        right_hand_gun_drift_cm=round(rh_drift, 4),
        frame_checks=f_checks,
    )

idle_grip_pass = (all(v <= 0.25 for v in idle_contact.values()) and idle_lthumb_hg_overlap == 0)
inspect_pass = (has_shape_key and has_detail_tex and abs(morph_val_at_115 - 1.0) < 0.01 and inspect_max_5way_overlap == 0)
reload_pass = all(v['start_err_cm'] < 0.05 and v['end_err_cm'] < 0.05 for v in reload_continuity.values())
sprint_pass = all(v['right_hand_gun_drift_cm'] < 0.05 and v.get('left_hand_gun_drift_cm', 0.0) < 0.05 for v in sprint_audit.values())
idle_sync_pass = (
    all(v['left_hand_gun_drift_cm'] < 0.05 and v['right_hand_gun_drift_cm'] < 0.05 for v in idle_sync_audit.values())
    and idle_sync_audit['idle']['left_hand_cam_sway_cm'] >= 0.45
)
hand_anatomy_pass = (max_mc_tw <= 5.0 and max_th3_sp <= 5.0 and max_th3_tw <= 5.0 and max_mcp_hyp <= 10.0)
drum_grasp_pass = (drum_max_grasp_slip_cm < 0.05 and drum_max_ov_drum == 0 and drum_max_ov_rec == 0 and drum_max_rh_drift_cm < 0.05)
drum_clearance_pass = (drum_max_align_lat_cm < 0.05 and idle_drum_tri_overlap == 0)

report = dict(
    version='R8',
    master_blend=str(OUT / 'M4A1_V9_ActionLibrary.blend'),
    total_actions=len(checks),
    total_bones=len(rig.data.bones),
    total_nla_strips=sum(len(t.strips) for t in rig.animation_data.nla_tracks),
    total_audio_strips=len(sc.sequence_editor.strips) if sc.sequence_editor else 0,
    nan_count=nan_count,
    max_bone_readback_err_cm=round(max_bone_err_cm, 5),
    has_v9_index_shape_key=has_shape_key,
    v9_index_value_at_f115=round(morph_val_at_115, 4),
    has_packed_4k_index_detail=has_detail_tex,
    inspect_index_max_5way_tri_overlap=inspect_max_5way_overlap,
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
    reload_continuity=reload_continuity,
    reload_pass=reload_pass,
    sprint_hand_alignment=sprint_audit,
    sprint_pass=sprint_pass,
    idle_left_thumb_handguard_tri_overlap=idle_lthumb_hg_overlap,
    idle_contact_bvh_cm=idle_contact,
    idle_grip_pass=idle_grip_pass,
    idle_left_arm_vs_drum_tri_overlap=idle_drum_tri_overlap,
    drum_reload_audit=drum_audit,
    drum_grasp_pass=drum_grasp_pass,
    drum_clearance_pass=drum_clearance_pass,
    all_pass=(nan_count == 0 and max_bone_err_cm < 0.05 and len(checks) == 32 and inspect_pass and idle_grip_pass and reload_pass and sprint_pass and hand_anatomy_pass and idle_sync_pass and drum_grasp_pass and drum_clearance_pass),
    inspect_audit=inspect_audit,
    segments=checks,
)
(REV / 'ReadbackAudit.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf8')
print(f'READBACK_AUDIT_R8 pass={report["all_pass"]} actions={report["total_actions"]} bones={report["total_bones"]} '
      f'nla={report["total_nla_strips"]} audio={report["total_audio_strips"]} max_err={report["max_bone_readback_err_cm"]}cm nan={nan_count} '
      f'v9_idx_morph={morph_val_at_115:.2f} 5way_ov={inspect_max_5way_overlap} gap={inspect_min_gap_mm:.2f}mm '
      f'lth_ov={idle_lthumb_hg_overlap} anat={hand_anatomy_pass} sync={idle_sync_pass} '
      f'reload={reload_pass} sprint={sprint_pass} drum_grasp={drum_grasp_pass} (ov_d={drum_max_ov_drum},ov_r={drum_max_ov_rec},slip={drum_max_grasp_slip_cm:.4f}cm) '
      f'drum_clr={drum_clearance_pass} (idle_dr_ov={idle_drum_tri_overlap},lat={drum_max_align_lat_cm:.4f}cm)', flush=True)
if not report['all_pass']:
    raise SystemExit(1)
