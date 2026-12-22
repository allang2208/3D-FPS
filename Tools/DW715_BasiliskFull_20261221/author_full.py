"""Author all 20 new MW2022 Basilisk single-wield DW715 takes + 4 preserved R1 transition-seam takes.
Preserves existing single-round & speedloader reloads (zero reload changes) and guarantees 0.0000 cm
transitions into existing reloads (DW715_idle) and existing BasiliskR2 clips (draw_first/charge/melee)."""
from solver_full import *
from contact_full import pad_fit, index_finger
import json

out = job / 'Actions'
out.mkdir(exist_ok=True)

G = [j for j, n in enumerate(ns) if n.startswith('WPN_') or n == 'ik_hand_gun']
drum = [I('WPN_Cylinder'), I('WPN_Extractor')] + [j for j, n in enumerate(ns) if n.startswith(('WPN_Case_', 'WPN_Round_'))]
crane = [I(n) for n in ('WPN_Crane', 'WPN_SOCKET_Eject', 'WPN_SOCKET_Magazine', 'WPN_Bullet', 'WPN_Follower')] + drum

# Neutral local pose of v_swhiskey idle[0]
_p0_raw, _q0_raw, _ = track(73, 'idle')
P0_SRC = _p0_raw[:1].copy()
R0_SRC = mats(_q0_raw[:1]).copy()

# Precompute aim_offset[1] world eye frame for exact ads_in / ads_out endpoint registration
_p_aim_off, _r_aim_off = apply_additive(P0_SRC, R0_SRC, 26, 'aim_offset', indexer=[0])
SRC_AIM0 = eye(Clip(_p_aim_off, quat(_r_aim_off), 30.0).sample([0.0]))[0]

# Precompute sprint_loop[0] and super_sprint_loop[0] base offsets for exact entry/exit seams
_p_so, _r_so = apply_additive(P0_SRC, R0_SRC, 50, 'sprint_offset', indexer=[0])
_p_sl, _r_sl = apply_additive(_p_so, _r_so, 45, 'sprint_loop')
_p_ssi, _r_ssi = apply_additive(P0_SRC, R0_SRC, 117, 'a_walk_to_super_sprint')
_p_ssl, _r_ssl = apply_additive(_p_ssi[-1:], _r_ssi[-1:], 71, 'super_sprint_loop', sub0=True)


def blend(a, b, t):
    t = np.broadcast_to(np.asarray(t)[:, None], b.shape[:2])
    a = np.broadcast_to(a, b.shape)
    r = turn(rot(a).reshape(-1, 3, 3), rot(b).reshape(-1, 3, 3), t.ravel()).reshape(*t.shape, 3, 3)
    return mat(r, pos(a) + (pos(b) - pos(a)) * t[..., None])


def close_periodic(p, r):
    """Remove tiny residual loop discontinuity (<0.05 cm) linearly over the cycle so frame[-1] == frame[0]."""
    p = p.copy()
    r = r.copy()
    n = len(p)
    if n < 3:
        return p, r
    u = np.linspace(0.0, 1.0, n)
    dp = p[0] - p[-1]
    p = p + u[:, None, None] * dp[None, :, :]
    dR = r[0] @ r[-1].swapaxes(-1, -2)
    rv = R.from_matrix(dR).as_rotvec()  # (B, 3)
    corr = R.from_rotvec((u[:, None, None] * rv[None, :, :]).reshape(-1, 3)).as_matrix().reshape(n, len(names), 3, 3)
    r = corr @ r
    p[-1] = p[0]
    r[-1] = r[0]
    return p, r


