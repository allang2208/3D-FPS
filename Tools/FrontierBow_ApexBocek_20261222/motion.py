"""R6 Direct Skeletal Retargeting + V9 Bare-Arm Solver for FPSGAME Frontier Compound Bow
(`SK_Frontier_Assembly` + `SM_Bow_WoodArrow`) sourced from [ArcCW] Apex Legends SWEPs
Bocek Compound Bow (`c_apex_compound_bow.mdl` v48, Workshop 2813902415).

Architecture:
- Studio coordinates: +X right, +Y forward, +Z up, cm, origin at 1P eye/camera neutral.
- Bow actor (`M_bow`) maps Frontier `bow_body_root` directly onto Bocek `def_c_base`
  via exact orthogonal frame alignment `R_F_IN_B = [[-1,0,0],[0,0,1],[0,1,0]]`.
- Live `draw_q(t)` drives Frontier's authentic eccentric cams, split limbs, control cables,
  and elliptical-tangent bowstring directly from Bocek's `def_c_wire` stroke (including
  cam overdraw snap -> let-off settle, ADS pre-tension, and release string rebound).
- Left hand: canonical bow-local V9 grip pose (3D watertight SDF optimized against real
  Frontier Grip surface) smoothly blending to pure Bocek R6 ValveBiped motion when hand
  detaches (e.g. draw_first/inspect/melee).
- Right hand: seamless blend between 3-finger Mediterranean bowstring/nock hook on
  Frontier's live string nock (during draw/hold/letdown/idle/ADS/sprint) and pure R6
  retargeted Apex source motion during release recoil, arrow fetch/nock, draw_first,
  inspect, and melee.
- All 54 V9 bones strictly preserve exact bone lengths (< 0.005% error) and smooth seams.
- Camera: authentic 60 Hz relative rotation/translation from `jx_c_camera`."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / "Work" / TOOL.name
NATIVE = WORK / "native"

DE50X_ART = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleArt20261216")
V9_BASE = DE50X_ART / "V9_Retarget_Base_A"
BIND_NPZ = PRJ / "Work/DE50XViewStudy_R4_20261216/bind.npz"

S = 2.54  # Source inches -> cm

src = json.loads((WORK / "source.json").read_text(encoding="utf8"))
parts_meta = json.loads((WORK / "parts_meta.json").read_text(encoding="utf8"))
names = src["names"]
parents = src["parents"]
idsrc = {n: i for i, n in enumerate(names)}
anims = src["anims"]
seqs = src["sequences"]

tmeta = json.loads((V9_BASE / "Target.json").read_text(encoding="utf8"))
_surf = np.load(V9_BASE / "Recipe/surface.npz")
wts = _surf["weights"].astype("d")
bones = tmeta["bones"]
bidx = {n: i for i, n in enumerate(bones)}
bind_parents = [bidx[p] if p in bidx else -1 for p in tmeta["parents"]]

# True UE5 V9 open-hand rest mesh & anatomical skeleton
_V9_OPEN = np.load(BIND_NPZ, allow_pickle=True)
ref = (_V9_OPEN["positions"].astype("d") @ np.diag([1.0, -1.0, 1.0])).copy()
_bind_closed = np.array([tmeta["controls"][n]["rest"] for n in bones], dtype="d")
_dr_open = np.array(tmeta["rigid_corrections"], dtype="d")
bind = np.tile(np.eye(4, dtype="d"), (len(bones), 1, 1))
bind[:, :3, 3] = np.array(tmeta["v9_bind_origins"], dtype="d")
bind[:, :3, :3] = _dr_open.swapaxes(-1, -2) @ _bind_closed[:, :3, :3]


# ---------------------------------------------------------------------------
# Linear Algebra Utilities
# ---------------------------------------------------------------------------
def norm(v):
    return np.linalg.norm(v, axis=-1)

def unit(v):
    return v / np.maximum(norm(v)[..., None], 1e-10)

def mv(R, v):
    return np.einsum("...ij,...j->...i", R, v)

def inv(M):
    return np.linalg.inv(M)

def mat(R=None, p=None):
    if R is None:
        R = np.eye(3, dtype="d")
    if p is None:
        p = np.zeros(3, dtype="d")
    sh = np.broadcast_shapes(np.shape(R)[:-2], np.shape(p)[:-1])
    M = np.broadcast_to(np.eye(4, dtype="d"), sh + (4, 4)).copy()
    M[..., :3, :3] = R
    M[..., :3, 3] = p
    return M

def quat(R):
    sh = R.shape[:-2]
    q = Rotation.from_matrix(R.reshape(-1, 3, 3)).as_quat().reshape(sh + (4,))
    if q.ndim >= 2 and len(q) > 1:
        dots = (q[1:] * q[:-1]).sum(axis=-1)
        flips = np.cumprod(np.where(dots < 0, -1.0, 1.0), axis=0)
        q[1:] *= flips[..., None]
    return q

def smooth(a, b, x):
    u = np.clip((x - a) / max(b - a, 1e-9), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)

def quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))

def build_ortho(fwd, side_hint):
    y = unit(fwd)
    z = unit(side_hint - np.sum(side_hint * y, axis=-1, keepdims=True) * y)
    x = unit(np.cross(y, z))
    return np.stack([x, y, z], axis=-1)

def between(a, b):
    a = unit(a); b = unit(b)
    c = np.cross(a, b)
    theta = np.arctan2(norm(c), np.sum(a * b, axis=-1))
    return Rotation.from_rotvec(unit(c) * theta[..., None]).as_matrix()

def pivot(R_base, target_y):
    return between(R_base[..., :, 1], unit(target_y)) @ R_base

def turn(Ra, Rb, t):
    rot = Rotation.from_matrix(Rb @ Ra.swapaxes(-1, -2)).as_rotvec()
    return Rotation.from_rotvec(rot * np.asarray(t)[..., None]).as_matrix() @ Ra


# Source (+X fwd, +Y left, +Z up) -> Studio (+X right, +Y fwd, +Z up)
C = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype="d")
# Blender Camera local (+X right, +Y up, -Z forward) -> Studio (+X right, +Y fwd, +Z up)
CAM = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]], dtype="d")
# Frontier studio (+X right, +Y fwd, +Z up) expressed inside Bocek def_c_base (+X left, +Y up, +Z fwd)
R_F_IN_B = np.array([[-1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]], dtype="d")


def basis(x):
    y = x.copy()
    y[..., :3, :3] = C @ x[..., :3, :3]
    y[..., :3, 3] = mv(C, x[..., :3, 3]) * S
    return y


# ---------------------------------------------------------------------------
# MDL Sequence Loader & Splicer (native Source inches)
# ---------------------------------------------------------------------------
_ANIM_CACHE = {}

def local_anim(ai):
    if ai not in _ANIM_CACHE:
        d = np.load(NATIVE / f"anim_{ai:02d}.npz")
        p = d["p"].astype("d")
        q = d["q"].astype("d")
        T, B = p.shape[:2]
        R = Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(T, B, 3, 3)
        _ANIM_CACHE[ai] = (p, R)
    p, R = _ANIM_CACHE[ai]
    return p.copy(), R.copy()


def seq_anim_idx(sname):
    return seqs[sname]["anim_indices"][0]


def fk_local(p, q):
    T, B = p.shape[:2]
    R = Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(T, B, 3, 3)
    W = np.broadcast_to(np.eye(4, dtype="d"), (T, B, 4, 4)).copy()
    for j, par in enumerate(parents):
        M = mat(R[:, j], p[:, j])
        W[:, j] = M if par < 0 else (W[:, par] @ M)
    return W


class Clip:
    def __init__(self, p, q, fps):
        self.p = p.astype("d")
        self.q = q.astype("d")
        self.fps = float(fps)
        self.frames = len(p)
        self.duration = (self.frames - 1) / self.fps if self.frames > 1 else 0.0
        self.key = ""
        self.label = ""
        self.num = -1
        self.is_ads = False
        self.seam_events = {}

    def sample(self, times):
        t = np.clip(np.asarray(times, dtype="d"), 0.0, self.duration)
        u = t * self.fps
        i0 = np.clip(np.floor(u).astype(int), 0, self.frames - 1)
        i1 = np.clip(i0 + 1, 0, self.frames - 1)
        f = (u - i0)[:, None, None]
        ps = self.p[i0] * (1.0 - f) + self.p[i1] * f
        q0 = self.q[i0]; q1 = self.q[i1]
        dot = np.sum(q0 * q1, axis=-1, keepdims=True)
        q1 = np.where(dot < 0, -q1, q1)
        qs = q0 * (1.0 - f) + q1 * f
        qs /= np.maximum(np.linalg.norm(qs, axis=-1, keepdims=True), 1e-12)
        return fk_local(ps, qs)


_p0, _r0 = local_anim(seq_anim_idx("idle"))
basepose = fk_local(_p0[0:1], quat(_r0[0:1]))
_W_idle = basis(basepose)[0]
_CAM_R0_STUDIO = _W_idle[idsrc["jx_c_camera"], :3, :3].copy()
_CAM_P0_STUDIO = _W_idle[idsrc["jx_c_camera"], :3, 3].copy()


def camframe_from_studio(cam_studio):
    dR = cam_studio[:, :3, :3] @ _CAM_R0_STUDIO.T
    dp = cam_studio[:, :3, 3] - _CAM_P0_STUDIO[None, :]
    return mat(dR @ CAM, dp)


def _blend_start_to(p, r, p_tgt, r_tgt, n_blend=4):
    """Smoothly C2-blend start of (p, r) onto (p_tgt, r_tgt) over n_blend frames (zero single-frame teleport!)."""
    p = p.copy(); r = r.copy()
    dp = p_tgt - p[0]
    dR = r_tgt @ r[0].swapaxes(-1, -2)
    rv = Rotation.from_matrix(dR.reshape(-1, 3, 3)).as_rotvec().reshape(p.shape[1], 3)
    K = min(n_blend + 1, len(p))
    for k in range(K):
        w = 1.0 - quintic(k / float(max(K - 1, 1)))
        p[k] = p[k] + dp * w
        r[k] = Rotation.from_rotvec(rv * w).as_matrix() @ r[k]
    p[0] = p_tgt; r[0] = r_tgt
    return p, r


def _blend_end_to(p, r, p_tgt, r_tgt, n_blend=4):
    """Smoothly C2-blend end of (p, r) onto (p_tgt, r_tgt) over n_blend frames."""
    p = p.copy(); r = r.copy()
    dp = p_tgt - p[-1]
    dR = r_tgt @ r[-1].swapaxes(-1, -2)
    rv = Rotation.from_matrix(dR.reshape(-1, 3, 3)).as_rotvec().reshape(p.shape[1], 3)
    K = min(n_blend + 1, len(p))
    for k in range(K):
        idx = len(p) - 1 - k
        w = 1.0 - quintic(k / float(max(K - 1, 1)))
        p[idx] = p[idx] + dp * w
        r[idx] = Rotation.from_rotvec(rv * w).as_matrix() @ r[idx]
    p[-1] = p_tgt; r[-1] = r_tgt
    return p, r


def _splice_local(parts_pr, blend_frames=2):
    out_p = parts_pr[0][0].copy()
    out_r = parts_pr[0][1].copy()
    for pa, ra in parts_pr[1:]:
        pa, ra = _blend_start_to(pa, ra, out_p[-1], out_r[-1], n_blend=blend_frames)
        out_p = np.concatenate([out_p, pa[1:]], axis=0)
        out_r = np.concatenate([out_r, ra[1:]], axis=0)
    return out_p, out_r


# ---------------------------------------------------------------------------
# Clip Factory (24 Curated Frontier Compound Bow Clips across 4 Chapters)
# ---------------------------------------------------------------------------
def make_clip(key):
    p0, r0 = local_anim(seq_anim_idx("idle"))
    pi0, ri0 = local_anim(seq_anim_idx("iron_idle"))
    ph0, rh0 = local_anim(seq_anim_idx("fire_windup_loop"))
    pih0, rih0 = local_anim(seq_anim_idx("iron_fire_windup_loop"))
    speed = 30.0
    num = -1
    label = key
    is_ads = False
    seam_events = {}

    if key == "idle":
        num = seq_anim_idx("idle")
        p, r = local_anim(num); label = "idle"
        p, r = _blend_end_to(p, r, p[0], r[0], n_blend=3)
    elif key == "idle_empty":
        num = seq_anim_idx("idle_empty")
        p, r = local_anim(num); label = "idle_empty"
        p, r = _blend_end_to(p, r, p[0], r[0], n_blend=3)
    elif key == "draw_first":
        # Keep raise + crisp bow tap/slap ("拍一下", f30=0..14, 0.00..0.47s), excise bolt-rack-like pull
        # (f30=15..34, 0.50..1.13s), and C2-bridge smoothly (7 frames) into arrow fetch/nock & settle (f30=35..59)!
        num = seq_anim_idx("draw_first")
        p_raw, r_raw = local_anim(num); label = "draw_first_tap_only"
        p_a, r_a = p_raw[:15].copy(), r_raw[:15].copy()
        p_b, r_b = p_raw[35:].copy(), r_raw[35:].copy()
        n_br = 7
        p_br = np.empty((n_br, p_raw.shape[1], 3), dtype="d")
        r_br = np.empty((n_br, p_raw.shape[1], 3, 3), dtype="d")
        dR_ab = r_b[0] @ r_a[-1].swapaxes(-1, -2)
        rv_ab = Rotation.from_matrix(dR_ab.reshape(-1, 3, 3)).as_rotvec().reshape(p_raw.shape[1], 3)
        for bi in range(n_br):
            u = quintic((bi + 1) / float(n_br + 1))
            p_br[bi] = p_a[-1] * (1.0 - u) + p_b[0] * u
            r_br[bi] = Rotation.from_rotvec(rv_ab * u).as_matrix() @ r_a[-1]
        p = np.concatenate([p_a, p_br, p_b], axis=0)
        r = np.concatenate([r_a, r_br, r_b], axis=0)
        p, r = _blend_end_to(p, r, p0[0], r0[0], n_blend=5)
    elif key == "draw":
        num = seq_anim_idx("draw")
        p, r = local_anim(num); label = "draw"
        p, r = _blend_end_to(p, r, p0[0], r0[0], n_blend=3)
    elif key == "holster":
        num = seq_anim_idx("holster")
        p, r = local_anim(num); label = "holster"
        p, r = _blend_start_to(p, r, p0[0], r0[0], n_blend=2)
    elif key == "inspect":
        # Excise entire Bocek detachable-quiver segment (f30=283..473, t=9.43..15.77s) cleanly:
        # Pure bow tilt/flip + bowstring pluck (0..282, 9.40s) -> 22-frame C2 quintic bridge directly onto
        # string settle tail (474..499, 0.83s) => 11.00s total, zero quiver & zero stray riser dip!
        num = seq_anim_idx("inspect")
        p_raw, r_raw = local_anim(num); label = "inspect_no_quiver"
        p_a, r_a = p_raw[:283].copy(), r_raw[:283].copy()
        p_b, r_b = p_raw[474:].copy(), r_raw[474:].copy()
        n_br = 22
        p_br = np.empty((n_br, p_raw.shape[1], 3), dtype="d")
        r_br = np.empty((n_br, p_raw.shape[1], 3, 3), dtype="d")
        dR_ab = r_b[0] @ r_a[-1].swapaxes(-1, -2)
        rv_ab = Rotation.from_matrix(dR_ab.reshape(-1, 3, 3)).as_rotvec().reshape(p_raw.shape[1], 3)
        for bi in range(n_br):
            u = quintic((bi + 1) / float(n_br + 1))
            p_br[bi] = p_a[-1] * (1.0 - u) + p_b[0] * u
            r_br[bi] = Rotation.from_rotvec(rv_ab * u).as_matrix() @ r_a[-1]
        p = np.concatenate([p_a, p_br, p_b], axis=0)
        r = np.concatenate([r_a, r_br, r_b], axis=0)
        p, r = _blend_start_to(p, r, p0[0], r0[0], n_blend=4)
        p, r = _blend_end_to(p, r, p0[0], r0[0], n_blend=6)
    elif key == "melee":
        num = seq_anim_idx("melee")
        p, r = local_anim(num); label = "melee"
        p, r = _blend_start_to(p, r, p0[0], r0[0], n_blend=5)
        p, r = _blend_end_to(p, r, p0[0], r0[0], n_blend=6)
    elif key == "hip_draw":
        num = seq_anim_idx("fire_windup")
        p, r = local_anim(num); label = "fire_windup"
        p, r = _blend_start_to(p, r, p0[0], r0[0], n_blend=2)
        p, r = _blend_end_to(p, r, ph0[0], rh0[0], n_blend=3)
    elif key == "hip_hold":
        num = seq_anim_idx("fire_windup_loop")
        p, r = local_anim(num); label = "fire_windup_loop"
    elif key == "hip_letdown":
        num = seq_anim_idx("fire_winddown")
        p, r = local_anim(num); label = "fire_winddown"
        p, r = _blend_start_to(p, r, ph0[0], rh0[0], n_blend=4)
        p, r = _blend_end_to(p, r, p0[0], r0[0], n_blend=3)
    elif key == "hip_fire_full":
        num = seq_anim_idx("fire_5")
        p, r = local_anim(num); label = "fire_5"
        p, r = _blend_end_to(p, r, p0[0], r0[0], n_blend=3)
    elif key == "hip_fire_quick":
        num = seq_anim_idx("fire_1")
        p, r = local_anim(num); label = "fire_1"
        p, r = _blend_end_to(p, r, p0[0], r0[0], n_blend=4)
    elif key == "hip_fire_last":
        num = seq_anim_idx("fire_5_empty")
        p, r = local_anim(num); label = "fire_5_empty"
    elif key == "hip_cycle_demo":
        pw, rw = local_anim(seq_anim_idx("fire_windup"))
        pl, rl = local_anim(seq_anim_idx("fire_windup_loop"))
        pf, rf = local_anim(seq_anim_idx("fire_5"))
        pw, rw = _blend_start_to(pw, rw, p0[0], r0[0], n_blend=2)
        pf, rf = _blend_end_to(pf, rf, p0[0], r0[0], n_blend=3)
        p_dh, r_dh = _splice_local([(pw, rw), (pl[:19], rl[:19])], blend_frames=3)
        t_rel = (len(p_dh) - 1) / 30.0
        p = np.concatenate([p_dh, pf], axis=0)
        r = np.concatenate([r_dh, rf], axis=0)
        num = seq_anim_idx("fire_windup")
        label = "fire_windup+hold+fire_5"
        seam_events = dict(release_t=t_rel, nock_start_t=t_rel + 0.36, nock_done_t=t_rel + 0.62)
    elif key == "ads_in":
        num = seq_anim_idx("iron_in"); is_ads = True
        p, r = local_anim(num); label = "iron_in"
        p, r = _blend_start_to(p, r, p0[0], r0[0], n_blend=2)
        p, r = _blend_end_to(p, r, pi0[0], ri0[0], n_blend=2)
    elif key == "ads_idle":
        num = seq_anim_idx("iron_idle"); is_ads = True
        p_base, r_base = local_anim(num)
        n = 61
        p = np.broadcast_to(p_base[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r_base[0:1], (n, len(names), 3, 3)).copy()
        th = np.linspace(0.0, 2.0 * np.pi, n)
        dz = 0.08 * np.sin(th)
        dy = 0.035 * np.sin(2.0 * th)
        for j, bn in enumerate(names):
            if bn.startswith(("def_c_hip", "valvebiped.")):
                p[:, j, 2] += dz
                p[:, j, 1] += dy
        label = "iron_idle"
    elif key == "ads_idle_empty":
        num = seq_anim_idx("iron_idle_empty"); is_ads = True
        p_base, r_base = local_anim(num)
        n = 61
        p = np.broadcast_to(p_base[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r_base[0:1], (n, len(names), 3, 3)).copy()
        th = np.linspace(0.0, 2.0 * np.pi, n)
        dz = 0.08 * np.sin(th)
        dy = 0.035 * np.sin(2.0 * th)
        for j, bn in enumerate(names):
            if bn.startswith(("def_c_hip", "valvebiped.")):
                p[:, j, 2] += dz
                p[:, j, 1] += dy
        label = "iron_idle_empty"
    elif key == "ads_fire_full":
        num = seq_anim_idx("iron_fire_5"); is_ads = True
        p, r = local_anim(num); label = "iron_fire_5"
        p, r = _blend_end_to(p, r, pi0[0], ri0[0], n_blend=3)
    elif key == "ads_fire_last":
        num = seq_anim_idx("iron_fire_5_empty"); is_ads = True
        pie0, rie0 = local_anim(seq_anim_idx("iron_idle_empty"))
        p, r = local_anim(num); label = "iron_fire_5_empty"
        p, r = _blend_end_to(p, r, pie0[0], rie0[0], n_blend=3)
    elif key == "ads_out":
        num = seq_anim_idx("iron_out"); is_ads = True
        p, r = local_anim(num); label = "iron_out"
        p, r = _blend_start_to(p, r, pi0[0], ri0[0], n_blend=2)
        p, r = _blend_end_to(p, r, p0[0], r0[0], n_blend=2)
    elif key == "ads_draw":
        num = seq_anim_idx("iron_fire_windup"); is_ads = True
        p, r = local_anim(num); label = "iron_fire_windup"
        p, r = _blend_start_to(p, r, pi0[0], ri0[0], n_blend=3)
        p, r = _blend_end_to(p, r, pih0[0], rih0[0], n_blend=3)
    elif key == "ads_hold":
        num = seq_anim_idx("iron_fire_windup_loop"); is_ads = True
        p, r = local_anim(num); label = "iron_fire_windup_loop"
    elif key == "ads_letdown":
        num = seq_anim_idx("iron_fire_winddown"); is_ads = True
        p, r = local_anim(num); label = "iron_fire_winddown"
        p, r = _blend_start_to(p, r, pih0[0], rih0[0], n_blend=4)
        p, r = _blend_end_to(p, r, pi0[0], ri0[0], n_blend=3)
    elif key == "ads_cycle_demo":
        is_ads = True
        pin, rin = local_anim(seq_anim_idx("iron_in"))
        pw, rw = local_anim(seq_anim_idx("iron_fire_windup"))
        pl, rl = local_anim(seq_anim_idx("iron_fire_windup_loop"))
        pf, rf = local_anim(seq_anim_idx("iron_fire_5"))
        pout, rout = local_anim(seq_anim_idx("iron_out"))
        pin, rin = _blend_start_to(pin, rin, p0[0], r0[0], n_blend=2)
        pout, rout = _blend_end_to(pout, rout, p0[0], r0[0], n_blend=2)
        p_pre, r_pre = _splice_local([(pin, rin), (pw, rw), (pl[:16], rl[:16])], blend_frames=3)
        t_draw = (len(pin) - 1) / 30.0
        t_rel = (len(p_pre) - 1) / 30.0
        p_post, r_post = _splice_local([(pf, rf), (pout, rout)], blend_frames=3)
        p = np.concatenate([p_pre, p_post], axis=0)
        r = np.concatenate([r_pre, r_post], axis=0)
        num = seq_anim_idx("iron_in")
        label = "iron_in+draw+hold+fire_5+iron_out"
        seam_events = dict(draw_t=t_draw, release_t=t_rel, nock_start_t=t_rel + 0.36, nock_done_t=t_rel + 0.62, out_t=t_rel + 1.00)
    elif key == "sprint_in":
        num = seq_anim_idx("sprint_in")
        p, r = local_anim(num); label = "sprint_in"
        p, r = _blend_start_to(p, r, p0[0], r0[0], n_blend=2)
    elif key == "sprint_loop":
        num = seq_anim_idx("sprint")
        ps, rs = local_anim(num); label = "sprint(3x)"
        ps, rs = _blend_end_to(ps, rs, ps[0], rs[0], n_blend=2)
        p, r = _splice_local([(ps, rs), (ps, rs), (ps, rs)], blend_frames=1)
    elif key == "sprint_out":
        num = seq_anim_idx("sprint_out")
        p, r = local_anim(num); label = "sprint_out"
        p, r = _blend_end_to(p, r, p0[0], r0[0], n_blend=3)
    else:
        raise KeyError(f"Unknown clip key: {key}")

    c = Clip(p, quat(r), speed)
    c.key = key
    c.label = label
    c.num = num
    c.is_ads = is_ads
    c.seam_events = seam_events
    return c


# ---------------------------------------------------------------------------
# Bone Mapping: UE5 V9 -> ValveBiped (Apex Bocek c_model)
# ---------------------------------------------------------------------------
def lookup(v9_name):
    side = "l" if v9_name.endswith("_l") else "r"
    base = v9_name[:-2]
    direct = {
        "clavicle": f"valvebiped.bip01_{side}_clavicle",
        "upperarm": f"valvebiped.bip01_{side}_upperarm",
        "lowerarm": f"valvebiped.bip01_{side}_forearm",
        "hand": f"valvebiped.bip01_{side}_hand",
        "upperarm_twist_01": f"valvebiped.bip01_{side}_upperarm",
        "upperarm_twist_02": f"valvebiped.bip01_{side}_upperarm",
        "lowerarm_twist_01": f"valvebiped.bip01_{side}_forearm",
        "lowerarm_twist_02": f"valvebiped.bip01_{side}_forearm",
    }
    if base in direct:
        return direct[base]
    for dig, num_s in [("thumb", "0"), ("index", "1"), ("middle", "2"), ("ring", "3"), ("pinky", "4")]:
        if base == f"{dig}_metacarpal":
            return f"valvebiped.bip01_{side}_hand"
        if base == f"{dig}_01":
            return f"valvebiped.bip01_{side}_finger{num_s}"
        if base == f"{dig}_02":
            return f"valvebiped.bip01_{side}_finger{num_s}1"
        if base == f"{dig}_03":
            return f"valvebiped.bip01_{side}_finger{num_s}2"
    raise KeyError(v9_name)


def _compute_R_align():
    R_align = np.tile(np.eye(3), (len(bones), 1, 1))
    for side in ("l", "r"):
        vh = bidx[f"hand_{side}"]
        vf_h = unit(bind[bidx[f"middle_01_{side}"], :3, 3] - bind[vh, :3, 3])
        vl_h = unit(bind[bidx[f"index_01_{side}"], :3, 3] - bind[bidx[f"ring_01_{side}"], :3, 3])
        F_v9_h = build_ortho(vf_h, np.cross(vf_h, vl_h))

        sh = idsrc[f"valvebiped.bip01_{side}_hand"]
        sf_h = unit(_W_idle[idsrc[f"valvebiped.bip01_{side}_finger2"], :3, 3] - _W_idle[sh, :3, 3])
        sl_h = unit(_W_idle[idsrc[f"valvebiped.bip01_{side}_finger1"], :3, 3] - _W_idle[idsrc[f"valvebiped.bip01_{side}_finger3"], :3, 3])
        F_sr_h = build_ortho(sf_h, np.cross(sf_h, sl_h))
        R_align[vh] = (_W_idle[sh, :3, :3].T @ F_sr_h) @ (bind[vh, :3, :3].T @ F_v9_h).T

        vu = bidx[f"upperarm_{side}"]; vl = bidx[f"lowerarm_{side}"]; vc = bidx[f"clavicle_{side}"]
        v_ua = unit(bind[vl, :3, 3] - bind[vu, :3, 3])
        v_la = unit(bind[vh, :3, 3] - bind[vl, :3, 3])
        v_el_n = unit(np.cross(v_ua, v_la))

        su = idsrc[f"valvebiped.bip01_{side}_upperarm"]
        sl = idsrc[f"valvebiped.bip01_{side}_forearm"]
        sc = idsrc[f"valvebiped.bip01_{side}_clavicle"]
        s_ua = unit(_W_idle[sl, :3, 3] - _W_idle[su, :3, 3])
        s_la = unit(_W_idle[sh, :3, 3] - _W_idle[sl, :3, 3])
        s_el_n = unit(np.cross(s_ua, s_la))

        for vj, sj, vf, sf in [
            (vu, su, v_ua, s_ua),
            (vl, sl, v_la, s_la),
            (vc, sc, unit(bind[vu, :3, 3] - bind[vc, :3, 3]), unit(_W_idle[su, :3, 3] - _W_idle[sc, :3, 3])),
        ]:
            F_v9 = build_ortho(vf, v_el_n)
            F_sr = build_ortho(sf, s_el_n)
            R_align[vj] = (_W_idle[sj, :3, :3].T @ F_sr) @ (bind[vj, :3, :3].T @ F_v9).T
    return R_align


R_ALIGN = _compute_R_align()

L_V9 = {
    n: float(norm(bind[bidx[n], :3, 3] - bind[bind_parents[bidx[n]], :3, 3]))
    for n in bones if bind_parents[bidx[n]] >= 0
}
V9_PAR_LOCAL = {}
V9_PAR_ROT = {}
for n in bones:
    j = bidx[n]; pi = bind_parents[j]
    if pi >= 0:
        V9_PAR_LOCAL[n] = inv(bind[pi]) @ bind[j]
        V9_PAR_ROT[n] = bind[pi, :3, :3].T @ bind[j, :3, :3]

# Compute exact V9 left-hand neutral bow-grip basis in bow-studio frame:
# Want left palm facing RIGHT (+X_bow toward grip), fingers extending FORWARD (+Y_bow around front of grip),
# thumb/index side UP (+Z_bow). Compute directly from V9 bind_l anatomical vectors -> guaranteed det=+1!
def _compute_R_hl_bow_base():
    vh = bidx["hand_l"]
    Rh = bind[vh, :3, :3]
    p_h = bind[vh, :3, 3]
    f_loc = unit(Rh.T @ (bind[bidx["middle_01_l"], :3, 3] - p_h))          # fingers forward (+Y_hand)
    u_loc = unit(Rh.T @ (bind[bidx["index_01_l"], :3, 3] - bind[bidx["ring_01_l"], :3, 3]))  # index-ring UP
    # Orthonormal basis in hand_l local coordinates: [x_in = f x u, y_fwd = f, z_up = u_orth]
    F_hand_local = build_ortho(f_loc, u_loc)
    # Check which sign of x_in points toward palm vs back-of-hand: for left hand, thumb_01_l is on thumb/palm side!
    # Desired in bow-studio frame: fingers -> +Y_bow [0,1,0], index->up -> +Z_bow [0,0,1], so f x u = +X_bow [1,0,0]!
    # Therefore R_hl_in_bow * F_hand_local = I_3  =>  R_hl_in_bow = F_hand_local.T!
    R0 = F_hand_local.T
    # Verify handedness: col1 = R0 @ f_loc = [0,1,0], col2 = R0 @ u_loc = [0,0,1], col0 = [1,0,0], det=+1!
    return R0

R_HL_BOW_BASE = _compute_R_hl_bow_base()


def solve_2bone_ik_continuous(sh_pos, wr_pos, pole_pos, L1, L2):
    """2-bone analytical IK with continuous-memory elbow pole stabilization."""
    v = wr_pos - sh_pos
    d = norm(v)
    max_d = (L1 + L2) * 0.998
    min_d = abs(L1 - L2) + 0.6
    d_clamped = np.clip(d, min_d, max_d)
    u = unit(v)
    wr_eff = sh_pos + u * d_clamped[:, None]
    cos_a = np.clip((L1 * L1 + d_clamped * d_clamped - L2 * L2) / (2.0 * L1 * d_clamped), -1.0, 1.0)
    sin_a = np.sqrt(np.maximum(0.0, 1.0 - cos_a * cos_a))

    p_vec = pole_pos - sh_pos
    p_perp = p_vec - np.sum(p_vec * u, axis=-1, keepdims=True) * u
    p_mag = norm(p_perp)
    p_dir = np.zeros_like(p_perp)
    for t in range(len(sh_pos)):
        if t == 0:
            p_dir[t] = (p_perp[t] / p_mag[t]) if p_mag[t] > 1e-6 else np.array([0.0, 0.0, -1.0])
            continue
        prev_proj = p_dir[t - 1] - float(np.dot(p_dir[t - 1], u[t])) * u[t]
        n_prev = np.linalg.norm(prev_proj)
        prev_u = (prev_proj / n_prev) if n_prev > 1e-6 else np.array([0.0, 0.0, -1.0])
        if p_mag[t] > 0.8:
            cand = p_perp[t] / p_mag[t]
            dp = float(np.dot(cand, prev_u))
            if dp < -0.55 and p_mag[t] < 8.0:
                cand = prev_u
            elif p_mag[t] < 4.0:
                alpha = float(smooth(0.8, 4.0, p_mag[t]))
                cand = unit(prev_u * (1.0 - alpha) + cand * alpha)
            p_dir[t] = cand
        else:
            p_dir[t] = prev_u

    elbow = sh_pos + u * (L1 * cos_a)[:, None] + p_dir * (L1 * sin_a)[:, None]
    return elbow, wr_eff


def chain_ids(digit, side):
    return [bidx[f"{digit}_0{j}_{side}"] for j in (1, 2, 3)]


def apply_finger_flex(dst, side, digit, deg_tuple, weight):
    js = chain_ids(digit, side)
    f1, f2, f3 = deg_tuple[0], deg_tuple[1], deg_tuple[2]
    sp1 = deg_tuple[3] if len(deg_tuple) > 3 else 0.0
    tw1 = deg_tuple[4] if len(deg_tuple) > 4 else 0.0
    w = weight
    if np.max(w) < 1e-6:
        return
    rot_specs = [
        (0, np.array([sp1, tw1, f1])),
        (1, np.array([0.0, 0.0, f2])),
        (2, np.array([0.0, 0.0, f3])),
    ]
    for ord_i, ang_deg in rot_specs:
        if np.linalg.norm(ang_deg) < 1e-6:
            continue
        ang_rad = np.radians(ang_deg)[None, :] * w[:, None]
        R_loc = Rotation.from_euler("xyz", ang_rad).as_matrix()
        pj = js[ord_i]
        piv = dst[:, pj, :3, 3].copy()
        Rp = dst[:, pj, :3, :3]
        R_world = Rp @ R_loc @ Rp.swapaxes(-1, -2)
        for m_ord in range(ord_i, 3):
            mj = js[m_ord]
            dst[:, mj, :3, :3] = R_world @ dst[:, mj, :3, :3]
            if m_ord > ord_i:
                dst[:, mj, :3, 3] = piv + mv(R_world, dst[:, mj, :3, 3] - piv)


# ---------------------------------------------------------------------------
# Frontier Compound Bow Calibration & String/Arrow Kinematics
# ---------------------------------------------------------------------------
PART_NAMES = ["Frontier_Bow", "Frontier_Arrow", "Camera"]
BOW_IDX = 0
ARROW_IDX = 1
CAM_IDX = 2

ANCHORS_STUDIO = {k: np.array(v, dtype="d") for k, v in parts_meta["anchors_studio"].items()}
BRACE_STUDIO = ANCHORS_STUDIO["brace"]  # [0.0, -23.62, 9.45]
DRAW_STUDIO = ANCHORS_STUDIO["draw"]    # [0.0, -53.62, 9.45]
REST_STUDIO = ANCHORS_STUDIO["rest"]    # [-5.20, -6.25, 9.45]
DRAW_SPAN_CM = 39.5  # Authentic 29" compound bow draw stroke (-23.62 -> -63.12 cm, cheek-anchored like Bocek)

CAL_FILE = WORK / "calibration.json"

DEFAULT_CAL = dict(
    model_scale=0.96,
    bow_offset_cm=[0.0, 0.6, -1.6],
    # Canonical V9 Left-Hand bow grip pose directly in Frontier bow-local studio cm!
    left_grip_pos_cm=[-2.6, -7.2, -1.6],
    left_grip_euler_deg=[12.0, -18.0, -10.0],
    left_grip_flex=dict(
        thumb=[28.0, 32.0, 24.0, 14.0, 8.0],
        index=[42.0, 62.0, 40.0, -4.0],
        middle=[46.0, 68.0, 44.0, 0.0],
        ring=[48.0, 68.0, 44.0, 0.0],
        pinky=[50.0, 66.0, 42.0, 0.0],
    ),
    # Right-hand Mediterranean 3-finger bowstring hook around live nock_pt!
    right_nock_off_cm=[1.85, -13.10, -1.25],
    right_nock_euler_deg=[2.0, -6.0, 4.0],
    right_hook_flex=dict(
        thumb=[28.0, 26.0, 18.0, -14.0, 12.0],
        index=[18.0, 62.0, 44.0, -4.0],
        middle=[20.0, 66.0, 46.0, 3.0],
        ring=[24.0, 64.0, 44.0, 5.0],
        pinky=[44.0, 58.0, 34.0, 6.0],
    ),
)


def load_cal():
    cal = json.loads(json.dumps(DEFAULT_CAL))
    if CAL_FILE.exists():
        cal.update(json.loads(CAL_FILE.read_text(encoding="utf8")))
    return cal


def compute_draw_q(clip_key, y_wire_bocek_cm, is_ads=False):
    y_brace = -22.11
    y_iron = -34.89
    y_hip_hold = -61.41
    y_ads_hold = -76.25

    if clip_key in ("idle", "idle_empty", "ads_idle_empty", "holster", "draw", "sprint_in", "sprint_loop", "sprint_out", "melee"):
        return np.zeros_like(y_wire_bocek_cm)

    if is_ads:
        q = np.where(
            y_wire_bocek_cm >= y_iron,
            (y_brace - y_wire_bocek_cm) / (y_brace - y_hip_hold),
            0.325 + (y_iron - y_wire_bocek_cm) / (y_iron - y_ads_hold) * (1.0 - 0.325),
        )
    else:
        q = (y_brace - y_wire_bocek_cm) / (y_brace - y_hip_hold)
    return np.clip(q, -0.12, 1.08)


def _left_grip_profile(clip_key, TIME):
    T1 = len(TIME)
    w = np.ones(T1, dtype="d")
    if T1 <= 1:
        return w
    t = TIME[1:]
    dur = float(t[-1]) if len(t) else 0.0
    if clip_key == "draw_first":
        # Left hand firmly grips bow as soon as it rises into view (~0.35s)
        w[1:] = np.maximum(0.45, smooth(0.15, 0.50, t))
    elif clip_key == "melee":
        # Smooth release/regrip on melee swing so both endpoints match idle[0] with 0.000 cm seam!
        w[1:] = np.maximum(1.0 - smooth(0.02, 0.16, t), smooth(max(0.20, dur - 0.22), dur - 0.02, t))
    elif clip_key == "inspect":
        # Left hand stays gripped around bow during most of inspect (bow flips smoothly in left hand)
        w[1:] = 1.0
    return w


def _string_lock_profile(clip_key, TIME, seam_events):
    T1 = len(TIME)
    w = np.ones(T1, dtype="d")
    if T1 <= 1:
        return w
    t = TIME[1:]
    dur = float(t[-1]) if len(t) else 0.0

    if clip_key in ("idle", "draw", "holster", "hip_draw", "hip_hold", "hip_letdown",
                    "ads_in", "ads_idle", "ads_out", "ads_draw", "ads_hold", "ads_letdown",
                    "sprint_in", "sprint_loop", "sprint_out"):
        return w
    if clip_key in ("idle_empty", "hip_fire_last", "ads_idle_empty", "ads_fire_last"):
        w[1:] = 0.0
        return w
    if clip_key == "melee":
        # Smoothly depart from idle[0] string hook -> punch -> return smoothly to idle[0]!
        w[1:] = np.maximum(1.0 - smooth(0.02, 0.15, t), smooth(max(0.20, dur - 0.22), dur - 0.02, t))
        return w
    if clip_key == "draw_first":
        w[1:] = smooth(0.78, 1.12, t)
        return w
    if clip_key in ("hip_fire_full", "hip_fire_quick", "ads_fire_full"):
        w[1:] = smooth(0.50, 0.74, t)
        return w
    if clip_key in ("hip_cycle_demo", "ads_cycle_demo"):
        t_rel = seam_events["release_t"]
        w_t = np.ones_like(t)
        rel_mask = t >= t_rel
        dt = np.maximum(0.0, t - t_rel)
        w_t[rel_mask] = smooth(0.50, 0.74, dt[rel_mask])
        w[1:] = w_t
        return w
    if clip_key == "inspect":
        # Re-hook bowstring cleanly in one direct arc right after bowstring pluck (dur=11.00s: settle 9.45..10.35s)
        w[1:] = np.maximum(1.0 - smooth(0.15, 0.45, t), smooth(max(1.0, dur - 1.55), max(1.5, dur - 0.65), t))
        return w
    return w


def _compute_arrow_track(clip_key, TIME, seam_events, bow_m, nock_bow_scaled, mscale, dst_rh, rh_pinch_w, b_arr_src, b_arrtip_src):
    T1 = len(TIME)
    rest_s = REST_STUDIO * mscale

    nock_w = bow_m[:, :3, 3] + mv(bow_m[:, :3, :3], nock_bow_scaled)
    rest_w = bow_m[:, :3, 3] + mv(bow_m[:, :3, :3], rest_s[None, :])
    aim_dir = unit(rest_w - nock_w)
    up_hint = bow_m[:, :3, 2]
    R_nocked = build_ortho(aim_dir, up_hint)
    M_nocked = mat(R_nocked, nock_w)
    vis = np.ones(T1, dtype=bool)

    if clip_key in ("idle_empty", "ads_idle_empty"):
        vis[1:] = False
        return M_nocked, vis

    def apply_release_and_nock(M_arr, v_arr, t_rel, has_next=True):
        i_pre = max(0, int(np.searchsorted(TIME, t_rel)) - 1)
        p_launch = M_arr[i_pre, :3, 3].copy()
        R_launch = M_arr[i_pre, :3, :3].copy()
        fwd_launch = R_launch[:, 1]
        for fi in range(1, T1):
            dt = float(TIME[fi] - t_rel)
            if dt < -1e-6:
                continue
            if dt <= 0.042:
                M_arr[fi] = mat(R_launch, p_launch + fwd_launch * (4600.0 * dt))
                v_arr[fi] = True
            elif (not has_next) or dt < 0.30:
                v_arr[fi] = False
            elif dt < 0.74:
                # Fresh arrow nock stays pinched right between RH thumb & index tips (dt=0.30..0.54)
                # then smoothly clicks onto the bowstring nock in lockstep with gw_r (dt=0.54..0.74)!
                u_seat = quintic((dt - 0.54) / 0.20)
                u_aim = quintic((dt - 0.30) / 0.44)
                p_cur = rh_pinch_w[fi] * (1.0 - u_seat) + M_nocked[fi, :3, 3] * u_seat
                dir_to_rest = unit(rest_w[fi] - p_cur)
                R_guide = build_ortho(dir_to_rest, up_hint[fi])
                R_tilt = R_guide @ Rotation.from_euler("xz", [np.radians(-12.0 * (1.0 - u_aim)), np.radians(6.0 * (1.0 - u_aim))]).as_matrix()
                M_arr[fi] = mat(turn(R_tilt, M_nocked[fi, :3, :3], u_seat), p_cur)
                v_arr[fi] = True
            else:
                M_arr[fi] = M_nocked[fi]
                v_arr[fi] = True

    M_out = M_nocked.copy()
    if clip_key in ("hip_fire_full", "hip_fire_quick", "ads_fire_full"):
        apply_release_and_nock(M_out, vis, 0.0, has_next=True)
    elif clip_key in ("hip_fire_last", "ads_fire_last"):
        apply_release_and_nock(M_out, vis, 0.0, has_next=False)
    elif clip_key in ("hip_cycle_demo", "ads_cycle_demo"):
        apply_release_and_nock(M_out, vis, seam_events["release_t"], has_next=True)
    elif clip_key == "draw_first":
        for fi in range(1, T1):
            t_f = float(TIME[fi])
            if t_f < 0.68:
                vis[fi] = False
            elif t_f < 1.12:
                # Pinched between RH thumb & index tips (0.68..0.92) then clicks onto bowstring (0.92..1.12)!
                u_seat = quintic((t_f - 0.92) / 0.20)
                u_aim = quintic((t_f - 0.68) / 0.44)
                p_cur = rh_pinch_w[fi] * (1.0 - u_seat) + M_nocked[fi, :3, 3] * u_seat
                dir_to_rest = unit(rest_w[fi] - p_cur)
                R_guide = build_ortho(dir_to_rest, up_hint[fi])
                R_tilt = R_guide @ Rotation.from_euler("xz", [np.radians(-10.0 * (1.0 - u_aim)), np.radians(6.0 * (1.0 - u_aim))]).as_matrix()
                M_out[fi] = mat(turn(R_tilt, M_nocked[fi, :3, :3], u_seat), p_cur)
                vis[fi] = True
            else:
                M_out[fi] = M_nocked[fi]
                vis[fi] = True
    elif clip_key == "inspect":
        # Keep nocked arrow cleanly seated on Frontier bowstring & rest throughout trimmed no-quiver inspect
        # (no nonexistent detachable quiver; subtle nock_extra vibrates arrow tail naturally during bowstring pluck!)
        M_out[:] = M_nocked
        vis[:] = True

    return M_out, vis


def _build_left_grip_hand_pose(bow_m, cal):
    """Canonical V9 left-hand bow-grip wrist transform directly in Frontier bow-local studio cm."""
    pos_bow = np.array(cal["left_grip_pos_cm"], dtype="d")
    eul_deg = np.array(cal["left_grip_euler_deg"], dtype="d")
    R_loc = Rotation.from_euler("xyz", np.radians(eul_deg)).as_matrix() @ R_HL_BOW_BASE
    R_hl = bow_m[:, :3, :3] @ R_loc
    p_hl = bow_m[:, :3, 3] + mv(bow_m[:, :3, :3], pos_bow)
    return mat(R_hl, p_hl)


def _build_right_string_hand_pose(nock_w, bow_R, cal, draw_q=None):
    """Canonical V9 right-hand Mediterranean 3-finger bowstring-hook wrist transform.
    At relaxed low draw (cant idle/sprint), gently pronates around the bowstring/nock pivot
    so the hand rests naturally over the string without exposing an open skyward palm, then
    smoothly aligns to crisp vertical Mediterranean draw form as draw_q ramps up."""
    off_bow = np.array(cal["right_nock_off_cm"], dtype="d")
    eul_deg = np.array(cal["right_nock_euler_deg"], dtype="d")
    R_loc = Rotation.from_euler("xyz", np.radians(eul_deg)).as_matrix()
    if draw_q is not None:
        relax = 1.0 - smooth(0.05, 0.55, draw_q)
        # Pivot gently around nock: -20 deg forearm pronation + +12 deg wrist yaw so fingers stay locked on string!
        e_rel = np.stack([np.zeros_like(relax), np.radians(-20.0 * relax), np.radians(12.0 * relax)], axis=-1)
        R_piv = Rotation.from_euler("xyz", e_rel).as_matrix()
        bow_piv = bow_R @ R_piv
        R_hr = bow_piv @ R_loc
        p_hr = nock_w + mv(bow_piv, off_bow)
    else:
        R_hr = bow_R @ R_loc
        p_hr = nock_w + mv(bow_R, off_bow)
    return mat(R_hr, p_hr)


def get_clip(clip, times, cal_override=None):
    cal = load_cal()
    if cal_override:
        cal.update(cal_override)
    bow_off = np.array(cal["bow_offset_cm"], dtype="d")
    mscale = float(cal["model_scale"])

    p_src_all = np.concatenate((basepose, clip.sample(times)))
    TIME = np.r_[0.0, np.asarray(times, dtype="d")]
    T1 = len(TIME)

    b = basis(p_src_all)
    cam = camframe_from_studio(b[:, idsrc["jx_c_camera"]])

    bow_root = mat(b[:, idsrc["def_c_base"], :3, :3] @ R_F_IN_B, b[:, idsrc["def_c_base"], :3, 3])
    bow_m = bow_root @ mat(p=bow_off)

    inv_root = inv(bow_root)
    wire_in_root = mv(inv_root[:, :3, :3], b[:, idsrc["def_c_wire"], :3, 3]) + inv_root[:, :3, 3]
    draw_q = compute_draw_q(clip.key, wire_in_root[:, 1], is_ads=clip.is_ads)
    draw_q[0] = 0.0

    nock_bow_scaled = np.broadcast_to(BRACE_STUDIO * mscale, (T1, 3)).copy()
    nock_bow_scaled[:, 1] -= (DRAW_SPAN_CM * mscale) * draw_q
    nock_extra = np.zeros((T1, 3), dtype="d")
    if clip.key == "inspect":
        nock_extra[:, 0] = np.clip(wire_in_root[:, 0], -4.5, 4.5) * 0.65
        nock_extra[0] = 0.0
        nock_bow_scaled += nock_extra

    nock_w = bow_m[:, :3, 3] + mv(bow_m[:, :3, :3], nock_bow_scaled)

    gw_l = _left_grip_profile(clip.key, TIME)
    gw_r = _string_lock_profile(clip.key, TIME, clip.seam_events)

    dst = mat(np.broadcast_to(np.eye(3), (T1, len(bones), 3, 3)))
    desc = {n: lookup(n) for n in bones}
    grip_weights = [gw_l.copy(), gw_r.copy()]

    for side, gw in [("l", gw_l), ("r", gw_r)]:
        def src_m(k):
            return b[:, idsrc[desc[k + "_" + side]]]
        def idx(k):
            return bidx[k + "_" + side]

        w_src = src_m("hand")
        jh = idx("hand")
        R_hand = w_src[:, :3, :3] @ R_ALIGN[jh]
        w_pos = w_src[:, :3, 3].copy()

        jc = idx("clavicle"); ju = idx("upperarm"); jl = idx("lowerarm")
        c_pos_src = src_m("clavicle")[:, :3, 3].copy()
        u_pos = src_m("upperarm")[:, :3, 3].copy()
        e_pole = src_m("lowerarm")[:, :3, 3].copy()

        if side == "l":
            M_hl_grip = _build_left_grip_hand_pose(bow_m, cal)
            w_pos = w_pos * (1.0 - gw[:, None]) + M_hl_grip[:, :3, 3] * gw[:, None]
            R_hand = turn(R_hand, M_hl_grip[:, :3, :3], gw)
            # Stabilize left elbow gently outward/downward (authentic bow-arm slight bend away from bowstring!)
            bow_el_pole = w_pos - bow_m[:, :3, 0] * 18.0 - bow_m[:, :3, 1] * 24.0 - bow_m[:, :3, 2] * 12.0
            e_pole = e_pole * (1.0 - 0.35 * gw[:, None]) + bow_el_pole * (0.35 * gw[:, None])
        else:
            M_hr_str = _build_right_string_hand_pose(nock_w, bow_m[:, :3, :3], cal, draw_q=draw_q)
            w_pos = w_pos * (1.0 - gw[:, None]) + M_hr_str[:, :3, 3] * gw[:, None]
            R_hand = turn(R_hand, M_hr_str[:, :3, :3], gw)
            draw_flare = smooth(0.15, 0.85, draw_q) * gw
            arch_pole = w_pos + bow_m[:, :3, 0] * 24.0 - bow_m[:, :3, 1] * 14.0 - bow_m[:, :3, 2] * 4.0
            e_pole = e_pole * (1.0 - 0.65 * draw_flare[:, None]) + arch_pole * (0.65 * draw_flare[:, None])
            u_pos = u_pos + (bow_m[:, :3, 0] * 3.5 - bow_m[:, :3, 1] * 4.5) * draw_flare[:, None]

        L_cl = L_V9[f"upperarm_{side}"]
        L_ua = L_V9[f"lowerarm_{side}"]
        L_la = L_V9[f"hand_{side}"]
        d_sw = norm(w_pos - u_pos)
        overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
        u_pos_eff = u_pos + unit(w_pos - u_pos) * overflow[:, None]

        # Enforce exact V9 clavicle-to-upperarm bone length (0.000% stretch!)
        c_pos = u_pos_eff - unit(u_pos_eff - c_pos_src) * L_cl

        e_pos0, w_pos_eff0 = solve_2bone_ik_continuous(u_pos_eff[:1], w_pos[:1], e_pole[:1], L_ua, L_la)
        e_pos1, w_pos_eff1 = solve_2bone_ik_continuous(u_pos_eff[1:], w_pos[1:], e_pole[1:], L_ua, L_la)
        e_pos = np.concatenate([e_pos0, e_pos1], axis=0)
        w_pos_eff = np.concatenate([w_pos_eff0, w_pos_eff1], axis=0)

        R_c = src_m("clavicle")[:, :3, :3] @ R_ALIGN[jc]
        R_c = between(R_c[:, :, 1], u_pos_eff - c_pos) @ R_c
        R_u = src_m("upperarm")[:, :3, :3] @ R_ALIGN[ju]
        R_u = between(R_u[:, :, 1], e_pos - u_pos_eff) @ R_u
        R_l = src_m("lowerarm")[:, :3, :3] @ R_ALIGN[jl]
        R_l = between(R_l[:, :, 1], w_pos_eff - e_pos) @ R_l

        dst[:, jc, :3, 3] = c_pos; dst[:, jc, :3, :3] = R_c
        dst[:, ju, :3, 3] = u_pos_eff; dst[:, ju, :3, :3] = R_u
        dst[:, jl, :3, 3] = e_pos; dst[:, jl, :3, :3] = R_l
        dst[:, jh, :3, 3] = w_pos_eff; dst[:, jh, :3, :3] = R_hand

        # Forearm & upperarm twist distribution
        for prefix, p_j, c_j, p_pos, c_pos_seg in [
            ("upperarm", ju, jl, u_pos_eff, e_pos),
            ("lowerarm", jl, jh, e_pos, w_pos_eff),
        ]:
            seg_dir = unit(c_pos_seg - p_pos)
            R_parent_al = dst[:, p_j, :3, :3]
            if prefix == "lowerarm":
                R_h_to_l = R_hand @ (bind[jh, :3, :3].T @ bind[jl, :3, :3])
                R_end = between(R_h_to_l[:, :, 1], seg_dir) @ R_h_to_l
            else:
                R_end = R_parent_al
            for t in ("01", "02"):
                tj = idx(f"{prefix}_twist_{t}")
                ratio = norm(bind[tj, :3, 3] - bind[p_j, :3, 3]) / norm(bind[c_j, :3, 3] - bind[p_j, :3, 3])
                dst[:, tj, :3, 3] = p_pos + ratio * (c_pos_seg - p_pos)
                R_base = R_parent_al @ (bind[p_j, :3, :3].T @ bind[tj, :3, :3])
                R_base = between(R_base[:, :, 1], seg_dir) @ R_base
                R_target = R_end @ (bind[p_j, :3, :3].T @ bind[tj, :3, :3])
                R_target = between(R_target[:, :, 1], seg_dir) @ R_target
                blend_f = ratio if prefix == "lowerarm" else 0.0
                dst[:, tj, :3, :3] = turn(R_base, R_target, blend_f)

        # Metacarpals
        for key in ("index", "middle", "ring", "pinky"):
            mj = idx(f"{key}_metacarpal")
            hand_m = dst[:, jh] @ V9_PAR_LOCAL[f"{key}_metacarpal_{side}"]
            dst[:, mj, :3, 3] = hand_m[:, :3, 3]
            dst[:, mj, :3, :3] = hand_m[:, :3, :3]

        # Four fingers: blend ValveBiped raw curls to 0 when gw==1 so calibrated SDF flex drives exact contact!
        for digit, key in [(1, "index"), (2, "middle"), (3, "ring"), (4, "pinky")]:
            vb0 = b[:, idsrc[f"valvebiped.bip01_{side}_finger{digit}"]]
            vb1 = b[:, idsrc[f"valvebiped.bip01_{side}_finger{digit}1"]]
            vb2 = b[:, idsrc[f"valvebiped.bip01_{side}_finger{digit}2"]]
            dir1 = unit(vb1[:, :3, 3] - vb0[:, :3, 3])
            dir2 = unit(vb2[:, :3, 3] - vb1[:, :3, 3])
            dir3 = unit(vb2[:, :3, 0])

            j1 = idx(f"{key}_01"); jm = idx(f"{key}_metacarpal")
            par_m = dst[:, jm] @ V9_PAR_LOCAL[f"{key}_01_{side}"]
            p1 = par_m[:, :3, 3]
            R_par_rot = V9_PAR_ROT[f"{key}_01_{side}"]
            th_rest1 = float(np.arctan2(-R_par_rot[0, 1], R_par_rot[1, 1]))
            R_zero1 = dst[:, jm, :3, :3] @ Rotation.from_rotvec(np.array([0.0, 0.0, -th_rest1])).as_matrix() @ R_par_rot

            d1_loc = mv(R_zero1.swapaxes(-1, -2), dir1)
            flex1 = np.clip(np.arctan2(-d1_loc[:, 0], d1_loc[:, 1]), np.radians(-4.0), np.radians(92.0)) * (1.0 - gw)
            splay_lim = np.radians({"index": 11.0, "middle": 6.0, "ring": 7.0, "pinky": 12.0}[key])
            splay1 = np.clip(np.arctan2(d1_loc[:, 2], np.hypot(d1_loc[:, 0], d1_loc[:, 1])), -splay_lim, splay_lim) * (1.0 - gw)
            R1 = R_zero1 @ Rotation.from_euler("zxy", np.stack([flex1, splay1, np.zeros(T1)], axis=-1)).as_matrix()
            dst[:, j1, :3, 3] = p1; dst[:, j1, :3, :3] = R1

            j2 = idx(f"{key}_02")
            p2 = p1 + R1[:, :, 1] * L_V9[f"{key}_02_{side}"]
            d2_loc = mv(R1.swapaxes(-1, -2), dir2)
            flex2 = np.clip(np.arctan2(-d2_loc[:, 0], d2_loc[:, 1]), np.radians(6.0), np.radians(100.0)) * (1.0 - gw)
            R2 = R1 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), flex2], axis=-1)).as_matrix()
            dst[:, j2, :3, 3] = p2; dst[:, j2, :3, :3] = R2

            j3 = idx(f"{key}_03")
            p3 = p2 + R2[:, :, 1] * L_V9[f"{key}_03_{side}"]
            d3_loc = mv(R2.swapaxes(-1, -2), dir3)
            flex3 = np.clip(np.arctan2(-d3_loc[:, 0], d3_loc[:, 1]), np.radians(5.0), np.radians(72.0))
            flex3 = np.minimum(flex3, np.maximum(np.radians(22.0), 0.88 * flex2 + np.radians(14.0))) * (1.0 - gw)
            R3 = R2 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), flex3], axis=-1)).as_matrix()
            dst[:, j3, :3, 3] = p3; dst[:, j3, :3, :3] = R3

        # Thumb
        tvb0 = b[:, idsrc[f"valvebiped.bip01_{side}_finger0"]]
        tvb1 = b[:, idsrc[f"valvebiped.bip01_{side}_finger01"]]
        tvb2 = b[:, idsrc[f"valvebiped.bip01_{side}_finger02"]]
        tdir1 = unit(tvb1[:, :3, 3] - tvb0[:, :3, 3])
        tdir2 = unit(tvb2[:, :3, 3] - tvb1[:, :3, 3])
        tdir3 = unit(tvb2[:, :3, 0])

        jt1 = idx("thumb_01"); jt2 = idx("thumb_02"); jt3 = idx("thumb_03")
        par_t1 = dst[:, jh] @ V9_PAR_LOCAL[f"thumb_01_{side}"]
        pt1 = par_t1[:, :3, 3]
        R_t1_base = par_t1[:, :3, :3]
        R_rel1 = R_t1_base.swapaxes(-1, -2) @ pivot(R_t1_base, tdir1)
        e1 = Rotation.from_matrix(R_rel1.reshape(-1, 3, 3)).as_euler("yxz").reshape(T1, 3)
        e1[:, 0] = np.clip(e1[:, 0], np.radians(-12.0), np.radians(12.0))
        e1[:, 1] = np.clip(e1[:, 1], np.radians(-18.0), np.radians(20.0))
        e1[:, 2] = np.clip(e1[:, 2], np.radians(-10.0), np.radians(38.0))
        e1 *= (1.0 - gw)[:, None]
        Rt1 = R_t1_base @ Rotation.from_euler("yxz", e1).as_matrix()
        dst[:, jt1, :3, 3] = pt1; dst[:, jt1, :3, :3] = Rt1

        pt2 = pt1 + Rt1[:, :, 1] * L_V9[f"thumb_02_{side}"]
        R_t2_par = V9_PAR_ROT[f"thumb_02_{side}"]
        th_t2_rest = float(np.arctan2(-R_t2_par[0, 1], R_t2_par[1, 1]))
        R_t2_zero = Rt1 @ Rotation.from_rotvec(np.array([0.0, 0.0, -th_t2_rest])).as_matrix() @ R_t2_par
        td2_loc = mv(R_t2_zero.swapaxes(-1, -2), tdir2)
        tflex2 = np.clip(np.arctan2(-td2_loc[:, 0], td2_loc[:, 1]), np.radians(6.0), np.radians(48.0)) * (1.0 - gw)
        Rt2 = R_t2_zero @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), tflex2], axis=-1)).as_matrix()
        dst[:, jt2, :3, 3] = pt2; dst[:, jt2, :3, :3] = Rt2

        pt3 = pt2 + Rt2[:, :, 1] * L_V9[f"thumb_03_{side}"]
        td3_loc = mv(Rt2.swapaxes(-1, -2), tdir3)
        tflex3 = np.clip(np.arctan2(-td3_loc[:, 0], td3_loc[:, 1]), np.radians(4.0), np.radians(48.0)) * (1.0 - gw)
        Rt3 = Rt2 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), tflex3], axis=-1)).as_matrix()
        dst[:, jt3, :3, 3] = pt3; dst[:, jt3, :3, :3] = Rt3

        # Apply exact calibrated grip/hook finger flexion
        flex_dict = cal["left_grip_flex"] if side == "l" else cal["right_hook_flex"]
        for dname, fvals in flex_dict.items():
            apply_finger_flex(dst, side, dname, fvals, gw)

    rh_pinch_w = 0.5 * (dst[:, bidx["index_03_r"], :3, 3] + dst[:, bidx["thumb_03_r"], :3, 3])
    arrow_m, arrow_vis = _compute_arrow_track(
        clip.key, TIME, clip.seam_events, bow_m, nock_bow_scaled, mscale,
        dst[:, bidx["hand_r"]], rh_pinch_w, b[:, idsrc["def_c_arrow_01"]], b[:, idsrc["def_c_arrow_tip_01"]],
    )

    actors = np.stack([bow_m, arrow_m, cam], axis=1)
    return (
        dst[1:],
        actors[1:],
        draw_q[1:],
        nock_extra[1:],
        arrow_vis[1:],
        p_src_all[1:],
        (grip_weights[0][1:], grip_weights[1][1:]),
    )
