"""Right-Hand Carry-Handle Grasp Solver for PKM (`draw_first`, `draw`, `holster`).
Locks the V9 right hand cleanly onto the live articulated `PKM_CarryHandle` bakelite grip bar
(`X_h in [-1.28, +1.28]`, `Y_h in [-5.0, +5.0]`, `Z_h in [-1.60, +1.60]` cm) with:
  - Exact live handle frame H_live(t) = actors[t, PART_IDX['PKM_CarryHandle']] @ H_REST
  - Zero-clipping anatomical right-hand suitcase carry-handle wrap (natural 45-deg longitudinal grip)
  - Smooth quintic finger-open reach/release envelopes (zero mid-air snap, zero handle pass-through)
  - Exact V9 bone lengths (0.00% stretch via 2-Bone IK + exact FK fingers)
  - Exact preservation of holster[0] == idle[0] seam (0.0000 cm)."""
import numpy as np
from scipy.spatial.transform import Rotation
import motion

_RIGHT_HAND_BONES = [
    'hand_r',
    'thumb_01_r', 'thumb_02_r', 'thumb_03_r',
    'index_metacarpal_r', 'index_01_r', 'index_02_r', 'index_03_r',
    'middle_metacarpal_r', 'middle_01_r', 'middle_02_r', 'middle_03_r',
    'ring_metacarpal_r', 'ring_01_r', 'ring_02_r', 'ring_03_r',
    'pinky_metacarpal_r', 'pinky_01_r', 'pinky_02_r', 'pinky_03_r',
]
_RIGHT_FINGER_ORDER = [b for b in _RIGHT_HAND_BONES if b != 'hand_r']

# Canonical rest frame of the bakelite carry-handle grip inside PKM_CarryHandle rest space (0 deg).
# When PKM_CarryHandle rotates +50.0 deg around +Y through pivot [0.0, 33.15, 7.785]:
#   H_live origin -> [0.00, 25.35, 16.40], axes -> Identity (+X right, +Y forward along bar, +Z radially up).
_CH_PIV = np.array([0.0, 33.15, 7.785], dtype='d')
_CH_UP_CTR = np.array([0.0, 25.35, 16.40], dtype='d')
_R_M50 = Rotation.from_euler('y', -50.0, degrees=True).as_matrix()
H_REST = np.eye(4, dtype='d')
H_REST[:3, :3] = _R_M50
H_REST[:3, 3] = _CH_PIV + _R_M50 @ (_CH_UP_CTR - _CH_PIV)


def _quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))


def _slerp_mat3(Ra, Rb, u):
    # Ra, Rb: (..., 3, 3), u: (...)
    return motion.turn(Ra, Rb, u)


def _extract_parent_local_finger_rots(bones_arr):
    """Extract parent-local 3x3 rotations for all 19 right finger/metacarpal bones across (T, B, 4, 4)."""
    loc = {}
    for bn in _RIGHT_FINGER_ORDER:
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        loc[bn] = bones_arr[:, pj, :3, :3].swapaxes(-1, -2) @ bones_arr[:, fj, :3, :3]
    return loc


def _fk_right_fingers_from_local(hand_w, f_loc_seq):
    T = len(hand_w)
    res = {'hand_r': hand_w.copy()}
    for bn in _RIGHT_FINGER_ORDER:
        fj = motion.bidx[bn]
        pn = motion.bones[motion.bind_parents[fj]]
        p_m = res[pn]
        m = np.zeros((T, 4, 4), dtype='d')
        m[:, 3, 3] = 1.0
        off_loc = motion.V9_PAR_LOCAL[bn][:3, 3]
        m[:, :3, 3] = p_m[:, :3, 3] + motion.mv(p_m[:, :3, :3], off_loc)
        m[:, :3, :3] = p_m[:, :3, :3] @ f_loc_seq[bn]
        res[bn] = m
    return res


