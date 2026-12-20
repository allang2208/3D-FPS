"""R6 -> current ASH-12 skeleton. Reuse the project two-bone IK and Manny twist solver."""
from support_fit import *
import motion, math
from scipy.spatial.transform import Rotation
PROBE=json.loads((OUT/'rigs.json').read_text('utf8'))
R_CONV=np.array(m.meta['v9_bind_orientation']).swapaxes(-1,-2) @ m.bind[:,:3,:3]
R_CONV_T=R_CONV.swapaxes(-1,-2)
F_FLIP=np.diag([1.,-1.,1.,1.])
def make_mat4(pos, quat_xyzw, scl=(1.0, 1.0, 1.0)):
    M = np.eye(4, dtype='d')
    q = np.asarray(quat_xyzw, dtype='d')
    q = q / max(np.linalg.norm(q), 1e-12)
    M[:3, :3] = Rotation.from_quat(q).as_matrix() * np.asarray(scl, dtype='d')[None, :]
    M[:3, 3] = np.asarray(pos, dtype='d')
    return M

def mat4_to_trs(M):
    t = M[..., :3, 3]
    A = M[..., :3, :3]
    s = np.linalg.norm(A, axis=-2)
    s = np.maximum(s, 1e-8)
    R = A / s[..., None, :]
    det = np.linalg.det(R)
    neg = det < 0
    if np.any(neg):
        R[neg, :, 0] *= -1.0
        s[neg, 0] *= -1.0
    q = Rotation.from_matrix(R.reshape(-1, 3, 3)).as_quat().reshape(M.shape[:-2] + (4,))
    if q.ndim == 2 and len(q) > 1:
        for k in range(1, len(q)):
            if np.dot(q[k - 1], q[k]) < 0.0:
                q[k] = -q[k]
    return t, q, s

WPN_CHILD_BONES = (
    'WPN_SOCKET_Magazine', 'WPN_Trigger', 'WPN_bolt',
    'WPN_RearSight', 'WPN_FrontSight', 'WPN_SOCKET_Muzzle',
    'WPN_SOCKET_Eject', 'WPN_ChargingHandle', 'WPN_BoltCatch',
)

def load_skel_ref(mesh_key):
    m = PROBE['meshes'][mesh_key]
    names = m['all_bones']
    idx = {n: i for i, n in enumerate(names)}
    parents = [idx[m['bones'][n]['parent']] if m['bones'][n]['parent'] in idx else -1 for n in names]
    L_ref = np.zeros((len(names), 4, 4), dtype='d')
    G_ref = np.zeros((len(names), 4, 4), dtype='d')
    for i, n in enumerate(names):
        bd = m['bones'][n]
        L_ref[i] = make_mat4(bd['l_pos'], bd['l_rot'], bd['l_scl'])
        p = parents[i]
        G_ref[i] = L_ref[i] if p < 0 else (G_ref[p] @ L_ref[i])
    L_wpn_rest=L_ref.copy()
    return names,idx,parents,L_ref,G_ref,L_wpn_rest

