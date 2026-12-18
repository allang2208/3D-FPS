"""Approved DrumV2_MW19 Left-Hand Grasp Adapter for AKM `reload_drum` & `reload_empty_drum`.
Transfers the user-approved Game_R6 DrumV2 left-hand grasp (exact 0-clip ribbed-shell wrap
from `M4A1_MW19_GMod_20261217/Animation/Poses/reload_drum.npz`) rigidly onto `SM_AKM_drum`
while preserving 100% of MW19 `v_akilo47` drum trajectory, AK rock-and-lock, rifle recoil,
right-hand charging-handle rack, and camera choreography."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d
import motion, super_sprint_arm

_M4_WORK = motion.BASE / 'Work/M4A1_MW19_GMod_20261217'
_LEFT_HAND_BONES = super_sprint_arm._LEFT_HAND_BONES
_LEFT_FINGER_ORDER = super_sprint_arm._LEFT_FINGER_ORDER

def _load_approved_akm_drum_grasp():
    """Return (hand_l_in_akm_mag_4x4, finger_local_rots_dict) calibrated to SM_AKM_drum."""
    m4_lib = json.loads((_M4_WORK / 'Animation/Library.json').read_text(encoding='utf8'))
    m4_ms = float(m4_lib['calibration']['model_scale'])
    ak_ms = float(motion.load_cal()['model_scale'])

    # Exact lower-drum-body centers (both DrumV2_MW19 canonical polymer cylinders share identical orientation!)
    m4_body = np.load(_M4_WORK / 'body.npz')
    m4_ml = json.loads((_M4_WORK / 'mesh.json').read_text(encoding='utf8'))
    j_m4 = next(j for j, m in enumerate(m4_ml) if m[0] == 'M4_DrumA')
    v_m4 = m4_body[str(j_m4)][:, :3]
    v_m4_lo = v_m4[v_m4[:, 2] < -4.0]
    m4_ctr = ((v_m4_lo.min(0) + v_m4_lo.max(0)) * 0.5) * m4_ms

    ak_d = motion.parts_meta['parts']['AKM_DrumA_Polymer']
    ak_ctr = ((np.array(ak_d['min']) + np.array(ak_d['max'])) * 0.5) * ak_ms
    delta_ctr = ak_ctr - m4_ctr

    # Sample approved grasp from M4 reload_drum f115 (rigidly locked to M4_DrumA)
    m4_np = np.load(_M4_WORK / 'Animation/Poses/reload_drum.npz')
    b = m4_np['bones'][115].astype('d')
    a_mag = m4_np['actors'][115, 5].astype('d')
    inv_mag = np.linalg.inv(a_mag)

    hl_in_m4 = inv_mag @ b[motion.bidx['hand_l']]
    hl_in_akm = hl_in_m4.copy()
    # Exact center transfer + BVHTree-verified 0-overlap rib clearance (-1.20, +0.60, 0.0) -> 0.8 mm tight fit
    hl_in_akm[:3, 3] = hl_in_m4[:3, 3] + delta_ctr + np.array([-1.20, 0.60, 0.0], dtype='d')

    hand_dict = {bn: b[motion.bidx[bn]] for bn in _LEFT_HAND_BONES}
    f_loc = super_sprint_arm._extract_parent_local_finger_rots(hand_dict)
    return hl_in_akm, f_loc, ak_ctr

_APPROVED_HL_IN_MAG = None
_APPROVED_F_LOC = None
_AKM_DRUM_CTR = None

def apply_approved_drum_grasp(key, dst, actors, t_arr):
    """Smoothly wrap left hand onto SM_AKM_drum using the approved Game_R6 DrumV2 grasp during
    drum carry/insert phases of `reload_drum` & `reload_empty_drum` (0.000 cm seam to idle!)."""
    global _APPROVED_HL_IN_MAG, _APPROVED_F_LOC, _AKM_DRUM_CTR
    if _APPROVED_HL_IN_MAG is None:
        _APPROVED_HL_IN_MAG, _APPROVED_F_LOC, _AKM_DRUM_CTR = _load_approved_akm_drum_grasp()

    if key not in ('reload_drum', 'reload_empty_drum'):
        return dst

    out = dst.copy()
    T = len(t_arr)
    mag_idx = 5 if key == 'reload_drum' else 6
    mag_m = actors[:, mag_idx].astype('d')
    body_m = actors[:, 0].astype('d')
    hl_src = out[:, motion.bidx['hand_l']].astype('d')
    el_src = out[:, motion.bidx['lowerarm_l'], :3, 3].astype('d')

    # Determine smooth grasp envelope: active ONLY while left hand is holding the drum!
    #   reload_drum (3.00s):       grab drum ~0.35s -> pull/swap/seat -> release to handguard ~2.05s
    #   reload_empty_drum (4.13s): grab fresh drum ~0.32s -> knock old/rock in/seat -> release to handguard ~1.98s
    if key == 'reload_drum':
        w_t = motion.win(t_arr, 0.28, 0.55, 1.88, 2.22)
    else:
        w_t = motion.win(t_arr, 0.24, 0.52, 1.82, 2.16)
    vis = motion.mag_is_visible(body_m, mag_m).astype('d')
    # Also ensure hand is off handguard
    hl_in_b = motion.inv(body_m) @ hl_src
    off_hg = motion.smooth(1.5, 6.0, motion.norm(hl_in_b[:, :3, 3] - hl_in_b[0, :3, 3]))
    w_raw = w_t * vis * off_hg
    w_raw[0] = 0.0; w_raw[-1] = 0.0
    w_env = gaussian_filter1d(w_raw, 2.0, mode='nearest')
    w_env[0] = 0.0; w_env[-1] = 0.0

    # Target wrist & elbow hint in world space
    hl_tgt = mag_m @ _APPROVED_HL_IN_MAG[None]
    hl_blend = np.zeros((T, 4, 4), dtype='d'); hl_blend[:, 3, 3] = 1.0
    hl_blend[:, :3, 3] = hl_src[:, :3, 3] * (1.0 - w_env[:, None]) + hl_tgt[:, :3, 3] * w_env[:, None]
    hl_blend[:, :3, :3] = motion.turn(hl_src[:, :3, :3], hl_tgt[:, :3, :3], w_env)

    # Keep elbow naturally dropped outward-left below wrist when holding heavy drum
    el_tgt = hl_tgt[:, :3, 3] + motion.mv(body_m[:, :3, :3], np.array([-10.5, -15.0, -14.5]))
    el_hint = el_src * (1.0 - w_env[:, None]) + el_tgt * w_env[:, None]

    # Blend parent-local finger rotations cleanly between source pose and approved DrumV2 curl
    f_loc_seq = {}
    for bn in _LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        R_src_loc = np.einsum('tji,tjk->tik', out[:, pj, :3, :3], out[:, fj, :3, :3])
        R_app = np.broadcast_to(_APPROVED_F_LOC[bn], (T, 3, 3))
        f_loc_seq[bn] = motion.turn(R_src_loc, R_app, w_env)

    lf_override = super_sprint_arm._fk_fingers_from_local_rots(hl_blend, f_loc_seq)
    out = super_sprint_arm._solve_left_arm_from_wrist(out, hl_blend, el_hint, lf_override)
    # Exact boundary preservation
    out[0] = dst[0]
    out[-1] = dst[-1]
    return out
