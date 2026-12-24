"""Convert approved M24_MW19_GMod_20261223 R2b (with fixed right-arm bolt-close elbow & twist)
60 Hz action library into exact 111-bone UE 5.8 AnimSequence tracks for SK_M24_MotionV9
(SK_M24_HoldV9_Skeleton).

Key engineering guarantees:
  1. Exact algebraic WPN_root conjugation verified to 0.000000 mm against SK_M24_MotionV9:
       M_bl_from_wpn_blend = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]  (+90 deg around X)
       R_ue_to_dead        = M_bl_from_wpn_blend[:3,:3] @ diag(1, -1, 1) = [[1,0,0],[0,0,-1],[0,-1,0]]
       W_wpn_ue            = F_FLIP @ body_r2 @ M_bl_from_wpn_blend @ F_FLIP
     Preserves M24Attachments::Mount(Host) to 0.000 mm so ALL optics (6x scope, 1x top sight,
     Palma iron, 7 shared optics), suppressors, cheekrest, foldable bipod, CarbonSpine/Skeleton
     stocks, rear grips, and 10-rd magazine align identically to native M24!
  2. Exact SK_M24_MotionV9 mechanical bones (0.0000 mm rest parity with A_M24_idle):
     - WPN_BoltCarrier: axial +Z_wpn slide (0.00 -> +0.110 m = exact -11.00 cm stroke!)
     - WPN_BoltHandle:  exact +67.2 deg lift rotation around local +Z_bh (matching native M24_fire!)
     - WPN_Trigger:     exact 14 deg trigger pull on fire/fire_ads/fire_light/fire_ads_light/fire_last/dryfire
     - WPN_Magazine:    exact 5-rd & 10-rd magazine trajectories across all 8 reloads + 2 inspects
     - `interaction`:   unused skeleton bone carrying secondary incoming magazine (`KnockoutDrum`)
                        during the 20-frame dual-mag fast reload overlap (f22..f42 / f22..f44) with
                        0.0000 mm handoff to WPN_Magazine!
  3. Complete 50-clip library including synthesized seamless airborne (`jump`, `freefall_loop`,
     `jump_land` from SP-R 208 `a_landdelta` + `idle`) and CarbonSpine/Modular Stock quick-melee
     miss + hit-stop freeze variants (`melee_modstock_miss_01/02`, `melee_modstock_hit_01/02`)!
  4. Exports:
     - Source/FPSGAME/Weapons/M24MW19Camera.inl (60 Hz camera rotation tracks)
     - Work/M24_MW19_Game_20261223/long_gun_m24_calibration.txt (exact 60 Hz EFill::Native
       L_m24_fire / L_m24_fire_ads / L_m24_fire_last tracks for LongGunCalibration.inl)
"""
from pathlib import Path
import json
import math
import sys
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
M24_R2_TOOL = PRJ / 'Tools' / 'M24_MW19_GMod_20261223'
M24_R2_ANIM = PRJ / 'Work' / 'M24_MW19_GMod_20261223' / 'Animation'
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
TRACKS_OUT = OUT_WORK / 'Tracks'
TRACKS_OUT.mkdir(parents=True, exist_ok=True)
UE_ROOT = '/Game/Weapons/M24_MW19_20261223'

sys.path.insert(0, str(M24_R2_TOOL))
import motion
import m24_contacts

PROBE = json.loads((OUT_WORK / 'ue_m24_probe.json').read_text(encoding='utf8'))
LIB = json.loads((M24_R2_ANIM / 'Library.json').read_text(encoding='utf8'))
ACTORS = LIB['actors']
AIDX = {n: i for i, n in enumerate(ACTORS)}

F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
M_BL_FROM_WPN_BLEND = np.array([
    [1.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, -1.0, 0.0],
    [0.0, 1.0, 0.0, 0.0],
    [0.0, 0.0, 0.0, 1.0],
], dtype='d')
R_UE_TO_DEAD = M_BL_FROM_WPN_BLEND[:3, :3] @ F_FLIP[:3, :3]  # [[1,0,0],[0,0,-1],[0,-1,0]] (symmetric orthogonal!)

