"""Watertight 3D SDF-Verified Left-Hand Magazine Grasp Adapter for ALL 8 SVD Reload Clips:
  - 10-rd Factory Steel Mag (`SVD_MagA`/`SVD_MagB`): `reload`, `reload_empty`, `reload_fast`, `reload_fast_empty`
  - 20-rd Extended Mag (`SVD_ExtMagA`/`SVD_ExtMagB`): `reload_xmag`, `reload_xmag_empty`, `reload_xmag_fast`, `reload_xmag_fast_empty`

Seeded directly from the user-approved SVD irregular-magazine left-hand wrap
(`SourceAssets/SVDReloadLeftArm20260925/Blends/SVD_base_reload_LeftArm.blend` frame 220),
converted to exact fixed-bone-length UE5 V9 bare arms (0.000% stretch) and SDF-optimized
for zero stamped-steel wall penetration + receiver/magwell clearance (`approved_mag_grasp_v9.json`)."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d
import motion
import super_sprint_arm

_LEFT_HAND_BONES = super_sprint_arm._LEFT_HAND_BONES
_LEFT_FINGER_ORDER = super_sprint_arm._LEFT_FINGER_ORDER

_GRASP_CACHE = None


def _load_grasp_profiles():
    global _GRASP_CACHE
    if _GRASP_CACHE is not None:
        return _GRASP_CACHE
    p = motion.WORK / 'approved_mag_grasp_v9.json'
    raw = json.loads(p.read_text(encoding='utf8'))
    out = {}
    for prof_key in ('mag10', 'mag20'):
        d = raw[prof_key]
        hl = np.array(d['hand_l_in_mag'], dtype='d')
        fl = {bn: np.array(m, dtype='d') for bn, m in d['finger_locals'].items()}
        out[prof_key] = (hl, fl)
    _GRASP_CACHE = out
    return _GRASP_CACHE


# (held_actor_idx, grasp_profile_key, [(t_in0, t_in1, t_out0, t_out1), ...])
_CLIP_SPECS = {
    'reload': (
        4, 'mag10',
        [(0.42, 0.56, 1.16, 1.26), (1.40, 1.52, 2.38, 2.58)],
    ),
    'reload_empty': (
        4, 'mag10',
        [(0.42, 0.56, 0.84, 0.96), (1.50, 1.60, 2.38, 2.56)],
    ),
    'reload_fast': (
        5, 'mag10',
        [(0.36, 0.45, 1.56, 1.72)],
    ),
    'reload_fast_empty': (
        5, 'mag10',
        [(0.36, 0.45, 1.56, 1.70)],
    ),
    'reload_xmag': (
        6, 'mag20',
        [(0.42, 0.56, 1.16, 1.26), (1.40, 1.52, 2.38, 2.58)],
    ),
    'reload_xmag_empty': (
        6, 'mag20',
        [(0.42, 0.56, 0.84, 0.96), (1.50, 1.60, 2.38, 2.56)],
    ),
    'reload_xmag_fast': (
        7, 'mag20',
        [(0.36, 0.45, 1.56, 1.72)],
    ),
    'reload_xmag_fast_empty': (
        7, 'mag20',
        [(0.36, 0.45, 1.56, 1.70)],
    ),
}


def _win(t, a, b, c, d):
    return motion.smooth(a, b, t) * (1.0 - motion.smooth(c, d, t))


def apply_svd_mag_grasp(key, dst, actors, t_arr):
    """Apply zero-clipping SDF-calibrated left-hand magazine grasp across all 8 SVD reload clips.
    Preserves exact 0.000 cm start/end idle seams, empty-mag throw release, and bolt-rack phases."""
    if key not in _CLIP_SPECS:
        return dst

    profiles = _load_grasp_profiles()
    mag_idx, prof_key, windows = _CLIP_SPECS[key]
    hl_in_mag, f_loc_app = profiles[prof_key]

    out = dst.copy()
    T = len(t_arr)
    mag_m = actors[:, mag_idx].astype('d')
    body_m = actors[:, 0].astype('d')
    hl_src = out[:, motion.bidx['hand_l']].astype('d')
    el_src = out[:, motion.bidx['lowerarm_l'], :3, 3].astype('d')

    # Build smooth C2 temporal envelope across active magazine-holding phases
    w_raw = np.zeros(T, dtype='d')
    for a, b, c, d in windows:
        w_raw = np.maximum(w_raw, _win(t_arr, a, b, c, d))
    w_raw[0] = 0.0
    w_raw[-1] = 0.0
    w_env = gaussian_filter1d(w_raw, 1.4, mode='nearest')
    w_env[0] = 0.0
    w_env[-1] = 0.0
    # Re-pin interior plateaus strictly to 1.000 so held-mag frames have ZERO drift!
    for a, b, c, d in windows:
        plat = (t_arr >= b + 0.03) & (t_arr <= c - 0.03)
        w_env[plat] = 1.0

    # Target wrist transform rigidly locked to the held SVD magazine (10-rd or 20-rd)
    hl_tgt = mag_m @ hl_in_mag[None]
    hl_blend = np.zeros((T, 4, 4), dtype='d')
    hl_blend[:, 3, 3] = 1.0
    hl_blend[:, :3, 3] = hl_src[:, :3, 3] * (1.0 - w_env[:, None]) + hl_tgt[:, :3, 3] * w_env[:, None]
    hl_blend[:, :3, :3] = motion.turn(hl_src[:, :3, :3], hl_tgt[:, :3, :3], w_env)

    # Anatomically natural, rock-steady elbow pole anchored in rifle/world frame (zero whip during fast mag flicks!)
    el_body_off = motion.mv(body_m[:, :3, :3], np.array([-10.5, -16.5, -13.5], dtype='d'))
    el_tgt_raw = hl_tgt[:, :3, 3] + el_body_off
    el_tgt = gaussian_filter1d(el_tgt_raw, 2.2, axis=0, mode='nearest')
    el_hint = el_src * (1.0 - w_env[:, None]) + el_tgt * w_env[:, None]

    # Blend parent-local finger rotations cleanly between MW19 source pose and SDF-verified mag grasp
    f_loc_seq = {}
    for bn in _LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        R_src_loc = np.einsum('tji,tjk->tik', out[:, pj, :3, :3], out[:, fj, :3, :3])
        R_app = np.broadcast_to(f_loc_app[bn], (T, 3, 3))
        f_loc_seq[bn] = motion.turn(R_src_loc, R_app, w_env)

    lf_override = super_sprint_arm._fk_fingers_from_local_rots(hl_blend, f_loc_seq)
    out = super_sprint_arm._solve_left_arm_from_wrist(out, hl_blend, el_hint, lf_override)

    # Exact 0.0000 cm state-boundary preservation
    out[0] = dst[0]
    out[-1] = dst[-1]
    return out
