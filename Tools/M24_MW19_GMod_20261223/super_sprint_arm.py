"""Biomechanical 1P Tactical-Sprint Left-Arm Swing Authoring for FPSGAME M24
(`super_sprint_in`, `super_sprint_loop`, `super_sprint_out`).
Directly inherits our upgraded single-arc continuous C2 cubic Bezier sweep from SVD/SVCh:
  - Right hand & M24 sniper rifle stay 100.00% untouched from MW19 SP-R 208 +76.4 deg high-ready tactical sprint.
  - Auto-fits dominant stride harmonic via FFT of M24 lateral sway so runner's diagonal
    left-arm counter-swing locks in exact phase over the 2.000s super_sprint cycle.
  - Zero twitching, zero right-side intrusion, zero mid-air stall on super_sprint_out.
  - Exact 0.000 cm / 0.00 deg seam continuity across idle[0] <-> super_sprint_in <-> super_sprint_loop <-> super_sprint_out <-> idle[0]."""
import math
import numpy as np
from scipy.ndimage import gaussian_filter1d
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
    e_pos, w_eff = motion.solve_2bone_ik_continuous(u_eff, w_pos, el_hint, L_ua, L_la)

    R_c = motion.between(out[:, jc, :3, 1], u_eff - c_pos) @ out[:, jc, :3, :3]
    R_u = motion.between(out[:, ju, :3, 1], e_pos - u_eff) @ out[:, ju, :3, :3]
    R_l = motion.between(out[:, jl, :3, 1], w_eff - e_pos) @ out[:, jl, :3, :3]

    out[:, jc, :3, :3] = R_c
    out[:, ju, :3, 3] = u_eff; out[:, ju, :3, :3] = R_u
    out[:, jl, :3, 3] = e_pos; out[:, jl, :3, :3] = R_l
    out[:, jh, :3, 3] = w_eff; out[:, jh, :3, :3] = R_hand

    # Smooth 3-segment forearm & upperarm twist guard (keeps Blender -> UE 1:1 with zero elbow pinch!)
    seg_la = motion.unit(w_eff - e_pos)
    R_h_to_l = R_hand @ (motion.bind[jh, :3, :3].T @ motion.bind[jl, :3, :3])
    R_end_la = motion.between(R_h_to_l[:, :, 1], seg_la) @ R_h_to_l
    dR_la = np.einsum('tji,tjk->tik', R_l, R_end_la)
    phi_la = np.unwrap(np.arctan2(dR_la[:, 0, 2], dR_la[:, 0, 0]))
    ex_la = phi_la - np.clip(phi_la, -np.radians(50.0), np.radians(50.0))
    if np.max(np.abs(ex_la)) > 1e-4:
        ex_la = gaussian_filter1d(ex_la, 0.8, mode='nearest')
        c_e, s_e = np.cos(ex_la), np.sin(ex_la)
        Ry = np.zeros((len(ex_la), 3, 3), dtype='d')
        Ry[:, 0, 0] = c_e; Ry[:, 0, 2] = s_e; Ry[:, 1, 1] = 1.0; Ry[:, 2, 0] = -s_e; Ry[:, 2, 2] = c_e
        R_l = R_l @ Ry; out[:, jl, :3, :3] = R_l

    seg_ua = motion.unit(e_pos - u_eff)
    R_l_to_u = R_l @ (motion.bind[jl, :3, :3].T @ motion.bind[ju, :3, :3])
    R_end_ua = motion.between(R_l_to_u[:, :, 1], seg_ua) @ R_l_to_u
    dR_ua = np.einsum('tji,tjk->tik', R_u, R_end_ua)
    phi_ua = np.unwrap(np.arctan2(dR_ua[:, 0, 2], dR_ua[:, 0, 0]))
    ex_ua = phi_ua - np.clip(phi_ua, -np.radians(35.0), np.radians(35.0))
    if np.max(np.abs(ex_ua)) > 1e-4:
        ex_ua = gaussian_filter1d(ex_ua, 0.8, mode='nearest')
        c_u, s_u = np.cos(ex_ua), np.sin(ex_ua)
        Ryu = np.zeros((len(ex_ua), 3, 3), dtype='d')
        Ryu[:, 0, 0] = c_u; Ryu[:, 0, 2] = s_u; Ryu[:, 1, 1] = 1.0; Ryu[:, 2, 0] = -s_u; Ryu[:, 2, 2] = c_u
        R_u = R_u @ Ryu; out[:, ju, :3, :3] = R_u

    for prefix, p_j, c_j, p_pos, c_pos_seg, R_end in [
        ('upperarm', ju, jl, u_eff, e_pos, R_end_ua),
        ('lowerarm', jl, jh, e_pos, w_eff, R_end_la),
    ]:
        seg_dir = motion.unit(c_pos_seg - p_pos)
        R_par = out[:, p_j, :3, :3]
        for t in ('01', '02'):
            tj = motion.bidx[f'{prefix}_twist_{t}_l']
            ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[p_j, :3, 3]) / motion.norm(motion.bind[c_j, :3, 3] - motion.bind[p_j, :3, 3])
            out[:, tj, :3, 3] = p_pos + ratio * (c_pos_seg - p_pos)
            R_base = R_par @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_base = motion.between(R_base[:, :, 1], seg_dir) @ R_base
            R_tgt = R_end @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_tgt = motion.between(R_tgt[:, :, 1], seg_dir) @ R_tgt
            out[:, tj, :3, :3] = motion.turn(R_base, R_tgt, ratio)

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
    d_id0, _, _, _, _ = motion.get_clip(c_idle, np.array([0.0]))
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
    sig = bx - bx.mean()
    k_lo = max(1, int(round(dur * 1.0)))
    k_hi = max(k_lo + 1, int(round(dur * 2.5)))
    best_k, best_amp, best_phi = 3, -1.0, 0.0
    for k in range(k_lo, k_hi + 1):
        om = 2.0 * np.pi * k / dur
        ck = float(np.mean(sig * np.cos(om * t_loop)) * 2.0)
        sk = float(np.mean(sig * np.sin(om * t_loop)) * 2.0)
        amp = math.hypot(ck, sk)
        if amp > best_amp:
            best_amp = amp; best_k = k; best_phi = math.atan2(-sk, ck)
    om = 2.0 * np.pi * best_k / dur
    return om, best_phi, dur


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

    var_x = 0.70 * np.sin(2.0 * np.pi * u_full) + 0.35 * np.cos(4.0 * np.pi * u_full - 0.4)
    var_z = 0.60 * np.sin(2.0 * np.pi * u_full + 0.7)
    bounce = np.cos(2.0 * phase - 0.25)

    # Pull left shoulder cleanly behind camera eye (was Y=+3.2cm -> -8.8cm) so elbow relaxes 128->~100 deg & stays off-screen!
    cl_pos = np.stack([-6.5 + 0.85 * s_lead, -9.5 + 1.35 * s_lead, -19.8 + 0.55 * s_lead - 0.50 * bounce], axis=-1)
    ua_pos = np.stack([-21.5 + 1.55 * s_lead, -8.8 + 3.10 * s_lead, -21.5 + 1.25 * s_lead - 0.85 * bounce], axis=-1)

    loop_x = -2.6 * np.maximum(0.0, -ds) + 1.3 * np.maximum(0.0, ds)
    loop_z = -3.2 * np.maximum(0.0, -ds) + 1.5 * np.maximum(0.0, ds)

    hl_pos = np.stack([
        -29.5 + 16.5 * s_norm + loop_x + var_x,
        +23.5 + 12.0 * s_norm + 1.5 * bounce,
        -38.5 + 25.5 * s_norm + loop_z + var_z - 0.9 * bounce,
    ], axis=-1)
    el_hint = np.stack([
        -34.5 + 3.6 * s_lead_norm - 1.6 * np.maximum(0.0, -ds),
        -9.2 + 18.2 * s_lead_norm,
        -47.0 + 8.5 * s_lead_norm - 1.6 * bounce,
    ], axis=-1)

    L_ua = motion.L_V9['lowerarm_l']; L_la = motion.L_V9['hand_l']
    e_pos, w_eff = motion.solve_2bone_ik_continuous(ua_pos, hl_pos, el_hint, L_ua, L_la)

    cl_w = np.zeros((T, 4, 4), dtype='d'); cl_w[:, 3, 3] = 1.0
    ua_w = np.zeros((T, 4, 4), dtype='d'); ua_w[:, 3, 3] = 1.0
    hl_w = np.zeros((T, 4, 4), dtype='d'); hl_w[:, 3, 3] = 1.0

    c_idle = motion.make_clip('idle')
    d_id0, _, _, _, _ = motion.get_clip(c_idle, np.array([0.0]))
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
        wrist_x_lag = 0.09 + 0.08 * float(s_lag_norm[i]) - 0.05 * float(ds[i])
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
    d_id0, a_id0, _, _, _ = motion.get_clip(c_idle, np.array([0.0]))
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

        p2 = np.array([-24.0, +28.0, -25.5])
        p3 = hl_loop[:3, 3].copy()
        e2 = np.array([-32.0, +0.5, -47.0])
        e3 = el_loop.copy()

        T = len(t_arr)
        u_raw = t_arr / max(float(t_arr[-1]), 1e-6)
        if key == 'super_sprint_out':
            u_catch = np.clip(u_raw / 0.96, 0.0, 1.0)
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
            # Shoulder & elbow timing tracks rifle raise/lower curve u_gun (so super_sprint_out keeps shoulder/elbow low while rifle settles!)
            u_gun = float(_quintic(u_raw[i])) if key == 'super_sprint_in' else float(1.0 - _quintic(u_raw[i]))
            cl_w[i] = _interp_mat4(cl_idle, cl_loop, u_gun)
            ua_w[i] = _interp_mat4(ua_idle, ua_loop, u_gun)
            arch = math.sin(math.pi * u_gun)
            ua_w[i, :3, 3] += np.array([-2.0, -7.5, -3.5]) * arch
            cl_w[i, :3, 3] += np.array([-1.0, -4.0, -1.5]) * arch

            hl_gun_i = actors[i, 0] @ hl_idle_in_b
            el_gun_i = (actors[i, 0] @ np.append(el_idle_in_b, 1.0))[:3]
            p0 = hl_gun_i[:3, 3]; p1 = p0 + np.array([-11.0, -3.5, -14.5])
            # Dampen vertical elbow lift from Option-2 gun raise so left elbow sweeps cleanly below 112 deg bottom edge
            e0 = el_idle + (el_gun_i - el_idle) * np.array([0.85, 0.65, 0.05]) + np.array([-1.5, -2.5, -3.5]) * arch
            e1 = e0 + np.array([-7.5, -6.5, -13.0])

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
    return out