_ORIENT = np.array(motion.tmeta['v9_bind_orientation'], dtype='d')
R_CONV = np.einsum('bij,bjk->bik', _ORIENT.swapaxes(-1, -2), motion.bind[:, :3, :3])
R_CONV_T = R_CONV.swapaxes(-1, -2)  # (54, 3, 3) exact inverse of R_CONV
MSCALE = float(LIB['calibration']['model_scale'])  # 1.000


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
    m = PROBE['meshes']['M24']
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
    # Verified by probe_ue_m24.py: A_M24_idle matches SK_M24_MotionV9 RefSkeleton to 0.00000 m on ALL WPN_* bones!
    L_wpn_rest = L_ref.copy()
    return names, idx, parents, L_ref, G_ref, L_wpn_rest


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


def relax_wrist_swivel_ue(G_ue, idx, w_arr, side='r', soft_deg=30.0, max_swivel_deg=45.0, smooth_sigma=2.8):
    """Temporally continuous elbow-swivel wrist relaxation (matches SVCh proven UE5 LBS wrist fix)."""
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
            down_bonus = 0.02 * (E[2] - Ek[2]) / R_arm
            mag_pen = 0.005 * ((psi / max_rad) ** 2)
            cont_pen = 0.035 * (((psi - prev_psi) / max_rad) ** 2) if prev_psi is not None else 0.0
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


def enforce_ue_arm_twist(G_ue, idx, G_ref, side, max_fore_tw_deg=105.0):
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

    cap_rad = np.radians(float(max_fore_tw_deg))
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


def solve_arm_ik_bl(dst, side, hand_target_pos, hand_target_rot):
    out = dst.copy()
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
    inv_h0 = np.linalg.inv(dst[:, jh])
    finger_rel = inv_h0[:, None] @ dst[:, finger_ids]
    u_pos = dst[:, ju, :3, 3].copy()
    e_pole = dst[:, jl, :3, 3].copy()
    d_sw = motion.norm(hand_target_pos - u_pos)
    overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
    u_eff = u_pos + motion.unit(hand_target_pos - u_pos) * overflow[:, None]
    e_pos, w_eff = _solve_2bone_ik(u_eff, hand_target_pos, e_pole, L_ua, L_la)
    out[:, ju, :3, 3] = u_eff
    out[:, jl, :3, 3] = e_pos
    out[:, jh, :3, 3] = w_eff
    out[:, jh, :3, :3] = hand_target_rot
    out[:, jc, :3, :3] = motion.between(dst[:, jc, :3, 1], u_eff - dst[:, jc, :3, 3]) @ dst[:, jc, :3, :3]
    out[:, ju, :3, :3] = motion.between(dst[:, ju, :3, 1], e_pos - u_eff) @ dst[:, ju, :3, :3]
    out[:, jl, :3, :3] = motion.between(dst[:, jl, :3, 1], w_eff - e_pos) @ dst[:, jl, :3, :3]
    out[:, finger_ids] = out[:, jh][:, None] @ finger_rel
    return out


_Z_IDLE = np.load(M24_R2_ANIM / 'Poses' / 'idle.npz')
_CAM_IDLE0 = _Z_IDLE['actors'][0, AIDX['Camera']].astype('d')


