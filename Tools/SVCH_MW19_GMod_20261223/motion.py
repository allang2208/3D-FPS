"""R6 Direct Skeletal Retargeting + V9 Bare-Arm Solver for FPSGAME SVCh (`SK_SVCH_RealFoldingSights`
+ `SM_SVCH_Magazine10` + `SM_SVCH_Magazine20`) sourced from MW19 FN SCAR 17 (`mg_scharlie` /
`v_scharlie.mdl` v49, Workshop 2528829149).

Features:
- True 1.00x UE5 physical scale (`model_scale = 1.00`) + true UE5 V9 open-hand rest (`bind.npz`)
- Continuous-memory 2-bone IK elbow pole solver + zero-twist fixed-bone-length 10-digit solver
- Canonical `tag_sling` weapon root + authentic 25.67s native MW19 `a_idle_active` breathing
- Analytical 3-point coaxial folding iron-sight ADS (`RearSight = [0.301, 1.507, 12.737]`, `FrontSight = [0.301, 47.670, 12.737]`)
- Authentic SVCh LEFT-side straight-pull charging handle & bolt carrier (`SVCH_Bolt` driven by SCAR-17 `j_bolt`,
  scaled to exact 7.72 cm stroke: racks on `draw_first`, cycles on `fire`, locks back on `fire_last` & start of
  `reload_empty*`, slams forward on left-hand bolt-release slap!)
- Dual 10-rd DMR sniper mag reloads (`reload_dmr*`) + Dual 20-rd heavy extended mag reloads (`reload*`) +
  Full Sleight-of-Hand (`_fast`), Movement (`walk/jog/sprint/super_sprint`), and Dual/Modular-Stock Melee!"""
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

_V9_OPEN = np.load(BIND_NPZ, allow_pickle=True)
ref = (_V9_OPEN['positions'].astype('d') @ np.diag([1.0, -1.0, 1.0])).copy()
_bind_closed = np.array([tmeta['controls'][n]['rest'] for n in bones], dtype='d')
_dr_open = np.array(tmeta['rigid_corrections'], dtype='d')
bind = np.tile(np.eye(4, dtype='d'), (len(bones), 1, 1))
bind[:, :3, 3] = np.array(tmeta['v9_bind_origins'], dtype='d')
bind[:, :3, :3] = _dr_open.swapaxes(-1, -2) @ _bind_closed[:, :3, :3]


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


_ANIM_CACHE = {}


def local_anim(ai):
    if ai not in _ANIM_CACHE:
        d = np.load(NATIVE / f'anim_{ai:03d}.npz')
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
    T = max(len(p_base), len(pa))
    B = pa.shape[1]
    pb = np.broadcast_to(p_base[0:1], (T, B, 3)).copy() if len(p_base) == 1 else p_base[:T].copy()
    rb = np.broadcast_to(r_base[0:1], (T, B, 3, 3)).copy() if len(r_base) == 1 else r_base[:T].copy()
    if len(pa) == 1 and T > 1:
        pa = np.broadcast_to(pa, (T, B, 3)).copy()
        ra = np.broadcast_to(ra, (T, B, 3, 3)).copy()
    ww = np.asarray(frac, dtype='d').reshape(-1, 1) * w[None, :]
    pb = pb + pa * ww[:, :, None]
    rv = Rotation.from_matrix(ra.reshape(-1, 3, 3)).as_rotvec().reshape(T, B, 3) * ww[:, :, None]
    rd = Rotation.from_rotvec(rv.reshape(-1, 3)).as_matrix().reshape(T, B, 3, 3)
    return pb, rb @ rd


def fk_local(p, q):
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
        if self.frames > 1:
            mag_mask = np.array([('mag' in n or 'bullet' in n) for n in names], dtype=bool)
            self.jump = (np.linalg.norm(np.diff(self.p, axis=0), axis=-1) > 10.0) & mag_mask[None, :]
        else:
            self.jump = np.zeros((1, len(names)), dtype=bool)

    def sample(self, times):
        t = np.clip(np.asarray(times, dtype='d'), 0.0, self.duration)
        u = t * self.fps
        i0 = np.clip(np.floor(u).astype(int), 0, self.frames - 1)
        i1 = np.clip(i0 + 1, 0, self.frames - 1)
        frac = (u - i0)[:, None]
        if self.frames > 1:
            is_j = self.jump[np.minimum(i0, self.frames - 2)]
            f = np.where(is_j, np.where(frac >= 0.5, 1.0, 0.0), frac)[:, :, None]
        else:
            f = frac[:, :, None]
        ps = self.p[i0] * (1.0 - f) + self.p[i1] * f
        q0 = self.q[i0]; q1 = self.q[i1]
        dot = np.sum(q0 * q1, axis=-1, keepdims=True)
        q1 = np.where(dot < 0, -q1, q1)
        qs = q0 * (1.0 - f) + q1 * f
        qs /= np.maximum(np.linalg.norm(qs, axis=-1, keepdims=True), 1e-12)
        return fk_local(ps, qs)


