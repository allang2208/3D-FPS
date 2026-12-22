"""PKM (ARC9 MW2019 arc9_cod2019_lm_pkm / c_lmg_pkm.mdl) -> V9 First-Person Arms R6 Direct Retargeting Solver.
Inherits all proven M4A1/AKM/Dual1911 anatomical & engineering standards from day 1:
1. True UE5 V9 open-hand rest mesh & anatomical skeleton (`bind.npz` + `v9_bind_origins` + `rigid_corrections.T`).
2. Strict zero-twist 10-digit anatomical solver (`Thumb_R12` & `NightjarFingers_R4` discipline) preserving exact V9 bone lengths.
3. Approved `NightjarN9` distal fingertip volume calibration.
4. Rigid hand-to-gun anchoring across idle/ADS/fire/walk/sprint/bipod + single-hand anchors on inspect/super_sprint/jam_fix.
5. Full 55-part articulated PKM mechanism tracking:
   - Receiver (`WPN_root`), Top Cover (`PKM_Cover`), Feed Tray (`PKM_Tray`), Rear Latch (`PKM_Latch`),
   - Right-side Charging Handle (`PKM_Charge`) + Internal Bolt Carrier (`PKM_InnerCarrier`), Trigger (`PKM_Trigger`),
   - Articulated Barrel Carry Handle (`PKM_CarryHandle`) hinged around barrel axis `[0, 33.15, 7.785]` driven by MW19 `j_carryinghandleclasp`,
   - Dual Ammo Boxes (`PKM_Box`/`PKM_BoxLid` + `New_PKM_Box`/`New_PKM_BoxLid`), Outgoing Spent Link (`PKM_EmptyLink`),
   - Dual 21-station articulated 7.62x54R ammo belts (`PKM_Belt_00..20` & `New_PKM_Belt_00..20`) driven by MW19 `j_b_01..08`."""
from pathlib import Path
from functools import lru_cache
import os, sys, json
os.environ['OPENBLAS_NUM_THREADS'] = '2'
os.environ['OMP_NUM_THREADS'] = '4'
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
WORK = BASE / 'Work' / HERE.name

DE50X_ART = Path(os.environ.get(
    'FPS_DE50X_ART_ROOT',
    'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216'))
TARGET_DIR = DE50X_ART / 'V9_Retarget_Base_A'
V9_NPZ_PATH = BASE / 'Work/DE50XReview_R51_20261217/V9.npz'
ATRIUM_PATH = BASE / 'Work/DE50XReview_R51_20261217/atrium.png'

meta = json.loads((TARGET_DIR / 'Target.json').read_text(encoding='utf8'))
V = np.load(TARGET_DIR / 'Recipe/surface.npz')
wts = V['weights'].astype('d')
bones = meta['bones']
bidx = {n: i for i, n in enumerate(bones)}
bind_parents = [bidx[p] if p in bidx else -1 for p in meta['parents']]

# True UE5 V9 open-hand rest mesh & anatomical skeleton
_V9_OPEN = np.load(BASE / 'Work/DE50XViewStudy_R4_20261216/bind.npz', allow_pickle=True)
ref = (_V9_OPEN['positions'].astype('d') @ np.diag([1.0, -1.0, 1.0])).copy()
_bind_closed = np.array([meta['controls'][n]['rest'] for n in bones], dtype='d')
_dr_open = np.array(meta['rigid_corrections'], dtype='d')
bind = np.tile(np.eye(4), (len(bones), 1, 1))
bind[:, :3, 3] = np.array(meta['v9_bind_origins'], dtype='d')
bind[:, :3, :3] = _dr_open.swapaxes(-1, -2) @ _bind_closed[:, :3, :3]

F_v9 = np.load(V9_NPZ_PATH)
faces = F_v9['vi'][F_v9['tri']]
parts_meta = json.loads((WORK / 'parts_meta.json').read_text(encoding='utf8'))

# ---------------------------------------------------------------------------
# Linear algebra helpers
# ---------------------------------------------------------------------------
def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-10)

def mv(r, x):
    return np.einsum('...ij,...j->...i', r, x)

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

def win(f, u, v, w, x):
    return smooth(u, v, f) * (1.0 - smooth(w, x, f))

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
# Trigger-aligned baseline offset from MW19 tag_sling to FPSGAME WPN_root (refined via calibration.json)
GUN_OFFSET_CM = np.array([0.0, 7.60, -6.25])

def basis(x):
    y = x.copy()
    y[..., :3, :3] = C @ x[..., :3, :3]
    y[..., :3, 3] = mv(C, x[..., :3, 3]) * S
    return y

def camframe(src):
    m = inv(src)
    angles = Rotation.from_matrix(m[:, :3, :3]).as_euler('xyz')
    r = Rotation.from_euler('XZY', angles[:, [0, 2, 1]] * [1, -1, -1]).as_matrix()
    return mat(C @ r @ C.T @ CAM, mv(C, -mv(r, m[:, :3, 3])) * S)

def lookup(n):
    side = 'le' if n.endswith('_l') else 'ri'
    k = n[:-2]
    basic = {'clavicle': 'clavicle', 'upperarm': 'shoulder', 'lowerarm': 'elbow', 'hand': 'wrist'}
    if k in basic:
        return f'j_{basic[k]}_{side}'
    if 'twist' in k:
        return f'j_{"shouldertwist" if k.startswith("upper") else "wristfronttwist1"}_{side}'
    key, j = k.split('_')
    if key == 'middle':
        key = 'mid'
    if j == 'metacarpal':
        return f'j_meta{key}_{side}_1'
    return f'j_{key}_{side}_{int(j)}'

# ---------------------------------------------------------------------------
# Source clip & additive layer composer for ARC9 c_lmg_pkm.mdl
# ---------------------------------------------------------------------------
sdata = json.loads((WORK / 'source.json').read_text(encoding='utf8'))
seqs = sdata['sequences']
anims = sdata['anims']
names = sdata['names']
idsrc = {n: i for i, n in enumerate(names)}
src_parents = np.array(sdata['parents'])

def seq_anim_idx(sname, slot=0):
    return seqs[sname]['anim_indices'][slot]

@lru_cache(maxsize=64)
def anim_track(anim_idx):
    x = np.load(WORK / 'native' / f'anim_{anim_idx:02d}.npz')
    return x['p'].astype('d'), x['q'].astype('d')

@lru_cache(maxsize=64)
def seq_weights(sname):
    si = seqs[sname]['index']
    return np.load(WORK / 'native' / f'weights_{si:02d}.npy').astype('d')

def local_anim(anim_idx):
    p, q = anim_track(anim_idx)
    return p, mats(q)

def weighted(dr, f):
    rv = Rotation.from_matrix(dr.reshape(-1, 3, 3)).as_rotvec().reshape(dr.shape[:-1])
    return Rotation.from_rotvec((rv * f[..., None]).reshape(-1, 3)).as_matrix().reshape(dr.shape)

def apply_layer(p, r, anim_idx, w_vec, frac=1.0, indexer=None, subtract_first=False):
    dp, dr = local_anim(anim_idx)
    if subtract_first:
        dp = dp - dp[:1]
        dr = np.einsum('...ij,...jk->...ik', dr[:1].swapaxes(-1, -2), dr)
    if indexer is not None:
        dp = dp[indexer]
        dr = dr[indexer]
    count = max(len(p), len(dp))
    if len(p) == 1 and count != 1:
        p = np.repeat(p, count, 0)
        r = np.repeat(r, count, 0)
    if len(dp) == 1 and count != 1:
        dp = np.repeat(dp, count, 0)
        dr = np.repeat(dr, count, 0)
    s = np.asarray(frac).reshape(-1, 1) * w_vec[None, :]
    return p + dp * s[..., None], r @ weighted(dr, s)

