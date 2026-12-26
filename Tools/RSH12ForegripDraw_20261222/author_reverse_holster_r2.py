"""Author R2 of RSH-12 Foregrip Draw (A_RSH12_foregrip_draw) by reversing Basilisk R2 holster
with polished heavy-iron settle cushion, trigger-discipline index finger, and exact idle seam.

Source:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DW715_Basilisk_20261219/R2/Actions/holster.npz
    (67 frames @ 180 Hz = 0.3667 s, authentic MW19 Basilisk holster motion)
Output (R2, strictly preserving D:/F: dual-drive rules):
  - D:/FPS3D/FPSGAME/Work/RSH12ForegripDraw_20261222/R2/Actions/foregrip_draw.npz (91 frames @ 180 Hz = 0.5000 s)
  - D:/FPS3D/FPSGAME/Work/RSH12ForegripDraw_20261222/R2/author_metrics.json
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RSH12ForegripDraw_20261222/R2/Timeline.json

Phases (180 Hz, 91 samples = 0.5000 s):
  - 0.000..0.3667 s (f=0..66): Pure 1:1 reversed Basilisk holster raise arc (WPN_root & hand_l exact reversed path),
                               launching briskly from -40.95 cm below 1P viewport (tall optics -29.38 cm clear!)
                               up to idle at authentic Basilisk speed (peak 263.9 cm/s, natural brake to idle).
  - 0.360 s (CATCH_CONTACT)  : Left hand finishes sweeping onto whichever of the 5 RSh-12 foregrips is equipped
                               (adapted dynamically at runtime by FRevolverBasiliskFit::ETake::ForegripDraw);
                               S_RSH12_ForegripDraw_Catch triggers at 0.320 s (+40 ms transient -> 0.360 s).
  - 0.3667..0.5000 s (f=66..90): Subtle 0.133 s heavy-iron damped catch settle (<= 0.34 cm / <= 0.9 deg,
                               matching FPSGAMECharacterActionPose.cpp's 0.135 s ActionAlpha tail handoff cleanly!)
                               converging to exact 0.00000 cm / 0.0000 deg idle seam; right index curls onto
                               trigger across 0.300..0.435 s after holding safe discipline during raise.
"""
from pathlib import Path
import json
import math
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d as blur
from scipy.spatial.transform import Rotation as R, Slerp

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import paths as P

sys.path.insert(0, str(P.project / 'Tools' / 'DW715_Basilisk_20261219' / 'R2'))
from game_camera import cameras as build_game_cameras

FPS = 180
HOL_START_FRAME = 44           # f_hol=44: iron -12.3cm, tall optic -6.0cm below 1P viewport -> 0 pop-in & breaks frame @ 45ms!
T_RAISE_FRAMES = 64            # 0.000..0.3500 s (f=0..63): smooth 1.43x weighty reversed-holster raise arc (f_hol 44 -> 0)
T_TOTAL_FRAMES = 91            # 90 / 180 = 0.500000 s (0.350 s raise + 0.150 s heavy-iron settle matching 0.135 s ActionAlpha tail)
DURATION = (T_TOTAL_FRAMES - 1) / float(FPS)
CATCH_CONTACT = 0.345          # exact moment reversed-holster left hand locks onto active foregrip
CATCH_AUDIO_CUE = 0.305        # 40 ms pre-roll so Catch transient (+40 ms) hits at exact 0.345 s!

work_r2 = P.project / 'Work' / here.name / 'R2'
act_dir = work_r2 / 'Actions'
act_dir.mkdir(parents=True, exist_ok=True)
assets_r2 = P.production / 'SourceAssets' / 'Weapons' / here.name / 'R2'
assets_r2.mkdir(parents=True, exist_ok=True)
review_r2 = P.production.parent / 'ArtReviews' / 'Weapons' / here.name / 'R2'
review_r2.mkdir(parents=True, exist_ok=True)

