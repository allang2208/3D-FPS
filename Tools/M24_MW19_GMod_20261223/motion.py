"""R6 Direct Skeletal Retargeting + V9 Bare-Arm Solver for FPSGAME M24 (`M24_MotionMagazine_Editable.blend`
+ `M24_CarbonSpine_Fitted.blend`) sourced from COD MW2019 SP-R 208 (`arc9_cod2019_mm_spr208` /
`c_snip_spr208.mdl` v49, Workshop GMA 3258297368).

Features:
- True 1.00x UE5 physical scale (`model_scale = 1.00`) + true UE5 V9 open-hand rest (`bind.npz`)
- Canonical `tag_attachments` Remington 700 receiver root aligned to M24 trigger/bolt/magwell within ~4 mm!
- Dual-part Remington 700 / M24 bolt kinematics:
  - `M24_BoltCarrier` (`M24_boltrear`): pure axial `-Y` slide (scaled cleanly to exact `-11.00 cm` M24 receiver stroke)
  - `M24_BoltHandle` (`M24_bolt`): axial `-Y` slide + authentic `-67.2 deg` upward roll around `WPN_BoltHandle`
    barrel axis (`+0.70 cm` verified clearance under 6x scope!)
- Seamless combined bolt-action firing (`fire`, `fire_light`, `fire_ads`, `fire_ads_light`, `fire_sup`, `fire_project_snd`)
  C2-splicing `shoot1` recoil + `cycle` / `cycle_light` (Carbon Light Bolt), plus `fire_last` & standalone `cycle`/`cycle_light`
- Analytical 3-point coaxial ADS for BOTH 6x Main Scope (`Scope_RearSight -> Scope_FrontSight`) and
  1x Top Reflex Sight (`hybrid_on` / `hybrid_off` toggle) with zero jump/flicker!
- All 8 magazine reloads (5-rd standard/empty/fast/fast_empty + 10-rd xmag standard/empty/fast/fast_empty)
  with exact ARC9 Lua `Hide` tables (both single-mag pocket swap AND dual-mag fast overlap!)
- Dual inspects (`inspect` 5-rd + `inspect_xmag` 10-rd with mag check + `-6.06 cm` bolt press-check)
- Native SP-R 208 `+76.4 deg` barrel-up tactical super-sprint + natural runner left-arm swing (`super_sprint_arm.py`)
- Triple melee styles (buttstock smash + overhead smash + cross-check) with Miss + Hit-Stop Freeze + Carbon Spine Mod-Stock!"""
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
        self.cycle_offset = 0.0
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


def _splice_shoot_and_cycle(shoot_slot, cycle_seq, cycle_slot, splice_time_s):
    """Build a crisp 60 fps combined bolt-action shot + rechamber clip with C2 zero-pop seam."""
    s_ai = seq_anim_idx('shoot1', shoot_slot)
    c_ai = seq_anim_idx(cycle_seq, cycle_slot)
    ps, rs = local_anim(s_ai)  # 60 fps
    pc, rc = local_anim(c_ai)  # 30 fps
    fps_s = float(anims[s_ai]['fps'])
    fps_c = float(anims[c_ai]['fps'])

    # Upsample cycle cleanly to 60 fps so shoot1 retains full 60 fps sharp muzzle recoil punch!
    n_c60 = max(2, round((len(pc) - 1) / fps_c * 60.0) + 1)
    t_c60 = np.linspace(0.0, (len(pc) - 1) / fps_c, n_c60)
    u_c = t_c60 * fps_c
    i0 = np.clip(np.floor(u_c).astype(int), 0, len(pc) - 1)
    i1 = np.clip(i0 + 1, 0, len(pc) - 1)
    f = (u_c - i0)[:, None, None]
    pc60 = pc[i0] * (1.0 - f) + pc[i1] * f
    qc = quat(rc)
    q0 = qc[i0]; q1 = qc[i1]
    q1 = np.where(np.sum(q0 * q1, axis=-1, keepdims=True) < 0, -q1, q1)
    q60 = q0 * (1.0 - f) + q1 * f
    q60 /= np.maximum(np.linalg.norm(q60, axis=-1, keepdims=True), 1e-12)
    rc60 = Rotation.from_quat(q60.reshape(-1, 4)).as_matrix().reshape(n_c60, len(names), 3, 3)

    n_s = min(len(ps) - 1, max(4, round(splice_time_s * fps_s)))
    # Smoothly C2-crossfade last 6 frames of shoot slice into pc60[0] so zero pop!
    p_pre = ps[:n_s].copy()
    r_pre = rs[:n_s].copy()
    _blend_end(p_pre, r_pre, _p0[0], _r0[0], k_len=1, at_start=True)
    _blend_end(p_pre, r_pre, pc60[0], rc60[0], k_len=6, at_start=False)
    _blend_end(pc60, rc60, _p0[0], _r0[0], k_len=6, at_start=False)

    p_comb = np.concatenate([p_pre, pc60], axis=0)
    r_comb = np.concatenate([r_pre, rc60], axis=0)
    return p_comb, r_comb, 60.0, float(n_s) / 60.0, s_ai


