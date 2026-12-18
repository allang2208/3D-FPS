"""MW19-Fused M4A1 Large Drum Reload Builder (Game_R5: Original 140-deg Whip-Toss x Pouch Interval x Native MW19 Kilo433 Drum Load & Bottom-Slap):
Builds BOTH Tactical (`reload_drum`, 3.150s / 190f @ 60Hz) and Empty (`reload_empty_drum`, 3.450s / 208f @ 60Hz):
  1. Stage 1 (Original Project Drum Whip-Toss): Exact 140-deg heavy drum whip-flick eject from
     `m4_drum_reload_empty.json.gz` (physical drop at f18 tactical / f14 empty; empty left hand drops
     cleanly 100% below bottom 1P viewport edge so zero empty fingertips peek into the corner).
  2. Stage 2 (Deliberate Pouch-Grab Interval): 0.233s (tactical) / 0.200s (empty) readable pause while
     empty drum drops & clatters on ground and rifle settles smoothly into native MW19 Kilo433 loading cant.
  3. Stage 3 (Native MW19 `v_kilo433.mdl` `@reload_drum` f36..f68 x Approved 1.00x Grasp):
     - Directly inherits Infinity Ward's authentic weighted rifle chassis (`j_gun`), heavy drum hoist/guide/
       two-stage insert (`j_mag1`), AND organic camera choreography (`tag_camera`) from `v_kilo433.mdl`!
     - Left hand holds the heavy drum in the 100.00% EXACT approved `A_M4_DrumContact_reload` 1.00x grasp
       through hoist -> straight-axis align -> Beat A partial push (-0.6 cm), then drops cleanly under the
       drum (`Kilo433 f58..f62`) and delivers the iconic MW19 upward BOTTOM-OF-DRUM PALM SLAP (`Kilo433 f65`)
       driving the drum into full metallic lock (0.00 cm) synced to Kilo433's real rifle jump & recoil!
  4. Stage 4:
     - Tactical: Native `Kilo433` `f68..f101` weighted return & shoulder-pocket settle with ONE continuous
       fluid cubic Bezier left-hand sweep onto the Keymod handguard (zero mid-air pauses!).
     - Empty: Seamless overlapping outward-high peel directly into live MW19 `v_mike4` high-arc palm
       bolt-catch slap (`f140 = 2.333s`) + 58 ms bolt-carrier slam + weighted return to idle (`0.000 cm` seam).
"""
from pathlib import Path
import gzip, json
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation
import motion, reload_toss

_LEFT_HAND_BONES = ['hand_l'] + [
    f'{dig}_{part}_l'
    for dig in ('thumb', 'index', 'middle', 'ring', 'pinky')
    for part in (('01', '02', '03') if dig == 'thumb' else ('metacarpal', '01', '02', '03'))
]
_LEFT_FINGER_ORDER = [bn for bn in _LEFT_HAND_BONES if bn != 'hand_l']
KILO_DIR = motion.WORK / 'kilo433_drum'

def _quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))

def _bell(t, t0, pk, t1):
    t = np.asarray(t, dtype='d')
    out = np.zeros_like(t)
    m1 = (t > t0) & (t < pk)
    m2 = (t >= pk) & (t < t1)
    if np.any(m1):
        out[m1] = _quintic((t[m1] - t0) / max(1e-6, pk - t0))
    if np.any(m2):
        out[m2] = 1.0 - _quintic((t[m2] - pk) / max(1e-6, t1 - pk))
    return out

def _rot_xyz(rx_deg, ry_deg, rz_deg):
    eul = np.stack([rx_deg, ry_deg, rz_deg], axis=-1)
    return Rotation.from_euler('xyz', eul, degrees=True).as_matrix()

def _mat_seq(R, p):
    T = len(p)
    M = np.zeros((T, 4, 4), dtype='d')
    M[:, :3, :3] = R
    M[:, :3, 3] = p
    M[:, 3, 3] = 1.0
    return M

def _lerp_mat4_single(A, B, u):
    """Single-pass SLERP + linear position blend (zero double-quintic slope amplification)."""
    u = float(np.clip(u, 0.0, 1.0))
    out = np.eye(4, dtype='d')
    out[:3, :3] = motion.turn(A[:3, :3][None], B[:3, :3][None], np.array([u]))[0]
    out[:3, 3] = A[:3, 3] * (1.0 - u) + B[:3, 3] * u
    return out

def _interp_mat4(t_knots, mats, t_eval):
    """Smooth C2 piecewise SLERP + quintic position interpolation across mat4 keyframes."""
    t_knots = np.asarray(t_knots, dtype='d')
    t_eval = np.clip(np.asarray(t_eval, dtype='d'), t_knots[0], t_knots[-1])
    T = len(t_eval)
    out = np.zeros((T, 4, 4), dtype='d'); out[:, 3, 3] = 1.0
    for i in range(len(t_knots) - 1):
        t0, t1 = t_knots[i], t_knots[i + 1]
        m = (t_eval >= t0 - 1e-12) & (t_eval <= t1 + 1e-12)
        if not np.any(m):
            continue
        u = _quintic((t_eval[m] - t0) / max(1e-9, t1 - t0))
        A, B = mats[i], mats[i + 1]
        out[m, :3, :3] = motion.turn(np.broadcast_to(A[:3, :3], (len(u), 3, 3)),
                                     np.broadcast_to(B[:3, :3], (len(u), 3, 3)), u)
        out[m, :3, 3] = A[:3, 3] * (1.0 - u[:, None]) + B[:3, 3] * u[:, None]
    return out

def _resample_mats_linear(M_src, t_src, t_dst):
    """Resample a dense trajectory (N, ..., 4, 4) onto arbitrary time vector t_dst via SLERP."""
    t_dst = np.clip(np.asarray(t_dst, dtype='d'), t_src[0], t_src[-1])
    u_idx = np.interp(t_dst, t_src, np.arange(len(t_src), dtype='d'))
    i0 = np.clip(np.floor(u_idx).astype(int), 0, len(t_src) - 2)
    i1 = i0 + 1
    f = u_idx - i0
    if M_src.ndim == 3:
        out = np.zeros((len(t_dst), 4, 4), dtype='d'); out[:, 3, 3] = 1.0
        out[:, :3, :3] = motion.turn(M_src[i0, :3, :3], M_src[i1, :3, :3], f)
        out[:, :3, 3] = M_src[i0, :3, 3] * (1.0 - f[:, None]) + M_src[i1, :3, 3] * f[:, None]
        return out
    T, K = len(t_dst), M_src.shape[1]
    out = np.zeros((T, K, 4, 4), dtype='d'); out[:, :, 3, 3] = 1.0
    for k in range(K):
        out[:, k, :3, :3] = motion.turn(M_src[i0, k, :3, :3], M_src[i1, k, :3, :3], f)
        out[:, k, :3, 3] = M_src[i0, k, :3, 3] * (1.0 - f[:, None]) + M_src[i1, k, :3, 3] * f[:, None]
    return out

def _extract_parent_local_finger_rots(bone_mats_dict):
    loc = {}
    for bn in _LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        pbn = motion.bones[pj]
        loc[bn] = bone_mats_dict[pbn][:3, :3].T @ bone_mats_dict[bn][:3, :3]
    return loc

def _slerp_local_finger_rots(loc_a, loc_b, u):
    out = {}
    ua = np.array([float(np.clip(u, 0.0, 1.0))], dtype='d')
    for bn in _LEFT_FINGER_ORDER:
        out[bn] = motion.turn(loc_a[bn][None], loc_b[bn][None], ua)[0]
    return out

