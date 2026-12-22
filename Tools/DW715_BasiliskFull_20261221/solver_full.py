"""R6 pose solver for DW715_BasiliskFull_20261221 (MW2022 Basilisk full non-reload single-wield suite).
Shares exact SK_DW715_Manny skeleton and DW715_idle / DW715_aim anchor poses with existing BasiliskR2
and existing single-round / speedloader reloads so all state transitions are 0.0000 cm seamless."""
from pathlib import Path
import os, sys, json
from functools import lru_cache

os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '4'
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d as blur

from paths_full import job

R = Rotation
C = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
CAM = np.array([[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]])
S = 2.685
FREQ = 180


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-10)


def mv(r, x):
    return np.einsum('...ij,...j->...i', r, x)


def norm(x):
    return np.linalg.norm(x, axis=-1)


def inv(x):
    return np.linalg.inv(x)


def xform(v, m):
    return v @ m[..., :3, :3].swapaxes(-1, -2) + m[..., None, :3, 3]


def turn(a, b, u):
    rot_m = R.from_matrix(b @ a.swapaxes(-1, -2)).as_rotvec()
    return R.from_rotvec(rot_m * np.asarray(u)[..., None]).as_matrix() @ a


def mat(r=np.eye(3), p=np.zeros(3)):
    b = np.broadcast_shapes(np.shape(r)[:-2], np.shape(p)[:-1])
    a = np.broadcast_to(np.eye(4), b + (4, 4)).copy()
    a[..., :3, :3] = r
    a[..., :3, 3] = p
    return a


def between(x, y):
    x = unit(x)
    y = unit(y)
    z = np.cross(x, y)
    theta = np.arctan2(norm(z), np.sum(x * y, axis=-1))
    return R.from_rotvec(unit(z) * theta[..., None]).as_matrix()


def smooth(a, b, t):
    z = np.clip((t - a) / (b - a), 0., 1.)
    return z * z * (3. - 2. * z)


def quintic(u):
    u = np.clip(u, 0., 1.)
    return u * u * u * (10. + u * (-15. + 6. * u))


def basis(x):
    y = x.copy()
    y[..., :3, :3] = C @ x[..., :3, :3]
    y[..., :3, 3] = mv(C, x[..., :3, 3]) * S
    return y


def camframe(src):
    m = inv(src)
    angles = R.from_matrix(m[:, :3, :3]).as_euler('xyz')
    r = R.from_euler('XZY', angles[:, [0, 2, 1]] * [1, -1, -1]).as_matrix()
    return mat(C @ r @ C.T @ CAM, mv(C, -mv(r, m[:, :3, 3])) * S)


def lookup(n):
    side = 'le' if n.endswith('_l') else 'ri'
    n = n[:-2]
    basic = {'clavicle': 'clavicle', 'upperarm': 'shoulder', 'lowerarm': 'elbow', 'hand': 'wrist'}
    if n in basic:
        return 'j_' + basic[n] + '_' + side
    if 'twist' in n:
        return 'j_' + ('shouldertwist' if n.startswith('upper') else 'wristfronttwist1') + '_' + side
    key, j = n.split('_')
    if key == 'middle':
        key = 'mid'
    if j == 'metacarpal':
        return 'j_meta' + key + '_' + side + '_1'
    return 'j_' + key + '_' + side + '_' + str(int(j))


sdata = json.load(open(job / 'source.json', encoding='utf8'))
seqs = sdata['sequences']
names = sdata['names']
idsrc = {n: i for i, n in enumerate(names)}


@lru_cache(maxsize=64)
def track(i, sname=None):
    x = np.load(job / 'native' / f'{i}.npz')
    w = np.load(job / 'native' / f'w_{sname}.npy').astype('d') if sname else x['weight'].astype('d')
    return x['p'].astype('d'), x['q'].astype('d'), w


def mats(q):
    return R.from_quat(q.reshape(-1, 4)).as_matrix().reshape(q.shape[:-1] + (3, 3))


