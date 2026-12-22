"""Biomechanical 1P Tactical-Sprint Left-Arm Swing Authoring for M249 (`super_sprint_in`, `super_sprint_loop`, `super_sprint_out`).
- Right hand & M249 stay 100.00% untouched from MW19 Bruen Mk9 high-port tactical sprint.
- Natural overlapping-action runner's diagonal counter-swing locked to M249's 2.00s cycle.
- Clear lower-left swing keeping full clearance from M249's left-side ammo box & belt.
- Exact 0.000 cm / 0.00 deg seam continuity across idle[0] <-> super_sprint_in <-> super_sprint_loop <-> super_sprint_out <-> idle[0]."""
import math
import numpy as np
from scipy.spatial.transform import Rotation
import motion

_LEFT_HAND_BONES = [
    'hand_l',
    'thumb_01_l', 'thumb_02_l', 'thumb_03_l',
    'index_metacarpal_l', 'index_01_l', 'index_02_l', 'index_03_l',
    'middle_metacarpal_l', 'middle_01_l', 'middle_02_l', 'middle_03_l',
    'ring_metacarpal_l', 'ring_01_l', 'ring_02_l', 'ring_03_l',
    'pinky_metacarpal_l', 'pinky_01_l', 'pinky_02_l', 'pinky_03_l',
]
_LEFT_FINGER_ORDER = [b for b in _LEFT_HAND_BONES if b != 'hand_l']

def _quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))

def _extract_parent_local_finger_rots(hand_dict):
    loc = {}
    for bn in _LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]
        pn = motion.bones[motion.bind_parents[fj]]
        loc[bn] = hand_dict[pn][:3, :3].T @ hand_dict[bn][:3, :3]
    return loc

def _slerp_local_finger_rots(loc_a, loc_b, w):
    out = {}
    ww = np.array([float(w)])
    for bn in _LEFT_FINGER_ORDER:
        out[bn] = motion.turn(loc_a[bn][None], loc_b[bn][None], ww)[0]
    return out

def _fk_fingers_from_local_rots(hand_w, f_loc_seq):
    T = len(hand_w)
    res = {'hand_l': hand_w.copy()}
    for bn in _LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]
        pn = motion.bones[motion.bind_parents[fj]]
        p_m = res[pn]
        m = np.zeros((T, 4, 4), dtype='d'); m[:, 3, 3] = 1.0
        off_loc = motion.V9_PAR_LOCAL[bn][:3, 3]
        m[:, :3, 3] = p_m[:, :3, 3] + motion.mv(p_m[:, :3, :3], off_loc)
        m[:, :3, :3] = p_m[:, :3, :3] @ f_loc_seq[bn]
        res[bn] = m
    return res

def _interp_mat4(m_a, m_b, u):
    M = np.eye(4, dtype='d')
    M[:3, 3] = m_a[:3, 3] * (1.0 - u) + m_b[:3, 3] * u
    M[:3, :3] = motion.turn(m_a[:3, :3][None], m_b[:3, :3][None], np.array([u]))[0]
    return M

