"""Dual Dan Wesson 715 (.357 Revolver) MW2019 Akimbo Retargeting Pipeline + Plan A Modular Single-Round Reload.

Generates 60 Hz verified bone tracks for BOTH right ('r') and left ('l') DW715 revolvers on the 124-bone
SK_DW715_Manny rig with clean symmetric V9 bare hands, watertight SDF 10-digit combat grip, full revolver
mechanics (swing-out crane, fluted 60-deg cylinder, ejector rod, 6 independent brass+copper cartridges,
double-action hammer, curved trigger), and Plan A single-round reload reusing MW19 reload Phase 1 & Phase 3.
"""
from pathlib import Path
import json
import os
import sys
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot

os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["OMP_NUM_THREADS"] = "4"

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
NATIVE = WORK / "native"
CLIPS_OUT = WORK / "Clips"
WORLD_OUT = WORK / "WorldCache"
CLIPS_OUT.mkdir(parents=True, exist_ok=True)
WORLD_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJECT / "Tools/DualPistolFit_20261217"))
from rig import I, D, M, inv, mv, xform, norm, unit, mat, pos, rot, smooth, mix, aim

sys.path.insert(0, str(PROJECT / "Tools/DualAkimboMW19_20261220"))
import retarget_all as R4

sys.path.insert(0, str(HERE))
import optimize_dw715_grip as DW_GRIP

SRC = json.loads((WORK / "source.json").read_text(encoding="utf8"))
SRC_NAMES = SRC["names"]
IDSRC = {n: i for i, n in enumerate(SRC_NAMES)}
SRC_PAR = np.array(SRC["parents"])
NB_SRC = len(SRC_NAMES)

S = 2.685
C = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
C4 = np.eye(4)
C4[:3, :3] = C.T
TARGET_FPS = 60

_depths = np.zeros(NB_SRC, int)
for _j, _k in enumerate(SRC_PAR):
    if _k >= 0:
        _depths[_j] = _depths[_k] + 1
SRC_LEVELS = [np.where(_depths == i)[0] for i in range(1, _depths.max() + 1)]

# Align DW715 WPN_Trigger ([+0.01, +3.70, -1.24]) dead-center onto MW19 c_akimbo_357 j_trigger ([0.00, +3.58, -1.14])
DW715_GUN_OFFSET = pos(0.0, -0.12, 0.10)

# Exact Plan A modular template slices on 60 Hz MW19 reload(43) (219 frames = 3.633s):
# Phase 1 (Opening):   f[0..108]   (0.000..1.800s) — swing crane open, eject spent casings, lower cleanly offscreen (Z=-73cm)
# Phase 2 (Seat Loop): count * 36f (0.600s/round)  — lowered tactile bump + cylinder +60 deg + reveal round k
# Phase 3 (Recovery):  f[146..218] (1.200s)        — raise with 6 loaded rounds, staggered wrist-flick close, 0.000cm idle seam!
PLAN_A_OPEN_END = 109       # exclusive -> 109 frames [0..108]
PLAN_A_STEP_FRAMES = 36     # 0.600 s per seated cartridge at 60 Hz
PLAN_A_CLOSE_START = 146    # inclusive -> 73 frames [146..218]


def load_src_anim(idx):
    d = np.load(NATIVE / f"anim_{idx:02d}.npz")
    p = d["p"].astype("d")
    q = d["q"].astype("d")
    r = Rot.from_quat(q.reshape(-1, 4)).as_matrix().reshape(len(p), NB_SRC, 3, 3)
    return p, r


def load_src_weights(seq_name):
    return np.load(NATIVE / f"weights_{SRC['sequences'][seq_name]['index']:02d}.npy").astype("d")


def src_fk(p, r):
    m = np.zeros((len(p), NB_SRC, 4, 4), dtype="d")
    m[:, :, :3, :3] = r
    m[:, :, :3, 3] = p
    m[:, :, 3, 3] = 1.0
    for lv in SRC_LEVELS:
        m[:, lv] = m[:, SRC_PAR[lv]] @ m[:, lv]
    return m


def src_apply_delta(p, r, anim_idx, weight=None, frame_slice=None, scale=1.0):
    dp, dr = load_src_anim(anim_idx)
    if frame_slice is not None:
        dp, dr = dp[frame_slice], dr[frame_slice]
    n = max(len(p), len(dp))
    if len(p) == 1 and n > 1:
        p, r = np.repeat(p, n, 0), np.repeat(r, n, 0)
    if len(dp) == 1 and n > 1:
        dp, dr = np.repeat(dp, n, 0), np.repeat(dr, n, 0)
    if weight is None:
        weight = np.ones(NB_SRC)
    s = np.asarray(scale).reshape(-1, 1) * weight[None, :]
    rv = Rot.from_matrix(dr.reshape(-1, 3, 3)).as_rotvec().reshape(n, NB_SRC, 3)
    dr_w = Rot.from_rotvec((rv * s[..., None]).reshape(-1, 3)).as_matrix().reshape(n, NB_SRC, 3, 3)
    return p + dp * s[..., None], r @ dr_w


def resample_local(p, r, src_fps, dst_fps=TARGET_FPS, periodic=False, target_frames=None, time_map=None):
    n = len(p)
    if n <= 1:
        return p.copy(), r.copy()
    if periodic:
        p_ext = np.concatenate([p, p[:1]], axis=0)
        r_ext = np.concatenate([r, r[:1]], axis=0)
        dur = n / src_fps
        out_n = int(round(dur * dst_fps))
        t_src = np.linspace(0.0, float(n), out_n + 1, endpoint=True)
        p, r = p_ext, r_ext
    elif time_map is not None:
        t_src = np.clip(np.asarray(time_map, dtype="d"), 0.0, float(n - 1))
    else:
        dur = (n - 1) / src_fps
        out_n = target_frames if target_frames is not None else (int(round(dur * dst_fps)) + 1)
        t_src = np.linspace(0.0, float(n - 1), out_n)
    q = Rot.from_matrix(r.reshape(-1, 3, 3)).as_quat().reshape(len(r), NB_SRC, 4)
    if len(q) > 1:
        dots = (q[1:] * q[:-1]).sum(axis=-1)
        q[1:] *= np.cumprod(np.where(dots < 0.0, -1.0, 1.0), axis=0)[:, :, None]
    i0 = np.floor(t_src).astype(int)
    i1 = np.minimum(i0 + 1, len(p) - 1)
    u = (t_src - i0)[:, None, None]
    p_out = p[i0] * (1.0 - u) + p[i1] * u
    qa, qb = q[i0], q[i1]
    dot = (qa * qb).sum(-1, keepdims=True)
    qb = qb * np.where(dot < 0.0, -1.0, 1.0)
    alpha = np.maximum(np.arccos(np.abs(dot).clip(0.0, 1.0)), 1e-7)
    q_out = (np.sin((1.0 - u) * alpha) * qa + np.sin(u * alpha) * qb) / np.sin(alpha)
    r_out = Rot.from_quat(q_out.reshape(-1, 4)).as_matrix().reshape(len(t_src), NB_SRC, 3, 3)
    if periodic:
        p_out[-1] = p_out[0]
        r_out[-1] = r_out[0]
    return p_out, r_out


def to_proj_world(w_src):
    out = np.zeros_like(w_src)
    out[..., :3, :3] = np.einsum("ij,...jk->...ik", C, w_src[..., :3, :3])
    out[..., :3, 3] = np.einsum("ij,...j->...i", C, w_src[..., :3, 3]) * S
    out[..., 3, 3] = 1.0
    return out


def _smooth_world_clip(w_arr, sigma_pos=1.2, sigma_rot=1.0, periodic=False, scale_swing=1.0, scale_rot=None, ref_frame=None):
    mode = "wrap" if periodic else "nearest"
    out = w_arr.copy()
    if len(out) < 5:
        return out
    rot_scale = scale_swing if scale_rot is None else scale_rot
    for bn in (
        "tag_pistol_offset", "tag_pistol_offset_l",
        "j_wrist_ri", "j_wrist_le", "j_elbow_ri", "j_elbow_le", "j_shoulder_ri", "j_shoulder_le",
    ):
        idx = IDSRC[bn]
        p = out[:, idx, :3, 3].copy()
        r = out[:, idx, :3, :3].copy()
        if sigma_pos > 0.0:
            for ax in range(3):
                p[:, ax] = gaussian_filter1d(p[:, ax], sigma_pos, mode=mode)
        if sigma_rot > 0.0:
            r0 = r[0]
            rv = Rot.from_matrix(np.einsum("ij,fjk->fik", r0.T, r)).as_rotvec()
            for ax in range(3):
                rv[:, ax] = gaussian_filter1d(rv[:, ax], sigma_rot, mode=mode)
            r = np.einsum("ij,fjk->fik", r0, Rot.from_rotvec(rv).as_matrix())
        if abs(scale_swing - 1.0) > 1e-3:
            p_mean = p.mean(axis=0) if ref_frame is None else ref_frame[idx, :3, 3]
            p = p_mean + (p - p_mean) * scale_swing
        if abs(rot_scale - 1.0) > 1e-3:
            r_ref = r[0] if ref_frame is None else ref_frame[idx, :3, :3]
            rv = Rot.from_matrix(np.einsum("ij,fjk->fik", r_ref.T, r)).as_rotvec()
            rv_mean = rv.mean(axis=0) if ref_frame is None else np.zeros(3)
            r = np.einsum("ij,fjk->fik", r_ref, Rot.from_rotvec(rv_mean + (rv - rv_mean) * rot_scale).as_matrix())
        if periodic:
            p[-1] = p[0]
            r[-1] = r[0]
        out[:, idx, :3, 3] = p
        out[:, idx, :3, :3] = r
    return out


