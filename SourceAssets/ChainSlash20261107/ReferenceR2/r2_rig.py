"""ChainSlash R2 rig helpers: native keys <-> camera-space poses, arm IK writer, skin preview.

Camera space (canonical): centimetres, viewmodel camera at the origin, +X right, +Y forward, +Z up.
This is UE viewmodel space with Y mirrored, identical to the earlier ChainSlash review renders.
"""
from pathlib import Path
import json
import numpy as np
from scipy.spatial.transform import Rotation as Rot

HERE = Path(__file__).resolve().parent
CS = HERE.parent
SA = CS.parent
PARENTS = json.loads((SA/'SwordUppercut20261003/GripRecoveryV15/inputs.json').read_text())['parents']
NAMES = list(PARENTS)
C = np.diag([1., -1., 1.])
GRIPS = ('Standard', 'LongGrip')
# Skin stations of the accepted V7/V9 bare forearm (V46 measurement): share of axial palm roll.
TWIST_SHARE = {'lowerarm_twist_02': .274, 'lowerarm_twist_01': .863}
FOCAL = 135/np.tan(np.deg2rad(37.5))   # 480x270 raster, 75 deg vertical


def unit(v):
    v = np.asarray(v, float)
    return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def axis_rot(axis, angle):
    return Rot.from_rotvec(unit(axis)*angle).as_matrix()


def swing(a, b):
    """Shortest rotation taking direction a to direction b."""
    a, b = unit(a), unit(b)
    v = np.cross(a, b); c = float(np.dot(a, b))
    if c < -.999999:
        perp = unit(np.cross(a, [1, 0, 0]) if abs(a[0]) < .9 else np.cross(a, [0, 1, 0]))
        return axis_rot(perp, np.pi)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3)+k+k@k/(1+c)


def frame(axis, normal):
    x = unit(axis); z = unit(normal-x*np.dot(normal, x)); y = np.cross(z, x)
    return np.column_stack((x, y, z))


def twist_angle(Rm, axis):
    q = Rot.from_matrix(Rm).as_quat()   # x y z w
    a = 2*np.arctan2(np.dot(q[:3], unit(axis)), q[3])
    return (a+np.pi) % (2*np.pi)-np.pi


def project(v):
    v = np.asarray(v, float)
    d = np.maximum(v[..., 1], .5)
    return np.stack((240+FOCAL*v[..., 0]/d, 135-FOCAL*v[..., 2]/d), -1)


# ----------------------------------------------------------------------------------------------
# native key conversion
def key_matrix(k):
    m = np.eye(4)
    m[:3, :3] = Rot.from_quat([k['q'][1], k['q'][2], k['q'][3], k['q'][0]]).as_matrix()*np.array(k['s'])
    m[:3, 3] = k['p']
    return m


def globalize(rows):
    out = {}
    def get(n):
        if n not in out:
            par = PARENTS[n]
            out[n] = get(par)@key_matrix(rows[n]) if par in rows else key_matrix(rows[n])
        return out[n]
    for n in NAMES:
        get(n)
    return out


def to_camera(world_ue):
    """UE world matrices (with scale) -> {name: (R 3x3, p cm)} plus world scales."""
    pose, scale = {}, {}
    for n, m in world_ue.items():
        s = np.linalg.norm(m[:3, :3], axis=0)
        pose[n] = (C@(m[:3, :3]/s)@C, C@m[:3, 3])
        scale[n] = s
    return pose, scale


def native_keys(pose, scale, previous):
    world = {}
    for n in NAMES:
        r, p = pose[n]
        m = np.eye(4); m[:3, :3] = (C@r@C)*scale[n]; m[:3, 3] = C@p
        world[n] = m
    out = {}
    for n in NAMES:
        par = PARENTS[n]
        local = np.linalg.inv(world[par])@world[n] if par in world else world[n]
        s = np.linalg.norm(local[:3, :3], axis=0)
        q = Rot.from_matrix(local[:3, :3]/s).as_quat()   # x y z w
        q = np.array([q[3], q[0], q[1], q[2]])
        if n in previous and np.dot(previous[n], q) < 0:
            q = -q
        previous[n] = q
        out[n] = {'p': local[:3, 3].tolist(), 'q': q.tolist(), 's': s.tolist()}
    return out


def descendants(name):
    res = {name}
    for n in NAMES:
        par = PARENTS[n]
        while par in PARENTS:
            if par == name:
                res.add(n); break
            par = PARENTS[par]
    return res


HANDS = {side: descendants('hand_'+side) | {'ik_hand_'+side} for side in 'lr'}
WEAPON = descendants('WPN_root') | {'ik_hand_gun'}