def compose_source(key):
    """Build (t, b_eye, cam, meta) at 180 Hz for every Basilisk clip."""
    hz = 30.0
    evs = []
    lua_cues = {}
    rec_id = 73
    seq_name = key

    if key == 'idle':
        p, r = apply_additive(P0_SRC, R0_SRC, 55, 'a_idle_active')
        p, r = close_periodic(p, r)
        rec_id = 55; seq_name = 'a_idle_active'
    elif key == 'aim_idle':
        # 3.000s (91f @ 30fps) rock-steady ADS breathing (same M4A1/AKM cosine-windowed 0.28x a_idle_active recipe)
        env = 0.28 * (0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(91) / 90.0))
        p_b, r_b = apply_additive(P0_SRC, R0_SRC, 26, 'aim_offset', indexer=[0])
        p, r = apply_additive(p_b, r_b, 55, 'a_idle_active', scale=env, indexer=list(range(91)))
        p[-1] = p[0]; r[-1] = r[0]
        rec_id = 26; seq_name = 'aim_offset'
    elif key in ('ads_in', 'ads_out'):
        rec_id = 103 if key == 'ads_in' else 104
        p_raw, q_raw, _ = track(rec_id, key)
        p, r = p_raw.copy(), mats(q_raw)
        evs = seqs[key]['events']; lua_cues = seqs[key]['cues']
    elif key in ('fire', 'fire_ads'):
        which = 1 if key == 'fire_ads' else 0
        rec_id = 90 if which else 89
        seq_name = 'fire'
        p_raw, q_raw, _ = track(rec_id, 'fire')
        p, r = p_raw.copy(), mats(q_raw)
        if which:
            p, r = apply_additive(p, r, 26, 'aim_offset', indexer=[0])
        evs = seqs['fire']['events']; lua_cues = seqs['fire']['cues']
    elif key in ('charge_hip', 'charge_ads'):
        which = 1 if key == 'charge_ads' else 0
        rec_id = 94 if which else 93
        seq_name = 'fire_pre'
        hz = 60.0
        p_raw, q_raw, _ = track(rec_id, 'fire_pre')
        p, r = p_raw.copy(), mats(q_raw)
        if which:
            p, r = apply_additive(p, r, 26, 'aim_offset', indexer=[0])
        evs = seqs['fire_pre']['events']; lua_cues = seqs['fire_pre']['cues']
    elif key in ('inspect', 'inspect_empty', 'draw_first', 'melee_miss_01'):
        rec_id = seqs[key]['records'][0]['record']
        p_raw, q_raw, _ = track(rec_id, key)
        p, r = p_raw.copy(), mats(q_raw)
        evs = seqs[key]['events']; lua_cues = seqs[key]['cues']
    elif key == 'walk_loop':
        p, r = apply_additive(P0_SRC, R0_SRC, 36, 'walk_loop')
        p, r = close_periodic(p, r)
        rec_id = 36
    elif key == 'jog_loop':
        p_jo, r_jo = apply_additive(P0_SRC, R0_SRC, 30, 'jog_offset', indexer=[0])
        p, r = apply_additive(p_jo, r_jo, 41, 'jog_loop')
        p, r = close_periodic(p, r)
        rec_id = 41
    elif key == 'jog_out':
        p, r = apply_additive(P0_SRC, R0_SRC, 107, 'a_jog_to_walk')
        rec_id = 107; seq_name = 'a_jog_to_walk'
    elif key == 'sprint_in':
        p, r = apply_additive(P0_SRC, R0_SRC, 109, 'a_walk_to_sprint')
        # Match end frame cleanly onto sprint_loop[0] (removes tiny 0.07cm residual)
        dp_e = _p_sl[0] - p[-1]
        dR_e = _r_sl[0] @ r[-1].swapaxes(-1, -2)
        rv_e = R.from_matrix(dR_e).as_rotvec()
        u = quintic(np.linspace(0., 1., len(p)))
        p = p + u[:, None, None] * dp_e[None, :, :]
        r = R.from_rotvec((u[:, None, None] * rv_e[None, :, :]).reshape(-1, 3)).as_matrix().reshape(len(p), len(names), 3, 3) @ r
        rec_id = 109; seq_name = 'a_walk_to_sprint'
    elif key == 'sprint_loop':
        p, r = close_periodic(_p_sl, _r_sl)
        rec_id = 45
    elif key == 'sprint_out':
        p, r = apply_additive(P0_SRC, R0_SRC, 111, 'a_sprint_to_walk')
        # Match start frame cleanly onto sprint_loop[0]
        dp_s = _p_sl[0] - p[0]
        dR_s = _r_sl[0] @ r[0].swapaxes(-1, -2)
        rv_s = R.from_matrix(dR_s).as_rotvec()
        u = 1.0 - quintic(np.linspace(0., 1., len(p)))
        p = p + u[:, None, None] * dp_s[None, :, :]
        r = R.from_rotvec((u[:, None, None] * rv_s[None, :, :]).reshape(-1, 3)).as_matrix().reshape(len(p), len(names), 3, 3) @ r
        rec_id = 111; seq_name = 'a_sprint_to_walk'
    elif key == 'super_sprint_in':
        p, r = _p_ssi.copy(), _r_ssi.copy()
        rec_id = 117; seq_name = 'a_walk_to_super_sprint'
        evs = seqs['a_walk_to_super_sprint']['events']
    elif key == 'super_sprint_loop':
        p, r = close_periodic(_p_ssl, _r_ssl)
        rec_id = 71
    elif key == 'super_sprint_out':
        p, r = apply_additive(P0_SRC, R0_SRC, 119, 'a_super_sprint_to_walk')
        # Smoothly bridge the tiny 0.45cm phase offset at frame 0 from super_sprint_loop[0] -> a_super_sprint_to_walk
        dp_s = _p_ssl[0] - p[0]
        dR_s = _r_ssl[0] @ r[0].swapaxes(-1, -2)
        rv_s = R.from_matrix(dR_s).as_rotvec()
        u = 1.0 - quintic(np.linspace(0., 1., len(p)))
        p = p + u[:, None, None] * dp_s[None, :, :]
        r = R.from_rotvec((u[:, None, None] * rv_s[None, :, :]).reshape(-1, 3)).as_matrix().reshape(len(p), len(names), 3, 3) @ r
        rec_id = 119; seq_name = 'a_super_sprint_to_walk'
        evs = seqs['a_super_sprint_to_walk']['events']
    elif key == 'jump':
        p, r = apply_additive(P0_SRC, R0_SRC, 115, 'a_jumpdelta')
        rec_id = 115; seq_name = 'a_jumpdelta'
    elif key == 'freefall_loop':
        p, r = apply_additive(P0_SRC, R0_SRC, 59, 'freefall_loop')
        p, r = close_periodic(p, r)
        rec_id = 59
    elif key == 'jump_land':
        p, r = apply_additive(P0_SRC, R0_SRC, 113, 'a_landdelta')
        # Ensure clean 0.000 cm landing into idle[0] over final 6 source frames
        dp_e = P0_SRC[0] - p[-1]
        dR_e = R0_SRC[0] @ r[-1].swapaxes(-1, -2)
        rv_e = R.from_matrix(dR_e).as_rotvec()
        u = quintic(np.clip((np.arange(len(p)) - (len(p) - 7)) / 6.0, 0., 1.))
        p = p + u[:, None, None] * dp_e[None, :, :]
        r = R.from_rotvec((u[:, None, None] * rv_e[None, :, :]).reshape(-1, 3)).as_matrix().reshape(len(p), len(names), 3, 3) @ r
        rec_id = 113; seq_name = 'a_landdelta'
    else:
        raise ValueError(f'Unknown clip key: {key}')

    span = (len(p) - 1) / hz
    t = np.arange(round(span * FREQ) + 1) / FREQ
    x = Clip(p, quat(r), hz).sample(t)
    meta = dict(
        sequence=seq_name,
        record=rec_id,
        source_fps=30.0,
        playback_fps=hz,
        samples=len(p),
        duration=span,
        events=evs,
        lua=lua_cues,
    )
    return t, eye(x), camframe(x[:, idsrc['tag_camera']]), meta


