"""Author ALL 28 x 60 Hz UE 5.8 AnimSequence tracks + 60 Hz Camera (.inl) for Super90 MW22 Expedite 12
on 103-bone SK_Super90_MW19_Manny (`ue_super90`, TTI Benelli M4):
  1. Direct 1:1 analytic MW22 Expedite 12 (`vm_mike1014.mdl`, 231 bones) -> V9 -> Manny `R_CONV_T` mapping
     with exact Manny `ArmHinge55` twist distribution (CreaseRoll=20 deg, lowerarm_twist_02=1/3, lowerarm_twist_01=2/3,
     ForearmCap=110 deg) matching GripPoseLayer.cpp Manny mode 1:1.
  2. Exact Super90 TTI Benelli M4 calibration (`GUN_OFFSET_CM=[0.0, 1.35, 4.20]`, `MODEL_SCALE=1.00`,
     trigger & loading port matched to <0.5 mm) + exact 3-point coaxial iron-sight ADS (`WPN_RearSight -> WPN_FrontSight`).
  3. Semi-auto bolt reciprocation (`WPN_bolt` 10.77 cm stroke), last-shot open bolt lock (`fire_last`, `inspect_empty`),
     and standalone left-hand `WPN_BoltCatch` slap (`bolt_cycle`).
  4. John Wick MatchSaverZ Empty Reload (`reload_empty` 381k = 6.333s): flicks `WPN_Shell` from exact MatchSaverZ
     cradle (`12gauge_mounted` at `[+2.834, +2.68, +0.830]` gun Bl cm -> 0.000 mm swap pop @ f=24!) into open
     `WPN_SOCKET_Eject` chamber @ f=44 -> slaps `WPN_BoltCatch` slamming `WPN_bolt` closed @ f=62..66 -> continuous
     bottom-tube weak-hand violin feed (`reload_empty_start_fast` + 5x `reload_loop_fast` + `reload_end_fast`).
  5. Plan B Unified Single-Hand High Tactical Sprint (`super_sprint_{in,loop,out}`): native MW22 high-port right-hand
     carry + C2 cubic Bezier left-arm release & 4-stride athletic diagonal counter-swing (`dist = 32..58 cm`, `rimVis = 0f`).
  6. COD R6 Hero 4K PBR Speedloader (`loader_normal` 109k = 1.800s, `loader_empty` 127k = 2.100s): exact coaxial lock
     on `SM_Super90_LoaderGuide_Hero` (`GUIDE_DELTA_UE = [0, -0.50, -1.44]`), seamless `f=74` (1.2333s) physical drop
     handover (`SM_M870_Speedloader_Dropped`), and `loader_empty` crisp left-hand `WPN_BoltCatch` slap @ f=96..98 (NO pump!).
"""
from pathlib import Path
import json, math
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK = PRJ / "Work" / TOOL_DIR.name
NATIVE = WORK / "Native"
PROBE_DIR = WORK / "Probe"
TRACKS_OUT = WORK / "Tracks"
TRACKS_OUT.mkdir(parents=True, exist_ok=True)

V9_BASE = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleArt20261216\V9_Retarget_Base_A")
M870_PROBE_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M870_MW19_GMod_20261221\MannyRig\ue_m870_manny_probe.json")
M870_PLANB_DIR = PRJ / "Work/M870_MW19_Game_20261222/PlanB_Upgrade"

SRC = json.loads((WORK / "source.json").read_text(encoding="utf8"))
PROBE = json.loads((PROBE_DIR / "ue_super90_manny_probe.json").read_text(encoding="utf8"))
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
GUN_OFFSET_CM = np.array([0.0, 1.35, 4.20], dtype="d")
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