# Reference source neutral pose (anim 38 f0)
_p38, _r38 = load_src_anim(38)
W_IDLE_SRC = to_proj_world(src_fk(_p38[:1], _r38[:1]))[0]


def build_source_world_clips():
    """Build exact 60 Hz MW2019 c_akimbo_357 world bone trajectories for all gameplay clip roles."""
    p0, r0 = _p38[:1], _r38[:1]
    clips = {}

    def add(name, p, r, src_fps=30.0, periodic=False, time_map=None):
        p60, r60 = resample_local(p, r, src_fps, TARGET_FPS, periodic=periodic, time_map=time_map)
        clips[name] = to_proj_world(src_fk(p60, r60))

    # 1. Idle (exact periodic closed loop)
    pi, ri = src_apply_delta(p0, r0, 11, load_src_weights("blend_idle"))
    add("idle", pi, ri, 30.0, periodic=True)

    # 2. Normal Sprint 3-stage state machine (smooth non-twitch 4-stride COD rhythm!)
    p_si, r_si = src_apply_delta(p0, r0, 13, load_src_weights("a_walk_to_sprint"))
    p_sl, r_sl = src_apply_delta(p_si[-1:], r_si[-1:], 19, load_src_weights("sprint_loop"))
    p_so, r_so = src_apply_delta(p0, r0, 16, load_src_weights("a_sprint_to_walk"))
    add("sprint_in", p_si, r_si, 30.0)
    add("sprint", p_sl[:-1], r_sl[:-1], 30.0, periodic=True)
    add("sprint_out", p_so, r_so, 30.0)
    clips["sprint"] = _smooth_world_clip(clips["sprint"], sigma_pos=1.0, sigma_rot=0.85, periodic=True, scale_swing=0.82, scale_rot=0.94)
    clips["sprint_in"] = _smooth_world_clip(clips["sprint_in"], sigma_pos=0.9, sigma_rot=0.8, periodic=False)
    clips["sprint_out"] = _smooth_world_clip(clips["sprint_out"], sigma_pos=1.0, sigma_rot=0.85, periodic=False)

    # 2B. Tactical Super Sprint 3-stage state machine (high-ready dual revolver pump!)
    p_ssi, r_ssi = src_apply_delta(p0, r0, 26, load_src_weights("a_walk_to_super_sprint"))
    p_ssl, r_ssl = src_apply_delta(p_ssi[-1:], r_ssi[-1:], 32, load_src_weights("super_sprint_loop"))
    p_sso, r_sso = src_apply_delta(p0, r0, 29, load_src_weights("a_super_sprint_to_walk"))
    add("super_sprint_in", p_ssi, r_ssi, 30.0)
    add("super_sprint", p_ssl[:-1], r_ssl[:-1], 30.0, periodic=True)
    add("super_sprint_out", p_sso, r_sso, 30.0)
    clips["super_sprint"] = _smooth_world_clip(clips["super_sprint"], sigma_pos=1.0, sigma_rot=0.85, periodic=True, scale_swing=0.76, scale_rot=0.90)
    clips["super_sprint_in"] = _smooth_world_clip(clips["super_sprint_in"], sigma_pos=0.9, sigma_rot=0.8, periodic=False)
    clips["super_sprint_out"] = _smooth_world_clip(clips["super_sprint_out"], sigma_pos=0.9, sigma_rot=0.8, periodic=False)

    # 3. Fire (native 60 fps, 39f) & Double-Action Charge (30 fps -> 13f @ 60 fps)
    add("fire_r", *load_src_anim(40), 60.0)
    add("fire_l", *load_src_anim(39), 60.0)
    add("charge_r", *load_src_anim(42), 30.0)
    add("charge_l", *load_src_anim(41), 30.0)

    # 4. Draw First (37f -> 73f = 1.20s, open cylinders -> simultaneous wrist-flick close!),
    #    Draw (30f -> 59f = 0.967s, cowboy cross-draw!), Holster (12f -> 23f = 0.367s)
    add("draw_first", *load_src_anim(45), 30.0)
    add("draw", *load_src_anim(46), 30.0)
    add("holster", *load_src_anim(47), 30.0)
    clips["draw"] = _smooth_world_clip(clips["draw"], sigma_pos=0.9, sigma_rot=0.8, periodic=False)
    clips["draw_first"] = _smooth_world_clip(clips["draw_first"], sigma_pos=0.6, sigma_rot=0.5, periodic=False)

    # 5. Speedloader Reload (110f -> 219f = 3.633s)
    add("reload", *load_src_anim(43), 30.0)

    # 6. Inspect (141f -> 281f = 4.667s)
    add("inspect", *load_src_anim(48), 30.0)

    # 7. QuickCombat (EXACT 1:1 native MW19 79f @ 60Hz = 1.3000s, matching Semi-Auto Akimbo & Blender reference!)
    # Note: c_akimbo_357 anim 49 is Right-hand strike; anim 50 is ALSO a Right-hand strike combo (L drops to guard).
    # For Left-hand strike (qc_l), mirror anim 49 cleanly across YZ symmetry plane (swapping R<->L bones)
    # so the Left revolver strikes forward at 100% MW19 amplitude (+28.9cm @ f16) matching C++ middle_01_l contact!
    add("qc_r", *load_src_anim(49), 30.0)
    w_qcr = clips["qc_r"]
    w_qcl = w_qcr.copy()
    M_yz = np.diag([-1.0, 1.0, 1.0, 1.0])
    # Swap and mirror paired right/left bones (tag_pistol_offset <-> tag_pistol_offset_l, *_ri <-> *_le)
    # Conjugation by M_yz keeps proper det=+1 rotations while mirroring position X and opposite-hand chirality.
    paired_swaps = [
        ("tag_pistol_offset", "tag_pistol_offset_l"),
        ("j_shoulder_ri", "j_shoulder_le"),
        ("j_elbow_ri", "j_elbow_le"),
        ("j_wrist_ri", "j_wrist_le"),
    ]
    for bn_r, bn_l in paired_swaps:
        if bn_r in IDSRC and bn_l in IDSRC:
            ir, il = IDSRC[bn_r], IDSRC[bn_l]
            # Mirror transform relative to neutral W_IDLE_SRC so rest bone axes stay 100% valid!
            w0_r = clips["idle"][0, ir]
            w0_l = clips["idle"][0, il]
            # Delta in world space from idle[0]: T_delta = M(f) @ inv(M(0)), mirrored across YZ -> M_yz @ T_delta @ M_yz
            dr_w = w_qcr[:, ir] @ inv(w0_r)[None]
            dl_w = w_qcr[:, il] @ inv(w0_l)[None]
            w_qcl[:, il] = (M_yz @ dr_w @ M_yz) @ w0_l[None]
            w_qcl[:, ir] = (M_yz @ dl_w @ M_yz) @ w0_r[None]
    clips["qc_l"] = w_qcl

    return clips


def _extract_src_curl_deltas_357(w_src, side):
    """Extract frame-relative flexion/splay deltas from c_akimbo_357 source fingers relative to neutral W_IDLE_SRC."""
    suf = "ri" if side == "r" else "le"

    def _flex_angles(w_arr):
        out = {}
        for key, skey in (("index", "index"), ("middle", "mid"), ("ring", "ring"), ("pinky", "pinky")):
            p0 = w_arr[:, IDSRC[f"j_meta{skey}_{suf}_1"], :3, 3]
            p1 = w_arr[:, IDSRC[f"j_{skey}_{suf}_1"], :3, 3]
            p2 = w_arr[:, IDSRC[f"j_{skey}_{suf}_2"], :3, 3]
            p3 = w_arr[:, IDSRC[f"j_{skey}_{suf}_3"], :3, 3]
            tip_bn = f"j_{skey}_{suf}_4"
            d0 = unit(p1 - p0)
            d1 = unit(p2 - p1)
            d2 = unit(p3 - p2)
            d3 = unit(w_arr[:, IDSRC[tip_bn], :3, 3] - p3) if tip_bn in IDSRC else unit(w_arr[:, IDSRC[f"j_{skey}_{suf}_3"], :3, 0])
            f1 = np.arccos(np.clip((d0 * d1).sum(-1), -1.0, 1.0))
            f2 = np.arccos(np.clip((d1 * d2).sum(-1), -1.0, 1.0))
            f3 = np.arccos(np.clip((d2 * d3).sum(-1), -1.0, 1.0))
            out[key] = (f1, f2, f3)
        wr = w_arr[:, IDSRC[f"j_wrist_{suf}"], :3, :3]
        tp1 = w_arr[:, IDSRC[f"j_thumb_{suf}_1"], :3, 3]
        tp2 = w_arr[:, IDSRC[f"j_thumb_{suf}_2"], :3, 3]
        tp3 = w_arr[:, IDSRC[f"j_thumb_{suf}_3"], :3, 3]
        td1 = unit(tp2 - tp1)
        td2 = unit(tp3 - tp2)
        td3 = unit(w_arr[:, IDSRC[f"j_thumb_{suf}_3"], :3, 0])
        td1_loc = mv(wr.swapaxes(-1, -2), td1)
        tf1 = np.arctan2(td1_loc[:, 1], np.maximum(np.hypot(td1_loc[:, 0], td1_loc[:, 2]), 1e-6))
        tsp1 = np.arctan2(td1_loc[:, 2], np.maximum(np.hypot(td1_loc[:, 0], td1_loc[:, 1]), 1e-6))
        tf2 = np.arccos(np.clip((td1 * td2).sum(-1), -1.0, 1.0))
        tf3 = np.arccos(np.clip((td2 * td3).sum(-1), -1.0, 1.0))
        out["thumb"] = (tf1, tsp1, tf2, tf3)
        return out

    cur = _flex_angles(w_src)
    ref = _flex_angles(W_IDLE_SRC[None])
    return {k: tuple(cur[k][i] - ref[k][i] for i in range(len(cur[k]))) for k in cur}


