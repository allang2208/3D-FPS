"""Hybrid M4A1 Reload Builder (R4):
- Stage 1 (Mag-Flick Eject / 甩开弹夹卸下弹夹): Reuses ONLY the tactical mag-toss eject half
  from the existing project (M4HK416ReloadFix_20261214 V9 240Hz m4_base_reload / m4_base_reload_empty).
- Stage 2 (Fresh Mag Insert / Empty Reload + Bolt Catch Slap + Return): Uses the NEW MW19
  v_mike4 (2528829149) animations, bridged via smooth C2 quintic overlap with zero empty-arm flash,
  hand-locked incoming fresh magazine, and exact 0.000 cm start/end idle continuity."""
from pathlib import Path
import gzip, json, os
import numpy as np
from scipy.spatial.transform import Rotation
import motion

HERE = Path(__file__).resolve().parent
RELOAD_SRC_DIR = Path(os.environ.get(
    'FPS_M4_RELOAD_SRC',
    'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4HK416ReloadFix_20261214/AuthoredTracks240Hz_V9',
))

def _load_hier():
    for p in (HERE / 'sk_m4_infima_hier.json', motion.WORK / 'sk_m4_infima_hier.json'):
        if p.exists():
            return json.loads(p.read_text(encoding='utf8'))
    raise FileNotFoundError('Missing sk_m4_infima_hier.json')

_HIER = _load_hier()
_PARENTS = _HIER['parents']
_NAMES_INF = _HIER['names']
_IDX_INF = {n: i for i, n in enumerate(_NAMES_INF)}

_ORIENT = np.array(motion.meta['v9_bind_orientation'], dtype='d')
# R5: motion.bind is now open_bind (= _RCORR.T @ bind_closed), so _R_CONV = _ORIENT.T @ motion.bind!
_R_CONV = np.einsum('bij,bjk->bik', _ORIENT.swapaxes(-1, -2), motion.bind[:, :3, :3])

_F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
_R180Z = np.diag([-1.0, -1.0, 1.0, 1.0])

def _quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))

def _blend_mat4(A, B, w):
    out = A.copy()
    out[:, :3, :3] = motion.turn(A[:, :3, :3], B[:, :3, :3], w)
    out[:, :3, 3] = A[:, :3, 3] * (1.0 - w[:, None]) + B[:, :3, 3] * w[:, None]
    return out