_p0, _r0 = local_anim(seq_anim_idx('idle', 0))
basepose = fk_local(_p0[0:1], quat(_r0[0:1]))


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


def _sprint_loop_pr():
    p0, r0 = local_anim(seq_anim_idx('idle', 0))
    p_off, r_off = apply_layer(p0[0:1], r0[0:1], seq_anim_idx('sprint_offset', 1), seq_weights('sprint_offset'), frac=1.0)
    p_lp, r_lp = apply_layer(p_off[0:1], r_off[0:1], seq_anim_idx('sprint_loop', 1), seq_weights('sprint_loop'), frac=1.0)
    p_lp[-1] = p_lp[0]; r_lp[-1] = r_lp[0]
    return p_lp, r_lp


def _super_sprint_loop_pr():
    p0, r0 = local_anim(seq_anim_idx('idle', 0))
    # Combine super_sprint_loop (anim 110: a_super_sprint, 61f @ 30fps = 2.0s) over idle!
    p_lp, r_lp = apply_layer(p0[0:1], r0[0:1], seq_anim_idx('super_sprint_loop', 1), seq_weights('super_sprint_loop'), frac=1.0)
    p_lp[-1] = p_lp[0]; r_lp[-1] = r_lp[0]
    return p_lp, r_lp


def make_clip(key):
    p0, r0 = local_anim(seq_anim_idx('idle', 0))
    links = []
    speed = 30.0
    num = -1
    label = key

    if key == 'idle':
        # Authentic native MW19 SCAR-17 25.67s breathing cycle (`a_idle_active` anim 75: a_fidget, 771f)!
        ai = seq_anim_idx('a_idle_active', 0)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('a_idle_active'), frac=0.72)
        _blend_end(p, r, p0[0], r0[0], k_len=5, at_start=True)
        _blend_end(p, r, p0[0], r0[0], k_len=5, at_start=False)
        label = 'idle_active'; num = ai
    elif key == 'aim_idle':
        ai = seq_anim_idx('a_idle_active', 0)
        p_full, r_full = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('a_idle_active'), frac=0.35)
        p = p_full[:91].copy(); r = r_full[:91].copy()
        _blend_end(p, r, p0[0], r0[0], k_len=4, at_start=True)
        _blend_end(p, r, p0[0], r0[0], k_len=4, at_start=False)
        label = 'aim_idle'; num = ai
    elif key == 'ads_in':
        # Pure neutral base + analytical 3-point coaxial quintic raise (eliminates SCAR native ads_in jump/flicker!)
        n = 11  # 0.333s @ 30fps
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'ads_in'; num = seq_anim_idx('idle', 0)
    elif key == 'ads_out':
        n = 10  # 0.300s @ 30fps
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'ads_out'; num = seq_anim_idx('idle', 0)
    elif key in ('fire', 'fire_sup', 'fire_project_snd', 'fire_ads'):
        num = seq_anim_idx('fire', 0)
        p, r = local_anim(num); speed = anims[num]['fps']
        _blend_end(p, r, p0[0], r0[0], k_len=1, at_start=True)
        _blend_end(p, r, p0[0], r0[0], k_len=4, at_start=False)
        label = 'fire'
    elif key == 'fire_last':
        num = seq_anim_idx('fire', 0)
        p, r = local_anim(num); speed = anims[num]['fps']
        _blend_end(p, r, p0[0], r0[0], k_len=1, at_start=True)
        _blend_end(p, r, p0[0], r0[0], k_len=4, at_start=False)
        label = 'fire_last'
    elif key == 'walk_loop':
        ai = seq_anim_idx('walk_loop', 1)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('walk_loop'), frac=1.0)
        p[-1] = p[0]; r[-1] = r[0]
        label = 'walk_loop'; num = ai
    elif key == 'jog_loop':
        ai = seq_anim_idx('jog_loop', 1)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('jog_loop'), frac=1.0)
        p[-1] = p[0]; r[-1] = r[0]
        label = 'jog_loop'; num = ai
    elif key == 'jog_out':
        ai = seq_anim_idx('a_jog_to_walk', 0)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('a_jog_to_walk'), frac=1.0)
        _blend_end(p, r, p0[0], r0[0], k_len=3, at_start=False)
        label = 'a_jog_to_walk'; num = ai
    elif key == 'sprint_loop':
        p, r = _sprint_loop_pr()
        label = 'sprint_loop'; num = seq_anim_idx('sprint_loop', 1)
    elif key == 'sprint_in':
        p_lp, r_lp = _sprint_loop_pr()
        ai = seq_anim_idx('a_walk_to_sprint', 0)
        p_raw, r_raw = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('a_walk_to_sprint'), frac=1.0)
        # Resample to crisp 11-frame (0.333s @ 30fps -> 21f @ 60Hz) SVD-parity sprint entry
        T_k = 11
        src_u = np.linspace(0.0, len(p_raw) - 1.0, T_k)
        i0 = np.clip(np.floor(src_u).astype(int), 0, len(p_raw) - 1)
        i1 = np.minimum(i0 + 1, len(p_raw) - 1)
        fr = (src_u - i0)[:, None]
        p = p_raw[i0] * (1.0 - fr[:, :, None]) + p_raw[i1] * fr[:, :, None]
        r = np.empty((T_k, len(names), 3, 3), dtype='d')
        for fi in range(T_k):
            r[fi] = turn(r_raw[i0[fi]], r_raw[i1[fi]], fr[fi, 0])
        u_w = quintic(np.linspace(0.0, 1.0, T_k))
        dp_e = p_lp[0] - p[-1]
        dR_e = r_lp[0] @ r[-1].swapaxes(-1, -2)
        rv_e = Rotation.from_matrix(dR_e.reshape(-1, 3, 3)).as_rotvec().reshape(len(names), 3)
        p = p + dp_e[None] * u_w[:, None, None]
        for fi in range(T_k):
            r[fi] = Rotation.from_rotvec(rv_e * u_w[fi]).as_matrix() @ r[fi]
        p[0] = p0[0]; r[0] = r0[0]
        label = 'a_walk_to_sprint'; num = ai
    elif key == 'sprint_out':
        p_lp, r_lp = _sprint_loop_pr()
        ai = seq_anim_idx('a_sprint_to_walk', 0)
        p_raw, r_raw = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('a_sprint_to_walk'), frac=1.0)
        # Resample to crisp 11-frame (0.333s @ 30fps -> 21f @ 60Hz) SVD-parity sprint exit
        T_k = 11
        src_u = np.linspace(0.0, len(p_raw) - 1.0, T_k)
        i0 = np.clip(np.floor(src_u).astype(int), 0, len(p_raw) - 1)
        i1 = np.minimum(i0 + 1, len(p_raw) - 1)
        fr = (src_u - i0)[:, None]
        p = p_raw[i0] * (1.0 - fr[:, :, None]) + p_raw[i1] * fr[:, :, None]
        r = np.empty((T_k, len(names), 3, 3), dtype='d')
        for fi in range(T_k):
            r[fi] = turn(r_raw[i0[fi]], r_raw[i1[fi]], fr[fi, 0])
        u_w = 1.0 - quintic(np.linspace(0.0, 1.0, T_k))
        dp_s = p_lp[0] - p[0]
        dR_s = r_lp[0] @ r[0].swapaxes(-1, -2)
        rv_s = Rotation.from_matrix(dR_s.reshape(-1, 3, 3)).as_rotvec().reshape(len(names), 3)
        p = p + dp_s[None] * u_w[:, None, None]
        for fi in range(T_k):
            r[fi] = Rotation.from_rotvec(rv_s * u_w[fi]).as_matrix() @ r[fi]
        p[-1] = p0[0]; r[-1] = r0[0]
        label = 'a_sprint_to_walk'; num = ai
    elif key == 'super_sprint_loop':
        # Reuse approved SVD MW19 +77.6 deg barrel-up high-ready tactical sprint exact 6.000s (8-stride) duration!
        n = 181  # 6.000s @ 30fps -> 361 frames @ 60Hz (exact 1:1 tempo with approved SVD!)
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'svd_highready_super_sprint_loop'; num = seq_anim_idx('idle', 0)
    elif key == 'super_sprint_in':
        n = 11  # 0.333s @ 30fps -> 21 frames @ 60Hz (exact 1:1 tempo with approved SVD!)
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'svd_highready_super_sprint_in'; num = seq_anim_idx('idle', 0)
    elif key == 'super_sprint_out':
        n = 11  # 0.333s @ 30fps -> 21 frames @ 60Hz (exact 1:1 tempo with approved SVD!)
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'svd_highready_super_sprint_out'; num = seq_anim_idx('idle', 0)
    else:
        src_map = {
            'draw_first':             'draw_first',
            'draw':                   'draw',
            'holster':                'holster',
            'inspect':                'inspect',
            # 10-rd standard SVCh mag -> SCAR-17 DMR 10-rd sequences!
            'reload':                 'reload_dmr',
            'reload_empty':           'reload_empty_dmr',
            'reload_fast':            'reload_fast_dmr',
            'reload_fast_empty':      'reload_empty_fast_dmr',
            # 20-rd extended SVCh mag -> SCAR-17 20-rd heavy box mag sequences!
            'reload_xmag':            'reload',
            'reload_xmag_empty':      'reload_empty',
            'reload_xmag_fast':       'reload_fast',
            'reload_xmag_fast_empty': 'reload_empty_fast',
            # Dual melee (Miss + Hit-Stop Freeze) + modular aftermarket stock melee!
            'melee':                  'melee_miss_01',
            'melee_hit':              'melee_hit_01',
            'melee2':                 'melee_miss_02',
            'melee2_hit':             'melee_hit_02',
            'melee_modstock':         'melee_miss_01',
            'melee_modstock_hit':     'melee_hit_01',
            'melee2_modstock':        'melee_miss_02',
            'melee2_modstock_hit':    'melee_hit_02',
        }
        label = src_map[key]
        num = seq_anim_idx(label, 0)
        p, r = local_anim(num)
        speed = anims[num]['fps']

        # Preserve authentic LRBHO bolt-back at start of empty reloads!
        is_empty_rel = key in ('reload_empty', 'reload_fast_empty', 'reload_xmag_empty', 'reload_xmag_fast_empty')
        b_idx = idsrc['j_bolt']
        b_p_save = p[:, b_idx].copy() if is_empty_rel else None
        b_r_save = r[:, b_idx].copy() if is_empty_rel else None

        if key in ('reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
                   'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty',
                   'inspect', 'melee', 'melee_hit', 'melee2', 'melee2_hit',
                   'melee_modstock', 'melee_modstock_hit', 'melee2_modstock', 'melee2_modstock_hit', 'holster'):
            _blend_end(p, r, p0[0], r0[0], k_len=2, at_start=True)
        if key in ('draw_first', 'draw', 'inspect',
                   'melee', 'melee_hit', 'melee2', 'melee2_hit',
                   'melee_modstock', 'melee_modstock_hit', 'melee2_modstock', 'melee2_modstock_hit',
                   'reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
                   'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty'):
            _blend_end(p, r, p0[0], r0[0], k_len=4, at_start=False)

        if is_empty_rel:
            p[:, b_idx] = b_p_save
            r[:, b_idx] = b_r_save

    c = Clip(p, quat(r), speed)
    c.key = key
    c.label = label
    c.num = num
    c.layers = links
    return c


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