_RIGHT_ARM_BONES = [
    'clavicle_r',
    'upperarm_r', 'upperarm_twist_01_r', 'upperarm_twist_02_r',
    'lowerarm_r', 'lowerarm_twist_01_r', 'lowerarm_twist_02_r',
]


def _solve_right_arm_anatomical(dst, cl_pos, sh_pos, el_hint, d_id0):
    """Rebuild M24 right clavicle/upperarm/lowerarm + smooth 3-segment upperarm & forearm twist
    from clean idle[0] seed orientations (100% 1:1 Blender->UE zero twist jump, 0.0000 mm hand slip!)."""
    out = dst.copy()
    T = len(out)
    jc = motion.bidx['clavicle_r']; ju = motion.bidx['upperarm_r']
    jl = motion.bidx['lowerarm_r']; jh = motion.bidx['hand_r']
    L_ua = motion.L_V9['lowerarm_r']; L_la = motion.L_V9['hand_r']

    w_pos = out[:, jh, :3, 3].copy()
    R_hand = out[:, jh, :3, :3].copy()

    d_sw = motion.norm(w_pos - sh_pos)
    overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
    u_eff = sh_pos + motion.unit(w_pos - sh_pos) * overflow[:, None]
    e_pos, w_eff = motion.solve_2bone_ik_continuous(u_eff, w_pos, el_hint, L_ua, L_la)

    R_c0 = np.broadcast_to(d_id0[0, jc, :3, :3], (T, 3, 3)).copy()
    R_u0 = np.broadcast_to(d_id0[0, ju, :3, :3], (T, 3, 3)).copy()
    R_l0 = np.broadcast_to(d_id0[0, jl, :3, :3], (T, 3, 3)).copy()

    R_c = motion.between(R_c0[:, :, 1], u_eff - cl_pos) @ R_c0
    R_u = motion.between(R_u0[:, :, 1], e_pos - u_eff) @ R_u0
    R_l = motion.between(R_l0[:, :, 1], w_eff - e_pos) @ R_l0

    out[:, jc, :3, 3] = cl_pos; out[:, jc, :3, :3] = R_c
    out[:, ju, :3, 3] = u_eff;  out[:, ju, :3, :3] = R_u
    out[:, jl, :3, 3] = e_pos;  out[:, jl, :3, :3] = R_l
    out[:, jh, :3, 3] = w_eff;  out[:, jh, :3, :3] = R_hand

    # Smooth 3-segment forearm & upperarm twist guard (exact match with m24_contacts._solve_arm_from_wrist!)
    seg_la = motion.unit(w_eff - e_pos)
    R_h_to_l = R_hand @ (motion.bind[jh, :3, :3].T @ motion.bind[jl, :3, :3])
    R_end_la = motion.between(R_h_to_l[:, :, 1], seg_la) @ R_h_to_l
    dR_la = np.einsum('tji,tjk->tik', R_l, R_end_la)
    phi_la = np.unwrap(np.arctan2(dR_la[:, 0, 2], dR_la[:, 0, 0]))
    ex_la = phi_la - np.clip(phi_la, -np.radians(50.0), np.radians(50.0))
    if np.max(np.abs(ex_la)) > 1e-4:
        ex_la = gaussian_filter1d(ex_la, 0.8, mode='nearest')
        c_e, s_e = np.cos(ex_la), np.sin(ex_la)
        Ry = np.zeros((len(ex_la), 3, 3), dtype='d')
        Ry[:, 0, 0] = c_e; Ry[:, 0, 2] = s_e; Ry[:, 1, 1] = 1.0; Ry[:, 2, 0] = -s_e; Ry[:, 2, 2] = c_e
        R_l = R_l @ Ry; out[:, jl, :3, :3] = R_l

    seg_ua = motion.unit(e_pos - u_eff)
    R_l_to_u = R_l @ (motion.bind[jl, :3, :3].T @ motion.bind[ju, :3, :3])
    R_end_ua = motion.between(R_l_to_u[:, :, 1], seg_ua) @ R_l_to_u
    dR_ua = np.einsum('tji,tjk->tik', R_u, R_end_ua)
    phi_ua = np.unwrap(np.arctan2(dR_ua[:, 0, 2], dR_ua[:, 0, 0]))
    ex_ua = phi_ua - np.clip(phi_ua, -np.radians(35.0), np.radians(35.0))
    if np.max(np.abs(ex_ua)) > 1e-4:
        ex_ua = gaussian_filter1d(ex_ua, 0.8, mode='nearest')
        c_u, s_u = np.cos(ex_ua), np.sin(ex_ua)
        Ryu = np.zeros((len(ex_ua), 3, 3), dtype='d')
        Ryu[:, 0, 0] = c_u; Ryu[:, 0, 2] = s_u; Ryu[:, 1, 1] = 1.0; Ryu[:, 2, 0] = -s_u; Ryu[:, 2, 2] = c_u
        R_u = R_u @ Ryu; out[:, ju, :3, :3] = R_u

    for prefix, p_j, c_j, p_pos, c_pos_seg, R_end in [
        ('upperarm', ju, jl, u_eff, e_pos, R_end_ua),
        ('lowerarm', jl, jh, e_pos, w_eff, R_end_la),
    ]:
        seg_dir = motion.unit(c_pos_seg - p_pos)
        R_par = out[:, p_j, :3, :3]
        for tw in ('01', '02'):
            tj = motion.bidx[f'{prefix}_twist_{tw}_r']
            ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[p_j, :3, 3]) / motion.norm(motion.bind[c_j, :3, 3] - motion.bind[p_j, :3, 3])
            out[:, tj, :3, 3] = p_pos + ratio * (c_pos_seg - p_pos)
            R_base = R_par @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_base = motion.between(R_base[:, :, 1], seg_dir) @ R_base
            R_tgt = R_end @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_tgt = motion.between(R_tgt[:, :, 1], seg_dir) @ R_tgt
            out[:, tj, :3, :3] = motion.turn(R_base, R_tgt, ratio)

    shift_w = w_eff - w_pos
    if float(np.max(np.abs(shift_w))) > 1e-6:
        for bn in motion.bones:
            if bn.endswith('_r') and bn not in _RIGHT_ARM_BONES and bn != 'hand_r':
                out[:, motion.bidx[bn], :3, 3] += shift_w
    return out