class Clip:
    def __init__(self, p, q, fps=30.0):
        self.names = names
        self.par = src_parents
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
        if self.count > 1:
            self.jump = np.linalg.norm(np.diff(self.p, axis=0), axis=-1) > 18.0
        else:
            self.jump = np.zeros((1, len(names)), dtype=bool)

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
            alpha_v = np.zeros((len(i), len(names)))
        v = alpha_v[:, :, None]
        a = self.q[i]
        b = self.q[j]
        dot = (a * b).sum(2, keepdims=True)
        b = b * np.where(dot < 0.0, -1.0, 1.0)
        theta = np.maximum(np.arccos(np.abs(dot).clip(0.0, 1.0)), 1e-7)
        q = (np.sin((1.0 - v) * theta) * a + np.sin(v * theta) * b) / np.sin(theta)
        q = np.where(is_jump[:, :, None], np.where(alpha_v[:, :, None] >= 0.5, b, a), q) if self.count > 1 else a
        p_interp = self.p[i] * (1.0 - v) + self.p[j] * v
        return self.world(p_interp, q)

ANIM_IDLE = seq_anim_idx('idle', 0)  # 45
ANIM_WALK = seq_anim_idx('blend_walk', 1)  # 3 (113f @ 30fps)
ANIM_MOVE = seq_anim_idx('blend_move', 1)  # 7 (73f @ 30fps)
ANIM_SPRINT_OFF = seq_anim_idx('sprint_offset', 1)  # 20
ANIM_SPRINT_IN = seq_anim_idx('a_walk_to_sprint', 0)  # 9 (11f)
ANIM_SPRINT_OUT = seq_anim_idx('a_sprint_to_walk', 0)  # 12 (11f)
ANIM_SPRINT_LOOP = seq_anim_idx('sprint_loop', 0)  # 15 (65f)
ANIM_SS_IN = seq_anim_idx('a_walk_to_super_sprint', 0)  # 37 (11f)
ANIM_SS_OUT = seq_anim_idx('a_super_sprint_to_walk', 0)  # 40 (11f)
ANIM_SS_LOOP = seq_anim_idx('super_sprint_loop', 0)  # 43 (181f = 3 identical 60f cycles)
ANIM_BIPOD_IN = seq_anim_idx('a_landdelta', 0)  # 28 (24f)
ANIM_BIPOD_OUT = seq_anim_idx('a_jog_to_walk', 0)  # 25 (19f)
ANIM_JOG_OUT = seq_anim_idx('a_jog_to_walk', 0)  # 25 (19f)

_MW19_IDLE_REF_DIR = Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKM_MW19_20261218/R1/Animation/Poses')

@lru_cache(maxsize=4)
def _load_mw19_idle_delta(kind: str):
    """Authentic MW2019 standing/ADS breathing delta (from a_idle_active) for heavy LMG idle."""
    z = np.load(_MW19_IDLE_REF_DIR / f'{kind}.npz')
    t_ref = z['t'].astype('d')
    acts = z['actors'][:, 0].astype('d')
    dp = acts[:, :3, 3] - acts[0, :3, 3]
    rv = Rotation.from_matrix(acts[:, :3, :3] @ acts[0, :3, :3].T).as_rotvec()
    # Guarantee exact 0.0000 loop closure at t=0 and t=dur
    dp[0] = 0.0; dp[-1] = 0.0
    rv[0] = 0.0; rv[-1] = 0.0
    return t_ref, dp, rv

def _sample_mw19_idle_delta(kind: str, times, scale: float):
    t_ref, dp_ref, rv_ref = _load_mw19_idle_delta(kind)
    tq = np.clip(np.asarray(times, dtype='d'), 0.0, t_ref[-1])
    dp = np.column_stack([np.interp(tq, t_ref, dp_ref[:, c]) for c in range(3)]) * scale
    rv = np.column_stack([np.interp(tq, t_ref, rv_ref[:, c]) for c in range(3)]) * scale
    dp[0] = 0.0; rv[0] = 0.0
    return dp, rv

idle_base_clip = Clip(*anim_track(ANIM_IDLE), fps=30.0)
basepose = idle_base_clip.sample([0.0])