def _blend_v9_arms_fk(dst_a, dst_b, w, sides=('l', 'r')):
    """Smoothly blend V9 arm/hand/finger matrices dst_a -> dst_b for chosen sides with weight w (N,)
    while re-enforcing exact 2-bone arm IK & FK finger segment lengths."""
    out = dst_a.copy()
    mask = w > 1e-6
    if not np.any(mask):
        return out
    wm = w[mask]
    side_bone_ids = [j for j, n in enumerate(motion.bones) if n[-1] in sides]
    for j in side_bone_ids:
        out[mask, j, :3, :3] = motion.turn(dst_a[mask, j, :3, :3], dst_b[mask, j, :3, :3], wm)
        out[mask, j, :3, 3] = dst_a[mask, j, :3, 3] * (1.0 - wm[:, None]) + dst_b[mask, j, :3, 3] * wm[:, None]

    for side in sides:
        jc = motion.bidx[f'clavicle_{side}']
        ju = motion.bidx[f'upperarm_{side}']
        jl = motion.bidx[f'lowerarm_{side}']
        jh = motion.bidx[f'hand_{side}']
        L_ua = motion.L_V9[f'lowerarm_{side}']
        L_la = motion.L_V9[f'hand_{side}']

        u_pos = out[mask, ju, :3, 3]
        w_pos = out[mask, jh, :3, 3]
        e_pole = out[mask, jl, :3, 3]
        d_sw = motion.norm(w_pos - u_pos)
        overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.992)
        u_eff = u_pos + motion.unit(w_pos - u_pos) * overflow[:, None]
        e_pos, w_eff = motion.solve_2bone_ik(u_eff, w_pos, e_pole, L_ua, L_la)

        out[mask, ju, :3, 3] = u_eff
        out[mask, jl, :3, 3] = e_pos
        out[mask, jh, :3, 3] = w_eff
        out[mask, jc, :3, :3] = motion.between(out[mask, jc, :3, 1], u_eff - out[mask, jc, :3, 3]) @ out[mask, jc, :3, :3]
        out[mask, ju, :3, :3] = motion.between(out[mask, ju, :3, 1], e_pos - u_eff) @ out[mask, ju, :3, :3]
        out[mask, jl, :3, :3] = motion.between(out[mask, jl, :3, 1], w_eff - e_pos) @ out[mask, jl, :3, :3]

        for prefix, p_j, c_j, p_p, c_p in [('upperarm', ju, jl, u_eff, e_pos), ('lowerarm', jl, jh, e_pos, w_eff)]:
            seg_d = motion.unit(c_p - p_p)
            for t_name in ('01', '02'):
                tj = motion.bidx[f'{prefix}_twist_{t_name}_{side}']
                ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[p_j, :3, 3]) / motion.norm(motion.bind[c_j, :3, 3] - motion.bind[p_j, :3, 3])
                out[mask, tj, :3, 3] = p_p + ratio * (c_p - p_p)
                out[mask, tj, :3, :3] = motion.between(out[mask, tj, :3, 1], seg_d) @ out[mask, tj, :3, :3]

        for key in ('index', 'middle', 'ring', 'pinky'):
            mj = motion.bidx[f'{key}_metacarpal_{side}']
            out[mask, mj, :3, 3] = (out[mask, jh] @ motion.V9_PAR_LOCAL[f'{key}_metacarpal_{side}'])[:, :3, 3]
        for key in ('thumb', 'index', 'middle', 'ring', 'pinky'):
            for seg_i, seg in enumerate(('01', '02', '03')):
                fj = motion.bidx[f'{key}_{seg}_{side}']
                pj = motion.bind_parents[fj]
                if seg_i == 0:
                    out[mask, fj, :3, 3] = (out[mask, pj] @ motion.V9_PAR_LOCAL[f'{key}_{seg}_{side}'])[:, :3, 3]
                else:
                    L_seg = motion.L_V9[f'{key}_{seg}_{side}']
                    out[mask, fj, :3, 3] = out[mask, pj, :3, 3] + out[mask, pj, :3, 1] * L_seg
    return out

