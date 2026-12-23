"""QJB-201 Wave 2 Multi-Source MW19 R6 -> True UE5 V9 Open-Hand Bare Arms Solver (2026-12-22).
Sources (read-only in-place from local GMA 3258297368):
  1. Primary Compact LMG Source (`c_lmg_finn.mdl`): NO carry handle, short forward feed cover (j_receiverlid),
     bottom soft belt pouch + left-side 11-cell belt (j_mag1 + j_bullet01..011), authentic MW19 locomotion/combat/bipod/cloth reload.
  2. Curved Bottom Mag & 75-rd Circular Drum Source (`c_rif_ak47.mdl`): bottom curved 40-rd mag (`reload`, `reload_empty`)
     & 75-rd single circular bottom drum (`reload_drum`, `reload_empty_drum` w/ knockout drop + right-side bolt rack),
     C2-quintic rigidly bridged at 0.0000 cm into FiNN `idle[0]`!
Mechanisms (41 articulated parts + Camera = 42 actor matrices in dead-level cm: +X right, +Y forward, +Z up):
  - WPN_root (V7 Receiver + Fixed Rear Rail + Handguard w/ Dual CNC Side Rails + Fluted Barrel + V5 Delta Force Irons + Stock + Rear Grip)
  - LMG201_Cover (short forward feed cover hinged at [-0.08, 23.20, 6.98] cm, capped at 90 deg!)
  - LMG201_Charge (real right-lower-forward folding charging handle WPN_BoltCatch at [+3.86, 16.78, -4.05] cm!)
  - LMG201_Trigger, LMG201_BipodBase, LMG201_BipodLegA/B (forward-folded default, 88 deg deploy on bipod_in/out!)
  - LMG201_Mag40 / New_LMG201_Mag40 (40-rd bottom curved mag w/ brass witness windows)
  - LMG201_Drum75 / New_LMG201_Drum75 (75-rd circular bottom drum)
  - LMG201_Box / New_LMG201_Box (150-rd 1000D Cordura cloth pouch)
  - LMG201_Belt_00..13 / New_LMG201_Belt_00..13 (14 articulated 5.8x42mm left-feed belt cells!)
"""
from pathlib import Path
from functools import lru_cache
import os, sys, json
os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["OMP_NUM_THREADS"] = "4"
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
WORK = BASE / "Work" / HERE.name

DE50X_ART = Path(os.environ.get(
    "FPS_DE50X_ART_ROOT",
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleArt20261216"))
TARGET_DIR = DE50X_ART / "V9_Retarget_Base_A"
V9_NPZ_PATH = BASE / "Work/DE50XReview_R51_20261217/V9.npz"

meta = json.loads((TARGET_DIR / "Target.json").read_text(encoding="utf8"))
V = np.load(TARGET_DIR / "Recipe/surface.npz")
wts = V["weights"].astype("d")
bones = meta["bones"]
bidx = {n: i for i, n in enumerate(bones)}
bind_parents = [bidx[p] if p in bidx else -1 for p in meta["parents"]]

# True UE5 V9 open-hand rest mesh & anatomical skeleton
_V9_OPEN = np.load(BASE / "Work/DE50XViewStudy_R4_20261216/bind.npz", allow_pickle=True)
ref = (_V9_OPEN["positions"].astype("d") @ np.diag([1.0, -1.0, 1.0])).copy()
_bind_closed = np.array([meta["controls"][n]["rest"] for n in bones], dtype="d")
_dr_open = np.array(meta["rigid_corrections"], dtype="d")
bind = np.tile(np.eye(4), (len(bones), 1, 1))
bind[:, :3, 3] = np.array(meta["v9_bind_origins"], dtype="d")
bind[:, :3, :3] = _dr_open.swapaxes(-1, -2) @ _bind_closed[:, :3, :3]

F_v9 = np.load(V9_NPZ_PATH)
faces = F_v9["vi"][F_v9["tri"]]
parts_meta = json.loads((WORK / "parts_meta.json").read_text(encoding="utf8"))

# ---------------------------------------------------------------------------
# Linear algebra helpers
# ---------------------------------------------------------------------------
def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-10)

def mv(r, x):
    return np.einsum("...ij,...j->...i", r, x)

def norm(x):
    return np.linalg.norm(x, axis=-1)

def inv(x):
    return np.linalg.inv(x)

def mat(r=np.eye(3), p=np.zeros(3)):
    b = np.broadcast_shapes(np.shape(r)[:-2], np.shape(p)[:-1])
    a = np.broadcast_to(np.eye(4), b + (4, 4)).copy()
    a[..., :3, :3] = r
    a[..., :3, 3] = p
    return a

def mats(q):
    return Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(q.shape[:-1] + (3, 3))

def quat(r):
    return Rotation.from_matrix(r.reshape(-1, 3, 3)).as_quat().reshape(r.shape[:-2] + (4,))

def turn(a, b, u):
    rot = Rotation.from_matrix(b @ a.swapaxes(-1, -2)).as_rotvec()
    return Rotation.from_rotvec(rot * np.asarray(u)[..., None]).as_matrix() @ a

def between(x, y):
    x = unit(x); y = unit(y)
    z = np.cross(x, y)
    theta = np.arctan2(norm(z), np.sum(x * y, axis=-1))
    return Rotation.from_rotvec(unit(z) * theta[..., None]).as_matrix()

def pivot(r, axis):
    return between(r[..., :, 1], unit(axis)) @ r

def smooth(a, b, t):
    z = np.clip((t - a) / max(b - a, 1e-9), 0.0, 1.0)
    return z * z * (3.0 - 2.0 * z)

def quintic(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))

def win(t, a, b, c, d):
    return smooth(a, b, t) * (1.0 - smooth(c, d, t))

def build_ortho(fwd, ref_vec):
    y = unit(fwd)
    z = ref_vec - np.sum(ref_vec * y, axis=-1, keepdims=True) * y
    z = unit(z)
    x = unit(np.cross(y, z))
    return np.stack([x, y, z], axis=-1)

# ---------------------------------------------------------------------------
# Coordinate & scale constants
# ---------------------------------------------------------------------------
C = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
CAM = np.array([[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]])
S = 2.54
MODEL_SCALE = 1.00
# Exact trigger-aligned offsets from MW19 tag_sling to FPSGAME QJB-201 TRUE A_LMG201_idle WPN_root:
#   FiNN j_trigger=(0.00, 13.01, -3.98) vs QJB-201 Trigger=(-0.08, 3.21, -0.75) -> (+0.08, +9.80, -3.23)
#   AK47 j_trigger=(0.00, 27.70, +7.97) vs QJB-201 Trigger=(-0.08, 3.21, -0.75) -> (+0.08, +24.49, +8.72)
FINN_GUN_OFFSET_CM = np.array([0.08, 9.80, -3.23], dtype="d")
AK47_GUN_OFFSET_CM = np.array([0.08, 24.49, 8.72], dtype="d")

def basis(x):
    y = x.copy()
    y[..., :3, :3] = C @ x[..., :3, :3]
    y[..., :3, 3] = mv(C, x[..., :3, 3]) * S
    return y

def camframe(src):
    m = inv(src)
    angles = Rotation.from_matrix(m[:, :3, :3]).as_euler("xyz")
    r = Rotation.from_euler("XZY", angles[:, [0, 2, 1]] * [1, -1, -1]).as_matrix()
    return mat(C @ r @ C.T @ CAM, mv(C, -mv(r, m[:, :3, 3])) * S)

def lookup(n):
    side = "le" if n.endswith("_l") else "ri"
    k = n[:-2]
    basic = {"clavicle": "clavicle", "upperarm": "shoulder", "lowerarm": "elbow", "hand": "wrist"}
    if k in basic:
        return f"j_{basic[k]}_{side}"
    if "twist" in k:
        return f"j_{'shouldertwist' if k.startswith('upper') else 'wristfronttwist1'}_{side}"
    key, j = k.split("_")
    if key == "middle":
        key = "mid"
    if j == "metacarpal":
        return f"j_meta{key}_{side}_1"
    return f"j_{key}_{side}_{int(j)}"

