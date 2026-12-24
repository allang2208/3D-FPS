"""Author 180 Hz COD-style RSH-12 Foregrip Draw animation (A_RSH12_foregrip_draw)
+ 2 crisp 48 kHz / 24-bit stereo Foley WAVs (Lift + Catch).

Design goals (non-linear COD MW19/MW22 heavy hand-cannon tactile rhythm):
  - Clean low-ready draw straight up from cleanly beneath the 1P viewport
    (NOT from far-right pistol hip holster with +70 deg vertical barrel!).
  - 5 distinct non-linear biomechanical phases over 0.6667 s (121 samples @ 180 Hz):
      Phase 1 (0.000..0.075 s): Coiled heavy-iron launch from below bottom frustum
                                with brief inertial muzzle-lag (-22 -> -25 deg nose-down).
      Phase 2 (0.075..0.215 s): Explosive snap-up & whip leveling (peak ~260 cm/s, >3.2x mean!),
                                rolling cleanly from -20 deg tactical cant to +4.2 deg counter-bank
                                while overshooting slightly above idle (+2.3 cm Z, +5.6 deg muzzle-up).
      Phase 3 (0.215..0.295 s): Foregrip Catch Lock Impact @ t=0.215 s! Staggered left hand snaps
                                solidly onto the foregrip along a safe left-below approach vector,
                                triggering a crisp 2nd-order underdamped 14 Hz mechanical shock &
                                steel shiver (matching V5_WHIP_CLOSING / RevolverReloadKinetic feel).
      Phase 4 (0.295..0.445 s): Heavy-iron counter-dip with natural cross-axis phase stagger
                                (roll trough @ 0.320s, Z trough @ 0.338s, muzzle pitch trough @ 0.360s).
      Phase 5 (0.445..0.667 s): Crisp damped settle to exact 0.0000 cm / 0.0000 deg A_DW715_idle seam;
                                right index finger holds safe frame-discipline until 0.34s then curls in.

Runtime note:
  - Base clip is fully self-contained & clean on SK_DW715_Manny (shared by SK_RSH12_Manny).
  - At runtime, FRevolverBasiliskFit::ETake::ForegripDraw adapts the left hand, fingers, clavicle,
    elbow pole, and forearm twist identically to whichever of the 5 RSH-12 foregrips is installed
    (angled HRX-8M, vertical VGR-90S, tactical_vertical SVF-4K, canted KAG-45M, prism PRX-7H),
    while preserving 100% of this authored COD gun trajectory and catch-lock shock.
"""
from pathlib import Path
import hashlib
import io
import json
import math
import re
import sys

import numpy as np
import soundfile as sf
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d as blur
from scipy.signal import resample_poly
from scipy.spatial.transform import Rotation as R

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import paths as P

sys.path.insert(0, str(P.project / 'Tools' / 'DW715_BasiliskFull_20261221'))
from ingest import index as gma_index, script as gma_script

sys.path.insert(0, str(P.project / 'Tools' / 'DW715_Basilisk_20261219' / 'R2'))
from game_camera import cameras as build_game_cameras

P.work.mkdir(parents=True, exist_ok=True)
act_dir = P.work / 'Actions'
act_dir.mkdir(parents=True, exist_ok=True)
aud_dir = P.assets / 'Audio'
aud_dir.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Load canonical SK_DW715_Manny rig & idle anchor (shared identically by RSH-12)
# ---------------------------------------------------------------------------
rig = np.load(P.r1_work / 'target.npz')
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