# Map clean FPSGAME clip keys -> c_lmg_pkm.mdl source composition
def make_clip(key):
    neutral_p, neutral_r = local_anim(ANIM_IDLE)
    p0 = neutral_p[:1]; r0 = neutral_r[:1]
    links = []
    speed = 30.0
    label = key
    num = ANIM_IDLE

    if key == 'idle':
        # Authentic MW2019 25.667s standing tactical breathing (replaces erroneous 0.35x a_move jogging loop!)
        p = np.repeat(p0, 771, 0); r = np.repeat(r0, 771, 0)
        links = []; speed = 30.0; num = ANIM_IDLE; label = 'idle'
    elif key == 'aim_idle':
        # Calm 3.000s ADS breathing hold (replaces erroneous 0.14x a_move jogging jitter!)
        p = np.repeat(p0, 91, 0); r = np.repeat(r0, 91, 0)
        links = []; speed = 30.0; num = ANIM_IDLE; label = 'aim_idle'
    elif key == 'ads_in':
        # 12 frames @ 30fps = 0.367s heavy LMG shoulder raise
        p = np.repeat(p0, 12, 0); r = np.repeat(r0, 12, 0)
        speed = 30.0; num = ANIM_IDLE; label = 'ads_in'
    elif key == 'ads_out':
        p = np.repeat(p0, 11, 0); r = np.repeat(r0, 11, 0)
        speed = 30.0; num = ANIM_IDLE; label = 'ads_out'
    elif key == 'walk_loop':
        # Authentic MW2019 slow/crouch walk (blend_walk / a_walk, 113f = 3.733s, 4 strides, rot=1.27 deg)
        w = seq_weights('blend_walk')
        p, r = apply_layer(p0, r0, ANIM_WALK, w, frac=1.0)
        links = [ANIM_WALK]; speed = 30.0; num = ANIM_WALK; label = 'walk_loop'
    elif key == 'jog_loop':
        # Authentic MW2019 normal W-key walk / jog (blend_move / a_move, 73f = 2.400s, 4 strides, rot=7.38 deg)
        w = seq_weights('blend_move')
        p, r = apply_layer(p0, r0, ANIM_MOVE, w, frac=1.0)
        links = [ANIM_MOVE]; speed = 30.0; num = ANIM_MOVE; label = 'jog_loop'
    elif key == 'jog_out':
        # Authentic MW2019 walk-stop settle (a_jog_to_walk, 19f = 0.600s) with C2 tail closure to idle[0]
        w = seq_weights('a_jog_to_walk')
        p, r = apply_layer(p0, r0, ANIM_JOG_OUT, w, frac=1.0)
        n_f = len(p)
        k_start = max(1, n_f - 6)
        for fi in range(k_start, n_f):
            u = quintic((fi - k_start + 1) / float(n_f - k_start))
            p[fi] = p[fi] * (1.0 - u) + p0[0] * u
            r[fi] = turn(r[fi], r0[0], u)
        links = [ANIM_JOG_OUT]; speed = 30.0; num = ANIM_JOG_OUT; label = 'jog_out'
    elif key == 'sprint_in':
        w = seq_weights('a_walk_to_sprint')
        p, r = apply_layer(p0, r0, ANIM_SPRINT_IN, w, frac=1.0)
        links = [ANIM_SPRINT_IN]; speed = 30.0; num = ANIM_SPRINT_IN; label = 'sprint_in'
    elif key == 'sprint_loop':
        w_off = seq_weights('sprint_offset')
        w_lp = seq_weights('sprint_loop')
        p, r = apply_layer(p0, r0, ANIM_SPRINT_OFF, w_off, frac=1.0, indexer=[0])
        p, r = apply_layer(p, r, ANIM_SPRINT_LOOP, w_lp, frac=1.0)
        links = [ANIM_SPRINT_OFF, ANIM_SPRINT_LOOP]; speed = 30.0; num = ANIM_SPRINT_LOOP; label = 'sprint_loop'
    elif key == 'sprint_out':
        w = seq_weights('a_sprint_to_walk')
        p, r = apply_layer(p0, r0, ANIM_SPRINT_OUT, w, frac=1.0)
        links = [ANIM_SPRINT_OUT]; speed = 30.0; num = ANIM_SPRINT_OUT; label = 'sprint_out'
    elif key == 'super_sprint_in':
        w = seq_weights('a_walk_to_super_sprint')
        p, r = apply_layer(p0, r0, ANIM_SS_IN, w, frac=1.0)
        links = [ANIM_SS_IN]; speed = 30.0; num = ANIM_SS_IN; label = 'super_sprint_in'
    elif key == 'super_sprint_loop':
        # Single clean 61-frame (2.000s) periodic cycle extracted from 181f (3 identical 60f cycles)
        w_in = seq_weights('a_walk_to_super_sprint')
        w_lp = seq_weights('super_sprint_loop')
        p, r = apply_layer(p0, r0, ANIM_SS_IN, w_in, frac=1.0, indexer=[-1])
        p, r = apply_layer(p, r, ANIM_SS_LOOP, w_lp, frac=1.0, indexer=list(range(61)), subtract_first=True)
        links = [ANIM_SS_IN, ANIM_SS_LOOP]; speed = 30.0; num = ANIM_SS_LOOP; label = 'super_sprint_loop'
    elif key == 'super_sprint_out':
        w = seq_weights('a_super_sprint_to_walk')
        p, r = apply_layer(p0, r0, ANIM_SS_OUT, w, frac=1.0)
        links = [ANIM_SS_OUT]; speed = 30.0; num = ANIM_SS_OUT; label = 'super_sprint_out'
    elif key == 'bipod_in':
        w = seq_weights('a_landdelta')
        p, r = apply_layer(p0, r0, ANIM_BIPOD_IN, w, frac=1.0)
        links = [ANIM_BIPOD_IN]; speed = 30.0; num = ANIM_BIPOD_IN; label = 'bipod_in'
    elif key == 'bipod_out':
        w = seq_weights('a_jog_to_walk')
        p, r = apply_layer(p0, r0, ANIM_BIPOD_OUT, w, frac=1.0)
        links = [ANIM_BIPOD_OUT]; speed = 30.0; num = ANIM_BIPOD_OUT; label = 'bipod_out'
    elif key == 'fire':
        num = seq_anim_idx('shoot1', 0)
        p, r = local_anim(num); speed = anims[num]['fps']; label = 'shoot1'
    elif key == 'fire_ads':
        num = seq_anim_idx('shoot1', 1)
        p, r = local_anim(num); speed = anims[num]['fps']; label = 'shoot1'
    else:
        src_map = {
            'draw_first': 'draw',
            'draw': 'draw_short',
            'holster': 'holster',
            'reload': 'reload_short',
            'reload_empty': 'reload',
            'reload_fast': 'reload_fast',
            'reload_fast_empty': 'reload_fast_empty',
            'inspect': 'lookat01',
            'melee': 'melee',
            'jam_fix': 'jam_fix',
        }
        label = src_map[key]
        num = seq_anim_idx(label, 0)
        p, r = local_anim(num)
        speed = anims[num]['fps']

    c = Clip(p, quat(r), speed)
    c.key = key
    c.label = label
    c.num = num
    c.layers = links
    return c

# ---------------------------------------------------------------------------
# Anatomical R6 Alignment (Arm & Hand frames only; fingers use pure twist-free Swing-FK!)
# ---------------------------------------------------------------------------
_W_idle = basis(basepose)[0]

def _compute_R_align():
    R_align = np.tile(np.eye(3), (len(bones), 1, 1))
    for side, sside in [('l', 'le'), ('r', 'ri')]:
        vh = bidx[f'hand_{side}']
        vf_h = unit(bind[bidx[f'middle_01_{side}'], :3, 3] - bind[vh, :3, 3])
        vl_h = unit(bind[bidx[f'index_01_{side}'], :3, 3] - bind[bidx[f'ring_01_{side}'], :3, 3])
        F_v9_h = build_ortho(vf_h, np.cross(vf_h, vl_h))

        sh = idsrc[f'j_wrist_{sside}']
        sf_h = unit(_W_idle[idsrc[f'j_mid_{sside}_1'], :3, 3] - _W_idle[sh, :3, 3])
        sl_h = unit(_W_idle[idsrc[f'j_index_{sside}_1'], :3, 3] - _W_idle[idsrc[f'j_ring_{sside}_1'], :3, 3])
        F_sr_h = build_ortho(sf_h, np.cross(sf_h, sl_h))
        R_align[vh] = (_W_idle[sh, :3, :3].T @ F_sr_h) @ (bind[vh, :3, :3].T @ F_v9_h).T

        vu = bidx[f'upperarm_{side}']; vl = bidx[f'lowerarm_{side}']; vc = bidx[f'clavicle_{side}']
        v_ua = unit(bind[vl, :3, 3] - bind[vu, :3, 3])
        v_la = unit(bind[vh, :3, 3] - bind[vl, :3, 3])
        v_el_n = unit(np.cross(v_ua, v_la))

        su = idsrc[f'j_shoulder_{sside}']; sl = idsrc[f'j_elbow_{sside}']; sc = idsrc[f'j_clavicle_{sside}']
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

        for prefix, p_vj, p_sj in [('upperarm', vu, su), ('lowerarm', vl, sl)]:
            for t in ('01', '02'):
                tj = bidx[f'{prefix}_twist_{t}_{side}']
                stj = idsrc[lookup(f'{prefix}_twist_{t}_{side}')]
                F_v9 = build_ortho(bind[tj, :3, 1], v_el_n)
                F_sr = build_ortho(_W_idle[stj, :3, 0], s_el_n)
                R_align[tj] = (_W_idle[stj, :3, :3].T @ F_sr) @ (bind[tj, :3, :3].T @ F_v9).T
    return R_align

R_ALIGN = _compute_R_align()

L_V9 = {n: float(norm(bind[bidx[n], :3, 3] - bind[bind_parents[bidx[n]], :3, 3]))
        for n in bones if bind_parents[bidx[n]] >= 0}
V9_PAR_LOCAL = {}
V9_PAR_ROT = {}
for n in bones:
    j = bidx[n]; pi = bind_parents[j]
    if pi >= 0:
        V9_PAR_LOCAL[n] = inv(bind[pi]) @ bind[j]
        V9_PAR_ROT[n] = bind[pi, :3, :3].T @ bind[j, :3, :3]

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
    return [bidx[f'{digit}_0{j}_{side}'] for j in (1, 2, 3)]