def solve_arm_ik_bl(dst, side, hand_target_pos, hand_target_rot=None, weight=None):
    """Exact 2-bone arm IK + bind-frame twist + FK finger carry in Blender cm space."""
    T = len(dst)
    if weight is None:
        weight = np.ones(T, dtype='d')
    w = np.clip(np.asarray(weight, dtype='d'), 0.0, 1.0)
    mask = w > 1e-6
    if not np.any(mask):
        return dst
    out = dst.copy()
    wm = w[mask]

    jc = motion.bidx[f'clavicle_{side}']
    ju = motion.bidx[f'upperarm_{side}']
    jl = motion.bidx[f'lowerarm_{side}']
    jh = motion.bidx[f'hand_{side}']
    L_ua = motion.L_V9[f'lowerarm_{side}']
    L_la = motion.L_V9[f'hand_{side}']

    finger_ids = [
        motion.bidx[f'{key}_metacarpal_{side}'] for key in ('index', 'middle', 'ring', 'pinky')
    ] + [
        motion.bidx[f'{key}_{seg}_{side}']
        for key in ('thumb', 'index', 'middle', 'ring', 'pinky')
        for seg in ('01', '02', '03')
    ]
    inv_h0 = np.linalg.inv(dst[mask, jh])
    finger_rel = inv_h0[:, None] @ dst[np.ix_(mask, finger_ids)]

    orig_h_pos = dst[mask, jh, :3, 3]
    orig_h_rot = dst[mask, jh, :3, :3]
    tgt_pos = orig_h_pos * (1.0 - wm[:, None]) + hand_target_pos[mask] * wm[:, None]
    tgt_rot = motion.turn(orig_h_rot, hand_target_rot[mask], wm) if hand_target_rot is not None else orig_h_rot

    u_pos = dst[mask, ju, :3, 3].copy()
    e_pole = dst[mask, jl, :3, 3].copy()
    d_sw = motion.norm(tgt_pos - u_pos)
    overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
    u_eff = u_pos + motion.unit(tgt_pos - u_pos) * overflow[:, None]
    e_pos, w_eff = motion.solve_2bone_ik(u_eff, tgt_pos, e_pole, L_ua, L_la)

    out[mask, ju, :3, 3] = u_eff
    out[mask, jl, :3, 3] = e_pos
    out[mask, jh, :3, 3] = w_eff
    out[mask, jh, :3, :3] = tgt_rot

    out[mask, jc, :3, :3] = motion.between(dst[mask, jc, :3, 1], u_eff - dst[mask, jc, :3, 3]) @ dst[mask, jc, :3, :3]
    out[mask, ju, :3, :3] = motion.between(dst[mask, ju, :3, 1], e_pos - u_eff) @ dst[mask, ju, :3, :3]
    out[mask, jl, :3, :3] = motion.between(dst[mask, jl, :3, 1], w_eff - e_pos) @ dst[mask, jl, :3, :3]

    R_h_to_l = tgt_rot @ (motion.bind[jh, :3, :3].T @ motion.bind[jl, :3, :3])
    seg_l = motion.unit(w_eff - e_pos)
    R_end_l = motion.between(R_h_to_l[:, :, 1], seg_l) @ R_h_to_l
    for prefix, p_j, c_j, p_p, c_p in [('upperarm', ju, jl, u_eff, e_pos), ('lowerarm', jl, jh, e_pos, w_eff)]:
        seg_d = motion.unit(c_p - p_p)
        R_par = out[mask, p_j, :3, :3]
        for t_name in ('01', '02'):
            tj = motion.bidx[f'{prefix}_twist_{t_name}_{side}']
            ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[p_j, :3, 3]) / motion.norm(motion.bind[c_j, :3, 3] - motion.bind[p_j, :3, 3])
            out[mask, tj, :3, 3] = p_p + ratio * (c_p - p_p)
            R_base = R_par @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_base = motion.between(R_base[:, :, 1], seg_d) @ R_base
            if prefix == 'lowerarm':
                frac = (2.0 / 3.0) if t_name == '01' else (1.0 / 3.0)
                R_tgt = R_end_l @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
                R_tgt = motion.between(R_tgt[:, :, 1], seg_d) @ R_tgt
                out[mask, tj, :3, :3] = motion.turn(R_base, R_tgt, np.full(len(wm), frac))
            else:
                out[mask, tj, :3, :3] = R_base

    out[np.ix_(mask, finger_ids)] = out[mask, jh][:, None] @ finger_rel
    return out

def _make_from_xz(X, Z):
    nx = X / max(np.linalg.norm(X), 1e-12)
    ny = np.cross(Z, nx)
    ny_n = np.linalg.norm(ny)
    if ny_n < 1e-10:
        return None
    ny /= ny_n
    nz = np.cross(nx, ny)
    nz /= max(np.linalg.norm(nz), 1e-12)
    return np.stack([nx, ny, nz], axis=1)

def _find_between_vecs(a, b):
    a = a / max(np.linalg.norm(a), 1e-12)
    b = b / max(np.linalg.norm(b), 1e-12)
    c = np.cross(a, b)
    s = np.linalg.norm(c)
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-10:
        if d > 0.0:
            return np.eye(3, dtype='d')
        perp = np.cross(a, np.array([1.0, 0.0, 0.0]))
        if np.linalg.norm(perp) < 1e-4:
            perp = np.cross(a, np.array([0.0, 1.0, 0.0]))
        perp /= np.linalg.norm(perp)
        return Rotation.from_rotvec(perp * np.pi).as_matrix()
    return Rotation.from_rotvec((c / s) * np.arctan2(s, d)).as_matrix()