def _make_melee_hit_freeze(p_miss, r_miss, fps, apex_frame, hold_frames=5):
    """Insert a crisp heavy impact hit-stop freeze + micro shock vibration right at apex_frame
    so the rifle physically arrests on target contact before recoiling back to idle."""
    af = int(np.clip(apex_frame, 2, len(p_miss) - 3))
    p_hold = np.repeat(p_miss[af:af + 1], hold_frames, axis=0)
    r_hold = np.repeat(r_miss[af:af + 1], hold_frames, axis=0)
    # Subtle 1.5 mm high-frequency damped shudder on weapon root during impact contact
    ri = idsrc['tag_attachments']
    for k in range(hold_frames):
        sgn = -1.0 if (k % 2 == 0) else 1.0
        amp = 0.08 * (1.0 - k / float(hold_frames))  # ~2 mm in inches
        p_hold[k, ri, 0] += sgn * amp
        p_hold[k, ri, 2] -= 0.04 * (1.0 - k / float(hold_frames))
    p_out = np.concatenate([p_miss[:af + 1], p_hold, p_miss[af + 1:]], axis=0)
    r_out = np.concatenate([r_miss[:af + 1], r_hold, r_miss[af + 1:]], axis=0)
    return p_out, r_out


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
    pb, rb = local_anim(seq_anim_idx('sprint', 0))
    p_lp, r_lp = apply_layer(pb[0:1], rb[0:1], seq_anim_idx('sprint_loop', 0), seq_weights('sprint_loop'), frac=1.0)
    p_lp[-1] = p_lp[0]; r_lp[-1] = r_lp[0]
    return p_lp, r_lp


def _super_sprint_loop_pr():
    pb, rb = local_anim(seq_anim_idx('super_sprint', 0))
    p_lp, r_lp = apply_layer(pb[0:1], rb[0:1], seq_anim_idx('super_sprint_loop', 0), seq_weights('super_sprint_loop'), frac=1.0)
    p_lp[-1] = p_lp[0]; r_lp[-1] = r_lp[0]
    return p_lp, r_lp