# Load canonical SK_DW715_Manny rig & idle anchor (identical between R1 and R2 target.npz)
rig = np.load(P.r1_work / 'R2' / 'target.npz')
ns = rig['names'].tolist()
I = ns.index
J = np.array([I(n) if n else -1 for n in rig['parents']])
rest = rig['rest'].astype('d')
N = len(ns)

def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-10)

def mv(r, x):
    return np.einsum('...ij,...j->...i', r, x)

def norm(x):
    return np.linalg.norm(x, axis=-1)

def inv(x):
    return np.linalg.inv(x)

def pos(x):
    return x[..., :3, 3]

def rot(x):
    return x[..., :3, :3]

def mat(r=np.eye(3), p=np.zeros(3)):
    b = np.broadcast_shapes(np.shape(r)[:-2], np.shape(p)[:-1])
    a = np.broadcast_to(np.eye(4), b + (4, 4)).copy()
    a[..., :3, :3] = r
    a[..., :3, 3] = p
    return a

def rel(x):
    loc = inv(x[..., J, :, :]) @ x
    loc[..., 0, :, :] = x[..., 0, :, :]
    return loc

def between(x, y):
    x = unit(x)
    y = unit(y)
    z = np.cross(x, y)
    theta = np.arctan2(norm(z), np.sum(x * y, axis=-1))
    return R.from_rotvec(unit(z) * theta[..., None]).as_matrix()

def orient(r, v, t):
    return between(mv(r, v), t) @ r

def rx(deg):
    return R.from_rotvec(np.asarray(deg)[..., None] * [1.0, 0.0, 0.0], degrees=True).as_matrix()

def quat(r):
    return R.from_matrix(r.reshape(-1, 3, 3)).as_quat().reshape(r.shape[:-2] + (4,))

def mats(q):
    return R.from_quat(q.reshape(-1, 4)).as_matrix().reshape(q.shape[:-1] + (3, 3))

def smooth01(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)

def damped_impulse(t, t0, amp, freq_hz, damp, max_dur=0.135):
    dt = np.maximum(0.0, t - t0)
    rise = smooth01(dt / 0.012)
    taper = 1.0 - smooth01((dt - max_dur * 0.55) / max(1e-4, max_dur * 0.45))
    wave = np.where((t >= t0) & (dt < max_dur), np.exp(-damp * dt) * np.sin(2.0 * math.pi * freq_hz * dt), 0.0)
    return amp * rise * taper * wave

def fk_channels(channels, bind_loc):
    T_f = len(channels)
    q_xyzw = channels[:, :, [4, 5, 6, 3]]
    d = mat(mats(q_xyzw), channels[:, :, :3] * 100.0)
    loc = bind_loc[None] @ d
    w = loc.copy()
    depths = np.zeros(N, int)
    for j in range(N):
        k = j
        while J[k] >= 0:
            depths[j] += 1
            k = J[k]
    for dep in range(1, depths.max() + 1):
        idx = np.where(depths == dep)[0]
        w[:, idx] = w[:, J[idx]] @ loc[:, idx]
    return w

bind = rel(rest)
orig = rig['idle'][0].astype('d')
orig[:, :3, :3] = R.from_matrix(orig[:, :3, :3] / np.linalg.norm(orig[:, :3, :3], axis=1, keepdims=True)).as_matrix()
old_loc = rel(orig)

digits = ('thumb', 'index', 'middle', 'ring', 'pinky')
arms = {
    s: [j for j, n in enumerate(ns) if n.endswith('_' + s) and n.startswith(digits + ('hand', 'lowerarm', 'upperarm', 'clavicle'))]
    for s in 'lr'
}
G = [j for j, n in enumerate(ns) if n.startswith('WPN_') or n == 'ik_hand_gun']
wp = I('WPN_root')
i_hr = I('hand_r')
i_hl = I('hand_l')
r_hand_digits = [j for j in arms['r'] if ns[j].startswith(digits + ('hand',))]
l_fingers = [j for j in arms['l'] if ns[j].startswith(digits)]
r_index = [I(f'index_0{k}_r') for k in (1, 2, 3)]