# ---------------------------------------------------------------------------
# Multi-source MDL Wrapper (`finn` primary LMG + `ak47` mag40 & drum75)
# ---------------------------------------------------------------------------
class MdlSource:
    def __init__(self, tag, gun_offset_cm):
        self.tag = tag
        self.dir = WORK / tag
        self.gun_offset_cm = np.array(gun_offset_cm, dtype="d")
        self.sdata = json.loads((self.dir / "source.json").read_text(encoding="utf8"))
        self.seqs = self.sdata["sequences"]
        self.anims = self.sdata["anims"]
        self.names = self.sdata["names"]
        self.idsrc = {n: i for i, n in enumerate(self.names)}
        self.parents = np.array(self.sdata["parents"])
        self._anim_cache = {}
        self._wt_cache = {}
        self.idle_idx = self.seq_anim_idx("idle", 0)
        self.idle_clip = Clip(self, *self.anim_track(self.idle_idx), fps=30.0)
        self.basepose = self.idle_clip.sample([0.0])
        self.W_idle = basis(self.basepose)[0]
        self.R_align = self._compute_R_align()

    def seq_anim_idx(self, sname, slot=0):
        return self.seqs[sname]["anim_indices"][slot]

    def anim_track(self, anim_idx):
        if anim_idx not in self._anim_cache:
            x = np.load(self.dir / "native" / f"anim_{anim_idx:03d}.npz")
            self._anim_cache[anim_idx] = (x["p"].astype("d"), x["q"].astype("d"))
        return self._anim_cache[anim_idx]

    def seq_weights(self, sname):
        si = self.seqs[sname]["index"]
        if si not in self._wt_cache:
            self._wt_cache[si] = np.load(self.dir / "native" / f"weights_{si:02d}.npy").astype("d")
        return self._wt_cache[si]

    def local_anim(self, anim_idx):
        p, q = self.anim_track(anim_idx)
        return p, mats(q)

    def apply_layer(self, p, r, anim_idx, w_vec, frac=1.0, indexer=None, subtract_first=False):
        dp, dr = self.local_anim(anim_idx)
        if subtract_first:
            dp = dp - dp[:1]
            dr = np.einsum("...ij,...jk->...ik", dr[:1].swapaxes(-1, -2), dr)
        if indexer is not None:
            dp = dp[indexer]; dr = dr[indexer]
        count = max(len(p), len(dp))
        if len(p) == 1 and count != 1:
            p = np.repeat(p, count, 0); r = np.repeat(r, count, 0)
        if len(dp) == 1 and count != 1:
            dp = np.repeat(dp, count, 0); dr = np.repeat(dr, count, 0)
        s = np.asarray(frac).reshape(-1, 1) * w_vec[None, :]
        rv = Rotation.from_matrix(dr.reshape(-1, 3, 3)).as_rotvec().reshape(dr.shape[:-1])
        w_dr = Rotation.from_rotvec((rv * s[..., None]).reshape(-1, 3)).as_matrix().reshape(dr.shape)
        return p + dp * s[..., None], r @ w_dr

    def _compute_R_align(self):
        R_al = np.tile(np.eye(3), (len(bones), 1, 1))
        Wi = self.W_idle
        jid = self.idsrc
        for side, sside in [("l", "le"), ("r", "ri")]:
            vh = bidx[f"hand_{side}"]
            vf_h = unit(bind[bidx[f"middle_01_{side}"], :3, 3] - bind[vh, :3, 3])
            vl_h = unit(bind[bidx[f"index_01_{side}"], :3, 3] - bind[bidx[f"ring_01_{side}"], :3, 3])
            F_v9_h = build_ortho(vf_h, np.cross(vf_h, vl_h))
            sh = jid[f"j_wrist_{sside}"]
            sf_h = unit(Wi[jid[f"j_mid_{sside}_1"], :3, 3] - Wi[sh, :3, 3])
            sl_h = unit(Wi[jid[f"j_index_{sside}_1"], :3, 3] - Wi[jid[f"j_ring_{sside}_1"], :3, 3])
            F_sr_h = build_ortho(sf_h, np.cross(sf_h, sl_h))
            R_al[vh] = (Wi[sh, :3, :3].T @ F_sr_h) @ (bind[vh, :3, :3].T @ F_v9_h).T

            vu = bidx[f"upperarm_{side}"]; vl = bidx[f"lowerarm_{side}"]; vc = bidx[f"clavicle_{side}"]
            v_ua = unit(bind[vl, :3, 3] - bind[vu, :3, 3])
            v_la = unit(bind[vh, :3, 3] - bind[vl, :3, 3])
            v_el_n = unit(np.cross(v_ua, v_la))

            su = jid[f"j_shoulder_{sside}"]; sl = jid[f"j_elbow_{sside}"]; sc = jid[f"j_clavicle_{sside}"]
            s_ua = unit(Wi[sl, :3, 3] - Wi[su, :3, 3])
            s_la = unit(Wi[sh, :3, 3] - Wi[sl, :3, 3])
            s_el_n = unit(np.cross(s_ua, s_la))

            for vj, sj, vf, sf in [
                (vu, su, v_ua, s_ua),
                (vl, sl, v_la, s_la),
                (vc, sc, unit(bind[vu, :3, 3] - bind[vc, :3, 3]), unit(Wi[su, :3, 3] - Wi[sc, :3, 3])),
            ]:
                F_v9 = build_ortho(vf, v_el_n)
                F_sr = build_ortho(sf, s_el_n)
                R_al[vj] = (Wi[sj, :3, :3].T @ F_sr) @ (bind[vj, :3, :3].T @ F_v9).T

            for prefix in ("upperarm", "lowerarm"):
                for t in ("01", "02"):
                    tj = bidx[f"{prefix}_twist_{t}_{side}"]
                    stj = jid[lookup(f"{prefix}_twist_{t}_{side}")]
                    F_v9 = build_ortho(bind[tj, :3, 1], v_el_n)
                    F_sr = build_ortho(Wi[stj, :3, 0], s_el_n)
                    R_al[tj] = (Wi[stj, :3, :3].T @ F_sr) @ (bind[tj, :3, :3].T @ F_v9).T
        return R_al


class Clip:
    def __init__(self, src: MdlSource, p, q, fps=30.0):
        self.src = src
        self.names = src.names
        self.par = src.parents
        self.p = p
        self.q = q
        self.playback = float(fps)
        self.count = len(p)
        self.duration = (self.count - 1) / self.playback if self.count > 1 else 0.0
        depths = np.zeros(len(self.par), int)
        for j, k in enumerate(self.par):
            if k >= 0:
                depths[j] = depths[k] + 1
        self.levels = [np.where(depths == i)[0] for i in range(1, depths.max() + 1)]
        self.jump = np.linalg.norm(np.diff(self.p, axis=0), axis=-1) > 18.0 if self.count > 1 else np.zeros((1, len(self.names)), dtype=bool)

    def world(self, p, q):
        shape = p.shape[:2]
        m = np.zeros((*shape, 4, 4))
        m[:, :, :3, 3] = p
        m[:, :, 3, 3] = 1.0
        m[:, :, :3, :3] = Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape((*shape, 3, 3))
        for k in self.levels:
            m[:, k] = m[:, self.par[k]] @ m[:, k]
        return m

    def sample(self, t):
        f = np.clip(np.atleast_1d(t) * self.playback, 0.0, self.count - 1)
        i = np.floor(f).astype(int)
        j = np.minimum(i + 1, self.count - 1)
        frac = (f - i)[:, None]
        if self.count > 1:
            is_jump = self.jump[np.minimum(i, self.count - 2)]
            alpha_v = np.where(is_jump, np.where(frac >= 0.5, 1.0, 0.0), frac)
        else:
            alpha_v = np.zeros((len(i), len(self.names)))
        v = alpha_v[:, :, None]
        a = self.q[i]; b = self.q[j]
        dot = (a * b).sum(2, keepdims=True)
        b = b * np.where(dot < 0.0, -1.0, 1.0)
        theta = np.maximum(np.arccos(np.abs(dot).clip(0.0, 1.0)), 1e-7)
        q = (np.sin((1.0 - v) * theta) * a + np.sin(v * theta) * b) / np.sin(theta)
        q = np.where(is_jump[:, :, None], np.where(alpha_v[:, :, None] >= 0.5, b, a), q) if self.count > 1 else a
        p_interp = self.p[i] * (1.0 - v) + self.p[j] * v
        return self.world(p_interp, q)


