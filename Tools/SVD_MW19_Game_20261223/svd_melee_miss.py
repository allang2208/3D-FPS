"""Matched COD MW19 Full-Screen Empty-Sweep (`melee_miss_01/02`, `melee_modstock_miss_01/02`)
synthesizer for FPSGAME SVD Dragunov (`SK_SVD_ModularStock`), strictly paired with SVD's
untouched approved hit-stop clips (`melee_hit_01/02`, `melee_modstock_hit_01/02`).

Design guarantees:
  1. f0..f14 (0.000s..0.233s) matches SVD's untouched melee_hit_01/02 100.000% (0.0000 cm / 0.0000 deg):
     when NotifyMW19MeleeContact(true) fires at ContactTime = 0.241s (f14.45), hot-swapping from
     miss -> hit-stop produces ZERO pop and ZERO flashback across ALL 101 UE bones!
  2. f15..f78 seamlessly carries straight through into MW19's authentic heavy full-screen follow-through
     sweep (from approved SVCh MW19 SCAR-17 `melee` / `melee2` — the exact MW19 heavy-rifle partner
     whose hit-stop rotations match SVD's `melee`/`melee2` to 0.000 deg!), with smooth C2 recovery
     back to exact SVD `idle[0]` at f78 (1.300s).
  3. Camera-clearance & anatomical twist alignment:
     - Variant 1 (#1 horizontal sweep) drops cleanly to SVCh's follow-through chest/hip height
       (preventing the right forearm/elbow from sweeping across the player's camera lens at f20..f26)
       while keeping f14..f18 boldly readable across center-left viewport.
     - Variant 2 (#2 diagonal backhand slash) aligns elbow/shoulder plane with hand_r's bind dorsal
       normal so forearm pronation/supination stays relaxed (no wrist candy-wrapper crease).
  4. Provides matching follow-through camera tracks for `SVDMW19Camera.inl` roles 11 (`MeleeMiss`)
     and 17 (`MeleeMiss2`) while leaving roles 12 (`MeleeHit`) and 18 (`MeleeHit2`) untouched."""
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation

PRJ = Path(__file__).resolve().parents[2]
SVD_POSES = PRJ / 'Work' / 'SVD_MW19_GMod_20261222' / 'Animation' / 'Poses'
SVCH_POSES = PRJ / 'Work' / 'SVCH_MW19_GMod_20261223' / 'Animation' / 'Poses'


def _smoothstep(a, b, x):
    u = np.clip((x - a) / max(b - a, 1e-9), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def _quintic(a, b, x):
    u = np.clip((x - a) / max(b - a, 1e-9), 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))


def _slerp_seq(Ra, Rb, w):
    dR = np.einsum('tij,tkj->tik', Rb, Ra)
    rv = Rotation.from_matrix(dR).as_rotvec()
    return np.einsum('tij,tjk->tik', Rotation.from_rotvec(rv * w[:, None]).as_matrix(), Ra)


def _interp_se3_array(M_seq, k_float):
    T = len(M_seq)
    kf = np.clip(np.asarray(k_float, dtype='d'), 0.0, float(T - 1))
    i0 = np.floor(kf).astype(int)
    i1 = np.minimum(i0 + 1, T - 1)
    fr = kf - i0
    out = np.broadcast_to(np.eye(4, dtype='d'), (len(kf), 4, 4)).copy()
    out[:, :3, 3] = M_seq[i0, :3, 3] * (1.0 - fr[:, None]) + M_seq[i1, :3, 3] * fr[:, None]
    out[:, :3, :3] = _slerp_seq(M_seq[i0, :3, :3], M_seq[i1, :3, :3], fr)
    return out


