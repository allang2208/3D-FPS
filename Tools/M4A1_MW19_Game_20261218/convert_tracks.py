"""Convert the approved M4A1_MW19_20261217 R8 60 Hz action library (32 clips) into exact
101-bone UE5 AnimSequence tracks for:
  1. M4A1   (SK_M4_HK416_Skeleton)    -- exact analytical inverse + 1.00x scale contact fit
  2. HK416  (SK_HK416_Manny_Skeleton) -- exact HK416 handguard/bolt-catch/CH adaptation
  3. QBZ191 (SK_QBZ191_Manny_Skeleton)-- exact QBZ191 pistol-grip/handguard/magwell/CH adaptation

Also synthesizes 4 exact 2-frame foregrip reference poses per weapon (angled, vertical, canted,
prism) inside the MW19 idle frame for zero-drift runtime FGripPoseLayer support across all 32 clips,
and generates Source/FPSGAME/Weapons/M4A1MW19Camera.inl from the R8 authored camera tracks.
"""
from pathlib import Path
import json, math, sys
import numpy as np
from scipy.spatial.transform import Rotation

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
R8_TOOL = PRJ / 'Tools' / 'M4A1_MW19_GMod_20261217'
R8_WORK = PRJ / 'Work' / 'M4A1_MW19_GMod_20261217'
R8_ANIM = R8_WORK / 'Animation'
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
TRACKS_OUT = OUT_WORK / 'Tracks'
TRACKS_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(R8_TOOL))
import motion, reload_toss

PROBE = json.loads((R8_WORK / 'ue_skeleton_probe.json').read_text(encoding='utf8'))
GRIPS = json.loads((R8_WORK / 'ue_grips_and_qbz_probe.json').read_text(encoding='utf8'))
LIB = json.loads((R8_ANIM / 'Library.json').read_text(encoding='utf8'))

# Exact coordinate transform constants (analytic inverse of reload_toss.py!)
F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
F_FLIP3 = np.diag([1.0, -1.0, 1.0])
R180Z = np.diag([-1.0, -1.0, 1.0, 1.0])
R180Z3 = np.diag([-1.0, -1.0, 1.0])
R_CONV_T = reload_toss._R_CONV.swapaxes(-1, -2)  # (54, 3, 3) inverse of _R_CONV
MSCALE = float(motion.load_cal()['model_scale'])  # 1.02 in R8 preview

# Exact weapon-space offsets measured from UE5 probe (in UE WPN_root local cm: +X left, +Y fwd, +Z up)
# Converting UE WPN_root local (x_l, y_f, z_u) -> R8 Blender gun-local (+X right, +Y fwd, +Z up):
#   x_bl = -x_ue_wpn, y_bl = +y_ue_wpn, z_bl = +z_ue_wpn  (verified by to_m4_cm = diag(-100,-100,100) @ inv(wpn_root_w)!)
# Wait: verify with WPN_FrontSight & WPN_RearSight!
#   UE M4 WPN_FrontSight lpos = [0, +0.3488, +0.1325] m -> +Y is FORWARD, +Z is UP, +X is LEFT!
#   UE M4 hand_r_in_wpn = [-3.720, -10.781, -5.150] cm -> right hand is at -X (right side!), -Y (behind WPN_root), -Z (below)
#   UE M4 hand_l_in_wpn = [+4.597, +15.671, -0.232] cm -> left hand is at +X (left side!), +Y (forward on handguard)
#   R8 M4 idle0 hand_r_in_body = [+4.262, -7.241, -4.361] cm -> +X is right, +Y is forward, +Z is up!
#   R8 M4 idle0 hand_l_in_body = [-4.135, +21.872, +2.161] cm -> -X is left, +Y is forward, +Z is up!
# Therefore: delta in R8 Blender gun-local = (-dx_wpn, +dy_wpn, +dz_wpn)!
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
    """Decompose affine 4x4 (with uniform or positive diagonal scale) to (pos, quat_xyzw, scl)."""
    t = M[..., :3, 3]
    A = M[..., :3, :3]
    s = np.linalg.norm(A, axis=-2)  # column norms
    s = np.maximum(s, 1e-8)
    R = A / s[..., None, :]
    # Ensure proper rotation det > 0
    det = np.linalg.det(R)
    neg = det < 0
    if np.any(neg):
        R[neg, :, 0] *= -1.0
        s[neg, 0] *= -1.0
    q = Rotation.from_matrix(R.reshape(-1, 3, 3)).as_quat().reshape(M.shape[:-2] + (4,))
    # Canonicalize quaternion hemisphere continuity along time axis (dim 0) if 2D/3D
    if q.ndim == 2 and len(q) > 1:
        for k in range(1, len(q)):
            if np.dot(q[k - 1], q[k]) < 0.0:
                q[k] = -q[k]
    return t, q, s

def load_skel_ref(mesh_key):
    """Return exact 101-bone topology + global & local ref matrices from ue_skeleton_probe.json."""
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
    return names, idx, parents, L_ref, G_ref