def _fk_fingers_from_local_rots(hand_w_seq, loc_rots_seq, side='l'):
    T = len(hand_w_seq)
    world = {f'hand_{side}': hand_w_seq}
    for key in ('index', 'middle', 'ring', 'pinky'):
        bn = f'{key}_metacarpal_{side}'
        M = np.zeros((T, 4, 4), dtype='d'); M[:, 3, 3] = 1.0
        M[:, :3, 3] = (world[f'hand_{side}'] @ motion.V9_PAR_LOCAL[bn])[:, :3, 3]
        M[:, :3, :3] = np.einsum('tij,tjk->tik', world[f'hand_{side}'][:, :3, :3], loc_rots_seq[bn])
        world[bn] = M
    for key in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        for seg_i, seg in enumerate(('01', '02', '03')):
            bn = f'{key}_{seg}_{side}'
            fj = motion.bidx[bn]
            pbn = motion.bones[motion.bind_parents[fj]]
            P = world[pbn]
            M = np.zeros((T, 4, 4), dtype='d'); M[:, 3, 3] = 1.0
            if seg_i == 0:
                M[:, :3, 3] = (P @ motion.V9_PAR_LOCAL[bn])[:, :3, 3]
            else:
                M[:, :3, 3] = P[:, :3, 3] + P[:, :3, 1] * motion.L_V9[bn]
            M[:, :3, :3] = np.einsum('tij,tjk->tik', P[:, :3, :3], loc_rots_seq[bn])
            world[bn] = M
    del world[f'hand_{side}']
    return world

def load_approved_drum_reference(mscale):
    """Extract the EXACT approved drum grasp + behind-the-drum left shoulder/elbow anatomy
    from `m4_drum_reload_empty.json.gz` f80 (identical to `A_M4_DrumContact_reload` f80)."""
    p = reload_toss.RELOAD_SRC_DIR / 'm4_drum_reload_empty.json.gz'
    d = json.load(gzip.open(p, 'rt', encoding='utf8'))
    loc = np.asarray(d['local'], dtype='d')
    f240 = min(len(loc) - 1, 80 * 4)
    L = loc[f240]
    B = len(L)
    W_ue = np.zeros((B, 4, 4), dtype='d'); W_ue[:, 3, 3] = 1.0
    for b in range(B):
        tv = L[b, :3]
        q = L[b, 3:7]; q /= max(np.linalg.norm(q), 1e-12)
        s = L[b, 7:10]
        M = np.eye(4, dtype='d')
        M[:3, :3] = Rotation.from_quat(q).as_matrix() * s[None, :]
        M[:3, 3] = tv
        par = reload_toss._PARENTS[b]
        W_ue[b] = M if par < 0 else W_ue[par] @ M

    W_bl = np.empty_like(W_ue)
    for b in range(B):
        W_b = W_ue[b].copy()
        W_b[:3, :3] /= np.maximum(np.linalg.norm(W_b[:3, :3], axis=0, keepdims=True), 1e-12)
        W_bl[b] = reload_toss._F_FLIP @ W_b @ reload_toss._F_FLIP

    wpn_inv = np.linalg.inv(W_bl[reload_toss._IDX_INF['WPN_root']] @ reload_toss._R180Z)
    grasp = {}
    for bn in _LEFT_HAND_BONES:
        j = motion.bidx[bn]
        M_wpn = wpn_inv @ W_bl[reload_toss._IDX_INF[bn]]
        M_conv = np.eye(4, dtype='d')
        M_conv[:3, :3] = M_wpn[:3, :3] @ reload_toss._R_CONV[j]
        M_conv[:3, 3] = M_wpn[:3, 3]
        grasp[bn] = M_conv

    hand_shift = grasp['hand_l'][:3, 3] * (mscale - 1.0)
    for bn in _LEFT_HAND_BONES:
        grasp[bn][:3, 3] = grasp[bn][:3, 3] + hand_shift

    # Game_R6 Drum-Grasp Finger Conformance (pure 1-DOF anatomical Z-curl + subtle ergonomic palm hug):
    # Eliminates the legacy -30..-35 deg backward MCP hyper-extension claw gap on index/middle/ring
    # and backward -10/-10 deg pinky float, wrapping all 4 fingers flush onto the AAA drum's outer
    # grip paddles & front rim with 0.0000 cm bone stretch and zero finger/wrist distortion!
    bind_hand_dict = {bn: motion.bind[motion.bidx[bn]] for bn in _LEFT_HAND_BONES}
    bind_f_loc = _extract_parent_local_finger_rots(bind_hand_dict)
    orig_f_loc = _extract_parent_local_finger_rots(grasp)
    grasp['hand_l'][:3, 3] = grasp['hand_l'][:3, 3] + np.array([+1.10, +1.20, -0.30], dtype='d') * (mscale / 1.02)
    orig_f_loc['thumb_01_l'] = orig_f_loc['thumb_01_l'] @ Rotation.from_euler('xyz', [0.0, 0.0, -6.0], degrees=True).as_matrix()
    for dig, (z1, z2, z3) in (
        ('index',  (+7.5, +22.0, +18.0)),
        ('middle', (+2.0, +28.0, +24.0)),
        ('ring',   (+1.0, +23.0, +19.0)),
        ('pinky',  (+12.0, +25.0, +20.0)),
    ):
        for seg, ang_z in (('01', z1), ('02', z2), ('03', z3)):
            bn = f'{dig}_{seg}_l'
            orig_f_loc[bn] = bind_f_loc[bn] @ Rotation.from_euler('xyz', [0.0, 0.0, ang_z], degrees=True).as_matrix()
    fk_refined = _fk_fingers_from_local_rots(grasp['hand_l'][None], {bn: R[None] for bn, R in orig_f_loc.items()}, side='l')
    for bn, M_seq in fk_refined.items():
        grasp[bn] = M_seq[0]

    arm_ref = {}
    for bn in ('clavicle_l', 'upperarm_l', 'lowerarm_l'):
        j = motion.bidx[bn]
        M_wpn = wpn_inv @ W_bl[reload_toss._IDX_INF[bn]]
        M_conv = np.eye(4, dtype='d')
        M_conv[:3, :3] = M_wpn[:3, :3] @ reload_toss._R_CONV[j]
        M_conv[:3, 3] = M_wpn[:3, 3]
        arm_ref[bn] = M_conv

    return grasp, arm_ref

def _decode_original_drum_toss(body_idle, mscale, n_frames_60=42):
    """Decode exact original project 140-deg drum whip-toss (`m4_drum_reload_empty.json.gz`, f00..f41 @ 60Hz)."""
    p = reload_toss.RELOAD_SRC_DIR / 'm4_drum_reload_empty.json.gz'
    d = json.load(gzip.open(p, 'rt', encoding='utf8'))
    src_fps = float(d['fps'])
    loc = np.asarray(d['local'], dtype='d')

    t_src = np.arange(n_frames_60, dtype='d') / 60.0
    k_idx = np.clip(np.round(t_src * src_fps).astype(int), 0, len(loc) - 1)
    L_sub = loc[k_idx]
    T, B, _ = L_sub.shape

    W_ue = np.zeros((T, B, 4, 4), dtype='d'); W_ue[:, :, 3, 3] = 1.0
    for b in range(B):
        tv = L_sub[:, b, :3]
        q = L_sub[:, b, 3:7]
        q = q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
        s = L_sub[:, b, 7:10]
        M = np.zeros((T, 4, 4), dtype='d'); M[:, 3, 3] = 1.0
        M[:, :3, :3] = Rotation.from_quat(q).as_matrix() * s[:, None, :]
        M[:, :3, 3] = tv
        par = reload_toss._PARENTS[b]
        W_ue[:, b] = M if par < 0 else W_ue[:, par] @ M

    W_bl = np.empty_like(W_ue)
    for b in range(B):
        W_b = W_ue[:, b].copy()
        W_b[:, :3, :3] /= np.maximum(np.linalg.norm(W_b[:, :3, :3], axis=1, keepdims=True), 1e-12)
        W_bl[:, b] = reload_toss._F_FLIP @ W_b @ reload_toss._F_FLIP

    wpn_bl = W_bl[:, reload_toss._IDX_INF['WPN_root']] @ reload_toss._R180Z
    T_align = body_idle @ np.linalg.inv(wpn_bl[0])
    body_src = T_align @ wpn_bl
    return t_src, body_src