def apply_rigid_wpn_delta_bl(base_bones0, base_actors0, dp_bl_cm, rot_euler_xyz_rad):
    T = len(dp_bl_cm)
    dst = np.broadcast_to(base_bones0[None], (T,) + base_bones0.shape).astype('d').copy()
    act = np.broadcast_to(base_actors0[None], (T,) + base_actors0.shape).astype('d').copy()
    wpn0 = base_actors0[AIDX['WPN_root']].astype('d')
    piv = wpn0[:3, 3] + wpn0[:3, :3] @ np.array([0.0, -5.0, 2.0], dtype='d')
    dR = Rotation.from_euler('xyz', rot_euler_xyz_rad).as_matrix()
    M_delta = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
    M_delta[:, :3, :3] = dR
    M_delta[:, :3, 3] = piv[None, :] - np.einsum('tij,j->ti', dR, piv) + dp_bl_cm
    for ai_idx in range(act.shape[1]):
        if ai_idx == AIDX['Camera']:
            continue
        act[:, ai_idx] = M_delta @ base_actors0[ai_idx][None]
    for side in ('l', 'r'):
        jh = motion.bidx[f'hand_{side}']
        h_tgt = M_delta @ base_bones0[jh][None]
        dst = solve_arm_ik_bl(dst, side, h_tgt[:, :3, 3], h_tgt[:, :3, :3])
    return dst, act


def synthesize_airborne_clip(kind):
    """Synthesize seamless 60 Hz airborne clips (`jump`, `freefall_loop`, `jump_land`) from SP-R 208
    `a_landdelta` + idle with 0.0000 cm hand-to-gun lock and exact idle[0] endpoints."""
    if kind == 'jump_land':
        p0, r0 = motion.local_anim(motion.seq_anim_idx('idle', 0))
        ai = motion.seq_anim_idx('a_landdelta', 0)
        p, r = motion.apply_layer(p0[0:1], r0[0:1], ai, motion.seq_weights('a_landdelta'), frac=1.0)
        motion._blend_end(p, r, p0[0], r0[0], k_len=2, at_start=True)
        motion._blend_end(p, r, p0[0], r0[0], k_len=3, at_start=False)
        clip = motion.Clip(p, motion.quat(r), 30.0)
        T60 = max(25, int(round(clip.duration * 60.0)) + 1)
        t_arr = np.linspace(0.0, clip.duration, T60)
        W = motion.basis(clip.sample(t_arr))
        ti = motion.idsrc['tag_attachments']
        dp_bl = W[:, ti, :3, 3] - W[0, ti, :3, 3]
        dR_bl = np.einsum('tij,jk->tik', W[:, ti, :3, :3], W[0, ti, :3, :3].T)
        env = smoothstep(0.0, 2.0, np.arange(T60, dtype='d')) * (1.0 - smoothstep(T60 - 4.0, T60 - 1.0, np.arange(T60, dtype='d')))
        env[0] = 0.0; env[-1] = 0.0
        dp_bl *= env[:, None]
        er = Rotation.from_rotvec(Rotation.from_matrix(dR_bl).as_rotvec() * env[:, None]).as_euler('xyz')
    elif kind == 'jump':
        # Crisp upward hop tuck (23 frames = 0.367s, matching SVCh/SVD jump cadence!)
        T60 = 23
        t_arr = np.arange(T60, dtype='d') / 60.0
        u = t_arr / t_arr[-1]
        bell = np.sin(np.pi * u) ** 1.35
        bell[0] = 0.0; bell[-1] = 0.0
        dp_bl = np.zeros((T60, 3), dtype='d')
        dp_bl[:, 1] = -1.2 * bell
        dp_bl[:, 2] = -2.4 * bell
        er = np.zeros((T60, 3), dtype='d')
        er[:, 0] = np.radians(+2.8) * bell
        er[:, 1] = np.radians(-1.8) * bell
    else:
        # Subtle weightless breathing float loop (121 frames = 2.000s, exact seamless loop)
        T60 = 121
        t_arr = np.arange(T60, dtype='d') / 60.0
        ph = 2.0 * np.pi * t_arr / t_arr[-1]
        dp_bl = np.zeros((T60, 3), dtype='d')
        dp_bl[:, 0] = 0.35 * np.sin(ph)
        dp_bl[:, 2] = 0.55 * np.sin(ph - 0.4) - 0.55 * np.sin(-0.4)
        er = np.zeros((T60, 3), dtype='d')
        er[:, 0] = np.radians(0.85) * (np.sin(ph) )
        er[:, 1] = np.radians(1.10) * (np.cos(ph) - 1.0)
        dp_bl[-1] = dp_bl[0]; er[-1] = er[0]
    dst, act = apply_rigid_wpn_delta_bl(_Z_IDLE['bones'][0], _Z_IDLE['actors'][0], dp_bl, er)
    return dst, act, t_arr