PART_NAMES = [
    'WPN_root',
    'SVCH_Bolt',
    'SVCH_Trigger',
    'SVCH_MagA',
    'SVCH_MagB',
    'SVCH_ExtMagA',
    'SVCH_ExtMagB',
    'Camera',
]
CAM_IDX = len(PART_NAMES) - 1
PART_IDX = {n: i for i, n in enumerate(PART_NAMES)}

SVCH_PIVOTS = {k: np.array(v, dtype='d') for k, v in parts_meta['pivots_cm'].items()}
# Exact SVCh coaxial iron-sight centerline from SVCHWeaponAssets.h / calibration.json in dead-level cm
IRON_REAR_CM = np.array([0.301, 1.507, 12.737], dtype='d')
IRON_FRONT_CM = np.array([0.301, 47.670, 12.737], dtype='d')

# Trigger-locked initial alignment (true 1.00x UE physical scale!)
GUN_OFFSET_CM = np.array([-0.30, 3.17, -6.52], dtype='d')
MODEL_SCALE = 1.00

CAL_FILE = WORK / 'calibration.json'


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
        # SCAR-17 j_bolt max stroke is ~5.35 in (13.6 cm) -> scale to SVCh's exact 7.72 cm stroke (0.568)!
        bolt_travel_scale=0.568,
        ads_eye_relief_cm=11.0,
        ads_z_bias_cm=0.0,
        ads_x_bias_cm=0.0,
        ads_pitch_deg=0.0,
    )
    if CAL_FILE.exists():
        defaults.update(json.loads(CAL_FILE.read_text(encoding='utf8')))
    return defaults