def quat(r):
    return R.from_matrix(r.reshape(-1, 3, 3)).as_quat().reshape(r.shape[:-2] + (4,))


class Clip:
    def __init__(self, p, q, fps=30.0):
        self.names = names
        self.par = np.array(sdata['parents'])
        self.p = p
        self.q = q
        self.playback = fps
        self.count = len(p)
        self.duration = (self.count - 1) / fps
        depths = np.zeros(len(self.par), int)
        for j, k in enumerate(self.par):
            if k >= 0:
                depths[j] = depths[k] + 1
        self.levels = [np.where(depths == i)[0] for i in range(1, depths.max() + 1)]

    def world(self, p, q):
        shape = p.shape[:2]
        m = np.zeros((*shape, 4, 4))
        m[:, :, :3, 3] = p
        m[:, :, 3, 3] = 1.
        m[:, :, :3, :3] = R.from_quat(q.reshape(-1, 4)).as_matrix().reshape((*shape, 3, 3))
        for k in self.levels:
            m[:, k] = m[:, self.par[k]] @ m[:, k]
        return m

    def sample(self, t):
        f = np.clip(np.atleast_1d(t) * self.playback, 0., self.count - 1)
        i = np.floor(f).astype(int)
        j = np.minimum(i + 1, self.count - 1)
        v = (f - i)[:, None, None]
        a = self.q[i]
        b = self.q[j]
        dot = (a * b).sum(2, keepdims=True)
        b = b * np.where(dot < 0., -1., 1.)
        alpha = np.maximum(np.arccos(abs(dot).clip(0., 1.)), 1e-7)
        q = (np.sin((1. - v) * alpha) * a + np.sin(v * alpha) * b) / np.sin(alpha)
        return self.world(self.p[i] * (1. - v) + self.p[j] * v, q)


rig = np.load(job / 'target.npz')
ns = rig['names'].tolist()
I = ns.index
J = np.array([I(n) if n else -1 for n in rig['parents']])
rest = rig['rest'].astype('d')
wp = I('WPN_root')
digits = ('thumb', 'index', 'middle', 'ring', 'pinky')
arms = {
    s: [j for j, n in enumerate(ns) if n.endswith('_' + s) and n.startswith(digits + ('hand', 'lowerarm', 'upperarm', 'clavicle'))]
    for s in 'lr'
}


def rel(x):
    local = inv(x[..., J, :, :]) @ x
    local[..., 0, :, :] = x[..., 0, :, :]
    return local


def pos(x):
    return x[..., :3, 3]


def rot(x):
    return x[..., :3, :3]


bind = rel(rest)


def seated(key):
    v = rig[key][0].astype(float)
    v[:, :3, :3] = R.from_matrix(v[:, :3, :3] / np.linalg.norm(v[:, :3, :3], axis=1, keepdims=True)).as_matrix()
    return v


orig = seated('idle')
old = rel(orig)
ad = seated('aim')


def native(k):
    record = seqs[k]['records'][0]
    return Clip(*track(record['record'], k)[:2], record['fps'])


def eye(x):
    camera = camframe(x[:, idsrc['tag_camera']])
    view = mat(np.diag([-1., -1., 1.]) @ CAM) @ inv(camera)
    return view[:, None] @ basis(x)


src0 = eye(native('idle').sample([0.0]))[0]
body = idsrc['tag_pistol_offset']