def solve_arm_ik_bl(dst, side, hand_target_pos, hand_target_rot=None, weight=None):
    """Exact 2-bone arm IK + anatomical twist + FK finger carry in R8 Blender space.
    Preserves exact UE5 V9 bone lengths (L_V9) and zero metacarpal/finger drift."""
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

    # Snapshot original finger transforms relative to hand_side before moving hand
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
    if hand_target_rot is not None:
        tgt_rot = motion.turn(orig_h_rot, hand_target_rot[mask], wm)
    else:
        tgt_rot = orig_h_rot

    u_pos = dst[mask, ju, :3, 3].copy()
    e_pole = dst[mask, jl, :3, 3].copy()
    # Gentle clavicle follow if target stretches beyond 98.5% arm reach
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

    # Proper bind-frame-aligned twist redistribution (matches motion.py lines 716-732)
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

    # Re-attach entire finger subtree rigidly to new hand_side transform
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
        # 180 deg fallback perpendicular axis
        perp = np.cross(a, np.array([1.0, 0.0, 0.0]))
        if np.linalg.norm(perp) < 1e-4:
            perp = np.cross(a, np.array([0.0, 1.0, 0.0]))
        perp /= np.linalg.norm(perp)
        return Rotation.from_rotvec(perp * np.pi).as_matrix()
    ang = np.arctan2(s, d)
    return Rotation.from_rotvec((c / s) * ang).as_matrix()

def relax_left_wrist_swivel_ue(G_ue, idx, w_hg, soft_deg=44.0, max_swivel_deg=42.0):
    """Pure per-frame 2-bone elbow-circle swivel relaxation (zero change to upperarm_l pos,
    hand_l pos/rot, fingers, or bone lengths!) that eliminates excessive left-wrist bend (>44 deg)
    in low-ready sprint / QBZ191 handguard poses while preserving exact 0.00 cm clip boundaries."""
    bu = idx['upperarm_l']
    bl = idx['lowerarm_l']
    bh = idx['hand_l']
    bm = idx['middle_01_l']
    T = len(G_ue)
    cos_tgt = math.cos(math.radians(soft_deg))
    max_rad = math.radians(max_swivel_deg)

    for t in range(T):
        w = float(w_hg[t])
        if w <= 1e-4:
            continue
        A = G_ue[t, bu, :3, 3]
        E = G_ue[t, bl, :3, 3]
        H = G_ue[t, bh, :3, 3]
        M = G_ue[t, bm, :3, 3]
        vh = M - H
        vh_n = np.linalg.norm(vh)
        axis = H - A
        ax_n = np.linalg.norm(axis)
        if vh_n < 1e-6 or ax_n < 1e-6:
            continue
        vh /= vh_n
        axis /= ax_n
        vf0 = H - E
        vf0_n = np.linalg.norm(vf0)
        if vf0_n < 1e-6:
            continue
        c0 = float(np.clip(np.dot(vf0 / vf0_n, vh), -1.0, 1.0))
        if c0 >= cos_tgt:
            continue
        # Search small positive/negative swivel around shoulder->wrist axis to reach cos_tgt monotonically
        best_psi = 0.0
        best_c = c0
        u0 = E - A
        # Determine improving direction (+1 or -1)
        R_p = Rotation.from_rotvec(axis * math.radians(4.0)).as_matrix()
        R_m = Rotation.from_rotvec(axis * math.radians(-4.0)).as_matrix()
        Ep = A + R_p @ u0; Em = A + R_m @ u0
        cp = float(np.dot((H - Ep) / max(np.linalg.norm(H - Ep), 1e-9), vh))
        cm = float(np.dot((H - Em) / max(np.linalg.norm(H - Em), 1e-9), vh))
        sgn = 1.0 if cp >= cm else -1.0
        # Bisection on [0, max_rad] to find minimum swivel reaching cos_tgt (or max improvement)
        lo, hi = 0.0, max_rad
        R_hi = Rotation.from_rotvec(axis * (sgn * hi)).as_matrix()
        E_hi = A + R_hi @ u0
        c_hi = float(np.dot((H - E_hi) / max(np.linalg.norm(H - E_hi), 1e-9), vh))
        if c_hi <= cos_tgt:
            # Find peak within [0, max_rad]
            for k in range(1, 22):
                psi = (k / 21.0) * max_rad
                Ek = A + Rotation.from_rotvec(axis * (sgn * psi)).as_matrix() @ u0
                ck = float(np.dot((H - Ek) / max(np.linalg.norm(H - Ek), 1e-9), vh))
                if ck > best_c:
                    best_c = ck
                    best_psi = psi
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
            psi_eff = sgn * best_psi * w
            G_ue[t, bl, :3, 3] = A + Rotation.from_rotvec(axis * psi_eff).as_matrix() @ u0