def shoot_angle(b, name, axis):
    i = idsrc[name]
    d = inv(b[:, body]) @ b[:, i] @ inv(inv(src0[body]) @ src0[i])
    return np.unwrap(R.from_matrix(rot(d)).as_rotvec()[:, axis])


def around(ref, r):
    c = pos(ref)
    return mat(r, c - mv(r, c))


def mechanism(p, b, key):
    g = p[:, wp]
    local = inv(g[:, None]) @ p

    def axle(n, r):
        return around(local[:, I(n)], r)

    def ry(rad):
        return R.from_rotvec(rad[:, None] * [0., 1., 0.]).as_matrix()

    amt = np.zeros(len(p))
    if key in ('charge_hip', 'charge_ads'):
        def travel(n):
            a = shoot_angle(b, n, 1)
            return np.clip((a - a[0]) / max(a[-1] - a[0], 1e-6), 0., 1.)

        amt = travel('j_trigger')
        for n, r in [('WPN_Hammer', -.45 * travel('j_hammer')), ('WPN_Trigger', .24 * amt)]:
            p[:, I(n)] = g @ axle(n, rx(np.rad2deg(r))) @ local[:, I(n)]
        a = shoot_angle(b, 'j_cylinder', 0)
        theta = (a - a[0]) / (a[-1] - a[0]) * (np.pi / 3.)
        p[:, drum] = (g @ axle('WPN_Cylinder', ry(theta)))[:, None] @ local[:, drum]
    elif key in ('fire', 'fire_ads'):
        # Seamlessly continues from charge_hip/charge_ads[-1]:
        # - Trigger starts fully pulled (+0.24 rad, matching charge[-1]) and tracks Basilisk j_trigger release!
        # - Hammer slams from cocked (-0.45 rad at f=0) to struck (0.0 rad by f=2, 11 ms lock time)!
        a_trig = shoot_angle(b, 'j_trigger', 1)
        a_max = max(float(a_trig.max()), np.deg2rad(30.0))
        amt = np.clip(a_trig / a_max, 0., 1.)
        t_sec = np.arange(len(p)) / float(FREQ)
        ham = -.45 * (1.0 - smooth(0.0, 0.012, t_sec))
        p[:, I('WPN_Hammer')] = g @ axle('WPN_Hammer', rx(np.rad2deg(ham))) @ local[:, I('WPN_Hammer')]
        p[:, I('WPN_Trigger')] = g @ axle('WPN_Trigger', rx(np.rad2deg(.24 * amt))) @ local[:, I('WPN_Trigger')]
    elif key == 'draw_first':
        h = shoot_angle(b, 'j_cylinder_hinge', 0)
        roll = shoot_angle(b, 'j_cylinder', 0) - h
        swing = +np.deg2rad(77.6) * np.clip(h / min(h.min(), -1e-4), 0., 1.)
        tilt = axle('WPN_Crane', ry(swing))
        spin = axle('WPN_Cylinder', ry(-(roll - roll[-1]) * 5. / 6.))
        p[:, crane] = (g @ tilt)[:, None] @ local[:, crane]
        p[:, drum] = (g @ tilt @ spin)[:, None] @ local[:, drum]
    elif key == 'inspect':
        # Authentic Basilisk cylinder check swing-out (f=150..180 @ 30fps -> +77.6 deg LEFT DW715 crane swing!)
        h = shoot_angle(b, 'j_cylinder_hinge', 0)
        h_min = float(h.min())
        if h_min < -0.1:
            swing = +np.deg2rad(77.6) * np.clip(h / h_min, 0., 1.)
            tilt = axle('WPN_Crane', ry(swing))
            p[:, crane] = (g @ tilt)[:, None] @ local[:, crane]
    return amt