def relax_left_wrist_swivel_ue(G_ue, idx, w_hg, soft_deg=44.0, max_swivel_deg=42.0):
    bu = idx['upperarm_l']; bl = idx['lowerarm_l']; bh = idx['hand_l']; bm = idx['middle_01_l']
    T = len(G_ue)
    cos_tgt = math.cos(math.radians(soft_deg))
    max_rad = math.radians(max_swivel_deg)
    for t in range(T):
        w = float(w_hg[t])
        if w <= 1e-4:
            continue
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]; M = G_ue[t, bm, :3, 3]
        vh = M - H; vh_n = np.linalg.norm(vh)
        axis = H - A; ax_n = np.linalg.norm(axis)
        if vh_n < 1e-6 or ax_n < 1e-6:
            continue
        vh /= vh_n; axis /= ax_n
        vf0 = H - E; vf0_n = np.linalg.norm(vf0)
        if vf0_n < 1e-6:
            continue
        c0 = float(np.clip(np.dot(vf0 / vf0_n, vh), -1.0, 1.0))
        if c0 >= cos_tgt:
            continue
        best_psi = 0.0; best_c = c0; u0 = E - A
        Ep = A + Rotation.from_rotvec(axis * math.radians(4.0)).as_matrix() @ u0
        Em = A + Rotation.from_rotvec(axis * math.radians(-4.0)).as_matrix() @ u0
        cp = float(np.dot((H - Ep) / max(np.linalg.norm(H - Ep), 1e-9), vh))
        cm = float(np.dot((H - Em) / max(np.linalg.norm(H - Em), 1e-9), vh))
        sgn = 1.0 if cp >= cm else -1.0
        lo, hi = 0.0, max_rad
        E_hi = A + Rotation.from_rotvec(axis * (sgn * hi)).as_matrix() @ u0
        c_hi = float(np.dot((H - E_hi) / max(np.linalg.norm(H - E_hi), 1e-9), vh))
        if c_hi <= cos_tgt:
            for k in range(1, 22):
                psi = (k / 21.0) * max_rad
                Ek = A + Rotation.from_rotvec(axis * (sgn * psi)).as_matrix() @ u0
                ck = float(np.dot((H - Ek) / max(np.linalg.norm(H - Ek), 1e-9), vh))
                if ck > best_c:
                    best_c = ck; best_psi = psi
        else:
            for _ in range(14):
                mid = 0.5 * (lo + hi)
                Emid = A + Rotation.from_rotvec(axis * (sgn * mid)).as_matrix() @ u0
                cmid = float(np.dot((H - Emid) / max(np.linalg.norm(H - Emid), 1e-9), vh))
                if cmid >= cos_tgt:
                    hi = mid
                else:
                    lo = mid
            best_psi = hi
        if best_psi > 1e-5:
            G_ue[t, bl, :3, 3] = A + Rotation.from_rotvec(axis * (sgn * best_psi * w)).as_matrix() @ u0

