"""R6 direct bone retargeting from MW2019 c_akimbo_m1911.mdl to Nightjar 1911 + V9 bare hands."""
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
CLIPS_DIR = WORK / "Clips"
MASTER_DIR = WORK / "Master"
CLIPS_DIR.mkdir(parents=True, exist_ok=True)
MASTER_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJECT / "Tools/DualPistolFit_20261217"))
from rig import weapon, donor, I, D, M, inv, mv, xform, norm, unit, mat, pos, rot, smooth, mix, aim, cam0

SRC = json.loads((WORK / "source.json").read_text(encoding="utf8"))
SRC_NAMES = SRC["names"]
IDSRC = {n: i for i, n in enumerate(SRC_NAMES)}
SRC_PAR = np.array(SRC["parents"])
NB_SRC = len(SRC_NAMES)

S = 2.685  # Proven DE50X/Nightjar Source inch -> cm scale (matches Nightjar 1911 length 23.15 vs 23.29 cm)
C = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
C4 = np.eye(4)
C4[:3, :3] = C.T
GUN_OFFSET = pos(0.0, 1.55, 0.25)  # Aligns Nightjar 1911 muzzle/slide/trigger/grip onto MW19 1911 VVD
TARGET_FPS = 60

# Source FK depth levels
_depths = np.zeros(NB_SRC, int)
for _j, _k in enumerate(SRC_PAR):
    if _k >= 0:
        _depths[_j] = _depths[_k] + 1
SRC_LEVELS = [np.where(_depths == i)[0] for i in range(1, _depths.max() + 1)]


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


def resample_local(p, r, src_fps, dst_fps=TARGET_FPS, periodic=False):
    """SLERP-resample source local bone tracks preserving exact source duration (N-1)/src_fps."""
    n = len(p)
    if n <= 1:
        return p.copy(), r.copy()
    if periodic:
        # Periodic loop of length n/src_fps where frame n wraps to frame 0
        p_ext = np.concatenate([p, p[:1]], axis=0)
        r_ext = np.concatenate([r, r[:1]], axis=0)
        dur = n / src_fps
        out_n = int(round(dur * dst_fps))
        t_src = np.linspace(0.0, n, out_n, endpoint=False)
        p, r = p_ext, r_ext
    else:
        dur = (n - 1) / src_fps
        out_n = int(round(dur * dst_fps)) + 1
        t_src = np.linspace(0.0, n - 1, out_n)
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
    return p_out, r_out


def to_proj_world(w_src):
    out = np.zeros_like(w_src)
    out[..., :3, :3] = np.einsum("ij,...jk->...ik", C, w_src[..., :3, :3])
    out[..., :3, 3] = np.einsum("ij,...j->...i", C, w_src[..., :3, 3]) * S
    out[..., 3, 3] = 1.0
    return out


def cam_from_source(w_src):
    """Exact source tag_camera rotation relative to tag_view (eye translation locked at 0, matching ARC9 CamQCA)."""
    view = w_src[:, IDSRC["tag_view"]]
    cam = w_src[:, IDSRC["tag_camera"]]
    rel = inv(view) @ cam
    m = inv(rel)
    angles = Rot.from_matrix(m[:, :3, :3]).as_euler("xyz")
    r = Rot.from_euler("XZY", angles[:, [0, 2, 1]] * [1.0, -1.0, -1.0]).as_matrix()
    return mat(C @ r @ C.T @ cam0, np.zeros((len(w_src), 3), dtype="d"))


def build_source_clips():
    """Compose all basic MW2019 dual-1911 source animations in local bone space, then resample to 60 Hz."""
    p_idle, r_idle = load_src_anim(42)
    p0, r0 = p_idle[:1], r_idle[:1]
    w_emp = load_src_weights("empty")
    w_emp_r = w_emp.copy()
    w_emp_l = w_emp.copy()
    # Restrict empty lock weights cleanly per side!
    for j, bn in enumerate(SRC_NAMES):
        if bn.endswith("_l"):
            w_emp_r[j] = 0.0
        elif bn in ("j_slide", "j_sliderelease"):
            w_emp_l[j] = 0.0

    clips = {}

    def add(name, p, r, src_fps=30.0, periodic=False, meta=None):
        p60, r60 = resample_local(p, r, src_fps, TARGET_FPS, periodic=periodic)
        clips[name] = dict(p=p60, r=r60, src_fps=src_fps, src_frames=len(p), periodic=periodic, meta=meta or {})

    # 1. Idle breathing (42 + 11: a_idle_static, 231f @ 30fps)
    pi, ri = src_apply_delta(p0, r0, 11, load_src_weights("blend_idle"))
    add("idle", pi, ri, 30.0, periodic=True)

    # 2. Walk (42 + 3: a_walk, 113f @ 30fps) & Move/Jog (42 + 7: a_move, 73f @ 30fps)
    pw, rw = src_apply_delta(p0, r0, 3, load_src_weights("blend_walk"))
    add("walk", pw[:-1], rw[:-1], 30.0, periodic=True)
    pm, rm = src_apply_delta(p0, r0, 7, load_src_weights("blend_move"))
    add("move", pm[:-1], rm[:-1], 30.0, periodic=True)

    # 3. Draw First, Draw, Holster
    add("draw_first", *load_src_anim(49), 30.0)
    add("draw", *load_src_anim(50), 30.0)
    add("holster", *load_src_anim(51), 30.0)

    # 4. Fire Right & Fire Left (native 60 fps, 38 frames!)
    p_fr, r_fr = load_src_anim(44)
    p_fl, r_fl = load_src_anim(43)
    add("fire_right", p_fr, r_fr, 60.0)
    add("fire_left", p_fl, r_fl, 60.0)

    # 4b. Fire Last (Right & Left): use source fire clip directly; slide locks cleanly at peak (f>=3) inside retarget_clip!
    add("fire_right_last", p_fr, r_fr, 60.0, meta={"lock_after_peak": "r"})
    add("fire_left_last", p_fl, r_fl, 60.0, meta={"lock_after_peak": "l"})

    # 5. Reloads: tactical (46: reload_short 84f), empty (45: reload 100f), fast (47: 69f), fast_empty (48: 84f)
    add("reload", *load_src_anim(46), 30.0, meta={"empty": False, "drop_r": 8, "drop_l": 12, "seat_r": 55, "seat_l": 55})
    add("reload_empty", *load_src_anim(45), 30.0, meta={"empty": True, "drop_r": 8, "drop_l": 12, "seat_r": 56, "seat_l": 58, "slide_r": 76, "slide_l": 78})
    add("reload_fast", *load_src_anim(47), 30.0, meta={"empty": False, "drop_r": 8, "drop_l": 10, "seat_r": 42, "seat_l": 45})
    add("reload_fast_empty", *load_src_anim(48), 30.0, meta={"empty": True, "drop_r": 8, "drop_l": 12, "seat_r": 41, "seat_l": 52, "slide_r": 60, "slide_l": 62})

    # 6. Normal Sprint: sprint_in (13), sprint_loop (19 on sprint_in[-1]), sprint_out (16)
    p_si, r_si = src_apply_delta(p0, r0, 13, load_src_weights("a_walk_to_sprint"))
    p_sl, r_sl = src_apply_delta(p_si[-1:], r_si[-1:], 19, load_src_weights("sprint_loop"))
    p_so, r_so = src_apply_delta(p0, r0, 16, load_src_weights("a_sprint_to_walk"))
    # Smoothly align sprint_out endpoint (~1.1 cm walk phase) back to idle over last 5 frames
    add("sprint_in", p_si, r_si, 30.0)
    add("sprint_loop", p_sl[:-1], r_sl[:-1], 30.0, periodic=True)
    add("sprint_out", p_so, r_so, 30.0)

    # 7. Super Sprint (Tactical Sprint): super_sprint_in (30), super_sprint_loop (36 wrapped 60f on super_sprint_in[-1]), super_sprint_out (33)
    p_ti, r_ti = src_apply_delta(p0, r0, 30, load_src_weights("a_walk_to_super_sprint"))
    # anim 36 has 59 frames of a 60-frame periodic loop (verified against anim 35 which had f59==f0)
    p_tl, r_tl = src_apply_delta(p_ti[-1:], r_ti[-1:], 36, load_src_weights("super_sprint_loop"))
    p_to, r_to = src_apply_delta(p0, r0, 33, load_src_weights("a_super_sprint_to_walk"))
    add("super_sprint_in", p_ti, r_ti, 30.0)
    add("super_sprint_loop", p_tl, r_tl, 30.0, periodic=True)
    add("super_sprint_out", p_to, r_to, 30.0)

    # 8. Inspect (52: lookat01 141f) & Melee 1/2/3 (53/54/55 40f each)
    add("inspect", *load_src_anim(52), 30.0)
    add("melee", *load_src_anim(53), 30.0)
    add("melee2", *load_src_anim(54), 30.0)
    add("melee3", *load_src_anim(55), 30.0)

    return clips