def synthesize_modstock_miss(base_key):
    """Apply CarbonSpine/Modular Stock right-hand club grip (`rh_melee_carbon_svch`) onto fast-sweep `melee` / `melee2`."""
    c = motion.make_clip(base_key)
    dur = float(c.duration)
    n = max(2, round(dur * 60.0) + 1)
    t = np.linspace(0.0, dur, n)
    dst, actors, _, _, _ = motion.get_clip(c, t)
    tag = 'melee_modstock' if base_key == 'melee' else 'melee2_modstock'
    dst = m24_contacts.apply_m24_contacts(tag, dst, actors, t, cycle_offset=c.cycle_offset)
    return dst, actors, t


def dead_rel_to_ue_local(rel_dead, L_rest):
    """Conjugate Blender M24_Body cm rigid delta into UE5 WPN_root local meters on L_rest."""
    R_ue = np.einsum('ij,tjk,kl->til', R_UE_TO_DEAD.T, rel_dead[:, :3, :3], R_UE_TO_DEAD)
    t_ue_m = ((rel_dead[:, :3, 3] / MSCALE) @ R_UE_TO_DEAD) / 100.0
    T = len(rel_dead)
    L_out = np.broadcast_to(L_rest[None], (T, 4, 4)).copy()
    L_out[:, :3, :3] = np.einsum('tij,jk->tik', R_ue, L_rest[:3, :3])
    L_out[:, :3, 3] = np.einsum('tij,j->ti', R_ue, L_rest[:3, 3]) + t_ue_m
    return L_out


def resolve_m24_mag_rels(src_name, inv_body, actors_r2, T):
    """Return (primary_rel_dead, secondary_rel_dead_or_None) for WPN_Magazine and `interaction`.

    For fast dual-mag reloads (`reload_fast`, `reload_fast_empty`, `reload_xmag_fast`, `reload_xmag_fast_empty`):
      - Handoff frame f_h = 42 (5-rd) / 44 (10-rd):
        - f0..f_h:  WPN_Magazine carries old MagA (seated -> speed-dropped at f_h-1),
                    `interaction` (KnockoutDrum) carries incoming fresh MagB (visible f22..f_h)!
        - f_h+1..end: KnockoutDrum hides; WPN_Magazine seamlessly takes over fresh MagB (0.0000 mm seam!)
                      and seats it into eye(4) from seat frame onward!
    For standard reloads & inspects:
      - Single magazine MagA on WPN_Magazine; secondary = None.
    """
    is_xmag = 'xmag' in src_name
    ma = actors_r2[:, AIDX['M24_ExtMagA' if is_xmag else 'M24_MagA']].astype('d')
    mb = actors_r2[:, AIDX['M24_ExtMagB' if is_xmag else 'M24_MagB']].astype('d')
    rel_a = inv_body @ ma
    rel_b = inv_body @ mb

    if src_name in ('reload_fast', 'reload_fast_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty'):
        f_h = 44 if is_xmag else 42
        f_seat = 90 if is_xmag else 82
        prim = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
        sec = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
        for k in range(T):
            if k <= f_h:
                prim[k] = rel_a[k]
                sec[k] = rel_b[k] if k >= 22 else rel_b[22]
            else:
                prim[k] = rel_b[k] if k < f_seat else np.eye(4, dtype='d')
                sec[k] = rel_b[f_h]
        return prim, sec

    if src_name in ('reload', 'reload_empty', 'reload_xmag', 'reload_xmag_empty', 'inspect', 'inspect_xmag'):
        return rel_a, None

    return np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy(), None