SRC_FINN = MdlSource("finn", FINN_GUN_OFFSET_CM)
SRC_AK47 = MdlSource("ak47", AK47_GUN_OFFSET_CM)

# Exact rigid world bridge from AK-47 rest gun frame -> FiNN rest gun frame!
_finn_root0 = basis(SRC_FINN.basepose)[0, SRC_FINN.idsrc["tag_sling"]] @ mat(C.T)
_finn_body0 = _finn_root0 @ mat(p=FINN_GUN_OFFSET_CM)
_finn_cam0  = camframe(SRC_FINN.basepose[:, SRC_FINN.idsrc["tag_camera"]])[0]
_ak_root0   = basis(SRC_AK47.basepose)[0, SRC_AK47.idsrc["tag_sling"]] @ mat(C.T)
_ak_body0   = _ak_root0 @ mat(p=AK47_GUN_OFFSET_CM)
T_AK_TO_FINN_WORLD = _finn_body0 @ inv(_ak_body0)

_MW19_IDLE_REF_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKM_MW19_20261218\R1\Animation\Poses")

@lru_cache(maxsize=4)
def _load_mw19_idle_delta(kind: str):
    z = np.load(_MW19_IDLE_REF_DIR / f"{kind}.npz")
    t_ref = z["t"].astype("d")
    acts = z["actors"][:, 0].astype("d")
    dp = acts[:, :3, 3] - acts[0, :3, 3]
    rv = Rotation.from_matrix(acts[:, :3, :3] @ acts[0, :3, :3].T).as_rotvec()
    dp[0] = 0.0; dp[-1] = 0.0
    rv[0] = 0.0; rv[-1] = 0.0
    return t_ref, dp, rv

def _sample_mw19_idle_delta(kind: str, times, scale: float):
    t_ref, dp_ref, rv_ref = _load_mw19_idle_delta(kind)
    tq = np.clip(np.asarray(times, dtype="d"), 0.0, t_ref[-1])
    dp = np.column_stack([np.interp(tq, t_ref, dp_ref[:, c]) for c in range(3)]) * scale
    rv = np.column_stack([np.interp(tq, t_ref, rv_ref[:, c]) for c in range(3)]) * scale
    dp[0] = 0.0; rv[0] = 0.0
    return dp, rv

# ---------------------------------------------------------------------------
# QJB-201 R2 70 Articulated Parts + Camera = 71 Actor Matrices
# ---------------------------------------------------------------------------
BASE_PARTS = [
    "WPN_root",
    "LMG201_Cover",
    "LMG201_ChargeBase",
    "LMG201_ChargeLever",
    "LMG201_Trigger",
    "LMG201_BipodBase",
    "LMG201_BipodLegA",
    "LMG201_BipodLegB",
    "LMG201_Mag40",
    "New_LMG201_Mag40",
    "LMG201_Drum75",
    "New_LMG201_Drum75",
    "LMG201_Box",
    "New_LMG201_Box",
]
OLD_BELT_PARTS = [f"LMG201_Belt_{i:02d}" for i in range(14)]
OLD_LINK_PARTS = [f"LMG201_Belt_Link_{i:02d}" for i in range(14)]
NEW_BELT_PARTS = [f"New_LMG201_Belt_{i:02d}" for i in range(14)]
NEW_LINK_PARTS = [f"New_LMG201_Belt_Link_{i:02d}" for i in range(14)]
PART_NAMES = BASE_PARTS + OLD_BELT_PARTS + OLD_LINK_PARTS + NEW_BELT_PARTS + NEW_LINK_PARTS + ["Camera"]
CAM_IDX = len(PART_NAMES) - 1
PART_IDX = {n: i for i, n in enumerate(PART_NAMES)}

PIVOTS = {k: np.array(v, dtype="d") for k, v in parts_meta["pivots_cm"].items()}
BIPOD_FOLDED_MATS = {
    nm: Rotation.from_quat(np.array(q, dtype="d")).as_matrix()
    for nm, q in parts_meta["bipod_folded_quats_xyzw"].items()
}

MAG40_KEYS = {"reload", "reload_empty"}
DRUM75_KEYS = {"reload_drum", "reload_empty_drum"}
CLOTH_KEYS = {"reload_cloth", "reload_cloth_empty"}
AK_KEYS = MAG40_KEYS | DRUM75_KEYS

L_V9 = {n: float(norm(bind[bidx[n], :3, 3] - bind[bind_parents[bidx[n]], :3, 3]))
        for n in bones if bind_parents[bidx[n]] >= 0}
V9_PAR_LOCAL = {}
V9_PAR_ROT = {}
for n in bones:
    j = bidx[n]; pi = bind_parents[j]
    if pi >= 0:
        V9_PAR_LOCAL[n] = inv(bind[pi]) @ bind[j]
        V9_PAR_ROT[n] = bind[pi, :3, :3].T @ bind[j, :3, :3]

CAL_FILE = WORK / "calibration.json"
def load_cal():
    defaults = dict(
        finn_gun_offset_cm=FINN_GUN_OFFSET_CM.tolist(),
        ak47_gun_offset_cm=AK47_GUN_OFFSET_CM.tolist(),
        model_scale=MODEL_SCALE,
        left_hand_grip_off=[0.0, 0.0, 0.0],
        left_hand_euler_deg=[0.0, 0.0, 0.0],
        right_hand_grip_off=[0.0, 0.0, 0.0],
        right_hand_euler_deg=[0.0, 0.0, 0.0],
        left_grip_flex=dict(thumb=[0,0,0,0], index=[0,0,0,0], middle=[0,0,0,0], ring=[0,0,0,0], pinky=[0,0,0,0]),
        right_grip_flex=dict(thumb=[0,0,0,0], index=[0,0,0,0], middle=[0,0,0,0], ring=[0,0,0,0], pinky=[0,0,0,0]),
        cover_max_deg=88.0,
        ads_eye_relief_cm=15.5,
        ads_z_bias_cm=0.0,
        ads_pitch_deg=0.0,
    )
    if CAL_FILE.exists():
        defaults.update(json.loads(CAL_FILE.read_text(encoding="utf8")))
    return defaults


_APPROVED_M249_LEFT = None

def _load_approved_m249_left_grip(cal):
    """Load user-approved M249 V9 left-hand idle grip (`M249_MW19_GMod_20261221/Animation/Poses/idle.npz` f0)
    with millimeter micro-tuning for QJB-201 V7 polymer handguard (`X=[-2.92,+2.81], Y=[24..40.5], Z=[+1.04,+6.80]`):
    ZERO finger mangling, ZERO sight block (thumb Z=6.6cm vs V5 sight Z=11.48cm), 4 aligned fingers on right wall!
    """
    global _APPROVED_M249_LEFT
    if _APPROVED_M249_LEFT is not None:
        return _APPROVED_M249_LEFT
    # Prefer self-contained cached M249 baked idle ref inside Work/LMG201.../Refs/ (already includes exact V7 micro-tuning!)
    cached_ref = WORK / "Refs/m249_baked_idle.npz"
    m249_npz = BASE / "Work/M249_MW19_GMod_20261221/Animation/Poses/idle.npz"
    use_cached = cached_ref.exists() and not m249_npz.exists()
    z = np.load(cached_ref if use_cached else m249_npz)
    sb = z["bones"][0].astype("d")
    sa = z["actors"][0, 0].astype("d")
    inv_sa = np.linalg.inv(sa)
    hl_loc = inv_sa @ sb[bidx["hand_l"]]
    el_loc = (inv_sa @ sb[bidx["lowerarm_l"]])[:3, 3]

    sh = np.zeros(3, dtype="d") if use_cached else np.array(cal.get("m249_left_shift_cm", [-0.45, 3.60, -0.30]), dtype="d")
    eu = np.zeros(3, dtype="d") if use_cached else np.array(cal.get("m249_left_euler_deg", [0.0, 2.0, 0.0]), dtype="d")
    f_ex = {} if use_cached else cal.get("m249_left_finger_extra", {
        "index":  [-9.0, -8.0, -6.0],
        "middle": [-6.0, -6.0, -4.0],
        "ring":   [-6.0, -6.0, -4.0],
        "pinky":  [-4.0, -4.0, -2.0],
        "thumb":  [-10.0, -6.0, -4.0],
    })

    hl_new = hl_loc.copy()
    hl_new[:3, 3] = hl_loc[:3, 3] + sh
    if np.linalg.norm(eu) > 1e-4:
        hl_new[:3, :3] = hl_new[:3, :3] @ Rotation.from_euler("xyz", eu, degrees=True).as_matrix()
    el_new = el_loc + sh * 0.65

    left_f_order = [
        "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
        "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
        "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
        "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
        "thumb_01_l", "thumb_02_l", "thumb_03_l",
    ]
    f_loc = {}
    for bn in left_f_order:
        fj = bidx[bn]; pj = bind_parents[fj]
        R_rel = sb[pj, :3, :3].T @ sb[fj, :3, :3]
        for dig, degs in f_ex.items():
            for si, seg in enumerate(("01", "02", "03")):
                if bn == f"{dig}_{seg}_l" and abs(degs[si]) > 1e-4:
                    R_rel = R_rel @ Rotation.from_euler("z", degs[si], degrees=True).as_matrix()
        f_loc[bn] = R_rel
    _APPROVED_M249_LEFT = (hl_new, el_new, left_f_order, f_loc)
    return _APPROVED_M249_LEFT


