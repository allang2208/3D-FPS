"""Author production 180 Hz GameR2 animations & 48 kHz audio cues for DW715 / RSh-12:
  1. A_DW715_speed_cod (3.6667s @ 180 Hz): Approved V5 COD speedloader + down-right whip close,
     framing-calibrated for raised RevolverHipViewmodelLocation = (-2.2, 4.6, -1.8) cm
     (lift_z = 1.5 cm, M_wp_load_ref Z lowered -2.0 cm), with WPN_Case/Round scale=1.0 on
     [0.00..0.77s] and [1.36..3.67s] so UE FDW715CartridgePose handles both empty & partial reloads.
  2. A_DW715_inspect (180 Hz): Re-authored with fixed +77.6 deg LEFT crane swing (was -78 deg right).
  3. A_DW715_draw_first (180 Hz): Re-authored with fixed +77.6 deg LEFT crane swing (was -78 deg right).
  4. 7 clean per-cue 48 kHz / 24-bit stereo WAVs for A_DW715_speed_cod from GMA 3529260905.
"""
from pathlib import Path
import hashlib
import io
import json
import math
import os
import re
import sys
import numpy as np
import soundfile as sf
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator
from scipy.signal import resample_poly
from scipy.spatial.transform import Rotation as R

here = Path(__file__).resolve().parent
parent = here.parent
sys.path.insert(0, str(parent))

from paths_full import project, job, production, gma_pistols, gma_base
from solver_full import *
from solver_full import _fore_hand_twist_angle
from ingest import index, script

work_r2 = project / 'Work' / parent.name / here.name
act_r2 = work_r2 / 'Actions'
act_r2.mkdir(exist_ok=True, parents=True)

art_r2 = production / 'SourceAssets' / 'Weapons' / parent.name / here.name
aud_r2 = art_r2 / 'Audio'
aud_r2.mkdir(exist_ok=True, parents=True)

cmp_dir = job / 'ReloadCompare'
nat_dir = cmp_dir / 'native'
ref_dir = cmp_dir / 'HybridRef'

meta = json.loads((cmp_dir / 'reloads.json').read_text(encoding='utf8'))
sp_ref = np.load(ref_dir / 'approved_speed_0.npz')['m']
grip_v2 = np.load(ref_dir / 'loader_grip_v2.npz')
idle_weights_ref = np.load(job / 'Actions' / 'idle.npz')['weights'][0].copy()
contact_names = np.load(job / 'Contact.npz')['names'].tolist()

G = [j for j, n in enumerate(ns) if n.startswith('WPN_') or n == 'ik_hand_gun']
cases = [I(f'WPN_Case_{k}') for k in range(6)]
rounds = [I(f'WPN_Round_{k}') for k in range(6)]
i_hl = I('hand_l')
i_hr = I('hand_r')
i_ldr = I('WPN_Loader')
i_cyl = I('WPN_Cylinder')
i_crn = I('WPN_Crane')
i_ext = I('WPN_Extractor')
drum = [i_cyl, i_ext] + cases + rounds
crane = [I(n) for n in ('WPN_Crane', 'WPN_SOCKET_Eject', 'WPN_SOCKET_Magazine', 'WPN_Bullet', 'WPN_Follower')] + drum
l_fingers = grip_v2['l_finger_ids'].tolist()
r_hand_digits = [j for j, n in enumerate(ns) if n.endswith('_r') and n.startswith(digits + ('hand',))]

F_loader_v2 = {int(j): grip_v2['f_locals'][idx].copy() for idx, j in enumerate(l_fingers)}
M_hl_in_ldr_v2 = grip_v2['M_hl_in_ldr'].copy()
M_ldr_in_hl_v2 = grip_v2['M_ldr_in_hl'].copy()
# Framing calibration for raised RevolverHipViewmodelLocation = (-2.2, 4.6, -1.8) (+5.2 cm up vs old -7.0):
# pull reload gun anchor down by -2.0 cm so cylinder + speedloader sit dead-center in 1P viewport.
M_wp_load_ref = grip_v2['M_wp_load_ref'].copy()
M_wp_load_ref[2, 3] -= 2.0

T_ldr_seat_in_cyl = inv(sp_ref[155, i_cyl]) @ sp_ref[155, i_ldr]
case_in_cyl0 = [inv(orig[i_cyl]) @ orig[c_i] for c_i in cases]
round_in_case0 = [inv(orig[cases[k]]) @ orig[rounds[k]] for k in range(6)]
case_in_loader = [inv(T_ldr_seat_in_cyl) @ case_in_cyl0[k] for k in range(6)]
hand_fwd_hl = unit(pos(inv(rest[i_hl]) @ rest[I('middle_01_l')]))

# Verify T_ldr_seat_in_cyl vs ref-pose orig[i_ldr] in orig[i_cyl] for RSh-12 runtime fit contract
ref_ldr_in_cyl = inv(orig[i_cyl]) @ orig[i_ldr]
seat_vs_ref_mm = float(np.linalg.norm(pos(T_ldr_seat_in_cyl) - pos(ref_ldr_in_cyl)) * 10.0)
print(f'SEAT_VS_REF_LDR_DELTA = {seat_vs_ref_mm:.3f} mm | T_ldr_seat={pos(T_ldr_seat_in_cyl).round(3)} | ref_ldr={pos(ref_ldr_in_cyl).round(3)}', flush=True)


def extract_finger_locals(pose_frame):
    return {j: inv(pose_frame[J[j]]) @ pose_frame[j] for j in l_fingers}


F_idle = extract_finger_locals(orig)
F_relaxed = extract_finger_locals(sp_ref[28])

V5_WHIP_CLOSING = {
    'bank':  [(0.00, 0.0), (0.09, +22.0), (0.20, -82.0), (0.29, -30.0), (0.44, +3.5), (0.58, 0.0)],
    'yaw':   [(0.00, 0.0), (0.09, +10.0), (0.20, -37.0), (0.30, -11.0), (0.45, +1.5), (0.58, 0.0)],
    'pitch': [(0.00, 0.0), (0.09,  +9.0), (0.20, -19.0), (0.30,  -5.0), (0.45, +1.2), (0.58, 0.0)],
    'x':     [(0.00, 0.0), (0.09,  +2.2), (0.20,  -9.2), (0.30,  -2.4), (0.45, +0.4), (0.58, 0.0)],
    'y':     [(0.00, 0.0), (0.09,  +0.9), (0.20,  -3.6), (0.30,  -0.9), (0.45, +0.2), (0.58, 0.0)],
    'z':     [(0.00, 0.0), (0.09,  +1.4), (0.20,  -3.8), (0.30,  -0.8), (0.45, +0.3), (0.58, 0.0)],
}


