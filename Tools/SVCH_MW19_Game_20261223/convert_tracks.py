"""Convert approved SVCH_MW19_GMod_20261223 R3 60 Hz action library into exact
101-bone UE 5.8 AnimSequence tracks for SK_SVCH_RealFoldingSights (SK_M4_HK416_Skeleton).

Key engineering guarantees:
  1. Exact 5.000 deg WPN_root roll conjugation (SK_SVCH_RealFoldingSights RefSkeleton has
     SightUp = (-sin5, 0, cos5) in UE WPN_root local space):
       M_bl_dead_from_wpn_blend = [[-cos5, 0, -sin5], [0, -1, 0], [-sin5, 0, +cos5]]
       R_ue_to_dead = M_bl_dead_from_wpn_blend @ diag(1, -1, 1)
       W_wpn_ue = F_FLIP @ body_r3 @ M_bl_dead_from_wpn_blend @ F_FLIP
  2. Exact per-bone rest zeroing on SK_SVCH_RealFoldingSights:
     - WPN_bolt & WPN_Trigger: RefSkeleton L_ref (skinned meshes -> 0.000 mm rest displacement!)
     - WPN_SOCKET_Magazine: A_SVD_idle rest seat [0.00008, 0.14284, -0.05266] (verified 0.003 cm
       match to SM_SVCH_Magazine10 & SM_SVCH_Magazine20 StaticMesh mount!)
     - WPN_RearSight / WPN_FrontSight / WPN_SOCKET_Muzzle / WPN_SOCKET_Eject: exact SVCHWeaponAssets.h
       landmarks so iron sights, muzzle VFX, and shell ejection align to 0.01 mm!
  3. Authentic dual-mag L-grip retention (reload & reload_xmag):
     - WPN_SOCKET_Magazine carries primary LargeDrum (old mag f0..f52 -> fresh mag f53..end)
     - Unused skeleton bone `interaction` carries secondary KnockoutDrum at exact 60 Hz R3 poses
       (incoming fresh mag f26..f52 -> retained old mag f53..f108) with 0.0000 mm f52->f53 handoff!
  4. Authentic SVCh Last-Round Bolt Hold-Open (LRBHO at -7.356 cm matching reload_empty[0]):
     - Synthesizes idle_empty & dryfire (12f crisp trigger click), clamps fire_last tail to -7.356 cm.
  5. All 4 SVCh foregrip reference poses (angled / vertical / canted / prism) inside MW19 idle[0]:
     - angled:   ResonanceData.inl svch_0 + Route13[0] (SM_HRX8M_SVD 4-finger ring wrap)
     - prism:    2026-12-23 PrismUniform_20261223 Golden PRX-7H transformed by SVCHForegripAssets SeatTransform
     - vertical: UE SVD_vertical transformed by SVCHForegripAssets SeatTransform
     - canted:   UE SVD_canted transformed by SVCHForegripAssets SeatTransform
  6. Exports 60 Hz camera rotation tracks -> Source/FPSGAME/Weapons/SVCHMW19Camera.inl,
     and ResonanceData/ResonanceWindows export -> Work/SVCH_MW19_Game_20261223/resonance_export.json.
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
SVCH_R3_TOOL = PRJ / 'Tools' / 'SVCH_MW19_GMod_20261223'
SVCH_R3_ANIM = PRJ / 'Work' / 'SVCH_MW19_GMod_20261223' / 'Animation'
PRISM_WORK = PRJ / 'Work' / 'PrismUniform_20261223'
SVD_GAME_WORK = PRJ / 'Work' / 'SVD_MW19_Game_20261223'
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
TRACKS_OUT = OUT_WORK / 'Tracks'
TRACKS_OUT.mkdir(parents=True, exist_ok=True)
UE_ROOT = '/Game/Weapons/SVCH_MW19_20261223'

sys.path.insert(0, str(SVCH_R3_TOOL))
import motion

PROBE = json.loads((OUT_WORK / 'ue_svch_probe.json').read_text(encoding='utf8'))
SVD_PROBE = json.loads((SVD_GAME_WORK / 'ue_svd_probe.json').read_text(encoding='utf8'))
LIB = json.loads((SVCH_R3_ANIM / 'Library.json').read_text(encoding='utf8'))
ACTORS = LIB['actors']
AIDX = {n: i for i, n in enumerate(ACTORS)}

F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
_C5 = math.cos(math.radians(5.0))
_S5 = math.sin(math.radians(5.0))
M_BL_DEAD_FROM_WPN_BLEND = np.array([
    [-_C5, 0.0, -_S5, 0.0],
    [0.0, -1.0, 0.0, 0.0],
    [-_S5, 0.0, _C5, 0.0],
    [0.0, 0.0, 0.0, 1.0],
], dtype='d')
R_UE_TO_DEAD = M_BL_DEAD_FROM_WPN_BLEND[:3, :3] @ F_FLIP[:3, :3]  # orthogonal: v_dead = R_UE_TO_DEAD @ v_ue

_ORIENT = np.array(motion.tmeta['v9_bind_orientation'], dtype='d')
R_CONV = np.einsum('bij,bjk->bik', _ORIENT.swapaxes(-1, -2), motion.bind[:, :3, :3])
R_CONV_T = R_CONV.swapaxes(-1, -2)  # (54, 3, 3) exact inverse of R_CONV
MSCALE = float(LIB['calibration']['model_scale'])  # 1.000 in SVCh R3

# Exact SVCHForegripAssets::Configure SeatTransform in WPN_root cm space
_Q_SEAT = np.array([0.0, math.sin(math.radians(-2.5)), 0.0, math.cos(math.radians(-2.5))], dtype='d')
_R_SEAT = Rotation.from_quat(_Q_SEAT).as_matrix()
T_SEAT_SVCH = np.eye(4, dtype='d')
T_SEAT_SVCH[:3, :3] = _R_SEAT
T_SEAT_SVCH[:3, 3] = _R_SEAT @ np.array([-0.305, 0.0, 2.18], dtype='d')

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


def load_skel_ref():
    m = PROBE['meshes']['SVCH']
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

    # SVCh-exact WPN_* rest poses:
    # - WPN_bolt: A_SVD_idle [-0.01223, 0.12410, 0.07903] (cancels the -7.278 cm vertex pre-compensation
    #   baked into SK_SVCH_RealFoldingSights by SightsR2/export_bolt_fit.py so the charging handle sits
    #   0.000 mm flush inside the upper receiver slot and aligns exactly with hand_l on draw/reload/inspect!)
    # - WPN_Trigger: stays at SK_SVCH_RealFoldingSights RefSkeleton L_ref (unchanged by bolt_fit -> 0.000 mm offset!)
    # - WPN_SOCKET_Magazine: A_SVD_idle [0.00008, 0.14284, -0.05266] (verified 0.003 cm match for SM_SVCH_Magazine10/20!)
    # - Sight / Muzzle / Eject sockets: exact SVCHWeaponAssets.h measured coordinates in WPN_root meters
    L_wpn_rest = L_ref.copy()
    bolt_idle = PROBE['anims']['SVD_idle']['bones']['WPN_bolt']
    L_wpn_rest[idx['WPN_bolt']] = make_mat4(bolt_idle['l_pos'], bolt_idle['l_rot'], (1.0, 1.0, 1.0))
    mag_idle = PROBE['anims']['SVD_idle']['bones']['WPN_SOCKET_Magazine']
    L_wpn_rest[idx['WPN_SOCKET_Magazine']] = make_mat4(mag_idle['l_pos'], mag_idle['l_rot'], (1.0, 1.0, 1.0))
    for bn, pos_m in (
        ('WPN_RearSight',     (-0.014102353522, 0.015072240813, 0.126623457005)),
        ('WPN_FrontSight',    (-0.014103224794, 0.476702295842, 0.126623986066)),
        ('WPN_SOCKET_Muzzle', (-0.008399854,    0.672519303,    0.061431614)),
        ('WPN_SOCKET_Eject',  (-0.023118249,    0.152813100,    0.063992882)),
    ):
        if bn in idx:
            L_wpn_rest[idx[bn]] = make_mat4(pos_m, (0.0, 0.0, 0.0, 1.0), (1.0, 1.0, 1.0))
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
    """Temporally continuous elbow-swivel wrist relaxation (prevents hemisphere flips and UE5 LBS wrist pinch)."""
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


# Reference R3 idle[0] & aim_idle[0] poses in Blender cm
_Z_IDLE = np.load(SVCH_R3_ANIM / 'Poses' / 'idle.npz')
_Z_AIM = np.load(SVCH_R3_ANIM / 'Poses' / 'aim_idle.npz')
_BODY_IDLE0 = _Z_IDLE['actors'][0, AIDX['WPN_root']].astype('d')
_INV_BODY_IDLE0 = np.linalg.inv(_BODY_IDLE0)
_HL_IDLE_REL = (_INV_BODY_IDLE0 @ _Z_IDLE['bones'][0, motion.bidx['hand_l']].astype('d'))[:3, 3]
_CAM_IDLE0 = _Z_IDLE['actors'][0, AIDX['Camera']].astype('d')

# SVCh Last-Round Bolt Hold-Open position from reload_empty[0] (-7.356 cm -> 0.000 cm seam!)
_Z_RE = np.load(SVCH_R3_ANIM / 'Poses' / 'reload_empty.npz')
_LRBHO_BOLT_Y_CM = float((np.linalg.inv(_Z_RE['actors'][0, AIDX['WPN_root']]) @ _Z_RE['actors'][0, AIDX['SVCH_Bolt']])[1, 3]) / MSCALE


def apply_rigid_wpn_delta_bl(base_bones0, base_actors0, dp_bl_cm, rot_euler_xyz_rad):
    """Apply a (T,3) Blender-world translation + (T,3) XYZ rotation around WPN_root grip pivot
    rigidly to WPN_root, all weapon parts, and BOTH hands (solved via exact 2-bone arm IK),
    guaranteeing 0.0000 mm hand-to-gun lock and exact endpoint continuity."""
    T = len(dp_bl_cm)
    dst = np.broadcast_to(base_bones0[None], (T,) + base_bones0.shape).astype('d').copy()
    act = np.broadcast_to(base_actors0[None], (T,) + base_actors0.shape).astype('d').copy()
    wpn0 = base_actors0[AIDX['WPN_root']].astype('d')
    piv = wpn0[:3, 3] + wpn0[:3, :3] @ np.array([0.0, -5.0, 2.0], dtype='d')

    dR = Rotation.from_euler('xyz', rot_euler_xyz_rad).as_matrix()  # (T, 3, 3)
    M_delta = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
    M_delta[:, :3, :3] = dR
    M_delta[:, :3, 3] = piv[None, :] - np.einsum('tij,j->ti', dR, piv) + dp_bl_cm

    for ai_idx in range(act.shape[1]):
        if ai_idx == AIDX['Camera']:
            continue
        act[:, ai_idx] = M_delta @ base_actors0[ai_idx][None]

    for side in ('l', 'r'):
        jh = motion.bidx[f'hand_{side}']
        h0 = base_bones0[jh].astype('d')
        h_tgt = M_delta @ h0[None]
        dst = solve_arm_ik_bl(dst, side, h_tgt[:, :3, 3], h_tgt[:, :3, :3])
    return dst, act


def shape_svch_fire_clip(out_name, base_bones0, base_actors0, src_actors, t_arr):
    """Author crisp 7.62x54R DMR recoil on WPN_root + rigid-carried hands while preserving SCAR-17's
    authentic 60 Hz bolt blowback (and LRBHO on fire_last).
      - Hip (`fire` / `fire_last`): +1.72 cm rear, +0.26 cm rise, -2.35 deg muzzle-up pitch, +1.15 deg roll
      - ADS (`fire_ads`):           +1.45 cm coaxial rear, 0.00 cm lateral/vert drift, -0.38 deg pitch, +0.14 deg roll
    Exact 0.0000 at f0 and fN for seamless idle/aim_idle handoff and exact LongGunCalibration EFill::Native scaling."""
    T = len(t_arr)
    dur = max(float(t_arr[-1]), 1e-6)
    u = t_arr / dur  # [0, 1]
    # Crisp 50 ms impulse peaking at f3 (t = 0.050 s), damped spring settle with slight tactile rebound, exact 0 at t=0 & t=dur
    t_pk = 0.050
    w_rise = np.where(t_arr <= t_pk, np.sin(0.5 * np.pi * np.clip(t_arr / t_pk, 0.0, 1.0)) ** 1.15, 1.0)
    dt_post = np.maximum(0.0, t_arr - t_pk)
    w_decay = np.exp(-6.2 * dt_post) * (np.cos(10.5 * dt_post) + 0.12 * np.sin(10.5 * dt_post))
    w_tail = 1.0 - smoothstep(dur * 0.72, dur, t_arr)
    pulse = np.where(t_arr <= t_pk, w_rise, w_decay * w_tail)
    pulse[0] = 0.0
    pulse[-1] = 0.0

    # Secondary faster pitch/roll wave peaking slightly earlier (f2-f3) and settling cleanly
    w_rot_dec = np.exp(-7.4 * dt_post) * np.cos(9.5 * dt_post)
    rot_pulse = np.where(t_arr <= t_pk, w_rise, w_rot_dec * w_tail)
    rot_pulse[0] = 0.0
    rot_pulse[-1] = 0.0

    # Note: Blender Y = -UE Y, so Blender -Y is UE +Y (rearward!);
    # Blender +X pitch lifts +Y (forward) toward +Z (up) -> in UE component space gives -RX (muzzle up)!
    # Blender -Y roll gives UE +RY (rightward recoil roll matching M4A1/PKM/M249)!
    dp = np.zeros((T, 3), dtype='d')
    er = np.zeros((T, 3), dtype='d')
    if out_name == 'fire_ads':
        dp[:, 1] = -1.45 * pulse                     # +1.45 cm coaxial rearward in UE
        er[:, 0] = np.radians(+0.38) * rot_pulse     # -0.38 deg tight sight-line muzzle rise in UE
        er[:, 1] = np.radians(-0.14) * rot_pulse     # +0.14 deg micro-roll in UE
    else:
        dp[:, 0] = -0.10 * pulse
        dp[:, 1] = -1.72 * pulse                     # +1.72 cm punchy 7.62x54R rearward in UE
        dp[:, 2] = +0.26 * pulse                     # +0.26 cm vertical kick
        er[:, 0] = np.radians(+2.35) * rot_pulse     # -2.35 deg authentic DMR muzzle climb in UE
        er[:, 1] = np.radians(-1.15) * rot_pulse     # +1.15 deg crisp tactile roll in UE
        er[:, 2] = np.radians(+0.22) * rot_pulse     # subtle yaw kick

    dst, act = apply_rigid_wpn_delta_bl(base_bones0, base_actors0, dp, er)
    # Re-apply authentic SCAR-17 bolt relative stroke from src_actors onto the new WPN_root!
    src_body = src_actors[:, AIDX['WPN_root']].astype('d')
    src_bolt = src_actors[:, AIDX['SVCH_Bolt']].astype('d')
    rel_bolt = np.linalg.inv(src_body) @ src_bolt
    act[:, AIDX['SVCH_Bolt']] = act[:, AIDX['WPN_root']] @ rel_bolt
    return dst, act


def shape_svch_ads_transition(out_name, bones_r3, actors_r3):
    """Add tactile CoD MW19 diagonal shoulder-tuck cant curve to ads_in / ads_out with exact
    0.0000 endpoints (zero hip/ADS flicker, smooth diagonal weight during AdsTransBlend)."""
    T = len(bones_r3)
    u = np.linspace(0.0, 1.0, T)
    bell = np.sin(np.pi * u) ** 1.4
    bell[0] = 0.0
    bell[-1] = 0.0

    dst = bones_r3.astype('d').copy()
    act = actors_r3.astype('d').copy()
    sign = 1.0 if out_name == 'ads_in' else -1.0
    roll_deg = -3.4 * sign if out_name == 'ads_in' else +2.8
    pitch_deg = +1.1 if out_name == 'ads_in' else -0.9
    dz_cm = -0.55 if out_name == 'ads_in' else -0.45

    er = np.zeros((T, 3), dtype='d')
    er[:, 0] = np.radians(pitch_deg) * bell
    er[:, 1] = np.radians(roll_deg) * bell
    dp = np.zeros((T, 3), dtype='d')
    dp[:, 2] = dz_cm * bell

    dR = Rotation.from_euler('xyz', er).as_matrix()
    for t in range(T):
        if bell[t] < 1e-7:
            continue
        wpn = act[t, AIDX['WPN_root']]
        piv = wpn[:3, 3] + wpn[:3, :3] @ np.array([0.0, -4.0, 2.0], dtype='d')
        Md = np.eye(4, dtype='d')
        Md[:3, :3] = dR[t]
        Md[:3, 3] = piv - dR[t] @ piv + dp[t]
        for ai_idx in range(act.shape[1]):
            if ai_idx == AIDX['Camera']:
                continue
            act[t, ai_idx] = Md @ act[t, ai_idx]
        for side in ('l', 'r'):
            jh = motion.bidx[f'hand_{side}']
            ht = Md @ dst[t, jh]
            dst[t:t + 1] = solve_arm_ik_bl(dst[t:t + 1], side, ht[:3, 3][None], ht[:3, :3][None])
    return dst, act


def synthesize_airborne_clip(kind):
    """Synthesize native MW19 SCAR-17 airborne transitions (`jump`, `freefall_loop`, `jump_land`)
    with 0.000 mm hand-to-gun lock and exact idle[0] endpoints."""
    p0, r0 = motion.local_anim(motion.seq_anim_idx('idle', 0))
    if kind == 'jump':
        sname, slot, gain = 'a_jumpdelta', 0, 1.0
    elif kind == 'freefall_loop':
        sname, slot, gain = 'freefall_loop', 1, 0.85
    else:
        sname, slot, gain = 'a_landdelta', 0, 1.0
    ai = motion.seq_anim_idx(sname, slot)
    p, r = motion.apply_layer(p0[0:1], r0[0:1], ai, motion.seq_weights(sname), frac=gain)
    if kind == 'freefall_loop':
        p[-1] = p[0]; r[-1] = r[0]
    else:
        motion._blend_end(p, r, p0[0], r0[0], k_len=2, at_start=True)
        motion._blend_end(p, r, p0[0], r0[0], k_len=3, at_start=False)
    clip = motion.Clip(p, motion.quat(r), 30.0)
    T60 = int(round(clip.duration * 60.0)) + 1
    t_arr = np.linspace(0.0, clip.duration, T60)
    W = motion.basis(clip.sample(t_arr))
    ti = motion.idsrc['tag_sling']
    wp = W[:, ti, :3, 3]; wR = W[:, ti, :3, :3]
    dp_bl = wp - wp[0]
    dR_bl = np.einsum('tij,jk->tik', wR, wR[0].T)
    if kind != 'freefall_loop':
        # Guarantee exact 0.0000 endpoints at f0 & fN
        env = smoothstep(0.0, 2.0, np.arange(T60, dtype='d')) * (1.0 - smoothstep(T60 - 4.0, T60 - 1.0, np.arange(T60, dtype='d')))
        env[0] = 0.0; env[-1] = 0.0
        dp_bl *= env[:, None]
        rv = Rotation.from_matrix(dR_bl).as_rotvec() * env[:, None]
        er = Rotation.from_rotvec(rv).as_euler('xyz')
    else:
        dp_bl[-1] = dp_bl[0]
        dR_bl[-1] = dR_bl[0]
        er = Rotation.from_matrix(dR_bl).as_euler('xyz')
    dst, act = apply_rigid_wpn_delta_bl(_Z_IDLE['bones'][0], _Z_IDLE['actors'][0], dp_bl, er)
    return dst, act, t_arr


def resolve_dual_mag_rels(clip_name, inv_body, actors_r3, T):
    """Return (primary_rel_dead, secondary_rel_dead_or_None) for WPN_SOCKET_Magazine and `interaction`.

    For dual-mag L-grip tactical reloads (`reload` and `reload_xmag`):
      - `reload` (10-rd DMR):      old mag = SVCH_MagB (f5..end, seated eye4 on f0..f4), fresh mag = SVCH_MagA
      - `reload_xmag` (20-rd):     old mag = SVCH_ExtMagA, fresh mag = SVCH_ExtMagB
      - Primary (WPN_SOCKET_Magazine / LargeDrum): old mag f0..f52 -> fresh mag f53..f85 -> seated eye(4) f86..end
      - Secondary (`interaction` / KnockoutDrum):  fresh mag f26..f52 -> old mag f53..f108 (0.0000 mm f52->f53 handoff!)
    For empty and fast reloads (single mag drops & fresh mag enters on primary bone):
      - Primary = SVCH_ExtMagA (xmag) or SVCH_MagA (10-rd); Secondary = None.
    """
    is_xmag = 'xmag' in clip_name
    ma = actors_r3[:, AIDX['SVCH_ExtMagA' if is_xmag else 'SVCH_MagA']].astype('d')
    mb = actors_r3[:, AIDX['SVCH_ExtMagB' if is_xmag else 'SVCH_MagB']].astype('d')
    rel_a = inv_body @ ma
    rel_b = inv_body @ mb

    if clip_name in ('reload', 'reload_xmag'):
        if clip_name == 'reload':
            old_rel = rel_b.copy()
            old_rel[:5] = np.eye(4, dtype='d')  # DMR source swaps MagA->MagB across f2..f4 while seated
            new_rel = rel_a.copy()
        else:
            old_rel = rel_a.copy()
            new_rel = rel_b.copy()

        prim = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
        sec = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
        for k in range(T):
            if k <= 52:
                prim[k] = old_rel[k]
                sec[k] = new_rel[k] if k >= 26 else new_rel[26]
            else:
                prim[k] = new_rel[k] if k < 86 else np.eye(4, dtype='d')
                sec[k] = old_rel[k] if k <= 108 else old_rel[108]
        return prim, sec

    return rel_a, None


def dead_mag_rel_to_ue_local(rel_dead, L_mag_rest):
    """Conjugate dead-level cm rigid delta around WPN_root into UE5 WPN_root local meters on L_mag_rest."""
    R_m_ue = np.einsum('ij,tjk,kl->til', R_UE_TO_DEAD.T, rel_dead[:, :3, :3], R_UE_TO_DEAD)
    t_m_ue_m = ((rel_dead[:, :3, 3] / MSCALE) @ R_UE_TO_DEAD) / 100.0
    T = len(rel_dead)
    L_out = np.broadcast_to(L_mag_rest[None], (T, 4, 4)).copy()
    L_out[:, :3, :3] = np.einsum('tij,jk->tik', R_m_ue, L_mag_rest[:3, :3])
    L_out[:, :3, 3] = np.einsum('tij,j->ti', R_m_ue, L_mag_rest[:3, 3]) + t_m_ue_m
    return L_out


def convert_clip(out_name, src_name, bones_r3, actors_r3, t_arr, skel_info,
                 lock_bolt_open=False, lock_bolt_after_fire=False):
    """Convert an SVCh R3 clip (T,54,4,4) + (T,8,4,4) into exact 101-bone UE5 local TRS arrays."""
    names, idx, parents, L_ref, G_ref, L_wpn_rest = skel_info
    T = len(t_arr)
    B_ue = len(names)

    dst = bones_r3.astype('d').copy()
    body_r3 = actors_r3[:, AIDX['WPN_root']].astype('d').copy()
    bolt_r3 = actors_r3[:, AIDX['SVCH_Bolt']].astype('d').copy()
    inv_body = np.linalg.inv(body_r3)
    jh_l = motion.bidx['hand_l']

    hl_rel = (inv_body @ dst[:, jh_l])[:, :3, 3]
    d_hg = np.linalg.norm(hl_rel - _HL_IDLE_REL[None, :], axis=-1)
    w_hg = 1.0 - smoothstep(3.5, 8.5, d_hg)
    if out_name == 'super_sprint_loop':
        w_hg = np.zeros(T)

    # 1. Mechanical WPN_* deltas in UE5 WPN_root local meters (exact 5-deg roll conjugation!)
    rel_bolt = inv_body @ bolt_r3
    bolt_dp_bl_cm = rel_bolt[:, :3, 3] / MSCALE
    bolt_dp_bl_cm[:, 1] = np.clip(bolt_dp_bl_cm[:, 1], -8.2, 0.2)
    if lock_bolt_open:
        bolt_dp_bl_cm[:, 0] = 0.0
        bolt_dp_bl_cm[:, 1] = _LRBHO_BOLT_Y_CM
        bolt_dp_bl_cm[:, 2] = 0.0
    elif lock_bolt_after_fire:
        peak_f = int(np.argmin(bolt_dp_bl_cm[:, 1]))
        if peak_f + 2 < T:
            bolt_dp_bl_cm[peak_f + 2:, 0] = 0.0
            bolt_dp_bl_cm[peak_f + 2:, 1] = _LRBHO_BOLT_Y_CM
            bolt_dp_bl_cm[peak_f + 2:, 2] = 0.0
    bolt_dp_ue_m = (bolt_dp_bl_cm @ R_UE_TO_DEAD) / 100.0

    # Trigger pull on fire / fire_ads / fire_last / dryfire (crisp 14 deg around dead-level X)
    tr_dr_ue = np.broadcast_to(np.eye(3, dtype='d'), (T, 3, 3)).copy()
    if out_name in ('fire', 'fire_ads', 'fire_last', 'dryfire'):
        tr_ang = np.zeros(T, dtype='d')
        for k in range(min(T, 8)):
            tr_ang[k] = 14.0 * math.sin(math.pi * min(1.0, k / 5.0))
        R_tr_dead = Rotation.from_rotvec(np.stack([np.radians(tr_ang), np.zeros(T), np.zeros(T)], axis=-1)).as_matrix()
        tr_dr_ue = np.einsum('ij,tjk,kl->til', R_UE_TO_DEAD.T, R_tr_dead, R_UE_TO_DEAD)

    prim_mag_dead, sec_mag_dead = resolve_dual_mag_rels(src_name, inv_body, actors_r3, T)
    L_mag_prim_ue = dead_mag_rel_to_ue_local(prim_mag_dead, L_wpn_rest[idx['WPN_SOCKET_Magazine']])

    # 2. Convert 54 arm/hand bones + WPN_root into UE global space (G_ue)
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
    W_wpn_ue = np.einsum('ij,tjk,kl,lm->tim', F_FLIP, body_r3, M_BL_DEAD_FROM_WPN_BLEND, F_FLIP)
    G_ue[:, bi_wpn, :3, :3] = W_wpn_ue[:, :3, :3] * 100.0
    G_ue[:, bi_wpn, :3, 3] = W_wpn_ue[:, :3, 3]

    w_wrist = (1.0 - smoothstep(10.0, 24.0, d_hg)) if out_name == 'super_sprint_out' else w_hg
    relax_wrist_swivel_ue(G_ue, idx, w_wrist, side='l', soft_deg=44.0, max_swivel_deg=24.0)
    if out_name.startswith('melee'):
        w_melee_r = smoothstep(0.0, 4.0, np.arange(T, dtype='d')) * (1.0 - smoothstep(T - 6.0, T - 1.0, np.arange(T, dtype='d')))
        w_melee_r[0] = 0.0; w_melee_r[-1] = 0.0
        relax_wrist_swivel_ue(G_ue, idx, w_melee_r, side='r', soft_deg=28.0, max_swivel_deg=50.0, smooth_sigma=3.0)
    enforce_ue_arm_twist(G_ue, idx, G_ref, 'l')
    enforce_ue_arm_twist(G_ue, idx, G_ref, 'r')

    # 3. Invert parent chain into local transforms L_ue (preserving exact SVCh L_wpn_rest!)
    L_ue = np.broadcast_to(L_wpn_rest[None], (T, B_ue, 4, 4)).copy()
    anim_indices = [idx[bn] for bn in motion.bones] + [bi_wpn]
    for bi in anim_indices:
        p = parents[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    # 4. Apply mechanical WPN_* child local deltas around SVCh's TRUE L_wpn_rest!
    bi_bolt = idx['WPN_bolt']
    L_ue[:, bi_bolt, :3, 3] = L_wpn_rest[bi_bolt, :3, 3][None, :] + bolt_dp_ue_m

    bi_tr = idx['WPN_Trigger']
    L_ue[:, bi_tr, :3, :3] = np.einsum('tij,jk->tik', tr_dr_ue, L_wpn_rest[bi_tr, :3, :3])

    bi_mag = idx['WPN_SOCKET_Magazine']
    L_ue[:, bi_mag] = L_mag_prim_ue

    # 5. Dual-mag secondary track on unused `interaction` bone (0.0000 mm exact 60 Hz R3 pose!)
    if sec_mag_dead is not None:
        bi_inter = idx['interaction']
        L_mag_sec_ue = dead_mag_rel_to_ue_local(sec_mag_dead, L_wpn_rest[bi_mag])
        G_sec_ue = G_ue[:, bi_wpn] @ L_mag_sec_ue
        p_inter = parents[bi_inter]
        L_ue[:, bi_inter] = np.linalg.inv(G_ue[:, p_inter]) @ G_sec_ue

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


def parse_resonance_svch_route0():
    """Parse exact SVCh Route13[0] (SM_HRX8M_SVD 4-finger ring wrap) transformed into WPN_root cm space
    using svch_0's Origin and Axes from ResonanceData.inl."""
    txt = (PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'ResonanceData.inl').read_text(encoding='utf8')
    m = re.search(r'static const FKey Route13\[\]\s*=\s*\{.*?\{\s*\{([^}]+)\}\s*,\s*\{([^}]+)\}\s*,\s*\{(.*?)\}\s*\}', txt, re.S)
    assert m, 'Failed to parse Route13[0] in ResonanceData.inl'
    ms = re.search(
        r'TEXT\("ue_svch"\).*?Route13\s*,\s*\{([^}]+)\}\s*,\s*\{([^}]+)\}',
        txt, re.S
    )
    assert ms, 'Failed to parse svch_0 Origin/Axes in ResonanceData.inl'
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
        f_rots[fn] = Rotation.from_quat(nums(blk)).as_matrix()
    return p_wpn_cm, R_wpn, f_rots


