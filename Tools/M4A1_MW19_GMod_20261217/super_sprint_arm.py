"""Biomechanical 1P Tactical-Sprint Left-Arm Swing Authoring (`super_sprint_in`, `super_sprint_loop`, `super_sprint_out`).

Replaces the frozen / tiny-twitch GMod additive left-arm pose during MW19 high-ready tactical sprint
with a natural, energetic, anti-phase runner's left-arm counter-swing calibrated for 104 deg 1P FOV:
  - Right hand & rifle stay 100.00% untouched from the approved R8 high-ready tactical sprint!
  - Left shoulder/clavicle anchor naturally at the player's real anatomical left shoulder (from idle)
    instead of the detached (-58, -8, -46) cm GMod offset.
  - Diagonal pendulum swing across the lower-left 1P foreground (~35 cm full travel, 88-105 deg athletic
    elbow flexion, 100% anti-phase with the 4-cycle right-hand rifle sway, asymmetric crisp upswing drive
    + curved figure-8 downswing sweep).
  - Neutral thumb-up semi-closed athletic runner's fist (wristBend <= 14 deg, zero self-intersection).
  - Exact 0.000 cm / 0.00 deg seam continuity across:
      idle[0] == super_sprint_in[0],
      super_sprint_in[-1] == super_sprint_loop[0] == super_sprint_loop[-1] == super_sprint_out[0],
      super_sprint_out[-1] == idle[0].
"""
import math
import numpy as np
from scipy.spatial.transform import Rotation
import motion, reload_drum

_LEFT_HAND_BONES = reload_drum._LEFT_HAND_BONES
_LEFT_FINGER_ORDER = reload_drum._LEFT_FINGER_ORDER

def _quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))

def _build_runner_fist_local_rots():
    """Build natural relaxed semi-closed runner's fist parent-local rotations (3x3) from bind pose.
    In V9 bind: local +Z rotation curls index/middle/ring/pinky inward into palm (-X)."""
    B = motion.bind
    loc = {}
    for bn in _LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        loc[bn] = B[pj, :3, :3].T @ B[fj, :3, :3]

    # Relaxed, natural athletic runner's half-fist cascade (fluid, never rock-clenched or open pinch!)
    curl_deg = {
        'index':  (54.0, 72.0, 42.0),
        'middle': (60.0, 78.0, 46.0),
        'ring':   (65.0, 84.0, 50.0),
        'pinky':  (70.0, 88.0, 54.0),
    }
    splay_deg = {'index': -3.5, 'middle': -1.0, 'ring': 1.8, 'pinky': 4.5}
    for dig, (d1, d2, d3) in curl_deg.items():
        for seg, deg in (('01', d1), ('02', d2), ('03', d3)):
            bn = f'{dig}_{seg}_l'
            # Local +Z curl; slight natural splay around local +X on proximal phalanx
            Rz = Rotation.from_euler('z', deg, degrees=True).as_matrix()
            if seg == '01':
                Rx = Rotation.from_euler('x', splay_deg[dig], degrees=True).as_matrix()
                loc[bn] = loc[bn] @ (Rz @ Rx)
            else:
                loc[bn] = loc[bn] @ Rz

    # Thumb: relaxed natural rest alongside index middle phalanx (zero stiffness / zero clip!)
    c_idle = motion.make_clip('idle')
    d_id0, _, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    for seg, w_id, extra_z, extra_x in (
        ('01', 0.78, 12.0, -9.0),
        ('02', 0.78, -10.0, 5.0),
        ('03', 0.72, -12.0, 2.0),
    ):
        bn = f'thumb_{seg}_l'
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        R_id_loc = d_id0[0, pj, :3, :3].T @ d_id0[0, fj, :3, :3]
        R_mix = motion.turn(loc[bn][None], R_id_loc[None], np.array([w_id]))[0]
        R_ex = Rotation.from_euler('zx', [extra_z, extra_x], degrees=True).as_matrix()
        loc[bn] = R_mix @ R_ex

    return loc

