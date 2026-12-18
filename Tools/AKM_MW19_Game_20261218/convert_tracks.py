"""Convert approved AKM_MW19_20261218 R1 60 Hz action library (30 clips) into exact
101-bone UE5 AnimSequence tracks for:
  1. AKM  (SK_AKM_MannyNative / SK_M4_HK416_Skeleton)
  2. A762 (SK_A762_Manny      / SK_M4_HK416_Skeleton)

Also synthesizes 4 exact 2-frame foregrip reference poses per weapon (angled, vertical, canted,
prism) inside the MW19 idle frame for zero-drift runtime FGripPoseLayer support across all 30 clips,
and generates Source/FPSGAME/Weapons/AKMMW19Camera.inl from the R1 authored v_akilo47 camera tracks.
"""
from pathlib import Path
import json, math, sys
import numpy as np
from scipy.spatial.transform import Rotation

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
AK_R1_TOOL = PRJ / 'Tools' / 'AKM_MW19_GMod_20261218'
AK_R1_WORK = PRJ / 'Work' / 'AKM_MW19_GMod_20261218'
AK_R1_ANIM = AK_R1_WORK / 'Animation'
M4_R8_TOOL = PRJ / 'Tools' / 'M4A1_MW19_GMod_20261217'
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
TRACKS_OUT = OUT_WORK / 'Tracks'
TRACKS_OUT.mkdir(parents=True, exist_ok=True)

# Import AKM motion module + exact V9 bone conversion table (_R_CONV) from reload_toss
sys.path.insert(0, str(AK_R1_TOOL))
import motion
sys.path.append(str(M4_R8_TOOL))
import reload_toss

PROBE = json.loads((OUT_WORK / 'ue_akm_a762_probe.json').read_text(encoding='utf8'))
LIB = json.loads((AK_R1_ANIM / 'Library.json').read_text(encoding='utf8'))

F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
R180Z = np.diag([-1.0, -1.0, 1.0, 1.0])
S_WPN = np.diag([-1.0, 1.0, 1.0])
R_CONV_T = reload_toss._R_CONV.swapaxes(-1, -2)  # (54, 3, 3) exact inverse of _R_CONV
MSCALE = float(motion.load_cal()['model_scale'])  # 0.985 in AKM_MW19 R1 preview

def wpn_ue_to_bl_vec(v_ue_cm):
    return np.array([-v_ue_cm[0], v_ue_cm[1], v_ue_cm[2]], dtype='d')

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
    # Per-weapon true rest poses for WPN_* child bones from each weapon's own legacy idle
    # (SK_AKM_MannyNative and SK_A762_Manny share SK_M4_HK416_Skeleton whose RefPose carries M4's
    #  WPN_* offsets; authoring WPN_* deltas relative to L_wpn_rest keeps all 6 mags, bolt, trigger,
    #  sights, muzzle, and ejection port seated at 0.000 mm in idle, workbench, and every reload!)
    L_wpn_rest = L_ref.copy()
    idle_bones = PROBE['anims'][f'{mesh_key}_idle']['bones']
    for bn in WPN_CHILD_BONES:
        if bn in idx and bn in idle_bones:
            bd_i = idle_bones[bn]
            L_wpn_rest[idx[bn]] = make_mat4(bd_i['l_pos'], bd_i['l_rot'], (1.0, 1.0, 1.0))
    return names, idx, parents, L_ref, G_ref, L_wpn_rest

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

# Reference R1 idle0 hand & camera transforms in Blender cm
_Z_IDLE = np.load(AK_R1_ANIM / 'Poses' / 'idle.npz')
_BODY_IDLE0 = _Z_IDLE['actors'][0, 0].astype('d')
_INV_BODY_IDLE0 = np.linalg.inv(_BODY_IDLE0)
_HL_IDLE_REL = (_INV_BODY_IDLE0 @ _Z_IDLE['bones'][0, motion.bidx['hand_l']].astype('d'))[:3, 3]
_HR_IDLE_REL = (_INV_BODY_IDLE0 @ _Z_IDLE['bones'][0, motion.bidx['hand_r']].astype('d'))[:3, 3]
_CAM_IDLE0 = _Z_IDLE['actors'][0, 7].astype('d')