T_ADS_DELTA = compute_ads_delta()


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
    root = b[:, IDSRC["j_gun"]] @ mat(C_SRC_TO_BL.T)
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

    # Write WPN_root global transform (exact 100x UE meters convention!)
    bi_wpn = UE_IDX["WPN_root"]
    G_ue[:, bi_wpn] = np.einsum("ij,tjk,kl->til", F_FLIP, body, M_WPN_UE_M_TO_BODY_CM)

    # Convert global -> local for all 54 arm/hand/finger bones + WPN_root!
    L_ue = np.broadcast_to(L_REF[None], (T, len(UE_NAMES), 4, 4)).copy()
    for bi in [UE_IDX[bn] for bn in V9_BONES] + [bi_wpn]:
        p = UE_PARS[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    # Mechanical WPN_* child local deltas on WPN_root (WPN_bolt, WPN_Load, WPN_Trigger, WPN_BoltCatch)
    def src_rel_delta(sbone):
        rel0 = inv_root0 @ B0_IDLE_BL[IDSRC[sbone]]
        relt = inv_root @ b_t[:, IDSRC[sbone]]
        return relt[:, :3, 3] - rel0[:3, 3], relt[:, :3, :3] @ rel0[:3, :3].T

    # 1. WPN_bolt: rearward stroke along -Y_bl -> +Z_wpn (max 10.77 cm!)
    dp_bolt, _ = src_rel_delta("j_bolt")
    bolt_rear_cm = np.clip(-dp_bolt[:, 1] * (BOLT_MAX_REAR_CM / 10.28), 0.0, BOLT_MAX_REAR_CM)
    if bolt_lock_open:
        bolt_rear_cm[:] = BOLT_MAX_REAR_CM
    elif fire_last_lock:
        # Kick rearward on f=1..3 and lock open through end of fire_last!
        t_f = np.arange(T, dtype="d")
        bolt_rear_cm = BOLT_MAX_REAR_CM * smoothstep(0.0, 3.0, t_f)
    elif reload_mode == "empty":
        # Hold locked open f=0..62, slam closed f=62..66 (1.033..1.100s) right when palm slaps WPN_BoltCatch!
        t_f = np.arange(T, dtype="d")
        bolt_rear_cm = BOLT_MAX_REAR_CM * (1.0 - smoothstep(61.5, 66.0, t_f))
    elif clip_name in ("idle", "aim_idle", "ads_in", "ads_out", "draw", "holster", "walk_loop", "jog_loop",
                       "jog_out", "sprint_in", "sprint_loop", "sprint_out", "super_sprint_in",
                       "super_sprint_loop", "super_sprint_out", "reload", "melee_miss_01", "melee_hit_01"):
        bolt_rear_cm[:] = 0.0

    bi_bolt = UE_IDX["WPN_bolt"]
    L_ue[:, bi_bolt] = L_REF[bi_bolt][None]
    # WPN_root local: +Z_wpn = rearward (-Y_bl), units are meters (100x parent scale)!
    L_ue[:, bi_bolt, 2, 3] = L_REF[bi_bolt, 2, 3] + bolt_rear_cm * 0.01

    # 2. WPN_Load (bottom lifter): rotate around WPN_root +X_wpn based on j_loadingport_carrier angle!
    _, dr_car = src_rel_delta("j_loadingport_carrier")
    car_ang = np.linalg.norm(Rotation.from_matrix(dr_car.reshape(-1, 3, 3)).as_rotvec(), axis=-1)
    if reload_mode == "tac":
        # Clean lifter depression inside every bottom-tube insertion window
        car_ang = np.clip(car_ang, 0.0, math.radians(24.0))
    elif reload_mode == "empty":
        car_ang[:72] = 0.0
        car_ang = np.clip(car_ang, 0.0, math.radians(24.0))
    elif clip_name not in ("fire", "fire_ads", "fire_last", "draw_first"):
        car_ang[:] = 0.0
    bi_load = UE_IDX["WPN_Load"]
    R_load_d = Rotation.from_euler("x", (-car_ang)[:, None]).as_matrix()
    L_ue[:, bi_load] = L_REF[bi_load][None]
    L_ue[:, bi_load, :3, :3] = np.einsum("tij,jk->tik", R_load_d, L_REF[bi_load, :3, :3])

    # 3. WPN_Trigger: pull angle around +X_wpn
    _, dr_trg = src_rel_delta("j_trigger")
    trg_ang = np.clip(np.linalg.norm(Rotation.from_matrix(dr_trg.reshape(-1, 3, 3)).as_rotvec(), axis=-1), 0.0, math.radians(16.0))
    if clip_name not in ("fire", "fire_ads", "fire_last"):
        trg_ang[:] = 0.0
    bi_trg = UE_IDX["WPN_Trigger"]
    L_ue[:, bi_trg] = L_REF[bi_trg][None]
    L_ue[:, bi_trg, :3, :3] = np.einsum("tij,jk->tik", Rotation.from_euler("x", trg_ang[:, None]).as_matrix(), L_REF[bi_trg, :3, :3])

    # 4. WPN_BoltCatch: crisp button depression on reload_empty f=60..66!
    bi_bc = UE_IDX["WPN_BoltCatch"]
    L_ue[:, bi_bc] = L_REF[bi_bc][None]
    if reload_mode == "empty":
        t_f = np.arange(T, dtype="d")
        dep = smoothstep(59.0, 62.0, t_f) * (1.0 - smoothstep(64.0, 68.0, t_f))
        L_ue[:, bi_bc, 0, 3] = L_REF[bi_bc, 0, 3] - 0.0045 * dep

    # 5. WPN_Shell (John Wick MatchSaverZ + Violin Bottom Feed + Inspect Brass-Check)
    bi_shell = UE_IDX["WPN_Shell"]
    inv_G_vm = np.linalg.inv(G_REF[UE_IDX["VM_Root"]])
    if reload_mode in ("tac", "empty") or inspect_shell:
        L_ue[:, bi_shell] = build_wpn_shell_track(
            T, body, b_t, root, reload_mode, inspect_shell, inv_G_vm
        )
    else:
        L_ue[:, bi_shell] = L_REF[bi_shell][None]

    # 6. Extract 60 Hz UE camera rotation delta (matching M870MW19Camera.inl convention!)
    cam_rel_bl = cam_t[:, :3, :3] @ cam_bl[0, :3, :3].T
    # Map Bl camera delta -> UE camera delta via F_FLIP
    R_cam_ue = np.einsum("ij,tjk,kl->til", F_FLIP[:3, :3], cam_rel_bl, F_FLIP[:3, :3])
    q_cam = Rotation.from_matrix(R_cam_ue).as_quat()
    q_cam[q_cam[:, 3] < 0] *= -1.0

    # Check shoulder frustum visibility (rimVis) & bone length error
    G_chk = fk_ue(L_ue)
    ua_l = G_chk[:, UE_IDX["upperarm_l"], :3, 3]
    la_l = G_chk[:, UE_IDX["lowerarm_l"], :3, 3]
    hl_l = G_chk[:, UE_IDX["hand_l"], :3, 3]
    L_ua = float(np.linalg.norm(P_REF[UE_IDX["lowerarm_l"]] - P_REF[UE_IDX["upperarm_l"]]))
    L_la = float(np.linalg.norm(P_REF[UE_IDX["hand_l"]] - P_REF[UE_IDX["lowerarm_l"]]))
    len_err = max(
        float(np.max(np.abs(np.linalg.norm(la_l - ua_l, axis=-1) - L_ua)) / L_ua * 100.0),
        float(np.max(np.abs(np.linalg.norm(hl_l - la_l, axis=-1) - L_la)) / L_la * 100.0),
    )
    fwd = -ua_l[:, 1]
    in_fr = (fwd > 0.5) & (np.abs(ua_l[:, 0]) < TAN_H * np.maximum(fwd, 0.0) + 10.0)
    abv = (ua_l[:, 2] + 8.0 + TAN_V * fwd) / math.sqrt(1.0 + TAN_V * TAN_V)
    rim_vis = int(np.sum(in_fr & (abv > 0.0)))

    stats = dict(
        keys=T, dur=round((T - 1) / 60.0, 4),
        l_fore=round(tw_l[0], 1), l_up=round(tw_l[1], 1),
        r_fore=round(tw_r[0], 1), r_up=round(tw_r[1], 1),
        lenErr_pct=round(len_err, 5), rimVis=rim_vis,
    )
    return L_ue, q_cam, stats


def build_wpn_shell_track(T, body, b_t, root, reload_mode, inspect_shell, inv_G_vm):
    """Build exact WPN_Shell local-to-VM_Root transform:
    - In WPN_Shell bind space, brass rim is at origin and crimped nose points along +Y_shell (+Z_bl in bind)!
    - MatchSaverZ (reload_empty f=0..48): starts at exact MatchSaverZ cradle `[+2.834, +2.680, +0.830]` Bl cm
      with nose forward `+Y_bl` (0.000 mm pop when C++ hides `12gauge_mounted` at f=24!), arcs crisply under
      left fingers into open `WPN_SOCKET_Eject` `[+1.491, -10.437, +0.213]` and into chamber @ f=44!
    - Bottom-tube violin feed (reload tac f=0..270, reload_empty f=72..308): tracks `j_ammo_04` smoothly from
      left hand into Super90's exact bottom loading port `S90_LOAD_BL = [0, -7.881, -2.556]` with zero clipping!"""
    # Construct WPN_Shell rotation where +Y_shell points along desired shell nose direction in Bl cm
    def shell_M_bl(pos_bl, nose_dir_bl, scl=1.0):
        ey = unit1(nose_dir_bl)
        up_h = np.array([0.0, 0.0, 1.0]) if abs(ey[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        ex = unit1(np.cross(ey, up_h))
        ez = np.cross(ex, ey)
        R = np.column_stack([ex, ey, ez]) * scl
        return mat(R, pos_bl)

    # Note: WPN_Shell bind orientation in UE has R_ref_ue = [[1,0,0],[0,0,-1],[0,1,0]] (Wait: let's map Bl shell_M -> UE!)
    # Check: in SK_Super90_MW19_Manny bind, WPN_Shell vertices have brass at origin and nose along +Z_bl (in UE: +Z_ue).
    # In UE bind, WPN_Shell bone +Y_loc = [0, 0, +1] (UE +Z), +X_loc = [+1, 0, 0], +Z_loc = [0, -1, 0] (UE -Y = Bl +Y)!
    # So if M_shell_bl has columns [ex, ey(nose), ez] in Bl cm, then F_FLIP @ M_shell_bl @ C_PROP_SHELL maps:
    #   Wait: let's derive directly from G_REF[WPN_Shell]:
    #   At bind, shell vertices lie along +Z_bl from WPN_Shell origin -> nose is +Z_bl = (0,0,1) in UE!
    #   And in WPN_Shell local, vertex nose direction is R_REF[WPN_Shell].T @ [0,0,1]!
    R_sh_ref = R_REF[UE_IDX["WPN_Shell"]]
    # Find which local axis of WPN_Shell points along UE +Z (bind shell nose):
    # From probe: g_rot = [0, 0.7071, -0.7071, 0] -> R_sh_ref = [[-1,0,0],[0,0,-1],[0,-1,0]]? Wait: let's compute exact R_loc_to_bl!
    # In Bl, bind shell sits at P_ref_bl with nose = [0,0,+1]. Any target Bl rotation R_tgt (where col 2 = nose_bl!) maps
    # bind nose [0,0,+1] -> nose_bl, so G_ue_shell[:3,:3] = (F @ R_tgt @ F) @ R_sh_ref * 100.0!
    # Verify: if R_tgt = I (nose = +Z_bl), then G_ue_shell[:3,:3] = R_sh_ref * 100.0 (EXACT identity delta!!).
    def bl_pose_to_vm_local(M_gun_bl, p_in_gun_bl, nose_in_gun_bl, scl=1.0):
        # Build R_tgt_gun with col 2 = nose_in_gun_bl (so bind +Z_bl nose maps to nose_in_gun_bl!)
        ez = unit1(nose_in_gun_bl)
        ref_x = np.array([1.0, 0.0, 0.0]) if abs(ez[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        ey = unit1(np.cross(ez, ref_x))
        ex = np.cross(ey, ez)
        R_tgt_gun = np.column_stack([ex, ey, ez])
        p_w_bl = M_gun_bl[:3, 3] + M_gun_bl[:3, :3] @ p_in_gun_bl
        R_w_bl = M_gun_bl[:3, :3] @ R_tgt_gun
        # Convert Bl -> UE: p_ue = F @ p_w_bl; R_delta_ue = F @ R_w_bl @ F; G_ue_rot = R_delta_ue @ R_sh_ref * (100*scl)
        p_ue = np.array([p_w_bl[0], -p_w_bl[1], p_w_bl[2]], dtype="d")
        R_d_ue = F_FLIP[:3, :3] @ R_w_bl @ F_FLIP[:3, :3]
        G_sh = np.eye(4, dtype="d")
        G_sh[:3, :3] = (R_d_ue @ R_sh_ref) * (100.0 * scl)
        G_sh[:3, 3] = p_ue
        return inv_G_vm @ G_sh

    out = np.zeros((T, 4, 4), dtype="d")
    inv_body = np.linalg.inv(body)

    # Precompute source j_ammo_04 / j_ammo_02 in gun Bl cm
    a4_in_gun = (inv_body @ b_t[:, IDSRC["j_ammo_04"]])[:, :3, 3]
    a2_in_gun = (inv_body @ b_t[:, IDSRC["j_ammo_02"]])[:, :3, 3]
    wl_in_gun = (inv_body @ b_t[:, IDSRC["j_wrist_le"]])[:, :3, 3]

    for f in range(T):
        if inspect_shell:
            # Show brass-check shell smoothly during inspect f=180..360 when bolt pulls open!
            if 175 <= f <= 365:
                p_g = a2_in_gun[f].copy()
                if np.linalg.norm(p_g) < 40.0:
                    out[f] = bl_pose_to_vm_local(body[f], p_g - np.array([0.0, 2.5, 0.0]), np.array([0.0, 1.0, 0.0]), 0.96)
                    continue
            out[f] = bl_pose_to_vm_local(body[f], np.array([0.0, -45.0, -90.0]), np.array([0.0, 1.0, 0.0]), 0.01)
            continue

        if reload_mode == "empty" and f < 72:
            # === JOHN WICK MATCHSAVERZ CHAMBER-FIRST FLICK (f=0..71) ===
            # f=0..23: parked at exact MatchSaverZ cradle `[+2.834, +2.680, +0.830]` (hidden by C++ until f=24!)
            # f=24..34: fingers lift/roll shell off MatchSaverZ & sweep back toward open ejection port
            # f=34..44: crisp flick straight through `WPN_SOCKET_Eject` `[+1.491, -10.437, +0.213]` into chamber!
            # f=44..48: seats forward into chamber & parks completely off-camera before bolt slams closed at f=62..66!
            if f <= 24:
                out[f] = bl_pose_to_vm_local(body[f], MATCHSAVERZ_ORIGIN_BL, np.array([0.0, 1.0, 0.0]), 1.0)
            elif f <= 48:
                p0 = MATCHSAVERZ_ORIGIN_BL
                p1 = np.array([+5.20, -2.50, +3.40])          # finger arc clearing MatchSaverZ lip
                p2 = np.array([+3.60, -10.20, +1.50])         # lining up outside open ejection port
                p3 = np.array([+0.25, -8.80, +0.30])          # dropped cleanly into open chamber!
                u = float(q5((f - 24.0) / 20.0)) if f <= 44 else 1.0
                om = 1.0 - u
                pos = (om**3) * p0 + 3 * (om**2) * u * p1 + 3 * om * (u**2) * p2 + (u**3) * p3
                # Tilt nose slightly inward (-X) while entering ejection port, then level straight forward (+Y) inside chamber!
                in_tilt = -0.35 * math.sin(math.pi * u)
                nose = unit1(np.array([in_tilt, 1.0, -0.15 * math.sin(math.pi * u)]))
                scl = 1.0 - 0.16 * float(smoothstep(41.0, 46.0, f))
                if f > 46:
                    pos = np.array([0.0, -45.0, -90.0]); scl = 0.01
                out[f] = bl_pose_to_vm_local(body[f], pos, nose, scl)
            else:
                out[f] = bl_pose_to_vm_local(body[f], np.array([0.0, -45.0, -90.0]), np.array([0.0, 1.0, 0.0]), 0.01)
            continue

        # === BOTTOM-TUBE VIOLIN FEED (reload tac f=0..270, reload_empty f=72..308) ===
        tail_f = 270 if reload_mode == "tac" else 308
        if f >= tail_f:
            out[f] = bl_pose_to_vm_local(body[f], np.array([0.0, -45.0, -90.0]), np.array([0.0, 1.0, 0.0]), 0.01)
            continue

        p_raw = a4_in_gun[f].copy()
        # Filter Source MDL off-screen reset teleports (where j_ammo_04 jumps 100+ meters away!)
        if np.linalg.norm(p_raw) > 45.0 or p_raw[1] < -28.0 or p_raw[2] < -26.0:
            out[f] = bl_pose_to_vm_local(body[f], np.array([0.0, -45.0, -90.0]), np.array([0.0, 1.0, 0.0]), 0.01)
            continue

        # Guide shell smoothly into Super90's exact bottom loading port (X=0, Y=-7.88 -> -1.5, Z=-2.56 -> -1.8)
        p = p_raw.copy()
        # Shift so shell midpoint aligns with Expedite 12 j_ammo_04 (whose origin is shell center!)
        p[1] -= 2.4
        # Smoothly center X=0 and align Z into bottom loading port as shell approaches Y > -12 cm
        wx = float(smoothstep(-14.5, -7.5, p[1]))
        wz = float(smoothstep(-12.0, -5.5, p[1]))
        p[0] = p[0] * (1.0 - wx)
        p[2] = p[2] * (1.0 - wz) + (-2.10) * wz
        # Nose tilts slightly up (+Z) entering the loading gate, then levels straight forward (+Y) inside tube!
        nose = unit1(np.array([0.0, 1.0, 0.24 * (1.0 - float(smoothstep(-9.5, -4.5, p[1])))]))
        # Shrink smoothly once seated deep inside tube (Y > -3.5 cm) so shell never pokes out sides
        scl = 1.0 - 0.18 * float(smoothstep(-5.5, -2.5, p[1]))
        if p[1] > -1.2:
            p = np.array([0.0, -45.0, -90.0]); scl = 0.01
        out[f] = bl_pose_to_vm_local(body[f], p, nose, scl)
    return out


# ---------------------------------------------------------------------------
# Plan B Single-Hand High Tactical Sprint (Unified M4A1/M870 Left-Arm C2 Swing)
# ---------------------------------------------------------------------------
def build_plan_b_super_sprint(L_idle0, L_ss_in, L_ss_lp, L_ss_out):
    """Overwrite left arm of MW22 Expedite 12 high-port super_sprint_{in,loop,out} with our exact
    M4A1/M870 Plan B single-hand C2 cubic Bezier release + 4-stride athletic diagonal counter-swing!"""
    G_id0 = fk_ue(L_idle0[None])[0]
    G_in = fk_ue(L_ss_in); G_lp = fk_ue(L_ss_lp); G_out = fk_ue(L_ss_out)

    BC, BU, BU1, BU2 = UE_IDX["clavicle_l"], UE_IDX["upperarm_l"], UE_IDX["upperarm_twist_01_l"], UE_IDX["upperarm_twist_02_l"]
    BL, BL2, BL1, BH = UE_IDX["lowerarm_l"], UE_IDX["lowerarm_twist_02_l"], UE_IDX["lowerarm_twist_01_l"], UE_IDX["hand_l"]
    BA = UE_IDX["WPN_root"]
    L_UA = float(np.linalg.norm(P_REF[BL] - P_REF[BU]))
    L_LA = float(np.linalg.norm(P_REF[BH] - P_REF[BL]))

    # Hand basis directly from Manny RefSkeleton
    hl_fwd_loc = unit1(R_REF[BH].T @ (P_REF[UE_IDX["middle_01_l"]] - P_REF[BH]))
    hl_rad_raw = R_REF[BH].T @ (P_REF[UE_IDX["index_01_l"]] - P_REF[UE_IDX["pinky_01_l"]])
    hl_rad_loc = unit1(hl_rad_raw - hl_fwd_loc * float(np.dot(hl_rad_raw, hl_fwd_loc)))
    hl_dors_loc = unit1(np.cross(hl_fwd_loc, hl_rad_loc))
    B_HAND_LOC = np.column_stack([hl_fwd_loc, hl_dors_loc, hl_rad_loc])

    def hand_rot_manny(hand_fwd_ue, thumb_up_ue):
        fx = unit1(hand_fwd_ue)
        tz = unit1(thumb_up_ue - fx * float(np.dot(thumb_up_ue, fx)))
        dy = unit1(np.cross(fx, tz))
        tz = unit1(np.cross(dy, fx))
        return np.column_stack([fx, dy, tz]) @ B_HAND_LOC.T

    # Build relaxed runner's fist on 19 Manny left fingers
    palm_in_ue = -(R_REF[BH] @ hl_dors_loc)
    rad_ue = R_REF[BH] @ hl_rad_loc
    bind_loc = {fn: unit_R(L_REF[UE_IDX[fn]]) for fn in LEFT_FINGERS}
    idle_loc = {fn: unit_R(L_idle0[UE_IDX[fn]]) for fn in LEFT_FINGERS}
    fist_loc = {fn: bind_loc[fn].copy() for fn in LEFT_FINGERS}
    curl_deg = {"index": (52, 68, 40), "middle": (58, 74, 44), "ring": (64, 80, 48), "pinky": (68, 84, 52)}
    splay_deg = {"index": -3.0, "middle": -0.8, "ring": 1.5, "pinky": 4.0}
    for dig, (d1, d2, d3) in curl_deg.items():
        for seg, deg in (("01", d1), ("02", d2), ("03", d3)):
            fn = f"{dig}_{seg}_l"; bi = UE_IDX[fn]
            nxt = f"{dig}_{int(seg)+1:02d}_l"
            bdir = unit1(P_REF[UE_IDX[nxt]] - P_REF[bi]) if nxt in UE_IDX else unit1(P_REF[bi] - P_REF[UE_PARS[bi]])
            ax_f = R_REF[bi].T @ unit1(np.cross(bdir, palm_in_ue))
            Rc = Rotation.from_rotvec(ax_f * math.radians(deg)).as_matrix()
            if seg == "01":
                Rs = Rotation.from_rotvec((R_REF[bi].T @ palm_in_ue) * math.radians(splay_deg[dig])).as_matrix()
                fist_loc[fn] = bind_loc[fn] @ Rc @ Rs
            else:
                fist_loc[fn] = bind_loc[fn] @ Rc
    for seg, wi, ed in (("01", 0.55, 8.0), ("02", 0.65, 22.0), ("03", 0.65, 18.0)):
        fn = f"thumb_{seg}_l"; bi = UE_IDX[fn]
        nxt = f"thumb_{int(seg)+1:02d}_l"
        bdir = unit1(P_REF[UE_IDX[nxt]] - P_REF[bi]) if nxt in UE_IDX else unit1(P_REF[bi] - P_REF[UE_PARS[bi]])
        ax_f = R_REF[bi].T @ unit1(np.cross(bdir, -rad_ue * 0.55 + palm_in_ue * 0.83))
        fist_loc[fn] = slerp_R(bind_loc[fn], idle_loc[fn], wi) @ Rotation.from_rotvec(ax_f * math.radians(ed)).as_matrix()
    open_loc = {fn: slerp_R(bind_loc[fn], idle_loc[fn], 0.35) for fn in LEFT_FINGERS}

    # Fit 4-stride phase from MW22 super_sprint_loop gun X sway!
    T_lp = len(L_ss_lp)
    t_lp = np.arange(T_lp, dtype="d") / 60.0
    dur_lp = float(t_lp[-1])
    bx = G_lp[:, BA, 0, 3]
    om = 2.0 * math.pi * 4.0 / dur_lp
    c4 = float(np.mean((bx - bx.mean()) * np.cos(om * t_lp)) * 2.0)
    s4 = float(np.mean((bx - bx.mean()) * np.sin(om * t_lp)) * 2.0)
    phi0 = math.atan2(-s4, c4)

    phase = om * t_lp + phi0
    u_full = t_lp / max(dur_lp, 1e-6)
    s = np.clip(np.cos(phase) + 0.07 * np.cos(2.0 * phase - 0.30) - 0.02, -1.04, 1.04)
    s_norm = np.clip((s + 1.0) * 0.5, 0.0, 1.0)
    ds = -np.sin(phase)
    s_lead = np.cos(phase + 0.34); s_lead_norm = np.clip((s_lead + 1.0) * 0.5, 0.0, 1.0)
    s_lag = np.cos(phase - 0.38); s_lag_norm = np.clip((s_lag + 1.0) * 0.5, 0.0, 1.0); ds_lag = -np.sin(phase - 0.38)
    var_x = 0.75 * np.sin(2.0 * math.pi * u_full) + 0.40 * np.cos(4.0 * math.pi * u_full - 0.4)
    var_z = 0.65 * np.sin(2.0 * math.pi * u_full + 0.7)
    bounce = np.cos(2.0 * phase - 0.25)

    cl_lp = np.stack([-5.8 + 0.85 * s_lead, +1.0 - 1.35 * s_lead, -19.2 + 0.55 * s_lead - 0.50 * bounce], axis=-1)
    ua_lp = np.stack([-19.4 + 1.55 * s_lead, -2.8 - 3.00 * s_lead, -20.4 + 1.15 * s_lead - 0.80 * bounce], axis=-1)
    loop_x = -2.8 * np.maximum(0.0, -ds) + 1.4 * np.maximum(0.0, ds)
    loop_z = -3.4 * np.maximum(0.0, -ds) + 1.6 * np.maximum(0.0, ds)
    hl_lp = np.stack([
        -29.5 + 16.5 * s_norm + loop_x + var_x,
        -23.0 - 11.8 * s_norm - 1.4 * bounce,
        -40.2 + 25.5 * s_norm + loop_z + var_z - 0.9 * bounce,
    ], axis=-1)
    el_lp = np.stack([
        -33.5 + 3.6 * s_lead_norm - 1.6 * np.maximum(0.0, -ds),
        +3.2 - 18.0 * s_lead_norm,
        -44.0 + 9.4 * s_lead_norm - 1.6 * bounce,
    ], axis=-1)

    hR_lp = np.zeros((T_lp, 3, 3), dtype="d")
    f_lp = []
    for i in range(T_lp):
        # Quick 2-bone elbow direction for natural wrist lag
        ax = unit1(hl_lp[i] - ua_lp[i])
        reach = min(L_UA + L_LA - 1e-3, max(abs(L_UA - L_LA) + 1e-3, float(np.linalg.norm(hl_lp[i] - ua_lp[i]))))
        along = (L_UA * L_UA - L_LA * L_LA + reach * reach) / (2.0 * reach)
        sv = unit1((el_lp[i] - ua_lp[i]) - ax * float(np.dot(el_lp[i] - ua_lp[i], ax)))
        e_p = ua_lp[i] + ax * along + sv * math.sqrt(max(L_UA * L_UA - along * along, 0.0))
        f_dir = unit1((ua_lp[i] + ax * reach) - e_p)
        hand_fwd = f_dir + np.array([0.09 + 0.08 * float(s_lag_norm[i]) - 0.05 * float(ds_lag[i]), 0.0, -0.15 * float(ds[i]) + 0.08 * float(s_lag[i])])
        thumb_up = np.array([0.28 + 0.24 * float(s_lag_norm[i]), +0.10 * float(s_lag_norm[i]), 0.95 - 0.12 * float(s_lag_norm[i])])
        hR_lp[i] = hand_rot_manny(hand_fwd, thumb_up)
        f_lp.append({fn: slerp_R(bind_loc[fn], fist_loc[fn], 0.72 + 0.22 * float(s_lag_norm[i])) for fn in LEFT_FINGERS})
    cl_lp[-1] = cl_lp[0]; ua_lp[-1] = ua_lp[0]; hl_lp[-1] = hl_lp[0]; hR_lp[-1] = hR_lp[0]; el_lp[-1] = el_lp[0]; f_lp[-1] = f_lp[0]

    # Idle grip pose in WPN_root local frame
    r0_p, r0_R = G_id0[BA, :3, 3], unit_R(G_id0[BA])
    hl_in_r_p = r0_R.T @ (G_id0[BH, :3, 3] - r0_p)
    hl_in_r_R = r0_R.T @ unit_R(G_id0[BH])
    el_in_r_p = r0_R.T @ (G_id0[BL, :3, 3] - r0_p)
    cl_idle_p = G_id0[BC, :3, 3].copy(); ua_idle_p = G_id0[BU, :3, 3].copy()

    out_clips = {}; out_stats = {}
    for cname, L_src, G_src, mode in [
        ("super_sprint_loop", L_ss_lp, G_lp, "loop"),
        ("super_sprint_in",   L_ss_in, G_in, "in"),
        ("super_sprint_out",  L_ss_out, G_out, "out"),
    ]:
        T = len(L_src); t_arr = np.arange(T, dtype="d") / 60.0
        L_new = L_src.copy()
        max_wd = max_fo = max_up = 0.0; min_d = 999.0; max_d = 0.0; rim_vis = 0
        for i in range(T):
            if mode == "loop":
                cp, up, hp, hR, ep, fl = cl_lp[i], ua_lp[i], hl_lp[i], hR_lp[i], el_lp[i], f_lp[i]
            else:
                u_raw = t_arr[i] / max(float(t_arr[-1]), 1e-6)
                u = (1.0 - float(q5(min(1.0, u_raw / 0.85)))) if mode == "out" else float(q5(u_raw))
                om_u = 1.0 - u
                cp = cl_idle_p * om_u + cl_lp[0] * u
                up = ua_idle_p * om_u + ua_lp[0] * u
                rp_i, rR_i = G_src[i, BA, :3, 3], unit_R(G_src[i, BA])
                p0 = rp_i + rR_i @ hl_in_r_p; R0 = rR_i @ hl_in_r_R; e0 = rp_i + rR_i @ el_in_r_p
                p1 = p0 + np.array([-10.5, +2.8, -10.5]); p2 = np.array([-24.5, -27.5, -26.0]); p3 = hl_lp[0]
                e1 = e0 + np.array([-4.5, +1.5, -4.5]); e2 = np.array([-30.5, -6.5, -39.5]); e3 = el_lp[0]
                hp = (om_u**3) * p0 + 3 * (om_u**2) * u * p1 + 3 * om_u * (u**2) * p2 + (u**3) * p3
                hR = slerp_R(R0, hR_lp[0], u)
                ep = (om_u**3) * e0 + 3 * (om_u**2) * u * e1 + 3 * om_u * (u**2) * e2 + (u**3) * e3
                if u <= 0.45:
                    fl = {fn: slerp_R(idle_loc[fn], open_loc[fn], float(q5(u / 0.45))) for fn in LEFT_FINGERS}
                else:
                    fl = {fn: slerp_R(open_loc[fn], f_lp[0][fn], float(q5((u - 0.45) / 0.55))) for fn in LEFT_FINGERS}

            wd, fo, ur, u_eff, _, h_eff = SOLVE_L(L_new[i], G_src[i], cp, up, hp, hR, ep)
            for fn in LEFT_FINGERS:
                bi = UE_IDX[fn]
                L_new[i, bi, :3, 3] = L_REF[bi, :3, 3]
                L_new[i, bi, :3, :3] = fl[fn] * np.linalg.norm(L_REF[bi, :3, :3], axis=0)[None, :]
            max_wd = max(max_wd, wd); max_fo = max(max_fo, fo); max_up = max(max_up, ur)
            rp_i, rR_i = G_src[i, BA, :3, 3], unit_R(G_src[i, BA])
            dg = float(np.linalg.norm(rR_i.T @ (h_eff - rp_i) - hl_in_r_p))
            min_d = min(min_d, dg); max_d = max(max_d, dg)
            fwd = -u_eff[1]
            if fwd > 0.5 and abs(u_eff[0]) < TAN_H * fwd + 10.0 and (u_eff[2] + 8.0 + TAN_V * fwd) > 0.0:
                rim_vis += 1

        if mode == "in":
            L_new[0] = L_idle0.copy()
        elif mode == "out":
            L_new[-1] = L_idle0.copy()
        out_clips[cname] = L_new
        out_stats[cname] = dict(keys=T, dur=round((T - 1) / 60.0, 4), wdev=round(max_wd, 1),
                                l_fore=round(max_fo, 1), l_up=round(max_up, 1),
                                dist_cm=[round(min_d, 1), round(max_d, 1)], rimVis=rim_vis)
    return out_clips, out_stats, phi0


# ---------------------------------------------------------------------------
# Standalone Bolt-Release Slap (`bolt_cycle` 37k = 0.600s)
# ---------------------------------------------------------------------------
def build_bolt_cycle(L_idle0, L_emp):
    """Author crisp 0.600s (37 keys) standalone empty-chamber bolt-release slap using
    MW22 Expedite 12's authentic mocap bolt-slap frames (`L_emp[54..68]`):
    WPN_bolt starts locked OPEN (+10.77 cm), gun cants cleanly showing the right flank & open chrome bolt,
    authentic MW22 hand slaps WPN_BoltCatch @ f=18 slamming WPN_bolt closed @ f=20, then snaps back to idle[0]!"""
    T = 37
    t = np.arange(T, dtype="d") / 60.0
    G0 = fk_ue(L_idle0[None])[0]
    G_emp = fk_ue(L_emp[50:72])  # authentic MW22 bolt-slap mocap window (idx 10 = f=60 slap, idx 16 = f=66 closed!)
    L_out = np.broadcast_to(L_idle0[None], (T, len(UE_NAMES), 4, 4)).copy()

    i_rt = UE_IDX["WPN_root"]; i_bt = UE_IDX["WPN_bolt"]; i_bc = UE_IDX["WPN_BoltCatch"]
    i_hr = UE_IDX["hand_r"]; i_hl = UE_IDX["hand_l"]
    i_cr, i_ur, i_lr = UE_IDX["clavicle_r"], UE_IDX["upperarm_r"], UE_IDX["lowerarm_r"]
    i_cl, i_ul, i_ll = UE_IDX["clavicle_l"], UE_IDX["upperarm_l"], UE_IDX["lowerarm_l"]

    R_rt0 = unit_R(G0[i_rt]); p_rt0 = G0[i_rt, :3, 3]
    hr_in_rt_p = R_rt0.T @ (G0[i_hr, :3, 3] - p_rt0)
    hr_in_rt_R = R_rt0.T @ unit_R(G0[i_hr])
    hl_in_rt_p = R_rt0.T @ (G0[i_hl, :3, 3] - p_rt0)
    hl_in_rt_R = R_rt0.T @ unit_R(G0[i_hl])
    idle_f_l = {fn: unit_R(L_idle0[UE_IDX[fn]]) for fn in LEFT_FINGERS}
    slap = cod_hit(t, 17.5 / 60.0, 0.025, 0.140, hold=0.017)

    cam_qs = np.zeros((T, 4), dtype="d"); cam_qs[:, 3] = 1.0
    for i in range(T):
        G_i = G0.copy()
        if i <= 14:
            u = float(q5(i / 14.0))
            G_m = G_emp[6]  # L_emp[56] pre-slap cant
            L_m = L_emp[56]
            p_rt = p_rt0 * (1.0 - u) + G_m[i_rt, :3, 3] * u
            R_rt = slerp_R(R_rt0, unit_R(G_m[i_rt]), u)
            hl_p = (p_rt + R_rt @ hl_in_rt_p) * (1.0 - u) + G_m[i_hl, :3, 3] * u + np.array([+1.5, -1.0, +2.0]) * math.sin(math.pi * u)
            hl_R = slerp_R(R_rt @ hl_in_rt_R, unit_R(G_m[i_hl]), u)
            cl_p = G0[i_cl, :3, 3] * (1.0 - u) + G_m[i_cl, :3, 3] * u
            ua_p = G0[i_ul, :3, 3] * (1.0 - u) + G_m[i_ul, :3, 3] * u
            el_p = G0[i_ll, :3, 3] * (1.0 - u) + G_m[i_ll, :3, 3] * u
            f_map = {fn: slerp_R(idle_f_l[fn], unit_R(L_m[UE_IDX[fn]]), u) for fn in LEFT_FINGERS}
        elif i <= 24:
            # Exact MW22 mocap bolt-catch slap window (L_emp[56..66])!
            k = 6 + (i - 14)  # 6..16 -> L_emp[56..66]
            G_m = G_emp[k]; L_m = L_emp[50 + k]
            p_rt = G_m[i_rt, :3, 3].copy(); R_rt = unit_R(G_m[i_rt])
            hl_p = G_m[i_hl, :3, 3].copy(); hl_R = unit_R(G_m[i_hl])
            cl_p = G_m[i_cl, :3, 3].copy(); ua_p = G_m[i_ul, :3, 3].copy(); el_p = G_m[i_ll, :3, 3].copy()
            f_map = {fn: unit_R(L_m[UE_IDX[fn]]) for fn in LEFT_FINGERS}
        else:
            u = float(q5((i - 24.0) / 12.0))
            G_m = G_emp[16]; L_m = L_emp[66]
            p_rt = G_m[i_rt, :3, 3] * (1.0 - u) + p_rt0 * u
            R_rt = slerp_R(unit_R(G_m[i_rt]), R_rt0, u)
            hl_p = G_m[i_hl, :3, 3] * (1.0 - u) + (p_rt + R_rt @ hl_in_rt_p) * u + np.array([-2.0, -1.0, +1.5]) * math.sin(math.pi * u)
            hl_R = slerp_R(unit_R(G_m[i_hl]), R_rt @ hl_in_rt_R, u)
            cl_p = G_m[i_cl, :3, 3] * (1.0 - u) + G0[i_cl, :3, 3] * u
            ua_p = G_m[i_ul, :3, 3] * (1.0 - u) + G0[i_ul, :3, 3] * u
            el_p = G_m[i_ll, :3, 3] * (1.0 - u) + G0[i_ll, :3, 3] * u
            f_map = {fn: slerp_R(unit_R(L_m[UE_IDX[fn]]), idle_f_l[fn], u) for fn in LEFT_FINGERS}

        G_i[i_rt, :3, 3] = p_rt; G_i[i_rt, :3, :3] = R_rt * 100.0
        L_out[i, i_rt] = np.linalg.inv(G_i[UE_PARS[i_rt]]) @ G_i[i_rt]
        SOLVE_R(L_out[i], G_i, G0[i_cr, :3, 3], G0[i_ur, :3, 3], p_rt + R_rt @ hr_in_rt_p, R_rt @ hr_in_rt_R, G0[i_lr, :3, 3])
        SOLVE_L(L_out[i], G_i, cl_p, ua_p, hl_p, hl_R, el_p)
        for fn in LEFT_FINGERS:
            bi = UE_IDX[fn]
            L_out[i, bi, :3, 3] = L_REF[bi, :3, 3]
            L_out[i, bi, :3, :3] = f_map[fn] * np.linalg.norm(L_REF[bi, :3, :3], axis=0)[None, :]

        bolt_open = 1.0 - float(smoothstep(17.5, 20.0, i))
        L_out[i, i_bt] = L_REF[i_bt].copy()
        L_out[i, i_bt, 2, 3] = L_REF[i_bt, 2, 3] + (BOLT_MAX_REAR_CM * bolt_open) * 0.01
        dep = float(smoothstep(16.5, 18.0, i)) * (1.0 - float(smoothstep(19.0, 22.0, i)))
        L_out[i, i_bc] = L_REF[i_bc].copy()
        L_out[i, i_bc, 0, 3] = L_REF[i_bc, 0, 3] - 0.0045 * dep

        q_c = Rotation.from_euler("YXZ", [0.65 * slap[i], -0.45 * slap[i], 0.35 * slap[i]], degrees=True).as_quat()
        cam_qs[i] = -q_c if q_c[3] < 0 else q_c

    L_out[0] = L_idle0.copy()
    L_out[0, i_bt, 2, 3] = L_REF[i_bt, 2, 3] + BOLT_MAX_REAR_CM * 0.01
    L_out[-1] = L_idle0.copy()
    return L_out, cam_qs, dict(keys=T, dur=round((T - 1) / 60.0, 4), rimVis=0)


# ---------------------------------------------------------------------------
# COD R6 Hero 4K PBR Speedloader (`loader_normal` 109k, `loader_empty` 127k)
# ---------------------------------------------------------------------------
def build_super90_speedloader(L_idle0, is_empty: bool, L_emp=None):
    """Transfer approved M870 COD R6 kinetic speedloader (`A_M870_MW19_loader_normal.npz`) onto
    Super90's exact idle[0] + `SM_Super90_LoaderGuide_Hero` (`GUIDE_DELTA_UE = [0, -0.50, -1.44]`),
    preserving exact 0.000 cm coaxial rail lock & exact `f=74` (1.2333s) physical drop handover.
    - `loader_normal` (109k = 1.800s): COD palm slap-catch back onto forend -> idle[0].
    - `loader_empty`  (127k = 2.100s): `WPN_bolt` starts LOCKED OPEN (+10.77 cm); after `f=74` drop,
      rolls cleanly into authentic MW22 Expedite 12 mocap bolt-release slap (`L_emp[56..68]` @ f=92..104,
      right flank + open chrome bolt + golden WPN_BoltCatch slap dead-center in 1P view!), NO pump!"""
    m8_probe = json.loads(M870_PROBE_PATH.read_text(encoding="utf8"))
    m8_names = m8_probe["all_bones"]; m8_idx = {n: i for i, n in enumerate(m8_names)}
    m8_pars = [m8_idx[m8_probe["bones"][n]["parent"]] if m8_probe["bones"][n]["parent"] in m8_idx else -1 for n in m8_names]

    z = np.load(M870_PLANB_DIR / "A_M870_MW19_loader_normal.npz")
    T_m8, N_m8 = z["pos"].shape[:2]
    L_m8 = np.zeros((T_m8, N_m8, 4, 4), dtype="d"); L_m8[:, :, 3, 3] = 1.0; L_m8[:, :, :3, 3] = z["pos"]
    for t in range(T_m8):
        L_m8[t, :, :3, :3] = Rotation.from_quat(z["rot"][t]).as_matrix() * z["scl"][t, :, None, :]
    G_m8 = np.zeros_like(L_m8)
    for bi in range(N_m8):
        p = m8_pars[bi]
        G_m8[:, bi] = L_m8[:, bi] if p < 0 else np.einsum("tij,tjk->tik", G_m8[:, p], L_m8[:, bi])

    # Authentic MW22 mocap bolt-release slap window from reload_empty (f=56..68, peak slap @ 60, bolt closed @ 66)!
    G_emp_slap = fk_ue(L_emp[50:72]) if (is_empty and L_emp is not None) else None

    i_rt = UE_IDX["WPN_root"]; i_bt = UE_IDX["WPN_bolt"]; i_bc = UE_IDX["WPN_BoltCatch"]
    i_sh = UE_IDX["WPN_Shell"]; i_mg = UE_IDX["WPN_SOCKET_Magazine"]
    i_hr = UE_IDX["hand_r"]; i_hl = UE_IDX["hand_l"]
    i_cr, i_ur, i_lr = UE_IDX["clavicle_r"], UE_IDX["upperarm_r"], UE_IDX["lowerarm_r"]
    i_cl, i_ul, i_ll = UE_IDX["clavicle_l"], UE_IDX["upperarm_l"], UE_IDX["lowerarm_l"]

    G_s90_0 = fk_ue(L_idle0[None])[0]
    R_s90_0 = unit_R(G_s90_0[i_rt]); p_s90_0 = G_s90_0[i_rt, :3, 3]
    R_m8_0 = unit_R(G_m8[0, m8_idx["WPN_root"]]); p_m8_0 = G_m8[0, m8_idx["WPN_root"], :3, 3]

    R_wpn_bind = R_REF[i_rt]
    guide_delta_in_wpn = R_wpn_bind.T @ GUIDE_DELTA_UE

    hr_in_rt_p = R_s90_0.T @ (G_s90_0[i_hr, :3, 3] - p_s90_0)
    hr_in_rt_R = R_s90_0.T @ unit_R(G_s90_0[i_hr])
    hl_in_rt_p = R_s90_0.T @ (G_s90_0[i_hl, :3, 3] - p_s90_0)
    hl_in_rt_R = R_s90_0.T @ unit_R(G_s90_0[i_hl])

    T = 127 if is_empty else 109
    t_arr = np.arange(T, dtype="d") / 60.0
    L_out = np.broadcast_to(L_idle0[None], (T, len(UE_NAMES), 4, 4)).copy()
    inv_G_vm = np.linalg.inv(G_REF[UE_IDX["VM_Root"]])

    idle_f_l = {fn: unit_R(L_idle0[UE_IDX[fn]]) for fn in LEFT_FINGERS}

    # Precompute f=76 release snapshot for exact C2 continuity into MW22 mocap bolt slap!
    R_m76 = unit_R(G_m8[76, m8_idx["WPN_root"]]); p_m76 = G_m8[76, m8_idx["WPN_root"], :3, 3]
    R_rt76 = (R_m76 @ R_m8_0.T) @ R_s90_0; p_rt76 = p_s90_0 + (p_m76 - p_m8_0)
    p_76_h = p_rt76 + R_rt76 @ (R_m76.T @ (G_m8[76, m8_idx["hand_l"], :3, 3] - p_m76) + guide_delta_in_wpn * 0.74)
    R_76_h = R_rt76 @ (R_m76.T @ unit_R(G_m8[76, m8_idx["hand_l"]]))

    T_DOCK = 43.0 / 60.0; T_DRIVE = 48.0 / 60.0; T_RAM = 63.0 / 60.0; T_DROP = 74.0 / 60.0
    cam_qs = np.zeros((T, 4), dtype="d"); cam_qs[:, 3] = 1.0

    for i in range(T):
        G_i = G_s90_0.copy()
        if (not is_empty) or i <= 76:
            m_k = min(i, T_m8 - 1)
            R_m = unit_R(G_m8[m_k, m8_idx["WPN_root"]]); p_m = G_m8[m_k, m8_idx["WPN_root"], :3, 3]
            R_rt = (R_m @ R_m8_0.T) @ R_s90_0; p_rt = p_s90_0 + (p_m - p_m8_0)
        else:
            # === loader_empty f=77..126: Authentic MW22 Mocap Bolt-Catch Slap Center-Stage! ===
            if i <= 92:
                # f=76 -> f=92: roll smoothly into MW22 bolt-slap cant (L_emp[56], right flank & open bolt visible!)
                u = float(q5((i - 76.0) / 16.0))
                G_m = G_emp_slap[6]
                R_rt = slerp_R(R_rt76, unit_R(G_m[i_rt]), u)
                p_rt = p_rt76 * (1.0 - u) + G_m[i_rt, :3, 3] * u
            elif i <= 104:
                # f=92..104: exact MW22 mocap bolt slap (L_emp[56..68]: contact @ f=96 -> bolt slam @ f=98..102!)
                k = 6 + (i - 92)  # 6..18 -> L_emp[56..68]
                G_m = G_emp_slap[k]
                R_rt = unit_R(G_m[i_rt]); p_rt = G_m[i_rt, :3, 3].copy()
            else:
                # f=104..126: crisp shoulder return to idle[0]
                u = float(q5((i - 104.0) / 22.0))
                G_m = G_emp_slap[18]
                R_rt = slerp_R(unit_R(G_m[i_rt]), R_s90_0, u)
                p_rt = G_m[i_rt, :3, 3] * (1.0 - u) + p_s90_0 * u

        G_i[i_rt, :3, 3] = p_rt; G_i[i_rt, :3, :3] = R_rt * 100.0
        L_out[i, i_rt] = np.linalg.inv(G_i[UE_PARS[i_rt]]) @ G_i[i_rt]

        # 2. Right arm rigidly locked to Super90 pistol grip!
        hr_p = p_rt + R_rt @ hr_in_rt_p; hr_R = R_rt @ hr_in_rt_R
        SOLVE_R(L_out[i], G_i, G_s90_0[i_cr, :3, 3], G_s90_0[i_ur, :3, 3], hr_p, hr_R, G_s90_0[i_lr, :3, 3])

        # 3. Speedloader tube (`WPN_Shell`) & plunger (`WPN_SOCKET_Magazine`)
        m_k = min(i, T_m8 - 1)
        R_m_rt = unit_R(G_m8[m_k, m8_idx["WPN_root"]]); p_m_rt = G_m8[m_k, m8_idx["WPN_root"], :3, 3]
        R_m_sh = unit_R(G_m8[m_k, m8_idx["WPN_Shell"]]); p_m_sh = G_m8[m_k, m8_idx["WPN_Shell"], :3, 3]
        R_m_mg = unit_R(G_m8[m_k, m8_idx["WPN_SOCKET_Magazine"]]); p_m_mg = G_m8[m_k, m8_idx["WPN_SOCKET_Magazine"], :3, 3]

        sh_in_rt_p = R_m_rt.T @ (p_m_sh - p_m_rt) + guide_delta_in_wpn
        sh_in_rt_R = R_m_rt.T @ R_m_sh
        mg_in_rt_p = R_m_rt.T @ (p_m_mg - p_m_rt) + guide_delta_in_wpn
        mg_in_rt_R = R_m_rt.T @ R_m_mg

        G_sh = np.eye(4, dtype="d"); G_sh[:3, :3] = (R_rt @ sh_in_rt_R) * 100.0; G_sh[:3, 3] = p_rt + R_rt @ sh_in_rt_p
        G_mg = np.eye(4, dtype="d"); G_mg[:3, :3] = (R_rt @ mg_in_rt_R) * 100.0; G_mg[:3, 3] = p_rt + R_rt @ mg_in_rt_p
        L_out[i, i_sh] = inv_G_vm @ G_sh
        L_out[i, i_mg] = np.linalg.inv(G_i[i_rt]) @ G_mg

        # 4. Left arm + 19 fingers:
        w_guide = float(smoothstep(12.0, 22.0, i)) * (1.0 - float(smoothstep(74.0, 86.0, i)))
        if (not is_empty) or i <= 76:
            hl_m_p = R_m_rt.T @ (G_m8[m_k, m8_idx["hand_l"], :3, 3] - p_m_rt)
            hl_m_R = R_m_rt.T @ unit_R(G_m8[m_k, m8_idx["hand_l"]])
            w_m8_hand = float(smoothstep(0.0, 12.0, i)) * (1.0 - float(smoothstep(94.0, 108.0, i))) if not is_empty else float(smoothstep(0.0, 12.0, i))
            p_m8_live = p_rt + R_rt @ (hl_m_p + guide_delta_in_wpn * w_guide)
            R_m8_live = R_rt @ hl_m_R
            p_fore_live = p_rt + R_rt @ hl_in_rt_p
            R_fore_live = R_rt @ hl_in_rt_R
            hl_p = p_fore_live * (1.0 - w_m8_hand) + p_m8_live * w_m8_hand
            hl_R = slerp_R(R_fore_live, R_m8_live, w_m8_hand)
            cl_p = G_s90_0[i_cl, :3, 3] * (1.0 - w_m8_hand) + G_m8[m_k, m8_idx["clavicle_l"], :3, 3] * w_m8_hand
            ua_p = G_s90_0[i_ul, :3, 3] * (1.0 - w_m8_hand) + G_m8[m_k, m8_idx["upperarm_l"], :3, 3] * w_m8_hand
            el_p = G_s90_0[i_ll, :3, 3] * (1.0 - w_m8_hand) + G_m8[m_k, m8_idx["lowerarm_l"], :3, 3] * w_m8_hand
            SOLVE_L(L_out[i], G_i, cl_p, ua_p, hl_p, hl_R, el_p)
            for fn in LEFT_FINGERS:
                bi = UE_IDX[fn]
                R_f_m8 = unit_R(L_m8[m_k, m8_idx[fn]])
                L_out[i, bi, :3, 3] = L_REF[bi, :3, 3]
                L_out[i, bi, :3, :3] = slerp_R(idle_f_l[fn], R_f_m8, w_m8_hand) * np.linalg.norm(L_REF[bi, :3, :3], axis=0)[None, :]
        else:
            p_fore_live = p_rt + R_rt @ hl_in_rt_p
            R_fore_live = R_rt @ hl_in_rt_R
            if i <= 92:
                u = float(q5((i - 76.0) / 16.0))
                G_m = G_emp_slap[6]; L_m = L_emp[56]
                arc = np.array([+2.5, -2.5, -3.5]) * math.sin(math.pi * u)
                hl_p = p_76_h * (1.0 - u) + G_m[i_hl, :3, 3] * u + arc
                hl_R = slerp_R(R_76_h, unit_R(G_m[i_hl]), u)
                cl_p = G_m8[76, m8_idx["clavicle_l"], :3, 3] * (1.0 - u) + G_m[i_cl, :3, 3] * u
                ua_p = G_m8[76, m8_idx["upperarm_l"], :3, 3] * (1.0 - u) + G_m[i_ul, :3, 3] * u
                el_p = G_m8[76, m8_idx["lowerarm_l"], :3, 3] * (1.0 - u) + G_m[i_ll, :3, 3] * u
                f_map = {fn: slerp_R(unit_R(L_m8[76, m8_idx[fn]]), unit_R(L_m[UE_IDX[fn]]), u) for fn in LEFT_FINGERS}
            elif i <= 104:
                k = 6 + (i - 92)
                G_m = G_emp_slap[k]; L_m = L_emp[50 + k]
                hl_p = G_m[i_hl, :3, 3].copy(); hl_R = unit_R(G_m[i_hl])
                cl_p = G_m[i_cl, :3, 3].copy(); ua_p = G_m[i_ul, :3, 3].copy(); el_p = G_m[i_ll, :3, 3].copy()
                f_map = {fn: unit_R(L_m[UE_IDX[fn]]) for fn in LEFT_FINGERS}
            else:
                u = float(q5((i - 104.0) / 22.0))
                G_m = G_emp_slap[18]; L_m = L_emp[68]
                arc = np.array([-3.0, -1.0, -2.5]) * math.sin(math.pi * u)
                hl_p = G_m[i_hl, :3, 3] * (1.0 - u) + p_fore_live * u + arc
                hl_R = slerp_R(unit_R(G_m[i_hl]), R_fore_live, u)
                cl_p = G_m[i_cl, :3, 3] * (1.0 - u) + G_s90_0[i_cl, :3, 3] * u
                ua_p = G_m[i_ul, :3, 3] * (1.0 - u) + G_s90_0[i_ul, :3, 3] * u
                el_p = G_m[i_ll, :3, 3] * (1.0 - u) + G_s90_0[i_ll, :3, 3] * u
                f_map = {fn: slerp_R(unit_R(L_m[UE_IDX[fn]]), idle_f_l[fn], u) for fn in LEFT_FINGERS}

            SOLVE_L(L_out[i], G_i, cl_p, ua_p, hl_p, hl_R, el_p)
            for fn in LEFT_FINGERS:
                bi = UE_IDX[fn]
                L_out[i, bi, :3, 3] = L_REF[bi, :3, 3]
                L_out[i, bi, :3, :3] = f_map[fn] * np.linalg.norm(L_REF[bi, :3, :3], axis=0)[None, :]

        # 5. WPN_bolt & WPN_BoltCatch:
        #    loader_empty: bolt starts LOCKED OPEN (+10.77 cm) f=0..96 -> slams closed f=96..98 (NO PUMP!)
        L_out[i, i_bt] = L_REF[i_bt].copy()
        L_out[i, i_bc] = L_REF[i_bc].copy()
        if is_empty:
            bolt_open = 1.0 - float(smoothstep(95.5, 98.0, i))
            L_out[i, i_bt, 2, 3] = L_REF[i_bt, 2, 3] + (BOLT_MAX_REAR_CM * bolt_open) * 0.01
            dep = float(smoothstep(94.5, 96.0, i)) * (1.0 - float(smoothstep(97.5, 101.0, i)))
            L_out[i, i_bc, 0, 3] = L_REF[i_bc, 0, 3] - 0.0045 * dep

        # 6. COD R6 kinetic camera punch
        ti = np.array([i / 60.0])
        c_cant  = float(cod_hit(ti, 0.055, 0.115, 0.210)[0])
        c_dock  = float(cod_hit(ti, T_DOCK - 0.015, 0.025, 0.125, hold=0.033)[0])
        c_clunk = float(cod_hit(ti, T_RAM - 0.008, 0.020, 0.130, hold=0.045)[0])
        c_drop  = float(cod_hit(ti, 70.0 / 60.0, 0.042, 0.115)[0])
        c_end   = float(cod_hit(ti, (95.5 if is_empty else 87.0) / 60.0, 0.028, 0.135, hold=0.017)[0])
        c_roll  = 0.85 * c_cant - 0.70 * c_dock - 1.15 * c_clunk + 0.55 * c_drop + (0.85 if is_empty else -0.65) * c_end
        c_pitch = 0.35 * c_cant + 0.45 * c_dock + 0.90 * c_clunk - 0.40 * c_drop - 0.50 * c_end
        c_yaw   = 0.25 * c_cant - 0.30 * c_dock - 0.45 * c_clunk + 0.35 * c_drop + 0.40 * c_end
        qc = Rotation.from_euler("YXZ", [c_roll, c_pitch, c_yaw], degrees=True).as_quat()
        cam_qs[i] = -qc if qc[3] < 0 else qc

    # Lock exact idle[0] seams (preserving open bolt on loader_empty[0]!)
    L_out[0] = L_idle0.copy()
    if is_empty:
        L_out[0, i_bt, 2, 3] = L_REF[i_bt, 2, 3] + BOLT_MAX_REAR_CM * 0.01
    L_out[-1] = L_idle0.copy()

    # Verify coaxial lock of WPN_SOCKET_Magazine inside WPN_Shell at f=43..66!
    G_chk = fk_ue(L_out)
    M_rel = np.linalg.inv(G_chk[43:67, i_sh]) @ G_chk[43:67, i_mg]
    tip_in_sh = np.einsum("tij,j->ti", M_rel, np.array([0.0, 0.0, -0.10, 1.0])) * 100.0
    max_xz = float(np.max(np.hypot(tip_in_sh[:, 0], tip_in_sh[:, 2])))
    assert max_xz < 0.10, f"Speedloader coaxial error too large: {max_xz:.4f} cm"
    return L_out, cam_qs, dict(keys=T, dur=round((T - 1) / 60.0, 4), coaxial_err_cm=round(max_xz, 4), rimVis=0)


# ---------------------------------------------------------------------------
# John Wick MatchSaverZ Co-Driven Hand / Index-Flick / Shell / BoltCatch Polish
# ---------------------------------------------------------------------------
def refine_matchsaverz_flick(L_emp: np.ndarray, L_idle0: np.ndarray):
    """Co-drive left hand, expressive index/middle flick curl, WPN_Shell, and gold bolt-release paddle
    across reload_empty f=10..76, smoothly blend f=0..8 from idle[0], and run ONE continuous full-clip
    `enforce_manny_arm_twist_ue` across f=0..T-1 so there are ZERO clavicle/upperarm/forearm twist seams!"""
    i_rt = UE_IDX["WPN_root"]; i_sh = UE_IDX["WPN_Shell"]; i_bc = UE_IDX["WPN_BoltCatch"]
    i_cl = UE_IDX["clavicle_l"]; i_ul = UE_IDX["upperarm_l"]; i_ll = UE_IDX["lowerarm_l"]; i_hl = UE_IDX["hand_l"]
    i_u1 = UE_IDX["upperarm_twist_01_l"]; i_u2 = UE_IDX["upperarm_twist_02_l"]
    i_l2 = UE_IDX["lowerarm_twist_02_l"]; i_l1 = UE_IDX["lowerarm_twist_01_l"]
    inv_G_vm = np.linalg.inv(G_REF[UE_IDX["VM_Root"]])
    R_rt_ref = R_REF[i_rt]; R_sh_ref = R_REF[i_sh]
    F3 = F_FLIP[:3, :3]
    L1_l = float(np.linalg.norm(P_REF[i_ll] - P_REF[i_ul]))
    L2_l = float(np.linalg.norm(P_REF[i_hl] - P_REF[i_ll]))

    # Smoothly blend f=0..8 from L_idle0 (preserving open bolt!) into L_emp[8] so f=0->1 NEVER snaps 32 deg!
    G_id0 = fk_ue(L_idle0[None])[0]
    G_full = fk_ue(L_emp)
    for f in range(1, 9):
        u = float(q5(f / 8.0))
        for bi in (i_cl, i_ul, i_ll, i_hl):
            G_full[f, bi, :3, 3] = G_id0[bi, :3, 3] * (1.0 - u) + G_full[f, bi, :3, 3] * u
            R_b = slerp_R(unit_R(G_id0[bi]), unit_R(G_full[f, bi]), u)
            G_full[f, bi, :3, :3] = R_b * np.linalg.norm(G_REF[bi, :3, :3], axis=0)[None, :]
        for fn in LEFT_FINGERS:
            bi = UE_IDX[fn]
            R_f = slerp_R(unit_R(L_idle0[bi]), unit_R(L_emp[f, bi]), u)
            L_emp[f, bi, :3, :3] = R_f * np.linalg.norm(L_REF[bi, :3, :3], axis=0)[None, :]
    G_orig = G_full[:80].copy()
    L_orig_f = {fn: L_emp[:80, UE_IDX[fn]].copy() for fn in LEFT_FINGERS}

    # Exact Manny finger flex axes + thumb safe-tuck axes in each bone's local space
    hl_fwd_loc = unit1(R_REF[i_hl].T @ (P_REF[UE_IDX["middle_01_l"]] - P_REF[i_hl]))
    hl_rad_raw = R_REF[i_hl].T @ (P_REF[UE_IDX["index_01_l"]] - P_REF[UE_IDX["pinky_01_l"]])
    hl_rad_loc = unit1(hl_rad_raw - hl_fwd_loc * float(np.dot(hl_rad_raw, hl_fwd_loc)))
    palm_in_ue = -(R_REF[i_hl] @ unit1(np.cross(hl_fwd_loc, hl_rad_loc)))
    rad_ue = R_REF[i_hl] @ hl_rad_loc

    flex_ax = {}
    for dig in ("index", "middle", "ring", "pinky"):
        for seg in ("01", "02", "03"):
            fn = f"{dig}_{seg}_l"; bi = UE_IDX[fn]
            nxt = f"{dig}_{int(seg)+1:02d}_l"
            bdir = unit1(P_REF[UE_IDX[nxt]] - P_REF[bi]) if nxt in UE_IDX else unit1(P_REF[bi] - P_REF[UE_PARS[bi]])
            flex_ax[fn] = R_REF[bi].T @ unit1(np.cross(bdir, palm_in_ue))

    # Verified thumb tuck axis (sgn=-1 curls thumb cleanly under/outside left flank of receiver: X=-6.2, Z=-5.7, ZERO port clip!)
    thumb_tuck_ax = {}
    thumb_tgt = palm_in_ue * 0.65 - rad_ue * 0.75
    for seg, nxt_fn in (("01", "thumb_02_l"), ("02", "thumb_03_l"), ("03", None)):
        fn = f"thumb_{seg}_l"; bi = UE_IDX[fn]
        bdir = unit1(P_REF[UE_IDX[nxt_fn]] - P_REF[bi]) if nxt_fn else unit1(P_REF[bi] - P_REF[UE_PARS[bi]])
        thumb_tuck_ax[fn] = R_REF[bi].T @ unit1(np.cross(bdir, thumb_tgt))

    # Exact measured Super90 mesh landmarks in gun_bl (+X right, +Y fwd, +Z up):
    # - 12gauge_mounted (MatchSaverZ): X=+2.78, Y=+2.58 (brass) .. +8.27 (nose), Z=+0.92
    # - Open black ejection port window: Y=-7.8 .. +1.5 (well in front of open charging handle at Y=-11.9..-10.8!)
    # - Shiny gold TTI bolt-release paddle (`S90_AccentMetal`): min=[1.74,-1.46,-2.23], max=[2.04,1.27,-0.67], ctr=[1.89,-0.10,-1.45]!
    S90_GOLD_BUTTON_BL = np.array([1.89, -0.10, -1.45], dtype="d")

    def gun_frame(f):
        R_rt = unit_R(G_orig[f, i_rt])
        R_gun_bl = F3 @ (R_rt @ R_rt_ref.T) @ F3
        p_rt_bl = F3 @ G_orig[f, i_rt, :3, 3]
        return R_gun_bl, p_rt_bl

    def gun_to_ue_p(R_gun_bl, p_rt_bl, p_g):
        return F3 @ (p_rt_bl + R_gun_bl @ p_g)

    def gun_R_to_hl_ue(R_gun_bl, R_hl_in_gun):
        return F3 @ (R_gun_bl @ R_hl_in_gun) @ F3

    def hl_ue_to_gun_R(R_gun_bl, R_hl_ue):
        return R_gun_bl.T @ (F3 @ R_hl_ue @ F3)

    def shell_local_from_gun(R_gun_bl, p_rt_bl, p_g, nose_g, scl=1.0):
        ez = unit1(nose_g)
        ref_x = np.array([1.0, 0.0, 0.0]) if abs(ez[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        ey = unit1(np.cross(ez, ref_x))
        ex = np.cross(ey, ez)
        R_tgt_gun = np.column_stack([ex, ey, ez])
        R_w_bl = R_gun_bl @ R_tgt_gun
        R_d_ue = F3 @ R_w_bl @ F3
        G_sh = np.eye(4, dtype="d")
        G_sh[:3, :3] = (R_d_ue @ R_sh_ref) * (100.0 * scl)
        G_sh[:3, 3] = F3 @ (p_rt_bl + R_gun_bl @ p_g)
        return inv_G_vm @ G_sh

    # Reference MW22 hand-in-gun orientations at f=38 (curled beside right flank) and f=60 (flat bolt slap)
    R_g38, _ = gun_frame(38); R_hl_gun_38 = hl_ue_to_gun_R(R_g38, unit_R(G_orig[38, i_hl]))
    R_g60, _ = gun_frame(60); R_hl_gun_60 = hl_ue_to_gun_R(R_g60, unit_R(G_orig[60, i_hl]))
    f36_loc = {fn: unit_R(L_orig_f[fn][36]) for fn in LEFT_FINGERS}
    f60_loc = {fn: unit_R(L_orig_f[fn][60]) for fn in LEFT_FINGERS}

    for f in range(10, 77):
        R_gun_bl, p_rt_bl = gun_frame(f)

        # 1. Exact synchronized WPN_Shell trajectory straight into Super90's ACTUAL open black ejection port (Y=-7.8..+1.5)!
        #    Stays 5+ cm clear IN FRONT OF the open silver charging handle (Y=-11.9..-10.8)!
        if f <= 26:
            sh_p = MATCHSAVERZ_ORIGIN_BL.copy()
            sh_nose = np.array([0.0, 1.0, 0.0], dtype="d")
            sh_scl = 1.0
        elif f <= 35:
            # Snappy swipe rearward out of MatchSaverZ clip -> poised right beside open black ejection port (Y=-5.70)!
            u = float(q5((f - 26.0) / 9.0))
            om = 1.0 - u
            p0 = MATCHSAVERZ_ORIGIN_BL
            p1 = np.array([+3.45, +0.20, +1.15], dtype="d")
            p2 = np.array([+3.20, -3.90, +1.10], dtype="d")
            p3 = np.array([+2.85, -5.70, +1.05], dtype="d")
            sh_p = (om**3) * p0 + 3 * (om**2) * u * p1 + 3 * om * (u**2) * p2 + (u**3) * p3
            sh_nose = unit1(np.array([-0.34 * u, 1.0, -0.04 * u], dtype="d"))
            sh_scl = 1.0
        elif f <= 43:
            # Crisp John Wick inward finger flick straight through the wide-open black port into the chamber!
            u = float(q5((f - 35.0) / 8.0))
            om = 1.0 - u
            p0 = np.array([+2.85, -5.70, +1.05], dtype="d")
            p1 = np.array([+2.05, -5.95, +1.10], dtype="d")
            p2 = np.array([+0.95, -5.45, +1.05], dtype="d")
            p3 = np.array([+0.20, -4.60, +0.98], dtype="d")
            sh_p = (om**3) * p0 + 3 * (om**2) * u * p1 + 3 * om * (u**2) * p2 + (u**3) * p3
            in_t = -0.34 * (1.0 - 0.88 * u)
            sh_nose = unit1(np.array([in_t, 1.0, -0.04 * (1.0 - u)], dtype="d"))
            sh_scl = 1.0 - 0.06 * float(smoothstep(40.0, 43.0, f))
        elif f <= 47:
            u = float(smoothstep(43.0, 47.0, f))
            sh_p = np.array([+0.20 - 0.10 * u, -4.60 + 1.30 * u, +0.95], dtype="d")
            sh_nose = np.array([0.0, 1.0, 0.0], dtype="d")
            sh_scl = 0.94 - 0.12 * u
        else:
            sh_p = np.array([0.0, -45.0, -90.0], dtype="d")
            sh_nose = np.array([0.0, 1.0, 0.0], dtype="d")
            sh_scl = 0.01

        if f <= 71:
            L_emp[f, i_sh] = shell_local_from_gun(R_gun_bl, p_rt_bl, sh_p, sh_nose, sh_scl)

        # 2. Expressive finger curl + safe tucked thumb (ZERO port clipping!)
        w_active = float(smoothstep(12.0, 22.0, f)) * (1.0 - float(smoothstep(66.0, 75.0, f)))
        w_slap   = float(smoothstep(47.0, 56.0, f))
        w_swipe  = float(smoothstep(25.0, 31.0, f)) * (1.0 - float(smoothstep(45.0, 52.0, f)))
        w_flick  = float(smoothstep(34.0, 42.0, f)) * (1.0 - float(smoothstep(46.0, 54.0, f)))

        curl_add = {
            "index":  (10.0 + 8.0 * w_swipe + 26.0 * w_flick, 14.0 + 10.0 * w_swipe + 30.0 * w_flick, 10.0 + 8.0 * w_swipe + 18.0 * w_flick),
            "middle": ( 8.0 + 7.0 * w_swipe + 20.0 * w_flick, 12.0 +  9.0 * w_swipe + 22.0 * w_flick,  8.0 + 6.0 * w_swipe + 14.0 * w_flick),
            "ring":   (24.0 + 8.0 * w_swipe, 28.0 + 10.0 * w_swipe, 18.0 + 6.0 * w_swipe),
            "pinky":  (28.0 + 8.0 * w_swipe, 32.0 + 10.0 * w_swipe, 20.0 + 6.0 * w_swipe),
        }
        thumb_tuck_deg = {"thumb_01_l": -44.0, "thumb_02_l": -38.0, "thumb_03_l": -32.0}
        L_f_mod = {}
        for fn in LEFT_FINGERS:
            bi = UE_IDX[fn]
            R_orig_f = unit_R(L_orig_f[fn][f])
            R_base_f = slerp_R(f36_loc[fn], f60_loc[fn], w_slap)
            if fn in flex_ax:
                dig, seg = fn.split("_")[0], fn.split("_")[1]
                deg = curl_add[dig][int(seg) - 1] * (1.0 - w_slap)
                R_base_f = R_base_f @ Rotation.from_rotvec(flex_ax[fn] * math.radians(deg)).as_matrix()
            elif fn in thumb_tuck_ax:
                R_base_f = R_base_f @ Rotation.from_rotvec(thumb_tuck_ax[fn] * math.radians(thumb_tuck_deg[fn])).as_matrix()
            R_final = slerp_R(R_orig_f, R_base_f, w_active)
            Mf = L_REF[bi].copy()
            Mf[:3, :3] = R_final * np.linalg.norm(L_REF[bi, :3, :3], axis=0)[None, :]
            L_f_mod[fn] = Mf

        # 3. Hand orientation: clean MW22 right-flank curl (f38) + inward flick roll -> flat gold-button slap (f60)
        R_hl_gun_orig = hl_ue_to_gun_R(R_gun_bl, unit_R(G_orig[f, i_hl]))
        R_flick_roll = Rotation.from_rotvec(np.array([0.0, 1.0, 0.0]) * math.radians(12.0 * w_flick)).as_matrix()
        R_hl_gun_tgt = slerp_R(R_flick_roll @ R_hl_gun_38, R_hl_gun_60, w_slap)
        R_hl_gun = slerp_R(R_hl_gun_orig, R_hl_gun_tgt, w_active)
        hl_R_ue = gun_R_to_hl_ue(R_gun_bl, R_hl_gun)

        # 4. Exact index fingertip goal in gun_bl -> exact FK offset -> 0.000 mm locked hand_l position!
        if f <= 26:
            # Contact front-outer flank of MatchSaverZ red shell ([+2.78, +6.5, +0.92])
            itip_g = MATCHSAVERZ_ORIGIN_BL + np.array([+1.10, +3.85, -0.30], dtype="d")
        elif f <= 35:
            # Stay locked on outer-front flank of red shell as hand swipes it straight to open black ejection port!
            u = float(q5((f - 26.0) / 9.0))
            itip_g = sh_p + sh_nose * (3.85 - 0.30 * u) + np.array([+1.05, +0.10, -0.25], dtype="d")
        elif f <= 43:
            # Push/flick shell inward into open black chamber; stop fingertip cleanly at outer steel port lip (X >= +2.15 cm)!
            u = float(q5((f - 35.0) / 8.0))
            raw_tip = sh_p + sh_nose * (3.55 - 0.40 * u) + np.array([+1.05, 0.0, -0.20], dtype="d")
            raw_tip[0] = max(raw_tip[0], 2.15)
            itip_g = raw_tip
        elif f <= 47:
            # Crisp flick follow-through right beside open black port
            u = float(smoothstep(43.0, 47.0, f))
            itip_g = np.array([2.15 + 0.65 * u, -2.10 + 0.70 * u, 0.75 - 0.45 * u], dtype="d")
        elif f <= 56:
            # Poise 2.0 cm outside Super90's shiny GOLD bolt-release paddle (`[+1.89, -0.10, -1.45]`)!
            u = float(q5((f - 47.0) / 9.0))
            p_a = np.array([2.80, -1.40, +0.30], dtype="d")
            p_b = S90_GOLD_BUTTON_BL + np.array([+2.10, +0.15, +0.05], dtype="d")
            itip_g = p_a * (1.0 - u) + p_b * u + np.array([0.75, 0.0, 0.15]) * math.sin(math.pi * u)
        elif f <= 62:
            # Decisive crisp slap dead-center onto the shiny GOLD bolt-release paddle!
            u = float(q5((f - 56.0) / 4.0)) if f <= 60 else 1.0
            p_b = S90_GOLD_BUTTON_BL + np.array([+2.10, +0.15, +0.05], dtype="d")
            p_c = S90_GOLD_BUTTON_BL + np.array([+0.42, +0.05, +0.08], dtype="d")
            itip_g = p_b * (1.0 - u) + p_c * u
        else:
            # Crisp rebound off gold button before smooth blend into bottom violin feed
            u = float(q5((f - 62.0) / 5.0)) if f <= 67 else 1.0
            p_c = S90_GOLD_BUTTON_BL + np.array([+0.42, +0.05, +0.08], dtype="d")
            p_d = S90_GOLD_BUTTON_BL + np.array([+2.30, +0.40, -0.60], dtype="d")
            itip_g = p_c * (1.0 - u) + p_d * u

        # Exact FK from hand_l -> index_tip in UE cm
        M_ch = np.eye(4, dtype="d")
        M_ch[:3, :3] = hl_R_ue * 100.0
        for fn in ("index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l"):
            M_ch = M_ch @ L_f_mod[fn]
            if fn == "index_02_l":
                p_i2_r = M_ch[:3, 3].copy()
            elif fn == "index_03_l":
                p_i3_r = M_ch[:3, 3].copy()
        p_itip_rel_ue = p_i3_r + (p_i3_r - p_i2_r) * 0.72
        hl_p_goal_ue = gun_to_ue_p(R_gun_bl, p_rt_bl, itip_g) - p_itip_rel_ue

        w_pos = float(smoothstep(10.0, 23.0, f)) * (1.0 - float(smoothstep(66.0, 75.0, f)))
        hl_orig_ue = G_orig[f, i_hl, :3, 3]
        hl_p_ue = hl_orig_ue * (1.0 - w_pos) + hl_p_goal_ue * w_pos
        d_hl = hl_p_ue - hl_orig_ue

        # Natural elbow & shoulder follow + exact 2-bone IK into G_full (unified ArmHinge55 pass below -> ZERO seams!)
        cl_p = G_orig[f, i_cl, :3, 3] + d_hl * 0.08
        ua_p = G_orig[f, i_ul, :3, 3] + d_hl * 0.14
        el_pole = G_orig[f, i_ll, :3, 3] + d_hl * 0.55
        d_uh = float(np.linalg.norm(hl_p_ue - ua_p))
        max_r = (L1_l + L2_l) * 0.965
        if d_uh > max_r:
            sh_v = unit1(hl_p_ue - ua_p) * (d_uh - max_r)
            ua_e = ua_p + sh_v; cl_e = cl_p + sh_v * 0.55
        else:
            ua_e = ua_p; cl_e = cl_p
        reach = max(abs(L1_l - L2_l) + 1e-3, min(L1_l + L2_l - 1e-3, float(np.linalg.norm(hl_p_ue - ua_e))))
        ax_u = unit1(hl_p_ue - ua_e)
        along = (L1_l * L1_l - L2_l * L2_l + reach * reach) / (2.0 * reach)
        rad = math.sqrt(max(L1_l * L1_l - along * along, 0.0))
        sv = (el_pole - ua_e) - ax_u * float(np.dot(el_pole - ua_e, ax_u))
        sv = unit1(sv) if float(np.linalg.norm(sv)) > 1e-6 else unit1(np.array([0.0, 0.0, -1.0]) - ax_u * ax_u[2])
        G_full[f, i_cl, :3, 3] = cl_e
        G_full[f, i_ul, :3, 3] = ua_e
        G_full[f, i_ll, :3, 3] = ua_e + ax_u * along + sv * rad
        G_full[f, i_hl, :3, 3] = ua_e + ax_u * reach
        G_full[f, i_hl, :3, :3] = hl_R_ue * np.linalg.norm(G_REF[i_hl, :3, :3], axis=0)[None, :]
        for fn in LEFT_FINGERS:
            L_emp[f, UE_IDX[fn]] = L_f_mod[fn]

    # Run ONE continuous full-clip enforce_manny_arm_twist_ue across ALL 381 frames -> ZERO seams at f=0, f=10, f=76, or tail!
    enforce_left_shoulder_frustum_safe_manny(G_full)
    enforce_manny_arm_twist_ue(G_full, "l")
    for f in range(1, len(L_emp) - 1):
        for bi in (i_cl, i_ul, i_u1, i_u2, i_ll, i_l2, i_l1, i_hl):
            L_emp[f, bi] = np.linalg.inv(G_full[f, UE_PARS[bi]]) @ G_full[f, bi]

    # Verify exact FK contact + thumb clearance after writing L_emp
    G_ver = fk_ue(L_emp[:77])
    i_i2 = UE_IDX["index_02_l"]; i_i3 = UE_IDX["index_03_l"]; i_t3 = UE_IDX["thumb_03_l"]
    max_sh_gap = 0.0; max_th_x = -99.0; max_th_z = -99.0
    for f in range(26, 42):
        p_it = G_ver[f, i_i3, :3, 3] + (G_ver[f, i_i3, :3, 3] - G_ver[f, i_i2, :3, 3]) * 0.72
        R_sh = unit_R(G_ver[f, i_sh])
        nose_ue = R_sh @ (R_sh_ref.T @ np.array([0.0, 0.0, 1.0]))
        p_sh_front = G_ver[f, i_sh, :3, 3] + nose_ue * 3.55
        max_sh_gap = max(max_sh_gap, float(np.linalg.norm(p_it - p_sh_front)))
        R_gb, p_rb = gun_frame(f)
        th_g = R_gb.T @ (F3 @ G_ver[f, i_t3, :3, 3] - p_rb)
        max_th_x = max(max_th_x, float(th_g[0])); max_th_z = max(max_th_z, float(th_g[2]))
    R_g61, p_r61 = gun_frame(61)
    p_it61 = G_ver[61, i_i3, :3, 3] + (G_ver[61, i_i3, :3, 3] - G_ver[61, i_i2, :3, 3]) * 0.72
    it61_g = R_g61.T @ (F3 @ p_it61 - p_r61)
    btn_gap = float(np.linalg.norm(it61_g - S90_GOLD_BUTTON_BL))
    print(f"MATCHSAVERZ FLICK POLISHED v2: f=26..41 max_idx_to_shell={max_sh_gap:.2f}cm (r=1.0cm), "
          f"thumb_max_gun=(X={max_th_x:.2f}, Z={max_th_z:.2f}) [safe<-2.5], f=61 idx_to_gold_btn={btn_gap:.2f}cm", flush=True)


# ---------------------------------------------------------------------------
# Pack & Export Helpers
# ---------------------------------------------------------------------------
def save_track_npz(cname: str, L_ue: np.ndarray):
    T, N = L_ue.shape[:2]
    pos = np.empty((T, N, 3), dtype="f4")
    rot = np.empty((T, N, 4), dtype="f4")
    scl = np.empty((T, N, 3), dtype="f4")
    for bi in range(N):
        p_b, q_b, s_b = mat4_to_trs(L_ue[:, bi])
        pos[:, bi] = p_b.astype("f4")
        rot[:, bi] = q_b.astype("f4")
        scl[:, bi] = s_b.astype("f4")
    assert np.all(np.isfinite(pos)) and np.all(np.isfinite(rot)) and np.all(np.isfinite(scl)), f"NaN in {cname}"
    out_path = TRACKS_OUT / f"A_Super90_MW22_{cname}.npz"
    np.savez_compressed(out_path, pos=pos, rot=rot, scl=scl, fps=np.array([60], dtype="i4"))
    return out_path


def write_camera_inl(cam_tracks: dict):
    out = PRJ / "Source/FPSGAME/Weapons/Super90MW22Camera.inl"
    lines = [
        "// Generated by Tools/Super90_MW22_20261222/build_super90_tracks.py from MW22 Expedite 12 + MatchSaverZ + COD R6 Speedloader.",
        "#pragma once",
        "#include \"CoreMinimal.h\"",
        "",
        "namespace Super90MW22Camera",
        "{",
        "    struct FSample { int16 X, Y, Z; };",
    ]
    order = [
        ("DrawFirst",     "draw_first",     1),
        ("Draw",          "draw",           2),
        ("Holster",       "holster",        3),
        ("Reload",        "reload",         4),
        ("ReloadEmpty",   "reload_empty",   5),
        ("SpeedloadTac",  "loader_normal",  6),
        ("SpeedloadEmpty","loader_empty",   7),
        ("Inspect",       "inspect",        8),
        ("BoltCycle",     "bolt_cycle",     9),
        ("InspectEmpty",  "inspect_empty",  10),
        ("MeleeMiss",     "melee_miss_01",  11),
        ("MeleeHit",      "melee_hit_01",   12),
    ]
    for arr_name, key, _ in order:
        qs = cam_tracks[key]
        # Clamp mild camera motion & ensure endpoints are zero
        samples = []
        for q in qs:
            if q[3] < 0:
                q = -q
            x = int(np.clip(round(q[0] * 32767.0), -32767, 32767))
            y = int(np.clip(round(q[1] * 32767.0), -32767, 32767))
            z = int(np.clip(round(q[2] * 32767.0), -32767, 32767))
            samples.append(f"{{{x},{y},{z}}}")
        samples[0] = "{0,0,0}"; samples[-1] = "{0,0,0}"
        lines.append(f"    static constexpr FSample {arr_name}[] =")
        lines.append("    {")
        for i in range(0, len(samples), 10):
            lines.append("        " + ", ".join(samples[i:i+10]) + ",")
        lines.append("    };")

    lines += [
        "",
        "    template <SIZE_T N>",
        "    FQuat Sample(const FSample (&Keys)[N], float Seconds)",
        "    {",
        "        const float Frame = FMath::Clamp(Seconds * 60.f, 0.f, static_cast<float>(N - 1));",
        "        const int32 Index = FMath::FloorToInt(Frame);",
        "        const auto Decode = [](const FSample& V)",
        "        {",
        "            const FVector A = FVector(V.X, V.Y, V.Z) / 32767.;",
        "            return FQuat(A.X, A.Y, A.Z, FMath::Sqrt(FMath::Max(0., 1. - A.SizeSquared())));",
        "        };",
        "        return FQuat::Slerp(Decode(Keys[Index]), Decode(Keys[FMath::Min(Index + 1, static_cast<int32>(N - 1))]), Frame - Index);",
        "    }",
        "",
        "    struct FPlayback",
        "    {",
        "        FQuat Current = FQuat::Identity;",
        "        FQuat Origin = FQuat::Identity;",
        "        int32 PreviousRole = 0;",
        "        float Age = 1.f;",
        "        FQuat Advance(int32 Role, float Time, float Delta, float Gain)",
        "        {",
        "            FQuat Goal = FQuat::Identity;",
        "            switch (Role)",
        "            {",
    ]
    for arr_name, _, rid in order:
        lines.append(f"                case {rid}: Goal = Sample({arr_name}, Time); break;")
    lines += [
        "                default: break;",
        "            }",
        "            if (Role != PreviousRole)",
        "            {",
        "                Origin = Current;",
        "                Age = 0.f;",
        "                PreviousRole = Role;",
        "            }",
        "            Age += FMath::Max(0.f, Delta);",
        "            Current = FQuat::Slerp(Origin, Goal, FMath::SmoothStep(0.f, .095f, Age));",
        "            return FQuat::Slerp(FQuat::Identity, Current, FMath::Clamp(Gain, 0.f, 1.5f));",
        "        }",
        "    };",
        "}",
        "",
    ]
    out.write_text("\n".join(lines), encoding="utf8")
    print(f"GENERATED CAMERA -> {out}", flush=True)


# ---------------------------------------------------------------------------
# Main Authoring Pipeline (28 Clips @ 60 Hz)
# ---------------------------------------------------------------------------
def main():
    audit = {}
    cam_tracks = {}
    built = {}

    def build_and_save(cname, p30, R30, out_keys, **kwargs):
        p60, R60 = resample_pr(p30, R30, out_keys)
        L_ue, q_cam, st = retarget_src_to_manny(cname, p60, R60, **kwargs)
        built[cname] = L_ue
        cam_tracks[cname] = q_cam
        audit[cname] = st
        return L_ue

    # 1. Idle (25.667s authentic MW22 breathing from a_idle_active!) & Aim Idle (3.000s coaxial ADS)
    p_idle, r_idle = apply_add(P0_IDLE, R0_IDLE, "a_idle_active", slot=0, frac=0.85)
    L_idle = build_and_save("idle", p_idle, r_idle, 1541)
    L_idle[-1] = L_idle[0].copy()  # exact periodic wrap
    L_idle0 = L_idle[0].copy()

    p_aim, r_aim = apply_add(P0_IDLE, R0_IDLE, "a_idle_active", slot=0, frac=0.35)
    L_aim = build_and_save("aim_idle", p_aim[:91], r_aim[:91], 181, ads_mode="full")
    L_aim[-1] = L_aim[0].copy()

    # 2. ADS In / Out (exact 0.0000 cm seams to idle[0] <-> aim_idle[0]!)
    L_ads_in = build_and_save("ads_in", np.repeat(P0_IDLE[:1], 11, axis=0), np.repeat(R0_IDLE[:1], 11, axis=0), 21, ads_mode="in")
    L_ads_in[0] = L_idle0.copy(); L_ads_in[-1] = L_aim[0].copy()
    L_ads_out = build_and_save("ads_out", np.repeat(P0_IDLE[:1], 21, axis=0), np.repeat(R0_IDLE[:1], 21, axis=0), 41, ads_mode="out")
    L_ads_out[0] = L_aim[0].copy(); L_ads_out[-1] = L_idle0.copy()

    # 3. Draw First (1.900s charging-handle rack), Draw (1.333s), Holster (0.700s)
    for cname, sname, nkeys, lock0, lock1 in [
        ("draw_first", "draw_first", 115, False, True),
        ("draw",       "draw",        81, False, True),
        ("holster",    "holster",     43, True,  False),
    ]:
        p, r = load_src_anim(seq_ai(sname, 0))
        L = build_and_save(cname, p, r, nkeys)
        if lock0: L[0] = L_idle0.copy()
        if lock1: L[-1] = L_idle0.copy()

    # 4. Semi-Auto Firing (`fire`, `fire_ads`, `fire_last` open bolt lock) + Standalone `bolt_cycle`
    pf, rf = load_src_anim(seq_ai("fire", 0))
    L_fire = build_and_save("fire", pf, rf, 55)
    L_fire[0] = L_idle0.copy(); L_fire[-1] = L_idle0.copy()

    L_fads = build_and_save("fire_ads", pf, rf, 55, ads_mode="full")
    L_fads[0] = L_aim[0].copy(); L_fads[-1] = L_aim[0].copy()

    # fire_last: crisp recoil kick + bolt locks OPEN (+10.77 cm) at f=3 through end!
    L_flast = build_and_save("fire_last", pf[:16], rf[:16], 31, fire_last_lock=True)
    L_flast[0] = L_idle0.copy()

    # 5. Weak-Hand Violin Single-Shell Reload (`reload` 343k = 5.700s)
    p_rs, r_rs = load_src_anim(seq_ai("reload_start_fast", 0))
    p_rl, r_rl = load_src_anim(seq_ai("reload_loop_fast", 0))
    p_re, r_re = load_src_anim(seq_ai("reload_end_fast", 0))
    p_tac, r_tac = splice_pr([(p_rs, r_rs)] + [(p_rl, r_rl) for _ in range(6)] + [(p_re, r_re)], blend_frames=2)
    L_rel = build_and_save("reload", p_tac, r_tac, 343, reload_mode="tac")
    L_rel[0] = L_idle0.copy(); L_rel[-1] = L_idle0.copy()

    # 6. John Wick MatchSaverZ Empty Reload (`reload_empty` 381k = 6.333s)
    p_ec, r_ec = load_src_anim(seq_ai("reload_empty_chamber_fast", 0))
    p_es, r_es = load_src_anim(seq_ai("reload_empty_start_fast", 0))
    p_emp, r_emp = splice_pr([(p_ec, r_ec), (p_es, r_es)] + [(p_rl, r_rl) for _ in range(5)] + [(p_re, r_re)], blend_frames=2)
    L_emp = build_and_save("reload_empty", p_emp, r_emp, 381, reload_mode="empty")
    L_emp[0] = L_idle0.copy()
    L_emp[0, UE_IDX["WPN_bolt"], 2, 3] = L_REF[UE_IDX["WPN_bolt"], 2, 3] + BOLT_MAX_REAR_CM * 0.01
    L_emp[-1] = L_idle0.copy()
    refine_matchsaverz_flick(L_emp, L_idle0)
    built["reload_empty"] = L_emp

    # Standalone `bolt_cycle` (uses exact MW22 bolt-slap mocap from L_emp[56..66]!)
    L_bc, q_bc, st_bc = build_bolt_cycle(L_idle0, L_emp)
    built["bolt_cycle"] = L_bc; cam_tracks["bolt_cycle"] = q_bc; audit["bolt_cycle"] = st_bc

    # 7. COD R6 Hero 4K PBR Speedloader (`loader_normal` 109k = 1.800s, `loader_empty` 127k = 2.100s)
    L_ln, q_ln, st_ln = build_super90_speedloader(L_idle0, is_empty=False)
    built["loader_normal"] = L_ln; cam_tracks["loader_normal"] = q_ln; audit["loader_normal"] = st_ln
    L_le, q_le, st_le = build_super90_speedloader(L_idle0, is_empty=True, L_emp=L_emp)
    built["loader_empty"] = L_le; cam_tracks["loader_empty"] = q_le; audit["loader_empty"] = st_le

    # 8. Inspect (7.833s brass-check), Inspect Empty (3.967s open bolt), Melee Miss & Hit (1.300s)
    for cname, sname, nkeys, b_open, i_sh in [
        ("inspect",       "inspect",       471, False, True),
        ("inspect_empty", "inspect_empty", 239, True,  False),
        ("melee_miss_01", "melee_miss_01",  79, False, False),
        ("melee_hit_01",  "melee_hit_01",   79, False, False),
    ]:
        p, r = load_src_anim(seq_ai(sname, 0))
        L = build_and_save(cname, p, r, nkeys, bolt_lock_open=b_open, inspect_shell=i_sh)
        L[0] = L_idle0.copy(); L[-1] = L_idle0.copy()
        if b_open:
            L[0, UE_IDX["WPN_bolt"], 2, 3] = L_REF[UE_IDX["WPN_bolt"], 2, 3] + BOLT_MAX_REAR_CM * 0.01
            L[-1, UE_IDX["WPN_bolt"], 2, 3] = L_REF[UE_IDX["WPN_bolt"], 2, 3] + BOLT_MAX_REAR_CM * 0.01

    # 9. Walk / Jog / Normal Sprint (exact MW22 additive composition!)
    p_wk, r_wk = apply_add(P0_IDLE, R0_IDLE, "walk_loop", slot=1)
    L_wk = build_and_save("walk_loop", p_wk, r_wk, 225); L_wk[-1] = L_wk[0].copy()

    p_jg, r_jg = apply_add(P0_IDLE, R0_IDLE, "jog_loop", slot=1)
    L_jg = build_and_save("jog_loop", p_jg, r_jg, 145); L_jg[-1] = L_jg[0].copy()

    p_jo, r_jo = apply_add(P0_IDLE, R0_IDLE, "a_jog_to_walk", slot=0)
    L_jo = build_and_save("jog_out", p_jo, r_jo, 47); L_jo[-1] = L_idle0.copy()

    p_so, r_so = apply_add(P0_IDLE, R0_IDLE, "sprint_offset", slot=1)
    p_si, r_si = apply_add(P0_IDLE, R0_IDLE, "a_walk_to_sprint", slot=0)
    p_sl, r_sl = apply_add(p_so, r_so, "sprint_loop", slot=1)
    p_su, r_su = apply_add(P0_IDLE, R0_IDLE, "a_sprint_to_walk", slot=0)
    L_si = build_and_save("sprint_in", p_si, r_si, 47); L_si[0] = L_idle0.copy()
    L_sl = build_and_save("sprint_loop", p_sl, r_sl, 131); L_sl[-1] = L_sl[0].copy()
    L_su = build_and_save("sprint_out", p_su, r_su, 47); L_su[-1] = L_idle0.copy()
    L_si[-1] = L_sl[0].copy(); L_su[0] = L_sl[0].copy()

    # 10. Plan B Single-Hand High Tactical Sprint (`super_sprint_{in,loop,out}`)!
    p_sso, r_sso = apply_add(P0_IDLE, R0_IDLE, "super_sprint_offset", slot=1)
    p_ssi, r_ssi = apply_add(P0_IDLE, R0_IDLE, "a_walk_to_super_sprint", slot=0)
    p_ssl, r_ssl = apply_add(p_sso, r_sso, "super_sprint_loop", slot=1)
    p_ssu, r_ssu = apply_add(P0_IDLE, R0_IDLE, "a_super_sprint_to_walk", slot=0)
    L_ssi_raw = build_and_save("super_sprint_in", p_ssi, r_ssi, 47)
    L_ssl_raw = build_and_save("super_sprint_loop", p_ssl, r_ssl, 121)
    L_ssu_raw = build_and_save("super_sprint_out", p_ssu, r_ssu, 49)
    ss_clips, ss_stats, phi0 = build_plan_b_super_sprint(L_idle0, L_ssi_raw, L_ssl_raw, L_ssu_raw)
    for cname in ("super_sprint_in", "super_sprint_loop", "super_sprint_out"):
        built[cname] = ss_clips[cname]
        audit[cname] = ss_stats[cname]

    # Save all 28 tracks & print full audit summary!
    print(f"=== SUPER90 MW22 28-CLIP AUDIT (SuperLoopPhi0 = {phi0:.4f} rad) ===", flush=True)
    for cname in sorted(built.keys()):
        save_track_npz(cname, built[cname])
        st = audit[cname]
        print(f"  {cname:20s} | {st}", flush=True)

    # Save camera .inl & audit manifest
    write_camera_inl(cam_tracks)
    manifest = dict(super_loop_phi0_rad=round(phi0, 4), clip_count=len(built), clips=audit)
    (WORK / "tracks_audit.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"BUILD_SUPER90_TRACKS_DONE count={len(built)} phi0={phi0:.4f}", flush=True)


if __name__ == "__main__":
    main()