def solve_2bone_ik(sh_pos, wr_pos, pole_pos, L1, L2):
    v = wr_pos - sh_pos
    d = norm(v)
    max_d = (L1 + L2) * 0.999
    min_d = abs(L1 - L2) + 0.5
    d_clamped = np.clip(d, min_d, max_d)
    u = unit(v)
    wr_eff = sh_pos + u * d_clamped[:, None]
    cos_a = np.clip((L1 * L1 + d_clamped * d_clamped - L2 * L2) / (2.0 * L1 * d_clamped), -1.0, 1.0)
    sin_a = np.sqrt(np.maximum(0.0, 1.0 - cos_a * cos_a))
    p_vec = pole_pos - sh_pos
    p_perp = p_vec - np.sum(p_vec * u, axis=-1, keepdims=True) * u
    p_dir = unit(p_perp)
    elbow = sh_pos + u * (L1 * cos_a)[:, None] + p_dir * (L1 * sin_a)[:, None]
    return elbow, wr_eff


def chain_ids(digit, side):
    return [bidx[f"{digit}_0{j}_{side}"] for j in (1, 2, 3)]


def apply_finger_flex(dst, side, digit, deg_tuple, weight):
    js = chain_ids(digit, side)
    f1, f2, f3 = deg_tuple[0], deg_tuple[1], deg_tuple[2]
    sp1 = deg_tuple[3] if len(deg_tuple) > 3 else 0.0
    if np.max(weight) < 1e-6:
        return
    for ord_i, ang_deg in [(0, np.array([sp1, 0.0, f1])), (1, np.array([0.0, 0.0, f2])), (2, np.array([0.0, 0.0, f3]))]:
        if np.linalg.norm(ang_deg) < 1e-6:
            continue
        ang_rad = np.radians(ang_deg)[None, :] * weight[:, None]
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


def compute_ads_gun_transform(cam0, body0, mscale, eye_relief=15.5, z_bias=0.0, pitch_deg=0.0):
    """Exact analytical 3-point ADS coaxial alignment onto V5 Delta Force QJB-201 O-ring aperture + hooded post!"""
    rear = PIVOTS["WPN_RearSight"] * mscale
    front = PIVOTS["WPN_FrontSight"] * mscale
    cam_pos = cam0[:3, 3]
    cam_r = cam0[:3, 0]
    cam_u = cam0[:3, 1]
    cam_f = -cam0[:3, 2]
    R_ads = np.stack([cam_r, cam_f, cam_u], axis=1)
    sight_v = front - rear
    slope_pitch = -np.arctan2(sight_v[2], max(sight_v[1], 1e-6)) + np.radians(pitch_deg)
    slope_yaw = np.arctan2(sight_v[0], max(sight_v[1], 1e-6))
    R_ads = R_ads @ Rotation.from_euler("xz", [slope_pitch, slope_yaw]).as_matrix()
    rear_world_tgt = cam_pos + cam_f * eye_relief + cam_u * z_bias
    p_ads = rear_world_tgt - R_ads @ rear
    return mat(R_ads, p_ads) @ inv(body0)


def make_clip(key):
    if key in AK_KEYS:
        src = SRC_AK47
        ak_map = {
            "reload": "reload_short",
            "reload_empty": "reload",
            "reload_drum": "reload_drum",
            "reload_empty_drum": "reload_drum_empty",
        }
        label = ak_map[key]
        num = src.seq_anim_idx(label, 0)
        p, r = src.local_anim(num)
        speed = src.anims[num]["fps"]
        c = Clip(src, p, quat(r), speed)
        c.key = key; c.label = f"ak47:{label}"; c.num = num; c.layers = []
        return c

    src = SRC_FINN
    neutral_p, neutral_r = src.local_anim(src.idle_idx)
    p0 = neutral_p[:1]; r0 = neutral_r[:1]
    links = []; speed = 30.0; label = key; num = src.idle_idx

    if key == "idle":
        p = np.repeat(p0, 181, 0); r = np.repeat(r0, 181, 0)  # 6.000s calm breathing loop
    elif key == "aim_idle":
        p = np.repeat(p0, 91, 0); r = np.repeat(r0, 91, 0)    # 3.000s rock-steady ADS
    elif key == "ads_in":
        p = np.repeat(p0, 12, 0); r = np.repeat(r0, 12, 0)
    elif key == "ads_out":
        p = np.repeat(p0, 11, 0); r = np.repeat(r0, 11, 0)
    elif key == "walk_loop":
        ai = src.seq_anim_idx("blend_walk", 1)
        p, r = src.apply_layer(p0, r0, ai, src.seq_weights("blend_walk"), 1.0)
        links = [ai]; num = ai
    elif key == "jog_loop":
        ai = src.seq_anim_idx("blend_move", 1)
        p, r = src.apply_layer(p0, r0, ai, src.seq_weights("blend_move"), 1.0)
        links = [ai]; num = ai
    elif key == "jog_out":
        ai = src.seq_anim_idx("a_jog_to_walk", 0)
        p, r = src.apply_layer(p0, r0, ai, src.seq_weights("a_jog_to_walk"), 1.0)
        n_f = len(p); k0 = max(1, n_f - 6)
        for fi in range(k0, n_f):
            u = quintic((fi - k0 + 1) / float(n_f - k0))
            p[fi] = p[fi] * (1.0 - u) + p0[0] * u
            r[fi] = turn(r[fi], r0[0], u)
        links = [ai]; num = ai
    elif key == "sprint_in":
        ai = src.seq_anim_idx("a_walk_to_sprint", 0)
        p, r = src.apply_layer(p0, r0, ai, src.seq_weights("a_walk_to_sprint"), 1.0)
        links = [ai]; num = ai
    elif key == "sprint_loop":
        ai_o = src.seq_anim_idx("sprint_offset", 1)
        ai_l = src.seq_anim_idx("sprint_loop", 0)
        p, r = src.apply_layer(p0, r0, ai_o, src.seq_weights("sprint_offset"), 1.0, indexer=[0])
        p, r = src.apply_layer(p, r, ai_l, src.seq_weights("sprint_loop"), 1.0)
        links = [ai_o, ai_l]; num = ai_l
    elif key == "sprint_out":
        ai = src.seq_anim_idx("a_sprint_to_walk", 0)
        p, r = src.apply_layer(p0, r0, ai, src.seq_weights("a_sprint_to_walk"), 1.0)
        links = [ai]; num = ai
    elif key == "super_sprint_in":
        ai = src.seq_anim_idx("a_walk_to_super_sprint", 0)
        p, r = src.apply_layer(p0, r0, ai, src.seq_weights("a_walk_to_super_sprint"), 1.0)
        links = [ai]; num = ai
    elif key == "super_sprint_loop":
        ai_b = src.seq_anim_idx("super_sprint", 0)
        ai_l = src.seq_anim_idx("super_sprint_loop", 0)
        pb, rb = src.local_anim(ai_b)
        p, r = src.apply_layer(pb[:1], rb[:1], ai_l, src.seq_weights("super_sprint_loop"), 1.0)
        links = [ai_b, ai_l]; num = ai_l
    elif key == "super_sprint_out":
        ai = src.seq_anim_idx("a_super_sprint_to_walk", 0)
        p, r = src.apply_layer(p0, r0, ai, src.seq_weights("a_super_sprint_to_walk"), 1.0)
        links = [ai]; num = ai
    elif key == "bipod_in":
        ai = src.seq_anim_idx("a_landdelta", 0)
        p, r = src.apply_layer(p0, r0, ai, src.seq_weights("a_landdelta"), 1.0)
        links = [ai]; num = ai
    elif key == "bipod_out":
        ai = src.seq_anim_idx("a_jog_to_walk", 0)
        p, r = src.apply_layer(p0, r0, ai, src.seq_weights("a_jog_to_walk"), 1.0)
        links = [ai]; num = ai
    elif key in ("fire", "fire_ads"):
        slot = 0 if key == "fire" else 1
        num = src.seq_anim_idx("shoot1", slot)
        p, r = src.local_anim(num); speed = src.anims[num]["fps"]; label = "shoot1"
    elif key == "reload_cloth_empty":
        # Use FiNN reload_short body (6.23s) + extend 0.87s tail (26 frames @ 30fps -> 7.10s) for REAL right-hand WPN_BoltCatch charge rack!
        num = src.seq_anim_idx("reload_short", 0)
        p_b, r_b = src.local_anim(num)
        speed = src.anims[num]["fps"]
        p_pad = np.repeat(p_b[-1:], 26, 0)
        r_pad = np.repeat(r_b[-1:], 26, 0)
        p = np.concatenate([p_b, p_pad], axis=0)
        r = np.concatenate([r_b, r_pad], axis=0)
        label = "finn:reload_short+WPN_BoltCatch_rack"
    else:
        finn_map = {
            "draw_first": "draw",
            "draw": "draw_short",
            "holster": "holster",
            "reload_cloth": "reload_short",
            "inspect": "lookat01",
            "melee": "melee",
        }
        label = finn_map[key]
        num = src.seq_anim_idx(label, 0)
        p, r = src.local_anim(num)
        speed = src.anims[num]["fps"]
        if key in ("draw_first", "draw") and len(p) > 2:
            p = p.copy(); r = r.copy()
            p[0] = p[1]; r[0] = r[1]

    c = Clip(src, p, quat(r), speed)
    c.key = key; c.label = label; c.num = num; c.layers = links
    return c