def build_ads_transition(b, t, key):
    """Exact hip<->ADS transition carrying Basilisk's authentic curved arc while landing
    0.0000 cm & 0.00 deg seamlessly on EVERY bone (including lowerarm & lowerarm_twist) of orig <-> ad.
    Returns (p, ads_alpha) so camera framing uses the exact same progress curve."""
    is_in = (key == 'ads_in')
    src_a = src0[body] if is_in else SRC_AIM0[body]
    src_b = SRC_AIM0[body] if is_in else src0[body]
    tgt_a = orig if is_in else ad
    tgt_b = ad if is_in else orig

    # Extract smooth monotonic progress u(t) and pure non-linear arc residual from Basilisk ads_in/ads_out
    v_line = pos(src_b) - pos(src_a)
    L2 = max(float(np.dot(v_line, v_line)), 1e-6)
    u_raw = np.clip(((pos(b[:, body]) - pos(src_a)) @ v_line) / L2, 0., 1.)
    u = blur(u_raw, 1.8, axis=0, mode='nearest')
    u = np.clip((u - u[0]) / max(u[-1] - u[0], 1e-6), 0., 1.)
    u[0] = 0.0
    u[-1] = 1.0

    # Linear reference in source space vs actual source trajectory -> pure arc & cant residual!
    p_lin = pos(src_a)[None, :] + u[:, None] * v_line[None, :]
    r_lin = turn(np.broadcast_to(rot(src_a), (len(t), 3, 3)), np.broadcast_to(rot(src_b), (len(t), 3, 3)), u)
    dp_arc = pos(b[:, body]) - p_lin
    dR_arc = rot(b[:, body]) @ r_lin.swapaxes(-1, -2)
    env = smooth(0.0, 0.16, u) * (1.0 - smooth(0.84, 1.0, u))
    dp_arc *= env[:, None]
    rv_arc = R.from_matrix(dR_arc).as_rotvec() * env[:, None]
    R_arc = R.from_rotvec(rv_arc).as_matrix()

    # Smoothly interpolate target rig orig <-> ad (preserves authored elbows & forearm twists at both endpoints!)
    p_base = blend(tgt_a, np.broadcast_to(tgt_b, (len(t), len(ns), 4, 4)), u)
    p = p_base.copy()
    w_lin = p[:, wp].copy()
    w_piv = pos(w_lin)
    w_new = mat(R_arc @ rot(w_lin), w_piv + dp_arc)
    shift = w_new @ inv(w_lin)
    attached = G + [j for s in 'rl' for j in arms[s] if ns[j].startswith(digits + ('hand',))]
    p[:, attached] = shift[:, None] @ p[:, attached]
    for s in 'rl':
        hand = p[:, I('hand_' + s)].copy()
        # No hand_axis override here: preserves orig & ad authored elbows to 0.0000 cm with zero forearm twitch!
        pole_reach(p, s, pos(hand), hand_axis=None)
        twist(p, s, hand, anchor=p_base)
        p[:, I('ik_hand_' + s)] = hand
    p[0] = tgt_a
    p[-1] = tgt_b
    ads_alpha = u if is_in else (1.0 - u)
    return p, ads_alpha