def _decode_project_eject(is_empty, fps_out=60.0):
    """Decode existing project V9 240Hz mag-toss reload into M4A1 MW19 idle coordinate frame."""
    fname = 'm4_base_reload_empty.json.gz' if is_empty else 'm4_base_reload.json.gz'
    d = json.load(gzip.open(RELOAD_SRC_DIR / fname, 'rt', encoding='utf8'))
    src_fps = float(d['fps'])
    dur = float(d['play_length'])
    loc = np.asarray(d['local'], dtype='d')

    n_out = int(round(dur * fps_out)) + 1
    t_out = np.linspace(0.0, dur, n_out)
    k_idx = np.clip(np.round(t_out * src_fps).astype(int), 0, len(loc) - 1)
    L_sub = loc[k_idx]
    T, B, _ = L_sub.shape

    W_ue = np.zeros((T, B, 4, 4), dtype='d')
    W_ue[:, :, 3, 3] = 1.0
    for b in range(B):
        t = L_sub[:, b, :3]
        q = L_sub[:, b, 3:7]
        q = q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
        s = L_sub[:, b, 7:10]
        R = Rotation.from_quat(q).as_matrix()
        M = np.zeros((T, 4, 4), dtype='d'); M[:, 3, 3] = 1.0
        M[:, :3, :3] = R * s[:, None, :]
        M[:, :3, 3] = t
        p = _PARENTS[b]
        W_ue[:, b] = M if p < 0 else W_ue[:, p] @ M

    W_bl = np.empty_like(W_ue)
    for b in range(B):
        W_b = W_ue[:, b].copy()
        col_n = np.linalg.norm(W_b[:, :3, :3], axis=1, keepdims=True)
        W_b[:, :3, :3] /= np.maximum(col_n, 1e-12)
        W_bl[:, b] = _F_FLIP @ W_b @ _F_FLIP

    c_idle = motion.make_clip('idle_empty' if is_empty else 'idle')
    dst_idle0, act_idle0, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    body_idle = act_idle0[0, 0]
    cam_idle = act_idle0[0, 7]
    mscale = float(motion.load_cal()['model_scale'])

    wpn_bl = W_bl[:, _IDX_INF['WPN_root']] @ _R180Z
    T_align = body_idle @ np.linalg.inv(wpn_bl[0])
    body = T_align @ wpn_bl

    dst = np.zeros((T, len(motion.bones), 4, 4), dtype='d')
    dst[:, :, 3, 3] = 1.0
    for j, bn in enumerate(motion.bones):
        M_j = T_align @ W_bl[:, _IDX_INF[bn]]
        dst[:, j, :3, :3] = M_j[:, :3, :3] @ _R_CONV[j]
        dst[:, j, :3, 3] = M_j[:, :3, 3]

    # Seamless entry blend (0.00..0.16s) from MW19 R2 tight-grip idle into project mag-flick prep
    dst_idle_rel0 = np.linalg.inv(body_idle)[None] @ dst_idle0[0]
    dst_target_start = body[:, None] @ dst_idle_rel0[None]
    w_in = 1.0 - _quintic(t_out / 0.16)
    dst = _blend_v9_arms_fk(dst, dst_target_start, w_in)

    if is_empty:
        idle_bolt_y = float((np.linalg.inv(act_idle0[0, 0]) @ act_idle0[0, 1])[1, 3])
        bolt_m = body @ motion.mat(p=np.array([0.0, idle_bolt_y, 0.0]))
    else:
        bolt_m = body.copy()

    bc_rel_all = np.linalg.inv(wpn_bl) @ (W_bl[:, _IDX_INF['WPN_BoltCatch']] @ _R180Z)
    dr_bc = bc_rel_all[:, :3, :3] @ bc_rel_all[-1, :3, :3].T
    piv_bc = motion.M4_PIVOTS['WPN_BoltCatch'] * mscale
    bc_m = body @ motion.mat(dr_bc, piv_bc - motion.mv(dr_bc, piv_bc))
    ch_m = body.copy()
    tr_m = body.copy()

    mg_rel_all = np.linalg.inv(wpn_bl) @ (W_bl[:, _IDX_INF['WPN_SOCKET_Magazine']] @ _R180Z)
    mg_rel0 = mg_rel_all[0]
    mg_d_rot = mg_rel_all[:, :3, :3] @ mg_rel0[:3, :3].T
    piv_mg = motion.M4_PIVOTS['WPN_SOCKET_Magazine'] * mscale
    mg_d_pos = (mg_rel_all[:, :3, 3] - mg_rel0[:3, 3]) * mscale
    mag_a = body @ motion.mat(mg_d_rot, piv_mg + mg_d_pos - motion.mv(mg_d_rot, piv_mg))
    mag_b = body @ motion.mat(p=np.array([0.0, 0.0, -200.0]))

    t_pk = 0.39 if is_empty else 0.50
    a_p = _quintic((t_out - (t_pk - 0.14)) / 0.14)
    b_p = 1.0 - _quintic((t_out - t_pk) / 0.22)
    env = a_p * b_p * _quintic(t_out / 0.10)
    R_cam = Rotation.from_euler('xyz', np.stack([1.15 * env, np.zeros_like(env), -1.70 * env], axis=-1), degrees=True).as_matrix()
    cam = np.broadcast_to(cam_idle, (T, 4, 4)).copy()
    cam[:, :3, :3] = np.einsum('ij,tjk->tik', cam_idle[:3, :3], R_cam)

    actors = np.stack([body, bolt_m, ch_m, bc_m, tr_m, mag_a, mag_b, cam], axis=1)
    return dst, actors

def _sample_mw19_clip(key, fps_out=60.0):
    c = motion.make_clip(key)
    n60 = max(2, round(c.duration * fps_out) + 1)
    t = np.linspace(0.0, c.duration, n60)
    dst, acts, _, _ = motion.get_clip(c, t)
    return dst, acts, t