def compute_part_visibility(clip_key, times):
    """Per-frame visibility flags [0..9]:
       [0]=Mag40, [1]=New_Mag40, [2]=Drum75, [3]=New_Drum75,
       [4]=OldBox, [5]=OldBelt, [6]=NewBox, [7]=NewBelt,
       [8]=OldRecycle(Cell10/Link13, hidden per LMG201BeltDynamics.cpp:89,179),
       [9]=NewRecycle(Cell10/Link13, hidden per LMG201BeltDynamics.cpp:89,179).
    """
    T = len(times)
    vis = np.zeros((T, 10), dtype=bool)
    if clip_key == "reload":
        vis[:, 0] = (times < 2.00) | (times >= 2.533)
        vis[:, 1] = (times >= 0.25) & (times < 2.533)
    elif clip_key == "reload_empty":
        vis[:, 0] = times < 1.76
        vis[:, 1] = times >= 0.25
    elif clip_key == "reload_drum":
        vis[:, 2] = times < 1.033
        vis[:, 3] = times >= 1.033
    elif clip_key == "reload_empty_drum":
        vis[:, 2] = (times < 1.65) | (times >= 3.633)
        vis[:, 3] = (times >= 0.25) & (times < 3.633)
    elif clip_key == "reload_cloth":
        before = times < 2.167
        vis[:, 4] = before; vis[:, 5] = before
        vis[:, 6] = ~before; vis[:, 7] = ~before
    elif clip_key == "reload_cloth_empty":
        before = times < 2.167
        vis[:, 4] = before; vis[:, 5] = False
        vis[:, 6] = ~before; vis[:, 7] = ~before
    else:
        vis[:, 4] = True; vis[:, 5] = True
    return vis