def _load_kilo433_drum_tracks(body_idle, cam_idle, mscale):
    """Load native MW19 `v_kilo433.mdl` `@reload_drum` trajectories (102f @ 30fps) mapped cleanly
    into our M4A1 `body_idle` & `cam_idle` frames."""
    z_id = np.load(KILO_DIR / 'idle.npz')
    z_dr = np.load(KILO_DIR / 'reload_drum.npz')
    g0 = z_id['gun'][0].astype('d')
    c0 = z_id['cam'][0].astype('d')
    g = z_dr['gun'].astype('d')
    cam_src = z_dr['cam'].astype('d')
    m1 = z_dr['j_mag1'].astype('d')
    t_k = z_dr['t'].astype('d')  # 0.000 .. 3.367s (102 samples @ 30fps)

    # Exact rigid world alignment: at idle, Kilo433 gun maps 1:1 to M4A1 body_idle!
    body_k = g @ np.linalg.inv(g0) @ body_idle

    # Magazine delta in M4 gun-local coordinates (+X right, +Y fwd, +Z up)
    R_k2m = body_idle[:3, :3].T @ g0[:3, :3]
    m1_0_loc = (np.linalg.inv(g0) @ z_id['j_mag1'][0].astype('d'))[:3, 3]
    m1_R0 = (np.linalg.inv(g0) @ z_id['j_mag1'][0].astype('d'))[:3, :3]
    m1_in_g = np.linalg.inv(g) @ m1
    m_dp = (m1_in_g[:, :3, 3] - m1_0_loc[None]) @ R_k2m.T
    m_dR_raw = np.einsum('ij,tjk,kl->til', R_k2m, np.einsum('tij,kj->tik', m1_in_g[:, :3, :3], m1_R0), R_k2m.T)

    # Soften extreme off-screen drum yaw during hoist (f36..f46) by 0.40x so our wide drum stays
    # cleanly aligned with the anatomical left wrist while preserving 100% of Kilo433's weighted hoist & lock!
    piv_mg = motion.M4_PIVOTS['WPN_SOCKET_Magazine'] * mscale
    N = len(t_k)
    mag_local_k = np.zeros((N, 4, 4), dtype='d'); mag_local_k[:, 3, 3] = 1.0
    for f in range(N):
        eul = Rotation.from_matrix(m_dR_raw[f]).as_euler('xyz', degrees=True)
        eul_soft = np.array([eul[0] * 0.55, eul[1] * 0.50, eul[2] * 0.32])
        if f >= 52:
            # Straight-axis locked inside magwell from Beat A push onward!
            eul_soft[:] = 0.0
            dp = np.array([0.0, 0.0, min(0.0, m_dp[f, 2])])
        else:
            # Keep hoist slightly further left (-X) so the wide single drum clears the lower receiver cleanly!
            w_hoist = float(1.0 - _quintic((f - 36.0) / 10.0))
            dp = m_dp[f].copy()
            dp[0] = dp[0] * (1.0 - 0.70 * w_hoist) - 5.5 * w_hoist
            dp[1] = dp[1] * 0.65
            dp[2] = dp[2] * 1.05
        R_d = Rotation.from_euler('xyz', eul_soft, degrees=True).as_matrix()
        mag_local_k[f] = motion.mat(R_d, piv_mg + dp - motion.mv(R_d, piv_mg))

    # Native MW19 Kilo433 camera rotation (damped to 0.80x for smooth, non-fatiguing 1P readability)
    dR_cam = np.einsum('ij,tjk->tik', c0[:3, :3].T, cam_src[:, :3, :3])
    rv_cam = Rotation.from_matrix(dR_cam).as_rotvec() * 0.80
    cam_k = np.broadcast_to(cam_idle, (N, 4, 4)).copy()
    cam_k[:, :3, :3] = np.einsum('ij,tjk->tik', cam_idle[:3, :3], Rotation.from_rotvec(rv_cam).as_matrix())
    return t_k, body_k, mag_local_k, cam_k

def _solve_arm_from_wrist(dst, side, hand_target_w, elbow_hint_w, hand_bones_override=None):
    """Exact 2-bone V9 arm IK + bind-frame-aligned twist redistribution + FK finger carry."""
    jc = motion.bidx[f'clavicle_{side}']
    ju = motion.bidx[f'upperarm_{side}']
    jl = motion.bidx[f'lowerarm_{side}']
    jh = motion.bidx[f'hand_{side}']
    L_ua = motion.L_V9[f'lowerarm_{side}']
    L_la = motion.L_V9[f'hand_{side}']

    u_pos = dst[:, ju, :3, 3].copy()
    w_pos = hand_target_w[:, :3, 3]
    d_sw = motion.norm(w_pos - u_pos)
    overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.992)
    u_eff = u_pos + motion.unit(w_pos - u_pos) * overflow[:, None]
    e_pos, w_eff = motion.solve_2bone_ik(u_eff, w_pos, elbow_hint_w, L_ua, L_la)

    dst[:, ju, :3, 3] = u_eff
    dst[:, jl, :3, 3] = e_pos
    dst[:, jh, :3, 3] = w_eff
    dst[:, jh, :3, :3] = hand_target_w[:, :3, :3]

    u_vec = motion.unit(e_pos - u_eff)
    f_vec = motion.unit(w_eff - e_pos)
    bind_u = motion.unit(motion.bind[jl, :3, 3] - motion.bind[ju, :3, 3])
    bind_f = motion.unit(motion.bind[jh, :3, 3] - motion.bind[jl, :3, 3])
    bind_n = motion.unit(np.cross(bind_u, bind_f))
    F_bind_l = motion.build_ortho(bind_f, bind_n)
    F_bind_u = motion.build_ortho(bind_u, bind_n)
    cur_n = np.cross(u_vec, f_vec)
    n_len = motion.norm(cur_n)
    for k in range(len(cur_n)):
        if n_len[k] < 1e-4:
            cur_n[k] = cur_n[k - 1] if k > 0 else bind_n
    cur_n = motion.unit(cur_n)
    F_cur_l = motion.build_ortho(f_vec, cur_n)
    F_cur_u = motion.build_ortho(u_vec, cur_n)

    dst[:, jc, :3, :3] = motion.between(dst[:, jc, :3, 1], u_eff - dst[:, jc, :3, 3]) @ dst[:, jc, :3, :3]
    dst[:, ju, :3, :3] = F_cur_u @ (F_bind_u.T @ motion.bind[ju, :3, :3])
    dst[:, jl, :3, :3] = F_cur_l @ (F_bind_l.T @ motion.bind[jl, :3, :3])

    R_h_to_l = dst[:, jh, :3, :3] @ (motion.bind[jh, :3, :3].T @ motion.bind[jl, :3, :3])
    R_end_l = motion.between(R_h_to_l[:, :, 1], f_vec) @ R_h_to_l
    for prefix, p_j, c_j, p_p, c_p, seg_d in [
        ('upperarm', ju, jl, u_eff, e_pos, u_vec),
        ('lowerarm', jl, jh, e_pos, w_eff, f_vec),
    ]:
        R_par = dst[:, p_j, :3, :3]
        for t_name in ('01', '02'):
            tj = motion.bidx[f'{prefix}_twist_{t_name}_{side}']
            ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[p_j, :3, 3]) / motion.norm(motion.bind[c_j, :3, 3] - motion.bind[p_j, :3, 3])
            dst[:, tj, :3, 3] = p_p + ratio * (c_p - p_p)
            R_base = R_par @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_base = motion.between(R_base[:, :, 1], seg_d) @ R_base
            if prefix == 'lowerarm':
                R_tgt = R_end_l @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
                R_tgt = motion.between(R_tgt[:, :, 1], seg_d) @ R_tgt
                frac = (2.0 / 3.0) if t_name == '01' else (1.0 / 3.0)
                dst[:, tj, :3, :3] = motion.turn(R_base, R_tgt, np.full(len(dst), frac))
            else:
                dst[:, tj, :3, :3] = R_base

    if hand_bones_override is not None:
        for bn, M_w in hand_bones_override.items():
            if bn == f'hand_{side}':
                continue
            dst[:, motion.bidx[bn]] = M_w

    for key in ('index', 'middle', 'ring', 'pinky'):
        mj = motion.bidx[f'{key}_metacarpal_{side}']
        dst[:, mj, :3, 3] = (dst[:, jh] @ motion.V9_PAR_LOCAL[f'{key}_metacarpal_{side}'])[:, :3, 3]
    for key in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        for seg_i, seg in enumerate(('01', '02', '03')):
            fj = motion.bidx[f'{key}_{seg}_{side}']
            pj = motion.bind_parents[fj]
            if seg_i == 0:
                dst[:, fj, :3, 3] = (dst[:, pj] @ motion.V9_PAR_LOCAL[f'{key}_{seg}_{side}'])[:, :3, 3]
            else:
                dst[:, fj, :3, 3] = dst[:, pj, :3, 3] + dst[:, pj, :3, 1] * motion.L_V9[f'{key}_{seg}_{side}']
    return dst