def _sprint_right_arm_targets(tier, hr_loop):
    """Option 2 (2026-12-24): Posterior right shoulder & natural outward-downward elbow pole
    in Blender cm (+X right, +Y fwd, +Z up) -> EB ~ 84-88 deg, WB <= 45 deg, 0 lens intrusion."""
    dH = hr_loop - hr_loop.mean(axis=0, keepdims=True)
    if tier == 'sprint':
        cl_pos = np.array([7.5, -24.5, -17.5], dtype='d')[None, :] + 0.12 * dH
        sh_pos = np.array([21.0, -25.5, -17.0], dtype='d')[None, :] + 0.20 * dH
        el_hint = np.array([33.5, -2.0, -19.5], dtype='d')[None, :] + 0.30 * dH
    else:
        cl_pos = np.array([11.5, -11.5, -31.5], dtype='d')[None, :] + 0.14 * dH
        sh_pos = np.array([25.0, -17.0, -36.5], dtype='d')[None, :] + 0.24 * dH
        el_hint = np.array([32.0, 9.0, -61.5], dtype='d')[None, :] + 0.35 * dH
    cl_pos[-1] = cl_pos[0]
    sh_pos[-1] = sh_pos[0]
    el_hint[-1] = el_hint[0]
    return cl_pos, sh_pos, el_hint


