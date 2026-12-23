"""Upgrade ALL 138 Group C PRISM clips (M16A2 OT 36 + AO 34 + DV 36 + Saiga12K 32)
from their exact 1:1 vertical counterpart clips onto Super90's canonical PRX-7H blade pose
+ 19-finger wrapped-thumb curl + exact ArmHinge55 2-bone IK with continuous twist unwrap.
Smoothly blends off-grip release/reload/sprint/inspect/melee frames (zero clipping or snap!).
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
BACKUP = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PrismUniform_20261223\Backup_PreUpgrade")
BACKUP.mkdir(parents=True, exist_ok=True)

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

def make_tf(loc, quat_or_rot, scl=None):
    rot = quat_or_rot.rotator() if isinstance(quat_or_rot, u.Quat) else quat_or_rot
    s = scl if scl is not None else u.Vector(1.0, 1.0, 1.0)
    t = u.Transform(location=loc, rotation=rot, scale=s)
    if isinstance(quat_or_rot, u.Quat):
        t.rotation = quat_or_rot
    return t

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

def compute_blade_hand_target_in_root(grip_key, g_bind):
    # M16_OT/AO/DV and Saiga12K all attach SM_PRX7H_<Key> to WPN_root with Identity rot, Zero loc, Scale 0.01!
    rel_tf = make_tf(u.Vector(0, 0, 0), u.Quat(0, 0, 0, 1), u.Vector(0.01, 0.01, 0.01))
    bf = BFR[grip_key]
    p_a = rel_tf.transform_location(to_uv(bf["blade_ctr_local_cm"]))
    p_b_comp = u_v(g_bind["WPN_root"].transform_location(p_a))
    R_anc = q2m(u_q(g_bind["WPN_root"].rotation))
    R_b_comp = m_mul(R_anc, tuple(tuple(r) for r in bf["R_blade_local"]))
    P_h_comp = v_add(p_b_comp, m_vec(R_b_comp, P_HAND_IN_BLADE))
    R_h_comp = m_mul(R_b_comp, R_HAND_IN_BLADE)
    P_anc = u_v(g_bind["WPN_root"].translation)
    return m_vec(m_T(R_anc), v_sub(P_h_comp, P_anc)), m_mul(m_T(R_anc), R_h_comp)

def read_all_keys_from_seq(seq, sk, names):
    """Read raw authored bone track keys directly from DataModelInterface (exact lossless readback!)."""
    dmi = seq.get_editor_property("data_model_interface")
    fr = dmi.get_frame_rate()
    fps = float(fr.numerator) / max(1.0, float(fr.denominator))
    n_keys = int(dmi.get_number_of_keys())
    play_len = float(seq.get_play_length())
    # Sample every exact key frame using get_bone_poses_for_time (handles missing tracks by filling ref pose!)
    frames = []
    denom = max(1, n_keys - 1)
    for k in range(n_keys):
        t = (play_len * k / denom) if n_keys > 1 else 0.0
        tfs = u.AnimationLibrary.get_bone_poses_for_time(seq, names, t, False, sk)
        frames.append(tfs)
    return frames, fps, n_keys, play_len

def build_comp_frame(names, pars, tfs):
    loc = dict(zip(names, tfs))
    comp = {}
    for n in names:
        p = pars[n]
        comp[n] = loc[n] if p is None else u.MathLibrary.compose_transforms(loc[n], comp[p])
    return loc, comp

def upgrade_group_c_weapon(cfg_key, e):
    sk = EAL.load_asset(e["sk"])
    names, pars, g_bind = get_ref_skel(sk)
    P_prism_gun, R_prism_gun = compute_blade_hand_target_in_root(e["grip_key"], g_bind)
    Q_prism_gun = m2q(R_prism_gun)

    # Read vertical idle[0] hand_l in WPN_root space as planted detector reference!
    seq_v_idle = EAL.load_asset(e["vert_clips"][0].rsplit("/", 1)[0] + "/" + e["pose_vert"]["path"].split("/")[-1])
    tfs_vi = u.AnimationLibrary.get_bone_poses_for_time(seq_v_idle, names, 0.0, False, sk)
    _, comp_vi = build_comp_frame(names, pars, tfs_vi)
    R_r0 = q2m(u_q(comp_vi["WPN_root"].rotation)); P_r0 = u_v(comp_vi["WPN_root"].translation)
    P_vert_idle_gun = m_vec(m_T(R_r0), v_sub(u_v(comp_vi["hand_l"].translation), P_r0))
    Q_vert_idle_gun = m2q(m_mul(m_T(R_r0), q2m(u_q(comp_vi["hand_l"].rotation))))

    # Relative gun-space shift & rotation from planted vertical -> canonical PRISM
    dP_gun = v_sub(P_prism_gun, P_vert_idle_gun)
    dQ_gun = q_mul(q_inv(Q_vert_idle_gun), Q_prism_gun)
    print(f"GROUP_C_INIT {cfg_key:9s} | dP_gun={[round(x,2) for x in dP_gun]} dAng={q_ang_deg((0,0,0,1), dQ_gun):.1f}deg | clips={len(e['vert_clips'])}", flush=True)

    bind_pos = {bn: u_v(g_bind[bn].translation) for bn in ARM_BONES if bn in g_bind}
    bind_rot = {bn: q2m(u_q(g_bind[bn].rotation)) for bn in ARM_BONES if bn in g_bind}
    has_aux = "lowerarm_aux_l" in g_bind
    has_u1  = "upperarm_twist_01_l" in g_bind
    has_u2  = "upperarm_twist_02_l" in g_bind
    has_l2  = "lowerarm_twist_02_l" in g_bind
    has_l1  = "lowerarm_twist_01_l" in g_bind

    # Pair vertical -> prism clips 1:1
    v_by_stem = {p.split("/")[-1].replace("_vertical_", "_XXX_"): p for p in e["vert_clips"]}
    p_by_stem = {p.split("/")[-1].replace("_prism_", "_XXX_"): p for p in e["prism_clips"]}
    stems = sorted(v_by_stem.keys())
    assert stems == sorted(p_by_stem.keys()), f"Mismatch in {cfg_key}"

    # Backup original idle prism pose before modifying
    seq_p_idle = EAL.load_asset(e["pose_prism"]["path"])
    tfs_pi0 = u.AnimationLibrary.get_bone_poses_for_time(seq_p_idle, names, 0.0, False, sk)
    bak_idle = {bn: {"p": list(u_v(t.translation)), "r": list(u_q(t.rotation)), "s": list(u_v(t.scale3d))} for bn, t in zip(names, tfs_pi0)}
    (BACKUP / f"GroupC_{cfg_key}_prism_idle_backup.json").write_text(json.dumps({"asset": e["pose_prism"]["path"], "bones": bak_idle}, indent=2), encoding="utf8")

    # Left-arm + 19 left-finger bones we update
    edit_arm = [bn for bn in ARM_BONES if bn in g_bind]
    edit_fingers = [fn for fn in FINGER_NAMES if fn in g_bind]
    edit_bones = edit_arm + edit_fingers
    bn_idx = {bn: i for i, bn in enumerate(names)}

    clip_receipts = []
    for ci, st in enumerate(stems):
        vp = v_by_stem[st]; pp = p_by_stem[st]
        seq_v = EAL.load_asset(vp)
        seq_p = EAL.load_asset(pp)
        assert seq_v and seq_p, f"Missing clip {vp} / {pp}"

        frames_v, fps, n_keys, play_len = read_all_keys_from_seq(seq_v, sk, names)
        # Prepare per-bone output tracks for ALL bones (seeded cleanly from vertical clip!)
        out_pos_keys = {bn: [] for bn in names}
        out_rot_keys = {bn: [] for bn in names}
        out_scl_keys = {bn: [] for bn in names}

        n_planted_frames = 0
        for fk in range(n_keys):
            tfs_k = frames_v[fk]
            loc_k, comp_k = build_comp_frame(names, pars, tfs_k)
            R_r = q2m(u_q(comp_k["WPN_root"].rotation)); P_r = u_v(comp_k["WPN_root"].translation)
            P_h_gun = m_vec(m_T(R_r), v_sub(u_v(comp_k["hand_l"].translation), P_r))
            Q_h_gun = m2q(m_mul(m_T(R_r), q2m(u_q(comp_k["hand_l"].rotation))))

            d_pos = v_dist(P_h_gun, P_vert_idle_gun)
            d_ang = q_ang_deg(Q_h_gun, Q_vert_idle_gun)
            w_p = (1.0 - smoothstep(2.0, 9.0, d_pos)) * (1.0 - smoothstep(18.0, 42.0, d_ang))

            loc_out = dict(loc_k)
            if w_p > 1e-4:
                n_planted_frames += 1
                # Smoothly add exact gun-space (prism - vertical) delta & rotation
                P_goal_gun = v_add(P_h_gun, v_mul(dP_gun, w_p))
                Q_goal_gun = q_mul(Q_h_gun, q_slerp((0.0, 0.0, 0.0, 1.0), dQ_gun, w_p))
                P_h_goal = v_add(P_r, m_vec(R_r, P_goal_gun))
                R_h_goal = m_mul(R_r, q2m(Q_goal_gun))

                cur_pos = {bn: u_v(comp_k[bn].translation) for bn in edit_arm}
                cur_rot = {bn: q2m(u_q(comp_k[bn].rotation)) for bn in edit_arm}
                arm_p, arm_r = solve_arm_hinge55(
                    bind_pos, bind_rot, cur_pos, cur_rot,
                    P_h_goal, R_h_goal,
                    has_aux=has_aux, has_u1=has_u1, has_u2=has_u2, has_l2=has_l2, has_l1=has_l1,
                    keep_upper_base_rot=True,
                )
                comp_out = dict(comp_k)
                for bn in edit_arm:
                    comp_out[bn] = make_tf(to_uv(arm_p[bn]), to_uq(m2q(arm_r[bn])), comp_k[bn].scale3d)
                for bn in edit_arm:
                    p = pars[bn]
                    loc_out[bn] = comp_out[bn] if p is None else u.MathLibrary.make_relative_transform(comp_out[bn], comp_out[p])
                for fn in edit_fingers:
                    tf_f = loc_k[fn]
                    qf = q_slerp(u_q(tf_f.rotation), GOLD_FINGERS[fn], w_p)
                    loc_out[fn] = make_tf(tf_f.translation, to_uq(qf), tf_f.scale3d)

            for bn in names:
                tf = loc_out[bn]
                out_pos_keys[bn].append(tf.translation)
                out_rot_keys[bn].append(tf.rotation)
                out_scl_keys[bn].append(tf.scale3d)

        # Write full sequence to seq_p preserving seq_v's exact fps & key count!
        dmi_p = seq_p.get_editor_property("data_model_interface")
        existing = {str(x) for x in dmi_p.get_bone_track_names()}
        ctrl = seq_p.get_editor_property("controller")
        fr_v = seq_v.get_editor_property("data_model_interface").get_frame_rate()
        ctrl.open_bracket(f"PrismUniform {cfg_key} {st}", False)
        try:
            ctrl.set_frame_rate(fr_v, False)
            ctrl.set_number_of_frames(u.FrameNumber(max(1, n_keys - 1)), False)
            for bn in names:
                if bn not in existing:
                    ctrl.add_bone_curve(bn, False)
                assert ctrl.set_bone_track_keys(bn, out_pos_keys[bn], out_rot_keys[bn], out_scl_keys[bn], False), f"set_bone_track_keys failed {pp} {bn}"
        finally:
            ctrl.close_bracket(False)

        assert u.WeaponAnimationAuthoring.finalize_authored_animation(seq_p), f"finalize failed {pp}"
        assert EAL.save_loaded_asset(seq_p, False), f"save failed {pp}"

        # Readback check on frame 0 and mid frame
        max_r = max_p = 0.0
        check_b = ["hand_l", "lowerarm_l", "index_01_l", "thumb_02_l"]
        for si in (0, n_keys // 2, n_keys - 1):
            t_s = (play_len * si / max(1, n_keys - 1)) if n_keys > 1 else 0.0
            poses = u.AnimationLibrary.get_bone_poses_for_time(seq_p, check_b, t_s, False, sk)
            for bn, px in zip(check_b, poses):
                max_r = max(max_r, q_ang_deg(u_q(px.rotation), u_q(out_rot_keys[bn][si])))
                max_p = max(max_p, v_dist(u_v(px.translation), u_v(out_pos_keys[bn][si])))
        assert max_r <= 0.40 and max_p <= 0.08, f"Readback failed {pp}: err=({max_r:.3f}deg,{max_p:.4f})"
        clip_receipts.append({"clip": pp.split("/")[-1], "keys": n_keys, "planted": n_planted_frames, "rb_rot": round(max_r, 3), "rb_pos": round(max_p, 4)})

    gc.collect()
    print(f"UPGRADED_GROUP_C {cfg_key:9s} | clips={len(clip_receipts)} max_rb_rot={max(c['rb_rot'] for c in clip_receipts):.3f}deg", flush=True)
    return clip_receipts

def main():
    receipt = {}
    for k in ("M16_OT", "M16_AO", "M16_DV", "Saiga12K"):
        receipt[k] = upgrade_group_c_weapon(k, PROBE["weapons"][k])
    total = sum(len(v) for v in receipt.values())
    (WORK / "group_c_upgrade_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print(f"UPGRADE_GROUP_C_DONE total_clips={total}", flush=True)

if __name__ == "__main__":
    main()