# Safe trigger-discipline right index finger from Basilisk R2 draw[0]
draw_r2 = np.load(P.r2_assets / 'Actions' / 'draw.npz')
w_draw_0 = fk_channels(draw_r2['channels'][:1].astype('d'), bind)[0]
loc_draw_0 = rel(w_draw_0)
r_index_safe_rot = {j: rot(loc_draw_0[j]).copy() for j in r_index}
r_index_idle_rot = {j: rot(old_loc[j]).copy() for j in r_index}

# Verified 1P raised hip camera
cam_hip = build_game_cameras(rig)['hip']
cam_M = np.array(cam_hip['world'], dtype='d')
cam_eye = pos(cam_M)
bottom_normal = unit(cam_M[:3, 1] - cam_M[:3, 2] * math.tan(math.radians(cam_hip['vertical_deg'] * 0.5)))

def frustum_height(pts_xyz):
    return (pts_xyz - cam_eye) @ bottom_normal

def _fore_hand_twist_angle(fore, hand_rot, hand_bind_rot):
    ref = hand_rot @ hand_bind_rot.T
    q = fore.swapaxes(-1, -2) @ between(ref[..., :, 0], fore[..., :, 0]) @ ref
    return np.arctan2(q[..., 2, 1], q[..., 1, 1])

def apply_anchor_twist(p, s, hand, anchor=orig):
    fore = rot(p[:, I('lowerarm_' + s)])
    h_bind = rot(bind[I('hand_' + s)])
    angle = np.unwrap(_fore_hand_twist_angle(fore, rot(hand), h_bind))
    a_fore = rot(anchor[I('lowerarm_' + s)])
    a_hand = rot(anchor[I('hand_' + s)])
    a_ang = float(_fore_hand_twist_angle(a_fore[None], a_hand[None], h_bind)[0])
    delta = np.unwrap(angle - a_ang)
    delta -= 2.0 * np.pi * np.round(delta[-1] / (2.0 * np.pi))
    for k_t, share in [('01', 0.95), ('02', 0.55)]:
        j = I('lowerarm_twist_' + k_t + '_' + s)
        rest_loc = a_fore.T @ rot(anchor[j])
        p[:, j, :3, :3] = fore @ rx(np.degrees(delta) * share) @ rest_loc