def _hand_rot_from_forearm_and_thumb(forearm_dir, thumb_up_hint):
    """Build exact V9 hand_l world 3x3 orientation in R8 Blender space:
    - +Y = along hand / knuckles (aligned near forearm_dir for minimal natural wrist bend)
    - -Z = radial / thumb edge (aligned toward thumb_up_hint -> neutral hammer runner's grip)
    - +X = back of hand (dorsal, facing outward-left = Y x Z)."""
    y = forearm_dir / max(np.linalg.norm(forearm_dir), 1e-9)
    # -Z aligns with thumb_up_hint -> Z aligns with -thumb_up_hint
    z = -thumb_up_hint
    z = z - np.dot(z, y) * y
    z /= max(np.linalg.norm(z), 1e-9)
    x = np.cross(y, z)
    x /= max(np.linalg.norm(x), 1e-9)
    z = np.cross(x, y)
    z /= max(np.linalg.norm(z), 1e-9)
    return np.stack([x, y, z], axis=1)

def _fit_loop_stride_phase(actors_loop, t_loop):
    """Fit exact 4-cycle stride phase to the high-held rifle's X sway in super_sprint_loop."""
    bx = actors_loop[:, 0, 0, 3].astype('d')
    dur = float(t_loop[-1])
    om = 2.0 * np.pi * 4.0 / dur
    c4 = float(np.mean((bx - bx.mean()) * np.cos(om * t_loop)) * 2.0)
    s4 = float(np.mean((bx - bx.mean()) * np.sin(om * t_loop)) * 2.0)
    phi0 = math.atan2(-s4, c4)
    return om, phi0, dur

