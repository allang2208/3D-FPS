"""BriarHood R6: Extended outward arm reach, wider shearing sweep, tighter closed blade angle,
and faster, higher-impact AttackClip & AttackFlurry on the exact R5 79-bone skeleton.
AttackRush and all other 8 animations stay identical to R5.
"""
import os, sys
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS'] = '1'
from combat_r4 import *
from combat_r5 import Hinge, turn, planes, rms_axis
from beats_r6 import RANGES, IMPACTS, profile, poses, CLOSE_R6
from reactions_r3 import lagged
from sleeve_r5 import refine


class HingeR6(Hinge):
    def solve(self, shoulder, g, lever, active, wide_open=0.0):
        t, w = np.meshgrid(np.arange(-104., 39., 4), np.arange(-62., 84., 4))
        t = t.ravel()
        w = w.ravel()
        q = self.quantities(shoulder, g, lever, t, w)
        x, y, z, d, bend, roll, tw, wb, mb = q.T
        # When shears swing wide open, allow elbows to flare wider outward naturally (x_target 18 -> 24 cm)
        # and permit straighter power extension (max reach cap 59.2 cm < 60.1 cm bone sum, bend >= 16 deg).
        x_target = 18.0 + 6.5 * wide_open
        z_target = 14.0 + 4.5 * active
        cost = (
            .72 * wb**2 + .17 * mb**2 + .038 * roll**2 + .115 * tw**2
            + 4.0 * np.maximum(0., wb - 34.)**2 + 1.5 * np.maximum(0., abs(roll) - 112.)**2
            + .26 * (x - x_target)**2 + .18 * (z - z_target)**2 + 1.25 * (y + 13.)**2
            + 6.0 * np.maximum(0., y + 2.)**2
            + 2.8 * np.maximum(0., bend - 103.)**2
            + 12.0 * np.maximum(0., 16. - bend)**2
            + 8.0 * np.maximum(0., 9. - x)**2
            + 260.0 * np.maximum(0., d - 59.1)**2
            + .034 * (t + 34. * active)**2 + 1.5 * np.maximum(0., abs(t) - 73.)**2
        )
        weights = np.exp(-(cost - cost.min()) / 80.)
        weights /= weights.sum()
        return np.array([t @ weights, w @ weights])


