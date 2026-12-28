"""Project MW22 R6 hand solver, using the existing V10 Manny calibration and standalone sleeve-compatible skeleton.
Adapted from Tools/Super90_MW22_20261222/build_super90_tracks.py, excluding weapon-specific offsets and actions.
"""
from paths import *
import json, math
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

V9_BASE = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleArt20261216\V9_Retarget_Base_A")
M870_PROBE_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M870_MW19_GMod_20261221\MannyRig\ue_m870_manny_probe.json")


SRC = json.loads((WORK / "source.json").read_text(encoding="utf8"))
PROBE = json.loads(M870_PROBE_PATH.read_text(encoding="utf8"))
TMETA = json.loads((V9_BASE / "Target.json").read_text(encoding="utf8"))

SRC_NAMES = SRC["names"]
SRC_PARS = SRC["parents"]
IDSRC = {n: i for i, n in enumerate(SRC_NAMES)}
SEQS = SRC["sequences"]

V9_BONES = TMETA["bones"]
V9_BIDX = {n: i for i, n in enumerate(V9_BONES)}
V9_PARS = [V9_BIDX[p] if p in V9_BIDX else -1 for p in TMETA["parents"]]

_bind_closed = np.array([TMETA["controls"][n]["rest"] for n in V9_BONES], dtype="d")
_dr_open = np.array(TMETA["rigid_corrections"], dtype="d")
V9_BIND = np.tile(np.eye(4, dtype="d"), (len(V9_BONES), 1, 1))
V9_BIND[:, :3, 3] = np.array(TMETA["v9_bind_origins"], dtype="d")
V9_BIND[:, :3, :3] = _dr_open.swapaxes(-1, -2) @ _bind_closed[:, :3, :3]

ORIENT = np.array(TMETA["v9_bind_orientation"], dtype="d")
R_CONV = np.einsum("bij,bjk->bik", ORIENT.swapaxes(-1, -2), V9_BIND[:, :3, :3])
R_CONV_T = R_CONV.swapaxes(-1, -2)

# Constants
S_INCH = 2.54
C_SRC_TO_BL = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]], dtype="d")
CAM_SRC_TO_BL = np.array([[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]], dtype="d")
F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
C_PROP = np.diag([100.0, -100.0, 100.0, 1.0])
M_WPN_UE_M_TO_BODY_CM = np.array([
    [100.0,   0.0,    0.0, 0.0],
    [  0.0,   0.0, -100.0, 0.0],
    [  0.0, -100.0,   0.0, 0.0],
    [  0.0,   0.0,    0.0, 1.0],
], dtype="d")
M_BODY_CM_TO_WPN_UE_M = np.linalg.inv(M_WPN_UE_M_TO_BODY_CM)

# Exact measured Super90 TTI Benelli M4 <-> Expedite 12 calibration (<0.5 mm trigger & loadport parity!)
GUN_OFFSET_CM = np.zeros(3)
BOLT_MAX_REAR_CM = 10.77   # Verified from live A_Super90_fire!
GUIDE_DELTA_UE = np.array([0.0, -0.50, -1.44], dtype="d")  # Exact S90 - M870 guide center in WPN_root bind UE cm!

# Exact MatchSaverZ mounted shell pose in Super90 gun Bl cm (+X right, +Y fwd, +Z up)
MATCHSAVERZ_ORIGIN_BL = np.array([2.834, 2.680, 0.830], dtype="d")  # brass rim origin, nose pointing +Y_bl!
# Exact Super90 landmarks in gun Bl cm relative to WPN_root
S90_EJECT_BL       = np.array([1.491, -10.437, 0.213], dtype="d")
S90_BOLTCATCH_BL   = np.array([1.810, -12.993, -1.917], dtype="d")
S90_LOAD_BL        = np.array([0.000,  -7.881, -2.556], dtype="d")
S90_REARSIGHT_BL   = np.array([0.000, -18.210,  4.980], dtype="d")
S90_FRONTSIGHT_BL  = np.array([0.000,  40.320,  3.790], dtype="d")
S90_SHELL_BASE_OFFSET_BL = np.array([0.0, 0.0, 2.64], dtype="d")  # WPN_Shell origin -> shell midpoint along +Y_shell

LEFT_FINGERS = [
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
]
RIGHT_FINGERS = [fn.replace("_l", "_r") for fn in LEFT_FINGERS]
TAN_H = math.tan(math.radians(56.0))
TAN_V = TAN_H / (16.0 / 9.0)


# ---------------------------------------------------------------------------
# Math Utilities
# ---------------------------------------------------------------------------
def norm(v):
    return np.linalg.norm(v, axis=-1)


def unit(v):
    v = np.asarray(v, dtype="d")
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return np.where(n > 1e-10, v / np.maximum(n, 1e-10), 0.0)


def unit1(v):
    v = np.asarray(v, dtype="d")
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else np.array([1.0, 0.0, 0.0], dtype="d")


def mv(R, v):
    return np.einsum("...ij,...j->...i", R, v)


def mat(R=None, p=None):
    if R is None:
        R = np.eye(3, dtype="d")
    if p is None:
        p = np.zeros(3, dtype="d")
    b = np.broadcast_shapes(np.shape(R)[:-2], np.shape(p)[:-1])
    M = np.broadcast_to(np.eye(4, dtype="d"), b + (4, 4)).copy()
    M[..., :3, :3] = R
    M[..., :3, 3] = p
    return M


def smoothstep(a, b, x):
    u = np.clip((x - a) / max(b - a, 1e-9), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def q5(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))


def slerp_R(Ra, Rb, w):
    w_arr = np.asarray(w, dtype="d")
    dR = Rb @ np.swapaxes(Ra, -1, -2)
    rv = Rotation.from_matrix(dR.reshape(-1, 3, 3)).as_rotvec()
    if Ra.ndim == 3:
        rv = rv.reshape(len(Ra), 3)
        R_step = Rotation.from_rotvec(rv * w_arr[:, None]).as_matrix()
    else:
        R_step = Rotation.from_rotvec(rv[0] * float(w_arr)).as_matrix()
    return R_step @ Ra


def unit_R(M):
    A = M[..., :3, :3]
    return A / np.maximum(np.linalg.norm(A, axis=-2, keepdims=True), 1e-12)


def make_mat4(pos, quat_xyzw, scl=(1.0, 1.0, 1.0)):
    M = np.eye(4, dtype="d")
    q = np.asarray(quat_xyzw, dtype="d")
    q = q / max(np.linalg.norm(q), 1e-12)
    M[:3, :3] = Rotation.from_quat(q).as_matrix() * np.asarray(scl, dtype="d")[None, :]
    M[:3, 3] = np.asarray(pos, dtype="d")
    return M


