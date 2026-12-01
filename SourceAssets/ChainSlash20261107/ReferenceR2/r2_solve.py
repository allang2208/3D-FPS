"""ChainSlash R2 solver: keep the in-game sword path, re-solve hilt roll and both arms.

Stage 1  dynamic programme over a hilt roll offset about the blade axis (both grasps stay locked).
Stage 2  per-arm dynamic programme over the elbow pole on the IK circle.
Stage 3  alternate the arms with left/right forearm clearance, then smooth and write native keys.
"""
import json
import sys
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as Rot
from r2_rig import (HERE, CS, Grip, unit, axis_rot, project, assemble, native_keys, NAMES)

FPS = 120
MARKERS = [['Cut1', .30], ['Cut2', .85], ['Cut3', 1.35], ['Cut4', 1.70], ['Recover', 2.22]]
PSI = np.deg2rad(np.arange(-60, 60.1, 5))
ALPHA = np.deg2rad(np.arange(-30, 60.1, 10))
PSIF = np.deg2rad(np.arange(-180, 180, 15))
DELTA = np.deg2rad(np.array([-45., -22.5, 0., 22.5, 45.]))
DTH = np.deg2rad(np.arange(-110, 110.1, 4))
BLADE = (8., 88.)          # weapon-local z of the guard top and tip (cm)
ARM_R = {'upper': 5.2, 'fore': 4.2}


def seg_dist(p0, p1, q0, q1):
    """Closest distance between segment batches (...,3)."""
    d1 = p1-p0; d2 = q1-q0; r = p0-q0
    a = (d1*d1).sum(-1); e = (d2*d2).sum(-1); f = (d2*r).sum(-1)
    c = (d1*r).sum(-1); b = (d1*d2).sum(-1)
    den = np.maximum(a*e-b*b, 1e-9)
    s = np.clip((b*f-c*e)/den, 0, 1)
    t = np.clip((b*s+f)/np.maximum(e, 1e-9), 0, 1)
    s = np.clip((b*t-c)/np.maximum(a, 1e-9), 0, 1)
    return np.linalg.norm(p0+d1*s[..., None]-(q0+d2*t[..., None]), axis=-1)


def point_seg_dist(p, a, b):
    ab = b-a; t = np.clip(((p-a)*ab).sum(-1)/np.maximum((ab*ab).sum(-1), 1e-9), 0, 1)
    return np.linalg.norm(p-(a+ab*t[..., None]), axis=-1)


def rotate_weapon(weapon, psi):
    r, p = weapon
    turn = axis_rot(r[:, 2], psi)
    return turn@r, p