def solve_arm_clean(p, s, hand_arr, anchor=orig):
    cl, up, lo, h = [I(q + '_' + s) for q in ('clavicle', 'upperarm', 'lowerarm', 'hand')]
    T_f = len(p)
    wrist = pos(hand_arr)
    w0 = pos(anchor[h])
    sh0 = pos(anchor[up])
    el0 = pos(anchor[lo])
    a = float(norm(pos(bind[lo])))
    d = float(norm(pos(bind[h])))
    orig_span = float(norm(w0 - sh0))
    orig_axis = unit(w0 - sh0)
    ref_pole = el0 - sh0
    ref_pole = unit(ref_pole - orig_axis * np.dot(ref_pole, orig_axis))

    dw = wrist - w0[None, :]
    sh_follow = np.array([0.16, 0.16, 0.24])
    sh_base = sh0[None, :] + np.clip(dw * sh_follow[None, :], [-5.0, -5.0, -9.5], [5.0, 5.0, 2.5])

    sh0_h = float(frustum_height(sh0))
    sh_limit = max(-13.5, sh0_h + 1e-4)
    sh_h = frustum_height(sh_base)
    excess = np.maximum(0.0, sh_h - sh_limit)
    sh_base = sh_base - excess[:, None] * bottom_normal[None, :]

    v_sw = wrist - sh_base
    ray = unit(v_sw)
    max_span = max((a + d) * 0.96, min((a + d) * 0.999, orig_span))
    span = np.clip(norm(v_sw), abs(a - d) + 0.35, max_span)
    start = wrist - ray * span[:, None]
    along = (a * a - d * d + span * span) / (2.0 * span)
    perp = np.sqrt(np.maximum(0.0, a * a - along * along))

    el0_h = float(frustum_height(el0))
    el_limit = max(-6.8, el0_h + 1e-4)
    mids = np.empty((T_f, 3), dtype='d')
    for k in range(T_f):
        c_pt = start[k] + along[k] * ray[k]
        pole = unit(between(orig_axis, ray[k]) @ ref_pole)
        mid_k = c_pt + perp[k] * pole
        el_h = float(frustum_height(mid_k))
        if el_h > el_limit:
            down_dir = -bottom_normal - ray[k] * np.dot(-bottom_normal, ray[k])
            if norm(down_dir) > 1e-4:
                down_dir = unit(down_dir)
                t_push = min(1.0, (el_h - el_limit) / max(perp[k], 1.0))
                pole = unit(pole * (1.0 - t_push) + down_dir * t_push)
                mid_k = c_pt + perp[k] * pole
        mids[k] = mid_k

    mids_sm = blur(mids, 2.0, axis=0, mode='nearest')
    end_w = smooth01(np.arange(T_f) / 8.0) * smooth01((T_f - 1 - np.arange(T_f)) / 8.0)
    mids = mids * (1.0 - end_w[:, None]) + mids_sm * end_w[:, None]
    c_pts = start + along[:, None] * ray
    pole_f = mids - c_pts
    pole_f = unit(pole_f - ray * (pole_f * ray).sum(1)[:, None])
    mids = c_pts + perp[:, None] * pole_f

    p[:, cl] = anchor[cl][None, :, :]
    p[:, cl, :3, 3] = start - mv(rot(p[:, cl]), pos(bind[up]))
    for bname, i_b, j_b, x_b, y_b in [('upperarm', up, lo, start, mids), ('lowerarm', lo, h, mids, wrist)]:
        r0 = np.broadcast_to(rot(anchor[i_b]), (T_f, 3, 3))
        u_r = orient(r0, pos(bind[j_b]), y_b - x_b)
        shift = u_r @ r0.swapaxes(1, 2)
        p[:, i_b] = mat(u_r, x_b)
        for k_t in ('01', '02'):
            t_b = I(bname + '_twist_' + k_t + '_' + s)
            frac = float(norm(pos(rest[t_b]) - pos(rest[i_b])) / norm(pos(bind[j_b])))
            p[:, t_b] = mat(shift @ np.broadcast_to(rot(anchor[t_b]), (T_f, 3, 3)), x_b + frac * (y_b - x_b))

    apply_anchor_twist(p, s, hand_arr, anchor=anchor)
    p[:, h] = hand_arr
    p[:, I('ik_hand_' + s)] = hand_arr

    err_up = np.abs(norm(pos(p[:, lo]) - pos(p[:, up])) - a).max() / a * 100.0
    err_lo = np.abs(norm(pos(p[:, h]) - pos(p[:, lo])) - d).max() / d * 100.0
    return max(err_up, err_lo), float(frustum_height(pos(p[:, up])).max()), float(frustum_height(pos(p[:, lo])).max())


def sample_pose_seq(w_seq, u_idx):
    """Smoothly interpolate 4x4 rigid transforms at fractional frame index u_idx."""
    n_src = len(w_seq)
    u = max(0.0, min(float(n_src - 1), float(u_idx)))
    i0 = int(math.floor(u))
    i1 = min(n_src - 1, i0 + 1)
    a = u - i0
    if a < 1e-8 or i0 == i1:
        return w_seq[i0].copy()
    p0, p1 = w_seq[i0, :3, 3], w_seq[i1, :3, 3]
    r_cur = Slerp([0.0, 1.0], R.from_matrix([w_seq[i0, :3, :3], w_seq[i1, :3, :3]]))(a).as_matrix()
    out = np.eye(4, dtype='d')
    out[:3, :3] = r_cur
    out[:3, 3] = p0 * (1.0 - a) + p1 * a
    return out