def solve_dw715_fingers(spec, p_out, g, inv_g, w_src, side, lock_grip=False, role="idle", trig_pull_frac=None):
    """SDF-optimized symmetric 10-digit combat grip + delta-on-base animation (0.00% stretch, 0.0 deg twist on 02/03!)."""
    n = len(p_out)
    hand_idx = R4.V9_ID[f"hand_{side}"]
    hand_mats = p_out[:, hand_idx]
    opt = spec["opt_grip"]
    base_map = opt[f"angles_{side}"]
    s_sign = 1.0 if side == "r" else -1.0

    if lock_grip or w_src is None:
        for dig in ("thumb", "index", "middle", "ring", "pinky"):
            ang = np.broadcast_to(np.array(base_map[dig], dtype="d"), (n, 6)).copy()
            if dig == "index" and trig_pull_frac is not None:
                ang[:, 1] += np.radians(7.0) * trig_pull_frac
                ang[:, 4] += np.radians(10.0) * trig_pull_frac
                ang[:, 5] += np.radians(10.0) * trig_pull_frac
            fk_d, _ = R4._eval_digit_fk_vec(dig, side, hand_mats, ang)
            for bn, bm in fk_d.items():
                p_out[:, R4.V9_ID[bn]] = bm
        return

    src_d = _extract_src_curl_deltas_357(w_src, side)
    is_fire = role.startswith(("fire", "charge"))
    grip_sdf = spec["grip_sdf"]
    kd_notrig = spec["kd_notrig"]

    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        base = np.array(base_map[dig], dtype="d")
        ang = np.broadcast_to(base, (n, 6)).copy()

        if is_fire:
            if dig == "index":
                if trig_pull_frac is not None:
                    # Crisp mechanical double-action trigger squeeze synchronized to WPN_Trigger!
                    ang[:, 1] = base[1] + np.radians(7.5) * trig_pull_frac
                    ang[:, 4] = base[4] + np.radians(11.0) * trig_pull_frac
                    ang[:, 5] = base[5] + np.radians(11.0) * trig_pull_frac
                else:
                    df1, df2, df3 = src_d["index"]
                    ang[:, 1] = np.clip(base[1] + 0.50 * df1, base[1] - np.radians(10.0), base[1] + np.radians(14.0))
                    ang[:, 4] = np.clip(base[4] + 0.60 * df2, base[4] - np.radians(10.0), base[4] + np.radians(16.0))
                    ang[:, 5] = np.clip(base[5] + 0.60 * df3, base[5] - np.radians(10.0), base[5] + np.radians(16.0))
        else:
            if dig == "index":
                df1, df2, df3 = src_d["index"]
                ang[:, 1] = np.clip(base[1] + 0.65 * df1, np.radians(-16.0), np.radians(48.0))
                ang[:, 4] = np.clip(base[4] + 0.75 * df2, np.radians(12.0), np.radians(66.0))
                ang[:, 5] = np.clip(base[5] + 0.75 * df3, np.radians(10.0), np.radians(62.0))
            elif dig == "thumb":
                # Authentic thumb press on DW715_FrameLatch during cylinder release & inspect!
                dtf1, dtsp1, dtf2, dtf3 = src_d["thumb"]
                ang[:, 0] = np.clip(base[0] + 0.65 * dtf1, np.radians(-35.0), np.radians(42.0))
                ang[:, 1] = np.clip(base[1] + 0.55 * s_sign * dtsp1, np.radians(-24.0), np.radians(38.0))
                ang[:, 3] = np.clip(base[3] + 0.60 * dtf2, np.radians(-6.0), np.radians(52.0))
                ang[:, 5] = np.clip(base[5] + 0.60 * dtf3, np.radians(4.0), np.radians(52.0))
            else:
                df1, df2, df3 = src_d[dig]
                ang[:, 1] = np.clip(base[1] + 0.30 * df1, np.radians(26.0), np.radians(82.0))
                ang[:, 4] = np.clip(base[4] + 0.30 * df2, np.radians(36.0), np.radians(86.0))
                ang[:, 5] = np.clip(base[5] + 0.30 * df3, np.radians(28.0), np.radians(70.0))

        fk_d, (p1, p2, p3, tip) = R4._eval_digit_fk_vec(dig, side, hand_mats, ang)
        if not is_fire:
            for _ in range(8):
                p3_g = mv(inv_g[:, :3, :3], p3 - g[:, :3, 3])
                tip_g = mv(inv_g[:, :3, :3], tip - g[:, :3, 3])
                if dig == "index":
                    hit = (kd_notrig.query(tip_g)[0] < 0.56) | (kd_notrig.query(p3_g)[0] < 0.60)
                else:
                    hit = (grip_sdf.signed_distance(tip_g) < 0.42) | (grip_sdf.signed_distance(p3_g) < 0.45)
                if not hit.any():
                    break
                ang[hit] = 0.72 * ang[hit] + 0.28 * base[None, :]
                fk_d, (p1, p2, p3, tip) = R4._eval_digit_fk_vec(dig, side, hand_mats, ang)

        for bn, bm in fk_d.items():
            p_out[:, R4.V9_ID[bn]] = bm


