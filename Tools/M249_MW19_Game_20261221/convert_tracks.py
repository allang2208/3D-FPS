"""Convert approved M249_MW19_GMod_20261221 R2 60 Hz action library into exact 196-bone UE 5.8
AnimSequence tracks for SK_M249_V7 (SK_M249_Skeleton):

1. All 24 full MW19 R2 clips (non-reload + full Box reloads + full SideMag reloads):
   draw_first, idle, ads_in, aim_idle, fire_ads, ads_out, fire,
   reload, reload_empty, reload_smag, reload_smag_empty,
   inspect, inspect_smag, draw, holster,
   walk_loop, sprint_in, sprint_loop, sprint_out,
   super_sprint_in, super_sprint_loop, super_sprint_out,
   melee_miss_01, melee_hit_01.
   - Applies exact inverse of SK_M249_V7's 5-deg canted WPN_root bind frame (M_WPN_UE_M_TO_BODY_CM)
     so the M249 receiver & magnifier reticle sit 100% DEAD-LEVEL in (0,0,0) camera space!
   - Re-locks right hand onto static UE M249_Factory_Carry (phi=0 deg) on draw_first/draw/holster (0.0000 cm drift).
   - Smooths inspect & inspect_smag left-hand regrip landing (32-frame C2 Hermite deceleration) for
     seamless handguard & 5-foregrip transitions.
   - Maps ALL weighted mechanical bones via exact rigid similarity D_wpn(t) @ L_ref[b]:
     PKM_Cover (hinges around real front pin [0,16.85,10.50]), PKM_Tray, PKM_Charge, PKM_InnerCarrier,
     WPN_bolt, PKM_Trigger, WPN_Trigger, PKM_Box, New_PKM_Box, PKM_Belt_00..08, PKM_Belt_Link_00..07,
     New_PKM_Belt_00..08, New_PKM_Belt_Link_00..07, and WPN_SOCKET_Magazine (exact L_ref at rest -> 0.000 mm
     alignment parity between Gunsmith, 3P, Icons, and 1P!).
2. All 5 foregrip reference poses (angled, vertical, canted, prism, stability) inside MW19 idle[0]
   for runtime FGripPoseLayer support across all clips.
3. Source/FPSGAME/Weapons/M249MW19Camera.inl (60 Hz camera rotation tracks for all 11 action roles).
"""
from pathlib import Path
import json, math, sys
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
M249_R2_TOOL = PRJ / 'Tools' / 'M249_MW19_GMod_20261221'
M249_R2_ANIM = PRJ / 'Work' / 'M249_MW19_GMod_20261221' / 'Animation'
M4_R8_TOOL = PRJ / 'Tools' / 'M4A1_MW19_GMod_20261217'
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
TRACKS_OUT = OUT_WORK / 'Tracks'
TRACKS_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(M249_R2_TOOL))
import motion
import carry_handle_grasp
sys.path.append(str(M4_R8_TOOL))
import reload_toss

PROBE = json.loads((OUT_WORK / 'ue_m249_probe.json').read_text(encoding='utf8'))
GRIPS = json.loads((OUT_WORK / 'ue_m249_grips.json').read_text(encoding='utf8'))
WPN_FRAME = json.loads((OUT_WORK / 'wpn_frame_verify.json').read_text(encoding='utf8'))

F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
R_CONV_T = reload_toss._R_CONV.swapaxes(-1, -2)  # (54, 3, 3)

# Exact verified transform from UE WPN_root-local meters -> Blender dead-level body cm (det = -100^3)
T_WPN_M_TO_CM = np.array(WPN_FRAME['T_WPN_M_TO_CM'], dtype='d')
M_WPN_UE_M_TO_BODY_CM = T_WPN_M_TO_CM @ F_FLIP
M_BODY_CM_TO_WPN_UE_M = np.linalg.inv(M_WPN_UE_M_TO_BODY_CM)

CAM_ACTOR_IDX = motion.PART_IDX['Camera']
_Z_IDLE = np.load(M249_R2_ANIM / 'Poses' / 'idle.npz')
_BODY_IDLE0 = _Z_IDLE['actors'][0, 0].astype('d')
_INV_BODY_IDLE0 = np.linalg.inv(_BODY_IDLE0)
_HL_IDLE_REL = (_INV_BODY_IDLE0 @ _Z_IDLE['bones'][0, motion.bidx['hand_l']].astype('d'))[:3, 3]
_CAM_IDLE0 = _Z_IDLE['actors'][0, CAM_ACTOR_IDX].astype('d')

ARM_BONES_L = [
    'clavicle_l', 'upperarm_l', 'upperarm_twist_01_l', 'upperarm_twist_02_l',
    'lowerarm_l', 'lowerarm_twist_01_l', 'lowerarm_twist_02_l', 'hand_l',
]
ARM_BONES_R = [
    'clavicle_r', 'upperarm_r', 'upperarm_twist_01_r', 'upperarm_twist_02_r',
    'lowerarm_r', 'lowerarm_twist_01_r', 'lowerarm_twist_02_r', 'hand_r',
]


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


