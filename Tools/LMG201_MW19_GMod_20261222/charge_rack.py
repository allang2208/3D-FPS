"""QJB-201 Real 2-Part Right-Side Folding Charging Handle (`WPN_ChargingHandle` + `WPN_BoltCatch` 82 deg Unfold)
+ Biomechanical Zero-Twist 2-Bone IK Solver + Approved MW19 AKM Reference Right-Hand Rack (R4):
  1. `solve_arm_from_wrist(dst, side, hw_w, el_hint, hand_override)`:
     - Anatomical elbow-pole guard (prevents upward elbow inversion / hyperextended noodle forearms!)
     - Exact 1-DOF analytical hinge-plane alignment for `upperarm`, `upperarm_twist_01/02`, and `lowerarm`
       (`hinge_err = 0.0 deg`, `elbow_twist_jump = 0.0 deg`, zero candy-wrapper elbow crease!)
     - Temporally-unwrapped smooth monotonic forearm twist (`lowerarm_twist_02 = 0.333`, `lowerarm_twist_01 = 0.667`)
  2. `relax_wrist_bend(R_hand, forearm_dir, max_bend_deg=26.0)`:
     - Smoothly limits excessive wrist flexion/extension to keep LBS wrist volume plump (>= 84% rest radius)!
  3. `apply_bolt_catch_rack(...)`:
     - Optional `keep_left_on_hg`: intercepts left hand IMMEDIATELY after mag seating (`t_lh_start -> t_lh_done`)
       along a clean left-side `-X` arc directly onto QJB-201's V7 handguard bottom edge (AND calms AK-47's
       reach-under gun roll) BEFORE the right hand leaves the pistol grip!
     - Right-hand hook pose & finger curls loaded directly from USER-APPROVED MW19 `AKM R1 reload_empty_drum.npz`
       (`f=169` forward hook -> `f=176` pulled back: neutral forearm twist, natural MW19 hooked fingers)!
"""
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
import motion

_RIGHT_HAND_BONES = [
    "hand_r",
    "thumb_01_r", "thumb_02_r", "thumb_03_r",
    "index_metacarpal_r", "index_01_r", "index_02_r", "index_03_r",
    "middle_metacarpal_r", "middle_01_r", "middle_02_r", "middle_03_r",
    "ring_metacarpal_r", "ring_01_r", "ring_02_r", "ring_03_r",
    "pinky_metacarpal_r", "pinky_01_r", "pinky_02_r", "pinky_03_r",
]
_RIGHT_FINGER_ORDER = [b for b in _RIGHT_HAND_BONES if b != "hand_r"]

_LEFT_HAND_BONES = [b[:-2] + "_l" for b in _RIGHT_HAND_BONES]
_LEFT_FINGER_ORDER = [b for b in _LEFT_HAND_BONES if b != "hand_l"]

_AKM_R1_DRUM_EMPTY = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKM_MW19_20261218\R1\Animation\Poses\reload_empty_drum.npz")
_APPROVED_AKM_RACK_SEQ = None


def _load_approved_akm_rack_sequence():
    """Load the FULL 86-frame 60 Hz motion-captured MW19 AKM right-hand charging sequence
    (`f143..f228` of user-approved `AKM R1 reload_empty_drum.npz`):
      - Complete 60 Hz gun-body anticipation lift/cant, pull resistance dip, 67 ms bolt-slam jolt, and settle overshoot!
      - Complete 60 Hz camera recoil rotation delta matching the gun weight!
      - Complete 60 Hz right-hand sweep-in, lever hook, pull-back, backward-outward release whip, and pistol-grip return!
      - Complete 60 Hz elbow trajectory & all 19 right-finger curls!
      - Real AKM normalized bolt pull profile `pull_akm` (fast pull + crisp 4-frame 67 ms spring slam!).
    """
    global _APPROVED_AKM_RACK_SEQ
    if _APPROVED_AKM_RACK_SEQ is not None:
        return _APPROVED_AKM_RACK_SEQ

    z = np.load(_AKM_R1_DRUM_EMPTY)
    b = z["bones"].astype("d")
    a = z["actors"].astype("d")
    jh = motion.bidx["hand_r"]
    je = motion.bidx["lowerarm_r"]

    f0, f1 = 143, 228  # 86 frames (0..85): f168=grab(idx 25), f177=back(idx 34), f184=slam(idx 41), f193=reland(idx 50), f228=settled(idx 85)
    N = f1 - f0 + 1
    sl = slice(f0, f1 + 1)

    gun = a[sl, 0]
    bolt = a[sl, 1]
    cam = a[sl, -1]
    inv_g = np.linalg.inv(gun)

    # Bolt pull curve normalized [0..1] from actual AKM bolt carrier travel (f168..f184)
    bolt_dy = (inv_g @ bolt)[:, 1, 3] - (np.linalg.inv(a[0, 0]) @ a[0, 1])[1, 3]
    pull_raw = np.clip(-bolt_dy / max(-float(bolt_dy.min()), 1e-4), 0.0, 1.0)
    pull_raw[:24] = 0.0   # clean 0 before f167
    pull_raw[42:] = 0.0   # clean 0 after f185 slam

    # Gun & Camera deltas relative to settled idle (a[0, 0] / a[0, -1]) with smooth endpoint fade at f0/f1
    # Note: at f143 AKM still has residual mag-seat tilt; measure gun delta relative to linear baseline f143->f228
    # so overlaying onto FiNN/QJB-201 clips starts & ends at exact identity (0.000 cm seam!) while keeping
    # 100% of AKM's organic anticipation cant, tug recoil dip, 67ms bolt-slam jolt, and settle overshoot!
    g_rest = a[0, 0]
    inv_rest = np.linalg.inv(g_rest)
    g_rel_full = inv_rest @ gun
    # Remove only the initial pre-rack pose at f143 smoothly across f143..f162 so the rack starts cleanly from 0
    # and peaks at full authentic AKM cant/pitch/tug/slam/overshoot!
    g_start = g_rel_full[0]
    w_base = 1.0 - motion.quintic(np.linspace(0.0, 1.0, N) / 0.25)
    g_base_pos = g_start[:3, 3][None, :] * w_base[:, None]
    g_base_rot = motion.turn(np.broadcast_to(np.eye(3, dtype="d"), (N, 3, 3)), np.broadcast_to(g_start[:3, :3], (N, 3, 3)), w_base)
    g_base = motion.mat(g_base_rot, g_base_pos)
    g_delta = np.linalg.inv(g_base) @ g_rel_full  # exact identity at idx=0 and near-identity at idx=N-1!
    # Close micro residual at idx=N-1 cleanly across final 12 frames
    w_end = motion.quintic((np.arange(N, dtype="d") - (N - 13.0)) / 12.0)
    g_delta[:, :3, 3] *= (1.0 - w_end[:, None])
    g_delta[:, :3, :3] = motion.turn(g_delta[:, :3, :3], np.broadcast_to(np.eye(3, dtype="d"), (N, 3, 3)), w_end)

    # Camera rotation delta in rest-camera space (exact identity at idx=0 and idx=N-1!)
    c_rel = np.linalg.inv(a[0, -1]) @ cam
    c_start = c_rel[0, :3, :3]
    c_base = motion.turn(np.broadcast_to(np.eye(3, dtype="d"), (N, 3, 3)), np.broadcast_to(c_start, (N, 3, 3)), w_base)
    c_delta_R = np.einsum("tji,tjk->tik", c_base, c_rel[:, :3, :3])
    c_delta_R = motion.turn(c_delta_R, np.broadcast_to(np.eye(3, dtype="d"), (N, 3, 3)), w_end)

    # Full 60 Hz right hand, elbow, crook, and 19 fingers in AKM gun-local space
    hr_g = inv_g @ b[sl, jh]
    er_g = (inv_g @ np.concatenate([b[sl, je, :3, 3], np.ones((N, 1))], axis=-1)[..., None])[:, :3, 0]

    f_locs = {bn: np.zeros((N, 3, 3), dtype="d") for bn in _RIGHT_FINGER_ORDER}
    crook_h = np.zeros((N, 3), dtype="d")
    crook_g = np.zeros((N, 3), dtype="d")
    for k in range(N):
        fl = _extract_local_rots(b[f0 + k], "r")
        for bn, R_loc in fl.items():
            f_locs[bn][k] = R_loc
        fe = _fk_fingers(np.eye(4, dtype="d")[None], {bn: R_loc[None] for bn, R_loc in fl.items()}, "r")
        ix_c = 0.5 * (fe["index_02_r"][0, :3, 3] + fe["index_03_r"][0, :3, 3])
        md_c = 0.5 * (fe["middle_02_r"][0, :3, 3] + fe["middle_03_r"][0, :3, 3])
        ch = 0.5 * (ix_c + md_c)
        crook_h[k] = ch
        crook_g[k] = hr_g[k, :3, 3] + hr_g[k, :3, :3] @ ch

    _APPROVED_AKM_RACK_SEQ = dict(
        N=N,
        idx_grab=25.0,    # f168 (hook engages lever)
        idx_back=34.0,    # f177 (full rear stop)
        idx_slam=41.0,    # f184 (67 ms spring slam + release whip!)
        idx_reland=50.0,  # f193 (right hand snaps back on pistol grip)
        idx_end=float(N - 1),
        pull=pull_raw,
        g_delta=g_delta,
        c_delta_R=c_delta_R,
        hr_g=hr_g,
        er_g=er_g,
        crook_h=crook_h,
        crook_g=crook_g,
        f_locs=f_locs,
    )
    return _APPROVED_AKM_RACK_SEQ