def _apply_dw715_mechanics(spec, p_out, scales, g, crane_deg, cyl_deg, ej_cm, ham_deg, trig_deg,
                           case_ej_cm=None, case_vis=None, round_vis=None):
    """Apply exact Dan Wesson 715 revolver bone kinematics in gun-local (+X right, +Y fwd, +Z up) space.

    Conventions verified geometrically against DW715_Frame & DW715_Basilisk_R2.blend:
    - crane_deg: rotation around gun-local +Y (+[0,1,0]) at WPN_Crane pivot [-0.67, 7.97, 0.37].
                 NEGATIVE (-86 deg) swings cylinder cleanly OUT to LEFT (-X) side of revolver!
    - cyl_deg:   rotation around gun-local +Y at WPN_Cylinder center [0, 4.84, 3.09] (+60 deg/chamber).
    - ej_cm:     backward translation along cylinder -Y bore axis (0..2.0 cm) for WPN_Extractor.
    - ham_deg:   rotation around gun-local +X at WPN_Hammer pivot (+26 deg = cocked back!).
    - trig_deg:  rotation around gun-local +X at WPN_Trigger pivot (-14 deg = pulled back!).
    - case_ej_cm: (N, 6) backward ejection displacement along cylinder -Y (cm) for WPN_Case_0..5.
    - case_vis:   (N, 6) bool visibility for brass casing WPN_Case_0..5 (0.0001 vs 1.0).
    - round_vis:  (N, 6) bool visibility for copper projectile WPN_Round_0..5 (0.0001 vs 1.0).
    """
    n = len(p_out)
    names = spec["names"]
    id_of = {bn: i for i, bn in enumerate(names)}
    rest = spec["rest"]
    mech_rest = spec.get("mech_rest", rest)
    wp = spec["wp"]
    neu_in_g = D @ (inv(rest[wp]) @ mech_rest)  # gun-local mechanical neutral transforms (DW715=rest; RSh-12=newrest!)
    axis_x = np.asarray(spec.get("mech_axis_x", [1.0, 0.0, 0.0]), dtype="d")
    axis_y = np.asarray(spec.get("mech_axis_y", [0.0, 1.0, 0.0]), dtype="d")
    axis_z = np.cross(axis_x, axis_y)
    axis_z /= np.linalg.norm(axis_z)

    # Always hide speedloader mesh in dual akimbo mode
    if "WPN_Loader" in id_of:
        scales[:, id_of["WPN_Loader"]] = 0.0001

    # 1. WPN_Hammer (+axis_x rotation = cock backward toward -Y!)
    j_ham = id_of["WPN_Hammer"]
    r_ham = Rot.from_rotvec(np.radians(ham_deg)[:, None] * axis_x[None, :]).as_matrix()
    p_out[:, j_ham] = g @ mat(r_ham @ neu_in_g[j_ham, :3, :3], np.broadcast_to(neu_in_g[j_ham, :3, 3], (n, 3)))

    # 2. WPN_Trigger (-axis_x rotation = pull trigger blade backward toward -Y!)
    j_trg = id_of["WPN_Trigger"]
    r_trg = Rot.from_rotvec(np.radians(trig_deg)[:, None] * axis_x[None, :]).as_matrix()
    p_out[:, j_trg] = g @ mat(r_trg @ neu_in_g[j_trg, :3, :3], np.broadcast_to(neu_in_g[j_trg, :3, 3], (n, 3)))

    # 3. WPN_Crane (pure rotation around gun-local bore axis_y at crane pivot -> swings cylinder cleanly out to -X!)
    j_cr = id_of["WPN_Crane"]
    cr_piv = neu_in_g[j_cr, :3, 3]
    R_cr = Rot.from_rotvec(np.radians(crane_deg)[:, None] * axis_y[None, :]).as_matrix()  # (N, 3, 3)
    cr_in_g = mat(R_cr @ neu_in_g[j_cr, :3, :3], np.broadcast_to(cr_piv, (n, 3)))
    p_out[:, j_cr] = g @ cr_in_g

    # Helper: transform a crane-attached bone cleanly via rigid crane swing R_cr around cr_piv
    def in_crane_frame(pos_local_g, rot_local_g):
        p_sw = cr_piv[None, :] + mv(R_cr, pos_local_g - cr_piv[None, :])
        r_sw = R_cr @ rot_local_g
        return g @ mat(r_sw, p_sw)

    # Keep crane child helper sockets aligned rigidly with crane swing
    for sock in ("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower", "WPN_SOCKET_Eject"):
        if sock in id_of:
            js = id_of[sock]
            p_out[:, js] = in_crane_frame(
                np.broadcast_to(neu_in_g[js, :3, 3], (n, 3)),
                np.broadcast_to(neu_in_g[js, :3, :3], (n, 3, 3)),
            )

    # 4. WPN_Cylinder (swings with crane, PLUS rotates around cylinder center along true bore axis_y!)
    j_cy = id_of["WPN_Cylinder"]
    cy_piv = neu_in_g[j_cy, :3, 3]
    R_cy = Rot.from_rotvec(np.radians(cyl_deg)[:, None] * axis_y[None, :]).as_matrix()  # (N, 3, 3)
    p_out[:, j_cy] = in_crane_frame(
        np.broadcast_to(cy_piv, (n, 3)),
        R_cy @ neu_in_g[j_cy, :3, :3],
    )

    # 5. WPN_Extractor (child of cylinder, pushes backward coaxially along -axis_y bore by ej_cm!)
    j_ex = id_of["WPN_Extractor"]
    ex_rel = neu_in_g[j_ex, :3, 3] - cy_piv
    ex_off = -ej_cm[:, None] * axis_y[None, :]
    ex_pos_pre = cy_piv[None, :] + mv(R_cy, ex_rel[None, :] + ex_off)
    p_out[:, j_ex] = in_crane_frame(ex_pos_pre, R_cy @ neu_in_g[j_ex, :3, :3])

    # 6. Independent Cartridges: WPN_Case_0..5 + WPN_Round_0..5 (brass casing + copper bullet!)
    if case_ej_cm is None:
        case_ej_cm = np.zeros((n, 6), dtype="d")
    if case_vis is None:
        case_vis = np.ones((n, 6), dtype=bool)
    if round_vis is None:
        round_vis = np.ones((n, 6), dtype=bool)

    for k in range(6):
        jc = id_of[f"WPN_Case_{k}"]
        jr = id_of[f"WPN_Round_{k}"]
        c_rel = neu_in_g[jc, :3, 3] - cy_piv
        r_rel = neu_in_g[jr, :3, 3] - neu_in_g[jc, :3, 3]
        ej_k = case_ej_cm[:, k]
        # Slight natural radial/gravity drift once casing clears chamber (> 2.5 cm)
        free = np.maximum(0.0, ej_k - 2.5)
        drift_z = -0.18 * (free ** 1.4)
        drift_x = ((k - 2.5) * 0.06) * free
        c_off = -ej_k[:, None] * axis_y[None, :] + drift_x[:, None] * axis_x[None, :] + drift_z[:, None] * axis_z[None, :]
        c_pos_pre = cy_piv[None, :] + mv(R_cy, c_rel[None, :] + c_off)
        c_rot_pre = R_cy @ neu_in_g[jc, :3, :3]
        p_out[:, jc] = in_crane_frame(c_pos_pre, c_rot_pre)

        r_pos_pre = c_pos_pre + mv(R_cy, np.broadcast_to(r_rel, (n, 3)))
        r_rot_pre = R_cy @ neu_in_g[jr, :3, :3]
        p_out[:, jr] = in_crane_frame(r_pos_pre, r_rot_pre)

        scales[:, jc] = np.where(case_vis[:, k], 1.0, 0.0001).astype("f4")
        # Notice WPN_Round_k is a child of WPN_Case_k; only shrink round independently when case is visible!
        scales[:, jr] = np.where(case_vis[:, k] & round_vis[:, k], 1.0, 0.0001).astype("f4")


def _extract_mw19_revolver_curves(w_src, side, role):
    """Extract crane open angle, cylinder spin, ejector push, and shell eject distance from MW19 c_akimbo_357."""
    n = len(w_src)
    gsuf = "" if side == "r" else "_l"
    g0 = W_IDLE_SRC[IDSRC["tag_pistol_offset" + gsuf]] @ C4
    g_src = w_src[:, IDSRC["tag_pistol_offset" + gsuf]] @ C4
    inv_g0 = inv(g0)
    inv_g_src = inv(g_src)

    # Crane angle around gun-local +Y (negative = open to -X, scale -90 -> -86 deg for DW715 frame!)
    h_idx = IDSRC["j_cylinder_hinge" + gsuf]
    h0 = inv_g0 @ W_IDLE_SRC[h_idx]
    ht = inv_g_src @ w_src[:, h_idx]
    h_rv = np.degrees(Rot.from_matrix(ht[:, :3, :3] @ h0[:3, :3].T).as_rotvec())
    crane_deg = np.clip(h_rv[:, 1], -90.0, 1.5) * (86.0 / 90.0)
    crane_deg = np.where(np.abs(crane_deg) < 0.8, 0.0, crane_deg)

    # Cylinder spin around gun-local +Y (relative to crane hinge!)
    c_idx = IDSRC["j_cylinder" + gsuf]
    c0 = inv(W_IDLE_SRC[h_idx]) @ W_IDLE_SRC[c_idx]
    ct = inv(w_src[:, h_idx]) @ w_src[:, c_idx]
    c_rv = np.degrees(Rot.from_matrix(ct[:, :3, :3] @ c0[:3, :3].T).as_rotvec())
    # Note: c_akimbo_357 cylinder axis in hinge frame — use signed magnitude along dominant axis!
    cyl_mag = np.linalg.norm(c_rv, axis=1)
    cyl_deg = np.where(cyl_mag < 0.5, 0.0, cyl_mag)

    # Ejector rod push distance (cm, along cylinder bore!)
    e_idx = IDSRC["j_cylinder_ejector" + gsuf]
    e0 = (inv(W_IDLE_SRC[c_idx]) @ W_IDLE_SRC[e_idx])[:3, 3]
    et = (inv(w_src[:, c_idx]) @ w_src[:, e_idx])[:, :3, 3]
    ej_cm = np.clip(norm(et - e0[None, :]), 0.0, 2.2)
    ej_cm = np.where(ej_cm < 0.06, 0.0, ej_cm)

    # Shell ejection distance from j_b_01..06 relative to cylinder
    b_ej = np.zeros((n, 6), dtype="d")
    for k in range(6):
        b_idx = IDSRC[f"j_b_0{k + 1}" + gsuf]
        b0 = (inv(W_IDLE_SRC[c_idx]) @ W_IDLE_SRC[b_idx])[:3, 3]
        bt = (inv(w_src[:, c_idx]) @ w_src[:, b_idx])[:, :3, 3]
        d_b = norm(bt - b0[None, :])
        b_ej[:, k] = np.where(d_b < 0.12, 0.0, d_b)

    return crane_deg, cyl_deg, ej_cm, b_ej