def body_pose(b, t, key):
    if key in ('ads_in', 'ads_out'):
        p, ads_alpha = build_ads_transition(b, t, key)
        return p, None, ads_alpha

    is_ads = key in ('aim_idle', 'fire_ads', 'charge_ads')
    ads_alpha = np.ones(len(t), dtype='d') if is_ads else np.zeros(len(t), dtype='d')
    anchor = ad if is_ads else orig
    src_ref = SRC_AIM0 if is_ads else src0
    p = np.broadcast_to(anchor, (len(t), len(ns), 4, 4)).copy()
    if key in ('charge_hip', 'charge_ads'):
        return p, None, ads_alpha

    tr = mat(p=pos(anchor[wp]) - pos(src_ref[body]))
    b_tr = tr @ b
    if key in ('inspect', 'inspect_empty'):
        # Smooth +5.2 cm vertical framing lift during the middle of cowboy gun-spins so low spins stay fully visible in 1P
        # while endpoints remain 0.0000 cm exact on DW715_idle.
        lift_env = smooth(0.0, 0.25, t) * (1.0 - smooth(max(0.0, t[-1] - 0.35), t[-1], t))
        b_tr = b_tr.copy()
        b_tr[:, :, 2, 3] += 5.2 * lift_env[:, None]
    g = b_tr[:, body] @ inv(tr @ src_ref[body])
    p[:, G] = g[:, None] @ anchor[G]

    # Which hands detach from the revolver grip in this clip?
    free_l_clips = {'draw_first', 'melee_miss_01', 'super_sprint_in', 'super_sprint_loop', 'super_sprint_out', 'inspect', 'inspect_empty'}
    free_r_clips = {'inspect', 'inspect_empty'}
    free_r = None

    # For fire / fire_ads, smoothly ramp elbow hint from exact anchor (charge[-1]) over first 30 ms so zero forearm step occurs
    elbow_ramp = smooth(0.0, 0.032, t) if key in ('fire', 'fire_ads') else np.ones(len(t))

    for s in 'rl':
        h = I('hand_' + s)
        for j in arms[s]:
            name = ns[j]
            if name.startswith(digits + ('hand',)):
                p[:, j] = g @ anchor[j]
                continue
            i = idsrc[lookup(name)]
            d_joint = pos(b_tr[:, i]) - pos(tr @ src_ref[i])
            if name.startswith(('clavicle', 'upperarm')):
                # Keep Manny's shoulders (+13 cm behind cam vs source +32 cm) anatomically behind camera lens
                d_joint = d_joint.copy()
                d_joint[:, 0] *= 0.30
                d_joint[:, 1] = np.maximum(d_joint[:, 1], -2.0) * 0.22
                d_joint[:, 2] = np.minimum(d_joint[:, 2], 1.5) * 0.30
            elif name.startswith('lowerarm'):
                d_joint = d_joint * elbow_ramp[:, None]
            joint_p = pos(anchor[j]) + d_joint
            p[:, j] = mat(rot(b_tr[:, i]) @ rot(src_ref[i]).T @ rot(anchor[j]), joint_p)
        if s == 'l' and key in free_l_clips:
            pose_fit(p, b_tr, 'l', anchor=anchor)
        elif s == 'r' and key in free_r_clips:
            free_r = pose_fit(p, b_tr, 'r', anchor=anchor)
        else:
            hand = p[:, h].copy()
            # Grip-locked arms: preserve exact anchor elbow/forearm geometry (zero 3.7-7.6 cm snap vs orig/ad!)
            pole_reach(p, s, pos(hand), hand_axis=None)
            twist(p, s, hand, anchor=anchor)
            p[:, I('ik_hand_' + s)] = hand

    # Endpoint anchor smoothing ONLY for clips that start/end on anchor (never for periodic loops or mid-sprint endpoints!)
    ease_start = key in ('melee_miss_01', 'jog_out', 'jump', 'jump_land', 'inspect', 'inspect_empty')
    ease_end = key in ('draw_first', 'melee_miss_01', 'fire', 'fire_ads', 'jog_out', 'sprint_out', 'super_sprint_out', 'jump_land', 'inspect', 'inspect_empty')
    f = np.ones(len(t))
    if ease_start:
        f *= smooth(0.0, 0.048, t)
    if ease_end:
        f *= smooth(t[-1], max(0.0, t[-1] - 0.105), t)

    sel = np.where(f < 1.0)[0]
    if len(sel):
        v = blend(anchor, p[sel], f[sel])
        old_loc = rel(anchor)
        for s in 'rl':
            h = I('hand_' + s)
            if (s == 'r' and key not in free_r_clips) or (s == 'l' and key not in free_l_clips):
                attached = G + [j for j in arms[s] if ns[j].startswith(digits + ('hand',))]
                v[:, attached] = (v[:, wp] @ inv(anchor[wp]))[:, None] @ anchor[attached]
            else:
                relhand = inv(p[sel, wp]) @ p[sel, h]
                v[:, h] = v[:, wp] @ blend(inv(anchor[wp]) @ anchor[h], relhand[:, None], f[sel])[:, 0]
                fingers = [j for j in arms[s] if ns[j].startswith(digits)]
                mixed = blend(old_loc[fingers], rel(p[sel])[:, fingers], f[sel])
                for a_i, j in enumerate(fingers):
                    v[:, j] = v[:, J[j]] @ mixed[:, a_i]
            pole_reach(v, s, pos(v[:, h]), hand_axis=None)
            twist(v, s, v[:, h], anchor=anchor)
            v[:, I('ik_hand_' + s)] = v[:, h]
        for s in 'lr':
            for j in arms[s]:
                if 'upperarm_twist' in ns[j]:
                    v[:, j, :3, :3] = turn(np.broadcast_to(rot(anchor[j]), (len(v), 3, 3)), rot(v[:, j]), f[sel])
        p[sel] = v
    p[f == 0] = anchor
    if free_r is not None:
        free_r = free_r * f

    # Ensure periodic loops have 0.0000 cm exact closure
    if key in ('idle', 'aim_idle', 'walk_loop', 'jog_loop', 'sprint_loop', 'super_sprint_loop', 'freefall_loop'):
        p[-1] = p[0]
    return p, free_r, ads_alpha