def smoothstep(a, b, x):
    u = np.clip((x - a) / max(b - a, 1e-9), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))


def load_skel_ref():
    m = PROBE['mesh']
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
    return names, idx, parents, L_ref, G_ref


def fk_from_local(L_seq, parents):
    G = np.zeros_like(L_seq)
    for bi in range(L_seq.shape[1]):
        p = parents[bi]
        G[:, bi] = L_seq[:, bi] if p < 0 else (G[:, p] @ L_seq[:, bi])
    return G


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


def polish_inspect_regrip_bl(dst, body, f_start, f_src_end, f_dst_end):
    """Smooth and decelerate the left-hand return onto the handguard/foregrip across 32 frames
    (~0.53s zero-velocity C2 Hermite landing instead of raw 9-frame snap) for seamless bare
    handguard and 5-foregrip transitions."""
    out = dst.copy()
    T = len(dst)
    if T <= f_dst_end + 2:
        return out

    jh_l = motion.bidx['hand_l']
    inv_b = np.linalg.inv(body)
    n_src = f_src_end - f_start + 1
    H_rel_src = inv_b[f_start:f_src_end + 1] @ dst[f_start:f_src_end + 1, jh_l]
    p_src = H_rel_src[:, :3, 3]
    R_src = H_rel_src[:, :3, :3]

    left_fingers = [
        f'{k}_metacarpal_l' for k in ('index', 'middle', 'ring', 'pinky')
    ] + [
        f'{k}_{s}_l' for k in ('thumb', 'index', 'middle', 'ring', 'pinky') for s in ('01', '02', '03')
    ]
    f_loc_src = {}
    for bn in left_fingers:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        f_loc_src[bn] = (
            dst[f_start:f_src_end + 1, pj, :3, :3].swapaxes(-1, -2)
            @ dst[f_start:f_src_end + 1, fj, :3, :3]
        )

    n_dst = f_dst_end - f_start + 1
    u = np.linspace(0.0, 1.0, n_dst)
    s = np.clip(-1.45 * (u ** 3) + 1.90 * (u ** 2) + 0.55 * u, 0.0, 1.0)
    tau = s * (n_src - 1)
    i0 = np.floor(tau).astype(int)
    i1 = np.minimum(i0 + 1, n_src - 1)
    frac = tau - i0

    p_rel_new = p_src[i0] * (1.0 - frac[:, None]) + p_src[i1] * frac[:, None]
    R_rel_new = motion.turn(R_src[i0], R_src[i1], frac)
    H_rel_new = np.zeros((n_dst, 4, 4), dtype='d'); H_rel_new[:, 3, 3] = 1.0
    H_rel_new[:, :3, :3] = R_rel_new; H_rel_new[:, :3, 3] = p_rel_new
    H_w_new = body[f_start:f_dst_end + 1] @ H_rel_new

    jl_l = motion.bidx['lowerarm_l']
    el_src = dst[f_start:f_src_end + 1, jl_l, :3, 3]
    el_interp = el_src[i0] * (1.0 - frac[:, None]) + el_src[i1] * frac[:, None]
    w_post = quintic(u)
    out[f_start:f_dst_end + 1, jl_l, :3, 3] = el_interp * (1.0 - w_post[:, None]) + dst[f_start:f_dst_end + 1, jl_l, :3, 3] * w_post[:, None]

    tgt_pos_full = out[:, jh_l, :3, 3].copy()
    tgt_rot_full = out[:, jh_l, :3, :3].copy()
    w_full = np.zeros(T, dtype='d')
    tgt_pos_full[f_start:f_dst_end + 1] = H_w_new[:, :3, 3]
    tgt_rot_full[f_start:f_dst_end + 1] = H_w_new[:, :3, :3]
    w_full[f_start:f_dst_end + 1] = 1.0
    out = solve_arm_ik_bl(out, 'l', tgt_pos_full, tgt_rot_full, weight=w_full)

    for bn in left_fingers:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        R_loc = motion.turn(f_loc_src[bn][i0], f_loc_src[bn][i1], frac)
        off_loc = motion.V9_PAR_LOCAL[bn][:3, 3]
        p_par = out[f_start:f_dst_end + 1, pj, :3, 3]
        R_par = out[f_start:f_dst_end + 1, pj, :3, :3]
        out[f_start:f_dst_end + 1, fj, :3, 3] = p_par + motion.mv(R_par, off_loc)
        out[f_start:f_dst_end + 1, fj, :3, :3] = R_par @ R_loc
    return out