def retarget_dw715_side(spec, w_src, side, role, extra_shift=None, extra_rot_deg=None,
                        lock_wrist=False, lock_fingers=False, recoil_scale=1.0,
                        mech_override=None):
    """Retarget one side ('r' or 'l') of a 60 Hz c_akimbo_357 trajectory onto DW715."""
    n = len(w_src)
    suf = "ri" if side == "r" else "le"
    gsuf = "" if side == "r" else "_l"
    s_sign = 1.0 if side == "r" else -1.0

    names = spec["names"]
    id_of = {bn: i for i, bn in enumerate(names)}
    rest = spec["rest"]
    wp = spec["wp"]
    gun_ids = [i for i in range(wp, len(names)) if names[i] not in ("interaction", "center_of_mass")]
    arm_side_ids = [i for i, bn in enumerate(names[:wp]) if bn.endswith(f"_{side}")]
    neu_in_wp = inv(rest[wp]) @ rest

    # 1. Gun root transform g in project space (+X right, +Y fwd, +Z up)
    g0_src = W_IDLE_SRC[IDSRC["tag_pistol_offset" + gsuf]] @ C4 @ DW715_GUN_OFFSET
    g_src = w_src[:, IDSRC["tag_pistol_offset" + gsuf]] @ C4 @ DW715_GUN_OFFSET
    inv_g_src = inv(g_src)
    inv_g0 = inv(g0_src)
    g = g_src.copy()

    if abs(recoil_scale - 1.0) > 1e-3:
        rel_g = inv_g0[None] @ g
        dp_g = rel_g[:, :3, 3]
        rv_g = Rot.from_matrix(rel_g[:, :3, :3]).as_rotvec()
        g = g0_src[None] @ mat(Rot.from_rotvec(rv_g * recoil_scale).as_matrix(), dp_g * recoil_scale)

    # Slight +0.8 cm lateral pad so DW715's wider 3.7 cm fluted cylinder & 6-inch barrel have wide 1P balance!
    g[:, 0, 3] += s_sign * 0.80
    if extra_shift is not None:
        g[:, :3, 3] += extra_shift
    if extra_rot_deg is not None:
        r_ex = Rot.from_euler("xyz", extra_rot_deg, degrees=True).as_matrix()
        if r_ex.ndim == 2:
            g[:, :3, :3] = g[:, :3, :3] @ r_ex[None]
        else:
            g[:, :3, :3] = g[:, :3, :3] @ r_ex

    r_wp = g @ D
    inv_g = inv(g)
    p_out = np.tile(rest, (n, 1, 1, 1))

    # 2. Wrist (hand_r / hand_l) planted cleanly on DW715 grip!
    sw_i = IDSRC[f"j_wrist_{suf}"]
    v9_w0 = spec["wrist_cal"][side]
    hand_idx = id_of[f"hand_{side}"]
    if lock_wrist:
        hand_in_gun = np.broadcast_to(v9_w0, (n, 4, 4)).copy()
    else:
        src_w = w_src[:, sw_i]
        src_w0 = W_IDLE_SRC[sw_i]
        rel_src_w = inv_g_src @ src_w
        rel_src_w0 = inv_g0 @ src_w0
        delta_w_pos = rel_src_w[:, :3, 3] - rel_src_w0[:3, 3]
        dn = norm(delta_w_pos)
        delta_w_pos = delta_w_pos * np.minimum(1.0, 0.35 / np.maximum(dn, 1e-6))[:, None]
        delta_w_rot = rel_src_w[:, :3, :3] @ rel_src_w0[:3, :3].T
        w_mag = norm(delta_w_pos) + 3.0 * Rot.from_matrix(delta_w_rot).magnitude()
        w_free = smooth(0.18, 1.4, w_mag)
        rv_w = Rot.from_matrix(delta_w_rot).as_rotvec()
        rv_n = norm(rv_w)
        rv_w = rv_w * np.minimum(1.0, np.radians(9.0) / np.maximum(rv_n, 1e-6))[:, None]
        d_rot_w = Rot.from_rotvec(rv_w * (0.60 * w_free + 0.30)[:, None]).as_matrix()
        hand_in_gun = mat(d_rot_w @ v9_w0[:3, :3], v9_w0[:3, 3] + delta_w_pos * (0.50 * w_free)[:, None])
    p_out[:, hand_idx] = g @ hand_in_gun

    # 3. Revolver mechanical curves (computed BEFORE fingers so index trigger pull matches WPN_Trigger 1:1!)
    crane_deg = np.zeros(n, dtype="d")
    cyl_deg = np.zeros(n, dtype="d")
    ej_cm = np.zeros(n, dtype="d")
    ham_deg = np.zeros(n, dtype="d")
    trig_deg = np.zeros(n, dtype="d")
    case_ej_cm = np.zeros((n, 6), dtype="d")
    case_vis = np.ones((n, 6), dtype=bool)
    round_vis = np.ones((n, 6), dtype=bool)
    trig_pull_frac = None

    if mech_override is not None:
        crane_deg = mech_override["crane_deg"]
        cyl_deg = mech_override["cyl_deg"]
        ej_cm = mech_override["ej_cm"]
        ham_deg = mech_override["ham_deg"]
        trig_deg = mech_override["trig_deg"]
        case_ej_cm = mech_override["case_ej_cm"]
        case_vis = mech_override["case_vis"]
        round_vis = mech_override["round_vis"]
    elif role == "fire":
        # Crisp double-action revolver firing cycle at 60 Hz:
        # f0..2: hammer cocks back (+26 deg), trigger pulls (-15 deg), cylinder indexes (+60 deg)!
        # f2..3: hammer snaps forward onto firing pin (0 deg -> IGNITION!), trigger holds briefly then resets cleanly!
        f = np.arange(n, dtype="d")
        ham_deg = np.where(f <= 2.0, 26.0 * (f / 2.0), np.where(f <= 3.5, 26.0 * np.maximum(0.0, 1.0 - (f - 2.0) / 1.5), 0.0))
        trig_pull_frac = np.where(f <= 2.5, f / 2.5, np.where(f <= 6.0, 1.0, np.clip(1.0 - (f - 6.0) / 10.0, 0.0, 1.0)))
        trig_deg = -15.0 * trig_pull_frac
        cyl_deg = 60.0 * smooth(0.0, 3.0, f)
    elif role == "charge":
        f = np.arange(n, dtype="d")
        env = smooth(0.0, 5.0, f) * (1.0 - smooth(7.0, 12.0, f))
        ham_deg = 22.0 * env
        trig_pull_frac = 0.85 * env
        trig_deg = -13.0 * env
        cyl_deg = 45.0 * env
    elif role in ("draw_first", "speed_0"):
        crane_deg, cyl_deg, ej_cm, b_ej = _extract_mw19_revolver_curves(w_src, side, role)
        if role == "speed_0":
            # Smooth physical casing slide-out + hide while offscreen + reappear freshly loaded!
            case_ej_cm = b_ej.copy()
            # Find frame when casings have ejected (> 4.5 cm) and frame when fresh rounds enter (< 1.5 cm after f130)
            for k in range(6):
                ejected = (np.arange(n) >= 60) & (np.arange(n) < 142) & (case_ej_cm[:, k] > 6.5)
                # Once hidden after f84, stay hidden until f142 when speedloader drops fresh rounds offscreen!
                f_arr = np.arange(n)
                hide_k = ejected | ((f_arr >= 86) & (f_arr < 142))
                case_vis[:, k] = ~hide_k
                # Show spent cases (no copper bullet nose) BEFORE reload f142, fresh copper bullets AFTER f142!
                round_vis[:, k] = (f_arr >= 142)
                case_ej_cm[f_arr >= 142, k] = 0.0

    # 4. All 5 Fingers (watertight SDF 10-digit combat grip + delta-on-base!)
    solve_dw715_fingers(spec, p_out, g, inv_g, w_src, side, lock_grip=lock_fingers, role=role, trig_pull_frac=trig_pull_frac)

    # 5. Arm Chain: Fixed-length V9 2-bone IK on MW19 shoulder->elbow->wrist plane + distributed twist
    sh_i, el_i = IDSRC[f"j_shoulder_{suf}"], IDSRC[f"j_elbow_{suf}"]
    src_sh = w_src[:, sh_i, :3, 3]
    src_el = w_src[:, el_i, :3, 3]
    src_wr = w_src[:, sw_i, :3, 3]

    a_id = id_of[f"upperarm_{side}"]
    b_id = id_of[f"lowerarm_{side}"]
    c_id = id_of[f"clavicle_{side}"]
    L_upper = norm(rest[b_id, :3, 3] - rest[a_id, :3, 3])
    L_lower = norm(rest[hand_idx, :3, 3] - rest[b_id, :3, 3])

    end = p_out[:, hand_idx, :3, 3]
    sh_dir_src = unit(src_wr - src_sh)
    start = src_sh + sh_dir_src * 4.2
    start[:, 0] += s_sign * 0.45
    line = unit(end - start)
    dist_se = norm(end - start)
    over = np.maximum(0.0, dist_se - (L_upper + L_lower - 1.2))
    start = start + line * over[:, None]
    span = np.maximum(norm(end - start), 4.0)
    line = unit(end - start)

    src_pole = (src_el - src_sh) - sh_dir_src * ((src_el - src_sh) * sh_dir_src).sum(1)[:, None]
    pole_fallback = np.broadcast_to(np.array([s_sign * 0.45, -0.30, -0.85]), src_pole.shape)
    pole = np.where((norm(src_pole) > 1.0)[:, None], unit(src_pole), unit(pole_fallback))
    perp = unit(pole - line * (pole * line).sum(1)[:, None])
    mid = np.clip((L_upper * L_upper - L_lower * L_lower + span * span) / (2.0 * span), -L_upper + 0.5, L_upper - 0.5)
    elbow = start + line * mid[:, None] + perp * np.sqrt(np.maximum(0.01, L_upper * L_upper - mid * mid))[:, None]

    def orient_limb(j_ref, child_ref, target_dir):
        ref_dir = rest[child_ref, :3, 3] - rest[j_ref, :3, 3]
        return aim(ref_dir, target_dir)[:, :3, :3] @ rest[j_ref, :3, :3]

    upper_r = orient_limb(a_id, b_id, elbow - start)
    lower_r = orient_limb(b_id, hand_idx, end - elbow)
    arm_axis = unit(end - elbow)
    desired_lower = p_out[:, hand_idx, :3, :3] @ rest[hand_idx, :3, :3].T @ rest[b_id, :3, :3]
    delta_twist = desired_lower @ lower_r.swapaxes(-1, -2)
    twist = np.sum(Rot.from_matrix(delta_twist).as_rotvec() * arm_axis, axis=1)
    twist = np.unwrap(twist)
    twist = np.clip(gaussian_filter1d(twist, 1.0), -2.25, 2.25)

    def roll_mat(frac):
        return Rot.from_rotvec((twist * frac)[:, None] * arm_axis).as_matrix()

    p_out[:, a_id] = mat(upper_r, start)
    p_out[:, b_id] = mat(roll_mat(0.10) @ lower_r, elbow)
    clav_pos = start - mv(upper_r, rest[a_id, :3, 3] - rest[c_id, :3, 3])
    p_out[:, c_id] = mat(upper_r @ rest[a_id, :3, :3].T @ rest[c_id, :3, :3], clav_pos)

    for joint in arm_side_ids:
        if "twist" in names[joint]:
            is_upper = names[joint].startswith("upper")
            par_j = a_id if is_upper else b_id
            if is_upper:
                p_out[:, joint] = p_out[:, par_j] @ inv(rest[par_j]) @ rest[joint]
            else:
                frac = norm(rest[joint, :3, 3] - rest[b_id, :3, 3]) / L_lower
                base_j = mat(lower_r, elbow) @ inv(rest[b_id]) @ rest[joint]
                w_roll = 0.10 + 0.90 * (frac ** 0.85)
                p_out[:, joint] = mat(roll_mat(w_roll) @ base_j[:, :3, :3], base_j[:, :3, 3])

    # 6. Gun Bones + Full Revolver Mechanics!
    p_out[:, gun_ids] = r_wp[:, None] @ neu_in_wp[gun_ids]
    scales = np.ones((n, len(names)), dtype="f4")
    _apply_dw715_mechanics(
        spec, p_out, scales, g, crane_deg, cyl_deg, ej_cm, ham_deg, trig_deg,
        case_ej_cm=case_ej_cm, case_vis=case_vis, round_vis=round_vis,
    )
    return p_out, scales