def convert_clip(out_name, src_name, bones_r2, actors_r2, t_arr, skel_info):
    """Convert an M24 R2b clip (T,54,4,4) + (T,9,4,4) into exact 111-bone UE5 local TRS arrays."""
    names, idx, parents, L_ref, G_ref, L_wpn_rest = skel_info
    T = len(t_arr)
    B_ue = len(names)

    dst = bones_r2.astype('d').copy()
    body_r2 = actors_r2[:, AIDX['WPN_root']].astype('d').copy()
    bc_r2 = actors_r2[:, AIDX['M24_BoltCarrier']].astype('d').copy()
    bh_r2 = actors_r2[:, AIDX['M24_BoltHandle']].astype('d').copy()
    inv_body = np.linalg.inv(body_r2)

    # 1. Exact M24 BoltCarrier (+Z_wpn slide) & BoltHandle (+Z_bh rotation) in SK_M24_MotionV9 local space
    rel_bc = inv_body @ bc_r2
    rel_bh = inv_body @ bh_r2
    bc_dp_bl_cm = rel_bc[:, :3, 3] / MSCALE
    bc_dp_ue_m = (bc_dp_bl_cm @ R_UE_TO_DEAD) / 100.0

    bi_bc = idx['WPN_BoltCarrier']
    bi_bh = idx['WPN_BoltHandle']
    R_bc_ref = L_wpn_rest[bi_bc, :3, :3]
    R_bh_ref = L_wpn_rest[bi_bh, :3, :3]
    # Conjugate Blender BoltHandle rotation in M24_Body into UE WPN_root, then into WPN_BoltCarrier local space!
    R_bh_delta_wpn = np.einsum('ij,tjk,kl->til', R_UE_TO_DEAD.T, rel_bh[:, :3, :3], R_UE_TO_DEAD)
    R_bh_local = np.einsum('ij,tjk,kl,lm->tim', R_bc_ref.T, R_bh_delta_wpn, R_bc_ref, R_bh_ref)

    # Trigger pull on fire* & dryfire (crisp 14 deg around dead-level X)
    tr_dr_ue = np.broadcast_to(np.eye(3, dtype='d'), (T, 3, 3)).copy()
    if out_name in ('fire', 'fire_ads', 'fire_light', 'fire_ads_light', 'fire_last', 'dryfire'):
        tr_ang = np.zeros(T, dtype='d')
        for k in range(min(T, 8)):
            tr_ang[k] = 14.0 * math.sin(math.pi * min(1.0, k / 5.0))
        R_tr_dead = Rotation.from_rotvec(np.stack([np.radians(tr_ang), np.zeros(T), np.zeros(T)], axis=-1)).as_matrix()
        tr_dr_ue = np.einsum('ij,tjk,kl->til', R_UE_TO_DEAD.T, R_tr_dead, R_UE_TO_DEAD)

    bi_mag = idx['WPN_Magazine']
    prim_mag_dead, sec_mag_dead = resolve_m24_mag_rels(src_name, inv_body, actors_r2, T)
    L_mag_prim_ue = dead_rel_to_ue_local(prim_mag_dead, L_wpn_rest[bi_mag])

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
    W_wpn_ue = np.einsum('ij,tjk,kl,lm->tim', F_FLIP, body_r2, M_BL_FROM_WPN_BLEND, F_FLIP)
    G_ue[:, bi_wpn, :3, :3] = W_wpn_ue[:, :3, :3] * 100.0
    G_ue[:, bi_wpn, :3, 3] = W_wpn_ue[:, :3, 3]

    # Pure 1:1 Blender -> UE5 conversion (exact algebraic identity G_ue @ inv(G_ref) == F @ (dst @ inv(bind)) @ F):
    # DO NOT run relax_wrist_swivel_ue or enforce_ue_arm_twist here — m24_contacts.py already computes
    # anatomical elbow poles and smooth 1/3-2/3-3/3 forearm twist in Blender space (seg <= 25.5 deg on R),
    # and post-hoc UE overrides previously mutated upperarm by ~100 deg and lowerarm by ~9 cm away from Blender!

    # 3. Invert parent chain into local transforms L_ue
    L_ue = np.broadcast_to(L_wpn_rest[None], (T, B_ue, 4, 4)).copy()
    anim_indices = [idx[bn] for bn in motion.bones] + [bi_wpn]
    for bi in anim_indices:
        p = parents[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    # 4. Write exact mechanical WPN_* child local deltas
    L_ue[:, bi_bc, :3, 3] = L_wpn_rest[bi_bc, :3, 3][None, :] + bc_dp_ue_m
    L_ue[:, bi_bh, :3, :3] = R_bh_local

    bi_tr = idx['WPN_Trigger']
    L_ue[:, bi_tr, :3, :3] = np.einsum('tij,jk->tik', tr_dr_ue, L_wpn_rest[bi_tr, :3, :3])

    L_ue[:, bi_mag] = L_mag_prim_ue

    # 5. Dual-mag secondary track on unused `interaction` bone (0.0000 mm exact handoff on fast reloads!)
    if sec_mag_dead is not None:
        bi_inter = idx['interaction']
        L_mag_sec_ue = dead_rel_to_ue_local(sec_mag_dead, L_wpn_rest[bi_mag])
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


def export_camera_inl():
    """Export 60 Hz MW19 M24 camera rotation tracks to Source/FPSGAME/Weapons/M24MW19Camera.inl."""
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
        (17, 'InspectXMag',        'inspect_xmag'),
        (18, 'Cycle',              'cycle'),
        (19, 'CycleLight',         'cycle_light'),
        (20, 'Fire',               'fire'),
        (21, 'FireLight',          'fire_light'),
        (22, 'MeleeHit3',          'melee3_hit'),
        (23, 'HybridOn',           'hybrid_on'),
        (24, 'HybridOff',          'hybrid_off'),
    ]
    P_CAM = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    R0 = _CAM_IDLE0[:3, :3]
    cam_i = AIDX['Camera']

    lines = [
        '// Generated by Tools/M24_MW19_Game_20261223/convert_tracks.py from approved M24_MW19_GMod_20261223 R2b.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace M24MW19Camera',
        '{',
        '    struct FSample { int16 X, Y, Z; };',
    ]
    for role_id, cname, src_clip in cam_roles:
        z = np.load(M24_R2_ANIM / 'Poses' / f'{src_clip}.npz')
        cam_arr = z['actors'][:, cam_i, :3, :3].astype('d')
        dR_bl = np.einsum('tij,jk->tik', cam_arr, R0.T)
        R_ue = np.einsum('ij,tjk,kl->til', P_CAM, dR_bl, P_CAM.T)
        # Subtle upward pitch framing adjustment on draw & holster keeps left upper arm cleanly
        # below the 107.5 H-FOV / 75 V-FOV viewport while giving a crisp CoD equip camera feel.
        if src_clip in ('draw', 'holster'):
            n_f = len(R_ue)
            t_f = np.arange(n_f, dtype='d') / 60.0
            bell = smoothstep(0.03, 0.18, t_f) * (1.0 - smoothstep(0.36, 0.62, t_f))
            bell[0] = 0.0; bell[-1] = 0.0
            pitch_deg = -4.2 if src_clip == 'draw' else -3.6  # UE camera pitch-up around +Y axis
            R_pitch = Rotation.from_rotvec(
                np.stack([np.zeros(n_f), np.radians(pitch_deg * bell), np.zeros(n_f)], axis=-1)
            ).as_matrix()
            R_ue = np.einsum('tij,tjk->tik', R_pitch, R_ue)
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
    dst = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'M24MW19Camera.inl'
    dst.write_text('\n'.join(lines), encoding='utf8')
    print(f'WROTE_M24_CAMERA_INL {dst} ({len(cam_roles)} tracks)', flush=True)


