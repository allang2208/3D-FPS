"""Convert approved PKM_MW19_GMod_20261220 R2 60 Hz action library into exact 250-bone UE 5.8
AnimSequence tracks for SK_PKM_Manny_Modular (SK_PKM_Manny_Skeleton):

1. All 19 non-reload MW19 R2 clips:
   draw_first, idle, ads_in, aim_idle, fire_ads, ads_out, fire, inspect, draw, holster,
   walk_loop, sprint_in, sprint_loop, sprint_out, super_sprint_in, super_sprint_loop,
   super_sprint_out, melee_miss_01, melee_hit_01
   - Drives the REAL UE PKM_CarryHandle bone around its true pivot (+1.906, +33.161, +9.388 cm)
     up to +68 deg upright and recomputes exact 0.0000 cm live right-hand carry-handle grasp lock!
   - Maps PKM_Charge, PKM_InnerCarrier, WPN_bolt, PKM_Trigger, WPN_Trigger, PKM_Cover, PKM_Tray,
     PKM_Latch cleanly around SK_PKM_Manny_Modular's true rest pose (L_wpn_rest).
2. 4 exact 2-frame foregrip reference poses (angled, vertical, canted, prism) inside MW19 idle[0]
   for runtime FGripPoseLayer support across all clips.
3. 2 Hybrid Spliced Reloads (reload, reload_empty):
   - START  [0.000..1.000s]: MW19 reload_fast start charging-handle pull+push (-13.5 cm), exact idle[0] seam.
   - ENTRY  [1.000..1.300s]: C2 quintic global-space crossfade + 2-Bone IK + UE arm twist into existing reload.
   - MIDDLE [1.300..6.750s tac / 5.850s emp]: 100% preserved existing A_PKM_reload / A_PKM_reload_empty body
     (cover open -> belt lift -> box out -> box insert -> belt seat -> cover close) rigidly framed for
     HipViewmodelLocation = ZeroVector so PKMSoftBeltDynamics, PKMOutgoingBeltDynamics, SetSections,
     and WeaponMagazineDrop work bit-exact with +1.000s source clock shift!
   - EXIT+END [6.750..8.450s tac / 5.850..7.550s emp]: C2 quintic crossfade into MW19 reload_fast
     end charging-handle pull+push (-11.8 cm), holding New_PKM_Box & New_PKM_Belt_* seated on the gun,
     settling cleanly to EXACT MW19 idle[0] (0.0000 cm seam)!
4. Source/FPSGAME/Weapons/PKMMW19Camera.inl (60 Hz camera rotation tracks for non-reload actions
   and the spliced START & END charging-handle segments of reload / reload_empty).
"""
from pathlib import Path
import json, math, sys
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
PKM_R2_TOOL = PRJ / 'Tools' / 'PKM_MW19_GMod_20261220'
PKM_R2_ANIM = PRJ / 'Work' / 'PKM_MW19_GMod_20261220' / 'Animation'
M4_R8_TOOL = PRJ / 'Tools' / 'M4A1_MW19_GMod_20261217'
OUT_WORK = PRJ / 'Work' / TOOL_DIR.name
TRACKS_OUT = OUT_WORK / 'Tracks'
TRACKS_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PKM_R2_TOOL))
import motion
import carry_handle_grasp
sys.path.append(str(M4_R8_TOOL))
import reload_toss

PROBE = json.loads((OUT_WORK / 'ue_pkm_probe.json').read_text(encoding='utf8'))
LIB = json.loads((PKM_R2_ANIM / 'Library.json').read_text(encoding='utf8'))

F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
R180Z = np.diag([-1.0, -1.0, 1.0, 1.0])
S_WPN = np.diag([-1.0, 1.0, 1.0])
R_CONV_T = reload_toss._R_CONV.swapaxes(-1, -2)  # (54, 3, 3)

# Hybrid reload constants (MUST match extract_audio.py & PKMMW19Assets.h!)
PRE_FRAMES = 60         # 1.000s MW19 start charging-handle pull+push
ENTRY_BLEND_F = 18      # 0.300s C2 crossfade: hybrid f60..f78 <-> exist f0..f18
TAC_EXIST_END_F = 345   # 5.750s exist (right after CoverClose @ 5.700s -> hybrid f405 = 6.750s)
EMP_EXIST_END_F = 291   # 4.850s exist (right after CoverClose @ 4.800s -> hybrid f351 = 5.850s)
EXIT_BLEND_F = 15       # 0.250s C2 crossfade: exist[END..END+15] <-> MW19 rf[280..295]
MW19_TAIL_START_F = 280 # 4.6667s in MW19 reload_fast (cover closed=0deg, before end pull @ f300=5.000s)
# Rigid UE mesh-space shift applied to existing reload PKM_Manny_Rig so it frames cleanly under
# HipViewmodelLocation = ZeroVector (replaces old M4ActionViewmodelLocation=[0,-10,-5] + smooth MW19 alignment)
EXIST_SHIFT_UE_CM = np.array([2.5, -14.5, -6.0], dtype='d')

# Real UE SK_PKM_Manny_Modular PKM_CarryHandle geometry (in Blender WPN_root cm)
UE_CH_PIV_BL = np.array([-1.9064, 33.1606, 9.3881], dtype='d')
UE_CH_UP_CTR_BL = np.array([-0.01, 25.35, 15.22], dtype='d')
UE_CH_ANGLE_SCALE = 68.0 / 50.0  # maps R2 0..50 deg -> UE 0..68 deg (wood grip centered at X=0, Z=15.22 cm!)
_R_M68 = Rotation.from_euler('y', -68.0, degrees=True).as_matrix()
H_REST_UE = np.eye(4, dtype='d')
H_REST_UE[:3, :3] = _R_M68
H_REST_UE[:3, 3] = UE_CH_PIV_BL + _R_M68 @ (UE_CH_UP_CTR_BL - UE_CH_PIV_BL)