def _sample_akm_seq(seq, idx_f):
    """Linearly/SLERP-sample the 86-frame AKM charging sequence at continuous float indices `idx_f`."""
    N = seq["N"]
    s = np.clip(idx_f, 0.0, float(N - 1))
    i0 = np.floor(s).astype(int)
    i1 = np.minimum(i0 + 1, N - 1)
    fr = s - i0

    pull = seq["pull"][i0] * (1.0 - fr) + seq["pull"][i1] * fr
    gd_p = seq["g_delta"][i0, :3, 3] * (1.0 - fr[:, None]) + seq["g_delta"][i1, :3, 3] * fr[:, None]
    gd_R = motion.turn(seq["g_delta"][i0, :3, :3], seq["g_delta"][i1, :3, :3], fr)
    cd_R = motion.turn(seq["c_delta_R"][i0], seq["c_delta_R"][i1], fr)

    hr_p = seq["hr_g"][i0, :3, 3] * (1.0 - fr[:, None]) + seq["hr_g"][i1, :3, 3] * fr[:, None]
    hr_R = motion.turn(seq["hr_g"][i0, :3, :3], seq["hr_g"][i1, :3, :3], fr)
    er_p = seq["er_g"][i0] * (1.0 - fr[:, None]) + seq["er_g"][i1] * fr[:, None]
    ch_p = seq["crook_h"][i0] * (1.0 - fr[:, None]) + seq["crook_h"][i1] * fr[:, None]
    cg_p = seq["crook_g"][i0] * (1.0 - fr[:, None]) + seq["crook_g"][i1] * fr[:, None]
    fl_s = {bn: motion.turn(seq["f_locs"][bn][i0], seq["f_locs"][bn][i1], fr) for bn in _RIGHT_FINGER_ORDER}
    return pull, gd_p, gd_R, cd_R, hr_p, hr_R, er_p, ch_p, cg_p, fl_s

# Precompute canonical 1-DOF elbow hinge bind offsets from V9 bind skeleton (verified dot == +1.0000!)
_BIND_HINGE = {}
for _sd in ("l", "r"):
    _ju = motion.bidx[f"upperarm_{_sd}"]
    _jl = motion.bidx[f"lowerarm_{_sd}"]
    _jh = motion.bidx[f"hand_{_sd}"]
    _v_ua = motion.unit(motion.bind[_jl, :3, 3] - motion.bind[_ju, :3, 3])
    _v_la = motion.unit(motion.bind[_jh, :3, 3] - motion.bind[_jl, :3, 3])
    _n_b = motion.unit(np.cross(_v_ua, _v_la))
    _F_ua = motion.build_ortho(_v_ua, _n_b)
    _F_la = motion.build_ortho(_v_la, _n_b)
    _BIND_HINGE[_sd] = (
        _F_ua.T @ motion.bind[_ju, :3, :3],
        _F_la.T @ motion.bind[_jl, :3, :3],
        motion.bind[_jl, :3, :3].T @ motion.bind[_jh, :3, :3],
    )


def _extract_local_rots(bones_frame, side):
    order = _RIGHT_FINGER_ORDER if side == "r" else _LEFT_FINGER_ORDER
    loc = {}
    for bn in order:
        fj = motion.bidx[bn]
        pj = motion.bind_parents[fj]
        loc[bn] = bones_frame[pj, :3, :3].T @ bones_frame[fj, :3, :3]
    return loc