class PowerR6(Combat):
    def motion(self, name):
        q, feet, controller = poses(name, self)
        lag = lagged(q, 24, False)
        n = len(q)
        seq = []
        recoil = controller[:, 6]
        catch = lagged(recoil, 42, False) - recoil
        for j, (bodyrow, b, g) in enumerate(zip(q, feet, controller)):
            m = self.pose(name, j, bodyrow, b, lag[j])
            drive = window(j, 0, 8, n - 10, n - 1)
            # Stronger clavicle forward protraction & impact shrug for powerful extended reach
            amount = smooth(36, 56, g[2])
            lift = smooth(-38, -16, g[1])
            wide_open = smooth(-6.0, -17.0, g[6])
            for s, k in SIDES:
                cv = 'clavicle' + k
                old = self.r(m, cv)
                # Protract inward/forward strongly on thrust, pull slightly back when flinging jaws wide open
                turn_in = Y(-s * (3.0 + 11.2 * amount - 4.2 * wide_open) * drive)
                shrug = Z(s * drive * (lift * 6.5 - 2.6 * amount - .14 * catch[j]))
                new = old @ turn_in @ shrug
                self.set(m, cv, new, self.point(m, cv))
                for base in ['bough', 'upperarm']:
                    pt = self.point(m, cv) + new @ (self.h[base + k] - self.h[cv])
                    self.set(m, base + k, new @ old.T @ self.r(m, base + k), pt)
            ctr = .5 * (self.point(m, 'upperarm_l') + self.point(m, 'upperarm_r')) + g[:3]
            # Subtle elbow/forearm clearance drop only when pitched forward & not fully shut
            ctr[1] -= drive * (1.4 + 2.4 * smooth(54, 80, g[4]) * (1. - smooth(2., 14., g[6])))
            self.prop_frame(m, orient(g[3:6]), g[6], ctr)
            seq.append(m)
        seq = np.stack(seq)
        ramp = window(np.arange(n), 0, 9, n - 12, n - 1)
        wide_curve = smooth(-6.0, -17.0, controller[:, 6])
        for i, (s, k) in enumerate(SIDES):
            geom = HingeR6(self, s, k)
            params = []
            for j, m in enumerate(seq):
                A = self.point(m, 'upperarm' + k)
                G = self.point(m, 'socket' + k)
                lever = self.r(m, 'lever' + k)
                params.append(geom.solve(A, G, lever, ramp[j], wide_curve[j]))
            params = np.asarray(params)
            # Slightly tighter smoothing sigma (1.05/1.35) to preserve fast whip-snap crispness!
            params[:, 0] = gaussian_filter1d(params[:, 0], 1.05, mode='nearest')
            params[:, 1] = gaussian_filter1d(params[:, 1], 1.35, mode='nearest')
            for j, m in enumerate(seq):
                A = self.point(m, 'upperarm' + k)
                G = self.point(m, 'socket' + k)
                lever = self.r(m, 'lever' + k)
                t, sw = params[j]
                t *= ramp[j]
                el, w, H, U, F = geom.map(A, G, lever, np.array([t]), np.array([sw]))
                el, w, H, U, F = [v[0] for v in [el, w, H, U, F]]
                # Clamp wrist inside exact safe 2-bone reach envelope (prevents any hyperextension snap)
                max_reach = geom.a + geom.b - 0.55
                vec_aw = w - A
                dist_aw = np.linalg.norm(vec_aw)
                if dist_aw > max_reach:
                    w = A + vec_aw * (max_reach / dist_aw)
                    el = solve2(A, w, geom.a, geom.b, el - A)
                    normal = unit(np.cross(el - A, w - el))
                    U = planes(el - A, normal) @ geom.refu.T
                    F = planes(w - el, normal) @ geom.reff.T
                if ramp[j] < 1:
                    oldpole = self.p0['lowerarm' + k] - self.p0['upperarm' + k]
                    el = solve2(A, w, geom.a, geom.b, mix(oldpole, el - A, ramp[j]))
                    normal = unit(np.cross(el - A, w - el))
                    U = planes(el - A, normal) @ geom.refu.T
                    F = planes(w - el, normal) @ geom.reff.T
                axis = unit(w - el)
                rho = rms_axis((F.T @ H)[None], geom.f)[0]
                rmid = R.from_rotvec(axis * .64 * rho).as_matrix() @ F
                self.set(m, 'upperarm' + k, U, A)
                self.set(m, 'lowerarm' + k, F, el)
                self.set(m, 'lowerarm_twist' + k, rmid, (el + w) * .5)
                self.set(m, 'hand' + k, H, w)
                for finger, (r, d) in self.grasp[i].items():
                    m[self.idx(finger)] = np.column_stack((H @ r, m[self.idx('hand' + k), :, 3] + H @ d))
        # Seamless handoff to exact rest idle at start/end
        for j in range(5):
            mixin = smooth(0, 4, j)
            seq[j] = self.blend(self.idle, seq[j], mixin)
            seq[-1 - j] = self.blend(self.idle, seq[-1 - j], mixin)
        self.chains(name, seq)
        seq[0] = self.idle
        seq[-1] = self.idle
        return seq


def bake(r4_source, r5_source, target):
    # Load R4 73-bone base for authoring AttackClip & AttackFlurry, and preserve exact R5 AttackRush!
    d4 = dict(np.load(r4_source / 'Master/BriarHood.npz'))
    d5 = dict(np.load(r5_source / 'Master/BriarHood.npz'))
    rig = PowerR6(d4)
    for name in ('AttackClip', 'AttackFlurry'):
        d4[name] = rig.motion(name)
        print('Authored R6', name, len(d4[name]), flush=True)
    # Copy R5's 73-bone AttackRush so refine() reproduces exact R5 AttackRush!
    d4['AttackRush'] = d5['AttackRush'][:, :73].copy()
    refine(d4)
    # Guarantee bit-identical AttackRush & all other 8 non-edited clips from R5!
    for k in d5:
        if k not in ('AttackClip', 'AttackFlurry') and d5[k].ndim == 4:
            d4[k] = d5[k].copy()
    target.parent.mkdir(parents=True, exist_ok=True)
    np.savez(target, **d4)
    print('Saved R6 npz:', target, flush=True)


if __name__ == '__main__':
    bake(*map(Path, sys.argv[1:4]))