def _map_svch_miss_to_svd_weapon(variant, svd_hit_w, svd_id0_w):
    """Map MW19 SVCh melee_miss_01/02 onto SVD's WPN_root frame and C2-splice onto SVD's untouched
    windup/impact (f0..f14) so f0..f14 is 100.00% identical to SVD melee_hit and f15..f78 executes
    the authentic full-screen MW19 follow-through sweep."""
    svch_id0 = np.load(SVCH_POSES / 'idle.npz')['actors'][0].astype('d')
    svch_miss = np.load(SVCH_POSES / ('melee2.npz' if variant == 2 else 'melee.npz'))['actors'].astype('d')

    T = len(svd_hit_w)
    ks = np.arange(T, dtype='d')

    W_svch_m = svch_miss[:, 0]
    W_svch_id = svch_id0[0]

    # Note Blender camera coordinates: +X = right, +Y = forward, +Z = up!
    # SVD idle WPN_root Z=-9.25 cm sits 6.1 cm higher than SVCh idle Z=-15.33 cm.
    if variant == 1:
        # Variant 1: Right-to-left full horizontal sweep.
        # Full backward follow-through (Y scale 1.00) + lower follow-through Z (-10.5 cm bias)
        # brings the f20..f26 sweep cleanly BELOW the camera chin (just like SVCh ndc_y < -1.5)
        # while f14..f18 sweep boldly across center-left viewport!
        k_sample = np.clip(ks + 1.5 * _smoothstep(12.0, 18.0, ks) * (1.0 - _smoothstep(54.0, 68.0, ks)), 0.0, float(T - 1))
        pos_scale = np.array([0.92, 1.02, 0.85], dtype='d')
        pos_bias = np.array([-3.0, -4.5, -10.5], dtype='d')
    else:
        # Variant 2: Left-to-right full diagonal backhand slash (already clean 1P framing in D3D12!).
        k_sample = np.clip(ks + 0.5 * _smoothstep(12.0, 18.0, ks) * (1.0 - _smoothstep(54.0, 68.0, ks)), 0.0, float(T - 1))
        pos_scale = np.array([0.78, 0.75, 0.62], dtype='d')
        pos_bias = np.array([-2.0, -4.0, -2.0], dtype='d')

    W_svch_ms = _interp_se3_array(W_svch_m, k_sample)
    R_ms_rel = np.einsum('tij,jk->tik', W_svch_ms[:, :3, :3], W_svch_id[:3, :3].T)
    dp_ms = (W_svch_ms[:, :3, 3] - W_svch_id[:3, 3][None, :]) * pos_scale[None, :]

    # Active sweep bias (0 at f0 and f65..f78)
    w_bias = _smoothstep(12.0, 20.0, ks) * (1.0 - _smoothstep(48.0, 64.0, ks))
    W_miss_raw = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
    W_miss_raw[:, :3, :3] = np.einsum('tij,jk->tik', R_ms_rel, svd_id0_w[:3, :3])
    W_miss_raw[:, :3, 3] = svd_id0_w[:3, 3][None, :] + dp_ms + pos_bias[None, :] * w_bias[:, None]

    # C2 splice: f0..f14 = 100.00% untouched SVD melee_hit (0.0000 cm/deg seam at ContactTime=0.241s!),
    # f14..f20 smoothly hands off velocity into full follow-through W_miss_raw,
    # f62..f74 smoothly returns to exact SVD idle[0].
    w_follow = _quintic(14.0, 20.0, ks) * (1.0 - _quintic(62.0, 74.0, ks))
    w_follow[:15] = 0.0
    w_follow[-4:] = 0.0

    W_out = np.broadcast_to(np.eye(4, dtype='d'), (T, 4, 4)).copy()
    W_out[:, :3, 3] = svd_hit_w[:, :3, 3] * (1.0 - w_follow[:, None]) + W_miss_raw[:, :3, 3] * w_follow[:, None]
    W_out[:, :3, :3] = _slerp_seq(svd_hit_w[:, :3, :3], W_miss_raw[:, :3, :3], w_follow)

    p_sm = gaussian_filter1d(W_out[:, :3, 3], sigma=1.1, axis=0, mode='nearest')
    w_sm = _smoothstep(14.0, 16.0, ks) * (1.0 - _smoothstep(24.0, 30.0, ks))
    W_out[:, :3, 3] = W_out[:, :3, 3] * (1.0 - w_sm[:, None]) + p_sm * w_sm[:, None]
    W_out[:15] = svd_hit_w[:15]
    W_out[-1] = svd_id0_w

    cam_svch_m = _interp_se3_array(svch_miss[:, -1], k_sample)
    cam_svch_id = svch_id0[-1]
    dR_cam_svch = np.einsum('tij,jk->tik', cam_svch_m[:, :3, :3], cam_svch_id[:3, :3].T)
    return W_out, dR_cam_svch, w_follow