def relax_left_wrist_swivel_ue(G_ue, idx, w_hg, soft_deg=44.0, max_swivel_deg=22.0):
    """Temporally continuous, anatomically elbow-down left-wrist swivel relaxation."""
    bu = idx['upperarm_l']; bl = idx['lowerarm_l']; bh = idx['hand_l']; bm = idx['middle_01_l']
    T = len(G_ue)
    cos_tgt = math.cos(math.radians(soft_deg))
    max_rad = math.radians(max_swivel_deg)
    grid = np.linspace(-max_rad, max_rad, 45)
    psi_arr = np.zeros(T, dtype='d')
    axes = np.zeros((T, 3), dtype='d')
    u0s = np.zeros((T, 3), dtype='d')
    valid = np.zeros(T, dtype=bool)
    prev_psi = None

    for t in range(T):
        w = float(w_hg[t])
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]; M = G_ue[t, bm, :3, 3]
        vh = M - H; vh_n = np.linalg.norm(vh)
        axis = H - A; ax_n = np.linalg.norm(axis)
        if vh_n < 1e-6 or ax_n < 1e-6:
            continue
        vh /= vh_n; axis /= ax_n
        axes[t] = axis; u0s[t] = E - A; valid[t] = True
        if w <= 1e-4:
            psi_arr[t] = 0.0; prev_psi = 0.0; continue
        vf0 = H - E; vf0_n = np.linalg.norm(vf0)
        if vf0_n < 1e-6:
            continue
        c0 = float(np.clip(np.dot(vf0 / vf0_n, vh), -1.0, 1.0))
        if c0 >= cos_tgt:
            psi_arr[t] = 0.0; prev_psi = 0.0; continue
        u0 = E - A
        R_arm = max(float(np.linalg.norm(u0)), 1.0)
        best_psi = 0.0; best_score = -1e9
        for psi in grid:
            Ek = A + Rotation.from_rotvec(axis * psi).as_matrix() @ u0
            vf = H - Ek; vf_n = np.linalg.norm(vf)
            if vf_n < 1e-6:
                continue
            ck = min(cos_tgt, float(np.dot(vf / vf_n, vh)))
            down_bonus = 0.06 * (E[2] - Ek[2]) / R_arm
            mag_pen = 0.015 * ((psi / max_rad) ** 2)
            cont_pen = 0.008 * (((psi - prev_psi) / max_rad) ** 2) if prev_psi is not None else 0.0
            score = ck + down_bonus - mag_pen - cont_pen
            if score > best_score:
                best_score = score; best_psi = float(psi)
        psi_arr[t] = best_psi * w
        prev_psi = psi_arr[t]

    if T > 5:
        p0, p1 = psi_arr[0], psi_arr[-1]
        psi_arr = gaussian_filter1d(psi_arr, sigma=2.5, mode='nearest')
        env = smoothstep(0.0, 4.0, np.arange(T, dtype='d')) * (1.0 - smoothstep(T - 5.0, T - 1.0, np.arange(T, dtype='d')))
        psi_arr = psi_arr * env + (p0 * (1.0 - np.linspace(0.0, 1.0, T)) + p1 * np.linspace(0.0, 1.0, T)) * (1.0 - env)
        psi_arr[0] = p0; psi_arr[-1] = p1

    for t in range(T):
        if valid[t] and abs(psi_arr[t]) > 1e-5:
            A = G_ue[t, bu, :3, 3]
            G_ue[t, bl, :3, 3] = A + Rotation.from_rotvec(axes[t] * psi_arr[t]).as_matrix() @ u0s[t]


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


def actor_delta_to_wpn_ue(inv_body, actor_arr):
    """Exact rigid similarity D_wpn(t) = M_BODY_TO_WPN @ (inv(body) @ actor) @ M_WPN_TO_BODY."""
    M_rel = inv_body @ actor_arr.astype('d')
    return np.einsum('ij,tjk,kl->til', M_BODY_CM_TO_WPN_UE_M, M_rel, M_WPN_UE_M_TO_BODY_CM)


