"""Upgrade ALL 4 Group D UWeaponGripProfile PRISM assets (SVD 12 clips, SVCH 12 clips, RSH12 24 clips, AKM_BF 13 clips = 61 clips)
from their exact 1:1 vertical counterpart profiles onto Super90's canonical PRX-7H blade pose
+ 19-finger wrapped-thumb curl + exact ArmHinge55 2-bone IK.
Preserves 100.000% of every non-left-arm bone track from DA_*_vertical verbatim (zero loss on right-hand/SVCH/RSH12 body tracks!).
Runs inside UE 5.8 -run=pythonscript -NullRHI -Multiprocess."""
import gc, json, math, sys
from pathlib import Path
import unreal as u

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\PrismUniform_20261223")
from prism_solver_lib import (
    FINGER_NAMES,
    v_add, v_sub, v_mul, v_dist, v_lerp, smoothstep,
    m_mul, m_T, m_vec, q_norm, q_inv, q_mul, q_ang_deg, q_slerp, q2m, m2q,
    solve_arm_hinge55,
)

WORK = Path(r"D:\FPS3D\FPSGAME\Work\PrismUniform_20261223")
PROBE = json.loads((WORK / "all16_prism_probe.json").read_text(encoding="utf8"))
GOLD = json.loads((WORK / "super90_prism_gold_template.json").read_text(encoding="utf8"))
BFR = json.loads((WORK / "prx7h_blade_frames.json").read_text(encoding="utf8"))

P_HAND_IN_BLADE = tuple(GOLD["p_hand_in_blade_cm"])
R_HAND_IN_BLADE = tuple(tuple(r) for r in GOLD["R_hand_in_blade"])
GOLD_FINGERS = {fn: q_norm(tuple(GOLD["finger_quats_xyzw"][fn])) for fn in FINGER_NAMES}

ARM_BONES = [
    "clavicle_l", "upperarm_l", "upperarm_twist_01_l", "upperarm_twist_02_l",
    "lowerarm_l", "lowerarm_aux_l", "lowerarm_twist_02_l", "lowerarm_twist_01_l", "hand_l",
]
EAL = u.EditorAssetLibrary

def u_v(t): return (float(t.x), float(t.y), float(t.z))
def u_q(q): return q_norm((float(q.x), float(q.y), float(q.z), float(q.w)))
def to_uv(v): return u.Vector(float(v[0]), float(v[1]), float(v[2]))
def to_uq(q):
    qn = q_norm(q)
    return u.Quat(float(qn[0]), float(qn[1]), float(qn[2]), float(qn[3]))

def make_from_xz_ue(fwd, up):
    return u.MathLibrary.make_rot_from_xz(fwd, up).quaternion()

def make_tf(loc, quat_or_rot, scl=None):
    rot = quat_or_rot.rotator() if isinstance(quat_or_rot, u.Quat) else quat_or_rot
    s = scl if scl is not None else u.Vector(1.0, 1.0, 1.0)
    t = u.Transform(location=loc, rotation=rot, scale=s)
    if isinstance(quat_or_rot, u.Quat):
        t.rotation = quat_or_rot
    return t

def compute_mount_rel_tf(cfg_key):
    if cfg_key in ("SVD", "AKM_BF"):
        return make_tf(u.Vector(0, 0, 0), u.Quat(0, 0, 0, 1), u.Vector(0.01, 0.01, 0.01))
    if cfg_key == "SVCH":
        h = math.radians(-5.0) * 0.5
        q = u.Quat(0.0, math.sin(h), 0.0, math.cos(h))
        loc = q.rotate_vector(u.Vector(-0.305, 0.0, 2.18)) * 0.01
        return make_tf(loc, q, u.Vector(0.01, 0.01, 0.01))
    if cfg_key == "RSH12":
        fwd = u.Vector(0.0, 0.9980492592, -0.0624317825)
        up = u.Vector(0.0, 0.0624317825, 0.9980492592)
        orig = u.Vector(-0.0001100056, 0.1150264516, -0.0183265284)
        contact = orig + fwd * 0.094 + up * 0.0194712
        q = make_from_xz_ue(fwd, up)
        return make_tf(contact, q, u.Vector(0.01, 0.01, 0.01))
    raise ValueError(cfg_key)

def get_ref_skel(sk):
    mod = u.SkeletonModifier(); mod.set_skeletal_mesh(sk)
    names = [str(n) for n in mod.get_all_bone_names()]
    nset = set(names)
    pars = {}
    g_tf = {}
    for bn in names:
        p = str(mod.get_parent_name(u.Name(bn)))
        pars[bn] = None if (not p or p == "None" or p not in nset) else p
        g_tf[bn] = mod.get_bone_transform(u.Name(bn), True)
    return names, pars, g_tf