CAM_ACTOR_IDX = motion.PART_IDX['Camera']
_Z_IDLE = np.load(PKM_R2_ANIM / 'Poses' / 'idle.npz')
_BODY_IDLE0 = _Z_IDLE['actors'][0, 0].astype('d')
_INV_BODY_IDLE0 = np.linalg.inv(_BODY_IDLE0)
_HL_IDLE_REL = (_INV_BODY_IDLE0 @ _Z_IDLE['bones'][0, motion.bidx['hand_l']].astype('d'))[:3, 3]
_HR_IDLE_REL = (_INV_BODY_IDLE0 @ _Z_IDLE['bones'][0, motion.bidx['hand_r']].astype('d'))[:3, 3]
_CAM_IDLE0 = _Z_IDLE['actors'][0, CAM_ACTOR_IDX].astype('d')

# Right-hand & left-hand bone chains in UE skeleton
ARM_BONES_L = [
    'clavicle_l', 'upperarm_l', 'upperarm_twist_01_l', 'upperarm_twist_02_l',
    'lowerarm_l', 'lowerarm_twist_01_l', 'lowerarm_twist_02_l', 'hand_l',
]
ARM_BONES_R = [
    'clavicle_r', 'upperarm_r', 'upperarm_twist_01_r', 'upperarm_twist_02_r',
    'lowerarm_r', 'lowerarm_twist_01_r', 'lowerarm_twist_02_r', 'hand_r',
]
FINGER_BONES_L = [
    f'{k}_metacarpal_l' for k in ('index', 'middle', 'ring', 'pinky')
] + [
    f'{k}_{s}_l' for k in ('thumb', 'index', 'middle', 'ring', 'pinky') for s in ('01', '02', '03')
]
FINGER_BONES_R = [
    f'{k}_metacarpal_r' for k in ('index', 'middle', 'ring', 'pinky')
] + [
    f'{k}_{s}_r' for k in ('thumb', 'index', 'middle', 'ring', 'pinky') for s in ('01', '02', '03')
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
    m = PROBE['meshes']['PKM']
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

    # Use PKM_idle[0] for all WPN_root descendants so every ammo box, belt, sight, trigger,
    # and carry handle sits at 0.000 mm exact rest seat!
    L_wpn_rest = L_ref.copy()
    idle_bones = PROBE['anims']['PKM_idle']['bones']
    wpn_desc = set()
    for i, n in enumerate(names):
        cur = parents[i]
        while cur >= 0:
            if names[cur] == 'WPN_root':
                wpn_desc.add(n)
                break
            cur = parents[cur]
    for bn in wpn_desc:
        if bn in idle_bones:
            bd_i = idle_bones[bn]
            L_wpn_rest[idx[bn]] = make_mat4(bd_i['l_pos'], bd_i['l_rot'], (1.0, 1.0, 1.0))
    return names, idx, parents, L_ref, G_ref, L_wpn_rest, wpn_desc

def fk_from_local(L_seq, parents):
    T, B = L_seq.shape[:2]
    G = np.zeros_like(L_seq)
    for bi in range(B):
        p = parents[bi]
        G[:, bi] = L_seq[:, bi] if p < 0 else (G[:, p] @ L_seq[:, bi])
    return G

def f32_to_local_mat4(arr_f32):
    T, B, _ = arr_f32.shape
    L = np.zeros((T, B, 4, 4), dtype='d')
    L[:, :, 3, 3] = 1.0
    q = arr_f32[:, :, 3:7].astype('d')
    q /= np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
    R = Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(T, B, 3, 3)
    s = arr_f32[:, :, 7:10].astype('d')
    L[:, :, :3, :3] = R * s[:, :, None, :]
    L[:, :, :3, 3] = arr_f32[:, :, 0:3].astype('d')
    return L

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

def relax_left_wrist_swivel_ue(G_ue, idx, w_hg, soft_deg=44.0, max_swivel_deg=22.0):
    """Temporally continuous, anatomically elbow-down left-wrist swivel relaxation.
    NEVER flips swivel sign (+/-) between frames (fixes single-frame 22 cm elbow teleports),
    anchors endpoints, and uses the exact same hemisphere on base idle and all 4 foregrip refs."""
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
            psi_arr[t] = 0.0
            prev_psi = 0.0
            continue
        vf0 = H - E; vf0_n = np.linalg.norm(vf0)
        if vf0_n < 1e-6:
            continue
        c0 = float(np.clip(np.dot(vf0 / vf0_n, vh), -1.0, 1.0))
        if c0 >= cos_tgt:
            psi_arr[t] = 0.0
            prev_psi = 0.0
            continue
        # Evaluate dense grid with small anatomical elbow-down preference (-Z in UE) and
        # temporal continuity penalty around prev_psi so the elbow never flips hemispheres!
        u0 = E - A
        R_arm = max(float(np.linalg.norm(u0)), 1.0)
        best_psi = 0.0
        best_score = -1e9
        for psi in grid:
            Ek = A + Rotation.from_rotvec(axis * psi).as_matrix() @ u0
            vf = H - Ek; vf_n = np.linalg.norm(vf)
            if vf_n < 1e-6:
                continue
            ck = min(cos_tgt, float(np.dot(vf / vf_n, vh)))
            # Prefer natural lower elbow (-Z in UE) and minimal unnecessary swing
            down_bonus = 0.06 * (E[2] - Ek[2]) / R_arm
            mag_pen = 0.015 * ((psi / max_rad) ** 2)
            cont_pen = 0.008 * (((psi - prev_psi) / max_rad) ** 2) if prev_psi is not None else 0.0
            score = ck + down_bonus - mag_pen - cont_pen
            if score > best_score:
                best_score = score
                best_psi = float(psi)
        psi_arr[t] = best_psi * w
        prev_psi = psi_arr[t]

    if T > 5:
        # C2 temporal smoothing while anchoring frame 0 and final frame identically to idle[0]!
        p0, p1 = psi_arr[0], psi_arr[-1]
        psi_arr = gaussian_filter1d(psi_arr, sigma=2.5, mode='nearest')
        env = smoothstep(0.0, 4.0, np.arange(T, dtype='d')) * (1.0 - smoothstep(T - 5.0, T - 1.0, np.arange(T, dtype='d')))
        psi_arr = psi_arr * env + (p0 * (1.0 - np.linspace(0.0, 1.0, T)) + p1 * np.linspace(0.0, 1.0, T)) * (1.0 - env)
        psi_arr[0] = p0; psi_arr[-1] = p1

    for t in range(T):
        if valid[t] and abs(psi_arr[t]) > 1e-5:
            A = G_ue[t, bu, :3, 3]
            G_ue[t, bl, :3, 3] = A + Rotation.from_rotvec(axes[t] * psi_arr[t]).as_matrix() @ u0s[t]

def polish_inspect_regrip_bl(dst, body):
    """Smooth and decelerate the left-hand return from the olive ammo box onto the handguard/foregrip
    across f252..f282 (0.50s = 30 frames instead of the raw 0.20s snap at f252..f266).
    Gives both bare handguard and all 4 foregrips (angled/vertical/canted/prism) a weighty,
    zero-snap landing arc with exact V9 bone lengths and zero elbow pop."""
    out = dst.copy()
    T = len(dst)
    f_start, f_src_end, f_dst_end = 252, 266, 282
    if T <= f_dst_end + 2:
        return out

    jh_l = motion.bidx['hand_l']
    inv_b = np.linalg.inv(body)
    # Extract original gun-local left-hand trajectory & local left-finger rotations across f252..f266
    n_src = f_src_end - f_start + 1  # 15 frames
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

    n_dst = f_dst_end - f_start + 1  # 31 frames (f252..f282 inclusive)
    u = np.linspace(0.0, 1.0, n_dst)
    # Cubic Hermite timing: s(0)=0, s'(0)=0.55 (matches release speed), s(1)=1, s'(1)=0.0 (zero-vel landing!)
    s = np.clip(-1.45 * (u ** 3) + 1.90 * (u ** 2) + 0.55 * u, 0.0, 1.0)
    tau = s * (n_src - 1)
    i0 = np.floor(tau).astype(int)
    i1 = np.minimum(i0 + 1, n_src - 1)
    frac = tau - i0

    # Interpolate gun-local left hand pose & transform into live body[f252..f282] world space
    p_rel_new = p_src[i0] * (1.0 - frac[:, None]) + p_src[i1] * frac[:, None]
    R_rel_new = motion.turn(R_src[i0], R_src[i1], frac)
    H_rel_new = np.zeros((n_dst, 4, 4), dtype='d'); H_rel_new[:, 3, 3] = 1.0
    H_rel_new[:, :3, :3] = R_rel_new; H_rel_new[:, :3, 3] = p_rel_new
    H_w_new = body[f_start:f_dst_end + 1] @ H_rel_new

    # Smooth elbow pole across f252..f282 so elbow glides cleanly without dipping/snapping
    jl_l = motion.bidx['lowerarm_l']
    el_src = dst[f_start:f_src_end + 1, jl_l, :3, 3]
    el_interp = el_src[i0] * (1.0 - frac[:, None]) + el_src[i1] * frac[:, None]
    # Blend smoothly into the natural post-landing elbow by f282
    w_post = quintic(u)
    el_target = el_interp * (1.0 - w_post[:, None]) + dst[f_start:f_dst_end + 1, jl_l, :3, 3] * w_post[:, None]
    out[f_start:f_dst_end + 1, jl_l, :3, 3] = el_target

    # Solve exact 2-bone left arm IK across f252..f282
    tgt_pos_full = out[:, jh_l, :3, 3].copy()
    tgt_rot_full = out[:, jh_l, :3, :3].copy()
    w_full = np.zeros(T, dtype='d')
    tgt_pos_full[f_start:f_dst_end + 1] = H_w_new[:, :3, 3]
    tgt_rot_full[f_start:f_dst_end + 1] = H_w_new[:, :3, :3]
    w_full[f_start:f_dst_end + 1] = 1.0
    out = solve_arm_ik_bl(out, 'l', tgt_pos_full, tgt_rot_full, weight=w_full)

    # Re-evaluate smooth interpolated left fingers via exact V9 FK from solved wrist!
    for bn in left_fingers:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        R_loc = motion.turn(f_loc_src[bn][i0], f_loc_src[bn][i1], frac)
        off_loc = motion.V9_PAR_LOCAL[bn][:3, 3]
        p_par = out[f_start:f_dst_end + 1, pj, :3, 3]
        R_par = out[f_start:f_dst_end + 1, pj, :3, :3]
        out[f_start:f_dst_end + 1, fj, :3, 3] = p_par + motion.mv(R_par, off_loc)
        out[f_start:f_dst_end + 1, fj, :3, :3] = R_par @ R_loc
    return out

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

def extract_r2_carry_handle_angle_deg(body_arr, ch_arr):
    """Extract signed +Y carry-handle hinge angle (degrees, 0..50+) from R2 actors."""
    rel = np.linalg.inv(body_arr) @ ch_arr
    rv = Rotation.from_matrix(rel[:, :3, :3]).as_rotvec()
    return np.degrees(rv[:, 1])

def convert_mw19_clip(clip_name, bones_r2, actors_r2, t_arr, skel_info):
    """Convert a PKM MW19 R2 clip (T,54,4,4) + (T,56,4,4) into exact 250-bone UE5 local matrices."""
    names, idx, parents, L_ref, G_ref, L_wpn_rest, _ = skel_info
    T = len(t_arr)
    B_ue = len(names)

    dst = bones_r2.astype('d').copy()
    body = actors_r2[:, motion.PART_IDX['WPN_root']].astype('d').copy()
    inv_body = np.linalg.inv(body)

    # 1. Re-lock right-hand carry-handle grasp onto the REAL UE PKM_CarryHandle bone (+68 deg upright)!
    phi_r2_deg = extract_r2_carry_handle_angle_deg(body, actors_r2[:, motion.PART_IDX['PKM_CarryHandle']].astype('d'))
    phi_ue_deg = np.clip(phi_r2_deg * UE_CH_ANGLE_SCALE, -10.0, 72.0)

    if clip_name in ('draw_first', 'draw', 'holster'):
        H_live_r2 = actors_r2[:, motion.PART_IDX['PKM_CarryHandle']].astype('d') @ carry_handle_grasp.H_REST
        # Real UE carry handle world transform in Blender cm
        M_ch_ue_local = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
        R_ch_bl = Rotation.from_rotvec(np.array([[0.0, 1.0, 0.0]]) * np.radians(phi_ue_deg)[:, None]).as_matrix()
        M_ch_ue_local[:, :3, :3] = R_ch_bl
        M_ch_ue_local[:, :3, 3] = UE_CH_PIV_BL[None, :] - np.einsum('tij,j->ti', R_ch_bl, UE_CH_PIV_BL)
        H_live_ue = (body @ M_ch_ue_local) @ H_REST_UE
        D_ch = H_live_ue @ np.linalg.inv(H_live_r2)

        if clip_name == 'draw_first':
            w_ch = 1.0 - quintic((t_arr - 0.58) / 0.26)
        elif clip_name == 'draw':
            w_ch = 1.0 - quintic((t_arr - 0.72) / 0.24)
        else:
            w_ch = quintic((t_arr - 0.22) / 0.18)

        jh_r = motion.bidx['hand_r']
        hr_mapped = D_ch @ dst[:, jh_r]
        dst = solve_arm_ik_bl(dst, 'r', hr_mapped[:, :3, 3], hr_mapped[:, :3, :3], weight=w_ch)
        if clip_name == 'holster':
            dst[0] = bones_r2[0].astype('d')

    if clip_name == 'inspect':
        dst = polish_inspect_regrip_bl(dst, body)

    # 2. Extract WPN_* child mechanical deltas in UE WPN_root local meters / rotations
    # Charging handle (PKM_Charge) + Inner Bolt Carrier (PKM_InnerCarrier) + WPN_bolt
    rel_chg = inv_body @ actors_r2[:, motion.PART_IDX['PKM_Charge']].astype('d')
    rel_ic = inv_body @ actors_r2[:, motion.PART_IDX['PKM_InnerCarrier']].astype('d')
    chg_dp_bl = rel_chg[:, :3, 3] - rel_chg[0, :3, 3]
    ic_dp_bl = rel_ic[:, :3, 3] - rel_ic[0, :3, 3]
    # Note: in fire / fire_ads, keep charging handle non-reciprocating if it's nearly still, and let inner carrier reciprocate
    chg_dp_ue_m = (chg_dp_bl @ S_WPN.T) / 100.0
    ic_dp_ue_m = (ic_dp_bl @ S_WPN.T) / 100.0

    # Trigger rotation
    rel_tr = inv_body @ actors_r2[:, motion.PART_IDX['PKM_Trigger']].astype('d')
    tr_dr_bl = np.einsum('tij,jk->tik', rel_tr[:, :3, :3], rel_tr[0, :3, :3].T)
    tr_dr_ue = np.einsum('ij,tjk,kl->til', S_WPN, tr_dr_bl, S_WPN)

    # Carry handle rotation around real UE hinge axis (0, -1, 0) in WPN_root
    ch_dr_ue = Rotation.from_rotvec(np.array([[0.0, -1.0, 0.0]]) * np.radians(phi_ue_deg)[:, None]).as_matrix()

    # Top cover, feed tray, latch (closed for non-reload clips, still mapped cleanly if perturbed)
    rel_cov = inv_body @ actors_r2[:, motion.PART_IDX['PKM_Cover']].astype('d')
    cov_dr_ue = np.einsum('ij,tjk,kl->til', S_WPN, np.einsum('tij,jk->tik', rel_cov[:, :3, :3], rel_cov[0, :3, :3].T), S_WPN)
    rel_tray = inv_body @ actors_r2[:, motion.PART_IDX['PKM_Tray']].astype('d')
    tray_dr_ue = np.einsum('ij,tjk,kl->til', S_WPN, np.einsum('tij,jk->tik', rel_tray[:, :3, :3], rel_tray[0, :3, :3].T), S_WPN)
    rel_lat = inv_body @ actors_r2[:, motion.PART_IDX['PKM_Latch']].astype('d')
    lat_dr_ue = np.einsum('ij,tjk,kl->til', S_WPN, np.einsum('tij,jk->tik', rel_lat[:, :3, :3], rel_lat[0, :3, :3].T), S_WPN)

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
    W_wpn_ue = np.einsum('ij,tjk,kl,lm->tim', F_FLIP, body, R180Z, F_FLIP)
    G_ue[:, bi_wpn, :3, :3] = W_wpn_ue[:, :3, :3] * 100.0
    G_ue[:, bi_wpn, :3, 3] = W_wpn_ue[:, :3, 3]

    # Left-wrist relaxation when holding handguard + exact UE arm twist distribution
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

    # 4. Invert parent chain into local transforms L_ue (preserving exact L_wpn_rest for all 195 other bones!)
    L_ue = np.broadcast_to(L_wpn_rest[None], (T, B_ue, 4, 4)).copy()
    anim_indices = [idx[bn] for bn in motion.bones] + [bi_wpn]
    for bi in anim_indices:
        p = parents[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    # 5. Apply mechanical WPN_root child local transforms
    bi_chg = idx['PKM_Charge']
    L_ue[:, bi_chg, :3, 3] = L_wpn_rest[bi_chg, :3, 3][None, :] + chg_dp_ue_m
    bi_ic = idx['PKM_InnerCarrier']
    L_ue[:, bi_ic, :3, 3] = L_wpn_rest[bi_ic, :3, 3][None, :] + ic_dp_ue_m
    bi_bolt = idx['WPN_bolt']
    L_ue[:, bi_bolt, :3, 3] = L_wpn_rest[bi_bolt, :3, 3][None, :] + ic_dp_ue_m

    for bn_t in ('PKM_Trigger', 'WPN_Trigger'):
        bi_t = idx[bn_t]
        L_ue[:, bi_t, :3, :3] = np.einsum('tij,jk->tik', tr_dr_ue, L_wpn_rest[bi_t, :3, :3])

    bi_ch = idx['PKM_CarryHandle']
    L_ue[:, bi_ch, :3, :3] = np.einsum('tij,jk->tik', ch_dr_ue, L_wpn_rest[bi_ch, :3, :3])

    for bn_m, dr_m in (('PKM_Cover', cov_dr_ue), ('PKM_Tray', tray_dr_ue), ('PKM_Latch', lat_dr_ue)):
        bi_m = idx[bn_m]
        L_ue[:, bi_m, :3, :3] = np.einsum('tij,jk->tik', dr_m, L_wpn_rest[bi_m, :3, :3])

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

def blend_ue_poses_exact(L_a, L_b, w_seq, skel_info):
    """C2 crossfade between two UE5 local pose sequences (N, 250, 4, 4) with zero bone stretch:
    - Smoothly blends WPN_root, torso, and both hands in global UE space
    - Re-solves exact 2-bone arm IK in Blender space (preserving exact V9 upperarm/lowerarm lengths!)
    - Enforces UE forearm/upperarm twist distribution
    - Smoothly SLERPs local finger rotations & all other local bones."""
    names, idx, parents, L_ref, G_ref, _, wpn_desc = skel_info
    N, B = L_a.shape[:2]
    w = np.clip(np.asarray(w_seq, dtype='d'), 0.0, 1.0)

    # 1. Start with clean local TRS interpolation for ALL 250 bones (covers torso, fingers, WPN_* children)
    L_out = np.zeros_like(L_a)
    L_out[:, :, 3, 3] = 1.0
    for bi in range(B):
        pa, qa, sa = mat4_to_trs(L_a[:, bi])
        pb, qb, sb = mat4_to_trs(L_b[:, bi])
        # Shortest-path quaternion hemisphere alignment
        dot = np.sum(qa * qb, axis=-1)
        qb = np.where(dot[:, None] < 0.0, -qb, qb)
        Ra = Rotation.from_quat(qa).as_matrix()
        Rb = Rotation.from_quat(qb).as_matrix()
        Rm = motion.turn(Ra, Rb, w)
        pm = pa * (1.0 - w[:, None]) + pb * w[:, None]
        sm = sa * (1.0 - w[:, None]) + sb * w[:, None]
        L_out[:, bi, :3, :3] = Rm * sm[:, None, :]
        L_out[:, bi, :3, 3] = pm

    # 2. Compute exact global poses for A, B, and base blended L_out
    Ga = fk_from_local(L_a, parents)
    Gb = fk_from_local(L_b, parents)
    Gm = fk_from_local(L_out, parents)

    def unit_R_seq(M):
        return M[:, :3, :3] / np.maximum(np.linalg.norm(M[:, :3, :3], axis=1, keepdims=True), 1e-12)

    # Blend WPN_root cleanly in global UE space (single smooth camera-space arc!)
    bi_wpn = idx['WPN_root']
    Rw_a = unit_R_seq(Ga[:, bi_wpn]); Rw_b = unit_R_seq(Gb[:, bi_wpn])
    Rw_m = motion.turn(Rw_a, Rw_b, w)
    pw_m = Ga[:, bi_wpn, :3, 3] * (1.0 - w[:, None]) + Gb[:, bi_wpn, :3, 3] * w[:, None]
    Gm[:, bi_wpn, :3, :3] = Rw_m * 100.0
    Gm[:, bi_wpn, :3, 3] = pw_m

    # Blend both hands & upperarm poles in global UE space, then solve exact 2-bone arm IK!
    for side in ('l', 'r'):
        jc = idx[f'clavicle_{side}']; ju = idx[f'upperarm_{side}']
        jl = idx[f'lowerarm_{side}']; jh = idx[f'hand_{side}']
        L_ua = float(np.linalg.norm(G_ref[jl, :3, 3] - G_ref[ju, :3, 3]))
        L_la = float(np.linalg.norm(G_ref[jh, :3, 3] - G_ref[jl, :3, 3]))

        # Target hand position & rotation blended smoothly in global space
        Rh_a = unit_R_seq(Ga[:, jh]); Rh_b = unit_R_seq(Gb[:, jh])
        Rh_m = motion.turn(Rh_a, Rh_b, w)
        ph_m = Ga[:, jh, :3, 3] * (1.0 - w[:, None]) + Gb[:, jh, :3, 3] * w[:, None]

        # Blended shoulder & elbow pole
        pu_m = Ga[:, ju, :3, 3] * (1.0 - w[:, None]) + Gb[:, ju, :3, 3] * w[:, None]
        pe_pole = Ga[:, jl, :3, 3] * (1.0 - w[:, None]) + Gb[:, jl, :3, 3] * w[:, None]
        pc_m = Ga[:, jc, :3, 3] * (1.0 - w[:, None]) + Gb[:, jc, :3, 3] * w[:, None]

        d_sw = motion.norm(ph_m - pu_m)
        overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
        u_eff = pu_m + motion.unit(ph_m - pu_m) * overflow[:, None]
        e_pos, w_eff = motion.solve_2bone_ik(u_eff, ph_m, pe_pole, L_ua, L_la)

        Rc_a = unit_R_seq(Ga[:, jc]); Rc_b = unit_R_seq(Gb[:, jc])
        Rc_m = motion.turn(Rc_a, Rc_b, w)
        Gm[:, jc, :3, 3] = pc_m
        Gm[:, jc, :3, :3] = Rc_m * 100.0
        Gm[:, ju, :3, 3] = u_eff
        Gm[:, jl, :3, 3] = e_pos
        Gm[:, jh, :3, 3] = w_eff
        Gm[:, jh, :3, :3] = Rh_m * 100.0

    enforce_ue_arm_twist(Gm, idx, G_ref, 'l')
    enforce_ue_arm_twist(Gm, idx, G_ref, 'r')

    # Write back local transforms for WPN_root + both arms (fingers already have clean blended local rotations!)
    re_solve = [bi_wpn] + [idx[bn] for bn in (ARM_BONES_L + ARM_BONES_R)]
    for bi in re_solve:
        p = parents[bi]
        L_out[:, bi] = Gm[:, bi] if p < 0 else (np.linalg.inv(Gm[:, p]) @ Gm[:, bi])
    return L_out

def build_hybrid_reload(variant, L_mw19_rf, exist_f32, skel_info):
    """Build hybrid spliced PKM reload:
      [0 .. 60)          : MW19 reload_fast start charging-handle pull+push (-13.5 cm)
      [60 .. 78)         : C2 quintic crossfade into existing reload body (exist f0..f18)
      [78 .. mid_end)    : 100% preserved existing reload body (shifted by EXIST_SHIFT_UE_CM)
      [mid_end .. +15)   : C2 quintic crossfade into MW19 reload_fast end segment (rf f280..f295)
      [+15 .. total)     : MW19 reload_fast end charging-handle pull+push (-11.8 cm) -> exact idle[0]
    """
    names, idx, parents, L_ref, G_ref, L_wpn_rest, wpn_desc = skel_info
    is_empty = (variant == 'reload_empty')
    exist_end_f = EMP_EXIST_END_F if is_empty else TAC_EXIST_END_F

    L_ex = f32_to_local_mat4(exist_f32)
    # Shift root PKM_Manny_Rig rigidly into HipViewmodelLocation=ZeroVector framing (0.0000 mm relative error!)
    bi_rig = idx['PKM_Manny_Rig']
    L_ex[:, bi_rig, :3, 3] += EXIST_SHIFT_UE_CM[None, :]

    # Collect all ammo-box / ammo-belt / outgoing-belt WPN_root child bone indices so START holds
    # exist[0] seated box/belt and END holds exist[exist_end_f] newly-seated New_PKM_Box/New_PKM_Belt!
    feed_bones = [
        idx[bn] for bn in wpn_desc
        if any(k in bn for k in ('Box', 'Belt', 'Outgoing', 'EmptyLink', 'ExitCover', 'SOCKET_Magazine'))
    ]

    # Segment 1: MW19 START [0 .. PRE_FRAMES)
    L_start = L_mw19_rf[:PRE_FRAMES].copy()
    for bi in feed_bones:
        L_start[:, bi] = L_ex[0, bi][None, :, :]

    # Segment 2: Entry C2 crossfade [PRE_FRAMES .. PRE_FRAMES + ENTRY_BLEND_F)
    #   blends MW19 rf[60..78] -> exist[0..18]
    L_mw_entry = L_mw19_rf[PRE_FRAMES:PRE_FRAMES + ENTRY_BLEND_F].copy()
    for bi in feed_bones:
        L_mw_entry[:, bi] = L_ex[0, bi][None, :, :]
    L_ex_entry = L_ex[0:ENTRY_BLEND_F].copy()
    w_entry = quintic(np.linspace(0.0, 1.0, ENTRY_BLEND_F, endpoint=False))
    L_entry = blend_ue_poses_exact(L_mw_entry, L_ex_entry, w_entry, skel_info)
    # Keep feed_bones exact from L_ex_entry (old box/belt seated cleanly!)
    for bi in feed_bones:
        L_entry[:, bi] = L_ex_entry[:, bi]

    # Segment 3: 100% preserved existing reload body [ENTRY_BLEND_F .. exist_end_f)
    L_mid = L_ex[ENTRY_BLEND_F:exist_end_f].copy()

    # Segment 4: Exit C2 crossfade [exist_end_f .. exist_end_f + EXIT_BLEND_F) -> MW19 rf[280 .. 295)
    L_ex_exit = L_ex[exist_end_f:exist_end_f + EXIT_BLEND_F].copy()
    L_mw_exit = L_mw19_rf[MW19_TAIL_START_F:MW19_TAIL_START_F + EXIT_BLEND_F].copy()
    for bi in feed_bones:
        L_mw_exit[:, bi] = L_ex[exist_end_f, bi][None, :, :]
    w_exit = quintic(np.linspace(0.0, 1.0, EXIT_BLEND_F, endpoint=False))
    L_exit = blend_ue_poses_exact(L_ex_exit, L_mw_exit, w_exit, skel_info)
    for bi in feed_bones:
        L_exit[:, bi] = L_ex[exist_end_f, bi][None, :, :]

    # Segment 5: MW19 END charging-handle pull+push [295 .. 383) settling to EXACT MW19 idle[0]
    L_end = L_mw19_rf[MW19_TAIL_START_F + EXIT_BLEND_F:].copy()
    for bi in feed_bones:
        L_end[:, bi] = L_ex[exist_end_f, bi][None, :, :]

    L_hybrid = np.concatenate([L_start, L_entry, L_mid, L_exit, L_end], axis=0)
    return L_hybrid

def build_foregrip_ref_clip(grip_fam, idle_L_ue0, skel_info):
    """Synthesize a 2-frame UE5 foregrip reference pose inside our MW19 idle0 frame for FGripPoseLayer."""
    names, idx, parents, L_ref, G_ref, _, _ = skel_info
    B_ue = len(names)
    G0 = fk_from_local(idle_L_ue0[None], parents)[0]

    gdata = PROBE['anims'][f'PKM_{grip_fam}']['bones']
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

def export_camera_inl(tac_frames, emp_frames):
    """Export 60 Hz PKM MW19 camera rotation curves to Source/FPSGAME/Weapons/PKMMW19Camera.inl.
    For hybrid Reload / ReloadEmpty, exports authentic MW19 camera impulse ONLY on the spliced
    START & END charging-handle segments and smoothly eases to Identity across the preserved
    existing middle reload body!"""
    P_CAM = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    R0 = _CAM_IDLE0[:3, :3]

    def cam_to_i16(cam_mats_bl, weight=None):
        dR_bl = np.einsum('tij,jk->tik', cam_mats_bl, R0.T)
        if weight is not None:
            rv = Rotation.from_matrix(dR_bl).as_rotvec() * weight[:, None]
            dR_bl = Rotation.from_rotvec(rv).as_matrix()
        R_ue = np.einsum('ij,tjk,kl->til', P_CAM, dR_bl, P_CAM.T)
        qs = Rotation.from_matrix(R_ue).as_quat()
        flip = qs[:, 3] < 0.0
        qs[flip] = -qs[flip]
        return np.clip(np.round(qs[:, :3] * 32767.0), -32767, 32767).astype(np.int32)

    z_rf = np.load(PKM_R2_ANIM / 'Poses' / 'reload_fast.npz')
    cam_rf = z_rf['actors'][:, CAM_ACTOR_IDX, :3, :3].astype('d')

    def build_hybrid_cam(exist_end_f, total_f):
        out = np.broadcast_to(R0[None], (total_f, 3, 3)).copy()
        w = np.zeros(total_f, dtype='d')
        # Start charging-handle segment [0 .. PRE_FRAMES + ENTRY_BLEND_F)
        n_st = PRE_FRAMES + ENTRY_BLEND_F
        out[:n_st] = cam_rf[:n_st]
        w[:PRE_FRAMES] = 1.0
        w[PRE_FRAMES:n_st] = 1.0 - quintic(np.linspace(0.0, 1.0, ENTRY_BLEND_F, endpoint=False))
        # End charging-handle segment [PRE_FRAMES + exist_end_f .. total_f)
        end_start = PRE_FRAMES + exist_end_f
        n_tail = total_f - end_start
        out[end_start:] = cam_rf[MW19_TAIL_START_F:MW19_TAIL_START_F + n_tail]
        w[end_start:end_start + EXIT_BLEND_F] = quintic(np.linspace(0.0, 1.0, EXIT_BLEND_F, endpoint=False))
        w[end_start + EXIT_BLEND_F:] = 1.0
        return cam_to_i16(out, w)

    cam_tracks = []
    for role_id, cname, src_clip in [
        (1, 'DrawFirst', 'draw_first'),
        (2, 'Draw', 'draw'),
        (3, 'Holster', 'holster'),
        (8, 'Inspect', 'inspect'),
        (11, 'MeleeMiss', 'melee'),
        (12, 'MeleeHit', 'melee'),
    ]:
        z = np.load(PKM_R2_ANIM / 'Poses' / f'{src_clip}.npz')
        cam_tracks.append((role_id, cname, cam_to_i16(z['actors'][:, CAM_ACTOR_IDX, :3, :3].astype('d'))))
    cam_tracks.append((4, 'Reload', build_hybrid_cam(TAC_EXIST_END_F, tac_frames)))
    cam_tracks.append((5, 'ReloadEmpty', build_hybrid_cam(EMP_EXIST_END_F, emp_frames)))
    cam_tracks.sort(key=lambda x: x[0])

    lines = [
        '// Generated by Tools/PKM_MW19_Game_20261220/convert_tracks.py from approved PKM_MW19_GMod_20261220 R2.',
        '#pragma once',
        '#include "CoreMinimal.h"',
        '',
        'namespace PKMMW19Camera',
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
    dst = PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'PKMMW19Camera.inl'
    dst.write_text('\n'.join(lines), encoding='utf8')
    print(f'WROTE_PKM_CAMERA_INL {dst} ({len(cam_tracks)} tracks)', flush=True)

def audit_seam_and_lengths(label, L_ue, G_idle0, skel_info):
    names, idx, parents, _, G_ref, _, _ = skel_info
    G = fk_from_local(L_ue, parents)
    # Max frame-to-frame WPN_root / hand_l / hand_r velocity check (catch any splice pop!)
    bi_w = idx['WPN_root']; bi_hl = idx['hand_l']; bi_hr = idx['hand_r']
    dw = float(np.max(np.linalg.norm(np.diff(G[:, bi_w, :3, 3], axis=0), axis=-1))) if len(G) > 1 else 0.0
    dl = float(np.max(np.linalg.norm(np.diff(G[:, bi_hl, :3, 3], axis=0), axis=-1))) if len(G) > 1 else 0.0
    dr = float(np.max(np.linalg.norm(np.diff(G[:, bi_hr, :3, 3], axis=0), axis=-1))) if len(G) > 1 else 0.0
    # Bone length preservation on upperarm & lowerarm both sides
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
    return dict(max_wpn_step_cm=round(dw, 3), max_hl_step_cm=round(dl, 3), max_hr_step_cm=round(dr, 3),
                max_arm_len_err_pct=round(max_len_err, 4), seam0_wpn_cm=round(seam0, 4), seam1_wpn_cm=round(seam1, 4))

def main():
    skel_info = load_skel_ref()
    names, idx, parents = skel_info[0], skel_info[1], skel_info[2]
    B_ue = len(names)

    # All 19 non-reload MW19 clips (melee maps to melee_miss_01 & melee_hit_01)
    non_reload_map = [
        ('draw_first', 'draw_first'),
        ('idle', 'idle'),
        ('ads_in', 'ads_in'),
        ('aim_idle', 'aim_idle'),
        ('fire_ads', 'fire_ads'),
        ('ads_out', 'ads_out'),
        ('fire', 'fire'),
        ('inspect', 'inspect'),
        ('draw', 'draw'),
        ('holster', 'holster'),
        ('walk_loop', 'walk_loop'),
        ('jog_loop', 'jog_loop'),
        ('jog_out', 'jog_out'),
        ('sprint_in', 'sprint_in'),
        ('sprint_loop', 'sprint_loop'),
        ('sprint_out', 'sprint_out'),
        ('super_sprint_in', 'super_sprint_in'),
        ('super_sprint_loop', 'super_sprint_loop'),
        ('super_sprint_out', 'super_sprint_out'),
        ('melee_miss_01', 'melee'),
        ('melee_hit_01', 'melee'),
    ]

    w_meta = {
        'skeleton': PROBE['meshes']['PKM']['skeleton'],
        'mesh': PROBE['meshes']['PKM']['mesh'],
        'bone_names': names,
        'clips': [],
        'grips': [],
        'audit': {},
    }

    idle_L_ue0 = None
    G_idle0 = None

    # Convert idle first so G_idle0 is ready for audit
    z_id = np.load(PKM_R2_ANIM / 'Poses' / 'idle.npz')
    L_idle = convert_mw19_clip('idle', z_id['bones'], z_id['actors'], z_id['t'], skel_info)
    idle_L_ue0 = L_idle[0].copy()
    G_idle0 = fk_from_local(idle_L_ue0[None], parents)[0]

    for out_name, src_name in non_reload_map:
        if out_name == 'idle':
            L_ue = L_idle
        else:
            z = np.load(PKM_R2_ANIM / 'Poses' / f'{src_name}.npz')
            L_ue = convert_mw19_clip(out_name, z['bones'], z['actors'], z['t'], skel_info)
        pos, rot, scl = pack_local_mat4(L_ue, out_name)
        dur = (len(pos) - 1) / 60.0
        out_npz = TRACKS_OUT / f'{out_name}.npz'
        np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, dur=float(dur), fps=60)
        aud = audit_seam_and_lengths(out_name, L_ue, G_idle0, skel_info)
        w_meta['audit'][out_name] = aud
        w_meta['clips'].append(dict(
            name=out_name,
            file=str(out_npz),
            frames=int(len(pos)),
            dur=round(float(dur), 6),
            asset_name=f'A_PKM_MW19_{out_name}',
            ue_path=f'/Game/Weapons/PKM_MW19_R2/Animations/A_PKM_MW19_{out_name}',
        ))
        print(f'CLIP {out_name:18s} frames={len(pos):3d} dur={dur:.3f}s max_step=({aud["max_wpn_step_cm"]:.2f},{aud["max_hl_step_cm"]:.2f},{aud["max_hr_step_cm"]:.2f})cm arm_err={aud["max_arm_len_err_pct"]:.3f}%', flush=True)

    # Convert MW19 reload_fast once for start & end charging-handle segments
    z_rf = np.load(PKM_R2_ANIM / 'Poses' / 'reload_fast.npz')
    L_mw19_rf = convert_mw19_clip('reload_fast', z_rf['bones'], z_rf['actors'], z_rf['t'], skel_info)

    # Load existing project reloads (60 Hz)
    exist_tac = np.fromfile(OUT_WORK / 'existing_reload_tac.f32', dtype='<f4').reshape(-1, B_ue, 10)
    exist_emp = np.fromfile(OUT_WORK / 'existing_reload_emp.f32', dtype='<f4').reshape(-1, B_ue, 10)

    hybrid_frames = {}
    for variant, ex_arr in [('reload', exist_tac), ('reload_empty', exist_emp)]:
        L_hyb = build_hybrid_reload(variant, L_mw19_rf, ex_arr, skel_info)
        pos, rot, scl = pack_local_mat4(L_hyb, variant)
        dur = (len(pos) - 1) / 60.0
        out_npz = TRACKS_OUT / f'{variant}.npz'
        np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, dur=float(dur), fps=60)
        aud = audit_seam_and_lengths(variant, L_hyb, G_idle0, skel_info)
        w_meta['audit'][variant] = aud
        hybrid_frames[variant] = int(len(pos))
        w_meta['clips'].append(dict(
            name=variant,
            file=str(out_npz),
            frames=int(len(pos)),
            dur=round(float(dur), 6),
            asset_name=f'A_PKM_MW19_{variant}',
            ue_path=f'/Game/Weapons/PKM_MW19_R2/Animations/A_PKM_MW19_{variant}',
        ))
        print(f'HYBRID {variant:16s} frames={len(pos):3d} dur={dur:.3f}s seam0={aud["seam0_wpn_cm"]:.4f}cm seam1={aud["seam1_wpn_cm"]:.4f}cm max_step=({aud["max_wpn_step_cm"]:.2f},{aud["max_hl_step_cm"]:.2f},{aud["max_hr_step_cm"]:.2f})cm arm_err={aud["max_arm_len_err_pct"]:.3f}%', flush=True)

    # 4 Foregrip reference poses inside MW19 idle[0]
    gdir = TRACKS_OUT / 'Grips'
    gdir.mkdir(parents=True, exist_ok=True)
    for gf in ('angled', 'vertical', 'canted', 'prism'):
        g_pos, g_rot, g_scl = build_foregrip_ref_clip(gf, idle_L_ue0, skel_info)
        out_npz = gdir / f'grip_{gf}.npz'
        np.savez_compressed(out_npz, pos=g_pos, rot=g_rot, scl=g_scl, dur=1.0 / 60.0, fps=60)
        w_meta['grips'].append(dict(
            family=gf,
            file=str(out_npz),
            frames=2,
            dur=round(1.0 / 60.0, 6),
            asset_name=f'A_PKM_MW19_grip_{gf}',
            ue_path=f'/Game/Weapons/PKM_MW19_R2/Grips/A_PKM_MW19_grip_{gf}',
        ))
        print(f'GRIP {gf:12s} -> {out_npz.name}', flush=True)

    manifest = {'fps': 60, 'weapon': w_meta}
    (OUT_WORK / 'tracks_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    export_camera_inl(hybrid_frames['reload'], hybrid_frames['reload_empty'])
    print(f'PKM_CONVERT_TRACKS_DONE clips={len(w_meta["clips"])} grips={len(w_meta["grips"])}', flush=True)

if __name__ == '__main__':
    main()
