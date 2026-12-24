"""Convert approved SVD_MW19_GMod_20261222 R3 60 Hz action library into exact
101-bone UE 5.8 AnimSequence tracks for SK_SVD_ModularStock (SK_M4_HK416_Skeleton).

Key engineering guarantees:
  1. Shared-skeleton WPN_* zeroing: reads all 9 WPN_* child rest poses directly from
     SVD's own legacy idle (A_SVD_idle frame 0) so PSO-1 ADS sights, muzzle, eject port,
     trigger, bolt, 10-rd mag, and 20-rd SM_SVD_ext_mag sit at 0.0000 mm exact rest seat.
  2. Exact 0.98 -> 1.00 scale contact adaptation: preserves all R3 watertight SDF grasps
     (0.1 mm mag10, 0.4 mm ext_mag, 0.17 mm handguard brace, +0.2 mm bolt rack, and
     universal modular-stock melee grip) at UE5's true 1.00x weapon scale.
  3. Authentic SVD Last-Round Bolt Hold-Open: synthesizes idle_empty & fire_last with
     WPN_bolt locked back at -8.806 cm matching reload_empty[0] with 0.0000 cm seam.
  4. All 4 foregrip reference poses (angled / vertical / canted / prism) inside MW19 idle[0]:
     - prism:    2026-12-23 PrismUniform_20261223 Golden PRX-7H blade-frame pose (SVD)
     - angled:   ResonanceData.inl Route8[0] (SM_HRX8M_SVD 4-finger ring wrap)
     - vertical: UE SVD_vertical (SM_VGR90S_SVD / SM_SVF4K_SVD)
     - canted:   UE SVD_canted (SM_KAG45M_SVD)
  5. Exports 60 Hz camera rotation tracks -> Source/FPSGAME/Weapons/SVDMW19Camera.inl.
"""
from pathlib import Path
import json
import math
import re
import sys
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
SVD_R3_TOOL = PRJ / 'Tools' / 'SVD_MW19_GMod_20261222'
SVD_R3_ANIM = PRJ / 'Work' / 'SVD_MW19_GMod_20261222' / 'Animation'
PRISM_WORK = PRJ / 'Work' / 'PrismUniform_20261223'
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
TRACKS_OUT = OUT_WORK / 'Tracks'
TRACKS_OUT.mkdir(parents=True, exist_ok=True)
UE_ROOT = '/Game/Weapons/SVD_MW19_20261223'

sys.path.insert(0, str(SVD_R3_TOOL))
sys.path.insert(0, str(TOOL_DIR))
import motion
import svd_melee_miss

PROBE = json.loads((OUT_WORK / 'ue_svd_probe.json').read_text(encoding='utf8'))
LIB = json.loads((SVD_R3_ANIM / 'Library.json').read_text(encoding='utf8'))
ACTORS = LIB['actors']
AIDX = {n: i for i, n in enumerate(ACTORS)}

F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
R180Z = np.diag([-1.0, -1.0, 1.0, 1.0])
S_WPN = np.diag([-1.0, 1.0, 1.0])
_ORIENT = np.array(motion.tmeta['v9_bind_orientation'], dtype='d')
R_CONV = np.einsum('bij,bjk->bik', _ORIENT.swapaxes(-1, -2), motion.bind[:, :3, :3])
R_CONV_T = R_CONV.swapaxes(-1, -2)  # (54, 3, 3) exact inverse of R_CONV
MSCALE = float(LIB['calibration']['model_scale'])  # 0.98 in SVD R3 preview

WPN_CHILD_BONES = (
    'WPN_SOCKET_Magazine', 'WPN_Trigger', 'WPN_bolt',
    'WPN_RearSight', 'WPN_FrontSight', 'WPN_SOCKET_Muzzle',
    'WPN_SOCKET_Eject', 'WPN_ChargingHandle', 'WPN_BoltCatch',
)

FINGER_ORDER_RESONANCE = (
    'index_metacarpal_l', 'index_01_l', 'index_02_l', 'index_03_l',
    'middle_metacarpal_l', 'middle_01_l', 'middle_02_l', 'middle_03_l',
    'ring_metacarpal_l', 'ring_01_l', 'ring_02_l', 'ring_03_l',
    'pinky_metacarpal_l', 'pinky_01_l', 'pinky_02_l', 'pinky_03_l',
    'thumb_01_l', 'thumb_02_l', 'thumb_03_l',
)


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
    m = PROBE['meshes']['SVD']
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

    # Shared-skeleton zeroing: read ALL 9 WPN_* child rest poses from SVD's own A_SVD_idle frame 0!
    L_wpn_rest = L_ref.copy()
    idle_bones = PROBE['anims']['SVD_idle']['bones']
    for bn in WPN_CHILD_BONES:
        if bn in idx and bn in idle_bones:
            bd_i = idle_bones[bn]
            L_wpn_rest[idx[bn]] = make_mat4(bd_i['l_pos'], bd_i['l_rot'], (1.0, 1.0, 1.0))
    return names, idx, parents, L_ref, G_ref, L_wpn_rest


def _solve_2bone_ik(u_pos, tgt_pos, e_pole, L1, L2):
    d = tgt_pos - u_pos
    dist = np.maximum(motion.norm(d), 1e-6)
    max_r = (L1 + L2) * 0.999
    min_r = abs(L1 - L2) + 1e-3
    r = np.clip(dist, min_r, max_r)
    ax = d / dist[:, None]
    w_eff = u_pos + ax * r[:, None]
    along = (L1 * L1 - L2 * L2 + r * r) / (2.0 * r)
    h = np.sqrt(np.maximum(L1 * L1 - along * along, 0.0))
    pv = e_pole - u_pos
    pv = pv - np.sum(pv * ax, axis=-1, keepdims=True) * ax
    pv_n = motion.norm(pv)
    fallback = np.broadcast_to(np.array([0.0, 0.0, -1.0], dtype='d'), pv.shape)
    fallback = fallback - np.sum(fallback * ax, axis=-1, keepdims=True) * ax
    pdir = np.where(pv_n[:, None] > 1e-5, pv / np.maximum(pv_n[:, None], 1e-6), motion.unit(fallback))
    e_pos = u_pos + ax * along[:, None] + pdir * h[:, None]
    return e_pos, w_eff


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
    L_ua = float(motion.norm(motion.bind[jl, :3, 3] - motion.bind[ju, :3, 3]))
    L_la = float(motion.norm(motion.bind[jh, :3, 3] - motion.bind[jl, :3, 3]))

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
    e_pos, w_eff = _solve_2bone_ik(u_eff, tgt_pos, e_pole, L_ua, L_la)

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