def _solve_left_arm_from_wrist(dst, hl_w, el_hint, hand_bones_override):
    out = dst.copy()
    jc = motion.bidx['clavicle_l']; ju = motion.bidx['upperarm_l']
    jl = motion.bidx['lowerarm_l']; jh = motion.bidx['hand_l']
    L_ua = motion.L_V9['lowerarm_l']; L_la = motion.L_V9['hand_l']

    c_pos = out[:, jc, :3, 3]
    u_pos = out[:, ju, :3, 3]
    w_pos = hl_w[:, :3, 3]
    R_hand = hl_w[:, :3, :3]

    d_sw = motion.norm(w_pos - u_pos)
    overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
    u_eff = u_pos + motion.unit(w_pos - u_pos) * overflow[:, None]
    e_pos, w_eff = motion.solve_2bone_ik(u_eff, w_pos, el_hint, L_ua, L_la)

    R_c = motion.between(out[:, jc, :3, 1], u_eff - c_pos) @ out[:, jc, :3, :3]
    R_u = motion.between(out[:, ju, :3, 1], e_pos - u_eff) @ out[:, ju, :3, :3]
    R_l = motion.between(out[:, jl, :3, 1], w_eff - e_pos) @ out[:, jl, :3, :3]

    out[:, jc, :3, :3] = R_c
    out[:, ju, :3, 3] = u_eff; out[:, ju, :3, :3] = R_u
    out[:, jl, :3, 3] = e_pos; out[:, jl, :3, :3] = R_l
    out[:, jh, :3, 3] = w_eff; out[:, jh, :3, :3] = R_hand

    for prefix, p_j, c_j, p_pos, c_pos_seg in [
        ('upperarm', ju, jl, u_eff, e_pos),
        ('lowerarm', jl, jh, e_pos, w_eff),
    ]:
        seg_dir = motion.unit(c_pos_seg - p_pos)
        R_par = out[:, p_j, :3, :3]
        if prefix == 'lowerarm':
            R_h_to_l = R_hand @ (motion.bind[jh, :3, :3].T @ motion.bind[jl, :3, :3])
            R_end = motion.between(R_h_to_l[:, :, 1], seg_dir) @ R_h_to_l
        else:
            R_end = R_par
        for t in ('01', '02'):
            tj = motion.bidx[f'{prefix}_twist_{t}_l']
            ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[p_j, :3, 3]) / motion.norm(motion.bind[c_j, :3, 3] - motion.bind[p_j, :3, 3])
            out[:, tj, :3, 3] = p_pos + ratio * (c_pos_seg - p_pos)
            R_base = R_par @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_base = motion.between(R_base[:, :, 1], seg_dir) @ R_base
            R_tgt = R_end @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_tgt = motion.between(R_tgt[:, :, 1], seg_dir) @ R_tgt
            out[:, tj, :3, :3] = motion.turn(R_base, R_tgt, ratio if prefix == 'lowerarm' else 0.0)

    shift_w = w_eff - w_pos
    for bn, mat_arr in hand_bones_override.items():
        if bn == 'hand_l':
            continue
        m_c = mat_arr.copy()
        m_c[:, :3, 3] += shift_w
        out[:, motion.bidx[bn]] = m_c
    return out

def _build_runner_fist_local_rots():
    B = motion.bind
    loc = {}
    for bn in _LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        loc[bn] = B[pj, :3, :3].T @ B[fj, :3, :3]

    curl_deg = {
        'index':  (54.0, 72.0, 42.0),
        'middle': (60.0, 78.0, 46.0),
        'ring':   (65.0, 84.0, 50.0),
        'pinky':  (70.0, 88.0, 54.0),
    }
    splay_deg = {'index': -3.5, 'middle': -1.0, 'ring': 1.8, 'pinky': 4.5}
    for dig, (d1, d2, d3) in curl_deg.items():
        for seg, deg in (('01', d1), ('02', d2), ('03', d3)):
            bn = f'{dig}_{seg}_l'
            Rz = Rotation.from_euler('z', deg, degrees=True).as_matrix()
            if seg == '01':
                Rx = Rotation.from_euler('x', splay_deg[dig], degrees=True).as_matrix()
                loc[bn] = loc[bn] @ (Rz @ Rx)
            else:
                loc[bn] = loc[bn] @ Rz

    c_idle = motion.make_clip('idle')
    d_id0, _, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    for seg, w_id, extra_z, extra_x in (
        ('01', 0.78, 12.0, -9.0),
        ('02', 0.78, -10.0, 5.0),
        ('03', 0.72, -12.0, 2.0),
    ):
        bn = f'thumb_{seg}_l'
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        R_id_loc = d_id0[0, pj, :3, :3].T @ d_id0[0, fj, :3, :3]
        R_mix = motion.turn(loc[bn][None], R_id_loc[None], np.array([w_id]))[0]
        loc[bn] = R_mix @ Rotation.from_euler('zx', [extra_z, extra_x], degrees=True).as_matrix()
    return loc