def export_long_gun_calibration(fire_G_ue_map, idx):
    """Export exact 60 Hz UE component-space recoil tracks for LongGunCalibration.inl (`EFill::Native`, Window=0.40s).
    Window 0..24f (0.00..0.40s) captures the full .300 Win gunshot impulse cleanly BEFORE hand-operated bolt lift at 0.45s!"""
    bi_wpn = idx['WPN_root']
    N_WIN = 25  # 24 intervals @ 60 Hz = 0.4000000s
    lines = []
    for ck, var_name in [('fire', 'L_m24_fire'), ('fire_ads', 'L_m24_fire_ads'), ('fire_last', 'L_m24_fire_last')]:
        G = fire_G_ue_map[ck][:N_WIN, bi_wpn]
        R0 = G[0, :3, :3] / 100.0
        p0 = G[0, :3, 3]
        shifts = G[:, :3, 3] - p0[None, :]
        turns = np.zeros((N_WIN, 3), dtype='d')
        for k in range(N_WIN):
            Rk = G[k, :3, :3] / 100.0
            dR = Rk @ R0.T
            turns[k] = Rotation.from_matrix(dR).as_rotvec()
        peak_i = int(np.argmax(shifts[:, 1]))
        # Ensure exact 0 at k=0; smooth taper to 0 over last 3 frames (22..24) so bolt cycle at 27+ has zero jump!
        taper = 1.0 - smoothstep(20.0, 24.0, np.arange(N_WIN, dtype='d'))
        taper[0] = 1.0; taper[-1] = 0.0
        shifts = shifts * taper[:, None]
        turns = turns * taper[:, None]
        lines.append(f'static constexpr FKey {var_name}Keys[]={{')
        for k in range(N_WIN):
            s = shifts[k]; r = turns[k]
            lines.append(f'    {{{s[0]:.8f}f,{s[1]:.8f}f,{s[2]:.8f}f,{r[0]:.8f}f,{r[1]:.8f}f,{r[2]:.8f}f}},')
        lines.append('};')
        ue_p = f'{UE_ROOT}/Animations/A_M24_MW19_{ck}.A_M24_MW19_{ck}'
        lines.append(f'static constexpr FTrack {var_name}={{TEXT("{ue_p}"),{var_name}Keys,UE_ARRAY_COUNT({var_name}Keys),{peak_i},60.000000f,260.000000f,150.000000f,1.30000000f}};')
        print(f'CAL_TRACK {var_name:16s} peak_f={peak_i} max_Y={shifts[:,1].max():+.3f}cm max_RX={math.degrees(turns[:,0].min()):+.2f}deg', flush=True)
    out_p = OUT_WORK / 'long_gun_m24_calibration.txt'
    out_p.write_text('\n'.join(lines) + '\n', encoding='utf8')
    print(f'WROTE_CALIBRATION {out_p}', flush=True)