def channels(p):
    l = inv(bind) @ rel(p)
    q = quat(rot(l))
    if len(q) > 1:
        q[1:] *= np.cumprod(np.where((q[1:] * q[:-1]).sum(2) < 0, -1., 1.), axis=0)[:, :, None]
    c = np.concatenate([pos(l) * .01, q[:, :, [3, 0, 1, 2]], np.ones_like(pos(l))], 2)
    c[:, I('WPN_Loader'), 7:] = .0001
    return c.astype('f')


def audit_clip(key, p, anchor_start, anchor_end):
    s0 = float(norm(pos(p[0, wp]) - pos(anchor_start[wp])))
    s1 = float(norm(pos(p[-1, wp]) - pos(anchor_end[wp])))
    # Check arm bone length preservation (upperarm -> lowerarm -> hand)
    max_len_err = 0.0
    for s in 'lr':
        for par_n, ch_n in [('upperarm', 'lowerarm'), ('lowerarm', 'hand')]:
            L0 = float(norm(pos(bind[I(ch_n + '_' + s)])))
            L = norm(pos(p[:, I(ch_n + '_' + s)]) - pos(p[:, I(par_n + '_' + s)]))
            max_len_err = max(max_len_err, float(np.abs(L - L0).max() / max(L0, 1e-6) * 100.0))
    # Max per-60Hz-frame step on WPN_root, hand_l, hand_r
    p60 = p[::3]
    dw = float(norm(np.diff(pos(p60[:, wp]), axis=0)).max()) if len(p60) > 1 else 0.0
    dl = float(norm(np.diff(pos(p60[:, I('hand_l')]), axis=0)).max()) if len(p60) > 1 else 0.0
    dr = float(norm(np.diff(pos(p60[:, I('hand_r')]), axis=0)).max()) if len(p60) > 1 else 0.0
    return dict(
        seam0_cm=round(s0, 4),
        seam1_cm=round(s1, 4),
        arm_err_pct=round(max_len_err, 4),
        step60_wpn_cm=round(dw, 2),
        step60_hl_cm=round(dl, 2),
        step60_hr_cm=round(dr, 2),
    )