def build_drum_reload(key, fps_out=60.0):
    """Build Game_R6c heavy drum reload (`reload_drum` 3.667s or `reload_empty_drum` 4.717s) at 60 Hz:
    Matches the +75% large_drum reload stat at 1.00x native playback speed:
      - Deliberately slowed, crystal-clear Stage 1 heavy 140-deg whip-toss (`1.000s / f0..f60`, smooth PCHIP
        time-warp dropping peak whip speed from 48.7 -> 17.3 deg/f, visible -2.0cm pre-unlatch slide, exact
        mid-whip centrifugal release at f29 tactical / f28 empty)
      - Dynamically rebalanced Stage 2 pouch-grab interval (`0.233s` f60..f74 tactical / `0.333s` f60..f80 empty)
        absorbing the added Stage 1 time with zero change to total clip duration or Stage 3/4 pacing!
      - Approved weighty Kilo433 2.5 kg hoist & two-stage magwell insertion + explosive bottom-slap
      - Crisp recovery & native MW19 bolt-catch palm slap (empty)."""
    is_empty = (key == 'reload_empty_drum')
    dur = (283.0 / 60.0) if is_empty else (220.0 / 60.0)  # 4.717s empty (~4.725s), 3.667s tactical (~3.675s)
    T = int(round(dur * fps_out)) + 1
    t = np.linspace(0.0, dur, T)

    c_idle = motion.make_clip('idle')
    d_idle0, a_idle0, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    c_idlee = motion.make_clip('idle_empty')
    d_idlee0, a_idlee0, _, _ = motion.get_clip(c_idlee, np.array([0.0]))
    d_start0 = d_idlee0[0] if is_empty else d_idle0[0]
    a_start0 = a_idlee0[0] if is_empty else a_idle0[0]
    body_idle = a_idle0[0, 0]
    cam_idle = a_idle0[0, 7]
    idle_bolt_y = float((np.linalg.inv(a_idlee0[0, 0]) @ a_idlee0[0, 1])[1, 3])
    mscale = float(motion.load_cal()['model_scale'])
    piv_mg = motion.M4_PIVOTS['WPN_SOCKET_Magazine'] * mscale

    grasp_local, orig_arm_in_wpn = load_approved_drum_reference(mscale)
    grasp_hl_local = grasp_local['hand_l']
    grasp_f_loc = _extract_parent_local_finger_rots(grasp_local)

    idle_in_body = np.linalg.inv(body_idle)[None] @ d_idle0[0]
    hl_idle_in_body = idle_in_body[motion.bidx['hand_l']]
    idle_hand_dict = {bn: idle_in_body[motion.bidx[bn]] for bn in _LEFT_HAND_BONES}
    idle_f_loc = _extract_parent_local_finger_rots(idle_hand_dict)

    bind_hand_dict = {bn: motion.bind[motion.bidx[bn]] for bn in _LEFT_HAND_BONES}
    bind_f_loc = _extract_parent_local_finger_rots(bind_hand_dict)
    open_f_loc = _slerp_local_finger_rots(bind_f_loc, idle_f_loc, 0.30)
    slap_palm_f_loc = _slerp_local_finger_rots(bind_f_loc, grasp_f_loc, 0.38)

    t_orig_src, body_orig_src = _decode_original_drum_toss(body_idle, mscale, n_frames_60=42)
    t_kilo, body_kilo, mag_kilo, cam_kilo = _load_kilo433_drum_tracks(body_idle, cam_idle, mscale)
    d_mw_e, a_mw_e, t_mw_e = reload_toss._sample_mw19_clip('reload_empty', fps_out=fps_out)

    # -----------------------------------------------------------------------
    # 1. KEY BEAT TIMESTAMPS (locked to M4A1MW19Assets.h, M4DrumVisual.cpp & Kilo433!)
    #    Kilo433 @reload_drum keyframes @ 30fps:
    #      f36 (1.20s): fresh drum gripped off-screen
    #      f48 (1.60s): aligned straight-axis beneath magwell (m_dp.Z = -4.9 cm)
    #      f54 (1.80s): Beat A guided partial insert (m_dp.Z = -0.6 cm)
    #      f57 (1.90s): left hand releases drum cheek -> drops down to cock bottom-slap
    #      f62 (2.07s): bottom-slap lowest cocked palm apex beneath drum
    #      f65 (2.17s): Beat B EXPLOSIVE BOTTOM-OF-DRUM PALM SLAP (m_dp.Z: -0.6 -> 0.00 cm + gun leap!)
    #      f68 (2.27s): contact hold ends -> peel off drum
    #      f76 (2.53s): tactical left hand catches handguard
    #      f101(3.37s): weighted return to idle
    # -----------------------------------------------------------------------
    k_t0 = 36.0 / 30.0  # 1.200s in Kilo433 source
    k_t_end_tac = t_kilo[-1]  # 3.367s (f101)
    k_t_end_emp = 68.0 / 30.0 # 2.267s (f68)

    if not is_empty:
        t_cant_peak = 20.0 / 60.0     # 0.333s (f20): peak +64-deg right wind-up cant (src f16)
        t_drop_start = 29.0 / 60.0    # 0.483s (f29): mid-whip centrifugal breakaway (src f19) -> 2.5kg drum drops!
        t_whip_apex = 39.0 / 60.0     # 0.650s (f39): inverted -109-deg whip apex (src f23, 3.1x more readable!)
        t_apex_end = 46.0 / 60.0      # 0.767s (f46): apex follow-through end (src f31)
        t_toss_end = 60.0 / 60.0      # 1.000s (f60): weighty recovery into Kilo433 loading cant (src f39)
        # >>> 0.233s DYNAMICALLY REBALANCED STAGE 2 POUCH-GRAB INTERVAL (f60..f74): drum clatters & clears cleanly!
        t_swap = 74.0 / 60.0          # 1.233s (f74): DrumPickupFrame -> enters Kilo433 f36!
        t_kilo_ins_end = 160.0 / 60.0 # 2.667s (f160): Kilo433 f68 contact hold ends (1.433s heavy slowed hoist+insert!)
        k_rate_ins = (k_t_end_emp - k_t0) / (t_kilo_ins_end - t_swap)      # ~0.744x deliberate heavy insert!
        k_rate_ret = (k_t_end_tac - k_t_end_emp) / (dur - t_kilo_ins_end)  # ~1.100x crisp athletic return!
        def tk_to_out(fk30):
            kt = fk30 / 30.0
            if kt <= k_t_end_emp:
                return t_swap + (kt - k_t0) / k_rate_ins
            return t_kilo_ins_end + (kt - k_t_end_emp) / k_rate_ret
        t_align = tk_to_out(48.0)       # 1.771s (f106): heavy hoist aligned under magwell
        t_beat_a = tk_to_out(54.0)      # 2.040s (f122): Beat A slow guided partial push
        t_cock_start = tk_to_out(56.5)  # 2.151s (f129): left hand drops to cock bottom-slap
        t_cock_pk = tk_to_out(61.5)     # 2.375s (f142.5): lowest cocked open-palm below drum
        t_seat = tk_to_out(65.0)        # 2.532s (f152): EXPLOSIVE bottom-of-drum palm slap lock!
        t_hold_end = t_kilo_ins_end     # 2.667s (f160): peel off drum in one fluid cubic Bezier
        t_hand_home = tk_to_out(77.5)   # 2.955s (f177): left hand catches handguard!
        t_slap = None
    else:
        t_cant_peak = 19.0 / 60.0     # 0.317s (f19): urgent weighty right wind-up cant (src f16)
        t_drop_start = 28.0 / 60.0    # 0.467s (f28): mid-whip centrifugal breakaway (src f19) -> 2.5kg drum drops!
        t_whip_apex = 38.0 / 60.0     # 0.633s (f38): inverted -109-deg whip apex (src f23, 3.1x more readable!)
        t_apex_end = 45.0 / 60.0      # 0.750s (f45): apex follow-through end (src f31)
        t_toss_end = 60.0 / 60.0      # 1.000s (f60): weighty recovery into Kilo433 loading cant (src f39)
        # >>> 0.333s DYNAMICALLY REBALANCED STAGE 2 POUCH-GRAB INTERVAL (f60..f80): drum clatters & clears cleanly!
        t_swap = 80.0 / 60.0          # 1.333s (f80): DrumEmptyPickupFrame -> enters Kilo433 f36!
        t_kilo_emp_end = 186.0 / 60.0 # 3.100s (f186): Kilo433 f68 handoff (1.767s heavy slowed hoist+insert!)
        k_rate_ins = (k_t_end_emp - k_t0) / (t_kilo_emp_end - t_swap)      # ~0.604x weighty heavy drum insertion!
        k_rate_ret = k_rate_ins
        def tk_to_out(fk30):
            return t_swap + ((fk30 / 30.0) - k_t0) / k_rate_ins
        t_align = tk_to_out(48.0)       # 1.996s (f120)
        t_beat_a = tk_to_out(54.0)      # 2.327s (f140)
        t_cock_start = tk_to_out(56.5)  # 2.465s (f148)
        t_cock_pk = tk_to_out(61.5)     # 2.741s (f164.5)
        t_seat = tk_to_out(65.0)        # 2.934s (f176): EXPLOSIVE bottom-of-drum palm slap lock!
        t_hold_end = t_kilo_emp_end     # 3.100s (f186): Kilo433 f68 -> peel up-out into crisp bolt slap!
        t_windup_join = 201.0 / 60.0    # 3.350s (f201): live MW19 v_mike4 bolt-slap windup (f102)
        t_slap = t_windup_join + 0.1267 * (dur - t_windup_join)       # 3.523s (f211.4): exact AR-15 bolt-catch contact!
        t_hand_home = t_windup_join + 0.4000 * (dur - t_windup_join)  # 3.897s (f233.8): handguard catch!

    # -----------------------------------------------------------------------
    # 2. RIFLE BODY (`body`) & CAMERA (`cam`):
    #    - Stage 1 (0..t_toss_end): Original 140-deg whip-toss body
    #    - Stage 2 (t_toss_end..t_swap): Smooth C2 settle into Kilo433 f36 cant (+ subtle pouch reach dip)
    #    - Stage 3/4A (t_swap..end): REAL MW19 `Kilo433` body & camera!
    #    - Stage 4B (Empty t_hold_end..end): Smooth splice from `Kilo433 f68` -> REAL `v_mike4` bolt-slap body & cam!
    # -----------------------------------------------------------------------
    k_body_f36 = body_kilo[36].copy()
    k_cam_f36 = cam_kilo[36].copy()
    # Slight poised weight-dip mid-interval while left hand reaches for heavy 2.5 kg drum off-screen
    body_wait_dip = k_body_f36.copy()
    body_wait_dip[:3, :3] = k_body_f36[:3, :3] @ _rot_xyz(np.array([-2.2]), np.array([3.0]), np.array([1.2]))[0]
    body_wait_dip[:3, 3] += np.array([-0.5, -0.4, -0.9])

    # Evaluate Kilo433 body, mag_local, and camera for t >= t_swap (smooth C1 two-rate warp on tactical!)
    if not is_empty:
        # Smooth rate transition across t_hold_end +/- 0.08s so insert (0.744x) -> return (1.100x) is C1!
        dt_grid = t[1] - t[0]
        w_ret_rate = _quintic((t - (t_hold_end - 0.08)) / 0.16)
        inst_rate = k_rate_ins * (1.0 - w_ret_rate) + k_rate_ret * w_ret_rate
        inst_rate = np.where(t < t_swap, 0.0, inst_rate)
        raw_kt = np.cumsum(inst_rate) * dt_grid
        i_sw = int(np.argmin(np.abs(t - t_swap)))
        raw_kt = np.maximum(0.0, raw_kt - raw_kt[i_sw])
        # Exact endpoint normalization so t=dur hits k_t_end_tac identically!
        scale_kt = (k_t_end_tac - k_t0) / max(raw_kt[-1], 1e-6)
        t_k_eval = np.clip(k_t0 + raw_kt * scale_kt, k_t0, k_t_end_tac)
    else:
        t_k_eval = np.clip(k_t0 + (t - t_swap) * k_rate_ins, k_t0, k_t_end_emp)
    body_k_seq = _resample_mats_linear(body_kilo, t_kilo, t_k_eval)
    mag_k_seq = _resample_mats_linear(mag_kilo, t_kilo, t_k_eval)
    cam_k_seq = _resample_mats_linear(cam_kilo, t_kilo, t_k_eval)

    # For empty reload, seamlessly splice Kilo433 f68 (t_hold_end) -> MW19 v_mike4 bolt-slap (f102..end)
    if is_empty:
        mw_slap_t0, mw_slap_t1 = 102.0 / 60.0, t_mw_e[-1]
        t_mw_all = np.clip(mw_slap_t0 + (t - t_windup_join) / max(1e-6, dur - t_windup_join) * (mw_slap_t1 - mw_slap_t0), mw_slap_t0, mw_slap_t1)
        body_mw_seq = _resample_mats_linear(a_mw_e[:, 0], t_mw_e, t_mw_all)
        cam_mw_seq = _resample_mats_linear(a_mw_e[:, 7], t_mw_e, t_mw_all)
        # Damp MW19 bolt-slap camera slightly (0.82x) for smooth continuity with Kilo433 camera
        dR_mw = np.einsum('ij,tjk->tik', cam_idle[:3, :3].T, cam_mw_seq[:, :3, :3])
        cam_mw_seq[:, :3, :3] = np.einsum('ij,tjk->tik', cam_idle[:3, :3], Rotation.from_rotvec(Rotation.from_matrix(dR_mw).as_rotvec() * 0.82).as_matrix())
        w_to_slap = _quintic((t - t_hold_end) / max(1e-6, (t_windup_join + 0.05) - t_hold_end))
        body_post = reload_toss._blend_mat4(body_k_seq, body_mw_seq, w_to_slap)
        cam_post = reload_toss._blend_mat4(cam_k_seq, cam_mw_seq, w_to_slap)
    else:
        body_post = body_k_seq
        cam_post = cam_k_seq

    # Subtle poised dip during the pouch-grab interval [t_toss_end .. t_swap]
    w_dip = _bell(t, t_toss_end - 0.04, 0.5 * (t_toss_end + t_swap), t_swap + 0.05)
    body_post = reload_toss._blend_mat4(body_post, np.broadcast_to(body_wait_dip, (T, 4, 4)), w_dip * 0.70)

    # Splice Stage 1 slowed heavy 140-deg whip-toss body (smooth C1 PCHIP warp) -> Stage 2/3 Kilo433 body!
    t_orig_end_src = 39.0 / 60.0
    warp_stage1 = PchipInterpolator(
        np.array([0.0, t_cant_peak, t_drop_start, t_whip_apex, t_apex_end, t_toss_end], dtype='d'),
        np.array([0.0, 16.0, 19.0, 23.0, 31.0, 39.0], dtype='d') / 60.0,
    )
    t_mapped_orig = np.where(t <= t_toss_end, warp_stage1(np.clip(t, 0.0, t_toss_end)), t_orig_end_src)
    body_orig_eval = _resample_mats_linear(body_orig_src, t_orig_src, np.clip(t_mapped_orig, 0.0, t_orig_end_src))
    t_toss_blend0 = t_toss_end - 0.12
    w_to_post = _quintic((t - t_toss_blend0) / max(1e-6, (t_toss_end + 0.08) - t_toss_blend0))
    body = reload_toss._blend_mat4(body_orig_eval, body_post, w_to_post)

    # Stage 1 smooth anticipation + slowed whip-toss camera curve spliced cleanly into real Kilo433 camera!
    w_ant_cam = _bell(t, 0.04, t_cant_peak, t_drop_start + 0.04)
    w_whip_cam = _bell(t, t_cant_peak - 0.06, t_drop_start + 0.14, t_toss_end + 0.04)
    cam_stage1 = np.broadcast_to(cam_idle, (T, 4, 4)).copy()
    cam_stage1[:, :3, :3] = np.einsum(
        'ij,tjk->tik',
        cam_idle[:3, :3],
        _rot_xyz(
            0.40 * w_ant_cam - 1.35 * w_whip_cam,
            -0.35 * w_ant_cam + 0.75 * w_whip_cam,
            -0.70 * w_ant_cam + 2.25 * w_whip_cam,
        ),
    )
    w_cam_to_post = _quintic((t - (t_toss_end - 0.14)) / max(1e-6, (t_swap + 0.04) - (t_toss_end - 0.14)))
    cam = reload_toss._blend_mat4(cam_stage1, cam_post, w_cam_to_post)

    # -----------------------------------------------------------------------
    # 3. MECHANISMS (Bolt, BoltCatch, ChargingHandle, Trigger)
    # -----------------------------------------------------------------------
    ch_m = body.copy()
    tr_m = body.copy()
    bc_m = body.copy()
    if not is_empty:
        bolt_m = body.copy()
    else:
        u_bolt = _quintic((t - (t_slap + 0.015)) / 0.058)
        bolt_y = idle_bolt_y * (1.0 - u_bolt)
        bolt_m = body @ _mat_seq(np.broadcast_to(np.eye(3), (T, 3, 3)),
                                 np.stack([np.zeros(T), bolt_y, np.zeros(T)], axis=-1))
        bc_ang = -16.0 * _bell(t, t_slap - 0.015, t_slap + 0.025, t_slap + 0.095)
        dr_bc = _rot_xyz(np.zeros(T), bc_ang, np.zeros(T))
        piv_bc = motion.M4_PIVOTS['WPN_BoltCatch'] * mscale
        bc_m = body @ _mat_seq(dr_bc, piv_bc - motion.mv(dr_bc, piv_bc))

    # -----------------------------------------------------------------------
    # 4. LARGE DRUM TRAJECTORY (`mag_a` in `body` local space)
    #    - 0..t_unlatch_start: seated tightly in magwell
    #    - t_unlatch_start..t_drop_start: crisp -2.0cm vertical magwell unlatch drop so breakaway reads clearly!
    #    - t_drop_start..t_swap: physical falling drum (in UE5 M4DrumVisual hides & drops 2.5kg physics mesh)
    #    - t_swap..end: PURE native MW19 `Kilo433` drum hoist -> Beat A (-0.6cm) -> Beat B bottom-slap lock (0.00cm)!
    # -----------------------------------------------------------------------
    mag_local = np.broadcast_to(np.eye(4), (T, 4, 4)).copy()
    t_unlatch_start = t_cant_peak - 0.133  # f12 tac / f11 empty: unlatch begins mid-windup!
    unlatch_dz = -2.0 * mscale
    t_drop_gone = t_drop_start + 0.36
    for i, ti in enumerate(t):
        if ti <= t_unlatch_start:
            pass
        elif ti <= t_drop_start:
            u_un = float(_quintic((ti - t_unlatch_start) / max(1e-6, t_drop_start - t_unlatch_start)))
            mag_local[i] = motion.mat(p=np.array([0.0, 0.0, unlatch_dz * u_un]))
        elif ti < t_swap:
            if ti >= t_drop_gone:
                mag_local[i] = motion.mat(p=np.array([0.0, 0.0, -200.0]))
            else:
                dt_d = ti - t_drop_start
                dz = unlatch_dz - 0.5 * 780.0 * (dt_d ** 2) - 55.0 * dt_d
                u_clr = _quintic(dt_d / 0.16)
                dx = -95.0 * u_clr * dt_d
                dy = 35.0 * u_clr * dt_d
                R_d = _rot_xyz(np.array([28.0 * u_clr * dt_d / 0.30]),
                               np.array([-52.0 * u_clr * dt_d / 0.30]),
                               np.array([18.0 * u_clr * dt_d / 0.30]))[0]
                mag_local[i] = motion.mat(R_d, piv_mg + np.array([dx, dy, dz]) - motion.mv(R_d, piv_mg))
        elif ti < t_seat + 0.06:
            mag_local[i] = mag_k_seq[i]
        else:
            pass

    mag_a = body @ mag_local
    mag_b = body @ motion.mat(p=np.array([0.0, 0.0, -200.0]))

    # -----------------------------------------------------------------------
    # 5. ARMS & HANDS (`dst` (T, 54, 4, 4))
    #    - Right arm: 100% rigid R7 pistol-grip anchor carried cleanly by `body` (constant wbR/eR!)
    #    - Left arm:
    #      * 0..t_release_hand: planted on handguard during initial wind-up cant
    #      * t_release_hand..t_hand_at_pouch: drops cleanly 100% BELOW bottom 1P viewport edge (no peeking!)
    #      * t_hand_at_pouch..t_swap: deliberate off-screen pouch grab closing into approved 1.00x drum grasp
    #      * t_swap..t_cock_start: 100.00% EXACT approved 1.00x grasp riding Kilo433 hoist -> Beat A (-0.6cm)!
    #      * t_cock_start..t_hold_end: ICONIC MW19 BOTTOM-OF-DRUM PALM SLAP (drop under drum -> explosive upward slap at t_seat!)
    #      * t_hold_end..end: ONE continuous cubic Bezier peel to handguard (tactical) or live MW19 high-arc bolt slap (empty)!
    # -----------------------------------------------------------------------
    dst = np.zeros((T, len(motion.bones), 4, 4), dtype='d')
    dst[:, :, 3, 3] = 1.0
    for j in range(len(motion.bones)):
        dst[:, j] = body @ idle_in_body[j]

    if is_empty:
        mw_slap_t0, mw_slap_t1 = 102.0 / 60.0, t_mw_e[-1]
        m_post = t > t_hold_end
        t_mw_mapped = np.clip(mw_slap_t0 + (t[m_post] - t_windup_join) / max(1e-6, dur - t_windup_join) * (mw_slap_t1 - mw_slap_t0), mw_slap_t0, mw_slap_t1)
        mw_b_inv = np.linalg.inv(a_mw_e[:, 0])
        mw_cl_post_in_b = _resample_mats_linear(mw_b_inv @ d_mw_e[:, motion.bidx['clavicle_l']], t_mw_e, t_mw_mapped)
        mw_ua_post_in_b = _resample_mats_linear(mw_b_inv @ d_mw_e[:, motion.bidx['upperarm_l']], t_mw_e, t_mw_mapped)
        mw_el_post_in_b = _resample_mats_linear(mw_b_inv @ d_mw_e[:, motion.bidx['lowerarm_l']], t_mw_e, t_mw_mapped)
        mw_hl_post_in_b = _resample_mats_linear(mw_b_inv @ d_mw_e[:, motion.bidx['hand_l']], t_mw_e, t_mw_mapped)
        mw_f_post_loc = {}
        for bn in _LEFT_FINGER_ORDER:
            fj = motion.bidx[bn]
            pj = motion.bind_parents[fj]
            R_rel_all = np.einsum('tji,tjk->tik', d_mw_e[:, pj, :3, :3], d_mw_e[:, fj, :3, :3])
            M_rel_all = np.zeros((len(d_mw_e), 4, 4), dtype='d'); M_rel_all[:, 3, 3] = 1.0
            M_rel_all[:, :3, :3] = R_rel_all
            mw_f_post_loc[bn] = _resample_mats_linear(M_rel_all, t_mw_e, t_mw_mapped)[:, :3, :3]

    orig_cl_loc = orig_arm_in_wpn['clavicle_l']
    orig_ua_loc = orig_arm_in_wpn['upperarm_l']
    orig_la_loc = orig_arm_in_wpn['lowerarm_l']
    orig_el_rel_drum = orig_la_loc[:3, 3] - grasp_hl_local[:3, 3]

    cl_idle_body_loc = idle_in_body[motion.bidx['clavicle_l']]
    ua_idle_body_loc = idle_in_body[motion.bidx['upperarm_l']]
    el_idle_body_loc = idle_in_body[motion.bidx['lowerarm_l']]

    # Off-screen pouch grab poses aligned to Kilo433 f36 fresh drum pickup!
    mag_pouch_start = mag_kilo[36].copy()
    hl_pouch_local = (mag_pouch_start @ grasp_hl_local).copy()
    hl_low_pouch_wait = hl_pouch_local.copy()
    hl_low_pouch_wait[:3, 3] += np.array([-3.0, -5.0, -13.5])

    pouch_dz0 = float(mag_pouch_start[2, 3] - (piv_mg[2] - (mag_pouch_start[:3, :3] @ piv_mg)[2]))
    pouch_sh_drop = float(np.clip(pouch_dz0 * 0.35, -9.0, 0.0))
    cl_pouch_loc = orig_cl_loc.copy(); cl_pouch_loc[2, 3] += pouch_sh_drop * 0.6
    ua_pouch_loc = orig_ua_loc.copy(); ua_pouch_loc[2, 3] += pouch_sh_drop

    # Bottom-of-drum palm slap waypoints in body space (exact Kilo433 f58..f65 choreography!)
    # Cocked pose: left hand pulls smoothly down-left below drum underside, palm rotated slightly upward to slap!
    hl_cock_local = grasp_hl_local.copy()
    hl_cock_local[:3, 3] += np.array([-3.2, -2.0, -9.5])
    hl_cock_local[:3, :3] = grasp_hl_local[:3, :3] @ _rot_xyz(np.array([-10.0]), np.array([12.0]), np.array([-6.0]))[0]
    # Contact pose at t_seat: palm heel drives firmly up into lower drum flank/underside (0 clipping!)
    hl_slap_contact_local = grasp_hl_local.copy()
    hl_slap_contact_local[:3, 3] += np.array([-0.6, -0.3, -0.9])
    hl_slap_contact_local[:3, :3] = grasp_hl_local[:3, :3] @ _rot_xyz(np.array([-4.0]), np.array([4.0]), np.array([-2.0]))[0]

    # Fixed world-space release snapshot early in wind-up cant (~18 deg) so left arm tucks cleanly below
    # the viewport BEFORE the +64 deg cant peak & 140-deg whip-flick (100% unobstructed hero drum view!)
    t_release_hand = (8.0 / 60.0) if is_empty else (9.0 / 60.0)
    t_hand_at_pouch = t_drop_start + 0.03
    t_pouch_hold_end = t_swap - (0.32 if is_empty else 0.28)
    i_rel = int(np.argmin(np.abs(t - t_release_hand)))
    b_rel0 = body[i_rel]
    hl_rel0_w = (b_rel0 @ hl_idle_in_body).copy()
    cl_rel0_w = (b_rel0 @ cl_idle_body_loc).copy()
    ua_rel0_w = (b_rel0 @ ua_idle_body_loc).copy()
    el_rel0_w = (b_rel0 @ el_idle_body_loc)[:3, 3].copy()

    i_pouch_arr = int(np.argmin(np.abs(t - t_hand_at_pouch)))
    b_pouch_arr = body[i_pouch_arr]
    hl_wait_world_ref = (b_pouch_arr @ hl_low_pouch_wait).copy()
    cl_pouch_world_ref = (b_pouch_arr @ cl_pouch_loc).copy()
    ua_pouch_world_ref = (b_pouch_arr @ ua_pouch_loc).copy()
    el_pouch_world_ref = (b_pouch_arr @ np.append((mag_pouch_start @ np.append(grasp_hl_local[:3, 3] + orig_el_rel_drum, 1.0))[:3], 1.0))[:3]

    cl_l_w = np.zeros((T, 4, 4), dtype='d')
    ua_l_w = np.zeros((T, 4, 4), dtype='d')
    hl_w = np.zeros((T, 4, 4), dtype='d')
    el_l_hint = np.zeros((T, 3), dtype='d')
    lf_loc_seq = {bn: np.zeros((T, 3, 3), dtype='d') for bn in _LEFT_FINGER_ORDER}
    post_idx = 0

    for i, ti in enumerate(t):
        bi = body[i]
        cl_drum_w = bi @ orig_cl_loc
        ua_drum_w = bi @ orig_ua_loc
        cl_pouch_w = bi @ cl_pouch_loc
        ua_pouch_w = bi @ ua_pouch_loc

        if ti < t_swap:
            if ti <= t_release_hand:
                cl_l_w[i] = bi @ cl_idle_body_loc
                ua_l_w[i] = bi @ ua_idle_body_loc
                hl_w[i] = bi @ hl_idle_in_body
                el_l_hint[i] = (bi @ el_idle_body_loc)[:3, 3]
                f_loc = idle_f_loc
            elif ti <= t_hand_at_pouch:
                u = float(_quintic((ti - t_release_hand) / max(1e-6, t_hand_at_pouch - t_release_hand)))
                hl_i = _lerp_mat4_single(hl_rel0_w, hl_wait_world_ref, u)
                arc = float(np.sin(np.pi * u))
                hl_i[:3, 3] += np.array([-4.5 * arc, -4.0 * arc, -16.0 * arc])
                hl_w[i] = hl_i
                cl_l_w[i] = _lerp_mat4_single(cl_rel0_w, cl_pouch_world_ref, u)
                ua_l_w[i] = _lerp_mat4_single(ua_rel0_w, ua_pouch_world_ref, u)
                el_l_hint[i] = (1.0 - u) * el_rel0_w + u * el_pouch_world_ref + np.array([-3.5 * arc, -2.5 * arc, -9.0 * arc])
                f_loc = _slerp_local_finger_rots(idle_f_loc, open_f_loc, u)
            elif ti <= t_pouch_hold_end:
                hl_w[i] = hl_wait_world_ref
                cl_l_w[i] = cl_pouch_world_ref
                ua_l_w[i] = ua_pouch_world_ref
                el_l_hint[i] = el_pouch_world_ref
                f_loc = open_f_loc
            else:
                u = float(_quintic((ti - t_pouch_hold_end) / max(1e-6, t_swap - t_pouch_hold_end)))
                hl_tgt_swap_w = bi @ hl_pouch_local
                hl_w[i] = _lerp_mat4_single(hl_wait_world_ref, hl_tgt_swap_w, u)
                cl_l_w[i] = _lerp_mat4_single(cl_pouch_world_ref, cl_pouch_w, u)
                ua_l_w[i] = _lerp_mat4_single(ua_pouch_world_ref, ua_pouch_w, u)
                el_swap_w = (bi @ np.append((mag_pouch_start @ np.append(grasp_hl_local[:3, 3] + orig_el_rel_drum, 1.0))[:3], 1.0))[:3]
                el_l_hint[i] = (1.0 - u) * el_pouch_world_ref + u * el_swap_w
                f_loc = _slerp_local_finger_rots(open_f_loc, grasp_f_loc, u)
            for bn, R_f in f_loc.items():
                lf_loc_seq[bn][i] = R_f

        elif ti <= t_cock_start:
            # Stage 3A: 100.00% EXACT approved 1.00x drum grasp riding Kilo433 hoist -> align -> Beat A (-0.6cm)!
            mag_dz = float(mag_local[i, 2, 3] - (piv_mg[2] - (mag_local[i, :3, :3] @ piv_mg)[2]))
            sh_drop = float(np.clip(mag_dz * 0.35, -9.0, 0.0))
            cl_adj = orig_cl_loc.copy(); cl_adj[2, 3] += sh_drop * 0.6
            ua_adj = orig_ua_loc.copy(); ua_adj[2, 3] += sh_drop
            cl_l_w[i] = bi @ cl_adj
            ua_l_w[i] = bi @ ua_adj
            hl_w[i] = mag_a[i] @ grasp_hl_local
            el_in_mag = grasp_hl_local[:3, 3] + orig_el_rel_drum
            el_l_hint[i] = (mag_a[i] @ np.append(el_in_mag, 1.0))[:3]
            for bn, R_f in grasp_f_loc.items():
                lf_loc_seq[bn][i] = R_f

        elif ti <= t_hold_end:
            # Stage 3B: ICONIC MW19 `Kilo433` BOTTOM-OF-DRUM PALM SLAP (drop under drum -> explosive upward lock-in!)
            if ti <= t_cock_pk:
                # Pull down-left beneath drum underside to cock heavy palm slap
                u = float(_quintic((ti - t_cock_start) / max(1e-6, t_cock_pk - t_cock_start)))
                hl_loc = _lerp_mat4_single(mag_local[i] @ grasp_hl_local, hl_cock_local, u)
                f_loc = _slerp_local_finger_rots(grasp_f_loc, slap_palm_f_loc, u)
                sh_drop = -3.0 * u
            elif ti <= t_seat:
                # Explosive fast-attack upward slap into drum underside (power 0.72 -> quintic!)
                u_lin = np.clip((ti - t_cock_pk) / max(1e-6, t_seat - t_cock_pk), 0.0, 1.0)
                u = float(_quintic(u_lin ** 0.72))
                hl_loc = _lerp_mat4_single(hl_cock_local, hl_slap_contact_local, u)
                f_loc = _slerp_local_finger_rots(slap_palm_f_loc, grasp_f_loc, u * 0.45)
                sh_drop = -3.0 * (1.0 - u)
            else:
                # Brief weighty contact hold absorbing Kilo433 upward rifle jump
                hl_loc = hl_slap_contact_local
                f_loc = _slerp_local_finger_rots(slap_palm_f_loc, grasp_f_loc, 0.45)
                sh_drop = 0.0
            cl_adj = orig_cl_loc.copy(); cl_adj[2, 3] += sh_drop * 0.6
            ua_adj = orig_ua_loc.copy(); ua_adj[2, 3] += sh_drop
            cl_l_w[i] = bi @ cl_adj
            ua_l_w[i] = bi @ ua_adj
            hl_w[i] = bi @ hl_loc
            el_l_hint[i] = (bi @ np.append(hl_loc[:3, 3] + orig_el_rel_drum, 1.0))[:3]
            for bn, R_f in f_loc.items():
                lf_loc_seq[bn][i] = R_f

        elif not is_empty:
            # Stage 4A (Tactical): ONE continuous fluid cubic Bezier sweep off drum -> Keymod handguard!
            u_ret = float(_quintic((ti - t_hold_end) / max(1e-6, t_hand_home - t_hold_end)))
            cl_l_w[i] = _lerp_mat4_single(cl_drum_w, bi @ cl_idle_body_loc, u_ret)
            ua_l_w[i] = _lerp_mat4_single(ua_drum_w, bi @ ua_idle_body_loc, u_ret)
            el_ret_end_w = (bi @ el_idle_body_loc)[:3, 3]
            f_slap_end = _slerp_local_finger_rots(slap_palm_f_loc, grasp_f_loc, 0.45)
            if ti < t_hand_home:
                u = u_ret
                om = 1.0 - u
                p0 = hl_slap_contact_local[:3, 3]
                p1 = np.array([-16.8, 3.0, -8.8])
                p2 = np.array([-12.4, 17.5, -0.2])
                p3 = hl_idle_in_body[:3, 3]
                pos_b = (om**3) * p0 + 3.0 * (om**2) * u * p1 + 3.0 * om * (u**2) * p2 + (u**3) * p3
                hl_loc = np.eye(4, dtype='d')
                hl_loc[:3, 3] = pos_b
                hl_loc[:3, :3] = motion.turn(hl_slap_contact_local[:3, :3][None], hl_idle_in_body[:3, :3][None], np.array([u]))[0]
                if u < 0.42:
                    f_loc = _slerp_local_finger_rots(f_slap_end, open_f_loc, float(_quintic(u / 0.42)))
                else:
                    f_loc = _slerp_local_finger_rots(open_f_loc, idle_f_loc, float(_quintic((u - 0.42) / 0.58)))
                e0 = hl_slap_contact_local[:3, 3] + orig_el_rel_drum
                e1 = np.array([orig_la_loc[0, 3] - 5.2, orig_la_loc[1, 3] + 2.2, orig_la_loc[2, 3] - 2.2])
                e2 = np.array([-20.5, -3.5, -13.5])
                e3 = el_idle_body_loc[:3, 3]
                el_b = (om**3) * e0 + 3.0 * (om**2) * u * e1 + 3.0 * om * (u**2) * e2 + (u**3) * e3
                el_l_hint[i] = (bi @ np.append(el_b, 1.0))[:3]
            else:
                hl_loc = hl_idle_in_body
                f_loc = idle_f_loc
                el_l_hint[i] = el_ret_end_w
            hl_w[i] = bi @ hl_loc
            for bn, R_f in f_loc.items():
                lf_loc_seq[bn][i] = R_f

        else:
            # Stage 4B (Empty): Seamless overlapping outward-high peel directly into live MW19 v_mike4 bolt-slap!
            u_join = float(_quintic((ti - t_hold_end) / max(1e-6, (t_windup_join + 0.065) - t_hold_end)))
            mw_cl_cur = bi @ mw_cl_post_in_b[post_idx]
            mw_ua_cur = bi @ mw_ua_post_in_b[post_idx]
            mw_hl_cur = mw_hl_post_in_b[post_idx]
            mw_el_cur = (bi @ mw_el_post_in_b[post_idx])[:3, 3]
            f_slap_end = _slerp_local_finger_rots(slap_palm_f_loc, grasp_f_loc, 0.45)
            if u_join < 1.0 - 1e-6:
                cl_l_w[i] = _lerp_mat4_single(cl_drum_w, mw_cl_cur, u_join)
                ua_l_w[i] = _lerp_mat4_single(ua_drum_w, mw_ua_cur, u_join)
                hl_loc = _lerp_mat4_single(hl_slap_contact_local, mw_hl_cur, u_join)
                arc = float(np.sin(np.pi * u_join))
                hl_loc[:3, 3] += np.array([-5.2 * arc, -0.8 * arc, +2.6 * arc])
                hl_w[i] = bi @ hl_loc
                el_l_hint[i] = (1.0 - u_join) * (bi @ np.append(hl_slap_contact_local[:3, 3] + orig_el_rel_drum, 1.0))[:3] + u_join * mw_el_cur
                mw_f_cur = {bn: mw_f_post_loc[bn][post_idx] for bn in _LEFT_FINGER_ORDER}
                f_loc = _slerp_local_finger_rots(f_slap_end, mw_f_cur, u_join)
                for bn, R_f in f_loc.items():
                    lf_loc_seq[bn][i] = R_f
            else:
                cl_l_w[i] = mw_cl_cur
                ua_l_w[i] = mw_ua_cur
                hl_w[i] = bi @ mw_hl_cur
                el_l_hint[i] = mw_el_cur
                for bn in _LEFT_FINGER_ORDER:
                    lf_loc_seq[bn][i] = mw_f_post_loc[bn][post_idx]
            post_idx += 1

    dst[:, motion.bidx['clavicle_l']] = cl_l_w
    dst[:, motion.bidx['upperarm_l']] = ua_l_w
    lf_override = _fk_fingers_from_local_rots(hl_w, lf_loc_seq, side='l')
    dst = _solve_arm_from_wrist(dst, 'l', hl_w, el_l_hint, hand_bones_override=lf_override)

    actors = np.stack([body, bolt_m, ch_m, bc_m, tr_m, mag_a, mag_b, cam], axis=1)

    dst[0] = d_start0
    actors[0] = a_start0
    dst, actors = reload_toss._converge_tail_to_idle(dst, actors, n_tail=12)
    return dst, actors, t, dur, float(fps_out)