def apply_additive(bp, br, rec_idx, sname, scale=1.0, sub0=False, indexer=None):
    """Apply a Source STUDIO_DELTA additive track onto (bp, br) respecting sequence bone weights."""
    dp, dq, w = track(rec_idx, sname)
    if indexer is not None:
        dp = dp[indexer]
        dq = dq[indexer]
    if sub0:
        dp = dp - dp[:1]
        rr = mats(dq)
        rr = rr @ rr[:1].swapaxes(-1, -2)
        dq = quat(rr)
    T = max(len(bp), len(dp))
    if len(bp) == 1 and T > 1:
        bp = np.repeat(bp, T, 0)
        br = np.repeat(br, T, 0)
    elif len(dp) == 1 and T > 1:
        dp = np.repeat(dp, T, 0)
        dq = np.repeat(dq, T, 0)
    sc = (w[None, :] * scale) if np.ndim(scale) == 0 else (w[None, :] * np.asarray(scale)[:, None])
    rv = R.from_quat(dq.reshape(-1, 4)).as_rotvec().reshape(T, len(names), 3) * sc[:, :, None]
    out_p = bp + dp * sc[:, :, None]
    out_r = br @ R.from_rotvec(rv.reshape(-1, 3)).as_matrix().reshape(T, len(names), 3, 3)
    return out_p, out_r


def rz(v):
    return R.from_rotvec(np.asarray(v)[..., None] * [0., 0., 1.], degrees=True).as_matrix()


def rx(v):
    return R.from_rotvec(np.asarray(v)[..., None] * [1., 0., 0.], degrees=True).as_matrix()


def orient(r, v, t):
    return between(mv(r, v), t) @ r


def chain(p, j, q):
    r = p[:, J[j]]
    p[:, j] = r @ mat(q, pos(bind[j]))


def _fore_hand_twist_angle(fore, hand_rot, hand_bind_rot):
    ref = hand_rot @ hand_bind_rot.T
    q = fore.swapaxes(-1, -2) @ between(ref[..., :, 0], fore[..., :, 0]) @ ref
    return np.arctan2(q[..., 2, 1], q[..., 1, 1])


def twist(p, s, hand, anchor=None):
    fore = rot(p[:, I('lowerarm_' + s)])
    h_bind = rot(bind[I('hand_' + s)])
    angle = np.unwrap(_fore_hand_twist_angle(fore, rot(hand), h_bind))
    if anchor is None:
        for k, share in [('01', 1.), ('02', .5)]:
            j = I('lowerarm_twist_' + k + '_' + s)
            p[:, j, :3, :3] = fore @ rx(np.degrees(angle) * share) @ rot(bind[j])
    else:
        # Preserve anchor's exact authored forearm twist at rest (0.000 deg seam) and apply only dynamic twist delta!
        anc = anchor if anchor.ndim == 4 else np.broadcast_to(anchor, p.shape)
        a_fore = rot(anc[:, I('lowerarm_' + s)])
        a_hand = rot(anc[:, I('hand_' + s)])
        a_ang = np.unwrap(_fore_hand_twist_angle(a_fore, a_hand, h_bind))
        delta = np.unwrap(angle - a_ang)
        # Keep branch within (-pi, pi] at frame 0 so identical poses yield exact 0.000 deg delta
        delta -= 2.0 * np.pi * np.round(delta[0] / (2.0 * np.pi))
        for k, share in [('01', 1.), ('02', .5)]:
            j = I('lowerarm_twist_' + k + '_' + s)
            rest_loc = a_fore.swapaxes(-1, -2) @ rot(anc[:, j])
            p[:, j, :3, :3] = fore @ rx(np.degrees(delta) * share) @ rest_loc


def soft_rot(v, sigma=1.35):
    if len(v) < 3:
        return v
    q = R.from_matrix(v).as_quat()
    q[1:] *= np.cumprod(np.where((q[:-1] * q[1:]).sum(-1) < 0, -1., 1.))[:, None]
    return R.from_quat(blur(q, sigma, axis=0, mode='nearest')).as_matrix()