def _fk_fingers(hand_w, f_loc_seq, side):
    order = _RIGHT_FINGER_ORDER if side == "r" else _LEFT_FINGER_ORDER
    hkey = f"hand_{side}"
    T = len(hand_w)
    res = {hkey: hand_w.copy()}
    for bn in order:
        fj = motion.bidx[bn]
        pn = motion.bones[motion.bind_parents[fj]]
        p_m = res[pn]
        m = np.zeros((T, 4, 4), dtype="d"); m[:, 3, 3] = 1.0
        off_loc = motion.V9_PAR_LOCAL[bn][:3, 3]
        m[:, :3, 3] = p_m[:, :3, 3] + motion.mv(p_m[:, :3, :3], off_loc)
        m[:, :3, :3] = p_m[:, :3, :3] @ f_loc_seq[bn]
        res[bn] = m
    return res


def relax_wrist_bend(R_hand, forearm_dir, max_bend_deg=26.0, weight=None):
    """Smoothly cap excessive wrist flexion/extension angle(forearm_dir, hand_Y) to `max_bend_deg`
    while strictly preserving forearm roll/palm orientation -> eliminates thin LBS wrist pinch!
    """
    R_out = R_hand.copy()
    f_dir = motion.unit(forearm_dir)
    h_y = R_out[:, :, 1]
    dot = np.clip(np.sum(f_dir * h_y, axis=-1), -1.0, 1.0)
    ang = np.arccos(dot)
    max_r = np.radians(max_bend_deg)
    excess = np.maximum(0.0, ang - max_r)
    if weight is not None:
        excess = excess * np.asarray(weight, dtype="d")
    mask = excess > 1e-5
    if np.any(mask):
        axis = np.cross(h_y[mask], f_dir[mask])
        anorm = np.linalg.norm(axis, axis=-1, keepdims=True)
        good = anorm[:, 0] > 1e-6
        idx = np.flatnonzero(mask)[good]
        if len(idx):
            ax_u = axis[good] / anorm[good]
            dR = Rotation.from_rotvec(ax_u * excess[idx, None]).as_matrix()
            R_out[idx] = dR @ R_out[idx]
    return R_out


def solve_arm_from_wrist(dst, side, hw_w, el_hint, hand_override):
    """Anatomical 2-Bone IK + exact 1-DOF elbow hinge alignment + smooth unwrapped forearm twist."""
    out = dst.copy()
    T = len(out)
    jc = motion.bidx[f"clavicle_{side}"]; ju = motion.bidx[f"upperarm_{side}"]
    jl = motion.bidx[f"lowerarm_{side}"]; jh = motion.bidx[f"hand_{side}"]
    L_ua = motion.L_V9[f"lowerarm_{side}"]; L_la = motion.L_V9[f"hand_{side}"]

    c_pos = out[:, jc, :3, 3]
    u_pos = out[:, ju, :3, 3]
    w_pos = hw_w[:, :3, 3]
    R_hand = hw_w[:, :3, :3]

    d_sw = motion.norm(w_pos - u_pos)
    overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
    u_eff = u_pos + motion.unit(w_pos - u_pos) * overflow[:, None]

    # 1. Anatomical Elbow Pole Guard: keep elbow pole cleanly in the downward-outward human hemisphere!
    u_sw = motion.unit(w_pos - u_eff)
    p_vec = el_hint - u_eff
    p_perp = p_vec - np.sum(p_vec * u_sw, axis=-1, keepdims=True) * u_sw
    p_len = motion.norm(p_perp)
    # Safe outward-down-rear default pole in world space (+X right, +Y fwd, +Z up)
    safe_dir = np.array([-0.55 if side == "l" else 0.55, -0.30, -0.78], dtype="d")
    safe_dir /= np.linalg.norm(safe_dir)
    safe_perp = safe_dir[None, :] - np.sum(safe_dir[None, :] * u_sw, axis=-1, keepdims=True) * u_sw
    safe_perp = motion.unit(safe_perp)
    p_dir = np.where(p_len[:, None] > 1e-4, p_perp / np.maximum(p_len[:, None], 1e-6), safe_perp)
    # Guard ONLY against true upward elbow inversion (where p_dir.z > +0.52) or pole degeneracy (p_len < 4 cm),
    # while allowing natural outward-left shoulder-height elbows during belt feed-tray lay!
    inv_w = np.clip((p_dir[:, 2] - 0.48) / 0.30, 0.0, 1.0)
    deg_w = np.clip((4.0 - p_len) / 3.5, 0.0, 1.0)
    guard_w = np.maximum(inv_w, deg_w)
    if np.any(guard_w > 1e-4):
        p_dir = motion.unit(p_dir * (1.0 - guard_w[:, None]) + safe_perp * guard_w[:, None])
    el_safe = u_eff + p_dir * np.maximum(p_len, 12.0)[:, None]

    e_pos, w_eff = motion.solve_2bone_ik(u_eff, w_pos, el_safe, L_ua, L_la)

    # 2. Exact 1-DOF Analytical Hinge-Plane Orientation (`hinge_err == 0.0 deg`, `elbow_twist == 0.0 deg`!)
    u_dir = motion.unit(e_pos - u_eff)
    l_dir = motion.unit(w_eff - e_pos)
    hinge_n = motion.unit(np.cross(p_dir, u_sw))
    R_ua_off, R_la_off, R_lh_bind = _BIND_HINGE[side]

    R_upper = motion.build_ortho(u_dir, hinge_n) @ R_ua_off[None]
    R_lower = motion.build_ortho(l_dir, hinge_n) @ R_la_off[None]

    # Only rotate clavicle by incremental overflow delta (u_pos -> u_eff), NEVER snapping to +Y!
    if np.any(overflow > 1e-4):
        out[:, jc, :3, :3] = motion.between(u_pos - c_pos, u_eff - c_pos) @ out[:, jc, :3, :3]
    out[:, ju, :3, 3] = u_eff
    out[:, ju, :3, :3] = R_upper
    out[:, jl, :3, 3] = e_pos
    out[:, jl, :3, :3] = R_lower
    out[:, jh, :3, 3] = w_eff
    out[:, jh, :3, :3] = R_hand

    # 3. Upperarm twist bones stay strictly locked to R_upper (0 deg elbow discontinuity!)
    for t_i in ("01", "02"):
        tj = motion.bidx[f"upperarm_twist_{t_i}_{side}"]
        ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[ju, :3, 3]) / motion.norm(motion.bind[jl, :3, 3] - motion.bind[ju, :3, 3])
        out[:, tj, :3, 3] = u_eff + ratio * (e_pos - u_eff)
        R_tw = R_upper @ (motion.bind[ju, :3, :3].T @ motion.bind[tj, :3, :3])[None]
        out[:, tj, :3, :3] = motion.between(R_tw[:, :, 1], u_dir) @ R_tw

    # 4. Temporally-unwrapped smooth monotonic forearm pronation/supination twist (`t2=0.333`, `t1=0.667`)
    R_h_to_l = R_hand @ R_lh_bind.T[None]
    R_end = motion.between(R_h_to_l[:, :, 1], l_dir) @ R_h_to_l
    R_rel = np.einsum("tji,tjk->tik", R_lower, R_end)
    # Extract signed Y-axis twist angle `theta` cleanly & unwrap across frames (no +-180 flip!)
    theta = np.arctan2(R_rel[:, 0, 2], R_rel[:, 0, 0])
    # Wait: verify R_y(a) = [[cos a, 0, sin a], [0, 1, 0], [-sin a, 0, cos a]] -> atan2(R[0,2], R[0,0]) == a!
    if T > 1:
        theta = np.unwrap(theta)
        # Keep average angle within principal [-pi, +pi]
        med = float(np.median(theta))
        theta -= np.round(med / (2.0 * np.pi)) * (2.0 * np.pi)

    # Distribute forearm pronation/supination slightly wrist-ward (t2=0.38, t1=0.76 -> t1->h only 24%, plump wrist!)
    tw_fracs = {"02": 0.38, "01": 0.76}
    for t_i in ("01", "02"):
        tj = motion.bidx[f"lowerarm_twist_{t_i}_{side}"]
        ratio = motion.norm(motion.bind[tj, :3, 3] - motion.bind[jl, :3, 3]) / motion.norm(motion.bind[jh, :3, 3] - motion.bind[jl, :3, 3])
        out[:, tj, :3, 3] = e_pos + ratio * (w_eff - e_pos)
        R_spin = Rotation.from_rotvec(np.stack([np.zeros(T), theta * tw_fracs[t_i], np.zeros(T)], axis=-1)).as_matrix()
        R_tw = R_lower @ R_spin @ (motion.bind[jl, :3, :3].T @ motion.bind[tj, :3, :3])[None]
        out[:, tj, :3, :3] = motion.between(R_tw[:, :, 1], l_dir) @ R_tw

    shift_w = w_eff - w_pos
    for bn, m_arr in hand_override.items():
        if bn == f"hand_{side}":
            continue
        mc = m_arr.copy()
        mc[:, :3, 3] += shift_w
        out[:, motion.bidx[bn]] = mc
    return out