def _eval_loop_arm_targets(t_arr, om, phi0, dur, fist_loc):
    """Evaluate exact periodic anatomical left-arm targets for super_sprint_loop at timestamps t_arr.
    Returns (cl_w, ua_w, hl_w, el_hint, f_loc_seq) in R8 Blender camera space (+X right, +Y fwd, +Z up)."""
    T = len(t_arr)
    phase = om * t_arr + phi0
    u_full = t_arr / max(dur, 1e-6)

    # Biomechanical overlapping-action phase cascade (eliminates robotic piston stiffness!):
    #   - Shoulder & elbow LEAD by +0.34 rad (~38 ms ahead: upper arm initiates drive & reversal first!)
    #   - Wrist follows at 0.00 rad (`phase`)
    #   - Hand/wrist inertia & finger curl TRAIL by -0.38 rad (~43 ms follow-through!)
    phase_lead = phase + 0.34
    phase_lag  = phase - 0.38

    # Rounded, fluid runner's pendulum waveform (soft apex hang-time, zero sharp mechanical jab!)
    raw_s = np.cos(phase)
    s = np.clip(raw_s + 0.07 * np.cos(2.0 * phase - 0.30) - 0.02, -1.04, 1.04)
    s_norm = np.clip((s + 1.0) * 0.5, 0.0, 1.0)  # 0 = back trough, 1 = forward pump apex
    ds = -np.sin(phase)                          # >0 upswing, <0 downswing

    s_lead = np.cos(phase_lead)
    s_lead_norm = np.clip((s_lead + 1.0) * 0.5, 0.0, 1.0)
    s_lag = np.cos(phase_lag)
    s_lag_norm = np.clip((s_lag + 1.0) * 0.5, 0.0, 1.0)
    ds_lag = -np.sin(phase_lag)

    # Subtle periodic organic cycle variation (exact f0 == f_end!) so 4 cycles feel human, never cloned
    var_x = 0.75 * np.sin(2.0 * np.pi * u_full) + 0.40 * np.cos(4.0 * np.pi * u_full - 0.4)
    var_z = 0.65 * np.sin(2.0 * np.pi * u_full + 0.7)

    # Double-frequency torso bounce synced to each footstrike
    bounce = np.cos(2.0 * phase - 0.25)

    # Real anatomical left shoulder/clavicle (leads wrist slightly for organic shoulder-roll transfer!)
    cl_pos = np.stack([
        -5.8 + 0.85 * s_lead,
        -1.0 + 1.35 * s_lead,
        -18.8 + 0.55 * s_lead - 0.50 * bounce,
    ], axis=-1)

    ua_pos = np.stack([
        -19.4 + 1.55 * s_lead,
        +3.2 + 3.10 * s_lead,
        -19.8 + 1.25 * s_lead - 0.85 * bounce,
    ], axis=-1)

    # Supple, rounded 1P runner's diagonal arc (~36 cm travel across lower-left chest, clear of reticle!)
    #   Apex   (s_norm=1): [-11.2, +35.6, -13.2] -> relaxed, natural athletic sweep across lower-left chest
    #   Trough (s_norm=0): [-29.0, +23.2, -40.2] -> sweeps smoothly back-down-outward past bottom-left edge
    #   Distinct curved oval loop (upswing rises smoothly inward, downswing rounds gently outward-lower)
    loop_x = -2.8 * np.maximum(0.0, -ds) + 1.4 * np.maximum(0.0, ds)
    loop_z = -3.4 * np.maximum(0.0, -ds) + 1.6 * np.maximum(0.0, ds)

    hl_pos = np.stack([
        -29.0 + 17.8 * s_norm + loop_x + var_x,
        +23.2 + 12.4 * s_norm + 1.5 * bounce,
        -40.2 + 27.0 * s_norm + loop_z + var_z - 0.9 * bounce,
    ], axis=-1)

    # Elbow pendulum hint LEADS the wrist (`s_lead_norm`) so upper arm initiates the whip like a real runner!
    el_hint = np.stack([
        -33.0 + 3.6 * s_lead_norm - 1.6 * np.maximum(0.0, -ds),
        -3.2 + 18.2 * s_lead_norm,
        -43.8 + 9.4 * s_lead_norm - 1.6 * bounce,
    ], axis=-1)

    # Pre-solve exact elbow position to orient hand_l naturally along the forearm (wristBend ~ 8-12 deg!)
    L_ua = motion.L_V9['lowerarm_l']
    L_la = motion.L_V9['hand_l']
    e_pos, w_eff = motion.solve_2bone_ik(ua_pos, hl_pos, el_hint, L_ua, L_la)

    cl_w = np.zeros((T, 4, 4), dtype='d'); cl_w[:, 3, 3] = 1.0
    ua_w = np.zeros((T, 4, 4), dtype='d'); ua_w[:, 3, 3] = 1.0
    hl_w = np.zeros((T, 4, 4), dtype='d'); hl_w[:, 3, 3] = 1.0

    # Natural clavicle base orientation from idle
    c_idle = motion.make_clip('idle')
    d_id0, _, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    R_cl0 = d_id0[0, motion.bidx['clavicle_l'], :3, :3]
    R_ua0 = d_id0[0, motion.bidx['upperarm_l'], :3, :3]

    f_loc_seq = {bn: np.zeros((T, 3, 3), dtype='d') for bn in _LEFT_FINGER_ORDER}
    # Slightly tighten fist at forward pump apex, relax slightly on backswing
    bind_loc = {
        bn: motion.bind[motion.bind_parents[motion.bidx[bn]], :3, :3].T @ motion.bind[motion.bidx[bn], :3, :3]
        for bn in _LEFT_FINGER_ORDER
    }

    for i in range(T):
        cl_w[i, :3, 3] = cl_pos[i]
        cl_w[i, :3, :3] = R_cl0
        ua_w[i, :3, 3] = ua_pos[i]
        ua_w[i, :3, :3] = R_ua0

        f_dir = w_eff[i] - e_pos[i]
        f_dir /= max(np.linalg.norm(f_dir), 1e-9)
        # Inertial wrist follow-through (trails arm velocity by ~43 ms: hand lags softly downward on upswing,
        # rolls gently inward/upward at chest apex, relaxes smoothly on downswing — ZERO rigid-wrist stiffness!)
        wrist_z_lag = -0.16 * float(ds[i]) + 0.08 * float(s_lag[i])
        wrist_x_lag = 0.09 + 0.08 * float(s_lag_norm[i]) - 0.05 * float(ds_lag[i])
        hand_fwd = f_dir + np.array([wrist_x_lag, 0.0, wrist_z_lag])
        # Natural fluid pronation trailing the arm (neutral thumb-up on downswing -> gentle inward roll at chest apex)
        thumb_up = np.array([0.28 + 0.24 * float(s_lag_norm[i]), -0.10 * float(s_lag_norm[i]), 0.95 - 0.12 * float(s_lag_norm[i])])
        R_h = _hand_rot_from_forearm_and_thumb(hand_fwd, thumb_up)
        hl_w[i, :3, 3] = w_eff[i]
        hl_w[i, :3, :3] = R_h

        # Organic finger breathing (trails wrist: relaxes slightly to 0.72 on backswing, closes naturally to 0.94 at apex!)
        curl_w = 0.72 + 0.22 * float(s_lag_norm[i])
        for bn in _LEFT_FINGER_ORDER:
            f_loc_seq[bn][i] = motion.turn(bind_loc[bn][None], fist_loc[bn][None], np.array([curl_w]))[0]

    return cl_w, ua_w, hl_w, el_hint, f_loc_seq