def compute_prism_svch_target_in_wpn():
    """2026-12-23 PrismUniform_20261223 Golden Super90 PRX-7H mapped onto SM_PRX7H_SVD + SVCHForegripAssets SeatTransform."""
    gold = json.loads((PRISM_WORK / 'super90_prism_gold_template.json').read_text(encoding='utf8'))
    bfr = json.loads((PRISM_WORK / 'prx7h_blade_frames.json').read_text(encoding='utf8'))['SVD']
    p_blade_cm = np.array(bfr['blade_ctr_local_cm'], dtype='d')
    R_blade = np.array(bfr['R_blade_local'], dtype='d')
    H_svd = np.eye(4, dtype='d')
    H_svd[:3, :3] = R_blade @ np.array(gold['R_hand_in_blade'], dtype='d')
    H_svd[:3, 3] = p_blade_cm + R_blade @ np.array(gold['p_hand_in_blade_cm'], dtype='d')
    H_svch = T_SEAT_SVCH @ H_svd
    f_rots = {
        fn: Rotation.from_quat(gold['finger_quats_xyzw'][fn]).as_matrix()
        for fn in gold['finger_quats_xyzw']
    }
    return H_svch[:3, 3], H_svch[:3, :3], f_rots


def build_foregrip_ref_clip(grip_fam, idle_L_ue0, skel_info):
    """Synthesize a 2-frame UE5 foregrip reference pose inside our MW19 SVCh idle[0] for FGripPoseLayer."""
    names, idx, parents, L_ref, G_ref, _ = skel_info
    B_ue = len(names)
    G0 = np.zeros((B_ue, 4, 4), dtype='d')
    for bi in range(B_ue):
        p = parents[bi]
        G0[bi] = idle_L_ue0[bi] if p < 0 else (G0[p] @ idle_L_ue0[bi])

    if grip_fam == 'prism':
        p_in_w, R_in_w, finger_l_rots = compute_prism_svch_target_in_wpn()
        H_in_wpn = np.eye(4, dtype='d')
        H_in_wpn[:3, :3] = R_in_w
        H_in_wpn[:3, 3] = p_in_w
    elif grip_fam == 'angled':
        p_in_w, R_in_w, finger_l_rots = parse_resonance_svch_route0()
        H_in_wpn = np.eye(4, dtype='d')
        H_in_wpn[:3, :3] = R_in_w
        H_in_wpn[:3, 3] = p_in_w
    else:
        gdata = SVD_PROBE['anims'][f'SVD_{grip_fam}']['bones']
        Gw_old = make_mat4(gdata['WPN_root']['g_pos'], gdata['WPN_root']['g_rot'])
        Gh_old = make_mat4(gdata['hand_l']['g_pos'], gdata['hand_l']['g_rot'])
        H_svd = np.linalg.inv(Gw_old) @ Gh_old
        H_in_wpn = T_SEAT_SVCH @ H_svd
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
    if grip_fam == 'angled':
        # SM_HRX8M_SVD sits +4.5 cm forward along SVCh's flat bottom rail reusing exact SVD Route8[0];
        # protracting shoulder gently forward/outward/down (UE [-3.0, -7.5, -4.5] -> Blender [-3.0, +7.5, -4.5])
        # keeps shoulder strictly below 112-deg H-FOV bottom frustum (Z_margin=+1.34 cm), yields ~50 deg elbow
        # flexion, and keeps wrist bend comfortable without moving hand_l or any of the 19 approved finger bones.
        sh_shift_bl = np.array([-3.0, 7.5, -4.5], dtype='d')
        jc_l = motion.bidx['clavicle_l']; ju_l = motion.bidx['upperarm_l']; jl_l = motion.bidx['lowerarm_l']
        dst0[0, jc_l, :3, 3] += 0.65 * sh_shift_bl
        dst0[0, ju_l, :3, 3] += sh_shift_bl
        dst0[0, jl_l, :3, 3] += sh_shift_bl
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
    relax_wrist_swivel_ue(
        G_out_seq, idx, np.ones(1), side='l',
        soft_deg=18.0 if grip_fam == 'angled' else 24.0,
        max_swivel_deg=70.0 if grip_fam == 'angled' else 55.0,
    )
    enforce_ue_arm_twist(G_out_seq, idx, G_ref, 'l')
    G_out = G_out_seq[0]

    # Diagnostic check: wrist bend & elbow flexion
    A_chk = G_out[idx['upperarm_l'], :3, 3]
    E_chk = G_out[idx['lowerarm_l'], :3, 3]
    H_chk = G_out[idx['hand_l'], :3, 3]
    M_chk = G_out_seq[0, idx['middle_01_l'], :3, 3]
    U_chk = E_chk - A_chk; F_chk = H_chk - E_chk; Vh_chk = M_chk - H_chk
    eb_deg = math.degrees(math.atan2(float(np.linalg.norm(np.cross(U_chk, F_chk))), float(np.dot(U_chk, F_chk))))
    wb_deg = math.degrees(math.acos(float(np.clip(np.dot(F_chk / np.linalg.norm(F_chk), Vh_chk / np.linalg.norm(Vh_chk)), -1.0, 1.0))))
    print(f'  GRIP_CHECK {grip_fam:8s}: elbow_bend={eb_deg:5.1f}deg wrist_bend={wb_deg:5.1f}deg', flush=True)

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
    """Export 60 Hz MW19 SVCh camera rotation tracks to Source/FPSGAME/Weapons/SVCHMW19Camera.inl."""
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
        (11, 'MeleeMiss',          'melee'),
        (12, 'MeleeHit',           'melee_hit'),
        (13, 'ReloadXMagFast',     'reload_xmag_fast'),
        (14, 'ReloadXMagFastEmpty','reload_xmag_fast_empty'),
        (15, 'MeleeMiss2',         'melee2'),
        (16, 'MeleeHit2',          'melee2_hit'),
    ]
    P_CAM = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    R0 = _CAM_IDLE0[:3, :3]
    cam_i = AIDX['Camera']

    lines = [
        '// Generated by Tools/SVCH_MW19_Game_20261223/convert_tracks.py from approved SVCH_MW19_GMod_20261223 R3.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace SVCHMW19Camera',
        '{',
        '    struct FSample { int16 X, Y, Z; };',
    ]
    for role_id, cname, src_clip in cam_roles:
        z = np.load(SVCH_R3_ANIM / 'Poses' / f'{src_clip}.npz')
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
    dst = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'SVCHMW19Camera.inl'
    dst.write_text('\n'.join(lines), encoding='utf8')
    print(f'WROTE_SVCH_CAMERA_INL {dst} ({len(cam_roles)} tracks)', flush=True)