def make_clip(key):
    p0, r0 = local_anim(seq_anim_idx('idle', 0))
    links = []
    speed = 30.0
    num = -1
    label = key
    cycle_offset = 0.0

    if key == 'idle':
        # Authentic native SP-R 208 3.733s breathing sway (`blend_walk[1]` scaled to calm sniper breathing)
        ai = seq_anim_idx('blend_walk', 1)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('blend_walk'), frac=0.45)
        p[-1] = p[0]; r[-1] = r[0]
        _blend_end(p, r, p0[0], r0[0], k_len=5, at_start=True)
        _blend_end(p, r, p0[0], r0[0], k_len=5, at_start=False)
        label = 'idle_breathing'; num = ai
    elif key == 'aim_idle':
        # Zero-drift sniper ADS hold: keeps 6x scope reticle, 1x top reflex dot, and iron sights
        # 100.000% locked dead-center with ZERO walking sway or reticle wander!
        n = 91  # 3.000s @ 30fps (181f @ 60fps)
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'aim_idle'; num = seq_anim_idx('idle', 0)
    elif key == 'ads_in':
        # Pure neutral base + analytical 3-point coaxial 6x scope quintic raise (ZERO jump/flicker!)
        n = 12  # 0.367s @ 30fps (matches SP-R 208 0.35s sniper ADS feel!)
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'ads_in'; num = seq_anim_idx('idle', 0)
    elif key == 'ads_out':
        n = 11  # 0.333s @ 30fps
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'ads_out'; num = seq_anim_idx('idle', 0)
    elif key in ('fire', 'fire_sup', 'fire_project_snd'):
        p, r, speed, cycle_offset, num = _splice_shoot_and_cycle(0, 'cycle', 0, 0.267)
        label = 'shoot1+cycle'
    elif key == 'fire_light':
        p, r, speed, cycle_offset, num = _splice_shoot_and_cycle(0, 'cycle_light', 0, 0.267)
        label = 'shoot1+cycle_light'
    elif key == 'fire_ads':
        p, r, speed, cycle_offset, num = _splice_shoot_and_cycle(1, 'cycle', 1, 0.233)
        label = 'shoot1_ads+cycle_ads'
    elif key == 'fire_ads_light':
        p, r, speed, cycle_offset, num = _splice_shoot_and_cycle(1, 'cycle_light', 1, 0.233)
        label = 'shoot1_ads+cycle_light_ads'
    elif key == 'fire_last':
        num = seq_anim_idx('shoot1', 0)
        p, r = local_anim(num); speed = anims[num]['fps']
        _blend_end(p, r, p0[0], r0[0], k_len=1, at_start=True)
        _blend_end(p, r, p0[0], r0[0], k_len=4, at_start=False)
        label = 'shoot1_last'
    elif key == 'dryfire':
        ai = seq_anim_idx('a_dryfire', 0)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('a_dryfire'), frac=1.0)
        _blend_end(p, r, p0[0], r0[0], k_len=2, at_start=True)
        _blend_end(p, r, p0[0], r0[0], k_len=3, at_start=False)
        label = 'a_dryfire'; num = ai
    elif key == 'walk_loop':
        ai = seq_anim_idx('blend_walk', 1)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('blend_walk'), frac=1.0)
        p[-1] = p[0]; r[-1] = r[0]
        label = 'blend_walk'; num = ai
    elif key == 'jog_loop':
        ai = seq_anim_idx('blend_move', 1)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('blend_move'), frac=1.0)
        p[-1] = p[0]; r[-1] = r[0]
        label = 'blend_move'; num = ai
    elif key == 'jog_out':
        ai = seq_anim_idx('a_jog_to_walk', 0)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('a_jog_to_walk'), frac=1.0)
        _blend_end(p, r, p0[0], r0[0], k_len=3, at_start=False)
        label = 'a_jog_to_walk'; num = ai
    elif key == 'sprint_loop':
        # Reuse approved SVD MW19 across-chest sniper regular sprint (exact 2.133s = 129f @ 60Hz, 4-stride cadence!)
        n = 65  # 2.133s @ 30fps -> 129f @ 60Hz
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'svd_sprint_loop'; num = seq_anim_idx('idle', 0)
    elif key == 'sprint_in':
        n = 11  # 0.333s @ 30fps -> 21f @ 60Hz
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'svd_sprint_in'; num = seq_anim_idx('idle', 0)
    elif key == 'sprint_out':
        n = 11  # 0.333s @ 30fps -> 21f @ 60Hz
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = 'svd_sprint_out'; num = seq_anim_idx('idle', 0)
    elif key == 'super_sprint_loop':
        p, r = _super_sprint_loop_pr()
        label = 'super_sprint_loop'; num = seq_anim_idx('super_sprint_loop', 0)
    elif key == 'super_sprint_in':
        p_lp, r_lp = _super_sprint_loop_pr()
        ai = seq_anim_idx('a_walk_to_super_sprint', 0)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('a_walk_to_super_sprint'), frac=1.0)
        T_k = len(p); u_w = quintic(np.linspace(0.0, 1.0, T_k))
        dp_e = p_lp[0] - p[-1]
        dR_e = r_lp[0] @ r[-1].swapaxes(-1, -2)
        rv_e = Rotation.from_matrix(dR_e.reshape(-1, 3, 3)).as_rotvec().reshape(len(names), 3)
        p = p + dp_e[None] * u_w[:, None, None]
        for fi in range(T_k):
            r[fi] = Rotation.from_rotvec(rv_e * u_w[fi]).as_matrix() @ r[fi]
        p[0] = p0[0]; r[0] = r0[0]
        label = 'a_walk_to_super_sprint'; num = ai
    elif key == 'super_sprint_out':
        p_lp, r_lp = _super_sprint_loop_pr()
        ai = seq_anim_idx('a_super_sprint_to_walk', 0)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights('a_super_sprint_to_walk'), frac=1.0)
        T_k = len(p); u_w = 1.0 - quintic(np.linspace(0.0, 1.0, T_k))
        dp_s = p_lp[0] - p[0]
        dR_s = r_lp[0] @ r[0].swapaxes(-1, -2)
        rv_s = Rotation.from_matrix(dR_s.reshape(-1, 3, 3)).as_rotvec().reshape(len(names), 3)
        p = p + dp_s[None] * u_w[:, None, None]
        for fi in range(T_k):
            r[fi] = Rotation.from_rotvec(rv_s * u_w[fi]).as_matrix() @ r[fi]
        p[-1] = p0[0]; r[-1] = r0[0]
        label = 'a_super_sprint_to_walk'; num = ai
    elif key in ('bipod_in', 'bipod_out'):
        add_sn = 'a_landdelta' if key == 'bipod_in' else 'a_jog_to_walk'
        ai = seq_anim_idx(add_sn, 0)
        p, r = apply_layer(p0[0:1], r0[0:1], ai, seq_weights(add_sn), frac=1.0)
        _blend_end(p, r, p0[0], r0[0], k_len=3, at_start=True)
        _blend_end(p, r, p0[0], r0[0], k_len=3, at_start=False)
        label = key; num = ai
    elif key in ('melee', 'melee_hit', 'melee2', 'melee2_hit', 'melee_modstock_hit', 'melee2_modstock_hit'):
        # Reuse approved SVCh MW19 SCAR-17 fast full-screen follow-through sweeps (`melee` / `melee2`)
        # and crisp impact hit-stops (`melee_hit` / `melee2_hit`) — exact 79f @ 60Hz = 1.300s!
        n = 40  # 1.300s @ 30fps -> 79f @ 60Hz
        p = np.broadcast_to(p0[0:1], (n, len(names), 3)).copy()
        r = np.broadcast_to(r0[0:1], (n, len(names), 3, 3)).copy()
        label = f'svch_{key}'; num = seq_anim_idx('idle', 0)
    else:
        src_map = {
            'draw_first':             'draw',
            'draw':                   'draw_short',
            'holster':                'holster',
            'cycle':                  'cycle',
            'cycle_light':            'cycle_light',
            'inspect':                'lookat01',
            'inspect_xmag':           'lookat01_xmag',
            # 5-round standard reloads
            'reload':                 'reload_short',
            'reload_empty':           'reload',
            'reload_fast':            'reload_fast',
            'reload_fast_empty':      'reload_fast_empty',
            # 10-round extended reloads
            'reload_xmag':            'reload_xmag',
            'reload_xmag_empty':      'reload_xmag_empty',
            'reload_xmag_fast':       'reload_xmag_fast',
            'reload_xmag_fast_empty': 'reload_xmag_fast_empty',
            # Hybrid 6x <-> 1x top sight toggle (note ARC9 Lua swaps hybrid_off/hybrid_on!)
            'hybrid_on':              'hybrid_off',
            'hybrid_off':             'hybrid_on',
            # Legacy melee3_hit kept clean
            'melee3_hit':             'melee3',
        }
        label = src_map[key]
        num = seq_anim_idx(label, 0)
        p, r = local_anim(num)
        speed = anims[num]['fps']

        if key == 'melee3_hit':
            p, r = _make_melee_hit_freeze(p, r, speed, apex_frame=9, hold_frames=5)

        if key in ('cycle', 'cycle_light', 'reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
                   'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty',
                   'inspect', 'inspect_xmag', 'hybrid_on', 'hybrid_off', 'holster', 'melee3_hit'):
            _blend_end(p, r, p0[0], r0[0], k_len=2, at_start=True)
        if key in ('draw_first', 'draw', 'cycle', 'cycle_light', 'inspect', 'inspect_xmag',
                   'hybrid_on', 'hybrid_off',
                   'reload', 'reload_empty', 'reload_fast', 'reload_fast_empty',
                   'reload_xmag', 'reload_xmag_empty', 'reload_xmag_fast', 'reload_xmag_fast_empty',
                   'melee3_hit'):
            _blend_end(p, r, p0[0], r0[0], k_len=4, at_start=False)

    c = Clip(p, quat(r), speed)
    c.key = key
    c.label = label
    c.num = num
    c.layers = links
    c.cycle_offset = cycle_offset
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
    'M24_BoltCarrier',
    'M24_BoltHandle',
    'M24_Trigger',
    'M24_MagA',
    'M24_MagB',
    'M24_ExtMagA',
    'M24_ExtMagB',
    'Camera',
]
CAM_IDX = len(PART_NAMES) - 1
PART_IDX = {n: i for i, n in enumerate(PART_NAMES)}