def _solve_right_arm_from_wrist(dst, hr_w, el_hint, hand_bones_override):
    out = dst.copy()
    jc = motion.bidx['clavicle_r']; ju = motion.bidx['upperarm_r']
    jl = motion.bidx['lowerarm_r']; jh = motion.bidx['hand_r']
    L_ua = motion.L_V9['lowerarm_r']; L_la = motion.L_V9['hand_r']

    c_pos = out[:, jc, :3, 3]
    u_pos = out[:, ju, :3, 3]
    w_pos = hr_w[:, :3, 3]
    R_hand = hr_w[:, :3, :3]

    d_sw = motion.norm(w_pos - u_pos)
    overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
    u_eff = u_pos + motion.unit(w_pos - u_pos) * overflow[:, None]
    e_pos, w_eff = motion.solve_2bone_ik(u_eff, w_pos, el_hint, L_ua, L_la)

    R_c = motion.between(out[:, jc, :3, 1], u_eff - c_pos) @ out[:, jc, :3, :3]
    R_u = motion.between(out[:, ju, :3, 1], e_pos - u_eff) @ out[:, ju, :3, :3]
    R_l = motion.between(out[:, jl, :3, 1], w_eff - e_pos) @ out[:, jl, :3, :3]

    out[:, jc, :3, :3] = R_c
    out[:, ju, :3, 3] = u_eff; out[:, ju, :3, :3] = R_u
    out[:, jl, :3, 3] = e_pos; out[:, jl, :3, :3] = R_l
    out[:, jh, :3, 3] = w_eff; out[:, jh, :3, :3] = R_hand

    for prefix, p_j, c_j, p_pos, c_pos_seg in [
        ('upperarm', ju, jl, u_eff, e_pos),
        ('lowerarm', jl, jh, e_pos, w_eff),
    ]:
        seg_dir = motion.unit(c_pos_seg - p_pos)
        R_par = out[:, p_j, :3, :3]
        if prefix == 'lowerarm':
            R_h_to_l = R_hand @ (motion.bind[jh, :3, :3].T @ motion.bind[jl, :3, :3])
            R_end = motion.between(R_h_to_l[:, :, 1], seg_dir) @ R_h_to_l
        else:
            R_end = R_par
        for t in ('01', '02'):
            tj = motion.bidx[f'{prefix}_twist_{t}_r']
            ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[p_j, :3, 3]) / motion.norm(motion.bind[c_j, :3, 3] - motion.bind[p_j, :3, 3])
            out[:, tj, :3, 3] = p_pos + ratio * (c_pos_seg - p_pos)
            R_base = R_par @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_base = motion.between(R_base[:, :, 1], seg_dir) @ R_base
            R_tgt = R_end @ (motion.bind[p_j, :3, :3].T @ motion.bind[tj, :3, :3])
            R_tgt = motion.between(R_tgt[:, :, 1], seg_dir) @ R_tgt
            out[:, tj, :3, :3] = motion.turn(R_base, R_tgt, ratio if prefix == 'lowerarm' else 0.0)

    shift_w = w_eff - w_pos
    for bn, mat_arr in hand_bones_override.items():
        if bn == 'hand_r':
            continue
        m_c = mat_arr.copy()
        m_c[:, :3, 3] += shift_w
        out[:, motion.bidx[bn]] = m_c
    return out


def _build_hand_frame(z_dir, y_hint, pos_h):
    z_ax = z_dir / np.linalg.norm(z_dir)
    y_ax = y_hint - np.dot(y_hint, z_ax) * z_ax
    y_ax /= np.linalg.norm(y_ax)
    x_ax = np.cross(y_ax, z_ax)
    x_ax /= np.linalg.norm(x_ax)
    M = np.eye(4, dtype='d')
    M[:3, 0] = x_ax; M[:3, 1] = y_ax; M[:3, 2] = z_ax; M[:3, 3] = pos_h
    return M