def main():
    # Generate charge_hip first so Contact.npz (DW715_Index_Seat/Press/Cocked) is built once cleanly!
    takes = [
        # Preserved R1 reference clips for live seamless combo proof
        'charge_hip', 'charge_ads', 'draw_first', 'melee_miss_01',
        # Group 1: Core stance, ADS & firing (6 new)
        'idle', 'aim_idle', 'ads_in', 'ads_out', 'fire', 'fire_ads',
        # Group 2: Dual cowboy inspections (2 new)
        'inspect', 'inspect_empty',
        # Group 3: Full 12-clip locomotion / sprint / super-sprint / airborne suite (12 new)
        'walk_loop', 'jog_loop', 'jog_out',
        'sprint_in', 'sprint_loop', 'sprint_out',
        'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
        'jump', 'freefall_loop', 'jump_land',
    ]

    solved = {}
    plan = []
    audits = {}
    k0 = 1

    for key in takes:
        t, b, cam, meta = compose_source(key)
        p, free_r, ads_alpha = body_pose(b, t, key)
        pull = mechanism(p, b, key)
        release = index_finger(p, b, pull, key, free_r=free_r)
        c = channels(p)
        weights = pad_fit(p, pull) * (1. - release[:, None])
        np.savez_compressed(
            out / (key + '.npz'),
            channels=c,
            fps=FREQ,
            weights=weights,
            camera=cam.astype('f'),
            ads_alpha=ads_alpha.astype('f'),
        )
        solved[key] = p

        a0 = ad if key in ('aim_idle', 'fire_ads', 'charge_ads', 'ads_out') else orig
        a1 = ad if key in ('aim_idle', 'fire_ads', 'charge_ads', 'ads_in') else orig
        if key == 'sprint_in': a1 = p[-1]
        if key == 'sprint_loop': a0 = p[0]; a1 = p[0]
        if key == 'sprint_out': a0 = p[0]
        if key == 'super_sprint_in': a1 = p[-1]
        if key == 'super_sprint_loop': a0 = p[0]; a1 = p[0]
        if key == 'super_sprint_out': a0 = p[0]
        aud = audit_clip(key, p, a0, a1)
        audits[key] = aud

        marks = {}
        if key in ('charge_hip', 'charge_ads'):
            marks = {'Trigger': .08, 'Cocked': float(t[-1])}
        elif key == 'draw_first':
            marks = {'Swing out': 5 / 30., 'Close': 13 / 30.}
        elif key == 'inspect':
            marks = {'Spin1': .33, 'Spin2': 2.50, 'CylOpen': 5.15, 'CylClose': 5.95}
        elif key == 'inspect_empty':
            marks = {'Spin1': .33, 'SideSpin': 2.67, 'Hold': 5.33}

        plan.append(dict(
            key=key,
            action='A_DW715_' + key,
            is_new=(key not in ('charge_hip', 'charge_ads', 'draw_first', 'melee_miss_01')),
            start=k0,
            end=k0 + len(t) - 1,
            markers=marks,
            **meta,
        ))
        k0 += len(t) + round(.36 * FREQ)
        print(f'{key:20s} f180={len(t):4d} dur={meta["duration"]:5.2f}s seam=({aud["seam0_cm"]:.3f},{aud["seam1_cm"]:.3f})cm '
              f'step60=({aud["step60_wpn_cm"]:.2f},{aud["step60_hl_cm"]:.2f},{aud["step60_hr_cm"]:.2f})cm err={aud["arm_err_pct"]:.4f}%', flush=True)

    # Cross-clip transition seam verification!
    seam_pairs = [
        ('idle[0] -> ads_in[0]', solved['idle'][0], solved['ads_in'][0]),
        ('ads_in[-1] -> aim_idle[0]', solved['ads_in'][-1], solved['aim_idle'][0]),
        ('aim_idle[0] -> charge_ads[0]', solved['aim_idle'][0], solved['charge_ads'][0]),
        ('charge_ads[-1] -> fire_ads[0]', solved['charge_ads'][-1], solved['fire_ads'][0]),
        ('fire_ads[-1] -> ads_out[0]', solved['fire_ads'][-1], solved['ads_out'][0]),
        ('ads_out[-1] -> idle[0]', solved['ads_out'][-1], solved['idle'][0]),
        ('idle[0] -> charge_hip[0]', solved['idle'][0], solved['charge_hip'][0]),
        ('charge_hip[-1] -> fire[0]', solved['charge_hip'][-1], solved['fire'][0]),
        ('fire[-1] -> idle[0]', solved['fire'][-1], solved['idle'][0]),
        ('idle[0] -> walk_loop[0]', solved['idle'][0], solved['walk_loop'][0]),
        ('idle[0] -> jog_loop[0]', solved['idle'][0], solved['jog_loop'][0]),
        ('idle[0] -> sprint_in[0]', solved['idle'][0], solved['sprint_in'][0]),
        ('sprint_in[-1] -> sprint_loop[0]', solved['sprint_in'][-1], solved['sprint_loop'][0]),
        ('sprint_loop[-1] -> sprint_out[0]', solved['sprint_loop'][-1], solved['sprint_out'][0]),
        ('sprint_out[-1] -> idle[0]', solved['sprint_out'][-1], solved['idle'][0]),
        ('idle[0] -> super_sprint_in[0]', solved['idle'][0], solved['super_sprint_in'][0]),
        ('super_sprint_in[-1] -> super_sprint_loop[0]', solved['super_sprint_in'][-1], solved['super_sprint_loop'][0]),
        ('super_sprint_loop[-1] -> super_sprint_out[0]', solved['super_sprint_loop'][-1], solved['super_sprint_out'][0]),
        ('super_sprint_out[-1] -> idle[0]', solved['super_sprint_out'][-1], solved['idle'][0]),
        ('idle[0] -> inspect[0]', solved['idle'][0], solved['inspect'][0]),
        ('inspect[-1] -> idle[0]', solved['inspect'][-1], solved['idle'][0]),
        ('idle[0] -> inspect_empty[0]', solved['idle'][0], solved['inspect_empty'][0]),
        ('inspect_empty[-1] -> idle[0]', solved['inspect_empty'][-1], solved['idle'][0]),
        ('idle[0] -> existing_DW715_reload_anchor', solved['idle'][0], orig),
    ]
    cross_seams = {}
    print('\n=== CROSS-CLIP TRANSITION SEAMS ===')
    for lbl, pa, pb in seam_pairs:
        dw = float(norm(pos(pa[wp]) - pos(pb[wp])))
        dl = float(norm(pos(pa[I('hand_l')]) - pos(pb[I('hand_l')])))
        dr = float(norm(pos(pa[I('hand_r')]) - pos(pb[I('hand_r')])))
        cross_seams[lbl] = dict(wpn_cm=round(dw, 4), hl_cm=round(dl, 4), hr_cm=round(dr, 4))
        print(f'  {lbl:44s}: wpn={dw:.4f}cm  hl={dl:.4f}cm  hr={dr:.4f}cm')

    tl = dict(
        fps=FREQ,
        clips=plan,
        audits=audits,
        cross_seams=cross_seams,
        version='DW715 Basilisk Full R1 (Preserve Existing Reloads)',
        model=sdata['source'],
        sha256=sdata['sha256'],
        skeleton='SK_DW715_Manny',
    )
    (job / 'Timeline.json').write_text(json.dumps(tl, indent=2, ensure_ascii=False), encoding='utf8')
    print(f'AUTHOR_FULL_DONE clips={len(plan)}')


if __name__ == '__main__':
    main()