def enforce_ue_arm_twist(G_ue, idx, G_ref, side):
    bu = idx[f'upperarm_{side}']; bu1 = idx[f'upperarm_twist_01_{side}']; bu2 = idx[f'upperarm_twist_02_{side}']
    bl = idx[f'lowerarm_{side}']; bl2 = idx[f'lowerarm_twist_02_{side}']; bl1 = idx[f'lowerarm_twist_01_{side}']
    bh = idx[f'hand_{side}']
    def unit_R(M):
        return M[:3, :3] / np.maximum(np.linalg.norm(M[:3, :3], axis=0, keepdims=True), 1e-12)
    R_ref = {b: unit_R(G_ref[b]) for b in (bu, bu1, bu2, bl, bl2, bl1, bh)}
    P_ref = {b: G_ref[b, :3, 3] for b in (bu, bu1, bu2, bl, bl2, bl1, bh)}
    U0 = P_ref[bl] - P_ref[bu]; F0 = P_ref[bh] - P_ref[bl]
    U0_u = U0 / np.linalg.norm(U0)
    BindForearmFrame = _make_from_xz(F0, np.cross(U0, F0))
    stations, offsets = {}, {}
    for b, orig, axis in [(bu1, P_ref[bu], U0), (bu2, P_ref[bu], U0), (bl2, P_ref[bl], F0), (bl1, P_ref[bl], F0)]:
        st = float(np.dot(P_ref[b] - orig, axis) / np.dot(axis, axis))
        stations[b] = st
        offsets[b] = P_ref[b] - orig - st * axis

    T = len(G_ue)
    Dl_list, Fa_list, U_list, F_list = [None] * T, [None] * T, [None] * T, [None] * T
    total_rad = np.zeros(T, dtype='d')
    last_n = np.cross(U0, F0); last_n /= max(np.linalg.norm(last_n), 1e-12)
    for t in range(T):
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]
        U = E - A; F = H - E; Fa = F / max(np.linalg.norm(F), 1e-9)
        c = np.cross(U, F)
        if np.linalg.norm(c) < 1e-4:
            c = last_n - np.dot(last_n, Fa) * Fa
            if np.linalg.norm(c) < 1e-4:
                c = np.cross(Fa, np.array([0.0, 0.0, 1.0]))
        last_n = c / max(np.linalg.norm(c), 1e-12)
        Dl = _make_from_xz(F, last_n) @ BindForearmFrame.T
        R_h = unit_R(G_ue[t, bh])
        R_rel = (R_h @ R_ref[bh].T) @ Dl.T
        q = Rotation.from_matrix(R_rel).as_quat()
        if q[3] < 0.0:
            q = -q
        total_rad[t] = 2.0 * np.arctan2(float(np.dot(q[:3], Fa)), float(q[3]))
        Dl_list[t] = Dl; Fa_list[t] = Fa; U_list[t] = U; F_list[t] = F

    if T > 1:
        total_rad = np.unwrap(total_rad)
        total_rad -= np.round(total_rad[0] / (2.0 * np.pi)) * (2.0 * np.pi)

    cap_rad = np.radians(110.0)
    for t in range(T):
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]
        U = U_list[t]; F = F_list[t]; Fa = Fa_list[t]; Dl = Dl_list[t]
        tot = float(total_rad[t])
        fore = float(np.clip(tot, -cap_rad, cap_rad))
        upper_roll = tot - fore
        Elbow = Rotation.from_rotvec(Fa * upper_roll).as_matrix() @ Dl
        UpperFrame = _find_between_vecs(Elbow @ U0_u, U) @ Elbow
        G_ue[t, bl, :3, :3] = (Elbow @ R_ref[bl]) * 100.0
        G_ue[t, bu, :3, :3] = (UpperFrame @ R_ref[bu]) * 100.0
        for b in (bu1, bu2):
            G_ue[t, b, :3, :3] = (UpperFrame @ R_ref[b]) * 100.0
            G_ue[t, b, :3, 3] = A + stations[b] * U + (UpperFrame @ offsets[b])
        for b, share in ((bl2, 1.0 / 3.0), (bl1, 2.0 / 3.0)):
            Seg = Rotation.from_rotvec(Fa * (fore * share)).as_matrix() @ Elbow
            G_ue[t, b, :3, :3] = (Seg @ R_ref[b]) * 100.0
            G_ue[t, b, :3, 3] = E + stations[b] * F + (Seg @ offsets[b])

def smoothstep(a, b, x):
    u = np.clip((x - a) / (b - a), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)

def quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))

def blend_mat4_seq(A, B, w):
    w = np.clip(np.asarray(w, dtype='d'), 0.0, 1.0)
    out = np.zeros_like(A)
    out[:, 3, 3] = 1.0
    out[:, :3, :3] = motion.turn(A[:, :3, :3], B[:, :3, :3], w)
    out[:, :3, 3] = A[:, :3, 3] * (1.0 - w[:, None]) + B[:, :3, 3] * w[:, None]
    return out

