"""Approved Game_R6 DrumV2 Left-Hand Grasp Adapter for QJB-201 `reload_drum` & `reload_empty_drum`.
Transfers the user-approved Game_R6 DrumV2 0-clip left-hand wrap from archived
`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKM_MW19_20261218/R1/Animation/Poses/reload_drum.npz`
rigidly onto QJB-201 `LMG201_Drum75`!"""
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
import motion, charge_rack

_AKM_DRUM_NPZ = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKM_MW19_20261218\R1\Animation\Poses\reload_drum.npz")
_APPROVED = None


def _load_approved_drum_grasp():
    z = np.load(_AKM_DRUM_NPZ)
    # Sample mid-carry frame f=55 where left hand is rigidly wrapped around the drum cylinder!
    f = 55
    b = z["bones"][f].astype("d")
    a_mag = z["actors"][f, 5].astype("d")  # WPN_SOCKET_Magazine (drum frame)
    hl_in_akm = np.linalg.inv(a_mag) @ b[motion.bidx["hand_l"]]
    # Measure QJB-201 drum center vs AKM drum center (~(0, +4.0, -10.5) cm in gun-local)
    qjb_d = motion.parts_meta["parts"]["LMG201_Drum75"]
    qjb_ctr = 0.5 * (np.array(qjb_d["min"], dtype="d") + np.array(qjb_d["max"], dtype="d"))
    akm_est_ctr = np.array([0.0, 7.8, -10.2], dtype="d")
    hl_in_qjb = hl_in_akm.copy()
    # Exact center transfer + visual-plate-calibrated palm wrap onto QJB-201 ribbed drum shell!
    hl_in_qjb[:3, 3] = hl_in_akm[:3, 3] + (qjb_ctr - akm_est_ctr) + np.array([2.35, -0.55, 0.80], dtype="d")
    f_loc = charge_rack._extract_local_rots(b, "l")
    return hl_in_qjb, f_loc


def apply_approved_drum_grasp(key, dst, actors, t_arr):
    global _APPROVED
    if key not in ("reload_drum", "reload_empty_drum"):
        return dst
    if _APPROVED is None:
        _APPROVED = _load_approved_drum_grasp()
    hl_in_drum, f_loc = _APPROVED

    out = dst.copy()
    T = len(t_arr)
    drum_idx = motion.PART_IDX["LMG201_Drum75" if key == "reload_drum" else "New_LMG201_Drum75"]
    drum_m = actors[:, drum_idx].astype("d")
    body_m = actors[:, 0].astype("d")
    hl_src = out[:, motion.bidx["hand_l"]].astype("d")
    el_src = out[:, motion.bidx["lowerarm_l"], :3, 3].astype("d")

    w_t = motion.win(t_arr, 0.28, 0.55, 1.88, 2.22) if key == "reload_drum" else motion.win(t_arr, 0.30, 0.58, 1.90, 2.22)
    hl_in_b = motion.inv(body_m) @ hl_src
    off_hg = motion.smooth(1.5, 6.0, motion.norm(hl_in_b[:, :3, 3] - hl_in_b[0, :3, 3]))
    w_raw = w_t * off_hg
    w_raw[0] = 0.0; w_raw[-1] = 0.0
    w_env = gaussian_filter1d(w_raw, 2.0, mode="nearest")
    w_env[0] = 0.0; w_env[-1] = 0.0

    hl_tgt = drum_m @ hl_in_drum[None]
    hl_blend = np.zeros((T, 4, 4), dtype="d"); hl_blend[:, 3, 3] = 1.0
    hl_blend[:, :3, 3] = hl_src[:, :3, 3] * (1.0 - w_env[:, None]) + hl_tgt[:, :3, 3] * w_env[:, None]
    hl_blend[:, :3, :3] = motion.turn(hl_src[:, :3, :3], hl_tgt[:, :3, :3], w_env)

    el_tgt = hl_tgt[:, :3, 3] + motion.mv(body_m[:, :3, :3], np.array([-10.5, -15.0, -14.5], dtype="d"))
    el_hint = el_src * (1.0 - w_env[:, None]) + el_tgt * w_env[:, None]

    f_seq = {}
    for bn in charge_rack._LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        R_src = np.einsum("tji,tjk->tik", out[:, pj, :3, :3], out[:, fj, :3, :3])
        R_app = np.broadcast_to(f_loc[bn], (T, 3, 3))
        f_seq[bn] = motion.turn(R_src, R_app, w_env)

    out = charge_rack.solve_arm_from_wrist(out, "l", hl_blend, el_hint, charge_rack._fk_fingers(hl_blend, f_seq, "l"))
    out[0] = dst[0]; out[-1] = dst[-1]
    return out