class Grip:
    def __init__(self, grip):
        data = json.loads((CS/'grip_poses.json').read_text())[grip]
        self.name = grip
        self.skeleton = data['skeleton']
        self.idle, self.scale = to_camera(globalize(data['idle']))
        self.arm = {}
        for side in 'lr':
            n = lambda b: b+'_'+side
            c0 = self.idle[n('clavicle')][1]; s0 = self.idle[n('upperarm')][1]
            e0 = self.idle[n('lowerarm')][1]; h0 = self.idle[n('hand')][1]
            self.arm[side] = dict(c0=c0, s0=s0, e0=e0, h0=h0, a=np.linalg.norm(e0-s0), b=np.linalg.norm(h0-e0),
                                  u0=e0-s0, l0=h0-e0, n0=np.cross(e0-s0, h0-e0),
                                  hand_local=self.idle_weapon_inverse(n('hand')))

    def idle_weapon_inverse(self, bone):
        rw, pw = self.idle['WPN_root']; rb, pb = self.idle[bone]
        return rw.T@rb, rw.T@(pb-pw)

    @property
    def weapon0(self):
        return self.idle['WPN_root']

    def hand_world(self, side, weapon):
        rw, pw = weapon; rl, pl = self.arm[side]['hand_local']
        return rw@rl, pw+rw@pl

    TORSO_PIVOT = np.array([0., -6., -21.])
    ARM_CHAIN = ('clavicle', 'upperarm', 'upperarm_twist_01', 'upperarm_twist_02', 'lowerarm',
                 'lowerarm_twist_01', 'lowerarm_twist_02', 'hand')

    def yawed(self, yaw):
        """Arm rest references after a torso turn about a vertical axis behind the clavicles.
        Positive yaw turns the chest towards +X (camera right); the camera itself stays put."""
        key = round(float(yaw), 6)
        cache = self.__dict__.setdefault('_yaw_cache', {})
        if key in cache:
            return cache[key]
        ry = axis_rot([0, 0, 1], -yaw); pv = self.TORSO_PIVOT
        idle = dict(self.idle)
        for side in 'lr':
            for b in self.ARM_CHAIN:
                r, p = self.idle[b+'_'+side]
                idle[b+'_'+side] = (ry@r, pv+ry@(p-pv))
        arm = {}
        for side, a in self.arm.items():
            t = lambda v: pv+ry@(v-pv)
            arm[side] = dict(a, c0=t(a['c0']), s0=t(a['s0']), e0=t(a['e0']), h0=t(a['h0']),
                             u0=ry@a['u0'], l0=ry@a['l0'], n0=ry@a['n0'])
        cache[key] = (idle, arm, ry)
        return cache[key]


# ----------------------------------------------------------------------------------------------
def elbow_on_circle(s, h, a, b, theta, side, with_normal=False, ry=None):
    """Elbow position on the IK circle; theta=0 is the down-and-outward pole (in the torso frame)."""
    d_vec = h-s; d = np.linalg.norm(d_vec); ax = d_vec/d
    d = min(d, a+b-1e-3)
    along = (a*a-b*b+d*d)/(2*d)
    rad = np.sqrt(max(0., a*a-along*along))
    ref = unit(np.array([.42 if side == 'r' else -.42, -.10, -1.]))
    if ry is not None:
        ref = ry@ref
    pref = unit(ref-ax*np.dot(ref, ax))
    side_vec = np.cross(ax, pref)
    if side == 'l':
        side_vec = -side_vec
    pole = np.cos(theta)*pref+np.sin(theta)*side_vec
    e = s+ax*along+pole*rad
    # Hinge normal (same sense as upper x fore) stays defined at full extension.
    return (e, np.cross(pole, ax)) if with_normal else e


def clavicle_shoulder(grip, side, h, follow=.10, reach_flex_deg=20., limit_deg=24., arm=None):
    arm = arm or grip.arm[side]
    c0, s0, a, b = arm['c0'], arm['s0'], arm['a'], arm['b']
    dmax = np.sqrt(a*a+b*b+2*a*b*np.cos(np.deg2rad(reach_flex_deg)))
    shift = follow*(h-arm['h0'])
    n = np.linalg.norm(shift)
    if n > 3.:
        shift *= 3./n
    target = s0+shift
    gap = np.linalg.norm(h-target)-dmax
    if gap > 0:
        target = target+unit(h-target)*gap
    r = np.linalg.norm(s0-c0)
    u0 = unit(s0-c0); u1 = unit(target-c0)
    ang = np.arccos(np.clip(np.dot(u0, u1), -1, 1))
    if ang > np.deg2rad(limit_deg):
        u1 = axis_rot(np.cross(u0, u1), np.deg2rad(limit_deg))@u0
    qc = swing(u0, u1)
    return c0+u1*r, qc, np.linalg.norm(h-(c0+u1*r))-dmax


