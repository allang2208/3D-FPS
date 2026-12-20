"""Oden R6 transfer using the project V9 open-bind hand solver and source-local animation layers."""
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
parts_meta = {}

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
    z = np.clip((t - a) / (b - a), 0.0, 1.0)
    return z * z * (3.0 - 2.0 * z)

def win(f, u, v, w, x):
    return smooth(u, v, f) * (1.0 - smooth(w, x, f))

def build_ortho(fwd, ref_vec):
    y = unit(fwd)
    z = ref_vec - np.sum(ref_vec * y, axis=-1, keepdims=True) * y
    z = unit(z)
    x = unit(np.cross(y, z))
    return np.stack([x, y, z], axis=-1)

# ---------------------------------------------------------------------------
# Coordinate & scale constants (calibrated dynamically in calibration.json)
# ---------------------------------------------------------------------------
C = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
CAM = np.array([[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]])
S = 2.42
MODEL_SCALE = 1.0
GUN_OFFSET_CM = np.array([0.034, 30.83, 12.35])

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
# Source clip & additive layer composer (dynamic record IDs for v_asierra12.mdl)
# ---------------------------------------------------------------------------
sdata = json.loads((WORK / 'source.json').read_text(encoding='utf8'))
seqs = sdata['sequences']
names = sdata['names']
idsrc = {n: i for i, n in enumerate(names)}
src_parents = np.array(sdata['parents'])

def principal(name, slot=0):
    return seqs[name]['records'][slot]['record']

REC_IDLE = principal('idle', 0)
REC_IDLE_ACTIVE = principal('a_idle_active', 0)
REC_AIM_OFFSET = principal('aim_offset', 1)
REC_JOG_OFFSET = principal('jog_offset', 1)
REC_SPRINT_OFFSET = principal('sprint_offset', 1)
REC_WALK_TO_SS = principal('a_walk_to_super_sprint', 0)

@lru_cache(maxsize=64)
def track(i):
    x = np.load(WORK / 'native' / f'{i}.npz')
    return x['p'].astype('d'), x['q'].astype('d'), x['weight'].astype('d')

def local(i):
    p, q, w = track(i)
    return p, mats(q), w

def weighted(dr, f):
    rv = Rotation.from_matrix(dr.reshape(-1, 3, 3)).as_rotvec().reshape(dr.shape[:-1])
    return Rotation.from_rotvec((rv * f[..., None]).reshape(-1, 3)).as_matrix().reshape(dr.shape)

def apply_layer(p, r, i, frac=1.0, indexer=None, subtract_first=False):
    dp, dr, weight = local(i)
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
    s = np.asarray(frac).reshape(-1, 1) * weight[None, :]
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
            # A rapid melee sweep is continuous. Only magazine stow teleports step.
            self.jump = (np.linalg.norm(np.diff(self.p, axis=0), axis=-1) > 18.0) & np.isin(names,['j_mag1','j_mag2'])[None]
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

idle_base_clip = Clip(*track(REC_IDLE)[:2], fps=30.0)
basepose = idle_base_clip.sample([0.0])