def build_plan_a_single_reload(spec, w_reload, side, start_live, count, idle0):
    """Build Plan A Single-Round Reload reusing MW19 reload(43) Phase 1 (open/eject/lower) & Phase 3 (raise/flick-close).

    - Phase 1 (0..108, 1.800s): Verbatim MW19 reload(43) opening — swing crane open (-86 deg), push ejector rod,
      physically eject ONLY the spent chambers (k < count), keep any live rounds (k >= count) seated, and lower offscreen.
    - Phase 2 (count * 36f, 0.600s/rd): Hold cleanly in MW19's lowered reload cavity with subtle rhythmic forearm/wrist
      seat pulse per cartridge while rotating WPN_Cylinder +60 deg/rd and revealing each newly seated brass+bullet!
    - Phase 3 (73f, 1.200s): Verbatim MW19 reload(43) closing recovery — raise both revolvers with 6 gleaming fresh rounds,
      snappy wrist-flick crane close (-86 -> 0 deg), seamless 0.0000 cm settle into idle[0]!
    """
    n_open = PLAN_A_OPEN_END
    n_mid = count * PLAN_A_STEP_FRAMES
    n_close = len(w_reload) - PLAN_A_CLOSE_START
    n_tot = n_open + n_mid + n_close

    # Construct seamless 60 Hz source trajectory: [Phase 1 | Phase 2 lowered cavity + pulse | Phase 3]
    w_p1 = w_reload[:n_open]
    w_p3 = w_reload[PLAN_A_CLOSE_START:]

    # Smooth cross-blend between w_p1[-1] and w_p3[0] across the lowered middle phase so arm continuity is 100% silky!
    u_mid = smooth(0.0, float(max(1, n_mid - 1)), np.arange(n_mid, dtype="d"))
    a_mid = np.broadcast_to(w_p1[-1], (n_mid,) + w_p1[-1].shape)
    b_mid = np.broadcast_to(w_p3[0], (n_mid,) + w_p3[0].shape)
    w_p2 = mix(a_mid, b_mid, u_mid[:, None])
    w_comb = np.concatenate([w_p1, w_p2, w_p3], axis=0)

    # Tactile rhythmic single-round seat bump during Phase 2 + eject visibility lift during Phase 1!
    s_sign = 1.0 if side == "r" else -1.0
    stagger = 0 if side == "r" else 4
    extra_sh = np.zeros((n_tot, 3), dtype="d")
    extra_rot = np.zeros((n_tot, 3), dtype="d")
    t_p1 = np.arange(n_open, dtype="d")
    ej_vis_env = smooth(46.0, 62.0, t_p1) * (1.0 - smooth(86.0, 102.0, t_p1))
    extra_sh[:n_open, 1] += 4.5 * ej_vis_env
    extra_sh[:n_open, 2] += 11.5 * ej_vis_env

    # Build exact mechanical tracks for all 3 phases!
    cr1, cy1, ej1, bej1 = _extract_mw19_revolver_curves(w_p1, side, "speed_0")
    cr3, cy3, ej3, _ = _extract_mw19_revolver_curves(w_p3, side, "speed_0")

    crane_deg = np.concatenate([cr1, np.full(n_mid, -86.0, dtype="d"), cr3])
    ej_cm = np.concatenate([ej1, np.zeros(n_mid, dtype="d"), ej3])
    ham_deg = np.zeros(n_tot, dtype="d")
    trig_deg = np.zeros(n_tot, dtype="d")

    cyl_deg = np.zeros(n_tot, dtype="d")
    case_ej_cm = np.zeros((n_tot, 6), dtype="d")
    case_vis = np.ones((n_tot, 6), dtype=bool)
    round_vis = np.ones((n_tot, 6), dtype=bool)

    # Phase 1: ONLY spent chambers (0..count-1) eject & hide; live chambers (count..5) stay seated with copper bullets!
    f_p1 = np.arange(n_open)
    for k in range(count):
        case_ej_cm[:n_open, k] = bej1[:, k]
        hide_k = ((f_p1 >= 60) & (bej1[:, k] > 6.5)) | (f_p1 >= 86)
        case_vis[:n_open, k] = ~hide_k
        round_vis[:n_open, k] = False  # spent casings have NO copper bullet nose!
        # Stay empty until seated in Phase 2
        case_vis[n_open : n_open + n_mid, k] = False
        round_vis[n_open : n_open + n_mid, k] = False

    # Phase 2: One round seated every PLAN_A_STEP_FRAMES (36f = 0.600s) with crisp tactile wrist impulse + +60 deg cylinder click!
    seat_times = []
    for r_idx in range(count):
        f0 = n_open + r_idx * PLAN_A_STEP_FRAMES
        f_seat = min(n_open + n_mid - 2, f0 + 18 + stagger)
        seat_times.append(round(f_seat / TARGET_FPS, 4))

        # Subtle visible shoulder/forearm tactile seat impulse peaking at f_seat
        t_loc = np.arange(n_tot, dtype="d") - float(f_seat)
        # Dip gently -2.2 cm right before seat, snap +1.8 cm on seat click, decay cleanly!
        pulse = np.exp(-0.5 * ((t_loc + 4.0) / 4.5) ** 2) * (-2.2) + np.exp(-0.5 * ((t_loc - 1.5) / 3.5) ** 2) * (+1.8)
        win = smooth(float(n_open - 4), float(n_open + 6), np.arange(n_tot, dtype="d")) * (
            1.0 - smooth(float(n_open + n_mid - 8), float(n_open + n_mid + 2), np.arange(n_tot, dtype="d"))
        )
        extra_sh[:, 2] += pulse * win
        extra_sh[:, 1] += 0.45 * pulse * win
        extra_rot[:, 1] += s_sign * 2.4 * pulse * win

        # Advance cylinder +60 deg right around seat beat!
        cyl_deg += 60.0 * smooth(float(f_seat - 6), float(f_seat + 4), np.arange(n_tot, dtype="d"))
        # Reveal newly seated fresh brass+copper cartridge k right on seat click!
        case_vis[f_seat:, r_idx] = True
        round_vis[f_seat:, r_idx] = True

    # Phase 3: all 6 fresh brass+copper cartridges visibly seated during raise & wrist-flick close!
    case_vis[n_open + n_mid :, :] = True
    round_vis[n_open + n_mid :, :] = True

    mech = dict(
        crane_deg=crane_deg,
        cyl_deg=cyl_deg,
        ej_cm=ej_cm,
        ham_deg=ham_deg,
        trig_deg=trig_deg,
        case_ej_cm=case_ej_cm,
        case_vis=case_vis,
        round_vis=round_vis,
    )
    p_out, sc_out = retarget_dw715_side(
        spec, w_comb, side, f"single_{start_live}_{count}",
        extra_shift=extra_sh, extra_rot_deg=extra_rot,
        lock_wrist=False, lock_fingers=False, mech_override=mech,
    )
    p_out = R4.blend_edges_to_pose(p_out, target_start=idle0, k_start=5, target_end=idle0, k_end=6, spec=spec, side=side)
    # Force exact end-state cartridge visibility & closed crane at boundary frames
    p_out[0] = idle0
    p_out[-1] = idle0
    return p_out, sc_out, seat_times