def apply_finger_flex(dst, side, digit, deg_tuple, weight):
    js = chain_ids(digit, side)
    f1, f2, f3 = deg_tuple[0], deg_tuple[1], deg_tuple[2]
    sp1 = deg_tuple[3] if len(deg_tuple) > 3 else 0.0
    w = weight
    if np.max(w) < 1e-6:
        return
    rot_specs = [
        (0, np.array([sp1, 0.0, f1])),
        (1, np.array([0.0, 0.0, f2])),
        (2, np.array([0.0, 0.0, f3])),
    ]
    for ord_i, ang_deg in rot_specs:
        if np.linalg.norm(ang_deg) < 1e-6:
            continue
        ang_rad = np.radians(ang_deg)[None, :] * w[:, None]
        R_loc = Rotation.from_euler('xyz', ang_rad).as_matrix()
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
# PKM 55 Articulated Parts + Camera = 56 Actor Matrices
# ---------------------------------------------------------------------------
BASE_PARTS = [
    'WPN_root',
    'PKM_Cover',
    'PKM_Tray',
    'PKM_Latch',
    'PKM_Charge',
    'PKM_InnerCarrier',
    'PKM_Trigger',
    'PKM_CarryHandle',
    'PKM_Box',
    'PKM_BoxLid',
    'PKM_EmptyLink',
    'New_PKM_Box',
    'New_PKM_BoxLid',
]
OLD_BELT_PARTS = [f'PKM_Belt_{i:02d}' for i in range(21)]
NEW_BELT_PARTS = [f'New_PKM_Belt_{i:02d}' for i in range(21)]
PART_NAMES = BASE_PARTS + OLD_BELT_PARTS + NEW_BELT_PARTS + ['Camera']
CAM_IDX = len(PART_NAMES) - 1
PART_IDX = {n: i for i, n in enumerate(PART_NAMES)}

PKM_PIVOTS = {k: np.array(v, dtype='d') for k, v in parts_meta['pivots_cm'].items()}

CAL_FILE = WORK / 'calibration.json'
def load_cal():
    defaults = dict(
        gun_offset_cm=GUN_OFFSET_CM.tolist(),
        model_scale=MODEL_SCALE,
        # Tight-grip offsets in PKM body-local cm (+X right, +Y fwd, +Z up)
        left_hand_grip_off=[0.0, 0.0, 0.0],
        left_hand_euler_deg=[0.0, 0.0, 0.0],
        right_hand_grip_off=[0.0, 0.0, 0.0],
        right_hand_euler_deg=[0.0, 0.0, 0.0],
        left_grip_flex=dict(
            thumb=[0.0, 0.0, 0.0, 0.0],
            index=[0.0, 0.0, 0.0, 0.0],
            middle=[0.0, 0.0, 0.0, 0.0],
            ring=[0.0, 0.0, 0.0, 0.0],
            pinky=[0.0, 0.0, 0.0, 0.0],
        ),
        right_grip_flex=dict(
            thumb=[0.0, 0.0, 0.0, 0.0],
            index=[0.0, 0.0, 0.0, 0.0],
            middle=[0.0, 0.0, 0.0, 0.0],
            ring=[0.0, 0.0, 0.0, 0.0],
            pinky=[0.0, 0.0, 0.0, 0.0],
        ),
        bolt_travel_scale=0.88,
        cover_rot_scale=1.0,
        # Analytical 3-point ADS sight alignment (eye relief behind RearSight, Z tweak)
        ads_eye_relief_cm=22.5,
        ads_z_bias_cm=-0.12,
        ads_pitch_deg=0.0,
    )
    if CAL_FILE.exists():
        defaults.update(json.loads(CAL_FILE.read_text(encoding='utf8')))
    return defaults


def compute_ads_gun_transform(cam0, body0, mscale, eye_relief=22.5, z_bias=-0.12, pitch_deg=0.0):
    """Exact 3-point ADS alignment placing PKM WPN_RearSight & WPN_FrontSight on the camera optical axis."""
    rear = PKM_PIVOTS['WPN_RearSight'] * mscale
    front = PKM_PIVOTS['WPN_FrontSight'] * mscale
    # Camera world basis: cam_right = +X_cam, cam_up = +Y_cam, cam_fwd = -Z_cam
    cam_pos = cam0[:3, 3]
    cam_r = cam0[:3, 0]
    cam_u = cam0[:3, 1]
    cam_f = -cam0[:3, 2]
    # Desired weapon axes in world space: +X_wpn = cam_r, +Y_wpn = cam_f, +Z_wpn = cam_u
    R_ads = np.stack([cam_r, cam_f, cam_u], axis=1)
    # Sight line slope in gun local Y-Z
    sight_v = front - rear
    slope_pitch = -np.arctan2(sight_v[2], max(sight_v[1], 1e-6)) + np.radians(pitch_deg)
    slope_yaw = np.arctan2(sight_v[0], max(sight_v[1], 1e-6))
    R_ads = R_ads @ Rotation.from_euler('xz', [slope_pitch, slope_yaw]).as_matrix()
    # Place rear sight on camera optical axis at eye_relief distance (+ subtle z_bias for clear iron sight picture)
    rear_world_tgt = cam_pos + cam_f * eye_relief + cam_u * z_bias
    p_ads = rear_world_tgt - R_ads @ rear
    M_ads = mat(R_ads, p_ads)
    return M_ads @ inv(body0)


def reload_swap_time(clip_key):
    if clip_key in ('reload', 'reload_empty'):
        return 4.233333  # f127 @ 30fps (j_mag1 offscreen peak 155.2 cm)
    if clip_key in ('reload_fast', 'reload_fast_empty'):
        return 2.933333  # f88 @ 30fps (j_mag1 offscreen peak 136.1 cm)
    return None


def compute_part_visibility(clip_key, times):
    """Per-frame visibility flags [old_box, old_belt, new_box, new_belt, empty_link] matching PKMLowpolyWeaponAssets::SetSections."""
    T = len(times)
    vis = np.zeros((T, 5), dtype=bool)
    t_sw = reload_swap_time(clip_key)
    if t_sw is None:
        vis[:, 0] = True   # OldBox
        vis[:, 1] = True   # OldBelt
        vis[:, 2] = False  # NewBox
        vis[:, 3] = False  # NewBelt
        vis[:, 4] = True   # EmptyLink
    else:
        is_empty = clip_key.endswith('_empty')
        before = times < t_sw
        after = ~before
        vis[:, 0] = before
        vis[:, 1] = before & (not is_empty)
        vis[:, 2] = after
        vis[:, 3] = after
        # Hide spent link once belt clears / old box unlatches (never float during offscreen box swap)
        t_el_hide = 3.45 if clip_key.startswith('reload') and not clip_key.startswith('reload_fast') else 2.45
        vis[:, 4] = (times < t_el_hide) & (not is_empty)
    return vis