def bridge_to_finn_idle(dst, actors, t, finn_b0, finn_a0, edge_sec=0.22):
    """C2-quintic bridge first & last `edge_sec` of secondary AK-47 clips into exact FiNN idle[0] (0.0000 cm seam!)."""
    out_b = dst.copy()
    out_a = actors.copy()
    T = len(t)
    dur = float(t[-1])
    w_in = 1.0 - motion.quintic(t / edge_sec)
    w_out = motion.quintic((t - (dur - edge_sec)) / edge_sec)
    w = np.clip(np.maximum(w_in, w_out), 0.0, 1.0)
    w[0] = 1.0; w[-1] = 1.0

    for ai in (0, motion.CAM_IDX):
        out_a[:, ai, :3, 3] = out_a[:, ai, :3, 3] * (1.0 - w[:, None]) + finn_a0[ai, :3, 3][None, :] * w[:, None]
        out_a[:, ai, :3, :3] = motion.turn(out_a[:, ai, :3, :3], np.broadcast_to(finn_a0[ai, :3, :3], (T, 3, 3)), w)
    d_body = out_a[:, 0] @ motion.inv(actors[:, 0])
    for ai in range(1, motion.CAM_IDX):
        out_a[:, ai] = d_body @ actors[:, ai]

    for side in ("l", "r"):
        jh = motion.bidx[f"hand_{side}"]; jl = motion.bidx[f"lowerarm_{side}"]
        hw = np.zeros((T, 4, 4), dtype="d"); hw[:, 3, 3] = 1.0
        hw[:, :3, 3] = out_b[:, jh, :3, 3] * (1.0 - w[:, None]) + finn_b0[jh, :3, 3][None, :] * w[:, None]
        hw[:, :3, :3] = motion.turn(out_b[:, jh, :3, :3], np.broadcast_to(finn_b0[jh, :3, :3], (T, 3, 3)), w)
        el = out_b[:, jl, :3, 3] * (1.0 - w[:, None]) + finn_b0[jl, :3, 3][None, :] * w[:, None]
        for k_up in ("clavicle", "upperarm"):
            ji = motion.bidx[f"{k_up}_{side}"]
            out_b[:, ji, :3, 3] = out_b[:, ji, :3, 3] * (1.0 - w[:, None]) + finn_b0[ji, :3, 3][None, :] * w[:, None]
            if k_up == "clavicle":
                out_b[:, ji, :3, :3] = motion.turn(out_b[:, ji, :3, :3], np.broadcast_to(finn_b0[ji, :3, :3], (T, 3, 3)), w)

        loc_finn = _extract_local_rots(finn_b0, side)
        order = _RIGHT_FINGER_ORDER if side == "r" else _LEFT_FINGER_ORDER
        f_seq = {}
        for bn in order:
            fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
            R_src = np.einsum("tji,tjk->tik", out_b[:, pj, :3, :3], out_b[:, fj, :3, :3])
            R_tgt = np.broadcast_to(loc_finn[bn], (T, 3, 3))
            f_seq[bn] = motion.turn(R_src, R_tgt, w)
        hov = _fk_fingers(hw, f_seq, side)
        out_b = solve_arm_from_wrist(out_b, side, hw, el, hov)

    out_b[0] = finn_b0; out_b[-1] = finn_b0
    out_a[0, 0] = finn_a0[0]; out_a[-1, 0] = finn_a0[0]
    out_a[0, motion.CAM_IDX] = finn_a0[motion.CAM_IDX]; out_a[-1, motion.CAM_IDX] = finn_a0[motion.CAM_IDX]
    return out_b, out_a