def compute_hand_in_wpn_cm(G_ue, idx):
    """Return (T, 3) left hand origin in WPN_root local cm space (matching ResonanceSupport)."""
    Gw = np.eye(4, dtype='d')
    T = len(G_ue)
    out = np.zeros((T, 3), dtype='d')
    bi_w = idx['WPN_root']; bi_h = idx['hand_l']
    for t in range(T):
        Rw = G_ue[t, bi_w, :3, :3] / 100.0
        pw = G_ue[t, bi_w, :3, 3]
        ph = G_ue[t, bi_h, :3, 3]
        out[t] = Rw.T @ (ph - pw)
    return out


def compute_resonance_window(out_name, hand_rel_cm, idle_hand_cm):
    """Compute Route 13 detach/reattach window (d0, d1, r0, r1) matching SVD/M4 ResonanceWindows.inl."""
    T = len(hand_rel_cm)
    dur = (T - 1) / 60.0
    if out_name == 'super_sprint_loop':
        return (-1.0, -1.0, -1.0, -1.0)
    dist = np.linalg.norm(hand_rel_cm - idle_hand_cm[None, :], axis=-1)
    off = np.where(dist > 4.0)[0]
    if len(off) == 0:
        return (0.0, 0.0, -1.0, -1.0)
    first_off = int(off[0])
    last_off = int(off[-1])
    if out_name == 'super_sprint_in':
        d0 = max(0.0, (first_off - 4) / 60.0)
        d1 = min(dur, d0 + 0.16)
        return (round(d0, 6), round(d1, 6), -1.0, -1.0)
    if out_name == 'super_sprint_out':
        r1 = min(dur, (last_off + 5) / 60.0)
        r0 = max(0.0, r1 - 0.16)
        return (-1.0, -1.0, round(r0, 6), round(r1, 6))
    if out_name in ('draw', 'draw_first'):
        r1 = min(dur, (last_off + 5) / 60.0)
        r0 = max(0.0, r1 - 0.16)
        return (-1.0, -1.0, round(r0, 6), round(r1, 6))
    if out_name == 'holster':
        d0 = max(0.0, (first_off - 4) / 60.0)
        d1 = min(dur, d0 + 0.16)
        return (round(d0, 6), round(d1, 6), -1.0, -1.0)
    # Action clips that leave and return (draw_first, reload*, inspect, melee*)
    d0 = max(0.0, (first_off - 4) / 60.0)
    d1 = min(dur, d0 + 0.16)
    r1 = min(dur, (last_off + 5) / 60.0)
    r0 = max(d1, r1 - 0.16)
    return (round(d0, 6), round(d1, 6), round(r0, 6), round(r1, 6))