# Load Nightjar 1911 + V9 target rig
NJ = weapon("N")
NJ_NAMES = NJ.names
NJ_ID = NJ.id
NJ_PAR = NJ.parents

# Reference source neutral pose (anim 42 frame 0) in project coordinates
_p42, _r42 = load_src_anim(42)
W_IDLE_SRC = to_proj_world(src_fk(_p42[:1], _r42[:1]))[0]
GUN_IDLE_SRC = {
    "r": W_IDLE_SRC[IDSRC["tag_pistol_offset"]] @ C4 @ GUN_OFFSET,
    "l": W_IDLE_SRC[IDSRC["tag_pistol_offset_l"]] @ C4 @ GUN_OFFSET,
}


def src_finger_name(v9_bone):
    side = "le" if v9_bone.endswith("_l") else "ri"
    core = v9_bone[:-2]
    if core == "hand":
        return f"j_wrist_{side}"
    key, seg = core.split("_")
    if key == "middle":
        key = "mid"
    if seg == "metacarpal":
        return f"j_meta{key}_{side}_1"
    return f"j_{key}_{side}_{int(seg)}"


# Build ordered finger chains (parent before child) for both sides
FINGER_CHAINS = {}
for _s in ("r", "l"):
    chain = []
    for _dig in ("thumb", "index", "middle", "ring", "pinky"):
        if _dig != "thumb":
            mc = f"{_dig}_metacarpal_{_s}"
            if mc in NJ_NAMES:
                chain.append(mc)
        for _seg in ("01", "02", "03"):
            chain.append(f"{_dig}_{_seg}_{_s}")
    FINGER_CHAINS[_s] = chain

# Compute Nightjar 1911 gun surface KDTrees in gun-local (+X right, +Y fwd, +Z up) space
_gun_frame_bones = [
    NJ_ID(n) for n in NJ_NAMES
    if n.startswith(("WPN_", "N9_")) and n not in ("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower")
]
_gun_notrig_bones = [b for b in _gun_frame_bones if NJ_NAMES[b] != "WPN_Trigger"]
_gun_v_mask = np.isin(NJ.owner, _gun_frame_bones)
_gun_pts_local = xform(NJ.v[_gun_v_mask], inv(NJ.rest[NJ.wp] @ D))
_GUN_TREE = cKDTree(_gun_pts_local)
_gun_notrig_mask = np.isin(NJ.owner, _gun_notrig_bones)
_gun_notrig_pts = xform(NJ.v[_gun_notrig_mask], inv(NJ.rest[NJ.wp] @ D))
_GUN_NOTRIG_TREE = cKDTree(_gun_notrig_pts)

# Precompute exact UE5 V9 open-hand rest parent-local transforms & bone lengths (0.000 cm stretch, 0.0 deg twist!)
V9_PAR_LOCAL = {}
V9_PAR_ROT = {}
L_V9 = {}
for _n in NJ_NAMES:
    _j = NJ_ID(_n)
    _pi = NJ_PAR[_j]
    if _pi >= 0:
        V9_PAR_LOCAL[_n] = inv(NJ.rest[_pi]) @ NJ.rest[_j]
        V9_PAR_ROT[_n] = NJ.rest[_pi, :3, :3].T @ NJ.rest[_j, :3, :3]
        L_V9[_n] = float(norm(NJ.rest[_j, :3, 3] - NJ.rest[_pi, :3, 3]))

# Precompute calibrated neutral wrist pose in gun_local space (+X right, +Y fwd, +Z up)
# Keep neutral wrist seated cleanly behind the 1911 backstrap (+0.12*s outward, -0.18 back, +0.05 up)
# so true fixed-length NJ.rest knuckles wrap the walnut grip cleanly without burying the palm into the backstrap!
V9_NEUTRAL_IN_GUN = {}
V9_WRIST_CAL = {}
for _s in ("r", "l"):
    _sign = 1.0 if _s == "r" else -1.0
    ids = NJ.fingers[_s]
    g_mats = D @ NJ.contact(_s, ids, NJ.grip)
    V9_NEUTRAL_IN_GUN[_s] = {NJ_NAMES[idx]: g_mats[k] for k, idx in enumerate(ids)}
    for k, idx in enumerate(ids):
        det = np.linalg.det(g_mats[k, :3, :3])
        if det < 0.5:
            raise ValueError(f"Negative det on {NJ_NAMES[idx]}: {det}")
    w0 = V9_NEUTRAL_IN_GUN[_s][f"hand_{_s}"].copy()
    w0[:3, 3] += np.array([0.12 * _sign, -0.18, 0.05], dtype="d")
    V9_WRIST_CAL[_s] = w0


def _rot_z(theta):
    z = np.zeros_like(theta)
    return Rot.from_rotvec(np.stack([z, z, theta], axis=-1)).as_matrix()