def compute_ads_gun_transform(cam0, body0, mscale, eye_relief=11.0, z_bias=0.0, x_bias=0.0, pitch_deg=0.0):
    """Exact 3-point coaxial ADS alignment placing SVCh folding rear peep aperture & front sight post dead on camera axis."""
    rear = IRON_REAR_CM * mscale
    front = IRON_FRONT_CM * mscale
    cam_pos = cam0[:3, 3]
    cam_r = cam0[:3, 0]
    cam_u = cam0[:3, 1]
    cam_f = -cam0[:3, 2]
    R_ads = np.stack([cam_r, cam_f, cam_u], axis=1)
    sight_v = front - rear
    slope_pitch = -np.arctan2(sight_v[2], max(sight_v[1], 1e-6)) + np.radians(pitch_deg)
    slope_yaw = np.arctan2(sight_v[0], max(sight_v[1], 1e-6))
    R_ads = R_ads @ Rotation.from_euler('xz', [slope_pitch, slope_yaw]).as_matrix()
    rear_world_tgt = cam_pos + cam_f * eye_relief + cam_u * z_bias + cam_r * x_bias
    p_ads = rear_world_tgt - R_ads @ rear
    M_ads = mat(R_ads, p_ads)
    return M_ads @ inv(body0)


def _compute_mag_visibility(clip_key, TIME):
    """Exact SCAR-17 dual-mag retention & speed-drop visibility for SVCh 10-rd & 20-rd mags.
    Returns (T, 4) bool array: [MagA, MagB, ExtMagA, ExtMagB]."""
    T = len(TIME)
    is_xmag = clip_key.startswith('reload_xmag')
    visA = np.ones(T, dtype=bool)
    visB = np.zeros(T, dtype=bool)

    if clip_key == 'reload':
        # SCAR-17 reload_dmr (78f, 2.57s): j_mag2 starts seated (old mag), j_mag1 enters from pouch at f10 (0.33s),
        # old j_mag2 stows down into pouch at f52 (1.73s)!
        visA = (TIME >= 0.32)
        visB = (TIME < 1.72)
    elif clip_key == 'reload_xmag':
        # SCAR-17 reload (78f, 2.57s): j_mag1 starts seated (old mag), j_mag2 enters from pouch at f11 (0.36s),
        # old j_mag1 stows away at f52 (1.73s), then snaps back to seated at f70 (2.33s) while j_mag2 hides!
        visA = (TIME < 1.72) | (TIME >= 2.32)
        visB = (TIME >= 0.35) & (TIME < 2.32)
    elif clip_key in ('reload_empty', 'reload_xmag_empty'):
        # Single-mag free drop at f24..f31 (0.80..1.05s), hides briefly across f31..f33 teleport to pouch!
        visA = ~((TIME >= 1.00) & (TIME < 1.12))
        visB[:] = False
    elif clip_key in ('reload_fast', 'reload_fast_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty'):
        # Pure single-mag Sleight-of-Hand speed drop + fast insert (j_mag1 only; j_mag2 stays offscreen!)
        visA[:] = True
        visB[:] = False

    zeros = np.zeros(T, dtype=bool)
    if is_xmag:
        return np.stack([zeros, zeros, visA, visB], axis=1)
    return np.stack([visA, visB, zeros, zeros], axis=1)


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

    # Canonical SCAR-17 weapon root: tag_sling
    root = b[:, jid['tag_sling']] @ mat(C.T)
    body = root @ mat(p=gun_off)

    # Plan A (2026-12-24): Match SVD's clean 112 deg framing on Tier-1 regular sprint (rigidly keeps hand_l/hand_r 0.000mm locked!)
    if clip.key in ('sprint_in', 'sprint_loop', 'sprint_out'):
        u_sp = np.clip(TIME[1:] / max(clip.duration, 1e-6), 0.0, 1.0)
        if clip.key == 'sprint_in':
            w_sp = quintic(u_sp)
        elif clip.key == 'sprint_out':
            w_sp = 1.0 - quintic(u_sp)
        else:
            w_sp = np.ones_like(u_sp)
        dp_sp = np.array([1.4, -1.6, -1.0], dtype='d')[None, :] * w_sp[:, None]
        cam_set = {'tag_camera', 'tag_cambone', 'tag_player', 'tag_playerhelmet', 'tag_view', 'tag_origin', 'tag_camera_scripted'}
        for j, n in enumerate(names):
            if n not in cam_set:
                b[1:, j, :3, 3] = b[1:, j, :3, 3] + dp_sp
        root = b[:, jid['tag_sling']] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Reuse approved SVD MW19 high-ready (+77.6 deg barrel-up) tactical super-sprint trajectory rigidly onto SVCh,
    # plus Plan A SVD-matched framing shift (+1.8 right, -3.5 back, -5.2 down cm) so gun/hand height aligns 1:1 with SVD!
    if clip.key in ('super_sprint_in', 'super_sprint_loop', 'super_sprint_out'):
        svd_dir = PRJ / 'Work/SVD_MW19_GMod_20261222/Animation/Poses'
        svd_id0 = np.load(svd_dir / 'idle.npz')['actors'][0].astype('d')
        svd_ss  = np.load(svd_dir / f'{clip.key}.npz')
        svd_t   = svd_ss['t'].astype('d')
        svd_act = svd_ss['actors'].astype('d')
        # Sample SVD weapon & camera delta relative to SVD idle[0] at normalized times u in [0, 1]
        u_norm = np.clip(TIME[1:] / max(clip.duration, 1e-6), 0.0, 1.0)
        u_q = u_norm * float(svd_t[-1])
        idx0 = np.clip(np.searchsorted(svd_t, u_q, side='right') - 1, 0, len(svd_t) - 1)
        idx1 = np.minimum(idx0 + 1, len(svd_t) - 1)
        dt_s = np.maximum(svd_t[idx1] - svd_t[idx0], 1e-9)
        frac = np.where(idx1 > idx0, (u_q - svd_t[idx0]) / dt_s, 0.0)

        def _interp_se3(M_seq):
            pA, pB = M_seq[idx0, :3, 3], M_seq[idx1, :3, 3]
            p_i = pA * (1.0 - frac[:, None]) + pB * frac[:, None]
            R_i = turn(M_seq[idx0, :3, :3], M_seq[idx1, :3, :3], frac)
            return mat(R_i, p_i)

        svd_wpn_t = _interp_se3(svd_act[:, 0])
        svd_cam_t = _interp_se3(svd_act[:, -1])
        # Weapon delta in world space (around idle[0] gun pose -> raises barrel cleanly +77.6 deg up-left!)
        M_delta_wpn = svd_wpn_t @ inv(svd_id0[0])
        if clip.key == 'super_sprint_in':
            w_fr = quintic(u_norm)
        elif clip.key == 'super_sprint_out':
            w_fr = 1.0 - quintic(u_norm)
        else:
            w_fr = np.ones_like(u_norm)
        dp_fr = np.array([1.8, -3.5, -5.2], dtype='d')[None, :] * w_fr[:, None]
        M_delta_wpn = mat(p=dp_fr) @ M_delta_wpn
        # Weapon & grip hand follow M_delta_wpn rigidly from idle[0]; right shoulder/elbow are rebuilt anatomically in super_sprint_arm.py!
        M_delta_cam = svd_cam_t @ inv(svd_id0[-1])
        cam_set = {'tag_camera', 'tag_cambone', 'tag_player', 'tag_playerhelmet', 'tag_view', 'tag_origin', 'tag_camera_scripted'}
        for j, n in enumerate(names):
            if n not in cam_set:
                b[1:, j] = M_delta_wpn @ b[0:1, j]
        cam[1:] = M_delta_cam @ cam[0:1]
        root = b[:, jid['tag_sling']] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Analytical 3-point coaxial iron-sight ADS alignment for aim_idle / ads_in / ads_out / fire_ads
    if clip.key in ('aim_idle', 'ads_in', 'ads_out', 'fire_ads'):
        T_ads_delta = compute_ads_gun_transform(
            cam[0], body[0], mscale,
            eye_relief=float(cal.get('ads_eye_relief_cm', 11.0)),
            z_bias=float(cal.get('ads_z_bias_cm', 0.0)),
            x_bias=float(cal.get('ads_x_bias_cm', 0.0)),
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
        cam_set = {'tag_camera', 'tag_cambone', 'tag_player', 'tag_playerhelmet', 'tag_view', 'tag_origin', 'tag_camera_scripted'}
        for j, n in enumerate(names):
            if n not in cam_set:
                b[:, j] = sh_w @ b[:, j]
        root = b[:, jid['tag_sling']] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Rigidly lock anchored grip hands to WPN_root so breathing/recoil/locomotion have 0.000 cm slip!
    anchor_ri = clip.key in ('idle', 'aim_idle', 'ads_in', 'ads_out', 'fire', 'fire_ads', 'fire_sup', 'fire_project_snd', 'fire_last',
                             'walk_loop', 'jog_loop', 'jog_out', 'sprint_in', 'sprint_loop', 'sprint_out',
                             'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
                             'reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
                             'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty')
    anchor_le = clip.key in ('idle', 'aim_idle', 'ads_in', 'ads_out', 'fire', 'fire_ads', 'fire_sup', 'fire_project_snd', 'fire_last',
                             'walk_loop', 'jog_loop', 'jog_out', 'sprint_in', 'sprint_loop', 'sprint_out')

    for do_anc, side in [(anchor_ri, 'ri'), (anchor_le, 'le')]:
        if not do_anc:
            continue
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
        raw_gw = 1.0 - smooth(0.8, 5.0, err_p + 3.8 * err_r)
        if T1 > 4:
            gw_smooth = raw_gw.copy()
            gw_smooth[1:] = gaussian_filter1d(raw_gw[1:], 1.2, mode='nearest')
            if raw_gw[1] > 0.999:
                gw_smooth[1] = 1.0
            if raw_gw[-1] > 0.999:
                gw_smooth[-1] = 1.0
            grip_w = gw_smooth
        else:
            grip_w = raw_gw
        grip_weights.append(grip_w.copy())

        jh = idx('hand')
        R_hand = w_src[:, :3, :3] @ R_ALIGN[jh]
        off_gun = np.array(cal['left_hand_grip_off' if side == 'l' else 'right_hand_grip_off'], dtype='d')
        w_pos = w_src[:, :3, 3] + mv(body[:, :3, :3], off_gun) * grip_w[:, None]

        eul_deg = np.array(cal.get('left_hand_euler_deg' if side == 'l' else 'right_hand_euler_deg', [0.0, 0.0, 0.0]), dtype='d')
        has_hand_eul = np.linalg.norm(eul_deg) > 1e-4
        if has_hand_eul:
            eul_rad = np.radians(eul_deg)[None, :] * grip_w[:, None]
            R_gun_eul = Rotation.from_euler('xyz', eul_rad).as_matrix()
            R_world_adj = body[:, :3, :3] @ R_gun_eul @ body[:, :3, :3].swapaxes(-1, -2)
        else:
            R_world_adj = None

        jc = idx('clavicle'); ju = idx('upperarm'); jl = idx('lowerarm')
        c_pos = src_m('clavicle')[:, :3, 3]
        u_pos = src_m('upperarm')[:, :3, 3]
        e_pole = src_m('lowerarm')[:, :3, 3]

        L_ua = L_V9[f'lowerarm_{side}']
        L_la = L_V9[f'hand_{side}']
        d_sw = norm(w_pos - u_pos)
        overflow = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
        u_pos_eff = u_pos + unit(w_pos - u_pos) * overflow[:, None]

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

        # Four fingers (Zero-twist fixed-bone-length Swing-FK)
        for digit, key in [(1, 'index'), (2, 'middle'), (3, 'ring'), (4, 'pinky')]:
            skey = 'mid' if key == 'middle' else key
            s1 = b[:, jid[f'j_{skey}_{sside}_1']]
            s2 = b[:, jid[f'j_{skey}_{sside}_2']]
            s3 = b[:, jid[f'j_{skey}_{sside}_3']]
            tip_name = f'j_{skey}_{sside}_4'
            dir1 = unit(s2[:, :3, 3] - s1[:, :3, 3])
            dir2 = unit(s3[:, :3, 3] - s2[:, :3, 3])
            dir3 = unit(b[:, jid[tip_name], :3, 3] - s3[:, :3, 3]) if tip_name in jid else unit(s3[:, :3, 0])

            vb0 = b[:, jid[f'valvebiped.bip01_{side}_finger{digit}']]
            vb1 = b[:, jid[f'valvebiped.bip01_{side}_finger{digit}1']]
            vb2 = b[:, jid[f'valvebiped.bip01_{side}_finger{digit}2']]
            v_w = 0.12 if (side == 'r' and key == 'index') else 0.20
            dir1 = unit((1.0 - v_w) * dir1 + v_w * unit(vb1[:, :3, 3] - vb0[:, :3, 3]))
            dir2 = unit((1.0 - v_w) * dir2 + v_w * unit(vb2[:, :3, 3] - vb1[:, :3, 3]))

            j1 = idx(f'{key}_01'); jm = idx(f'{key}_metacarpal')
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
            dst[:, j1, :3, 3] = p1; dst[:, j1, :3, :3] = R1

            j2 = idx(f'{key}_02')
            p2 = p1 + R1[:, :, 1] * L_V9[f'{key}_02_{side}']
            d2_loc = mv(R1.swapaxes(-1, -2), dir2)
            flex2 = np.clip(np.arctan2(-d2_loc[:, 0], d2_loc[:, 1]), np.radians(6.0), np.radians(102.0))
            R2 = R1 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), flex2], axis=-1)).as_matrix()
            dst[:, j2, :3, 3] = p2; dst[:, j2, :3, :3] = R2

            j3 = idx(f'{key}_03')
            p3 = p2 + R2[:, :, 1] * L_V9[f'{key}_03_{side}']
            d3_loc = mv(R2.swapaxes(-1, -2), dir3)
            flex3 = np.clip(np.arctan2(-d3_loc[:, 0], d3_loc[:, 1]), np.radians(5.0), np.radians(72.0))
            flex3 = np.minimum(flex3, np.maximum(np.radians(22.0), 0.88 * flex2 + np.radians(14.0)))
            R3 = R2 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), flex3], axis=-1)).as_matrix()
            dst[:, j3, :3, 3] = p3; dst[:, j3, :3, :3] = R3

        # Thumb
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
        dst[:, jt1, :3, 3] = pt1; dst[:, jt1, :3, :3] = Rt1

        pt2 = pt1 + Rt1[:, :, 1] * L_V9[f'thumb_02_{side}']
        R_t2_par = V9_PAR_ROT[f'thumb_02_{side}']
        th_t2_rest = float(np.arctan2(-R_t2_par[0, 1], R_t2_par[1, 1]))
        R_t2_zero = Rt1 @ Rotation.from_rotvec(np.array([0.0, 0.0, -th_t2_rest])).as_matrix() @ R_t2_par
        td2_loc = mv(R_t2_zero.swapaxes(-1, -2), tdir2)
        tflex2 = np.clip(np.arctan2(-td2_loc[:, 0], td2_loc[:, 1]), np.radians(8.0), np.radians(48.0))
        tsplay2 = np.clip(np.arctan2(td2_loc[:, 2], np.hypot(td2_loc[:, 0], td2_loc[:, 1])), np.radians(-6.0), np.radians(6.0))
        Rt2 = R_t2_zero @ Rotation.from_euler('zxy', np.stack([tflex2, tsplay2, np.zeros(T1)], axis=-1)).as_matrix()
        dst[:, jt2, :3, 3] = pt2; dst[:, jt2, :3, :3] = Rt2

        pt3 = pt2 + Rt2[:, :, 1] * L_V9[f'thumb_03_{side}']
        td3_loc = mv(Rt2.swapaxes(-1, -2), tdir3)
        tflex3 = np.clip(np.arctan2(-td3_loc[:, 0], td3_loc[:, 1]), np.radians(4.0), np.radians(48.0))
        Rt3 = Rt2 @ Rotation.from_rotvec(np.stack([np.zeros(T1), np.zeros(T1), tflex3], axis=-1)).as_matrix()
        dst[:, jt3, :3, 3] = pt3; dst[:, jt3, :3, :3] = Rt3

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

        if side == 'r' and clip.key in ('fire', 'fire_ads', 'fire_sup', 'fire_project_snd', 'fire_last'):
            tr_f = smooth(0.0, 0.015, TIME) * (1.0 - smooth(0.05, 0.14, TIME)) * grip_w
            apply_finger_flex(dst, 'r', 'index', [5.0, 10.0, 8.0, 0.0], tr_f)

    # -----------------------------------------------------------------------
    # SVCh 7 Articulated Mechanisms
    # -----------------------------------------------------------------------
    inv_root = inv(root)
    inv_root0 = inv(root[0])

    def gun_delta(src_bone):
        rel0 = inv_root0 @ b[0, jid[src_bone]]
        rel_t = inv_root @ b[:, jid[src_bone]]
        dp = rel_t[:, :3, 3] - rel0[:3, 3]
        dr = rel_t[:, :3, :3] @ rel0[:3, :3].T
        return dp, dr

    # 1. SVCh Bolt Carrier + LEFT-Side Straight-Pull Charging Handle (exact 7.72 cm stroke!)
    dp_bolt_raw, _ = gun_delta('j_bolt')
    bolt_y = np.clip(dp_bolt_raw[:, 1] * float(cal.get('bolt_travel_scale', 0.568)), -7.72, 0.05)
    if clip.key == 'fire_last':
        # Lock bolt back at -7.72 cm after firing blowback peak!
        pk = int(np.argmin(bolt_y[1:])) + 1
        bolt_y[pk:] = -7.72
    elif clip.key not in ('draw_first', 'fire', 'fire_ads', 'fire_sup', 'fire_project_snd',
                          'reload_empty', 'reload_fast_empty', 'reload_xmag_empty', 'reload_xmag_fast_empty'):
        bolt_y[:] = 0.0
    bolt_dp = np.zeros((T1, 3), dtype='d'); bolt_dp[:, 1] = bolt_y
    bolt_m = body @ mat(p=bolt_dp)

    # 2. SVCh Trigger shoe (14 deg crisp pull on fire)
    tr_ang = np.zeros(T1, dtype='d')
    if clip.key in ('fire', 'fire_ads', 'fire_sup', 'fire_project_snd', 'fire_last'):
        tr_ang = 14.0 * smooth(0.0, 0.015, TIME) * (1.0 - smooth(0.05, 0.14, TIME))
    dr_tr = Rotation.from_rotvec(np.stack([np.radians(tr_ang), np.zeros(T1), np.zeros(T1)], axis=-1)).as_matrix()
    piv_tr = SVCH_PIVOTS['SVCH_Trigger'] * mscale
    trig_m = body @ mat(dr_tr, piv_tr - mv(dr_tr, piv_tr))

    # 3. Dual 10-rd & 20-rd Magazines (both j_mag1 & j_mag2 reference j_mag1 idle seated pose!)
    def rigid_prop(src_bone, ref_bone='j_mag1'):
        m_t = b[:, jid[src_bone]]
        m_0 = b[0, jid[ref_bone]]
        return m_t @ inv(m_0) @ body[0]

    mag_a = rigid_prop('j_mag1', 'j_mag1')
    mag_b = rigid_prop('j_mag2', 'j_mag1')
    ext_a = mag_a.copy()
    ext_b = mag_b.copy()

    vis_parts = _compute_mag_visibility(clip.key, TIME)

    actors = [body, bolt_m, trig_m, mag_a, mag_b, ext_a, ext_b, cam]
    return dst[1:], np.stack(actors, 1)[1:], desc, np.stack(grip_weights, 1)[1:], vis_parts[1:]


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