def pole_reach(p, s, wrist, hand_axis=None, axis_weight=None):
    ids = [I(q + '_' + s) for q in ('clavicle', 'upperarm', 'lowerarm', 'hand')]
    cl, up, lo, h = ids
    start = pos(p[:, up])
    elbow = pos(p[:, lo])
    a = norm(pos(bind[lo]))
    d = norm(pos(bind[h]))
    ray = unit(wrist - start)
    span = np.clip(norm(wrist - start), abs(a - d) + .1, a + d - .12)
    start = wrist - ray * span[:, None]
    pole = elbow - start
    pole = unit(pole - ray * (pole * ray).sum(1)[:, None])
    along = (a * a - d * d + span * span) / (2 * span)
    perp = np.sqrt(np.maximum(0., a * a - along * along))
    mid = start + along[:, None] * ray + perp[:, None] * pole
    if hand_axis is not None:
        fore = unit(wrist - mid)
        deviation = np.degrees(np.arccos((fore * hand_axis).sum(1).clip(-1, 1)))
        gain = blur(smooth(17, 48, deviation) * .48, 2.6, axis=0)
        if axis_weight is not None:
            gain = gain * np.asarray(axis_weight)
        ideal_mid = wrist - hand_axis * d
        blended_hint = mid * (1. - gain[:, None]) + ideal_mid * gain[:, None]
        pole2 = blended_hint - start
        pole2 = unit(pole2 - ray * (pole2 * ray).sum(1)[:, None])
        mid = start + along[:, None] * ray + perp[:, None] * pole2
    p[:, cl, :3, 3] = start - mv(rot(p[:, cl]), pos(bind[up]))
    for name, i, j, x, y in [('upperarm', up, lo, start, mid), ('lowerarm', lo, h, mid, wrist)]:
        r = rot(p[:, i])
        u = orient(r, pos(bind[j]), y - x)
        shift = u @ r.swapaxes(1, 2)
        p[:, i] = mat(u, x)
        for k in ('01', '02'):
            t = I(name + '_twist_' + k + '_' + s)
            frac = norm(pos(rest[t]) - pos(rest[i])) / norm(pos(bind[j]))
            p[:, t] = mat(shift @ rot(p[:, t]), x + frac * (y - x))