def get_clip(clip, times, cal_override=None):
    cal = load_cal()
    if cal_override:
        cal.update(cal_override)
    gun_off = np.array(cal['gun_offset_cm'], dtype='d')
    mscale = float(cal['model_scale'])

    p = np.concatenate((basepose, clip.sample(times)))
    TIME = np.r_[0.0, times]
    cam = camframe(p[:, idsrc['tag_camera']])
    b = basis(p)
    jid = idsrc
    desc = {n: lookup(n) for n in bones}

    root = b[:, jid['tag_sling']] @ mat(C.T)
    body = root @ mat(p=gun_off)

    # Apply authentic MW2019 calm breathing delta on idle (0.72x heavy LMG) and aim_idle (1.00x rock-steady)
    if clip.key in ('idle', 'aim_idle'):
        idle_scale = 0.72 if clip.key == 'idle' else 1.00
        dp_i, rv_i = _sample_mw19_idle_delta(clip.key, TIME, idle_scale)
        p0_g = body[0, :3, 3]
        R_i = Rotation.from_rotvec(rv_i).as_matrix()
        sh_i = mat(R_i, p0_g[None, :] + dp_i - mv(R_i, np.broadcast_to(p0_g, (len(TIME), 3))))
        cam_set = {'tag_camera', 'tag_cambone', 'tag_player', 'tag_playerhelmet', 'tag_view', 'tag_origin'}
        for j, n in enumerate(names):
            if n not in cam_set:
                b[:, j] = sh_i @ b[:, j]
        root = b[:, jid['tag_sling']] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Analytical 3-point ADS sight alignment for aim_idle / ads_in / ads_out / fire_ads
    if clip.key in ('aim_idle', 'ads_in', 'ads_out', 'fire_ads'):
        T_ads_delta = compute_ads_gun_transform(
            cam[0], body[0], mscale,
            eye_relief=float(cal.get('ads_eye_relief_cm', 22.5)),
            z_bias=float(cal.get('ads_z_bias_cm', -0.12)),
            pitch_deg=float(cal.get('ads_pitch_deg', 0.0)),
        )
        if clip.key in ('aim_idle', 'fire_ads'):
            aw = np.ones(len(TIME), dtype='d'); aw[0] = 0.0
        elif clip.key == 'ads_in':
            aw = quintic(TIME / max(clip.duration, 1e-4)); aw[0] = 0.0
        else:
            aw = 1.0 - quintic(TIME / max(clip.duration, 1e-4)); aw[0] = 0.0

        # Interpolate world delta from Identity -> T_ads_delta cleanly
        rv_ads = Rotation.from_matrix(T_ads_delta[:3, :3]).as_rotvec()
        # Pivot around body0 position so the weapon translates smoothly along straight path
        p0_g = body[0, :3, 3]
        p1_g = (T_ads_delta @ body[0])[:3, 3]
        dp_ads = p1_g - p0_g
        R_step = Rotation.from_rotvec(rv_ads[None, :] * aw[:, None]).as_matrix()
        # Rigid shift matrix keeping arms + weapon locked together into ADS!
        sh_w = mat(R_step, p0_g[None, :] + dp_ads[None, :] * aw[:, None] - mv(R_step, np.broadcast_to(p0_g, (len(TIME), 3))))
        # Apply to all weapon + hand bones (NOT camera!)
        cam_set = {'tag_camera', 'tag_cambone', 'tag_player', 'tag_playerhelmet', 'tag_view', 'tag_origin'}
        for j, n in enumerate(names):
            if n not in cam_set:
                b[:, j] = sh_w @ b[:, j]
        root = b[:, jid['tag_sling']] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Rigidly lock anchored grip hands to WPN_root so additive layers / recoil never slip
    anchor_sides = ()
    if clip.key in ('idle', 'aim_idle', 'ads_in', 'ads_out', 'fire', 'fire_ads',
                    'walk_loop', 'jog_loop', 'jog_out', 'sprint_in', 'sprint_loop', 'sprint_out',
                    'bipod_in', 'bipod_out'):
        anchor_sides = ('ri', 'le')
    elif clip.key in ('super_sprint_in', 'super_sprint_loop', 'super_sprint_out', 'inspect'):
        anchor_sides = ('ri',)
    elif clip.key == 'jam_fix':
        anchor_sides = ('le',)

    if anchor_sides:
        for side in anchor_sides:
            wi = jid['j_wrist_' + side]
            hand = b[:, wi]
            anchor = body @ inv(body[0]) @ hand[0]
            shift = anchor @ inv(hand)
            for j, n in enumerate(names):
                if (side in n.split('_') and n.startswith(('j_wrist', 'j_thumb', 'j_index', 'j_mid', 'j_meta', 'j_ring', 'j_pinky'))) \
                        or n.startswith('valvebiped.bip01_' + side[0] + '_finger'):
                    b[:, j] = shift @ b[:, j]

    T1 = len(TIME)
    dst = mat(np.broadcast_to(np.eye(3), (T1, len(bones), 3, 3)))
    grip_weights = []

    for side, sside in [('l', 'le'), ('r', 'ri')]:
        def src_m(k):
            return b[:, jid[desc[k + '_' + side]]]
        def idx(k):
            return bidx[k + '_' + side]

        w_src = src_m('hand')
        w_loc = inv(body) @ w_src
        err_p = norm(w_loc[:, :3, 3] - w_loc[0, :3, 3])
        err_r = Rotation.from_matrix(w_loc[:, :3, :3] @ w_loc[0, :3, :3].T).magnitude()
        raw_gw = 1.0 - smooth(0.6, 4.5, err_p + 3.8 * err_r)
        if T1 > 4:
            gw_smooth = raw_gw.copy()
            gw_smooth[1:] = gaussian_filter1d(raw_gw[1:], 1.2, mode='nearest')
            grip_w = gw_smooth
        else:
            grip_w = raw_gw
        grip_weights.append(grip_w.copy())

        # 1. Wrist target position & orientation (with smooth tight-grip seating)
        jh = idx('hand')
        R_hand = w_src[:, :3, :3] @ R_ALIGN[jh]
        off_gun = np.array(cal['left_hand_grip_off' if side == 'l' else 'right_hand_grip_off'], dtype='d')
        w_pos = w_src[:, :3, 3] + mv(body[:, :3, :3], off_gun) * grip_w[:, None]

        eul_deg = np.array(cal.get('left_hand_euler_deg' if side == 'l' else 'right_hand_euler_deg', [0.0, 0.0, 0.0]), dtype='d')
        if np.linalg.norm(eul_deg) > 1e-4:
            eul_rad = np.radians(eul_deg)[None, :] * grip_w[:, None]
            R_adj = Rotation.from_euler('xyz', eul_rad).as_matrix()
            R_hand = R_hand @ R_adj

        # 2. Clavicle, Shoulder & exact 2-Bone IK for zero-stretch elbow
        jc = idx('clavicle'); ju = idx('upperarm'); jl = idx('lowerarm')
        c_pos = src_m('clavicle')[:, :3, 3]
        u_pos = src_m('upperarm')[:, :3, 3]
        e_pole = src_m('lowerarm')[:, :3, 3]

        L_ua = L_V9[f'lowerarm_{side}']
        L_la = L_V9[f'hand_{side}']
        d_sw = norm(w_pos - u_pos)
        overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
        u_pos_eff = u_pos + unit(w_pos - u_pos) * overflow[:, None]

        e_pos, w_pos_eff = solve_2bone_ik(u_pos_eff, w_pos, e_pole, L_ua, L_la)

        R_c = src_m('clavicle')[:, :3, :3] @ R_ALIGN[jc]
        R_c = between(R_c[:, :, 1], u_pos_eff - c_pos) @ R_c
        R_u = src_m('upperarm')[:, :3, :3] @ R_ALIGN[ju]
        R_u = between(R_u[:, :, 1], e_pos - u_pos_eff) @ R_u
        R_l = src_m('lowerarm')[:, :3, :3] @ R_ALIGN[jl]
        R_l = between(R_l[:, :, 1], w_pos_eff - e_pos) @ R_l

        dst[:, jc, :3, 3] = c_pos; dst[:, jc, :3, :3] = R_c
        dst[:, ju, :3, 3] = u_pos_eff; dst[:, ju, :3, :3] = R_u
        dst[:, jl, :3, 3] = e_pos; dst[:, jl, :3, :3] = R_l
        dst[:, jh, :3, 3] = w_pos_eff; dst[:, jh, :3, :3] = R_hand

        # 3. Twist bones: smooth proportional forearm & upperarm twist
        for prefix, p_j, c_j, p_pos, c_pos_seg in [
            ('upperarm', ju, jl, u_pos_eff, e_pos),
            ('lowerarm', jl, jh, e_pos, w_pos_eff),
        ]:
            seg_dir = unit(c_pos_seg - p_pos)
            R_parent_al = dst[:, p_j, :3, :3]
            if prefix == 'lowerarm':
                R_h_to_l = R_hand @ (bind[jh, :3, :3].T @ bind[jl, :3, :3])
                R_end = between(R_h_to_l[:, :, 1], seg_dir) @ R_h_to_l
            else:
                R_src_tw = b[:, jid[f'j_shouldertwist_{sside}'], :3, :3] @ R_ALIGN[idx('upperarm_twist_01')]
                R_end = between(R_src_tw[:, :, 1], seg_dir) @ R_src_tw

            for t in ('01', '02'):
                tj = idx(f'{prefix}_twist_{t}')
                ratio = norm(bind[tj, :3, 3] - bind[p_j, :3, 3]) / norm(bind[c_j, :3, 3] - bind[p_j, :3, 3])
                dst[:, tj, :3, 3] = p_pos + ratio * (c_pos_seg - p_pos)
                R_base = R_parent_al @ (bind[p_j, :3, :3].T @ bind[tj, :3, :3])
                R_base = between(R_base[:, :, 1], seg_dir) @ R_base
                R_target = R_end @ (bind[p_j, :3, :3].T @ bind[tj, :3, :3])
                R_target = between(R_target[:, :, 1], seg_dir) @ R_target
                blend_f = ratio if prefix == 'lowerarm' else (1.0 - ratio) * 0.65
                dst[:, tj, :3, :3] = turn(R_base, R_target, blend_f)

        # 4. Metacarpals: open-bind rest frame + physiological palmar arch
        for key in ('index', 'middle', 'ring', 'pinky'):
            skey = 'mid' if key == 'middle' else key
            mj = idx(f'{key}_metacarpal')
            hand_m = dst[:, jh] @ V9_PAR_LOCAL[f'{key}_metacarpal_{side}']
            dst[:, mj, :3, 3] = hand_m[:, :3, 3]
            arch_max = {'index': 2.0, 'middle': 3.0, 'ring': 8.0, 'pinky': 14.0}[key]
            sm = b[:, jid[f'j_meta{skey}_{sside}_1']]
            s1 = b[:, jid[f'j_{skey}_{sside}_1']]
            s_dir = unit(s1[:, :3, 3] - sm[:, :3, 3])
            d_loc = mv(hand_m[:, :3, :3].swapaxes(-1, -2), s_dir)
            th_mc = np.clip(np.arctan2(-d_loc[:, 0], d_loc[:, 1]), np.radians(-3.0), np.radians(arch_max))
            R_dz = Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), th_mc], axis=-1)).as_matrix()
            dst[:, mj, :3, :3] = hand_m[:, :3, :3] @ R_dz

        # 5A. FOUR FINGERS: open-bind anatomical flexion plane, MCP guard, strict 1-DOF planar PIP/DIP hinges
        for digit, key in [(1, 'index'), (2, 'middle'), (3, 'ring'), (4, 'pinky')]:
            skey = 'mid' if key == 'middle' else key
            s1 = b[:, jid[f'j_{skey}_{sside}_1']]
            s2 = b[:, jid[f'j_{skey}_{sside}_2']]
            s3 = b[:, jid[f'j_{skey}_{sside}_3']]
            tip_name = f'j_{skey}_{sside}_4'
            dir1 = unit(s2[:, :3, 3] - s1[:, :3, 3])
            dir2 = unit(s3[:, :3, 3] - s2[:, :3, 3])
            if tip_name in jid:
                dir3 = unit(b[:, jid[tip_name], :3, 3] - s3[:, :3, 3])
            else:
                dir3 = unit(s3[:, :3, 0])

            vb0 = b[:, jid[f'valvebiped.bip01_{side}_finger{digit}']]
            vb1 = b[:, jid[f'valvebiped.bip01_{side}_finger{digit}1']]
            vb2 = b[:, jid[f'valvebiped.bip01_{side}_finger{digit}2']]
            v_w = 0.12 if (side == 'r' and key == 'index') else 0.20
            dir1 = unit((1.0 - v_w) * dir1 + v_w * unit(vb1[:, :3, 3] - vb0[:, :3, 3]))
            dir2 = unit((1.0 - v_w) * dir2 + v_w * unit(vb2[:, :3, 3] - vb1[:, :3, 3]))

            j1 = idx(f'{key}_01')
            jm = idx(f'{key}_metacarpal')
            par_m = dst[:, jm] @ V9_PAR_LOCAL[f'{key}_01_{side}']
            p1 = par_m[:, :3, 3]
            R_par_rot = V9_PAR_ROT[f'{key}_01_{side}']
            th_rest1 = float(np.arctan2(-R_par_rot[0, 1], R_par_rot[1, 1]))
            R_zero1 = dst[:, jm, :3, :3] @ Rotation.from_rotvec(np.array([0.0, 0.0, -th_rest1])).as_matrix() @ R_par_rot

            d1_loc = mv(R_zero1.swapaxes(-1, -2), dir1)
            flex1 = np.arctan2(-d1_loc[:, 0], d1_loc[:, 1])
            splay1 = np.arctan2(d1_loc[:, 2], np.hypot(d1_loc[:, 0], d1_loc[:, 1]))
            pip_est = np.arccos(np.clip(np.sum(dir1 * dir2, axis=-1), -1.0, 1.0))
            min_mcp = np.radians(-4.0) + np.radians(22.0) * smooth(np.radians(15.0), np.radians(46.0), pip_est)
            if side == 'r' and key == 'index':
                min_mcp = np.radians(-4.0) + np.radians(14.0) * smooth(np.radians(22.0), np.radians(54.0), pip_est)
            flex1 = np.clip(flex1, min_mcp, np.radians(92.0))
            splay_lim = np.radians({'index': 11.0, 'middle': 6.0, 'ring': 7.0, 'pinky': 12.0}[key])
            splay1 = np.clip(splay1, -splay_lim, splay_lim)
            R1 = R_zero1 @ Rotation.from_euler('zxy', np.stack([flex1, splay1, np.zeros(T1)], axis=-1)).as_matrix()
            dst[:, j1, :3, 3] = p1
            dst[:, j1, :3, :3] = R1

            j2 = idx(f'{key}_02')
            p2 = p1 + R1[:, :, 1] * L_V9[f'{key}_02_{side}']
            d2_loc = mv(R1.swapaxes(-1, -2), dir2)
            flex2 = np.clip(np.arctan2(-d2_loc[:, 0], d2_loc[:, 1]), np.radians(6.0), np.radians(102.0))
            R2 = R1 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), flex2], axis=-1)).as_matrix()
            dst[:, j2, :3, 3] = p2
            dst[:, j2, :3, :3] = R2

            j3 = idx(f'{key}_03')
            p3 = p2 + R2[:, :, 1] * L_V9[f'{key}_03_{side}']
            d3_loc = mv(R2.swapaxes(-1, -2), dir3)
            flex3 = np.clip(np.arctan2(-d3_loc[:, 0], d3_loc[:, 1]), np.radians(5.0), np.radians(72.0))
            flex3 = np.minimum(flex3, np.maximum(np.radians(22.0), 0.88 * flex2 + np.radians(14.0)))
            R3 = R2 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), flex3], axis=-1)).as_matrix()
            dst[:, j3, :3, 3] = p3
            dst[:, j3, :3, :3] = R3

        # 5B. THUMB: Thumb_R12 zero-spin discipline on open-bind plane
        ts1 = b[:, jid[f'j_thumb_{sside}_1']]
        ts2 = b[:, jid[f'j_thumb_{sside}_2']]
        ts3 = b[:, jid[f'j_thumb_{sside}_3']]
        tvb0 = b[:, jid[f'valvebiped.bip01_{side}_finger0']]
        tvb1 = b[:, jid[f'valvebiped.bip01_{side}_finger01']]
        tvb2 = b[:, jid[f'valvebiped.bip01_{side}_finger02']]
        tdir1 = unit(0.75 * unit(ts2[:, :3, 3] - ts1[:, :3, 3]) + 0.25 * unit(tvb1[:, :3, 3] - tvb0[:, :3, 3]))
        tdir2 = unit(0.75 * unit(ts3[:, :3, 3] - ts2[:, :3, 3]) + 0.25 * unit(tvb2[:, :3, 3] - tvb1[:, :3, 3]))
        tdir3 = unit(0.55 * unit(ts3[:, :3, 0]) + 0.45 * unit(tvb2[:, :3, 0]))

        jt1 = idx('thumb_01'); jt2 = idx('thumb_02'); jt3 = idx('thumb_03')
        par_t1 = dst[:, jh] @ V9_PAR_LOCAL[f'thumb_01_{side}']
        pt1 = par_t1[:, :3, 3]
        R_t1_base = par_t1[:, :3, :3]
        R_rel1 = R_t1_base.swapaxes(-1, -2) @ pivot(R_t1_base, tdir1)
        e1 = Rotation.from_matrix(R_rel1.reshape(-1, 3, 3)).as_euler('yxz').reshape(T1, 3)
        e1[:, 0] = np.clip(e1[:, 0], np.radians(-10.0), np.radians(10.0))
        e1[:, 1] = np.clip(e1[:, 1], np.radians(-18.0), np.radians(20.0))
        e1[:, 2] = np.clip(e1[:, 2], np.radians(-8.0), np.radians(38.0))
        Rt1 = R_t1_base @ Rotation.from_euler('yxz', e1).as_matrix()
        dst[:, jt1, :3, 3] = pt1
        dst[:, jt1, :3, :3] = Rt1

        pt2 = pt1 + Rt1[:, :, 1] * L_V9[f'thumb_02_{side}']
        R_t2_par = V9_PAR_ROT[f'thumb_02_{side}']
        th_t2_rest = float(np.arctan2(-R_t2_par[0, 1], R_t2_par[1, 1]))
        R_t2_zero = Rt1 @ Rotation.from_rotvec(np.array([0.0, 0.0, -th_t2_rest])).as_matrix() @ R_t2_par
        td2_loc = mv(R_t2_zero.swapaxes(-1, -2), tdir2)
        tflex2 = np.clip(np.arctan2(-td2_loc[:, 0], td2_loc[:, 1]), np.radians(8.0), np.radians(48.0))
        tsplay2 = np.clip(np.arctan2(td2_loc[:, 2], np.hypot(td2_loc[:, 0], td2_loc[:, 1])), np.radians(-6.0), np.radians(6.0))
        Rt2 = R_t2_zero @ Rotation.from_euler('zxy', np.stack([tflex2, tsplay2, np.zeros(T1)], axis=-1)).as_matrix()
        dst[:, jt2, :3, 3] = pt2
        dst[:, jt2, :3, :3] = Rt2

        pt3 = pt2 + Rt2[:, :, 1] * L_V9[f'thumb_03_{side}']
        td3_loc = mv(Rt2.swapaxes(-1, -2), tdir3)
        tflex3 = np.clip(np.arctan2(-td3_loc[:, 0], td3_loc[:, 1]), np.radians(4.0), np.radians(48.0))
        Rt3 = Rt2 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), tflex3], axis=-1)).as_matrix()
        dst[:, jt3, :3, 3] = pt3
        dst[:, jt3, :3, :3] = Rt3

        # 6. Smooth tight-grip finger flexion
        flex_cfg = cal['left_grip_flex' if side == 'l' else 'right_grip_flex']
        for dig_name, deg_tup in flex_cfg.items():
            apply_finger_flex(dst, side, dig_name, deg_tup, grip_w)

    # -----------------------------------------------------------------------
    # PKM 54 Articulated Mechanisms mapped onto FPSGAME PKM target pivots
    # -----------------------------------------------------------------------
    inv_root = inv(root)
    inv_root0 = inv(root[0])

    def gun_delta(src_bone):
        rel0 = inv_root0 @ b[0, jid[src_bone]]
        rel_t = inv_root @ b[:, jid[src_bone]]
        dp = rel_t[:, :3, 3] - rel0[:3, 3]
        dr = rel_t[:, :3, :3] @ rel0[:3, :3].T
        return dp, dr

    def hinge_part(piv_key, dr_mat, dp_extra=None):
        piv = PKM_PIVOTS[piv_key] * mscale
        off = piv - mv(dr_mat, piv)
        if dp_extra is not None:
            off = off + dp_extra
        return body @ mat(dr_mat, off)

    # 1. Top Cover (j_upperreceiver -> PKM_Cover)
    _, dr_cov = gun_delta('j_upperreceiver')
    c_scale = float(cal.get('cover_rot_scale', 1.0))
    if abs(c_scale - 1.0) > 1e-4:
        dr_cov = Rotation.from_rotvec(Rotation.from_matrix(dr_cov).as_rotvec() * c_scale).as_matrix()
    cover_m = hinge_part('PKM_Cover', dr_cov)

    # 2. Feed Tray (j_tray -> PKM_Tray)
    _, dr_tray = gun_delta('j_tray')
    tray_m = hinge_part('PKM_Tray', dr_tray)

    # 3. Rear Top-Cover Latch (depresses cleanly right as cover begins opening)
    cov_ang = Rotation.from_matrix(dr_cov).magnitude()
    latch_press = smooth(0.01, 0.14, cov_ang) * (1.0 - smooth(0.35, 0.70, cov_ang))
    latch_dp = np.zeros((T1, 3), dtype='d')
    latch_dp[:, 1] = 0.75 * latch_press  # slides forward to release cover
    latch_m = body @ mat(p=latch_dp)

    # 4. Charging Handle & Internal Bolt Carrier (j_boltpull -> PKM_Charge + PKM_InnerCarrier)
    dp_bolt, _ = gun_delta('j_boltpull')
    bolt_y = np.clip(dp_bolt[:, 1] * float(cal.get('bolt_travel_scale', 0.88)), -13.8, 0.3)
    # During fire / fire_ads, add crisp open-bolt reciprocation cycle visible through receiver
    if clip.key in ('fire', 'fire_ads'):
        rec = np.exp(-np.maximum(0.0, TIME - 0.012) * 32.0) * smooth(0.0, 0.018, TIME)
        bolt_y = np.minimum(bolt_y, -9.5 * rec)
    charge_dp = np.zeros((T1, 3), dtype='d'); charge_dp[:, 1] = bolt_y
    charge_m = body @ mat(p=charge_dp)
    carrier_dp = np.zeros((T1, 3), dtype='d'); carrier_dp[:, 1] = bolt_y * 0.94
    carrier_m = body @ mat(p=carrier_dp)

    # 5. Trigger (j_trigger + crisp pull pulse on fire)
    _, dr_tr = gun_delta('j_trigger')
    if clip.key in ('fire', 'fire_ads'):
        tr_pull = smooth(0.0, 0.015, TIME) * (1.0 - smooth(0.045, 0.11, TIME))
        zeros = np.zeros(T1, dtype='d')
        dr_tr = Rotation.from_rotvec(np.stack([np.radians(-18.0 * tr_pull), zeros, zeros], axis=-1)).as_matrix() @ dr_tr
    trigger_m = hinge_part('PKM_Trigger', dr_tr)

    # 5B. Barrel Carry Handle (j_carryinghandleclasp -> PKM_CarryHandle hinged cleanly around +Y barrel axis)
    # MW19 clasp flips +73.09 deg upright; FPSGAME resting handle sits 50.0 deg left of TDC -> exact +50.0 deg upright!
    _, dr_ch = gun_delta('j_carryinghandleclasp')
    ch_rv_y = Rotation.from_matrix(dr_ch).as_rotvec()[:, 1]
    ch_ang_y = np.clip(ch_rv_y * (50.0 / 73.09), np.radians(-12.0), np.radians(51.0))
    zeros_ch = np.zeros(T1, dtype='d')
    dr_ch_y = Rotation.from_rotvec(np.stack([zeros_ch, ch_ang_y, zeros_ch], axis=-1)).as_matrix()
    carry_handle_m = hinge_part('PKM_CarryHandle', dr_ch_y)

    # 6. Ammo Box (PKM_Box / New_PKM_Box) & Box Lid (PKM_BoxLid / New_PKM_BoxLid)
    dp_box, dr_box = gun_delta('j_mag1_rattler')
    box_m = hinge_part('PKM_Box', dr_box, dp_extra=dp_box)

    # BoxLid relative hinge delta from j_ammoboxflap w.r.t. j_mag1_rattler
    m1_t = b[:, jid['j_mag1_rattler']]
    m1_0 = b[0, jid['j_mag1_rattler']]
    flap_rel0 = inv(m1_0) @ b[0, jid['j_ammoboxflap']]
    flap_relt = inv(m1_t) @ b[:, jid['j_ammoboxflap']]
    # Convert delta rotation into gun-local space of seated box
    R_m1_to_g = inv_root0[:3, :3] @ m1_0[:3, :3]
    dr_flap_local = flap_relt[:, :3, :3] @ flap_rel0[:3, :3].T
    dr_flap_gun = R_m1_to_g @ dr_flap_local @ R_m1_to_g.T
    piv_lid = PKM_PIVOTS['PKM_BoxLid'] * mscale
    lid_m = box_m @ mat(dr_flap_gun, piv_lid - mv(dr_flap_gun, piv_lid))

    # 7. Outgoing Spent Belt Link (tracks j_b_10 subtle vibration/recoil)
    dp_el, dr_el = gun_delta('j_b_10')
    el_dp = np.clip(dp_el * 0.35, -3.5, 3.5)
    rv_el = Rotation.from_matrix(dr_el).as_rotvec() * 0.40
    dr_el_s = Rotation.from_rotvec(rv_el).as_matrix()
    empty_link_m = hinge_part('PKM_EmptyLink', dr_el_s, dp_extra=el_dp)

    # 8. Articulated 21-station Ammo Belt (PKM_Belt_00..20 & New_PKM_Belt_00..20)
    # Compute relative-to-box delta for MW19 j_b_01..j_b_08 (01=box mouth .. 08=feed tray center)
    inv_m1_t = inv(m1_t)
    inv_m1_0 = inv(m1_0)
    mw_belt_dp = np.zeros((8, T1, 3), dtype='d')
    mw_belt_rv = np.zeros((8, T1, 3), dtype='d')
    for k in range(8):
        bn = f'j_b_{k + 1:02d}'
        rb0 = inv_m1_0 @ b[0, jid[bn]]
        rbt = inv_m1_t @ b[:, jid[bn]]
        dp_loc = rbt[:, :3, 3] - rb0[:3, 3]
        dr_loc = rbt[:, :3, :3] @ rb0[:3, :3].T
        mw_belt_dp[k] = mv(R_m1_to_g, dp_loc)
        mw_belt_rv[k] = mv(R_m1_to_g, Rotation.from_matrix(dr_loc).as_rotvec())

    belt_mats = []
    for i in range(21):
        piv_i = PKM_PIVOTS[f'PKM_Belt_{i:02d}'] * mscale
        if i <= 11:
            # Map station i=0 (feed tray) -> MW19 j_b_08 (idx 7), station i=10 (box mouth) -> j_b_01 (idx 0)
            s_idx = np.clip(7.0 - 0.70 * i, 0.0, 7.0)
            i0 = int(np.floor(s_idx))
            i1 = min(7, i0 + 1)
            frac = s_idx - i0
            fade = 1.0 - smooth(8.0, 11.5, float(i))
            dp_i = (mw_belt_dp[i0] * (1.0 - frac) + mw_belt_dp[i1] * frac) * fade
            rv_i = (mw_belt_rv[i0] * (1.0 - frac) + mw_belt_rv[i1] * frac) * fade
            dr_i = Rotation.from_rotvec(rv_i).as_matrix()
            # Keep rounds on/above the box mouth cleanly articulated around their own station pivot
            bm_i = box_m @ mat(dr_i, piv_i + dp_i - mv(dr_i, piv_i))
        else:
            # Stations 12..20 coiled inside the olive ammo box ride rigidly with PKM_Box
            bm_i = box_m
        belt_mats.append(bm_i)

    # NewBox / NewBoxLid / NewBelt share the same physical box/belt trajectory (visibility gates Old vs New at t_swap!)
    actors = [
        body, cover_m, tray_m, latch_m, charge_m, carrier_m, trigger_m, carry_handle_m,
        box_m, lid_m, empty_link_m,
        box_m, lid_m,
    ] + belt_mats + belt_mats + [cam]

    return dst[1:], np.stack(actors, 1)[1:], desc, np.stack(grip_weights, 1)[1:]