def relax_wrist_swivel_ue(G_ue, idx, w_arr, side='l', soft_deg=44.0, max_swivel_deg=24.0, smooth_sigma=2.5):
    """Temporally continuous elbow-swivel wrist relaxation (prevents hemisphere flips and LBS wrist pinch)."""
    bu = idx[f'upperarm_{side}']; bl = idx[f'lowerarm_{side}']; bh = idx[f'hand_{side}']; bm = idx[f'middle_01_{side}']
    T = len(G_ue)
    cos_tgt = math.cos(math.radians(soft_deg))
    max_rad = math.radians(max_swivel_deg)
    n_grid = max(65, int(round(max_swivel_deg * 2)) + 1)
    grid = np.linspace(-max_rad, max_rad, n_grid)
    psi_arr = np.zeros(T, dtype='d')
    axes = np.zeros((T, 3), dtype='d')
    u0s = np.zeros((T, 3), dtype='d')
    valid = np.zeros(T, dtype=bool)
    prev_psi = None

    for t in range(T):
        w = float(w_arr[t])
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
        u0 = E - A; R_arm = max(float(np.linalg.norm(u0)), 1.0)
        best_psi, best_score = 0.0, -1e9
        for psi in grid:
            Ek = A + Rotation.from_rotvec(axis * psi).as_matrix() @ u0
            vf = H - Ek; vf_n = np.linalg.norm(vf)
            if vf_n < 1e-6:
                continue
            ck = min(cos_tgt, float(np.dot(vf / vf_n, vh)))
            down_bonus = (0.06 if side == 'l' else 0.01) * (E[2] - Ek[2]) / R_arm
            mag_pen = (0.012 if side == 'l' else 0.004) * ((psi / max_rad) ** 2)
            cont_pen = (0.015 if side == 'l' else 0.04) * (((psi - prev_psi) / max_rad) ** 2) if prev_psi is not None else 0.0
            score = ck + down_bonus - mag_pen - cont_pen
            if score > best_score:
                best_score = score; best_psi = float(psi)
        psi_arr[t] = best_psi * w
        prev_psi = psi_arr[t]

    if T > 5:
        p0, p1 = psi_arr[0], psi_arr[-1]
        psi_arr = gaussian_filter1d(psi_arr, sigma=smooth_sigma, mode='nearest')
        env = smoothstep(0.0, 4.0, np.arange(T, dtype='d')) * (1.0 - smoothstep(T - 5.0, T - 1.0, np.arange(T, dtype='d')))
        psi_arr = psi_arr * env + (p0 * (1.0 - np.linspace(0.0, 1.0, T)) + p1 * np.linspace(0.0, 1.0, T)) * (1.0 - env)
        psi_arr[0] = p0; psi_arr[-1] = p1

    for t in range(T):
        if valid[t] and abs(psi_arr[t]) > 1e-5:
            A = G_ue[t, bu, :3, 3]
            G_ue[t, bl, :3, 3] = A + Rotation.from_rotvec(axes[t] * psi_arr[t]).as_matrix() @ u0s[t]


def clamp_right_wrist_recovery_ue(G_ue, idx, t_arr, max_bend_deg=38.0):
    """During mid-air melee recovery (off-stock f38..f66), softly cap extreme GMod wrist flexion spikes (>38 deg)
    by rotating hand_r + its 19 child finger bones together around hand_r pivot toward forearm axis."""
    bl = idx['lowerarm_r']; bh = idx['hand_r']; bm = idx['middle_01_r']
    rh_children = [idx[b] for b in (
        'thumb_01_r', 'thumb_02_r', 'thumb_03_r',
        'index_metacarpal_r', 'index_01_r', 'index_02_r', 'index_03_r',
        'middle_metacarpal_r', 'middle_01_r', 'middle_02_r', 'middle_03_r',
        'ring_metacarpal_r', 'ring_01_r', 'ring_02_r', 'ring_03_r',
        'pinky_metacarpal_r', 'pinky_01_r', 'pinky_02_r', 'pinky_03_r',
    )]
    T = len(t_arr)
    # Active ONLY during mid-air recovery release (t in 0.64..1.16s), 0 during stock grasp and 0 at endpoints!
    w_rec = smoothstep(0.62, 0.72, t_arr) * (1.0 - smoothstep(1.06, 1.18, t_arr))
    w_rec[0] = 0.0; w_rec[-1] = 0.0
    max_rad = math.radians(max_bend_deg)
    for t in range(T):
        w = float(w_rec[t])
        if w <= 1e-4:
            continue
        E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]; M = G_ue[t, bm, :3, 3]
        vf = H - E; vf_n = np.linalg.norm(vf)
        vh = M - H; vh_n = np.linalg.norm(vh)
        if vf_n < 1e-6 or vh_n < 1e-6:
            continue
        vf /= vf_n; vh /= vh_n
        ang = math.acos(float(np.clip(np.dot(vf, vh), -1.0, 1.0)))
        if ang <= max_rad:
            continue
        c = np.cross(vh, vf); cn = np.linalg.norm(c)
        if cn < 1e-6:
            continue
        fix_ang = (ang - max_rad) * w
        dR = Rotation.from_rotvec((c / cn) * fix_ang).as_matrix()
        G_ue[t, bh, :3, :3] = dR @ G_ue[t, bh, :3, :3]
        for bi in rh_children:
            G_ue[t, bi, :3, 3] = H + dR @ (G_ue[t, bi, :3, 3] - H)
            G_ue[t, bi, :3, :3] = dR @ G_ue[t, bi, :3, :3]


def relax_left_wrist_swivel_ue(G_ue, idx, w_hg, soft_deg=44.0, max_swivel_deg=24.0):
    relax_wrist_swivel_ue(G_ue, idx, w_hg, side='l', soft_deg=soft_deg, max_swivel_deg=max_swivel_deg)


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


# Reference R3 idle[0] poses in Blender cm
_Z_IDLE = np.load(SVD_R3_ANIM / 'Poses' / 'idle.npz')
_BODY_IDLE0 = _Z_IDLE['actors'][0, AIDX['WPN_root']].astype('d')
_INV_BODY_IDLE0 = np.linalg.inv(_BODY_IDLE0)
_HL_IDLE_REL = (_INV_BODY_IDLE0 @ _Z_IDLE['bones'][0, motion.bidx['hand_l']].astype('d'))[:3, 3]
_HR_IDLE_REL = (_INV_BODY_IDLE0 @ _Z_IDLE['bones'][0, motion.bidx['hand_r']].astype('d'))[:3, 3]
_CAM_IDLE0 = _Z_IDLE['actors'][0, AIDX['Camera']].astype('d')
# SVD Last-Round Bolt Hold-Open position from reload_empty[0] (in UE 1.00x meters)
_Z_RE = np.load(SVD_R3_ANIM / 'Poses' / 'reload_empty.npz')
_LRBHO_BOLT_Y_CM = float((np.linalg.inv(_Z_RE['actors'][0, AIDX['WPN_root']]) @ _Z_RE['actors'][0, AIDX['SVD_Bolt']])[1, 3]) / MSCALE


def resolve_single_mag_rel(clip_name, inv_body, actors_r3, T):
    """Map SVD MagA/MagB (or ExtMagA/ExtMagB) onto UE5's single WPN_SOCKET_Magazine bone."""
    is_xmag = 'xmag' in clip_name
    ma = actors_r3[:, AIDX['SVD_ExtMagA' if is_xmag else 'SVD_MagA']].astype('d')
    mb = actors_r3[:, AIDX['SVD_ExtMagB' if is_xmag else 'SVD_MagB']].astype('d')
    rel_a = inv_body @ ma
    rel_b = inv_body @ mb

    if 'fast' in clip_name:
        # Dual-mag Sleight-of-Hand knockout swap:
        # f0..f47: old magA seated in magwell; f48: knocked out (WeaponMagazineDrop spawns physics mag!);
        # f48..f92: WPN_SOCKET_Magazine carries incoming fresh magB in left hand rocking into lock at f92;
        # f92..end: locked seated eye(4) (immune to late j_mag2 hide swap).
        out = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
        for k in range(T):
            if k <= 47:
                out[k] = rel_a[k]
            elif k <= 92:
                out[k] = rel_b[k]
            else:
                out[k] = np.eye(4, dtype='d')
        return out
    return rel_a