def make_clip(key):
    aim = key.endswith('_ads')
    base_key = key.removesuffix('_ads')
    label = base_key
    if label == 'aim_idle':
        label = 'aim_offset'

    row = seqs[label]
    slot = int(aim) if aim and len(row["records"]) > 1 else 0
    num = principal(label, slot)
    speed = row['records'][slot]['fps']
    links = []

    def overlay(p, r, idx, amt=1.0, fixed=False, sub0=False, indexer=None):
        links.append(idx)
        ix = indexer if indexer is not None else ([0] if fixed else None)
        return apply_layer(p, r, idx, amt, ix, subtract_first=sub0)

    neutral_p, neutral_r, _ = local(REC_IDLE)
    p0 = neutral_p[:1]; r0 = neutral_r[:1]

    if label == 'idle':
        p, r = overlay(p0, r0, REC_IDLE_ACTIVE)
        speed = 30.0
        num = REC_IDLE
    elif label in ('grip_ang_offset','grip_vert_offset','grip_vert_good_offset','firemode_offset'):
        num = principal(label,1)
        p,r = overlay(p0,r0,num,fixed=True)
        p=np.repeat(p[:1],31,0);r=np.repeat(r[:1],31,0)
        speed=30.
    elif label == 'aim_offset':
        p, r = overlay(p0, r0, REC_AIM_OFFSET, fixed=True)
        p = np.repeat(p[:1], 91, 0); r = np.repeat(r[:1], 91, 0)
        dp_b, dr_b, wb = local(REC_IDLE_ACTIVE)
        env = 0.28 * (0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(91) / 90.0))
        s = env[:, None] * wb[None, :]
        p = p + dp_b[:91] * s[..., None]
        r = r @ weighted(dr_b[:91], s)
        links.append(REC_IDLE_ACTIVE)
        speed = 30.0
        num = REC_AIM_OFFSET
    elif label in ('walk_loop', 'jog_loop', 'sprint_loop', 'super_sprint_loop', 'freefall_loop'):
        num = principal(label, 1)
        speed = row['records'][1]['fps']
        p, r = p0.copy(), r0.copy()
        if label == 'jog_loop':
            p, r = overlay(p, r, REC_JOG_OFFSET, fixed=True)
            p, r = overlay(p, r, num)
        elif label == 'sprint_loop':
            p, r = overlay(p, r, REC_SPRINT_OFFSET, fixed=True)
            p, r = overlay(p, r, num)
        elif label == 'super_sprint_loop':
            p, r = overlay(p, r, REC_WALK_TO_SS, indexer=[-1])
            p, r = overlay(p, r, num, sub0=True)
        else:
            p, r = overlay(p, r, num)
    elif label in ('sprint_in', 'sprint_out', 'super_sprint_in', 'super_sprint_out', 'jump', 'jump_land', 'jog_out'):
        layer = next(l['sequence'] for l in row['layers'] if l['sequence'].startswith('a_'))
        idx = principal(layer)
        p, r = overlay(p0, r0, idx)
        speed = seqs[layer]['records'][0]['fps']
        if label == 'jump':
            speed = 15.0
    else:
        p, r, _ = local(num)
        if label == 'fire':
            speed = 60.0
        else:
            lua_rate = next((a['rate'] for a in sdata['actions'] if label in a['targets'] and a['rate']), None)
            if lua_rate:
                speed = lua_rate
        if aim:
            p, r = overlay(p, r, REC_AIM_OFFSET, fixed=True)

    # The native last-shot take is a separate MDL option; the SWEP binds Fire_Last to fire.
    if label=='super_sprint_out':
        # Resolve the short left-arm offset between the final loop sample
        # and the exit take in parent-local space, leaving the recatch intact.
        enter_p,enter_r=apply_layer(p0,r0,REC_WALK_TO_SS,indexer=[-1])
        w=1.-smooth(0.,4.,np.arange(len(p)))
        p=p+(enter_p-p[:1])*w[:,None,None]
        r=r @ weighted(np.broadcast_to(r[:1].swapaxes(-1,-2)@enter_r,r.shape),np.broadcast_to(w[:,None],r.shape[:-2]))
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

# ---------------------------------------------------------------------------
# Anatomical finger helpers (NightjarFingers_R4 + Thumb_R12)
# ---------------------------------------------------------------------------
def chain_ids(digit, side):
    return [bidx[f'{digit}_0{j}_{side}'] for j in (1, 2, 3)]

def hinge_z(R_parent, R_par_rot, ray, min_deg=-3.0, max_deg=105.0, override_theta_rad=None):
    if override_theta_rad is None:
        d_loc = mv(R_parent.swapaxes(-1, -2), unit(ray))
        theta = np.arctan2(-d_loc[:, 0], d_loc[:, 1])
    else:
        theta = np.asarray(override_theta_rad, dtype='d')
    theta = np.clip(theta, np.radians(min_deg), np.radians(max_deg))
    theta_rest = float(np.arctan2(-R_par_rot[0, 1], R_par_rot[1, 1]))
    dtheta = theta - theta_rest
    zeros = np.zeros_like(dtheta)
    R_dz = Rotation.from_rotvec(np.stack([zeros, zeros, dtheta], axis=-1)).as_matrix()
    return R_parent @ R_dz @ R_par_rot

def mcp_swing(R_base, ray, max_splay_deg=24.0):
    R_sw = pivot(R_base, ray)
    R_rel = R_base.swapaxes(-1, -2) @ R_sw
    e = Rotation.from_matrix(R_rel.reshape(-1, 3, 3)).as_euler('yxz').reshape(R_rel.shape[:-2] + (3,))
    e[:, 0] = 0.0
    lim = np.radians(max_splay_deg)
    e[:, 1] = np.clip(e[:, 1], -lim, lim)
    R_clean = Rotation.from_euler('yxz', e.reshape(-1, 3)).as_matrix().reshape(R_rel.shape)
    return R_base @ R_clean

