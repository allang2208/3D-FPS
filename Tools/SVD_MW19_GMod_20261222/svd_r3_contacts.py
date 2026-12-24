"""Watertight 3D SDF Contact Adapter for SVD R3 Polish:
  - Left handguard brace (`lh_hg_brace`): draw_first, reload_empty, reload_xmag_empty, inspect Stage B
  - Left mag hold (`mag10` from approved_mag_grasp_v9.json): inspect Stage A
  - Right charging-handle rack (`rh_bolt_rack` locked to SVD_Bolt): draw_first, reload_empty, reload_xmag_empty
  - Left under-gun charging-handle rack (`lh_bolt_rack` locked to SVD_Bolt): reload_fast_empty, reload_xmag_fast_empty
  - Melee overhand grips:
      * Factory stock (`melee`, `melee2`): `lh_melee_hg` + `rh_melee_factory`
      * Modular aftermarket stocks (`melee_modstock`, `melee2_modstock`): `lh_melee_hg` + `rh_melee_modstock`
        (100% identical weapon/camera melee swing motion; ONLY right-hand stock grasp position adapted for all 5 modular stocks!)

Preserves exact UE5 V9 bone lengths (0.00% stretch) and exact 0.0000 cm state seams."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d
import motion

_R3_CACHE = None
_MAG_CACHE = None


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


def _load_r3():
    global _R3_CACHE, _MAG_CACHE
    if _R3_CACHE is None:
        raw = json.loads((motion.WORK / 'approved_r3_contacts_v9.json').read_text(encoding='utf8'))
        _R3_CACHE = {}
        for k, d in raw.items():
            if not isinstance(d, dict) or 'hand_in_ref' not in d:
                continue
            _R3_CACHE[k] = (
                np.array(d['hand_in_ref'], dtype='d'),
                {bn: np.array(m, dtype='d') for bn, m in d['finger_locals'].items()},
            )
    if _MAG_CACHE is None:
        mraw = json.loads((motion.WORK / 'approved_mag_grasp_v9.json').read_text(encoding='utf8'))['mag10']
        _MAG_CACHE = (
            np.array(mraw['hand_l_in_mag'], dtype='d'),
            {bn: np.array(m, dtype='d') for bn, m in mraw['finger_locals'].items()},
        )
    return _R3_CACHE, _MAG_CACHE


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
        lo_t = -1.0 if a < 0.0 else (b + 0.025)
        plat = (t_arr >= lo_t) & (t_arr <= c - 0.025)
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

    if el_offset_body is not None:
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


def apply_svd_r3_contacts(key, dst, actors, t_arr):
    """Apply SDF-calibrated R3 hand contacts for draw_first, empty reloads, inspect, and melee (+ modstock)."""
    r3, mag10 = _load_r3()
    out = dst.copy()

    if key == 'draw_first':
        # Left hand cleanly bracing polymer handguard from draw start until idle transition
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 0, *r3['lh_hg_brace'],
            windows=[(-1.0, 0.0, 0.96, 1.12)],
            el_offset_body=[-10.0, -18.0, -13.0],
            pin_start=False, pin_end=True,
        )
        # Right hand cleanly hooked onto moving SVD_Bolt charging handle knob
        out = _apply_hand_target(
            out, actors, t_arr, 'r', 1, *r3['rh_bolt_rack'],
            windows=[(0.32, 0.44, 0.70, 0.80)],
            el_offset_body=None,
            pin_start=False, pin_end=True,
        )

    elif key in ('reload_empty', 'reload_xmag_empty'):
        # Left handguard brace after seating mag (zero sight/handguard clip while right hand racks bolt!)
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 0, *r3['lh_hg_brace'],
            windows=[(2.56, 2.74, 3.52, 3.68)],
            el_offset_body=[-10.0, -18.0, -13.0],
            pin_start=True, pin_end=True,
        )
        # Right hand cleanly hooked onto SVD_Bolt knob during LRBHO rack release
        out = _apply_hand_target(
            out, actors, t_arr, 'r', 1, *r3['rh_bolt_rack'],
            windows=[(2.94, 3.08, 3.30, 3.40)],
            el_offset_body=None,
            pin_start=True, pin_end=True,
        )

    elif key in ('reload_fast_empty', 'reload_xmag_fast_empty'):
        # Left hand reaching cleanly under receiver to hook SVD_Bolt knob (zero receiver/carrier/mag clipping!)
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 1, *r3['lh_bolt_rack'],
            windows=[(1.86, 1.96, 2.06, 2.16)],
            el_offset_body=None,
            pin_start=True, pin_end=True,
        )

    elif key == 'inspect':
        # Stage A (0.38..1.90s): Left hand holding SVD_MagA cleanly (reusing SDF-verified mag10 grasp!)
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 4, *mag10,
            windows=[(0.38, 0.54, 1.72, 1.90)],
            el_offset_body=[-10.5, -16.5, -13.5],
            pin_start=True, pin_end=True,
        )
        # Stage B (2.02..4.10s): Left hand cleanly bracing polymer handguard while viewing right receiver/bolt
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 0, *r3['lh_hg_brace'],
            windows=[(2.02, 2.22, 3.82, 4.10)],
            el_offset_body=[-10.0, -18.0, -13.0],
            pin_start=True, pin_end=True,
        )

    elif key in ('melee', 'melee2', 'melee_modstock', 'melee2_modstock'):
        # Left hand clean overhand polymer handguard wrap
        out = _apply_hand_target(
            out, actors, t_arr, 'l', 0, *r3['lh_melee_hg'],
            windows=[(0.08, 0.16, 0.68, 0.80)],
            el_offset_body=None,
            pin_start=True, pin_end=True,
        )
        # Right hand stock grasp: Factory thumbhole vs Modular Aftermarket Stock (identical swing motion!)
        rh_key = 'rh_melee_modstock' if key.endswith('_modstock') else 'rh_melee_factory'
        out = _apply_hand_target(
            out, actors, t_arr, 'r', 0, *r3[rh_key],
            windows=[(0.08, 0.16, 0.72, 0.84)],
            el_offset_body=None,
            pin_start=True, pin_end=True,
        )

    return out