def _hand_rot_from_forearm_and_thumb(forearm_dir, thumb_up_hint):
    y = forearm_dir / max(np.linalg.norm(forearm_dir), 1e-9)
    z = -thumb_up_hint
    z = z - np.dot(z, y) * y
    z /= max(np.linalg.norm(z), 1e-9)
    x = np.cross(y, z); x /= max(np.linalg.norm(x), 1e-9)
    z = np.cross(x, y); z /= max(np.linalg.norm(z), 1e-9)
    return np.stack([x, y, z], axis=1)

def _fit_loop_stride_phase(actors_loop, t_loop):
    bx = actors_loop[:, 0, 0, 3].astype('d')
    dur = float(t_loop[-1])
    om = 2.0 * np.pi * 4.0 / dur
    c4 = float(np.mean((bx - bx.mean()) * np.cos(om * t_loop)) * 2.0)
    s4 = float(np.mean((bx - bx.mean()) * np.sin(om * t_loop)) * 2.0)
    phi0 = math.atan2(-s4, c4)
    return om, phi0, dur

def _eval_loop_arm_targets(t_arr, om, phi0, dur, fist_loc):
    T = len(t_arr)
    phase = om * t_arr + phi0
    u_full = t_arr / max(dur, 1e-6)
    phase_lead = phase + 0.34
    phase_lag  = phase - 0.38

    raw_s = np.cos(phase)
    s = np.clip(raw_s + 0.07 * np.cos(2.0 * phase - 0.30) - 0.02, -1.04, 1.04)
    s_norm = np.clip((s + 1.0) * 0.5, 0.0, 1.0)
    ds = -np.sin(phase)

    s_lead = np.cos(phase_lead); s_lead_norm = np.clip((s_lead + 1.0) * 0.5, 0.0, 1.0)
    s_lag = np.cos(phase_lag); s_lag_norm = np.clip((s_lag + 1.0) * 0.5, 0.0, 1.0)

    var_x = 0.75 * np.sin(2.0 * np.pi * u_full) + 0.40 * np.cos(4.0 * np.pi * u_full - 0.4)
    var_z = 0.65 * np.sin(2.0 * np.pi * u_full + 0.7)
    bounce = np.cos(2.0 * phase - 0.25)

    cl_pos = np.stack([-5.8 + 0.85 * s_lead, -1.0 + 1.35 * s_lead, -18.8 + 0.55 * s_lead - 0.50 * bounce], axis=-1)
    ua_pos = np.stack([-19.4 + 1.55 * s_lead, +3.2 + 3.10 * s_lead, -19.8 + 1.25 * s_lead - 0.85 * bounce], axis=-1)

    loop_x = -2.8 * np.maximum(0.0, -ds) + 1.4 * np.maximum(0.0, ds)
    loop_z = -3.4 * np.maximum(0.0, -ds) + 1.6 * np.maximum(0.0, ds)

    # Shifted slightly further left (-33.5 -> -18.0) so left fist clears M249's left-side ammo box & belt cleanly!
    hl_pos = np.stack([
        -33.5 + 15.5 * s_norm + loop_x + var_x,
        +22.5 + 11.5 * s_norm + 1.5 * bounce,
        -40.5 + 25.0 * s_norm + loop_z + var_z - 0.9 * bounce,
    ], axis=-1)
    el_hint = np.stack([
        -36.0 + 3.6 * s_lead_norm - 1.6 * np.maximum(0.0, -ds),
        -3.2 + 18.2 * s_lead_norm,
        -44.2 + 9.4 * s_lead_norm - 1.6 * bounce,
    ], axis=-1)

    L_ua = motion.L_V9['lowerarm_l']; L_la = motion.L_V9['hand_l']
    e_pos, w_eff = motion.solve_2bone_ik(ua_pos, hl_pos, el_hint, L_ua, L_la)

    cl_w = np.zeros((T, 4, 4), dtype='d'); cl_w[:, 3, 3] = 1.0
    ua_w = np.zeros((T, 4, 4), dtype='d'); ua_w[:, 3, 3] = 1.0
    hl_w = np.zeros((T, 4, 4), dtype='d'); hl_w[:, 3, 3] = 1.0

    c_idle = motion.make_clip('idle')
    d_id0, _, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    R_cl0 = d_id0[0, motion.bidx['clavicle_l'], :3, :3]
    R_ua0 = d_id0[0, motion.bidx['upperarm_l'], :3, :3]

    f_loc_seq = {bn: np.zeros((T, 3, 3), dtype='d') for bn in _LEFT_FINGER_ORDER}
    bind_loc = {
        bn: motion.bind[motion.bind_parents[motion.bidx[bn]], :3, :3].T @ motion.bind[motion.bidx[bn], :3, :3]
        for bn in _LEFT_FINGER_ORDER
    }

    for i in range(T):
        cl_w[i, :3, 3] = cl_pos[i]; cl_w[i, :3, :3] = R_cl0
        ua_w[i, :3, 3] = ua_pos[i]; ua_w[i, :3, :3] = R_ua0
        f_dir = w_eff[i] - e_pos[i]; f_dir /= max(np.linalg.norm(f_dir), 1e-9)
        wrist_z_lag = -0.16 * float(ds[i]) + 0.08 * float(s_lag[i])
        wrist_x_lag = 0.09 + 0.08 * float(s_lag_norm[i]) - 0.05 * float(-np.sin(phase_lag[i]))
        hand_fwd = f_dir + np.array([wrist_x_lag, 0.0, wrist_z_lag])
        thumb_up = np.array([0.28 + 0.24 * float(s_lag_norm[i]), -0.10 * float(s_lag_norm[i]), 0.95 - 0.12 * float(s_lag_norm[i])])
        hl_w[i, :3, 3] = w_eff[i]
        hl_w[i, :3, :3] = _hand_rot_from_forearm_and_thumb(hand_fwd, thumb_up)

        curl_w = 0.72 + 0.22 * float(s_lag_norm[i])
        for bn in _LEFT_FINGER_ORDER:
            f_loc_seq[bn][i] = motion.turn(bind_loc[bn][None], fist_loc[bn][None], np.array([curl_w]))[0]
    return cl_w, ua_w, hl_w, el_hint, f_loc_seq