def solve_inspect_index_planar(dst_row_parent, R_par_rot_01, R_par_rot_02, R_par_rot_03,
                               L12, L23, pt_loc, p_gun, inv_gun, clear_x=2.85):
    """Strict 1-DOF planar PIP/DIP hinge for ASH12 inspect right index finger (clears ASH12 receiver + fire selector)."""
    N = len(p_gun)
    out = np.zeros((N, 3, 4, 4), dtype='d')
    out[:, :, 3, 3] = 1.0

    mcp_m = dst_row_parent @ V9_PAR_LOCAL['index_01_r']
    p1_w = mcp_m[:, :3, 3]
    R_base_1 = mcp_m[:, :3, :3]

    d1_loc = unit(pt_loc[:, 1] - pt_loc[:, 0])
    d2_loc = unit(pt_loc[:, 2] - pt_loc[:, 1])
    d3_loc = unit(pt_loc[:, 3] - pt_loc[:, 2])
    d1_w = mv(p_gun[:, :3, :3], d1_loc)
    d2_w = mv(p_gun[:, :3, :3], d2_loc)
    d3_w = mv(p_gun[:, :3, :3], d3_loc)

    R1 = mcp_swing(R_base_1, d1_w, max_splay_deg=18.0)
    d2_in_1 = mv(R1.swapaxes(-1, -2), d2_w)
    th2 = np.clip(np.arctan2(-d2_in_1[:, 0], d2_in_1[:, 1]), np.radians(10.0), np.radians(24.0))
    R2_tmp = hinge_z(R1, R_par_rot_02, d2_w, override_theta_rad=th2)
    d3_in_2 = mv(R2_tmp.swapaxes(-1, -2), d3_w)
    th3 = np.clip(np.arctan2(-d3_in_2[:, 0], d3_in_2[:, 1]), np.radians(8.0), np.radians(18.0))

    mcp_backoff = np.zeros(N, dtype='d')
    for _ in range(12):
        R_z1 = Rotation.from_rotvec(np.stack([np.zeros(N), np.zeros(N), -mcp_backoff], axis=-1)).as_matrix()
        R1_cur = R1 @ R_z1
        p2_w = p1_w + R1_cur[:, :, 1] * L12
        R2_cur = hinge_z(R1_cur, R_par_rot_02, d2_w, override_theta_rad=th2)
        p3_w = p2_w + R2_cur[:, :, 1] * L23
        R3_cur = hinge_z(R2_cur, R_par_rot_03, d3_w, override_theta_rad=th3)
        tip_w = p3_w + R3_cur[:, :, 1] * 2.15

        p3_g = mv(inv_gun[:, :3, :3], p3_w - p_gun[:, :3, 3])
        tip_g = mv(inv_gun[:, :3, :3], tip_w - p_gun[:, :3, 3])
        # ASH12 receiver + fire selector right wall zone: Y in [-3.5, 16.0], Z in [-1.5, 7.5]
        in_zone = (tip_g[:, 1] > -3.5) & (tip_g[:, 1] < 16.0) & (tip_g[:, 2] > -1.5) & (tip_g[:, 2] < 7.5)
        deficit = np.where(in_zone, np.maximum(clear_x - tip_g[:, 0], (clear_x + 0.12) - p3_g[:, 0]), 0.0)
        if np.max(deficit) <= 0.01:
            break
        need = deficit > 0.01
        can_relax = need & (th2 > np.radians(7.0))
        th2 = np.where(can_relax, np.maximum(np.radians(6.0), th2 - np.radians(3.5)), th2)
        th3 = np.where(can_relax, np.maximum(np.radians(5.0), th3 - np.radians(2.5)), th3)
        still_need = need & (~can_relax)
        mcp_backoff = np.where(still_need, np.minimum(np.radians(20.0), mcp_backoff + np.radians(2.0)), mcp_backoff)

    R_z1 = Rotation.from_rotvec(np.stack([np.zeros(N), np.zeros(N), -mcp_backoff], axis=-1)).as_matrix()
    R1_fin = R1 @ R_z1
    p2_w = p1_w + R1_fin[:, :, 1] * L12
    R2_fin = hinge_z(R1_fin, R_par_rot_02, d2_w, override_theta_rad=th2)
    p3_w = p2_w + R2_fin[:, :, 1] * L23
    R3_fin = hinge_z(R2_fin, R_par_rot_03, d3_w, override_theta_rad=th3)

    out[:, 0, :3, :3] = R1_fin; out[:, 0, :3, 3] = p1_w
    out[:, 1, :3, :3] = R2_fin; out[:, 1, :3, 3] = p2_w
    out[:, 2, :3, :3] = R3_fin; out[:, 2, :3, 3] = p3_w
    return out