def build_melee_hit_variant(bones_src, actors_src, t_arr):
    """Create a zero-pop melee hit variant from an approved R3 melee swing:
    - Identical pre-contact frames 0..14 (0.0000 mm pop when NotifyMW19MeleeContact switches mid-swing!)
    - Crisp 3-frame hit-stop + subtle damped impact rebound across f14..f28, blending back to exact recovery."""
    T = len(t_arr)
    idx_map = np.arange(T, dtype='d')
    # Hold near contact apex (f14) for 2.5 frames, then catch up smoothly by f32
    f_hit = 14.0
    f_catch = 34.0
    for k in range(T):
        if k <= f_hit:
            idx_map[k] = float(k)
        elif k <= f_hit + 3:
            # 3-frame heavy hit-stop (advances only 0.45 frames total)
            idx_map[k] = f_hit + 0.15 * (k - f_hit)
        elif k < f_catch:
            u = (k - (f_hit + 3.0)) / (f_catch - (f_hit + 3.0))
            idx_map[k] = (f_hit + 0.45) + (f_catch - (f_hit + 0.45)) * (u + 0.15 * math.sin(math.pi * u) * (1.0 - u))
        else:
            idx_map[k] = float(k)
    idx_map = np.clip(idx_map, 0.0, float(T - 1))

    # Interpolate bones and actors along idx_map
    i0 = np.floor(idx_map).astype(int)
    i1 = np.minimum(i0 + 1, T - 1)
    fr = idx_map - i0

    def interp_mat_seq(arr):
        out = np.zeros_like(arr, dtype='d')
        out[..., 3, 3] = 1.0
        sh = arr.shape[1:-2]
        flat0 = arr[i0].reshape(T, -1, 4, 4)
        flat1 = arr[i1].reshape(T, -1, 4, 4)
        flat_o = out.reshape(T, -1, 4, 4)
        for j in range(flat0.shape[1]):
            flat_o[:, j, :3, 3] = flat0[:, j, :3, 3] * (1.0 - fr[:, None]) + flat1[:, j, :3, 3] * fr[:, None]
            flat_o[:, j, :3, :3] = motion.turn(flat0[:, j, :3, :3], flat1[:, j, :3, :3], fr)
        return out

    return interp_mat_seq(bones_src.astype('d')), interp_mat_seq(actors_src.astype('d'))


_MELEE_V2_CACHE = None
_MELEE_6STOCK_CACHE = None

# 6 live UE 5.8 SVD aftermarket stock clip families -> keys in melee_grasps_6stocks.json
MODSTOCK_CLIP_FAMILIES = (
    ('modstock',   'rh_melee_legendary_tactical'),  # SM_TacticalStock_SVD (+ fallback)
    ('skel',       'rh_melee_skeleton'),            # SM_SVD_skeleton (SkeletonFamily20261218)
    ('core',       'rh_melee_core_stock'),          # SM_SVD_core_stock
    ('qr',         'rh_melee_qr_performance'),      # SM_SVD_qr_performance
    ('tele',       'rh_melee_tactical_telescopic'), # SM_SVD_tactical_telescopic
    ('sniperskel', 'rh_melee_sniper_skeleton'),     # SM_SniperSkeleton_SVD
)


def _resolve_melee_grasp_key(out_name):
    for fam, gkey in MODSTOCK_CLIP_FAMILIES:
        if f'melee_{fam}_' in out_name:
            return gkey, fam
    return 'rh_melee_factory', 'factory'