def build_foregrip_ref_clip(wpn_name, grip_fam, idle_L_ue0, skel_info):
    """Build a 2-frame UE5 foregrip reference pose inside our MW19 idle0 frame for FGripPoseLayer."""
    names, idx, parents, L_ref, G_ref, _ = skel_info

    B_ue = len(names)
    G0 = np.zeros((B_ue, 4, 4), dtype='d')
    for bi in range(B_ue):
        p = parents[bi]
        G0[bi] = idle_L_ue0[bi] if p < 0 else (G0[p] @ idle_L_ue0[bi])

    gdata = PROBE['anims'][grip_fam]['bones']
    Gw_old = make_mat4(gdata['WPN_root']['g_pos'], gdata['WPN_root']['g_rot'])
    Gh_old = make_mat4(gdata['hand_l']['g_pos'], gdata['hand_l']['g_rot'])
    H_in_wpn = np.linalg.inv(Gw_old) @ Gh_old
    finger_l_rots = {
        bn: Rotation.from_quat(gdata[bn]['l_rot']).as_matrix()
        for bn in gdata
        if bn.endswith('_l') and any(bn.startswith(p) for p in ('thumb_', 'index_', 'middle_', 'ring_', 'pinky_'))
    }

    Gw_new = np.eye(4, dtype='d')
    Gw_new[:3, :3] = G0[idx['WPN_root'], :3, :3] / 100.0
    Gw_new[:3, 3] = G0[idx['WPN_root'], :3, 3]
    Gh_tgt_ue = Gw_new @ H_in_wpn

    dst0 = np.zeros((1, len(motion.bones), 4, 4), dtype='d'); dst0[:, :, 3, 3] = 1.0
    for j, bn in enumerate(motion.bones):
        bi = idx[bn]
        M_ue = np.eye(4, dtype='d')
        M_ue[:3, :3] = G0[bi, :3, :3] / 100.0
        M_ue[:3, 3] = G0[bi, :3, 3]
        M_bl = F_FLIP @ M_ue @ F_FLIP
        dst0[0, j, :3, :3] = M_bl[:3, :3] @ R_CONV[j]
        dst0[0, j, :3, 3] = M_bl[:3, 3]

    jh_l = motion.bidx['hand_l']
    Mh_tgt_bl = F_FLIP @ Gh_tgt_ue @ F_FLIP
    tgt_pos_bl = Mh_tgt_bl[:3, 3][None, :]
    tgt_rot_bl = (Mh_tgt_bl[:3, :3] @ R_CONV[jh_l])[None, :, :]
    dst_grip = solve_arm_ik_bl(dst0, 'l', tgt_pos_bl, tgt_rot_bl)

    G_out = G0.copy()
    for bn in ['clavicle_l', 'upperarm_l', 'upperarm_twist_01_l', 'upperarm_twist_02_l',
               'lowerarm_l', 'lowerarm_twist_01_l', 'lowerarm_twist_02_l', 'hand_l']:
        j = motion.bidx[bn]; bi = idx[bn]
        M_bl = np.eye(4, dtype='d')
        M_bl[:3, :3] = dst_grip[0, j, :3, :3] @ R_CONV_T[j]
        M_bl[:3, 3] = dst_grip[0, j, :3, 3]
        M_ue = F_FLIP @ M_bl @ F_FLIP
        G_out[bi, :3, :3] = M_ue[:3, :3] * 100.0
        G_out[bi, :3, 3] = M_ue[:3, 3]
    G_out_seq = G_out[None].copy()
    # Update middle_01_l global position from the actual foregrip hand_l + finger rotations before elbow swivel!
    for bn_f in ('middle_metacarpal_l', 'middle_01_l'):
        bi_f = idx[bn_f]; p_f = parents[bi_f]
        Lf = idle_L_ue0[bi_f].copy()
        if bn_f in finger_l_rots:
            Lf[:3, :3] = finger_l_rots[bn_f]
        G_out_seq[0, bi_f] = G_out_seq[0, p_f] @ Lf
    relax_left_wrist_swivel_ue(G_out_seq, idx, np.ones(1), soft_deg=24.0, max_swivel_deg=65.0)
    enforce_ue_arm_twist(G_out_seq, idx, G_ref, 'l')
    G_out = G_out_seq[0]

    L_out = idle_L_ue0.copy()
    for bn in ['clavicle_l', 'upperarm_l', 'upperarm_twist_01_l', 'upperarm_twist_02_l',
               'lowerarm_l', 'lowerarm_twist_01_l', 'lowerarm_twist_02_l', 'hand_l']:
        bi = idx[bn]; p = parents[bi]
        L_out[bi] = G_out[bi] if p < 0 else (np.linalg.inv(G_out[p]) @ G_out[bi])
    for bn, R_f in finger_l_rots.items():
        L_out[idx[bn], :3, :3] = R_f

    L_pair = np.stack([L_out, L_out], axis=0)
    pos = np.empty((2, B_ue, 3), dtype='f4')
    rot = np.empty((2, B_ue, 4), dtype='f4')
    scl = np.empty((2, B_ue, 3), dtype='f4')
    for bi in range(B_ue):
        p_b, q_b, s_b = mat4_to_trs(L_pair[:, bi])
        pos[:, bi] = p_b.astype('f4')
        rot[:, bi] = q_b.astype('f4')
        scl[:, bi] = s_b.astype('f4')
    return pos, rot, scl