def compute_blade_hand_target_in_root(cfg_key, grip_key, g_bind):
    rel_tf = compute_mount_rel_tf(cfg_key)
    bf = BFR[grip_key]
    p_a = rel_tf.transform_location(to_uv(bf["blade_ctr_local_cm"]))
    p_b_comp = u_v(g_bind["WPN_root"].transform_location(p_a))
    R_anc = q2m(u_q(g_bind["WPN_root"].rotation))
    R_rel = q2m(u_q(rel_tf.rotation))
    R_b_comp = m_mul(m_mul(R_anc, R_rel), tuple(tuple(r) for r in bf["R_blade_local"]))
    P_h_comp = v_add(p_b_comp, m_vec(R_b_comp, P_HAND_IN_BLADE))
    R_h_comp = m_mul(R_b_comp, R_HAND_IN_BLADE)
    P_anc = u_v(g_bind["WPN_root"].translation)
    return m_vec(m_T(R_anc), v_sub(P_h_comp, P_anc)), m_mul(m_T(R_anc), R_h_comp)

def extract_track_dict(clip_obj):
    out = {}
    for tr in clip_obj.get_editor_property("tracks"):
        bn = str(tr.get_editor_property("bone"))
        times = [float(x) for x in tr.get_editor_property("times")]
        vals = [float(x) for x in tr.get_editor_property("values")]
        out[bn] = (times, vals)
    return out

def sample_track(track_tuple, t):
    times, vals = track_tuple
    n = len(times)
    def rk(i):
        o = i * 10
        return (vals[o], vals[o+1], vals[o+2]), q_norm((vals[o+3], vals[o+4], vals[o+5], vals[o+6])), (vals[o+7], vals[o+8], vals[o+9])
    if n == 1 or t <= times[0]:
        return rk(0)
    if t >= times[-1]:
        return rk(n - 1)
    lo, hi = 0, n - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if times[mid] <= t: lo = mid
        else: hi = mid
    a = (t - times[lo]) / max(1e-9, times[hi] - times[lo])
    p0, q0, s0 = rk(lo); p1, q1, s1 = rk(hi)
    return v_lerp(p0, p1, a), q_slerp(q0, q1, a), v_lerp(s0, s1, a)

def apply_tracks_to_pose(names, pars, base_tfs, tracks_dict, t):
    loc = {}
    for n, tf in zip(names, base_tfs):
        p = u_v(tf.translation); q = u_q(tf.rotation); s = u_v(tf.scale3d)
        if n in tracks_dict:
            dp, dq, ds = sample_track(tracks_dict[n], t)
            p = v_add(p, dp)
            q = q_mul(dq, q)
            s = v_add(s, ds)
        loc[n] = make_tf(to_uv(p), to_uq(q), to_uv(s))
    comp = {}
    for n in names:
        pa = pars[n]
        comp[n] = loc[n] if pa is None else u.MathLibrary.compose_transforms(loc[n], comp[pa])
    return loc, comp

def delta_err(a, b):
    # Matches WeaponGripProfile.cpp L102-107 exact error metric
    p0, q0, s0 = a; p1, q1, s1 = b
    ep = v_dist(p0, p1) / 0.0001
    er = q_ang_deg(q0, q1) / 0.01
    es = v_dist(s0, s1) / 0.000001
    return max(ep, er, es)

def interp_delta(a, b, alpha):
    return v_lerp(a[0], b[0], alpha), q_slerp(a[1], b[1], alpha), v_lerp(a[2], b[2], alpha)

def compress_track(bone_name, samples, duration, steps):
    zero = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0))
    if not any(delta_err(s, zero) > 1.0 for s in samples):
        return None
    keys = [0]
    b_const = all(delta_err(samples[0], samples[i]) <= 1.0 for i in range(1, steps + 1))
    if not b_const:
        keys.append(steps)
        pending = [(0, steps)]
        while pending:
            r0, r1 = pending.pop()
            mx = 1.0; split = -1
            for i in range(r0 + 1, r1):
                e = delta_err(samples[i], interp_delta(samples[r0], samples[r1], float(i - r0) / float(r1 - r0)))
                if e > mx:
                    mx = e; split = i
            if split >= 0:
                keys.append(split)
                pending.append((r0, split))
                pending.append((split, r1))
        keys.sort()
    times = [float(i) * duration / float(steps) for i in keys]
    vals = []
    for i in keys:
        p, q, s = samples[i]
        vals.extend([float(p[0]), float(p[1]), float(p[2]), float(q[0]), float(q[1]), float(q[2]), float(q[3]), float(s[0]), float(s[1]), float(s[2])])
    return {"bone": bone_name, "times": times, "values": vals}