class Solver:
    def __init__(self, grip, base=None):
        self.g = Grip(grip)
        rows = json.loads((HERE/'weapon_base.json').read_text())[grip] if base is None else base
        self.weapon = [(np.array(x['r']), np.array(x['p'])) for x in rows]
        self.pix = np.array([x['pix'] for x in rows]) if 'pix' in rows[0] else None
        self.bvis = np.array([x['bvis'] for x in rows]) if 'bvis' in rows[0] else None
        self.yaw = np.array([x.get('yaw', 0.) for x in rows])
        self.N = len(self.weapon)
        self.theta0 = {}
        for side in 'rl':
            a = self.g.arm[side]
            grid = np.linspace(-np.pi, np.pi, 72001)
            err = np.linalg.norm(self._elbow(a['s0'][None], a['h0'][None], side, grid)[0]-a['e0'], axis=-1)
            self.theta0[side] = float(grid[err.argmin()])

    # ---------------------------------------------------------------- vectorised arm model
    def _shoulder(self, side, h):
        a = self.g.arm[side]
        c0, s0, A, B = a['c0'], a['s0'], a['a'], a['b']
        dmax = np.sqrt(A*A+B*B+2*A*B*np.cos(np.deg2rad(20)))
        shift = .10*(h-a['h0'])
        n = np.linalg.norm(shift, axis=-1, keepdims=True)
        shift = shift*np.minimum(1, 3/np.maximum(n, 1e-9))
        target = s0+shift
        gap = np.linalg.norm(h-target, axis=-1, keepdims=True)-dmax
        target = target+unit(h-target)*np.maximum(gap, 0)
        r = np.linalg.norm(s0-c0)
        u0 = unit(s0-c0); u1 = unit(target-c0)
        ang = np.arccos(np.clip((u1*u0).sum(-1), -1, 1))
        lim = np.deg2rad(24)
        over = ang > lim
        if over.any():
            axis = unit(np.cross(u0, u1[over]))
            from scipy.spatial.transform import Rotation as Rot
            u1[over] = Rot.from_rotvec(axis*lim).apply(u0)
        s = c0+u1*r
        return s, np.linalg.norm(h-s, axis=-1)-dmax

    def _elbow(self, s, h, side, th):
        a = self.g.arm[side]; A, B = a['a'], a['b']
        dv = h-s; d = np.linalg.norm(dv, axis=-1, keepdims=True); ax = dv/d
        d = np.minimum(d, A+B-1e-3)
        along = (A*A-B*B+d*d)/(2*d)
        rad = np.sqrt(np.maximum(0, A*A-along*along))
        ref = unit(np.array([.42 if side == 'r' else -.42, -.10, -1.]))
        pref = unit(ref-ax*(ax*ref).sum(-1, keepdims=True))
        sv = np.cross(ax, pref)*(1 if side == 'r' else -1)
        pole = np.cos(th)[None, :, None]*pref[:, None]+np.sin(th)[None, :, None]*sv[:, None]
        e = (s+ax*along)[:, None]+pole*rad[:, None]
        self._hinge = np.cross(pole, np.broadcast_to(ax[:, None], pole.shape))
        return e

    def arm_terms(self, side, weapons, th, yaw=0.):
        """weapons: list of (R,p) length M. th: (K,). yaw: torso turn per weapon (scalar or (M,)).
        Anatomy is evaluated in the torso frame, camera relations in camera space."""
        a = self.g.arm[side]
        rl, pl = a['hand_local']
        R = np.stack([w[0] for w in weapons]); P = np.stack([w[1] for w in weapons])
        M = len(P)
        yaw = np.broadcast_to(np.asarray(yaw, float), (M,))
        c, sn = np.cos(yaw), np.sin(yaw)
        Mt = np.zeros((M, 3, 3)); Mt[:, 0, 0] = c; Mt[:, 0, 1] = -sn; Mt[:, 1, 0] = sn; Mt[:, 1, 1] = c; Mt[:, 2, 2] = 1
        Mc = np.swapaxes(Mt, 1, 2)
        pv = Grip.TORSO_PIVOT
        rh_c = R@rl; h = P+R@pl
        rh = Mt@rh_c; h_t = pv+np.einsum('mij,mj->mi', Mt, h-pv)
        s_t, over = self._shoulder(side, h_t)
        e_t = self._elbow(s_t, h_t, side, th)
        u = e_t-s_t[:, None]; l = h_t[:, None]-e_t
        lu = unit(l); uu = unit(u)
        flex = np.degrees(np.arccos(np.clip((uu*lu).sum(-1), -1, 1)))
        # hinge-only forearm frame vs palm frame: axial roll phi and wrist bend.
        dh = rh@self.g.idle['hand_'+side][0].T
        carried = np.einsum('mij,j->mi', dh, unit(a['l0']))
        bend = np.degrees(np.arccos(np.clip((carried[:, None]*lu).sum(-1), -1, 1)))
        # build hinge frames: x along upper, z = plane normal
        def frames(x, nrm):
            x = unit(x); z = unit(nrm-x*(nrm*x).sum(-1, keepdims=True)); y = np.cross(z, x)
            return np.stack((x, y, z), -1)
        f0 = frames(a['u0'][None], np.cross(a['u0'], a['l0'])[None])[0]
        du = frames(u, self._hinge)@f0.T
        fl = np.einsum('mkij,j->mki', du, unit(a['l0']))
        # forearm hinge df = swing(fl -> lu) du ; palm frame hf = swing(carried -> lu) dh
        def swing_b(x, y):
            v = np.cross(x, y); c = (x*y).sum(-1)
            k = np.zeros(v.shape[:-1]+(3, 3))
            k[..., 0, 1], k[..., 0, 2], k[..., 1, 0] = -v[..., 2], v[..., 1], v[..., 2]
            k[..., 1, 2], k[..., 2, 0], k[..., 2, 1] = -v[..., 0], -v[..., 1], v[..., 0]
            return np.eye(3)+k+k@k/np.maximum(1+c, 1e-6)[..., None, None]
        df = swing_b(fl, lu)@du
        hf = swing_b(np.broadcast_to(carried[:, None], lu.shape), lu)@dh[:, None]
        rel = hf@np.swapaxes(df, -1, -2)
        # twist about lu
        tr = rel[..., 0, 0]+rel[..., 1, 1]+rel[..., 2, 2]
        w = np.sqrt(np.maximum(1+tr, 1e-12))/2
        vx = (rel[..., 2, 1]-rel[..., 1, 2])/(4*w); vy = (rel[..., 0, 2]-rel[..., 2, 0])/(4*w); vz = (rel[..., 1, 0]-rel[..., 0, 1])/(4*w)
        phi = np.degrees(2*np.arctan2(vx*lu[..., 0]+vy*lu[..., 1]+vz*lu[..., 2], w))
        # humerus roll relative to a pure swing from idle
        sw = swing_b(np.broadcast_to(unit(a['u0']), uu.shape), uu)
        relu = du@np.swapaxes(sw, -1, -2)
        tr = relu[..., 0, 0]+relu[..., 1, 1]+relu[..., 2, 2]
        w = np.sqrt(np.maximum(1+tr, 1e-12))/2
        ux = (relu[..., 2, 1]-relu[..., 1, 2])/(4*w); uy = (relu[..., 0, 2]-relu[..., 2, 0])/(4*w); uz = (relu[..., 1, 0]-relu[..., 0, 1])/(4*w)
        uroll = np.degrees(2*np.arctan2(ux*uu[..., 0]+uy*uu[..., 1]+uz*uu[..., 2], w))
        # back to camera space for every relation with the view and the blade
        s = pv+np.einsum('mij,mj->mi', Mc, s_t-pv)
        e = pv+np.einsum('mij,mkj->mki', Mc, e_t-pv)
        l = np.einsum('mij,mkj->mki', Mc, l); u = np.einsum('mij,mkj->mki', Mc, u)
        # blade and camera relations
        g0 = P+R[:, :, 2]*BLADE[0]; g1 = P+R[:, :, 2]*BLADE[1]
        fore_end = e+.80*l
        blade_d = seg_dist(e, fore_end, g0[:, None], g1[:, None])
        cam_d = np.minimum(point_seg_dist(np.zeros(3), s[:, None], e), point_seg_dist(np.zeros(3), e, h[:, None]))
        # forearm in front of the hilt on screen
        hilt_px = project(P); vis = (hilt_px[:, 0] > 0) & (hilt_px[:, 0] < 480) & (hilt_px[:, 1] > 0) & (hilt_px[:, 1] < 270)
        mid = e+.45*l
        mid_px = project(mid)
        occl = (np.linalg.norm(mid_px-hilt_px[:, None], axis=-1) < 30) & (mid[..., 1] < P[:, None, 1]-4) & vis[:, None]
        e_px = project(e)
        e_in = (e_px[..., 0] > -20) & (e_px[..., 0] < 500) & (e_px[..., 1] > -20) & (e_px[..., 1] < 290)
        m_px = project(mid)
        m_in = (m_px[..., 0] > -10) & (m_px[..., 0] < 490) & (m_px[..., 1] > -10) & (m_px[..., 1] < 280)
        um = s[:, None]+.6*u
        u_px = project(um)
        u_in = (u_px[..., 0] > -10) & (u_px[..., 0] < 490) & (u_px[..., 1] > -10) & (u_px[..., 1] < 280)
        return dict(s=s, e=e, h=h, l=l, flex=flex, bend=bend, phi=phi, uroll=uroll, over=over,
                    blade=blade_d, cam=cam_d, occl=occl.astype(float), e_in=e_in.astype(float),
                    m_in=m_in.astype(float), u_in=u_in.astype(float), mid=mid, um=um, hvis=vis.astype(float))

    def arm_cost(self, side, T, th):
        lim_b = 26. if side == 'r' else 22.
        c = (np.maximum(0, np.abs(T['phi'])-48)/14)**2
        c += (np.maximum(0, T['bend']-lim_b)/9)**2
        c += (np.maximum(0, T['over'])[:, None]/1.5)**2*8
        c += (np.maximum(0, 22-T['flex'])/6)**2+(np.maximum(0, T['flex']-138)/8)**2
        c += (np.maximum(0, 9-T['e'][..., 1])/3)**2
        c += .4*(np.maximum(0, T['e'][..., 2]-T['h'][:, None, 2]-4)/8)**2
        c += (np.maximum(0, np.abs(T['uroll'])-70)/18)**2
        c += (np.maximum(0, 6.5-T['blade'])/2)**2
        c += (np.maximum(0, 18-T['cam'])/4)**2
        c += .8*T['occl']
        off = 1+5*(1-T['hvis'])[:, None]      # arms should leave the picture with the hilt
        c += T['e_in']*(np.maximum(0, 32-T['e'][..., 1])/5)**2*2*off
        c += T['m_in']*(np.maximum(0, 30-T['mid'][..., 1])/5)**2*off
        c += T['u_in']*(np.maximum(0, 26-T['um'][..., 1])/5)**2*off
        c += .25*((th-self.theta0[side])/np.deg2rad(75))**2
        return c

    # ---------------------------------------------------------------- dynamic programmes
    def attitudes(self, i):
        """Candidate blade attitudes at frame i around the target on-screen blade direction
        (screen offset DELTA x tilt out of the picture plane ALPHA x roll about the blade PSIF)."""
        r0, P = self.weapon[i]
        pix = self.pix[i] if self.pix is not None else project(P+r0[:, 2]*60.)-project(P)
        rh = unit(P)
        out = []
        for dl in DELTA:
            c, s = np.cos(dl), np.sin(dl)
            px = np.array([c*pix[0]-s*pix[1], s*pix[0]+c*pix[1]])
            v = np.array([px[0], 0., -px[1]])
            vp = unit(v-rh*np.dot(v, rh))
            b = np.cos(ALPHA)[:, None]*vp+np.sin(ALPHA)[:, None]*rh              # (A,3)
            xr = unit(np.cross(rh, b)); yr = np.cross(b, xr)
            x = np.cos(PSIF)[None, :, None]*xr[:, None]+np.sin(PSIF)[None, :, None]*yr[:, None]
            bb = np.broadcast_to(b[:, None], x.shape)
            y = np.cross(bb, x)
            out.append(np.stack((x, y, bb), -1).reshape(-1, 3, 3))
        return np.concatenate(out), P

    def solve_attitude(self, ths):
        N = self.N; S = len(DELTA)*len(ALPHA)*len(PSIF)
        cost = np.zeros((N, S)); quats = np.zeros((N, S, 4))
        al = np.tile(np.repeat(ALPHA, len(PSIF)), len(DELTA))
        dl = np.repeat(DELTA, len(ALPHA)*len(PSIF))
        for i in range(N):
            Rs, P = self.attitudes(i)
            quats[i] = Rot.from_matrix(Rs).as_quat()
            ws = [(r, P) for r in Rs]
            for side in 'rl':
                T = self.arm_terms(side, ws, ths[side], self.yaw[i])
                cost[i] += self.arm_cost(side, T, ths[side]).min(1)
            tip = P+Rs[:, :, 2]*BLADE[1]; g0 = P+Rs[:, :, 2]*BLADE[0]
            cam = point_seg_dist(np.zeros(3), g0, tip)
            cost[i] += (np.maximum(0, 13-cam)/3)**2+(np.maximum(0, 8-tip[:, 1])/4)**2+.35*(al/np.deg2rad(40))**2
            seen = self.bvis is None or self.bvis[i]
            cost[i] += (dl/np.deg2rad(15))**2*1.5 if seen else (dl/np.deg2rad(45))**2*.2
            if not seen:
                pts = P[None, None]+Rs[:, None, :, 2]*np.linspace(20, 88, 6)[None, :, None]
                px = project(pts)
                inside = (px[..., 0] > 0) & (px[..., 0] < 480) & (px[..., 1] > 0) & (px[..., 1] < 270) & (pts[..., 1] > 2)
                cost[i] += 3*inside.mean(1)
        # pin both ends to the idle grasp attitude
        def nearest(i):
            q = Rot.from_matrix(self.weapon[i][0]).as_quat()
            return int(np.argmax(np.abs(quats[i]@q)))
        pin0, pin1 = nearest(0), nearest(N-1)
        cost[0] += 1e6; cost[0, pin0] -= 1e6; cost[-1] += 1e6; cost[-1, pin1] -= 1e6
        acc = cost[0].copy(); back = []
        for i in range(1, N):
            ang = 2*np.arccos(np.clip(np.abs(quats[i-1]@quats[i].T), 0, 1))
            tot = acc[:, None]+(ang/np.deg2rad(4.))**2*.35+(np.maximum(0, ang-np.deg2rad(16))/np.deg2rad(2))**2
            b = tot.argmin(0); back.append(b); acc = tot.min(0)+cost[i]
        path = [int(acc.argmin())]
        for b in back[::-1]:
            path.append(int(b[path[-1]]))
        path = path[::-1]
        q = np.array([quats[i, k] for i, k in enumerate(path)])
        for i in range(1, N):
            if q[i]@q[i-1] < 0:
                q[i] = -q[i]
        q = unit(gaussian_filter1d(q, 2.5, axis=0, mode='nearest'))
        R = Rot.from_quat(q).as_matrix()
        # distribute the grid residual at both ends back onto the exact idle attitude
        t = np.arange(N)
        for end, span in ((0, 14), (N-1, 24)):
            fix = Rot.from_matrix(self.weapon[end][0]@R[end].T).as_rotvec()
            w = np.clip(1-np.abs(t-end)/span, 0, 1); w = w*w*(3-2*w)
            R = Rot.from_rotvec(fix[None]*w[:, None]).as_matrix()@R
        self.ws = [(R[i], self.weapon[i][1]) for i in range(N)]
        self.att_cost = cost[np.arange(N), path]

    @staticmethod
    def dp(cost, step, pin_first=None, pin_last=None, pair=None):
        n, k = cost.shape
        cost = cost.copy()
        if pin_first is not None:
            cost[0] += 1e6*(np.arange(k) != pin_first)
        if pin_last is not None:
            cost[-1] += 1e6*(np.arange(k) != pin_last)
        idx = np.arange(k)
        trans = step(idx[:, None], idx[None, :])
        acc = cost[0].copy(); back = []
        for i in range(1, n):
            tot = acc[:, None]+trans
            b = tot.argmin(0); back.append(b); acc = tot.min(0)+cost[i]
        path = [int(acc.argmin())]
        for b in back[::-1]:
            path.append(int(b[path[-1]]))
        return np.array(path[::-1])

    def solve(self, roll=None, verbose=True):
        N = self.N
        ths = {s: self.theta0[s]+DTH for s in 'rl'}
        zero_th = int(np.argmin(np.abs(DTH)))
        if roll is None:
            self.solve_attitude(ths)
        else:
            self.ws = [(r, w[1]) for r, w in zip(roll, self.weapon)]
        self.roll = [w[0] for w in self.ws]
        ws = self.ws
        theta = {}
        terms = {s: self.arm_terms(s, ws, ths[s], self.yaw) for s in 'rl'}
        base = {s: self.arm_cost(s, terms[s], ths[s]) for s in 'rl'}
        extra = {s: np.zeros_like(base[s]) for s in 'rl'}
        for it in range(4):
            for side in 'rl':
                path = self.dp(base[side]+extra[side], lambda a, b: ((DTH[a]-DTH[b])/np.deg2rad(3.))**2*.5, zero_th, zero_th)
                theta[side] = path
            # arm-to-arm clearance with the other arm's current solution
            for side, other in (('r', 'l'), ('l', 'r')):
                To, Ts = terms[other], terms[side]
                k = theta[other]; i = np.arange(N)
                oe, os_, oh = To['e'][i, k], To['s'], To['h']
                # forearms (elbow -> 75%), upper arms; hands meet on the hilt by design
                d_ff = seg_dist(Ts['e'], Ts['e']+.72*Ts['l'], oe[:, None], (oe+.72*(oh-oe))[:, None])
                d_uf = seg_dist(Ts['s'][:, None], Ts['e'], oe[:, None], (oe+.72*(oh-oe))[:, None])
                d_fu = seg_dist(Ts['e'], Ts['e']+.72*Ts['l'], os_[:, None], oe[:, None])
                need_ff = 2*ARM_R['fore']+.6; need_uf = ARM_R['upper']+ARM_R['fore']+.6
                extra[side] = (np.maximum(0, need_ff-d_ff)/1.2)**2*2+(np.maximum(0, need_uf-d_uf)/1.2)**2*2+(np.maximum(0, need_uf-d_fu)/1.2)**2*2
        self.theta = {s: gaussian_filter1d(ths[s][theta[s]], 2.5, mode='nearest') for s in 'rl'}
        for s in 'rl':
            self.theta[s][0] = self.theta[s][-1] = self.theta0[s]
        return self

    # ---------------------------------------------------------------- output
    def poses(self):
        out, infos = [], []
        for i in range(self.N):
            info = {}
            pose = assemble(self.g, self.ws[i], {s: self.theta[s][i] for s in 'rl'}, info, self.yaw[i])
            if i in (0, self.N-1):
                pose = {k: (v[0].copy(), v[1].copy()) for k, v in self.g.idle.items()}
            out.append(pose); infos.append(info)
        return out, infos

    def write(self, path, poses):
        prev = {}
        frames = [native_keys(p, self.g.scale, prev) for p in poses]
        payload = dict(skeleton=self.g.skeleton, fps=FPS, frames=frames, reference_start=37.3, reference_end=40.,
                       markers=MARKERS, stage='playable_skill_r2', weapon_requirement='two_handed_sword',
                       revision='ReferenceR2',
                       weapon=[dict(r=w[0].round(6).tolist(), p=w[1].round(4).tolist()) for w in self.ws],
                       torso_yaw_deg=np.degrees(self.yaw).round(3).tolist(),
                       elbow_pole_deg={s: np.degrees(self.theta[s]).round(3).tolist() for s in 'rl'})
        path.write_text(json.dumps(payload, separators=(',', ':')))