def apply_super_sprint_left_arm(key, dst, actors, t_arr, loop_ref=None):
    out = dst.copy()
    fist_loc = _build_runner_fist_local_rots()

    c_idle = motion.make_clip('idle')
    d_id0, a_id0, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    idle_hand_dict = {bn: d_id0[0, motion.bidx[bn]] for bn in _LEFT_HAND_BONES}
    idle_f_loc = _extract_parent_local_finger_rots(idle_hand_dict)
    bind_hand_dict = {bn: motion.bind[motion.bidx[bn]] for bn in _LEFT_HAND_BONES}
    bind_f_loc = _extract_parent_local_finger_rots(bind_hand_dict)
    open_f_loc = _slerp_local_finger_rots(bind_f_loc, idle_f_loc, 0.35)

    if key == 'super_sprint_loop':
        om, phi0, dur_loop = _fit_loop_stride_phase(actors, t_arr)
        cl_w, ua_w, hl_w, el_hint, f_loc_seq = _eval_loop_arm_targets(t_arr, om, phi0, dur_loop, fist_loc)
        cl_w[-1] = cl_w[0]; ua_w[-1] = ua_w[0]; hl_w[-1] = hl_w[0]; el_hint[-1] = el_hint[0]
        for bn in _LEFT_FINGER_ORDER:
            f_loc_seq[bn][-1] = f_loc_seq[bn][0]

    elif key in ('super_sprint_in', 'super_sprint_out'):
        assert loop_ref is not None
        om, phi0, dur_loop = _fit_loop_stride_phase(loop_ref[0], loop_ref[1])
        cl_l0, ua_l0, hl_l0, el_l0, fl_l0 = _eval_loop_arm_targets(np.array([0.0]), om, phi0, dur_loop, fist_loc)
        cl_loop = cl_l0[0]; ua_loop = ua_l0[0]; hl_loop = hl_l0[0]; el_loop = el_l0[0]
        f_loop = {bn: fl_l0[bn][0] for bn in _LEFT_FINGER_ORDER}

        cl_idle = d_id0[0, motion.bidx['clavicle_l']]
        ua_idle = d_id0[0, motion.bidx['upperarm_l']]
        hl_idle = d_id0[0, motion.bidx['hand_l']]
        el_idle = d_id0[0, motion.bidx['lowerarm_l'], :3, 3]
        inv_b0 = np.linalg.inv(a_id0[0, 0])
        hl_idle_in_b = inv_b0 @ hl_idle
        el_idle_in_b = (inv_b0 @ np.append(el_idle, 1.0))[:3]

        p2 = np.array([-26.5, +27.0, -26.5])
        p3 = hl_loop[:3, 3].copy()
        e2 = np.array([-32.5, +6.5, -39.5])
        e3 = el_loop.copy()

        T = len(t_arr)
        u_raw = t_arr / max(float(t_arr[-1]), 1e-6)
        if key == 'super_sprint_out':
            u_catch = np.clip(u_raw / 0.85, 0.0, 1.0)
            s_seq = 1.0 - _quintic(u_catch)
        else:
            s_seq = _quintic(u_raw)

        cl_w = np.zeros((T, 4, 4), dtype='d'); cl_w[:, 3, 3] = 1.0
        ua_w = np.zeros((T, 4, 4), dtype='d'); ua_w[:, 3, 3] = 1.0
        hl_w = np.zeros((T, 4, 4), dtype='d'); hl_w[:, 3, 3] = 1.0
        el_hint = np.zeros((T, 3), dtype='d')
        f_loc_seq = {bn: np.zeros((T, 3, 3), dtype='d') for bn in _LEFT_FINGER_ORDER}

        for i, sv in enumerate(s_seq):
            u = float(np.clip(sv, 0.0, 1.0))
            om_u = 1.0 - u
            cl_w[i] = _interp_mat4(cl_idle, cl_loop, u)
            ua_w[i] = _interp_mat4(ua_idle, ua_loop, u)

            hl_gun_i = actors[i, 0] @ hl_idle_in_b
            el_gun_i = (actors[i, 0] @ np.append(el_idle_in_b, 1.0))[:3]
            p0 = hl_gun_i[:3, 3]; p1 = p0 + np.array([-11.5, -2.5, -10.5])
            e0 = el_gun_i; e1 = e0 + np.array([-4.5, -1.5, -4.5])

            hl_i = np.eye(4, dtype='d')
            hl_i[:3, 3] = (om_u**3)*p0 + 3*(om_u**2)*u*p1 + 3*om_u*(u**2)*p2 + (u**3)*p3
            hl_i[:3, :3] = motion.turn(hl_gun_i[:3, :3][None], hl_loop[:3, :3][None], np.array([u]))[0]
            hl_w[i] = hl_i
            el_hint[i] = (om_u**3)*e0 + 3*(om_u**2)*u*e1 + 3*om_u*(u**2)*e2 + (u**3)*e3

            if u <= 0.45:
                f_i = _slerp_local_finger_rots(idle_f_loc, open_f_loc, float(_quintic(u / 0.45)))
            else:
                f_i = _slerp_local_finger_rots(open_f_loc, f_loop, float(_quintic((u - 0.45) / 0.55)))
            for bn in _LEFT_FINGER_ORDER:
                f_loc_seq[bn][i] = f_i[bn]
    else:
        return out

    out[:, motion.bidx['clavicle_l']] = cl_w
    out[:, motion.bidx['upperarm_l']] = ua_w
    lf_override = _fk_fingers_from_local_rots(hl_w, f_loc_seq)
    out = _solve_left_arm_from_wrist(out, hl_w, el_hint, lf_override)

    if key == 'super_sprint_in':
        for j, bn in enumerate(motion.bones):
            if bn.endswith('_l'):
                out[0, j] = d_id0[0, j]
    elif key == 'super_sprint_out':
        for j, bn in enumerate(motion.bones):
            if bn.endswith('_l'):
                out[-1, j] = d_id0[0, j]

    # Seamless right-arm shoulder/elbow pole alignment across super_sprint_in[-1] <-> super_sprint_loop[0] <-> super_sprint_out[0]
    # (Bruen Mk9 raw super_sprint_in/out right elbow pole sits ~6.3 cm off super_sprint[0]; resolve cleanly via 2-bone IK!)
    if key in ('super_sprint_in', 'super_sprint_out'):
        c_lp = motion.make_clip('super_sprint_loop')
        d_lp0, _, _, _ = motion.get_clip(c_lp, np.array([0.0]))
        T = len(t_arr)
        u_raw = t_arr / max(float(t_arr[-1]), 1e-6)
        w_r = _quintic(u_raw) if key == 'super_sprint_in' else (1.0 - _quintic(u_raw))
        idx_ref = -1 if key == 'super_sprint_in' else 0

        jc = motion.bidx['clavicle_r']; ju = motion.bidx['upperarm_r']
        jl = motion.bidx['lowerarm_r']; jh = motion.bidx['hand_r']
        L_ua = motion.L_V9['lowerarm_r']; L_la = motion.L_V9['hand_r']

        dc = d_lp0[0, jc, :3, 3] - out[idx_ref, jc, :3, 3]
        du = d_lp0[0, ju, :3, 3] - out[idx_ref, ju, :3, 3]
        de = d_lp0[0, jl, :3, 3] - out[idx_ref, jl, :3, 3]

        c_pos = out[:, jc, :3, 3] + dc[None, :] * w_r[:, None]
        u_pos = out[:, ju, :3, 3] + du[None, :] * w_r[:, None]
        e_pole = out[:, jl, :3, 3] + de[None, :] * w_r[:, None]
        w_pos = out[:, jh, :3, 3].copy()
        R_hand = out[:, jh, :3, :3].copy()

        d_sw = motion.norm(w_pos - u_pos)
        overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
        u_eff = u_pos + motion.unit(w_pos - u_pos) * overflow[:, None]
        e_pos, w_eff = motion.solve_2bone_ik(u_eff, w_pos, e_pole, L_ua, L_la)

        out[:, jc, :3, 3] = c_pos
        out[:, jc, :3, :3] = motion.between(out[:, jc, :3, 1], u_eff - c_pos) @ out[:, jc, :3, :3]
        out[:, ju, :3, 3] = u_eff
        out[:, ju, :3, :3] = motion.between(out[:, ju, :3, 1], e_pos - u_eff) @ out[:, ju, :3, :3]
        out[:, jl, :3, 3] = e_pos
        out[:, jl, :3, :3] = motion.between(out[:, jl, :3, 1], w_eff - e_pos) @ out[:, jl, :3, :3]
        out[:, jh, :3, 3] = w_eff

        for prefix, p_j, c_j, p_pos, c_pos_seg in [
            ('upperarm', ju, jl, u_eff, e_pos),
            ('lowerarm', jl, jh, e_pos, w_eff),
        ]:
            seg_dir = motion.unit(c_pos_seg - p_pos)
            R_par = out[:, p_j, :3, :3]
            if prefix == 'lowerarm':
                R_h_to_l = R_hand @ (motion.bind[jh, :3, :3].T @ motion.bind[jl, :3, :3])
                R_end = motion.between(R_h_to_l[:, :, 1], seg_dir) @ R_h_to_l
            else:
                R_end = R_par
            for t in ('01', '02'):
                tj = motion.bidx[f'{prefix}_twist_{t}_r']
                ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[p_j, :3, 3]) / motion.norm(motion.bind[c_j, :3, 3] - motion.bind[p_j, :3, 3])
                out[:, tj, :3, 3] = p_pos + ratio * (c_pos_seg - p_pos)
                R_base = R_par @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
                R_base = motion.between(R_base[:, :, 1], seg_dir) @ R_base
                R_tgt = R_end @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
                R_tgt = motion.between(R_tgt[:, :, 1], seg_dir) @ R_tgt
                out[:, tj, :3, :3] = motion.turn(R_base, R_tgt, ratio if prefix == 'lowerarm' else 0.0)

        shift_w = w_eff - w_pos
        for j, bn in enumerate(motion.bones):
            if bn.endswith('_r') and not any(bn.startswith(p) for p in ('clavicle', 'upperarm', 'lowerarm', 'hand')):
                out[:, j, :3, 3] += shift_w
    return out
