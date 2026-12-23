"""Upgrade ALL Group A (9 weapons: M4A1, HK416, QBZ191, AKM, A762, PKM, M249, LMG201, M870)
and Group B (ASH12 OT/EX/RL: 3 ref_prism AnimSequences + ASH12SupportContacts.inl Held/Open contacts)
to match Super90's user-approved PRX-7H PRISM wrapped-thumb grip pose & hand detail to sub-millimeter precision.
Runs inside UE 5.8 -run=pythonscript -NullRHI -Multiprocess."""
import json, math, re, sys
from pathlib import Path
import unreal as u

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Weapons\PrismUniform_20261223")
from prism_solver_lib import (
    FINGER_NAMES, ASH12_FINGER_ORDER,
    v_add, v_sub, v_mul, v_dist, v_lerp,
    m_mul, m_T, m_vec, q_norm, q_inv, q_mul, q_rot, q_ang_deg, q_slerp, q2m, m2q,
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

def make_from_xz_ue(fwd, up):
    return u.MathLibrary.make_rot_from_xz(fwd, up).quaternion()

def make_tf(loc, quat_or_rot, scl=None):
    rot = quat_or_rot.rotator() if isinstance(quat_or_rot, u.Quat) else quat_or_rot
    s = scl if scl is not None else u.Vector(1.0, 1.0, 1.0)
    t = u.Transform(location=loc, rotation=rot, scale=s)
    if isinstance(quat_or_rot, u.Quat):
        t.rotation = quat_or_rot
    return t

def compute_mount_rel_tf(cfg_key, g_tf):
    root = g_tf["WPN_root"]
    if cfg_key == "M4A1":
        rear = g_tf["WPN_RearSight"]; front = g_tf["WPN_FrontSight"]
        fwd = (front.translation - rear.translation).normal()
        up = rear.rotation.rotate_vector(u.Vector(0, 0, 1))
        q = make_from_xz_ue(fwd, up)
        mount_comp = make_tf(rear.translation + fwd * 27.0 - up * 8.05, q)
        return u.MathLibrary.compose_transforms(mount_comp, root.inverse())
    if cfg_key == "HK416":
        return u.MathLibrary.compose_transforms(u.Transform(), root.inverse())
    if cfg_key == "QBZ191":
        q = u.Quat(0.0, 0.0, 0.7071067966, 0.7071067657)
        t = u.Vector(0.000688, 0.2949999869, 0.040546 + 0.011015 * 0.001)
        return make_tf(t, q, u.Vector(0.01, 0.01, 0.01))
    if cfg_key in ("AKM", "A762", "PKM", "M249", "LMG201"):
        return make_tf(u.Vector(0, 0, 0), u.Quat(0, 0, 0, 1), u.Vector(0.01, 0.01, 0.01))
    if cfg_key == "M870":
        return u.MathLibrary.compose_transforms(u.Transform(), g_tf["WPN_bolt"].inverse())
    if cfg_key in ("ASH12_OT", "ASH12_EX", "ASH12_RL"):
        rear = g_tf["WPN_RearSight"]; front = g_tf["WPN_FrontSight"]
        fwd = (front.translation - rear.translation).normal()
        up = rear.rotation.rotate_vector(u.Vector(0, 0, 1))
        q = make_from_xz_ue(fwd, up)
        off = q.rotate_vector(u.Vector(30.0, -0.0439, -14.0265))
        mount_comp = make_tf(rear.translation + off, q)
        return u.MathLibrary.compose_transforms(mount_comp, root.inverse())
    raise ValueError(cfg_key)

def get_ref_skel(sk):
    mod = u.SkeletonModifier(); mod.set_skeletal_mesh(sk)
    names = [str(n) for n in mod.get_all_bone_names()]
    nset = set(names)
    pars = {}
    l_tf, g_tf = {}, {}
    for bn in names:
        p = str(mod.get_parent_name(u.Name(bn)))
        pars[bn] = None if (not p or p == "None" or p not in nset) else p
        l_tf[bn] = mod.get_bone_transform(u.Name(bn), False)
        g_tf[bn] = mod.get_bone_transform(u.Name(bn), True)
    return names, pars, l_tf, g_tf

def sample_all_comp(seq, sk, names, pars, time_sec=0.0):
    tfs = u.AnimationLibrary.get_bone_poses_for_time(seq, names, float(time_sec), False, sk)
    loc = {n: t for n, t in zip(names, tfs)}
    comp = {}
    for n in names:
        p = pars[n]
        comp[n] = loc[n] if p is None else u.MathLibrary.compose_transforms(loc[n], comp[p])
    return loc, comp

def compute_blade_hand_target_in_anchor(cfg_key, grip_key, anchor, g_bind):
    """Returns (P_hand_in_anchor_cm, R_hand_in_anchor 3x3) in unscaled anchor frame."""
    rel_tf = compute_mount_rel_tf(cfg_key, g_bind)
    bf = BFR[grip_key]
    bctr_loc = bf["blade_ctr_local_cm"]
    R_bl_loc = tuple(tuple(r) for r in bf["R_blade_local"])
    # Blade center in component bind space
    p_a = rel_tf.transform_location(to_uv(bctr_loc))
    p_b_comp = u_v(g_bind[anchor].transform_location(p_a))
    # Blade rotation in component bind space (pure orthonormalized rotation, ignoring uniform scale)
    R_anc_bind = q2m(u_q(g_bind[anchor].rotation))
    R_rel = q2m(u_q(rel_tf.rotation))
    R_b_comp = m_mul(m_mul(R_anc_bind, R_rel), R_bl_loc)
    # Canonical Super90 PRISM hand in component bind space
    P_h_comp = v_add(p_b_comp, m_vec(R_b_comp, P_HAND_IN_BLADE))
    R_h_comp = m_mul(R_b_comp, R_HAND_IN_BLADE)
    # Express in unscaled anchor space (exact GripPoseLayer / ASH12SupportArm convention)
    P_anc_bind = u_v(g_bind[anchor].translation)
    P_h_in_anc = m_vec(m_T(R_anc_bind), v_sub(P_h_comp, P_anc_bind))
    R_h_in_anc = m_mul(m_T(R_anc_bind), R_h_comp)
    return P_h_in_anc, R_h_in_anc, p_b_comp, P_h_comp

def write_2frame_ref_anim(seq, sk, names, loc_out_map, label):
    dmi = seq.get_editor_property("data_model_interface")
    n_keys = max(2, int(dmi.get_number_of_keys()))
    existing = {str(x) for x in dmi.get_bone_track_names()}
    ctrl = seq.get_editor_property("controller")
    ctrl.open_bracket(f"PrismUniform {label}", False)
    try:
        for bn in names:
            tf = loc_out_map[bn]
            pl = [tf.translation] * n_keys
            rl = [tf.rotation] * n_keys
            sl = [tf.scale3d] * n_keys
            if bn not in existing:
                ctrl.add_bone_curve(bn, False)
            assert ctrl.set_bone_track_keys(bn, pl, rl, sl, False), f"set_bone_track_keys failed {label} {bn}"
    finally:
        ctrl.close_bracket(False)
    assert u.WeaponAnimationAuthoring.finalize_authored_animation(seq), f"finalize failed {label}"
    assert EAL.save_loaded_asset(seq, False), f"save failed {label}"

    # Readback verification on arm + finger bones
    check_bones = [bn for bn in (["hand_l", "lowerarm_l", "upperarm_l"] + FINGER_NAMES) if bn in loc_out_map]
    poses = u.AnimationLibrary.get_bone_poses_for_time(seq, check_bones, 0.0, False, sk)
    max_r = max_p = 0.0
    for bn, px in zip(check_bones, poses):
        exp = loc_out_map[bn]
        max_r = max(max_r, q_ang_deg(u_q(px.rotation), u_q(exp.rotation)))
        max_p = max(max_p, v_dist(u_v(px.translation), u_v(exp.translation)))
    assert max_r <= 0.35 and max_p <= 0.05, f"Readback failed {label}: max_r={max_r:.3f}deg max_p={max_p:.4f}"
    return max_r, max_p

def upgrade_ref_weapon(cfg_key, e):
    sk = EAL.load_asset(e["sk"])
    seq_v = EAL.load_asset(e["pose_vert"]["path"])
    seq_p = EAL.load_asset(e["pose_prism"]["path"])
    assert sk and seq_v and seq_p, f"Missing asset for {cfg_key}"
    names, pars, l_bind, g_bind = get_ref_skel(sk)
    anchor = e["anchor"]

    # Backup original prism local pose before modifying!
    loc_p_orig, _ = sample_all_comp(seq_p, sk, names, pars, 0.0)
    bak = {bn: {"p": list(u_v(loc_p_orig[bn].translation)), "r": list(u_q(loc_p_orig[bn].rotation)), "s": list(u_v(loc_p_orig[bn].scale3d))} for bn in names}
    (BACKUP / f"Ref_{cfg_key}_prism_backup.json").write_text(json.dumps({"asset": e["pose_prism"]["path"], "bones": bak}, indent=2), encoding="utf8")

    # Sample vertical ref pose (our clean arm swivel & non-left-arm reference!)
    loc_v, comp_v = sample_all_comp(seq_v, sk, names, pars, 0.0)
    P_h_in_anc, R_h_in_anc, p_b_comp, P_h_comp = compute_blade_hand_target_in_anchor(cfg_key, e["grip_key"], anchor, g_bind)

    # Map hand target into seq_v frame-0 anchor pose
    P_anc_0 = u_v(comp_v[anchor].translation)
    R_anc_0 = q2m(u_q(comp_v[anchor].rotation))
    P_h_goal = v_add(P_anc_0, m_vec(R_anc_0, P_h_in_anc))
    R_h_goal = m_mul(R_anc_0, R_h_in_anc)

    # Solve exact ArmHinge55 left arm
    bind_pos = {bn: u_v(g_bind[bn].translation) for bn in ARM_BONES if bn in g_bind}
    bind_rot = {bn: q2m(u_q(g_bind[bn].rotation)) for bn in ARM_BONES if bn in g_bind}
    cur_pos  = {bn: u_v(comp_v[bn].translation) for bn in ARM_BONES if bn in comp_v}
    cur_rot  = {bn: q2m(u_q(comp_v[bn].rotation)) for bn in ARM_BONES if bn in comp_v}

    out_pos, out_rot = solve_arm_hinge55(
        bind_pos, bind_rot, cur_pos, cur_rot,
        P_h_goal, R_h_goal,
        has_aux=("lowerarm_aux_l" in g_bind),
        has_u1=("upperarm_twist_01_l" in g_bind),
        has_u2=("upperarm_twist_02_l" in g_bind),
        has_l2=("lowerarm_twist_02_l" in g_bind),
        has_l1=("lowerarm_twist_01_l" in g_bind),
        keep_upper_base_rot=(cfg_key != "M870"),
    )

    # Build new component & local transforms for all bones
    comp_out = dict(comp_v)
    for bn in ARM_BONES:
        if bn not in out_pos: continue
        scl = comp_v[bn].scale3d
        comp_out[bn] = make_tf(to_uv(out_pos[bn]), to_uq(m2q(out_rot[bn])), scl)

    loc_out = dict(loc_v)
    for bn in ARM_BONES:
        if bn not in out_pos: continue
        p = pars[bn]
        loc_out[bn] = comp_out[bn] if p is None else u.MathLibrary.make_relative_transform(comp_out[bn], comp_out[p])

    # Apply Super90 exact 19-finger wrapped-thumb PRISM curl (keeping each bone's exact native local translation & scale!)
    for fn in FINGER_NAMES:
        if fn not in loc_out: continue
        tf_f = loc_out[fn]
        loc_out[fn] = make_tf(tf_f.translation, to_uq(GOLD_FINGERS[fn]), tf_f.scale3d)

    # Write & readback verify!
    max_r, max_p = write_2frame_ref_anim(seq_p, sk, names, loc_out, cfg_key)

    # Measure shift vs vertical & elbow bend
    d_hv = v_dist(u_v(comp_v["hand_l"].translation), out_pos["hand_l"])
    L1 = v_dist(out_pos["upperarm_l"], out_pos["lowerarm_l"])
    L2 = v_dist(out_pos["lowerarm_l"], out_pos["hand_l"])
    L1_0 = v_dist(cur_pos["upperarm_l"], cur_pos["lowerarm_l"])
    L2_0 = v_dist(cur_pos["lowerarm_l"], cur_pos["hand_l"])
    len_err = max(abs(L1 - L1_0) / max(1e-6, L1_0), abs(L2 - L2_0) / max(1e-6, L2_0)) * 100.0
    print(f"UPGRADED [{e['group']}] {cfg_key:9s} | shift_vs_vert={d_hv:5.2f}cm | lenErr={len_err:.4f}% | rb=({max_r:.3f}deg,{max_p:.4f}cm)", flush=True)

    return {
        "key": cfg_key, "group": e["group"], "asset": e["pose_prism"]["path"],
        "P_hand_in_anchor_cm": [round(x, 9) for x in P_h_in_anc],
        "Q_hand_in_anchor_xyzw": [round(x, 9) for x in m2q(R_h_in_anc)],
        "shift_vs_vert_cm": round(d_hv, 3), "len_err_pct": round(len_err, 5),
        "rb_rot_deg": round(max_r, 4), "rb_pos_cm": round(max_p, 5),
    }

def patch_ash12_contacts_inl(ash12_results):
    inl_path = Path(r"D:\FPS3D\FPSGAME\Source\FPSGAME\Weapons\ASH12SupportContacts.inl")
    text = inl_path.read_text(encoding="utf8")
    # Parse each body's existing prism block so we preserve exact From, Withdraw, and Open relative release delta!
    for body_tag, res in zip(("OT", "EX", "RL"), ash12_results):
        pat = re.compile(
            r"(\{\s*//\s*" + body_tag + r" prism\s*\n"
            r"\s*FVector\(([^)]+)\),\s*FVector\(([^)]+)\),\s*\n"
            r"\s*\{\s*FVector\(([^)]+)\),\s*FQuat\(([^)]+)\),\s*\{([^}]+)\}\s*\},\s*\n"
            r"\s*\{\s*FVector\(([^)]+)\),\s*FQuat\(([^)]+)\),\s*\{([^}]+)\}\s*\},\s*\n"
            r"\s*\},)",
            re.M
        )
        m = pat.search(text)
        assert m is not None, f"Could not find {body_tag} prism block in ASH12SupportContacts.inl"
        def parse_nums(s): return tuple(float(x.strip().rstrip("f")) for x in s.split(","))
        from_s = m.group(2); with_s = m.group(3)
        old_h_to = parse_nums(m.group(4)); old_h_q = q_norm(parse_nums(m.group(5)))
        old_o_to = parse_nums(m.group(7)); old_o_q = q_norm(parse_nums(m.group(8)))
        old_h_f = [q_norm(parse_nums(x)) for x in re.findall(r"FQuat\(([^)]+)\)", m.group(6))]
        old_o_f = [q_norm(parse_nums(x)) for x in re.findall(r"FQuat\(([^)]+)\)", m.group(9))]
        assert len(old_h_f) == 19 and len(old_o_f) == 19

        new_h_to = tuple(res["P_hand_in_anchor_cm"])
        new_h_q  = q_norm(tuple(res["Q_hand_in_anchor_xyzw"]))
        # Preserve exact Held -> Open wrist release travel & rotation delta!
        d_open_to = v_sub(old_o_to, old_h_to)
        d_open_q  = q_mul(q_inv(old_h_q), old_o_q)
        new_o_to  = v_add(new_h_to, d_open_to)
        new_o_q   = q_mul(new_h_q, d_open_q)
        # Ensure sign continuity with old_h_q / old_o_q just for neatness (FQuat::Slerp handles both)
        new_h_f = [GOLD_FINGERS[fn] for fn in ASH12_FINGER_ORDER]
        # Compute Open fingers by applying each finger's original Held->Open uncurl delta to the new Gold Held curl!
        new_o_f = []
        for j in range(19):
            dq_uncurl = q_mul(q_inv(old_h_f[j]), old_o_f[j])
            new_o_f.append(q_mul(new_h_f[j], dq_uncurl))

        def fmt_v(v): return f"FVector({v[0]:.9f}f, {v[1]:.9f}f, {v[2]:.9f}f)"
        def fmt_q(q): return f"FQuat({q[0]:.9f}f, {q[1]:.9f}f, {q[2]:.9f}f, {q[3]:.9f}f)"
        def fmt_f_list(fqs):
            return "\n".join(f"                {fmt_q(q)}, // {fn}" for q, fn in zip(fqs, ASH12_FINGER_ORDER))

        block = (
            f"{{ // {body_tag} prism\n"
            f"            FVector({from_s}), FVector({with_s}),\n"
            f"            {{ {fmt_v(new_h_to)}, {fmt_q(new_h_q)}, {{\n"
            f"{fmt_f_list(new_h_f)}\n"
            f"            }} }},\n"
            f"            {{ {fmt_v(new_o_to)}, {fmt_q(new_o_q)}, {{\n"
            f"{fmt_f_list(new_o_f)}\n"
            f"            }} }},\n"
            f"        }},"
        )
        text = text[:m.start()] + block + text[m.end():]
        print(f"PATCHED ASH12SupportContacts.inl [{body_tag} prism] Held.To={[round(x,3) for x in new_h_to]} Open.To={[round(x,3) for x in new_o_to]}", flush=True)
    inl_path.write_text(text, encoding="utf8")

def main():
    group_a_keys = ["M4A1", "HK416", "QBZ191", "AKM", "A762", "PKM", "M249", "LMG201", "M870"]
    group_b_keys = ["ASH12_OT", "ASH12_EX", "ASH12_RL"]
    results = []
    for k in group_a_keys:
        results.append(upgrade_ref_weapon(k, PROBE["weapons"][k]))
    ash_res = []
    for k in group_b_keys:
        r = upgrade_ref_weapon(k, PROBE["weapons"][k])
        results.append(r); ash_res.append(r)
    patch_ash12_contacts_inl(ash_res)
    (WORK / "groups_ab_upgrade_receipt.json").write_text(json.dumps(results, indent=2), encoding="utf8")
    print(f"UPGRADE_GROUPS_AB_DONE count={len(results)}", flush=True)

if __name__ == "__main__":
    main()
