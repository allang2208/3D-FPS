"""Watertight 2D (Y,Z) SDF Contact Optimizer for FPSGAME SVCh (`SK_SVCH_RealFoldingSights`
+ `SM_SVCH_Magazine10` + `SM_SVCH_Magazine20` + `SM_TacticalStock_SVCH` + `SM_SniperSkeleton_SVCH`):
  1. `lh_bolt_rack`      : Left hand hooked cleanly onto SVCh LEFT-side knurled charging knob (`SVCH_Bolt`)
  2. `lh_bolt_slap`      : Left palm/thumb slapping left receiver bolt-release paddle (`WPN_root`)
  3. `lh_mag10_single`   : Left hand wrapping 10-rd factory mag (`SVCH_MagA`) on single-mag reloads
  4. `lh_mag20_single`   : Left hand wrapping 20-rd extended mag (`SVCH_ExtMagA`) on single-mag reloads
  5. `lh_mag10_dual`     : Left hand L-grip clearing BOTH 10-rd mags (`SVCH_MagA` + `SVCH_MagB`) on tactical retention reload
  6. `lh_mag20_dual`     : Left hand L-grip clearing BOTH 20-rd mags (`SVCH_ExtMagB` + `SVCH_ExtMagA`) on tactical retention reload
  7. `lh_melee1_hg`      : GMod-faithful (+/-8 deg max) left hand overhand melee #1 front handguard wrap
  8. `lh_melee2_hg`      : GMod-faithful (+/-8 deg max) left hand overhand melee #2 mid handguard wrap
  9. `rh_melee_factory`  : GMod-faithful (+/-6 deg max, thumb_cmc <= 42 deg) right hand melee stock grasp (`SVCH_FactoryStock`)
 10. `rh_melee_modstock` : GMod-faithful (+/-6 deg max, thumb_cmc <= 42 deg) right hand melee stock grasp clearing
                           BOTH aftermarket modular stocks (`SM_TacticalStock_SVCH` & `SM_SniperSkeleton_SVCH`)!

Saves exact fixed-bone-length V9 hand transforms & parent-local finger rotations to
`Work/SVCH_MW19_GMod_20261223/approved_svch_contacts_v9.json`."""
from pathlib import Path
import json
import math
import sys
import time
import numpy as np
from scipy.optimize import minimize
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
sys.path.insert(0, str(TOOL))
import motion

col = np.load(WORK / 'svch_collision.npz')


def sample_tri_surface(verts, tris, n_sub=4, stride=1):
    p0, p1, p2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
    pts = []
    for i in range(n_sub + 1):
        for j in range(n_sub + 1 - i):
            u = i / n_sub; w = j / n_sub; k = 1.0 - u - w
            pts.append(u * p0 + w * p1 + k * p2)
    return np.concatenate(pts, axis=0)[::stride].astype('d')