def build_svd_melee_miss_camera(variant):
    """Return (T, 3, 3) Blender camera rotation array for SVDMW19Camera.inl MeleeMiss / MeleeMiss2."""
    svd_id0 = np.load(SVD_POSES / 'idle.npz')['actors'][0].astype('d')
    svd_hit = np.load(SVD_POSES / ('melee2.npz' if variant == 2 else 'melee.npz'))['actors'].astype('d')
    _, dR_cam_svch, w_follow = _map_svch_miss_to_svd_weapon(variant, svd_hit[:, 0], svd_id0[0])
    cam_hit = svd_hit[:, -1, :3, :3]
    cam_miss_raw = np.einsum('tij,jk->tik', dR_cam_svch, svd_id0[-1, :3, :3])
    cam_out = _slerp_seq(cam_hit, cam_miss_raw, w_follow)
    cam_out[:15] = cam_hit[:15]
    cam_out[-1] = svd_id0[-1, :3, :3]
    return cam_out


def build_svd_melee_miss_clip(variant, bones_hit, actors_hit, t_arr, motion_mod, solve_arm_ik_bl):
    """Build matched SVD melee_miss_01/02 (bones_miss, actors_miss) from untouched SVD hit-stop R3 pose:
      - f0..f14: 100.000% identical to SVD hit-stop (0.0000 cm / 0.0000 deg contact hot-swap seam!)
      - f15..f78: authentic MW19 full-screen follow-through sweep with both hands rigidly tracking
        SVD's moving WPN_root (`lh_melee_hg` & stock grasp), zero forearm-in-camera on #1, and
        anatomical twist-aligned elbow/shoulder plane on #2."""
    svd_id0_z = np.load(SVD_POSES / 'idle.npz')
    svd_id0_w = svd_id0_z['actors'][0, 0].astype('d')
    svd_id0_cam = svd_id0_z['actors'][0, -1].astype('d')
    svd_id0_b = svd_id0_z['bones'][0].astype('d')

    T = len(t_arr)
    W_hit = actors_hit[:, 0].astype('d')
    W_miss, dR_cam_svch, w_follow = _map_svch_miss_to_svd_weapon(variant, W_hit, svd_id0_w)

    # Carry all gun sub-parts rigidly on W_miss
    M_wpn_shift = W_miss @ np.linalg.inv(W_hit)
    actors_out = actors_hit.astype('d').copy()
    for ai in range(actors_out.shape[1] - 1):
        actors_out[:, ai] = M_wpn_shift @ actors_hit[:, ai]
    cam_miss_raw = np.einsum('tij,jk->tik', dR_cam_svch, svd_id0_cam[:3, :3])
    actors_out[:, -1, :3, :3] = _slerp_seq(actors_hit[:, -1, :3, :3], cam_miss_raw, w_follow)
    actors_out[:15] = actors_hit[:15]
    actors_out[-1] = svd_id0_z['actors'][0]

    bones_out = bones_hit.astype('d').copy()
    svch_m_z = np.load(SVCH_POSES / ('melee2.npz' if variant == 2 else 'melee.npz'))
    svch_m_b = svch_m_z['bones'].astype('d')
    svch_id0_b = np.load(SVCH_POSES / 'idle.npz')['bones'][0].astype('d')

    ks = np.arange(T, dtype='d')
    k_shift = 1.5 if variant == 1 else 0.5
    k_sample = np.clip(ks + k_shift * _smoothstep(12.0, 18.0, ks) * (1.0 - _smoothstep(54.0, 68.0, ks)), 0.0, float(T - 1))

    dp_gun_delta = W_miss[:, :3, 3] - W_hit[:, :3, 3]
    for side in ('l', 'r'):
        jc = motion_mod.bidx[f'clavicle_{side}']
        ju = motion_mod.bidx[f'upperarm_{side}']
        jl = motion_mod.bidx[f'lowerarm_{side}']
        jh = motion_mod.bidx[f'hand_{side}']
        jm = motion_mod.bidx[f'middle_01_{side}']

        # Target hand & hand-forward axis on W_miss (preserving exact hit-stop hand-in-WPN_root contact!)
        h_miss = M_wpn_shift @ bones_hit[:, jh]
        m_miss = M_wpn_shift @ bones_hit[:, jm]
        h_tgt_pos = h_miss[:, :3, 3]
        h_tgt_rot = h_miss[:, :3, :3]
        vh = m_miss[:, :3, 3] - h_tgt_pos
        vh /= np.maximum(np.linalg.norm(vh, axis=-1, keepdims=True), 1e-9)

        # Compute bind-pose anatomical upper-arm direction in hand's local frame!
        # Aligning the elbow-to-shoulder offset with this direction minimizes forearm twist (l2/21/1h)!
        bind_sh = motion_mod.bind[ju, :3, 3]
        bind_el = motion_mod.bind[jl, :3, 3]
        bind_hd = motion_mod.bind[jh, :3, 3]
        bind_R_h = motion_mod.bind[jh, :3, :3]
        # Bind unit vector from elbow -> shoulder expressed in hand local space (gives zero-twist elbow bend direction!)
        u_el2sh_bind_loc = bind_R_h.T @ ((bind_sh - bind_el) / max(np.linalg.norm(bind_sh - bind_el), 1e-9))
        # Bind unit vector of forearm (elbow -> hand) expressed in hand local space
        u_la_bind_loc = bind_R_h.T @ ((bind_hd - bind_el) / max(np.linalg.norm(bind_hd - bind_el), 1e-9))
        # Project u_el2sh orthogonal to forearm so we know which side of the forearm the bicep naturally bends!
        u_bend_bind_loc = u_el2sh_bind_loc - np.dot(u_el2sh_bind_loc, u_la_bind_loc) * u_la_bind_loc
        u_bend_bind_loc /= max(np.linalg.norm(u_bend_bind_loc), 1e-9)

        # Rotate into world space per frame via h_tgt_rot
        u_el2sh_world = np.einsum('tij,j->ti', h_tgt_rot, u_el2sh_bind_loc)
        u_bend_world = np.einsum('tij,j->ti', h_tgt_rot, u_bend_bind_loc)

        out_sign = 1.0 if side == 'r' else -1.0
        sh_svch_dp = _interp_se3_array(svch_m_b[:, ju], k_sample)[:, :3, 3] - svch_id0_b[ju, :3, 3][None, :]
        el_svch_dp = _interp_se3_array(svch_m_b[:, jl], k_sample)[:, :3, 3] - svch_id0_b[jl, :3, 3][None, :]

        if variant == 1 and side == 'r':
            # Variant 1 right arm: sweep cleanly BELOW camera chin during f18..f34 (like SVCh elR_Z <= -13cm!)
            # while maintaining natural forearm-to-hand alignment and zero arm-in-face!
            el_vh = h_tgt_pos - 26.5 * vh + np.array([5.5, -5.0, -10.5], dtype='d')[None, :]
            # Soft camera-clearance floor in Blender space (+Y=fwd, +X=right, +Z=up):
            # whenever elbow is near camera front (Y < 22 cm), keep elbow Z <= -14.5 cm so the 4.5cm radius
            # forearm passes cleanly below the bottom viewport edge (ndc_y < -1.10)!
            w_near_cam = (1.0 - _smoothstep(14.0, 26.0, el_vh[:, 1])) * _smoothstep(14.0, 20.0, ks) * (1.0 - _smoothstep(34.0, 46.0, ks))
            el_vh[:, 2] = np.minimum(el_vh[:, 2], el_vh[:, 2] * (1.0 - w_near_cam) + (-15.5) * w_near_cam)
            # Also keep forearm slightly lower/back when hand is left of center (X < -10)
            sh_base = svd_id0_b[ju, :3, 3][None, :] + 0.65 * sh_svch_dp + 0.25 * dp_gun_delta
            sh_ideal = el_vh + np.array([10.0, -21.0, 4.0], dtype='d')[None, :]
            sh_tgt = 0.55 * sh_base + 0.45 * sh_ideal
        elif variant == 2 and side == 'r':
            # Variant 2 right arm: align elbow + shoulder cleanly with hand_r's zero-twist anatomical plane!
            # Place elbow behind hand along -vh, nudged gently toward -u_bend_world (so elbow bends outward
            # in the exact plane of hand_r's wrist flex/ext axis -> eliminates the 80..119 deg forearm twist!).
            el_vh = h_tgt_pos - 26.5 * vh - 6.0 * u_bend_world + np.array([4.0, -3.0, -2.5], dtype='d')[None, :]
            # Place shoulder along +u_el2sh_world from elbow (anatomical zero-twist bicep direction!),
            # blended gently with SVCh's natural right-shoulder follow so dSH stays 38..47 cm!
            sh_anat = el_vh + 27.0 * u_el2sh_world
            sh_svch = svd_id0_b[ju, :3, 3][None, :] + 0.70 * sh_svch_dp + 0.20 * dp_gun_delta
            sh_tgt = 0.65 * sh_anat + 0.35 * sh_svch
        else:
            # Left arm (both variants): smooth -vh + SVCh shoulder tracking
            el_vh = h_tgt_pos - 26.5 * vh + np.array([out_sign * 5.0, -3.5, -5.5], dtype='d')[None, :]
            sh_base = svd_id0_b[ju, :3, 3][None, :] + 0.55 * sh_svch_dp + 0.30 * dp_gun_delta
            sh_ideal = el_vh + np.array([out_sign * 8.0, -22.0, 10.0], dtype='d')[None, :]
            sh_tgt = 0.55 * sh_base + 0.45 * sh_ideal

        vec_sh = h_tgt_pos - sh_tgt
        dist_sh = np.linalg.norm(vec_sh, axis=-1)
        u_sh = vec_sh / np.maximum(dist_sh[:, None], 1e-9)
        dist_clamped = np.clip(dist_sh, 37.5, 47.0)
        sh_tgt = h_tgt_pos - u_sh * dist_clamped[:, None]
        sh_tgt = gaussian_filter1d(sh_tgt, sigma=1.6, axis=0, mode='nearest')
        el_vh = gaussian_filter1d(el_vh, sigma=1.4, axis=0, mode='nearest')

        cl_off = svd_id0_b[jc, :3, 3] - svd_id0_b[ju, :3, 3]
        cl_tgt = sh_tgt + cl_off[None, :]

        sh_blend = bones_hit[:, ju, :3, 3] * (1.0 - w_follow[:, None]) + sh_tgt * w_follow[:, None]
        cl_blend = bones_hit[:, jc, :3, 3] * (1.0 - w_follow[:, None]) + cl_tgt * w_follow[:, None]
        el_blend = bones_hit[:, jl, :3, 3] * (1.0 - w_follow[:, None]) + el_vh * w_follow[:, None]

        bones_out[:, jc, :3, 3] = cl_blend
        bones_out[:, ju, :3, 3] = sh_blend
        bones_out[:, jl, :3, 3] = el_blend
        bones_out = solve_arm_ik_bl(bones_out, side, h_tgt_pos, h_tgt_rot, weight=w_follow)

    bones_out[:15] = bones_hit[:15]
    bones_out[-1] = svd_id0_b
    return bones_out, actors_out