# Per-weapon ergonomic adaptation profiles (deltas in Blender gun-local cm: +X right, +Y fwd, +Z up)
# Verified via UE 5.8 D3D12 left+right macro QA across Factory, Stable, Balanced, Phantom & Legendary bodies:
# AKM  : Keeps middle/ring/pinky wrapped flush OUTSIDE the front strap of all 4 rear grips (d=[-0.05,-0.15,-0.15]),
#        while natural index flexion (+3,-10,-18 deg on index_01/02/03_r) seats fingertip cleanly on trigger blade
#        inside the trigger guard with ~1.8 cm clearance from the magazine release & magazine.
# A762 : Rear grips sit ~0.30 cm further back than AKM -> d=[-0.05,-0.45,-0.15], same trigger-finger arc.
WEAPON_SPECS = {
    'AKM': dict(
        probe_key='AKM',
        wpn_shift_bl=np.array([0.0, 0.0, 0.0], dtype='d'),
        hr_grip_delta_bl=wpn_ue_to_bl_vec([-0.05, -0.15, -0.15]),
        hl_hg_delta_bl=np.array([0.0, 0.0, 0.0], dtype='d'),
        # SM_AKM_drum & AKM factory mag match R1 preview to 0.00 mm under AKM's L_wpn_rest
        drum_hold_delta_bl=np.array([0.0, 0.0, 0.0], dtype='d'),
        mag_hold_delta_bl=np.array([0.0, 0.0, 0.0], dtype='d'),
        index_curl_deg=(3.0, -10.0, -18.0),
        bolt_max_travel_cm=13.2,
        grips=['angled', 'vertical', 'canted', 'prism'],
    ),
    'A762': dict(
        probe_key='A762',
        wpn_shift_bl=np.array([0.0, 0.0, 0.0], dtype='d'),
        hr_grip_delta_bl=wpn_ue_to_bl_vec([-0.05, -0.45, -0.15]),
        hl_hg_delta_bl=np.array([0.0, 0.0, 0.0], dtype='d'),
        # Measured SM_A762_drum vs SM_AKM_drum cylinder center offset in WPN_SOCKET_Magazine frame:
        # dY = -2.51 cm (A762 magwell sits 2.51 cm further back than AKM); SM_A762_ext_mag: dY = -1.45 cm.
        # Applying this in active mag/drum local space locks A762's left hand to SM_A762_drum / A762 mags!
        drum_hold_delta_bl=np.array([0.0, -2.51, 0.0], dtype='d'),
        mag_hold_delta_bl=np.array([0.0, -1.45, 0.0], dtype='d'),
        index_curl_deg=(3.0, -10.0, -18.0),
        bolt_max_travel_cm=13.2,
        grips=['angled', 'vertical', 'canted', 'prism'],
    ),
}

def resolve_single_mag_rel(clip_name, inv_body, mag_a_r8, mag_b_r8, T):
    """Map MW19 dual-mag tracks (mag_a, mag_b) cleanly onto UE5's single WPN_SOCKET_Magazine bone."""
    rel_a = inv_body @ mag_a_r8
    rel_b = inv_body @ mag_b_r8
    eye = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
    f = np.arange(T, dtype='d')

    if clip_name == 'reload':
        # f00..f51: old mag_b seated -> pulled out; f52..f55: brief C2 swap to incoming fresh mag_a -> seats f80
        w_a = quintic((f - 51.0) / 4.0)
        return blend_mat4_seq(rel_b, rel_a, w_a)
    if clip_name == 'reload_empty':
        # f00..f43: empty mag_b seated; f44..f47: knock-swap to fresh mag_a in left hand -> seats f92
        w_a = quintic((f - 43.0) / 4.0)
        return blend_mat4_seq(rel_b, rel_a, w_a)
    if clip_name == 'reload_drum':
        # Single retained drum swap on mag_a throughout (seats f108)
        return rel_a
    if clip_name == 'reload_empty_drum':
        # f00..f44: old empty drum seated (mag_a); at f44 M4DrumVisual spawns independent falling 2.5kg physics drum!
        # f45..f100: WPN_SOCKET_Magazine immediately carries fresh drum (mag_b) in left hand rocking into lock at f100!
        # f101..f248: locked seated eye(4) through right-hand AK bolt rack & idle return (immune to j_mag2 hide swap at f216).
        out = eye.copy()
        for k in range(T):
            if k <= 44:
                out[k] = rel_a[k]
            elif k <= 100:
                out[k] = rel_b[k]
            else:
                out[k] = np.eye(4, dtype='d')
        return out
    return rel_a

