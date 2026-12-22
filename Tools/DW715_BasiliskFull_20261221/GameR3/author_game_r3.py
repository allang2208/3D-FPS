"""Author production 60 Hz GameR3 V2 Fluid Single-Round Revolver Reloads (ALL 21 StartLive x Count combos)
+ 10 clean per-cue 48 kHz / 24-bit stereo WAVs for DW715 & RSh-12 single-wield!

Key production contracts:
  1. 21 clips: A_DW715_single_cod_{StartLive}_{Count} for StartLive in 0..5, Count in 1..(6-StartLive),
     60 Hz exact, shared SK_DW715_Manny skeleton, 0.0000 cm start/end seam vs A_DW715_idle!
  2. Physical Spent Shell Drop Handoff (`URevolverCaseSubsystem::ReleaseSingle`):
     - Empty (StartLive==0): all 6 spent casings slide cleanly 0.0 -> +3.6 cm straight out of the
       vertical tilted-up cylinder on [0.68..0.80s] (scale=1.0 at t=0.80s inclusive -> ReleaseTime=0.80s!),
       pouring straight downward (Z_up ~ -0.99) under gravity & clinking on the floor; scale -> 0.0001 after 0.80s!
     - Partial (StartLive>0): tactical +42 deg muzzle-up gravity-dump tilt peaking at t=0.68s so ONLY
       spent casings (ch >= StartLive) slide cleanly 0.0 -> +3.4 cm out & tumble downward clear of camera
       at ReleaseTime=0.68s (NEVER shooting into camera lens!), while retained live rounds (ch < StartLive)
       stay flush & gleaming throughout!
  3. 10 clean 48 kHz stereo per-cue mechanical Foley WAVs (reusing SpeedCOD Raise/Open/Eject/Close for empty,
     adding Partial Raise/Open/Eject, 4x BulletIn variations, 2x Ratchet clicks, and CloseEnd whip pre-roll;
     ground casing clatter is owned exclusively by URevolverCaseSubsystem's 11-surface physics!).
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

work_r3 = project / 'Work' / parent.name / here.name
act_r3 = work_r3 / 'Actions'
act_r3.mkdir(exist_ok=True, parents=True)

art_r3 = production / 'SourceAssets' / 'Weapons' / parent.name / here.name
aud_r3 = art_r3 / 'Audio'
aud_r3.mkdir(exist_ok=True, parents=True)

cmp_dir = job / 'ReloadCompare'
nat_dir = cmp_dir / 'native'
ref_dir = cmp_dir / 'HybridRef'

meta = json.loads((cmp_dir / 'reloads.json').read_text(encoding='utf8'))
sp_ref = np.load(ref_dir / 'approved_speed_0.npz')['m']
pinch_d = np.load(ref_dir / 'round_pinch_v1.npz')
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

l_fingers = pinch_d['l_finger_ids'].tolist()
r_hand_digits = [j for j, n in enumerate(ns) if n.endswith('_r') and n.startswith(digits + ('hand',))]

DIGIT_ORDER = ('thumb', 'index', 'middle', 'ring', 'pinky')
finger_digit_idx = {}
for j in l_fingers:
    nm = ns[j]
    for di, dname in enumerate(DIGIT_ORDER):
        if nm.startswith(dname):
            finger_digit_idx[j] = di
            break

F_pinch = {int(j): pinch_d['f_pinch'][idx].copy() for idx, j in enumerate(l_fingers)}
F_seat = {int(j): pinch_d['f_seat'][idx].copy() for idx, j in enumerate(l_fingers)}
M_hl_pinch = pinch_d['M_hl_in_case_pinch'].copy()
M_case_in_hl = pinch_d['M_case_in_hl_pinch'].copy()
M_hl_seat = pinch_d['M_hl_in_case_seat'].copy()
M_wp_single_ref = pinch_d['M_wp_single_ref'].copy()
GATE_SPIN_CH0_DEG = float(pinch_d['gate_spin_ch0_deg'])

case_in_cyl0 = [inv(orig[i_cyl]) @ orig[c_i] for c_i in cases]
round_in_case0 = [inv(orig[cases[k]]) @ orig[rounds[k]] for k in range(6)]
hand_fwd_hl = unit(pos(inv(rest[i_hl]) @ rest[I('middle_01_l')]))


def extract_finger_locals(pose_frame):
    return {j: inv(pose_frame[J[j]]) @ pose_frame[j] for j in l_fingers}


F_idle = extract_finger_locals(orig)
F_bind = {j: inv(rest[J[j]]) @ rest[j] for j in l_fingers}
F_relaxed = extract_finger_locals(sp_ref[28])


def build_anat_pose(thumb_e, idx_e, mid_z, ring_z, pinky_z):
    F_out = {j: m.copy() for j, m in F_bind.items()}
    def rj(bn, eul_deg):
        j = I(bn)
        F_out[j][:3, :3] = F_out[j][:3, :3] @ R.from_euler('XYZ', eul_deg, degrees=True).as_matrix()
    rj('thumb_01_l',  thumb_e[0])
    rj('thumb_02_l',  [0.0, thumb_e[1][0], thumb_e[1][1]])
    rj('thumb_03_l',  [0.0, 0.0, thumb_e[2]])
    rj('index_01_l',  [0.0, idx_e[0], idx_e[1]])
    rj('index_02_l',  [0.0, 0.0, idx_e[2]])
    rj('index_03_l',  [0.0, 0.0, idx_e[3]])
    rj('middle_01_l', [0.0, -3.0, mid_z[0]])
    rj('middle_02_l', [0.0, 0.0, mid_z[1]])
    rj('middle_03_l', [0.0, 0.0, mid_z[2]])
    rj('ring_01_l',   [0.0, -4.0, ring_z[0]])
    rj('ring_02_l',   [0.0, 0.0, ring_z[1]])
    rj('ring_03_l',   [0.0, 0.0, ring_z[2]])
    rj('pinky_01_l',  [0.0, -5.0, pinky_z[0]])
    rj('pinky_02_l',  [0.0, 0.0, pinky_z[1]])
    rj('pinky_03_l',  [0.0, 0.0, pinky_z[2]])
    return F_out


F_open_reach = build_anat_pose(
    thumb_e=([-10.0, -8.0, +4.0], [-4.0, +6.0], +8.0),
    idx_e=(-4.0, +16.0, +22.0, +14.0),
    mid_z=(+22.0, +28.0, +18.0),
    ring_z=(+28.0, +34.0, +22.0),
    pinky_z=(+32.0, +38.0, +24.0),
)

F_thumb_cock = {j: m.copy() for j, m in F_seat.items()}
F_thumb_cock[I('thumb_02_l')][:3, :3] = F_thumb_cock[I('thumb_02_l')][:3, :3] @ R.from_euler('XYZ', [0.0, -2.0, -4.5], degrees=True).as_matrix()
F_thumb_cock[I('thumb_03_l')][:3, :3] = F_thumb_cock[I('thumb_03_l')][:3, :3] @ R.from_euler('XYZ', [0.0, 0.0, -4.0], degrees=True).as_matrix()
F_thumb_cock[I('index_01_l')][:3, :3] = F_thumb_cock[I('index_01_l')][:3, :3] @ R.from_euler('XYZ', [0.0, 0.0, -10.0], degrees=True).as_matrix()
F_thumb_cock[I('index_02_l')][:3, :3] = F_thumb_cock[I('index_02_l')][:3, :3] @ R.from_euler('XYZ', [0.0, 0.0, -9.0], degrees=True).as_matrix()

V5_WHIP_CLOSING = {
    'bank':  [(0.00, 0.0), (0.09, +22.0), (0.20, -82.0), (0.29, -30.0), (0.44, +3.5), (0.58, 0.0)],
    'yaw':   [(0.00, 0.0), (0.09, +10.0), (0.20, -37.0), (0.30, -11.0), (0.45, +1.5), (0.58, 0.0)],
    'pitch': [(0.00, 0.0), (0.09,  +9.0), (0.20, -19.0), (0.30,  -5.0), (0.45, +1.2), (0.58, 0.0)],
    'x':     [(0.00, 0.0), (0.09,  +2.2), (0.20,  -9.2), (0.30,  -2.4), (0.45, +0.4), (0.58, 0.0)],
    'y':     [(0.00, 0.0), (0.09,  +0.9), (0.20,  -3.6), (0.30,  -0.9), (0.45, +0.2), (0.58, 0.0)],
    'z':     [(0.00, 0.0), (0.09,  +1.4), (0.20,  -3.8), (0.30,  -0.8), (0.45, +0.3), (0.58, 0.0)],
}

FPS_PROD = 60
SR = 48000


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


def blend_fingers_cascaded(FA, FB, t_cur, t_a, t_b, stagger_s=0.018, reverse=False):
    span = max(0.025, t_b - t_a)
    out = {}
    for j in l_fingers:
        di = finger_digit_idx[j]
        rank = (4 - di) if reverse else di
        delay = rank * stagger_s
        u_d = quintic01((t_cur - (t_a + delay)) / max(0.025, span - 0.5 * delay))
        out[j] = slerp_mat(FA[j], FB[j], u_d)
    return out


def add_carry_finger_life(F_loc, sway_deg):
    if abs(sway_deg) < 1e-3:
        return F_loc
    out = {j: m.copy() for j, m in F_loc.items()}
    for di, dname in [(2, 'middle'), (3, 'ring'), (4, 'pinky')]:
        phase_m = 1.0 + 0.18 * (di - 2)
        for seg, w_s in [('01', 0.65), ('02', 1.0), ('03', 0.85)]:
            j = I(f'{dname}_{seg}_l')
            ang = sway_deg * phase_m * w_s
            out[j][:3, :3] = out[j][:3, :3] @ R.from_euler('XYZ', [0.0, 0.0, ang], degrees=True).as_matrix()
    return out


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


def rot_hand_local(M_hl, pitch_deg=0.0, roll_deg=0.0, yaw_deg=0.0):
    dR = R.from_euler('XYZ', [pitch_deg, roll_deg, yaw_deg], degrees=True).as_matrix()
    out = M_hl.copy()
    out[:3, :3] = out[:3, :3] @ dR
    return out


def solve_left_arm_fluid_ergo(p, left_ext_w, anchor=orig):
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
    dw_lag = blur(dw, 2.2, axis=0, mode='nearest')
    sh_base = sh0[None, :] + np.clip(dw_lag * np.array([0.16, 0.15, 0.14]), [-2.5, -4.5, -3.2], [4.5, 2.8, 2.8])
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

    v_w = np.gradient(wrist, 1.0 / FPS_PROD, axis=0)
    v_w_sm = blur(v_w, 2.0, axis=0, mode='nearest')

    mids = np.empty((T, 3), dtype='d')
    for k in range(T):
        c_pt = start[k] + along[k] * ray[k]
        pole_tr = unit(between(orig_axis, ray[k]) @ ref_pole)
        nat_dir = rot(hand[k]) @ hand_fwd_hl
        el_straight = wrist[k] - nat_dir * d
        el_lag_shift = np.clip(-v_w_sm[k] * 0.035, -2.2, 2.2) * left_ext_w[k]
        el_want = el_straight + np.array([+2.2 * left_ext_w[k], +0.8 * left_ext_w[k], -5.0 * left_ext_w[k]]) + el_lag_shift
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

    mids_sm = blur(mids, 2.0, axis=0, mode='nearest')
    end_w = smooth01(np.arange(T) / 5.0) * smooth01((T - 1 - np.arange(T)) / 5.0)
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


# Exact shared single-source-of-truth human cadence table (MUST MATCH DanWesson715WeaponAssets.h!)
ROUND_CADENCE = {
    1: [0.72],
    2: [0.74, 0.69],
    3: [0.74, 0.66, 0.70],
    4: [0.75, 0.67, 0.65, 0.71],
    5: [0.76, 0.67, 0.64, 0.67, 0.71],
    6: [0.76, 0.67, 0.64, 0.66, 0.69, 0.72],
}

cod_tracks = {}
for ckey in ('reload_5', 'reload_2'):
    info = meta['sequences'][ckey]
    d_n = np.load(str(nat_dir / f'{ckey}.npz'))
    cod_tracks[ckey] = (Clip(d_n['p'].astype('d'), d_n['q'].astype('d'), float(info['fps'])), info)


def author_single_cod_clip(start_live, load_count):
    out_name = f'A_DW715_single_cod_{start_live}_{load_count}'
    b_empty = (start_live == 0)
    cod_clip, _ = cod_tracks['reload_5' if b_empty else 'reload_2']

    T_OPEN = 0.30 if b_empty else 0.20
    T_EJECT = 0.77 if b_empty else 0.62
    # Exact physical shell release handoff (when spent casings are emerged +3.5 cm clear of rear cylinder face!)
    T_RELEASE = 0.80 if b_empty else 0.68
    T_SLIDE_BEGIN = 0.68 if b_empty else 0.54
    T_LOOP_BEGIN = 0.94 if b_empty else 0.78

    round_durs = ROUND_CADENCE[load_count]
    r_sched = []
    cur_t = T_LOOP_BEGIN
    for r_i, d_r in enumerate(round_durs):
        t0 = cur_t
        t_peel = t0 + 0.10 * d_r
        t_pouch = t0 + 0.31 * d_r
        t_vis = t_pouch + 0.025
        t_mid_up = t0 + 0.49 * d_r
        t_entry = t0 + 0.61 * d_r
        t_cock = t0 + 0.74 * d_r
        t_seat = t0 + 0.85 * d_r
        t_rebound = t0 + 0.91 * d_r
        r_sched.append(dict(
            r_i=r_i, ch=start_live + r_i, dur=d_r,
            t0=t0, t_peel=t_peel, t_pouch=t_pouch, t_vis=t_vis,
            t_mid_up=t_mid_up, t_entry=t_entry, t_cock=t_cock,
            t_seat=t_seat, t_rebound=t_rebound, t_end=t0 + d_r,
        ))
        cur_t += d_r

    t_loop_end = cur_t
    t_close_begin = t_loop_end + 0.04
    t_close_lock = t_close_begin + 0.21
    t_regrip = t_close_begin + 0.68
    dur = t_close_begin + 0.84

    n_frames = round(dur * FPS_PROD) + 1
    t = np.arange(n_frames) / float(FPS_PROD)
    T = len(t)
    t_cod_q = np.minimum(t, T_LOOP_BEGIN + 0.45)
    b = eye(cod_clip.sample(t_cod_q))

    anchor = orig
    tr = mat(p=pos(anchor[wp]) - pos(src0[body]))
    b_tr = tr @ b.copy()
    env_lift = quintic01((t - 0.08) / 0.25) * (1.0 - quintic01((t - (dur - 0.36)) / 0.28))
    b_tr[:, :, 2, 3] += (1.5 * env_lift)[:, None]
    g_raw = b_tr[:, body] @ inv(tr @ src0[body])
    M_wp_raw = g_raw @ anchor[wp]

    ratchet_times = [r_sched[i]['t_rebound'] + 0.02 for i in range(load_count - 1)]

    w_in_load = quintic01((t - (T_LOOP_BEGIN - 0.12)) / 0.34)
    w_out_load = 1.0 - quintic01((t - t_close_begin) / 0.48)
    w_use_whip_base = quintic01((t - (t_close_begin - 0.12)) / 0.20)

    q_c = t - t_close_begin
    amp = 1.04
    whip_bank = sample_monotone_curve(V5_WHIP_CLOSING['bank'], q_c) * amp
    whip_yaw = sample_monotone_curve(V5_WHIP_CLOSING['yaw'], q_c) * amp
    whip_pitch = sample_monotone_curve(V5_WHIP_CLOSING['pitch'], q_c) * amp
    whip_x = sample_monotone_curve(V5_WHIP_CLOSING['x'], q_c) * amp
    whip_y = sample_monotone_curve(V5_WHIP_CLOSING['y'], q_c) * amp
    whip_z = sample_monotone_curve(V5_WHIP_CLOSING['z'], q_c) * amp

    # Partial reload tactical gravity-dump tilt around t=0.68s:
    # Tilts muzzle +44 deg UP & +14 deg bank so loose spent shells pour cleanly DOWNWARD-LEFT out of the open cylinder
    # (ZERO shells launching backward toward the 1P camera lens!)
    partial_dump_bell = np.zeros(T, dtype='d')
    if not b_empty:
        partial_dump_bell = quintic01((t - 0.36) / 0.20) * (1.0 - quintic01((t - 0.69) / 0.22))

    seat_pitch = np.zeros(T, dtype='d')
    seat_roll = np.zeros(T, dtype='d')
    seat_yaw = np.zeros(T, dtype='d')
    seat_x = np.zeros(T, dtype='d')
    seat_y = np.zeros(T, dtype='d')
    seat_z = np.zeros(T, dtype='d')
    for idx_r, rs in enumerate(r_sched):
        ts = rs['t_seat']
        ta = rs['t_entry']
        is_last = (idx_r == load_count - 1)
        var = ([1.00, 0.92, 1.06, 0.96, 1.04, 1.18][idx_r % 6]) * (1.14 if is_last else 1.0)
        wel_bell = np.exp(-((t - (ta - 0.04)) / 0.13) ** 2)
        seat_pitch += +2.4 * var * wel_bell + damped_impulse(t, ts, -5.2 * var, 7.6, 15.5)
        seat_roll  += +3.4 * var * wel_bell + damped_impulse(t, ts, -3.6 * var, 7.0, 14.8)
        seat_yaw   += +1.2 * var * wel_bell + damped_impulse(t, ts, -1.4 * var, 7.2, 16.0)
        seat_x     += +0.35 * var * wel_bell
        seat_y     += +0.18 * var * wel_bell + damped_impulse(t, ts, -0.68 * var, 7.5, 15.5)
        seat_z     += +0.36 * var * wel_bell + damped_impulse(t, ts, -0.48 * var, 7.4, 15.5)

    for tr_k in ratchet_times:
        seat_roll += damped_impulse(t, tr_k, +2.0, 14.0, 25.0)
        seat_pitch += damped_impulse(t, tr_k, +0.9, 13.0, 24.0)

    mid_env = quintic01((t - T_LOOP_BEGIN) / 0.25) * (1.0 - quintic01((t - t_close_begin) / 0.22))
    breath_p = mid_env * (0.85 * np.sin(2 * math.pi * 0.83 * t + 0.5) + 0.35 * np.sin(2 * math.pi * 1.47 * t + 1.7))
    breath_r = mid_env * (1.10 * np.cos(2 * math.pi * 0.67 * t + 0.9) + 0.40 * np.sin(2 * math.pi * 1.53 * t + 0.3))
    breath_z = mid_env * (0.24 * np.sin(2 * math.pi * 0.91 * t + 1.1))

    lock_bank = damped_impulse(t, t_close_lock, +5.2 * amp, 13.0, 20.0)
    lock_pitch = damped_impulse(t, t_close_lock, +3.4 * amp, 12.5, 20.0)
    lock_z = damped_impulse(t, t_close_lock, -0.55 * amp, 12.0, 20.0)

    g = np.empty((T, 4, 4), dtype='d')
    for k in range(T):
        w_l = float(w_in_load[k] * w_out_load[k])
        w_wb = float(w_use_whip_base[k])
        M_bg = slerp_mat(M_wp_raw[k], anchor[wp], w_wb)
        M_k = slerp_mat(M_bg, M_wp_single_ref, w_l) if w_l > 1e-5 else M_bg
        d_pit = seat_pitch[k] + breath_p[k] + whip_pitch[k] + lock_pitch[k] - 54.0 * partial_dump_bell[k]
        d_bnk = seat_roll[k] + breath_r[k] + whip_bank[k] + lock_bank[k] + 18.0 * partial_dump_bell[k]
        d_yaw = seat_yaw[k] + whip_yaw[k] - 12.0 * partial_dump_bell[k]
        if abs(d_pit) + abs(d_bnk) + abs(d_yaw) > 1e-5:
            dR = R.from_euler('XYZ', [d_pit, d_bnk, d_yaw], degrees=True).as_matrix()
            dp = np.array([
                whip_x[k] + seat_x[k] - 1.2 * partial_dump_bell[k],
                whip_y[k] + seat_y[k] + 2.0 * partial_dump_bell[k],
                whip_z[k] + seat_z[k] + breath_z[k] + lock_z[k] - 1.8 * partial_dump_bell[k],
            ])
            M_k = M_k @ mat(dR, dp)
        g[k] = M_k @ inv(anchor[wp])

    env_g = quintic01(t / 0.06) * quintic01((dur - t) / 0.14)
    g_rv = R.from_matrix(rot(g)).as_rotvec() * env_g[:, None]
    g = mat(R.from_rotvec(g_rv).as_matrix(), pos(g) * env_g[:, None])

    p = np.broadcast_to(anchor, (T, len(ns), 4, 4)).copy()
    p[:, G] = g[:, None] @ anchor[G]
    for j in r_hand_digits:
        p[:, j] = g @ anchor[j]

    # Crane left swing (+77.6 deg) + V5 120 ms centrifugal slam!
    g_w = p[:, wp]
    local = inv(g_w[:, None]) @ p
    rv_h = rotvec_in_parent(b, 'j_cylinder_hinge', 'j_gun')
    h_ang = rv_h[:, 0]
    open_cod = np.clip(h_ang / min(float(h_ang.min()), -0.2), 0.0, 1.0)
    u_slam = np.clip((q_c - 0.09) / 0.12, 0.0, 1.0)
    close_proj = 1.0 - (u_slam * u_slam * (2.2 - 1.2 * u_slam)).clip(0.0, 1.0)
    open_frac = np.where(t < t_close_begin, open_cod, np.minimum(1.0, close_proj))
    m_mid = (t >= (0.48 if b_empty else 0.36)) & (t < t_close_begin + 0.09)
    open_frac[m_mid] = 1.0
    swing = +np.deg2rad(77.6) * open_frac
    ry_m = R.from_rotvec(swing[:, None] * np.array([0., 1., 0.])).as_matrix()
    tilt = around(local[:, i_crn], ry_m)
    p[:, crane] = (g_w @ tilt)[:, None] @ local[:, crane]

    # Cylinder ratchet indexing (-60 deg per round)
    cyl_spin_deg = np.zeros(T, dtype='d')
    first_ch = start_live
    target_spin_0 = ((GATE_SPIN_CH0_DEG - first_ch * 60.0 + 180.0) % 360.0) - 180.0
    for k in range(T):
        tk = t[k]
        if tk < T_LOOP_BEGIN + 0.18:
            u0 = quintic01((tk - (T_LOOP_BEGIN - 0.14)) / 0.32)
            cyl_spin_deg[k] = target_spin_0 * u0
        elif tk < t_close_begin:
            spin = target_spin_0
            for r_i in range(1, load_count):
                t_ratch_start = r_sched[r_i - 1]['t_rebound'] + 0.01
                u_r = quintic01((tk - t_ratch_start) / 0.15)
                spin -= 60.0 * u_r
            cyl_spin_deg[k] = spin
        else:
            final_spin = target_spin_0 - 60.0 * (load_count - 1)
            rest_multiple = round(final_spin / 360.0) * 360.0
            u_ret = quintic01((tk - (t_close_begin + 0.04)) / 0.22)
            cyl_spin_deg[k] = final_spin * (1.0 - u_ret) + rest_multiple * u_ret

    cyl_w = p[:, i_cyl].copy()
    local_drum = inv(cyl_w[:, None]) @ p[:, drum]
    spin_R = R.from_rotvec(np.deg2rad(cyl_spin_deg)[:, None] * np.array([0., 0., 1.])).as_matrix()
    p[:, drum] = (cyl_w @ mat(spin_R))[:, None] @ local_drum

    # Smooth extractor push synchronized to T_SLIDE_BEGIN -> T_RELEASE!
    ext_push = smooth01((t - T_SLIDE_BEGIN) / max(0.04, T_RELEASE - T_SLIDE_BEGIN)) * (1.0 - quintic01((t - (T_RELEASE + 0.02)) / 0.12))
    z_cyl_w = rot(p[:, i_cyl])[:, :, 2]
    p[:, i_ext, :3, 3] += z_cyl_w * (2.4 * ext_push)[:, None]

    # Phase 1 COD Left Hand (0.00..T_LOOP_BEGIN)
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

    def gate_case_mat(k_f, ch_idx, z_back_cm=0.0):
        M_c = p[k_f, i_cyl] @ case_in_cyl0[ch_idx]
        ch_ang_offset = cyl_spin_deg[k_f] - GATE_SPIN_CH0_DEG
        M_c = M_c @ mat(R.from_rotvec(np.deg2rad(-ch_ang_offset) * np.array([0., 0., 1.])).as_matrix())
        M_c = M_c.copy()
        M_c[:3, 3] += rot(M_c)[:, 2] * z_back_cm
        return M_c

    def idx_at(sec):
        return int(np.clip(round(sec * FPS_PROD), 0, T - 1))

    bone_scales = np.ones((T, len(ns)), dtype='d')
    bone_scales[:, i_ldr] = 0.0001
    left_ext_w = np.zeros(T, dtype='d')

    round_splines = []
    for r_i, rs in enumerate(r_sched):
        ch = rs['ch']
        t_entry = rs['t_entry']
        t_pouch = rs['t_pouch']
        t_mid_up = rs['t_mid_up']
        k_entry = idx_at(t_entry)

        v_roll  = [ +3.2, -3.5, +4.0, -2.6, +3.6, -2.0 ][r_i % 6]
        v_pitch = [ -2.5, +2.0, -3.2, +2.5, -2.0, +1.5 ][r_i % 6]
        v_lat   = [ +1.2, -0.8, +1.5, -1.1, +0.9, -0.5 ][r_i % 6]
        v_drop  = [ -0.6, +0.9, -0.8, +0.5, -0.4, +0.3 ][r_i % 6]

        if r_i == 0:
            t_start = rs['t0']
            k_st = idx_at(t_start)
            H_start = H_cod_l[k_st].copy()
            v_start = np.clip((pos(H_cod_l[k_st]) - pos(H_cod_l[max(0, k_st - 2)])) / (2.0 / FPS_PROD), -38.0, 38.0)
            t_peel = t_start + 0.36 * (t_pouch - t_start)
            H_peel = slerp_mat(H_start, gate_case_mat(k_entry, ch, 3.2) @ M_hl_pinch, 0.25)
            H_peel = rot_hand_local(H_peel, pitch_deg=+9.0, roll_deg=-10.0, yaw_deg=+6.0)
            H_peel[:3, 3] = pos(H_start) + np.array([+5.8, +3.5, -4.2])
        else:
            prev_rs = r_sched[r_i - 1]
            t_start = prev_rs['t_rebound']
            k_st = idx_at(t_start)
            H_start = rot_hand_local(gate_case_mat(k_st, prev_rs['ch'], 0.45) @ M_hl_seat, pitch_deg=+3.0, roll_deg=-4.0)
            v_start = np.array([+24.0, +12.0, -14.0])
            t_peel = t_start + 0.34 * (t_pouch - t_start)
            H_peel = rot_hand_local(H_start, pitch_deg=+11.0, roll_deg=-14.0, yaw_deg=+8.0)
            H_peel[:3, 3] = pos(H_start) + np.array([+6.2 + 0.4 * v_lat, +4.2, -3.8])

        H_entry_exact = gate_case_mat(k_entry, ch, 3.2) @ M_hl_pinch
        H_entry = rot_hand_local(H_entry_exact, pitch_deg=-5.0 + v_pitch * 0.6, roll_deg=v_roll, yaw_deg=+3.0)
        H_entry[:3, 3] += np.array([+0.25, +0.15, +0.42])

        H_pouch = rot_hand_local(H_entry_exact, pitch_deg=-15.0, roll_deg=+22.0 + v_roll, yaw_deg=-10.0)
        H_pouch[:3, 3] = pos(H_entry_exact) + np.array([+11.2 + v_lat, +6.6, -21.5 + v_drop])

        H_mid_up = slerp_mat(H_pouch, H_entry, 0.58)
        H_mid_up = rot_hand_local(H_mid_up, pitch_deg=+11.0, roll_deg=+12.0, yaw_deg=-5.0)
        H_mid_up[:3, 3] += np.array([-2.6, -1.4, +2.0])

        H_cock_est = gate_case_mat(idx_at(rs['t_cock']), ch, 0.78) @ M_hl_pinch
        v_into_bore = (pos(H_cock_est) - pos(H_entry)) / max(rs['t_cock'] - t_entry, 0.06) * 0.72

        tk_a = np.array([t_start, t_peel, t_pouch, t_mid_up, t_entry])
        pk_a = np.stack([pos(H_start), pos(H_peel), pos(H_pouch), pos(H_mid_up), pos(H_entry)], axis=0)
        Rk_a = [rot(H_start), rot(H_peel), rot(H_pouch), rot(H_mid_up), rot(H_entry)]
        vk_a = np.zeros_like(pk_a)
        vk_a[0] = v_start
        vk_a[1] = (pk_a[2] - pk_a[0]) / max(tk_a[2] - tk_a[0], 0.05) * 0.95
        vk_a[2] = np.array([-14.0, -5.0, +4.0])
        vk_a[3] = (pk_a[4] - pk_a[2]) / max(tk_a[4] - tk_a[2], 0.05) * 0.95
        vk_a[4] = v_into_bore
        sp_pos = CubicHermiteSpline(tk_a, pk_a, vk_a, axis=0)
        round_splines.append(dict(
            t_start=t_start, t_peel=t_peel, t_pouch=t_pouch, t_mid_up=t_mid_up, t_entry=t_entry,
            tk_a=tk_a, Rk_a=Rk_a, sp_pos=sp_pos, v_roll=v_roll, v_pitch=v_pitch,
        ))

    last_rs = r_sched[-1]
    t_final_reb = last_rs['t_rebound']
    t_clr_out = t_final_reb + 0.09
    t_trough = t_close_begin + 0.16
    t_prep = t_close_lock + 0.18
    k_fh = idx_at(t_final_reb)
    k_reg = idx_at(t_regrip)
    H_fh = rot_hand_local(gate_case_mat(k_fh, last_rs['ch'], 0.45) @ M_hl_seat, pitch_deg=+3.0, roll_deg=-4.0)
    H_clr = rot_hand_local(gate_case_mat(idx_at(t_clr_out), last_rs['ch'], 4.5) @ M_hl_seat, pitch_deg=+10.0, roll_deg=-12.0)
    H_clr[:3, 3] += np.array([+3.2, +1.5, -2.5])
    H_trough = slerp_mat(H_clr, anchor[i_hl], 0.30)
    H_trough[:3, 3] = pos(H_fh) + np.array([+10.5, +6.5, -18.5])
    H_idle_reg = g[k_reg] @ anchor[i_hl]
    H_prep = slerp_mat(H_trough, H_idle_reg, 0.58)
    H_prep[:3, 3] = pos(anchor[i_hl]) + np.array([+6.8, +3.5, -5.2])

    tk_b = np.array([t_final_reb, t_clr_out, t_trough, t_prep, t_regrip])
    pk_b = np.stack([pos(H_fh), pos(H_clr), pos(H_trough), pos(H_prep), pos(H_idle_reg)], axis=0)
    Rk_b = [rot(H_fh), rot(H_clr), rot(H_trough), rot(H_prep), rot(H_idle_reg)]
    vk_b = np.zeros_like(pk_b)
    vk_b[0] = np.array([+22.0, +10.0, -14.0])
    vk_b[1] = (pk_b[2] - pk_b[0]) / (tk_b[2] - tk_b[0]) * 0.92
    vk_b[2] = np.array([-3.0, -1.5, +3.0])
    vk_b[3] = (pk_b[4] - pk_b[2]) / (tk_b[4] - tk_b[2]) * 0.85
    vk_b[4] = np.zeros(3)
    sp_end_pos = CubicHermiteSpline(tk_b, pk_b, vk_b, axis=0)

    # Exact smooth spent-casing bore extraction curve: 0.0 -> +3.6 cm (empty) / +3.4 cm (partial) right at T_RELEASE!
    # URevolverCaseSubsystem::ReleaseSingle samples WPN_Case_{ch} at T_RELEASE and takes over physics drop seamlessly!
    slide_max_cm = 3.6 if b_empty else 3.4

    for k in range(T):
        tk = t[k]
        H_idle_k = g[k] @ anchor[i_hl]
        left_ext_w[k] = float(quintic01((tk - T_LOOP_BEGIN) / 0.28) * (1.0 - quintic01((tk - t_trough) / 0.34)))

        active_ch = -1
        M_carry_cart = None

        if tk < T_LOOP_BEGIN:
            H_l = H_cod_l[k]
            F_l = F_cod_l[k]
        elif tk < t_final_reb:
            r_i = load_count - 1
            for cand in range(load_count):
                if tk < r_sched[cand]['t_rebound']:
                    r_i = cand
                    break
            rs = r_sched[r_i]
            sp = round_splines[r_i]
            ch = rs['ch']
            t_start = sp['t_start']
            t_pouch = rs['t_pouch']
            t_vis = rs['t_vis']
            t_entry = rs['t_entry']
            t_cock = rs['t_cock']
            t_seat = rs['t_seat']
            t_rebound = rs['t_rebound']

            if tk < t_entry:
                R_l = eval_continuous_rot_spline(sp['tk_a'], sp['Rk_a'], np.array([tk]))[0]
                H_l = mat(R_l, sp['sp_pos'](tk))
                if tk < t_pouch - 0.03:
                    F_prev = F_cod_l[k] if r_i == 0 else F_seat
                    F_l = blend_fingers_cascaded(F_prev, F_open_reach, tk, t_start, t_pouch - 0.03, stagger_s=0.018)
                elif tk < t_vis:
                    F_l = blend_fingers_cascaded(F_open_reach, F_pinch, tk, t_pouch - 0.03, t_vis + 0.035, stagger_s=0.015)
                else:
                    u_settle = quintic01((tk - t_vis) / 0.07)
                    F_base_k = blend_finger_locals(
                        blend_fingers_cascaded(F_open_reach, F_pinch, t_vis, t_pouch - 0.03, t_vis + 0.035, stagger_s=0.015),
                        F_pinch, u_settle,
                    )
                    u_arc = (tk - t_vis) / max(0.05, t_entry - t_vis)
                    sway_d = 4.2 * math.sin(math.pi * u_arc) * math.cos(math.pi * u_arc)
                    F_l = add_carry_finger_life(F_base_k, sway_d)
                    active_ch = ch
                    M_carry_cart = H_l @ M_case_in_hl
            elif tk < t_cock:
                u1 = (tk - t_entry) / max(0.03, t_cock - t_entry)
                u1_q = quintic01(u1)
                z_b = 3.2 * (1.0 - u1_q) + 0.78 * u1_q
                M_cart_k = gate_case_mat(k, ch, z_b)
                f_dec = (1.0 - quintic01(u1 * 1.45))
                M_hl_b1 = slerp_mat(M_hl_pinch, M_hl_seat, 0.65 * quintic01((u1 - 0.25) / 0.75))
                H_l = M_cart_k @ M_hl_b1
                H_l = rot_hand_local(
                    H_l,
                    pitch_deg=(-5.0 + sp['v_pitch'] * 0.6) * f_dec + 1.5 * math.sin(math.pi * u1),
                    roll_deg=sp['v_roll'] * f_dec,
                    yaw_deg=3.0 * f_dec,
                )
                H_l[:3, 3] += np.array([+0.25, +0.15, +0.42]) * f_dec
                u_f1 = quintic01((u1 - 0.25) / 0.75)
                F_l = blend_finger_locals(F_pinch, F_thumb_cock, u_f1)
                active_ch = ch
                M_carry_cart = M_cart_k
            elif tk < t_seat:
                u2 = (tk - t_cock) / max(0.03, t_seat - t_cock)
                u2_punch = smooth01(u2 ** 1.30)
                z_b = 0.78 * (1.0 - u2_punch)
                M_cart_k = gate_case_mat(k, ch, z_b)
                M_hl_b2 = slerp_mat(slerp_mat(M_hl_pinch, M_hl_seat, 0.65), M_hl_seat, u2_punch)
                H_l = M_cart_k @ M_hl_b2
                dip = math.sin(math.pi * u2_punch)
                H_l = rot_hand_local(H_l, pitch_deg=-2.6 * dip, roll_deg=+2.2 * dip)
                F_l = blend_finger_locals(F_thumb_cock, F_seat, u2_punch)
                active_ch = ch
                M_carry_cart = M_cart_k
            else:
                u3 = quintic01((tk - t_seat) / max(0.02, t_rebound - t_seat))
                H_l = rot_hand_local(
                    gate_case_mat(k, ch, 0.45 * u3) @ M_hl_seat,
                    pitch_deg=+3.0 * u3,
                    roll_deg=-4.0 * u3,
                )
                F_l = blend_finger_locals(F_seat, F_open_reach, 0.14 * u3)
        elif tk < t_regrip:
            R_l = eval_continuous_rot_spline(tk_b, Rk_b, np.array([tk]))[0]
            H_l = mat(R_l, sp_end_pos(tk))
            if tk < t_clr_out + 0.08:
                F_l = blend_fingers_cascaded(F_seat, F_open_reach, tk, t_final_reb, t_clr_out + 0.08, stagger_s=0.016)
            elif tk < t_trough + 0.10:
                F_l = blend_finger_locals(F_open_reach, F_relaxed, quintic01((tk - (t_clr_out + 0.08)) / max(0.05, t_trough + 0.10 - (t_clr_out + 0.08))))
            else:
                F_l = blend_fingers_cascaded(F_relaxed, F_idle, tk, t_trough + 0.10, t_regrip, stagger_s=0.015, reverse=True)
        else:
            H_l = H_idle_k
            F_l = F_idle

        p[k, i_hl] = H_l
        apply_l_fingers_world(p[k], F_l)

        # Spent casings slide cleanly out to +slide_max_cm at T_RELEASE (scale=1.0 inclusive!)
        # then vanish immediately after T_RELEASE so URevolverCaseSubsystem's physical falling shells take over with ZERO overlap!
        u_slide = smooth01((tk - T_SLIDE_BEGIN) / max(0.04, T_RELEASE - T_SLIDE_BEGIN))
        slide_cm = slide_max_cm * u_slide

        for ch_i in range(6):
            ci_b = cases[ch_i]
            ri_b = rounds[ch_i]
            if ch_i < start_live:
                # Retained live round: stays flush & gleaming throughout!
                # Note: on ammo-switch (Discard=true), StartLive is 0 so all 6 slide & drop cleanly.
                continue
            r_slot = ch_i - start_live
            if tk <= T_RELEASE + 0.004:
                # Spent shell sliding straight out of bore -> exact handoff to physical falling casing at T_RELEASE!
                bone_scales[k, ci_b] = 1.0
                bone_scales[k, ri_b] = 0.0001
                if slide_cm > 1e-4:
                    p[k, ci_b, :3, 3] += rot(p[k, ci_b])[:, 2] * slide_cm
                    p[k, ri_b] = p[k, ci_b] @ round_in_case0[ch_i]
            elif r_slot < load_count:
                rs_c = r_sched[r_slot]
                if tk < rs_c['t_vis']:
                    bone_scales[k, ci_b] = 0.0001
                    bone_scales[k, ri_b] = 0.0001
                elif tk < rs_c['t_seat']:
                    if active_ch == ch_i and M_carry_cart is not None:
                        p[k, ci_b] = M_carry_cart
                        p[k, ri_b] = M_carry_cart @ round_in_case0[ch_i]
                    else:
                        bone_scales[k, ci_b] = 0.0001
                        bone_scales[k, ri_b] = 0.0001
                else:
                    # Seated flush inside chamber!
                    pass
            else:
                bone_scales[k, ci_b] = 0.0001
                bone_scales[k, ri_b] = 0.0001

    wb, tw, st = solve_left_arm_fluid_ergo(p, left_ext_w, anchor=anchor)
    solve_right_arm_whip_clean(p, anchor=anchor)

    p[0] = anchor
    p[-1] = anchor
    bone_scales[0, i_ldr] = 0.0001
    bone_scales[-1, i_ldr] = 0.0001
    # Keep all WPN_Case/Round scales = 1.0 at f=0 and f=-1 (FDW715CartridgePose owns idle visibility!)
    bone_scales[0, cases] = 1.0
    bone_scales[0, rounds] = 1.0
    bone_scales[-1, cases] = 1.0
    bone_scales[-1, rounds] = 1.0

    # Check exact eject world direction & slide at T_RELEASE
    k_rel = idx_at(T_RELEASE)
    ej_dir_w = rot(p[k_rel, i_cyl])[:, 2]

    l_rel = inv(bind) @ rel(p)
    q_rel = quat(rot(l_rel))
    if len(q_rel) > 1:
        q_rel[1:] *= np.cumprod(np.where((q_rel[1:] * q_rel[:-1]).sum(2) < 0, -1., 1.), axis=0)[:, :, None]
    sc_rel = np.broadcast_to(bone_scales[:, :, None], (T, len(ns), 3)).copy()
    ch_arr = np.concatenate([pos(l_rel) * 0.01, q_rel[:, :, [3, 0, 1, 2]], sc_rel], 2)

    np.savez_compressed(act_r3 / f'{out_name}.npz', channels=ch_arr.astype('f'), fps=FPS_PROD, duration=dur)

    # Constant idle index weights (right finger stays off trigger cleanly during reload)
    weights = np.tile(idle_weights_ref, (T, 1))
    seam0 = float(np.linalg.norm(pos(p[0]) - pos(orig), axis=-1).max())
    seam1 = float(np.linalg.norm(pos(p[-1]) - pos(orig), axis=-1).max())
    m_arc = (t >= T_LOOP_BEGIN) & (t <= t_final_reb)
    print(
        f'CLIP {out_name:24s} dur={dur:5.2f}s ({T:3d}f) | release={T_RELEASE:.2f}s ej_dir_Z={ej_dir_w[2]:+.2f} | '
        f'arc_str={st[m_arc].max():.2f} | seam=({seam0:.4f},{seam1:.4f})cm',
        flush=True,
    )
    return out_name, weights, dict(
        start_live=start_live, load_count=load_count, dur=round(float(dur), 4),
        frames=T, t_release=T_RELEASE, ej_dir_w=[round(float(x), 3) for x in ej_dir_w],
        t_close_begin=round(float(t_close_begin), 4), t_close_lock=round(float(t_close_lock), 4),
    )


def extract_single_cod_audio():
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

    def load_alias(al, var_idx=0):
        vars_, gain, get, entries = aliases[al.lower()]
        avail = [v for v in vars_ if ('sound/' + v).lower() in entries]
        mem = avail[var_idx % len(avail)]
        raw = get('sound/' + mem)
        y, hz = sf.read(io.BytesIO(raw), dtype='float64', always_2d=True)
        if y.shape[1] == 1:
            y = np.repeat(y, 2, axis=1)
        if hz != SR:
            d_g = math.gcd(SR, hz)
            y = resample_poly(y, SR // d_g, hz // d_g, axis=0)
        return y, mem, hashlib.sha256(raw).hexdigest(), gain

    # 10 clean 48 kHz / 24-bit stereo WAVs (pure gun/chamber mechanical Foley; floor shell clinks owned by URevolverCaseSubsystem!)
    cue_specs = [
        ('RaisePartial', [('p26_pi_swhiskey_reload_2_raise', 0, 0.0, 0.86)]),
        ('OpenPartial',  [('p26_pi_swhiskey_reload_2_cylinderopen', 0, 0.0, 0.94)]),
        ('EjectPartial', [('p26_pi_swhiskey_reload_2_bulletout', 0, 0.0, 0.92)]),
        ('BulletIn_01',  [('p26_pi_swhiskey_reload_1_bulletin', 0, 0.0, 0.96)]),
        ('BulletIn_02',  [('p26_pi_swhiskey_reload_1_bulletin', 1, 0.0, 0.96)]),
        ('BulletIn_03',  [('p26_pi_swhiskey_reload_1_bulletin', 2, 0.0, 0.96)]),
        ('BulletIn_04',  [('p26_pi_swhiskey_reload_1_bulletin', 3, 0.0, 0.96)]),
        ('Ratchet_01',   [('p26_pi_swhiskey_reload_1_click', 0, 0.0, 0.72)]),
        ('Ratchet_02',   [('p26_pi_swhiskey_reload_1_click', 1, 0.0, 0.72)]),
        ('CloseEnd',     [('p26_pi_swhiskey_reload_5_end', 0, 0.0, 0.88)]),
    ]

    manifest = {}
    for cue_name, layers in cue_specs:
        loaded = []
        max_len = 0
        for al, v_idx, delay_s, w_gain in layers:
            y, member, sha, g_lua = load_alias(al, v_idx)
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
        out_wav = aud_r3 / f'S_DW715_SingleCOD_{cue_name}.wav'
        sf.write(out_wav, buf, SR, subtype='PCM_24')
        dur_s = len(buf) / float(SR)
        manifest[cue_name] = dict(
            file=out_wav.name, duration_s=round(dur_s, 4),
            sha256=hashlib.sha256(out_wav.read_bytes()).hexdigest(),
            layers=src_list,
        )
        print(f'WAV S_DW715_SingleCOD_{cue_name:14s}: dur={dur_s:.3f}s peak={pk:.3f}', flush=True)

    (aud_r3 / 'source.json').write_text(json.dumps(dict(workshop=3529260905, cues=manifest), indent=2), encoding='utf8')


def main():
    clips_meta = {}
    summary = {}
    for start_live in range(6):
        for load_count in range(1, 7 - start_live):
            name, weights, info = author_single_cod_clip(start_live, load_count)
            clips_meta[name] = dict(
                source_npz=f'{name}.npz',
                target_folder='/Game/Weapons/DanWesson715/BasiliskFullR1/Animations',
                weights=weights.tolist(),
            )
            summary[name] = info

    extract_single_cod_audio()

    (work_r3 / 'curves.json').write_text(
        json.dumps(dict(fps=float(FPS_PROD), names=contact_names, clips=clips_meta)),
        encoding='utf8',
    )
    (work_r3 / 'author_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf8')
    print(f'AUTHOR_GAME_R3_DONE clips={len(clips_meta)}', flush=True)


if __name__ == '__main__':
    main()