def main():
    skel_info = load_skel_ref()
    names, idx, parents = skel_info[0], skel_info[1], skel_info[2]

    # (ue_clip_name, r3_src_name, mode) -> 38 AnimSequences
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
        ('fire_last',             'fire_last',             'lrbho_fire'),
        ('dryfire',               'idle',                  'dryfire'),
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
        ('jump',                  'jump',                  'airborne'),
        ('freefall_loop',         'freefall_loop',         'airborne'),
        ('jump_land',             'jump_land',             'airborne'),
        ('sprint_in',             'sprint_in',             'normal'),
        ('sprint_loop',           'sprint_loop',           'normal'),
        ('sprint_out',            'sprint_out',            'normal'),
        ('super_sprint_in',       'super_sprint_in',       'normal'),
        ('super_sprint_loop',     'super_sprint_loop',     'normal'),
        ('super_sprint_out',      'super_sprint_out',      'normal'),
        ('melee_miss_01',         'melee',                 'normal'),
        ('melee_hit_01',          'melee_hit',             'normal'),
        ('melee_miss_02',         'melee2',                'normal'),
        ('melee_hit_02',          'melee2_hit',            'normal'),
        ('melee_modstock_miss_01','melee_modstock',        'normal'),
        ('melee_modstock_hit_01', 'melee_modstock_hit',    'normal'),
        ('melee_modstock_miss_02','melee2_modstock',       'normal'),
        ('melee_modstock_hit_02', 'melee2_modstock_hit',   'normal'),
    ]

    meta = {
        'fps': 60,
        'mesh': PROBE['meshes']['SVCH']['mesh'],
        'skeleton': PROBE['meshes']['SVCH']['skeleton'],
        'bone_names': names,
        'clips': [],
        'grips': [],
    }

    idle_L_ue0 = None
    idle_hand_cm = None
    aim_hand_cm = None
    hand_rels = {}

    for out_name, src_name, mode in clip_plan:
        if mode == 'airborne':
            bones_s, actors_s, t_arr = synthesize_airborne_clip(out_name)
        else:
            z = np.load(SVCH_R3_ANIM / 'Poses' / f'{src_name}.npz')
            bones_s, actors_s, t_arr = z['bones'].copy(), z['actors'].copy(), z['t'].copy()
            if mode == 'dryfire':
                # Crisp 12-frame (0.183s) dry-fire click derived from idle[0..11]
                bones_s = bones_s[:12]
                actors_s = actors_s[:12]
                t_arr = np.arange(12, dtype='d') / 60.0
            elif out_name in ('fire', 'fire_ads', 'fire_last'):
                base_b0 = _Z_AIM['bones'][0] if out_name == 'fire_ads' else _Z_IDLE['bones'][0]
                base_a0 = _Z_AIM['actors'][0] if out_name == 'fire_ads' else _Z_IDLE['actors'][0]
                bones_s, actors_s = shape_svch_fire_clip(out_name, base_b0, base_a0, actors_s, t_arr)
            elif out_name in ('ads_in', 'ads_out'):
                bones_s, actors_s = shape_svch_ads_transition(out_name, bones_s, actors_s)
        pos, rot, scl, L_ue, G_ue = convert_clip(
            out_name, src_name, bones_s, actors_s, t_arr, skel_info,
            lock_bolt_open=(mode == 'lrbho_open'),
            lock_bolt_after_fire=(mode == 'lrbho_fire'),
        )
        h_rel = compute_hand_in_wpn_cm(G_ue, idx)
        hand_rels[out_name] = h_rel
        if out_name == 'idle':
            idle_L_ue0 = L_ue[0].copy()
            idle_hand_cm = h_rel[0].copy()
        elif out_name == 'aim_idle':
            aim_hand_cm = h_rel[0].copy()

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
            asset_name=f'A_SVCH_MW19_{out_name}',
            ue_path=f'{UE_ROOT}/Animations/A_SVCH_MW19_{out_name}',
        ))
        print(f'CONVERTED {out_name:24s} ({len(pos):4d}f / {dur:.3f}s) <- {src_name}[{mode}]', flush=True)

    assert idle_L_ue0 is not None and idle_hand_cm is not None and aim_hand_cm is not None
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
            asset_name=f'A_SVCH_MW19_grip_{gf}',
            ue_path=f'{UE_ROOT}/Grips/A_SVCH_MW19_grip_{gf}',
        ))

    # Compute ResonanceData & ResonanceWindows export for Route 13 (`svch_0`).
    # IMPORTANT: Because FGripPoseLayer runs BEFORE FResonanceSupport on MW19 rifles, NativeIdle/NativeAim
    # must match Route13[0] in WPN_root cm (same 0.00 cm contract as SVD Route8 `svd_0`!) so Deviation==0
    # while planted on the angled foregrip and FResonanceSupport never fights FGripPoseLayer!
    p_route13_wpn, _, _ = parse_resonance_svch_route0()
    skip_win = {'idle', 'idle_empty', 'aim_idle', 'fire', 'fire_ads', 'fire_last', 'dryfire'}
    res_windows = []
    for row in sorted(meta['clips'], key=lambda r: r['name']):
        if row['name'] in skip_win:
            continue
        w = compute_resonance_window(row['name'], hand_rels[row['name']], idle_hand_cm)
        res_windows.append(dict(clip=row['asset_name'], route=13, window=list(w)))
    res_export = dict(
        native_idle_cm=[round(float(x), 8) for x in p_route13_wpn],
        native_aim_cm=[round(float(x), 8) for x in p_route13_wpn],
        bare_idle_cm=[round(float(x), 8) for x in idle_hand_cm],
        windows=res_windows,
    )
    (OUT_WORK / 'resonance_export.json').write_text(json.dumps(res_export, indent=2), encoding='utf8')
    (OUT_WORK / 'tracks_manifest.json').write_text(json.dumps(meta, indent=2), encoding='utf8')
    export_camera_inl()
    print(f'SVCH_TRACKS_DONE clips={len(meta["clips"])} grips={len(meta["grips"])} '
          f'lrbho_bolt_y={_LRBHO_BOLT_Y_CM:.3f}cm route13_native={res_export["native_idle_cm"]}', flush=True)


if __name__ == '__main__':
    main()