def enforce_blend(a, b, t):
    r = a.copy()
    for j in range(a.shape[1]):
        r[:, j, :3, :3] = turn(a[:, j, :3, :3], b[:, j, :3, :3], t)
        r[:, j, :3, 3] = a[:, j, :3, 3] + (b[:, j, :3, 3] - a[:, j, :3, 3]) * t[:, None]
    for j in range(2):
        D = a[:, j + 1, :3, 3] - a[:, j, :3, 3]
        D0 = b[:, j + 1, :3, 3] - b[:, j, :3, 3]
        edge = unit(unit(D) + (unit(D0) - unit(D)) * t[:, None])
        r[:, j + 1, :3, 3] = r[:, j, :3, 3] + edge * norm(D)[:, None]
        cur = r[:, j, :3, :3]
        r[:, j, :3, :3] = turn(cur, pivot(cur, edge), t)
    return r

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
# ASH12 mechanism & V9 hand retargeting
# ---------------------------------------------------------------------------
PART_NAMES=['WPN_root','WPN_ChargingHandle','WPN_bolt','WPN_MagRelease','WPN_Trigger','WPN_SOCKET_Magazine','ASH12_MagazineB','Camera','WPN_FireSelector']
ASH12_PIVOTS={k:np.array(v,dtype=float) for k,v in zip(PART_NAMES,[
[0,11.34,-15.32],[2.4,20.3,-5.5],[0,-8,-9], [0,-11.6,-15.5],[0,14.6,-12.7],[0,-6.77,-17.56],[0,-6.77,-17.56],[0,0,0],[0,10,-12]])}

CAL_FILE = WORK / 'calibration.json'
def load_cal():
    defaults = dict(
        gun_offset_cm=GUN_OFFSET_CM.tolist(),
        model_scale=MODEL_SCALE,
        # Rear-sight space (cm): +X right, +Y forward, +Z up.
        left_hand_grip_off=[-0.28, 0.0, -0.20],
        left_hand_euler_deg=[0.0, 0.0, 0.0],
        right_hand_grip_off=[0.16, 0.28, 0.05],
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
        variant="OT",
        capacity=20,
        bolt_travel_scale=0.58,
        selector_rot_scale=1.0,
        magrel_rot_scale=0.85,
        # ADS camera-space micro-alignment (applied smoothly on aim_idle / ads_in / ads_out / fire_ads)
        ads_gun_shift_cm=[0.0, 2.0, -1.40],
        inspect_index_clear_x=2.85,
    )
    if CAL_FILE.exists():
        defaults.update(json.loads(CAL_FILE.read_text(encoding='utf8')))
    return defaults

def mag_is_visible(body_m, mag_m):
    delta = inv(body_m) @ mag_m
    seat = mv(delta[..., :3, :3], np.array([0.,-5.7,-11.4])) + delta[..., :3, 3]
    return norm(seat - np.array([0.,-5.7,-11.4])) < 82.