def quintic01(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * x * (10.0 + x * (-15.0 + 6.0 * x))

def pchip_curve(keys, t_arr):
    tk = np.array([a for a, _ in keys], dtype='d')
    yk = np.array([b for _, b in keys], dtype='d')
    return PchipInterpolator(tk, yk)(np.clip(t_arr, tk[0], tk[-1]))

def damped_impulse(t, t0, amp, freq_hz, damp, max_dur=0.28):
    dt = np.maximum(0.0, t - t0)
    rise = smooth01(dt / 0.010)
    taper = 1.0 - smooth01((dt - max_dur * 0.65) / max(1e-4, max_dur * 0.35))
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

# Borrow verified straight trigger-discipline right-index pose from Basilisk R2 draw[0]
draw_r2 = np.load(P.r2_assets / 'Actions' / 'draw.npz')
w_draw_r2_0 = fk_channels(draw_r2['channels'][:1].astype('d'), bind)[0]
loc_draw_r2_0 = rel(w_draw_r2_0)
r_index_safe_rot = {j: rot(loc_draw_r2_0[j]).copy() for j in r_index}
r_index_idle_rot = {j: rot(old_loc[j]).copy() for j in r_index}
idle_weights = draw_r2['weights'][-1].astype('d').copy()  # [1.0, 0.0, 0.0]

# Verified 1P raised hip camera (RevolverHipViewmodelLocation = (-2.2, 4.6, -1.8) cm)
cam_hip = build_game_cameras(rig)['hip']
cam_M = np.array(cam_hip['world'], dtype='d')
cam_eye = pos(cam_M)
# Bottom frustum plane inward normal: points UP-INTO viewport (+ > inside screen, - < below bottom edge)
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
    for k_t, share in [('01', 1.0), ('02', 0.5)]:
        j = I('lowerarm_twist_' + k_t + '_' + s)
        rest_loc = a_fore.T @ rot(anchor[j])
        p[:, j, :3, :3] = fore @ rx(np.degrees(delta) * share) @ rest_loc

def solve_arm_clean(p, s, hand_arr, anchor=orig, elbow_down_bias=0.0):
    """Bone-length-exact 2-Bone IK + gentle clavicle tracking + bottom-frustum shoulder clearance."""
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
    # Shoulder absorbs ~22% of large vertical draw travel while staying strictly below camera frustum
    sh_follow = np.array([0.16, 0.16, 0.24])
    sh_base = sh0[None, :] + np.clip(dw * sh_follow[None, :], [-5.0, -5.0, -9.5], [5.0, 5.0, 2.5])

    # Keep shoulder safely below bottom screen edge (margin >= 13.5 cm), preserving anchor idle exactly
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

    # Fade elbow-down bias cleanly to 0 before idle settle so final pose matches anchor bit-for-bit
    bias_fade = 1.0 - smooth01((np.arange(T_f) / max(1.0, float(T_f - 1)) - 0.45) / 0.35)
    el0_h = float(frustum_height(el0))
    el_limit = max(-6.8, el0_h + 1e-4)

    mids = np.empty((T_f, 3), dtype='d')
    for k in range(T_f):
        c_pt = start[k] + along[k] * ray[k]
        pole = unit(between(orig_axis, ray[k]) @ ref_pole)
        bk = elbow_down_bias * float(bias_fade[k])
        if bk > 1e-4:
            dn = np.array([0.22 if s == 'l' else -0.22, 0.0, -1.0])
            dn = dn - ray[k] * np.dot(dn, ray[k])
            if norm(dn) > 1e-4:
                pole = unit(pole + bk * unit(dn))
        mid_k = c_pt + perp[k] * pole
        # Keep elbow safely below viewport edge as well
        el_h = float(frustum_height(mid_k))
        if el_h > el_limit:
            down_dir = -bottom_normal - ray[k] * np.dot(-bottom_normal, ray[k])
            if norm(down_dir) > 1e-4:
                down_dir = unit(down_dir)
                t_push = min(1.0, (el_h - el_limit) / max(perp[k], 1.0))
                pole = unit(pole * (1.0 - t_push) + down_dir * t_push)
                mid_k = c_pt + perp[k] * pole
        mids[k] = mid_k

    # Smooth interior elbow pole while keeping frame 0 & final frame exact
    mids_sm = blur(mids, 2.5, axis=0, mode='nearest')
    end_w = smooth01(np.arange(T_f) / 10.0) * smooth01((T_f - 1 - np.arange(T_f)) / 10.0)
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

    # Measure max bone-length relative error
    err_up = np.abs(norm(pos(p[:, lo]) - pos(p[:, up])) - a).max() / a * 100.0
    err_lo = np.abs(norm(pos(p[:, h]) - pos(p[:, lo])) - d).max() / d * 100.0
    return max(err_up, err_lo), float(frustum_height(pos(p[:, up])).max()), float(frustum_height(pos(p[:, lo])).max())


def author_animation():
    hz = float(P.FPS)
    dur = float(P.DURATION)
    t = np.arange(round(dur * hz) + 1) / hz
    T = len(t)
    t_catch = float(P.CATCH_CONTACT)  # 0.215 s

    # -----------------------------------------------------------------------
    # 5-Phase Non-Linear COD MW19 Heavy Hand-Cannon Low-Ready Snap-Draw
    # Frame convention (verified against orig[WPN_root] == I_3):
    #   +X = shooter LEFT, -Y = FORWARD (muzzle), +Z = UP
    #   muzzle_up_deg > 0 -> Rx(-muzzle_up_deg)
    #   bank_left_deg > 0 -> Ry(+bank_left_deg)  (top tilts inward/left)
    #   yaw_left_deg  > 0 -> Rz(+yaw_left_deg)   (muzzle points left)
    # -----------------------------------------------------------------------
    # Note cross-axis phase stagger (COD trademark):
    #   bank leads (-20 -> +4.4 @ 0.198s -> -1.9 @ 0.318s)
    #   Z    peaks (+2.3 @ 0.205s -> -1.08 @ 0.338s)
    #   pitch trails (+5.6 @ 0.215s -> -2.55 @ 0.360s, heavy 12.7mm barrel inertia!)
    k_dx = [
        (0.000, -3.80),
        (0.035, -3.40),
        (0.105, -0.80),
        (0.200, +1.25),
        (0.265, +0.35),
        (0.335, -0.45),
        (0.470, +0.12),
        (0.580,  0.00),
        (dur,    0.00),
    ]
    k_dy = [
        (0.000, +6.20),
        (0.040, +5.60),
        (0.120, +0.40),
        (0.205, -2.45),  # crisp forward punch into ready line
        (0.270, -0.45),
        (0.345, +0.78),  # heavy-iron recoil absorb
        (0.485, -0.18),
        (0.590,  0.00),
        (dur,    0.00),
    ]
    k_dz = [
        (0.000, -30.50),  # cleanly tucked below 1P bottom frustum (even with tall optic!)
        (0.030, -26.80),  # coiled heavy breakaway -> enters viewport by ~0.042 s!
        (0.078, -14.20),  # explosive acceleration burst!
        (0.132,  -2.60),  # peak momentum surging across lower-mid screen
        (0.198,  +3.15),  # crisp COD overshoot apex right before catch
        (0.255,  +0.20),
        (0.335,  -1.50),  # weighty front-heavy counter-dip
        (0.475,  +0.30),  # subtle taut settle lift
        (0.585,   0.00),
        (dur,     0.00),
    ]
    k_pitch_up = [
        (0.000, -24.5),  # tactical low-ready nose-down below viewport
        (0.035, -27.8),  # inertial muzzle drag as arm accelerates up!
        (0.095, -15.0),
        (0.150,  +0.8),  # rapid wrist whip leveling!
        (0.212,  +7.6),  # crisp upward snap overshoot right into catch!
        (0.275,  +0.9),
        (0.358,  -3.4),  # +23 ms delayed heavy-barrel dip!
        (0.495,  +0.65),
        (0.600,   0.0),
        (dur,     0.0),
    ]
    k_bank_left = [
        (0.000, +26.5),  # tactical inward cant (reveals cylinder + foregrip silhouette!)
        (0.035, +28.5),  # brief wind-up cant hold
        (0.105, +14.5),
        (0.192,  -6.4),  # snappy counter-roll past level (leads Z/pitch by ~15 ms!)
        (0.258,  -1.0),
        (0.318,  +2.6),  # counter-settle roll
        (0.460,  -0.50),
        (0.580,   0.0),
        (dur,     0.0),
    ]
    k_yaw_left = [
        (0.000,  +7.8),  # angled slightly inward from below-right chest
        (0.045,  +7.2),
        (0.125,  +1.5),
        (0.202,  -3.0),  # crisp counter-yaw snap
        (0.340,  +1.3),
        (0.480,  -0.25),
        (0.590,   0.0),
        (dur,     0.0),
    ]

    dx = pchip_curve(k_dx, t)
    dy = pchip_curve(k_dy, t)
    dz = pchip_curve(k_dz, t)
    pitch_up = pchip_curve(k_pitch_up, t)
    bank_left = pchip_curve(k_bank_left, t)
    yaw_left = pchip_curve(k_yaw_left, t)

    # Layer COD 2nd-order underdamped catch-lock impact & high-frequency steel shiver @ t=0.215 s!
    # Smoothly tapered to 0 before 0.54s so final idle lock is pristine 0.0000 cm / 0.0000 deg.
    pitch_up += damped_impulse(t, t_catch, -3.40, 14.0, 19.5, 0.27)
    bank_left += damped_impulse(t, t_catch, -4.50, 14.5, 20.0, 0.27)  # left palm catches -> crisp bank-right kick!
    yaw_left += damped_impulse(t, t_catch, -1.45, 13.0, 20.5, 0.24)
    dz += damped_impulse(t, t_catch, -0.72, 14.0, 20.0, 0.25)
    dx += damped_impulse(t, t_catch, -0.38, 14.5, 21.5, 0.23)
    dy += damped_impulse(t, t_catch, +0.34, 13.5, 20.5, 0.23)

    # Final convergence guard (strict 0.0000 at t == dur)
    end_env = 1.0 - quintic01((t - (dur - 0.075)) / 0.075)
    dx *= end_env
    dy *= end_env
    dz *= end_env
    pitch_up *= end_env
    bank_left *= end_env
    yaw_left *= end_env

    # Pivot weapon rotation around the shooter's right wrist / rear-grip balance point
    pivot_w = pos(orig[i_hr]) * 0.65 + pos(orig[wp]) * 0.35
    R_delta = R.from_euler(
        'YXZ',
        np.stack([bank_left, -pitch_up, yaw_left], axis=-1),
        degrees=True,
    ).as_matrix()
    dp_world = np.stack([dx, dy, dz], axis=-1)
    # Rigid world-space transform applied to gun + right hand group:
    # X' = R_delta @ (X - pivot_w) + pivot_w + dp_world
    g = mat(R_delta, pivot_w[None, :] + dp_world - mv(R_delta, np.broadcast_to(pivot_w, (T, 3))))

    p = np.broadcast_to(orig, (T, N, 4, 4)).copy()
    p[:, G] = g[:, None] @ orig[G]
    for j in r_hand_digits:
        p[:, j] = g @ orig[j]

    # Right index finger tactical trigger discipline: extended safely along frame during launch/catch,
    # smoothly curling back onto trigger rest across 0.340..0.530 s.
    idx_curl = smooth01((t - 0.340) / (0.530 - 0.340))
    for j in r_index:
        r_safe = r_index_safe_rot[j]
        r_idle = r_index_idle_rot[j]
        rv = R.from_matrix(r_idle @ r_safe.T).as_rotvec()
        r_cur = R.from_rotvec(rv[None, :] * idx_curl[:, None]).as_matrix() @ r_safe
        p[:, j] = p[:, J[j]] @ mat(r_cur, pos(old_loc[j]))

    # Solve right arm cleanly (exact bone lengths + frustum-safe elbow/shoulder + anchor twist)
    err_r, sh_r_h, el_r_h = solve_arm_clean(p, 'r', p[:, i_hr].copy(), anchor=orig, elbow_down_bias=0.12)

    # Left hand in base clip: clean staggered below-left approach snapping to grip at t=0.215 s.
    # Accelerating whip-in across 0.075..0.215 s so the catch closure happens visibly inside the 1P viewport!
    u_app = np.clip((t - 0.075) / (t_catch - 0.075), 0.0, 1.0)
    approach_u = 1.0 - smooth01(np.power(u_app, 1.45))
    # Subtle tactile palm compression settle right after catch contact
    catch_press = damped_impulse(t, t_catch, 0.30, 15.0, 22.0, 0.16)
    l_off_gun = (
        np.array([+7.2, +4.0, -7.2])[None, :] * approach_u[:, None]
        + np.array([-0.22, -0.14, +0.34])[None, :] * catch_press[:, None]
    )
    l_rot_gun = R.from_euler(
        'XYZ',
        np.stack([+15.0 * approach_u, -10.0 * approach_u, -7.0 * approach_u], axis=-1),
        degrees=True,
    ).as_matrix()
    H_l_base = g @ orig[i_hl]
    # Apply offset in live gun frame (rot(p[:, wp]))
    R_wp = rot(p[:, wp])
    H_l = mat(R_wp @ l_rot_gun @ R_wp.swapaxes(1, 2) @ rot(H_l_base), pos(H_l_base) + mv(R_wp, l_off_gun))
    err_l, sh_l_h, el_l_h = solve_arm_clean(p, 'l', H_l, anchor=orig, elbow_down_bias=0.10)

    # Relaxed left fingers during visible pre-catch approach, clamping firmly onto foregrip across 0.150..0.228 s
    l_close = smooth01((t - 0.150) / (0.228 - 0.150))
    for j in l_fingers:
        r_open = rot(bind[j])
        r_seat = rot(old_loc[j])
        rv_open = R.from_matrix(r_open @ r_seat.T).as_rotvec() * 0.36
        r_pre = R.from_rotvec(rv_open).as_matrix() @ r_seat
        rv_cls = R.from_matrix(r_seat @ r_pre.T).as_rotvec()
        r_cur = R.from_rotvec(rv_cls[None, :] * l_close[:, None]).as_matrix() @ r_pre
        p[:, j] = p[:, J[j]] @ mat(r_cur, pos(old_loc[j]))

    # -----------------------------------------------------------------------
    # Quantitative kinematics & 1P frustum verification
    # -----------------------------------------------------------------------
    wp_pos = pos(p[:, wp])
    vel = norm(np.diff(wp_pos, axis=0)) * hz
    peak_vel = float(vel.max())
    peak_vel_t = float(t[int(np.argmax(vel))])
    mean_vel = float(vel.mean())
    nonlin_ratio = peak_vel / max(mean_vel, 1e-4)

    ang_vel = np.degrees(norm(R.from_matrix(rot(p[1:, wp]) @ rot(p[:-1, wp]).swapaxes(1, 2)).as_rotvec())) * hz
    peak_ang_vel = float(ang_vel.max())
    peak_ang_t = float(t[int(np.argmax(ang_vel))])

    # Check frame-0 RSH-12 bounding box (including +14 cm tall optic & -10 cm vertical foregrip!)
    rsh_corners_local = np.array([
        [x, y, z]
        for x in (-2.6, +2.6)
        for y in (-28.2, +6.8)
        for z in (-12.5, +7.6)   # iron-sight top (+7.6) to vertical foregrip bottom (-12.5)
    ], dtype='d')
    rsh_optic_top_local = np.array([
        [x, y, +14.0]
        for x in (-2.5, +2.5)
        for y in (-16.0, +2.0)
    ], dtype='d')
    c0_iron = rsh_corners_local @ rot(p[0, wp]).T + pos(p[0, wp])
    c0_optic = rsh_optic_top_local @ rot(p[0, wp]).T + pos(p[0, wp])
    h0_iron_max = float(frustum_height(c0_iron).max())
    h0_optic_max = float(frustum_height(c0_optic).max())

    # First frame where iron-sight top enters bottom viewport edge
    entry_t = None
    for k in range(T):
        ck = rsh_corners_local @ rot(p[k, wp]).T + pos(p[k, wp])
        if float(frustum_height(ck).max()) >= 0.0:
            entry_t = float(t[k])
            break

    seam_end_pos = float(norm(pos(p[-1]) - pos(orig)).max())
    seam_end_rot = float(np.degrees(norm(R.from_matrix(rot(p[-1]) @ rot(orig).swapaxes(1, 2)).as_rotvec())).max())

    print(
        f'AUTHOR_DRAW_180HZ: T={T} ({dur:.4f}s) | '
        f'vel(peak={peak_vel:.1f} cm/s @ {peak_vel_t:.3f}s, mean={mean_vel:.1f}, ratio={nonlin_ratio:.2f}x) | '
        f'angVel(peak={peak_ang_vel:.1f} deg/s @ {peak_ang_t:.3f}s)',
        flush=True,
    )
    print(
        f'FRUSTUM_CHECK: f0_iron_maxH={h0_iron_max:+.2f} cm (<0 hidden) | '
        f'f0_tallOptic_maxH={h0_optic_max:+.2f} cm | first_enter={entry_t:.3f}s | '
        f'sh_maxH=(R:{sh_r_h:+.2f}, L:{sh_l_h:+.2f}) cm | el_maxH=(R:{el_r_h:+.2f}, L:{el_l_h:+.2f}) cm',
        flush=True,
    )
    print(
        f'KINEMATICS_CHECK: bone_len_err=(R:{err_r:.5f}%, L:{err_l:.5f}%) | '
        f'end_seam=({seam_end_pos:.5f} cm, {seam_end_rot:.5f} deg)',
        flush=True,
    )
    print('BEAT_TABLE (t | dz cm | pitchUp deg | bankL deg | yawL deg | v cm/s):', flush=True)
    for ts in (0.000, 0.045, 0.061, 0.095, 0.133, 0.175, 0.205, 0.215, 0.240, 0.285, 0.338, 0.360, 0.485, 0.667):
        idx = min(T - 1, round(ts * hz))
        v_cur = float(vel[min(idx, len(vel) - 1)])
        print(
            f'  t={t[idx]:.3f}s | dz={dz[idx]:+6.2f} | pitch={pitch_up[idx]:+6.2f} | '
            f'bankL={bank_left[idx]:+6.2f} | yawL={yaw_left[idx]:+5.2f} | v={v_cur:5.1f}',
            flush=True,
        )

    if h0_iron_max > -0.5:
        raise RuntimeError(f'Gun still visible above bottom edge at t=0: {h0_iron_max:.2f} cm')
    if nonlin_ratio < 2.4:
        raise RuntimeError(f'Motion too linear! peak/mean={nonlin_ratio:.2f}x')
    if seam_end_pos > 1e-3 or seam_end_rot > 2e-3:
        raise RuntimeError(f'End seam not zero: {seam_end_pos} cm / {seam_end_rot} deg')
    if max(err_r, err_l) > 0.01:
        raise RuntimeError(f'Bone length error too large: R={err_r}% L={err_l}%')

    # Pack local channels matching Basilisk R2/FullR1 FBX exporter format
    l_rel = inv(bind) @ rel(p)
    q = quat(rot(l_rel))
    q[1:] *= np.cumprod(np.where((q[1:] * q[:-1]).sum(2) < 0, -1.0, 1.0), axis=0)[:, :, None]
    sc = np.ones((T, N, 3), dtype='d')
    sc[:, I('WPN_Loader'), :] = 0.0001
    ch = np.concatenate([pos(l_rel) * 0.01, q[:, :, [3, 0, 1, 2]], sc], axis=2).astype('f')

    # Float curves: [DW715_Index_Seat, DW715_Index_Press, DW715_Index_Cocked]
    weights = np.zeros((T, len(idle_weights)), dtype='f')
    weights[:, 0] = (idle_weights[0] * idx_curl).astype('f')

    out_npz = act_dir / 'foregrip_draw.npz'
    np.savez_compressed(
        out_npz,
        channels=ch,
        weights=weights,
        fps=np.float64(hz),
        duration=np.float64(dur),
        catch_contact=np.float64(t_catch),
    )

    metrics = dict(
        clip=P.clip_name,
        fps=P.FPS,
        samples=T,
        duration_s=round(dur, 6),
        catch_contact_s=t_catch,
        catch_audio_cue_s=P.CATCH_AUDIO_CUE,
        peak_vel_cm_s=round(peak_vel, 2),
        peak_vel_t_s=round(peak_vel_t, 4),
        mean_vel_cm_s=round(mean_vel, 2),
        nonlinearity_ratio=round(nonlin_ratio, 3),
        peak_ang_vel_deg_s=round(peak_ang_vel, 2),
        peak_ang_vel_t_s=round(peak_ang_t, 4),
        f0_iron_max_frustum_h_cm=round(h0_iron_max, 2),
        f0_tall_optic_max_frustum_h_cm=round(h0_optic_max, 2),
        first_viewport_entry_s=round(entry_t, 4) if entry_t is not None else None,
        shoulder_max_h_cm=dict(r=round(sh_r_h, 2), l=round(sh_l_h, 2)),
        elbow_max_h_cm=dict(r=round(el_r_h, 2), l=round(el_l_h, 2)),
        bone_len_err_pct=dict(r=round(err_r, 6), l=round(err_l, 6)),
        end_seam_cm=round(seam_end_pos, 6),
        end_seam_deg=round(seam_end_rot, 6),
    )
    (P.work / 'author_metrics.json').write_text(json.dumps(metrics, indent=2), encoding='utf8')
    return metrics


def author_foley_audio():
    """Master 2 crisp 48 kHz / 24-bit Stereo WAV Foley cues from licensed local GMA sources:
      1. S_RSH12_ForegripDraw_Lift.wav  (trigger @ 0.000 s): crisp low-ready cloth & heavy steel breakaway
      2. S_RSH12_ForegripDraw_Catch.wav (trigger @ 0.175 s, transient peak @ +0.040 s -> lands at exact 0.215 s catch!)
    """
    SR = 48000

    def open_arc(arc_path):
        with arc_path.open('rb') as f:
            _, files, start = gma_index(f)
        def get_bytes(name):
            off, sz, _ = files[name.lower()]
            with arc_path.open('rb') as sf_f:
                sf_f.seek(start + off)
                return sf_f.read(sz)
        return get_bytes, files

    aliases = {}
    for arc_path, primary in [
        (P.gma_pistols, ['lua/weapons/mg_base/modules/sounds/weapon_iw9_pi_swhiskey_plr.all.lua']),
        (P.gma_base, ['lua/weapons/mg_base/modules/sounds/mw_sounds_foley.lua']),
    ]:
        get_bytes, entries = open_arc(arc_path)
        for mod in primary:
            if mod.lower() not in entries:
                continue
            txt = gma_script(get_bytes(mod))
            for row in re.split(r'\bsound\.Add\s*\(', txt)[1:]:
                m = re.search(r'\bname\s*=\s*"([^"]+)"', row)
                if not m or m[1].lower() in aliases:
                    continue
                vs = re.findall(r'"([^"]+\.(?:ogg|wav|mp3))"', row, re.I)
                aliases[m[1].lower()] = (vs, get_bytes, entries, arc_path.name)

    def load_member(alias, var_idx=0):
        vs, get_bytes, entries, arc_name = aliases[alias.lower()]
        avail = [v for v in vs if ('sound/' + v).lower() in entries]
        mem = avail[min(var_idx, len(avail) - 1)]
        raw = get_bytes('sound/' + mem)
        y, hz = sf.read(io.BytesIO(raw), dtype='float64', always_2d=True)
        if y.shape[1] == 1:
            y = np.repeat(y, 2, axis=1)
        if hz != SR:
            g_d = math.gcd(SR, hz)
            y = resample_poly(y, SR // g_d, hz // g_d, axis=0)
        return y, mem, hashlib.sha256(raw).hexdigest(), arc_name

    def trim_align(y, start_s, dur_s, fade_in_s=0.004, fade_out_s=0.035):
        s0 = max(0, round(start_s * SR))
        n = max(1, round(dur_s * SR))
        seg = np.zeros((n, 2), dtype='float64')
        take = min(n, max(0, len(y) - s0))
        if take > 0:
            seg[:take] = y[s0:s0 + take]
        fi = min(round(fade_in_s * SR), n // 3)
        fo = min(round(fade_out_s * SR), n // 2)
        if fi > 1:
            seg[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
        if fo > 1:
            seg[-fo:] *= np.linspace(1.0, 0.0, fo)[:, None]
        return seg

    def peak_time_s(y):
        return float(np.argmax(np.abs(y).mean(axis=1)) / SR)

    # Load clean source transients
    y_qraise, m_qr, sha_qr, _ = load_member('p26_pi_swhiskey_raise_quick_rattle', 0)
    y_raise, m_ra, sha_ra, _ = load_member('p26_pi_swhiskey_raise_rattle', 0)
    y_large, m_lg, sha_lg, _ = load_member('Viewmodel.Large', 0)
    y_med, m_md, sha_md, _ = load_member('Viewmodel.Medium', 0)
    y_sml, m_sm, sha_sm, _ = load_member('Viewmodel.Small', 1)

    # 1. LIFT cue (triggered @ t=0.000 s, dur=0.32 s):
    #    Immediate crisp low-ready cloth sweep + heavy iron breakaway (peak around 0.045 s as gun enters frame!).
    pk_lg = peak_time_s(y_large)
    lift_buf = np.zeros((round(0.32 * SR), 2), dtype='float64')
    seg_qr = trim_align(y_qraise, 0.06, 0.28, 0.004, 0.055)
    seg_lg = trim_align(y_large, max(0.0, pk_lg - 0.045), 0.26, 0.005, 0.065)
    lift_buf[:len(seg_qr)] += seg_qr * 0.95
    lift_buf[:len(seg_lg)] += seg_lg * 0.62
    lift_pk = float(np.abs(lift_buf).max())
    lift_buf *= min(1.0, 0.74 / max(lift_pk, 1e-5))

    # 2. CATCH cue (triggered @ t=0.175 s, dur=0.40 s):
    #    Acoustic transient aligned precisely to +0.040 s -> hits at EXACT t=0.215 s catch lock!
    #    Combines crisp tactical palm-on-foregrip impact + heavy revolver metal lock settle.
    pk_ra = peak_time_s(y_raise)
    pk_sm = peak_time_s(y_sml)
    pk_md = peak_time_s(y_med)
    catch_buf = np.zeros((round(0.40 * SR), 2), dtype='float64')
    seg_ra = trim_align(y_raise, max(0.0, pk_ra - 0.040), 0.38, 0.004, 0.065)
    seg_sm = trim_align(y_sml, max(0.0, pk_sm - 0.040), 0.22, 0.003, 0.045)
    seg_md = trim_align(y_med, max(0.0, pk_md - 0.055), 0.30, 0.006, 0.065)
    catch_buf[:len(seg_ra)] += seg_ra * 0.85
    catch_buf[:len(seg_sm)] += seg_sm * 0.75
    catch_buf[:len(seg_md)] += seg_md * 0.55
    catch_pk = float(np.abs(catch_buf).max())
    catch_buf *= min(1.0, 0.86 / max(catch_pk, 1e-5))

    manifest = {}
    for name, trig_s, buf, layers in [
        (
            'S_RSH12_ForegripDraw_Lift',
            0.0,
            lift_buf,
            [
                dict(alias='p26_pi_swhiskey_raise_quick_rattle', member=m_qr, sha256=sha_qr),
                dict(alias='Viewmodel.Large', member=m_lg, sha256=sha_lg),
            ],
        ),
        (
            'S_RSH12_ForegripDraw_Catch',
            P.CATCH_AUDIO_CUE,
            catch_buf,
            [
                dict(alias='p26_pi_swhiskey_raise_rattle', member=m_ra, sha256=sha_ra),
                dict(alias='Viewmodel.Small', member=m_sm, sha256=sha_sm),
                dict(alias='Viewmodel.Medium', member=m_md, sha256=sha_md),
            ],
        ),
    ]:
        out_wav = aud_dir / f'{name}.wav'
        sf.write(out_wav, buf, SR, subtype='PCM_24')
        pk_t = peak_time_s(buf)
        manifest[name] = dict(
            file=out_wav.name,
            trigger_s=trig_s,
            peak_offset_s=round(pk_t, 4),
            effective_peak_s=round(trig_s + pk_t, 4),
            duration_s=round(len(buf) / float(SR), 4),
            sample_rate=SR,
            channels=2,
            subtype='PCM_24',
            sha256=hashlib.sha256(out_wav.read_bytes()).hexdigest(),
            layers=layers,
        )
        print(
            f'WAV {name:28s}: trig={trig_s:.3f}s peak_off={pk_t:.3f}s -> eff_peak={trig_s + pk_t:.3f}s dur={len(buf)/SR:.3f}s',
            flush=True,
        )

    (aud_dir / 'source.json').write_text(json.dumps(dict(workshops=[3529260905, 2459720887], cues=manifest), indent=2), encoding='utf8')
    return manifest


if __name__ == '__main__':
    m_anim = author_animation()
    m_aud = author_foley_audio()
    timeline = dict(
        version='RSH12ForegripDraw R1',
        skeleton='SK_DW715_Manny',
        target_mesh='/Game/Weapons/RSH12/Native71520261003/single/SK_RSH12_Manny',
        ue_package_root=P.ue_pkg_root,
        animation=m_anim,
        audio=m_aud,
        game_camera_hip=cam_hip,
    )
    P.assets.mkdir(parents=True, exist_ok=True)
    (P.assets / 'Timeline.json').write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding='utf8')
    print('AUTHOR_DRAW_COMPLETE', flush=True)