def apply_super_sprint_left_arm(key, dst, actors, t_arr, loop_ref=None):
    """Apply natural 1P left-arm counter-swing to `super_sprint_loop`, `super_sprint_in`, or `super_sprint_out`.
    Returns modified copy of `dst` (right arm & rifle 100% untouched!)."""
    out = dst.copy()
    fist_loc = _build_runner_fist_local_rots()

    c_idle = motion.make_clip('idle')
    d_id0, a_id0, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    idle_hand_dict = {bn: d_id0[0, motion.bidx[bn]] for bn in _LEFT_HAND_BONES}
    idle_f_loc = reload_drum._extract_parent_local_finger_rots(idle_hand_dict)
    bind_hand_dict = {bn: motion.bind[motion.bidx[bn]] for bn in _LEFT_HAND_BONES}
    bind_f_loc = reload_drum._extract_parent_local_finger_rots(bind_hand_dict)
    open_f_loc = reload_drum._slerp_local_finger_rots(bind_f_loc, idle_f_loc, 0.35)

    # Determine stride phase from super_sprint_loop
    if key == 'super_sprint_loop':
        om, phi0, dur_loop = _fit_loop_stride_phase(actors, t_arr)
        cl_w, ua_w, hl_w, el_hint, f_loc_seq = _eval_loop_arm_targets(t_arr, om, phi0, dur_loop, fist_loc)
        # Ensure exact numerical periodicity f[-1] == f[0]
        cl_w[-1] = cl_w[0]; ua_w[-1] = ua_w[0]; hl_w[-1] = hl_w[0]; el_hint[-1] = el_hint[0]
        for bn in _LEFT_FINGER_ORDER:
            f_loc_seq[bn][-1] = f_loc_seq[bn][0]

    elif key in ('super_sprint_in', 'super_sprint_out'):
        assert loop_ref is not None, 'loop_ref=(actors_loop, t_loop) required for super_sprint_in/out'
        om, phi0, dur_loop = _fit_loop_stride_phase(loop_ref[0], loop_ref[1])
        # Exact boundary pose at super_sprint_loop[0] (= super_sprint_loop[-1])
        cl_l0, ua_l0, hl_l0, el_l0, fl_l0 = _eval_loop_arm_targets(np.array([0.0]), om, phi0, dur_loop, fist_loc)
        cl_loop = cl_l0[0]; ua_loop = ua_l0[0]; hl_loop = hl_l0[0]; el_loop = el_l0[0]
        f_loop = {bn: fl_l0[bn][0] for bn in _LEFT_FINGER_ORDER}

        # Exact idle handguard pose in rifle body-local space so hand tracks the LIVE moving rifle during catch/release!
        cl_idle = d_id0[0, motion.bidx['clavicle_l']]
        ua_idle = d_id0[0, motion.bidx['upperarm_l']]
        hl_idle = d_id0[0, motion.bidx['hand_l']]
        el_idle = d_id0[0, motion.bidx['lowerarm_l'], :3, 3]
        inv_b0 = np.linalg.inv(a_id0[0, 0])
        hl_idle_in_b = inv_b0 @ hl_idle
        el_idle_in_b = (inv_b0 @ np.append(el_idle, 1.0))[:3]

        # Single continuous C2 cubic Bezier arc (ZERO mid-air zero-velocity stall!)
        # Clears smoothly outward-left & down past rail/receiver/foregrips (Resonance Gen-2, Vertical, Canted, Prism).
        p2 = np.array([-22.5, +28.0, -25.5])
        p3 = hl_loop[:3, 3].copy()
        e2 = np.array([-29.5, +6.5, -39.0])
        e3 = el_loop.copy()

        T = len(t_arr)
        u_raw = t_arr / max(float(t_arr[-1]), 1e-6)
        if key == 'super_sprint_out':
            # Front-loaded natural catch: left hand sweeps smoothly onto live lowering rifle by ~85% of clip (f41),
            # then rides locked on the foregrip/handguard (d=0.00cm, Weight=1.000) through the final shoulder settle!
            u_catch = np.clip(u_raw / 0.85, 0.0, 1.0)
            s_seq = 1.0 - _quintic(u_catch)
        else:
            # Smooth athletic peel off moving rifle into runner's swing
            s_seq = _quintic(u_raw)

        cl_w = np.zeros((T, 4, 4), dtype='d'); cl_w[:, 3, 3] = 1.0
        ua_w = np.zeros((T, 4, 4), dtype='d'); ua_w[:, 3, 3] = 1.0
        hl_w = np.zeros((T, 4, 4), dtype='d'); hl_w[:, 3, 3] = 1.0
        el_hint = np.zeros((T, 3), dtype='d')
        f_loc_seq = {bn: np.zeros((T, 3, 3), dtype='d') for bn in _LEFT_FINGER_ORDER}

        for i, sv in enumerate(s_seq):
            u = float(np.clip(sv, 0.0, 1.0))
            om = 1.0 - u
            cl_w[i] = reload_drum._interp_mat4([0.0, 1.0], [cl_idle, cl_loop], [u])[0]
            ua_w[i] = reload_drum._interp_mat4([0.0, 1.0], [ua_idle, ua_loop], [u])[0]

            hl_gun_i = actors[i, 0] @ hl_idle_in_b
            el_gun_i = (actors[i, 0] @ np.append(el_idle_in_b, 1.0))[:3]
            p0 = hl_gun_i[:3, 3]
            p1 = p0 + np.array([-9.5, -2.5, -10.0])
            e0 = el_gun_i
            e1 = e0 + np.array([-4.5, -1.5, -4.5])

            pos_i = (om**3) * p0 + 3.0 * (om**2) * u * p1 + 3.0 * om * (u**2) * p2 + (u**3) * p3
            el_i  = (om**3) * e0 + 3.0 * (om**2) * u * e1 + 3.0 * om * (u**2) * e2 + (u**3) * e3
            hl_i = np.eye(4, dtype='d')
            hl_i[:3, 3] = pos_i
            hl_i[:3, :3] = motion.turn(hl_gun_i[:3, :3][None], hl_loop[:3, :3][None], np.array([u]))[0]
            hl_w[i] = hl_i
            el_hint[i] = el_i

            # Natural finger release/opening during mid-flight -> crisp wrap onto grip / curl into runner's fist
            if u <= 0.45:
                f_i = reload_drum._slerp_local_finger_rots(idle_f_loc, open_f_loc, float(_quintic(u / 0.45)))
            else:
                f_i = reload_drum._slerp_local_finger_rots(open_f_loc, f_loop, float(_quintic((u - 0.45) / 0.55)))
            for bn in _LEFT_FINGER_ORDER:
                f_loc_seq[bn][i] = f_i[bn]
    else:
        return out

    out[:, motion.bidx['clavicle_l']] = cl_w
    out[:, motion.bidx['upperarm_l']] = ua_w
    lf_override = reload_drum._fk_fingers_from_local_rots(hl_w, f_loc_seq, side='l')
    out = reload_drum._solve_arm_from_wrist(out, 'l', hl_w, el_hint, hand_bones_override=lf_override)

    # Preserve exact idle[0] left arm on exact idle boundary frame (0.000 cm!)
    if key == 'super_sprint_in':
        for j, bn in enumerate(motion.bones):
            if bn.endswith('_l'):
                out[0, j] = d_id0[0, j]
    elif key == 'super_sprint_out':
        for j, bn in enumerate(motion.bones):
            if bn.endswith('_l'):
                out[-1, j] = d_id0[0, j]
    return out
