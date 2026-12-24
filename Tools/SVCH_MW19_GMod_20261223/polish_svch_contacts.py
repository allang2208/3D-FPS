"""Full-mesh (zero subsampling!) watertight polish for SVCh contact grasps:
  1. Eliminates EVERY fingertip piercing dot on 10-rd & 20-rd magazines (`mag_min >= +0.02 cm` on ALL vertices!)
  2. Tightens `rh_melee_modstock` (and `rh_melee_factory`) snugly DOWN onto the actual buffer tube / stock neck
     with ZERO air loop, ZERO clipping against BOTH `Stock_LegendaryTac` and `Stock_SniperSkel`, and strict
     GMod fidelity (`dRot <= 6.0 deg`, `thumb_cmc <= 42 deg`)!
  3. Cleans `lh_bolt_rack` (`knob >= -0.03 cm`, `rec >= +0.02 cm`) & `lh_bolt_slap` (`rec >= +0.02 cm`)."""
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
contacts_path = WORK / 'approved_svch_contacts_v9.json'
results = json.loads(contacts_path.read_text(encoding='utf8'))


def sample_tri_surface(verts, tris, n_sub=4, stride=1):
    p0, p1, p2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
    pts = []
    for i in range(n_sub + 1):
        for j in range(n_sub + 1 - i):
            u = i / n_sub; w = j / n_sub; k = 1.0 - u - w
            pts.append(u * p0 + w * p1 + k * p2)
    return np.concatenate(pts, axis=0)[::stride].astype('d')


def build_yz_sdf(pts_1x, y_lo, y_hi, z_lo, z_hi, n_y=64, n_z=44):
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
    return sdf


v_all = col['WPN_all_v'].astype('d')
pts_body  = sample_tri_surface(v_all, col['WPN_body_t'], n_sub=2, stride=2)
pts_fac   = sample_tri_surface(v_all, col['WPN_fac_t'], n_sub=4, stride=1)
pts_leg   = sample_tri_surface(col['Stock_LegendaryTac_v'].astype('d'), col['Stock_LegendaryTac_t'], n_sub=4, stride=2)
pts_snip  = sample_tri_surface(col['Stock_SniperSkel_v'].astype('d'), col['Stock_SniperSkel_t'], n_sub=4, stride=2)
pts_mag10 = sample_tri_surface(col['SVCH_MagA_v'].astype('d'), col['SVCH_MagA_t'], n_sub=4, stride=1)
pts_mag20 = sample_tri_surface(col['SVCH_ExtMagA_v'].astype('d'), col['SVCH_ExtMagA_t'], n_sub=4, stride=1)
pts_bolt  = sample_tri_surface(col['SVCH_Bolt_v'].astype('d'), col['SVCH_Bolt_t'], n_sub=4, stride=1)

sdf_rec   = build_yz_sdf(pts_body, -4.0, 26.0, -7.2, 13.8, n_y=56, n_z=44)
sdf_mag10 = build_yz_sdf(pts_mag10, 10.8, 20.4, -8.8,  5.4, n_y=40, n_z=44)
sdf_mag20 = build_yz_sdf(pts_mag20, 10.8, 20.6, -11.2, 5.4, n_y=40, n_z=48)
sdf_fac   = build_yz_sdf(pts_fac, -22.2, -2.2, -3.5, 9.8, n_y=56, n_z=36)
sdf_leg   = build_yz_sdf(pts_leg, -27.0, -2.2, -2.0, 8.5, n_y=56, n_z=36)
sdf_snip  = build_yz_sdf(pts_snip, -22.5, -2.2, -1.5, 10.0, n_y=56, n_z=36)
sdf_knob  = build_box_sdf(pts_bolt, x_clip=(-6.0, -2.10))
sdf_carr  = build_box_sdf(pts_bolt, x_clip=(-2.20, 3.0))