# Calibrate distal finger pad volumes once in rest space (NightjarN9 + Thumb_R12 proportion standard)
for _j, _key in enumerate(bones):
    if '_03_' in _key:
        _c = bind[_j, :3, 3]
        _axis = bind[_j, :3, 1]
        _long = (ref - _c) @ _axis
        _fac = 0.38 if _key.startswith('thumb') else 0.34 if _key.startswith('index') else 0.32 if _key.startswith(('middle', 'ring')) else 0.25
        ref -= np.maximum(0.0, _long - 0.40)[:, None] * _axis * (wts[:, _j, None] ** 0.8) * _fac

def deform(dst, index_weight=None, index_zone=None, index_delta=None):
    y = np.empty((len(dst), len(ref), 3), 'f')
    skin = dst @ inv(bind)
    use_morph = (index_weight is not None and index_zone is not None and index_delta is not None)
    for f, a in enumerate(skin):
        mix = (wts @ a[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)
        if use_morph and index_weight[f] > 1e-6:
            pts_rest = ref.copy()
            pts_rest[index_zone] += index_delta * float(index_weight[f])
            y[f] = mv(mix[:, :, :3], pts_rest) + mix[:, :, 3]
        else:
            y[f] = mv(mix[:, :, :3], ref) + mix[:, :, 3]
    return y