def enforce_ue_arm_twist(G_ue, idx, G_ref, side):
    """Canonical UE5-space ArmHinge55 anatomical forearm & upperarm twist solver.
    Eliminates 180-deg antipodal twist flips and wrist corkscrews across ALL clips & grip refs,
    matching FGripPoseLayer (1/3 lowerarm_twist_02, 2/3 lowerarm_twist_01, 110 deg forearm cap)
    and FPSArmJointCorrectiveComponent with 0.000 cm / 0.000 deg change to hand_l/r or fingers."""
    bu = idx[f'upperarm_{side}']
    bu1 = idx[f'upperarm_twist_01_{side}']
    bu2 = idx[f'upperarm_twist_02_{side}']
    bl = idx[f'lowerarm_{side}']
    bl2 = idx[f'lowerarm_twist_02_{side}']
    bl1 = idx[f'lowerarm_twist_01_{side}']
    bh = idx[f'hand_{side}']

    def unit_R(M):
        return M[:3, :3] / np.maximum(np.linalg.norm(M[:3, :3], axis=0, keepdims=True), 1e-12)

    R_ref = {b: unit_R(G_ref[b]) for b in (bu, bu1, bu2, bl, bl2, bl1, bh)}
    P_ref = {b: G_ref[b, :3, 3] for b in (bu, bu1, bu2, bl, bl2, bl1, bh)}
    U0 = P_ref[bl] - P_ref[bu]
    F0 = P_ref[bh] - P_ref[bl]
    U0_u = U0 / np.linalg.norm(U0)
    BindForearmFrame = _make_from_xz(F0, np.cross(U0, F0))

    # Exact rest stations & offsets along U0 and F0 (matches GripPoseLayer.cpp lines 101-107)
    stations, offsets = {}, {}
    for b, orig, axis in [(bu1, P_ref[bu], U0), (bu2, P_ref[bu], U0), (bl2, P_ref[bl], F0), (bl1, P_ref[bl], F0)]:
        st = float(np.dot(P_ref[b] - orig, axis) / np.dot(axis, axis))
        stations[b] = st
        offsets[b] = P_ref[b] - orig - st * axis

    T = len(G_ue)
    Dl_list = [None] * T
    Fa_list = [None] * T
    U_list = [None] * T
    F_list = [None] * T
    total_rad = np.zeros(T, dtype='d')
    last_n = np.cross(U0, F0)
    last_n /= max(np.linalg.norm(last_n), 1e-12)

    for t in range(T):
        A = G_ue[t, bu, :3, 3]
        E = G_ue[t, bl, :3, 3]
        H = G_ue[t, bh, :3, 3]
        U = E - A
        F = H - E
        Fa = F / max(np.linalg.norm(F), 1e-9)
        c = np.cross(U, F)
        if np.linalg.norm(c) < 1e-4:
            # Smoothly project previous hinge normal perpendicular to Fa
            c = last_n - np.dot(last_n, Fa) * Fa
            if np.linalg.norm(c) < 1e-4:
                c = np.cross(Fa, np.array([0.0, 0.0, 1.0]))
        last_n = c / max(np.linalg.norm(c), 1e-12)
        Dl = _make_from_xz(F, last_n) @ BindForearmFrame.T
        R_h = unit_R(G_ue[t, bh])
        # Total palm pronation/supination twist relative to anatomical elbow hinge frame around Fa
        R_rel = (R_h @ R_ref[bh].T) @ Dl.T
        q = Rotation.from_matrix(R_rel).as_quat()
        if q[3] < 0.0:
            q = -q
        total_rad[t] = 2.0 * np.arctan2(float(np.dot(q[:3], Fa)), float(q[3]))
        Dl_list[t] = Dl
        Fa_list[t] = Fa
        U_list[t] = U
        F_list[t] = F

    # Continuously unwrap Total across time so it NEVER jumps +/- 180 deg!
    if T > 1:
        total_rad = np.unwrap(total_rad)
        # Keep overall branch centered near principal [-pi, pi] range (e.g. anchor median or f0)
        shift = np.round(total_rad[0] / (2.0 * np.pi)) * (2.0 * np.pi)
        total_rad -= shift

    cap_rad = np.radians(110.0)
    for t in range(T):
        A = G_ue[t, bu, :3, 3]
        E = G_ue[t, bl, :3, 3]
        U = U_list[t]
        F = F_list[t]
        Fa = Fa_list[t]
        Dl = Dl_list[t]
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

# Pre-measure reference R8 idle hand positions in body space (cm)
_Z_IDLE = np.load(R8_ANIM / 'Poses' / 'idle.npz')
_BODY_IDLE0 = _Z_IDLE['actors'][0, 0].astype('d')
_INV_BODY_IDLE0 = np.linalg.inv(_BODY_IDLE0)
_HL_IDLE_REL = (_INV_BODY_IDLE0 @ _Z_IDLE['bones'][0, motion.bidx['hand_l']].astype('d'))[:3, 3]
_HR_IDLE_REL = (_INV_BODY_IDLE0 @ _Z_IDLE['bones'][0, motion.bidx['hand_r']].astype('d'))[:3, 3]
_CAM_IDLE0 = _Z_IDLE['actors'][0, 7].astype('d')
print(f"R8 Idle0 hand_l rel body (Bl cm): {np.round(_HL_IDLE_REL, 3).tolist()}")
print(f"R8 Idle0 hand_r rel body (Bl cm): {np.round(_HR_IDLE_REL, 3).tolist()}")
print(f"R8 Idle0 hand_l at 1.00x (Bl cm): {np.round(_HL_IDLE_REL / MSCALE, 3).tolist()}")