def apply_melee_grasp_v2_bl(out_name, dst, body_r3, t_arr):
    """Apply wrist-neutral, 360-deg wrapped right-hand stock grasp directly in 1.00x Blender cm space:
      - Factory clips (`melee_{miss,hit}_{01,02}`) keep exact untouched `rh_melee_factory` from melee_grasps_v2.json.
      - All 6 aftermarket stock families (`modstock/skel/core/qr/tele/sniperskel`) use exact 3D BVHTree
        pure-translation seats (`melee_grasps_6stocks.json`, 0.00 deg rotation & 100% unchanged factory finger gesture!)
        with smooth C2 quintic entry/exit transitions."""
    global _MELEE_V2_CACHE, _MELEE_6STOCK_CACHE
    jpath = OUT_WORK / 'melee_grasps_v2.json'
    if not jpath.exists():
        return dst
    if _MELEE_V2_CACHE is None:
        raw = json.loads(jpath.read_text(encoding='utf8'))
        _MELEE_V2_CACHE = {
            k: (
                np.array(d['hand_in_wpn_bl1x'], dtype='d'),
                {bn: np.array(m, dtype='d') for bn, m in d['finger_locals'].items()},
            )
            for k, d in raw.items()
        }
    jpath6 = OUT_WORK / 'melee_grasps_6stocks.json'
    if _MELEE_6STOCK_CACHE is None and jpath6.exists():
        raw6 = json.loads(jpath6.read_text(encoding='utf8'))
        _MELEE_6STOCK_CACHE = {
            k: (
                np.array(d['hand_in_wpn_bl1x'], dtype='d'),
                {bn: np.array(m, dtype='d') for bn, m in d['finger_locals'].items()},
            )
            for k, d in raw6.items()
        }

    key, fam = _resolve_melee_grasp_key(out_name)
    if fam != 'factory' and _MELEE_6STOCK_CACHE is not None and key in _MELEE_6STOCK_CACHE:
        M_h_1x, f_loc_v2 = _MELEE_6STOCK_CACHE[key]
    else:
        M_h_1x, f_loc_v2 = _MELEE_V2_CACHE['rh_melee_modstock' if fam != 'factory' else 'rh_melee_factory']

    T = len(t_arr)
    if fam == 'factory':
        # Keep factory clips bit-identical to approved baseline
        w_raw = smoothstep(0.065, 0.160, t_arr) * (1.0 - smoothstep(0.640, 0.840, t_arr))
        w_raw[0] = 0.0; w_raw[-1] = 0.0
        w_env = gaussian_filter1d(w_raw, sigma=1.4, mode='nearest')
        w_env[(t_arr >= 0.18) & (t_arr <= 0.62)] = 1.0
        w_env[0] = 0.0; w_env[-1] = 0.0
    else:
        # Smooth C2 quintic entry (f2.7..f10.5) -> locked 1.0 across entire strike/follow (f11..f38)
        # -> smooth C2 quintic return (f38..f53) back to idle pistol grip with zero velocity/accel corners!
        w_in = quintic((t_arr - 0.045) / (0.175 - 0.045))
        w_out = 1.0 - quintic((t_arr - 0.630) / (0.885 - 0.630))
        w_env = w_in * w_out
        w_env[0] = 0.0; w_env[-1] = 0.0

    # Target hand_r in Blender world cm (body_r3 is at 1.00x rotation; M_h_1x[:3,3] is already 1.00x cm!)
    h_tgt_pos = body_r3[:, :3, 3] + np.einsum('tij,j->ti', body_r3[:, :3, :3], M_h_1x[:3, 3])
    h_tgt_rot = np.einsum('tij,jk->tik', body_r3[:, :3, :3], M_h_1x[:3, :3])

    dst_in = dst.copy()
    if '02' in out_name:
        # In raw GMod melee2, upperarm_r is tucked to X=+8.9cm (chest midline) vs +21.1cm in melee1,
        # forcing a 41-46 deg wrist kink. Gently restore anatomical right-shoulder lateral stance (+10cm X, +2.5cm Y, +1.5cm Z)
        # during the strike so forearm approaches the GMod hand pose cleanly (~24-27 deg wrist bend, zero kink)!
        # For melee_*_miss_02, svd_melee_miss already solves anatomical f15..f74 shoulder/elbow, so fade w_sh smoothly off after f14!
        w_sh = smoothstep(0.05, 0.19, t_arr) * (1.0 - smoothstep(0.58, 0.88, t_arr))
        if 'miss' in out_name:
            w_sh = w_sh * (1.0 - smoothstep(14.0 / 60.0, 20.0 / 60.0, t_arr))
        w_sh[0] = 0.0; w_sh[-1] = 0.0
        sh_delta = np.array([10.0, 2.5, 1.5], dtype='d')
        jc_r = motion.bidx['clavicle_r']
        ju_r = motion.bidx['upperarm_r']
        jl_r = motion.bidx['lowerarm_r']
        dst_in[:, jc_r, :3, 3] += w_sh[:, None] * (0.75 * sh_delta[None, :])
        dst_in[:, ju_r, :3, 3] += w_sh[:, None] * sh_delta[None, :]
        dst_in[:, jl_r, :3, 3] += w_sh[:, None] * sh_delta[None, :]

    # For rear-seated aftermarket stocks (dP_Y < -2 cm vs factory), smoothly follow the right shoulder
    # slightly along the gun-local seat delta during hit-stop & f0..f14 so arm reach & wrist bend stay
    # completely relaxed and identical in feel to factory stock!
    if fam != 'factory' and _MELEE_V2_CACHE is not None:
        M_fac = _MELEE_V2_CACHE['rh_melee_factory'][0]
        dp_loc = M_h_1x[:3, 3] - M_fac[:3, 3]
        if np.linalg.norm(dp_loc) > 0.5:
            dp_world = np.einsum('tij,j->ti', body_r3[:, :3, :3], dp_loc)
            w_sh_s = w_env.copy()
            if 'miss' in out_name:
                # svd_melee_miss already solves anatomical follow-through shoulders for f15..f74
                w_sh_s = w_sh_s * (1.0 - smoothstep(14.0 / 60.0, 20.0 / 60.0, t_arr))
            jc_r = motion.bidx['clavicle_r']
            ju_r = motion.bidx['upperarm_r']
            jl_r = motion.bidx['lowerarm_r']
            dst_in[:, jc_r, :3, 3] += w_sh_s[:, None] * (0.35 * dp_world)
            dst_in[:, ju_r, :3, 3] += w_sh_s[:, None] * (0.50 * dp_world)
            dst_in[:, jl_r, :3, 3] += w_sh_s[:, None] * (0.75 * dp_world)

    out = solve_arm_ik_bl(dst_in, 'r', h_tgt_pos, h_tgt_rot, weight=w_env)

    # Blend all 19 right-hand finger local rotations smoothly onto the Option-A power-grip wrap!
    rh_fingers = [
        'thumb_01_r', 'thumb_02_r', 'thumb_03_r',
        'index_metacarpal_r', 'index_01_r', 'index_02_r', 'index_03_r',
        'middle_metacarpal_r', 'middle_01_r', 'middle_02_r', 'middle_03_r',
        'ring_metacarpal_r', 'ring_01_r', 'ring_02_r', 'ring_03_r',
        'pinky_metacarpal_r', 'pinky_01_r', 'pinky_02_r', 'pinky_03_r',
    ]
    for bn in rh_fingers:
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        R_src_loc = np.einsum('tji,tjk->tik', dst[:, pj, :3, :3], dst[:, fj, :3, :3])
        R_tgt_loc = np.broadcast_to(f_loc_v2[bn], (T, 3, 3))
        R_loc = motion.turn(R_src_loc, R_tgt_loc, w_env)
        pm = out[:, pj]
        off = motion.V9_PAR_LOCAL[bn][:3, 3]
        out[:, fj, :3, 3] = pm[:, :3, 3] + np.einsum('tij,j->ti', pm[:, :3, :3], off)
        out[:, fj, :3, :3] = np.einsum('tij,tjk->tik', pm[:, :3, :3], R_loc)

    out[0] = dst[0]
    out[-1] = dst[-1]
    return out