def _splice_eject_to_insert(dst1, act1, dst2, act2, n_ov, keep_tossed_until, fresh_mag_from):
    """Smooth C2 splice from Project mag-flick eject (Stage 1) -> MW19 fresh mag insert (Stage 2).
    - Keeps left hand naturally low off-screen during Stage 1 mag-flick so it NEVER sweeps empty
      across the lower-left viewport; rises cleanly into view already holding the MW19 fresh mag!
    - Locks incoming fresh magazine rigidly to left hand during the final frames of the overlap."""
    a1_pre, d1_pre = act1[:-n_ov].copy(), dst1[:-n_ov].copy()
    a1_ov, d1_ov = act1[-n_ov:].copy(), dst1[-n_ov:].copy()
    a2_ov, d2_ov = act2[:n_ov].copy(), dst2[:n_ov].copy()
    a2_post, d2_post = act2[n_ov:].copy(), dst2[n_ov:].copy()

    # Pre-guide Stage 1's off-screen left arm gently from its deep -98cm drop toward MW19's
    # off-screen pouch-grab ready pose (just below viewport) so hand_l velocity stays silky smooth!
    hl_idx = motion.bidx['hand_l']
    # Build target off-screen left-arm pose = Stage 2 frame 0 expressed in Stage 1 body frame
    d2_0_in_b1_pre = a1_pre[:, 0][:, None] @ (np.linalg.inv(a2_ov[0, 0])[None] @ d2_ov[0])[None]
    # Shift that target 12 cm lower while still off-screen so forearm stays completely below frame!
    d2_0_low_pre = d2_0_in_b1_pre.copy()
    d2_0_low_pre[:, :, 2, 3] -= 12.0
    n_pre = len(d1_pre)
    # Start guiding off-screen left hand smoothly once it leaves the handguard (~f16)
    w_pre_l = _quintic((np.arange(n_pre) - 15.0) / max(1.0, (n_pre - 16.0)))
    d1_pre = _blend_v9_arms_fk(d1_pre, d2_0_low_pre, w_pre_l, sides=('l',))

    # Same low start for overlap left arm so there is 0.00 cm jump at the pre->ov boundary!
    d2_0_low_ov = a1_ov[:, 0][:, None] @ (np.linalg.inv(a2_ov[0, 0])[None] @ d2_ov[0])[None]
    d2_0_low_ov[:, :, 2, 3] -= 12.0
    d1_ov = _blend_v9_arms_fk(d1_ov, d2_0_low_ov, np.ones(n_ov), sides=('l',))

    w = _quintic(np.linspace(0.0, 1.0, n_ov))
    # Delay left-arm rise slightly so left hand stays completely below screen until fresh mag is gripped!
    w_l = _quintic(np.clip((np.linspace(0.0, 1.0, n_ov) - 0.18) / 0.82, 0.0, 1.0))

    body_ov = _blend_mat4(a1_ov[:, 0], a2_ov[:, 0], w)
    cam_ov = _blend_mat4(a1_ov[:, 7], a2_ov[:, 7], w)

    # Blend right arm (anchored to gun) with w, left arm (rising from off-screen) with w_l
    d1_rel = np.linalg.inv(a1_ov[:, 0])[:, None] @ d1_ov
    d2_rel = np.linalg.inv(a2_ov[:, 0])[:, None] @ d2_ov
    d1_in_b = body_ov[:, None] @ d1_rel
    d2_in_b = body_ov[:, None] @ d2_rel
    d_ov = _blend_v9_arms_fk(d1_in_b, d2_in_b, w, sides=('r',))
    d_ov = _blend_v9_arms_fk(d_ov, d2_in_b, w_l, sides=('l',))

    act_ov = np.zeros_like(a1_ov)
    act_ov[:, 0] = body_ov
    act_ov[:, 7] = cam_ov
    for pi in (1, 2, 3, 4):
        p1_loc = np.linalg.inv(a1_ov[:, 0]) @ a1_ov[:, pi]
        p2_loc = np.linalg.inv(a2_ov[:, 0]) @ a2_ov[:, pi]
        act_ov[:, pi] = body_ov @ _blend_mat4(p1_loc, p2_loc, w)

    # MagazineA: keep Project's tossed mag flying out until off-screen, hide during swap,
    # then lock MW19's fresh mag RIGIDLY to the blended left hand so zero hand-to-mag slip!
    for i in range(n_ov):
        if i < keep_tossed_until:
            m1_loc = np.linalg.inv(a1_ov[i, 0]) @ a1_ov[i, 5]
            act_ov[i, 5] = body_ov[i] @ m1_loc
        elif i >= fresh_mag_from:
            # Anchor incoming fresh mag to actual blended left hand d_ov[i, hl_idx]!
            m2_in_hl = np.linalg.inv(d2_ov[i, hl_idx]) @ a2_ov[i, 5]
            act_ov[i, 5] = d_ov[i, hl_idx] @ m2_in_hl
        else:
            act_ov[i, 5] = body_ov[i] @ motion.mat(p=np.array([0.0, 0.0, -200.0]))

    act_ov[:, 6] = body_ov @ motion.mat(p=np.array([0.0, 0.0, -200.0]))
    dst_out = np.concatenate([d1_pre, d_ov, d2_post], axis=0)
    act_out = np.concatenate([a1_pre, act_ov, a2_post], axis=0)
    act_out[:, 6] = act_out[:, 0] @ motion.mat(p=np.array([0.0, 0.0, -200.0]))
    return dst_out, act_out