def build_yz_sdf(pts_1x, y_lo, y_hi, z_lo, z_hi, n_y=64, n_z=40):
    sub = pts_1x[(pts_1x[:, 1] >= y_lo - 1.0) & (pts_1x[:, 1] <= y_hi + 1.0) &
                 (pts_1x[:, 2] >= z_lo - 1.0) & (pts_1x[:, 2] <= z_hi + 1.0)]
    if len(sub) > 55000:
        sub = sub[np.linspace(0, len(sub) - 1, 55000).astype(int)]
    tree_full = cKDTree(sub)
    tree_fast = cKDTree(sub[::max(1, len(sub) // 6000)])
    x_min = np.full((n_y, n_z), 1e9, dtype='d')
    x_max = np.full((n_y, n_z), -1e9, dtype='d')
    has_c = np.zeros((n_y, n_z), dtype=bool)
    iy = np.clip(((sub[:, 1] - y_lo) / (y_hi - y_lo) * n_y).astype(int), 0, n_y - 1)
    iz = np.clip(((sub[:, 2] - z_lo) / (z_hi - z_lo) * n_z).astype(int), 0, n_z - 1)
    for k in range(len(sub)):
        a, b = iy[k], iz[k]
        xv = sub[k, 0]
        if xv < x_min[a, b]: x_min[a, b] = xv
        if xv > x_max[a, b]: x_max[a, b] = xv
        has_c[a, b] = True
    hc0 = has_c.copy()
    for a in range(1, n_y - 1):
        for b in range(1, n_z - 1):
            if not hc0[a, b] and hc0[a - 1, b] and hc0[a + 1, b]:
                x_min[a, b] = min(x_min[a - 1, b], x_min[a + 1, b])
                x_max[a, b] = max(x_max[a - 1, b], x_max[a + 1, b])
                has_c[a, b] = True

    def sdf(pts, fast=False):
        d, _ = (tree_fast if fast else tree_full).query(pts, workers=1)
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        in_dom = (y >= y_lo) & (y <= y_hi) & (z >= z_lo) & (z <= z_hi)
        ky = np.clip(((y - y_lo) / (y_hi - y_lo) * n_y).astype(int), 0, n_y - 1)
        kz = np.clip(((z - z_lo) / (z_hi - z_lo) * n_z).astype(int), 0, n_z - 1)
        ok = in_dom & has_c[ky, kz]
        dx = np.maximum(x_min[ky, kz] - x, x - x_max[ky, kz])
        inside = ok & (dx <= 0.0)
        out = d.copy()
        if np.any(inside):
            out[inside] = np.minimum(dx[inside], -0.02)
        return out
    return sdf


def build_box_sdf(verts, x_clip=None):
    v = verts.astype('d')
    if x_clip is not None:
        v = v[(v[:, 0] >= x_clip[0]) & (v[:, 0] <= x_clip[1])]
    lo, hi = v.min(0), v.max(0)
    tree = cKDTree(v)
    def sdf(pts, fast=False):
        d = np.maximum(lo[None, :] - pts, pts - hi[None, :])
        inside = np.all(d <= 0.0, axis=1)
        sd_in = np.max(d, axis=1)
        d_out = np.zeros(len(pts), dtype='d')
        out_m = ~inside
        if np.any(out_m):
            d_out[out_m], _ = tree.query(pts[out_m], k=1)
        return np.where(inside, sd_in, d_out)
    return sdf, lo, hi


# ---------------------------------------------------------------------------
# 1. Exact Watertight SDFs for SVCh Body, Bolt Knob, Magazines & All 3 Stocks
# ---------------------------------------------------------------------------
v_all = col['WPN_all_v'].astype('d')
pts_body  = sample_tri_surface(v_all, col['WPN_body_t'], n_sub=2, stride=2)
pts_fac   = sample_tri_surface(v_all, col['WPN_fac_t'], n_sub=4, stride=1)
pts_leg   = sample_tri_surface(col['Stock_LegendaryTac_v'].astype('d'), col['Stock_LegendaryTac_t'], n_sub=4, stride=2)
pts_snip  = sample_tri_surface(col['Stock_SniperSkel_v'].astype('d'), col['Stock_SniperSkel_t'], n_sub=4, stride=2)
pts_mag10 = sample_tri_surface(col['SVCH_MagA_v'].astype('d'), col['SVCH_MagA_t'], n_sub=4, stride=1)
pts_mag20 = sample_tri_surface(col['SVCH_ExtMagA_v'].astype('d'), col['SVCH_ExtMagA_t'], n_sub=4, stride=1)
pts_bolt  = sample_tri_surface(col['SVCH_Bolt_v'].astype('d'), col['SVCH_Bolt_t'], n_sub=4, stride=1)

sdf_body_full = build_yz_sdf(pts_body, -4.0, 68.0, -7.2, 13.8, n_y=96, n_z=48)
sdf_rec       = build_yz_sdf(pts_body, -4.0, 26.0, -7.2, 13.8, n_y=56, n_z=44)
sdf_hg_mid    = build_yz_sdf(pts_body, 22.0, 50.0,  2.0, 13.5, n_y=56, n_z=36)
sdf_hg_front  = build_yz_sdf(pts_body, 36.0, 66.0,  2.5, 13.5, n_y=56, n_z=36)
sdf_mag10     = build_yz_sdf(pts_mag10, 10.8, 20.4, -8.8,  5.4, n_y=40, n_z=44)
sdf_mag20     = build_yz_sdf(pts_mag20, 10.8, 20.6, -11.2, 5.4, n_y=40, n_z=48)
sdf_fac       = build_yz_sdf(pts_fac, -22.2, -2.2, -3.5, 9.8, n_y=56, n_z=36)
sdf_leg       = build_yz_sdf(pts_leg, -27.0, -2.2, -2.0, 8.5, n_y=56, n_z=36)
sdf_snip      = build_yz_sdf(pts_snip, -22.5, -2.2, -1.5, 10.0, n_y=56, n_z=36)

# Left-side knurled charging handle knob (X <= -2.15 cm) vs internal bolt carrier plate (X > -2.15 cm)
sdf_knob, bk_lo, bk_hi = build_box_sdf(pts_bolt, x_clip=(-6.0, -2.10))
sdf_carrier, _, _      = build_box_sdf(pts_bolt, x_clip=(-2.20, 3.0))

# Left receiver bolt-release target surface (X <= -1.4, Y in [11, 18], Z in [3.5, 7.5])
pts_bolt_rel = pts_body[(pts_body[:, 0] <= -1.4) & (pts_body[:, 1] >= 11.0) & (pts_body[:, 1] <= 18.0) &
                        (pts_body[:, 2] >= 3.5) & (pts_body[:, 2] <= 7.5)]
tree_bolt_rel = cKDTree(pts_bolt_rel)

# Factory stock neck & mod stock neck surface KDTrees (Y in [-16, -2.5], Z >= 1.5)
pts_fac_neck = pts_fac[(pts_fac[:, 1] >= -15.5) & (pts_fac[:, 1] <= -2.5) & (pts_fac[:, 2] >= 1.5)]
tree_fac_neck = cKDTree(pts_fac_neck[::max(1, len(pts_fac_neck) // 2500)])
pts_mod_neck = np.concatenate([
    pts_leg[(pts_leg[:, 1] >= -16.5) & (pts_leg[:, 1] <= -2.5) & (pts_leg[:, 2] >= 1.5)][::2],
    pts_snip[(pts_snip[:, 1] >= -16.5) & (pts_snip[:, 1] <= -2.5) & (pts_snip[:, 2] >= 1.5)][::2],
], axis=0)
tree_mod_neck = cKDTree(pts_mod_neck[::max(1, len(pts_mod_neck) // 2500)])

print(f'KNOB_BOUNDS: lo={np.round(bk_lo, 2).tolist()} hi={np.round(bk_hi, 2).tolist()}', flush=True)

# ---------------------------------------------------------------------------
# 2. V9 Fixed-Bone-Length Hand Kinematics & Skin Evaluator
# ---------------------------------------------------------------------------
BIND_INV = np.linalg.inv(motion.bind.astype('d'))
dom = np.argmax(motion.wts, axis=1)


def make_hand_evaluator(side):
    hb = [
        f'hand_{side}',
        f'thumb_01_{side}', f'thumb_02_{side}', f'thumb_03_{side}',
        f'index_metacarpal_{side}', f'index_01_{side}', f'index_02_{side}', f'index_03_{side}',
        f'middle_metacarpal_{side}', f'middle_01_{side}', f'middle_02_{side}', f'middle_03_{side}',
        f'ring_metacarpal_{side}', f'ring_01_{side}', f'ring_02_{side}', f'ring_03_{side}',
        f'pinky_metacarpal_{side}', f'pinky_01_{side}', f'pinky_02_{side}', f'pinky_03_{side}',
    ]
    fingers = [b for b in hb if b != f'hand_{side}']
    regions = {
        'palm': [f'hand_{side}', f'index_metacarpal_{side}', f'middle_metacarpal_{side}',
                 f'ring_metacarpal_{side}', f'pinky_metacarpal_{side}'],
    }
    for dig in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        for seg in ('01', '02', '03'):
            regions[f'{dig}_{seg}'] = [f'{dig}_{seg}_{side}']
    reg_ids = {rn: np.concatenate([np.where(dom == motion.bidx[bn])[0] for bn in bns]) for rn, bns in regions.items()}
    all_ids = np.unique(np.concatenate(list(reg_ids.values())))
    pos_map = {rn: np.searchsorted(all_ids, ids) for rn, ids in reg_ids.items()}
    ref_h = motion.ref[all_ids].astype('d')
    wts_h = motion.wts[all_ids].astype('d')
    # Fast 1/3 stratified subsample (~730 verts) for 5x faster Powell optimization; full mesh for final eval!
    fast_idx = np.arange(0, len(all_ids), 3)
    ref_hf = ref_h[fast_idx]
    wts_hf = wts_h[fast_idx]
    pos_map_f = {rn: np.where(np.isin(fast_idx, p))[0] for rn, p in pos_map.items()}
    for rn, arr in pos_map_f.items():
        if len(arr) == 0:
            pos_map_f[rn] = np.array([0], dtype=int)

    v9_loc_bind = {}
    for bn in fingers:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        v9_loc_bind[bn] = (motion.bind[pj, :3, :3].T @ motion.bind[fj, :3, :3]).astype('d')

    def fk(p_h, eul_deg, f_deltas, base_R, base_floc):
        R_h = Rotation.from_euler('xyz', np.radians(eul_deg)).as_matrix() @ base_R
        M_h = np.eye(4, dtype='d'); M_h[:3, :3] = R_h; M_h[:3, 3] = p_h
        res = {f'hand_{side}': M_h}
        for bn in fingers:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            p_m = res[pn]
            off = motion.V9_PAR_LOCAL[bn][:3, 3]
            R_loc = base_floc[bn].copy()
            if bn in f_deltas:
                R_loc = R_loc @ Rotation.from_euler('xyz', np.radians(f_deltas[bn])).as_matrix()
            m = np.eye(4, dtype='d')
            m[:3, 3] = p_m[:3, 3] + p_m[:3, :3] @ off
            m[:3, :3] = p_m[:3, :3] @ R_loc
            res[bn] = m
        return res

    def skin(hd, fast=False):
        B = np.tile(np.eye(4, dtype='d'), (len(motion.bones), 1, 1))
        M_hd = hd[f'hand_{side}'] @ BIND_INV[motion.bidx[f'hand_{side}']]
        for bn in (f'lowerarm_{side}', f'lowerarm_twist_01_{side}', f'lowerarm_twist_02_{side}'):
            B[motion.bidx[bn]] = M_hd @ motion.bind[motion.bidx[bn]]
        for bn, M in hd.items():
            B[motion.bidx[bn]] = M
        sk = B @ BIND_INV
        W_use = wts_hf if fast else wts_h
        R_use = ref_hf if fast else ref_h
        mix = (W_use @ sk[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)
        return np.einsum('nij,nj->ni', mix[:, :, :3], R_use) + mix[:, :, 3]

    def extract_raw_seed(clip_key, t_sec, actor_idx=0):
        c = motion.make_clip(clip_key)
        t_cl = float(np.clip(t_sec, 0.0, max(c.duration, 0.0)))
        dst, act, _, _, _ = motion.get_clip(c, np.array([t_cl]))
        inv_a = np.linalg.inv(act[0, actor_idx].astype('d'))
        b = dst[0].astype('d')
        hd = {bn: inv_a @ b[motion.bidx[bn]] for bn in hb}
        floc = {}
        for bn in fingers:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            floc[bn] = hd[pn][:3, :3].T @ hd[bn][:3, :3]
        return hd[f'hand_{side}'][:3, 3].copy(), hd[f'hand_{side}'][:3, :3].copy(), floc, act[0].astype('d')

    def unpack(x, p0, R0, floc0):
        p_h = p0 + np.array([x[0], x[1], x[2]], dtype='d')
        eul = np.array([x[3], x[4], x[5]], dtype='d')
        fd = {
            f'thumb_01_{side}':  [x[6],  x[7],  x[8]],
            f'thumb_02_{side}':  [0.0,   0.0,   x[9]],
            f'thumb_03_{side}':  [0.0,   0.0,   x[10]],
            f'index_01_{side}':  [0.0,   0.0,   x[11]],
            f'index_02_{side}':  [0.0,   0.0,   x[12]],
            f'index_03_{side}':  [0.0,   0.0,   x[13]],
            f'middle_01_{side}': [0.0,   0.0,   x[14]],
            f'middle_02_{side}': [0.0,   0.0,   x[15]],
            f'middle_03_{side}': [0.0,   0.0,   x[16]],
            f'ring_01_{side}':   [0.0,   0.0,   x[17]],
            f'ring_02_{side}':   [0.0,   0.0,   x[18]],
            f'ring_03_{side}':   [0.0,   0.0,   x[19]],
            f'pinky_01_{side}':  [0.0,   0.0,   x[20]],
            f'pinky_02_{side}':  [0.0,   0.0,   x[21]],
            f'pinky_03_{side}':  [0.0,   0.0,   x[22]],
        }
        return fk(p_h, eul, fd, R0, floc0)

    def thumb_cmc_deg(hd):
        R_t1_loc = hd[f'hand_{side}'][:3, :3].T @ hd[f'thumb_01_{side}'][:3, :3]
        dR = v9_loc_bind[f'thumb_01_{side}'].T @ R_t1_loc
        return math.degrees(Rotation.from_matrix(dR).magnitude())

    def pack(hd, x):
        floc_out = {}
        for bn in fingers:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            floc_out[bn] = (hd[pn][:3, :3].T @ hd[bn][:3, :3]).tolist()
        return dict(hand_in_ref=hd[f'hand_{side}'].tolist(), finger_locals=floc_out, opt_x=x.tolist())

    return dict(side=side, hb=hb, fingers=fingers, pos_map=pos_map, pos_map_f=pos_map_f, fk=fk, skin=skin,
                extract_raw_seed=extract_raw_seed, unpack=unpack, thumb_cmc_deg=thumb_cmc_deg, pack=pack)


LH = make_hand_evaluator('l')
RH = make_hand_evaluator('r')
results = {}


# ---------------------------------------------------------------------------
# [1] lh_bolt_rack: Left hand hooked onto SVCh LEFT-side knurled charging knob (`SVCH_Bolt`)
# ---------------------------------------------------------------------------
p0, R0, fl0, _ = LH['extract_raw_seed']('draw_first', 0.65, actor_idx=1)
hd_tmp = LH['unpack'](np.zeros(23), p0, R0, fl0)
idx_mid = 0.5 * (hd_tmp['index_02_l'][:3, 3] + hd_tmp['index_03_l'][:3, 3])
knob_tgt = np.array([-4.05, 18.75, 7.15], dtype='d')
p0_lb = p0 + (knob_tgt - idx_mid)

def clip_lb(x):
    xc = x.copy()
    xc[0:3] = np.clip(xc[0:3], -3.0, 3.0)
    xc[3:6] = np.clip(xc[3:6], -16.0, 16.0)
    xc[6:11] = np.clip(xc[6:11], -24.0, 24.0)
    xc[11:] = np.clip(xc[11:], -28.0, 28.0)
    return xc

def loss_lh_bolt(x):
    xc = clip_lb(x)
    hd = LH['unpack'](xc, p0_lb, R0, fl0)
    pts = LH['skin'](hd, fast=True)
    sr0 = sdf_rec(pts, fast=True)
    pts_p = pts.copy(); pts_p[:, 1] -= 6.8
    sr1 = sdf_rec(pts_p, fast=True)
    pen_r = np.maximum(0.0, 0.08 - np.minimum(sr0, sr1))
    sc = sdf_carrier(pts, fast=True)
    sk = sdf_knob(pts, fast=True)
    pen_c = np.maximum(0.0, 0.08 - sc)
    pen_k = np.maximum(0.0, 0.02 - sk)
    L = 6000.0 * float(np.sum(pen_r**2) + np.sum(pen_c**2) + np.sum(pen_k**2))
    L += 90000.0 * float(max(np.max(pen_r), np.max(pen_c), np.max(pen_k))**2)
    for rn, w in [('index_02', 2000), ('index_03', 2200), ('thumb_03', 1000), ('middle_02', 600)]:
        s = sk[LH['pos_map_f'][rn]]
        L += w * (max(0.0, float(s.min()) - 0.04)**2) + 0.35 * w * (max(0.0, float(np.percentile(s, 5)) - 0.25)**2)
    i2 = hd['index_02_l'][:3, 3]
    L += 400.0 * max(0.0, i2[0] - (-2.6))**2 + 200.0 * max(0.0, i2[1] - 19.6)**2 + 200.0 * max(0.0, 17.6 - i2[1])**2
    L += 1.0 * float(np.sum(xc[0:3]**2)) + 0.25 * float(np.sum(xc[3:6]**2)) + 0.03 * float(np.sum(xc[6:]**2))
    L += 200.0 * float(np.sum((x - xc)**2))
    return L

t0 = time.time()
r = minimize(loss_lh_bolt, np.zeros(23), method='Powell', options=dict(maxiter=6, ftol=2e-3, xtol=1e-2))
x_lb = clip_lb(r.x); hd_lb = LH['unpack'](x_lb, p0_lb, R0, fl0); pts_lb = LH['skin'](hd_lb)
pts_lbp = pts_lb.copy(); pts_lbp[:, 1] -= 6.8
sk_lb = sdf_knob(pts_lb)
print(f'[1] lh_bolt_rack ({time.time()-t0:.1f}s): knob={sk_lb.min():+.3f} idx2={sk_lb[LH["pos_map"]["index_02"]].min():+.3f} '
      f'idx3={sk_lb[LH["pos_map"]["index_03"]].min():+.3f} rec={min(sdf_rec(pts_lb).min(), sdf_rec(pts_lbp).min()):+.3f}', flush=True)
results['lh_bolt_rack'] = LH['pack'](hd_lb, x_lb)


# ---------------------------------------------------------------------------
# [2] lh_bolt_slap: Left palm/thumb cleanly slapping left receiver bolt release (`WPN_root`)
# ---------------------------------------------------------------------------
p0, R0, fl0, _ = LH['extract_raw_seed']('reload_empty', 2.19, actor_idx=0)
p0_sl = p0 + np.array([-1.8, 0.0, 0.0], dtype='d')

def clip_sl(x):
    xc = x.copy()
    xc[0:3] = np.clip(xc[0:3], -2.5, 2.5)
    xc[3:6] = np.clip(xc[3:6], -10.0, 10.0)
    xc[6:]  = np.clip(xc[6:],  -20.0, 20.0)
    return xc

def loss_lh_slap(x):
    xc = clip_sl(x)
    hd = LH['unpack'](xc, p0_sl, R0, fl0)
    pts = LH['skin'](hd, fast=True)
    sr = sdf_rec(pts, fast=True)
    sm = np.minimum(sdf_mag10(pts, fast=True), sdf_mag20(pts, fast=True))
    pen = np.maximum(0.0, 0.06 - np.minimum(sr, sm))
    L = 8000.0 * float(np.sum(pen**2)) + 120000.0 * float(np.max(pen)**2)
    db, _ = tree_bolt_rel.query(pts, workers=1)
    for rn, w in [('thumb_03', 1800), ('thumb_02', 1400), ('palm', 1200), ('index_02', 600)]:
        s = db[LH['pos_map_f'][rn]]
        L += w * (max(0.0, float(s.min()) - 0.12)**2)
    L += 1.5 * float(np.sum(xc[0:3]**2)) + 0.5 * float(np.sum(xc[3:6]**2)) + 0.04 * float(np.sum(xc[6:]**2))
    L += 200.0 * float(np.sum((x - xc)**2))
    return L

t0 = time.time()
r = minimize(loss_lh_slap, np.zeros(23), method='Powell', options=dict(maxiter=6, ftol=2e-3, xtol=1e-2))
x_sl = clip_sl(r.x); hd_sl = LH['unpack'](x_sl, p0_sl, R0, fl0); pts_sl = LH['skin'](hd_sl)
db_sl, _ = tree_bolt_rel.query(pts_sl, workers=1)
print(f'[2] lh_bolt_slap ({time.time()-t0:.1f}s): rec={sdf_rec(pts_sl).min():+.3f} mag={min(sdf_mag10(pts_sl).min(), sdf_mag20(pts_sl).min()):+.3f} '
      f'th3->wall={db_sl[LH["pos_map"]["thumb_03"]].min():+.3f} palm->wall={db_sl[LH["pos_map"]["palm"]].min():+.3f}', flush=True)
results['lh_bolt_slap'] = LH['pack'](hd_sl, x_sl)


# ---------------------------------------------------------------------------
# [3] & [4] lh_mag10_single & lh_mag20_single (Single-mag carry on empty & fast reloads)
# ---------------------------------------------------------------------------
def solve_mag_single(tag, sdf_mag, p0_in, R0_in, fl0_in):
    def clip_m(x):
        xc = x.copy()
        xc[0:3] = np.clip(xc[0:3], -3.0, 3.0)
        xc[3:6] = np.clip(xc[3:6], -12.0, 12.0)
        xc[6:]  = np.clip(xc[6:],  -24.0, 24.0)
        return xc

    def loss_m(x):
        xc = clip_m(x)
        hd = LH['unpack'](xc, p0_in, R0_in, fl0_in)
        pts = LH['skin'](hd, fast=True)
        sm = sdf_mag(pts, fast=True)
        sr = sdf_rec(pts, fast=True)
        pen_m = np.maximum(0.0, 0.04 - sm)
        pen_r = np.maximum(0.0, 0.08 - sr)
        L = 8000.0 * float(np.sum(pen_m**2) + np.sum(pen_r**2)) + 140000.0 * float(max(np.max(pen_m), np.max(pen_r))**2)
        for rn, w in [
            ('palm', 2000), ('thumb_02', 1100), ('thumb_03', 1400),
            ('index_02', 1300), ('index_03', 1600),
            ('middle_02', 1300), ('middle_03', 1600),
            ('ring_02', 1000), ('ring_03', 1300),
            ('pinky_02', 800), ('pinky_03', 1000),
        ]:
            s = sm[LH['pos_map_f'][rn]]
            L += w * (max(0.0, float(s.min()) - 0.06)**2) + 0.35 * w * (max(0.0, float(np.percentile(s, 5)) - 0.25)**2)
        L += 1.2 * float(np.sum(xc[0:3]**2)) + 0.4 * float(np.sum(xc[3:6]**2)) + 0.03 * float(np.sum(xc[6:]**2))
        L += 200.0 * float(np.sum((x - xc)**2))
        return L

    t0 = time.time()
    r = minimize(loss_m, np.zeros(23), method='Powell', options=dict(maxiter=7, ftol=2e-3, xtol=1e-2))
    xm = clip_m(r.x); hd = LH['unpack'](xm, p0_in, R0_in, fl0_in); pts = LH['skin'](hd)
    sm = sdf_mag(pts)
    print(f'[{tag}] ({time.time()-t0:.1f}s): mag={sm.min():+.3f} rec={sdf_rec(pts).min():+.3f} '
          f'palm={sm[LH["pos_map"]["palm"]].min():+.3f} idx3={sm[LH["pos_map"]["index_03"]].min():+.3f} th3={sm[LH["pos_map"]["thumb_03"]].min():+.3f}', flush=True)
    return LH['pack'](hd, xm), hd

p0_m10, R0_m10, fl0_m10, _ = LH['extract_raw_seed']('reload_empty', 1.62, actor_idx=3)
res_m10, hd_m10 = solve_mag_single('3 lh_mag10_single', sdf_mag10, p0_m10 + np.array([-1.0, 0.0, -0.4]), R0_m10, fl0_m10)
results['lh_mag10_single'] = res_m10

# Seed 20-rd single directly from solved clean 10-rd grasp shifted down 0.8 cm & slightly out (-0.3 cm X)!
p0_m20 = hd_m10['hand_l'][:3, 3] + np.array([-0.3, 0.0, -0.8], dtype='d')
R0_m20 = hd_m10['hand_l'][:3, :3].copy()
fl0_m20 = {bn: np.array(m, dtype='d') for bn, m in res_m10['finger_locals'].items()}
res_m20, hd_m20 = solve_mag_single('4 lh_mag20_single', sdf_mag20, p0_m20, R0_m20, fl0_m20)
results['lh_mag20_single'] = res_m20


# ---------------------------------------------------------------------------
# [5] & [6] lh_mag10_dual & lh_mag20_dual (Dual-mag L-grip retention swap clearing BOTH mags!)
# ---------------------------------------------------------------------------
def solve_mag_dual(tag, sdf_mag, seed_clip, seed_t, primary_idx, secondary_idx, clean_seed_res):
    p0_raw, R0_raw, fl0_raw, act0 = LH['extract_raw_seed'](seed_clip, seed_t, actor_idx=primary_idx)
    M_sec_to_pri = np.linalg.inv(act0[secondary_idx]) @ act0[primary_idx]
    # Start cleanly outside BOTH mags (-2.2 cm X, -0.5 cm Z from raw OR from clean single mag!)
    M_c = np.array(clean_seed_res['hand_in_ref'], dtype='d')
    # Compare raw dual vs clean single; raw dual has natural L-grip angle so push it outside (-2.4 cm X, -0.5 cm Z)!
    p0_m = p0_raw + np.array([-2.4, -0.4, -0.6], dtype='d')
    R0_m = R0_raw.copy()
    # Open fingers slightly by 10 deg in seed so they never start trapped inside either mag!
    fl0_m = {bn: m.copy() for bn, m in fl0_raw.items()}
    for dig in ('index', 'middle', 'ring', 'pinky'):
        fl0_m[f'{dig}_01_l'] = fl0_m[f'{dig}_01_l'] @ Rotation.from_euler('xyz', np.radians([0.0, 0.0, -10.0])).as_matrix()

    def clip_m(x):
        xc = x.copy()
        xc[0:3] = np.clip(xc[0:3], -3.5, 3.5)
        xc[3:6] = np.clip(xc[3:6], -12.0, 12.0)
        xc[6:]  = np.clip(xc[6:],  -26.0, 26.0)
        return xc

    def loss_m(x):
        xc = clip_m(x)
        hd = LH['unpack'](xc, p0_m, R0_m, fl0_m)
        pts = LH['skin'](hd, fast=True)
        sm1 = sdf_mag(pts, fast=True)
        pts_in_sec = (pts @ M_sec_to_pri[:3, :3].T) + M_sec_to_pri[:3, 3]
        sm2 = sdf_mag(pts_in_sec, fast=True)
        sr = sdf_rec(pts, fast=True)
        pen1 = np.maximum(0.0, 0.04 - sm1)
        pen2 = np.maximum(0.0, 0.04 - sm2)
        penr = np.maximum(0.0, 0.08 - sr)
        L = 8000.0 * float(np.sum(pen1**2) + np.sum(pen2**2) + np.sum(penr**2))
        L += 140000.0 * float(max(np.max(pen1), np.max(pen2), np.max(penr))**2)
        s_min_both = np.minimum(sm1, sm2)
        for rn, w in [
            ('palm', 2000), ('thumb_02', 1100), ('thumb_03', 1500),
            ('index_02', 1200), ('index_03', 1500),
            ('middle_02', 1100), ('middle_03', 1400),
            ('ring_03', 1000), ('pinky_03', 800),
        ]:
            s = s_min_both[LH['pos_map_f'][rn]]
            L += w * (max(0.0, float(s.min()) - 0.07)**2) + 0.35 * w * (max(0.0, float(np.percentile(s, 5)) - 0.30)**2)
        L += 1.0 * float(np.sum(xc[0:3]**2)) + 0.4 * float(np.sum(xc[3:6]**2)) + 0.03 * float(np.sum(xc[6:]**2))
        L += 200.0 * float(np.sum((x - xc)**2))
        return L

    t0 = time.time()
    r = minimize(loss_m, np.zeros(23), method='Powell', options=dict(maxiter=7, ftol=2e-3, xtol=1e-2))
    xm = clip_m(r.x); hd = LH['unpack'](xm, p0_m, R0_m, fl0_m); pts = LH['skin'](hd)
    sm1 = sdf_mag(pts)
    sm2 = sdf_mag((pts @ M_sec_to_pri[:3, :3].T) + M_sec_to_pri[:3, 3])
    print(f'[{tag}] ({time.time()-t0:.1f}s): mag1={sm1.min():+.3f} mag2={sm2.min():+.3f} rec={sdf_rec(pts).min():+.3f}', flush=True)
    return LH['pack'](hd, xm)

results['lh_mag10_dual'] = solve_mag_dual('5 lh_mag10_dual', sdf_mag10, 'reload', 1.10, 3, 4, res_m10)
results['lh_mag20_dual'] = solve_mag_dual('6 lh_mag20_dual', sdf_mag20, 'reload_xmag', 1.10, 6, 5, res_m20)


# ---------------------------------------------------------------------------
# [7] & [8] GMod-Faithful Left Hand Overhand Melee Handguard Wraps (+/-8 deg max!)
# ---------------------------------------------------------------------------
def solve_lh_melee(tag, seed_clip, seed_t, sdf_hg_zone):
    p0, R0, fl0, _ = LH['extract_raw_seed'](seed_clip, seed_t, actor_idx=0)
    p0_lm = p0 + np.array([-0.8, 0.0, 1.4], dtype='d')

    def clip_lm(x):
        xc = x.copy()
        xc[0:3] = np.clip(xc[0:3], -2.5, 2.5)
        xc[3:6] = np.clip(xc[3:6], -8.0, 8.0)
        xc[6:11] = np.clip(xc[6:11], -20.0, 20.0)
        xc[11:]  = np.clip(xc[11:],  -24.0, 24.0)
        return xc

    def loss_lm(x):
        xc = clip_lm(x)
        hd = LH['unpack'](xc, p0_lm, R0, fl0)
        pts = LH['skin'](hd, fast=True)
        sh = sdf_hg_zone(pts, fast=True)
        pen = np.maximum(0.0, 0.05 - sh)
        L = 10000.0 * float(np.sum(pen**2)) + 160000.0 * float(np.max(pen)**2)
        for rn, w in [
            ('palm', 2400), ('thumb_02', 1100), ('thumb_03', 1400),
            ('index_02', 1300), ('index_03', 1600),
            ('middle_02', 1300), ('middle_03', 1600),
            ('ring_02', 1000), ('ring_03', 1300),
            ('pinky_02', 800), ('pinky_03', 1000),
        ]:
            s = sh[LH['pos_map_f'][rn]]
            L += w * (max(0.0, float(s.min()) - 0.07)**2) + 0.35 * w * (max(0.0, float(np.percentile(s, 5)) - 0.25)**2)
        L += 4.0 * float(np.sum((hd['hand_l'][:3, 3] - p0)**2))
        L += 2.0 * float(np.sum(xc[3:6]**2)) + 0.04 * float(np.sum(xc[6:]**2))
        L += 200.0 * float(np.sum((x - xc)**2))
        return L

    t0 = time.time()
    r = minimize(loss_lm, np.zeros(23), method='Powell', options=dict(maxiter=6, ftol=2e-3, xtol=1e-2))
    xm = clip_lm(r.x); hd = LH['unpack'](xm, p0_lm, R0, fl0); pts = LH['skin'](hd)
    sb = sdf_body_full(pts)
    drot = math.degrees(Rotation.from_matrix(R0.T @ hd['hand_l'][:3, :3]).magnitude())
    print(f'[{tag}] ({time.time()-t0:.1f}s): dRot={drot:.1f}deg body={sb.min():+.3f} palm={sb[LH["pos_map"]["palm"]].min():+.3f} idx3={sb[LH["pos_map"]["index_03"]].min():+.3f}', flush=True)
    return LH['pack'](hd, xm)

results['lh_melee1_hg'] = solve_lh_melee('7 lh_melee1_hg', 'melee', 0.26, sdf_hg_front)
results['lh_melee2_hg'] = solve_lh_melee('8 lh_melee2_hg', 'melee2', 0.26, sdf_hg_mid)


# ---------------------------------------------------------------------------
# [9] & [10] GMod-Faithful Right Hand Melee Stock Grasps (STRICT +/-6 deg max, thumb_cmc <= 42 deg!)
# ---------------------------------------------------------------------------
p0_rm_raw, R0_rm_raw, fl0_rm_raw, _ = RH['extract_raw_seed']('melee', 0.26, actor_idx=0)
print(f'[RAW GMOD MELEE RH] hand_r={np.round(p0_rm_raw, 2).tolist()} cmc={RH["thumb_cmc_deg"](RH["unpack"](np.zeros(23), p0_rm_raw, R0_rm_raw, fl0_rm_raw)):.1f}deg', flush=True)

def solve_rh_melee(tag, is_modstock):
    p0_s = p0_rm_raw + np.array([1.2, -1.0 if not is_modstock else -2.0, 1.4], dtype='d')

    def clip_rm(x):
        xc = x.copy()
        xc[0] = np.clip(xc[0], -2.0, 2.2)
        xc[1] = np.clip(xc[1], -3.0, 1.8)
        xc[2] = np.clip(xc[2], -1.8, 2.2)
        xc[3:6] = np.clip(xc[3:6], -6.0, 6.0)
        xc[6:9] = np.clip(xc[6:9], -18.0, 18.0)
        xc[9:11] = np.clip(xc[9:11], -22.0, 24.0)
        xc[11:]  = np.clip(xc[11:],  -26.0, 30.0)
        return xc

    def loss_rm(x):
        xc = clip_rm(x)
        hd = RH['unpack'](xc, p0_s, R0_rm_raw, fl0_rm_raw)
        pts = RH['skin'](hd, fast=True)
        sr = sdf_rec(pts, fast=True)
        if is_modstock:
            sd_st = np.minimum(sdf_leg(pts, fast=True), sdf_snip(pts, fast=True))
            d_neck, _ = tree_mod_neck.query(pts, workers=1)
        else:
            sd_st = sdf_fac(pts, fast=True)
            d_neck, _ = tree_fac_neck.query(pts, workers=1)
        pen_st = np.maximum(0.0, 0.06 - sd_st)
        pen_r  = np.maximum(0.0, 0.15 - sr)
        L = 12000.0 * float(np.sum(pen_st**2) + np.sum(pen_r**2))
        L += 180000.0 * float(max(np.max(pen_st), np.max(pen_r))**2)
        for rn, w in [
            ('palm', 2800), ('thumb_02', 1100), ('thumb_03', 1500),
            ('index_02', 1300), ('index_03', 1600),
            ('middle_02', 1200), ('middle_03', 1500),
            ('ring_03', 1100), ('pinky_03', 900),
        ]:
            s = d_neck[RH['pos_map_f'][rn]]
            L += w * (max(0.0, float(s.min()) - 0.07)**2) + 0.4 * w * (max(0.0, float(np.percentile(s, 5)) - 0.25)**2)
        cmc = RH['thumb_cmc_deg'](hd)
        L += 250.0 * max(0.0, cmc - 42.0)**2
        L += 8.0 * float(np.sum((hd['hand_r'][:3, 3] - p0_rm_raw)**2))
        L += 3.0 * float(np.sum(xc[3:6]**2)) + 0.06 * float(np.sum(xc[6:11]**2)) + 0.03 * float(np.sum(xc[11:]**2))
        L += 200.0 * float(np.sum((x - xc)**2))
        return L

    t0 = time.time()
    r = minimize(loss_rm, np.zeros(23), method='Powell', options=dict(maxiter=7, ftol=2e-3, xtol=1e-2))
    xm = clip_rm(r.x); hd = RH['unpack'](xm, p0_s, R0_rm_raw, fl0_rm_raw); pts = RH['skin'](hd)
    drot = math.degrees(Rotation.from_matrix(R0_rm_raw.T @ hd['hand_r'][:3, :3]).magnitude())
    cmc = RH['thumb_cmc_deg'](hd)
    if is_modstock:
        print(f'[{tag}] ({time.time()-t0:.1f}s): dRot={drot:.1f}deg cmc={cmc:.1f}deg leg={sdf_leg(pts).min():+.3f} snip={sdf_snip(pts).min():+.3f} rec={sdf_rec(pts).min():+.3f}', flush=True)
    else:
        print(f'[{tag}] ({time.time()-t0:.1f}s): dRot={drot:.1f}deg cmc={cmc:.1f}deg fac={sdf_fac(pts).min():+.3f} rec={sdf_rec(pts).min():+.3f}', flush=True)
    return RH['pack'](hd, xm)

results['rh_melee_factory']  = solve_rh_melee('9 rh_melee_factory',  is_modstock=False)
results['rh_melee_modstock'] = solve_rh_melee('10 rh_melee_modstock', is_modstock=True)

out_path = WORK / 'approved_svch_contacts_v9.json'
out_path.write_text(json.dumps(dict(model_scale=1.0, **results), indent=2), encoding='utf8')
print(f'\nSAVED_SVCH_CONTACTS -> {out_path}', flush=True)