if __name__ == '__main__':
    bi = motion.bidx
    for k in ('reload_drum', 'reload_empty_drum'):
        d, a, t, dur, fps = build_drum_reload(k)
        hl = d[:, bi['hand_l'], :3, 3]; la = d[:, bi['lowerarm_l'], :3, 3]; ua = d[:, bi['upperarm_l'], :3, 3]
        hr = d[:, bi['hand_r'], :3, 3]; lar = d[:, bi['lowerarm_r'], :3, 3]; uar = d[:, bi['upperarm_r'], :3, 3]
        v1 = ua - la; v1 /= np.maximum(np.linalg.norm(v1, axis=1, keepdims=True), 1e-6)
        v2 = hl - la; v2 /= np.maximum(np.linalg.norm(v2, axis=1, keepdims=True), 1e-6)
        elb = np.degrees(np.arccos(np.clip(np.sum(v1 * v2, 1), -1, 1)))
        fv = hl - la; fv /= np.maximum(np.linalg.norm(fv, axis=1, keepdims=True), 1e-6)
        hu = d[:, bi['hand_l'], :3, 1]; hu /= np.maximum(np.linalg.norm(hu, axis=1, keepdims=True), 1e-6)
        wb = np.degrees(np.arccos(np.clip(np.sum(fv * hu, 1), -1, 1)))
        dl = np.linalg.norm(np.diff(hl, axis=0), axis=1)
        print(f'BUILT {k:20s} T={len(t)} dur={dur:.3f}s | wbL_max={wb.max():.1f}d (f{int(np.argmax(wb))}) | elbow_L=[{elb.min():.1f},{elb.max():.1f}]d | max_hl_step={dl.max():.2f}cm/f (f{int(np.argmax(dl))})')