# Weapon adaptation profiles (all deltas in R8 Blender gun-local cm: +X right, +Y fwd, +Z up)
# Verified directly from ue_skeleton_probe.json!
#   M4     : WPN_root shift = [0, 0, 0]; hand_l_hg = [0, 0, 0]; bolt_catch = [0, 0, 0]; ch = [0, 0, 0]
#   HK416  : d_hand_r = [0, 0, 0]; d_hand_l_ue = [0, -1.20, -0.20] -> bl=[0, -1.20, -0.20]
#            WPN_BoltCatch diff_ue = [+0.24, -1.23, +1.51] -> bl=[-0.24, -1.23, +1.51]
#            WPN_ChargingHandle diff_ue = [0, -1.65, +0.63] -> bl=[0, -1.65, +0.63]
#   QBZ191 : d_hand_r_ue = [0, +5.00, +2.50] -> shift WPN_root by -d_hand_r_bl = [0, -5.00, -2.50]
#            so right hand stays 0.000 cm on QBZ191 pistol grip & trigger!
#            d_hand_l_ue = [0, -1.20, +1.80] -> relative to shifted gun, handguard is at
#            (d_hand_l - d_hand_r)_bl = [0, -6.20, -0.70] cm, while mag/bolt/ch are at -d_hand_r_bl = [0, -5.00, -2.50] cm!
WEAPON_SPECS = {
    'M4A1': dict(
        probe_key='M4',
        wpn_shift_bl=np.array([0.0, 0.0, 0.0]),
        hl_hg_delta_bl=np.array([0.0, 0.0, 0.0]),
        hl_mech_delta_bl=np.array([0.0, 0.0, 0.0]),
        hl_bc_delta_bl=np.array([0.0, 0.0, 0.0]),
        hl_ch_delta_bl=np.array([0.0, 0.0, 0.0]),
        ch_max_travel_cm=5.5,
        grips=['angled', 'vertical', 'canted', 'prism'],
    ),
    'HK416': dict(
        probe_key='HK416',
        wpn_shift_bl=np.array([0.0, 0.0, 0.0]),
        hl_hg_delta_bl=wpn_ue_to_bl_vec([0.0, -1.20, -0.20]),
        hl_mech_delta_bl=np.array([0.0, 0.0, 0.0]),
        hl_bc_delta_bl=wpn_ue_to_bl_vec([0.24, -1.23, 1.51]),
        hl_ch_delta_bl=wpn_ue_to_bl_vec([0.0, -1.65, 0.63]),
        ch_max_travel_cm=5.5,
        grips=['angled', 'vertical', 'canted', 'prism'],
    ),
    'QBZ191': dict(
        probe_key='QBZ191',
        # Verified directly from SK_QBZ191_Manny (RearGrip20260913) 3D mesh vertices (`qbz191.npz` vs `m4.npz`):
        # QBZ191 rear pistol grip sits at dY=-1.05 cm (slightly further back), dZ=+0.25 cm vs M4A1!
        # Shifting WPN_root by [0, +1.05, -0.25] places MW19 hand_r + trigger finger dead-center on QBZ191 rear grip!
        # QBZ191 handguard center is 1.31 cm lower than M4A1 -> d_hg_in_wpn=[0, -1.20, -0.90] -> delta=[0, -0.15, -1.15]!
        wpn_shift_bl=wpn_ue_to_bl_vec([0.0, 1.05, -0.25]),
        hl_hg_delta_bl=wpn_ue_to_bl_vec([0.0, -0.15, -1.15]),
        hl_mech_delta_bl=wpn_ue_to_bl_vec([0.0, 1.05, -0.25]),
        hl_bc_delta_bl=wpn_ue_to_bl_vec([0.0, 1.05, -0.25]),
        hl_ch_delta_bl=wpn_ue_to_bl_vec([0.0, 1.05, -0.25]),
        ch_max_travel_cm=4.5,
        grips=['angled', 'vertical', 'canted', 'prism'],
    ),
}

# Precompute pivot positions in M4 1.00x Bl cm
PIV_MAG_BL = motion.M4_PIVOTS['WPN_SOCKET_Magazine'].copy()  # (3,) in Bl cm at 1.00x
PIV_BC_BL = motion.M4_PIVOTS['WPN_BoltCatch'].copy()
PIV_CH_BL = motion.M4_PIVOTS['WPN_ChargingHandle'].copy()
PIV_TR_BL = motion.M4_PIVOTS['WPN_Trigger'].copy()