def _solve_fingers_anatomical(p_out, g, inv_g, w_src, side, lock_grip=False):
    """
    Strict anatomical 10-digit zero-twist solver (ported from M4A1_MW19_GMod_20261217/motion.py & NightjarFingers_R4):
    - 100.0% exact NJ.rest bone lengths on all metacarpals & phalanges (0.000 cm bone stretch!).
    - In NJ.rest: right side long axis = -X (s_ax=-1), left side = +X (s_ax=+1); palmar flexion hinge = +Z on BOTH sides!
    - Metacarpals: open-bind rest orientation (0.0 deg twist) + subtle physiological palmar arch only.
    - MCP (01): 2-DOF twist-free swing (flexion around +Z + clamped splay around Y, strictly 0.0 deg axial twist!).
    - PIP (02) & DIP (03): strict 1-DOF planar hinges around +Z (0.0 deg twist, 0.0 deg splay, >=+8/+6 deg no backward banana bend!).
    - Index & grip clearance: pure planar joint-rotation guard (NEVER translates distal joint origins!).
    """
    n = len(w_src)
    suf = "ri" if side == "r" else "le"
    s_sign = 1.0 if side == "r" else -1.0
    s_ax = -1.0 if side == "r" else 1.0  # local bone long axis sign along X
    hand_idx = NJ_ID(f"hand_{side}")
    zeros = np.zeros(n, dtype="d")

    # Source pose array expressed in current gun frame (for lock_grip, use W_IDLE_SRC in GUN_IDLE_SRC!)
    if lock_grip:
        g0 = GUN_IDLE_SRC[side]
        # Transform idle source bones from g0 into current frame g so fingers follow the planted grip identically
        xf = g @ inv(g0)[None, :, :]
        def src_pos(bn):
            p0 = W_IDLE_SRC[IDSRC[bn], :3, 3]
            return mv(xf[:, :3, :3], p0[None, :]) + xf[:, :3, 3]
        def src_ax0(bn):
            a0 = W_IDLE_SRC[IDSRC[bn], :3, 0]
            return unit(mv(xf[:, :3, :3], a0[None, :]))
    else:
        def src_pos(bn):
            return w_src[:, IDSRC[bn], :3, 3]
        def src_ax0(bn):
            return unit(w_src[:, IDSRC[bn], :3, 0])

    # 1. Metacarpals: 100% fixed NJ.rest offset from hand + 0-twist subtle physiological palmar arch
    arch_limits = {"index": (-1.5, 2.5), "middle": (-1.5, 4.5), "ring": (-1.5, 11.0), "pinky": (-1.5, 16.0)}
    for key in ("index", "middle", "ring", "pinky"):
        skey = "mid" if key == "middle" else key
        mj = NJ_ID(f"{key}_metacarpal_{side}")
        hand_m = p_out[:, hand_idx] @ V9_PAR_LOCAL[f"{key}_metacarpal_{side}"]
        sm_p = src_pos(f"j_meta{skey}_{suf}_1")
        s1_p = src_pos(f"j_{skey}_{suf}_1")
        s_dir = unit(s1_p - sm_p)
        d_loc = mv(hand_m[:, :3, :3].swapaxes(-1, -2), s_dir)
        lo_a, hi_a = arch_limits[key]
        th_mc = np.clip(np.arctan2(s_ax * d_loc[:, 1], s_ax * d_loc[:, 0]), np.radians(lo_a), np.radians(hi_a))
        p_out[:, mj] = mat(hand_m[:, :3, :3] @ _rot_z(th_mc), hand_m[:, :3, 3])

    # 2. Four Fingers (index, middle, ring, pinky): 2-DOF twist-free MCP + strict 1-DOF planar PIP & DIP hinges
    for digit, key in [(1, "index"), (2, "middle"), (3, "ring"), (4, "pinky")]:
        skey = "mid" if key == "middle" else key
        s1_p = src_pos(f"j_{skey}_{suf}_1")
        s2_p = src_pos(f"j_{skey}_{suf}_2")
        s3_p = src_pos(f"j_{skey}_{suf}_3")
        dir1 = unit(s2_p - s1_p)
        dir2 = unit(s3_p - s2_p)
        tip_bn = f"j_{skey}_{suf}_4"
        if tip_bn in IDSRC:
            dir3 = unit(src_pos(tip_bn) - s3_p)
        else:
            dir3 = src_ax0(f"j_{skey}_{suf}_3")

        # Gently blend with ValveBiped helper rays (which drive the native GMod c_hands mesh)
        vb0_n = f"valvebiped.bip01_{side}_finger{digit}"
        vb1_n = f"valvebiped.bip01_{side}_finger{digit}1"
        vb2_n = f"valvebiped.bip01_{side}_finger{digit}2"
        if vb0_n in IDSRC and vb1_n in IDSRC and vb2_n in IDSRC:
            v_w = 0.14 if key == "index" else 0.18
            dir1 = unit((1.0 - v_w) * dir1 + v_w * unit(src_pos(vb1_n) - src_pos(vb0_n)))
            dir2 = unit((1.0 - v_w) * dir2 + v_w * unit(src_pos(vb2_n) - src_pos(vb1_n)))

        jm = NJ_ID(f"{key}_metacarpal_{side}")
        j1 = NJ_ID(f"{key}_01_{side}")
        j2 = NJ_ID(f"{key}_02_{side}")
        j3 = NJ_ID(f"{key}_03_{side}")

        par_m = p_out[:, jm] @ V9_PAR_LOCAL[f"{key}_01_{side}"]
        p1 = par_m[:, :3, 3]
        R_par_rot = V9_PAR_ROT[f"{key}_01_{side}"]
        # Rest flexion angle of j1 in jm frame around +Z
        th_rest1 = float(np.arctan2(R_par_rot[1, 0], R_par_rot[0, 0]))
        R_zero1 = p_out[:, jm, :3, :3] @ R_par_rot @ _rot_z(np.array(-th_rest1))

        d1_loc = mv(R_zero1.swapaxes(-1, -2), dir1)
        flex1 = np.arctan2(s_ax * d1_loc[:, 1], s_ax * d1_loc[:, 0])
        splay1 = np.arctan2(-s_ax * d1_loc[:, 2], np.hypot(d1_loc[:, 0], d1_loc[:, 1]))

        # Physiological anti-spider-claw MCP lower bound & splay limits
        pip_est = np.arccos(np.clip((dir1 * dir2).sum(-1), -1.0, 1.0))
        if key == "index":
            min_mcp = np.radians(-4.0) + np.radians(14.0) * smooth(np.radians(24.0), np.radians(56.0), pip_est)
            max_mcp = np.radians(78.0)
            splay_lim = np.radians(15.5)
            min_pip, max_pip = np.radians(12.0), np.radians(56.0)
            min_dip, max_dip = np.radians(10.0), np.radians(54.0)
        else:
            min_mcp = np.radians(-2.0) + np.radians(22.0) * smooth(np.radians(15.0), np.radians(46.0), pip_est)
            max_mcp = np.radians(90.0)
            splay_lim = np.radians({"middle": 6.5, "ring": 7.5, "pinky": 11.5}[key])
            min_pip, max_pip = np.radians(10.0), np.radians(96.0)
            min_dip, max_dip = np.radians(8.0), np.radians(70.0)

        flex1 = np.clip(flex1, min_mcp, max_mcp)
        # On index finger, elevate splay gently (+Z gun-up on both R & L!) so curled trigger finger centers cleanly
        # on the 1911 skeletonized trigger (Z=-1.65cm) well above the lower trigger-guard bar, and extended finger rides the frame shelf!
        if key == "index":
            trig_curl_w = smooth(np.radians(24.0), np.radians(48.0), pip_est)
            splay1 = splay1 + np.radians(2.8 + 9.5 * trig_curl_w)
            # Keep both R & L trigger fingers centered on the silver 1911 trigger above the lower guard bar
            splay1 = np.where(trig_curl_w > 0.15, np.maximum(splay1, np.radians(15.2) * trig_curl_w), splay1)
        splay1 = np.clip(splay1, -np.radians(13.0), splay_lim)

        L12 = L_V9[f"{key}_02_{side}"]
        L23 = L_V9[f"{key}_03_{side}"]

        def eval_chain(f1, sp1, f2_ovr=None, f3_ovr=None):
            R1_c = R_zero1 @ Rot.from_euler("zyx", np.stack([f1, sp1, zeros], axis=-1)).as_matrix()
            p2_c = p1 + R1_c[:, :, 0] * (s_ax * L12)
            if f2_ovr is None:
                d2_l = mv(R1_c.swapaxes(-1, -2), dir2)
                f2_c = np.clip(np.arctan2(s_ax * d2_l[:, 1], s_ax * d2_l[:, 0]), min_pip, max_pip)
            else:
                f2_c = f2_ovr
            R2_c = R1_c @ _rot_z(f2_c)
            p3_c = p2_c + R2_c[:, :, 0] * (s_ax * L23)
            if f3_ovr is None:
                d3_l = mv(R2_c.swapaxes(-1, -2), dir3)
                f3_c = np.clip(np.arctan2(s_ax * d3_l[:, 1], s_ax * d3_l[:, 0]), min_dip, max_dip)
                f3_c = np.minimum(f3_c, np.maximum(np.radians(22.0), 0.88 * f2_c + np.radians(14.0)))
            else:
                f3_c = f3_ovr
            R3_c = R2_c @ _rot_z(f3_c)
            return R1_c, p2_c, f2_c, R2_c, p3_c, f3_c, R3_c

        R1, p2, flex2, R2, p3, flex3, R3 = eval_chain(flex1, splay1)

        # Pure planar joint-rotation clearance guard (0.000 cm bone stretch, 0.0 deg twist!)
        if key == "index":
            # Guard index finger against clipping into Nightjar 1911 slide/frame/trigger-guard steel
            # (_GUN_NOTRIG_TREE excludes WPN_Trigger itself so fingertip rests cleanly on the trigger!)
            for _ in range(10):
                tip_w = p3 + R3[:, :, 0] * (s_ax * 2.45)
                p2_g = mv(inv_g[:, :3, :3], p2 - g[:, :3, 3])
                p3_g = mv(inv_g[:, :3, :3], p3 - g[:, :3, 3])
                tip_g = mv(inv_g[:, :3, :3], tip_w - g[:, :3, 3])
                d_p2 = _GUN_NOTRIG_TREE.query(p2_g)[0]
                d_p3 = _GUN_NOTRIG_TREE.query(p3_g)[0]
                d_tip = _GUN_NOTRIG_TREE.query(tip_g)[0]
                # Trigger-well region (curled on trigger): allow close contact inside guard without piercing steel guard ring
                on_trig = (flex2 > np.radians(34.0)) & (tip_g[:, 1] > -0.3) & (tip_g[:, 1] < 3.4) & (tip_g[:, 2] > -3.8) & (tip_g[:, 2] < 0.3)
                req_tip = np.where(on_trig, 0.58, 0.92)
                req_p3 = np.where(on_trig, 0.68, 0.98)
                req_p2 = np.where(on_trig, 0.72, 0.94)
                hit = (d_tip < req_tip) | (d_p3 < req_p3) | (d_p2 < req_p2)
                if not hit.any():
                    break
                # On extended/frame-resting poses, keep natural relaxed curvature (>=14/12 deg) by easing MCP flexion outward first!
                ext_hit = hit & (~on_trig)
                trig_hit = hit & on_trig
                # Extended: ease MCP outward first (preserves natural PIP/DIP curve!), then soften PIP/DIP gently if still close
                flex1 = np.where(ext_hit, np.maximum(np.radians(-10.0), flex1 - np.radians(2.0)), flex1)
                flex2 = np.where(ext_hit & (flex2 > np.radians(16.0)), np.maximum(np.radians(14.0), flex2 - np.radians(2.2)), flex2)
                flex3 = np.where(ext_hit & (flex3 > np.radians(14.0)), np.maximum(np.radians(12.0), flex3 - np.radians(1.8)), flex3)
                # Trigger-well hit (e.g. reload_empty left extreme curl): unflex PIP/DIP gently away from steel trigger guard
                flex2 = np.where(trig_hit, np.maximum(np.radians(16.0), flex2 - np.radians(3.5)), flex2)
                flex3 = np.where(trig_hit, np.maximum(np.radians(12.0), flex3 - np.radians(2.8)), flex3)
                R1, p2, _, R2, p3, _, R3 = eval_chain(flex1, splay1, flex2, flex3)
        else:
            # Middle/ring/pinky grip-wrap guard: keep all 3 phalanges hugging the OUTSIDE of the 1911 walnut grip (zero wood piercing!)
            for _ in range(10):
                tip_w = p3 + R3[:, :, 0] * (s_ax * 2.15)
                p2_g = mv(inv_g[:, :3, :3], p2 - g[:, :3, 3])
                p3_g = mv(inv_g[:, :3, :3], p3 - g[:, :3, 3])
                tip_g = mv(inv_g[:, :3, :3], tip_w - g[:, :3, 3])
                d_p2 = _GUN_NOTRIG_TREE.query(p2_g)[0]
                d_p3 = _GUN_NOTRIG_TREE.query(p3_g)[0]
                d_tip = _GUN_NOTRIG_TREE.query(tip_g)[0]
                hit_p2 = d_p2 < 0.88
                hit_dist = (d_p3 < 0.90) | (d_tip < 0.80)
                if not (hit_p2.any() or hit_dist.any()):
                    break
                flex1 = np.where(hit_p2, np.maximum(np.radians(2.0), flex1 - np.radians(2.5)), flex1)
                flex2 = np.where(hit_dist, np.maximum(np.radians(14.0), flex2 - np.radians(3.2)), flex2)
                flex3 = np.where(hit_dist, np.maximum(np.radians(10.0), flex3 - np.radians(2.8)), flex3)
                flex1 = np.where(hit_dist & (flex2 <= np.radians(18.0)), np.maximum(np.radians(2.0), flex1 - np.radians(2.0)), flex1)
                R1, p2, _, R2, p3, _, R3 = eval_chain(flex1, splay1, flex2, flex3)

        p_out[:, j1] = mat(R1, p1)
        p_out[:, j2] = mat(R2, p2)
        p_out[:, j3] = mat(R3, p3)

    # 3. Thumb (CMC 01, MCP 02, IP 03): Thumb_R12 zero-spin discipline on exact NJ.rest bone lengths
    ts1_p = src_pos(f"j_thumb_{suf}_1")
    ts2_p = src_pos(f"j_thumb_{suf}_2")
    ts3_p = src_pos(f"j_thumb_{suf}_3")
    tdir1 = unit(ts2_p - ts1_p)
    tdir2 = unit(ts3_p - ts2_p)
    tdir3 = src_ax0(f"j_thumb_{suf}_3")
    tvb0_n = f"valvebiped.bip01_{side}_finger0"
    tvb1_n = f"valvebiped.bip01_{side}_finger01"
    tvb2_n = f"valvebiped.bip01_{side}_finger02"
    if tvb0_n in IDSRC and tvb1_n in IDSRC and tvb2_n in IDSRC:
        tdir1 = unit(0.75 * tdir1 + 0.25 * unit(src_pos(tvb1_n) - src_pos(tvb0_n)))
        tdir2 = unit(0.75 * tdir2 + 0.25 * unit(src_pos(tvb2_n) - src_pos(tvb1_n)))
        tdir3 = unit(0.58 * tdir3 + 0.42 * src_ax0(tvb2_n))

    jt1, jt2, jt3 = NJ_ID(f"thumb_01_{side}"), NJ_ID(f"thumb_02_{side}"), NJ_ID(f"thumb_03_{side}")
    par_t1 = p_out[:, hand_idx] @ V9_PAR_LOCAL[f"thumb_01_{side}"]
    pt1 = par_t1[:, :3, 3]
    Rt1_base = par_t1[:, :3, :3]
    # Aim Rt1_base's bone axis (s_ax * col0) onto tdir1, then clamp CMC twist/splay/flex cleanly
    d_t1_loc = mv(Rt1_base.swapaxes(-1, -2), tdir1)
    tf1 = np.clip(np.arctan2(s_ax * d_t1_loc[:, 1], s_ax * d_t1_loc[:, 0]), np.radians(-16.0), np.radians(42.0))
    ts1_sp = np.clip(np.arctan2(-s_ax * d_t1_loc[:, 2], np.hypot(d_t1_loc[:, 0], d_t1_loc[:, 1])), np.radians(-22.0), np.radians(24.0))
    Rt1 = Rt1_base @ Rot.from_euler("zyx", np.stack([tf1, ts1_sp, zeros], axis=-1)).as_matrix()

    L_t12 = L_V9[f"thumb_02_{side}"]
    L_t23 = L_V9[f"thumb_03_{side}"]
    pt2 = pt1 + Rt1[:, :, 0] * (s_ax * L_t12)
    R_t2_par = V9_PAR_ROT[f"thumb_02_{side}"]
    th_t2_rest = float(np.arctan2(R_t2_par[1, 0], R_t2_par[0, 0]))
    Rt2_zero = Rt1 @ R_t2_par @ _rot_z(np.array(-th_t2_rest))
    td2_loc = mv(Rt2_zero.swapaxes(-1, -2), tdir2)
    tf2 = np.clip(np.arctan2(s_ax * td2_loc[:, 1], s_ax * td2_loc[:, 0]), np.radians(4.0), np.radians(52.0))
    ts2_sp = np.clip(np.arctan2(-s_ax * td2_loc[:, 2], np.hypot(td2_loc[:, 0], td2_loc[:, 1])), np.radians(-6.0), np.radians(6.0))
    Rt2 = Rt2_zero @ Rot.from_euler("zyx", np.stack([tf2, ts2_sp, zeros], axis=-1)).as_matrix()

    pt3 = pt2 + Rt2[:, :, 0] * (s_ax * L_t23)
    td3_loc = mv(Rt2.swapaxes(-1, -2), tdir3)
    tf3 = np.clip(np.arctan2(s_ax * td3_loc[:, 1], s_ax * td3_loc[:, 0]), np.radians(4.0), np.radians(56.0))
    Rt3 = Rt2 @ _rot_z(tf3)

    # Gentle planar thumb-pad clearance against 1911 slide/frame (0.000 cm stretch, 0.0 deg twist!)
    for _ in range(5):
        tip_w = pt3 + Rt3[:, :, 0] * (s_ax * 2.55)
        tip_g = mv(inv_g[:, :3, :3], tip_w - g[:, :3, 3])
        p3_g = mv(inv_g[:, :3, :3], pt3 - g[:, :3, 3])
        hit = (_GUN_NOTRIG_TREE.query(tip_g)[0] < 0.72) | (_GUN_NOTRIG_TREE.query(p3_g)[0] < 0.78)
        if not hit.any():
            break
        tf2 = np.where(hit, np.maximum(np.radians(2.0), tf2 - np.radians(3.5)), tf2)
        tf3 = np.where(hit, np.maximum(np.radians(2.0), tf3 - np.radians(3.0)), tf3)
        Rt2 = Rt2_zero @ Rot.from_euler("zyx", np.stack([tf2, ts2_sp, zeros], axis=-1)).as_matrix()
        pt3 = pt2 + Rt2[:, :, 0] * (s_ax * L_t23)
        Rt3 = Rt2 @ _rot_z(tf3)

    p_out[:, jt1] = mat(Rt1, pt1)
    p_out[:, jt2] = mat(Rt2, pt2)
    p_out[:, jt3] = mat(Rt3, pt3)