def metrics(solver, infos):
    rep = {}
    for side in 'rl':
        phi = np.array([x[side]['phi'] for x in infos]); bend = np.array([x[side]['bend'] for x in infos])
        flex = np.array([x[side]['flex'] for x in infos]); over = np.array([x[side]['overreach'] for x in infos])
        rep[side] = dict(phi=[float(phi.min()), float(phi.max())], bend_max=float(bend.max()),
                         flex=[float(flex.min()), float(flex.max())], overreach_max=float(over.max()))
    return rep


def soft_limit(v, start, span):
    a = np.abs(v)
    return np.sign(v)*(np.minimum(a, start)+span*np.tanh(np.maximum(0, a-start)/span))


def reach_weapon(grip, rows, depth_pref=38.):
    """Keep the installed screen path of the hilt where it is in the picture; re-solve its depth along
    the camera ray (and, offscreen or at a cross-body extreme, pull it towards the guard position) so
    both grasps stay inside anatomical reach. The installed clip carried the shoulders up to 1.4 m."""
    sv = Solver.__new__(Solver); sv.g = Grip(grip)
    R = np.array([r['r'] for r in rows]); P = np.array([r['p'] for r in rows])
    N = len(P)
    pix = project(P+R[:, :, 2]*60.)-project(P)
    pts = P[:, None]+R[:, None, :, 2]*np.linspace(20, 88, 6)[None, :, None]
    bpx = project(pts)
    bvis = ((bpx[..., 0] > 0) & (bpx[..., 0] < 480) & (bpx[..., 1] > 0) & (bpx[..., 1] < 270) & (pts[..., 1] > 2)).any(1)
    bvis = np.convolve(bvis.astype(float), np.ones(9), 'same') > 0
    u = P[:, [0, 2]]/P[:, 1:2]
    u = np.stack((soft_limit(u[:, 0], 1.25, .60), soft_limit(u[:, 1], .75, 1.0)), 1)
    ray = np.stack((u[:, 0], np.ones(N), u[:, 1]), 1)
    target_px = project(ray)
    # The chest turns after the hands (about half the hilt azimuth, at most 28 degrees); the camera stays.
    az = np.arctan(u[:, 0])-np.arctan(P[0, 0]/P[0, 1])
    yaw = gaussian_filter1d(np.clip(.5*az, -np.deg2rad(28), np.deg2rad(28)), 6., mode='nearest')
    ramp = np.clip(np.arange(N)/14, 0, 1)*np.clip((N-1-np.arange(N))/30, 0, 1)
    yaw *= ramp*ramp*(3-2*ramp)
    pv = Grip.TORSO_PIVOT
    Mt = np.stack([np.array([[np.cos(y), -np.sin(y), 0], [np.sin(y), np.cos(y), 0], [0, 0, 1]]) for y in yaw])
    vis = (target_px[:, 0] > -6) & (target_px[:, 0] < 486) & (target_px[:, 1] > -6) & (target_px[:, 1] < 276)
    c0 = sv.g.weapon0[1]
    depths = np.arange(20., 56.1, 2.); kappa = np.array([1., .92, .84, .76, .68, .60])
    D = np.repeat(depths, len(kappa)); K = np.tile(kappa, len(depths))
    cost = np.zeros((N, len(D)))
    for j in range(len(D)):
        Pj = c0+K[j]*(ray*D[j]-c0)
        px = project(Pj)
        err = np.linalg.norm(px-target_px, axis=-1)
        inside = np.minimum.reduce([px[:, 0]+10, 490-px[:, 0], px[:, 1]+10, 280-px[:, 1]])
        cost[:, j] += np.where(vis, (err/8)**2, (np.maximum(0, inside)/5)**2+(err/80)**2)
        for side in 'rl':
            rl, pl = sv.g.arm[side]['hand_local']
            h = Pj+R@pl
            h = pv+np.einsum('mij,mj->mi', Mt, h-pv)
            _, over = sv._shoulder(side, h)
            a = sv.g.arm[side]
            dmin = np.sqrt(a['a']**2+a['b']**2+2*a['a']*a['b']*np.cos(np.deg2rad(135)))
            near = dmin+3-np.linalg.norm(h-a['s0'], axis=-1)
            cost[:, j] += (np.maximum(0, over+2.)/1.)**2*6+(np.maximum(0, near)/2)**2
        tip0 = Pj+R[:, :, 2]*BLADE[0]; tip1 = Pj+R[:, :, 2]*BLADE[1]
        cam = point_seg_dist(np.zeros(3), tip0, tip1)
        cost[:, j] += (np.maximum(0, 14-cam)/3)**2+.25*((Pj[:, 1]-depth_pref)/10)**2+(np.maximum(0, 28-Pj[:, 1])/2.5)**2
    z = int(np.argmin(np.abs(D-P[0, 1])+np.abs(K-1)*100))
    step = lambda a, b: ((D[a]-D[b])/1.5)**2*.5+((K[a]-K[b])/.03)**2*.5
    path = Solver.dp(cost, step, z, z)
    Pn = c0+K[path][:, None]*(ray*D[path][:, None]-c0)
    Pn = gaussian_filter1d(Pn, 3., axis=0, mode='nearest')
    ramp = np.clip(np.arange(N)/10, 0, 1)*np.clip((N-1-np.arange(N))/10, 0, 1)
    Pn = P+(Pn-P)*(ramp*ramp*(3-2*ramp))[:, None]
    return [dict(r=R[i].tolist(), p=Pn[i].tolist(), pix=pix[i].tolist(), bvis=bool(bvis[i]), yaw=float(yaw[i]))
            for i in range(N)]


if __name__ == '__main__':
    grips = sys.argv[1:] or ['Standard', 'LongGrip']
    roll = None
    for grip in grips:
        base = reach_weapon(grip, json.loads((HERE/'weapon_base.json').read_text())[grip])
        sv = Solver(grip, base).solve(roll=roll)
        roll = sv.roll
        poses, infos = sv.poses()
        out = HERE/f'{grip}.json'
        sv.write(out, poses)
        print(grip, json.dumps(metrics(sv, infos)), flush=True)