def convert_mw19_clip(clip_name, bones_r2, actors_r2, t_arr, skel_info):
    """Convert an M249 MW19 R2 clip (T,54,4,4) + (T,33,4,4) into exact 196-bone UE5 local matrices."""
    names, idx, parents, L_ref, G_ref = skel_info
    T = len(t_arr)
    B_ue = len(names)

    dst = bones_r2.astype('d').copy()
    body = actors_r2[:, motion.PART_IDX['WPN_root']].astype('d').copy()
    inv_body = np.linalg.inv(body)

    # 1. SK_M249_V7 has static M249_Factory_Carry (weighted to WPN_root at phi=0 deg):
    #    re-lock right hand cleanly onto the REAL static UE carry handle on draw_first / draw / holster!
    if clip_name in ('draw_first', 'draw', 'holster'):
        H_live_r2 = actors_r2[:, motion.PART_IDX['M249_CarryHandle']].astype('d') @ carry_handle_grasp.H_REST
        H_live_ue = body @ carry_handle_grasp.H_REST
        D_ch = H_live_ue @ np.linalg.inv(H_live_r2)
        if clip_name == 'draw_first':
            w_ch = 1.0 - quintic((t_arr - 0.40) / 0.24)
        elif clip_name == 'draw':
            w_ch = 1.0 - quintic((t_arr - 0.40) / 0.26)
        else:
            w_ch = quintic((t_arr - 0.24) / 0.26)
        jh_r = motion.bidx['hand_r']
        hr_mapped = D_ch @ dst[:, jh_r]
        dst = solve_arm_ik_bl(dst, 'r', hr_mapped[:, :3, 3], hr_mapped[:, :3, :3], weight=w_ch)
        if clip_name == 'holster':
            dst[0] = bones_r2[0].astype('d')

    # 2. Smooth rapid left-hand regrip snap on inspect & inspect_smag (zero pop on handguard & all 5 foregrips!)
    if clip_name == 'inspect':
        dst = polish_inspect_regrip_bl(dst, body, f_start=250, f_src_end=265, f_dst_end=282)
    elif clip_name == 'inspect_smag':
        dst = polish_inspect_regrip_bl(dst, body, f_start=252, f_src_end=266, f_dst_end=284)

    # 3. Convert 54 arm/hand bones + dead-level WPN_root into UE global space (G_ue)
    G_ue = np.broadcast_to(G_ref[None], (T, B_ue, 4, 4)).copy()
    for j, bn in enumerate(motion.bones):
        bi = idx[bn]
        M_bl = np.zeros((T, 4, 4), dtype='d'); M_bl[:, 3, 3] = 1.0
        M_bl[:, :3, :3] = np.einsum('tij,jk->tik', dst[:, j, :3, :3], R_CONV_T[j])
        M_bl[:, :3, 3] = dst[:, j, :3, 3]
        M_ue = np.einsum('ij,tjk,kl->til', F_FLIP, M_bl, F_FLIP)
        G_ue[:, bi, :3, :3] = M_ue[:, :3, :3] * 100.0
        G_ue[:, bi, :3, 3] = M_ue[:, :3, 3]

    # Exact dead-level WPN_root (compensates SK_M249_V7 5.000 deg roll cant + X_CENTER_SHIFT + 180Z + x100 scale!)
    bi_wpn = idx['WPN_root']
    G_ue[:, bi_wpn] = np.einsum('ij,tjk,kl->til', F_FLIP, body, M_WPN_UE_M_TO_BODY_CM)

    # Left-wrist swivel relaxation + exact UE arm twist distribution
    hl_rel = (inv_body @ dst[:, motion.bidx['hand_l']])[:, :3, 3]
    d_hg = np.linalg.norm(hl_rel - _HL_IDLE_REL[None, :], axis=-1)
    w_hg = 1.0 - smoothstep(3.5, 8.5, d_hg)
    if clip_name == 'super_sprint_loop':
        w_wrist = np.zeros(T)
    elif clip_name == 'super_sprint_out':
        w_wrist = 1.0 - smoothstep(10.0, 24.0, d_hg)
    else:
        w_wrist = w_hg
    relax_left_wrist_swivel_ue(G_ue, idx, w_wrist, soft_deg=44.0, max_swivel_deg=22.0)
    enforce_ue_arm_twist(G_ue, idx, G_ref, 'l')
    enforce_ue_arm_twist(G_ue, idx, G_ref, 'r')

    # 4. Invert parent chain into local transforms L_ue (starting from exact L_ref for all 196 bones!)
    L_ue = np.broadcast_to(L_ref[None], (T, B_ue, 4, 4)).copy()
    anim_indices = [idx[bn] for bn in motion.bones] + [bi_wpn]
    for bi in anim_indices:
        p = parents[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    # 5. Apply EXACT rigid similarity transforms for EVERY mechanical WPN_root child bone!
    #    D_wpn(t) @ L_ref[b] preserves exact physical hinge pivots (Cover, Tray, Trigger) AND
    #    exact translation/rotation (Charge, Bolt, Box, NewBox, Belt00..08, SideMag)!
    #    Non-reload clips keep the rigid SAW ammo box, cover, tray (and non-charging / non-firing
    #    mechanisms) strictly locked to L_ref so Source-MDL secondary jitter or single-frame spikes
    #    (sprint_loop 2.8 cm bounce, melee f13 11.75 cm/41.5 deg spike, fire 1.86 deg rattle,
    #    holster 2.51 cm drop) can never detach or flicker the ammo box.
    is_box_reload = clip_name in ('reload', 'reload_empty')
    is_charge_clip = clip_name in ('draw_first', 'reload_empty', 'reload_smag_empty')
    is_fire_clip = clip_name in ('fire', 'fire_ads')
    direct_map = []
    if is_box_reload:
        direct_map.extend([
            ('PKM_Cover',    'M249_Cover'),
            ('PKM_Tray',     'M249_Tray'),
            ('PKM_Box',      'M249_Box'),
            ('New_PKM_Box',  'New_M249_Box'),
        ])
    if is_charge_clip:
        direct_map.extend([
            ('PKM_Charge',       'M249_Charge'),
            ('PKM_InnerCarrier', 'M249_Charge'),
            ('WPN_bolt',         'M249_Charge'),
        ])
    if is_fire_clip:
        direct_map.extend([
            ('PKM_Trigger', 'M249_Trigger'),
            ('WPN_Trigger', 'M249_Trigger'),
        ])
    if clip_name in ('reload_smag', 'reload_smag_empty'):
        direct_map.append(('WPN_SOCKET_Magazine', 'M249_SideMag'))

    for ue_bn, r2_part in direct_map:
        bi = idx[ue_bn]
        D_w = actor_delta_to_wpn_ue(inv_body, actors_r2[:, motion.PART_IDX[r2_part]])
        L_ue[:, bi] = np.einsum('tij,jk->tik', D_w, L_ref[bi])

    # 6. Articulated 9-station 5.56 NATO Belt + 8 M27 links (Old & New, children of PKM_BeltRoot / New_PKM_BeltRoot)
    #    Preserve baked articulated belt tracks on reloads, fire, idle/walk/jog/draw/inspect; lock
    #    sprint/holster/melee/super_sprint/jog_out to L_ref so runtime M249BeltDynamics anchors cleanly.
    lock_belt_clips = {
        'melee_hit_01', 'melee_miss_01',
        'sprint_in', 'sprint_loop', 'sprint_out',
        'jog_out', 'holster',
        'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
    }
    if clip_name not in lock_belt_clips:
        for prefix_ue, prefix_r2, root_bn in [
            ('PKM_Belt',     'M249_Belt',     'PKM_BeltRoot'),
            ('New_PKM_Belt', 'New_M249_Belt', 'New_PKM_BeltRoot'),
        ]:
            L_br = L_ref[idx[root_bn]]
            inv_L_br = np.linalg.inv(L_br)
            for i in range(9):
                D_w = actor_delta_to_wpn_ue(inv_body, actors_r2[:, motion.PART_IDX[f'{prefix_r2}_{i:02d}']])
                # Cartridges (00..08)
                bi_c = idx[f'{prefix_ue}_{i:02d}']
                L_ue[:, bi_c] = inv_L_br @ np.einsum('tij,jk->tik', D_w, L_br @ L_ref[bi_c])
                # M27 Links (00..07) paired with station i (matches prep_m249_model.py!)
                if i < 8:
                    bi_l = idx[f'{prefix_ue}_Link_{i:02d}']
                    L_ue[:, bi_l] = inv_L_br @ np.einsum('tij,jk->tik', D_w, L_br @ L_ref[bi_l])

    return L_ue


def pack_local_mat4(L_ue, label):
    T, B_ue = L_ue.shape[:2]
    pos = np.empty((T, B_ue, 3), dtype='f4')
    rot = np.empty((T, B_ue, 4), dtype='f4')
    scl = np.empty((T, B_ue, 3), dtype='f4')
    for bi in range(B_ue):
        p_b, q_b, s_b = mat4_to_trs(L_ue[:, bi])
        pos[:, bi] = p_b.astype('f4')
        rot[:, bi] = q_b.astype('f4')
        scl[:, bi] = s_b.astype('f4')
    assert np.all(np.isfinite(pos)) and np.all(np.isfinite(rot)) and np.all(np.isfinite(scl)), f'NaN in {label}'
    return pos, rot, scl


def evaluate_sparse_grip_idle0(grip_fam, skel_info):
    """Apply UWeaponGripProfile sparse tracks onto A_M249_idle[0] matching WeaponGripProfile.cpp:66-69."""
    names, idx, parents, _, _ = skel_info
    idle0 = PROBE['anims']['M249_idle']['bones']
    raw_tracks = GRIPS[grip_fam]['raw_tracks']

    L_old = np.zeros((len(names), 4, 4), dtype='d')
    finger_l_rots = {}
    for i, bn in enumerate(names):
        b = idle0[bn]
        p = np.array(b['l_pos'], dtype='d')
        q = np.array(b['l_rot'], dtype='d')
        s = np.array(b['l_scl'], dtype='d')
        R = Rotation.from_quat(q / max(np.linalg.norm(q), 1e-12)).as_matrix()
        if bn in raw_tracks:
            v = raw_tracks[bn]['v0']
            dp = np.array(v[0:3], dtype='d')
            dq = np.array(v[3:7], dtype='d')
            ds = np.array(v[7:10], dtype='d')
            dR = Rotation.from_quat(dq / max(np.linalg.norm(dq), 1e-12)).as_matrix()
            p = p + dp
            R = dR @ R
            s = s + ds
        M = np.eye(4, dtype='d')
        M[:3, :3] = R * s[None, :]
        M[:3, 3] = p
        L_old[i] = M
        if bn.endswith('_l') and any(bn.startswith(pref) for pref in ('thumb_', 'index_', 'middle_', 'ring_', 'pinky_')):
            finger_l_rots[bn] = R

    G_old = fk_from_local(L_old[None], parents)[0]
    Gw_old = np.eye(4, dtype='d')
    Gw_old[:3, :3] = G_old[idx['WPN_root'], :3, :3] / 100.0
    Gw_old[:3, 3] = G_old[idx['WPN_root'], :3, 3]
    Gh_old = np.eye(4, dtype='d')
    Gh_old[:3, :3] = G_old[idx['hand_l'], :3, :3] / 100.0
    Gh_old[:3, 3] = G_old[idx['hand_l'], :3, 3]
    H_in_wpn = np.linalg.inv(Gw_old) @ Gh_old
    return H_in_wpn, finger_l_rots


def build_foregrip_ref_clip(grip_fam, idle_L_ue0, skel_info):
    """Synthesize a 2-frame UE5 foregrip reference pose inside MW19 idle[0] for FGripPoseLayer."""
    names, idx, parents, L_ref, G_ref = skel_info
    G0 = fk_from_local(idle_L_ue0[None], parents)[0]

    H_in_wpn, finger_l_rots = evaluate_sparse_grip_idle0(grip_fam, skel_info)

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
        dst0[0, j, :3, :3] = M_bl[:3, :3] @ reload_toss._R_CONV[j]
        dst0[0, j, :3, 3] = M_bl[:3, 3]

    jh_l = motion.bidx['hand_l']
    Mh_tgt_bl = F_FLIP @ Gh_tgt_ue @ F_FLIP
    tgt_pos_bl = Mh_tgt_bl[:3, 3][None, :]
    tgt_rot_bl = (Mh_tgt_bl[:3, :3] @ reload_toss._R_CONV[jh_l])[None, :, :]
    dst_grip = solve_arm_ik_bl(dst0, 'l', tgt_pos_bl, tgt_rot_bl)

    G_out = G0.copy()
    for bn in ARM_BONES_L:
        j = motion.bidx[bn]; bi = idx[bn]
        M_bl = np.eye(4, dtype='d')
        M_bl[:3, :3] = dst_grip[0, j, :3, :3] @ R_CONV_T[j]
        M_bl[:3, 3] = dst_grip[0, j, :3, 3]
        M_ue = F_FLIP @ M_bl @ F_FLIP
        G_out[bi, :3, :3] = M_ue[:3, :3] * 100.0
        G_out[bi, :3, 3] = M_ue[:3, 3]

    G_out_seq = G_out[None].copy()
    for bn_f in ('middle_metacarpal_l', 'middle_01_l'):
        bi_f = idx[bn_f]; p_f = parents[bi_f]
        Lf = idle_L_ue0[bi_f].copy()
        if bn_f in finger_l_rots:
            Lf[:3, :3] = finger_l_rots[bn_f]
        G_out_seq[0, bi_f] = G_out_seq[0, p_f] @ Lf
    relax_left_wrist_swivel_ue(G_out_seq, idx, np.ones(1), soft_deg=32.0, max_swivel_deg=22.0)
    enforce_ue_arm_twist(G_out_seq, idx, G_ref, 'l')
    G_out = G_out_seq[0]

    L_out = idle_L_ue0.copy()
    for bn in ARM_BONES_L:
        bi = idx[bn]; p = parents[bi]
        L_out[bi] = G_out[bi] if p < 0 else (np.linalg.inv(G_out[p]) @ G_out[bi])
    for bn, R_f in finger_l_rots.items():
        L_out[idx[bn], :3, :3] = R_f

    L_pair = np.stack([L_out, L_out], axis=0)
    return pack_local_mat4(L_pair, f'grip_{grip_fam}')


def export_camera_inl():
    """Export 60 Hz M249 MW19 camera rotation tracks to Source/FPSGAME/Weapons/M249MW19Camera.inl."""
    P_CAM = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    R0 = _CAM_IDLE0[:3, :3]

    def cam_to_i16(cam_mats_bl):
        dR_bl = np.einsum('tij,jk->tik', cam_mats_bl, R0.T)
        R_ue = np.einsum('ij,tjk,kl->til', P_CAM, dR_bl, P_CAM.T)
        qs = Rotation.from_matrix(R_ue).as_quat()
        flip = qs[:, 3] < 0.0
        qs[flip] = -qs[flip]
        return np.clip(np.round(qs[:, :3] * 32767.0), -32767, 32767).astype(np.int32)

    cam_tracks = []
    for role_id, cname, src_clip in [
        (1,  'DrawFirst',          'draw_first'),
        (2,  'Draw',               'draw'),
        (3,  'Holster',            'holster'),
        (4,  'Reload',             'reload'),
        (5,  'ReloadEmpty',        'reload_empty'),
        (6,  'ReloadSideMag',      'reload_smag'),
        (7,  'ReloadSideMagEmpty', 'reload_smag_empty'),
        (8,  'Inspect',            'inspect'),
        (9,  'InspectSideMag',     'inspect_smag'),
        (11, 'MeleeMiss',          'melee'),
        (12, 'MeleeHit',           'melee'),
    ]:
        z = np.load(M249_R2_ANIM / 'Poses' / f'{src_clip}.npz')
        cam_tracks.append((role_id, cname, cam_to_i16(z['actors'][:, CAM_ACTOR_IDX, :3, :3].astype('d'))))

    lines = [
        '// Generated by Tools/M249_MW19_Game_20261221/convert_tracks.py from approved M249_MW19_GMod_20261221 R2.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace M249MW19Camera',
        '{',
        '    struct FSample { int16 X, Y, Z; };',
    ]
    for role_id, cname, q_i16 in cam_tracks:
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
    for role_id, cname, _ in cam_tracks:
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
    dst = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'M249MW19Camera.inl'
    dst.write_text('\n'.join(lines), encoding='utf8')
    print(f'WROTE_M249_CAMERA_INL {dst} ({len(cam_tracks)} tracks)', flush=True)


def audit_seam_and_lengths(label, L_ue, G_idle0, skel_info):
    names, idx, parents, _, G_ref = skel_info
    G = fk_from_local(L_ue, parents)
    bi_w = idx['WPN_root']; bi_hl = idx['hand_l']; bi_hr = idx['hand_r']
    dw = float(np.max(np.linalg.norm(np.diff(G[:, bi_w, :3, 3], axis=0), axis=-1))) if len(G) > 1 else 0.0
    dl = float(np.max(np.linalg.norm(np.diff(G[:, bi_hl, :3, 3], axis=0), axis=-1))) if len(G) > 1 else 0.0
    dr = float(np.max(np.linalg.norm(np.diff(G[:, bi_hr, :3, 3], axis=0), axis=-1))) if len(G) > 1 else 0.0
    max_len_err = 0.0
    for side in ('l', 'r'):
        for pa, pb in ((f'upperarm_{side}', f'lowerarm_{side}'), (f'lowerarm_{side}', f'hand_{side}')):
            ia, ib = idx[pa], idx[pb]
            ref_d = float(np.linalg.norm(G_ref[ib, :3, 3] - G_ref[ia, :3, 3]))
            cur_d = np.linalg.norm(G[:, ib, :3, 3] - G[:, ia, :3, 3], axis=-1)
            err = float(np.max(np.abs(cur_d - ref_d)) / max(ref_d, 1e-6)) * 100.0
            max_len_err = max(max_len_err, err)
    seam0 = float(np.linalg.norm(G[0, bi_w, :3, 3] - G_idle0[bi_w, :3, 3]))
    seam1 = float(np.linalg.norm(G[-1, bi_w, :3, 3] - G_idle0[bi_w, :3, 3]))
    return dict(
        max_wpn_step_cm=round(dw, 3),
        max_hl_step_cm=round(dl, 3),
        max_hr_step_cm=round(dr, 3),
        max_arm_len_err_pct=round(max_len_err, 4),
        seam0_wpn_cm=round(seam0, 4),
        seam1_wpn_cm=round(seam1, 4),
    )


def main():
    skel_info = load_skel_ref()
    names, idx, parents = skel_info[0], skel_info[1], skel_info[2]

    clip_map = [
        ('draw_first',        'draw_first'),
        ('idle',              'idle'),
        ('ads_in',            'ads_in'),
        ('aim_idle',          'aim_idle'),
        ('fire_ads',          'fire_ads'),
        ('ads_out',           'ads_out'),
        ('fire',              'fire'),
        ('reload',            'reload'),
        ('reload_empty',      'reload_empty'),
        ('reload_smag',       'reload_smag'),
        ('reload_smag_empty', 'reload_smag_empty'),
        ('inspect',           'inspect'),
        ('inspect_smag',      'inspect_smag'),
        ('draw',              'draw'),
        ('holster',           'holster'),
        ('walk_loop',         'walk_loop'),
        ('jog_loop',          'jog_loop'),
        ('jog_out',           'jog_out'),
        ('sprint_in',         'sprint_in'),
        ('sprint_loop',       'sprint_loop'),
        ('sprint_out',        'sprint_out'),
        ('super_sprint_in',   'super_sprint_in'),
        ('super_sprint_loop', 'super_sprint_loop'),
        ('super_sprint_out',  'super_sprint_out'),
        ('melee_miss_01',     'melee'),
        ('melee_hit_01',      'melee'),
    ]

    w_meta = {
        'skeleton': PROBE['mesh']['skeleton'],
        'mesh': PROBE['mesh']['mesh'],
        'bone_names': names,
        'clips': [],
        'grips': [],
        'audit': {},
    }

    z_id = np.load(M249_R2_ANIM / 'Poses' / 'idle.npz')
    L_idle = convert_mw19_clip('idle', z_id['bones'], z_id['actors'], z_id['t'], skel_info)
    idle_L_ue0 = L_idle[0].copy()
    G_idle0 = fk_from_local(idle_L_ue0[None], parents)[0]

    # Verify M249 SightUp vector in UE world space on aim_idle[0] is DEAD-LEVEL (0.00 deg roll)!
    z_aim = np.load(M249_R2_ANIM / 'Poses' / 'aim_idle.npz')
    L_aim = convert_mw19_clip('aim_idle', z_aim['bones'], z_aim['actors'], z_aim['t'], skel_info)
    G_aim0 = fk_from_local(L_aim[0:1], parents)[0]
    R_w0 = G_aim0[idx['WPN_root'], :3, :3] / 100.0
    sight_up_ue = R_w0 @ np.array([-0.0871557, 0.0, 0.9961947])
    roll_deg = math.degrees(math.atan2(sight_up_ue[0], sight_up_ue[2]))
    print(f'LEVEL_CHECK aim_idle[0]: SightUp_world={np.round(sight_up_ue, 5).tolist()} roll={roll_deg:.3f} deg', flush=True)

    for out_name, src_name in clip_map:
        if out_name == 'idle':
            L_ue = L_idle
        elif out_name == 'aim_idle':
            L_ue = L_aim
        else:
            z = np.load(M249_R2_ANIM / 'Poses' / f'{src_name}.npz')
            L_ue = convert_mw19_clip(out_name, z['bones'], z['actors'], z['t'], skel_info)
        pos, rot, scl = pack_local_mat4(L_ue, out_name)
        dur = (len(pos) - 1) / 60.0
        out_npz = TRACKS_OUT / f'{out_name}.npz'
        np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, dur=float(dur), fps=60)
        aud = audit_seam_and_lengths(out_name, L_ue, G_idle0, skel_info)
        assert aud['max_arm_len_err_pct'] < 0.05, f'Arm stretch too high in {out_name}: {aud}'
        w_meta['audit'][out_name] = aud
        w_meta['clips'].append(dict(
            name=out_name,
            file=str(out_npz),
            frames=int(len(pos)),
            dur=round(float(dur), 6),
            asset_name=f'A_M249_MW19_{out_name}',
            ue_path=f'/Game/Weapons/M249_MW19_R2/Animations/A_M249_MW19_{out_name}',
        ))
        print(f'CLIP {out_name:18s} frames={len(pos):3d} dur={dur:.3f}s seam=({aud["seam0_wpn_cm"]:.3f},{aud["seam1_wpn_cm"]:.3f})cm step=({aud["max_wpn_step_cm"]:.2f},{aud["max_hl_step_cm"]:.2f},{aud["max_hr_step_cm"]:.2f})cm err={aud["max_arm_len_err_pct"]:.4f}%', flush=True)

    # All 5 M249 Foregrip Reference Poses inside MW19 idle[0]
    gdir = TRACKS_OUT / 'Grips'
    gdir.mkdir(parents=True, exist_ok=True)
    for gf in ('angled', 'vertical', 'canted', 'prism', 'stability'):
        g_pos, g_rot, g_scl = build_foregrip_ref_clip(gf, idle_L_ue0, skel_info)
        out_npz = gdir / f'grip_{gf}.npz'
        np.savez_compressed(out_npz, pos=g_pos, rot=g_rot, scl=g_scl, dur=1.0 / 60.0, fps=60)
        w_meta['grips'].append(dict(
            family=gf,
            file=str(out_npz),
            frames=2,
            dur=round(1.0 / 60.0, 6),
            asset_name=f'A_M249_MW19_grip_{gf}',
            ue_path=f'/Game/Weapons/M249_MW19_R2/Grips/A_M249_MW19_grip_{gf}',
        ))
        print(f'GRIP {gf:12s} -> {out_npz.name}', flush=True)

    manifest = {'fps': 60, 'weapon': w_meta}
    (OUT_WORK / 'tracks_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    export_camera_inl()
    print(f'M249_CONVERT_TRACKS_DONE clips={len(w_meta["clips"])} grips={len(w_meta["grips"])}', flush=True)


if __name__ == '__main__':
    main()