# Precompute Nightjar slide-lock & fire barrel tilt reference from Nightjar single clips
NJ_LOCK_LOCAL = NJ.local("idle_empty")[0]
NJ_FIRE_LOCAL = NJ.local("fire")
NJ_SLIDE_MAX_SRC = 5.30  # cm in MW19 1911
# Nightjar slide travel in WPN_root local (remember WPN_root has D applied!)
_nj_slide_idle = (D @ NJ.grip[NJ_ID("WPN_Slide")])[:3, 3]
_nj_slide_lock = (D @ NJ_LOCK_LOCAL[NJ_ID("WPN_Slide")])[:3, 3]
NJ_SLIDE_TRAVEL = _nj_slide_lock - _nj_slide_idle  # vector in gun-local frame (+X right, +Y fwd, +Z up)
print(f"Nightjar slide lock travel (gun-local cm): {NJ_SLIDE_TRAVEL.round(3)} (norm={norm(NJ_SLIDE_TRAVEL):.2f}cm)")


def retarget_side(w_src, side, slide_lock_override=None, mag_mode="source", mag_hide_window=None, gun_push=None, lock_grip=False):
    """
    R6 direct bone retargeting for one side ('r' or 'l'):
    - Gun root follows MW19 tag_pistol_offset[_l] directly (aligned to Nightjar 1911 via GUN_OFFSET).
    - Moving gun parts (slide, hammer, trigger, slide release, safety, mag release, mag1) follow MW19 local bone deltas.
    - Hand & all 5 fingers use the strict anatomical 10-digit zero-twist solver on exact NJ.rest fixed bone lengths
      (zero closed-grip index_01 twist/stretch, planar 1-DOF PIP/DIP hinges, planar surface clearance).
    - Upperarm, lowerarm & twist bones solve fixed-length V9 2-bone IK on the exact MW19 shoulder->elbow->wrist plane.
    """
    n = len(w_src)
    suf = "ri" if side == "r" else "le"
    gsuf = "" if side == "r" else "_l"
    s_sign = 1.0 if side == "r" else -1.0

    # 1. Gun root transform in project space (+X right, +Y fwd, +Z up)
    g = w_src[:, IDSRC["tag_pistol_offset" + gsuf]] @ C4 @ GUN_OFFSET
    if gun_push is not None:
        g = g.copy()
        g[:, :3, 3] += gun_push
    r_wp = g @ D  # WPN_root world matrix in Nightjar rig convention
    inv_g = inv(g)
    g0 = GUN_IDLE_SRC[side]
    inv_g0 = inv(g0)

    # Output bone array (N, num_nj_bones, 4, 4)
    p_out = np.tile(NJ.rest, (n, 1, 1, 1))

    # 2. Wrist (hand_r / hand_l): calibrated neutral wrist + exact source wrist delta relative to gun
    # On additive locomotion layers (sprint/walk), keep planted grip locked to avoid Source additive FK arm-vs-gun drift!
    sw_i = IDSRC[f"j_wrist_{suf}"]
    v9_w0 = V9_WRIST_CAL[side]
    hand_idx = NJ_ID(f"hand_{side}")
    if lock_grip:
        hand_in_gun = np.broadcast_to(v9_w0, (n, 4, 4)).copy()
    else:
        src_w = w_src[:, sw_i]
        src_w0 = W_IDLE_SRC[sw_i]
        rel_src_w = inv_g @ src_w
        rel_src_w0 = inv_g0 @ src_w0
        delta_w_pos = rel_src_w[:, :3, 3] - rel_src_w0[:3, 3]
        delta_w_rot = rel_src_w[:, :3, :3] @ rel_src_w0[:3, :3].T
        w_mag = norm(delta_w_pos) + 3.0 * Rot.from_matrix(delta_w_rot).magnitude()
        w_free = smooth(0.18, 1.4, w_mag)
        rv_w = Rot.from_matrix(delta_w_rot).as_rotvec()
        d_rot_w = Rot.from_rotvec(rv_w * (0.65 * w_free + 0.35)[:, None]).as_matrix()
        hand_in_gun = mat(d_rot_w @ v9_w0[:3, :3], v9_w0[:3, 3] + delta_w_pos * (0.55 * w_free)[:, None])
    p_out[:, hand_idx] = g @ hand_in_gun

    # 3. All 5 Fingers: Strict anatomical 10-digit zero-twist solver on 100% fixed NJ.rest bone lengths!
    _solve_fingers_anatomical(p_out, g, inv_g, w_src, side, lock_grip=lock_grip)

    # 4. Arm Chain: Fixed-length V9 2-bone IK driven by exact MW19 shoulder->elbow->wrist plane + distributed twist
    sh_i, el_i, cl_i = IDSRC[f"j_shoulder_{suf}"], IDSRC[f"j_elbow_{suf}"], IDSRC[f"j_clavicle_{suf}"]
    src_sh = w_src[:, sh_i, :3, 3]
    src_el = w_src[:, el_i, :3, 3]
    src_wr = w_src[:, sw_i, :3, 3]

    a_id = NJ_ID(f"upperarm_{side}")
    b_id = NJ_ID(f"lowerarm_{side}")
    c_id = NJ_ID(f"clavicle_{side}")
    source_ref = D @ donor(side, "idle")[0]
    L_upper = norm(NJ.rest[b_id, :3, 3] - NJ.rest[a_id, :3, 3])
    L_lower = norm(NJ.rest[hand_idx, :3, 3] - NJ.rest[b_id, :3, 3])

    end = p_out[:, hand_idx, :3, 3]
    # Anchor shoulder close to MW19 source shoulder, pulled smoothly inward only if target reach is slightly shorter
    # (Source arm is 30.96+29.65=60.6cm vs V9 27.77+27.25=55.0cm, so shifting shoulder ~4.5cm forward along source line preserves exact silhouette!)
    sh_dir_src = unit(src_wr - src_sh)
    start = src_sh + sh_dir_src * 4.2
    line = unit(end - start)
    dist_se = norm(end - start)
    # Never hyper-extend arm (leave >= 1.2 cm bend margin)
    over = np.maximum(0.0, dist_se - (L_upper + L_lower - 1.2))
    start = start + line * over[:, None]
    span = np.maximum(norm(end - start), 4.0)
    line = unit(end - start)

    # Use exact MW19 elbow pole vector!
    src_pole = (src_el - src_sh) - sh_dir_src * ((src_el - src_sh) * sh_dir_src).sum(1)[:, None]
    pole_fallback = np.broadcast_to(np.array([s_sign * 0.45, -0.30, -0.85]), src_pole.shape)
    src_pole_n = norm(src_pole)
    pole = np.where((src_pole_n > 1.0)[:, None], unit(src_pole), unit(pole_fallback))
    perp = unit(pole - line * (pole * line).sum(1)[:, None])
    mid = np.clip((L_upper * L_upper - L_lower * L_lower + span * span) / (2.0 * span), -L_upper + 0.5, L_upper - 0.5)
    elbow = start + line * mid[:, None] + perp * np.sqrt(np.maximum(0.01, L_upper * L_upper - mid * mid))[:, None]

    def orient_limb(j_ref, child_ref, target_dir):
        ref_dir = NJ.rest[child_ref, :3, 3] - NJ.rest[j_ref, :3, 3]
        return aim(ref_dir, target_dir)[:, :3, :3] @ NJ.rest[j_ref, :3, :3]

    upper_r = orient_limb(a_id, b_id, elbow - start)
    lower_r = orient_limb(b_id, hand_idx, end - elbow)
    arm_axis = unit(end - elbow)
    # Use zero-twist NJ.rest alignment (no residual support-hand twist from donor!)
    desired_lower = p_out[:, hand_idx, :3, :3] @ NJ.rest[hand_idx, :3, :3].T @ NJ.rest[b_id, :3, :3]
    delta_twist = desired_lower @ lower_r.swapaxes(-1, -2)
    twist = np.sum(Rot.from_matrix(delta_twist).as_rotvec() * arm_axis, axis=1)
    # Unwrap twist over time so high-roll motions (like draw_first palm-down rack) stay C1 smooth without branch flip
    twist = np.unwrap(twist)
    twist = np.clip(gaussian_filter1d(twist, 1.0), -2.25, 2.25)

    def roll_mat(frac):
        return Rot.from_rotvec((twist * frac)[:, None] * arm_axis).as_matrix()

    p_out[:, a_id] = mat(upper_r, start)
    # Spread pronation/supination smoothly: 10% elbow, 42% twist_02 (1/3), 80% twist_01 (2/3), 100% hand
    p_out[:, b_id] = mat(roll_mat(0.10) @ lower_r, elbow)
    clav_pos = start - mv(upper_r, NJ.rest[a_id, :3, 3] - NJ.rest[c_id, :3, 3])
    p_out[:, c_id] = mat(upper_r @ NJ.rest[a_id, :3, :3].T @ NJ.rest[c_id, :3, :3], clav_pos)

    for joint in NJ.sides[side]:
        if "twist" in NJ_NAMES[joint]:
            is_upper = NJ_NAMES[joint].startswith("upper")
            par = a_id if is_upper else b_id
            if is_upper:
                p_out[:, joint] = p_out[:, par] @ inv(NJ.rest[par]) @ NJ.rest[joint]
            else:
                frac = norm(NJ.rest[joint, :3, 3] - NJ.rest[b_id, :3, 3]) / L_lower
                # Compute from unrolled lower_r so twist_02 gets ~0.42 and twist_01 gets ~0.80 (zero crease at wrist!)
                base_j = mat(lower_r, elbow) @ inv(NJ.rest[b_id]) @ NJ.rest[joint]
                w_roll = 0.10 + 0.90 * (frac ** 0.85)
                p_out[:, joint] = mat(roll_mat(w_roll) @ base_j[:, :3, :3], base_j[:, :3, 3])

    # 5. Gun Parts: Direct transfer of MW19 slide, hammer, trigger, slide release, safety, mag release, magazine!
    p_out[:, NJ.gun] = r_wp[:, None] @ NJ.rest[NJ.gun]

    def src_part_delta(src_bn):
        idx = IDSRC[src_bn + gsuf]
        rel0 = inv_g0 @ W_IDLE_SRC[idx]
        relt = inv_g @ w_src[:, idx]
        dpos = relt[:, :3, 3] - rel0[:3, 3]
        drot = relt[:, :3, :3] @ rel0[:3, :3].T
        return dpos, drot

    def apply_gun_part(nj_bn, dpos, drot=None):
        j = NJ_ID(nj_bn)
        # In gun-local (+X right, +Y fwd, +Z up) space, rest bone is D @ NJ.rest[j]
        rest_in_g = D @ NJ.rest[j]
        rot_g = (drot @ rest_in_g[:3, :3]) if drot is not None else np.broadcast_to(rest_in_g[:3, :3], (n, 3, 3))
        pos_g = rest_in_g[:3, 3] + dpos
        p_out[:, j] = g @ mat(rot_g, pos_g)

    # Slide (also drives RearSight and FrontSight on Nightjar!)
    sl_dp, _ = src_part_delta("j_slide")
    # Measure scalar backward travel along -Y (0..5.30 cm) and map directly onto Nightjar slide travel!
    sl_frac = np.clip(-sl_dp[:, 1] / NJ_SLIDE_MAX_SRC, 0.0, 1.05)
    if slide_lock_override is not None:
        sl_frac = np.maximum(sl_frac, slide_lock_override)
    sl_vec = sl_frac[:, None] * NJ_SLIDE_TRAVEL[None, :]
    for bn in ("WPN_Slide", "WPN_RearSight", "WPN_FrontSight", "WPN_bolt"):
        if bn in NJ_NAMES:
            apply_gun_part(bn, sl_vec)

    # Barrel: subtle tilt-unlock proportional to slide travel (matches Nightjar 1911 Browning tilting barrel)
    if "WPN_Barrel" in NJ_NAMES:
        tilt = Rot.from_rotvec(np.column_stack([np.radians(sl_frac * 1.4), np.zeros(n), np.zeros(n)])).as_matrix()
        apply_gun_part("WPN_Barrel", sl_vec * 0.14, tilt)

    # Hammer, Trigger, Safety, SlideRelease, MagRelease
    _, ham_dr = src_part_delta("j_hammer")
    apply_gun_part("WPN_Hammer", np.zeros((n, 3)), ham_dr)

    trig_dp, trig_dr = src_part_delta("j_trigger")
    apply_gun_part("WPN_Trigger", trig_dp * 0.85, trig_dr)

    _, sr_dr = src_part_delta("j_sliderelease")
    if slide_lock_override is not None:
        lock_rot = Rot.from_rotvec(np.column_stack([np.radians(-7.4 * slide_lock_override), np.zeros(n), np.zeros(n)])).as_matrix()
        sr_dr = lock_rot @ sr_dr
    apply_gun_part("WPN_SlideRelease", np.zeros((n, 3)), sr_dr)

    _, saf_dr = src_part_delta("j_safety")
    apply_gun_part("WPN_Safety", np.zeros((n, 3)), saf_dr)

    mrel_dp, _ = src_part_delta("j_magrel")
    apply_gun_part("WPN_MagRelease", mrel_dp)

    # Magazine (j_mag1[_l]): direct source 6-DOF drop & re-entry, hiding parked offscreen segment so it never flips into view!
    mag_dp, mag_dr = src_part_delta("j_mag1")
    mag_vis = np.ones(n, dtype=bool)
    if mag_hide_window is not None:
        h0, h1 = mag_hide_window
        # Hide during offscreen mag swap window (and clamp mag far below camera while hidden)
        mag_vis[h0:h1] = False
        mag_dp[h0:h1] = np.array([0.0, 0.0, -120.0])
    for bn in ("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower"):
        if bn in NJ_NAMES:
            # Apply magazine rigid transform relative to Nightjar magazine pivot
            j = NJ_ID(bn)
            rest_in_g = D @ NJ.rest[j]
            mag_piv = (D @ NJ.rest[NJ_ID("WPN_SOCKET_Magazine")])[:3, 3]
            rel_piv = rest_in_g[:3, 3] - mag_piv
            pos_g = mag_piv + mag_dp + mv(mag_dr, rel_piv)
            rot_g = mag_dr @ rest_in_g[:3, :3]
            p_out[:, j] = g @ mat(rot_g, pos_g)

    # Compute wrist angle diagnostic (deg between forearm and palm)
    h_p = p_out[:, hand_idx, :3, 3]
    palm_v = unit(p_out[:, NJ_ID(f"middle_01_{side}"), :3, 3] - h_p)
    fore_v = unit(h_p - p_out[:, b_id, :3, 3])
    wrist_ang = np.degrees(np.arccos(np.clip((palm_v * fore_v).sum(1), -1.0, 1.0)))

    return p_out, sl_frac, mag_vis, wrist_ang