M24_PIVOTS = {k: np.array(v, dtype='d') for k, v in parts_meta['pivots_cm'].items()}
SCOPE_REAR_CM = M24_PIVOTS['Scope_RearSight']
SCOPE_FRONT_CM = M24_PIVOTS['Scope_FrontSight']
TOP_REAR_CM = M24_PIVOTS['TopSight_Rear']
TOP_FRONT_CM = M24_PIVOTS['TopSight_Front']

# Trigger/Bolt/Magwell locked Remington 700 -> M24 alignment at true 1.00x UE physical scale!
GUN_OFFSET_CM = np.array([0.0, -5.40, -3.55], dtype='d')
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
        # SP-R 208 j_bolt max stroke is 12.14 cm -> scale 0.906 maps cleanly to M24 exact 11.00 cm throw!
        bolt_travel_scale=0.906,
        bolt_roll_scale=1.00,
        ads_eye_relief_cm=10.8,
        ads_z_bias_cm=0.0,
        ads_x_bias_cm=0.0,
        ads_pitch_deg=0.0,
        top_eye_relief_cm=22.0,
    )
    if CAL_FILE.exists():
        defaults.update(json.loads(CAL_FILE.read_text(encoding='utf8')))
    return defaults


def compute_ads_gun_transform(cam0, body0, mscale, rear_cm, front_cm, eye_relief=10.8, z_bias=0.0, x_bias=0.0, pitch_deg=0.0):
    """Exact 3-point coaxial ADS alignment placing M24 6x Scope (or 1x Top Sight) optical axis dead on camera axis."""
    rear = rear_cm * mscale
    front = front_cm * mscale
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
    """Exact ARC9 swep_spr208.lua `ReloadHideBoneTables` visibility for M24 5-rd & 10-rd dual mags!
      hide=1 -> MagA ON,  MagB OFF
      hide=2 -> MagA OFF, MagB ON
      hide=3 -> MagA OFF, MagB OFF (offscreen pocket swap)
      hide=0 -> MagA ON,  MagB ON  (dual-mag fast overlap!)
    Returns (T, 4) bool array: [MagA, MagB, ExtMagA, ExtMagB]."""
    T = len(TIME)
    is_xmag = ('_xmag' in clip_key)
    visA = np.ones(T, dtype=bool)
    visB = np.zeros(T, dtype=bool)

    lua_key_map = {
        'reload':                 'reload',
        'reload_empty':           'reload_empty',
        'reload_fast':            'reload_fast',
        'reload_fast_empty':      'reload_fast_empty',
        'reload_xmag':            'reload_xmag',
        'reload_xmag_empty':      'reload_xmag_empty',
        'reload_xmag_fast':       'reload_xmag_fast',
        'reload_xmag_fast_empty': 'reload_xmag_fast_empty',
    }
    lk = lua_key_map.get(clip_key)
    if lk and lk in src['lua_anims']:
        hides = src['lua_anims'][lk].get('hides', [])
        if hides:
            # Evaluate piecewise-constant hide code across TIME
            codes = np.ones(T, dtype=int)
            for h in hides:
                codes[TIME >= float(h['time'])] = int(h['hide'])
            visA = (codes == 0) | (codes == 1)
            visB = (codes == 0) | (codes == 2)
            # On fast dual-mag reloads, j_mag1 drops -26cm below magwell by 0.71s (0.74s xmag),
            # then Source shoots the dropped mag +80cm forward before Lua DropMagAt=0.90s.
            # Hide MagA right as it exits below frame so it NEVER floats mid-air downrange!
            if 'fast' in clip_key:
                t_drop_hide = 0.74 if is_xmag else 0.71
                t_reappear = 1.95 if is_xmag else 1.79
                visA[(TIME >= t_drop_hide) & (TIME < t_reappear)] = False

    zeros = np.zeros(T, dtype=bool)
    if is_xmag:
        return np.stack([zeros, zeros, visA, visB], axis=1)
    return np.stack([visA, visB, zeros, zeros], axis=1)