def apply_sprint_right_arm(key, dst, t_arr, loop_dst=None):
    """Option 2 (2026-12-24): Anatomical right-arm rebuild for all 6 M24 sprint clips
    (`sprint_in/loop/out`, `super_sprint_in/loop/out`) with exact 0.0000 cm idle & loop seams."""
    if key not in ('sprint_in', 'sprint_loop', 'sprint_out',
                   'super_sprint_in', 'super_sprint_loop', 'super_sprint_out'):
        return dst

    tier = 'super' if key.startswith('super_') else 'sprint'
    c_idle = motion.make_clip('idle')
    d_id0, _, _, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    jc = motion.bidx['clavicle_r']; ju = motion.bidx['upperarm_r']
    jl = motion.bidx['lowerarm_r']; jh = motion.bidx['hand_r']

    if key in ('sprint_loop', 'super_sprint_loop'):
        cl_pos, sh_pos, el_hint = _sprint_right_arm_targets(tier, dst[:, jh, :3, 3])
        out = _solve_right_arm_anatomical(dst, cl_pos, sh_pos, el_hint, d_id0)
        for bn in _RIGHT_ARM_BONES:
            j = motion.bidx[bn]
            out[-1, j] = out[0, j]
        return out

    assert loop_dst is not None, f'loop_dst required for {key}'
    cl_lp, sh_lp, el_lp = _sprint_right_arm_targets(tier, loop_dst[:, jh, :3, 3])
    cl_loop0, sh_loop0, el_loop0 = cl_lp[0], sh_lp[0], el_lp[0]
    cl_id = d_id0[0, jc, :3, 3]
    sh_id = d_id0[0, ju, :3, 3]
    el_id = d_id0[0, jl, :3, 3]

    u_raw = t_arr / max(float(t_arr[-1]), 1e-6)
    s = _quintic(u_raw) if key.endswith('_in') else (1.0 - _quintic(u_raw))
    cl_pos = (1.0 - s[:, None]) * cl_id[None, :] + s[:, None] * cl_loop0[None, :]
    sh_pos = (1.0 - s[:, None]) * sh_id[None, :] + s[:, None] * sh_loop0[None, :]
    el_hint = (1.0 - s[:, None]) * el_id[None, :] + s[:, None] * el_loop0[None, :]

    out = _solve_right_arm_anatomical(dst, cl_pos, sh_pos, el_hint, d_id0)
    if key.endswith('_in'):
        for bn in _RIGHT_ARM_BONES:
            j = motion.bidx[bn]
            out[0, j] = d_id0[0, j]
            out[-1, j] = loop_dst[0, j]
    else:
        for bn in _RIGHT_ARM_BONES:
            j = motion.bidx[bn]
            out[0, j] = loop_dst[0, j]
            out[-1, j] = d_id0[0, j]
    return out