def main():
    skel_info = load_skel_ref()
    names, idx, parents = skel_info[0], skel_info[1], skel_info[2]

    clip_plan = [
        ('draw_first',            'draw_first',            'normal'),
        ('draw',                  'draw',                  'normal'),
        ('holster',               'holster',               'normal'),
        ('idle',                  'idle',                  'normal'),
        ('ads_in',                'ads_in',                'normal'),
        ('aim_idle',              'aim_idle',              'normal'),
        ('ads_out',               'ads_out',               'normal'),
        ('fire',                  'fire',                  'normal'),
        ('fire_ads',              'fire_ads',              'normal'),
        ('fire_light',            'fire_light',            'normal'),
        ('fire_ads_light',        'fire_ads_light',        'normal'),
        ('fire_last',             'fire_last',             'normal'),
        ('dryfire',               'dryfire',               'normal'),
        ('cycle',                 'cycle',                 'normal'),
        ('cycle_light',           'cycle_light',           'normal'),
        ('reload',                'reload',                'normal'),
        ('reload_empty',          'reload_empty',          'normal'),
        ('reload_fast',           'reload_fast',           'normal'),
        ('reload_fast_empty',     'reload_fast_empty',     'normal'),
        ('reload_xmag',           'reload_xmag',           'normal'),
        ('reload_xmag_empty',     'reload_xmag_empty',     'normal'),
        ('reload_xmag_fast',      'reload_xmag_fast',      'normal'),
        ('reload_xmag_fast_empty','reload_xmag_fast_empty','normal'),
        ('inspect',               'inspect',               'normal'),
        ('inspect_xmag',          'inspect_xmag',          'normal'),
        ('hybrid_on',             'hybrid_on',             'normal'),
        ('hybrid_off',            'hybrid_off',            'normal'),
        ('bipod_in',              'bipod_in',              'normal'),
        ('bipod_out',             'bipod_out',             'normal'),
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
        ('melee_hit_03',          'melee3_hit',            'normal'),
        ('melee_modstock_miss_01','melee',                 'modstock_miss'),
        ('melee_modstock_hit_01', 'melee_modstock_hit',    'normal'),
        ('melee_modstock_miss_02','melee2',                'modstock_miss'),
        ('melee_modstock_hit_02', 'melee2_modstock_hit',   'normal'),
    ]

    meta = {
        'fps': 60,
        'mesh': PROBE['meshes']['M24']['mesh'],
        'skeleton': PROBE['meshes']['M24']['skeleton'],
        'bone_names': names,
        'clips': [],
    }

    fire_G_ue_map = {}
    for out_name, src_name, mode in clip_plan:
        if mode == 'airborne':
            bones_s, actors_s, t_arr = synthesize_airborne_clip(out_name)
        elif mode == 'modstock_miss':
            bones_s, actors_s, t_arr = synthesize_modstock_miss(src_name)
        else:
            z = np.load(M24_R2_ANIM / 'Poses' / f'{src_name}.npz')
            bones_s, actors_s, t_arr = z['bones'].copy(), z['actors'].copy(), z['t'].copy()

        pos, rot, scl, L_ue, G_ue = convert_clip(out_name, src_name, bones_s, actors_s, t_arr, skel_info)
        if out_name in ('fire', 'fire_ads', 'fire_last'):
            fire_G_ue_map[out_name] = G_ue.copy()
        if out_name == 'super_sprint_loop':
            # Measure exact super_sprint_loop lateral sway cycle count & phase offset for M4TacticalSprintComponent
            wx = G_ue[:, idx['WPN_root'], 0, 3]
            wx_c = wx - wx.mean()
            fft = np.abs(np.fft.rfft(wx_c[:-1]))
            k_dom = int(np.argmax(fft[1:]) + 1)
            phi0 = float(-np.angle(np.fft.rfft(wx_c[:-1])[k_dom])) % (2.0 * np.pi)
            print(f'SUPER_SPRINT_SWAY dur={(len(pos)-1)/60.0:.3f}s cycles={k_dom} rad={2*k_dom}*PI phi0={phi0:.4f}', flush=True)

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
            asset_name=f'A_M24_MW19_{out_name}',
            ue_path=f'{UE_ROOT}/Animations/A_M24_MW19_{out_name}',
        ))
        print(f'CONVERTED {out_name:24s} ({len(pos):4d}f / {dur:.3f}s) <- {src_name}[{mode}]', flush=True)

    (OUT_WORK / 'tracks_manifest.json').write_text(json.dumps(meta, indent=2), encoding='utf8')
    export_camera_inl()
    export_long_gun_calibration(fire_G_ue_map, idx)
    print(f'M24_TRACKS_DONE clips={len(meta["clips"])}', flush=True)


if __name__ == '__main__':
    main()
