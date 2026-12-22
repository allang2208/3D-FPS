"""R6 Direct Skeletal Retargeting + V9 Bare-Arm Solver for FPSGAME M870 Tactical (SK_M870_V7)
sourced from ARC9 MW2019 Model 680 (`c_shot_model680.mdl` v49, Workshop 3258297368).
Features:
- True UE5 V9 open-hand rest (`bind.npz` + `v9_bind_origins`) + zero-twist fixed-bone-length 10-digit solver
- Continuous-memory 2-bone IK elbow pole solver (eliminates single-frame elbow flips on inspect/reload/melee)
- `tag_attachments` canonical weapon root (fixes sprint_in/sprint/sprint_out zero-drift)
- Live moving pump-forend left-hand lock across fire, fire_ads, pump_cycle, draw_first, reload_end_empty
- Authentic MW2019 calm standing breathing (`idle` 25.67s, `aim_idle` 3.00s) + exact 3-point coaxial iron-sight ADS
- Live crimson 12G shell insertion through hinged `M870_LoadGate` + parabolic spent 12G shell ejection on pump rack
- Seamless modular single-shell tube reload clips AND composite full-reload showcase clips (tactical & empty, std & fast)."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
NATIVE = WORK / 'native'

DE50X_ART = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleArt20261216')
V9_BASE = DE50X_ART / 'V9_Retarget_Base_A'
BIND_NPZ = PRJ / 'Work/DE50XViewStudy_R4_20261216/bind.npz'
V9_NPZ = PRJ / 'Work/DE50XReview_R51_20261217/V9.npz'
MW19_IDLE_REF_DIR = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKM_MW19_20261218\R1\Animation\Poses')

S = 2.54

src = json.loads((WORK / 'source.json').read_text(encoding='utf8'))
parts_meta = json.loads((WORK / 'parts_meta.json').read_text(encoding='utf8'))
names = src['names']
parents = src['parents']
idsrc = {n: i for i, n in enumerate(names)}
anims = src['anims']
seqs = src['sequences']

tmeta = json.loads((V9_BASE / 'Target.json').read_text(encoding='utf8'))
_surf = np.load(V9_BASE / 'Recipe/surface.npz')
wts = _surf['weights'].astype('d')
bones = tmeta['bones']
bidx = {n: i for i, n in enumerate(bones)}
bind_parents = [bidx[p] if p in bidx else -1 for p in tmeta['parents']]

# True UE5 V9 open-hand rest mesh & anatomical skeleton
_V9_OPEN = np.load(BIND_NPZ, allow_pickle=True)
ref = (_V9_OPEN['positions'].astype('d') @ np.diag([1.0, -1.0, 1.0])).copy()
_bind_closed = np.array([tmeta['controls'][n]['rest'] for n in bones], dtype='d')
_dr_open = np.array(tmeta['rigid_corrections'], dtype='d')
bind = np.tile(np.eye(4, dtype='d'), (len(bones), 1, 1))
bind[:, :3, 3] = np.array(tmeta['v9_bind_origins'], dtype='d')
bind[:, :3, :3] = _dr_open.swapaxes(-1, -2) @ _bind_closed[:, :3, :3]

# ---------------------------------------------------------------------------
# Linear Algebra & Kinematics Utilities
# ---------------------------------------------------------------------------
def norm(v):
    return np.linalg.norm(v, axis=-1)

def unit(v):
    n = np.maximum(norm(v)[..., None], 1e-10)
    return v / n

def mv(R, v):
    return np.einsum('...ij,...j->...i', R, v)

def inv(M):
    return np.linalg.inv(M)

def mat(R=None, p=None):
    if R is None:
        R = np.eye(3, dtype='d')
    if p is None:
        p = np.zeros(3, dtype='d')
    b = np.broadcast_shapes(np.shape(R)[:-2], np.shape(p)[:-1])
    M = np.broadcast_to(np.eye(4, dtype='d'), b + (4, 4)).copy()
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

# Source (+X fwd, +Y left, +Z up) <-> Blender/Gun (+X right, +Y fwd, +Z up)
C = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]], dtype='d')
CAM = np.array([[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]], dtype='d')

def basis(x):
    y = x.copy()
    y[..., :3, :3] = C @ x[..., :3, :3]
    y[..., :3, 3] = mv(C, x[..., :3, 3]) * S
    return y

def camframe(cam_src):
    m = inv(cam_src)
    angles = Rotation.from_matrix(m[:, :3, :3]).as_euler('xyz')
    r = Rotation.from_euler('XZY', angles[:, [0, 2, 1]] * [1, -1, -1]).as_matrix()
    return mat(C @ r @ C.T @ CAM, mv(C, -mv(r, m[:, :3, 3])) * S)

# ---------------------------------------------------------------------------
# MDL Sequence Loader, Additive Blending, and Composite Splicing (native inches)
# ---------------------------------------------------------------------------
_ANIM_CACHE = {}
def local_anim(ai):
    if ai not in _ANIM_CACHE:
        d = np.load(NATIVE / f'anim_{ai:02d}.npz')
        p = d['p'].astype('d')
        q = d['q'].astype('d')
        T, B = p.shape[:2]
        R = Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(T, B, 3, 3)
        _ANIM_CACHE[ai] = (p, R)
    p, R = _ANIM_CACHE[ai]
    return p.copy(), R.copy()

def seq_anim_idx(sname, slot=0):
    aids = seqs[sname]['anim_indices']
    return aids[min(slot, len(aids) - 1)]

def seq_weights(sname):
    return np.load(NATIVE / f'weights_{seqs[sname]["index"]:02d}.npy').astype('d')

def apply_layer(p_base, r_base, add_ai, w, frac=1.0):
    pa, ra = local_anim(add_ai)
    T, B = pa.shape[:2]
    pb = np.broadcast_to(p_base[0:1], (T, B, 3)).copy()
    rb = np.broadcast_to(r_base[0:1], (T, B, 3, 3)).copy()
    ww = w * float(frac)
    pb = pb + pa * ww[None, :, None]
    rv = Rotation.from_matrix(ra.reshape(-1, 3, 3)).as_rotvec().reshape(T, B, 3) * ww[None, :, None]
    rd = Rotation.from_rotvec(rv.reshape(-1, 3)).as_matrix().reshape(T, B, 3, 3)
    return pb, rb @ rd

def fk_local(p, q):
    """FK from local (T, B, 3) Source-inch positions & (T, B, 4) xyzw quaternions -> Source world (T, B, 4, 4)."""
    T, B = p.shape[:2]
    R = Rotation.from_quat(q.reshape(-1, 4)).as_matrix().reshape(T, B, 3, 3)
    W = np.broadcast_to(np.eye(4, dtype='d'), (T, B, 4, 4)).copy()
    for j, par in enumerate(parents):
        M = mat(R[:, j], p[:, j])
        W[:, j] = M if par < 0 else (W[:, par] @ M)
    return W

class Clip:
    def __init__(self, p, q, fps):
        self.p = p.astype('d')
        self.q = q.astype('d')
        self.fps = float(fps)
        self.frames = len(p)
        self.duration = (self.frames - 1) / self.fps if self.frames > 1 else 0.0
        self.key = ''
        self.label = ''
        self.num = -1
        self.layers = []

    def sample(self, times):
        t = np.clip(np.asarray(times, dtype='d'), 0.0, self.duration)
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

# Base idle pose (1 frame)
_p0, _r0 = local_anim(seq_anim_idx('idle', 0))
basepose = fk_local(_p0[0:1], quat(_r0[0:1]))

# Preload authentic MW19 standing breathing reference deltas (AKM R1)
_IDLE_REF_CACHE = {}
def _sample_mw19_idle_delta(clip_key, times, scale=0.85):
    ref_name = 'aim_idle' if clip_key == 'aim_idle' else 'idle'
    if ref_name not in _IDLE_REF_CACHE:
        npz = np.load(MW19_IDLE_REF_DIR / f'{ref_name}.npz')
        a0 = npz['actors'][:, 0].astype('d')
        t_ref = npz['t'].astype('d')
        p0 = a0[0, :3, 3]; R0 = a0[0, :3, :3]
        dp = a0[:, :3, 3] - p0[None, :]
        rv = Rotation.from_matrix(a0[:, :3, :3] @ R0.T).as_rotvec()
        _IDLE_REF_CACHE[ref_name] = (t_ref, dp, rv)
    t_ref, dp_ref, rv_ref = _IDLE_REF_CACHE[ref_name]
    dur = float(t_ref[-1])
    t_mod = np.mod(np.asarray(times, dtype='d'), dur)
    dp = np.stack([np.interp(t_mod, t_ref, dp_ref[:, c]) for c in range(3)], axis=-1) * scale
    rv = np.stack([np.interp(t_mod, t_ref, rv_ref[:, c]) for c in range(3)], axis=-1) * scale
    dp[0] = 0.0; rv[0] = 0.0
    return dp, rv

def _splice_local(parts_pr, blend_frames=2):
    """Concatenate a list of (p, R) 30fps local tracks with smooth C2 micro-blend at each seam."""
    out_p = parts_pr[0][0].copy()
    out_r = parts_pr[0][1].copy()
    for pa, ra in parts_pr[1:]:
        # Smooth the seam delta across blend_frames into the incoming segment so joint seam is 0.000 cm
        pa = pa.copy(); ra = ra.copy()
        dp0 = out_p[-1] - pa[0]
        dR0 = out_r[-1] @ ra[0].swapaxes(-1, -2)
        rv0 = Rotation.from_matrix(dR0.reshape(-1, 3, 3)).as_rotvec().reshape(pa.shape[1], 3)
        K = min(blend_frames + 1, len(pa))
        for k in range(K):
            w = 1.0 - quintic(k / float(max(K - 1, 1)))
            pa[k] = pa[k] + dp0 * w
            Rk = Rotation.from_rotvec(rv0 * w).as_matrix()
            ra[k] = Rk @ ra[k]
        out_p = np.concatenate([out_p, pa[1:]], axis=0)
        out_r = np.concatenate([out_r, ra[1:]], axis=0)
    return out_p, out_r

# Exact bone lookup: UE5 V9 -> Source MW19 Model 680
def lookup(v9_name):
    side = 'le' if v9_name.endswith('_l') else 'ri'
    base = v9_name[:-2]
    wt = f'j_wristfronttwist1_{side}' if f'j_wristfronttwist1_{side}' in idsrc else f'j_wristtwist_{side}'
    direct = {
        'clavicle': f'j_clavicle_{side}',
        'upperarm': f'j_shoulder_{side}',
        'lowerarm': f'j_elbow_{side}',
        'hand': f'j_wrist_{side}',
        'upperarm_twist_01': f'j_shouldertwist_{side}',
        'upperarm_twist_02': f'j_shouldertwist_{side}',
        'lowerarm_twist_01': wt,
        'lowerarm_twist_02': wt,
    }
    if base in direct:
        return direct[base]
    for dig, sdig in [('thumb', 'thumb'), ('index', 'index'), ('middle', 'mid'), ('ring', 'ring'), ('pinky', 'pinky')]:
        if base == f'{dig}_metacarpal':
            return f'j_meta{sdig}_{side}_1'
        for k in (1, 2, 3):
            if base == f'{dig}_0{k}':
                return f'j_{sdig}_{side}_{k}'
    raise KeyError(v9_name)

# ---------------------------------------------------------------------------
# Clip Factory (34 Clips covering all M870 Tactical states + seamless reload demos)
# ---------------------------------------------------------------------------
# Shoot1 -> Pump exact splice frame (verified 0.069 cm hip seam at f=14, 0.467s!)
FIRE_SPLICE_FRAME = 14

def make_clip(key):
    p0, r0 = local_anim(seq_anim_idx('idle', 0))
    links = []
    speed = 30.0
    num = -1
    label = key

    if key == 'idle':
        # 25.667s calm MW19 breathing loop (base pose + authentic AKM R1 breathing delta in get_clip)
        n = 771  # 25.667s @ 30fps
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'idle_mw19_breath'; num = seq_anim_idx('idle', 0)
    elif key == 'aim_idle':
        n = 91  # 3.000s @ 30fps
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'aim_idle_mw19'; num = seq_anim_idx('idle', 0)
    elif key == 'ads_in':
        n = 10  # 0.300s @ 30fps
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'ads_in'; num = seq_anim_idx('idle', 0)
    elif key == 'ads_out':
        n = 9  # 0.267s @ 30fps
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'ads_out'; num = seq_anim_idx('idle', 0)
    elif key == 'fire':
        # Authentic MW19 Hip Fire + Pump Cycle (shoot1[0..14] + pump[0..19] = 34f, 1.100s)
        p_s, r_s = local_anim(seq_anim_idx('shoot1', 0))
        p_p, r_p = local_anim(seq_anim_idx('pump', 0))
        p, r = _splice_local([(p_s[:FIRE_SPLICE_FRAME + 1], r_s[:FIRE_SPLICE_FRAME + 1]), (p_p, r_p)], blend_frames=2)
        # Ensure exact 0.000 cm start/end seam with idle[0]
        p[0] = p0[0]; r[0] = r0[0]; p[-1] = p0[0]; r[-1] = r0[0]
        label = 'shoot1+pump'; num = seq_anim_idx('shoot1', 0); links = [seq_anim_idx('pump', 0)]
    elif key == 'fire_ads':
        # Authentic MW19 ADS Fire + Pump Cycle (shoot1_ads[0..14] + pump_ads[0..21] = 36f, 1.167s)
        p_s, r_s = local_anim(seq_anim_idx('shoot1', 1))
        p_p, r_p = local_anim(seq_anim_idx('pump', 1))
        p, r = _splice_local([(p_s[:FIRE_SPLICE_FRAME + 1], r_s[:FIRE_SPLICE_FRAME + 1]), (p_p, r_p)], blend_frames=3)
        p[0] = p0[0]; r[0] = r0[0]; p[-1] = p0[0]; r[-1] = r0[0]
        label = 'shoot1_ads+pump_ads'; num = seq_anim_idx('shoot1', 1); links = [seq_anim_idx('pump', 1)]
    elif key == 'fire_last':
        # Last-shell dry fire without pump cycle (shoot1[0..27], 0.900s)
        num = seq_anim_idx('shoot1', 0)
        p, r = local_anim(num)
        p[0] = p0[0]; r[0] = r0[0]; p[-1] = p0[0]; r[-1] = r0[0]
        label = 'shoot1'
    elif key == 'pump_cycle':
        # Standalone pump cycle (for interrupted pump resumption)
        num = seq_anim_idx('pump', 0)
        p_p, r_p = local_anim(num)
        # Smooth 3-frame entry from idle[0] into pump[0] so standalone cycle starts cleanly from ready stance
        p_in = np.stack([p0[0], p0[0] * 0.5 + p_p[0] * 0.5, p_p[0]], axis=0)
        r_in = np.stack([r0[0], turn(r0[0], r_p[0], 0.5), r_p[0]], axis=0)
        p, r = _splice_local([(p_in, r_in), (p_p, r_p)], blend_frames=1)
        p[-1] = p0[0]; r[-1] = r0[0]
        label = 'pump'
    elif key == 'walk_loop':
        ai = seq_anim_idx('blend_walk', 1)
        w = seq_weights('blend_walk')
        p, r = apply_layer(p0, r0, ai, w, frac=1.0)
        p[-1] = p[0]; r[-1] = r[0]
        label = 'a_walk'; num = ai
    elif key == 'jog_loop':
        ai = seq_anim_idx('blend_move', 1)
        w = seq_weights('blend_move')
        p, r = apply_layer(p0, r0, ai, w, frac=1.0)
        p[-1] = p[0]; r[-1] = r[0]
        label = 'a_move'; num = ai
    elif key == 'jog_out':
        ai = seq_anim_idx('a_jog_to_walk', 0)
        w = seq_weights('a_jog_to_walk')
        p, r = apply_layer(p0, r0, ai, w, frac=1.0)
        p[-1] = p0[0]; r[-1] = r0[0]
        label = 'a_jog_to_walk'; num = ai
    elif key in ('sprint_in', 'sprint_loop', 'sprint_out'):
        smap = {'sprint_in': 'sprint_in', 'sprint_loop': 'sprint', 'sprint_out': 'sprint_out'}
        label = smap[key]; num = seq_anim_idx(label, 0)
        p, r = local_anim(num); speed = anims[num]['fps']
        # Close tiny 0.017 cm endpoints cleanly
        if key == 'sprint_in':
            p[0] = p0[0]; r[0] = r0[0]
        elif key == 'sprint_loop':
            p[-1] = p[0]; r[-1] = r[0]
        elif key == 'sprint_out':
            p[-1] = p0[0]; r[-1] = r0[0]
    elif key == 'super_sprint_loop':
        p_ss, r_ss = local_anim(seq_anim_idx('super_sprint', 0))
        ai = seq_anim_idx('super_sprint_loop', 0)
        w = seq_weights('super_sprint_loop')
        p, r = apply_layer(p_ss, r_ss, ai, w, frac=1.0)
        p[-1] = p[0]; r[-1] = r[0]
        label = 'super_sprint_loop'; num = ai
    elif key == 'super_sprint_in':
        p_si, r_si = local_anim(seq_anim_idx('super_sprint_in', 0))
        ai = seq_anim_idx('a_walk_to_super_sprint', 0)
        w = seq_weights('a_walk_to_super_sprint')
        p, r = apply_layer(p_si, r_si, ai, w, frac=1.0)
        # Close 0.43 cm delta between super_sprint_in[-1] and super_sprint_loop[0] smoothly across clip!
        p_ss, r_ss = local_anim(seq_anim_idx('super_sprint', 0))
        p_lp, r_lp = apply_layer(p_ss, r_ss, seq_anim_idx('super_sprint_loop', 0), seq_weights('super_sprint_loop'), frac=1.0)
        dp_e = p_lp[0] - p[-1]
        dR_e = r_lp[0] @ r[-1].swapaxes(-1, -2)
        rv_e = Rotation.from_matrix(dR_e.reshape(-1, 3, 3)).as_rotvec().reshape(len(names), 3)
        T_k = len(p)
        u_w = quintic(np.linspace(0.0, 1.0, T_k))
        p = p + dp_e[None] * u_w[:, None, None]
        for fi in range(T_k):
            r[fi] = Rotation.from_rotvec(rv_e * u_w[fi]).as_matrix() @ r[fi]
        p[0] = p0[0]; r[0] = r0[0]
        label = 'super_sprint_in'; num = ai
    elif key == 'super_sprint_out':
        p_so, r_so = local_anim(seq_anim_idx('super_sprint_out', 0))
        ai = seq_anim_idx('a_super_sprint_to_walk', 0)
        w = seq_weights('a_super_sprint_to_walk')
        p, r = apply_layer(p_so, r_so, ai, w, frac=1.0)
        p_ss, r_ss = local_anim(seq_anim_idx('super_sprint', 0))
        p_lp, r_lp = apply_layer(p_ss, r_ss, seq_anim_idx('super_sprint_loop', 0), seq_weights('super_sprint_loop'), frac=1.0)
        dp_s = p_lp[0] - p[0]
        dR_s = r_lp[0] @ r[0].swapaxes(-1, -2)
        rv_s = Rotation.from_matrix(dR_s.reshape(-1, 3, 3)).as_rotvec().reshape(len(names), 3)
        T_k = len(p)
        u_w = 1.0 - quintic(np.linspace(0.0, 1.0, T_k))
        p = p + dp_s[None] * u_w[:, None, None]
        for fi in range(T_k):
            r[fi] = Rotation.from_rotvec(rv_s * u_w[fi]).as_matrix() @ r[fi]
        p[-1] = p0[0]; r[-1] = r0[0]
        label = 'super_sprint_out'; num = ai
    elif key == 'reload_demo_tac':
        ps, rs = local_anim(seq_anim_idx('reload_start', 0))
        pl, rl = local_anim(seq_anim_idx('reload_loop', 0))
        pe, re = local_anim(seq_anim_idx('reload_end', 0))
        p, r = _splice_local([(ps, rs), (pl, rl), (pl, rl), (pe, re)], blend_frames=2)
        p[0] = p0[0]; r[0] = r0[0]; p[-1] = p0[0]; r[-1] = r0[0]
        label = 'reload_start+2xloop+end'; num = seq_anim_idx('reload_start', 0)
    elif key == 'reload_demo_empty':
        ps, rs = local_anim(seq_anim_idx('reload_start', 0))
        pl, rl = local_anim(seq_anim_idx('reload_loop', 0))
        pe, re = local_anim(seq_anim_idx('reload_end_empty', 0))
        p, r = _splice_local([(ps, rs), (pl, rl), (pl, rl), (pe, re)], blend_frames=2)
        p[0] = p0[0]; r[0] = r0[0]; p[-1] = p0[0]; r[-1] = r0[0]
        label = 'reload_start+2xloop+end_empty'; num = seq_anim_idx('reload_start', 0)
    elif key == 'reload_fast_demo_tac':
        ps, rs = local_anim(seq_anim_idx('reload_start_fast', 0))
        pl, rl = local_anim(seq_anim_idx('reload_loop_fast', 0))
        pe, re = local_anim(seq_anim_idx('reload_end_fast', 0))
        p, r = _splice_local([(ps, rs), (pl, rl), (pl, rl), (pe, re)], blend_frames=2)
        p[0] = p0[0]; r[0] = r0[0]; p[-1] = p0[0]; r[-1] = r0[0]
        label = 'reload_fast_start+2xloop+end'; num = seq_anim_idx('reload_start_fast', 0)
    elif key == 'reload_fast_demo_empty':
        ps, rs = local_anim(seq_anim_idx('reload_start_fast', 0))
        pl, rl = local_anim(seq_anim_idx('reload_loop_fast', 0))
        pe, re = local_anim(seq_anim_idx('reload_end_empty_fast', 0))
        p, r = _splice_local([(ps, rs), (pl, rl), (pl, rl), (pe, re)], blend_frames=2)
        p[0] = p0[0]; r[0] = r0[0]; p[-1] = p0[0]; r[-1] = r0[0]
        label = 'reload_fast_start+2xloop+end_empty'; num = seq_anim_idx('reload_start_fast', 0)
    else:
        src_map = {
            'draw_first':            'draw',
            'draw':                  'draw_short',
            'holster':               'holster',
            'inspect':               'lookat01',
            'melee':                 'melee',
            'reload_start':          'reload_start',
            'reload_loop':           'reload_loop',
            'reload_end':            'reload_end',
            'reload_end_empty':      'reload_end_empty',
            'reload_start_fast':     'reload_start_fast',
            'reload_loop_fast':      'reload_loop_fast',
            'reload_end_fast':       'reload_end_fast',
            'reload_end_empty_fast': 'reload_end_empty_fast',
        }
        label = src_map[key]
        num = seq_anim_idx(label, 0)
        p, r = local_anim(num)
        speed = anims[num]['fps']
        # Close exact start/end seams cleanly with gentle 4-frame C2 micro-blend (zero last-frame pops!)
        def _blend_end(pa, ra, p_tgt, r_tgt, k_len=4, at_start=False):
            K = min(k_len + 1, len(pa))
            dp0 = p_tgt - (pa[0] if at_start else pa[-1])
            dR0 = r_tgt @ (ra[0] if at_start else ra[-1]).swapaxes(-1, -2)
            rv0 = Rotation.from_matrix(dR0.reshape(-1, 3, 3)).as_rotvec().reshape(len(names), 3)
            for k in range(K):
                w = (1.0 - quintic(k / float(max(K - 1, 1)))) if at_start else quintic(k / float(max(K - 1, 1)))
                idx_k = k if at_start else (len(pa) - K + k)
                pa[idx_k] = pa[idx_k] + dp0 * w
                ra[idx_k] = Rotation.from_rotvec(rv0 * w).as_matrix() @ ra[idx_k]

        if key in ('reload_start', 'reload_start_fast', 'inspect', 'melee', 'holster'):
            _blend_end(p, r, p0[0], r0[0], k_len=3, at_start=True)
        if key in ('draw_first', 'draw', 'inspect', 'melee', 'reload_end', 'reload_end_empty',
                   'reload_end_fast', 'reload_end_empty_fast'):
            _blend_end(p, r, p0[0], r0[0], k_len=5, at_start=False)
        if key in ('reload_loop', 'reload_loop_fast'):
            _blend_end(p, r, p[0].copy(), r[0].copy(), k_len=3, at_start=False)
        # Lock modular tube reload hub poses identically to reload_loop[0] / reload_loop_fast[0] -> 0.0000 cm seams!
        if key == 'reload_start':
            pl0, rl0 = local_anim(seq_anim_idx('reload_loop', 0))
            _blend_end(p, r, pl0[0], rl0[0], k_len=3, at_start=False)
        elif key in ('reload_end', 'reload_end_empty'):
            pl0, rl0 = local_anim(seq_anim_idx('reload_loop', 0))
            _blend_end(p, r, pl0[0], rl0[0], k_len=3, at_start=True)
        elif key == 'reload_start_fast':
            pl0, rl0 = local_anim(seq_anim_idx('reload_loop_fast', 0))
            _blend_end(p, r, pl0[0], rl0[0], k_len=3, at_start=False)
        elif key in ('reload_end_fast', 'reload_end_empty_fast'):
            pl0, rl0 = local_anim(seq_anim_idx('reload_loop_fast', 0))
            _blend_end(p, r, pl0[0], rl0[0], k_len=3, at_start=True)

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

def solve_2bone_ik_continuous(sh_pos, wr_pos, pole_pos, L1, L2):
    """2-bone analytical IK with continuous-memory elbow pole stabilization (ZERO single-frame flips!)."""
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
            if dp < -0.20:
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
    return [bidx[f'{digit}_0{j}_{side}'] for j in (1, 2, 3)]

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
# M870 7 Articulated Parts + Camera = 8 Actor Matrices
# ---------------------------------------------------------------------------
PART_NAMES = [
    'WPN_root',
    'M870_Pump',
    'M870_Bolt',
    'M870_LoadGate',
    'M870_Trigger',
    'M870_Shell',
    'M870_SpentShell',
    'Camera',
]
CAM_IDX = len(PART_NAMES) - 1
PART_IDX = {n: i for i, n in enumerate(PART_NAMES)}

M870_PIVOTS = {k: np.array(v, dtype='d') for k, v in parts_meta['pivots_cm'].items()}

# Default M870 calibration (trigger/gate/bolt/pump aligned directly to Model 680 landmarks!)
# Model 680: j_trigger=[0, 1.44, -2.36], j_shelllatch=[0, 13.30, -1.93], j_pump=[0, 34.63, -1.80]
# SK_M870_V7: WPN_Trigger=[0, -15.76, -2.56], M870_LoadGate ctr=[0, -3.91, -1.07], M870_Pump grip=[15.2..29.8]
# With model_scale=0.96, gun_offset_cm=[0.0, +16.6, +0.1]:
#   Trigger -> [0, +1.47, -2.36] (0.03 cm!), LoadGate ctr -> [0, +12.85, -0.93], Pump grip -> Y=[+31.2..+45.2] (dead on left hand!)
GUN_OFFSET_CM = np.array([0.0, 16.6, 0.1], dtype='d')
MODEL_SCALE = 0.96

CAL_FILE = WORK / 'calibration.json'
APPROVED_RIGHT_GRIP_FILE = WORK / 'approved_right_grip.json'
_APPROVED_RIGHT_GRIP_CACHE = None

def load_approved_right_grip():
    global _APPROVED_RIGHT_GRIP_CACHE
    if _APPROVED_RIGHT_GRIP_CACHE is None and APPROVED_RIGHT_GRIP_FILE.exists():
        raw = json.loads(APPROVED_RIGHT_GRIP_FILE.read_text(encoding='utf8'))
        _APPROVED_RIGHT_GRIP_CACHE = dict(
            M_hr=np.array(raw['hand_r_in_gun_scaled'], dtype='d'),
            pole_r=np.array(raw['lowerarm_r_pole_in_gun_scaled'], dtype='d'),
            finger_locals={bn: np.array(Rm, dtype='d') for bn, Rm in raw['finger_locals'].items()},
        )
    return _APPROVED_RIGHT_GRIP_CACHE
def load_cal():
    defaults = dict(
        gun_offset_cm=GUN_OFFSET_CM.tolist(),
        model_scale=MODEL_SCALE,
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
        pump_travel_scale=1.0,
        bolt_travel_scale=1.0,
        gate_rot_scale=1.0,
        # Exact 3-point coaxial iron-sight alignment (ghost-ring rear sight -> front bead sight!)
        ads_eye_relief_cm=19.5,
        ads_z_bias_cm=-0.10,
        ads_pitch_deg=0.0,
        # Live 12G shell offset in gun-local cm (maps j_shell nose cleanly into SK_M870_V7 loading port)
        shell_offset_cm=[0.0, -0.3, 0.15],
    )
    if CAL_FILE.exists():
        defaults.update(json.loads(CAL_FILE.read_text(encoding='utf8')))
    return defaults

def compute_ads_gun_transform(cam0, body0, mscale, eye_relief=19.5, z_bias=-0.10, pitch_deg=0.0):
    """Exact 3-point coaxial ADS alignment placing M870 rear ghost-ring & front sight squarely on camera optical axis."""
    rear = M870_PIVOTS['WPN_RearSight'] * mscale
    front = M870_PIVOTS['WPN_FrontSight'] * mscale
    cam_pos = cam0[:3, 3]
    cam_r = cam0[:3, 0]
    cam_u = cam0[:3, 1]
    cam_f = -cam0[:3, 2]
    R_ads = np.stack([cam_r, cam_f, cam_u], axis=1)
    sight_v = front - rear
    slope_pitch = -np.arctan2(sight_v[2], max(sight_v[1], 1e-6)) + np.radians(pitch_deg)
    slope_yaw = np.arctan2(sight_v[0], max(sight_v[1], 1e-6))
    R_ads = R_ads @ Rotation.from_euler('xz', [slope_pitch, slope_yaw]).as_matrix()
    rear_world_tgt = cam_pos + cam_f * eye_relief + cam_u * z_bias
    p_ads = rear_world_tgt - R_ads @ rear
    M_ads = mat(R_ads, p_ads)
    return M_ads @ inv(body0)

# Rotate SM_12G_Buckshot_Shell (+Y nose) into Model 680 j_shell frame (+X nose)!
# In SM_12G_Buckshot_Shell: nose is +Y; in j_shell: nose is +X -> rotate -90 deg around Z!
R_SHELL_TO_JSHELL = Rotation.from_euler('z', -90.0, degrees=True).as_matrix()

def _compute_spent_shell_track(clip_key, TIME, body, pump_y, mscale):
    """Parabolic spent 12G crimson shell ejection whenever pump/bolt opens past -4.5 cm on fire/cycle/reload_empty."""
    T1 = len(TIME)
    spent_m = np.broadcast_to(np.eye(4, dtype='d'), (T1, 4, 4)).copy()
    spent_vis = np.zeros(T1, dtype=bool)
    if clip_key not in ('fire', 'fire_ads', 'pump_cycle', 'reload_end_empty', 'reload_end_empty_fast',
                        'reload_demo_empty', 'reload_fast_demo_empty'):
        return spent_m, spent_vis

    # Find first frame where pump pulls back past -4.5 cm
    hits = np.where(pump_y[1:] < -4.5)[0]
    if len(hits) == 0:
        return spent_m, spent_vis
    i_ej = int(hits[0]) + 1
    t_ej = float(TIME[i_ej])
    ej_local = M870_PIVOTS['WPN_SOCKET_Eject'] * mscale
    M_ej0 = body[i_ej]
    p0_w = (M_ej0 @ np.append(ej_local, 1.0))[:3]
    R0_w = M_ej0[:3, :3]
    # Initial velocity in gun frame: eject right (+X 165 cm/s), slightly back (-Y 32 cm/s), up (+Z 88 cm/s)
    v0_w = R0_w @ np.array([165.0, -32.0, 88.0], dtype='d')
    g_w = np.array([0.0, 0.0, -980.0], dtype='d')
    spin_ax = R0_w @ unit(np.array([0.25, 0.15, 0.96], dtype='d'))

    for f in range(i_ej, T1):
        dt = float(TIME[f]) - t_ej
        if 0.0 <= dt <= 0.30:
            spent_vis[f] = True
            pos = p0_w + v0_w * dt + 0.5 * g_w * (dt * dt)
            R_spin = Rotation.from_rotvec(spin_ax * np.radians(1080.0 * dt)).as_matrix()
            spent_m[f] = mat(R_spin @ R0_w, pos)
    return spent_m, spent_vis

def _live_shell_visible_mask(clip_key, TIME, sh_in_root):
    """Per-frame visibility of live crimson 12G reload shell (M870_Shell) synchronized with ARC9 Lua hide events."""
    T1 = len(TIME)
    vis = np.zeros(T1, dtype=bool)
    sh_y = sh_in_root[:, 1]
    sh_z = sh_in_root[:, 2]

    def _window_for(t_arr, seg_kind):
        if seg_kind == 'start':
            return (t_arr >= 0.28) & (t_arr <= 0.84)
        if seg_kind == 'loop':
            return (t_arr >= 0.24) & (t_arr <= 0.66)
        if seg_kind == 'start_fast':
            return (t_arr >= 0.34) & (t_arr <= 0.78)
        if seg_kind == 'loop_fast':
            return (t_arr >= 0.18) & (t_arr <= 0.47)
        return np.zeros(len(t_arr), dtype=bool)

    if clip_key == 'reload_start':
        vis = _window_for(TIME, 'start')
    elif clip_key == 'reload_loop':
        vis = _window_for(TIME, 'loop')
    elif clip_key == 'reload_start_fast':
        vis = _window_for(TIME, 'start_fast')
    elif clip_key == 'reload_loop_fast':
        vis = _window_for(TIME, 'loop_fast')
    elif clip_key in ('reload_demo_tac', 'reload_demo_empty'):
        # 28f start (0.900s) + 22f loop (0.733s) + 22f loop (0.733s) + end
        t1 = 27.0 / 30.0
        t2 = t1 + 22.0 / 30.0
        t3 = t2 + 22.0 / 30.0
        vis = (_window_for(TIME, 'start') & (TIME <= t1)
               | _window_for(TIME - t1, 'loop') & (TIME > t1) & (TIME <= t2)
               | _window_for(TIME - t2, 'loop') & (TIME > t2) & (TIME <= t3))
    elif clip_key in ('reload_fast_demo_tac', 'reload_fast_demo_empty'):
        # 26f start (0.833s) + 16f loop (0.533s) + 16f loop (0.533s) + end
        t1 = 25.0 / 30.0
        t2 = t1 + 16.0 / 30.0
        t3 = t2 + 16.0 / 30.0
        vis = (_window_for(TIME, 'start_fast') & (TIME <= t1)
               | _window_for(TIME - t1, 'loop_fast') & (TIME > t1) & (TIME <= t2)
               | _window_for(TIME - t2, 'loop_fast') & (TIME > t2) & (TIME <= t3))

    # Never show shell while parked behind stock (Y < -10 cm) or already deep inside tube (Y > +19.5 cm)
    vis = vis & (sh_y > -10.0) & (sh_y < 19.5) & (sh_z > -42.0)
    vis[0] = False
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

    # Use canonical `tag_attachments` as weapon root (works identically on all clips INCLUDING sprint_in/sprint/sprint_out!)
    root = b[:, jid['tag_attachments']] @ mat(C.T)
    body = root @ mat(p=gun_off)

    # Apply authentic MW2019 calm breathing delta on idle (0.85x shotgun weight) and aim_idle (1.00x rock-steady)
    if clip.key in ('idle', 'aim_idle'):
        idle_scale = 0.85 if clip.key == 'idle' else 1.00
        dp_i, rv_i = _sample_mw19_idle_delta(clip.key, TIME, idle_scale)
        p0_g = body[0, :3, 3]
        R_i = Rotation.from_rotvec(rv_i).as_matrix()
        sh_i = mat(R_i, p0_g[None, :] + dp_i - mv(R_i, np.broadcast_to(p0_g, (len(TIME), 3))))
        cam_set = {'tag_camera', 'tag_cambone', 'tag_player', 'tag_playerhelmet', 'tag_view', 'tag_origin'}
        for j, n in enumerate(names):
            if n not in cam_set:
                b[:, j] = sh_i @ b[:, j]
        root = b[:, jid['tag_attachments']] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Analytical 3-point coaxial iron-sight ADS alignment for aim_idle / ads_in / ads_out / fire_ads
    if clip.key in ('aim_idle', 'ads_in', 'ads_out', 'fire_ads'):
        T_ads_delta = compute_ads_gun_transform(
            cam[0], body[0], mscale,
            eye_relief=float(cal.get('ads_eye_relief_cm', 19.5)),
            z_bias=float(cal.get('ads_z_bias_cm', -0.10)),
            pitch_deg=float(cal.get('ads_pitch_deg', 0.0)),
        )
        if clip.key in ('aim_idle', 'fire_ads'):
            aw = np.ones(len(TIME), dtype='d'); aw[0] = 0.0
        elif clip.key == 'ads_in':
            aw = quintic(TIME / max(clip.duration, 1e-4)); aw[0] = 0.0
        else:
            aw = 1.0 - quintic(TIME / max(clip.duration, 1e-4)); aw[0] = 0.0

        rv_ads = Rotation.from_matrix(T_ads_delta[:3, :3]).as_rotvec()
        p0_g = body[0, :3, 3]
        p1_g = (T_ads_delta @ body[0])[:3, 3]
        dp_ads = p1_g - p0_g
        R_step = Rotation.from_rotvec(rv_ads[None, :] * aw[:, None]).as_matrix()
        sh_w = mat(R_step, p0_g[None, :] + dp_ads[None, :] * aw[:, None] - mv(R_step, np.broadcast_to(p0_g, (len(TIME), 3))))
        cam_set = {'tag_camera', 'tag_cambone', 'tag_player', 'tag_playerhelmet', 'tag_view', 'tag_origin'}
        for j, n in enumerate(names):
            if n not in cam_set:
                b[:, j] = sh_w @ b[:, j]
        root = b[:, jid['tag_attachments']] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Compute pump stroke early so left-hand anchor follows live moving j_pump!
    inv_root = inv(root)
    inv_root0 = inv(root[0])
    def gun_delta(src_bone):
        rel0 = inv_root0 @ b[0, jid[src_bone]]
        rel_t = inv_root @ b[:, jid[src_bone]]
        dp = rel_t[:, :3, 3] - rel0[:3, 3]
        dr = rel_t[:, :3, :3] @ rel0[:3, :3].T
        return dp, dr

    dp_pump_raw, _ = gun_delta('j_pump')
    pump_y = np.clip(dp_pump_raw[:, 1] * float(cal.get('pump_travel_scale', 1.0)), -10.4, 0.2)
    # Zero out non-pump noise on static clips
    if clip.key in ('idle', 'aim_idle', 'ads_in', 'ads_out', 'fire_last', 'walk_loop', 'jog_loop', 'jog_out',
                    'sprint_in', 'sprint_loop', 'sprint_out', 'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
                    'draw', 'holster', 'inspect', 'melee', 'reload_start', 'reload_loop', 'reload_end',
                    'reload_start_fast', 'reload_loop_fast', 'reload_end_fast', 'reload_demo_tac', 'reload_fast_demo_tac'):
        pump_y[:] = 0.0
    T1 = len(TIME)
    pump_dp = np.zeros((T1, 3), dtype='d'); pump_dp[:, 1] = pump_y
    pump_m = body @ mat(p=pump_dp)

    # Rigidly lock anchored grip hands to WPN_root (right) and live moving M870_Pump (left)!
    # NOTE: reload_*_fast uses MW19 strong-hand (right-hand!) loading while left hand supports the inverted gun,
    # so right hand MUST NOT be anchored on reload_*_fast (grip_w automatically releases & re-locks cleanly!).
    anchor_ri = clip.key in ('idle', 'aim_idle', 'ads_in', 'ads_out', 'fire', 'fire_ads', 'fire_last', 'pump_cycle',
                             'walk_loop', 'jog_loop', 'jog_out', 'sprint_in', 'sprint_loop', 'sprint_out',
                             'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
                             'reload_start', 'reload_loop', 'reload_end', 'reload_end_empty',
                             'reload_demo_tac', 'reload_demo_empty')
    anchor_le = clip.key in ('idle', 'aim_idle', 'ads_in', 'ads_out', 'fire', 'fire_ads', 'fire_last', 'pump_cycle',
                             'walk_loop', 'jog_loop', 'jog_out', 'sprint_in', 'sprint_loop', 'sprint_out',
                             'super_sprint_in', 'super_sprint_loop', 'super_sprint_out')

    for do_anc, side, ref_actor in [(anchor_ri, 'ri', body), (anchor_le, 'le', pump_m)]:
        if not do_anc:
            continue
        wi = jid['j_wrist_' + side]
        hand = b[:, wi]
        anchor = ref_actor @ inv(ref_actor[0]) @ hand[0]
        shift = anchor @ inv(hand)
        for j, n in enumerate(names):
            if (side in n.split('_') and n.startswith(('j_wrist', 'j_thumb', 'j_index', 'j_mid', 'j_meta', 'j_ring', 'j_pinky'))) \
                    or n.startswith('valvebiped.bip01_' + side[0] + '_finger'):
                b[:, j] = shift @ b[:, j]

    dst = mat(np.broadcast_to(np.eye(3), (T1, len(bones), 3, 3)))
    grip_weights = []

    for side, sside in [('l', 'le'), ('r', 'ri')]:
        def src_m(k):
            return b[:, jid[desc[k + '_' + side]]]
        def idx(k):
            return bidx[k + '_' + side]

        w_src = src_m('hand')
        # Measure left hand relative to LIVE moving pump_m so grip_w stays 1.0 throughout pump racking!
        ref_m = pump_m if side == 'l' else body
        w_loc = inv(ref_m) @ w_src
        err_p = norm(w_loc[:, :3, 3] - w_loc[0, :3, 3])
        err_r = Rotation.from_matrix(w_loc[:, :3, :3] @ w_loc[0, :3, :3].T).magnitude()
        raw_gw = 1.0 - smooth(1.0, 5.5, err_p + 3.8 * err_r)
        if T1 > 4:
            gw_smooth = raw_gw.copy()
            gw_smooth[1:] = gaussian_filter1d(raw_gw[1:], 1.2, mode='nearest')
            grip_w = gw_smooth
        else:
            grip_w = raw_gw
        grip_weights.append(grip_w.copy())

        jh = idx('hand')
        R_hand = w_src[:, :3, :3] @ R_ALIGN[jh]
        off_gun = np.array(cal['left_hand_grip_off' if side == 'l' else 'right_hand_grip_off'], dtype='d')
        w_pos = w_src[:, :3, 3] + mv(ref_m[:, :3, :3], off_gun) * grip_w[:, None]

        eul_deg = np.array(cal.get('left_hand_euler_deg' if side == 'l' else 'right_hand_euler_deg', [0.0, 0.0, 0.0]), dtype='d')
        has_hand_eul = np.linalg.norm(eul_deg) > 1e-4
        if has_hand_eul:
            # Rotate hand + all 5 digits rigidly in gun/pump-local coordinates around wrist pivot!
            eul_rad = np.radians(eul_deg)[None, :] * grip_w[:, None]
            R_gun_eul = Rotation.from_euler('xyz', eul_rad).as_matrix()
            R_world_adj = ref_m[:, :3, :3] @ R_gun_eul @ ref_m[:, :3, :3].swapaxes(-1, -2)
        else:
            R_world_adj = None

        jc = idx('clavicle'); ju = idx('upperarm'); jl = idx('lowerarm')
        c_pos = src_m('clavicle')[:, :3, 3]
        u_pos = src_m('upperarm')[:, :3, 3]
        e_pole = src_m('lowerarm')[:, :3, 3]

        # Override right hand with FPSGAME's installed approved SK_M870_V7 traditional stock-wrist grip!
        app_rg = load_approved_right_grip() if side == 'r' else None
        if app_rg is not None:
            M_hr_app = body @ app_rg['M_hr'][None, :, :]
            w_pos = w_pos * (1.0 - grip_w[:, None]) + M_hr_app[:, :3, 3] * grip_w[:, None]
            R_hand = turn(R_hand, M_hr_app[:, :3, :3], grip_w)
            pole_app = body[:, :3, 3] + mv(body[:, :3, :3], app_rg['pole_r'])
            # Smoothly blend toward gun-local shotgun elbow flare ONLY while anatomically aligned with
            # MW19's human elbow (prevents upside-down elbow pole inversion during fast-reload gun rolls!).
            u_tmp = unit(w_pos - u_pos)
            ps_p = (e_pole - u_pos) - np.sum((e_pole - u_pos) * u_tmp, axis=-1, keepdims=True) * u_tmp
            pa_p = (pole_app - u_pos) - np.sum((pole_app - u_pos) * u_tmp, axis=-1, keepdims=True) * u_tmp
            dot_al = np.sum(unit(ps_p) * unit(pa_p), axis=-1)
            w_pole = 0.55 * grip_w * smooth(-0.20, 0.65, dot_al)
            e_pole = e_pole * (1.0 - w_pole[:, None]) + pole_app * w_pole[:, None]
            has_hand_eul = False
            R_world_adj = None

        L_ua = L_V9[f'lowerarm_{side}']
        L_la = L_V9[f'hand_{side}']
        d_sw = norm(w_pos - u_pos)
        overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
        u_pos_eff = u_pos + unit(w_pos - u_pos) * overflow[:, None]

        # Solve basepose (index 0) and clip frames (index 1:) independently so basepose NEVER biases
        # non-idle clip entry frames (e.g., reload_loop_fast[0], sprint_loop[0], draw[0])!
        e_pos0, w_pos_eff0 = solve_2bone_ik_continuous(u_pos_eff[:1], w_pos[:1], e_pole[:1], L_ua, L_la)
        e_pos1, w_pos_eff1 = solve_2bone_ik_continuous(u_pos_eff[1:], w_pos[1:], e_pole[1:], L_ua, L_la)
        e_pos = np.concatenate([e_pos0, e_pos1], axis=0)
        w_pos_eff = np.concatenate([w_pos_eff0, w_pos_eff1], axis=0)

        R_c = src_m('clavicle')[:, :3, :3] @ R_ALIGN[jc]
        R_c = between(R_c[:, :, 1], u_pos_eff - c_pos) @ R_c
        R_u = src_m('upperarm')[:, :3, :3] @ R_ALIGN[ju]
        R_u = between(R_u[:, :, 1], e_pos - u_pos_eff) @ R_u
        R_l = src_m('lowerarm')[:, :3, :3] @ R_ALIGN[jl]
        R_l = between(R_l[:, :, 1], w_pos_eff - e_pos) @ R_l

        R_hand_final = (R_world_adj @ R_hand) if has_hand_eul else R_hand

        dst[:, jc, :3, 3] = c_pos; dst[:, jc, :3, :3] = R_c
        dst[:, ju, :3, 3] = u_pos_eff; dst[:, ju, :3, :3] = R_u
        dst[:, jl, :3, 3] = e_pos; dst[:, jl, :3, :3] = R_l
        dst[:, jh, :3, 3] = w_pos_eff; dst[:, jh, :3, :3] = R_hand

        for prefix, p_j, c_j, p_pos, c_pos_seg in [
            ('upperarm', ju, jl, u_pos_eff, e_pos),
            ('lowerarm', jl, jh, e_pos, w_pos_eff),
        ]:
            seg_dir = unit(c_pos_seg - p_pos)
            R_parent_al = dst[:, p_j, :3, :3]
            if prefix == 'lowerarm':
                R_h_to_l = R_hand_final @ (bind[jh, :3, :3].T @ bind[jl, :3, :3])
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

        # Metacarpals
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

        # Four fingers (Zero-twist fixed-bone-length NightjarN9 Swing-FK)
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

        # Thumb (Thumb_R12 discipline)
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

        # Apply exact fixed-bone-length approved right-hand finger locals (plus crisp trigger pull on fire!)
        if side == 'r' and app_rg is not None:
            fl_app = app_rg['finger_locals']
            for bn_r in bones:
                if bn_r.endswith('_r') and not bn_r.startswith(('clavicle', 'upperarm', 'lowerarm', 'hand')):
                    jb = bidx[bn_r]
                    pi = bind_parents[jb]
                    rel_t = V9_PAR_LOCAL[bn_r][:3, 3]
                    R_cur = dst[:, pi, :3, :3].swapaxes(-1, -2) @ dst[:, jb, :3, :3]
                    R_tgt = np.broadcast_to(fl_app[bn_r], (T1, 3, 3))
                    R_loc_b = turn(R_cur, R_tgt, grip_w)
                    dst[:, jb, :3, 3] = dst[:, pi, :3, 3] + mv(dst[:, pi, :3, :3], rel_t)
                    dst[:, jb, :3, :3] = dst[:, pi, :3, :3] @ R_loc_b
            if clip.key in ('fire', 'fire_ads', 'fire_last'):
                tr_f = smooth(0.0, 0.015, TIME) * (1.0 - smooth(0.05, 0.14, TIME)) * grip_w
                apply_finger_flex(dst, 'r', 'index', [6.0, 12.0, 10.0, 0.0], tr_f)
        else:
            # Apply rigid wrist-to-hand Euler alignment to hand + all 5 digits around wrist pivot (0.000% bone stretch!)
            if has_hand_eul:
                piv_w = dst[:, jh, :3, 3].copy()
                hand_sub = [bn for bn in bones if bn.endswith(f'_{side}') and not bn.startswith(('clavicle', 'upperarm', 'lowerarm'))]
                for bn_h in hand_sub:
                    jb = bidx[bn_h]
                    dst[:, jb, :3, :3] = R_world_adj @ dst[:, jb, :3, :3]
                    if jb != jh:
                        dst[:, jb, :3, 3] = piv_w + mv(R_world_adj, dst[:, jb, :3, 3] - piv_w)

            flex_cfg = cal['left_grip_flex' if side == 'l' else 'right_grip_flex']
            for dig_name, deg_tup in flex_cfg.items():
                apply_finger_flex(dst, side, dig_name, deg_tup, grip_w)

    # -----------------------------------------------------------------------
    # M870 7 Articulated Mechanisms
    # -----------------------------------------------------------------------
    def hinge_part(piv_key, dr_mat, dp_extra=None):
        piv = M870_PIVOTS[piv_key] * mscale
        off = piv - mv(dr_mat, piv)
        if dp_extra is not None:
            off = off + dp_extra
        return body @ mat(dr_mat, off)

    # 1. Ejection Bolt (j_bolt -> M870_Bolt, slides cleanly with pump rack; locked 0 on melee/static clips!)
    dp_bolt_raw, _ = gun_delta('j_bolt')
    bolt_y = np.clip(dp_bolt_raw[:, 1] * float(cal.get('bolt_travel_scale', 1.0)), -7.8, 0.1)
    if np.max(np.abs(pump_y)) < 0.05:
        bolt_y[:] = 0.0
    bolt_dp = np.zeros((T1, 3), dtype='d'); bolt_dp[:, 1] = bolt_y
    bolt_m = body @ mat(p=bolt_dp)

    # 2. Bottom Loading Gate / Shell Lifter (j_shelllatch -> M870_LoadGate, hinged at rear pin +X swings up into receiver!)
    _, dr_gate = gun_delta('j_shelllatch')
    gate_rv_x = Rotation.from_matrix(dr_gate).as_rotvec()[:, 0] * float(cal.get('gate_rot_scale', 1.0))
    gate_rv_x = np.clip(gate_rv_x, np.radians(-2.0), np.radians(32.0))
    if clip.key in ('melee', 'sprint_in', 'sprint_loop', 'sprint_out', 'super_sprint_in', 'super_sprint_loop', 'super_sprint_out'):
        gate_rv_x[:] = 0.0
    zeros_t = np.zeros(T1, dtype='d')
    dr_gate_x = Rotation.from_rotvec(np.stack([gate_rv_x, zeros_t, zeros_t], axis=-1)).as_matrix()
    gate_m = hinge_part('M870_LoadGate', dr_gate_x)

    # 3. Trigger (j_trigger + crisp pull pulse on fire / fire_ads / fire_last)
    _, dr_tr = gun_delta('j_trigger')
    if clip.key in ('fire', 'fire_ads', 'fire_last'):
        tr_pull = smooth(0.0, 0.015, TIME) * (1.0 - smooth(0.05, 0.14, TIME))
        dr_tr = Rotation.from_rotvec(np.stack([np.radians(-20.0 * tr_pull), zeros_t, zeros_t], axis=-1)).as_matrix() @ dr_tr
    elif clip.key in ('melee', 'sprint_in', 'sprint_loop', 'sprint_out'):
        dr_tr = np.broadcast_to(np.eye(3, dtype='d'), (T1, 3, 3)).copy()
    trigger_m = hinge_part('M870_Trigger', dr_tr)

    # 4. Live 12-Gauge Reload Shell (j_shell -> M870_Shell, oriented nose=+Y via R_SHELL_TO_JSHELL)
    sh_in_root_m = inv_root @ b[:, jid['j_shell']]
    sh_off = np.array(cal.get('shell_offset_cm', [0.0, -0.3, 0.15]), dtype='d')
    # Convert j_shell (nose along +X) to M870_Shell (nose along +Y), positioned in world via root!
    R_sh_world = b[:, jid['j_shell'], :3, :3] @ R_SHELL_TO_JSHELL
    p_sh_world = b[:, jid['j_shell'], :3, 3] + mv(root[:, :3, :3], sh_off)
    live_shell_m = mat(R_sh_world, p_sh_world)
    live_vis = _live_shell_visible_mask(clip.key, TIME, sh_in_root_m[:, :3, 3])

    # 5. Spent Ejected 12-Gauge Shell (M870_SpentShell)
    spent_shell_m, spent_vis = _compute_spent_shell_track(clip.key, TIME, body, pump_y, mscale)

    actors = [body, pump_m, bolt_m, gate_m, trigger_m, live_shell_m, spent_shell_m, cam]
    vis_parts = np.stack([live_vis, spent_vis], axis=1)

    return dst[1:], np.stack(actors, 1)[1:], desc, np.stack(grip_weights, 1)[1:], vis_parts[1:]


# Calibrate distal finger pad volumes once in rest space (NightjarN9 + Thumb_R12 proportion standard)
for _j, _key in enumerate(bones):
    if '_03_' in _key:
        _c = bind[_j, :3, 3]
        _axis = bind[_j, :3, 1]
        _long = (ref - _c) @ _axis
        _fac = 0.38 if _key.startswith('thumb') else 0.34 if _key.startswith('index') else 0.32 if _key.startswith(('middle', 'ring')) else 0.25
        ref -= np.maximum(0.0, _long - 0.40)[:, None] * _axis * (wts[:, _j, None] ** 0.8) * _fac

def deform(dst):
    y = np.empty((len(dst), len(ref), 3), 'f')
    skin = dst @ inv(bind)
    for f, a in enumerate(skin):
        mix = (wts @ a[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)
        y[f] = mv(mix[:, :, :3], ref) + mix[:, :, 3]
    return y