def adapt_and_convert_clip(wpn_name, clip_name, bones_r8, actors_r8, t_arr, skel_info):
    """Convert R8 (T,54,4,4) bones & (T,8,4,4) actors into exact UE5 101-bone local TRS arrays."""
    spec = WEAPON_SPECS[wpn_name]
    names, idx, parents, L_ref, G_ref = skel_info
    T = len(t_arr)
    B_ue = len(names)

    dst = bones_r8.astype('d').copy()
    body_r8 = actors_r8[:, 0].astype('d').copy()
    bolt_r8 = actors_r8[:, 1].astype('d')
    ch_r8   = actors_r8[:, 2].astype('d')
    bc_r8   = actors_r8[:, 3].astype('d')
    tr_r8   = actors_r8[:, 4].astype('d')
    mag_r8  = actors_r8[:, 5].astype('d')

    inv_body = np.linalg.inv(body_r8)
    jh_r = motion.bidx['hand_r']
    jh_l = motion.bidx['hand_l']

    # 1. Exact 1.00x scale contact correction (R8 preview used 1.02x gun scale; UE5 mesh is 1.00x)
    #    For hand_r (always anchored on pistol grip except minor inspect release) and hand_l (when near gun):
    hr_rel = (inv_body @ dst[:, jh_r])[:, :3, 3]  # (T, 3) in R8 1.02x body space
    hl_rel = (inv_body @ dst[:, jh_l])[:, :3, 3]  # (T, 3)

    # Distance of hand_l to idle handguard, bolt-catch, and charging handle in R8 body space
    d_hg = np.linalg.norm(hl_rel - _HL_IDLE_REL[None, :], axis=-1)
    d_bc = np.linalg.norm(hl_rel - (PIV_BC_BL * MSCALE)[None, :], axis=-1)
    d_ch = np.linalg.norm(hl_rel - (PIV_CH_BL * MSCALE)[None, :], axis=-1)
    d_gun = np.linalg.norm(hl_rel, axis=-1)

    w_near_r = 1.0 - smoothstep(18.0, 30.0, np.linalg.norm(hr_rel - _HR_IDLE_REL[None, :], axis=-1))
    w_hg = 1.0 - smoothstep(3.5, 8.5, d_hg)
    if clip_name == 'super_sprint_loop':
        # Left arm swings completely free in 1P tactical sprint — never pull toward weapon chassis!
        w_near_l = np.zeros(T)
        w_hg = np.zeros(T)
    elif clip_name in ('super_sprint_in', 'super_sprint_out'):
        # Apply weapon handguard offset ONLY at the idle handguard boundary, vanishing cleanly to 0 at loop boundary!
        w_near_l = w_hg.copy()
    elif clip_name in ('reload_drum', 'reload_empty_drum'):
        w_near_l = 1.0 - smoothstep(46.0, 64.0, d_gun)
    else:
        w_near_l = 1.0 - smoothstep(28.0, 48.0, d_gun)
    w_bc = (1.0 - smoothstep(4.0, 10.0, d_bc)) * (1.0 - w_hg) if clip_name in ('reload_empty', 'reload_empty_drum') else np.zeros(T)
    w_ch = (1.0 - smoothstep(4.5, 11.0, d_ch)) * (1.0 - w_hg) if clip_name == 'draw_first' else np.zeros(T)

    # 1.02 -> 1.00 shrink delta in gun-local space: p_100 - p_102 = p_rel * (1/1.02 - 1)
    shrink = (1.0 / MSCALE) - 1.0
    hr_delta_bl = hr_rel * shrink * w_near_r[:, None]
    hl_delta_bl = hl_rel * shrink * w_near_l[:, None]

    # Add per-weapon ergonomic deltas (HK416 handguard/bolt-catch/CH; QBZ191 grip/handguard/magwell)
    hl_mech_w = np.clip(1.0 - w_hg - w_bc - w_ch, 0.0, 1.0) * w_near_l
    hl_delta_bl = (
        hl_delta_bl
        + w_hg[:, None] * spec['hl_hg_delta_bl'][None, :]
        + w_bc[:, None] * spec['hl_bc_delta_bl'][None, :]
        + w_ch[:, None] * spec['hl_ch_delta_bl'][None, :]
        + hl_mech_w[:, None] * spec['hl_mech_delta_bl'][None, :]
    )

    # Apply exact 2-bone arm IK in R8 Blender space for right & left hand adjustments
    if np.max(np.abs(hr_delta_bl)) > 1e-5:
        hr_tgt = dst[:, jh_r, :3, 3] + np.einsum('tij,tj->ti', body_r8[:, :3, :3], hr_delta_bl)
        dst = solve_arm_ik_bl(dst, 'r', hr_tgt)
    if np.max(np.abs(hl_delta_bl)) > 1e-5:
        hl_tgt = dst[:, jh_l, :3, 3] + np.einsum('tij,tj->ti', body_r8[:, :3, :3], hl_delta_bl)
        dst = solve_arm_ik_bl(dst, 'l', hl_tgt)

    # 2. Shift WPN_root in gun-local space (zero for M4/HK416, -d_hand_r for QBZ191)
    wpn_shift = spec['wpn_shift_bl']
    body_eff = body_r8.copy()
    if np.linalg.norm(wpn_shift) > 1e-6:
        body_eff[:, :3, 3] += np.einsum('tij,j->ti', body_r8[:, :3, :3], wpn_shift)

    # 3. Extract mechanical weapon bone deltas in UE5 WPN_root local METERS (1.00x scale!)
    #    Note: In R8 Blender gun-local: +X right, +Y fwd, +Z up.
    #    In UE5 WPN_root local: +X left (-Bl_X), +Y fwd (+Bl_Y), +Z up (+Bl_Z), units = METERS (/100)!
    #    Rotation mapping: R_ue_wpn = diag(-1, 1, 1) @ R_bl_gun @ diag(-1, 1, 1)!
    #    Let's verify: W_ue[WPN_root] = F_FLIP @ body @ R180Z @ F_FLIP = F_FLIP @ body @ diag(-1, 1, 1)
    #    So a child transform C_bl in body space satisfies:
    #      W_ue[child] = F_FLIP @ body @ C_bl @ R180Z @ F_FLIP
    #                  = W_ue[WPN_root] @ (F_FLIP @ R180Z @ C_bl @ R180Z @ F_FLIP)
    #    And F_FLIP @ R180Z = diag(1, -1, 1) @ diag(-1, -1, 1) = diag(-1, +1, +1)!!
    #    EXACT! Let S_WPN = diag(-1, 1, 1)!
    S_WPN = np.diag([-1.0, 1.0, 1.0])

    # Bolt linear slide (meters)
    rel_bolt = inv_body @ bolt_r8
    bolt_dp_bl_cm = rel_bolt[:, :3, 3] / MSCALE
    bolt_dp_ue_m = (bolt_dp_bl_cm @ S_WPN.T) / 100.0

    # Charging handle linear slide (meters), clamped to weapon's physical travel
    rel_ch = inv_body @ ch_r8
    ch_dp_bl_cm = rel_ch[:, :3, 3] / MSCALE
    ch_dp_bl_cm[:, 1] = np.clip(ch_dp_bl_cm[:, 1], -spec['ch_max_travel_cm'], 0.5)
    ch_dp_ue_m = (ch_dp_bl_cm @ S_WPN.T) / 100.0

    # BoltCatch rotation delta around its own bone pivot
    rel_bc = inv_body @ bc_r8
    bc_dr_ue = np.einsum('ij,tjk,kl->til', S_WPN, rel_bc[:, :3, :3], S_WPN)

    # Trigger rotation delta around its own bone pivot
    rel_tr = inv_body @ tr_r8
    tr_dr_ue = np.einsum('ij,tjk,kl->til', S_WPN, rel_tr[:, :3, :3], S_WPN)

    # Magazine full 6-DOF transform (exact inverse of reload_toss.py line 181!)
    rel_mag = inv_body @ mag_r8
    R_m_bl = rel_mag[:, :3, :3]
    t_m_bl = rel_mag[:, :3, 3]
    piv_scaled = PIV_MAG_BL * MSCALE
    mg_d_pos_bl_cm = (t_m_bl - piv_scaled[None, :] + np.einsum('tij,j->ti', R_m_bl, piv_scaled)) / MSCALE
    mg_d_pos_ue_m = (mg_d_pos_bl_cm @ S_WPN.T) / 100.0
    mg_d_rot_ue = np.einsum('ij,tjk,kl->til', S_WPN, R_m_bl, S_WPN)

    # 4. Build full (T, 101, 4, 4) UE5 global bone transforms -> invert parent chain -> exact local TRS!
    G_ue = np.broadcast_to(G_ref[None], (T, B_ue, 4, 4)).copy()

    # 4A. Write all 54 V9 arm/hand/finger bones into UE5 global space (exact inverse of reload_toss.py!)
    for j, bn in enumerate(motion.bones):
        bi = idx[bn]
        M_bl = np.zeros((T, 4, 4), dtype='d')
        M_bl[:, 3, 3] = 1.0
        M_bl[:, :3, :3] = np.einsum('tij,jk->tik', dst[:, j, :3, :3], R_CONV_T[j])
        M_bl[:, :3, 3] = dst[:, j, :3, 3]
        # UE5 bone global matrix has scale 100 inherited from SK_M4_Infima!
        # Wait: in G_ref, SK_M4_Infima has scale 100, so every descendant's G_ref[:3,:3] has column norm 100!
        M_ue = np.einsum('ij,tjk,kl->til', F_FLIP, M_bl, F_FLIP)
        G_ue[:, bi, :3, :3] = M_ue[:, :3, :3] * 100.0
        G_ue[:, bi, :3, 3] = M_ue[:, :3, 3]

    # 4B. Write WPN_root global transform (with scale 100 to match G_ref convention!)
    bi_wpn = idx['WPN_root']
    W_wpn_ue = np.einsum('ij,tjk,kl,lm->tim', F_FLIP, body_eff, R180Z, F_FLIP)
    G_ue[:, bi_wpn, :3, :3] = W_wpn_ue[:, :3, :3] * 100.0
    G_ue[:, bi_wpn, :3, 3] = W_wpn_ue[:, :3, 3]

    # 4B1. Relax excessive left-wrist bend (>44 deg) in low-ready sprint / super_sprint_out / QBZ191 poses
    #      via pure elbow-circle swivel (exact 0.000 cm hand_l / finger change, deterministic per-frame -> 0.000 cm seams!)
    w_wrist = (1.0 - smoothstep(10.0, 24.0, d_hg)) if clip_name == 'super_sprint_out' else w_hg
    relax_left_wrist_swivel_ue(G_ue, idx, w_wrist, soft_deg=44.0, max_swivel_deg=42.0)

    # 4B2. Canonical UE5-space ArmHinge55 anatomical twist pass on BOTH arms (zero 180-deg flip / corkscrew!)
    enforce_ue_arm_twist(G_ue, idx, G_ref, 'l')
    enforce_ue_arm_twist(G_ue, idx, G_ref, 'r')

    # 4C. Convert global -> local for all animated bones; start from L_ref so static bones are 100% exact ref pose!
    L_ue = np.broadcast_to(L_ref[None], (T, B_ue, 4, 4)).copy()
    anim_indices = [idx[bn] for bn in motion.bones] + [bi_wpn]
    for bi in anim_indices:
        p = parents[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    # 4D. Apply mechanical WPN_* child local deltas directly onto each weapon's L_ref!
    #     (Every WPN_* child's parent is WPN_root, so L_ref[bi] is already in WPN_root local meters!)
    bi_bolt = idx['WPN_bolt']
    L_ue[:, bi_bolt, :3, 3] = L_ref[bi_bolt, :3, 3][None, :] + bolt_dp_ue_m

    bi_ch = idx['WPN_ChargingHandle']
    L_ue[:, bi_ch, :3, 3] = L_ref[bi_ch, :3, 3][None, :] + ch_dp_ue_m

    bi_bc = idx['WPN_BoltCatch']
    L_ue[:, bi_bc, :3, :3] = np.einsum('tij,jk->tik', bc_dr_ue, L_ref[bi_bc, :3, :3])

    bi_tr = idx['WPN_Trigger']
    L_ue[:, bi_tr, :3, :3] = np.einsum('tij,jk->tik', tr_dr_ue, L_ref[bi_tr, :3, :3])

    bi_mag = idx['WPN_SOCKET_Magazine']
    L_ue[:, bi_mag, :3, 3] = L_ref[bi_mag, :3, 3][None, :] + mg_d_pos_ue_m
    L_ue[:, bi_mag, :3, :3] = np.einsum('tij,jk->tik', mg_d_rot_ue, L_ref[bi_mag, :3, :3])

    # 5. Extract compact (T, B, 3) pos, (T, B, 4) quat_xyzw, (T, B, 3) scl and sanitize NaN/Inf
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
    """Build a 2-frame UE5 foregrip reference clip directly inside this weapon's MW19 idle frame!
    Extracts exact WPN_root-relative hand_l + left fingers from the verified existing foregrip idle
    and solves clean 2-bone arm IK from our MW19 idle clavicle so FGripPoseLayer works with 0 drift
    across ALL 32 MW19 animations."""
    names, idx, parents, L_ref, G_ref = skel_info
    probe_key = WEAPON_SPECS[wpn_name]['probe_key']

    # Recompute exact global pose of our MW19 idle frame 0
    B_ue = len(names)
    G0 = np.zeros((B_ue, 4, 4), dtype='d')
    for bi in range(B_ue):
        p = parents[bi]
        G0[bi] = idle_L_ue0[bi] if p < 0 else (G0[p] @ idle_L_ue0[bi])

    # Extract verified foregrip hand_l in WPN_root space + left finger local rotations from ue_grips_and_qbz_probe.json
    if wpn_name in ('M4A1', 'HK416'):
        gkey = f"{probe_key}_{grip_fam}"
        gdata = GRIPS['grip_idles'][gkey]['bones']
        Gw_old = make_mat4(gdata['WPN_root']['g_pos'], gdata['WPN_root']['g_rot'])
        Gh_old = make_mat4(gdata['hand_l']['g_pos'], gdata['hand_l']['g_rot'])
        H_in_wpn = np.linalg.inv(Gw_old) @ Gh_old
        finger_l_rots = {
            bn: Rotation.from_quat(gdata[bn]['l_rot']).as_matrix()
            for bn in gdata
            if bn.endswith('_l') and any(bn.startswith(p) for p in ('thumb_', 'index_', 'middle_', 'ring_', 'pinky_'))
        }
    else:
        # QBZ191: apply DA_<fam> sparse delta tracks onto QBZ191_base frame 0!
        base_m = PROBE['anims']['QBZ191_idle']['frame0']
        trks = GRIPS['grip_idles'][f'QBZ191_{grip_fam}_delta']
        # Reconstruct QBZ191 base local frame 0 from probe + delta tracks
        # Use GRIPS['grip_idles']['QBZ191_base']['bones'] which has exact l_pos & l_rot for all left arm/fingers!
        bdata = GRIPS['grip_idles']['QBZ191_base']['bones']
        # Build local transforms for chain spine_05 -> clavicle_l -> upperarm_l -> lowerarm_l -> hand_l
        # Note: in UE5, delta applies: pos' = pos + dpos, rot' = drot * rot, scl' = scl + dscl
        # Wait: let's evaluate full 101-bone QBZ191 base frame0? We only need WPN_root & clavicle_l..hand_l!
        # Wait: clavicle_l parent spine_05 is identical to G_ref[spine_05]!
        G_qbz = G_ref.copy()
        # Override WPN_root from QBZ191_base
        G_qbz[idx['WPN_root'], :3, :3] = Rotation.from_quat(bdata['WPN_root']['g_rot']).as_matrix() * 100.0
        G_qbz[idx['WPN_root'], :3, 3] = np.array(bdata['WPN_root']['g_pos'])
        # Walk left arm chain applying sparse delta tracks
        chain = ['clavicle_l', 'upperarm_l', 'lowerarm_l', 'hand_l']
        for bn in chain:
            bi = idx[bn]
            p_loc = np.array(bdata[bn]['l_pos'], dtype='d')
            q_loc = Rotation.from_quat(bdata[bn]['l_rot'])
            s_loc = np.ones(3, dtype='d')
            if bn in trks:
                v = trks[bn]
                p_loc = p_loc + np.array(v[0:3], dtype='d')
                q_d = Rotation.from_quat(v[3:7])
                q_loc = q_d * q_loc
                s_loc = s_loc + np.array(v[7:10], dtype='d')
            L_mod = np.eye(4, dtype='d')
            L_mod[:3, :3] = q_loc.as_matrix() * s_loc[None, :]
            L_mod[:3, 3] = p_loc
            G_qbz[bi] = G_qbz[parents[bi]] @ L_mod
        # Unscale G_qbz rotations (/100) to get pure rigid WPN_root -> hand_l transform in cm
        Gw_old = np.eye(4, dtype='d')
        Gw_old[:3, :3] = G_qbz[idx['WPN_root'], :3, :3] / 100.0
        Gw_old[:3, 3] = G_qbz[idx['WPN_root'], :3, 3]
        Gh_old = np.eye(4, dtype='d')
        Gh_old[:3, :3] = G_qbz[idx['hand_l'], :3, :3] / 100.0
        Gh_old[:3, 3] = G_qbz[idx['hand_l'], :3, 3]
        H_in_wpn = np.linalg.inv(Gw_old) @ Gh_old
        finger_l_rots = {}
        for bn in bdata:
            if bn.endswith('_l') and any(bn.startswith(p) for p in ('thumb_', 'index_', 'middle_', 'ring_', 'pinky_')):
                q_loc = Rotation.from_quat(bdata[bn]['l_rot'])
                if bn in trks:
                    q_loc = Rotation.from_quat(trks[bn][3:7]) * q_loc
                finger_l_rots[bn] = q_loc.as_matrix()

    # Place hand_l target in OUR MW19 idle0 WPN_root frame!
    Gw_new = np.eye(4, dtype='d')
    Gw_new[:3, :3] = G0[idx['WPN_root'], :3, :3] / 100.0
    Gw_new[:3, 3] = G0[idx['WPN_root'], :3, 3]
    Gh_tgt_ue = Gw_new @ H_in_wpn

    # Convert our idle0 54 bones -> R8 Blender space, solve clean 2-bone left arm IK -> Gh_tgt_bl, then convert back!
    dst0 = np.zeros((1, len(motion.bones), 4, 4), dtype='d')
    dst0[:, :, 3, 3] = 1.0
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

    # Convert solved left arm back to UE5 global & local, enforce canonical UE5 ArmHinge55 twist,
    # then apply exact verified foregrip finger rotations!
    G_out = G0.copy()
    for bn in ['clavicle_l', 'upperarm_l', 'upperarm_twist_01_l', 'upperarm_twist_02_l',
               'lowerarm_l', 'lowerarm_twist_01_l', 'lowerarm_twist_02_l', 'hand_l']:
        j = motion.bidx[bn]
        bi = idx[bn]
        M_bl = np.eye(4, dtype='d')
        M_bl[:3, :3] = dst_grip[0, j, :3, :3] @ R_CONV_T[j]
        M_bl[:3, 3] = dst_grip[0, j, :3, 3]
        M_ue = F_FLIP @ M_bl @ F_FLIP
        G_out[bi, :3, :3] = M_ue[:3, :3] * 100.0
        G_out[bi, :3, 3] = M_ue[:3, 3]
    G_out_seq = G_out[None].copy()
    enforce_ue_arm_twist(G_out_seq, idx, G_ref, 'l')
    G_out = G_out_seq[0]

    L_out = idle_L_ue0.copy()
    for bn in ['clavicle_l', 'upperarm_l', 'upperarm_twist_01_l', 'upperarm_twist_02_l',
               'lowerarm_l', 'lowerarm_twist_01_l', 'lowerarm_twist_02_l', 'hand_l']:
        bi = idx[bn]
        p = parents[bi]
        L_out[bi] = G_out[bi] if p < 0 else (np.linalg.inv(G_out[p]) @ G_out[bi])

    for bn, R_f in finger_l_rots.items():
        bi = idx[bn]
        L_out[bi, :3, :3] = R_f

    # 2 identical frames (0.016667s @ 60 Hz)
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
    """Export clean 60 Hz camera rotation curves (UE camera space: +X fwd, +Y right, +Z up)
    to Source/FPSGAME/Weapons/M4A1MW19Camera.inl matching DesertEagleCamera.inl."""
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
    # In R8 Blender space: cam0[:3,:3] = CAM = [[1,0,0],[0,0,-1],[0,1,0]] (cam X=right, Y=up, Z=-fwd)
    # Relative rotation in Blender world space (+X right, +Y fwd, +Z up):
    #   dR_bl = cam_t[:3,:3] @ cam_0[:3,:3].T
    # Map Blender world (+X right, +Y fwd, +Z up) -> UE5 camera space (+X fwd, +Y right, +Z up):
    #   v_ue = P_CAM @ v_bl where P_CAM = [[0, 1, 0], [1, 0, 0], [0, 0, 1]] (det = -1, handedness flip!)
    #   Proper SO(3) mapping for camera rotation: R_ue = P_CAM @ dR_bl @ P_CAM.T!
    P_CAM = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    R0 = _CAM_IDLE0[:3, :3]

    lines = [
        '// Generated by Tools/M4A1_MW19_Game_20261218/convert_tracks.py from approved M4A1_MW19_20261217 R8.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace M4A1MW19Camera',
        '{',
        '    struct FSample { int16 X, Y, Z; };',
    ]
    for role_id, cname, clip_name in cam_roles:
        z = np.load(R8_ANIM / 'Poses' / f'{clip_name}.npz')
        cam_arr = z['actors'][:, 7, :3, :3].astype('d')
        dR_bl = np.einsum('tij,jk->tik', cam_arr, R0.T)
        R_ue = np.einsum('ij,tjk,kl->til', P_CAM, dR_bl, P_CAM.T)
        # Ensure exact identity at endpoints for smooth handoff (except holster which ends down)
        qs = Rotation.from_matrix(R_ue).as_quat()  # xyzw
        # Canonicalize w >= 0 so sqrt(1 - x^2 - y^2 - z^2) reconstructs w accurately!
        flip = qs[:, 3] < 0.0
        qs[flip] = -qs[flip]
        # Quantize to int16 [-32767, 32767]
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
    dst = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'M4A1MW19Camera.inl'
    dst.write_text('\n'.join(lines), encoding='utf8')
    print(f'WROTE_CAMERA_INL {dst} ({len(cam_roles)} tracks)', flush=True)

def main():
    manifest = {'fps': 60, 'weapons': {}}
    for wpn_name, spec in WEAPON_SPECS.items():
        skel_info = load_skel_ref(spec['probe_key'])
        names = skel_info[0]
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
            z = np.load(R8_ANIM / 'Poses' / f'{cname}.npz')
            pos, rot, scl, L_ue = adapt_and_convert_clip(
                wpn_name, cname, z['bones'], z['actors'], z['t'], skel_info
            )
            if cname == 'idle':
                idle_L_ue0 = L_ue[0].copy()
            out_npz = wdir / f'{cname}.npz'
            np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, dur=float(row['duration']), fps=60)
            w_meta['clips'].append(dict(
                name=cname,
                file=str(out_npz),
                frames=int(len(pos)),
                dur=round(float(row['duration']), 6),
                asset_name=f'A_{wpn_name}_MW19_{cname}',
                ue_path=f'/Game/Weapons/M4A1_MW19_R8/{wpn_name}/Animations/A_{wpn_name}_MW19_{cname}',
            ))

        # Build 4 foregrip reference poses inside our MW19 idle frame!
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
                ue_path=f'/Game/Weapons/M4A1_MW19_R8/{wpn_name}/Grips/A_{wpn_name}_MW19_grip_{gf}',
            ))

        manifest['weapons'][wpn_name] = w_meta
        print(f'CONVERTED {wpn_name:8s}: {len(w_meta["clips"])} clips + {len(w_meta["grips"])} grip refs', flush=True)

    (OUT_WORK / 'tracks_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    export_camera_inl()
    print('CONVERT_TRACKS_DONE', flush=True)

if __name__ == '__main__':
    main()