def adapt_and_convert_clip(wpn_name, clip_name, bones_r8, actors_r8, t_arr, skel_info):
    """Convert AKM R1 (T,54,4,4) bones & (T,8,4,4) actors into exact UE5 101-bone local TRS arrays."""
    spec = WEAPON_SPECS[wpn_name]
    names, idx, parents, L_ref, G_ref, L_wpn_rest = skel_info
    T = len(t_arr)
    B_ue = len(names)

    dst = bones_r8.astype('d').copy()
    body_r8 = actors_r8[:, 0].astype('d').copy()
    bolt_r8 = actors_r8[:, 1].astype('d')
    tr_r8   = actors_r8[:, 4].astype('d')
    mag_a_r8 = actors_r8[:, 5].astype('d')
    mag_b_r8 = actors_r8[:, 6].astype('d')

    inv_body = np.linalg.inv(body_r8)
    jh_r = motion.bidx['hand_r']
    jh_l = motion.bidx['hand_l']

    # 1. Exact 1.00x scale contact correction (AKM R1 preview used model_scale=0.985; UE5 mesh is 1.00x!)
    hr_rel = (inv_body @ dst[:, jh_r])[:, :3, 3]
    hl_rel = (inv_body @ dst[:, jh_l])[:, :3, 3]
    d_hr = np.linalg.norm(hr_rel - _HR_IDLE_REL[None, :], axis=-1)
    d_hg = np.linalg.norm(hl_rel - _HL_IDLE_REL[None, :], axis=-1)
    d_gun = np.linalg.norm(hl_rel, axis=-1)

    w_near_r = 1.0 - smoothstep(12.0, 24.0, d_hr)
    w_grip_r = 1.0 - smoothstep(3.0, 8.0, d_hr)
    w_hg = 1.0 - smoothstep(3.5, 8.5, d_hg)
    if clip_name == 'super_sprint_loop':
        w_near_l = np.zeros(T)
        w_hg = np.zeros(T)
    elif clip_name in ('super_sprint_in', 'super_sprint_out'):
        w_near_l = w_hg.copy()
    elif clip_name in ('reload_drum', 'reload_empty_drum'):
        w_near_l = 1.0 - smoothstep(46.0, 64.0, d_gun)
    else:
        w_near_l = 1.0 - smoothstep(28.0, 48.0, d_gun)

    # 0.985 -> 1.000 scale delta in gun-local space: p_100 - p_985 = p_rel * (1/0.985 - 1)
    scale_delta = (1.0 / MSCALE) - 1.0
    hr_delta_bl = hr_rel * scale_delta * w_near_r[:, None] + w_grip_r[:, None] * spec['hr_grip_delta_bl'][None, :]
    hl_delta_bl = hl_rel * scale_delta * w_near_l[:, None] + w_hg[:, None] * spec['hl_hg_delta_bl'][None, :]

    # Per-weapon magazine/drum hand-lock offset (e.g. A762 drum sits 2.51 cm further back than AKM drum)
    # Applied in the active drum/magazine's rotated local frame ONLY while the left hand holds it!
    f_arr = np.arange(T, dtype='d')
    if clip_name in ('reload_drum', 'reload_empty_drum') and np.linalg.norm(spec['drum_hold_delta_bl']) > 1e-5:
        if clip_name == 'reload_drum':
            w_hold = quintic((f_arr - 18.0) / 10.0) * (1.0 - quintic((f_arr - 108.0) / 14.0))
            R_act = (inv_body @ mag_a_r8)[:, :3, :3]
        else:
            w_hold = quintic((f_arr - 20.0) / 10.0) * (1.0 - quintic((f_arr - 102.0) / 14.0))
            R_act = (inv_body @ mag_b_r8)[:, :3, :3]
        hl_delta_bl = hl_delta_bl + w_hold[:, None] * np.einsum('tij,j->ti', R_act, spec['drum_hold_delta_bl'])
    elif clip_name in ('reload', 'reload_empty') and np.linalg.norm(spec['mag_hold_delta_bl']) > 1e-5:
        if clip_name == 'reload':
            w_hold = quintic((f_arr - 20.0) / 10.0) * (1.0 - quintic((f_arr - 86.0) / 14.0))
            rel_hold = resolve_single_mag_rel(clip_name, inv_body, mag_a_r8, mag_b_r8, T)
            R_act = rel_hold[:, :3, :3]
        else:
            w_hold = quintic((f_arr - 24.0) / 10.0) * (1.0 - quintic((f_arr - 94.0) / 14.0))
            R_act = (inv_body @ mag_a_r8)[:, :3, :3]
        hl_delta_bl = hl_delta_bl + w_hold[:, None] * np.einsum('tij,j->ti', R_act, spec['mag_hold_delta_bl'])

    if np.max(np.abs(hr_delta_bl)) > 1e-5:
        hr_tgt = dst[:, jh_r, :3, 3] + np.einsum('tij,tj->ti', body_r8[:, :3, :3], hr_delta_bl)
        dst = solve_arm_ik_bl(dst, 'r', hr_tgt)
    if np.max(np.abs(hl_delta_bl)) > 1e-5:
        hl_tgt = dst[:, jh_l, :3, 3] + np.einsum('tij,tj->ti', body_r8[:, :3, :3], hl_delta_bl)
        dst = solve_arm_ik_bl(dst, 'l', hl_tgt)

    # 2. Optional WPN_root shift
    wpn_shift = spec['wpn_shift_bl']
    body_eff = body_r8.copy()
    if np.linalg.norm(wpn_shift) > 1e-6:
        body_eff[:, :3, 3] += np.einsum('tij,j->ti', body_r8[:, :3, :3], wpn_shift)

    # 3. Mechanical WPN_* deltas in UE5 WPN_root local METERS (1.00x scale!)
    rel_bolt = inv_body @ bolt_r8
    bolt_dp_bl_cm = rel_bolt[:, :3, 3] / MSCALE
    bolt_dp_bl_cm[:, 1] = np.clip(bolt_dp_bl_cm[:, 1], -spec['bolt_max_travel_cm'], 0.5)
    bolt_dp_ue_m = (bolt_dp_bl_cm @ S_WPN.T) / 100.0

    rel_tr = inv_body @ tr_r8
    tr_dr_ue = np.einsum('ij,tjk,kl->til', S_WPN, rel_tr[:, :3, :3], S_WPN)

    # Pivot-independent rigid magazine delta D_ue @ L_wpn_rest[WPN_SOCKET_Magazine] (0.0000 mm pivot drift!)
    rel_mag = resolve_single_mag_rel(clip_name, inv_body, mag_a_r8, mag_b_r8, T)
    R_m_ue = np.einsum('ij,tjk,kl->til', S_WPN, rel_mag[:, :3, :3], S_WPN)
    t_m_ue_m = ((rel_mag[:, :3, 3] / MSCALE) @ S_WPN.T) / 100.0

    # 4. Build full (T, 101, 4, 4) UE5 global bone transforms -> invert parent chain -> exact local TRS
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
    W_wpn_ue = np.einsum('ij,tjk,kl,lm->tim', F_FLIP, body_eff, R180Z, F_FLIP)
    G_ue[:, bi_wpn, :3, :3] = W_wpn_ue[:, :3, :3] * 100.0
    G_ue[:, bi_wpn, :3, 3] = W_wpn_ue[:, :3, 3]

    w_wrist = (1.0 - smoothstep(10.0, 24.0, d_hg)) if clip_name == 'super_sprint_out' else w_hg
    relax_left_wrist_swivel_ue(G_ue, idx, w_wrist, soft_deg=44.0, max_swivel_deg=42.0)
    enforce_ue_arm_twist(G_ue, idx, G_ref, 'l')
    enforce_ue_arm_twist(G_ue, idx, G_ref, 'r')

    # Initialize base local transforms from L_wpn_rest (true AKM/A762 WPN_* child rest poses!)
    L_ue = np.broadcast_to(L_wpn_rest[None], (T, B_ue, 4, 4)).copy()
    anim_indices = [idx[bn] for bn in motion.bones] + [bi_wpn]
    for bi in anim_indices:
        p = parents[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    # Subtle natural trigger-finger seat when right hand is on the rear grip (pulls index pad onto trigger shoe)
    c1_deg, c2_deg, c3_deg = spec.get('index_curl_deg', (0.0, 0.0, 0.0))
    if (abs(c1_deg) > 1e-4 or abs(c2_deg) > 1e-4 or abs(c3_deg) > 1e-4) and np.max(w_grip_r) > 1e-4:
        for bn_i, deg_i in (('index_01_r', c1_deg), ('index_02_r', c2_deg), ('index_03_r', c3_deg)):
            if abs(deg_i) <= 1e-4:
                continue
            bi_i = idx[bn_i]
            ang_seq = np.radians(deg_i) * w_grip_r
            ca, sa = np.cos(ang_seq), np.sin(ang_seq)
            dR = np.zeros((T, 3, 3), dtype='d')
            dR[:, 0, 0] = ca; dR[:, 0, 1] = -sa
            dR[:, 1, 0] = sa; dR[:, 1, 1] = ca
            dR[:, 2, 2] = 1.0
            L_ue[:, bi_i, :3, :3] = np.einsum('tij,tjk->tik', L_ue[:, bi_i, :3, :3], dR)

    # Apply mechanical WPN_* child local deltas around each weapon's TRUE L_wpn_rest pivot!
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

    assert np.all(np.isfinite(pos)) and np.all(np.isfinite(rot)) and np.all(np.isfinite(scl)), f"NaN in {wpn_name}/{clip_name}"
    return pos, rot, scl, L_ue

def build_foregrip_ref_clip(wpn_name, grip_fam, idle_L_ue0, skel_info):
    """Build a 2-frame UE5 foregrip reference pose inside our MW19 idle0 frame for FGripPoseLayer."""
    names, idx, parents, L_ref, G_ref, _ = skel_info
    probe_key = WEAPON_SPECS[wpn_name]['probe_key']
    B_ue = len(names)
    G0 = np.zeros((B_ue, 4, 4), dtype='d')
    for bi in range(B_ue):
        p = parents[bi]
        G0[bi] = idle_L_ue0[bi] if p < 0 else (G0[p] @ idle_L_ue0[bi])

    gdata = PROBE['anims'][f'{probe_key}_{grip_fam}']['bones']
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
        dst0[0, j, :3, :3] = M_bl[:3, :3] @ reload_toss._R_CONV[j]
        dst0[0, j, :3, 3] = M_bl[:3, 3]

    jh_l = motion.bidx['hand_l']
    Mh_tgt_bl = F_FLIP @ Gh_tgt_ue @ F_FLIP
    tgt_pos_bl = Mh_tgt_bl[:3, 3][None, :]
    tgt_rot_bl = (Mh_tgt_bl[:3, :3] @ reload_toss._R_CONV[jh_l])[None, :, :]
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
    """Export clean 60 Hz v_akilo47 camera rotation curves to Source/FPSGAME/Weapons/AKMMW19Camera.inl."""
    cam_roles = [
        (1, 'DrawFirst', 'draw_first'),
        (2, 'Draw', 'draw'),
        (3, 'Holster', 'holster'),
        (4, 'Reload', 'reload'),
        (5, 'ReloadEmpty', 'reload_empty'),
        (6, 'ReloadDrum', 'reload_drum'),
        (7, 'ReloadEmptyDrum', 'reload_empty_drum'),
        (8, 'Inspect', 'inspect'),
        (9, 'SemiOn', 'semi_on'),
        (10, 'SemiOff', 'semi_off'),
        (11, 'MeleeMiss', 'melee_miss_01'),
        (12, 'MeleeHit', 'melee_hit_01'),
    ]
    P_CAM = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    R0 = _CAM_IDLE0[:3, :3]

    lines = [
        '// Generated by Tools/AKM_MW19_Game_20261218/convert_tracks.py from approved AKM_MW19_20261218 R1.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace AKMMW19Camera',
        '{',
        '    struct FSample { int16 X, Y, Z; };',
    ]
    for role_id, cname, clip_name in cam_roles:
        z = np.load(AK_R1_ANIM / 'Poses' / f'{clip_name}.npz')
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
    dst = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'AKMMW19Camera.inl'
    dst.write_text('\n'.join(lines), encoding='utf8')
    print(f'WROTE_AKM_CAMERA_INL {dst} ({len(cam_roles)} tracks)', flush=True)

def main():
    manifest = {'fps': 60, 'weapons': {}}
    knockout_mounts = {}
    for wpn_name, spec in WEAPON_SPECS.items():
        skel_info = load_skel_ref(spec['probe_key'])
        names, idx, parents = skel_info[0], skel_info[1], skel_info[2]
        wdir = TRACKS_OUT / wpn_name
        wdir.mkdir(parents=True, exist_ok=True)
        w_meta = {
            'probe_key': spec['probe_key'],
            'skeleton': PROBE['meshes'][spec['probe_key']]['skeleton'],
            'mesh': PROBE['meshes'][spec['probe_key']]['mesh'],
            'bone_names': names,
            'clips': [],
            'grips': [],
        }
        idle_L_ue0 = None
        for row in LIB['library']:
            cname = row['name']
            z = np.load(AK_R1_ANIM / 'Poses' / f'{cname}.npz')
            pos, rot, scl, L_ue = adapt_and_convert_clip(
                wpn_name, cname, z['bones'], z['actors'], z['t'], skel_info
            )
            if cname == 'idle':
                idle_L_ue0 = L_ue[0].copy()
            if cname == 'reload_empty_drum':
                # Compute exact KnockoutDrum local transform inside hand_l bone space at f45
                # so the fresh drum carried in hand_l during f24..f44 hands off to WPN_SOCKET_Magazine at f45 with 0.000 mm seam!
                G45 = np.zeros((len(names), 4, 4), dtype='d')
                for bi in range(len(names)):
                    p = parents[bi]
                    G45[bi] = L_ue[45, bi] if p < 0 else (G45[p] @ L_ue[45, bi])
                M_rel = np.linalg.inv(G45[idx['hand_l']]) @ G45[idx['WPN_SOCKET_Magazine']]
                t_rel, q_rel, s_rel = mat4_to_trs(M_rel[None])
                knockout_mounts[wpn_name] = dict(
                    pos=[round(float(x), 6) for x in t_rel[0]],
                    quat=[round(float(x), 6) for x in q_rel[0]],
                    scl=[round(float(x * 0.01), 6) for x in s_rel[0]],
                )
            out_npz = wdir / f'{cname}.npz'
            np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, dur=float(row['duration']), fps=60)
            w_meta['clips'].append(dict(
                name=cname,
                file=str(out_npz),
                frames=int(len(pos)),
                dur=round(float(row['duration']), 6),
                asset_name=f'A_{wpn_name}_MW19_{cname}',
                ue_path=f'/Game/Weapons/AKM_MW19_R1/{wpn_name}/Animations/A_{wpn_name}_MW19_{cname}',
            ))

        assert idle_L_ue0 is not None
        gdir = wdir / 'Grips'
        gdir.mkdir(parents=True, exist_ok=True)
        for gf in spec['grips']:
            g_pos, g_rot, g_scl = build_foregrip_ref_clip(wpn_name, gf, idle_L_ue0, skel_info)
            out_npz = gdir / f'grip_{gf}.npz'
            np.savez_compressed(out_npz, pos=g_pos, rot=g_rot, scl=g_scl, dur=1.0 / 60.0, fps=60)
            w_meta['grips'].append(dict(
                family=gf,
                file=str(out_npz),
                frames=2,
                dur=round(1.0 / 60.0, 6),
                asset_name=f'A_{wpn_name}_MW19_grip_{gf}',
                ue_path=f'/Game/Weapons/AKM_MW19_R1/{wpn_name}/Grips/A_{wpn_name}_MW19_grip_{gf}',
            ))

        manifest['weapons'][wpn_name] = w_meta
        print(f'CONVERTED {wpn_name:6s}: {len(w_meta["clips"])} clips + {len(w_meta["grips"])} grip refs', flush=True)

    (OUT_WORK / 'knockout_drum_mount.json').write_text(json.dumps(knockout_mounts, indent=2), encoding='utf8')
    (OUT_WORK / 'tracks_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    export_camera_inl()
    print('AKM_CONVERT_TRACKS_DONE', flush=True)

if __name__ == '__main__':
    main()