def get_clip(clip: Clip, times, cal_override=None):
    cal = load_cal()
    if cal_override:
        cal.update(cal_override)
    src = clip.src
    gun_off = np.array(cal["ak47_gun_offset_cm"] if src.tag == "ak47" else cal["finn_gun_offset_cm"], dtype="d")
    mscale = float(cal["model_scale"])
    jid = src.idsrc
    desc = {n: lookup(n) for n in bones}

    p = np.concatenate((src.basepose, clip.sample(times)))
    TIME = np.r_[0.0, times]
    cam = camframe(p[:, jid["tag_camera"]])
    b = basis(p)

    # If AK-47 secondary source, map EVERYTHING rigidly into FiNN world space so gun & camera match FiNN idle!
    if src.tag == "ak47":
        T_br = T_AK_TO_FINN_WORLD
        cam_set = {"tag_camera", "tag_cambone", "tag_player", "tag_playerhelmet", "tag_view", "tag_origin"}
        for j, n in enumerate(src.names):
            if n not in cam_set:
                b[:, j] = T_br @ b[:, j]
        # Keep FiNN's camera orientation & position, preserving AK-47 camera shake delta!
        d_cam = cam @ inv(cam[0])
        cam = d_cam @ _finn_cam0[None]

    root = b[:, jid["tag_sling"]] @ mat(C.T)
    body = root @ mat(p=gun_off)

    # Gentle +5.2 cm vertical framing lift during cloth pouch reloads so open short forward lid, belt & pouch stay heroically framed!
    if clip.key in ("reload_cloth", "reload_cloth_empty"):
        w_lift = win(TIME, 0.25, 0.80, 5.15, 5.75)
        w_lift[0] = 0.0
        lift_vec = np.stack([np.zeros(len(TIME)), -1.5 * w_lift, 5.2 * w_lift], axis=-1)
        cam_set = {"tag_camera", "tag_cambone", "tag_player", "tag_playerhelmet", "tag_view", "tag_origin"}
        for j, n in enumerate(src.names):
            if n not in cam_set:
                b[:, j, :3, 3] += lift_vec
        root = b[:, jid["tag_sling"]] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Authentic MW2019 calm breathing delta on idle (0.72x LMG) and aim_idle (1.00x rock-steady)
    if clip.key in ("idle", "aim_idle"):
        idle_scale = 0.72 if clip.key == "idle" else 1.00
        # Map 6.0s idle smoothly onto breathing loop (start & end identically 0.0!)
        dp_i, rv_i = _sample_mw19_idle_delta("aim_idle" if clip.key == "aim_idle" else "idle", TIME, idle_scale)
        # Ensure exact periodic closure on idle end
        fade_end = 1.0 - smooth(max(0.0, clip.duration - 0.50), clip.duration, TIME)
        fade_end[0] = 0.0
        dp_i *= fade_end[:, None]; rv_i *= fade_end[:, None]
        p0_g = body[0, :3, 3]
        R_i = Rotation.from_rotvec(rv_i).as_matrix()
        sh_i = mat(R_i, p0_g[None, :] + dp_i - mv(R_i, np.broadcast_to(p0_g, (len(TIME), 3))))
        cam_set = {"tag_camera", "tag_cambone", "tag_player", "tag_playerhelmet", "tag_view", "tag_origin"}
        for j, n in enumerate(src.names):
            if n not in cam_set:
                b[:, j] = sh_i @ b[:, j]
        root = b[:, jid["tag_sling"]] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Analytical 3-point ADS optical alignment on V5 Delta Force QJB-201 O-ring aperture + hooded post!
    if clip.key in ("aim_idle", "ads_in", "ads_out", "fire_ads"):
        T_ads_delta = compute_ads_gun_transform(
            cam[0], body[0], mscale,
            eye_relief=float(cal.get("ads_eye_relief_cm", 15.5)),
            z_bias=float(cal.get("ads_z_bias_cm", 0.0)),
            pitch_deg=float(cal.get("ads_pitch_deg", 0.0)),
        )
        if clip.key in ("aim_idle", "fire_ads"):
            aw = np.ones(len(TIME), dtype="d"); aw[0] = 0.0
        elif clip.key == "ads_in":
            aw = quintic(TIME / max(clip.duration, 1e-4)); aw[0] = 0.0
        else:
            aw = 1.0 - quintic(TIME / max(clip.duration, 1e-4)); aw[0] = 0.0

        rv_ads = Rotation.from_matrix(T_ads_delta[:3, :3]).as_rotvec()
        p0_g = body[0, :3, 3]
        dp_ads = (T_ads_delta @ body[0])[:3, 3] - p0_g
        R_step = Rotation.from_rotvec(rv_ads[None, :] * aw[:, None]).as_matrix()
        sh_w = mat(R_step, p0_g[None, :] + dp_ads[None, :] * aw[:, None] - mv(R_step, np.broadcast_to(p0_g, (len(TIME), 3))))
        cam_set = {"tag_camera", "tag_cambone", "tag_player", "tag_playerhelmet", "tag_view", "tag_origin"}
        for j, n in enumerate(src.names):
            if n not in cam_set:
                b[:, j] = sh_w @ b[:, j]
        root = b[:, jid["tag_sling"]] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Rigidly lock anchored grip hands to WPN_root so additive layers / recoil never slip
    anchor_sides = ()
    if clip.key in ("idle", "aim_idle", "ads_in", "ads_out", "fire", "fire_ads",
                    "walk_loop", "jog_loop", "jog_out", "sprint_in", "sprint_loop", "sprint_out",
                    "bipod_in", "bipod_out"):
        anchor_sides = ("ri", "le")
    elif clip.key in ("super_sprint_in", "super_sprint_loop", "super_sprint_out", "inspect",
                      "reload_cloth", "reload_cloth_empty", "reload", "reload_drum"):
        anchor_sides = ("ri",)

    if anchor_sides:
        for side in anchor_sides:
            wi = jid["j_wrist_" + side]
            hand = b[:, wi]
            anchor = body @ inv(body[0]) @ hand[0]
            shift = anchor @ inv(hand)
            for j, n in enumerate(src.names):
                if (side in n.split("_") and n.startswith(("j_wrist", "j_thumb", "j_index", "j_mid", "j_meta", "j_ring", "j_pinky"))) \
                        or n.startswith("valvebiped.bip01_" + side[0] + "_finger"):
                    b[:, j] = shift @ b[:, j]

    T1 = len(TIME)
    dst = mat(np.broadcast_to(np.eye(3), (T1, len(bones), 3, 3)))
    grip_weights = []
    R_ALIGN = src.R_align

    for side, sside in [("l", "le"), ("r", "ri")]:
        def src_m(k):
            return b[:, jid[desc[k + "_" + side]]]
        def idx(k):
            return bidx[k + "_" + side]

        w_src = src_m("hand")
        w_loc = inv(body) @ w_src
        err_p = norm(w_loc[:, :3, 3] - w_loc[0, :3, 3])
        err_r = Rotation.from_matrix(w_loc[:, :3, :3] @ w_loc[0, :3, :3].T).magnitude()
        raw_gw = 1.0 - smooth(0.6, 4.5, err_p + 3.8 * err_r)
        if T1 > 4:
            gw_smooth = raw_gw.copy()
            gw_smooth[1:] = gaussian_filter1d(raw_gw[1:], 1.2, mode="nearest")
            grip_w = gw_smooth
        else:
            grip_w = raw_gw
        grip_weights.append(grip_w.copy())

        jh = idx("hand")
        R_hand = w_src[:, :3, :3] @ R_ALIGN[jh]
        off_gun = np.array(cal["left_hand_grip_off" if side == "l" else "right_hand_grip_off"], dtype="d")
        w_pos = w_src[:, :3, 3] + mv(body[:, :3, :3], off_gun) * grip_w[:, None]

        eul_deg = np.array(cal.get("left_hand_euler_deg" if side == "l" else "right_hand_euler_deg", [0.0, 0.0, 0.0]), dtype="d")
        if np.linalg.norm(eul_deg) > 1e-4:
            eul_rad = np.radians(eul_deg)[None, :] * grip_w[:, None]
            R_hand = R_hand @ Rotation.from_euler("xyz", eul_rad).as_matrix()

        jc = idx("clavicle"); ju = idx("upperarm"); jl = idx("lowerarm")
        c_pos = src_m("clavicle")[:, :3, 3]
        u_pos = src_m("upperarm")[:, :3, 3]
        e_pole = src_m("lowerarm")[:, :3, 3]

        # Blend smoothly into user-approved M249 V9 left-hand handguard grasp whenever left hand grips V7 handguard!
        use_m249_l = (side == "l") and bool(cal.get("use_approved_m249_left_grip", True))
        if use_m249_l:
            hl_app_loc, el_app_loc, left_f_order, f_app_loc = _load_approved_m249_left_grip(cal)
            hl_app_w = body @ hl_app_loc[None]
            el_app_w = body[:, :3, 3] + mv(body[:, :3, :3], np.broadcast_to(el_app_loc, (T1, 3)))
            w_pos = w_pos * (1.0 - grip_w[:, None]) + hl_app_w[:, :3, 3] * grip_w[:, None]
            R_hand = turn(R_hand, hl_app_w[:, :3, :3], grip_w)
            e_pole = e_pole * (1.0 - grip_w[:, None]) + el_app_w * grip_w[:, None]

        L_ua = L_V9[f"lowerarm_{side}"]
        L_la = L_V9[f"hand_{side}"]
        d_sw = norm(w_pos - u_pos)
        overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
        u_pos_eff = u_pos + unit(w_pos - u_pos) * overflow[:, None]

        e_pos, w_pos_eff = solve_2bone_ik(u_pos_eff, w_pos, e_pole, L_ua, L_la)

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
                R_src_tw = b[:, jid[f"j_shouldertwist_{sside}"], :3, :3] @ R_ALIGN[idx("upperarm_twist_01")]
                R_end = between(R_src_tw[:, :, 1], seg_dir) @ R_src_tw

            for t_i in ("01", "02"):
                tj = idx(f"{prefix}_twist_{t_i}")
                ratio = norm(bind[tj, :3, 3] - bind[p_j, :3, 3]) / norm(bind[c_j, :3, 3] - bind[p_j, :3, 3])
                dst[:, tj, :3, 3] = p_pos + ratio * (c_pos_seg - p_pos)
                R_base = R_parent_al @ (bind[p_j, :3, :3].T @ bind[tj, :3, :3])
                R_base = between(R_base[:, :, 1], seg_dir) @ R_base
                R_target = R_end @ (bind[p_j, :3, :3].T @ bind[tj, :3, :3])
                R_target = between(R_target[:, :, 1], seg_dir) @ R_target
                blend_f = ratio if prefix == "lowerarm" else (1.0 - ratio) * 0.65
                dst[:, tj, :3, :3] = turn(R_base, R_target, blend_f)

        # Metacarpals
        for key in ("index", "middle", "ring", "pinky"):
            skey = "mid" if key == "middle" else key
            mj = idx(f"{key}_metacarpal")
            hand_m = dst[:, jh] @ V9_PAR_LOCAL[f"{key}_metacarpal_{side}"]
            dst[:, mj, :3, 3] = hand_m[:, :3, 3]
            arch_max = {"index": 2.0, "middle": 3.0, "ring": 8.0, "pinky": 14.0}[key]
            sm = b[:, jid[f"j_meta{skey}_{sside}_1"]]
            s1 = b[:, jid[f"j_{skey}_{sside}_1"]]
            s_dir = unit(s1[:, :3, 3] - sm[:, :3, 3])
            d_loc = mv(hand_m[:, :3, :3].swapaxes(-1, -2), s_dir)
            th_mc = np.clip(np.arctan2(-d_loc[:, 0], d_loc[:, 1]), np.radians(-3.0), np.radians(arch_max))
            R_dz = Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), th_mc], axis=-1)).as_matrix()
            dst[:, mj, :3, :3] = hand_m[:, :3, :3] @ R_dz

        # Four fingers (strict zero-twist Swing-FK)
        for digit, key in [(1, "index"), (2, "middle"), (3, "ring"), (4, "pinky")]:
            skey = "mid" if key == "middle" else key
            s1 = b[:, jid[f"j_{skey}_{sside}_1"]]
            s2 = b[:, jid[f"j_{skey}_{sside}_2"]]
            s3 = b[:, jid[f"j_{skey}_{sside}_3"]]
            tip_name = f"j_{skey}_{sside}_4"
            dir1 = unit(s2[:, :3, 3] - s1[:, :3, 3])
            dir2 = unit(s3[:, :3, 3] - s2[:, :3, 3])
            dir3 = unit(b[:, jid[tip_name], :3, 3] - s3[:, :3, 3]) if tip_name in jid else unit(s3[:, :3, 0])

            vb0 = b[:, jid[f"valvebiped.bip01_{side}_finger{digit}"]]
            vb1 = b[:, jid[f"valvebiped.bip01_{side}_finger{digit}1"]]
            vb2 = b[:, jid[f"valvebiped.bip01_{side}_finger{digit}2"]]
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
            min_mcp = np.radians(-4.0) + np.radians(22.0) * smooth(np.radians(15.0), np.radians(46.0), pip_est)
            if side == "r" and key == "index":
                min_mcp = np.radians(-4.0) + np.radians(14.0) * smooth(np.radians(22.0), np.radians(54.0), pip_est)
            flex1 = np.clip(flex1, min_mcp, np.radians(92.0))
            splay_lim = np.radians({"index": 11.0, "middle": 6.0, "ring": 7.0, "pinky": 12.0}[key])
            splay1 = np.clip(splay1, -splay_lim, splay_lim)
            R1 = R_zero1 @ Rotation.from_euler("zxy", np.stack([flex1, splay1, np.zeros(T1)], axis=-1)).as_matrix()
            dst[:, j1, :3, 3] = p1; dst[:, j1, :3, :3] = R1

            j2 = idx(f"{key}_02")
            p2 = p1 + R1[:, :, 1] * L_V9[f"{key}_02_{side}"]
            d2_loc = mv(R1.swapaxes(-1, -2), dir2)
            flex2 = np.clip(np.arctan2(-d2_loc[:, 0], d2_loc[:, 1]), np.radians(6.0), np.radians(102.0))
            R2 = R1 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), flex2], axis=-1)).as_matrix()
            dst[:, j2, :3, 3] = p2; dst[:, j2, :3, :3] = R2

            j3 = idx(f"{key}_03")
            p3 = p2 + R2[:, :, 1] * L_V9[f"{key}_03_{side}"]
            d3_loc = mv(R2.swapaxes(-1, -2), dir3)
            flex3 = np.clip(np.arctan2(-d3_loc[:, 0], d3_loc[:, 1]), np.radians(5.0), np.radians(72.0))
            flex3 = np.minimum(flex3, np.maximum(np.radians(22.0), 0.88 * flex2 + np.radians(14.0)))
            R3 = R2 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), flex3], axis=-1)).as_matrix()
            dst[:, j3, :3, 3] = p3; dst[:, j3, :3, :3] = R3

        # Thumb (Thumb_R12 discipline)
        ts1 = b[:, jid[f"j_thumb_{sside}_1"]]
        ts2 = b[:, jid[f"j_thumb_{sside}_2"]]
        ts3 = b[:, jid[f"j_thumb_{sside}_3"]]
        tvb0 = b[:, jid[f"valvebiped.bip01_{side}_finger0"]]
        tvb1 = b[:, jid[f"valvebiped.bip01_{side}_finger01"]]
        tvb2 = b[:, jid[f"valvebiped.bip01_{side}_finger02"]]
        tdir1 = unit(0.75 * unit(ts2[:, :3, 3] - ts1[:, :3, 3]) + 0.25 * unit(tvb1[:, :3, 3] - tvb0[:, :3, 3]))
        tdir2 = unit(0.75 * unit(ts3[:, :3, 3] - ts2[:, :3, 3]) + 0.25 * unit(tvb2[:, :3, 3] - tvb1[:, :3, 3]))
        tdir3 = unit(0.55 * unit(ts3[:, :3, 0]) + 0.45 * unit(tvb2[:, :3, 0]))

        jt1 = idx("thumb_01"); jt2 = idx("thumb_02"); jt3 = idx("thumb_03")
        par_t1 = dst[:, jh] @ V9_PAR_LOCAL[f"thumb_01_{side}"]
        pt1 = par_t1[:, :3, 3]
        R_t1_base = par_t1[:, :3, :3]
        R_rel1 = R_t1_base.swapaxes(-1, -2) @ pivot(R_t1_base, tdir1)
        e1 = Rotation.from_matrix(R_rel1.reshape(-1, 3, 3)).as_euler("yxz").reshape(T1, 3)
        e1[:, 0] = np.clip(e1[:, 0], np.radians(-10.0), np.radians(10.0))
        e1[:, 1] = np.clip(e1[:, 1], np.radians(-18.0), np.radians(20.0))
        e1[:, 2] = np.clip(e1[:, 2], np.radians(-8.0), np.radians(38.0))
        Rt1 = R_t1_base @ Rotation.from_euler("yxz", e1).as_matrix()
        dst[:, jt1, :3, 3] = pt1; dst[:, jt1, :3, :3] = Rt1

        pt2 = pt1 + Rt1[:, :, 1] * L_V9[f"thumb_02_{side}"]
        R_t2_par = V9_PAR_ROT[f"thumb_02_{side}"]
        th_t2_rest = float(np.arctan2(-R_t2_par[0, 1], R_t2_par[1, 1]))
        R_t2_zero = Rt1 @ Rotation.from_rotvec(np.array([0.0, 0.0, -th_t2_rest])).as_matrix() @ R_t2_par
        td2_loc = mv(R_t2_zero.swapaxes(-1, -2), tdir2)
        tflex2 = np.clip(np.arctan2(-td2_loc[:, 0], td2_loc[:, 1]), np.radians(8.0), np.radians(48.0))
        tsplay2 = np.clip(np.arctan2(td2_loc[:, 2], np.hypot(td2_loc[:, 0], td2_loc[:, 1])), np.radians(-6.0), np.radians(6.0))
        Rt2 = R_t2_zero @ Rotation.from_euler("zxy", np.stack([tflex2, tsplay2, np.zeros(T1)], axis=-1)).as_matrix()
        dst[:, jt2, :3, 3] = pt2; dst[:, jt2, :3, :3] = Rt2

        pt3 = pt2 + Rt2[:, :, 1] * L_V9[f"thumb_03_{side}"]
        td3_loc = mv(Rt2.swapaxes(-1, -2), tdir3)
        tflex3 = np.clip(np.arctan2(-td3_loc[:, 0], td3_loc[:, 1]), np.radians(4.0), np.radians(48.0))
        Rt3 = Rt2 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), tflex3], axis=-1)).as_matrix()
        dst[:, jt3, :3, 3] = pt3; dst[:, jt3, :3, :3] = Rt3

        flex_cfg = cal["left_grip_flex" if side == "l" else "right_grip_flex"]
        for dig_name, deg_tup in flex_cfg.items():
            apply_finger_flex(dst, side, dig_name, deg_tup, grip_w)

        # Blend left finger/metacarpal parent-local rotations into approved M249 handguard grasp when gripping V7 handguard!
        if use_m249_l and np.max(grip_w) > 1e-5:
            for bn in left_f_order:
                fj = bidx[bn]; pj = bind_parents[fj]
                R_src_loc = np.einsum("tji,tjk->tik", dst[:, pj, :3, :3], dst[:, fj, :3, :3])
                R_bl = turn(R_src_loc, np.broadcast_to(f_app_loc[bn], (T1, 3, 3)), grip_w)
                off_loc = V9_PAR_LOCAL[bn][:3, 3]
                dst[:, fj, :3, 3] = dst[:, pj, :3, 3] + mv(dst[:, pj, :3, :3], np.broadcast_to(off_loc, (T1, 3)))
                dst[:, fj, :3, :3] = dst[:, pj, :3, :3] @ R_bl

    # -----------------------------------------------------------------------
    # QJB-201 41 Articulated Mechanisms
    # -----------------------------------------------------------------------
    inv_root = inv(root); inv_root0 = inv(root[0])
    eye3 = np.broadcast_to(np.eye(3), (T1, 3, 3))

    def gun_delta(src_bone):
        rel0 = inv_root0 @ b[0, jid[src_bone]]
        rel_t = inv_root @ b[:, jid[src_bone]]
        return rel_t[:, :3, 3] - rel0[:3, 3], rel_t[:, :3, :3] @ rel0[:3, :3].T

    def hinge_part(piv_key, dr_mat, dp_extra=None):
        piv = PIVOTS[piv_key] * mscale
        off = piv - mv(dr_mat, piv)
        if dp_extra is not None:
            off = off + dp_extra
        return body @ mat(dr_mat, off)

    # 1. Short Forward Feed Cover (LMG201_Cover hinged at [-0.08, 23.20, 6.98] cm, capped at 88 deg!)
    if src.tag == "finn" and "j_receiverlid" in jid:
        _, dr_cov = gun_delta("j_receiverlid")
        rv_c = Rotation.from_matrix(dr_cov).as_rotvec()
        ang_c = np.linalg.norm(rv_c, axis=-1)
        max_rad = np.radians(float(cal.get("cover_max_deg", 88.0)))
        # Map FiNN's 138.5 deg lid smoothly onto QJB-201's exact 88.0 deg hinge stop!
        scale_c = np.minimum(1.0, max_rad / np.radians(138.5))
        dr_cov = Rotation.from_rotvec(rv_c * scale_c).as_matrix()
        cover_m = hinge_part("LMG201_Cover", dr_cov)
    else:
        cover_m = body

    # 2. Real 2-Part Right-Side Folding Charging Handle (`LMG201_ChargeBase` + `LMG201_ChargeLever`, non-reciprocating during fire!)
    #    Note: On real QJB-201, the folding charging handle is non-reciprocating when firing; subtle 0.4 cm recoil vibration only.
    chg_y = np.zeros(T1, dtype="d")
    if clip.key in ("fire", "fire_ads"):
        rec = np.exp(-np.maximum(0.0, TIME - 0.012) * 38.0) * smooth(0.0, 0.014, TIME)
        chg_y = -0.35 * rec
    charge_dp = np.zeros((T1, 3), dtype="d"); charge_dp[:, 1] = chg_y
    charge_base_m = body @ mat(p=charge_dp)
    charge_lever_m = charge_base_m.copy()

    # 3. Trigger
    if "j_trigger" in jid:
        _, dr_tr = gun_delta("j_trigger")
    else:
        dr_tr = eye3
    if clip.key in ("fire", "fire_ads"):
        tr_pull = smooth(0.0, 0.015, TIME) * (1.0 - smooth(0.045, 0.11, TIME))
        zeros = np.zeros(T1, dtype="d")
        dr_tr = Rotation.from_rotvec(np.stack([np.radians(-18.0 * tr_pull), zeros, zeros], axis=-1)).as_matrix() @ dr_tr
    trigger_m = hinge_part("LMG201_Trigger", dr_tr)

    # 4. Articulated Bipod (forward-folded default, deploys 88 deg cleanly on bipod_in/out!)
    bipod_base_m = body
    if clip.key == "bipod_in":
        b_open = quintic((TIME - 0.06) / 0.36); b_open[0] = 0.0
    elif clip.key == "bipod_out":
        b_open = 1.0 - quintic((TIME - 0.04) / 0.36); b_open[0] = 1.0
    else:
        b_open = np.zeros(T1, dtype="d")
    dr_legA = turn(np.broadcast_to(BIPOD_FOLDED_MATS["LMG201_BipodLegA"], (T1, 3, 3)), eye3, b_open)
    dr_legB = turn(np.broadcast_to(BIPOD_FOLDED_MATS["LMG201_BipodLegB"], (T1, 3, 3)), eye3, b_open)
    bipod_legA_m = hinge_part("LMG201_BipodLegA", dr_legA)
    bipod_legB_m = hinge_part("LMG201_BipodLegB", dr_legB)

    # 5. Curved 40-rd Bottom Mag & 75-rd Circular Bottom Drum (exact rigid_prop around AK-47 magwell mouth!)
    if src.tag == "ak47":
        def ak_rigid_at_seat(bone_name, t_seat):
            p_s = basis(clip.sample([t_seat]))
            p_s[0] = T_AK_TO_FINN_WORLD @ p_s[0]
            root_s = p_s[0, jid["tag_sling"]] @ mat(C.T)
            body_s = root_s @ mat(p=gun_off)
            m_seat = p_s[0, jid[bone_name]]
            # Exact rigid transform keeping magwell mouth pivot 100% locked to QJB-201 magwell at t_seat!
            return b[:, jid[bone_name]] @ inv(m_seat) @ body_s

        if clip.key == "reload":
            mag40_old = ak_rigid_at_seat("j_mag1", 0.0)
            mag40_new = ak_rigid_at_seat("j_mag2", 1.600)
            drum75_old = body; drum75_new = body
        elif clip.key == "reload_empty":
            mag40_old = ak_rigid_at_seat("j_mag2", 0.0)
            mag40_new = ak_rigid_at_seat("j_mag1", 2.133)
            drum75_old = body; drum75_new = body
        elif clip.key == "reload_drum":
            drum75_old = ak_rigid_at_seat("j_mag1", 0.0)
            drum75_new = drum75_old
            mag40_old = body; mag40_new = body
        else:  # reload_empty_drum
            drum75_old = ak_rigid_at_seat("j_mag1", 0.0)
            drum75_new = ak_rigid_at_seat("j_mag2", 2.133)
            mag40_old = body; mag40_new = body
    else:
        mag40_old = body; mag40_new = body
        drum75_old = body; drum75_new = body

    # 6. 150-rd 1000D Cordura Cloth Pouch + Base Belt/Link Placeholders (refined by belt_physics.py C++ FPKMSoftChain port!)
    if src.tag == "finn":
        dp_box, dr_box = gun_delta("j_mag1")
        box_m = hinge_part("LMG201_Box", dr_box, dp_extra=dp_box)
    else:
        box_m = body
    belt_mats = [box_m for _ in range(14)]
    link_mats = [box_m for _ in range(14)]

    actors = [
        body, cover_m, charge_base_m, charge_lever_m, trigger_m,
        bipod_base_m, bipod_legA_m, bipod_legB_m,
        mag40_old, mag40_new, drum75_old, drum75_new,
        box_m, box_m,
    ] + belt_mats + link_mats + belt_mats + link_mats + [cam]

    return dst[1:], np.stack(actors, 1)[1:], desc, np.stack(grip_weights, 1)[1:]


# NightjarN9 + Thumb_R12 distal fingertip volume calibration in rest space
for _j, _key in enumerate(bones):
    if "_03_" in _key:
        _c = bind[_j, :3, 3]
        _axis = bind[_j, :3, 1]
        _long = (ref - _c) @ _axis
        _fac = 0.38 if _key.startswith("thumb") else 0.34 if _key.startswith("index") else 0.32 if _key.startswith(("middle", "ring")) else 0.25
        ref -= np.maximum(0.0, _long - 0.40)[:, None] * _axis * (wts[:, _j, None] ** 0.8) * _fac


def deform(dst):
    y = np.empty((len(dst), len(ref), 3), "f")
    skin = dst @ inv(bind)
    for f, a in enumerate(skin):
        mix = (wts @ a[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)
        y[f] = mv(mix[:, :, :3], ref) + mix[:, :, 3]
    return y