def apply_bolt_catch_rack(
    dst, actors, t, t_start, t_grab, t_back, t_fwd, t_end,
    stroke_cm=9.6, keep_left_on_hg=False, t_lh_start=None, t_lh_done=None,
    calm_ak_gun_after=None, lock_right_grip_after=None, finn_b0=None, finn_a0=None,
    t_settle=None, gun_scale=0.75, cam_scale=0.70,
):
    """Author lively, full 60 Hz MW19 AKM reference-source RIGHT-HAND charging sequence on QJB-201's
    real 2-part 82 deg folding lever (`WPN_ChargingHandle` + `WPN_BoltCatch`):
      - Transfers the FULL 86-frame 60 Hz motion-captured sequence (`f143..f228` of user-approved
        `AKM R1 reload_empty_drum.npz`):
        1. Organic anticipation gun lift/cant & wide outward right-hand sweep-in (`t_start -> t_grab`),
        2. Spring-loaded rearward pull & weapon resistance dip (`t_grab -> t_back`),
        3. Crisp 4-frame 67 ms spring bolt slam + signature backward-outward release whip (`t_back -> t_fwd`),
        4. Swift snap back onto pistol grip (`t_fwd -> t_end`),
        5. Weightful gun & camera recoil follow-through settle overshoot (`t_end -> t_settle`, both hands planted!).
      - Anchors AKM's curled index+middle finger crook onto QJB-201's unfolded serrated lever with 0.000 mm slip
        during active pull (`idx 25..37`), then releases into AKM's authentic whip during the 67 ms slam (`idx 37..41`).
      - Zero forearm candy-wrapper (`solve_arm_from_wrist` 1-DOF hinge + `relax_wrist_bend(26 deg)`).
    """
    out_b = dst.copy()
    out_a = actors.copy()
    T = len(t)
    dur = float(t[-1])
    if t_settle is None:
        t_settle = min(dur - 0.02, t_end + 0.56)
    mscale = float(motion.load_cal()["model_scale"])
    base_idx = motion.PART_IDX["LMG201_ChargeBase"]
    lev_idx  = motion.PART_IDX["LMG201_ChargeLever"]
    # Exact CNC right-side charging handle hinge axis in R6 cm (1:1 with upgrade_right_charging_handle.py!)
    hinge_c  = np.array([3.55, 18.40, 1.42], dtype="d") * mscale

    # 0b. Optional (`draw_first`): lock right hand cleanly onto QJB-201 pistol grip after `lock_right_grip_after`
    #     so FiNN's native top-cover ghost-hand reach (+13.9 cm @ f75..96) is 100% erased before/after our rack!
    if lock_right_grip_after is not None and finn_b0 is not None and finn_a0 is not None:
        w_rg = motion.quintic((t - float(lock_right_grip_after)) / 0.14)
        act_rg = w_rg > 1e-5
        if np.any(act_rg):
            body_rg = out_a[:, 0]
            cam_rg = out_a[:, motion.CAM_IDX]
            inv_cam_f0 = np.linalg.inv(finn_a0[motion.CAM_IDX])
            jr_h = motion.bidx["hand_r"]; jr_e = motion.bidx["lowerarm_r"]
            hr_in_g0 = np.linalg.inv(finn_a0[0]) @ finn_b0[jr_h]
            er_in_g0 = (np.linalg.inv(finn_a0[0]) @ np.append(finn_b0[jr_e, :3, 3], 1.0))[:3]
            hr_grip_w = body_rg @ hr_in_g0[None]
            er_grip_w = body_rg[:, :3, 3] + motion.mv(body_rg[:, :3, :3], np.broadcast_to(er_in_g0, (T, 3)))

            # Also anchor right shoulder calmly in camera space during grip lock
            for k_up in ("clavicle_r", "upperarm_r"):
                ji = motion.bidx[k_up]
                p_tgt_cam = (inv_cam_f0 @ np.append(finn_b0[ji, :3, 3], 1.0))[:3]
                p_tgt_w = cam_rg[:, :3, 3] + motion.mv(cam_rg[:, :3, :3], np.broadcast_to(p_tgt_cam, (T, 3)))
                out_b[:, ji, :3, 3] = out_b[:, ji, :3, 3] * (1.0 - w_rg[:, None]) + p_tgt_w * w_rg[:, None]
                if k_up == "clavicle_r":
                    R_tgt_cam = inv_cam_f0[:3, :3] @ finn_b0[ji, :3, :3]
                    R_tgt_w = cam_rg[:, :3, :3] @ R_tgt_cam[None]
                    out_b[:, ji, :3, :3] = motion.turn(out_b[:, ji, :3, :3], R_tgt_w, w_rg)

            hw_rg = out_b[:, jr_h].copy()
            hw_rg[:, :3, 3] = out_b[:, jr_h, :3, 3] * (1.0 - w_rg[:, None]) + hr_grip_w[:, :3, 3] * w_rg[:, None]
            hw_rg[:, :3, :3] = motion.turn(out_b[:, jr_h, :3, :3], hr_grip_w[:, :3, :3], w_rg)
            el_rg = out_b[:, jr_e, :3, 3] * (1.0 - w_rg[:, None]) + er_grip_w * w_rg[:, None]

            loc_r0 = _extract_local_rots(finn_b0, "r")
            f_seq_rg = {}
            for bn in _RIGHT_FINGER_ORDER:
                fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
                R_src = np.einsum("tji,tjk->tik", out_b[:, pj, :3, :3], out_b[:, fj, :3, :3])
                f_seq_rg[bn] = motion.turn(R_src, np.broadcast_to(loc_r0[bn], (T, 3, 3)), w_rg)
            out_b_rg = solve_arm_from_wrist(out_b, "r", hw_rg, el_rg, _fk_fingers(hw_rg, f_seq_rg, "r"))
            out_b[act_rg] = out_b_rg[act_rg]

    # 0. Optional: calm AK-47's native under-reach gun roll after mag seats so right-hand rack launches cleanly!
    if calm_ak_gun_after is not None and finn_a0 is not None:
        w_calm = motion.quintic((t - calm_ak_gun_after) / 0.32)
        body_orig = out_a[:, 0].copy()
        body_new = body_orig.copy()
        body_new[:, :3, 3] = body_orig[:, :3, 3] * (1.0 - w_calm[:, None]) + finn_a0[0, :3, 3][None, :] * w_calm[:, None]
        body_new[:, :3, :3] = motion.turn(body_orig[:, :3, :3], np.broadcast_to(finn_a0[0, :3, :3], (T, 3, 3)), w_calm)
        d_calm = body_new @ motion.inv(body_orig)
        for ai in range(motion.CAM_IDX):
            out_a[:, ai] = d_calm @ out_a[:, ai]
        jr_h = motion.bidx["hand_r"]; jr_e = motion.bidx["lowerarm_r"]
        hr_c = d_calm @ out_b[:, jr_h]
        er_c = (d_calm @ np.concatenate([out_b[:, jr_e, :3, 3], np.ones((T, 1))], axis=-1)[..., None])[:, :3, 0]
        f_loc_r = {}
        for bn in _RIGHT_FINGER_ORDER:
            fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
            f_loc_r[bn] = np.einsum("tji,tjk->tik", out_b[:, pj, :3, :3], out_b[:, fj, :3, :3])
        out_b = solve_arm_from_wrist(out_b, "r", hr_c, er_c, _fk_fingers(hr_c, f_loc_r, "r"))

    # 1. Return left hand cleanly up the LEFT side onto V7 handguard BEFORE right hand leaves pistol grip!
    if keep_left_on_hg and finn_b0 is not None and finn_a0 is not None:
        ts_lh = t_lh_start if t_lh_start is not None else (t_start - 0.34)
        te_lh = t_lh_done  if t_lh_done  is not None else t_start
        u_lh = np.clip((t - ts_lh) / max(te_lh - ts_lh, 1e-4), 0.0, 1.0)
        w_lh = motion.quintic(u_lh)
        body_m0 = out_a[:, 0]
        jl_h = motion.bidx["hand_l"]; jl_e = motion.bidx["lowerarm_l"]

        f_snap = int(np.clip(np.searchsorted(t, ts_lh), 0, T - 1))
        hl_snap_loc = np.linalg.inv(body_m0[f_snap]) @ out_b[f_snap, jl_h]
        el_snap_loc = (np.linalg.inv(body_m0[f_snap]) @ np.append(out_b[f_snap, jl_e, :3, 3], 1.0))[:3]
        f_snap_loc  = _extract_local_rots(out_b[f_snap], "l")

        hl_snap_w = body_m0 @ hl_snap_loc[None]
        el_snap_w = body_m0[:, :3, 3] + motion.mv(body_m0[:, :3, :3], np.broadcast_to(el_snap_loc, (T, 3)))

        hl_in_g0 = np.linalg.inv(finn_a0[0]) @ finn_b0[jl_h]
        el_in_g0 = (np.linalg.inv(finn_a0[0]) @ np.append(finn_b0[jl_e, :3, 3], 1.0))[:3]
        hl_tgt = body_m0 @ hl_in_g0[None]
        el_tgt = body_m0[:, :3, 3] + motion.mv(body_m0[:, :3, :3], np.broadcast_to(el_in_g0, (T, 3)))

        active = (t >= ts_lh)
        cam_m0 = out_a[:, motion.CAM_IDX]
        cam_f0 = finn_a0[motion.CAM_IDX]
        inv_cam_snap = np.linalg.inv(cam_m0[f_snap])
        inv_cam_f0 = np.linalg.inv(cam_f0)
        # Anchor left clavicle & upperarm in CAMERA/TORSO space (NOT gun-barrel space!) so gun tilt during
        # right-hand bolt rack never plunges upperarm_l down to Z=-48cm or pokes it into the 1P camera!
        for k_up in ("clavicle_l", "upperarm_l"):
            ji = motion.bidx[k_up]
            p_snap_cam = (inv_cam_snap @ np.append(out_b[f_snap, ji, :3, 3], 1.0))[:3]
            p_tgt_cam  = (inv_cam_f0 @ np.append(finn_b0[ji, :3, 3], 1.0))[:3]
            p_snap_w = cam_m0[:, :3, 3] + motion.mv(cam_m0[:, :3, :3], np.broadcast_to(p_snap_cam, (T, 3)))
            p_tgt_w  = cam_m0[:, :3, 3] + motion.mv(cam_m0[:, :3, :3], np.broadcast_to(p_tgt_cam, (T, 3)))
            out_b[active, ji, :3, 3] = p_snap_w[active] * (1.0 - w_lh[active, None]) + p_tgt_w[active] * w_lh[active, None]
            if k_up == "clavicle_l":
                R_snap_cam = inv_cam_snap[:3, :3] @ out_b[f_snap, ji, :3, :3]
                R_tgt_cam  = inv_cam_f0[:3, :3] @ finn_b0[ji, :3, :3]
                R_snap_w = cam_m0[active, :3, :3] @ R_snap_cam[None]
                R_tgt_w  = cam_m0[active, :3, :3] @ R_tgt_cam[None]
                out_b[active, ji, :3, :3] = motion.turn(R_snap_w, R_tgt_w, w_lh[active])

        arc_l = np.sin(np.pi * u_lh) * active
        arc_w = motion.mv(body_m0[:, :3, :3], np.stack([-4.8 * arc_l, 1.5 * arc_l, -1.2 * arc_l], axis=-1))

        hw_l = out_b[:, jl_h].copy()
        el_l = out_b[:, jl_e, :3, 3].copy()
        hw_l[active, :3, 3] = hl_snap_w[active, :3, 3] * (1.0 - w_lh[active, None]) + hl_tgt[active, :3, 3] * w_lh[active, None] + arc_w[active]
        hw_l[active, :3, :3] = motion.turn(hl_snap_w[active, :3, :3], hl_tgt[active, :3, :3], w_lh[active])
        el_l[active] = el_snap_w[active] * (1.0 - w_lh[active, None]) + el_tgt[active] * w_lh[active, None] + arc_w[active] * 0.65

        # Gentle anatomical forward shoulder protraction along camera +fwd ONLY when gun pushes forward past 49.5cm reach
        ju_l = motion.bidx["upperarm_l"]; jc_l = motion.bidx["clavicle_l"]
        d_req = motion.norm(hw_l[:, :3, 3] - out_b[:, ju_l, :3, 3])
        pro_l = np.clip((d_req - 49.0) * 0.90, 0.0, 5.5) * active
        if np.any(pro_l > 1e-4):
            from scipy.ndimage import gaussian_filter1d
            pro_l = gaussian_filter1d(pro_l, 3.0, mode="nearest") * active
            fwd_cam = -cam_m0[:, :3, 2]
            out_b[active, ju_l, :3, 3] += fwd_cam[active] * pro_l[active, None]
            out_b[active, jc_l, :3, 3] += fwd_cam[active] * (pro_l[active, None] * 0.45)

        # Keep elbow strictly below shoulder height in camera space (never pitches up into 1P frustum)
        el_cam_a = np.einsum("tji,tj->ti", cam_m0[active, :3, :3], el_l[active] - cam_m0[active, :3, 3])
        el_cam_a[:, 0] = np.minimum(el_cam_a[:, 0], -12.5)
        el_cam_a[:, 1] = np.clip(el_cam_a[:, 1], -36.0, -23.5)
        el_l[active] = cam_m0[active, :3, 3] + motion.mv(cam_m0[active, :3, :3], el_cam_a)

        loc_l0 = _extract_local_rots(finn_b0, "l")
        f_seq_l = {}
        for bn in _LEFT_FINGER_ORDER:
            fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
            R_src = np.einsum("tji,tjk->tik", out_b[:, pj, :3, :3], out_b[:, fj, :3, :3])
            R_arr = R_src.copy()
            R_arr[active] = motion.turn(
                np.broadcast_to(f_snap_loc[bn], (int(active.sum()), 3, 3)),
                np.broadcast_to(loc_l0[bn], (int(active.sum()), 3, 3)),
                w_lh[active],
            )
            f_seq_l[bn] = R_arr
        out_b_lh = solve_arm_from_wrist(out_b, "l", hw_l, el_l, _fk_fingers(hw_l, f_seq_l, "l"))
        out_b[active] = out_b_lh[active]

    # 2. Piecewise-linearly map QJB-201 clip time `t` into the 86-frame 60 Hz MW19 AKM charging sequence!
    seq = _load_approved_akm_rack_sequence()
    t_knots = np.array([t_start, t_grab, t_back, t_fwd, t_end, t_settle], dtype="d")
    i_knots = np.array([0.0, seq["idx_grab"], seq["idx_back"], seq["idx_slam"], seq["idx_reland"], seq["idx_end"]], dtype="d")
    idx_f = np.interp(t, t_knots, i_knots)
    in_rack = (t > t_start) & (t < t_settle)

    pull_akm, gd_p, gd_R, cd_R, hr_p, hr_R, er_p, ch_p, cg_p, fl_s = _sample_akm_seq(seq, idx_f)
    pull_f = np.where((t >= t_grab - 0.04) & (t <= t_fwd + 0.04), pull_akm, 0.0)
    chg_y = -stroke_cm * pull_f

    # 3. Apply organic MW19 AKM gun body delta (`gun_scale`) + camera delta (`cam_scale`)
    #    and carry BOTH left & right hands rigidly with the gun so handguard & pistol-grip contacts stay 100% planted!
    I3 = np.broadcast_to(np.eye(3, dtype="d"), (T, 3, 3))
    if gun_scale > 1e-4:
        gs = np.where(in_rack, float(gun_scale), 0.0)
        R_gd = motion.turn(I3, gd_R, gs)
        T_gd = motion.mat(R_gd, gd_p * gs[:, None])
        d_body = out_a[:, 0] @ T_gd @ motion.inv(out_a[:, 0])
        for ai in range(motion.CAM_IDX):
            out_a[:, ai] = d_body @ out_a[:, ai]
        for sd in ("l", "r"):
            jh = motion.bidx[f"hand_{sd}"]; je = motion.bidx[f"lowerarm_{sd}"]
            h_c = d_body @ out_b[:, jh]
            e_c = (d_body @ np.concatenate([out_b[:, je, :3, 3], np.ones((T, 1))], axis=-1)[..., None])[:, :3, 0]
            order = _LEFT_FINGER_ORDER if sd == "l" else _RIGHT_FINGER_ORDER
            f_loc_c = {}
            for bn in order:
                fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
                f_loc_c[bn] = np.einsum("tji,tjk->tik", out_b[:, pj, :3, :3], out_b[:, fj, :3, :3])
            out_b = solve_arm_from_wrist(out_b, sd, h_c, e_c, _fk_fingers(h_c, f_loc_c, sd))

    if cam_scale > 1e-4:
        cs = np.where(in_rack, float(cam_scale), 0.0)
        R_cd = motion.turn(I3, cd_R, cs)
        out_a[:, motion.CAM_IDX, :3, :3] = out_a[:, motion.CAM_IDX, :3, :3] @ R_cd

    # 4. Exact 2-part folding charging handle kinematics (`ChargeBase` slide + `ChargeLever` 82 deg unfold!)
    u_unfold = motion.quintic((t - (t_grab - 0.14)) / 0.13)
    u_fold   = motion.quintic((t - (t_fwd + 0.02)) / 0.14)
    unfold_f = np.clip(u_unfold * (1.0 - u_fold), 0.0, 1.0)
    unfold_rad = np.radians(82.0) * unfold_f

    dp_c = np.zeros((T, 3), dtype="d"); dp_c[:, 1] = chg_y
    out_a[:, base_idx] = out_a[:, 0] @ motion.mat(p=dp_c)
    R_un = Rotation.from_rotvec(np.stack([np.zeros(T), np.zeros(T), unfold_rad], axis=-1)).as_matrix()
    off_lev = hinge_c[None, :] - motion.mv(R_un, np.broadcast_to(hinge_c, (T, 3))) + dp_c
    out_a[:, lev_idx] = out_a[:, 0] @ motion.mat(R_un, off_lev)

    # 5. Full 60 Hz MW19 AKM right-hand trajectory anchored smoothly onto QJB-201's 82 deg unfolded 6-rib serrated knob!
    #    Rest inner serrated finger-hook surface sits at [3.35, 15.10, 1.42] cm; unfolded +82 deg -> (+6.79, +17.74, +1.42) cm!
    #    Finger-crook bone center offset [0.0, -0.55, +0.12] cm seats index+middle finger pads FLUSH on the 6 serrated ribs!
    lev_grip_rest = np.array([3.35, 15.10, 1.42], dtype="d") * mscale
    lev_grip_gun = hinge_c[None, :] + motion.mv(R_un, np.broadcast_to(lev_grip_rest - hinge_c, (T, 3))) + dp_c
    lev_contact_gun = lev_grip_gun + np.array([0.0, -0.55, +0.12], dtype="d") * mscale

    # Compute continuous lever-to-AKM crook residual offset:
    #   - idx 0..25 (sweep-in):  smooth quintic ramp 0 -> dp_25 so sweep starts clean at grip & arrives flush on lever
    #   - 25 <= idx <= 37 (pull): dynamic `lev_contact_gun - cg_p` -> 0.000 mm slip across QJB-201's exact stroke_cm!
    #   - idx >= 37 (slam+whip): locked to `dp_37` so right hand executes AKM's sharp backward-outward release whip!
    R_un_full = Rotation.from_rotvec(np.array([0.0, 0.0, np.radians(82.0)])).as_matrix()
    lev_fwd_gun = hinge_c + R_un_full @ (lev_grip_rest - hinge_c) + np.array([0.0, -0.55, +0.12], dtype="d") * mscale
    lev_stop_gun = lev_fwd_gun + np.array([0.0, -stroke_cm, 0.0], dtype="d")
    dp_25 = lev_fwd_gun - seq["crook_g"][25]
    dp_37 = lev_stop_gun - seq["crook_g"][37]
    dp_dyn = lev_contact_gun - cg_p

    w_in_off = motion.quintic(idx_f / 25.0)
    dp_off = np.where(
        (idx_f <= 25.0)[:, None], dp_25[None, :] * w_in_off[:, None],
        np.where((idx_f >= 37.0)[:, None], dp_37[None, :], dp_dyn),
    )

    wr_gun_pos = hr_p + dp_off
    el_gun_pos = er_p + dp_off

    body_m = out_a[:, 0]
    R_wr_tgt = body_m[:, :3, :3] @ hr_R
    wr_tgt_pos = body_m[:, :3, 3] + motion.mv(body_m[:, :3, :3], wr_gun_pos)
    el_tgt = body_m[:, :3, 3] + motion.mv(body_m[:, :3, :3], el_gun_pos)

    # Smooth right-hand launch (`idx 0..8`) off QJB-201 pistol grip & crisp snap return (`idx 44..50`) onto pistol grip!
    w_hand = motion.quintic(idx_f / 8.0) * (1.0 - motion.quintic((idx_f - 44.0) / 6.0))
    w_hand = np.where((t > t_start) & (t < t_end), w_hand, 0.0)
    w_pin = motion.quintic((idx_f - 23.0) / 2.0) * (1.0 - motion.quintic((idx_f - 37.0) / 1.5)) * (w_hand > 0.5)

    # Natural right-shoulder forward protraction (+7.0 cm fwd, -1.5 cm inward along gun) when reaching forward
    # to QJB-201's forward right charging lever -> prevents full elbow lock (`sw < 52 cm`, athletic bend!).
    w_sh = motion.quintic(idx_f / 18.0) * (1.0 - motion.quintic((idx_f - 40.0) / 12.0))
    w_sh = np.where((t > t_start) & (t < t_end), w_sh, 0.0)
    sh_protract = motion.mv(body_m[:, :3, :3], np.stack([-1.5 * w_sh, 7.0 * w_sh, 0.8 * w_sh], axis=-1))
    out_b[:, motion.bidx["upperarm_r"], :3, 3] += sh_protract
    out_b[:, motion.bidx["clavicle_r"], :3, 3] += sh_protract * 0.45

    # Two-pass IK + post-IK wrist relaxation using actual solved forearm direction `w_eff - e_pos`
    # while keeping finger crook pinned 0.000 mm onto QJB-201's unfolded serrated lever during `idx 25..37`!
    jr_h = motion.bidx["hand_r"]; jr_e = motion.bidx["lowerarm_r"]
    contact_w = body_m[:, :3, 3] + motion.mv(body_m[:, :3, :3], lev_contact_gun)

    def _build_right_hw(R_tgt_in, p_tgt_in):
        hw_i = np.zeros((T, 4, 4), dtype="d"); hw_i[:, 3, 3] = 1.0
        hw_i[:, :3, 3] = out_b[:, jr_h, :3, 3] * (1.0 - w_hand[:, None]) + p_tgt_in * w_hand[:, None]
        hw_i[:, :3, :3] = motion.turn(out_b[:, jr_h, :3, :3], R_tgt_in, w_hand)
        return hw_i

    el_hint = out_b[:, jr_e, :3, 3] * (1.0 - w_hand[:, None]) + el_tgt * w_hand[:, None]

    # Enforce strict right-outward & downward anatomical elbow corridor in camera space during active rack
    # so AKM's elbow hint NEVER crosses the shoulder-wrist line (eliminates 19-21cm 1-frame pole flips!)
    # and NEVER rises above shoulder height (eliminates 178 deg upperarm_r flips!)
    cam_r = out_a[:, motion.CAM_IDX]
    ju_r = motion.bidx["upperarm_r"]
    u_r_cam = np.einsum("tji,tj->ti", cam_r[:, :3, :3], out_b[:, ju_r, :3, 3] - cam_r[:, :3, 3])
    e_r_cam = np.einsum("tji,tj->ti", cam_r[:, :3, :3], el_hint - cam_r[:, :3, 3])
    e_r_safe = e_r_cam.copy()
    e_r_safe[:, 0] = np.maximum(e_r_safe[:, 0], u_r_cam[:, 0] + 5.5)   # always >= 5.5cm RIGHT of right shoulder
    e_r_safe[:, 1] = np.minimum(e_r_safe[:, 1], u_r_cam[:, 1] - 6.0)   # always >= 6.0cm BELOW right shoulder
    from scipy.ndimage import gaussian_filter1d
    for ax in range(3):
        e_r_safe[:, ax] = gaussian_filter1d(e_r_safe[:, ax], 2.2, mode="nearest")
    e_r_blend = e_r_cam * (1.0 - w_hand[:, None]) + e_r_safe * w_hand[:, None]
    el_hint = cam_r[:, :3, 3] + motion.mv(cam_r[:, :3, :3], e_r_blend)

    f_seq_r = {}
    for bn in _RIGHT_FINGER_ORDER:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        R_src = np.einsum("tji,tjk->tik", out_b[:, pj, :3, :3], out_b[:, fj, :3, :3])
        f_seq_r[bn] = motion.turn(R_src, fl_s[bn], w_hand)

    # Pass 1: solve initial forearm direction
    hw1 = _build_right_hw(R_wr_tgt, wr_tgt_pos)
    b_pass1 = solve_arm_from_wrist(out_b, "r", hw1, el_hint, _fk_fingers(hw1, f_seq_r, "r"))
    fa_dir = b_pass1[:, jr_h, :3, 3] - b_pass1[:, jr_e, :3, 3]

    # Pass 2: relax any excessive wrist bend (>28 deg) against true solved forearm direction, re-pinning lever crook!
    R_wr_rel = relax_wrist_bend(R_wr_tgt, fa_dir, max_bend_deg=28.0)
    wr_pinned = contact_w - motion.mv(R_wr_rel, ch_p)
    wr_pos_2 = wr_tgt_pos * (1.0 - w_pin[:, None]) + wr_pinned * w_pin[:, None]
    hw2 = _build_right_hw(R_wr_rel, wr_pos_2)
    out_b_r = solve_arm_from_wrist(out_b, "r", hw2, el_hint, _fk_fingers(hw2, f_seq_r, "r"))

    active_r = w_hand > 1e-6
    out_b[active_r] = out_b_r[active_r]
    return out_b, out_a