def _splice_seated_return(dst1, act1, dst2, act2, n_ov):
    """Smooth C2 splice from seated mag (Stage 2A) -> MW19 snappy handguard return (Stage 2B)."""
    a1_pre, d1_pre = act1[:-n_ov], dst1[:-n_ov]
    a1_ov, d1_ov = act1[-n_ov:], dst1[-n_ov:]
    a2_ov, d2_ov = act2[:n_ov], dst2[:n_ov]
    a2_post, d2_post = act2[n_ov:], dst2[n_ov:]

    w = _quintic(np.linspace(0.0, 1.0, n_ov))
    body_ov = _blend_mat4(a1_ov[:, 0], a2_ov[:, 0], w)
    cam_ov = _blend_mat4(a1_ov[:, 7], a2_ov[:, 7], w)
    d1_in_b = body_ov[:, None] @ (np.linalg.inv(a1_ov[:, 0])[:, None] @ d1_ov)
    d2_in_b = body_ov[:, None] @ (np.linalg.inv(a2_ov[:, 0])[:, None] @ d2_ov)
    d_ov = _blend_v9_arms_fk(d1_in_b, d2_in_b, w)

    act_ov = np.zeros_like(a1_ov)
    act_ov[:, 0] = body_ov
    act_ov[:, 7] = cam_ov
    for pi in (1, 2, 3, 4, 5):
        act_ov[:, pi] = body_ov.copy()  # closed bolt & seated MagazineA
    act_ov[:, 6] = body_ov @ motion.mat(p=np.array([0.0, 0.0, -200.0]))

    dst_out = np.concatenate([d1_pre, d_ov, d2_post], axis=0)
    act_out = np.concatenate([a1_pre, act_ov, a2_post], axis=0)
    act_out[len(d1_pre):, 5] = act_out[len(d1_pre):, 0].copy()
    act_out[:, 6] = act_out[:, 0] @ motion.mat(p=np.array([0.0, 0.0, -200.0]))
    return dst_out, act_out

def _converge_tail_to_idle(dst, acts, n_tail=10):
    """Ensure exact 0.0000 cm / 0.000 deg end-frame match to MW19 R2 idle."""
    c_idle = motion.make_clip('idle')
    d_i, a_i, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    w = _quintic(np.linspace(0.0, 1.0, n_tail))
    a_t = acts[-n_tail:].copy()
    d_t = dst[-n_tail:].copy()
    tgt_b = np.broadcast_to(a_i[0, 0], (n_tail, 4, 4)).copy()
    tgt_c = np.broadcast_to(a_i[0, 7], (n_tail, 4, 4)).copy()
    body_new = _blend_mat4(a_t[:, 0], tgt_b, w)
    cam_new = _blend_mat4(a_t[:, 7], tgt_c, w)
    d_rel_cur = np.linalg.inv(a_t[:, 0])[:, None] @ d_t
    d_rel_tgt = np.linalg.inv(a_i[0, 0])[None] @ d_i[0]
    d_new = _blend_v9_arms_fk(body_new[:, None] @ d_rel_cur, body_new[:, None] @ d_rel_tgt[None], w)
    acts_out = acts.copy(); dst_out = dst.copy()
    dst_out[-n_tail:] = d_new
    for pi in (1, 2, 3, 4, 5):
        p_loc = np.linalg.inv(a_t[:, 0]) @ a_t[:, pi]
        acts_out[-n_tail:, pi] = body_new @ p_loc
    acts_out[-n_tail:, 0] = body_new
    acts_out[-n_tail:, 7] = cam_new
    acts_out[-n_tail:, 6] = body_new @ motion.mat(p=np.array([0.0, 0.0, -200.0]))
    return dst_out, acts_out