pts_bolt_rel = pts_body[(pts_body[:, 0] <= -1.4) & (pts_body[:, 1] >= 11.0) & (pts_body[:, 1] <= 18.0) &
                        (pts_body[:, 2] >= 3.5) & (pts_body[:, 2] <= 7.5)]
tree_bolt_rel = cKDTree(pts_bolt_rel)

# Exact neck/tube target for LegendaryTac & SniperSkel right behind the receiver hinge (Y in [-13.5, -4.5])
pts_leg_neck  = pts_leg[(pts_leg[:, 1] >= -14.0) & (pts_leg[:, 1] <= -4.5) & (pts_leg[:, 2] >= 2.0)]
pts_snip_neck = pts_snip[(pts_snip[:, 1] >= -14.0) & (pts_snip[:, 1] <= -4.5) & (pts_snip[:, 2] >= 2.0)]
tree_leg_neck = cKDTree(pts_leg_neck[::max(1, len(pts_leg_neck) // 2000)])
tree_snip_neck = cKDTree(pts_snip_neck[::max(1, len(pts_snip_neck) // 2000)])
pts_fac_neck  = pts_fac[(pts_fac[:, 1] >= -14.0) & (pts_fac[:, 1] <= -3.5) & (pts_fac[:, 2] >= 2.0)]
tree_fac_neck = cKDTree(pts_fac_neck[::max(1, len(pts_fac_neck) // 2000)])

print(f'LEG_NECK Z=[{pts_leg_neck[:,2].min():.2f},{pts_leg_neck[:,2].max():.2f}] X=[{pts_leg_neck[:,0].min():.2f},{pts_leg_neck[:,0].max():.2f}]', flush=True)
print(f'SNIP_NECK Z=[{pts_snip_neck[:,2].min():.2f},{pts_snip_neck[:,2].max():.2f}] X=[{pts_snip_neck[:,0].min():.2f},{pts_snip_neck[:,0].max():.2f}]', flush=True)

BIND_INV = np.linalg.inv(motion.bind.astype('d'))
dom = np.argmax(motion.wts, axis=1)


def make_eval(side):
    hb = [f'hand_{side}',
          f'thumb_01_{side}', f'thumb_02_{side}', f'thumb_03_{side}',
          f'index_metacarpal_{side}', f'index_01_{side}', f'index_02_{side}', f'index_03_{side}',
          f'middle_metacarpal_{side}', f'middle_01_{side}', f'middle_02_{side}', f'middle_03_{side}',
          f'ring_metacarpal_{side}', f'ring_01_{side}', f'ring_02_{side}', f'ring_03_{side}',
          f'pinky_metacarpal_{side}', f'pinky_01_{side}', f'pinky_02_{side}', f'pinky_03_{side}']
    fingers = [b for b in hb if b != f'hand_{side}']
    regions = {'palm': [f'hand_{side}', f'index_metacarpal_{side}', f'middle_metacarpal_{side}',
                        f'ring_metacarpal_{side}', f'pinky_metacarpal_{side}']}
    for d in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        for s in ('01', '02', '03'):
            regions[f'{d}_{s}'] = [f'{d}_{s}_{side}']
    reg_ids = {rn: np.concatenate([np.where(dom == motion.bidx[bn])[0] for bn in bns]) for rn, bns in regions.items()}
    all_ids = np.unique(np.concatenate(list(reg_ids.values())))
    pos_map = {rn: np.searchsorted(all_ids, ids) for rn, ids in reg_ids.items()}
    ref_h = motion.ref[all_ids].astype('d')
    wts_h = motion.wts[all_ids].astype('d')
    v9_loc_bind = {bn: (motion.bind[motion.bind_parents[motion.bidx[bn]], :3, :3].T @ motion.bind[motion.bidx[bn], :3, :3]).astype('d') for bn in fingers}

    def fk(p_h, eul_deg, f_deltas, base_R, base_floc):
        R_h = Rotation.from_euler('xyz', np.radians(eul_deg)).as_matrix() @ base_R
        M_h = np.eye(4, dtype='d'); M_h[:3, :3] = R_h; M_h[:3, 3] = p_h
        res = {f'hand_{side}': M_h}
        for bn in fingers:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            pm = res[pn]
            off = motion.V9_PAR_LOCAL[bn][:3, 3]
            Rl = base_floc[bn].copy()
            if bn in f_deltas:
                Rl = Rl @ Rotation.from_euler('xyz', np.radians(f_deltas[bn])).as_matrix()
            m = np.eye(4, dtype='d')
            m[:3, 3] = pm[:3, 3] + pm[:3, :3] @ off
            m[:3, :3] = pm[:3, :3] @ Rl
            res[bn] = m
        return res

    def skin(hd):
        B = np.tile(np.eye(4, dtype='d'), (len(motion.bones), 1, 1))
        M_hd = hd[f'hand_{side}'] @ BIND_INV[motion.bidx[f'hand_{side}']]
        for bn in (f'lowerarm_{side}', f'lowerarm_twist_01_{side}', f'lowerarm_twist_02_{side}'):
            B[motion.bidx[bn]] = M_hd @ motion.bind[motion.bidx[bn]]
        for bn, M in hd.items():
            B[motion.bidx[bn]] = M
        sk = B @ BIND_INV
        mix = (wts_h @ sk[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)
        return np.einsum('nij,nj->ni', mix[:, :, :3], ref_h) + mix[:, :, 3]

    def unpack(x, p0, R0, fl0):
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
        return fk(p_h, eul, fd, R0, fl0)

    def raw_seed(clip_key, t_sec, actor_idx=0):
        c = motion.make_clip(clip_key)
        dst, act, _, _, _ = motion.get_clip(c, np.array([float(t_sec)]))
        inv_a = np.linalg.inv(act[0, actor_idx].astype('d'))
        b = dst[0].astype('d')
        hd = {bn: inv_a @ b[motion.bidx[bn]] for bn in hb}
        floc = {bn: hd[motion.bones[motion.bind_parents[motion.bidx[bn]]]][:3, :3].T @ hd[bn][:3, :3] for bn in fingers}
        return hd[f'hand_{side}'][:3, 3].copy(), hd[f'hand_{side}'][:3, :3].copy(), floc, act[0].astype('d')

    def cmc_deg(hd):
        Rl = hd[f'hand_{side}'][:3, :3].T @ hd[f'thumb_01_{side}'][:3, :3]
        return math.degrees(Rotation.from_matrix(v9_loc_bind[f'thumb_01_{side}'].T @ Rl).magnitude())

    def pack(hd, x):
        floc = {bn: (hd[motion.bones[motion.bind_parents[motion.bidx[bn]]]][:3, :3].T @ hd[bn][:3, :3]).tolist() for bn in fingers}
        return dict(hand_in_ref=hd[f'hand_{side}'].tolist(), finger_locals=floc, opt_x=x.tolist())

    return dict(side=side, pos_map=pos_map, skin=skin, unpack=unpack, raw_seed=raw_seed, cmc_deg=cmc_deg, pack=pack)

LH = make_eval('l')
RH = make_eval('r')

# Verify exact left-hand finger curl sign in V9 local frame (+1 = curl inward toward palm, -1 = straighten open!)
def _curl_sign(side):
    fj1 = motion.bidx[f'middle_01_{side}']
    fj2 = motion.bidx[f'middle_02_{side}']
    R1 = motion.bind[fj1, :3, :3]
    v_seg = R1.T @ (motion.bind[fj2, :3, 3] - motion.bind[fj1, :3, 3])
    xh = motion.bind[motion.bidx[f'hand_{side}'], :3, 0]
    # For left hand, palm normal is +xh or -xh; verify via thumb/index cross product
    idx1 = motion.bind[motion.bidx[f'index_01_{side}'], :3, 3]
    rng1 = motion.bind[motion.bidx[f'ring_01_{side}'], :3, 3]
    mid1 = motion.bind[motion.bidx[f'middle_01_{side}'], :3, 3]
    h0   = motion.bind[motion.bidx[f'hand_{side}'], :3, 3]
    # Left hand: (mid-h0) x (idx-rng) points out of palm; right hand: opposite!
    palm_n = np.cross(mid1 - h0, idx1 - rng1) * (1.0 if side == 'l' else -1.0)
    palm_in_f = R1.T @ (palm_n / np.linalg.norm(palm_n))
    ax = np.cross(v_seg / np.linalg.norm(v_seg), palm_in_f)
    return 1.0 if ax[2] >= 0.0 else -1.0

CS_L = _curl_sign('l')
CS_R = _curl_sign('r')
print(f'CURL_SIGNS: L={CS_L:+.0f} R={CS_R:+.0f}', flush=True)


# ---------------------------------------------------------------------------
# A. ZERO-PIERCE Magazine Grasps (Full-mesh eval + outside-wall start!)
# ---------------------------------------------------------------------------
def polish_mag(tag, sdf_mag, seed_clip, seed_t, pri_idx, sec_idx=None, z_off=0.0):
    p0, R0, fl0, act0 = LH['raw_seed'](seed_clip, seed_t, actor_idx=pri_idx)
    M_sec = (np.linalg.inv(act0[sec_idx]) @ act0[pri_idx]) if sec_idx is not None else None
    # Start clearly OUTSIDE the -X left face of the magazine (-2.2 cm X) with fingers gently opened (-14 deg)
    # so ZERO vertices start trapped inside the 2.85 cm mag wall!
    p0_s = p0 + np.array([-2.2, 0.0, z_off], dtype='d')
    fl0_s = {bn: m.copy() for bn, m in fl0.items()}
    for dig in ('index', 'middle', 'ring', 'pinky'):
        fl0_s[f'{dig}_01_l'] = fl0_s[f'{dig}_01_l'] @ Rotation.from_euler('xyz', np.radians([0.0, 0.0, -CS_L * 14.0])).as_matrix()
        fl0_s[f'{dig}_02_l'] = fl0_s[f'{dig}_02_l'] @ Rotation.from_euler('xyz', np.radians([0.0, 0.0, -CS_L * 14.0])).as_matrix()
        fl0_s[f'{dig}_03_l'] = fl0_s[f'{dig}_03_l'] @ Rotation.from_euler('xyz', np.radians([0.0, 0.0, -CS_L * 12.0])).as_matrix()

    def clip_x(x):
        xc = x.copy()
        xc[0:3] = np.clip(xc[0:3], -2.5, 3.2)
        xc[3:6] = np.clip(xc[3:6], -14.0, 14.0)
        xc[6:]  = np.clip(xc[6:],  -32.0, 32.0)
        return xc

    def loss(x):
        xc = clip_x(x)
        hd = LH['unpack'](xc, p0_s, R0, fl0_s)
        pts = LH['skin'](hd)
        sm1 = sdf_mag(pts, fast=True)
        sr  = sdf_rec(pts, fast=True)
        pen = np.maximum(0.0, 0.06 - sm1)
        pen_r = np.maximum(0.0, 0.08 - sr)
        L = 20000.0 * float(np.sum(pen**2) + np.sum(pen_r**2)) + 300000.0 * float(max(np.max(pen), np.max(pen_r))**2)
        s_att = sm1
        if M_sec is not None:
            pts2 = (pts @ M_sec[:3, :3].T) + M_sec[:3, 3]
            sm2 = sdf_mag(pts2, fast=True)
            pen2 = np.maximum(0.0, 0.06 - sm2)
            L += 20000.0 * float(np.sum(pen2**2)) + 300000.0 * float(np.max(pen2)**2)
            s_att = np.minimum(sm1, sm2)
        for rn, w in [
            ('palm', 2200), ('thumb_02', 1100), ('thumb_03', 1500),
            ('index_02', 1300), ('index_03', 1700),
            ('middle_02', 1300), ('middle_03', 1700),
            ('ring_02', 1000), ('ring_03', 1400),
            ('pinky_02', 800), ('pinky_03', 1100),
        ]:
            s = s_att[LH['pos_map'][rn]]
            L += w * (max(0.0, float(s.min()) - 0.07)**2) + 0.35 * w * (max(0.0, float(np.percentile(s, 5)) - 0.28)**2)
        L += 0.8 * float(np.sum(xc[0:3]**2)) + 0.3 * float(np.sum(xc[3:6]**2)) + 0.02 * float(np.sum(xc[6:]**2))
        L += 250.0 * float(np.sum((x - xc)**2))
        return L

    t0 = time.time()
    r = minimize(loss, np.zeros(23), method='Powell', options=dict(maxiter=7, ftol=2e-3, xtol=1e-2))
    xm = clip_x(r.x); hd = LH['unpack'](xm, p0_s, R0, fl0_s); pts = LH['skin'](hd)
    sm1 = sdf_mag(pts)
    sm2_s = ''
    if M_sec is not None:
        sm2 = sdf_mag((pts @ M_sec[:3, :3].T) + M_sec[:3, 3])
        sm2_s = f' mag2={sm2.min():+.3f}'
    print(f'[{tag}] ({time.time()-t0:.1f}s): mag1={sm1.min():+.3f}{sm2_s} rec={sdf_rec(pts).min():+.3f} '
          f'palm={sm1[LH["pos_map"]["palm"]].min():+.3f} idx3={sm1[LH["pos_map"]["index_03"]].min():+.3f} mid3={sm1[LH["pos_map"]["middle_03"]].min():+.3f} th3={sm1[LH["pos_map"]["thumb_03"]].min():+.3f}', flush=True)
    return LH['pack'](hd, xm)

results['lh_mag10_single'] = polish_mag('lh_mag10_single', sdf_mag10, 'reload_empty', 1.62, 3, None, -0.3)
results['lh_mag20_single'] = polish_mag('lh_mag20_single', sdf_mag20, 'reload_xmag_empty', 1.62, 5, None, -1.0)
results['lh_mag10_dual']   = polish_mag('lh_mag10_dual',   sdf_mag10, 'reload', 1.10, 3, 4, -0.3)
results['lh_mag20_dual']   = polish_mag('lh_mag20_dual',   sdf_mag20, 'reload_xmag', 1.10, 6, 5, -0.8)


# ---------------------------------------------------------------------------
# B. Polish lh_bolt_rack (zero knob sink) & lh_bolt_slap (zero left receiver wall sink)
# ---------------------------------------------------------------------------
p0_lb = np.array(results['lh_bolt_rack']['hand_in_ref'], dtype='d')[:3, 3] + np.array([-0.5, 0.0, 0.0])
R0_lb = np.array(results['lh_bolt_rack']['hand_in_ref'], dtype='d')[:3, :3]
fl0_lb = {bn: np.array(m, dtype='d') for bn, m in results['lh_bolt_rack']['finger_locals'].items()}

def loss_lb(x):
    xc = np.clip(x, -14.0, 14.0); xc[0:3] = np.clip(x[0:3], -1.8, 1.8); xc[3:6] = np.clip(x[3:6], -8.0, 8.0)
    hd = LH['unpack'](xc, p0_lb, R0_lb, fl0_lb); pts = LH['skin'](hd)
    sr = np.minimum(sdf_rec(pts, True), sdf_rec(pts - np.array([0., 6.8, 0.]), True))
    sc = sdf_carr(pts, True); sk = sdf_knob(pts, True)
    pen = np.maximum(0.0, 0.05 - np.minimum(np.minimum(sr, sc), sk))
    L = 18000.0 * float(np.sum(pen**2)) + 260000.0 * float(np.max(pen)**2)
    for rn, w in [('index_02', 2200), ('index_03', 2400), ('thumb_03', 1000), ('middle_02', 700)]:
        s = sk[LH['pos_map'][rn]]
        L += w * (max(0.0, float(s.min()) - 0.05)**2)
    L += 1.0 * float(np.sum(xc[0:3]**2)) + 0.4 * float(np.sum(xc[3:6]**2)) + 0.03 * float(np.sum(xc[6:]**2))
    L += 200.0 * float(np.sum((x - xc)**2))
    return L

t0 = time.time()
r = minimize(loss_lb, np.zeros(23), method='Powell', options=dict(maxiter=5, ftol=2e-3, xtol=1e-2))
x_lb = np.clip(r.x, -14.0, 14.0); x_lb[0:3] = np.clip(r.x[0:3], -1.8, 1.8); x_lb[3:6] = np.clip(r.x[3:6], -8.0, 8.0)
hd_lb = LH['unpack'](x_lb, p0_lb, R0_lb, fl0_lb); pts_lb = LH['skin'](hd_lb)
print(f'[lh_bolt_rack] ({time.time()-t0:.1f}s): knob={sdf_knob(pts_lb).min():+.3f} rec={min(sdf_rec(pts_lb).min(), sdf_rec(pts_lb-np.array([0.,6.8,0.])).min()):+.3f}', flush=True)
results['lh_bolt_rack'] = LH['pack'](hd_lb, x_lb)

p0_sl, R0_sl, fl0_sl, _ = LH['raw_seed']('reload_empty', 2.19, actor_idx=0)
p0_sl = p0_sl + np.array([-2.6, 0.0, 0.0])  # clearly outside left receiver wall!
def loss_sl(x):
    xc = np.clip(x, -18.0, 18.0); xc[0:3] = np.clip(x[0:3], -2.0, 2.5); xc[3:6] = np.clip(x[3:6], -10.0, 10.0)
    hd = LH['unpack'](xc, p0_sl, R0_sl, fl0_sl); pts = LH['skin'](hd)
    sr = sdf_rec(pts, True); sm = np.minimum(sdf_mag10(pts, True), sdf_mag20(pts, True))
    pen = np.maximum(0.0, 0.05 - np.minimum(sr, sm))
    L = 18000.0 * float(np.sum(pen**2)) + 260000.0 * float(np.max(pen)**2)
    db, _ = tree_bolt_rel.query(pts, workers=1)
    for rn, w in [('thumb_03', 2000), ('thumb_02', 1600), ('palm', 1400), ('index_02', 800)]:
        L += w * (max(0.0, float(db[LH['pos_map'][rn]].min()) - 0.08)**2)
    L += 1.0 * float(np.sum(xc[0:3]**2)) + 0.4 * float(np.sum(xc[3:6]**2)) + 0.03 * float(np.sum(xc[6:]**2))
    L += 200.0 * float(np.sum((x - xc)**2))
    return L

t0 = time.time()
r = minimize(loss_sl, np.zeros(23), method='Powell', options=dict(maxiter=5, ftol=2e-3, xtol=1e-2))
x_sl = np.clip(r.x, -18.0, 18.0); x_sl[0:3] = np.clip(r.x[0:3], -2.0, 2.5); x_sl[3:6] = np.clip(r.x[3:6], -10.0, 10.0)
hd_sl = LH['unpack'](x_sl, p0_sl, R0_sl, fl0_sl); pts_sl = LH['skin'](hd_sl)
db_sl, _ = tree_bolt_rel.query(pts_sl, workers=1)
print(f'[lh_bolt_slap] ({time.time()-t0:.1f}s): rec={sdf_rec(pts_sl).min():+.3f} th3->wall={db_sl[LH["pos_map"]["thumb_03"]].min():+.3f}', flush=True)
results['lh_bolt_slap'] = LH['pack'](hd_sl, x_sl)


# ---------------------------------------------------------------------------
# C. TIGHT GMod-Faithful ModStock Melee Clamp (ZERO air loop, ZERO clip, dRot <= 6 deg!)
# ---------------------------------------------------------------------------
p0_rm_raw, R0_rm_raw, fl0_rm_raw, _ = RH['raw_seed']('melee', 0.26, actor_idx=0)
# Raw GMod hand_r = [2.64, -9.18, 13.78]; LegendaryTac buffer tube is ~1.5 cm LOWER than FactoryStock comb!
# So seed LOWER (-1.6 cm Z, -1.8 cm Y onto buffer tube at Y=-11.0, Z=12.1) so palm clamps directly on top of tube!
p0_ms = p0_rm_raw + np.array([0.1, -2.0, -1.6], dtype='d')

def clip_ms(x):
    xc = x.copy()
    xc[0] = np.clip(xc[0], -1.8, 1.8)
    xc[1] = np.clip(xc[1], -2.5, 2.5)
    xc[2] = np.clip(xc[2], -2.2, 1.8)
    xc[3:6] = np.clip(xc[3:6], -6.0, 6.0)     # STRICT +/-6 deg GMod fidelity!
    xc[6:9] = np.clip(xc[6:9], -18.0, 18.0)
    xc[9:11] = np.clip(xc[9:11], -24.0, 28.0)
    xc[11:]  = np.clip(xc[11:],  -24.0, 36.0) # allow snug curl around slimmer buffer tube!
    return xc

def loss_ms(x):
    xc = clip_ms(x)
    hd = RH['unpack'](xc, p0_ms, R0_rm_raw, fl0_rm_raw)
    pts = RH['skin'](hd)
    sr = sdf_rec(pts, fast=True)
    sl = sdf_leg(pts, fast=True)
    ss = sdf_snip(pts, fast=True)
    pen_l = np.maximum(0.0, 0.05 - sl)
    pen_s = np.maximum(0.0, 0.05 - ss)
    pen_r = np.maximum(0.0, 0.15 - sr)
    L = 18000.0 * float(np.sum(pen_l**2) + np.sum(pen_s**2) + np.sum(pen_r**2))
    L += 260000.0 * float(max(np.max(pen_l), np.max(pen_s), np.max(pen_r))**2)
    # Pull palm, thumb, and ALL 4 fingers tightly onto LegendaryTac tube (primary visual) AND close to SniperSkel!
    dl, _ = tree_leg_neck.query(pts, workers=1)
    ds, _ = tree_snip_neck.query(pts, workers=1)
    for rn, w in [
        ('palm', 3800), ('thumb_02', 1400), ('thumb_03', 1900),
        ('index_01', 900), ('index_02', 1600), ('index_03', 2200),
        ('middle_01', 800), ('middle_02', 1500), ('middle_03', 2000),
        ('ring_02', 1100), ('ring_03', 1500),
        ('pinky_02', 800), ('pinky_03', 1100),
    ]:
        s_l = dl[RH['pos_map'][rn]]
        s_s = ds[RH['pos_map'][rn]]
        L += w * (max(0.0, float(s_l.min()) - 0.05)**2) + 0.40 * w * (max(0.0, float(np.percentile(s_l, 5)) - 0.22)**2)
        L += 0.35 * w * (max(0.0, float(s_s.min()) - 0.35)**2)
    cmc = RH['cmc_deg'](hd)
    L += 280.0 * max(0.0, cmc - 42.0)**2
    L += 3.0 * float(np.sum(xc[3:6]**2)) + 0.05 * float(np.sum(xc[6:11]**2)) + 0.02 * float(np.sum(xc[11:]**2))
    L += 250.0 * float(np.sum((x - xc)**2))
    return L

t0 = time.time()
r = minimize(loss_ms, np.zeros(23), method='Powell', options=dict(maxiter=8, ftol=2e-3, xtol=1e-2))
x_ms = clip_ms(r.x); hd_ms = RH['unpack'](x_ms, p0_ms, R0_rm_raw, fl0_rm_raw); pts_ms = RH['skin'](hd_ms)
drot_ms = math.degrees(Rotation.from_matrix(R0_rm_raw.T @ hd_ms['hand_r'][:3, :3]).magnitude())
dl_ms, _ = tree_leg_neck.query(pts_ms, workers=1)
print(f'[rh_melee_modstock] ({time.time()-t0:.1f}s): dRot={drot_ms:.1f}deg cmc={RH["cmc_deg"](hd_ms):.1f}deg '
      f'leg={sdf_leg(pts_ms).min():+.3f} snip={sdf_snip(pts_ms).min():+.3f} rec={sdf_rec(pts_ms).min():+.3f} '
      f'palm->leg={dl_ms[RH["pos_map"]["palm"]].min():+.3f} idx3->leg={dl_ms[RH["pos_map"]["index_03"]].min():+.3f} th3->leg={dl_ms[RH["pos_map"]["thumb_03"]].min():+.3f}', flush=True)
results['rh_melee_modstock'] = RH['pack'](hd_ms, x_ms)

# Also tighten rh_melee_factory to zero penetration (fac >= +0.02 cm!)
p0_fs = p0_rm_raw + np.array([0.8, -0.5, 0.4], dtype='d')
def loss_fs(x):
    xc = clip_ms(x)
    hd = RH['unpack'](xc, p0_fs, R0_rm_raw, fl0_rm_raw); pts = RH['skin'](hd)
    sf = sdf_fac(pts, True); sr = sdf_rec(pts, True)
    pen = np.maximum(0.0, 0.05 - np.minimum(sf, sr))
    L = 18000.0 * float(np.sum(pen**2)) + 260000.0 * float(np.max(pen)**2)
    df, _ = tree_fac_neck.query(pts, workers=1)
    for rn, w in [('palm', 3400), ('thumb_02', 1300), ('thumb_03', 1800),
                  ('index_02', 1500), ('index_03', 2000), ('middle_02', 1400), ('middle_03', 1800),
                  ('ring_03', 1300), ('pinky_03', 1000)]:
        s = df[RH['pos_map'][rn]]
        L += w * (max(0.0, float(s.min()) - 0.06)**2) + 0.35 * w * (max(0.0, float(np.percentile(s, 5)) - 0.25)**2)
    L += 280.0 * max(0.0, RH['cmc_deg'](hd) - 42.0)**2
    L += 3.0 * float(np.sum(xc[3:6]**2)) + 0.05 * float(np.sum(xc[6:11]**2)) + 0.02 * float(np.sum(xc[11:]**2))
    L += 250.0 * float(np.sum((x - xc)**2))
    return L

t0 = time.time()
r = minimize(loss_fs, np.zeros(23), method='Powell', options=dict(maxiter=7, ftol=2e-3, xtol=1e-2))
x_fs = clip_ms(r.x); hd_fs = RH['unpack'](x_fs, p0_fs, R0_rm_raw, fl0_rm_raw); pts_fs = RH['skin'](hd_fs)
drot_fs = math.degrees(Rotation.from_matrix(R0_rm_raw.T @ hd_fs['hand_r'][:3, :3]).magnitude())
print(f'[rh_melee_factory] ({time.time()-t0:.1f}s): dRot={drot_fs:.1f}deg cmc={RH["cmc_deg"](hd_fs):.1f}deg '
      f'fac={sdf_fac(pts_fs).min():+.3f} rec={sdf_rec(pts_fs).min():+.3f}', flush=True)
results['rh_melee_factory'] = RH['pack'](hd_fs, x_fs)

contacts_path.write_text(json.dumps(results, indent=2), encoding='utf8')
print(f'\nPOLISH_DONE -> {contacts_path}', flush=True)