def _make_from_xz(X, Z):
    nx = unit1(X)
    ny = np.cross(Z, nx)
    ny_n = float(np.linalg.norm(ny))
    if ny_n < 1e-10:
        ort = np.array([1.0, 0.0, 0.0]) if abs(nx[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        ny = np.cross(ort, nx)
        ny_n = float(np.linalg.norm(ny))
    ny /= ny_n
    nz = unit1(np.cross(nx, ny))
    return np.stack([nx, ny, nz], axis=1)


def _find_between(a, b):
    u0, v0 = unit1(a), unit1(b)
    d = float(np.clip(np.dot(u0, v0), -1.0, 1.0))
    if d > 1.0 - 1e-10:
        return np.eye(3, dtype="d")
    if d < -1.0 + 1e-10:
        ort = np.array([1.0, 0.0, 0.0]) if abs(u0[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        return Rotation.from_rotvec(unit1(np.cross(u0, ort)) * math.pi).as_matrix()
    ax = np.cross(u0, v0)
    return Rotation.from_rotvec(unit1(ax) * math.atan2(float(np.linalg.norm(ax)), d)).as_matrix()


def build_ortho(fwd, side_hint):
    y = unit(fwd)
    z = unit(side_hint - np.sum(side_hint * y, axis=-1, keepdims=True) * y)
    x = unit(np.cross(y, z))
    return np.stack([x, y, z], axis=-1)


def between_arr(a, b):
    a = unit(a); b = unit(b)
    c = np.cross(a, b)
    theta = np.arctan2(norm(c), np.sum(a * b, axis=-1))
    return Rotation.from_rotvec(unit(c) * theta[..., None]).as_matrix()


def pivot(R_base, target_y):
    return between_arr(R_base[..., :, 1], unit(target_y)) @ R_base


def basis(x):
    y = x.copy()
    y[..., :3, :3] = C_SRC_TO_BL @ x[..., :3, :3]
    y[..., :3, 3] = mv(C_SRC_TO_BL, x[..., :3, 3]) * S_INCH
    return y


def camframe(cam_src):
    m = np.linalg.inv(cam_src)
    angles = Rotation.from_matrix(m[:, :3, :3]).as_euler("xyz")
    r = Rotation.from_euler("XZY", angles[:, [0, 2, 1]] * [1, -1, -1]).as_matrix()
    return mat(C_SRC_TO_BL @ r @ C_SRC_TO_BL.T @ CAM_SRC_TO_BL, mv(C_SRC_TO_BL, -mv(r, m[:, :3, 3])) * S_INCH)


def mat4_to_trs(M):
    t = M[..., :3, 3]
    A = M[..., :3, :3]
    s = np.maximum(np.linalg.norm(A, axis=-2), 1e-8)
    R = A / s[..., None, :]
    det = np.linalg.det(R)
    neg = det < 0
    if np.any(neg):
        R[neg, :, 0] *= -1.0
        s[neg, 0] *= -1.0
    q = Rotation.from_matrix(R.reshape(-1, 3, 3)).as_quat().reshape(M.shape[:-2] + (4,))
    if q.ndim == 2 and len(q) > 1:
        if q[0, 3] < 0.0:
            q[0] = -q[0]
        for k in range(1, len(q)):
            if np.dot(q[k - 1], q[k]) < 0.0:
                q[k] = -q[k]
    return t, q, s


def cod_hit(t, t0, rise, decay, hold=0.0):
    out = np.zeros_like(t, dtype="d")
    m1 = (t >= t0) & (t < t0 + rise)
    mh = (t >= t0 + rise) & (t < t0 + rise + hold)
    m2 = (t >= t0 + rise + hold) & (t < t0 + rise + hold + decay)
    if np.any(m1):
        u = (t[m1] - t0) / max(rise, 1e-9)
        out[m1] = 0.35 * u + 0.65 * (u * u * (3.0 - 2.0 * u))
    if np.any(mh):
        out[mh] = 1.0
    if np.any(m2):
        u = (t[m2] - (t0 + rise + hold)) / max(decay, 1e-9)
        out[m2] = (1.0 - q5(u)) * np.exp(-1.15 * u) * np.cos(0.45 * math.pi * u)
    return out


# ---------------------------------------------------------------------------
# Load 103-Bone UE5 Manny Skeleton (SK_Super90_MW19_Manny)
# ---------------------------------------------------------------------------
UE_NAMES = PROBE["all_bones"]
UE_IDX = {n: i for i, n in enumerate(UE_NAMES)}
UE_PARS = [UE_IDX[PROBE["bones"][n]["parent"]] if PROBE["bones"][n]["parent"] in UE_IDX else -1 for n in UE_NAMES]
L_REF = np.stack([make_mat4(PROBE["bones"][n]["l_pos"], PROBE["bones"][n]["l_rot"], PROBE["bones"][n]["l_scl"]) for n in UE_NAMES], axis=0)


def fk_ue(L_seq):
    T, N = L_seq.shape[:2]
    G = np.zeros_like(L_seq)
    for bi in range(N):
        p = UE_PARS[bi]
        G[:, bi] = L_seq[:, bi] if p < 0 else np.einsum("tij,tjk->tik", G[:, p], L_seq[:, bi])
    return G


G_REF = fk_ue(L_REF[None])[0]
R_REF = [unit_R(G_REF[i]) for i in range(len(UE_NAMES))]
P_REF = [G_REF[i, :3, 3] for i in range(len(UE_NAMES))]


# ---------------------------------------------------------------------------
# Source MDL Loader & Additive Layer Composer (vm_mike1014.mdl)
# ---------------------------------------------------------------------------
_ANIM_CACHE = {}


def load_src_anim(ai: int):
    if ai not in _ANIM_CACHE:
        d = np.load(NATIVE / f"anim_{ai:03d}.npz")
        p = d["p"].astype("d")
        q = d["q"].astype("d")
        R = Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(len(p), -1, 3, 3)
        _ANIM_CACHE[ai] = (p, R)
    p, R = _ANIM_CACHE[ai]
    return p.copy(), R.copy()


def seq_ai(sname: str, slot: int = 0) -> int:
    aids = SEQS[sname]["anim_indices"]
    return aids[min(slot, len(aids) - 1)]


def seq_w(sname: str) -> np.ndarray:
    return np.load(NATIVE / f"weights_{SEQS[sname]['index']:03d}.npy").astype("d")


def apply_add(p_base, r_base, sname: str, slot: int = 1, frac: float = 1.0):
    pa, ra = load_src_anim(seq_ai(sname, slot))
    w = seq_w(sname) * float(frac)
    T, B = pa.shape[:2]
    pb = np.broadcast_to(p_base[0:1], (T, B, 3)).copy() + pa * w[None, :, None]
    rb = np.broadcast_to(r_base[0:1], (T, B, 3, 3)).copy()
    rv = Rotation.from_matrix(ra.reshape(-1, 3, 3)).as_rotvec().reshape(T, B, 3) * w[None, :, None]
    rd = Rotation.from_rotvec(rv.reshape(-1, 3)).as_matrix().reshape(T, B, 3, 3)
    return pb, rb @ rd


def fk_src(p, R):
    T, B = p.shape[:2]
    W = np.broadcast_to(np.eye(4, dtype="d"), (T, B, 4, 4)).copy()
    for j, par in enumerate(SRC_PARS):
        M = mat(R[:, j], p[:, j])
        W[:, j] = M if par < 0 else (W[:, par] @ M)
    return W


def resample_pr(p, R, out_frames: int):
    """Smoothly resample (T_in, B, 3/3x3) from 30fps -> 60fps (out_frames keys, inclusive endpoints!)."""
    T_in, B = p.shape[:2]
    if T_in == 1:
        return np.broadcast_to(p, (out_frames, B, 3)).copy(), np.broadcast_to(R, (out_frames, B, 3, 3)).copy()
    q = Rotation.from_matrix(R.reshape(-1, 3, 3)).as_quat().reshape(T_in, B, 4)
    for k in range(1, T_in):
        dots = np.sum(q[k] * q[k - 1], axis=-1)
        q[k, dots < 0] *= -1.0
    u = np.linspace(0.0, T_in - 1, out_frames)
    i0 = np.clip(np.floor(u).astype(int), 0, T_in - 1)
    i1 = np.clip(i0 + 1, 0, T_in - 1)
    f = (u - i0)[:, None, None]
    ps = p[i0] * (1.0 - f) + p[i1] * f
    q0 = q[i0]; q1 = q[i1]
    q1 = np.where(np.sum(q0 * q1, axis=-1, keepdims=True) < 0, -q1, q1)
    qs = q0 * (1.0 - f) + q1 * f
    qs /= np.maximum(np.linalg.norm(qs, axis=-1, keepdims=True), 1e-12)
    Rs = Rotation.from_quat(qs.reshape(-1, 4)).as_matrix().reshape(out_frames, B, 3, 3)
    return ps, Rs


def splice_pr(parts, blend_frames=2):
    out_p, out_r = parts[0][0].copy(), parts[0][1].copy()
    for pa, ra in parts[1:]:
        pa = pa.copy(); ra = ra.copy()
        dp0 = out_p[-1] - pa[0]
        dR0 = out_r[-1] @ ra[0].swapaxes(-1, -2)
        rv0 = Rotation.from_matrix(dR0.reshape(-1, 3, 3)).as_rotvec().reshape(pa.shape[1], 3)
        K = min(blend_frames + 1, len(pa))
        for k in range(K):
            w = 1.0 - float(q5(k / float(max(K - 1, 1))))
            pa[k] = pa[k] + dp0 * w
            ra[k] = Rotation.from_rotvec(rv0 * w).as_matrix() @ ra[k]
        out_p = np.concatenate([out_p, pa[1:]], axis=0)
        out_r = np.concatenate([out_r, ra[1:]], axis=0)
    return out_p, out_r


def lookup_src(v9_name: str) -> str:
    side = "le" if v9_name.endswith("_l") else "ri"
    base = v9_name[:-2]
    wt = f"j_wristfronttwist1_{side}" if f"j_wristfronttwist1_{side}" in IDSRC else f"j_wristtwist_{side}"
    direct = {
        "clavicle": f"j_clavicle_{side}",
        "upperarm": f"j_shoulder_{side}",
        "lowerarm": f"j_elbow_{side}",
        "hand": f"j_wrist_{side}",
        "upperarm_twist_01": f"j_shouldertwist_{side}",
        "upperarm_twist_02": f"j_shouldertwist_{side}",
        "lowerarm_twist_01": wt,
        "lowerarm_twist_02": wt,
    }
    if base in direct:
        return direct[base]
    for dig, sdig in [("thumb", "thumb"), ("index", "index"), ("middle", "mid"), ("ring", "ring"), ("pinky", "pinky")]:
        if base == f"{dig}_metacarpal":
            return f"j_meta{sdig}_{side}_1"
        for k in (1, 2, 3):
            if base == f"{dig}_0{k}":
                return f"j_{sdig}_{side}_{k}"
    raise KeyError(v9_name)


# Base idle pose of vm_mike1014.mdl & R_ALIGN (V9 <-> IW9 bone frame alignment!)
P0_IDLE, R0_IDLE = load_src_anim(seq_ai("idle", 0))
W0_IDLE_SRC = fk_src(P0_IDLE[0:1], R0_IDLE[0:1])
B0_IDLE_BL = basis(W0_IDLE_SRC)[0]
CAM0_BL = camframe(W0_IDLE_SRC[:, IDSRC["tag_camera"]])[0]
M_GUN0_BL = B0_IDLE_BL[IDSRC["j_gun"]] @ mat(C_SRC_TO_BL.T)
BODY0_BL = M_GUN0_BL @ mat(p=GUN_OFFSET_CM)


def _compute_R_align():
    Ra = np.tile(np.eye(3, dtype="d"), (len(V9_BONES), 1, 1))
    for side, sside in [("l", "le"), ("r", "ri")]:
        vh = V9_BIDX[f"hand_{side}"]
        vf_h = unit(V9_BIND[V9_BIDX[f"middle_01_{side}"], :3, 3] - V9_BIND[vh, :3, 3])
        vl_h = unit(V9_BIND[V9_BIDX[f"index_01_{side}"], :3, 3] - V9_BIND[V9_BIDX[f"ring_01_{side}"], :3, 3])
        F_v9_h = build_ortho(vf_h, np.cross(vf_h, vl_h))

        sh = IDSRC[f"j_wrist_{sside}"]
        sf_h = unit(B0_IDLE_BL[IDSRC[f"j_mid_{sside}_1"], :3, 3] - B0_IDLE_BL[sh, :3, 3])
        sl_h = unit(B0_IDLE_BL[IDSRC[f"j_index_{sside}_1"], :3, 3] - B0_IDLE_BL[IDSRC[f"j_ring_{sside}_1"], :3, 3])
        F_sr_h = build_ortho(sf_h, np.cross(sf_h, sl_h))
        Ra[vh] = (B0_IDLE_BL[sh, :3, :3].T @ F_sr_h) @ (V9_BIND[vh, :3, :3].T @ F_v9_h).T

        vu = V9_BIDX[f"upperarm_{side}"]; vl = V9_BIDX[f"lowerarm_{side}"]; vc = V9_BIDX[f"clavicle_{side}"]
        v_ua = unit(V9_BIND[vl, :3, 3] - V9_BIND[vu, :3, 3])
        v_la = unit(V9_BIND[vh, :3, 3] - V9_BIND[vl, :3, 3])
        v_el_n = unit(np.cross(v_ua, v_la))

        su = IDSRC[f"j_shoulder_{sside}"]; sl = IDSRC[f"j_elbow_{sside}"]; sc = IDSRC[f"j_clavicle_{sside}"]
        s_ua = unit(B0_IDLE_BL[sl, :3, 3] - B0_IDLE_BL[su, :3, 3])
        s_la = unit(B0_IDLE_BL[sh, :3, 3] - B0_IDLE_BL[sl, :3, 3])
        s_el_n = unit(np.cross(s_ua, s_la))

        for vj, sj, vf, sf in [
            (vu, su, v_ua, s_ua),
            (vl, sl, v_la, s_la),
            (vc, sc, unit(V9_BIND[vu, :3, 3] - V9_BIND[vc, :3, 3]), unit(B0_IDLE_BL[su, :3, 3] - B0_IDLE_BL[sc, :3, 3])),
        ]:
            F_v9 = build_ortho(vf, v_el_n)
            F_sr = build_ortho(sf, s_el_n)
            Ra[vj] = (B0_IDLE_BL[sj, :3, :3].T @ F_sr) @ (V9_BIND[vj, :3, :3].T @ F_v9).T
    return Ra


R_ALIGN = _compute_R_align()
V9_DESC = {n: lookup_src(n) for n in V9_BONES}
L_V9 = {n: float(norm(V9_BIND[V9_BIDX[n], :3, 3] - V9_BIND[V9_PARS[V9_BIDX[n]], :3, 3]))
        for n in V9_BONES if V9_PARS[V9_BIDX[n]] >= 0}
V9_PAR_LOCAL = {n: np.linalg.inv(V9_BIND[V9_PARS[V9_BIDX[n]]]) @ V9_BIND[V9_BIDX[n]]
                for n in V9_BONES if V9_PARS[V9_BIDX[n]] >= 0}
V9_PAR_ROT = {n: V9_BIND[V9_PARS[V9_BIDX[n]], :3, :3].T @ V9_BIND[V9_BIDX[n], :3, :3]
              for n in V9_BONES if V9_PARS[V9_BIDX[n]] >= 0}

# Exact 3-point coaxial iron-sight ADS delta transform for Super90 (WPN_RearSight -> WPN_FrontSight)
def compute_ads_delta(eye_relief=19.5, z_bias=-0.10):
    cam_pos = CAM0_BL[:3, 3]
    cam_r = CAM0_BL[:3, 0]; cam_u = CAM0_BL[:3, 1]; cam_f = -CAM0_BL[:3, 2]
    R_ads = np.stack([cam_r, cam_f, cam_u], axis=1)
    sight_v = S90_FRONTSIGHT_BL - S90_REARSIGHT_BL
    slope_pitch = -math.atan2(sight_v[2], max(sight_v[1], 1e-6))
    slope_yaw = math.atan2(sight_v[0], max(sight_v[1], 1e-6))
    R_ads = R_ads @ Rotation.from_euler("xz", [slope_pitch, slope_yaw]).as_matrix()
    rear_tgt = cam_pos + cam_f * eye_relief + cam_u * z_bias
    p_ads = rear_tgt - R_ads @ S90_REARSIGHT_BL
    return mat(R_ads, p_ads) @ np.linalg.inv(BODY0_BL)


T_ADS_DELTA = np.eye(4)


# ---------------------------------------------------------------------------
# Manny Arm Solvers (2-Bone IK + ArmHinge55 Twist + Frustum Safety)
# ---------------------------------------------------------------------------
def solve_2bone_ik_continuous(sh_pos, wr_pos, pole_pos, L1, L2):
    v = wr_pos - sh_pos
    d = norm(v)
    d_cl = np.clip(d, abs(L1 - L2) + 0.5, (L1 + L2) * 0.998)
    u = unit(v)
    wr_eff = sh_pos + u * d_cl[:, None]
    cos_a = np.clip((L1 * L1 + d_cl * d_cl - L2 * L2) / (2.0 * L1 * d_cl), -1.0, 1.0)
    sin_a = np.sqrt(np.maximum(0.0, 1.0 - cos_a * cos_a))

    p_vec = pole_pos - sh_pos
    p_perp = p_vec - np.sum(p_vec * u, axis=-1, keepdims=True) * u
    p_mag = norm(p_perp)
    p_dir = np.zeros_like(p_perp)
    for t in range(len(sh_pos)):
        if t == 0:
            p_dir[t] = (p_perp[t] / p_mag[t]) if p_mag[t] > 1e-6 else np.array([0.0, 0.0, -1.0])
            continue
        prev = p_dir[t - 1] - float(np.dot(p_dir[t - 1], u[t])) * u[t]
        np_n = float(np.linalg.norm(prev))
        prev_u = (prev / np_n) if np_n > 1e-6 else np.array([0.0, 0.0, -1.0])
        if p_mag[t] > 0.8:
            cand = p_perp[t] / p_mag[t]
            if float(np.dot(cand, prev_u)) < -0.20:
                cand = prev_u
            elif p_mag[t] < 4.0:
                a = float(smoothstep(0.8, 4.0, p_mag[t]))
                cand = unit1(prev_u * (1.0 - a) + cand * a)
            p_dir[t] = cand
        else:
            p_dir[t] = prev_u
    return sh_pos + u * (L1 * cos_a)[:, None] + p_dir * (L1 * sin_a)[:, None], wr_eff


def solve_single_arm_manny(side: str):
    bc, bu = UE_IDX[f"clavicle_{side}"], UE_IDX[f"upperarm_{side}"]
    bu1, bu2 = UE_IDX[f"upperarm_twist_01_{side}"], UE_IDX[f"upperarm_twist_02_{side}"]
    bl, bl2, bl1 = UE_IDX[f"lowerarm_{side}"], UE_IDX[f"lowerarm_twist_02_{side}"], UE_IDX[f"lowerarm_twist_01_{side}"]
    bh = UE_IDX[f"hand_{side}"]
    L1 = float(np.linalg.norm(P_REF[bl] - P_REF[bu]))
    L2 = float(np.linalg.norm(P_REF[bh] - P_REF[bl]))
    U0 = unit1(P_REF[bl] - P_REF[bu]); F0 = unit1(P_REF[bh] - P_REF[bl])
    BFF = _make_from_xz(F0, np.cross(U0, F0))
    st, off = {}, {}
    for b, a, c in ((bu1, bu, bl), (bu2, bu, bl), (bl2, bl, bh), (bl1, bl, bh)):
        seg = P_REF[c] - P_REF[a]
        st[b] = float(np.dot(P_REF[b] - P_REF[a], seg) / np.dot(seg, seg))
        off[b] = P_REF[b] - (P_REF[a] + st[b] * seg)
    scls = {b: np.linalg.norm(G_REF[b, :3, :3], axis=0) for b in (bc, bu, bu1, bu2, bl, bl2, bl1, bh)}
    C0 = unit1(P_REF[bu] - P_REF[bc])

    def solve(L_t, G_t, cl_p, ua_p, h_p, h_R, pole_p):
        G = G_t.copy()
        d = float(np.linalg.norm(h_p - ua_p))
        max_r = (L1 + L2) * 0.965
        if d > max_r:
            sh = unit1(h_p - ua_p) * (d - max_r)
            ua_e = ua_p + sh; cl_e = cl_p + sh * 0.55
        else:
            ua_e = ua_p; cl_e = cl_p
        reach = max(abs(L1 - L2) + 1e-3, min(L1 + L2 - 1e-3, float(np.linalg.norm(h_p - ua_e))))
        ax = unit1(h_p - ua_e)
        along = (L1 * L1 - L2 * L2 + reach * reach) / (2.0 * reach)
        rad = math.sqrt(max(L1 * L1 - along * along, 0.0))
        sv = (pole_p - ua_e) - ax * float(np.dot(pole_p - ua_e, ax))
        sv = unit1(sv) if float(np.linalg.norm(sv)) > 1e-6 else unit1(np.array([0.0, 0.0, -1.0]) - ax * ax[2])
        E = ua_e + ax * along + sv * rad
        H = ua_e + ax * reach
        U = E - ua_e; F = H - E; Fa = unit1(F)
        bend = math.degrees(math.atan2(float(np.linalg.norm(np.cross(U, F))), float(np.dot(U, F))))
        cw = float(smoothstep(30.0, 70.0, bend))
        sign_c = 1.0 if side == "l" else -1.0
        Dl = Rotation.from_rotvec(Fa * math.radians(20.0 * sign_c * cw)).as_matrix() @ _make_from_xz(F, np.cross(U, F)) @ BFF.T
        q = Rotation.from_matrix(Dl.T @ (h_R @ R_REF[bh].T)).as_quat()
        if q[3] < 0:
            q = -q
        tot = 2.0 * math.atan2(float(np.dot(q[:3], F0)), float(q[3]))
        fore = max(-math.radians(110.0), min(math.radians(110.0), tot))
        up_r = tot - fore
        Elbow = Rotation.from_rotvec(Fa * up_r).as_matrix() @ Dl
        UpperF = _find_between(Elbow @ U0, U) @ Elbow
        ClavF = _find_between(C0, ua_e - cl_e)
        G[bc, :3, 3] = cl_e; G[bc, :3, :3] = (ClavF @ R_REF[bc]) * scls[bc][None, :]
        G[bu, :3, 3] = ua_e; G[bu, :3, :3] = (UpperF @ R_REF[bu]) * scls[bu][None, :]
        G[bl, :3, 3] = E;    G[bl, :3, :3] = (Elbow @ R_REF[bl]) * scls[bl][None, :]
        G[bh, :3, 3] = H;    G[bh, :3, :3] = h_R * scls[bh][None, :]
        for b in (bu1, bu2):
            G[b, :3, :3] = (UpperF @ R_REF[b]) * scls[b][None, :]
            G[b, :3, 3] = ua_e + st[b] * U + UpperF @ off[b]
        for b, sh_f in ((bl2, 1.0 / 3.0), (bl1, 2.0 / 3.0)):
            Seg = Rotation.from_rotvec(Fa * (fore * sh_f)).as_matrix() @ Elbow
            G[b, :3, :3] = (Seg @ R_REF[b]) * scls[b][None, :]
            G[b, :3, 3] = E + st[b] * F + Seg @ off[b]
        for b in (bc, bu, bu1, bu2, bl, bl2, bl1, bh):
            L_t[b] = np.linalg.inv(G[UE_PARS[b]]) @ G[b]
        pn = h_R @ (R_REF[bh].T @ F0)
        wdev = math.degrees(math.acos(np.clip(float(np.dot(Fa, pn)), -1.0, 1.0)))
        return wdev, abs(math.degrees(fore)), abs(math.degrees(up_r)), ua_e, E, H

    return solve


SOLVE_L = solve_single_arm_manny("l")
SOLVE_R = solve_single_arm_manny("r")


def enforce_manny_arm_twist_ue(G_ue, side: str):
    bc = UE_IDX[f"clavicle_{side}"]; bu = UE_IDX[f"upperarm_{side}"]
    bu1 = UE_IDX[f"upperarm_twist_01_{side}"]; bu2 = UE_IDX[f"upperarm_twist_02_{side}"]
    bl = UE_IDX[f"lowerarm_{side}"]; bl2 = UE_IDX[f"lowerarm_twist_02_{side}"]; bl1 = UE_IDX[f"lowerarm_twist_01_{side}"]
    bh = UE_IDX[f"hand_{side}"]

    C0 = P_REF[bu] - P_REF[bc]; U0 = P_REF[bl] - P_REF[bu]; F0 = P_REF[bh] - P_REF[bl]
    C0_u = unit1(C0); U0_u = unit1(U0); F0_u = unit1(F0)
    BindFF = _make_from_xz(F0, np.cross(U0, F0))
    stations, offsets = {}, {}
    for b, orig, axis in [(bu1, P_REF[bu], U0), (bu2, P_REF[bu], U0), (bl2, P_REF[bl], F0), (bl1, P_REF[bl], F0)]:
        st = float(np.dot(P_REF[b] - orig, axis) / np.dot(axis, axis))
        stations[b] = st; offsets[b] = P_REF[b] - orig - st * axis

    T = len(G_ue)
    Dl_list, Fa_list, U_list, F_list = [None] * T, [None] * T, [None] * T, [None] * T
    total_rad = np.zeros(T, dtype="d")
    last_n = unit1(np.cross(U0, F0))
    sign_c = 1.0 if side == "l" else -1.0
    for t in range(T):
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]
        U = E - A; F = H - E; Fa = unit1(F)
        c = np.cross(U, F)
        if float(np.linalg.norm(c)) < 1e-4:
            c = last_n - float(np.dot(last_n, Fa)) * Fa
            if float(np.linalg.norm(c)) < 1e-4:
                c = np.cross(Fa, np.array([0.0, 0.0, 1.0]))
        last_n = unit1(c)
        bend = math.degrees(math.atan2(float(np.linalg.norm(np.cross(U, F))), float(np.dot(U, F))))
        cw = float(smoothstep(30.0, 70.0, bend))
        Dl = Rotation.from_rotvec(Fa * math.radians(20.0 * sign_c * cw)).as_matrix() @ _make_from_xz(F, last_n) @ BindFF.T
        q = Rotation.from_matrix(Dl.T @ (unit_R(G_ue[t, bh]) @ R_REF[bh].T)).as_quat()
        if q[3] < 0:
            q = -q
        total_rad[t] = 2.0 * math.atan2(float(np.dot(q[:3], F0_u)), float(q[3]))
        Dl_list[t] = Dl; Fa_list[t] = Fa; U_list[t] = U; F_list[t] = F

    if T > 1:
        unwrapped = np.unwrap(total_rad)
        unwrapped -= np.round(np.median(unwrapped) / (2.0 * np.pi)) * (2.0 * np.pi)
        total_rad = unwrapped if float(np.max(np.abs(unwrapped))) <= math.radians(175.0) else np.arctan2(np.sin(total_rad), np.cos(total_rad))

    cap_rad = math.radians(110.0)
    max_fore = max_up = 0.0
    for t in range(T):
        C_p = G_ue[t, bc, :3, 3]; A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]
        U = U_list[t]; F = F_list[t]; Fa = Fa_list[t]; Dl = Dl_list[t]
        tot = float(total_rad[t])
        fore = float(np.clip(tot, -cap_rad, cap_rad))
        up_r = tot - fore
        max_fore = max(max_fore, abs(math.degrees(fore)))
        max_up = max(max_up, abs(math.degrees(up_r)))
        Elbow = Rotation.from_rotvec(Fa * up_r).as_matrix() @ Dl
        UpperF = _find_between(Elbow @ U0_u, U) @ Elbow
        ClavF = _find_between(UpperF @ C0_u, A - C_p) @ UpperF
        G_ue[t, bc, :3, :3] = (ClavF @ R_REF[bc]) * 100.0
        G_ue[t, bu, :3, :3] = (UpperF @ R_REF[bu]) * 100.0
        G_ue[t, bl, :3, :3] = (Elbow @ R_REF[bl]) * 100.0
        for b in (bu1, bu2):
            G_ue[t, b, :3, :3] = (UpperF @ R_REF[b]) * 100.0
            G_ue[t, b, :3, 3] = A + stations[b] * U + UpperF @ offsets[b]
        for b, sh in ((bl2, 1.0 / 3.0), (bl1, 2.0 / 3.0)):
            Seg = Rotation.from_rotvec(Fa * (fore * sh)).as_matrix() @ Elbow
            G_ue[t, b, :3, :3] = (Seg @ R_REF[b]) * 100.0
            G_ue[t, b, :3, 3] = E + stations[b] * F + Seg @ offsets[b]
    return max_fore, max_up


def enforce_left_shoulder_frustum_safe_manny(G_ue, z_margin=13.5):
    bc = UE_IDX["clavicle_l"]; bu = UE_IDX["upperarm_l"]; bl = UE_IDX["lowerarm_l"]; bh = UE_IDX["hand_l"]
    L_cl = float(np.linalg.norm(P_REF[bu] - P_REF[bc]))
    L_ua = float(np.linalg.norm(P_REF[bl] - P_REF[bu]))
    L_la = float(np.linalg.norm(P_REF[bh] - P_REF[bl]))
    max_r = (L_ua + L_la) * 0.985
    nrm = math.sqrt(1.0 + TAN_V * TAN_V)
    a = np.array([0.0, -TAN_V / nrm, 1.0 / nrm], dtype="d")
    c = -z_margin / nrm
    u_arr = G_ue[:, bu, :3, 3].copy()
    e_arr = G_ue[:, bl, :3, 3].copy()
    h_arr = G_ue[:, bh, :3, 3].copy()
    changed = False
    for t in range(len(G_ue)):
        u = u_arr[t].copy(); h = h_arr[t]
        fwd = -u[1]
        if fwd > -2.0 and abs(u[0]) < (TAN_H * max(0.0, fwd) + 12.0):
            s = float(np.dot(a, u)) - c
            if s > 0.0:
                changed = True
                u = u - s * a
                if float(np.linalg.norm(u - h)) > max_r:
                    dp = c - float(np.dot(a, h))
                    if abs(dp) < max_r - 0.2:
                        pc = h + dp * a
                        rc = math.sqrt(max(0.01, max_r * max_r - dp * dp))
                        vc = u - pc; nc = float(np.linalg.norm(vc))
                        u = pc + (vc * (rc / nc) if nc > 1e-6 else np.array([-rc, 0.0, 0.0]))
                    else:
                        u = h - max_r * a
                u_arr[t] = u
    if not changed:
        return
    for t in range(len(G_ue)):
        u_n = u_arr[t]; h = h_arr[t]; e_o = e_arr[t]
        ax = h - u_n; d = float(np.linalg.norm(ax))
        d_cl = max(abs(L_ua - L_la) + 1e-3, min(L_ua + L_la - 1e-3, d))
        ax_u = ax / max(d, 1e-9)
        along = (L_ua * L_ua - L_la * L_la + d_cl * d_cl) / (2.0 * d_cl)
        rad = math.sqrt(max(0.0, L_ua * L_ua - along * along))
        pe = (e_o - u_n) - float(np.dot(e_o - u_n, ax_u)) * ax_u
        pe_u = unit1(pe) if float(np.linalg.norm(pe)) > 1e-6 else unit1(np.array([-0.4, 0.0, -0.92]) - ax_u * (-0.92 * ax_u[2]))
        G_ue[t, bu, :3, 3] = u_n
        G_ue[t, bl, :3, 3] = u_n + ax_u * along + pe_u * rad
        cv = G_ue[t, bc, :3, 3] - G_ue[t, bu, :3, 3]
        G_ue[t, bc, :3, 3] = u_n + unit1(cv) * L_cl


def relax_left_wrist_swivel_ue(G_ue, soft_deg=34.0, max_swivel_deg=44.0):
    bu = UE_IDX["upperarm_l"]; bl = UE_IDX["lowerarm_l"]; bh = UE_IDX["hand_l"]
    rf0 = unit1(P_REF[bh] - P_REF[bl])
    pn_loc = R_REF[bh].T @ rf0
    cos_tgt = math.cos(math.radians(soft_deg))
    max_rad = math.radians(max_swivel_deg)
    T = len(G_ue)
    psis = np.zeros(T, dtype="d")
    axes = np.zeros((T, 3), dtype="d")
    u0s = np.zeros((T, 3), dtype="d")
    prev_psi = 0.0
    max_step = math.radians(3.5)
    for t in range(T):
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]
        pn = unit_R(G_ue[t, bh]) @ pn_loc
        ax = H - A; ax_n = float(np.linalg.norm(ax))
        if ax_n < 1e-6:
            continue
        ax /= ax_n
        axes[t] = ax; u0s[t] = E - A
        c0 = float(np.clip(np.dot(unit1(H - E), pn), -1.0, 1.0))
        u0 = E - A; mid = 0.5 * (A + H)
        if c0 >= cos_tgt:
            target_psi = 0.0
        else:
            # Continuous smooth objective (NO discontinuous el_z cliff -> eliminates reload return elbow chatter/flashes!)
            best_psi, best_score = prev_psi, -1e9
            for k in range(-36, 37):
                psi = (k / 36.0) * max_rad
                Ek = A + Rotation.from_rotvec(ax * psi).as_matrix() @ u0
                el_z = (Ek[2] - mid[2]) / max(float(np.linalg.norm(Ek - mid)), 1e-6)
                ck = float(np.clip(np.dot(unit1(H - Ek), pn), -1.0, 1.0))
                # Soft penalty if elbow rises above -0.45, plus strong preference for small |psi| & temporal continuity
                z_pen = max(0.0, el_z + 0.45) * 4.0
                # Reward meeting cos_tgt without overshooting, then minimize |psi| and |psi - prev_psi|
                sc = min(ck, cos_tgt) * 5.0 - z_pen - 0.18 * abs(psi) - 0.14 * abs(psi - prev_psi)
                if sc > best_score:
                    best_score = sc; best_psi = psi
            target_psi = best_psi
        # Rate-limit per-frame swivel change so elbow NEVER snaps or whips!
        if t > 0:
            target_psi = prev_psi + float(np.clip(target_psi - prev_psi, -max_step, max_step))
        psis[t] = target_psi
        prev_psi = target_psi
    if T > 7:
        psis = gaussian_filter1d(psis, sigma=2.5, mode="nearest")
    for t in range(T):
        if abs(psis[t]) > 1e-5 and float(np.linalg.norm(axes[t])) > 0.5:
            G_ue[t, bl, :3, 3] = G_ue[t, bu, :3, 3] + Rotation.from_rotvec(axes[t] * psis[t]).as_matrix() @ u0s[t]


# ---------------------------------------------------------------------------
# Core MW22 Expedite 12 -> 103-Bone SK_Super90_MW19_Manny Retargeter
# ---------------------------------------------------------------------------
def retarget_src_to_manny(clip_name: str, p_src60: np.ndarray, R_src60: np.ndarray,
                          ads_mode: str = "none", bolt_lock_open: bool = False,
                          fire_last_lock: bool = False, reload_mode: str = "none",
                          inspect_shell: bool = False):
    """Retarget a 60 Hz Source MDL (p, R) track directly into 103-bone SK_Super90_MW19_Manny local transforms
    + return 60 Hz camera quaternions (T, 4) in UE space."""
    T = len(p_src60)
    W_src = fk_src(p_src60, R_src60)
    # Prepend canonical idle[0] frame at index 0 for exact reference deltas, then strip it!
    W_all = np.concatenate([W0_IDLE_SRC, W_src], axis=0)
    T1 = T + 1
    cam_bl = camframe(W_all[:, IDSRC["tag_camera"]])
    b = basis(W_all)
    root = b[:, IDSRC["tag_sling"]] @ mat(C_SRC_TO_BL.T)
    body = root @ mat(p=GUN_OFFSET_CM)

    # Analytical 3-point coaxial ADS alignment (aim_idle, ads_in, ads_out, fire_ads)
    if ads_mode != "none":
        if ads_mode == "full":
            aw = np.ones(T1, dtype="d"); aw[0] = 0.0
        elif ads_mode == "in":
            aw = np.r_[0.0, q5(np.linspace(0.0, 1.0, T))]
        elif ads_mode == "out":
            aw = np.r_[0.0, 1.0 - q5(np.linspace(0.0, 1.0, T))]
        rv_ads = Rotation.from_matrix(T_ADS_DELTA[:3, :3]).as_rotvec()
        p0_g = body[0, :3, 3]
        dp_ads = (T_ADS_DELTA @ body[0])[:3, 3] - p0_g
        R_step = Rotation.from_rotvec(rv_ads[None, :] * aw[:, None]).as_matrix()
        sh_w = mat(R_step, p0_g[None, :] + dp_ads[None, :] * aw[:, None] - mv(R_step, np.broadcast_to(p0_g, (T1, 3))))
        cam_set = {"tag_camera", "tag_cambone", "tag_player", "tag_playerhelmet", "tag_view", "tag_origin"}
        for j, n in enumerate(SRC_NAMES):
            if n not in cam_set:
                b[:, j] = sh_w @ b[:, j]
        root = b[:, IDSRC["j_gun"]] @ mat(C_SRC_TO_BL.T)
        body = root @ mat(p=GUN_OFFSET_CM)

    # Rigidly lock right hand to gun on all non-inspect/holster/draw/melee clips (Expedite 12 fast reload keeps right hand locked!)
    anchor_ri = clip_name in (
        "idle", "aim_idle", "ads_in", "ads_out", "fire", "fire_ads", "fire_last",
        "reload", "reload_empty", "walk_loop", "jog_loop", "jog_out",
        "sprint_in", "sprint_loop", "sprint_out", "super_sprint_in", "super_sprint_loop", "super_sprint_out",
    )
    anchor_le = clip_name in (
        "idle", "aim_idle", "ads_in", "ads_out", "fire", "fire_ads", "fire_last",
        "walk_loop", "jog_loop", "jog_out", "sprint_in", "sprint_loop", "sprint_out",
    )
    if clip_name in {'jump','freefall_loop','jump_land','double'}:anchor_ri=anchor_le=True
    for do_anc, sside in [(anchor_ri, "ri"), (anchor_le, "le")]:
        if not do_anc:
            continue
        wi = IDSRC["j_wrist_" + sside]
        hand = b[:, wi]
        anc = body @ np.linalg.inv(body[0]) @ hand[0]
        shift = anc @ np.linalg.inv(hand)
        for j, n in enumerate(SRC_NAMES):
            if (sside in n.split("_") and n.startswith(("j_wrist", "j_thumb", "j_index", "j_mid", "j_meta", "j_ring", "j_pinky"))):
                b[:, j] = shift @ b[:, j]
                if clip_name in ('sprint_in','sprint_loop','sprint_out','jump','jump_land','freefall_loop'):
                    b[:,j]=body @ np.linalg.inv(body[0]) @ b[0,j]

    # Retarget Source IW9 arms -> V9 Bl cm (exact R6 direct skeletal solver!)
    dst = mat(np.broadcast_to(np.eye(3, dtype="d"), (T1, len(V9_BONES), 3, 3)))
    for side, sside in [("l", "le"), ("r", "ri")]:
        def src_m(k): return b[:, IDSRC[V9_DESC[k + "_" + side]]]
        def idx(k): return V9_BIDX[k + "_" + side]

        w_src = src_m("hand")
        jh = idx("hand"); jc = idx("clavicle"); ju = idx("upperarm"); jl = idx("lowerarm")
        R_hand = w_src[:, :3, :3] @ R_ALIGN[jh]
        w_pos = w_src[:, :3, 3]
        c_pos = src_m("clavicle")[:, :3, 3].copy()
        u_pos = src_m("upperarm")[:, :3, 3].copy()
        e_pole = src_m("lowerarm")[:, :3, 3].copy()

        # In vm_mike1014.mdl, sprint_offset / super_sprint_offset rotate j_clavicle rigidly by 56-75 deg with j_gun,
        # swinging shoulders 40-60 cm out of the torso! Keep shoulders anchored naturally to the human chest on
        # locomotion clips and guide elbow pole naturally downward-outward from the chest!
        if clip_name in ("sprint_in", "sprint_loop", "sprint_out", "super_sprint_in", "super_sprint_loop", "super_sprint_out"):
            c0_b = B0_IDLE_BL[IDSRC[V9_DESC[f"clavicle_{side}"]], :3, 3]
            u0_b = B0_IDLE_BL[IDSRC[V9_DESC[f"upperarm_{side}"]], :3, 3]
            e0_b = B0_IDLE_BL[IDSRC[V9_DESC[f"lowerarm_{side}"]], :3, 3]
            w0_b = B0_IDLE_BL[IDSRC[V9_DESC[f"hand_{side}"]], :3, 3]
            dw = w_pos - w0_b[None, :]
            # Subtle 15% anatomical shoulder follow toward wrist movement (zero torso dislocation!)
            u_pos = u0_b[None, :] + np.clip(dw * 0.16, np.array([-6.0, -5.0, -6.0]), np.array([6.0, 5.0, 4.0]))
            c_pos = c0_b[None, :] + (u_pos - u0_b[None, :]) * 0.55
            # Natural hanging elbow pole (keeps forearm aligned cleanly below gun!)
            side_x = -12.0 if side == "l" else +14.0
            e_pole = 0.5 * (u_pos + w_pos) + np.array([side_x, -2.0, -18.0])[None, :]
            e_pole[0] = e0_b
            u_pos[0] = u0_b
            c_pos[0] = c0_b

        L1 = L_V9["lowerarm_" + side]; L2 = L_V9["hand_" + side]
        # Pull shoulder gently toward wrist if source span > 98.5% of Manny reach
        span = norm(w_pos - u_pos)
        over = np.maximum(0.0, span - (L1 + L2) * 0.985)
        u_eff = u_pos + unit(w_pos - u_pos) * over[:, None]
        c_eff = c_pos + unit(w_pos - u_pos) * (over * 0.55)[:, None]
        el_pos, wr_eff = solve_2bone_ik_continuous(u_eff, w_pos, e_pole, L1, L2)

        dst[:, jc] = mat(src_m("clavicle")[:, :3, :3] @ R_ALIGN[jc], c_eff)
        dst[:, ju] = mat(src_m("upperarm")[:, :3, :3] @ R_ALIGN[ju], u_eff)
        dst[:, jl] = mat(src_m("lowerarm")[:, :3, :3] @ R_ALIGN[jl], el_pos)
        dst[:, jh] = mat(R_hand, wr_eff)

        # Metacarpals (exact NightjarN9 arch discipline)
        for key in ("index", "middle", "ring", "pinky"):
            skey = "mid" if key == "middle" else key
            mj = idx(f"{key}_metacarpal")
            hand_m = dst[:, jh] @ V9_PAR_LOCAL[f"{key}_metacarpal_{side}"]
            dst[:, mj, :3, 3] = hand_m[:, :3, 3]
            arch_max = {"index": 2.0, "middle": 3.0, "ring": 8.0, "pinky": 14.0}[key]
            sm = b[:, IDSRC[f"j_meta{skey}_{sside}_1"]]
            s1 = b[:, IDSRC[f"j_{skey}_{sside}_1"]]
            s_dir = unit(s1[:, :3, 3] - sm[:, :3, 3])
            d_loc = mv(hand_m[:, :3, :3].swapaxes(-1, -2), s_dir)
            th_mc = np.clip(np.arctan2(-d_loc[:, 0], d_loc[:, 1]), math.radians(-3.0), math.radians(arch_max))
            R_dz = Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), th_mc], axis=-1)).as_matrix()
            dst[:, mj, :3, :3] = hand_m[:, :3, :3] @ R_dz

        # Four fingers (Zero-twist fixed-bone-length NightjarN9 Swing-FK)
        for digit, key in [(1, "index"), (2, "middle"), (3, "ring"), (4, "pinky")]:
            skey = "mid" if key == "middle" else key
            s1 = b[:, IDSRC[f"j_{skey}_{sside}_1"]]
            s2 = b[:, IDSRC[f"j_{skey}_{sside}_2"]]
            s3 = b[:, IDSRC[f"j_{skey}_{sside}_3"]]
            tip_name = f"j_{skey}_{sside}_4"
            dir1 = unit(s2[:, :3, 3] - s1[:, :3, 3])
            dir2 = unit(s3[:, :3, 3] - s2[:, :3, 3])
            dir3 = unit(b[:, IDSRC[tip_name], :3, 3] - s3[:, :3, 3]) if tip_name in IDSRC else unit(s3[:, :3, 0])

            vb0_n = f"valvebiped.bip01_{side}_finger{digit}"
            if vb0_n in IDSRC and (vb0_n + "1") in IDSRC and (vb0_n + "2") in IDSRC:
                vb0 = b[:, IDSRC[vb0_n]]; vb1 = b[:, IDSRC[vb0_n + "1"]]; vb2 = b[:, IDSRC[vb0_n + "2"]]
                v_w = 0.12 if (side == "r" and key == "index") else 0.20
                dir1 = unit((1.0 - v_w) * dir1 + v_w * unit(vb1[:, :3, 3] - vb0[:, :3, 3]))
                dir2 = unit((1.0 - v_w) * dir2 + v_w * unit(vb2[:, :3, 3] - vb1[:, :3, 3]))

            j1 = idx(f"{key}_01"); jm = idx(f"{key}_metacarpal")
            par_m = dst[:, jm] @ V9_PAR_LOCAL[f"{key}_01_{side}"]
            p1 = par_m[:, :3, 3]
            R_par_rot = V9_PAR_ROT[f"{key}_01_{side}"]
            th_rest1 = float(np.arctan2(-R_par_rot[0, 1], R_par_rot[1, 1]))
            R_zero1 = dst[:, jm, :3, :3] @ Rotation.from_rotvec(np.array([0.0, 0.0, -th_rest1])).as_matrix() @ R_par_rot

            d1_loc = mv(R_zero1.swapaxes(-1, -2), dir1)
            flex1 = np.arctan2(-d1_loc[:, 0], d1_loc[:, 1])
            splay1 = np.arctan2(d1_loc[:, 2], np.hypot(d1_loc[:, 0], d1_loc[:, 1]))
            pip_est = np.arccos(np.clip(np.sum(dir1 * dir2, axis=-1), -1.0, 1.0))
            min_mcp = math.radians(-4.0) + math.radians(14.0 if (side == "r" and key == "index") else 22.0) * smoothstep(
                math.radians(22.0 if (side == "r" and key == "index") else 15.0),
                math.radians(54.0 if (side == "r" and key == "index") else 46.0), pip_est)
            flex1 = np.clip(flex1, min_mcp, math.radians(92.0))
            splay_lim = math.radians({"index": 11.0, "middle": 6.0, "ring": 7.0, "pinky": 12.0}[key])
            splay1 = np.clip(splay1, -splay_lim, splay_lim)
            R1 = R_zero1 @ Rotation.from_euler("zxy", np.stack([flex1, splay1, np.zeros(T1)], axis=-1)).as_matrix()
            dst[:, j1, :3, 3] = p1; dst[:, j1, :3, :3] = R1

            j2 = idx(f"{key}_02")
            p2 = p1 + R1[:, :, 1] * L_V9[f"{key}_02_{side}"]
            d2_loc = mv(R1.swapaxes(-1, -2), dir2)
            flex2 = np.clip(np.arctan2(-d2_loc[:, 0], d2_loc[:, 1]), math.radians(6.0), math.radians(102.0))
            R2 = R1 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), flex2], axis=-1)).as_matrix()
            dst[:, j2, :3, 3] = p2; dst[:, j2, :3, :3] = R2

            j3 = idx(f"{key}_03")
            p3 = p2 + R2[:, :, 1] * L_V9[f"{key}_03_{side}"]
            d3_loc = mv(R2.swapaxes(-1, -2), dir3)
            flex3 = np.clip(np.arctan2(-d3_loc[:, 0], d3_loc[:, 1]), math.radians(5.0), math.radians(72.0))
            flex3 = np.minimum(flex3, np.maximum(math.radians(22.0), 0.88 * flex2 + math.radians(14.0)))
            R3 = R2 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), flex3], axis=-1)).as_matrix()
            dst[:, j3, :3, 3] = p3; dst[:, j3, :3, :3] = R3

        # Thumb (Thumb_R12 discipline)
        ts1 = b[:, IDSRC[f"j_thumb_{sside}_1"]]; ts2 = b[:, IDSRC[f"j_thumb_{sside}_2"]]; ts3 = b[:, IDSRC[f"j_thumb_{sside}_3"]]
        tdir1 = unit(ts2[:, :3, 3] - ts1[:, :3, 3])
        tdir2 = unit(ts3[:, :3, 3] - ts2[:, :3, 3])
        t4_n = f"j_thumb_{sside}_4"
        tdir3 = unit(b[:, IDSRC[t4_n], :3, 3] - ts3[:, :3, 3]) if t4_n in IDSRC else unit(ts3[:, :3, 0])
        tvb0_n = f"valvebiped.bip01_{side}_finger0"
        if tvb0_n in IDSRC and (tvb0_n + "1") in IDSRC and (tvb0_n + "2") in IDSRC:
            tvb0 = b[:, IDSRC[tvb0_n]]; tvb1 = b[:, IDSRC[tvb0_n + "1"]]; tvb2 = b[:, IDSRC[tvb0_n + "2"]]
            tdir1 = unit(0.75 * tdir1 + 0.25 * unit(tvb1[:, :3, 3] - tvb0[:, :3, 3]))
            tdir2 = unit(0.75 * tdir2 + 0.25 * unit(tvb2[:, :3, 3] - tvb1[:, :3, 3]))
            tdir3 = unit(0.55 * tdir3 + 0.45 * unit(tvb2[:, :3, 0]))

        jt1, jt2, jt3 = idx("thumb_01"), idx("thumb_02"), idx("thumb_03")
        par_t1 = dst[:, jh] @ V9_PAR_LOCAL[f"thumb_01_{side}"]
        pt1 = par_t1[:, :3, 3]; R_t1_base = par_t1[:, :3, :3]
        R_rel1 = R_t1_base.swapaxes(-1, -2) @ pivot(R_t1_base, tdir1)
        e1 = Rotation.from_matrix(R_rel1.reshape(-1, 3, 3)).as_euler("yxz").reshape(T1, 3)
        e1[:, 0] = np.clip(e1[:, 0], math.radians(-10.0), math.radians(10.0))
        e1[:, 1] = np.clip(e1[:, 1], math.radians(-18.0), math.radians(20.0))
        e1[:, 2] = np.clip(e1[:, 2], math.radians(-8.0), math.radians(38.0))
        Rt1 = R_t1_base @ Rotation.from_euler("yxz", e1).as_matrix()
        dst[:, jt1, :3, 3] = pt1; dst[:, jt1, :3, :3] = Rt1

        pt2 = pt1 + Rt1[:, :, 1] * L_V9[f"thumb_02_{side}"]
        R_t2_par = V9_PAR_ROT[f"thumb_02_{side}"]
        th_t2_rest = float(np.arctan2(-R_t2_par[0, 1], R_t2_par[1, 1]))
        R_t2_zero = Rt1 @ Rotation.from_rotvec(np.array([0.0, 0.0, -th_t2_rest])).as_matrix() @ R_t2_par
        td2_loc = mv(R_t2_zero.swapaxes(-1, -2), tdir2)
        tflex2 = np.clip(np.arctan2(-td2_loc[:, 0], td2_loc[:, 1]), math.radians(8.0), math.radians(48.0))
        tsplay2 = np.clip(np.arctan2(td2_loc[:, 2], np.hypot(td2_loc[:, 0], td2_loc[:, 1])), math.radians(-6.0), math.radians(6.0))
        Rt2 = R_t2_zero @ Rotation.from_euler("zxy", np.stack([tflex2, tsplay2, np.zeros(T1)], axis=-1)).as_matrix()
        dst[:, jt2, :3, 3] = pt2; dst[:, jt2, :3, :3] = Rt2

        pt3 = pt2 + Rt2[:, :, 1] * L_V9[f"thumb_03_{side}"]
        td3_loc = mv(Rt2.swapaxes(-1, -2), tdir3)
        tflex3 = np.clip(np.arctan2(-td3_loc[:, 0], td3_loc[:, 1]), math.radians(4.0), math.radians(48.0))
        Rt3 = Rt2 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), tflex3], axis=-1)).as_matrix()
        dst[:, jt3, :3, 3] = pt3; dst[:, jt3, :3, :3] = Rt3

    # Strip frame 0 (reference frame) so length is exact T!
    dst = dst[1:]
    body = body[1:]
    root = root[1:]
    b_t = b[1:]
    cam_t = cam_bl[1:]
    inv_root = np.linalg.inv(root)
    inv_root0 = np.linalg.inv(B0_IDLE_BL[IDSRC["j_gun"]] @ mat(C_SRC_TO_BL.T))

    # Map V9 -> UE5 103-bone Manny component space via exact verified R_CONV_T!
    G_ue = np.broadcast_to(G_REF[None], (T, len(UE_NAMES), 4, 4)).copy()
    for j, bn in enumerate(V9_BONES):
        bi = UE_IDX[bn]
        M_bl = np.zeros((T, 4, 4), dtype="d"); M_bl[:, 3, 3] = 1.0
        M_bl[:, :3, :3] = np.einsum("tij,jk->tik", dst[:, j, :3, :3], R_CONV_T[j])
        M_bl[:, :3, 3] = dst[:, j, :3, 3]
        M_ue = np.einsum("ij,tjk,kl->til", F_FLIP, M_bl, F_FLIP)
        G_ue[:, bi, :3, :3] = M_ue[:, :3, :3] * 100.0
        G_ue[:, bi, :3, 3] = M_ue[:, :3, 3]

    # Exact Manny clavicle->upperarm length (17.81 cm)
    for s in ("l", "r"):
        bc = UE_IDX[f"clavicle_{s}"]; bu = UE_IDX[f"upperarm_{s}"]
        L_cl = float(np.linalg.norm(P_REF[bu] - P_REF[bc]))
        cv = G_ue[:, bc, :3, 3] - G_ue[:, bu, :3, 3]
        G_ue[:, bc, :3, 3] = G_ue[:, bu, :3, 3] + unit(cv) * L_cl

    # Frustum safety + gentle wrist relaxation + exact Manny ArmHinge55 twist pass on BOTH arms!
    enforce_left_shoulder_frustum_safe_manny(G_ue, z_margin=13.5)
    relax_left_wrist_swivel_ue(G_ue, soft_deg=34.0, max_swivel_deg=44.0)
    tw_l = enforce_manny_arm_twist_ue(G_ue, "l")
    tw_r = enforce_manny_arm_twist_ue(G_ue, "r")


    flip = np.diag([1.,-1.,1.])
    hands=G_ue[:,[UE_IDX[n] for n in V9_BONES]].copy()
    hands[:,:,:3,:3]=flip @ hands[:,:,:3,:3] @ flip /100.
    hands[:,:,:3,3]=(hands[:,:,:3,3]*[1,-1,1])/100.
    return hands,b_t,cam_t