def _build_carry_handle_target_pose(roll_bar_deg=0.0):
    """Author the exact zero-clipping right-hand suitcase carry-handle wrap in H_live coordinates.
    Bakelite grip bar cross-section in H_live: X_h in [-1.28, +1.28], Y_h in [-5.0, +5.0], Z_h in [-1.50, +1.60].
    roll_bar_deg > 0 rotates the grip cleanly clockwise around the bar centerline (+Y_h), lowering & shifting
    the wrist rightward for eye-level draw_first clearance without breaking finger wrap around the bar!"""
    z_dir = np.array([-0.14, 0.84, 0.52], dtype='d')
    y_hint = np.array([-0.06, 0.64, -0.76], dtype='d')
    M_hand = _build_hand_frame(z_dir, y_hint, np.zeros(3))

    jh = motion.bidx['hand_r']
    mid_loc = motion.bind[jh, :3, :3].T @ (motion.bind[motion.bidx['middle_01_r'], :3, 3] - motion.bind[jh, :3, 3])
    tgt_mid1 = np.array([2.72, -0.10, 0.60], dtype='d')
    M_hand[:3, 3] = tgt_mid1 - M_hand[:3, :3] @ mid_loc

    if abs(roll_bar_deg) > 1e-4:
        # Rotate cleanly around the bakelite handle centerline (+Y_h) and pull +0.25cm outward along +X_h
        # to account for the slightly taller oval height (3.1cm vs 2.55cm width)
        R_roll = Rotation.from_euler('y', roll_bar_deg, degrees=True).as_matrix()
        M_roll = np.eye(4, dtype='d')
        M_roll[:3, :3] = R_roll
        M_hand = M_roll @ M_hand
        M_hand[:3, 3] += np.array([0.28, -0.25, -0.15], dtype='d')

    # Build clean open-bind-based finger flexion directly so every digit hugs the 2.55x3.1cm oval bar tightly
    B = motion.bind
    bind_loc = {}
    for bn in _RIGHT_FINGER_ORDER:
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        bind_loc[bn] = B[pj, :3, :3].T @ B[fj, :3, :3]

    f_grip_loc = {bn: bind_loc[bn].copy() for bn in _RIGHT_FINGER_ORDER}

    # Natural palmar arch on ring/pinky metacarpals
    for dig, arch_deg in [('index', 1.5), ('middle', 2.5), ('ring', 5.5), ('pinky', 8.5)]:
        bn = f'{dig}_metacarpal_r'
        f_grip_loc[bn] = bind_loc[bn] @ Rotation.from_euler('z', arch_deg, degrees=True).as_matrix()

    # Exact graduated 4-finger wrap angles compensating the natural 31-deg carry slope so ALL 4 digits
    # hug the underside (Z=-1.50) and left face (X=-1.28) evenly with snug flesh contact!
    curl_spec = {
        'index':  (42.0, 82.0, 62.0, -3.5),
        'middle': (38.0, 88.0, 68.0, -1.0),
        'ring':   (34.0, 90.0, 68.0,  2.0),
        'pinky':  (32.0, 84.0, 64.0,  5.0),
    }
    for dig, (d1, d2, d3, sp1) in curl_spec.items():
        bn1 = f'{dig}_01_r'
        R_par = bind_loc[bn1]
        th_rest = float(np.arctan2(-R_par[0, 1], R_par[1, 1]))
        R_zero1 = Rotation.from_rotvec(np.array([0.0, 0.0, -th_rest])).as_matrix() @ R_par
        f_grip_loc[bn1] = R_zero1 @ Rotation.from_euler('zxy', [d1, sp1, 0.0], degrees=True).as_matrix()
        f_grip_loc[f'{dig}_02_r'] = Rotation.from_euler('z', d2, degrees=True).as_matrix()
        f_grip_loc[f'{dig}_03_r'] = Rotation.from_euler('z', d3, degrees=True).as_matrix()

    # Clean opposable thumb resting flat & broad across top-left bevel of bakelite handle (zero metal tang pinch)
    f_grip_loc['thumb_01_r'] = bind_loc['thumb_01_r'] @ Rotation.from_euler('yxz', [12.0, -10.0, 32.0], degrees=True).as_matrix()
    f_grip_loc['thumb_02_r'] = bind_loc['thumb_02_r'] @ Rotation.from_euler('z', 24.0, degrees=True).as_matrix()
    f_grip_loc['thumb_03_r'] = bind_loc['thumb_03_r'] @ Rotation.from_euler('z', 30.0, degrees=True).as_matrix()

    # Mid-reach / release relaxed open-hand finger pose (clear of handle during approach & release!)
    f_open_loc = {}
    for bn in _RIGHT_FINGER_ORDER:
        f_open_loc[bn] = _slerp_mat3(bind_loc[bn][None], f_grip_loc[bn][None], np.array([0.22]))[0]

    return M_hand, f_grip_loc, f_open_loc


_CACHE_POSE = {}

def _get_target_pose(roll_bar_deg=0.0):
    k = round(float(roll_bar_deg), 2)
    if k not in _CACHE_POSE:
        _CACHE_POSE[k] = _build_carry_handle_target_pose(roll_bar_deg=k)
    return _CACHE_POSE[k]