def pose_fit(p, b, s, anchor=None):
    """Fit side s ('l' or 'r') hand & 5 fingers from source MDL b in free space, smoothly seating onto anchor grip.
    Returns per-frame `free` detach weight in [0, 1]."""
    if anchor is None:
        anchor = orig
    old_loc = rel(anchor)

    def idx(n):
        return I(n + '_' + s)

    def bone(i):
        return b[:, idsrc[lookup(ns[i])]]

    sig = 1 if s == 'l' else -1
    ax = np.diag([sig, sig, 1])
    h = idx('hand')

    gh = [idx(k + '_01') for k in ['index', 'middle', 'ring', 'pinky', 'thumb']] + [h]
    a = pos(inv(anchor[h]) @ anchor[gh])
    target = np.stack([pos(bone(i)) for i in gh], axis=1)
    weights = np.array([1.1, 1.1, 1., .98, .4, 1.7])
    weights /= weights.sum()
    ca = weights @ a
    cb = weights @ target
    u, _, vt = np.linalg.svd(((target - cb[:, None]) * weights[None, :, None]).transpose(0, 2, 1) @ (a - ca))
    u[:, :, 2] *= np.sign(np.linalg.det(u @ vt))[:, None]
    wr = u @ vt
    wp0 = cb - mv(wr, ca)
    hand = mat(wr, wp0)

    # For right hand during cowboy gun-spin, preserve exact trigger-finger pivot alignment to DW715 trigger guard:
    # remove the static rest palm delta (between Basilisk grip & DW715 grip) in hand-local space so spin pivot stays centered.
    if s == 'r':
        tr0 = mat(p=pos(anchor[wp]) - pos(src0[body]))
        src0_tr = tr0 @ src0
        t0_pts = np.stack([pos(src0_tr[idsrc[lookup(ns[i])]]) for i in gh], axis=0)
        cb0 = weights @ t0_pts
        u0, _, vt0 = np.linalg.svd(((t0_pts - cb0[None, :]) * weights[:, None]).T @ (a - ca))
        if np.linalg.det(u0 @ vt0) < 0:
            u0[:, 2] *= -1.0
        wr0 = u0 @ vt0
        wp0_0 = cb0 - wr0 @ ca
        hand_svd0 = mat(wr0, wp0_0)
        palm_reg = inv(hand_svd0) @ anchor[h]
        hand = hand @ palm_reg

    raw = bone(h)
    local = inv(b[:, body]) @ raw
    neutral = inv(src0[body]) @ src0[idsrc[lookup(ns[h])]]
    distance = norm(pos(local) - pos(neutral)) + 3.6 * R.from_matrix(rot(local) @ rot(neutral).T).magnitude()
    free = smooth(.25, 7.5, distance)
    lock = p[:, h]
    hand = mat(turn(rot(lock), rot(hand), free), pos(lock) + (pos(hand) - pos(lock)) * free[:, None])
    pole_reach(p, s, pos(hand), rot(hand)[:, :, 0] * sig, axis_weight=free)
    twist(p, s, hand, anchor=anchor)
    p[:, h] = hand
    p[:, idx('ik_hand')] = hand

    for d in ['index', 'middle', 'ring', 'pinky', 'thumb']:
        ids = [idx(d + '_0' + str(i)) for i in (1, 2, 3)]
        a1, a2, a3 = ids
        pa = J[a1]
        if d != 'thumb':
            chain(p, pa, rot(old_loc[pa]))
        srcq = [rot(bone(i)) @ ax for i in ids]
        ref1 = rot(p[:, pa])
        if d == 'thumb':
            base = srcq[0] @ rx(-50 if s == 'l' else -36)
            q0 = rot(bind[a1])
            err = R.from_matrix(q0.T @ ref1.swapaxes(1, 2) @ base).as_rotvec(degrees=True)
            err = blur(err, 1., axis=0)
            q = q0 @ R.from_rotvec(err.clip([-44, -54, -60], [42, 48, 61]), degrees=True).as_matrix()
            chain(p, a1, q)
            for i, j in enumerate([a2, a3], 1):
                parent = rot(p[:, J[j]])
                q0 = rot(bind[j])
                q = orient(parent @ q0, np.array([sig, 0., 0.]), srcq[i][:, :, 0] * sig)
                delta = R.from_matrix(q0.T @ parent.swapaxes(1, 2) @ q).as_rotvec(degrees=True)
                lim = np.array([5, 28, 38]) if i == 1 else np.array([3, 18, 50])
                delta = blur(delta, 1.15, axis=0).clip(-lim, lim)
                delta[:, 2] = np.maximum(-22, delta[:, 2])
                chain(p, j, q0 @ R.from_rotvec(delta, degrees=True).as_matrix())
            continue

        q0 = rot(bind[a1])
        loc = ref1.swapaxes(1, 2) @ srcq[0]
        drift = R.from_matrix(q0.T @ loc).as_rotvec(degrees=True)
        drift = blur(drift, 1.13, axis=0).clip([-26, -31, -48], [26, 31, 69])
        r0 = q0 @ R.from_rotvec(drift, degrees=True).as_matrix()
        angles = []
        for i in [1, 2]:
            r_loc = srcq[i - 1].swapaxes(1, 2) @ srcq[i]
            angles.append(blur(np.degrees(np.arctan2(r_loc[:, 1, 0], r_loc[:, 0, 0])), 1.18))
        pip, dip = angles
        bend = pip.clip(1., 99.)
        tip = dip.clip(0., 73.)
        tip = (.76 * tip + .24 * (.6 * bend)).clip(0., 70.)

        chain(p, a1, r0)
        chain(p, a2, rz(bend))
        chain(p, a3, rz(np.minimum(tip, .70 * bend + 9.)))

    local = rel(p)
    for j in arms[s]:
        if ns[j].startswith(digits):
            ref_r = np.broadcast_to(rot(old_loc[j]), (len(p), 3, 3))
            r_sm = turn(ref_r, soft_rot(rot(local[:, j]), 1.55), free)
            t0 = pos(old_loc[j])
            t1 = pos(bind[j])
            p[:, j] = p[:, J[j]] @ mat(r_sm, t0 + (t1 - t0) * free[:, None])
    return free