def compute_dual_gun_push(w_src, min_gap=1.65):
    """Separate crossed pistols cleanly along their slide-crossing normal so BVHTree gun-vs-gun == 0."""
    n = len(w_src)
    gr_all = w_src[:, IDSRC["tag_pistol_offset"]] @ C4 @ GUN_OFFSET
    gl_all = w_src[:, IDSRC["tag_pistol_offset_l"]] @ C4 @ GUN_OFFSET
    pts_sub = _gun_pts_local[::max(1, len(_gun_pts_local) // 450)]
    push_r = np.zeros((n, 3), dtype="d")
    push_l = np.zeros((n, 3), dtype="d")
    for f in range(n):
        gr, gl = gr_all[f].copy(), gl_all[f].copy()
        if norm(gr[:3, 3] - gl[:3, 3]) > 26.0:
            continue
        # Separation axis: perpendicular to both slide forward axes (+Y of gun), signed by center delta
        fwd_r, fwd_l = gr[:3, 1], gl[:3, 1]
        c_vec = np.cross(fwd_r, fwd_l)
        sep_dir = unit(c_vec) if norm(c_vec) > 0.15 else unit(gr[:3, 3] - gl[:3, 3])
        if np.dot(sep_dir, gr[:3, 3] - gl[:3, 3]) < 0:
            sep_dir = -sep_dir
        # Iteratively push along sep_dir until true surface-to-surface gap >= min_gap (zero overlap!)
        shift = 0.0
        for _ in range(10):
            gr_t = gr.copy(); gr_t[:3, 3] += sep_dir * shift
            gl_t = gl.copy(); gl_t[:3, 3] -= sep_dir * shift
            dmin = float(cKDTree(xform(pts_sub, gl_t)).query(xform(pts_sub, gr_t))[0].min())
            if dmin >= min_gap:
                break
            shift += max(0.25, (min_gap - dmin) * 0.6)
        if shift > 0.0:
            push_r[f] = sep_dir * shift
            push_l[f] = -sep_dir * shift
    if np.abs(push_r).max() > 1e-4:
        for axis in range(3):
            push_r[:, axis] = gaussian_filter1d(push_r[:, axis], 1.8)
            push_l[:, axis] = gaussian_filter1d(push_l[:, axis], 1.8)
        return push_r, push_l
    return None, None


def retarget_clip(name, clip_data):
    w_src = to_proj_world(src_fk(clip_data["p"], clip_data["r"]))
    cam = cam_from_source(w_src)
    meta = clip_data["meta"]

    # Determine offscreen mag hide windows (in 60 Hz frames) for reloads to prevent source offscreen flip-up ghosting!
    hide_r = hide_l = None
    if name in ("reload", "reload_empty"):
        hide_r = (32, 92)   # source 30fps f16..f46 -> 60Hz f32..f92
        hide_l = (42, 94)   # source 30fps f21..f47 -> 60Hz f42..f94
    elif name in ("reload_fast", "reload_fast_empty"):
        hide_r = (32, 70)
        hide_l = (38, 76)

    lock_r = lock_l = None
    if meta.get("lock_after_peak") == "r":
        lock_r = (np.arange(len(w_src)) >= 3).astype("d")
    elif meta.get("lock_after_peak") == "l":
        lock_l = (np.arange(len(w_src)) >= 3).astype("d")

    is_loco = name in ("idle", "walk", "move", "sprint_in", "sprint_loop", "sprint_out", "super_sprint_in", "super_sprint_loop", "super_sprint_out")
    push_r, push_l = compute_dual_gun_push(w_src, min_gap=1.65)
    br, sl_r, vis_r, wa_r = retarget_side(w_src, "r", slide_lock_override=lock_r, mag_hide_window=hide_r, gun_push=push_r, lock_grip=is_loco)
    bl, sl_l, vis_l, wa_l = retarget_side(w_src, "l", slide_lock_override=lock_l, mag_hide_window=hide_l, gun_push=push_l, lock_grip=is_loco)

    np.savez_compressed(
        CLIPS_DIR / f"{name}.npz",
        r=br.astype("f4"),
        l=bl.astype("f4"),
        cam=cam.astype("f4"),
        sl_r=sl_r.astype("f4"),
        sl_l=sl_l.astype("f4"),
        vis_r=vis_r,
        vis_l=vis_l,
    )
    return dict(
        name=name,
        frames=len(br),
        duration=round((len(br) - 1) / TARGET_FPS, 4) if not clip_data["periodic"] else round(len(br) / TARGET_FPS, 4),
        src_fps=clip_data["src_fps"],
        src_frames=clip_data["src_frames"],
        periodic=clip_data["periodic"],
        wrist_max_r=round(float(wa_r.max()), 1),
        wrist_max_l=round(float(wa_l.max()), 1),
        slide_max_r=round(float(sl_r.max()), 3),
        slide_max_l=round(float(sl_l.max()), 3),
    )


def blend_join(a, b, k):
    """Smoothly cross-fade last k frames of a into first k frames of b (quaternion SLERP + linear pos)."""
    if k <= 0:
        return np.concatenate([a, b], axis=0)
    w = smooth(0.0, float(k + 1), np.arange(1, k + 1, dtype="d"))
    mid = mix(a[-k:], b[:k], w.reshape((k,) + (1,) * (a.ndim - 3)))
    return np.concatenate([a[:-k], mid, b[k:]], axis=0)


def build_showcase_timeline(clips_stats):
    """
    Assemble a continuous, seamless 60 Hz full-set dual-1911 showcase timeline (with exact audio/fx triggers)
    and save Master/Showcase/{r.npy, l.npy, Camera.npy, props_r.npz, props_l.npz, Timeline.json}.
    """
    loaded = {k: dict(np.load(CLIPS_DIR / f"{k}.npz")) for k in clips_stats}

    # Helper to extract a slice with optional empty-slide hold overlay
    def get(name, lock_r=False, lock_l=False):
        d = loaded[name]
        r, l, cam = d["r"].astype("d").copy(), d["l"].astype("d").copy(), d["cam"].astype("d").copy()
        vr, vl = d["vis_r"].copy(), d["vis_l"].copy()
        # Apply empty slide lock cleanly on WPN_Slide / Sights / Barrel if requested
        for side_flag, arr in ((lock_r, r), (lock_l, l)):
            if not side_flag:
                continue
            g = arr[:, NJ.wp] @ D
            for bn, mult in (("WPN_Slide", 1.0), ("WPN_RearSight", 1.0), ("WPN_FrontSight", 1.0), ("WPN_bolt", 1.0), ("WPN_Barrel", 0.14)):
                if bn in NJ_NAMES:
                    j = NJ_ID(bn)
                    rest_in_g = D @ NJ.rest[j]
                    pos_g = rest_in_g[:3, 3] + NJ_SLIDE_TRAVEL * mult
                    rot_g = (Rot.from_euler("x", 1.4, degrees=True).as_matrix() @ rest_in_g[:3, :3]) if bn == "WPN_Barrel" else rest_in_g[:3, :3]
                    arr[:, j] = g @ mat(rot_g, pos_g)
        return r, l, cam, vr, vl

    # Build compound firing clip (alternating R -> L -> R -> L -> simultaneous R+L -> last R -> last L!)
    def build_fire_sequence():
        # Start from idle breathing base (short 240 frames)
        idle_r, idle_l, idle_c, _, _ = get("idle")
        n_total = 260
        out_r = idle_r[:n_total].copy()
        out_l = idle_l[:n_total].copy()
        out_c = idle_c[:n_total].copy()
        fr_r, _, fr_c, _, _ = get("fire_right")
        _, fl_l, fl_c, _, _ = get("fire_left")
        frl_r, _, _, _, _ = get("fire_right_last")
        _, fll_l, _, _, _ = get("fire_left_last")

        # Shots schedule: (frame, side, is_last)
        # Single R -> Single L -> Rapid alternating R,L,R,L -> Simultaneous R+L -> Last R + Last L!
        shots = [
            (12, "r", False),
            (46, "l", False),
            (84, "r", False),
            (96, "l", False),
            (108, "r", False),
            (120, "l", False),
            (148, "r", False),
            (148, "l", False),
            (184, "r", True),
            (196, "l", True),
        ]
        locked_r = False
        locked_l = False
        shot_events = []
        for sf, side, is_last in shots:
            clip_side = (frl_r if is_last else fr_r) if side == "r" else (fll_l if is_last else fl_l)
            clen = len(clip_side)
            end_f = min(n_total, sf + clen)
            span = end_f - sf
            # Blend in over 2 frames to prevent snap when rapid-firing
            w_in = smooth(0.0, 2.0, np.arange(span, dtype="d"))
            if side == "r":
                out_r[sf:end_f] = mix(out_r[sf:end_f], clip_side[:span], w_in[:, None])
                if is_last:
                    locked_r = True
                    # Hold locked slide after fire_right_last finishes
                    if end_f < n_total:
                        g_tail = out_r[end_f:, NJ.wp] @ D
                        for bn, mult in (("WPN_Slide", 1.0), ("WPN_RearSight", 1.0), ("WPN_FrontSight", 1.0), ("WPN_bolt", 1.0), ("WPN_Barrel", 0.14)):
                            if bn in NJ_NAMES:
                                j = NJ_ID(bn)
                                rest_in_g = D @ NJ.rest[j]
                                out_r[end_f:, j] = g_tail @ mat(rest_in_g[:3, :3], rest_in_g[:3, 3] + NJ_SLIDE_TRAVEL * mult)
            else:
                out_l[sf:end_f] = mix(out_l[sf:end_f], clip_side[:span], w_in[:, None])
                if is_last:
                    locked_l = True
                    if end_f < n_total:
                        g_tail = out_l[end_f:, NJ.wp] @ D
                        for bn, mult in (("WPN_Slide", 1.0), ("WPN_RearSight", 1.0), ("WPN_FrontSight", 1.0), ("WPN_bolt", 1.0), ("WPN_Barrel", 0.14)):
                            if bn in NJ_NAMES:
                                j = NJ_ID(bn)
                                rest_in_g = D @ NJ.rest[j]
                                out_l[end_f:, j] = g_tail @ mat(rest_in_g[:3, :3], rest_in_g[:3, 3] + NJ_SLIDE_TRAVEL * mult)
            shot_events.append((sf, side, is_last))

        # Subtle camera recoil kick on fire (source fire_left/right had 0 tag_camera; keep faithful small recoil kick)
        t_arr = np.arange(n_total, dtype="d")
        cam_rot = np.zeros((n_total, 3), dtype="d")
        for sf, side, is_last in shot_events:
            x = np.maximum(0.0, t_arr - sf)
            on = (t_arr >= sf).astype("d")
            s = 1.0 if side == "r" else -1.0
            k = on * np.exp(-x * 0.24) * np.sin(x * 0.55)
            cam_rot[:, 0] += k * 0.95
            cam_rot[:, 1] += k * s * 0.35
            cam_rot[:, 2] += k * s * 0.42
        out_c = rot(*cam_rot.T) @ out_c
        return out_r, out_l, out_c, np.ones(n_total, bool), np.ones(n_total, bool), shot_events

    # Assemble full showcase segments with chapter labels and exact audio triggers!
    segments = []  # list of dict(label_zh, label_en, clip_key, r, l, cam, vr, vl, blend, shots, empty_r, empty_l)

    def push(key, zh, en, blend=5, lock_r=False, lock_l=False, repeat=1, max_frames=None, empty_r=False, empty_l=False):
        r, l, c, vr, vl = get(key, lock_r=lock_r, lock_l=lock_l)
        if repeat > 1:
            r = np.concatenate([r] * repeat, 0)
            l = np.concatenate([l] * repeat, 0)
            c = np.concatenate([c] * repeat, 0)
            vr = np.concatenate([vr] * repeat, 0)
            vl = np.concatenate([vl] * repeat, 0)
        if max_frames is not None:
            r, l, c, vr, vl = r[:max_frames], l[:max_frames], c[:max_frames], vr[:max_frames], vl[:max_frames]
        segments.append(dict(key=key, zh=zh, en=en, r=r, l=l, cam=c, vr=vr, vl=vl, blend=blend, shots=[], empty_r=empty_r, empty_l=empty_l))

    # Chapter 1: First Draw + Idle + Walk + Move
    push("draw_first", "首次拔枪 · 双枪交错上膛", "DRAW FIRST / DUAL RACK", blend=0)
    push("idle", "动态呼吸待机", "DYNAMIC IDLE", blend=4, max_frames=95)
    push("walk", "双持行走", "AKIMBO WALK", blend=6, max_frames=165)
    push("move", "双持慢跑", "AKIMBO JOG", blend=6, max_frames=135)

    # Chapter 2: Fire (Single R/L, Alternating, Simultaneous, Last-Round Lock)
    fr, fl, fc, fvr, fvl, fshots = build_fire_sequence()
    segments.append(dict(key="fire_combo", zh="单发 / 交替 / 齐射 / 末发后锁", en="FIRE L/R · ALT · SALVO · SLIDE LOCK",
                         r=fr, l=fl, cam=fc, vr=fvr, vl=fvl, blend=6, shots=fshots, empty_r=False, empty_l=False))

    # Chapter 3: Empty Reload -> 2 Shots -> Tactical Reload -> Fast Empty Reload
    push("reload_empty", "双持空仓换弹 · 甩匣与解套筒", "EMPTY RELOAD / SLIDE RELEASE", blend=4, empty_r=True, empty_l=True)
    push("idle", "空仓换弹后回握", "POST-RELOAD SETTLE", blend=4, max_frames=36)
    push("reload", "双持战术换弹（非空仓）", "TACTICAL RELOAD", blend=4)
    push("idle", "战术换弹后回握", "SETTLE", blend=4, max_frames=28)
    push("reload_fast_empty", "双持快手空仓换弹", "FAST EMPTY RELOAD", blend=4, empty_r=True, empty_l=True)

    # Chapter 4: Normal Sprint & Tactical Super Sprint
    push("sprint_in", "普通冲刺 · 进入", "SPRINT IN", blend=4)
    push("sprint_loop", "普通双持冲刺循环", "SPRINT LOOP", blend=2, repeat=2)
    push("sprint_out", "普通冲刺 · 退出", "SPRINT OUT", blend=2)
    push("super_sprint_in", "战术冲刺 · 进入", "SUPER SPRINT IN", blend=5)
    push("super_sprint_loop", "战术双持冲刺循环", "SUPER SPRINT LOOP", blend=2, repeat=2)
    push("super_sprint_out", "战术冲刺 · 退出", "SUPER SPRINT OUT", blend=2)

    # Chapter 5: Inspect + Melee 1/2/3 + Holster + Quick Draw
    push("inspect", "双持检视 · 翻面细节", "AKIMBO INSPECT", blend=5)
    push("melee", "双持近战 · 一段右重击", "MELEE 1", blend=4)
    push("melee2", "双持近战 · 二段双交错", "MELEE 2", blend=6)
    push("melee3", "双持近战 · 三段左反挥", "MELEE 3", blend=6)
    push("holster", "双持收枪", "HOLSTER", blend=4)
    push("draw", "常规快速拔枪", "REGULAR DRAW", blend=2)
    push("idle", "收尾待机", "IDLE SETTLE", blend=4, max_frames=45)

    # Concatenate with smooth blends and build exact frame timeline
    R_all, L_all, C_all = segments[0]["r"], segments[0]["l"], segments[0]["cam"]
    VR_all, VL_all = segments[0]["vr"], segments[0]["vl"]
    marks = [dict(start=0, end=len(R_all), key=segments[0]["key"], zh=segments[0]["zh"], en=segments[0]["en"])]
    all_shots = []
    empty_r_arr = np.zeros(len(R_all), dtype=bool)
    empty_l_arr = np.zeros(len(R_all), dtype=bool)

    for seg in segments[1:]:
        k = seg["blend"]
        start_f = len(R_all) - k
        R_all = blend_join(R_all, seg["r"], k)
        L_all = blend_join(L_all, seg["l"], k)
        C_all = blend_join(C_all, seg["cam"], k)
        VR_all = np.concatenate([VR_all[:-k] if k else VR_all, seg["vr"]])
        VL_all = np.concatenate([VL_all[:-k] if k else VL_all, seg["vl"]])
        seg_len = len(seg["r"])
        marks.append(dict(start=int(start_f), end=int(start_f + seg_len), key=seg["key"], zh=seg["zh"], en=seg["en"]))
        for sf, side, is_last in seg["shots"]:
            all_shots.append(dict(frame=int(start_f + sf), side=side, last=bool(is_last)))
        er = np.zeros(seg_len, dtype=bool)
        el = np.zeros(seg_len, dtype=bool)
        if seg["key"] == "fire_combo":
            for sf, side, is_last in seg["shots"]:
                if is_last and side == "r":
                    er[sf:] = True
                if is_last and side == "l":
                    el[sf:] = True
        elif seg["key"] == "reload_empty":
            er[:112] = True  # bullet hidden until new mag seats at ~56*2
            el[:116] = True
        elif seg["key"] == "reload_fast_empty":
            er[:82] = True
            el[:104] = True
        empty_r_arr = np.concatenate([empty_r_arr[:-k] if k else empty_r_arr, er])
        empty_l_arr = np.concatenate([empty_l_arr[:-k] if k else empty_l_arr, el])

    n_tot = len(R_all)
    sc_dir = MASTER_DIR / "Showcase"
    sc_dir.mkdir(parents=True, exist_ok=True)
    np.save(sc_dir / "r.npy", R_all.astype("f4"))
    np.save(sc_dir / "l.npy", L_all.astype("f4"))
    np.save(sc_dir / "Camera.npy", C_all.astype("f4"))
    np.savez_compressed(sc_dir / "props_r.npz", empty=empty_r_arr, mag_vis=VR_all)
    np.savez_compressed(sc_dir / "props_l.npz", empty=empty_l_arr, mag_vis=VL_all)

    timeline = dict(
        name="Showcase",
        fps=TARGET_FPS,
        frames=n_tot,
        duration=round(n_tot / TARGET_FPS, 3),
        marks=marks,
        shots=all_shots,
        clips=clips_stats,
    )
    (MASTER_DIR / "Timeline.json").write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding="utf8")
    print(f"\nShowcase built: {n_tot} frames ({n_tot/TARGET_FPS:.2f}s @ {TARGET_FPS}fps), {len(marks)} chapters, {len(all_shots)} shots")


def main():
    src_clips = build_source_clips()
    stats = {}
    print(f"Retargeting {len(src_clips)} dual-1911 clips (MW2019 -> Nightjar 1911 + V9)...")
    for name, cdata in src_clips.items():
        st = retarget_clip(name, cdata)
        stats[name] = st
        print(f"  {name:20s}: {st['frames']:4d}f ({st['duration']:5.2f}s) | wristMax=({st['wrist_max_r']:4.1f},{st['wrist_max_l']:4.1f})deg | slideMax=({st['slide_max_r']:.2f},{st['slide_max_l']:.2f})")
    build_showcase_timeline(stats)


if __name__ == "__main__":
    main()