def solve_arm_bones(grip, side, pose, weapon, theta, out=None, yaw=0.):
    """Write clavicle / upper arm / forearm / twist helpers for one side into pose.

    The palm and fingers already follow the weapon. The humerus roll follows the elbow hinge plane,
    the forearm takes hinge flexion only, and the axial palm roll is spread over the measured
    twist stations, so no single joint takes the whole pronation. A torso turn (yaw) rotates the
    rest references of the whole arm chain; the camera does not turn.
    """
    I, arm, ry = grip.yawed(yaw)
    arm = arm[side]
    n = lambda b: b+'_'+side
    rh, h = pose[n('hand')]
    s, qc, overreach = clavicle_shoulder(grip, side, h, arm=arm)
    e, hinge = elbow_on_circle(s, h, arm['a'], arm['b'], theta, side, True, ry)
    u, l = e-s, h-e
    du = frame(u, hinge)@frame(arm['u0'], arm['n0']).T
    df = swing(du@arm['l0'], l)@du
    dh = rh@I[n('hand')][0].T
    hand_frame = swing(dh@arm['l0'], l)@dh
    phi = twist_angle(hand_frame@df.T, l)
    bend = np.degrees(np.arccos(np.clip(np.dot(unit(l), unit(dh@arm['l0'])), -1, 1)))
    lu = unit(l)
    pose[n('clavicle')] = (qc@I[n('clavicle')][0], I[n('clavicle')][1])
    pose[n('upperarm')] = (du@I[n('upperarm')][0], s)
    for t in ('upperarm_twist_01', 'upperarm_twist_02'):
        pose[n(t)] = (du@I[n(t)][0], s+du@(I[n(t)][1]-arm['s0']))
    pose[n('lowerarm')] = (df@I[n('lowerarm')][0], e)
    for t, share in TWIST_SHARE.items():
        pose[n(t)] = (axis_rot(lu, phi*share)@df@I[n(t)][0], e+df@(I[n(t)][1]-arm['e0']))
    if out is not None:
        out.update(s=s, e=e, h=h, phi=np.degrees(phi), bend=bend, overreach=overreach,
                   flex=np.degrees(np.arccos(np.clip(np.dot(unit(u), unit(l)), -1, 1))))
    return pose


def assemble(grip, weapon, thetas, info=None, yaw=0.):
    rw, pw = weapon; rw0, pw0 = grip.weapon0
    rc = rw@rw0.T; pc = pw-rc@pw0
    pose = {k: (v[0].copy(), v[1].copy()) for k, v in grip.idle.items()}
    for n in WEAPON | HANDS['l'] | HANDS['r']:
        r, p = grip.idle[n]
        pose[n] = (rc@r, rc@p+pc)
    for side in 'rl':
        o = {} if info is not None else None
        solve_arm_bones(grip, side, pose, weapon, thetas[side], o, yaw)
        if info is not None:
            info[side] = o
    return pose


# ----------------------------------------------------------------------------------------------
class Skin:
    """Linear blend skin preview from the sampled V7 bind (frame 0 of the earlier review sample is idle)."""
    def __init__(self, grip):
        rig = np.load(CS/f'Review/{grip}-rig.npz')
        v0 = np.load(CS/f'Review/{grip}-verts.npy', mmap_mode='r')[0].astype(np.float64)
        names = [str(x) for x in rig['names']]
        w = rig['weights'].astype(np.float64)
        w /= np.maximum(w.sum(1, keepdims=True), 1e-9)
        self.names = names; self.tri = rig['tri'].astype(np.int64)
        k0 = np.einsum('nij,njk->nik', rig['mats'][0], np.linalg.inv(rig['rest']))
        blend = np.einsum('vn,nij->vij', w, k0)
        vh = np.c_[v0, np.ones(len(v0))]
        self.bind = np.einsum('vij,vj->vi', np.linalg.inv(blend), vh)
        self.k0 = k0; self.w = w
        self.active = np.where(w.max(0) > 0)[0]

    def deform(self, grip, pose):
        """pose: camera-space (R, p cm). Returns vertices in camera cm."""
        mats = np.zeros((len(self.names), 4, 4))
        for i in self.active:
            n = self.names[i]
            r1, p1 = pose[n]; r0, p0 = grip.idle[n]
            rel = np.eye(4); rel[:3, :3] = r1@r0.T; rel[:3, 3] = (p1-r1@r0.T@p0)*.01
            mats[i] = rel@self.k0[i]
        blend = np.einsum('vn,nij->vij', self.w[:, self.active], mats[self.active])
        return np.einsum('vij,vj->vi', blend, self.bind)[:, :3]*100.