def _apply_ads_blend(b, cam, body, T_ads_delta, aw):
    rv_ads = Rotation.from_matrix(T_ads_delta[:3, :3]).as_rotvec()
    p0_g = body[0, :3, 3]
    p1_g = (T_ads_delta @ body[0])[:3, 3]
    dp_ads = p1_g - p0_g
    R_step = Rotation.from_rotvec(rv_ads[None, :] * aw[:, None]).as_matrix()
    sh_w = mat(R_step, p0_g[None, :] + dp_ads[None, :] * aw[:, None] - mv(R_step, np.broadcast_to(p0_g, (len(aw), 3))))
    cam_set = {'tag_camera', 'tag_cambone', 'tag_player', 'tag_playerhelmet', 'tag_view', 'tag_origin', 'tag_camera_scripted'}
    for j, n in enumerate(names):
        if n not in cam_set:
            b[:, j] = sh_w @ b[:, j]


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

    # Canonical SP-R 208 weapon root: tag_attachments
    root = b[:, jid['tag_attachments']] @ mat(C.T)
    body = root @ mat(p=gun_off)

    # Reuse approved SVD MW19 across-chest lowered regular sprint (`sprint_in / sprint_loop / sprint_out`)
    # pivoted cleanly around M24's receiver with 0.0000 cm grip lock on both hands and exact idle seams!
    if clip.key in ('sprint_in', 'sprint_loop', 'sprint_out'):
        svd_dir = PRJ / 'Work/SVD_MW19_GMod_20261222/Animation/Poses'
        svd_id0 = np.load(svd_dir / 'idle.npz')['actors'][0].astype('d')
        svd_sp  = np.load(svd_dir / f'{clip.key}.npz')
        svd_t   = svd_sp['t'].astype('d')
        svd_act = svd_sp['actors'].astype('d')
        u_q = np.clip(TIME[1:] / max(clip.duration, 1e-6), 0.0, 1.0) * float(svd_t[-1])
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
        dR_wpn = np.einsum('tij,jk->tik', svd_wpn_t[:, :3, :3], svd_id0[0, :3, :3].T)
        dp_wpn = svd_wpn_t[:, :3, 3] - svd_id0[0, :3, 3][None, :]
        # Option 2 (2026-12-24): Keep 6x ocular >= 14 cm forward (+3.7 cm) and gently lower (-2.8 cm) / shift right (+0.8 cm)
        # so the right wrist doesn't crowd the lower-right frame while keeping 6x scope & top RMR wide clear!
        if clip.key == 'sprint_loop':
            w_clr = np.ones(len(u_q), dtype='d')
        elif clip.key == 'sprint_in':
            w_clr = quintic(TIME[1:] / max(clip.duration, 1e-6))
        else:
            w_clr = 1.0 - quintic(TIME[1:] / max(clip.duration, 1e-6))
        dp_wpn = dp_wpn + np.stack([0.8 * w_clr, 3.7 * w_clr, -2.8 * w_clr], axis=-1)
        P_piv = body[0, :3, 3] + body[0, :3, :3] @ np.array([0.0, 8.0, 2.0], dtype='d')
        M_delta_wpn = mat(dR_wpn, P_piv[None, :] + dp_wpn - mv(dR_wpn, np.broadcast_to(P_piv, (len(u_q), 3))))
        M_delta_cam = svd_cam_t @ inv(svd_id0[-1])

        cam_set = {'tag_camera', 'tag_cambone', 'tag_player', 'tag_playerhelmet', 'tag_view', 'tag_origin', 'tag_camera_scripted'}
        torso_set = {'j_clavicle_le', 'j_clavicle_ri', 'j_shoulder_le', 'j_shoulder_ri', 'j_shouldertwist_le', 'j_shouldertwist_ri'}
        elbow_set = {'j_elbow_le', 'j_elbow_ri'}
        for j, n in enumerate(names):
            if n in cam_set:
                continue
            if n in torso_set:
                # Keep shoulders anatomically upright on torso with gentle 25% running bounce!
                b[1:, j] = b[0:1, j].copy()
                b[1:, j, :3, 3] += 0.25 * dp_wpn
                if n in ('j_clavicle_le', 'j_shoulder_le', 'j_shouldertwist_le'):
                    b[1:, j, :3, 3] += np.stack([-1.5 * w_clr, -7.5 * w_clr, -1.5 * w_clr], axis=-1)
            elif n in elbow_set:
                # Blend elbow pole smoothly so forearms stay naturally below chest (never chicken-winging!)
                m_full = M_delta_wpn @ b[0:1, j]
                b[1:, j] = m_full
                b[1:, j, :3, 3] = 0.55 * m_full[:, :3, 3] + 0.45 * (b[0:1, j, :3, 3] + dp_wpn)
            else:
                b[1:, j] = M_delta_wpn @ b[0:1, j]
        cam[1:] = M_delta_cam @ cam[0:1]
        root = b[:, jid['tag_attachments']] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Option 2 (2026-12-24): Lift M24 high-ready super_sprint framing (+11.5 up, +7.5 fwd, -1.5 left cm) so receiver,
    # fluted bolt & 6x scope silhouette align with SVD/SVCh heroic right-third framing while keeping center reticle wide open!
    # Constant loop translation preserves exact FFT sway phase phi0 = 4.4229 rad (zero C++ change!).
    if clip.key in ('super_sprint_in', 'super_sprint_loop', 'super_sprint_out'):
        u_ss = np.clip(TIME[1:] / max(clip.duration, 1e-6), 0.0, 1.0)
        if clip.key == 'super_sprint_loop':
            w_ss = np.ones_like(u_ss)
        elif clip.key == 'super_sprint_in':
            w_ss = quintic(u_ss)
        else:
            w_ss = 1.0 - quintic(u_ss)
        dp_ss = np.array([-1.5, 7.5, 11.5], dtype='d')[None, :] * w_ss[:, None]
        cam_set = {'tag_camera', 'tag_cambone', 'tag_player', 'tag_playerhelmet', 'tag_view', 'tag_origin', 'tag_camera_scripted'}
        for j, n in enumerate(names):
            if n not in cam_set:
                b[1:, j, :3, 3] = b[1:, j, :3, 3] + dp_ss
        root = b[:, jid['tag_attachments']] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Analytical 3-point coaxial 6x Scope ADS & 6x<->1x Hybrid Sight toggle (ZERO jump/flicker!)
    if clip.key in ('aim_idle', 'ads_in', 'ads_out', 'fire_ads', 'fire_ads_light'):
        T_ads_delta = compute_ads_gun_transform(
            cam[0], body[0], mscale, SCOPE_REAR_CM, SCOPE_FRONT_CM,
            eye_relief=float(cal.get('ads_eye_relief_cm', 10.8)),
            z_bias=float(cal.get('ads_z_bias_cm', 0.0)),
            x_bias=float(cal.get('ads_x_bias_cm', 0.0)),
            pitch_deg=float(cal.get('ads_pitch_deg', 0.0)),
        )
        if clip.key in ('aim_idle', 'fire_ads', 'fire_ads_light'):
            aw = np.ones(len(TIME), dtype='d'); aw[0] = 0.0
        elif clip.key == 'ads_in':
            aw = quintic(TIME / max(clip.duration, 1e-4)); aw[0] = 0.0
        else:
            aw = 1.0 - quintic(TIME / max(clip.duration, 1e-4)); aw[0] = 0.0
        _apply_ads_blend(b, cam, body, T_ads_delta, aw)
        root = b[:, jid['tag_attachments']] @ mat(C.T)
        body = root @ mat(p=gun_off)

    elif clip.key in ('hybrid_on', 'hybrid_off'):
        # Smooth coaxial switch between 6x main scope and 1x top reflex sight during hybrid toggle!
        T_6x = compute_ads_gun_transform(
            cam[0], body[0], mscale, SCOPE_REAR_CM, SCOPE_FRONT_CM,
            eye_relief=float(cal.get('ads_eye_relief_cm', 10.8)),
        )
        T_1x = compute_ads_gun_transform(
            cam[0], body[0], mscale, TOP_REAR_CM, TOP_FRONT_CM,
            eye_relief=float(cal.get('top_eye_relief_cm', 22.0)),
        )
        u = quintic(smooth(0.18, 0.72, TIME / max(clip.duration, 1e-4)))
        if clip.key == 'hybrid_on':
            # 6x -> 1x top sight
            w_top = u
        else:
            # 1x top sight -> 6x
            w_top = 1.0 - u
        # Blend world-space transform from T_6x to T_1x cleanly
        rv_0 = Rotation.from_matrix(T_6x[:3, :3]).as_rotvec()
        rv_1 = Rotation.from_matrix(T_1x[:3, :3]).as_rotvec()
        # Interpolate relative to T_6x
        dR_10 = T_1x[:3, :3] @ T_6x[:3, :3].T
        drv = Rotation.from_matrix(dR_10).as_rotvec()
        p0_g = body[0, :3, 3]
        p_6x = (T_6x @ body[0])[:3, 3]
        p_1x = (T_1x @ body[0])[:3, 3]
        R_t = Rotation.from_rotvec(drv[None, :] * w_top[:, None]).as_matrix() @ T_6x[:3, :3]
        p_t = p_6x[None, :] * (1.0 - w_top[:, None]) + p_1x[None, :] * w_top[:, None]
        sh_w = mat(R_t, p_t - mv(R_t, np.broadcast_to(p0_g, (len(TIME), 3))))
        sh_w[0] = np.eye(4, dtype='d')
        cam_set = {'tag_camera', 'tag_cambone', 'tag_player', 'tag_playerhelmet', 'tag_view', 'tag_origin', 'tag_camera_scripted'}
        for j, n in enumerate(names):
            if n not in cam_set:
                b[:, j] = sh_w @ b[:, j]
        root = b[:, jid['tag_attachments']] @ mat(C.T)
        body = root @ mat(p=gun_off)

    # Rigidly lock anchored grip hands to WPN_root (verified against actual SP-R 208 LH/RH deviation table!)
    # CRITICAL SP-R 208 rule: standard reloads use RIGHT hand; fast reloads use LEFT hand; fire+cycle uses RIGHT hand!
    anchor_ri = clip.key in (
        'idle', 'aim_idle', 'ads_in', 'ads_out', 'fire_last', 'dryfire',
        'walk_loop', 'jog_loop', 'jog_out', 'sprint_in', 'sprint_loop', 'sprint_out',
        'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
        'bipod_in', 'bipod_out', 'reload_fast', 'reload_xmag_fast', 'hybrid_off',
    )
    anchor_le = clip.key in (
        'idle', 'aim_idle', 'ads_in', 'ads_out', 'dryfire',
        'fire', 'fire_light', 'fire_ads', 'fire_ads_light', 'fire_sup', 'fire_project_snd', 'fire_last',
        'cycle', 'cycle_light', 'draw_first', 'holster',
        'walk_loop', 'jog_loop', 'jog_out', 'sprint_in', 'sprint_loop', 'sprint_out',
        'bipod_in', 'bipod_out', 'hybrid_on',
        'reload', 'reload_empty', 'reload_xmag', 'reload_xmag_empty',
    )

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

        if side == 'r' and clip.key in ('fire', 'fire_light', 'fire_ads', 'fire_ads_light', 'fire_sup', 'fire_project_snd', 'fire_last', 'dryfire'):
            tr_f = smooth(0.0, 0.015, TIME) * (1.0 - smooth(0.05, 0.14, TIME)) * grip_w
            apply_finger_flex(dst, 'r', 'index', [5.0, 10.0, 8.0, 0.0], tr_f)

    # -----------------------------------------------------------------------
    # M24 8 Articulated Mechanisms (Dual-Part Bolt + Trigger + Dual 5rd & 10rd Mags!)
    # -----------------------------------------------------------------------
    inv_root = inv(root)
    inv_root0 = inv(root[0])

    def gun_delta(src_bone):
        rel0 = inv_root0 @ b[0, jid[src_bone]]
        rel_t = inv_root @ b[:, jid[src_bone]]
        dp = rel_t[:, :3, 3] - rel0[:3, 3]
        dr = rel_t[:, :3, :3] @ rel0[:3, :3].T
        return dp, dr

    # 1. Dual-Part M24 Bolt Action (`M24_BoltCarrier` pure -Y slide, `M24_BoltHandle` slide + -67.2 deg lift roll!)
    dp_bolt, dr_bolt = gun_delta('j_bolt')
    bolt_y = np.clip(dp_bolt[:, 1] * float(cal.get('bolt_travel_scale', 0.906)), -11.00, 0.05)
    # Extract signed roll angle around gun +Y barrel axis (`yxz` euler index 0)
    roll_y = Rotation.from_matrix(dr_bolt).as_euler('yxz')[:, 0] * float(cal.get('bolt_roll_scale', 1.0))
    roll_y = np.clip(roll_y, np.radians(-70.0), np.radians(5.0))

    bolt_clips = (
        'draw_first', 'fire', 'fire_light', 'fire_ads', 'fire_ads_light', 'fire_sup', 'fire_project_snd',
        'cycle', 'cycle_light', 'reload_empty', 'reload_fast_empty', 'reload_xmag_empty', 'reload_xmag_fast_empty',
        'inspect', 'inspect_xmag',
    )
    if clip.key not in bolt_clips:
        bolt_y[:] = 0.0
        roll_y[:] = 0.0

    # BoltCarrier (`M24_boltrear` shroud): translates straight back along -Y (no roll!)
    car_dp = np.zeros((T1, 3), dtype='d'); car_dp[:, 1] = bolt_y
    bolt_car_m = body @ mat(p=car_dp)

    # BoltHandle (`M24_bolt`): rotates around `WPN_BoltHandle` barrel axis `[0, 10.844, 7.627]` AND slides -Y!
    piv_bh = M24_PIVOTS['M24_BoltHandle'] * mscale
    R_bh = Rotation.from_rotvec(np.stack([np.zeros(T1), roll_y, np.zeros(T1)], axis=-1)).as_matrix()
    p_bh = piv_bh[None, :] - mv(R_bh, piv_bh) + car_dp
    bolt_hdl_m = body @ mat(R_bh, p_bh)

    # 2. M24 Trigger shoe (14 deg crisp pull on fire/dryfire)
    tr_ang = np.zeros(T1, dtype='d')
    if clip.key in ('fire', 'fire_light', 'fire_ads', 'fire_ads_light', 'fire_sup', 'fire_project_snd', 'fire_last', 'dryfire'):
        tr_ang = 14.0 * smooth(0.0, 0.015, TIME) * (1.0 - smooth(0.05, 0.14, TIME))
    dr_tr = Rotation.from_rotvec(np.stack([np.radians(tr_ang), np.zeros(T1), np.zeros(T1)], axis=-1)).as_matrix()
    piv_tr = M24_PIVOTS['M24_Trigger'] * mscale
    trig_m = body @ mat(dr_tr, piv_tr - mv(dr_tr, piv_tr))

    # 3. Dual 5-rd & 10-rd Magazines (both j_mag1 & j_mag2 reference j_mag1 seated idle pose!)
    def rigid_prop(src_bone, ref_bone='j_mag1'):
        m_t = b[:, jid[src_bone]]
        m_0 = b[0, jid[ref_bone]]
        return m_t @ inv(m_0) @ body[0]

    mag_a = rigid_prop('j_mag1', 'j_mag1')
    mag_b = rigid_prop('j_mag2', 'j_mag1')
    ext_a = mag_a.copy()
    ext_b = mag_b.copy()

    vis_parts = _compute_mag_visibility(clip.key, TIME)

    actors = [body, bolt_car_m, bolt_hdl_m, trig_m, mag_a, mag_b, ext_a, ext_b, cam]
    dst_out = dst[1:]
    act_out = np.stack(actors, 1)[1:]
    gw_out = np.stack(grip_weights, 1)[1:]
    vis_out = vis_parts[1:]

    # Retarget approved SVCh MW19 SCAR-17 fast full-screen follow-through swings (`melee` / `melee2`)
    # and crisp impact hit-stops (`melee_hit` / `melee2_hit`) directly onto M24 with SVCh's real
    # MW19 human shoulders/elbows and exact 0.0000 cm M24 idle[0] endpoints!
    if clip.key in ('melee', 'melee_hit', 'melee2', 'melee2_hit', 'melee_modstock_hit', 'melee2_modstock_hit'):
        svch_key_map = {
            'melee':               'melee',
            'melee_hit':           'melee_hit',
            'melee2':              'melee2',
            'melee2_hit':          'melee2_hit',
            'melee_modstock_hit':  'melee_hit',
            'melee2_modstock_hit': 'melee2_hit',
        }
        svch_dir = PRJ / 'Work/SVCH_MW19_GMod_20261223/Animation/Poses'
        sv_id = np.load(svch_dir / 'idle.npz')
        sv_ml = np.load(svch_dir / f'{svch_key_map[clip.key]}.npz')
        W_s0 = sv_id['actors'][0, 0].astype('d')
        C_s0 = sv_id['actors'][0, -1].astype('d')
        sv_t = sv_ml['t'].astype('d')
        sv_act = sv_ml['actors'].astype('d')
        sv_bon = sv_ml['bones'].astype('d')

        t_q = np.clip(times, 0.0, float(sv_t[-1]))
        idx0 = np.clip(np.searchsorted(sv_t, t_q, side='right') - 1, 0, len(sv_t) - 1)
        idx1 = np.minimum(idx0 + 1, len(sv_t) - 1)
        dt_s = np.maximum(sv_t[idx1] - sv_t[idx0], 1e-9)
        frac = np.where(idx1 > idx0, (t_q - sv_t[idx0]) / dt_s, 0.0)

        def _interp_m(M_seq):
            pA, pB = M_seq[idx0, :3, 3], M_seq[idx1, :3, 3]
            p_i = pA * (1.0 - frac[:, None]) + pB * frac[:, None]
            R_i = turn(M_seq[idx0, :3, :3], M_seq[idx1, :3, :3], frac)
            return mat(R_i, p_i)

        W_s = _interp_m(sv_act[:, 0])
        C_s = _interp_m(sv_act[:, -1])
        T_s_to_m = inv(W_s0) @ body[0]
        # Shift M24 smoothly +7.5 cm forward along gun +Y during active swing so M24's stock neck
        # & forend sit within ~1-2 cm of SVCh's exact approved world-space swing coordinates!
        w_fwd = smooth(0.03, 0.13, t_q) * (1.0 - smooth(0.88, 1.16, t_q))
        w_fwd[0] = 0.0; w_fwd[-1] = 0.0
        M_fwd = mat(p=np.stack([np.zeros_like(w_fwd), 7.5 * w_fwd, 1.5 * w_fwd], axis=-1))
        W_m = W_s @ T_s_to_m[None] @ M_fwd
        W_m[0] = body[0]; W_m[-1] = body[0]
        C_m = (C_s @ inv(C_s0)) @ cam[0]
        C_m[0] = cam[0]; C_m[-1] = cam[0]

        # Move all M24 mechanical parts rigidly with W_m (all closed/seated during melee)
        M_m_delta = W_m @ inv(body[0])
        for ai in range(act_out.shape[1]):
            if ai == CAM_IDX:
                act_out[:, ai] = C_m
            else:
                act_out[:, ai] = M_m_delta @ act_out[0:1, ai]

        # Interpolate SVCh's real MW19 human 54-bone skeleton (shoulders + low elbows!) and blend C2 at endpoints
        B_s = np.empty_like(dst_out)
        for bi in range(len(bones)):
            B_s[:, bi] = _interp_m(sv_bon[:, bi])
        w_b = smooth(0.0, 0.10, t_q) * (1.0 - smooth(1.06, 1.28, t_q))
        w_b[0] = 0.0; w_b[-1] = 0.0
        B_id0 = dst_out[0:1]
        for bi in range(len(bones)):
            p_bl = B_id0[:, bi, :3, 3] * (1.0 - w_b[:, None]) + B_s[:, bi, :3, 3] * w_b[:, None]
            R_bl = turn(np.broadcast_to(B_id0[0, bi, :3, :3], (len(t_q), 3, 3)), B_s[:, bi, :3, :3], w_b)
            dst_out[:, bi] = mat(R_bl, p_bl)
        dst_out[0] = B_id0[0]; dst_out[-1] = B_id0[0]

    return dst_out, act_out, desc, gw_out, vis_out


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