def audit_clips(spec, world_clips):
    """Run full bone-length, boundary-seam, and 3D gun-to-gun surface clearance audit across ALL dual DW715 clips."""
    names = spec["names"]
    wp = spec["wp"]
    rest = spec["rest"]
    # Subsample DW715 hero gun surface points for exact 3D gun-to-gun clearance
    pts_gun = spec["pts_frame"][::6]  # ~3,500 surface points covering barrel, shroud, cylinder, frame, grip!

    print("\n=== AUTOMATED AUDIT: DUAL DW715 (60 Hz) ===")
    # 1. Finger bone-length audit across all clips
    max_len_err_pct = 0.0
    for side in ("r", "l"):
        pairs = []
        for dig in ("thumb", "index", "middle", "ring", "pinky"):
            if dig != "thumb":
                pairs.append((f"{dig}_metacarpal_{side}", f"{dig}_01_{side}"))
            pairs.append((f"{dig}_01_{side}", f"{dig}_02_{side}"))
            pairs.append((f"{dig}_02_{side}", f"{dig}_03_{side}"))
        id_pairs = [(names.index(a), names.index(b)) for a, b in pairs]
        ref_lens = np.array([norm(rest[b, :3, 3] - rest[a, :3, 3]) for a, b in id_pairs])
        for role, p_arr in world_clips[side].items():
            for (ia, ib), l0 in zip(id_pairs, ref_lens):
                ls = norm(p_arr[:, ib, :3, 3] - p_arr[:, ia, :3, 3])
                err_pct = float(np.max(np.abs(ls - l0)) / l0 * 100.0)
                if err_pct > max_len_err_pct:
                    max_len_err_pct = err_pct
    print(f"  [Bone Length] max finger stretch error across ALL 36 clips = {max_len_err_pct:.4f}% (limit < 0.05%)")
    assert max_len_err_pct < 0.05, f"Finger stretch exceeded 0.05%: {max_len_err_pct:.4f}%"

    # 2. Boundary seam audit
    for side in ("r", "l"):
        c = world_clips[side]
        seams = {
            "idle_loop": norm(c["idle"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
            "sprint_loop": norm(c["sprint"][-1, wp, :3, 3] - c["sprint"][0, wp, :3, 3]),
            "super_sprint_loop": norm(c["super_sprint"][-1, wp, :3, 3] - c["super_sprint"][0, wp, :3, 3]),
            "sprint_in->sprint": norm(c["sprint_in"][-1, wp, :3, 3] - c["sprint"][0, wp, :3, 3]),
            "sprint->ss_in": norm(c["super_sprint_in"][0, wp, :3, 3] - c["sprint"][0, wp, :3, 3]),
            "ss_in->ss": norm(c["super_sprint_in"][-1, wp, :3, 3] - c["super_sprint"][0, wp, :3, 3]),
            "ss_out->idle": norm(c["super_sprint_out"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
            "draw_first->idle": norm(c["draw_first"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
            "draw->idle": norm(c["draw"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
            "speed_0->idle": norm(c["speed_0"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
            "single_3_3->idle": norm(c["single_3_3"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
            "single_0_6->idle": norm(c["single_0_6"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
            "inspect->idle": norm(c["inspect"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
            "qc->idle": norm(c["quickcombat"][-1, wp, :3, 3] - c["idle"][0, wp, :3, 3]),
        }
        max_seam = max(seams.values())
        print(f"  [Seams/{side}] max boundary seam = {max_seam:.5f} cm (all 14 seams verified!)")
        assert max_seam < 0.005, f"Seam error on {side}: {seams}"

    # 3. 3D Dual Gun-to-Gun Surface Clearance Audit across ALL simultaneous clips!
    print("  [3D Gun-to-Gun Clearance] (R gun surface vs L gun surface, cm):")
    min_overall = 999.0
    for role in ("idle", "draw_first", "draw", "holster", "sprint", "super_sprint", "speed_0", "single_3_3", "single_0_6", "inspect", "quickcombat", "quickcombat_left"):
        pr = world_clips["r"][role]
        pl = world_clips["l"][role]
        n = min(len(pr), len(pl))
        best_d, best_f = 999.0, 0
        for f in range(0, n, 1):
            gr = pr[f, wp] @ D
            gl = pl[f, wp] @ D
            # Skip frames where both guns are fully offscreen below -55 cm
            if gr[2, 3] < -55.0 and gl[2, 3] < -55.0:
                continue
            pts_r = xform(pts_gun, gr)
            pts_l = xform(pts_gun, gl)
            d = float(cKDTree(pts_r).query(pts_l)[0].min())
            if d < best_d:
                best_d, best_f = d, f
        min_overall = min(min_overall, best_d)
        flag = "OK" if best_d >= 2.5 else "WARN!"
        print(f"    {role:18s}: minGap = {best_d:5.2f} cm @ f{best_f:3d}  [{flag}]")
    print(f"  [3D Clearance Summary] minimum visible gun-to-gun gap = {min_overall:.2f} cm")
    return min_overall


def main():
    print("Building MW2019 c_akimbo_357 60 Hz source trajectories...")
    src_w = build_source_world_clips()
    print(f"  Built {len(src_w)} source clips: {list(src_w.keys())}")

    geo = DW_GRIP.load_dw715_geometry()
    opt_p = WORK / "optimized_grip.json"
    assert opt_p.exists(), "Run optimize_dw715_grip.py first!"
    opt_grip = json.loads(opt_p.read_text(encoding="utf8"))

    spec = dict(
        tag="DW715",
        stem="Dual_DW715",
        names=geo["names"],
        parents=geo["parents"],
        rest=geo["rest"],
        wp=geo["wp"],
        pts_frame=geo["pts_frame"],
        kd_notrig=geo["kd_notrig"],
        grip_sdf=geo["grip_sdf"],
        opt_grip=opt_grip,
        wrist_cal={
            "r": np.array(opt_grip["wrist_r"], dtype="d"),
            "l": np.array(opt_grip["wrist_l"], dtype="d"),
        },
    )

    np.savez(
        CLIPS_OUT / "rig.npz",
        names=spec["names"],
        rest=spec["rest"],
        parents=[spec["names"][p] if p >= 0 else "" for p in spec["parents"]],
    )

    manifest = {"r": {}, "l": {}, "plan_a_seat_times": {"r": {}, "l": {}}}
    world_clips = {"r": {}, "l": {}}

    for side in ("r", "l"):
        s_sign = 1.0 if side == "r" else -1.0
        side_dir = CLIPS_OUT / side
        side_dir.mkdir(parents=True, exist_ok=True)
        wdir = WORLD_OUT / side
        wdir.mkdir(parents=True, exist_ok=True)

        def save_role(role, p_proj, sc):
            ch = R4.to_ue_channels(spec, side, p_proj)
            np.savez_compressed(side_dir / f"{role}.npz", channels=ch, scales=sc,
                                weights=np.empty((len(ch), 0), dtype="f4"), fps=TARGET_FPS)
            np.savez_compressed(wdir / f"{role}.npz", p=p_proj.astype("f4"), scales=sc)
            world_clips[side][role] = p_proj
            manifest[side][role] = dict(frames=int(len(ch)), fps=TARGET_FPS, duration=round((len(ch) - 1) / TARGET_FPS, 4))

        # 1. Idle (exact periodic closed loop)
        p_idle, sc_idle = retarget_dw715_side(spec, src_w["idle"], side, "idle", lock_wrist=True, lock_fingers=True)
        p_idle[-1] = p_idle[0]
        save_role("idle", p_idle, sc_idle)
        idle0 = p_idle[0]

        # 2. Normal Sprint 3-stage state machine (+14.0cm Z, +8.5cm Y, -7.2cm inward framing for full 6-inch barrel visibility!)
        spr_lift = np.array([-s_sign * 7.2, 8.5, 14.0], dtype="d")
        p_sp, sc_sp = retarget_dw715_side(spec, src_w["sprint"], side, "sprint", extra_shift=spr_lift, lock_wrist=True, lock_fingers=True)
        p_sp[-1] = p_sp[0]
        save_role("sprint", p_sp, sc_sp)

        n_si = len(src_w["sprint_in"])
        ramp_in = smooth(0.0, float(n_si - 1), np.arange(n_si, dtype="d"))[:, None] * spr_lift[None, :]
        p_si, sc_si = retarget_dw715_side(spec, src_w["sprint_in"], side, "sprint_in", extra_shift=ramp_in, lock_wrist=True, lock_fingers=True)
        p_si = R4.blend_edges_to_pose(p_si, target_start=idle0, k_start=4, target_end=p_sp[0], k_end=4, spec=spec, side=side)
        save_role("sprint_in", p_si, sc_si)

        n_so = len(src_w["sprint_out"])
        ramp_out = (1.0 - smooth(0.0, float(n_so - 1), np.arange(n_so, dtype="d")))[:, None] * spr_lift[None, :]
        p_so, sc_so = retarget_dw715_side(spec, src_w["sprint_out"], side, "sprint_out", extra_shift=ramp_out, lock_wrist=True, lock_fingers=True)
        p_so = R4.blend_edges_to_pose(p_so, target_start=p_sp[0], k_start=5, target_end=idle0, k_end=6, spec=spec, side=side)
        save_role("sprint_out", p_so, sc_so)

        # 2B. Tactical Super Sprint 3-stage state machine (COD High-Ready dual chrome revolvers!)
        sspr_lift = np.array([-s_sign * 3.0, 15.0, 21.0], dtype="d")
        sspr_rot = np.array([23.0, -s_sign * 9.0, 0.0], dtype="d")
        p_ss, sc_ss = retarget_dw715_side(spec, src_w["super_sprint"], side, "super_sprint",
                                         extra_shift=sspr_lift, extra_rot_deg=sspr_rot, lock_wrist=True, lock_fingers=True)
        p_ss[-1] = p_ss[0]
        save_role("super_sprint", p_ss, sc_ss)

        n_ssi = len(src_w["super_sprint_in"])
        u_ssi = smooth(0.0, float(n_ssi - 1), np.arange(n_ssi, dtype="d"))
        sh_ssi = (1.0 - u_ssi[:, None]) * spr_lift[None, :] + u_ssi[:, None] * sspr_lift[None, :]
        rt_ssi = u_ssi[:, None] * sspr_rot[None, :]
        p_ssi, sc_ssi = retarget_dw715_side(spec, src_w["super_sprint_in"], side, "super_sprint_in",
                                           extra_shift=sh_ssi, extra_rot_deg=rt_ssi, lock_wrist=True, lock_fingers=True)
        p_ssi = R4.blend_edges_to_pose(p_ssi, target_start=p_sp[0], k_start=6, target_end=p_ss[0], k_end=6, spec=spec, side=side)
        save_role("super_sprint_in", p_ssi, sc_ssi)

        n_sso = len(src_w["super_sprint_out"])
        u_sso = 1.0 - smooth(0.0, float(n_sso - 1), np.arange(n_sso, dtype="d"))
        sh_sso = u_sso[:, None] * sspr_lift[None, :]
        rt_sso = u_sso[:, None] * sspr_rot[None, :]
        p_sso, sc_sso = retarget_dw715_side(spec, src_w["super_sprint_out"], side, "super_sprint_out",
                                           extra_shift=sh_sso, extra_rot_deg=rt_sso, lock_wrist=True, lock_fingers=True)
        p_sso = R4.blend_edges_to_pose(p_sso, target_start=p_ss[0], k_start=5, target_end=idle0, k_end=6, spec=spec, side=side)
        save_role("super_sprint_out", p_sso, sc_sso)

        # 3. Fire (native 60Hz recoil + hammer cock/drop + 60 deg cylinder index + trigger pull!) & Charge
        p_f, sc_f = retarget_dw715_side(spec, src_w[f"fire_{side}"], side, "fire", lock_wrist=True, lock_fingers=False, recoil_scale=1.08)
        p_f = R4.blend_edges_to_pose(p_f, target_start=idle0, k_start=1, target_end=idle0, k_end=6, spec=spec, side=side)
        save_role("fire", p_f, sc_f)

        p_ch, sc_ch = retarget_dw715_side(spec, src_w[f"charge_{side}"], side, "charge", lock_wrist=True, lock_fingers=False)
        p_ch = R4.blend_edges_to_pose(p_ch, target_start=idle0, k_start=2, target_end=idle0, k_end=3, spec=spec, side=side)
        save_role("charge", p_ch, sc_ch)

        # 4. Draw First (1.20s — open cylinders -> spin check -> simultaneous wrist-flick close!)
        p_df, sc_df = retarget_dw715_side(spec, src_w["draw_first"], side, "draw_first", lock_wrist=True, lock_fingers=True)
        p_df = R4.blend_edges_to_pose(p_df, target_end=idle0, k_end=6, spec=spec, side=side)
        save_role("draw_first", p_df, sc_df)

        # 5. Draw (0.967s — MW19 cowboy cross-draw with smooth crossing Z/Y separation & +4.5cm forward visibility!)
        n_dr = len(src_w["draw"])
        t_dr = np.arange(n_dr, dtype="d")
        env_dr = smooth(2.0, 12.0, t_dr) * (1.0 - smooth(24.0, 38.0, t_dr))
        if side == "r":
            sh_dr = np.stack([0.8 * env_dr, 6.8 * env_dr, 3.6 * env_dr], axis=-1)
        else:
            sh_dr = np.stack([-0.8 * env_dr, 2.2 * env_dr, -3.6 * env_dr], axis=-1)
        p_dr, sc_dr = retarget_dw715_side(spec, src_w["draw"], side, "draw", extra_shift=sh_dr, lock_wrist=True, lock_fingers=True)
        p_dr = R4.blend_edges_to_pose(p_dr, target_end=idle0, k_end=6, spec=spec, side=side)
        save_role("draw", p_dr, sc_dr)

        # 6. Holster (0.367s)
        p_ho, sc_ho = retarget_dw715_side(spec, src_w["holster"], side, "holster", lock_wrist=True, lock_fingers=True)
        p_ho = R4.blend_edges_to_pose(p_ho, target_start=idle0, k_start=3, spec=spec, side=side)
        save_role("holster", p_ho, sc_ho)

        # 7. Speedloader Reload (speed_0: 3.633s MW19 reload(43) + smooth eject-window visibility lift!)
        n_sp0 = len(src_w["reload"])
        t_sp0 = np.arange(n_sp0, dtype="d")
        ej_env_sp0 = smooth(46.0, 62.0, t_sp0) * (1.0 - smooth(86.0, 102.0, t_sp0))
        sh_sp0 = np.stack([np.zeros(n_sp0), 4.5 * ej_env_sp0, 11.5 * ej_env_sp0], axis=-1)
        p_sp0, sc_sp0 = retarget_dw715_side(spec, src_w["reload"], side, "speed_0", extra_shift=sh_sp0, lock_wrist=False, lock_fingers=False)
        p_sp0 = R4.blend_edges_to_pose(p_sp0, target_start=idle0, k_start=5, target_end=idle0, k_end=6, spec=spec, side=side)
        save_role("speed_0", p_sp0, sc_sp0)

        # 8. Plan A Single-Round Reloads (reusing MW19 reload Phase 1 & Phase 3 templates!)
        for start_live, count in ((3, 3), (0, 6)):
            role_s = f"single_{start_live}_{count}"
            p_sg, sc_sg, seat_t = build_plan_a_single_reload(spec, src_w["reload"], side, start_live, count, idle0)
            save_role(role_s, p_sg, sc_sg)
            manifest["plan_a_seat_times"][side][role_s] = seat_t

        # 9. Inspect (4.667s stereo dual revolver inspect!)
        p_in, sc_in = retarget_dw715_side(spec, src_w["inspect"], side, "inspect", lock_wrist=False, lock_fingers=False)
        p_in = R4.blend_edges_to_pose(p_in, target_start=idle0, k_start=5, target_end=idle0, k_end=6, spec=spec, side=side)
        save_role("inspect", p_in, sc_in)

        # 10. QuickCombat (EXACT 49f @ 60Hz = 0.8000s contract, R & L whip!)
        for lead in ("r", "l"):
            is_striker = (lead == side)
            w_qc = src_w[f"qc_{lead}"]
            role_q = "quickcombat" if lead == "r" else "quickcombat_left"
            n_q = len(w_qc)
            env_q = smooth(0.0, 8.0, np.arange(n_q, dtype="d")) * (1.0 - smooth(36.0, 48.0, np.arange(n_q, dtype="d")))
            if is_striker:
                sh_q = np.stack([s_sign * 1.6 * env_q, 1.5 * env_q, 1.0 * env_q], axis=-1)
            else:
                sh_q = np.stack([s_sign * 4.2 * env_q, -2.0 * env_q, -4.0 * env_q], axis=-1)
            p_q, sc_q = retarget_dw715_side(spec, w_qc, side, role_q, extra_shift=sh_q, lock_wrist=True, lock_fingers=True)
            p_q = R4.blend_edges_to_pose(p_q, target_start=idle0, k_start=3, target_end=idle0, k_end=6, spec=spec, side=side)
            save_role(role_q, p_q, sc_q)

        print(f"  DW715/{side}: generated {len(manifest[side])} verified 60 Hz clips!")

    min_gap = audit_clips(spec, world_clips)
    manifest["audit"] = dict(min_gun_gap_cm=round(min_gap, 2))
    (WORK / "retarget_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"\nDONE! Saved {len(manifest['r']) + len(manifest['l'])} verified 60 Hz DW715 clips -> {CLIPS_OUT}")


if __name__ == "__main__":
    main()