def build_toss_reload(key, fps_out=60.0):
    """Build hybrid 60 Hz M4A1 reload or reload_empty:
      - Stage 1: Existing project's mag-flick toss eject ONLY
      - Stage 2: New MW19 v_mike4 fresh single-mag insert + lock (+ MW19 bolt slap if empty) + idle return.
    Returns (dst (T,54,4,4), actors (T,8,4,4), times (T,), dur, src_fps)."""
    is_empty = (key == 'reload_empty')
    dst_p, act_p = _decode_project_eject(is_empty=is_empty, fps_out=fps_out)
    dst_m_emp, act_m_emp, _ = _sample_mw19_clip('reload_empty', fps_out=fps_out)

    if is_empty:
        # Stage 1: Project empty mag-flick f0..f43 (tossed mag flies out f20..f28, exits screen f28)
        # Stage 2: MW19 reload_empty f44..f162 (fresh mag held cleanly from f48+, seats f84, MW19 slap f110..f114, idle f162)
        # Overlap = 18 frames (Project f26..f43 <-> MW19 f44..f61):
        #   i=0..2 (f26..f28): tossed mag exits top-right
        #   i=3..4 (f29..f30): parked off-screen during clean swap
        #   i=5+   (f31+, MW19 f49+): fresh MW19 mag locked rigidly to rising left hand!
        n_ov = 18
        dst_out, act_out = _splice_eject_to_insert(
            dst_p[:44], act_p[:44], dst_m_emp[44:], act_m_emp[44:],
            n_ov=n_ov, keep_tossed_until=3, fresh_mag_from=5,
        )
    else:
        # Stage 1: Project tactical mag-flick f0..f51 (tossed mag flies out f28..f36, exits screen f36)
        # Stage 2A: MW19 fresh single-mag insert & seat (MW19 reload_empty f44..f96, bolt forced CLOSED 0.00cm)
        # Stage 2B: MW19 snappy return from seated mag to Keymod handguard (MW19 reload f118..f150, NO bolt slap!)
        dst_m_tac, act_m_tac, _ = _sample_mw19_clip('reload', fps_out=fps_out)

        dst_2a = dst_m_emp[44:97].copy()
        act_2a = act_m_emp[44:97].copy()
        act_2a[:, 1] = act_2a[:, 0].copy()  # WPN_bolt closed
        act_2a[:, 3] = act_2a[:, 0].copy()  # WPN_BoltCatch static

        n_ov1 = 18
        dst_12, act_12 = _splice_eject_to_insert(
            dst_p[:52], act_p[:52], dst_2a, act_2a,
            n_ov=n_ov1, keep_tossed_until=3, fresh_mag_from=5,
        )

        dst_2b = dst_m_tac[118:].copy()
        act_2b = act_m_tac[118:].copy()
        act_2b[:, 5] = act_2b[:, 0].copy()
        act_2b[:, 6] = act_2b[:, 0] @ motion.mat(p=np.array([0.0, 0.0, -200.0]))

        dst_out, act_out = _splice_seated_return(dst_12, act_12, dst_2b, act_2b, n_ov=10)

    dst_out, act_out = _converge_tail_to_idle(dst_out, act_out, n_tail=10)
    T = len(dst_out)
    dur = (T - 1) / float(fps_out)
    t_out = np.linspace(0.0, dur, T)
    return dst_out, act_out, t_out, dur, 60.0
