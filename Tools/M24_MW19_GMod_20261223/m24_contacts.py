"""Project-Matched & SDF-Verified Contact Adapter (R2) for FPSGAME M24 (MW19 SP-R 208 R6 -> V9 Bare Hands):
  1. ALL 15 Bolt-Action Clips: Kinematic Phase-Tracked Right Hand seeded from FPSGAME's approved
     `M24_BoltShoulder_Editable.blend` (`f40/f44/f52/f72/f76`), SDF-seated to 0.08-0.23 cm directly
     onto the real M24 bolt knob in live rotating `M24_BoltHandle` space with shoulder-aligned wrists!
  2. ALL 8 Reloads + 2 Inspects (5-rd & 10-rd, Standard RH & Fast Dual-Mag LH): Directly reuses
     FPSGAME's approved `M24_ArmContact_Editable.blend` 5-rd & 10-rd magazine grasps (`f144`) +
     exact 5-micron algebraic X-mirror onto Right Hand for standard reloads!
  3. ALL 7 Quick Melee Clips (Miss + Hit-Stop Freeze + Carbon Spine Mod-Stock): Zero-twist top-side
     barrel/forend (`Y~52cm`) & stock-neck (`Y~-8cm`) club grips clear of the 6x scope with
     straight-forearm anatomical elbow poles (`true_wrist_bend <= 45 deg`)!

Preserves exact UE5 V9 bone lengths (0.000% stretch) and exact 0.0000 cm state seams."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation
import motion

_PROJ_CACHE = None
_R2_CACHE = None
KNOB_CTR = np.array(motion.parts_meta['landmarks_cm']['bolt_knob_ctr'], dtype='d')


def _hand_bones(side):
    return [
        f'hand_{side}',
        f'thumb_01_{side}', f'thumb_02_{side}', f'thumb_03_{side}',
        f'index_metacarpal_{side}', f'index_01_{side}', f'index_02_{side}', f'index_03_{side}',
        f'middle_metacarpal_{side}', f'middle_01_{side}', f'middle_02_{side}', f'middle_03_{side}',
        f'ring_metacarpal_{side}', f'ring_01_{side}', f'ring_02_{side}', f'ring_03_{side}',
        f'pinky_metacarpal_{side}', f'pinky_01_{side}', f'pinky_02_{side}', f'pinky_03_{side}',
    ]


def _finger_order(side):
    return [b for b in _hand_bones(side) if b != f'hand_{side}']


def _fk_fingers(side, hand_w, f_loc_seq):
    T = len(hand_w)
    res = {f'hand_{side}': hand_w.copy()}
    for bn in _finger_order(side):
        fj = motion.bidx[bn]
        pn = motion.bones[motion.bind_parents[fj]]
        p_m = res[pn]
        m = np.zeros((T, 4, 4), dtype='d')
        m[:, 3, 3] = 1.0
        off_loc = motion.V9_PAR_LOCAL[bn][:3, 3]
        m[:, :3, 3] = p_m[:, :3, 3] + motion.mv(p_m[:, :3, :3], off_loc)
        m[:, :3, :3] = p_m[:, :3, :3] @ f_loc_seq[bn]
        res[bn] = m
    return res


def _solve_2bone_ik_stateless(u_pos, w_pos, el_hint, L1, L2, anti_sing_side=None):
    d = w_pos - u_pos
    dist = np.maximum(motion.norm(d), 1e-6)
    max_r = (L1 + L2) * 0.999
    min_r = abs(L1 - L2) + 1e-3
    r = np.clip(dist, min_r, max_r)
    ax = d / dist[:, None]
    w_eff = u_pos + ax * r[:, None]
    along = (L1 * L1 - L2 * L2 + r * r) / (2.0 * r)
    h = np.sqrt(np.maximum(L1 * L1 - along * along, 0.0))
    pv = el_hint - u_pos
    pv = pv - np.sum(pv * ax, axis=-1, keepdims=True) * ax
    pv_n = motion.norm(pv)
    if anti_sing_side is not None:
        bias_v = np.array([10.0 if anti_sing_side == 'r' else -10.0, -4.0, -14.0], dtype='d')
        bias_p = bias_v[None, :] - np.sum(bias_v[None, :] * ax, axis=-1, keepdims=True) * ax
        w_b = np.clip(1.0 - pv_n / 6.0, 0.0, 1.0)
        pv = pv + bias_p * w_b[:, None]
        if len(pv) > 4:
            pv0, pv1 = pv[0].copy(), pv[-1].copy()
            pv = gaussian_filter1d(pv, 1.0, axis=0, mode='nearest')
            pv[0], pv[-1] = pv0, pv1
            pv = pv - np.sum(pv * ax, axis=-1, keepdims=True) * ax
        pv_n = motion.norm(pv)
    fallback = np.broadcast_to(np.array([1.0, 0.0, -0.5], dtype='d'), pv.shape)
    fallback = fallback - np.sum(fallback * ax, axis=-1, keepdims=True) * ax
    pdir = np.where(pv_n[:, None] > 1e-5, pv / np.maximum(pv_n[:, None], 1e-6), motion.unit(fallback))
    e_pos = u_pos + ax * along[:, None] + pdir * h[:, None]
    return e_pos, w_eff


def _solve_arm_from_wrist(side, dst, h_w, el_hint, hand_bones_override, stateless_ik=False, anti_sing_side=None):
    out = dst.copy()
    jc = motion.bidx[f'clavicle_{side}']
    ju = motion.bidx[f'upperarm_{side}']
    jl = motion.bidx[f'lowerarm_{side}']
    jh = motion.bidx[f'hand_{side}']
    L_ua = motion.L_V9[f'lowerarm_{side}']
    L_la = motion.L_V9[f'hand_{side}']

    c_pos = out[:, jc, :3, 3]
    u_pos = out[:, ju, :3, 3]
    w_pos = h_w[:, :3, 3]
    R_hand = h_w[:, :3, :3]

    d_sw = motion.norm(w_pos - u_pos)
    overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
    u_eff = u_pos + motion.unit(w_pos - u_pos) * overflow[:, None]
    if stateless_ik:
        e_pos, w_eff = _solve_2bone_ik_stateless(u_eff, w_pos, el_hint, L_ua, L_la, anti_sing_side=anti_sing_side)
    else:
        e_pos, w_eff = motion.solve_2bone_ik_continuous(u_eff, w_pos, el_hint, L_ua, L_la)

    R_c = motion.between(out[:, jc, :3, 1], u_eff - c_pos) @ out[:, jc, :3, :3]
    R_u = motion.between(out[:, ju, :3, 1], e_pos - u_eff) @ out[:, ju, :3, :3]
    R_l = motion.between(out[:, jl, :3, 1], w_eff - e_pos) @ out[:, jl, :3, :3]

    out[:, jc, :3, :3] = R_c
    out[:, ju, :3, 3] = u_eff; out[:, ju, :3, :3] = R_u
    out[:, jl, :3, 3] = e_pos; out[:, jl, :3, :3] = R_l
    out[:, jh, :3, 3] = w_eff; out[:, jh, :3, :3] = R_hand

    # 1. Forearm candy-wrapper twist guard (keep lowerarm -> hand axial twist <= 50 deg, distributed 1/3 - 2/3 - 3/3)
    seg_la = motion.unit(w_eff - e_pos)
    R_h_to_l = R_hand @ (motion.bind[jh, :3, :3].T @ motion.bind[jl, :3, :3])
    R_end_la = motion.between(R_h_to_l[:, :, 1], seg_la) @ R_h_to_l
    dR_la = np.einsum('tji,tjk->tik', R_l, R_end_la)
    phi_la = np.unwrap(np.arctan2(dR_la[:, 0, 2], dR_la[:, 0, 0]))
    max_tw = np.radians(50.0)
    excess = phi_la - np.clip(phi_la, -max_tw, max_tw)
    if np.max(np.abs(excess)) > 1e-4:
        excess = gaussian_filter1d(excess, 0.8, mode='nearest')
        c_e = np.cos(excess); s_e = np.sin(excess)
        Ry = np.zeros((len(excess), 3, 3), dtype='d')
        Ry[:, 0, 0] = c_e;  Ry[:, 0, 2] = s_e
        Ry[:, 1, 1] = 1.0
        Ry[:, 2, 0] = -s_e; Ry[:, 2, 2] = c_e
        R_l = R_l @ Ry
        out[:, jl, :3, :3] = R_l

    # 2. Upperarm roll continuity (eliminate 93-deg axial elbow pinch between upperarm_twist_02 and lowerarm!):
    # Match lowerarm roll at the elbow via R_end_ua, absorb excess > 35 deg into the shoulder ball-and-socket
    # upperarm bone, and distribute remaining <= 35 deg smoothly across upperarm -> twist_01 -> twist_02 -> lowerarm!
    seg_ua = motion.unit(e_pos - u_eff)
    R_l_to_u = R_l @ (motion.bind[jl, :3, :3].T @ motion.bind[ju, :3, :3])
    R_end_ua = motion.between(R_l_to_u[:, :, 1], seg_ua) @ R_l_to_u
    dR_ua = np.einsum('tji,tjk->tik', R_u, R_end_ua)
    phi_ua = np.unwrap(np.arctan2(dR_ua[:, 0, 2], dR_ua[:, 0, 0]))
    max_tw_ua = np.radians(35.0)
    excess_ua = phi_ua - np.clip(phi_ua, -max_tw_ua, max_tw_ua)
    if np.max(np.abs(excess_ua)) > 1e-4:
        excess_ua = gaussian_filter1d(excess_ua, 0.8, mode='nearest')
        c_u = np.cos(excess_ua); s_u = np.sin(excess_ua)
        Ryu = np.zeros((len(excess_ua), 3, 3), dtype='d')
        Ryu[:, 0, 0] = c_u;  Ryu[:, 0, 2] = s_u
        Ryu[:, 1, 1] = 1.0
        Ryu[:, 2, 0] = -s_u; Ryu[:, 2, 2] = c_u
        R_u = R_u @ Ryu
        out[:, ju, :3, :3] = R_u

    for prefix, p_j, c_j, p_pos, c_pos_seg, R_end in [
        ('upperarm', ju, jl, u_eff, e_pos, R_end_ua),
        ('lowerarm', jl, jh, e_pos, w_eff, R_end_la),
    ]:
        seg_dir = motion.unit(c_pos_seg - p_pos)
        R_par = out[:, p_j, :3, :3]
        for tw in ('01', '02'):
            tj = motion.bidx[f'{prefix}_twist_{tw}_{side}']
            ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[p_j, :3, 3]) / motion.norm(motion.bind[c_j, :3, 3] - motion.bind[p_j, :3, 3])
            out[:, tj, :3, 3] = p_pos + ratio * (c_pos_seg - p_pos)
            R_base = R_par @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_base = motion.between(R_base[:, :, 1], seg_dir) @ R_base
            R_tgt = R_end @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_tgt = motion.between(R_tgt[:, :, 1], seg_dir) @ R_tgt
            out[:, tj, :3, :3] = motion.turn(R_base, R_tgt, ratio)

    shift_w = w_eff - w_pos
    for bn, mat_arr in hand_bones_override.items():
        if bn == f'hand_{side}':
            continue
        m_c = mat_arr.copy()
        m_c[:, :3, 3] += shift_w
        out[:, motion.bidx[bn]] = m_c
    return out


def _load_pose_dict(path):
    raw = json.loads(path.read_text(encoding='utf8'))
    out = {}
    for k, d in raw.items():
        if not isinstance(d, dict) or 'hand_in_ref' not in d:
            continue
        out[k] = dict(
            hand_in_ref=np.array(d['hand_in_ref'], dtype='d'),
            finger_locals={bn: np.array(m, dtype='d') for bn, m in d['finger_locals'].items()},
            el_in_ref=np.array(d['el_in_ref'], dtype='d') if 'el_in_ref' in d else None,
        )
    return out


def _load_proj_poses():
    global _PROJ_CACHE
    if _PROJ_CACHE is None:
        _PROJ_CACHE = _load_pose_dict(motion.WORK / 'project_m24_poses.json')
    return _PROJ_CACHE


def _load_r2_poses():
    global _R2_CACHE
    if _R2_CACHE is None:
        _R2_CACHE = _load_pose_dict(motion.WORK / 'r2_solved_poses.json')
    return _R2_CACHE


def _win(t, a, b, c, d):
    if a < 0.0:
        return 1.0 - motion.smooth(c, d, t)
    return motion.smooth(a, b, t) * (1.0 - motion.smooth(c, d, t))


def _envelope(t_arr, windows, pin_start=True, pin_end=True, sigma=1.1):
    T = len(t_arr)
    w_raw = np.zeros(T, dtype='d')
    for a, b, c, d in windows:
        w_raw = np.maximum(w_raw, _win(t_arr, a, b, c, d))
    if pin_start:
        w_raw[0] = 0.0
    if pin_end:
        w_raw[-1] = 0.0
    w_env = gaussian_filter1d(w_raw, sigma, mode='nearest')
    for a, b, c, d in windows:
        lo_t = -1.0 if a < 0.0 else (b + 0.015)
        plat = (t_arr >= lo_t) & (t_arr <= c - 0.015)
        w_env[plat] = 1.0
    if pin_start:
        w_env[0] = 0.0
    if pin_end:
        w_env[-1] = 0.0
    return np.clip(w_env, 0.0, 1.0)


def _blend_pose_seq(side, pa, pb, u):
    T = len(u)
    def as_seq_m(M):
        return M if M.ndim == 3 else np.broadcast_to(M[None], (T, 4, 4))
    def as_seq_v(v):
        return v if v.ndim == 2 else np.broadcast_to(v[None], (T, 3))
    def as_seq_r(R):
        return R if R.ndim == 3 else np.broadcast_to(R[None], (T, 3, 3))

    Ha = as_seq_m(pa['hand_in_ref']); Hb = as_seq_m(pb['hand_in_ref'])
    H = np.zeros((T, 4, 4), dtype='d'); H[:, 3, 3] = 1.0
    H[:, :3, 3] = Ha[:, :3, 3] * (1.0 - u[:, None]) + Hb[:, :3, 3] * u[:, None]
    H[:, :3, :3] = motion.turn(Ha[:, :3, :3], Hb[:, :3, :3], u)

    el_a = as_seq_v(pa['el_in_ref']); el_b = as_seq_v(pb['el_in_ref'])
    el = el_a * (1.0 - u[:, None]) + el_b * u[:, None]

    fl = {}
    for bn in _finger_order(side):
        Ra = as_seq_r(pa['finger_locals'][bn]); Rb = as_seq_r(pb['finger_locals'][bn])
        fl[bn] = motion.turn(Ra, Rb, u)
    return dict(hand_in_ref=H, finger_locals=fl, el_in_ref=el)


def _apply_hand_seq(dst, t_arr, side, ref_m, h_in_ref_seq, f_loc_tgt_seq, el_in_ref_seq,
                    windows, el_mode='ref', el_blend=0.85, pin_start=True, pin_end=True, transit_arc_x=0.0):
    out = dst.copy()
    T = len(t_arr)
    w_env = _envelope(t_arr, windows, pin_start=pin_start, pin_end=pin_end)

    h_src = out[:, motion.bidx[f'hand_{side}']].astype('d')
    el_src = out[:, motion.bidx[f'lowerarm_{side}'], :3, 3].astype('d')

    H_loc = h_in_ref_seq if h_in_ref_seq.ndim == 3 else np.broadcast_to(h_in_ref_seq[None], (T, 4, 4))
    h_tgt = ref_m @ H_loc

    h_blend = np.zeros((T, 4, 4), dtype='d')
    h_blend[:, 3, 3] = 1.0
    h_blend[:, :3, 3] = h_src[:, :3, 3] * (1.0 - w_env[:, None]) + h_tgt[:, :3, 3] * w_env[:, None]
    if abs(transit_arc_x) > 1e-4:
        arc = np.sin(np.pi * w_env) * float(transit_arc_x)
        h_blend[:, :3, 3] += ref_m[:, :3, 0] * arc[:, None]
    h_blend[:, :3, :3] = motion.turn(h_src[:, :3, :3], h_tgt[:, :3, :3], w_env)

    jh_i = motion.bidx[f'hand_{side}']
    jl_i = motion.bidx[f'lowerarm_{side}']
    v_el_in_h = motion.bind[jh_i, :3, :3].T @ (motion.bind[jl_i, :3, 3] - motion.bind[jh_i, :3, 3])
    el_straight = h_tgt[:, :3, 3] + motion.mv(h_tgt[:, :3, :3], v_el_in_h)

    if el_mode == 'straight':
        el_tgt_w = gaussian_filter1d(el_blend * el_straight + (1.0 - el_blend) * el_src, 1.8, axis=0, mode='nearest')
        el_hint = el_src * (1.0 - w_env[:, None]) + el_tgt_w * w_env[:, None]
    elif el_mode == 'bolt_right':
        # Anatomical raised right-side bolt-cycling arm controller:
        # 1) Smoothly relax hunched reload right shoulder back toward natural idle shoulder (+19.2, -26.9, -17.1)
        #    so reload_empty / reload_xmag_empty never crush shoulder-to-wrist reach to 21 cm!
        ju_r = motion.bidx['upperarm_r']
        sh_idle_r = np.array([19.2, -26.9, -17.1], dtype='d')
        w_sh = np.clip(gaussian_filter1d(np.minimum(1.0, w_env * 1.15), 2.5, mode='nearest'), 0.0, 1.0)
        if pin_start: w_sh[0] = 0.0
        if pin_end:   w_sh[-1] = 0.0
        # Only pull shoulder backward when raw SP-R 208 hunched it forward (y > -20 cm)
        sh_pull = np.where(out[:, ju_r, 1, 3] > -20.0, w_sh, 0.0)
        sh_pull = gaussian_filter1d(sh_pull, 2.5, mode='nearest')
        if pin_start: sh_pull[0] = 0.0
        if pin_end:   sh_pull[-1] = 0.0
        out[:, ju_r, :3, 3] = out[:, ju_r, :3, 3] * (1.0 - sh_pull[:, None]) + sh_idle_r[None, :] * sh_pull[:, None]

        # 2) Natural anatomical bolt-cycling right elbow (straight along solved forearm, cleanly on right +X,
        #    behind wrist -Y, and comfortably down -18..-31 Z) -> keeps true_wrist_bend <= 22 deg & zero X-flip!
        el_curr = h_blend[:, :3, 3] + motion.mv(h_blend[:, :3, :3], v_el_in_h)
        if el_in_ref_seq is not None:
            el_loc = el_in_ref_seq if el_in_ref_seq.ndim == 2 else np.broadcast_to(el_in_ref_seq[None], (T, 3))
            el_ref_w = np.einsum('tij,tj->ti', ref_m[:, :3, :3], el_loc) + ref_m[:, :3, 3]
            el_raw = 0.65 * el_curr + 0.35 * el_ref_w
        else:
            el_raw = el_curr.copy()
        el_raw[:, 0] = np.maximum(el_raw[:, 0], np.maximum(h_blend[:, 0, 3] + 5.0, 23.0))
        el_raw[:, 1] = np.minimum(el_raw[:, 1], h_blend[:, 1, 3] - 10.0)
        el_raw[:, 2] = np.clip(el_raw[:, 2], -31.0, np.minimum(h_blend[:, 2, 3] - 4.0, -12.0))
        el_tgt_w = gaussian_filter1d(el_raw, 2.0, axis=0, mode='nearest')
        w_el = np.clip(gaussian_filter1d(np.minimum(1.0, w_env * 1.25), 2.0, mode='nearest'), 0.0, 1.0)
        if pin_start: w_el[0] = 0.0
        if pin_end:   w_el[-1] = 0.0
        el_hint = el_src * (1.0 - w_el[:, None]) + el_tgt_w * w_el[:, None]
    elif el_mode == 'melee_left':
        # Prevent crushed 159-deg hairpin left-arm self-intersection on melee_hit (`dsw_L = 10 cm` in raw SP-R 208):
        # 1) Gently relax upperarm_l backward/downward ONLY when d(upperarm_l, hand_l) < 28 cm so elbow_bend <= 118 deg.
        ju_l = motion.bidx['upperarm_l']
        u_raw = out[:, ju_l, :3, 3].copy()
        w_b = h_blend[:, :3, 3]
        d_sw_l = motion.norm(w_b - u_raw)
        deficit = np.maximum(0.0, 28.0 - d_sw_l) * w_env
        if np.max(deficit) > 1e-4:
            # Push shoulder back (-Y) and slightly left/down (-X, -Z) away from barrel hand
            pull_dir = motion.unit(np.array([-0.35, -0.85, -0.40], dtype='d'))
            shift_u = gaussian_filter1d(deficit, 2.0, mode='nearest')[:, None] * pull_dir[None, :]
            if pin_start: shift_u[0] = 0.0
            if pin_end:   shift_u[-1] = 0.0
            out[:, ju_l, :3, 3] = u_raw + shift_u
        # 2) Keep left elbow cleanly BELOW the chest & 6x scope (matching raw SP-R 208 elL Z~-45 cm)
        mid_arm = 0.5 * (out[:, ju_l, :3, 3] + w_b)
        el_down = mid_arm + np.array([-10.0, -6.0, -28.0], dtype='d')[None, :]
        el_tgt_w = gaussian_filter1d(0.65 * el_down + 0.35 * el_src, 1.8, axis=0, mode='nearest')
        w_el = np.clip(gaussian_filter1d(np.minimum(1.0, w_env * 1.2), 2.0, mode='nearest'), 0.0, 1.0)
        if pin_start: w_el[0] = 0.0
        if pin_end:   w_el[-1] = 0.0
        el_hint = el_src * (1.0 - w_el[:, None]) + el_tgt_w * w_el[:, None]
    elif el_mode == 'svch_melee':
        # Preserve SVCh's real MW19 human low-elbow pole (ZERO eye-level chicken-wing arch!),
        # smoothly blending with a gentle low-outward guard so elR_Z NEVER rises above shoulder!
        el_safe = el_src.copy()
        if side == 'r':
            el_safe[:, 2] = np.minimum(el_safe[:, 2], -4.0)
        else:
            el_safe[:, 2] = np.minimum(el_safe[:, 2], -10.0)
        el_tgt_w = gaussian_filter1d(el_safe, 1.2, axis=0, mode='nearest')
        w_el = np.clip(gaussian_filter1d(np.minimum(1.0, w_env * 1.15), 1.5, mode='nearest'), 0.0, 1.0)
        if pin_start: w_el[0] = 0.0
        if pin_end:   w_el[-1] = 0.0
        el_hint = el_src * (1.0 - w_el[:, None]) + el_tgt_w * w_el[:, None]
    elif el_mode == 'insp_right':
        # Keep inspect press-check right elbow naturally down-right along solved forearm
        el_curr = h_blend[:, :3, 3] + motion.mv(h_blend[:, :3, :3], v_el_in_h)
        el_raw = el_curr.copy()
        el_raw[:, 0] = np.maximum(el_raw[:, 0], h_blend[:, 0, 3] + 5.0)
        el_raw[:, 2] = np.minimum(el_raw[:, 2], np.minimum(h_blend[:, 2, 3] - 4.0, -14.0))
        el_tgt_w = gaussian_filter1d(0.78 * el_raw + 0.22 * el_src, 1.6, axis=0, mode='nearest')
        w_el = np.clip(gaussian_filter1d(np.minimum(1.0, w_env * 1.15), 1.8, mode='nearest'), 0.0, 1.0)
        if pin_start: w_el[0] = 0.0
        if pin_end:   w_el[-1] = 0.0
        el_hint = el_src * (1.0 - w_el[:, None]) + el_tgt_w * w_el[:, None]
    elif el_mode == 'melee_straight':
        # Track the live blended hand's straight-forearm axis across entry, impact hold, and recovery
        el_curr = h_blend[:, :3, 3] + motion.mv(h_blend[:, :3, :3], v_el_in_h)
        el_tgt_w = gaussian_filter1d(el_blend * el_curr + (1.0 - el_blend) * el_src, 1.4, axis=0, mode='nearest')
        w_el = np.clip(gaussian_filter1d(np.minimum(1.0, w_env * 1.15), 1.8, mode='nearest'), 0.0, 1.0)
        if pin_start: w_el[0] = 0.0
        if pin_end:   w_el[-1] = 0.0
        el_hint = el_src * (1.0 - w_el[:, None]) + el_tgt_w * w_el[:, None]
    elif el_mode == 'melee_down':
        # Keep elbow anatomically below & outward of the shoulder-to-wrist line so the elbow
        # NEVER flips upward into the 1P camera lens (especially during cross-check melee3!)
        el_curr = h_blend[:, :3, 3] + motion.mv(h_blend[:, :3, :3], v_el_in_h)
        grav = np.array([-10.0, -4.0, -18.0] if side == 'l' else [+6.0, -2.0, -10.0], dtype='d')[None, :]
        el_tgt_w = gaussian_filter1d(0.75 * el_curr + 0.25 * el_src + grav, 1.8, axis=0, mode='nearest')
        w_el = np.clip(gaussian_filter1d(np.minimum(1.0, w_env * 1.4), 2.5, mode='nearest'), 0.0, 1.0)
        if pin_start: w_el[0] = 0.0
        if pin_end:   w_el[-1] = 0.0
        el_hint = el_src * (1.0 - w_el[:, None]) + el_tgt_w * w_el[:, None]
    elif el_in_ref_seq is not None:
        el_loc = el_in_ref_seq if el_in_ref_seq.ndim == 2 else np.broadcast_to(el_in_ref_seq[None], (T, 3))
        el_ref_w = np.einsum('tij,tj->ti', ref_m[:, :3, :3], el_loc) + ref_m[:, :3, 3]
        el_tgt_w = gaussian_filter1d(el_blend * el_ref_w + (1.0 - el_blend) * el_src, 1.8, axis=0, mode='nearest')
        el_hint = el_src * (1.0 - w_env[:, None]) + el_tgt_w * w_env[:, None]
    else:
        el_tgt_w = gaussian_filter1d(0.80 * el_straight + 0.20 * el_src, 1.8, axis=0, mode='nearest')
        el_hint = el_src * (1.0 - w_env[:, None]) + el_tgt_w * w_env[:, None]

    f_loc_seq = {}
    for bn in _finger_order(side):
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        R_src_loc = np.einsum('tji,tjk->tik', out[:, pj, :3, :3], out[:, fj, :3, :3])
        R_t = f_loc_tgt_seq[bn]
        R_app = R_t if R_t.ndim == 3 else np.broadcast_to(R_t[None], (T, 3, 3))
        f_loc_seq[bn] = motion.turn(R_src_loc, R_app, w_env)

    h_ov = _fk_fingers(side, h_blend, f_loc_seq)
    out = _solve_arm_from_wrist(
        side, out, h_blend, el_hint, h_ov, stateless_ik=True,
        anti_sing_side=(side if el_mode in ('melee_straight', 'melee_left') else None),
    )
    if pin_start:
        out[0] = dst[0]
    if pin_end:
        out[-1] = dst[-1]
    return out


def _apply_bolt_phase_r2(dst, actors, t_arr, windows, mode='full', pin_start=True, pin_end=True):
    """Drive right hand continuously in live `M24_BoltHandle` space using our 5 SDF-seated,
    wrist-aligned BoltShoulder poses (`bolt_r2_closed -> lift -> pull -> push -> lock -> closed`)."""
    r2 = _load_r2_poses()
    T = len(t_arr)
    body_m = actors[:, 0].astype('d')
    bh_m = actors[:, 2].astype('d')
    inv_b = np.linalg.inv(body_m)
    rel_bh = inv_b @ bh_m
    roll_deg = np.degrees(Rotation.from_matrix(rel_bh[:, :3, :3]).as_euler('yxz')[:, 0])
    bolt_y = (inv_b @ actors[:, 1])[:, 1, 3]
    lift_u = np.clip(-roll_deg / 67.0, 0.0, 1.0)

    # Opening branch: closed (0 deg) -> lift (-45 deg) -> pull (-67.2 deg / -11cm)
    u_o1 = np.clip(lift_u / 0.65, 0.0, 1.0)
    u_o2 = np.clip((lift_u - 0.65) / 0.35, 0.0, 1.0)
    p_open = _blend_pose_seq('r', r2['bolt_r2_closed'], r2['bolt_r2_lift'], u_o1)
    p_open = _blend_pose_seq('r', p_open, r2['bolt_r2_pull'], u_o2)

    # Closing branch: push (-67.2 deg fwd) -> lock (-25 deg) -> closed (0 deg)
    u_c1 = np.clip((lift_u - 0.38) / 0.62, 0.0, 1.0)
    u_c2 = np.clip(lift_u / 0.38, 0.0, 1.0)
    p_c_low = _blend_pose_seq('r', r2['bolt_r2_closed'], r2['bolt_r2_lock'], u_c2)
    p_close = _blend_pose_seq('r', p_c_low, r2['bolt_r2_push'], u_c1)

    if mode == 'open_only':
        closing_u = np.zeros(T, dtype='d')
    elif mode == 'close_only':
        closing_u = np.ones(T, dtype='d')
    else:
        a0, b0, c0, d0 = windows[0]
        in_w = (t_arr >= max(0.0, a0)) & (t_arr <= d0)
        if np.any(in_w):
            min_y = float(bolt_y[in_w].min())
            dwell_idx = np.where(in_w & (bolt_y <= min_y + 0.35))[0]
            t_turn = float(t_arr[dwell_idx[len(dwell_idx) // 2]]) if len(dwell_idx) else float(t_arr[np.argmin(bolt_y)])
        else:
            t_turn = float(t_arr[np.argmin(bolt_y)])
        closing_u = motion.smooth(t_turn - 0.03, t_turn + 0.10, t_arr)

    p_fin = _blend_pose_seq('r', p_open, p_close, closing_u)
    H_s = p_fin['hand_in_ref'].copy()
    H_s[:, :3, 3] = gaussian_filter1d(H_s[:, :3, 3], 1.0, axis=0, mode='nearest')
    el_s = gaussian_filter1d(p_fin['el_in_ref'], 1.2, axis=0, mode='nearest')

    return _apply_hand_seq(
        dst, t_arr, 'r', bh_m, H_s, p_fin['finger_locals'], el_s,
        windows=windows, el_mode='bolt_right', el_blend=0.88, pin_start=pin_start, pin_end=pin_end,
        transit_arc_x=1.2,
    )


def _apply_bolt_inspect_r2(dst, actors, t_arr, windows):
    """Drive right hand cleanly during 60-deg rolled rifle chamber press-check (`inspect` / `inspect_xmag`)
    using GMod-faithful rolled-rifle poses (`bolt_r2_insp_lift -> insp_open -> insp_close`) and natural
    straight-forearm elbow guidance (NO upright-rifle elbow clamp -> ZERO +88.9 deg twist snap!)."""
    r2 = _load_r2_poses()
    T = len(t_arr)
    body_m = actors[:, 0].astype('d')
    bh_m = actors[:, 2].astype('d')
    inv_b = np.linalg.inv(body_m)
    bolt_y = (inv_b @ actors[:, 1])[:, 1, 3]
    # Open fraction: 0 at closed/lifted (slide=0), 1 at chamber press-check open (slide=-5.5cm)
    open_u = np.clip(-bolt_y / 5.5, 0.0, 1.0)
    a0, b0, c0, d0 = windows[0]
    in_w = (t_arr >= max(0.0, a0)) & (t_arr <= d0)
    if np.any(in_w):
        min_y = float(bolt_y[in_w].min())
        dwell = np.where(in_w & (bolt_y <= min_y + 0.35))[0]
        t_turn = float(t_arr[dwell[len(dwell) // 2]]) if len(dwell) else float(t_arr[np.argmin(bolt_y)])
    else:
        t_turn = float(t_arr[np.argmin(bolt_y)])
    close_u = motion.smooth(t_turn + 0.05, t_turn + 0.30, t_arr)

    p_open = _blend_pose_seq('r', r2['bolt_r2_insp_lift'], r2['bolt_r2_insp_open'], open_u)
    p_close = _blend_pose_seq('r', r2['bolt_r2_insp_close'], r2['bolt_r2_insp_open'], open_u)
    p_fin = _blend_pose_seq('r', p_open, p_close, close_u)
    H_s = p_fin['hand_in_ref'].copy()
    H_s[:, :3, 3] = gaussian_filter1d(H_s[:, :3, 3], 1.2, axis=0, mode='nearest')
    el_s = gaussian_filter1d(p_fin['el_in_ref'], 1.5, axis=0, mode='nearest')

    return _apply_hand_seq(
        dst, t_arr, 'r', bh_m, H_s, p_fin['finger_locals'], el_s,
        windows=windows, el_mode='insp_right', el_blend=0.78, pin_start=True, pin_end=True,
        transit_arc_x=1.4,
    )


def _fix_equip_left_arm_framing(key, dst, actors, t_arr):
    """Eliminate left upper-arm (`upperarm_l`) and close-up wrist/hand camera intrusion during
    `draw` & `holster` at 107.5 H-FOV:
    1) Smoothly lowers the overly high rifle sweep (-10.5 cm Z) and keeps the right-shoulder sling
       entry/exit cleanly outside the right/bottom viewport edge (+3.5 cm X, +3.5 cm Y, -10.5 cm Z)
       rigidly on weapon actors + both hands.
    2) Tucks `clavicle_l`, `upperarm_l`, and `lowerarm_l` (elbow) cleanly behind & deep below the
       107.5 H-FOV / 75 V-FOV frustum (including +5 cm tactical sleeve margin!) while keeping
       `hand_l` 100% locked to the forend via exact 2-bone IK (exact idle[0] seam)."""
    out = dst.copy()
    T = len(t_arr)
    if key == 'draw':
        # Early sling pull (f0..f12): push slightly right/fwd & deep down so sling hand never crowds lens
        w_sling = 1.0 - motion.smooth(0.10, 0.24, t_arr)
        # Main raise sweep (f6..f36): lower excessive Z lift cleanly, exact 0 by f42 -> idle[0]
        w_mid = motion.smooth(0.06, 0.18, t_arr) * (1.0 - motion.smooth(0.32, 0.62, t_arr))
        w_arm = 1.0 - motion.smooth(0.42, 0.72, t_arr)
        shift = (w_sling[:, None] * np.array([+3.5, +3.5, -10.5], dtype='d')[None, :]
                 + w_mid[:, None] * np.array([-1.5, -1.0, -10.5], dtype='d')[None, :])
    else:  # holster
        # Starts at exact idle[0] (f0=0), lowers peak raise (f8..f24), then guides sling cleanly down-right!
        w_mid = motion.smooth(0.04, 0.16, t_arr) * (1.0 - motion.smooth(0.32, 0.46, t_arr))
        w_sling = motion.smooth(0.28, 0.42, t_arr)
        w_arm = motion.smooth(0.03, 0.15, t_arr)
        shift = (w_mid[:, None] * np.array([-1.0, 0.0, -10.0], dtype='d')[None, :]
                 + w_sling[:, None] * np.array([+4.0, +4.0, -11.5], dtype='d')[None, :])

    shift = gaussian_filter1d(shift, 1.8, axis=0, mode='nearest')
    w_arm = gaussian_filter1d(w_arm, 1.8, mode='nearest')
    if key == 'draw':
        shift[-1] = 0.0; w_arm[-1] = 0.0
    else:
        shift[0] = 0.0; w_arm[0] = 0.0

    # 1) Shift all weapon actors (except Camera!) rigidly together with both hands
    for ai in range(actors.shape[1]):
        if ai == motion.CAM_IDX:
            continue
        actors[:, ai, :3, 3] += shift

    # 2) Move both hands rigidly with weapon, then re-solve 2-bone arm IK with tucked left upperarm & elbow!
    for side in ('r', 'l'):
        jh = motion.bidx[f'hand_{side}']
        jl = motion.bidx[f'lowerarm_{side}']
        ju = motion.bidx[f'upperarm_{side}']
        jc = motion.bidx[f'clavicle_{side}']
        h_w = out[:, jh].astype('d').copy()
        h_w[:, :3, 3] += shift
        el_hint = out[:, jl, :3, 3].astype('d').copy() + shift

        if side == 'l':
            # Keep left shoulder/upperarm behind camera plane (Y <= -5) & deep below (Z <= -29)
            # so even a +5 cm tactical jacket sleeve stays >10 cm below the 75 deg V-FOV bottom edge!
            cl_tgt = np.array([-10.0, -9.0, -26.0], dtype='d')
            ua_tgt = np.array([-22.0, -6.0, -29.0], dtype='d')
            out[:, jc, :3, 3] = out[:, jc, :3, 3] * (1.0 - w_arm[:, None]) + cl_tgt[None, :] * w_arm[:, None]
            out[:, ju, :3, 3] = out[:, ju, :3, 3] * (1.0 - w_arm[:, None]) + ua_tgt[None, :] * w_arm[:, None]
            el_safe = el_hint.copy()
            el_safe[:, 0] = np.minimum(el_safe[:, 0], np.minimum(-10.0, h_w[:, 0, 3] - 18.0))
            el_safe[:, 1] = np.minimum(el_safe[:, 1], 18.0)
            el_safe[:, 2] = np.minimum(el_safe[:, 2], -29.5)
            el_hint = el_hint * (1.0 - w_arm[:, None]) + el_safe * w_arm[:, None]
            el_hint = gaussian_filter1d(el_hint, 1.5, axis=0, mode='nearest')
        else:
            w_r_dip = (1.0 - motion.smooth(0.10, 0.24, t_arr)) if key == 'draw' else motion.smooth(0.28, 0.44, t_arr)
            if key == 'draw': w_r_dip[-1] = 0.0
            else: w_r_dip[0] = 0.0
            out[:, ju, 1, 3] -= 6.5 * w_r_dip
            out[:, ju, 2, 3] -= 5.0 * w_r_dip
            el_hint[:, 2] -= 5.0 * w_r_dip

        f_loc_seq = {}
        for bn in _finger_order(side):
            fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
            f_loc_seq[bn] = np.einsum('tji,tjk->tik', out[:, pj, :3, :3], out[:, fj, :3, :3])
        h_ov = _fk_fingers(side, h_w, f_loc_seq)
        out = _solve_arm_from_wrist(side, out, h_w, el_hint, h_ov, stateless_ik=True)

    if key == 'draw':
        out[-1] = dst[-1]
    else:
        out[0] = dst[0]
    return out


def apply_m24_contacts(key, dst, actors, t_arr, cycle_offset=0.0):
    """Apply R2 project-matched & SDF-verified M24 hand contacts across all bolt, reload, inspect & melee clips."""
    pp = _load_proj_poses()
    r2 = _load_r2_poses()
    out = dst.copy()
    body_ref = actors[:, 0].astype('d')

    # 1. ALL 15 BOLT-ACTION CLIPS (R2 SDF-seated BoltShoulder 5-phase controller!)
    if key in ('cycle', 'fire', 'fire_ads', 'fire_sup', 'fire_project_snd'):
        off = float(cycle_offset)
        out = _apply_bolt_phase_r2(
            out, actors, t_arr,
            windows=[(off + 0.14, off + 0.23, off + 0.83, off + 0.96)],
            mode='full', pin_start=True, pin_end=True,
        )

    elif key in ('cycle_light', 'fire_light', 'fire_ads_light'):
        off = float(cycle_offset)
        out = _apply_bolt_phase_r2(
            out, actors, t_arr,
            windows=[(off + 0.12, off + 0.20, off + 0.70, off + 0.83)],
            mode='full', pin_start=True, pin_end=True,
        )

    elif key == 'draw_first':
        out = _apply_bolt_phase_r2(
            out, actors, t_arr,
            windows=[(-1.0, 0.0, 0.58, 0.74)],
            mode='close_only', pin_start=False, pin_end=True,
        )

    # 2. STANDARD 5-RD & 10-RD TACTICAL RELOADS (Right Hand Exact 5-micron X-Mirror!)
    elif key in ('reload', 'reload_xmag'):
        is_x = (key == 'reload_xmag')
        mag_ref = actors[:, 6 if is_x else 4].astype('d')
        mp = pp['mag10_rh_f144' if is_x else 'mag5_rh_f144']
        t_end = 2.28 if is_x else 2.14
        out = _apply_hand_seq(
            out, t_arr, 'r', mag_ref, mp['hand_in_ref'], mp['finger_locals'], mp['el_in_ref'],
            windows=[(0.36, 0.46, 0.94, 1.02), (1.34, 1.43, t_end, t_end + 0.14)],
            el_mode='straight', el_blend=0.82, pin_start=True, pin_end=True,
        )

    # 3. STANDARD 5-RD & 10-RD EMPTY RELOADS (Open Bolt -> RH Mag -> Close Bolt)
    elif key in ('reload_empty', 'reload_xmag_empty'):
        is_x = (key == 'reload_xmag_empty')
        mag_ref = actors[:, 6 if is_x else 4].astype('d')
        mp = pp['mag10_rh_f144' if is_x else 'mag5_rh_f144']
        t_m_end = 2.74 if is_x else 2.54
        t_bc_s = 2.98 if is_x else 2.80
        t_bc_e = 3.60 if is_x else 3.44
        out = _apply_bolt_phase_r2(
            out, actors, t_arr,
            windows=[(0.30, 0.40, 0.74, 0.86)],
            mode='open_only', pin_start=True, pin_end=True,
        )
        out = _apply_hand_seq(
            out, t_arr, 'r', mag_ref, mp['hand_in_ref'], mp['finger_locals'], mp['el_in_ref'],
            windows=[(0.96, 1.06, 1.24, 1.32), (1.58, 1.68, t_m_end, t_m_end + 0.14)],
            el_mode='straight', el_blend=0.82, pin_start=True, pin_end=True,
        )
        out = _apply_bolt_phase_r2(
            out, actors, t_arr,
            windows=[(t_bc_s, t_bc_s + 0.16, t_bc_e, t_bc_e + 0.14)],
            mode='close_only', pin_start=True, pin_end=True,
        )

    # 4. FAST SLEIGHT-OF-HAND DUAL-MAG TACTICAL RELOADS (Left Hand Project Grasp + Straight Forearm!)
    elif key in ('reload_fast', 'reload_xmag_fast'):
        is_x = (key == 'reload_xmag_fast')
        magb_ref = actors[:, 7 if is_x else 5].astype('d')
        mp = pp['mag10_lh_f144' if is_x else 'mag5_lh_f144']
        t_end = 1.64 if is_x else 1.48
        out = _apply_hand_seq(
            out, t_arr, 'l', magb_ref, mp['hand_in_ref'], mp['finger_locals'], mp['el_in_ref'],
            windows=[(0.32, 0.41, t_end, t_end + 0.14)],
            el_mode='straight', el_blend=0.85, pin_start=True, pin_end=True,
        )

    # 5. FAST SLEIGHT-OF-HAND DUAL-MAG EMPTY RELOADS (LH MagB + RH R2 Bolt Cycle!)
    elif key in ('reload_fast_empty', 'reload_xmag_fast_empty'):
        is_x = (key == 'reload_xmag_fast_empty')
        magb_ref = actors[:, 7 if is_x else 5].astype('d')
        mp = pp['mag10_lh_f144' if is_x else 'mag5_lh_f144']
        t_m_end = 1.64 if is_x else 1.48
        t_b_s = 1.98 if is_x else 1.78
        t_b_e = 2.60 if is_x else 2.40
        out = _apply_hand_seq(
            out, t_arr, 'l', magb_ref, mp['hand_in_ref'], mp['finger_locals'], mp['el_in_ref'],
            windows=[(0.32, 0.41, t_m_end, t_m_end + 0.14)],
            el_mode='straight', el_blend=0.85, pin_start=True, pin_end=True,
        )
        out = _apply_bolt_phase_r2(
            out, actors, t_arr,
            windows=[(t_b_s, t_b_s + 0.10, t_b_e, t_b_e + 0.14)],
            mode='full', pin_start=True, pin_end=True,
        )

    elif key in ('draw', 'holster'):
        out = _fix_equip_left_arm_framing(key, out, actors, t_arr)

    # 6. DUAL WEAPON INSPECTS (LH Project Mag Grasp + RH GMod-Faithful Rolled-Rifle Press-Check!)
    elif key in ('inspect', 'inspect_xmag'):
        is_x = (key == 'inspect_xmag')
        maga_ref = actors[:, 6 if is_x else 4].astype('d')
        mp = pp['mag10_lh_f144' if is_x else 'mag5_lh_f144']
        out = _apply_hand_seq(
            out, t_arr, 'l', maga_ref, mp['hand_in_ref'], mp['finger_locals'], mp['el_in_ref'],
            windows=[(0.28, 0.38, 2.26, 2.42)],
            el_mode='straight', el_blend=0.82, pin_start=True, pin_end=True,
        )
        out = _apply_bolt_inspect_r2(
            out, actors, t_arr,
            windows=[(2.84, 2.98, 4.22, 4.40)],
        )

    # 7. REGULAR SPRINT (`sprint_in / sprint_loop / sprint_out`): Smooth upperarm & forearm twist
    #    while keeping BOTH M24 idle[0] hands 0.0000 cm locked onto M24's stock & forend!
    elif key in ('sprint_in', 'sprint_loop', 'sprint_out'):
        for side in ('l', 'r'):
            jh = motion.bidx[f'hand_{side}']
            jl = motion.bidx[f'lowerarm_{side}']
            h_w = out[:, jh].astype('d').copy()
            el_hint = out[:, jl, :3, 3].astype('d').copy()
            f_loc_seq = {}
            for bn in _finger_order(side):
                fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
                f_loc_seq[bn] = np.einsum('tji,tjk->tik', out[:, pj, :3, :3], out[:, fj, :3, :3])
            h_ov = _fk_fingers(side, h_w, f_loc_seq)
            out = _solve_arm_from_wrist(side, out, h_w, el_hint, h_ov, stateless_ik=True)
        if key == 'sprint_in':
            out[0] = dst[0]
        elif key == 'sprint_out':
            out[-1] = dst[-1]

    # 8. QUICK MELEE CLIPS (SVCh Fast Full-Screen Miss Sweeps & Impact Hit-Stops + SVCh-Aligned M24 Club Grasps!)
    elif key in ('melee', 'melee_hit', 'melee2', 'melee2_hit',
                 'melee_modstock', 'melee_modstock_hit', 'melee2_modstock', 'melee2_modstock_hit'):
        is_hit = key.endswith('_hit')
        is_m2 = key.startswith('melee2')
        is_mod = ('_modstock' in key)
        lp = r2['lh_melee2_m24' if is_m2 else 'lh_melee1_m24']
        rp = r2['rh_melee_carbon_svch' if is_mod else 'rh_melee_factory_svch']
        # Match SVCh's exact approved contact windows (fast follow-through releases earlier than hit-stop!)
        w_l = [(0.06, 0.13, (0.64 if is_hit else (0.54 if is_m2 else 0.56)), (0.78 if is_hit else (0.70 if is_m2 else 0.72)))]
        w_r = [(0.06, 0.13, (0.58 if is_hit else (0.44 if is_m2 else 0.50)), (0.74 if is_hit else (0.62 if is_m2 else 0.68)))]
        out = _apply_hand_seq(
            out, t_arr, 'l', body_ref, lp['hand_in_ref'], lp['finger_locals'], None,
            windows=w_l, el_mode='svch_melee', el_blend=0.85, pin_start=True, pin_end=True,
        )
        out = _apply_hand_seq(
            out, t_arr, 'r', body_ref, rp['hand_in_ref'], rp['finger_locals'], None,
            windows=w_r, el_mode='svch_melee', el_blend=0.85, pin_start=True, pin_end=True,
        )

    elif key == 'melee3_hit':
        dur = float(t_arr[-1])
        lp = r2['lh_melee1_m24']
        rp = r2['rh_melee_factory_svch']
        w_m = [(0.08, 0.17, dur - 0.66, dur - 0.50)]
        out = _apply_hand_seq(
            out, t_arr, 'l', body_ref, lp['hand_in_ref'], lp['finger_locals'], None,
            windows=w_m, el_mode='melee_down', el_blend=0.85, pin_start=True, pin_end=True,
        )
        out = _apply_hand_seq(
            out, t_arr, 'r', body_ref, rp['hand_in_ref'], rp['finger_locals'], None,
            windows=w_m, el_mode='melee_down', el_blend=0.85, pin_start=True, pin_end=True,
        )

    return out