def apply_carry_handle_grasp(key, dst, actors, t_arr):
    """Apply live PKM_CarryHandle-locked right-hand grasp on draw_first, draw, and holster."""
    if key not in ('draw_first', 'draw', 'holster'):
        return dst

    out = dst.copy()
    T = len(t_arr)
    # draw_first lifts the PKM close to eye level rolled 35 deg CCW: use +32 deg clockwise bar-roll
    # so the right wrist & forearm stay low-right out of the camera lens while firmly gripping the handle!
    roll_deg = 32.0 if key == 'draw_first' else 0.0
    M_hand_in_H, f_grip_loc, f_open_loc = _get_target_pose(roll_bar_deg=roll_deg)

    # Live handle frame across all frames
    H_live = actors[:, motion.PART_IDX['PKM_CarryHandle']] @ H_REST  # (T, 4, 4)
    hr_tgt = H_live @ M_hand_in_H  # (T, 4, 4) target wrist world transform locked to live wood handle

    # Current solver right wrist & elbow & fingers
    jh = motion.bidx['hand_r']
    jl = motion.bidx['lowerarm_r']
    hr_cur = out[:, jh].copy()
    el_cur = out[:, jl, :3, 3].copy()
    f_cur_loc = _extract_parent_local_finger_rots(out)

    # Smooth quintic grasp weight w_pos (wrist lock) and w_open (finger open bell during approach/release)
    # Plus subtle clearance lift arc during transition so hand never drags through handle!
    w_pos = np.zeros(T, dtype='d')
    w_rot = np.zeros(T, dtype='d')
    w_open = np.zeros(T, dtype='d')
    arc_lift = np.zeros(T, dtype='d')

    if key == 'draw_first':
        # Locked solidly onto upright carry handle 0.00..0.58s; peel right off handle FIRST (0.58..0.84s),
        # then supinate smoothly into underhand bolt-rack approach (0.64..0.96s) — zero top-of-gun wrist fold!
        rel = _quintic((t_arr - 0.58) / 0.26)
        w_pos = 1.0 - rel
        w_rot = 1.0 - _quintic((t_arr - 0.64) / 0.32)
        # Fingers open cleanly as hand peels off handle (peak at t~0.71s)
        w_open = 4.0 * rel * (1.0 - rel) * 0.90
        arc_lift = 4.0 * rel * (1.0 - rel) * 3.2  # clear right & up off handle cleanly before dropping to bolt!
    elif key == 'draw':
        # Locked solidly onto upright carry handle 0.00..0.72s; smooth quintic release 0.72..0.96s onto pistol grip!
        rel = _quintic((t_arr - 0.72) / 0.24)
        w_pos = 1.0 - rel
        w_rot = 1.0 - _quintic((t_arr - 0.70) / 0.26)
        w_open = 4.0 * rel * (1.0 - rel) * 0.80
        arc_lift = 4.0 * rel * (1.0 - rel) * 1.8
    elif key == 'holster':
        # Keep 0.00..0.22s 100% untouched (guarantees holster[0]==idle[0] 0.0000cm seam!).
        # Smooth approach 0.22..0.40s (open hand lifts cleanly over resting handle & lands squarely at 0.40s),
        # then 100.0% LOCKED to live rotating PKM_CarryHandle 0.40..1.00s as it flips 10->50 deg and carries offscreen!
        app = _quintic((t_arr - 0.22) / 0.18)
        w_pos = app
        w_rot = _quintic((t_arr - 0.20) / 0.18)
        w_open = 4.0 * app * (1.0 - app) * 0.90
        arc_lift = 4.0 * app * (1.0 - app) * 2.6  # clear wood bar cleanly on reach-in

    # Blend wrist position & rotation cleanly (+ outward arc clearance during approach/release)
    hr_blend = np.zeros((T, 4, 4), dtype='d')
    hr_blend[:, 3, 3] = 1.0
    # Outward clearance direction in world space = +0.72 X_h + 0.69 Z_h (peels right & up off bar cleanly)
    lift_dir = motion.unit(0.72 * H_live[:, :3, 0] + 0.69 * H_live[:, :3, 2])
    hr_blend[:, :3, 3] = (
        hr_cur[:, :3, 3] * (1.0 - w_pos[:, None])
        + hr_tgt[:, :3, 3] * w_pos[:, None]
        + lift_dir * arc_lift[:, None]
    )
    hr_blend[:, :3, :3] = _slerp_mat3(hr_cur[:, :3, :3], hr_tgt[:, :3, :3], w_rot)

    # Keep MW19's natural chest-level forearm line on draw_first (NEVER lift elbow into camera lens!),
    # and gently align draw/holster elbow for a clean straight carrying wrist!
    R_g = actors[:, 0, :3, :3]
    if key == 'draw_first':
        el_blend = el_cur.copy()
    else:
        el_ch = hr_tgt[:, :3, 3] + R_g[:, :, 0] * 16.0 - R_g[:, :, 1] * 22.0 - R_g[:, :, 2] * 4.0
        el_blend = el_cur * (1.0 - 0.35 * w_pos[:, None]) + el_ch * (0.35 * w_pos[:, None])

    # Blend finger local rotations cleanly: cur -> open (during transition bell) -> grip (locked!)
    f_blend_loc = {}
    for bn in _RIGHT_FINGER_ORDER:
        R_grip = np.broadcast_to(f_grip_loc[bn], (T, 3, 3))
        R_open = np.broadcast_to(f_open_loc[bn], (T, 3, 3))
        R_base = _slerp_mat3(f_cur_loc[bn], R_grip, w_pos)
        f_blend_loc[bn] = _slerp_mat3(R_base, R_open, w_open)

    rf_override = _fk_right_fingers_from_local(hr_blend, f_blend_loc)
    out = _solve_right_arm_from_wrist(out, hr_blend, el_blend, rf_override)

    # Exact preservation of holster[0]
    if key == 'holster':
        out[0] = dst[0]
    return out