def upgrade_group_d_weapon(cfg_key, e):
    sk = EAL.load_asset(e["sk"])
    da_v = EAL.load_asset(e["da_vert"]["path"])
    da_p = EAL.load_asset(e["da_prism"]["path"])
    assert sk and da_v and da_p, f"Missing Group D assets for {cfg_key}"
    names, pars, g_bind = get_ref_skel(sk)
    P_prism_gun, R_prism_gun = compute_blade_hand_target_in_root(cfg_key, e["grip_key"], g_bind)
    Q_prism_gun = m2q(R_prism_gun)

    bind_pos = {bn: u_v(g_bind[bn].translation) for bn in ARM_BONES if bn in g_bind}
    bind_rot = {bn: q2m(u_q(g_bind[bn].rotation)) for bn in ARM_BONES if bn in g_bind}
    edit_arm = [bn for bn in ARM_BONES if bn in g_bind]
    edit_fingers = [fn for fn in FINGER_NAMES if fn in g_bind]
    edit_set = set(edit_arm + edit_fingers)
    has_aux = "lowerarm_aux_l" in g_bind
    has_u1  = "upperarm_twist_01_l" in g_bind
    has_u2  = "upperarm_twist_02_l" in g_bind
    has_l2  = "lowerarm_twist_02_l" in g_bind
    has_l1  = "lowerarm_twist_01_l" in g_bind

    v_clips = list(da_v.get_editor_property("clips"))
    p_family = str(da_p.get_editor_property("family"))

    # Find idle clip in da_v to measure planted vertical hand_l in WPN_root space!
    idle_clip = next((c for c in v_clips if c.get_editor_property("base") and c.get_editor_property("base").get_name().lower().endswith("_idle")), v_clips[0])
    idle_base = idle_clip.get_editor_property("base")
    idle_tr = extract_track_dict(idle_clip)
    base_tfs_0 = u.AnimationLibrary.get_bone_poses_for_time(idle_base, names, 0.0, False, sk)
    _, comp_vi = apply_tracks_to_pose(names, pars, base_tfs_0, idle_tr, 0.0)
    R_r0 = q2m(u_q(comp_vi["WPN_root"].rotation)); P_r0 = u_v(comp_vi["WPN_root"].translation)
    P_vert_idle_gun = m_vec(m_T(R_r0), v_sub(u_v(comp_vi["hand_l"].translation), P_r0))
    Q_vert_idle_gun = m2q(m_mul(m_T(R_r0), q2m(u_q(comp_vi["hand_l"].rotation))))

    dP_gun = v_sub(P_prism_gun, P_vert_idle_gun)
    dQ_gun = q_mul(q_inv(Q_vert_idle_gun), Q_prism_gun)
    print(f"GROUP_D_INIT {cfg_key:9s} | fam={p_family} clips={len(v_clips)} | dP_gun={[round(x,2) for x in dP_gun]} dAng={q_ang_deg((0,0,0,1), dQ_gun):.1f}deg", flush=True)

    json_clips = []
    clip_summary = []
    for cl in v_clips:
        base = cl.get_editor_property("base")
        assert base is not None
        dur = float(base.get_play_length())
        steps = max(1, int(round(dur * 120.0)))
        v_tracks = extract_track_dict(cl)

        # Keep ALL non-left-arm tracks verbatim from DA_*_vertical (100.000% lossless!)
        out_tracks = []
        for bn, (ts, vs) in v_tracks.items():
            if bn not in edit_set:
                out_tracks.append({"bone": bn, "times": ts, "values": vs})

        # Sample left-arm + 19 left-finger bones at 120 Hz, upgrade planted frames smoothly, extract exact deltas vs Base!
        per_bone_deltas = {bn: [] for bn in (edit_arm + edit_fingers)}
        planted_cnt = 0
        for fi in range(steps + 1):
            t = float(fi) * dur / float(steps)
            base_tfs = u.AnimationLibrary.get_bone_poses_for_time(base, names, t, False, sk)
            base_loc = dict(zip(names, base_tfs))
            loc_v, comp_v = apply_tracks_to_pose(names, pars, base_tfs, v_tracks, t)

            R_r = q2m(u_q(comp_v["WPN_root"].rotation)); P_r = u_v(comp_v["WPN_root"].translation)
            P_h_gun = m_vec(m_T(R_r), v_sub(u_v(comp_v["hand_l"].translation), P_r))
            Q_h_gun = m2q(m_mul(m_T(R_r), q2m(u_q(comp_v["hand_l"].rotation))))
            d_pos = v_dist(P_h_gun, P_vert_idle_gun)
            d_ang = q_ang_deg(Q_h_gun, Q_vert_idle_gun)
            w_p = (1.0 - smoothstep(2.0, 9.0, d_pos)) * (1.0 - smoothstep(18.0, 42.0, d_ang))

            loc_out = dict(loc_v)
            if w_p > 1e-4:
                planted_cnt += 1
                P_goal_gun = v_add(P_h_gun, v_mul(dP_gun, w_p))
                Q_goal_gun = q_mul(Q_h_gun, q_slerp((0.0, 0.0, 0.0, 1.0), dQ_gun, w_p))
                P_h_goal = v_add(P_r, m_vec(R_r, P_goal_gun))
                R_h_goal = m_mul(R_r, q2m(Q_goal_gun))

                cur_pos = {bn: u_v(comp_v[bn].translation) for bn in edit_arm}
                cur_rot = {bn: q2m(u_q(comp_v[bn].rotation)) for bn in edit_arm}
                arm_p, arm_r = solve_arm_hinge55(
                    bind_pos, bind_rot, cur_pos, cur_rot,
                    P_h_goal, R_h_goal,
                    has_aux=has_aux, has_u1=has_u1, has_u2=has_u2, has_l2=has_l2, has_l1=has_l1,
                    keep_upper_base_rot=True,
                )
                comp_out = dict(comp_v)
                for bn in edit_arm:
                    comp_out[bn] = make_tf(to_uv(arm_p[bn]), to_uq(m2q(arm_r[bn])), comp_v[bn].scale3d)
                for bn in edit_arm:
                    pa = pars[bn]
                    loc_out[bn] = comp_out[bn] if pa is None else u.MathLibrary.make_relative_transform(comp_out[bn], comp_out[pa])
                for fn in edit_fingers:
                    tf_f = loc_v[fn]
                    qf = q_slerp(u_q(tf_f.rotation), GOLD_FINGERS[fn], w_p)
                    loc_out[fn] = make_tf(tf_f.translation, to_uq(qf), tf_f.scale3d)

            for bn in (edit_arm + edit_fingers):
                b_tf = base_loc[bn]; a_tf = loc_out[bn]
                dp = v_sub(u_v(a_tf.translation), u_v(b_tf.translation))
                dq = q_mul(u_q(a_tf.rotation), q_inv(u_q(b_tf.rotation)))
                ds = v_sub(u_v(a_tf.scale3d), u_v(b_tf.scale3d))
                per_bone_deltas[bn].append((dp, dq, ds))

        for bn in (edit_arm + edit_fingers):
            tr = compress_track(bn, per_bone_deltas[bn], dur, steps)
            if tr is not None:
                out_tracks.append(tr)

        json_clips.append({"base": base.get_path_name(), "duration": dur, "tracks": out_tracks})
        clip_summary.append({"base": base.get_name(), "steps": steps, "planted": planted_cnt, "tracks": len(out_tracks)})

    payload = json.dumps({"family": p_family, "clips": json_clips})
    assert da_p.set_shared_clips_from_json(payload), f"SetSharedClipsFromJson failed for {cfg_key}"
    assert EAL.save_loaded_asset(da_p, False), f"Save failed for {cfg_key}"

    # Readback verify idle[0] matches canonical blade hand_l & gold fingers!
    p_clips_rb = list(da_p.get_editor_property("clips"))
    idle_rb = next(c for c in p_clips_rb if c.get_editor_property("base") == idle_base)
    rb_tr = extract_track_dict(idle_rb)
    loc_rb, comp_rb = apply_tracks_to_pose(names, pars, base_tfs_0, rb_tr, 0.0)
    R_rb = q2m(u_q(comp_rb["WPN_root"].rotation)); P_rb = u_v(comp_rb["WPN_root"].translation)
    P_h_rb = m_vec(m_T(R_rb), v_sub(u_v(comp_rb["hand_l"].translation), P_rb))
    Q_h_rb = m2q(m_mul(m_T(R_rb), q2m(u_q(comp_rb["hand_l"].rotation))))
    pos_err = v_dist(P_h_rb, P_prism_gun)
    rot_err = q_ang_deg(Q_h_rb, Q_prism_gun)
    f_err = max(q_ang_deg(u_q(loc_rb[fn].rotation), GOLD_FINGERS[fn]) for fn in edit_fingers)
    assert pos_err <= 0.05 and rot_err <= 0.15 and f_err <= 0.15, f"Group D readback failed {cfg_key}: pos={pos_err:.4f}cm rot={rot_err:.3f}deg f={f_err:.3f}deg"
    gc.collect()
    print(f"UPGRADED_GROUP_D {cfg_key:9s} | clips={len(json_clips)} | idle_rb pos={pos_err:.4f}cm rot={rot_err:.3f}deg f={f_err:.3f}deg", flush=True)
    return clip_summary

def main():
    receipt = {}
    for k in ("SVD", "SVCH", "RSH12", "AKM_BF"):
        receipt[k] = upgrade_group_d_weapon(k, PROBE["weapons"][k])
    total = sum(len(v) for v in receipt.values())
    (WORK / "group_d_upgrade_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print(f"UPGRADE_GROUP_D_DONE total_clips={total}", flush=True)

if __name__ == "__main__":
    main()