def get_clip(clip, times, cal_override=None):
    cal = load_cal()
    if cal_override:
        cal.update(cal_override)
    v = cal['variant']
    cal['ads_gun_shift_cm'] = [0.0, 2.0, {'OT':0.40, 'EX':-1.18, 'RL':-1.34}[v]]
    cal['left_hand_grip_off']={'OT':[-.46,-3.7,-.38],'EX':[-.44,-3.66,-.69],'RL':[-.44,-3.58,-.60]}[v]
    cal['right_hand_grip_off']={'OT':[.12,-1.07,.25],'EX':[.37,-.82,.20],'RL':[.46,-.80,.12]}[v]
    cal['left_grip_flex'].update(thumb=[4.,2.,0.],index=[-2.,3.,1.],ring=[3.,6.,2.],pinky=[2.,6.,4.])
    cal['right_grip_flex'].update(thumb=[5.,3.,2.],middle=[4.,4.,2.],ring=[5.,5.,2.],pinky=[5.,5.,2.])
    gun_off = np.array(cal['gun_offset_cm'], dtype='d')
    mscale = float(cal['model_scale'])

    p = np.concatenate((basepose, clip.sample(times)))
    TIME = np.r_[0.0, times]
    cam = camframe(p[:, idsrc['tag_camera']]) @ mat(p=np.array([0.,1.8,7.0]))
    b = basis(p)
    jid = idsrc
    desc = {n: lookup(n) for n in bones}

    root = b[:, jid['tag_sling']] @ mat(C.T)
    # Apply subtle ADS sight-line alignment smoothly if configured
    ads_shift = np.array(cal.get('ads_gun_shift_cm', [0.0, 0.0, 0.0]), dtype='d')
    if np.linalg.norm(ads_shift) > 1e-6 and (clip.label == 'aim_offset' or clip.key.endswith('_ads') or clip.label in ('ads_in', 'ads_out')):
        if clip.label == 'aim_offset' or clip.key.endswith('_ads'):
            aw = np.ones(len(TIME), dtype='d'); aw[0] = 0.0
        elif clip.label == 'ads_in':
            aw = smooth(0.0, max(clip.duration, 1e-4), TIME); aw[0] = 0.0
        else:
            aw = 1.0 - smooth(0.0, max(clip.duration, 1e-4), TIME); aw[0] = 0.0
        shift_b = mat(p=ads_shift[None, :] * aw[:, None])
        root = root @ shift_b
        # Keep hands rigidly following root shift during ADS alignment!
        sh_w = (root @ inv(b[:, jid['tag_sling']] @ mat(C.T)))
        # Keep the independent props and mechanical axes in this same basis.
        b = sh_w[:,None] @ b

    body = root @ mat(p=gun_off)

    # Rigidly lock anchored grip hands to WPN_root so additive layers / breathing never detach hands from rifle!
    anchor_sides = ()
    if clip.label in ('idle', 'aim_offset', 'ads_in', 'ads_out', 'fire', 'fire_last', 'draw', 'holster',
                      'walk_loop', 'jog_loop', 'jog_out', 'sprint_in', 'sprint_loop', 'sprint_out',
                      'jump', 'jump_land', 'freefall_loop'):
        anchor_sides = ('ri', 'le')
    elif clip.label in ('super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
                        'inspect'):
        anchor_sides = ('ri',)
    elif clip.label in ('draw_first', 'semi_on', 'semi_off') or clip.label.startswith('reload'):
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

    # Pre-compute dual magazines (BOTH reference j_mag1 idle seated pose so dual-mag swaps align to 0.00 mm!)
    def rigid_prop(src_bone, ref_bone=None):
        m_t = b[:, jid[src_bone]]
        m_0 = b[0, jid[ref_bone or src_bone]]
        return m_t @ inv(m_0) @ body[0]

    mag_a = rigid_prop('j_mag1', 'j_mag1')
    mag_b = rigid_prop('j_mag2', 'j_mag1')

    # Copy the true source magazine swap (mag1 recycles out of view) onto two editable props.
    # Preserve a separate hidden track for the inactive magazine.
    if clip.label.startswith("reload"):
        cut = {"reload": 1.17, "reload_empty": 1.18,
               "reload_fast": 0.67, "reload_empty_fast": 0.67}[clip.label]
        swap = TIME > cut
        mag_a[swap], mag_b[swap] = mag_b[swap].copy(), mag_a[swap].copy()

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

        # Hand and mag move as a pair at the rear of this bullpup. A longer
        # shell moves the palm down the magazine, never the feed lips.
        if side == 'r' and clip.label.startswith('reload'):
            fast = clip.label.endswith('_fast')
            empty = '_empty' in clip.label
            g = win(TIME, .075, .25, 1.20, 1.48) if fast else win(TIME,.17,.36,2.05,2.32)
            radial = {'OT':0.0, 'EX':0.55, 'RL':0.46}[cal['variant']]
            # A stowed source mag can spin far behind the camera. Apply its
            # size correction only while close to the moving hand.
            mag_m = np.where((TIME > (.67 if fast else 1.17))[:,None,None],mag_b,mag_a)
            mag_rot = mag_m[:,:3,:3]
            mag_center = mag_m[:,:3,3]+mv(mag_rot,np.array([0.,-5.,-20.]))
            g *= 1.-smooth(17.,28.,norm(w_src[:,:3,3]-mag_center))
            delta = np.array([radial,0.,-1.20 if cal['capacity']==30 else 0.])
            w_pos += mv(mag_rot,delta) * g[:,None]
        if side == 'r' and clip.label in ('draw_first','reload_empty','reload_empty_fast'):
            frame = TIME*clip.playback
            take = {'draw_first':0., 'reload_empty':55., 'reload_empty_fast':33.}[clip.label]
            latch = win(frame-take, 11.,17.,28.,35.)
            raw = (inv(root) @ b[:,jid['j_charginghandle_grip']])[:,:3,3]
            axis = np.clip(raw[:,1]-raw[0,1],-18.,0.)
            target = np.array({'OT':[2.4,21.4,-5.25], 'EX':[2.65,20.55,-4.05],
                               'RL':[4.85,20.50,-5.9]}[cal['variant']])
            correction = target + gun_off - raw
            correction[:,1] += axis * cal['bolt_travel_scale']
            w_pos += mv(body[:,:3,:3],correction) * latch[:,None]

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

        # 6. Apply Tight-Grip finger flexion smoothly weighted by grip_w
        flex_cfg = cal['left_grip_flex' if side == 'l' else 'right_grip_flex']
        for dig_name, deg_tup in flex_cfg.items():
            apply_finger_flex(dst, side, dig_name, deg_tup, grip_w)

    # 7. Strict 1-DOF planar PIP/DIP hinge for right index finger in inspect (clears ASH12 receiver + fire selector)
    if clip.label == 'inspect':
        js_ir = chain_ids('index', 'r')
        jm_ir = bidx['index_metacarpal_r']
        env = win(TIME, 0.08, 0.28, clip.duration - 0.50, clip.duration - 0.20)
        env[0] = 0.0
        active_ix = np.where(env > 1e-5)[0]
        if len(active_ix) > 0:
            w_env = env[active_ix]
            p_gun = body[active_ix]
            inv_gun = inv(p_gun)
            pt_src = np.stack([b[active_ix, jid[f'j_index_ri_{i}'], :3, 3] for i in range(1, 5)], axis=1)
            pt_loc = mv(inv_gun[:, :3, :3][:, None], pt_src - p_gun[:, None, :3, 3])
            solved_w = solve_inspect_index_planar(
                dst[active_ix, jm_ir],
                V9_PAR_ROT['index_01_r'], V9_PAR_ROT['index_02_r'], V9_PAR_ROT['index_03_r'],
                L_V9['index_02_r'], L_V9['index_03_r'],
                pt_loc, p_gun, inv_gun,
                clear_x=float(cal.get('inspect_index_clear_x', 2.85)),
            )
            orig_loc = inv_gun[:, None] @ dst[np.ix_(active_ix, js_ir)]
            res_loc = inv_gun[:, None] @ solved_w
            out_loc = enforce_blend(orig_loc, res_loc, w_env)
            dst[np.ix_(active_ix, js_ir)] = p_gun[:, None] @ out_loc

    # -----------------------------------------------------------------------
    # Oden charging handle, bolt, latch, trigger and selector each have
    # their own source channel. All pivots refer to the rear sight frame.
    def part(name, control, factor=1.):
        rel = inv(root) @ b[:, jid[control]]
        r = rel[:,:3,:3] @ rel[0,:3,:3].T
        r = Rotation.from_rotvec(Rotation.from_matrix(r).as_rotvec()*factor).as_matrix()
        pin = ASH12_PIVOTS[name]
        return body @ mat(r, pin-mv(r,pin))
    rod = (inv(root) @ b[:,jid['j_charginghandle_rod']])[:,1,3]
    slide = np.zeros((len(rod),3))
    slide[:,1] = np.clip(rod-rod[0],-19.5,0.) * cal['bolt_travel_scale']
    handle = body @ mat(p=slide)
    bolt = body @ mat(p=slide*.90)
    latch = part('WPN_MagRelease','j_magrelease',cal['magrel_rot_scale'])
    safety = part('WPN_FireSelector','j_safety',cal['selector_rot_scale'])
    trigger = part('WPN_Trigger','j_trigger')
    actors = [body,handle,bolt,latch,trigger,mag_a,mag_b,cam,safety]
    return dst[1:], np.stack(actors,1)[1:], desc, np.stack(grip_weights,1)[1:]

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