def export_camera_inl():
    """Export clean 60 Hz v_asierra12 camera rotation curves to Source/FPSGAME/Weapons/ASH12OdenCamera.inl."""
    cam_roles = [
        (1, 'DrawFirst', 'draw_first'),
        (2, 'Draw', 'draw'),
        (3, 'Holster', 'holster'),
        (4, 'Reload', 'reload'),
        (5, 'ReloadEmpty', 'reload_empty'),


        (8, 'Inspect', 'inspect'),
        (9, 'SemiOn', 'semi_on'),
        (10, 'SemiOff', 'semi_off'),
        (11, 'MeleeMiss', 'melee_miss_01'),
        (12, 'MeleeHit', 'melee_hit_01'),
    ]
    P_CAM = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    R0 = take('OT','idle')['actors'][0,7,:3,:3].astype('d')

    lines = [
        '// Generated by Tools/ASH12_Oden_Game_20261218/convert.py from Oden R1.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace ASH12OdenCamera',
        '{',
        '    struct FSample { int16 X, Y, Z; };',
    ]
    for role_id, cname, clip_name in cam_roles:
        z = np.load(SOURCE / 'OT' / 'Poses' / f'{clip_name}.npz')
        cam_arr = z['actors'][:, 7, :3, :3].astype('d')
        dR_bl = np.einsum('tij,jk->tik', cam_arr, R0.T)
        R_ue = np.einsum('ij,tjk,kl->til', P_CAM, dR_bl, P_CAM.T)
        qs = Rotation.from_matrix(R_ue).as_quat()
        flip = qs[:, 3] < 0.0
        qs[flip] = -qs[flip]
        q_i16 = np.clip(np.round(qs[:, :3] * 32767.0), -32767, 32767).astype(np.int32)
        lines.append(f'    static constexpr FSample {cname}[] =')
        lines.append('    {')
        for i in range(0, len(q_i16), 8):
            chunk = ', '.join(f'{{{r[0]},{r[1]},{r[2]}}}' for r in q_i16[i:i + 8])
            lines.append(f'        {chunk},')
        lines.append('    };')

    lines += [
        '',
        '    template <SIZE_T N>',
        '    FQuat Sample(const FSample (&Keys)[N], float Seconds)',
        '    {',
        '        const float Frame = FMath::Clamp(Seconds * 60.f, 0.f, static_cast<float>(N - 1));',
        '        const int32 Index = FMath::FloorToInt(Frame);',
        '        const auto Decode = [](const FSample& V)',
        '        {',
        '            const FVector A = FVector(V.X, V.Y, V.Z) / 32767.;',
        '            return FQuat(A.X, A.Y, A.Z, FMath::Sqrt(FMath::Max(0., 1. - A.SizeSquared())));',
        '        };',
        '        return FQuat::Slerp(Decode(Keys[Index]), Decode(Keys[FMath::Min(Index + 1, static_cast<int32>(N - 1))]), Frame - Index);',
        '    }',
        '',
        '    struct FPlayback',
        '    {',
        '        FQuat Current = FQuat::Identity;',
        '        FQuat Origin = FQuat::Identity;',
        '        int32 PreviousRole = 0;',
        '        float Age = 1.f;',
        '        FQuat Advance(int32 Role, float Time, float Delta, float Gain)',
        '        {',
        '            FQuat Goal = FQuat::Identity;',
        '            switch (Role)',
        '            {',
    ]
    for role_id, cname, _ in cam_roles:
        lines.append(f'                case {role_id}: Goal = Sample({cname}, Time); break;')
    lines += [
        '                default: break;',
        '            }',
        '            if (Role != PreviousRole)',
        '            {',
        '                Origin = Current;',
        '                Age = 0.f;',
        '                PreviousRole = Role;',
        '            }',
        '            Age += FMath::Max(0.f, Delta);',
        '            Current = FQuat::Slerp(Origin, Goal, FMath::SmoothStep(0.f, .095f, Age));',
        '            return FQuat::Slerp(FQuat::Identity, Current, FMath::Clamp(Gain, 0.f, 1.5f));',
        '        }',
        '    };',
        '}',
        '',
    ]
    dst = ROOT / 'Source' / 'FPSGAME' / 'Weapons' / 'ASH12OdenCamera.inl'
    dst.write_text('\n'.join(lines), encoding='utf8')
    print(f'WROTE_ODEN_CAMERA_INL {dst} ({len(cam_roles)} tracks)', flush=True)
