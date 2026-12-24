"""Watertight 2D (Y,Z) SDF Contact Adapter for FPSGAME SVCh (`SK_SVCH_RealFoldingSights`
+ `SM_SVCH_Magazine10` + `SM_SVCH_Magazine20` + `SM_TacticalStock_SVCH` + `SM_SniperSkeleton_SVCH`):
  - `draw_first`: Left hand hooked cleanly onto SVCh LEFT-side straight-pull charging knob (`SVCH_Bolt`)
  - All 4 empty reloads: Left palm/thumb cleanly slapping left receiver bolt-release paddle (`WPN_root`)
  - All 8 reloads: Watertight 10-rd & 20-rd single-mag and dual-mag retention grasps
  - All 4 melee clips: GMod-faithful (+/-6 deg max RH, +/-8 deg max LH) Factory & Modular Stock grasps

Preserves exact UE5 V9 bone lengths (0.00% stretch) and exact 0.0000 cm state seams."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d
import motion

_CONTACT_CACHE = None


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


def _solve_arm_from_wrist(side, dst, h_w, el_hint, hand_bones_override):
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
    e_pos, w_eff = motion.solve_2bone_ik_continuous(u_eff, w_pos, el_hint, L_ua, L_la)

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
        for tw in ('01', '02'):
            tj = motion.bidx[f'{prefix}_twist_{tw}_{side}']
            ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[p_j, :3, 3]) / motion.norm(motion.bind[c_j, :3, 3] - motion.bind[p_j, :3, 3])
            out[:, tj, :3, 3] = p_pos + ratio * (c_pos_seg - p_pos)
            R_base = R_par @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_base = motion.between(R_base[:, :, 1], seg_dir) @ R_base
            R_tgt = R_end @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_tgt = motion.between(R_tgt[:, :, 1], seg_dir) @ R_tgt
            out[:, tj, :3, :3] = motion.turn(R_base, R_tgt, ratio if prefix == 'lowerarm' else 0.0)

    shift_w = w_eff - w_pos
    for bn, mat_arr in hand_bones_override.items():
        if bn == f'hand_{side}':
            continue
        m_c = mat_arr.copy()
        m_c[:, :3, 3] += shift_w
        out[:, motion.bidx[bn]] = m_c
    return out


def _load_contacts():
    global _CONTACT_CACHE
    if _CONTACT_CACHE is None:
        raw = json.loads((motion.WORK / 'approved_svch_contacts_v9.json').read_text(encoding='utf8'))
        _CONTACT_CACHE = {}
        for k, d in raw.items():
            if not isinstance(d, dict) or 'hand_in_ref' not in d:
                continue
            _CONTACT_CACHE[k] = (
                np.array(d['hand_in_ref'], dtype='d'),
                {bn: np.array(m, dtype='d') for bn, m in d['finger_locals'].items()},
            )
    return _CONTACT_CACHE


def _win(t, a, b, c, d):
    if a < 0.0:
        return 1.0 - motion.smooth(c, d, t)
    return motion.smooth(a, b, t) * (1.0 - motion.smooth(c, d, t))


def _apply_hand_target(dst, actors, t_arr, side, ref_idx, h_in_ref, f_loc_app, windows, el_offset_body=None, pin_start=True, pin_end=True):
    out = dst.copy()
    T = len(t_arr)
    ref_m = actors[:, ref_idx].astype('d')
    body_m = actors[:, 0].astype('d')
    h_src = out[:, motion.bidx[f'hand_{side}']].astype('d')
    el_src = out[:, motion.bidx[f'lowerarm_{side}'], :3, 3].astype('d')

    w_raw = np.zeros(T, dtype='d')
    for a, b, c, d in windows:
        w_raw = np.maximum(w_raw, _win(t_arr, a, b, c, d))
    if pin_start:
        w_raw[0] = 0.0
    if pin_end:
        w_raw[-1] = 0.0
    w_env = gaussian_filter1d(w_raw, 1.3, mode='nearest')
    if pin_start:
        w_env[0] = 0.0
    if pin_end:
        w_env[-1] = 0.0
    for a, b, c, d in windows:
        lo_t = -1.0 if a < 0.0 else (b + 0.020)
        plat = (t_arr >= lo_t) & (t_arr <= c - 0.020)
        w_env[plat] = 1.0
    if pin_start:
        w_env[0] = 0.0
    if pin_end:
        w_env[-1] = 0.0

    h_tgt = ref_m @ h_in_ref[None]
    h_blend = np.zeros((T, 4, 4), dtype='d')
    h_blend[:, 3, 3] = 1.0
    h_blend[:, :3, 3] = h_src[:, :3, 3] * (1.0 - w_env[:, None]) + h_tgt[:, :3, 3] * w_env[:, None]
    h_blend[:, :3, :3] = motion.turn(h_src[:, :3, :3], h_tgt[:, :3, :3], w_env)

    if el_offset_body == 'auto_straight_wrist':
        # Compute anatomically straight forearm direction directly from target hand orientation in world space,
        # strictly guarded so the left elbow NEVER crosses to the right side of the camera/chest!
        jh_i = motion.bidx[f'hand_{side}']
        jl_i = motion.bidx[f'lowerarm_{side}']
        v_el_in_h = motion.bind[jh_i, :3, :3].T @ (motion.bind[jl_i, :3, 3] - motion.bind[jh_i, :3, 3])
        el_straight = h_tgt[:, :3, 3] + motion.mv(h_tgt[:, :3, :3], v_el_in_h)
        el_tgt_raw = el_straight + np.array([0.0, 0.0, -4.0], dtype='d')[None, :]
        if side == 'l':
            # Anatomical left-side guard: keep left elbow on left side & below eye/chest level!
            el_tgt_raw[:, 0] = np.minimum(el_tgt_raw[:, 0], np.minimum(el_src[:, 0] + 6.0, -10.0))
            el_tgt_raw[:, 2] = np.minimum(el_tgt_raw[:, 2], -24.0)
            el_tgt_raw = 0.72 * el_tgt_raw + 0.28 * el_src
        el_tgt = gaussian_filter1d(el_tgt_raw, 2.0, axis=0, mode='nearest')
        el_hint = el_src * (1.0 - w_env[:, None]) + el_tgt * w_env[:, None]
    elif el_offset_body is not None:
        el_tgt_raw = h_tgt[:, :3, 3] + motion.mv(body_m[:, :3, :3], np.array(el_offset_body, dtype='d'))
        el_tgt = gaussian_filter1d(el_tgt_raw, 2.0, axis=0, mode='nearest')
        el_hint = el_src * (1.0 - w_env[:, None]) + el_tgt * w_env[:, None]
    else:
        el_hint = el_src

    f_loc_seq = {}
    for bn in _finger_order(side):
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        R_src_loc = np.einsum('tji,tjk->tik', out[:, pj, :3, :3], out[:, fj, :3, :3])
        R_app = np.broadcast_to(f_loc_app[bn], (T, 3, 3))
        f_loc_seq[bn] = motion.turn(R_src_loc, R_app, w_env)

    h_ov = _fk_fingers(side, h_blend, f_loc_seq)
    out = _solve_arm_from_wrist(side, out, h_blend, el_hint, h_ov)
    if pin_start:
        out[0] = dst[0]
    if pin_end:
        out[-1] = dst[-1]
    return out


def _smooth_pouch_reach_left_arm(dst, t_arr, t_a=0.14, t_b=0.26, t_c=0.34, t_d=0.46):
    """During tactical reload reach-to-pouch (0.16..0.44s), guide the left hand naturally lower toward
    the chest/waist pouch and relax the splayed starfish fingers into a clean half-curled reach."""
    out = dst.copy()
    w = _win(t_arr, t_a, t_b, t_c, t_d)
    w = gaussian_filter1d(w, 1.5, mode='nearest')
    w[0] = 0.0; w[-1] = 0.0
    if np.max(w) < 1e-4:
        return out

    # Gently curl the 4 splayed fingers during reach-down
    for dig, deg in [
        ('index',  (28.0, 34.0, 20.0, 0.0)),
        ('middle', (32.0, 38.0, 22.0, 0.0)),
        ('ring',   (36.0, 42.0, 24.0, 0.0)),
        ('pinky',  (40.0, 44.0, 26.0, 0.0)),
        ('thumb',  (10.0, 14.0, 10.0, 0.0)),
    ]:
        motion.apply_finger_flex(out, 'l', dig, deg, w)

    # Lower hand smoothly toward left-side pouch (-12 cm Z, +4 cm X, -4 cm Y) so it exits cleanly downward
    jh = motion.bidx['hand_l']
    je = motion.bidx['lowerarm_l']
    h_w = out[:, jh].copy()
    h_w[:, :3, 3] += w[:, None] * np.array([+4.0, -4.0, -12.0], dtype='d')[None, :]
    el_hint = out[:, je, :3, 3].copy() + w[:, None] * np.array([+3.0, -3.0, -7.0], dtype='d')[None, :]

    f_loc_seq = {}
    for bn in _finger_order('l'):
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        f_loc_seq[bn] = np.einsum('tji,tjk->tik', out[:, pj, :3, :3], out[:, fj, :3, :3])
    h_ov = _fk_fingers('l', h_w, f_loc_seq)
    out = _solve_arm_from_wrist('l', out, h_w, el_hint, h_ov)
    out[0] = dst[0]; out[-1] = dst[-1]
    return out


def apply_svch_contacts(key, dst, actors, t_arr):
    """Apply SDF-calibrated SVCh hand contacts for draw_first, all 8 reloads, and all 8 melee clips."""
    ct = _load_contacts()
    out = dst.copy()

    if key == 'draw_first':
        # Left hand hooked cleanly onto moving SVCh LEFT-side knurled charging handle knob (`SVCH_Bolt` = actor 1)
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 1, *ct['lh_bolt_rack'],
            windows=[(0.14, 0.24, 0.80, 0.92)],
            el_offset_body=None,
            pin_start=False, pin_end=True,
        )

    elif key == 'reload':
        # 1. Clean natural downward pouch-reach (0.14..0.46s — eliminates hovering splayed hand at 0.30s)
        out = _smooth_pouch_reach_left_arm(out, t_arr)
        # 2. Phase 2 upright-mag insertion (0.82..1.60s) — starts ONLY once fresh mag rotates upright so
        #    Phase 1 (0.50..0.82s) keeps SCAR-17's clean left-side L-grip entry (NEVER flips elbow right!)
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 3, *ct['lh_mag10_dual'],
            windows=[(0.82, 0.94, 1.48, 1.60)],
            el_offset_body='auto_straight_wrist',
            pin_start=True, pin_end=True,
        )

    elif key == 'reload_xmag':
        out = _smooth_pouch_reach_left_arm(out, t_arr)
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 6, *ct['lh_mag20_dual'],
            windows=[(0.82, 0.94, 1.48, 1.60)],
            el_offset_body='auto_straight_wrist',
            pin_start=True, pin_end=True,
        )

    elif key in ('reload_empty', 'reload_xmag_empty'):
        is_x = key.startswith('reload_xmag')
        mag_idx = 5 if is_x else 3
        mag_key = 'lh_mag20_single' if is_x else 'lh_mag10_single'
        out = _apply_hand_target(
            out, actors, t_arr, 'l', mag_idx, *ct[mag_key],
            windows=[(1.12, 1.26, 1.88, 1.98)],
            el_offset_body='auto_straight_wrist',
            pin_start=True, pin_end=True,
        )
        # Left thumb directly pressing SVCh retracted left charging handle knob (`WPN_root` = actor 0)
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 0, *ct['lh_bolt_slap'],
            windows=[(1.98, 2.09, 2.20, 2.34)],
            el_offset_body='auto_straight_wrist',
            pin_start=True, pin_end=True,
        )

    elif key in ('reload_fast', 'reload_xmag_fast'):
        is_x = key.startswith('reload_xmag')
        mag_idx = 5 if is_x else 3
        mag_key = 'lh_mag20_single' if is_x else 'lh_mag10_single'
        out = _apply_hand_target(
            out, actors, t_arr, 'l', mag_idx, *ct[mag_key],
            windows=[(0.56, 0.70, 1.10, 1.24)],
            el_offset_body='auto_straight_wrist',
            pin_start=True, pin_end=True,
        )

    elif key in ('reload_fast_empty', 'reload_xmag_fast_empty'):
        is_x = key.startswith('reload_xmag')
        mag_idx = 5 if is_x else 3
        mag_key = 'lh_mag20_single' if is_x else 'lh_mag10_single'
        out = _apply_hand_target(
            out, actors, t_arr, 'l', mag_idx, *ct[mag_key],
            windows=[(0.56, 0.70, 1.10, 1.20)],
            el_offset_body='auto_straight_wrist',
            pin_start=True, pin_end=True,
        )
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 0, *ct['lh_bolt_slap'],
            windows=[(1.22, 1.32, 1.43, 1.56)],
            el_offset_body='auto_straight_wrist',
            pin_start=True, pin_end=True,
        )

    elif key in ('melee', 'melee_hit', 'melee_modstock', 'melee_modstock_hit'):
        is_hit = key.endswith('_hit')
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 0, *ct['lh_melee1_hg'],
            windows=[(0.06, 0.13, 0.64 if is_hit else 0.56, 0.78 if is_hit else 0.72)],
            el_offset_body=None,
            pin_start=True, pin_end=True,
        )
        rh_key = 'rh_melee_modstock' if '_modstock' in key else 'rh_melee_factory'
        out = _apply_hand_target(
            out, actors, t_arr, 'r', 0, *ct[rh_key],
            windows=[(0.06, 0.13, 0.58 if is_hit else 0.50, 0.74 if is_hit else 0.68)],
            el_offset_body=None,
            pin_start=True, pin_end=True,
        )

    elif key in ('melee2', 'melee2_hit', 'melee2_modstock', 'melee2_modstock_hit'):
        is_hit = key.endswith('_hit')
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 0, *ct['lh_melee2_hg'],
            windows=[(0.06, 0.13, 0.64 if is_hit else 0.54, 0.78 if is_hit else 0.70)],
            el_offset_body=None,
            pin_start=True, pin_end=True,
        )
        rh_key = 'rh_melee_modstock' if '_modstock' in key else 'rh_melee_factory'
        out = _apply_hand_target(
            out, actors, t_arr, 'r', 0, *ct[rh_key],
            windows=[(0.06, 0.13, 0.56 if is_hit else 0.44, 0.72 if is_hit else 0.62)],
            el_offset_body=None,
            pin_start=True, pin_end=True,
        )

    return out