def sample_monotone_curve(keys, q_arr):
    tk = np.array([a for a, _ in keys], dtype='d')
    yk = np.array([b for _, b in keys], dtype='d')
    interp = PchipInterpolator(tk, yk, extrapolate=False)
    out = interp(np.clip(q_arr, tk[0], tk[-1]))
    return np.where((q_arr <= tk[0]) | (q_arr >= tk[-1]), 0.0, out)


def smooth01(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def quintic01(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * x * (10.0 + x * (-15.0 + 6.0 * x))


def damped_impulse(t, t0, amp, freq_hz, damp):
    dt = np.maximum(0.0, t - t0)
    env = np.where(t >= t0, np.exp(-damp * dt) * np.sin(2.0 * math.pi * freq_hz * dt), 0.0)
    return amp * smooth01((t - t0) / 0.012) * env


def around(ref, r):
    c = pos(ref)
    return mat(r, c - mv(r, c))


def rotvec_in_parent(b, child_name, parent_name):
    ic, ip = idsrc[child_name], idsrc[parent_name]
    d = inv(b[:, ip]) @ b[:, ic] @ inv(inv(src0[ip]) @ src0[ic])
    return R.from_matrix(rot(d)).as_rotvec()


def slerp_mat(A, B, u):
    u = float(np.clip(u, 0.0, 1.0))
    rv = R.from_matrix(rot(B) @ rot(A).T).as_rotvec()
    return mat(R.from_rotvec(rv * u).as_matrix() @ rot(A), pos(A) * (1.0 - u) + pos(B) * u)


def blend_finger_locals(FA, FB, u):
    u = float(np.clip(u, 0.0, 1.0))
    if u <= 1e-6:
        return FA
    if u >= 1.0 - 1e-6:
        return FB
    return {j: slerp_mat(FA[j], FB[j], u) for j in l_fingers}


def apply_l_fingers_world(p_frame, F_loc):
    done = {i_hl}
    rem = list(l_fingers)
    while rem:
        nxt = []
        for j in rem:
            if J[j] in done:
                p_frame[j] = p_frame[J[j]] @ F_loc[j]
                done.add(j)
            else:
                nxt.append(j)
        rem = nxt


def eval_continuous_rot_spline(t_knots, R_knots, t_query):
    quats = np.array([R.from_matrix(Rm).as_quat() for Rm in R_knots], dtype='d')
    for k in range(1, len(quats)):
        if np.dot(quats[k - 1], quats[k]) < 0.0:
            quats[k] = -quats[k]
    interp_q = PchipInterpolator(t_knots, quats, axis=0)(t_query)
    interp_q /= np.maximum(np.linalg.norm(interp_q, axis=-1, keepdims=True), 1e-10)
    return R.from_quat(interp_q).as_matrix()


def solve_left_arm_straight_ergo(p, left_ext_w, hz_val, anchor=orig):
    cl, up, lo, h = [I(q + '_l') for q in ('clavicle', 'upperarm', 'lowerarm', 'hand')]
    T = len(p)
    hand = p[:, h].copy()
    wrist = pos(hand)
    w0 = pos(anchor[h])
    sh0 = pos(anchor[up])
    el0 = pos(anchor[lo])
    a = float(np.linalg.norm(pos(bind[lo])))
    d = float(np.linalg.norm(pos(bind[h])))
    orig_axis = unit(w0 - sh0)
    ref_pole = el0 - sh0
    ref_pole = unit(ref_pole - orig_axis * np.dot(ref_pole, orig_axis))

    dw = wrist - w0[None, :]
    sh_base = sh0[None, :] + np.clip(dw * np.array([0.14, 0.14, 0.10]), [-2.0, -4.5, -2.5], [4.0, 2.5, 2.5])
    sh_base += left_ext_w[:, None] * np.array([+2.6, -2.0, -0.5])[None, :]

    max_span = (a + d) * 0.88
    min_span = abs(a - d) + 0.25
    v_sw = wrist - sh_base
    dist_sw = norm(v_sw)
    ray = unit(v_sw)
    span = np.clip(dist_sw, min_span, max_span)
    start = wrist - ray * span[:, None]
    along = (a * a - d * d + span * span) / (2.0 * span)
    perp = np.sqrt(np.maximum(0.0, a * a - along * along))

    mids = np.empty((T, 3), dtype='d')
    for k in range(T):
        c_pt = start[k] + along[k] * ray[k]
        pole_tr = unit(between(orig_axis, ray[k]) @ ref_pole)
        nat_dir = rot(hand[k]) @ hand_fwd_hl
        el_straight = wrist[k] - nat_dir * d
        el_want = el_straight + np.array([+2.0 * left_ext_w[k], 0.0, -2.5 * left_ext_w[k]])
        pole_nat = el_want - c_pt
        pole_nat = pole_nat - ray[k] * np.dot(pole_nat, ray[k])
        w_free = float(smooth01((np.linalg.norm(wrist[k] - w0) - 0.3) / 3.0))
        w_nat = w_free * (0.55 + 0.42 * left_ext_w[k])
        if np.linalg.norm(pole_nat) > 1e-4:
            pole_nat = unit(pole_nat)
            pole_mix = pole_tr * (1.0 - w_nat) + pole_nat * w_nat
            pole = unit(pole_mix) if np.linalg.norm(pole_mix) > 1e-4 else pole_tr
        else:
            pole = pole_tr
        mid_k = c_pt + perp[k] * pole
        if mid_k[2] > wrist[k, 2] - 4.0:
            dn = np.array([0.3, 0.0, -1.0])
            dn = dn - ray[k] * np.dot(dn, ray[k])
            if np.linalg.norm(dn) > 1e-4:
                pole = unit(pole + 0.35 * unit(dn))
                mid_k = c_pt + perp[k] * pole
        mids[k] = mid_k

    # Scale Gaussian blur sigma linearly with sample rate (1.5 @ 60 Hz == 4.5 @ 180 Hz)
    mids_sm = blur(mids, 1.5 * (hz_val / 60.0), axis=0, mode='nearest')
    end_frames = 5.0 * (hz_val / 60.0)
    end_w = smooth01(np.arange(T) / end_frames) * smooth01((T - 1 - np.arange(T)) / end_frames)
    mids = mids * (1.0 - end_w[:, None]) + mids_sm * end_w[:, None]
    c_pts = start + along[:, None] * ray
    pole_f = mids - c_pts
    pole_f = unit(pole_f - ray * (pole_f * ray).sum(1)[:, None])
    mids = c_pts + perp[:, None] * pole_f

    p[:, cl] = anchor[cl][None, :, :]
    p[:, cl, :3, 3] = start - mv(rot(p[:, cl]), pos(bind[up]))
    for bname, i_b, j_b, x_b, y_b in [('upperarm', up, lo, start, mids), ('lowerarm', lo, h, mids, wrist)]:
        r0 = np.broadcast_to(rot(anchor[i_b]), (T, 3, 3))
        u_r = orient(r0, pos(bind[j_b]), y_b - x_b)
        shift = u_r @ r0.swapaxes(1, 2)
        p[:, i_b] = mat(u_r, x_b)
        for k_t in ('01', '02'):
            t_b = I(bname + '_twist_' + k_t + '_l')
            frac = float(np.linalg.norm(pos(rest[t_b]) - pos(rest[i_b])) / np.linalg.norm(pos(bind[j_b])))
            p[:, t_b] = mat(shift @ np.broadcast_to(rot(anchor[t_b]), (T, 3, 3)), x_b + frac * (y_b - x_b))

    twist(p, 'l', hand, anchor=anchor)
    p[:, h] = hand
    p[:, I('ik_hand_l')] = hand

    fore_u = unit(wrist - mids)
    nat_u = mv(rot(hand), hand_fwd_hl)
    wbend = np.degrees(np.arccos(np.clip((fore_u * nat_u).sum(1), -1.0, 1.0)))
    h_bind = rot(bind[h])
    ang_all = np.unwrap(_fore_hand_twist_angle(rot(p[:, lo]), rot(hand), h_bind))
    ang0 = float(_fore_hand_twist_angle(rot(anchor[lo])[None], rot(anchor[h])[None], h_bind)[0])
    tw_delta = np.degrees(np.unwrap(ang_all - ang0))
    tw_delta -= 360.0 * np.round(tw_delta[0] / 360.0)
    return wbend, tw_delta, span / (a + d)


def solve_right_arm_whip_clean(p, anchor=orig):
    cl, up, lo, h = [I(q + '_r') for q in ('clavicle', 'upperarm', 'lowerarm', 'hand')]
    T = len(p)
    hand = p[:, h].copy()
    wrist = pos(hand)
    w0 = pos(anchor[h])
    sh0 = pos(anchor[up])
    el0 = pos(anchor[lo])
    a = float(np.linalg.norm(pos(bind[lo])))
    d = float(np.linalg.norm(pos(bind[h])))
    orig_axis = unit(w0 - sh0)
    ref_pole = el0 - sh0
    ref_pole = unit(ref_pole - orig_axis * np.dot(ref_pole, orig_axis))

    dw = wrist - w0[None, :]
    sh_base = sh0[None, :] + np.clip(dw * np.array([0.16, 0.14, 0.14]), [-4.0, -4.0, -3.5], [4.0, 3.5, 3.5])
    v_sw = wrist - sh_base
    ray = unit(v_sw)
    span = np.clip(norm(v_sw), abs(a - d) + 0.20, (a + d) * 0.92)
    start = wrist - ray * span[:, None]
    along = (a * a - d * d + span * span) / (2.0 * span)
    perp = np.sqrt(np.maximum(0.0, a * a - along * along))

    mids = np.empty((T, 3), dtype='d')
    for k in range(T):
        c_pt = start[k] + along[k] * ray[k]
        pole = unit(between(orig_axis, ray[k]) @ ref_pole)
        mids[k] = c_pt + perp[k] * pole

    p[:, cl] = anchor[cl][None, :, :]
    p[:, cl, :3, 3] = start - mv(rot(p[:, cl]), pos(bind[up]))
    for bname, i_b, j_b, x_b, y_b in [('upperarm', up, lo, start, mids), ('lowerarm', lo, h, mids, wrist)]:
        r0 = np.broadcast_to(rot(anchor[i_b]), (T, 3, 3))
        u_r = orient(r0, pos(bind[j_b]), y_b - x_b)
        shift = u_r @ r0.swapaxes(1, 2)
        p[:, i_b] = mat(u_r, x_b)
        for k_t in ('01', '02'):
            t_b = I(bname + '_twist_' + k_t + '_r')
            frac = float(np.linalg.norm(pos(rest[t_b]) - pos(rest[i_b])) / np.linalg.norm(pos(bind[j_b])))
            p[:, t_b] = mat(shift @ np.broadcast_to(rot(anchor[t_b]), (T, 3, 3)), x_b + frac * (y_b - x_b))
    twist(p, 'r', hand, anchor=anchor)
    p[:, h] = hand
    p[:, I('ik_hand_r')] = hand


def build_speed_cod_180hz():
    info = meta['sequences']['reload_5']
    dur = float(info['duration'])  # 3.6666667s
    hz_val = float(FREQ)           # 180.0 Hz
    cfg = {
        'lift_z': 1.5,             # Calibrated for raised (-2.2, 4.6, -1.8) hip anchor (was 5.6 at -7.0)!
        't_open_snd': 0.30,
        't_eject_snd': 0.77,
        't_ej_end': 0.96,
        't_pouch': 1.32,
        't_ldr_vis': 1.36,
        't_align': 1.8333,
        't_seat': 2.1667,
        't_hold': 2.26,
        't_clear_rounds': 2.40,
        't_ldr_out': 2.60,
        't_close_begin': 2.66,
        'close_scale': 1.00,
        'close_amp': 1.04,
        't_trough': 2.82,
        't_regrip': 3.34,
    }

    d_n = np.load(str(nat_dir / 'reload_5.npz'))
    clip = Clip(d_n['p'].astype('d'), d_n['q'].astype('d'), float(info['fps']))
    t = np.arange(round(dur * hz_val) + 1) / hz_val
    T = len(t)
    b = eye(clip.sample(t))

    env_lift = quintic01((t - 0.08) / 0.30) * (1.0 - quintic01((t - (dur - 0.36)) / 0.30))
    anchor = orig
    tr = mat(p=pos(anchor[wp]) - pos(src0[body]))
    b_tr = tr @ b.copy()
    b_tr[:, :, 2, 3] += (cfg['lift_z'] * env_lift)[:, None]
    g_raw = b_tr[:, body] @ inv(tr @ src0[body])
    M_wp_raw = g_raw @ anchor[wp]
    p_raw = pos(M_wp_raw)
    p_hf = p_raw - blur(p_raw, 12.0 * (hz_val / 60.0), axis=0, mode='nearest')

    t_ej = cfg['t_ej_end']
    t_close_begin = cfg['t_close_begin']
    s_c = cfg['close_scale']
    t_close_lock = t_close_begin + 0.21 * s_c
    t_close_end = t_close_begin + 0.58 * s_c

    w_in_load = quintic01((t - t_ej) / 0.42)
    w_out_load = 1.0 - quintic01((t - t_close_begin) / (0.50 * s_c))
    w_use_whip_base = quintic01((t - (t_close_begin - 0.12)) / 0.20)

    q_c = (t - t_close_begin) / s_c
    amp = cfg['close_amp']
    whip_bank = sample_monotone_curve(V5_WHIP_CLOSING['bank'], q_c) * amp
    whip_yaw = sample_monotone_curve(V5_WHIP_CLOSING['yaw'], q_c) * amp
    whip_pitch = sample_monotone_curve(V5_WHIP_CLOSING['pitch'], q_c) * amp
    whip_x = sample_monotone_curve(V5_WHIP_CLOSING['x'], q_c) * amp
    whip_y = sample_monotone_curve(V5_WHIP_CLOSING['y'], q_c) * amp
    whip_z = sample_monotone_curve(V5_WHIP_CLOSING['z'], q_c) * amp

    seat_pitch = damped_impulse(t, cfg['t_seat'], -5.4, 6.2, 14.0)
    seat_y = damped_impulse(t, cfg['t_seat'], -0.88, 6.2, 14.0)
    seat_z = damped_impulse(t, cfg['t_seat'], -0.58, 6.2, 14.0)
    lock_bank = damped_impulse(t, t_close_lock, +5.2 * amp, 13.0, 20.0)
    lock_pitch = damped_impulse(t, t_close_lock, +3.4 * amp, 12.5, 20.0)
    lock_z = damped_impulse(t, t_close_lock, -0.55 * amp, 12.0, 20.0)

    g = np.empty_like(g_raw)
    for k in range(T):
        w_l = float(w_in_load[k] * w_out_load[k])
        w_wb = float(w_use_whip_base[k])
        M_bg = slerp_mat(M_wp_raw[k], anchor[wp], w_wb)
        if w_l > 1e-5:
            alpha_l = w_l * (0.92 * (1.0 - w_wb) + 1.0 * w_wb)
            rv_t = R.from_matrix(rot(M_wp_load_ref) @ rot(M_bg).T).as_rotvec() * alpha_l
            R_base = R.from_rotvec(rv_t).as_matrix() @ rot(M_bg)
            p_base = pos(M_bg) * (1.0 - alpha_l) + (pos(M_wp_load_ref) + p_hf[k] * 0.75 * (1.0 - w_wb)) * alpha_l
            M_k = mat(R_base, p_base)
        else:
            M_k = M_bg

        if abs(whip_bank[k]) + abs(whip_pitch[k]) + abs(lock_bank[k]) > 1e-5:
            dR_w = R.from_euler('XYZ', [whip_pitch[k] + lock_pitch[k], whip_bank[k] + lock_bank[k], whip_yaw[k]], degrees=True).as_matrix()
            dp_w = np.array([whip_x[k], whip_y[k], whip_z[k] + lock_z[k]])
            M_k = M_k @ mat(dR_w, dp_w)

        if abs(seat_pitch[k]) > 1e-5:
            dR_s = R.from_euler('XYZ', [seat_pitch[k], 0.0, 0.0], degrees=True).as_matrix()
            M_k = M_k @ mat(dR_s, np.array([0.0, seat_y[k], seat_z[k]]))

        g[k] = M_k @ inv(anchor[wp])

    env_g = quintic01(t / 0.06) * quintic01((dur - t) / 0.14)
    g_rv = R.from_matrix(rot(g)).as_rotvec() * env_g[:, None]
    g = mat(R.from_rotvec(g_rv).as_matrix(), pos(g) * env_g[:, None])

    p = np.broadcast_to(anchor, (T, len(ns), 4, 4)).copy()
    p[:, G] = g[:, None] @ anchor[G]
    for j in r_hand_digits:
        p[:, j] = g @ anchor[j]

    # Explosive centrifugal crane slam (+77.6 -> 0.0 deg in 120 ms)
    g_w = p[:, wp]
    local = inv(g_w[:, None]) @ p
    rv_h = rotvec_in_parent(b, 'j_cylinder_hinge', 'j_gun')
    h_ang = rv_h[:, 0]
    open_cod = np.clip(h_ang / min(float(h_ang.min()), -0.2), 0.0, 1.0)
    u_slam = np.clip((q_c - 0.09) / 0.12, 0.0, 1.0)
    close_proj = 1.0 - (u_slam * u_slam * (2.2 - 1.2 * u_slam)).clip(0.0, 1.0)
    open_frac = np.where(t < t_close_begin, open_cod, np.minimum(open_cod.max(), close_proj))
    m_mid = (t >= 0.55) & (t < t_close_begin + 0.09 * s_c)
    open_frac[m_mid] = 1.0
    swing = +np.deg2rad(77.6) * open_frac
    ry_m = R.from_rotvec(swing[:, None] * np.array([0., 1., 0.])).as_matrix()
    tilt = around(local[:, i_crn], ry_m)
    p[:, crane] = (g_w @ tilt)[:, None] @ local[:, crane]

    rv_c = rotvec_in_parent(b, 'j_cylinder', 'j_cylinder_hinge')
    cyl_spin = -rv_c[:, 0] * (5.0 / 6.0)
    cyl_spin *= (1.0 - smooth01((t - t_ej) / 0.25) * (1.0 - smooth01((t - t_close_lock) / 0.16)))
    cyl_w = p[:, i_cyl].copy()
    local_drum = inv(cyl_w[:, None]) @ p[:, drum]
    spin_R = R.from_rotvec(cyl_spin[:, None] * np.array([0., 0., 1.])).as_matrix()
    p[:, drum] = (cyl_w @ mat(spin_R))[:, None] @ local_drum

    ej_src = pos(inv(b[:, idsrc['j_cylinder_hinge']]) @ b[:, idsrc['j_cylinder_ejector']])
    ej_0 = pos(inv(src0[idsrc['j_cylinder_hinge']]) @ src0[idsrc['j_cylinder_ejector']])
    ej_travel = np.linalg.norm(ej_src - ej_0, axis=1)
    ej_frac = np.clip(ej_travel / max(float(ej_travel.max()), 1.0), 0.0, 1.0)
    z_cyl_w = rot(p[:, i_cyl])[:, :, 2]
    p[:, i_ext, :3, 3] += z_cyl_w * (2.4 * ej_frac)[:, None]

    # COD left hand for Phase 1 (0.00..t_ej)
    p_cod = p.copy()
    cyl_delta_w = pos(p[:, i_cyl]) - pos(b_tr[:, idsrc['j_cylinder']])
    hand_l_align_w = smooth01((open_frac - 0.15) / 0.55)
    b_tr_l = b_tr.copy()
    shift_l_w = cyl_delta_w * hand_l_align_w[:, None]
    for nm in idsrc:
        if '_le' in nm or '_l_' in nm or nm.endswith('_l'):
            b_tr_l[:, idsrc[nm], :3, 3] += shift_l_w
    for j in arms['l']:
        name = ns[j]
        if name.startswith(digits + ('hand',)):
            p_cod[:, j] = g @ anchor[j]
            continue
        i_s = idsrc[lookup(name)]
        d_j = pos(b_tr_l[:, i_s]) - pos(tr @ src0[i_s])
        if name.startswith(('clavicle', 'upperarm')):
            d_j = d_j.copy()
            d_j[:, 0] *= 0.30
            d_j[:, 1] = np.maximum(d_j[:, 1], -2.0) * 0.22
            d_j[:, 2] = np.minimum(d_j[:, 2], 4.5) * 0.38
        p_cod[:, j] = mat(rot(b_tr_l[:, i_s]) @ rot(src0[i_s]).T @ rot(anchor[j]), pos(anchor[j]) + d_j)
    pose_fit(p_cod, b_tr_l, 'l', anchor=anchor)
    H_cod_l = p_cod[:, i_hl].copy()
    F_cod_l = [extract_finger_locals(p_cod[k]) for k in range(T)]

    t_pouch = cfg['t_pouch']
    t_ldr_vis = cfg['t_ldr_vis']
    t_align = cfg['t_align']
    t_seat = cfg['t_seat']
    t_hold = cfg['t_hold']
    t_clr = cfg['t_clear_rounds']
    t_ldr_out = cfg['t_ldr_out']
    t_trough = cfg['t_trough']
    t_regrip = cfg['t_regrip']

    def loader_mat_at(k_f, z_back_cm, world_off=np.zeros(3), roll_deg=0.0):
        T_loc = T_ldr_seat_in_cyl.copy()
        T_loc[2, 3] += z_back_cm
        if abs(roll_deg) > 1e-4:
            T_loc = T_loc @ mat(R.from_rotvec(np.deg2rad(roll_deg) * np.array([0., 0., 1.])).as_matrix())
        M_l = p[k_f, i_cyl] @ T_loc
        M_l = M_l.copy()
        M_l[:3, 3] += world_off
        return M_l

    def idx_at(sec):
        return int(np.clip(round(sec * hz_val), 0, T - 1))

    k_ej, k_pouch, k_align, k_seat = idx_at(t_ej), idx_at(t_pouch), idx_at(t_align), idx_at(t_seat)
    k_hold, k_clr, k_trough, k_regrip = idx_at(t_hold), idx_at(t_clr), idx_at(t_trough), idx_at(t_regrip)

    H_align = loader_mat_at(k_align, 3.2) @ M_hl_in_ldr_v2
    H_seat = loader_mat_at(k_seat, 0.0) @ M_hl_in_ldr_v2
    H_pouch = loader_mat_at(k_pouch, 4.5, np.array([+8.5, +6.5, -18.5])) @ M_hl_in_ldr_v2
    k_mid_up = idx_at(0.5 * (t_pouch + t_align))
    H_mid_up = loader_mat_at(k_mid_up, 5.2, np.array([+5.0, +3.5, -6.5])) @ M_hl_in_ldr_v2
    k_mid_dn = idx_at(0.5 * (t_ej + t_pouch))
    H_mid_dn = slerp_mat(H_cod_l[k_ej], H_pouch, 0.50)
    H_mid_dn[:3, 3] += np.array([+4.5, +2.0, -1.5])

    tA = np.array([t_ej, t[k_mid_dn], t_pouch, t[k_mid_up], t_align])
    pA = np.stack([pos(H_cod_l[k_ej]), pos(H_mid_dn), pos(H_pouch), pos(H_mid_up), pos(H_align)], axis=0)
    RA = [rot(H_cod_l[k_ej]), rot(H_mid_dn), rot(H_pouch), rot(H_mid_up), rot(H_align)]
    step_v = max(1, round(hz_val / 30.0))
    v_cod_ej = np.clip((pos(H_cod_l[k_ej]) - pos(H_cod_l[max(0, k_ej - step_v)])) / (step_v / hz_val), -45.0, 45.0)
    v_align_in = (pos(H_seat) - pos(H_align)) / max(t_seat - t_align, 0.15) * 0.55
    vA = np.zeros_like(pA)
    vA[0] = v_cod_ej
    vA[1] = (pA[2] - pA[0]) / (tA[2] - tA[0]) * 0.85
    vA[2] = np.array([+2.0, -2.0, +4.0])
    vA[3] = (pA[4] - pA[2]) / (tA[4] - tA[2]) * 0.85
    vA[4] = v_align_in
    splineA_pos = CubicHermiteSpline(tA, pA, vA, axis=0)

    H_hold = loader_mat_at(k_hold, 0.0, roll_deg=+10.0) @ M_hl_in_ldr_v2
    H_clr = loader_mat_at(k_clr, 5.2, np.array([+2.0, +1.0, -1.5]), roll_deg=+5.0) @ M_hl_in_ldr_v2
    H_trough = slerp_mat(H_clr, anchor[i_hl], 0.30)
    H_trough[:3, 3] = pos(H_hold) + np.array([+10.5, +6.5, -19.5])
    k_prep = idx_at(t_close_lock + 0.18 * s_c)
    H_idle_reg = g[k_regrip] @ anchor[i_hl]
    H_prep = slerp_mat(H_trough, H_idle_reg, 0.58)
    H_prep[:3, 3] = pos(anchor[i_hl]) + np.array([+7.0, +3.8, -5.5])

    tB = np.array([t_hold, t_clr, t_trough, t[k_prep], t_regrip])
    pB = np.stack([pos(H_hold), pos(H_clr), pos(H_trough), pos(H_prep), pos(H_idle_reg)], axis=0)
    RB = [rot(H_hold), rot(H_clr), rot(H_trough), rot(H_prep), rot(H_idle_reg)]
    vB = np.zeros_like(pB)
    vB[0] = np.zeros(3)
    vB[1] = (pB[2] - pB[0]) / (tB[2] - tB[0]) * 0.90
    vB[2] = np.array([-2.0, -1.5, +2.0])
    vB[3] = (pB[4] - pB[2]) / (tB[4] - tB[2]) * 0.85
    vB[4] = np.zeros(3)
    splineB_pos = CubicHermiteSpline(tB, pB, vB, axis=0)

    mA = (t >= t_ej) & (t <= t_align)
    mB = (t >= t_hold) & (t <= t_regrip)
    rotA_all = np.zeros((T, 3, 3), dtype='d')
    rotB_all = np.zeros((T, 3, 3), dtype='d')
    if mA.any():
        rotA_all[mA] = eval_continuous_rot_spline(tA, RA, t[mA])
    if mB.any():
        rotB_all[mB] = eval_continuous_rot_spline(tB, RB, t[mB])

    b01_in_scyl = pos(inv(b[:, idsrc['j_cylinder']]) @ b[:, idsrc['j_b_01']])
    b01_0 = pos(inv(src0[idsrc['j_cylinder']]) @ src0[idsrc['j_b_01']])
    ej_back = np.maximum(0.0, -(b01_in_scyl[:, 0] - b01_0[0]))

    bone_scales = np.ones((T, len(ns)), dtype='d')
    bone_scales[:, i_ldr] = 0.0001
    left_ext_w = np.zeros(T, dtype='d')

    for k in range(T):
        tk = t[k]
        H_idle_k = g[k] @ anchor[i_hl]
        left_ext_w[k] = float(quintic01((tk - t_ej) / 0.35) * (1.0 - quintic01((tk - t_trough) / 0.36)))

        ldr_vis = False
        carry_rounds = False
        rounds_seated = False
        M_ldr_k = loader_mat_at(k, 0.0)

        if tk < t_ej:
            H_l = H_cod_l[k]
            F_l = F_cod_l[k]
        elif tk < t_align:
            H_l = mat(rotA_all[k], splineA_pos(tk))
            if tk < t_pouch - 0.14:
                F_l = blend_finger_locals(F_cod_l[k], F_relaxed, quintic01((tk - t_ej) / max(0.05, t_pouch - 0.14 - t_ej)))
            elif tk < t_ldr_vis:
                F_l = blend_finger_locals(F_relaxed, F_loader_v2, quintic01((tk - (t_pouch - 0.14)) / max(0.05, t_ldr_vis - (t_pouch - 0.14))))
            else:
                F_l = F_loader_v2
                ldr_vis = True
                carry_rounds = True
                M_ldr_k = H_l @ M_ldr_in_hl_v2
        elif tk < t_seat:
            u = quintic01((tk - t_align) / (t_seat - t_align))
            z_b = 3.2 * (1.0 - u)
            M_ldr_k = loader_mat_at(k, z_b)
            H_l = M_ldr_k @ M_hl_in_ldr_v2
            F_l = F_loader_v2
            ldr_vis = True
            carry_rounds = True
        elif tk < t_hold:
            u = quintic01((tk - t_seat) / (t_hold - t_seat))
            M_ldr_k = loader_mat_at(k, 0.0, roll_deg=+10.0 * u)
            H_l = M_ldr_k @ M_hl_in_ldr_v2
            F_l = F_loader_v2
            ldr_vis = True
            rounds_seated = True
        elif tk < t_regrip:
            H_l = mat(rotB_all[k], splineB_pos(tk))
            rounds_seated = True
            if tk <= t_ldr_out:
                M_ldr_k = H_l @ M_ldr_in_hl_v2
                ldr_vis = True
                F_l = F_loader_v2
            elif tk < t_trough + 0.12:
                F_l = blend_finger_locals(F_loader_v2, F_relaxed, quintic01((tk - t_ldr_out) / max(0.05, t_trough + 0.12 - t_ldr_out)))
            else:
                F_l = blend_finger_locals(F_relaxed, F_idle, quintic01((tk - (t_trough + 0.12)) / max(0.05, t_regrip - (t_trough + 0.12))))
        else:
            H_l = H_idle_k
            F_l = F_idle
            rounds_seated = True

        p[k, i_hl] = H_l
        apply_l_fingers_world(p[k], F_l)

        if ldr_vis:
            p[k, i_ldr] = M_ldr_k
            bone_scales[k, i_ldr] = 1.0
        else:
            bone_scales[k, i_ldr] = 0.0001

        # UE5 CONTRACT: Keep WPN_Case_0..5 AND WPN_Round_0..5 at scale 1.0 on [0.00..0.77s] and [1.36..3.67s]!
        # Runtime FDW715CartridgePose hides spent bullets (I >= LiveRounds) and empty chambers (I >= Cartridges)
        # so tactical partial reloads show live rounds before eject, and URevolverCaseSubsystem spawns physical
        # shells from WPN_Case_k sockets right at t = 0.77s!
        for k_c in range(6):
            c_i, r_i = cases[k_c], rounds[k_c]
            if tk <= cfg['t_eject_snd'] + 0.005:
                slide = min(float(ej_back[k]), 3.5)
                p[k, c_i, :3, 3] += z_cyl_w[k] * slide
                bone_scales[k, c_i] = 1.0
                bone_scales[k, r_i] = 1.0
            elif tk < t_ej:
                slide = min(float(ej_back[k]), 15.0)
                p[k, c_i, :3, 3] += z_cyl_w[k] * slide
                bone_scales[k, c_i] = 0.0001
                bone_scales[k, r_i] = 0.0001
            elif carry_rounds:
                p[k, c_i] = M_ldr_k @ case_in_loader[k_c]
                bone_scales[k, c_i] = 1.0
                bone_scales[k, r_i] = 1.0
            elif rounds_seated:
                bone_scales[k, c_i] = 1.0
                bone_scales[k, r_i] = 1.0
            else:
                bone_scales[k, c_i] = 0.0001
                bone_scales[k, r_i] = 0.0001
            p[k, r_i] = p[k, c_i] @ round_in_case0[k_c]

    solve_right_arm_whip_clean(p, anchor=orig)
    wb_l, tw_l, str_l = solve_left_arm_straight_ergo(p, left_ext_w, hz_val, anchor=orig)

    m_ins = (t >= t_align) & (t <= t_hold)
    m_whip = (t >= t_close_begin) & (t <= t_close_end)
    min_hand_sep = float(np.linalg.norm(pos(p[m_whip, i_hl]) - pos(p[m_whip, i_hr]), axis=-1).min())
    seam0 = float(np.linalg.norm(pos(p[0]) - pos(orig), axis=-1).max())
    seam1 = float(np.linalg.norm(pos(p[-1]) - pos(orig), axis=-1).max())
    cyl_open_rel = pos(inv(p[idx_at(0.55), wp]) @ p[idx_at(0.55), i_cyl])
    print(
        f'SPEED_COD_180HZ: T={T} ({dur:.4f}s) | '
        f'INSERT(wbend={wb_l[m_ins].max():.1f}deg, twist={tw_l[m_ins].min():+.1f}..{tw_l[m_ins].max():+.1f}deg, stretch={str_l[m_ins].max():.2f}) | '
        f'WHIP(sep={min_hand_sep:.1f}cm) | cyl_open_rel_X={cyl_open_rel[0]:+.2f}cm | seam=({seam0:.4f},{seam1:.4f})cm',
        flush=True,
    )
    if cyl_open_rel[0] < 2.0:
        raise RuntimeError(f'Cylinder did not swing LEFT! cyl_open_rel={cyl_open_rel}')

    l = inv(bind) @ rel(p)
    q = quat(rot(l))
    if len(q) > 1:
        q[1:] *= np.cumprod(np.where((q[1:] * q[:-1]).sum(2) < 0, -1., 1.), axis=0)[:, :, None]
    sc = np.broadcast_to(bone_scales[:, :, None], (T, len(ns), 3)).copy()
    c = np.concatenate([pos(l) * 0.01, q[:, :, [3, 0, 1, 2]], sc], 2)
    weights = np.broadcast_to(idle_weights_ref, (T, len(idle_weights_ref))).copy()
    np.savez_compressed(act_r2 / 'speed_cod.npz', channels=c.astype('f'), weights=weights.astype('f'), fps=hz_val, duration=dur)
    return weights


def rebuild_fixed_left_swing_clips():
    """Re-author ONLY draw_first & inspect with fixed +77.6 deg LEFT crane swing via author_full.py!"""
    import importlib.util
    spec = importlib.util.spec_from_file_location('author_full_mod', str(parent / 'author_full.py'))
    # Note: importing author_full runs its top-level loop across all 24 clips, which takes ~15s and refreshes
    # Work/DW715_BasiliskFull_20261221/Actions/{draw_first,inspect}.npz cleanly! Let's run it selectively OR run cleanly.
    # Actually let's run author_full.py as a clean subprocess so none of its globals collide, then copy ONLY draw_first & inspect!
    import subprocess
    res = subprocess.run([sys.executable, str(parent / 'author_full.py')], check=True)
    assert res.returncode == 0
    weights_out = {}
    for key in ('draw_first', 'inspect'):
        src_npz = job / 'Actions' / f'{key}.npz'
        dst_npz = act_r2 / f'{key}.npz'
        d = np.load(src_npz)
        np.savez_compressed(dst_npz, **{k: d[k] for k in d.files})
        weights_out[key] = d['weights']
        # Verify cylinder swung LEFT (+X in WPN_root local frame) at peak open frame!
        c = d['channels']
        # Reconstruct WPN_Crane local quaternion delta to confirm positive +Y swing (left!)
        q_crn = c[:, i_crn, 3:7]  # wxyz
        # Convert wxyz -> xyzw for scipy
        ang = R.from_quat(q_crn[:, [1, 2, 3, 0]]).as_rotvec()
        peak_i = int(np.argmax(np.linalg.norm(ang, axis=1)))
        print(f'FIXED_CLIP {key:12s}: T={len(c)} ({(len(c)-1)/float(FREQ):.4f}s) | peak_crane_rotvec_deg={np.degrees(ang[peak_i]).round(2)} @ f={peak_i}', flush=True)
    return weights_out


def extract_clean_speed_cod_audio():
    """Extract 7 clean 48 kHz / 24-bit stereo per-cue WAVs for A_DW715_speed_cod from GMA 3529260905."""
    SR = 48000

    def open_arc(p_path):
        with p_path.open('rb') as f:
            _, files, start = index(f)
        def data(name):
            off, sz, _ = files[name.lower()]
            with p_path.open('rb') as s_f:
                s_f.seek(start + off)
                return s_f.read(sz)
        return data, files

    aliases = {}
    for path, primary in [
        (gma_pistols, ['lua/weapons/mg_base/modules/sounds/weapon_iw9_pi_swhiskey_plr.all.lua']),
        (gma_base, ['lua/weapons/mg_base/modules/sounds/mw_sounds_foley.lua']),
    ]:
        get, entries = open_arc(path)
        for mod in primary + [k for k in sorted(entries) if k.startswith('lua/weapons/mg_base/modules/sounds/') and k.endswith('.lua') and k not in primary]:
            if mod.lower() not in entries:
                continue
            text = script(get(mod))
            for row in re.split(r'\bsound\.Add\s*\(', text)[1:]:
                n = re.search(r'\bname\s*=\s*"([^"]+)"', row)
                if not n or n[1].lower() in aliases:
                    continue
                vars_ = re.findall(r'"([^"]+\.(?:ogg|wav|mp3))"', row, re.I)
                gain = re.search(r'\bvolume\s*=\s*([\d.]+)', row)
                aliases[n[1].lower()] = (vars_, float(gain[1]) if gain else 1.0, get, entries)

    def load_alias(alias):
        vars_, gain, get, entries = aliases[alias.lower()]
        avail = [v for v in vars_ if ('sound/' + v).lower() in entries]
        if not avail:
            raise RuntimeError(f'Missing sound member for {alias}')
        raw = get('sound/' + avail[0])
        y, hz = sf.read(io.BytesIO(raw), dtype='float64', always_2d=True)
        if y.shape[1] == 1:
            y = np.repeat(y, 2, axis=1)
        if hz != SR:
            d_g = math.gcd(SR, hz)
            y = resample_poly(y, SR // d_g, hz // d_g, axis=0)
        return y, avail[0], hashlib.sha256(raw).hexdigest(), gain

    # 7 per-cue WAVs locked to A_DW715_speed_cod source timestamps!
    # Eject mixes mechanical bulletout + 67ms delayed rattle (pure extractor/chamber mechanical sound;
    # ground shell impacts are owned separately by URevolverCaseSubsystem!).
    cue_specs = [
        ('Raise',     0.0000, [('p26_pi_swhiskey_reload_5_raise', 0.0, 0.85)]),
        ('Open',      0.3000, [('p26_pi_swhiskey_reload_5_cylinderopen', 0.0, 0.92), ('Viewmodel.Medium', 0.0667, 0.25)]),
        ('Eject',     0.7667, [('p26_pi_swhiskey_reload_5_bulletout', 0.0, 0.90), ('p26_pi_swhiskey_reload_5_rattle', 0.0667, 0.65)]),
        ('LoadAlign', 1.8333, [('p26_pi_swhiskey_reload_5_bulletload_01', 0.0, 0.92), ('Viewmodel.Small', 0.0667, 0.24)]),
        ('LoadSeat',  2.1667, [('p26_pi_swhiskey_reload_5_bulletload_02', 0.0, 0.95), ('Viewmodel.Medium', 0.1000, 0.26)]),
        ('Withdraw',  2.5667, [('p26_pi_swhiskey_reload_5_end', 0.0, 0.88), ('Viewmodel.Small', 0.0667, 0.24)]),
        ('Close',     2.8667, [('p26_pi_swhiskey_reload_5_cylinderclose', 0.0, 0.96), ('Viewmodel.Medium', 0.0333, 0.30)]),
    ]

    manifest = {}
    for cue_name, contact_s, layers in cue_specs:
        loaded = []
        max_len = 0
        for al, delay_s, w_gain in layers:
            y, member, sha, g_lua = load_alias(al)
            st = round(delay_s * SR)
            max_len = max(max_len, st + len(y))
            loaded.append((st, y, w_gain * g_lua, al, member, sha))
        buf = np.zeros((max_len, 2), dtype='float64')
        src_list = []
        for st, y, g_tot, al, member, sha in loaded:
            buf[st:st + len(y)] += y * g_tot
            src_list.append(dict(alias=al, member=member, sha256=sha, delay_s=delay_s, gain=round(g_tot, 4)))
        n_in = min(32, len(buf) // 4)
        if n_in > 0:
            buf[:n_in] *= np.linspace(0.0, 1.0, n_in)[:, None]
        n_out = min(480, len(buf) // 4)
        if n_out > 0:
            buf[-n_out:] *= np.linspace(1.0, 0.0, n_out)[:, None]
        pk = float(np.abs(buf).max())
        norm_g = min(1.0, 0.86 / max(1e-5, pk))
        buf *= norm_g
        out_wav = aud_r2 / f'S_DW715_SpeedCOD_{cue_name}.wav'
        sf.write(out_wav, buf, SR, subtype='PCM_24')
        dur_s = len(buf) / float(SR)
        manifest[cue_name] = dict(
            file=out_wav.name,
            contact_s=contact_s,
            duration_s=round(dur_s, 4),
            norm_gain=round(norm_g, 4),
            sha256=hashlib.sha256(out_wav.read_bytes()).hexdigest(),
            layers=src_list,
        )
        print(f'WAV S_DW715_SpeedCOD_{cue_name:10s}: contact={contact_s:6.4f}s dur={dur_s:.3f}s peak={pk:.3f}', flush=True)

    (aud_r2 / 'source.json').write_text(json.dumps(dict(workshop=3529260905, cues=manifest), indent=2), encoding='utf8')


def main():
    w_speed = build_speed_cod_180hz()
    w_fixed = rebuild_fixed_left_swing_clips()
    extract_clean_speed_cod_audio()

    # Write curves.json for UE GameR2 stage import (all 3 updated/new animations!)
    curves_data = dict(
        fps=float(FREQ),
        names=contact_names,
        clips={
            'A_DW715_speed_cod': dict(
                source_npz='speed_cod.npz',
                target_folder='/Game/Weapons/DanWesson715/BasiliskFullR1/Animations',
                weights=w_speed.tolist(),
            ),
            'A_DW715_inspect': dict(
                source_npz='inspect.npz',
                target_folder='/Game/Weapons/DanWesson715/BasiliskFullR1/Animations',
                weights=w_fixed['inspect'].tolist(),
            ),
            'A_DW715_draw_first': dict(
                source_npz='draw_first.npz',
                target_folder='/Game/Weapons/DanWesson715/BasiliskR2/Animations',
                weights=w_fixed['draw_first'].tolist(),
            ),
        },
    )
    (work_r2 / 'curves.json').write_text(json.dumps(curves_data), encoding='utf8')
    print('AUTHOR_GAME_R2_DONE', flush=True)


if __name__ == '__main__':
    main()