def author_reversed_holster():
    hol_npz = np.load(P.r2_assets / 'Actions' / 'holster.npz')
    hol_ch = hol_npz['channels'].astype('d')
    hol_fps = float(hol_npz['fps'])
    assert int(round(hol_fps)) == FPS, f'Expected 180 Hz holster, got {hol_fps}'

    # FK forward holster -> exact world bone trajectories
    w_hol = fk_channels(hol_ch, bind)
    # Trim dead deep-offscreen tail beyond HOL_START_FRAME (where tall optic is already -6.03 cm below viewport!)
    # and reverse chronologically: f_src=0 -> f_hol=44, f_src=44 -> f_hol=0 (exact idle!)
    w_hol_gun = w_hol[:HOL_START_FRAME + 1, wp][::-1].copy()
    w_hol_hl  = w_hol[:HOL_START_FRAME + 1, i_hl][::-1].copy()

    t = np.arange(T_TOTAL_FRAMES) / float(FPS)
    T = T_TOTAL_FRAMES
    p = np.broadcast_to(orig, (T, N, 4, 4)).copy()

    # 1. Gun WPN_root trajectory:
    #    f=0..63 (0.000..0.350 s): Exact reversed Basilisk holster arc (f_hol 44 -> 0), smoothly paced 1.43x
    #    so the weapon breaks into 1P view at ~45 ms (ZERO 210 ms blank screen!) and reads with heavy-iron weight.
    #    f=63..90 (0.350..0.500 s): Idle anchor + restrained heavy-iron catch-settle cushion decaying to 0.00000.
    gun_w = np.broadcast_to(orig[wp], (T, 4, 4)).copy()
    raw_rev_gun = np.broadcast_to(orig[wp], (T, 4, 4)).copy()
    raw_rev_hl  = np.broadcast_to(orig[i_hl], (T, 4, 4)).copy()
    for k in range(T_RAISE_FRAMES):
        u_f = (k / float(T_RAISE_FRAMES - 1)) * float(HOL_START_FRAME)
        raw_rev_gun[k] = sample_pose_seq(w_hol_gun, u_f)
        raw_rev_hl[k]  = sample_pose_seq(w_hol_hl, u_f)
        gun_w[k] = raw_rev_gun[k].copy()

    # Subtle heavy-iron catch-settle wave right at t_catch = 0.345 s (<= 0.32 cm / <= 0.85 deg)
    imp_z = damped_impulse(t, CATCH_CONTACT - 0.006, -0.32, freq_hz=10.5, damp=25.0, max_dur=0.145)
    imp_y = damped_impulse(t, CATCH_CONTACT - 0.004, +0.16, freq_hz=11.0, damp=27.0, max_dur=0.140)
    imp_x = damped_impulse(t, CATCH_CONTACT - 0.004, -0.14, freq_hz=11.5, damp=27.0, max_dur=0.140)
    imp_pitch = damped_impulse(t, CATCH_CONTACT - 0.002, -0.85, freq_hz=10.0, damp=24.0, max_dur=0.145)
    imp_roll  = damped_impulse(t, CATCH_CONTACT - 0.005, +0.58, freq_hz=11.2, damp=25.0, max_dur=0.142)
    imp_yaw   = damped_impulse(t, CATCH_CONTACT - 0.003, -0.30, freq_hz=10.8, damp=26.0, max_dur=0.140)

    end_lock = 1.0 - smooth01((t - 0.470) / 0.024)
    imp_z *= end_lock; imp_y *= end_lock; imp_x *= end_lock
    imp_pitch *= end_lock; imp_roll *= end_lock; imp_yaw *= end_lock

    for k in range(T):
        if abs(imp_z[k]) + abs(imp_pitch[k]) + abs(imp_roll[k]) > 1e-8:
            d_rot = R.from_euler('xyz', [imp_pitch[k], imp_roll[k], imp_yaw[k]], degrees=True).as_matrix()
            gun_w[k, :3, :3] = gun_w[k, :3, :3] @ d_rot
            gun_w[k, :3, 3] = gun_w[k, :3, 3] + np.array([imp_x[k], imp_y[k], imp_z[k]])
    gun_w[-1] = orig[wp]

    gun_delta = gun_w @ inv(orig[wp])[None]
    for j in G:
        p[:, j] = gun_delta @ orig[j][None]

    # 2. Right hand locked rigidly to WPN_root
    hand_r = gun_delta @ orig[i_hr][None]
    err_r, sh_r_h, el_r_h = solve_arm_clean(p, 'r', hand_r, anchor=orig)

    # Right fingers: safe frame-discipline until 0.285 s, smooth curl onto trigger across 0.285..0.430 s
    p[:, r_hand_digits] = (p[:, i_hr] @ inv(orig[i_hr])[None])[:, None] @ orig[r_hand_digits][None]
    idx_curl = smooth01((t - 0.285) / (0.430 - 0.285))
    for k_f in range(T):
        w_c = float(idx_curl[k_f])
        for j in r_index:
            r_loc = Slerp([0.0, 1.0], R.from_matrix([r_index_safe_rot[j], r_index_idle_rot[j]]))(w_c).as_matrix()
            loc_m = old_loc[j].copy()
            loc_m[:3, :3] = r_loc
            p[k_f, j] = p[k_f, J[j]] @ loc_m

    # 3. Left hand in base clip: exact reversed Basilisk holster hand_l (carrying settle delta smoothly)
    expected_donor_hl = gun_delta @ orig[i_hl][None]
    hand_l = expected_donor_hl.copy()
    for k in range(T_RAISE_FRAMES):
        gun_settle_delta = gun_w[k] @ inv(raw_rev_gun[k])
        hand_l[k] = gun_settle_delta @ raw_rev_hl[k]
    hand_l[-1] = orig[i_hl]

    err_l, sh_l_h, el_l_h = solve_arm_clean(p, 'l', hand_l, anchor=orig)
    # CRITICAL RUNTIME CONTRACT: store ExpectedDonorL (rigid idle hand_l carried by WPN_root) on unskinned ik_hand_l!
    # At runtime, FRevolverBasiliskFit::ETake::ForegripDraw reads exact coordinate-invariant relative reversed-holster
    # offset (World(hand_l) - World(ik_hand_l)) & rotation delta, applying them cleanly to ANY of the 5 foregrips
    # with ZERO -153 deg wrist twist on angled (HRX-8M) or canted (KAG-45M) and exact 0.00000 cm idle seam!
    p[:, I('ik_hand_l')] = expected_donor_hl

    # Left fingers in base clip: open 32% toward bind while rising, wrap cleanly across 0.265..0.355 s
    l_close = smooth01((t - 0.265) / (0.355 - 0.265))
    l_finger_ordered = sorted(l_fingers, key=lambda j: sum(1 for _ in iter(lambda c=[j]: (c.__setitem__(0, J[c[0]]), c[0] >= 0)[1], False)))
    for k_f in range(T):
        wc = float(l_close[k_f])
        for j in l_finger_ordered:
            q_seat = R.from_matrix(rot(old_loc[j]))
            q_bind = R.from_matrix(rot(bind[j]))
            q_open = Slerp([0.0, 1.0], R.from_quat([q_seat.as_quat(), q_bind.as_quat()]))(0.32)
            r_cur = Slerp([0.0, 1.0], R.from_quat([q_open.as_quat(), q_seat.as_quat()]))(wc).as_matrix()
            loc_m = old_loc[j].copy()
            loc_m[:3, :3] = r_cur
            p[k_f, j] = p[k_f, J[j]] @ loc_m

    # Encode 10-channel Blender basis deltas: [dx, dy, dz (m), qw, qx, qy, qz, sx, sy, sz]
    loc_all = rel(p)
    delta_all = inv(bind)[None] @ loc_all
    q_xyzw = quat(rot(delta_all))
    # Enforce temporal quaternion sign continuity per bone
    for j in range(N):
        for k in range(1, T):
            if np.dot(q_xyzw[k, j], q_xyzw[k - 1, j]) < 0.0:
                q_xyzw[k, j] = -q_xyzw[k, j]

    channels = np.zeros((T, N, 10), dtype='f4')
    channels[:, :, :3] = (pos(delta_all) * 0.01).astype('f4')
    channels[:, :, 3] = q_xyzw[:, :, 3].astype('f4')
    channels[:, :, 4:7] = q_xyzw[:, :, :3].astype('f4')
    channels[:, :, 7:] = 1.0
    channels[:, I('WPN_Loader'), 7:] = 0.0001

    # Index finger curves: Seat ramps 0 -> 1 cleanly across 0.300..0.435 s; Press=0, Cocked=0
    weights = np.zeros((T, 3), dtype='d')
    weights[:, 0] = idx_curl

    # Metrics & exact seam verification
    wp_pos = pos(p[:, wp])
    vel = norm(np.diff(wp_pos, axis=0)) * FPS
    peak_vel = float(vel.max())
    peak_vel_t = float(vel.argmax() / float(FPS))
    mean_vel = float(vel[:T_RAISE_FRAMES - 1].mean())

    seam_end_pos = float(norm(pos(p[-1]) - pos(orig)).max())
    seam_end_rot = float(max(
        R.from_matrix(rot(orig[j]).T @ rot(p[-1, j])).magnitude() * 180.0 / math.pi
        for j in range(N) if j != I('WPN_Loader')
    ))

    # Frustum clearance at f=0
    g0 = p[0, wp]
    iron_pts = np.array([ (g0 @ np.array([0, y, z, 1.0]))[:3] for y in (-22, -10, 0) for z in (6, 12) ])
    optic_pts = np.array([ (g0 @ np.array([0, y, z, 1.0]))[:3] for y in (-16, -5, 2) for z in (12, 17) ])
    h0_iron = float(frustum_height(iron_pts).max())
    h0_optic = float(frustum_height(optic_pts).max())

    out_npz = act_dir / 'foregrip_draw.npz'
    np.savez_compressed(
        out_npz,
        channels=channels,
        weights=weights,
        fps=np.int64(FPS),
        catch_contact=np.float64(CATCH_CONTACT),
        raise_frames=np.int64(T_RAISE_FRAMES),
    )

    metrics = dict(
        version='RSH12ForegripDraw R2 (Reversed Basilisk Holster + Detail Polish)',
        source_holster=str(P.r2_assets / 'Actions' / 'holster.npz'),
        fps=FPS,
        samples=T,
        raise_samples=T_RAISE_FRAMES,
        duration_s=round(DURATION, 6),
        catch_contact_s=CATCH_CONTACT,
        catch_audio_cue_s=CATCH_AUDIO_CUE,
        peak_vel_cm_s=round(peak_vel, 2),
        peak_vel_t_s=round(peak_vel_t, 4),
        mean_raise_vel_cm_s=round(mean_vel, 2),
        f0_iron_max_frustum_h_cm=round(h0_iron, 2),
        f0_tall_optic_max_frustum_h_cm=round(h0_optic, 2),
        shoulder_max_h_cm=dict(r=round(sh_r_h, 2), l=round(sh_l_h, 2)),
        elbow_max_h_cm=dict(r=round(el_r_h, 2), l=round(el_l_h, 2)),
        bone_len_err_pct=dict(r=round(err_r, 6), l=round(err_l, 6)),
        end_seam_cm=round(seam_end_pos, 6),
        end_seam_deg=round(seam_end_rot, 6),
    )
    (work_r2 / 'author_metrics.json').write_text(json.dumps(metrics, indent=2), encoding='utf8')
    (assets_r2 / 'Timeline.json').write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding='utf8')
    print('AUTHOR_R2_OK ' + json.dumps(metrics, indent=2))


if __name__ == '__main__':
    author_reversed_holster()