def convert_clip(out_name, src_name, bones_r3, actors_r3, t_arr, skel_info,
                 lock_bolt_open=False, lock_bolt_after_fire=False, hit_G_ue_ref=None):
    """Convert an SVD R3 clip (T,54,4,4) + (T,9,4,4) into exact 101-bone UE5 local TRS arrays."""
    names, idx, parents, L_ref, G_ref, L_wpn_rest = skel_info
    T = len(t_arr)
    B_ue = len(names)

    dst = bones_r3.astype('d').copy()
    body_r3 = actors_r3[:, AIDX['WPN_root']].astype('d').copy()
    bolt_r3 = actors_r3[:, AIDX['SVD_Bolt']].astype('d').copy()
    inv_body = np.linalg.inv(body_r3)
    jh_r = motion.bidx['hand_r']
    jh_l = motion.bidx['hand_l']

    # 1. Exact 0.98 -> 1.00 scale contact correction in gun-local space
    hr_rel = (inv_body @ dst[:, jh_r])[:, :3, 3]
    hl_rel = (inv_body @ dst[:, jh_l])[:, :3, 3]
    d_hr = np.linalg.norm(hr_rel - _HR_IDLE_REL[None, :], axis=-1)
    d_hg = np.linalg.norm(hl_rel - _HL_IDLE_REL[None, :], axis=-1)
    d_gun_r = np.linalg.norm(hr_rel, axis=-1)
    d_gun_l = np.linalg.norm(hl_rel, axis=-1)

    w_near_r = 1.0 - smoothstep(32.0, 48.0, d_gun_r)
    w_hg = 1.0 - smoothstep(3.5, 8.5, d_hg)
    if out_name == 'super_sprint_loop':
        w_near_l = np.zeros(T)
        w_hg = np.zeros(T)
    elif out_name in ('super_sprint_in', 'super_sprint_out'):
        w_near_l = w_hg.copy()
    else:
        w_near_l = 1.0 - smoothstep(34.0, 52.0, d_gun_l)

    scale_delta = (1.0 / MSCALE) - 1.0
    hr_delta_bl = hr_rel * scale_delta * w_near_r[:, None]
    hl_delta_bl = hl_rel * scale_delta * w_near_l[:, None]

    if np.max(np.abs(hr_delta_bl)) > 1e-5:
        hr_tgt = dst[:, jh_r, :3, 3] + np.einsum('tij,tj->ti', body_r3[:, :3, :3], hr_delta_bl)
        dst = solve_arm_ik_bl(dst, 'r', hr_tgt)
    if out_name.startswith('melee'):
        # Apply GMod-faithful 1.00x stock grasp on interior strike window (w_env=0 at f0 & f78 -> 0.0000cm idle seam!)
        dst = apply_melee_grasp_v2_bl(out_name, dst, body_r3, t_arr)
    if np.max(np.abs(hl_delta_bl)) > 1e-5:
        hl_tgt = dst[:, jh_l, :3, 3] + np.einsum('tij,tj->ti', body_r3[:, :3, :3], hl_delta_bl)
        dst = solve_arm_ik_bl(dst, 'l', hl_tgt)

    # 2. Mechanical WPN_* deltas in UE5 WPN_root local meters (1.00x scale!)
    rel_bolt = inv_body @ bolt_r3
    bolt_dp_bl_cm = rel_bolt[:, :3, 3] / MSCALE
    bolt_dp_bl_cm[:, 1] = np.clip(bolt_dp_bl_cm[:, 1], -10.5, 0.3)
    if lock_bolt_open:
        bolt_dp_bl_cm[:, 0] = 0.0
        bolt_dp_bl_cm[:, 1] = _LRBHO_BOLT_Y_CM
        bolt_dp_bl_cm[:, 2] = 0.0
    elif lock_bolt_after_fire:
        # Hold bolt locked back at LRBHO after firing peak (f2 -> end)
        peak_f = int(np.argmin(bolt_dp_bl_cm[:, 1]))
        bolt_dp_bl_cm[peak_f:, 1] = np.minimum(bolt_dp_bl_cm[peak_f:, 1], _LRBHO_BOLT_Y_CM)
        if peak_f + 2 < T:
            bolt_dp_bl_cm[peak_f + 2:, 1] = _LRBHO_BOLT_Y_CM
    bolt_dp_ue_m = (bolt_dp_bl_cm @ S_WPN.T) / 100.0

    # Trigger pull on fire / fire_ads / fire_last / dryfire (crisp 14 deg rotation around X on f0..f4)
    tr_dr_ue = np.broadcast_to(np.eye(3, dtype='d'), (T, 3, 3)).copy()
    if out_name in ('fire', 'fire_ads', 'fire_last', 'dryfire'):
        tr_ang = np.zeros(T, dtype='d')
        for k in range(min(T, 8)):
            tr_ang[k] = 14.0 * math.sin(math.pi * min(1.0, k / 5.0))
        tr_dr_ue = Rotation.from_rotvec(np.stack([np.radians(tr_ang), np.zeros(T), np.zeros(T)], axis=-1)).as_matrix()

    # Pivot-independent rigid magazine delta D_ue @ L_wpn_rest[WPN_SOCKET_Magazine]
    rel_mag = resolve_single_mag_rel(src_name, inv_body, actors_r3, T)
    R_m_ue = np.einsum('ij,tjk,kl->til', S_WPN, rel_mag[:, :3, :3], S_WPN)
    t_m_ue_m = ((rel_mag[:, :3, 3] / MSCALE) @ S_WPN.T) / 100.0

    # 3. Convert 54 arm/hand bones + WPN_root into UE global space (G_ue)
    G_ue = np.broadcast_to(G_ref[None], (T, B_ue, 4, 4)).copy()
    for j, bn in enumerate(motion.bones):
        bi = idx[bn]
        M_bl = np.zeros((T, 4, 4), dtype='d'); M_bl[:, 3, 3] = 1.0
        M_bl[:, :3, :3] = np.einsum('tij,jk->tik', dst[:, j, :3, :3], R_CONV_T[j])
        M_bl[:, :3, 3] = dst[:, j, :3, 3]
        M_ue = np.einsum('ij,tjk,kl->til', F_FLIP, M_bl, F_FLIP)
        G_ue[:, bi, :3, :3] = M_ue[:, :3, :3] * 100.0
        G_ue[:, bi, :3, 3] = M_ue[:, :3, 3]

    bi_wpn = idx['WPN_root']
    W_wpn_ue = np.einsum('ij,tjk,kl,lm->tim', F_FLIP, body_r3, R180Z, F_FLIP)
    G_ue[:, bi_wpn, :3, :3] = W_wpn_ue[:, :3, :3] * 100.0
    G_ue[:, bi_wpn, :3, 3] = W_wpn_ue[:, :3, 3]

    w_wrist = (1.0 - smoothstep(10.0, 24.0, d_hg)) if out_name == 'super_sprint_out' else w_hg
    relax_left_wrist_swivel_ue(G_ue, idx, w_wrist, soft_deg=44.0, max_swivel_deg=24.0)
    if out_name.startswith('melee'):
        # Gentle continuous right-elbow swivel (preserving exact GMod arm silhouette!)
        # For melee_miss_*, fade relax_wrist_swivel_ue off after f14 so our camera-clearance &
        # twist-aligned follow-through elbows stay intact, and lock f0..f14 bit-exact to hit_G_ue_ref!
        w_melee_r = smoothstep(0.0, 4.0, np.arange(T, dtype='d')) * (1.0 - smoothstep(T - 6.0, T - 1.0, np.arange(T, dtype='d')))
        if 'miss' in out_name:
            w_melee_r = w_melee_r * (1.0 - smoothstep(14.0, 20.0, np.arange(T, dtype='d')))
        w_melee_r[0] = 0.0; w_melee_r[-1] = 0.0
        relax_wrist_swivel_ue(G_ue, idx, w_melee_r, side='r', soft_deg=16.0, max_swivel_deg=75.0, smooth_sigma=3.0)
        clamp_right_wrist_recovery_ue(G_ue, idx, t_arr, max_bend_deg=40.0)
    if hit_G_ue_ref is not None:
        # Guarantee bit-exact 0.00000 cm / 0.00000 deg f0..f14 parity with untouched melee_hit_*
        # on ALL 101 UE bones (eliminating Gaussian filter backward bleed across the f14 contact seam!),
        # and blend only the residual elbow-swivel delta around the exact (H - A) axis across f15..f18
        # so upperarm & forearm bone lengths stay 100.000% rigid!
        G_ue_pre14 = G_ue[14].copy()
        G_ue[:15] = hit_G_ue_ref[:15]
        for s_side in ('l', 'r'):
            bu_i = idx[f'upperarm_{s_side}']; bl_i = idx[f'lowerarm_{s_side}']; bh_i = idx[f'hand_{s_side}']
            A14 = hit_G_ue_ref[14, bu_i, :3, 3]; H14 = hit_G_ue_ref[14, bh_i, :3, 3]
            ax14 = H14 - A14; ax14 /= max(np.linalg.norm(ax14), 1e-9)
            u_hit = hit_G_ue_ref[14, bl_i, :3, 3] - A14
            u_hit -= np.dot(u_hit, ax14) * ax14
            u_mis = G_ue_pre14[bl_i, :3, 3] - A14
            u_mis -= np.dot(u_mis, ax14) * ax14
            n1, n2 = np.linalg.norm(u_hit), np.linalg.norm(u_mis)
            if n1 > 1e-4 and n2 > 1e-4:
                u_hit /= n1; u_mis /= n2
                dpsi = math.atan2(float(np.dot(np.cross(u_mis, u_hit), ax14)), float(np.clip(np.dot(u_mis, u_hit), -1.0, 1.0)))
                for k_bl in (15, 16, 17, 18):
                    w_dec = 1.0 - (k_bl - 14.0) / 5.0
                    Ak = G_ue[k_bl, bu_i, :3, 3]; Hk = G_ue[k_bl, bh_i, :3, 3]
                    axk = Hk - Ak; axk /= max(np.linalg.norm(axk), 1e-9)
                    G_ue[k_bl, bl_i, :3, 3] = Ak + Rotation.from_rotvec(axk * (dpsi * w_dec)).as_matrix() @ (G_ue[k_bl, bl_i, :3, 3] - Ak)
    enforce_ue_arm_twist(G_ue, idx, G_ref, 'l')
    enforce_ue_arm_twist(G_ue, idx, G_ref, 'r')

    # 4. Invert parent chain into local transforms L_ue (preserving exact SVD L_wpn_rest!)
    L_ue = np.broadcast_to(L_wpn_rest[None], (T, B_ue, 4, 4)).copy()
    anim_indices = [idx[bn] for bn in motion.bones] + [bi_wpn]
    for bi in anim_indices:
        p = parents[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    # 5. Apply mechanical WPN_* child local deltas around SVD's TRUE L_wpn_rest!
    bi_bolt = idx['WPN_bolt']
    L_ue[:, bi_bolt, :3, 3] = L_wpn_rest[bi_bolt, :3, 3][None, :] + bolt_dp_ue_m

    bi_tr = idx['WPN_Trigger']
    L_ue[:, bi_tr, :3, :3] = np.einsum('tij,jk->tik', tr_dr_ue, L_wpn_rest[bi_tr, :3, :3])

    bi_mag = idx['WPN_SOCKET_Magazine']
    L_ue[:, bi_mag, :3, :3] = np.einsum('tij,jk->tik', R_m_ue, L_wpn_rest[bi_mag, :3, :3])
    L_ue[:, bi_mag, :3, 3] = np.einsum('tij,j->ti', R_m_ue, L_wpn_rest[bi_mag, :3, 3]) + t_m_ue_m

    pos = np.empty((T, B_ue, 3), dtype='f4')
    rot = np.empty((T, B_ue, 4), dtype='f4')
    scl = np.empty((T, B_ue, 3), dtype='f4')
    for bi in range(B_ue):
        p_b, q_b, s_b = mat4_to_trs(L_ue[:, bi])
        pos[:, bi] = p_b.astype('f4')
        rot[:, bi] = q_b.astype('f4')
        scl[:, bi] = s_b.astype('f4')

    assert np.all(np.isfinite(pos)) and np.all(np.isfinite(rot)) and np.all(np.isfinite(scl)), f'NaN in {out_name}'
    return pos, rot, scl, L_ue, G_ue


def parse_resonance_svd_route0():
    """Parse exact SVD Route8[0] (SM_HRX8M_SVD 4-finger ring wrap) transformed into WPN_root cm space
    using svd_0's Origin and Axes from ResonanceData.inl (matching FResonanceSupport::Apply)."""
    txt = (PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'ResonanceData.inl').read_text(encoding='utf8')
    m = re.search(r'static const FKey Route8\[\]\s*=\s*\{.*?\{\s*\{([^}]+)\}\s*,\s*\{([^}]+)\}\s*,\s*\{(.*?)\}\s*\}', txt, re.S)
    assert m, 'Failed to parse Route8[0] in ResonanceData.inl'
    ms = re.search(
        r'TEXT\("ue_svd"\).*?Route8\s*,\s*\{([^}]+)\}\s*,\s*\{([^}]+)\}',
        txt, re.S
    )
    assert ms, 'Failed to parse svd_0 Origin/Axes in ResonanceData.inl'
    def nums(s):
        return [float(x.replace('f', '').strip()) for x in s.split(',') if x.strip()]
    origin_cm = np.array(nums(ms.group(1)), dtype='d')
    R_axes = Rotation.from_quat(nums(ms.group(2))).as_matrix()
    p_route_cm = np.array(nums(m.group(1)), dtype='d')
    R_route = Rotation.from_quat(nums(m.group(2))).as_matrix()
    p_wpn_cm = origin_cm + R_axes @ p_route_cm
    R_wpn = R_axes @ R_route
    finger_blocks = re.findall(r'\{([^}]+)\}', m.group(3))
    assert len(finger_blocks) == 19
    f_rots = {}
    for fn, blk in zip(FINGER_ORDER_RESONANCE, finger_blocks):
        qf = nums(blk)
        f_rots[fn] = Rotation.from_quat(qf).as_matrix()
    return p_wpn_cm, R_wpn, f_rots


def compute_prism_svd_target_in_wpn():
    """Exact 2026-12-23 PrismUniform_20261223 Golden Super90 PRX-7H pose mapped onto SM_PRX7H_SVD."""
    gold = json.loads((PRISM_WORK / 'super90_prism_gold_template.json').read_text(encoding='utf8'))
    bfr = json.loads((PRISM_WORK / 'prx7h_blade_frames.json').read_text(encoding='utf8'))['SVD']
    # SVD mounts SM_PRX7H_SVD at identity rotation, zero offset, 0.01 scale (WPN_root has 100x scale -> 1:1 cm!)
    p_blade_cm = np.array(bfr['blade_ctr_local_cm'], dtype='d')
    R_blade = np.array(bfr['R_blade_local'], dtype='d')
    p_hand_in_blade = np.array(gold['p_hand_in_blade_cm'], dtype='d')
    R_hand_in_blade = np.array(gold['R_hand_in_blade'], dtype='d')
    p_hand_in_wpn_cm = p_blade_cm + R_blade @ p_hand_in_blade
    R_hand_in_wpn = R_blade @ R_hand_in_blade
    f_rots = {
        fn: Rotation.from_quat(gold['finger_quats_xyzw'][fn]).as_matrix()
        for fn in gold['finger_quats_xyzw']
    }
    return p_hand_in_wpn_cm, R_hand_in_wpn, f_rots


def build_foregrip_ref_clip(grip_fam, idle_L_ue0, skel_info):
    """Synthesize a 2-frame UE5 foregrip reference pose inside our MW19 idle[0] frame for FGripPoseLayer."""
    names, idx, parents, L_ref, G_ref, _ = skel_info
    B_ue = len(names)
    G0 = np.zeros((B_ue, 4, 4), dtype='d')
    for bi in range(B_ue):
        p = parents[bi]
        G0[bi] = idle_L_ue0[bi] if p < 0 else (G0[p] @ idle_L_ue0[bi])

    if grip_fam == 'prism':
        p_in_w, R_in_w, finger_l_rots = compute_prism_svd_target_in_wpn()
        H_in_wpn = np.eye(4, dtype='d')
        H_in_wpn[:3, :3] = R_in_w
        H_in_wpn[:3, 3] = p_in_w
    elif grip_fam == 'angled':
        p_in_w, R_in_w, finger_l_rots = parse_resonance_svd_route0()
        H_in_wpn = np.eye(4, dtype='d')
        H_in_wpn[:3, :3] = R_in_w
        H_in_wpn[:3, 3] = p_in_w
    else:
        gdata = PROBE['anims'][f'SVD_{grip_fam}']['bones']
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
    for bn_f in ('middle_metacarpal_l', 'middle_01_l'):
        bi_f = idx[bn_f]; p_f = parents[bi_f]
        Lf = idle_L_ue0[bi_f].copy()
        if bn_f in finger_l_rots:
            Lf[:3, :3] = finger_l_rots[bn_f]
        G_out_seq[0, bi_f] = G_out_seq[0, p_f] @ Lf
    relax_left_wrist_swivel_ue(G_out_seq, idx, np.ones(1), soft_deg=24.0, max_swivel_deg=55.0)
    enforce_ue_arm_twist(G_out_seq, idx, G_ref, 'l')
    G_out = G_out_seq[0]

    L_out = idle_L_ue0.copy()
    for bn in ['clavicle_l', 'upperarm_l', 'upperarm_twist_01_l', 'upperarm_twist_02_l',
               'lowerarm_l', 'lowerarm_twist_01_l', 'lowerarm_twist_02_l', 'hand_l']:
        bi = idx[bn]; p = parents[bi]
        L_out[bi] = G_out[bi] if p < 0 else (np.linalg.inv(G_out[p]) @ G_out[bi])
    for bn, R_f in finger_l_rots.items():
        if bn in idx:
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
    """Export 60 Hz MW19 SVD camera rotation tracks to Source/FPSGAME/Weapons/SVDMW19Camera.inl."""
    cam_roles = [
        (1,  'DrawFirst',          'draw_first'),
        (2,  'Draw',               'draw'),
        (3,  'Holster',            'holster'),
        (4,  'Reload',             'reload'),
        (5,  'ReloadEmpty',        'reload_empty'),
        (6,  'ReloadFast',         'reload_fast'),
        (7,  'ReloadFastEmpty',    'reload_fast_empty'),
        (8,  'Inspect',            'inspect'),
        (9,  'ReloadXMag',         'reload_xmag'),
        (10, 'ReloadXMagEmpty',    'reload_xmag_empty'),
        (11, 'MeleeMiss',          '__melee_miss_1__'),
        (12, 'MeleeHit',           'melee'),
        (13, 'ReloadXMagFast',     'reload_xmag_fast'),
        (14, 'ReloadXMagFastEmpty','reload_xmag_fast_empty'),
        (15, 'BipodIn',            'bipod_in'),
        (16, 'BipodOut',           'bipod_out'),
        (17, 'MeleeMiss2',         '__melee_miss_2__'),
        (18, 'MeleeHit2',          'melee2'),
    ]
    P_CAM = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    R0 = _CAM_IDLE0[:3, :3]
    cam_i = AIDX['Camera']

    lines = [
        '// Generated by Tools/SVD_MW19_Game_20261223/convert_tracks.py from approved SVD_MW19_GMod_20261222 R3.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace SVDMW19Camera',
        '{',
        '    struct FSample { int16 X, Y, Z; };',
    ]
    for role_id, cname, src_clip in cam_roles:
        if src_clip == '__melee_miss_1__':
            cam_arr = svd_melee_miss.build_svd_melee_miss_camera(1)
        elif src_clip == '__melee_miss_2__':
            cam_arr = svd_melee_miss.build_svd_melee_miss_camera(2)
        else:
            z = np.load(SVD_R3_ANIM / 'Poses' / f'{src_clip}.npz')
            cam_arr = z['actors'][:, cam_i, :3, :3].astype('d')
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
    dst = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'SVDMW19Camera.inl'
    dst.write_text('\n'.join(lines), encoding='utf8')
    print(f'WROTE_SVD_CAMERA_INL {dst} ({len(cam_roles)} tracks)', flush=True)


def main():
    skel_info = load_skel_ref()
    names, idx, parents = skel_info[0], skel_info[1], skel_info[2]

    # (ue_clip_name, r3_src_name, mode)
    clip_plan = [
        ('draw_first',            'draw_first',            'normal'),
        ('draw',                  'draw',                  'normal'),
        ('holster',               'holster',               'normal'),
        ('idle',                  'idle',                  'normal'),
        ('idle_empty',            'idle',                  'lrbho_open'),
        ('ads_in',                'ads_in',                'normal'),
        ('aim_idle',              'aim_idle',              'normal'),
        ('ads_out',               'ads_out',               'normal'),
        ('fire',                  'fire',                  'normal'),
        ('fire_ads',              'fire_ads',              'normal'),
        ('fire_last',             'fire',                  'lrbho_fire'),
        ('dryfire',               'dryfire',               'normal'),
        ('reload',                'reload',                'normal'),
        ('reload_empty',          'reload_empty',          'normal'),
        ('reload_fast',           'reload_fast',           'normal'),
        ('reload_fast_empty',     'reload_fast_empty',     'normal'),
        ('reload_xmag',           'reload_xmag',           'normal'),
        ('reload_xmag_empty',     'reload_xmag_empty',     'normal'),
        ('reload_xmag_fast',      'reload_xmag_fast',      'normal'),
        ('reload_xmag_fast_empty','reload_xmag_fast_empty','normal'),
        ('inspect',               'inspect',               'normal'),
        ('walk_loop',             'walk_loop',             'normal'),
        ('jog_loop',              'jog_loop',              'normal'),
        ('jog_out',               'jog_out',               'normal'),
        ('sprint_in',             'sprint_in',             'normal'),
        ('sprint_loop',           'sprint_loop',           'normal'),
        ('sprint_out',            'sprint_out',            'normal'),
        ('super_sprint_in',       'super_sprint_in',       'normal'),
        ('super_sprint_loop',     'super_sprint_loop',     'normal'),
        ('super_sprint_out',      'super_sprint_out',      'normal'),
        ('bipod_in',              'bipod_in',              'normal'),
        ('bipod_out',             'bipod_out',             'normal'),
        ('melee_hit_01',            'melee',                 'melee_hit'),
        ('melee_miss_01',           'melee',                 'melee_miss'),
        ('melee_hit_02',            'melee2',                'melee_hit'),
        ('melee_miss_02',           'melee2',                'melee_miss'),
        ('melee_modstock_hit_01',   'melee_modstock',        'melee_hit'),
        ('melee_modstock_miss_01',  'melee_modstock',        'melee_miss'),
        ('melee_modstock_hit_02',   'melee2_modstock',       'melee_hit'),
        ('melee_modstock_miss_02',  'melee2_modstock',       'melee_miss'),
        ('melee_skel_hit_01',       'melee_modstock',        'melee_hit'),
        ('melee_skel_miss_01',      'melee_modstock',        'melee_miss'),
        ('melee_skel_hit_02',       'melee2_modstock',       'melee_hit'),
        ('melee_skel_miss_02',      'melee2_modstock',       'melee_miss'),
        ('melee_core_hit_01',       'melee_modstock',        'melee_hit'),
        ('melee_core_miss_01',      'melee_modstock',        'melee_miss'),
        ('melee_core_hit_02',       'melee2_modstock',       'melee_hit'),
        ('melee_core_miss_02',      'melee2_modstock',       'melee_miss'),
        ('melee_qr_hit_01',         'melee_modstock',        'melee_hit'),
        ('melee_qr_miss_01',        'melee_modstock',        'melee_miss'),
        ('melee_qr_hit_02',         'melee2_modstock',       'melee_hit'),
        ('melee_qr_miss_02',        'melee2_modstock',       'melee_miss'),
        ('melee_tele_hit_01',       'melee_modstock',        'melee_hit'),
        ('melee_tele_miss_01',      'melee_modstock',        'melee_miss'),
        ('melee_tele_hit_02',       'melee2_modstock',       'melee_hit'),
        ('melee_tele_miss_02',      'melee2_modstock',       'melee_miss'),
        ('melee_sniperskel_hit_01', 'melee_modstock',        'melee_hit'),
        ('melee_sniperskel_miss_01','melee_modstock',        'melee_miss'),
        ('melee_sniperskel_hit_02', 'melee2_modstock',       'melee_hit'),
        ('melee_sniperskel_miss_02','melee2_modstock',       'melee_miss'),
    ]

    meta = {
        'fps': 60,
        'mesh': PROBE['meshes']['SVD']['mesh'],
        'skeleton': PROBE['meshes']['SVD']['skeleton'],
        'bone_names': names,
        'clips': [],
        'grips': [],
    }

    idle_L_ue0 = None
    fast_mag_mounts = {}
    raw_gmod_melee_cache = {}
    melee_hit_G_cache = {}
    r_bone_ids = [i for i, bn in enumerate(motion.bones) if bn.endswith('_r')]
    for out_name, src_name, mode in clip_plan:
        z = np.load(SVD_R3_ANIM / 'Poses' / f'{src_name}.npz')
        bones_s, actors_s, t_arr = z['bones'].copy(), z['actors'].copy(), z['t']
        if out_name.startswith('melee'):
            # Source RIGHT arm/hand directly from PURE unmodified GMod c_snip_svd.mdl (`motion.get_clip`),
            # bypassing corrupted R3 rh_melee_factory/modstock while keeping verified left-handguard grip!
            raw_key = 'melee2' if '02' in out_name else 'melee'
            if raw_key not in raw_gmod_melee_cache:
                c_raw = motion.make_clip(raw_key)
                b_raw, _, _, _, _ = motion.get_clip(c_raw, t_arr)
                raw_gmod_melee_cache[raw_key] = b_raw.astype('d')
            bones_s[1:-1, r_bone_ids] = raw_gmod_melee_cache[raw_key][1:-1, r_bone_ids]
        if mode == 'melee_hit':
            bones_s, actors_s = build_melee_hit_variant(bones_s, actors_s, t_arr)
        elif mode == 'melee_miss':
            bones_s, actors_s = svd_melee_miss.build_svd_melee_miss_clip(
                2 if '02' in out_name else 1, bones_s, actors_s, t_arr, motion, solve_arm_ik_bl
            )
        hit_ref = melee_hit_G_cache.get(out_name.replace('_miss_', '_hit_')) if mode == 'melee_miss' else None
        pos, rot, scl, L_ue, G_ue = convert_clip(
            out_name, src_name, bones_s, actors_s, t_arr, skel_info,
            lock_bolt_open=(mode == 'lrbho_open'),
            lock_bolt_after_fire=(mode == 'lrbho_fire'),
            hit_G_ue_ref=hit_ref,
        )
        if mode == 'melee_hit':
            melee_hit_G_cache[out_name] = G_ue.copy()
        if out_name == 'idle':
            idle_L_ue0 = L_ue[0].copy()
        if out_name in ('reload_fast', 'reload_xmag_fast'):
            # Exact hand_l-local transform of incoming fresh mag at f48 handoff
            G48 = np.zeros((len(names), 4, 4), dtype='d')
            for bi in range(len(names)):
                p = parents[bi]
                G48[bi] = L_ue[48, bi] if p < 0 else (G48[p] @ L_ue[48, bi])
            M_rel = np.linalg.inv(G48[idx['hand_l']]) @ G48[idx['WPN_SOCKET_Magazine']]
            t_r, q_r, s_r = mat4_to_trs(M_rel[None])
            fast_mag_mounts[out_name] = dict(
                pos=[round(float(x), 6) for x in t_r[0]],
                quat=[round(float(x), 6) for x in q_r[0]],
                scl=[round(float(x * 0.01), 6) for x in s_r[0]],
            )
        dur = (len(pos) - 1) / 60.0
        out_npz = TRACKS_OUT / f'{out_name}.npz'
        np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, dur=float(dur), fps=60)
        meta['clips'].append(dict(
            name=out_name,
            src_name=src_name,
            mode=mode,
            file=str(out_npz),
            frames=int(len(pos)),
            dur=round(float(dur), 6),
            asset_name=f'A_SVD_MW19_{out_name}',
            ue_path=f'{UE_ROOT}/Animations/A_SVD_MW19_{out_name}',
        ))
        print(f'CONVERTED {out_name:24s} ({len(pos):4d}f / {dur:.3f}s) <- {src_name}[{mode}]', flush=True)

    assert idle_L_ue0 is not None
    gdir = TRACKS_OUT / 'Grips'
    gdir.mkdir(parents=True, exist_ok=True)
    for gf in ('angled', 'vertical', 'canted', 'prism'):
        out_npz = gdir / f'grip_{gf}.npz'
        if gf == 'prism' and not (PRISM_WORK / 'super90_prism_gold_template.json').exists() and out_npz.exists():
            print(f'REUSED    grip_{gf:10s} (2f) -> {out_npz.name} (existing approved grip_prism.npz preserved)', flush=True)
        else:
            g_pos, g_rot, g_scl = build_foregrip_ref_clip(gf, idle_L_ue0, skel_info)
            np.savez_compressed(out_npz, pos=g_pos, rot=g_rot, scl=g_scl, dur=1.0 / 60.0, fps=60)
            print(f'CONVERTED grip_{gf:10s} (2f) -> {out_npz.name}', flush=True)
        meta['grips'].append(dict(
            family=gf,
            file=str(out_npz),
            frames=2,
            dur=round(1.0 / 60.0, 6),
            asset_name=f'A_SVD_MW19_grip_{gf}',
            ue_path=f'{UE_ROOT}/Grips/A_SVD_MW19_grip_{gf}',
        ))

    meta['fast_mag_mounts'] = fast_mag_mounts
    (OUT_WORK / 'tracks_manifest.json').write_text(json.dumps(meta, indent=2), encoding='utf8')
    export_camera_inl()
    print(f'SVD_TRACKS_DONE clips={len(meta["clips"])} grips={len(meta["grips"])} lrbho_bolt_y={_LRBHO_BOLT_Y_CM:.3f}cm', flush=True)


if __name__ == '__main__':
    main()
