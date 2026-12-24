"""Solve faithful, zero-clip right-hand melee stock grasps DIRECTLY from the unmodified
GMod MW19 reference source (`c_snip_svd.mdl` via `motion.get_clip` — NEVER from corrupted R3 `melee.npz`!).

Key principles (strictly anchored to the GMod mod reference):
  1. Source of truth: `motion.get_clip(motion.make_clip('melee'), times)` at f=14 (1.9 deg match to raw MDL):
       - Inner palm flush on top-right of stock neck
       - Thumb naturally wrapped OVER the top comb down onto the far left (-X) side (thumb_cmc = 26.3 deg!)
       - All 4 fingers wrapping down the right (+X) flank and curling cleanly UNDER the stock bar into the thumbhole
  2. Strict rotation fidelity: hand_r Euler delta hard-clamped to [-6, +6] deg and thumb_01_r delta to [-14, +14] deg
     so the GMod mod's authentic grip orientation & wrist alignment can NEVER be distorted or inverted!
  3. Exact 2D (Y, Z) watertight SDFs in 1.0x Blender cm for:
       - Factory thumbhole wooden stock (`SVD_FactoryStock`, exact hollow thumbhole preserved)
       - All 6 aftermarket modular stocks (`Stock_Core`, `Stock_QR`, `Stock_Skel`, `Stock_VKT`,
         `Stock_SniperSkel`, and upgraded `SM_TacticalStock_SVD` Legendary Tactical Stock)
       - Rear receiver & PSO-1 eyecup (`WPN_body`)
"""
from pathlib import Path
import json
import math
import sys
import time
import numpy as np
from scipy.optimize import minimize
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

PRJ = Path(r'D:\FPS3D\FPSGAME')
sys.path.insert(0, str(PRJ / 'Tools' / 'SVD_MW19_GMod_20261222'))
import motion

WORK_R3 = PRJ / 'Work' / 'SVD_MW19_GMod_20261222'
WORK_UE = PRJ / 'Work' / 'SVD_MW19_Game_20261223'
OUT_JSON = WORK_UE / 'melee_grasps_v2.json'
MSCALE = 0.98

# ---------------------------------------------------------------------------
# 1. Load V9 Hand Mesh & Skin Weights + Pure Unmodified GMod c_snip_svd.mdl f14 Seed
# ---------------------------------------------------------------------------
BIND_INV = np.linalg.inv(motion.bind.astype('d'))
dom = np.argmax(motion.wts, axis=1)

RH_BONES = [
    'hand_r',
    'thumb_01_r', 'thumb_02_r', 'thumb_03_r',
    'index_metacarpal_r', 'index_01_r', 'index_02_r', 'index_03_r',
    'middle_metacarpal_r', 'middle_01_r', 'middle_02_r', 'middle_03_r',
    'ring_metacarpal_r', 'ring_01_r', 'ring_02_r', 'ring_03_r',
    'pinky_metacarpal_r', 'pinky_01_r', 'pinky_02_r', 'pinky_03_r',
]
RH_FINGERS = [b for b in RH_BONES if b != 'hand_r']
_regions = {
    'palm': ['hand_r', 'index_metacarpal_r', 'middle_metacarpal_r', 'ring_metacarpal_r', 'pinky_metacarpal_r'],
}
for dig in ('thumb', 'index', 'middle', 'ring', 'pinky'):
    for seg in ('01', '02', '03'):
        _regions[f'{dig}_{seg}'] = [f'{dig}_{seg}_r']
_reg_ids = {rn: np.concatenate([np.where(dom == motion.bidx[bn])[0] for bn in bns]) for rn, bns in _regions.items()}
_all_ids = np.unique(np.concatenate(list(_reg_ids.values())))
POS_MAP = {rn: np.searchsorted(_all_ids, ids) for rn, ids in _reg_ids.items()}
REF_H = motion.ref[_all_ids].astype('d')
WTS_H = motion.wts[_all_ids].astype('d')

V9_LOC_BIND = {}
for bn in RH_FINGERS:
    fj = motion.bidx[bn]
    pj = motion.bind_parents[fj]
    V9_LOC_BIND[bn] = (motion.bind[pj, :3, :3].T @ motion.bind[fj, :3, :3]).astype('d')

# Extract PURE unmodified GMod c_snip_svd.mdl melee[14] right hand directly from motion.get_clip!
_clip_m1 = motion.make_clip('melee')
_dst_m1, _act_m1, _, _, _ = motion.get_clip(_clip_m1, np.arange(79) / 60.0)
_inv_w14 = np.linalg.inv(_act_m1[14, 0].astype('d'))
_b14 = _dst_m1[14].astype('d')
_M_h_gmod = _inv_w14 @ _b14[motion.bidx['hand_r']]
# Convert weapon-relative hand origin from 0.98 preview scale to true 1.00x UE weapon scale
P_GMOD_1X = (_M_h_gmod[:3, 3] / MSCALE).copy()
R_GMOD = _M_h_gmod[:3, :3].copy()
FLOC_GMOD = {}
for bn in RH_FINGERS:
    fj = motion.bidx[bn]
    pj = motion.bind_parents[fj]
    FLOC_GMOD[bn] = (_b14[pj, :3, :3].T @ _b14[fj, :3, :3]).copy()

# Verify finger curl sign in V9 local frame
def _verify_curl_sign():
    fj1 = motion.bidx['middle_01_r']
    fj2 = motion.bidx['middle_02_r']
    R1 = motion.bind[fj1, :3, :3]
    v_seg = R1.T @ (motion.bind[fj2, :3, 3] - motion.bind[fj1, :3, 3])
    xh = motion.bind[motion.bidx['hand_r'], :3, 0]
    palm_in_f = R1.T @ (-xh)
    ax = np.cross(v_seg / np.linalg.norm(v_seg), palm_in_f / np.linalg.norm(palm_in_f))
    return 1.0 if ax[2] >= 0.0 else -1.0

CURL_SIGN = _verify_curl_sign()
print(f'[RAW GMOD c_snip_svd.mdl f14] hand_r_1x={np.round(P_GMOD_1X, 2).tolist()} curl_sign={CURL_SIGN:+.0f}', flush=True)

# ---------------------------------------------------------------------------
# 2. Exact 2D (Y, Z) Watertight SDFs for FactoryStock + RearBody + All 6 ModStocks
# ---------------------------------------------------------------------------
col = np.load(WORK_R3 / 'svd_r3_collision.npz')
leg_v = np.load(WORK_UE / 'leg_stock_bl1x.npy').astype('d')


def sample_tri_surface(verts_1x, tris, n_sub=4, stride=1):
    p0, p1, p2 = verts_1x[tris[:, 0]], verts_1x[tris[:, 1]], verts_1x[tris[:, 2]]
    pts = []
    for i in range(n_sub + 1):
        for j in range(n_sub + 1 - i):
            u = i / n_sub
            w = j / n_sub
            k = 1.0 - u - w
            pts.append(u * p0 + w * p1 + k * p2)
    return np.concatenate(pts, axis=0)[::stride]


def build_yz_sdf(pts_1x, y_lo, y_hi, z_lo, z_hi, n_y=64, n_z=40):
    """Exact 2D (Y, Z) cell signed distance function in 1.0x Blender cm (exact hollow thumbhole & stepped profiles!)."""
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
        if xv < x_min[a, b]:
            x_min[a, b] = xv
        if xv > x_max[a, b]:
            x_max[a, b] = xv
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


v_all_1x = col['WPN_all_v'].astype('d')
pts_fac = sample_tri_surface(v_all_1x, col['WPN_fac_t'], n_sub=6)
pts_body = sample_tri_surface(v_all_1x, col['WPN_body_t'], n_sub=3)
sdf_fac_all = build_yz_sdf(pts_fac, -36.0, -9.0, -9.0, 7.0, n_y=72, n_z=44)
pts_fac_bar = pts_fac[(pts_fac[:, 1] >= -25.5) & (pts_fac[:, 1] <= -10.5) & (pts_fac[:, 2] >= 0.15)]
sdf_fac_bar = build_yz_sdf(pts_fac_bar, -25.5, -10.5, 0.10, 6.2, n_y=56, n_z=28)
sdf_rear_body = build_yz_sdf(pts_body, -16.0, 4.0, -9.5, 13.0, n_y=48, n_z=40)

mod_sdfs = {}
mod_neck_pts = []
for sk_name in ('Stock_Core', 'Stock_QR', 'Stock_Skel', 'Stock_VKT', 'Stock_SniperSkel'):
    pv = sample_tri_surface(col[f'{sk_name}_v'].astype('d'), col[f'{sk_name}_t'], n_sub=4, stride=2)
    mod_sdfs[sk_name] = build_yz_sdf(pv, -36.0, -9.5, -9.0, 9.5, n_y=64, n_z=40)
    mod_neck_pts.append(pv[(pv[:, 1] >= -22.5) & (pv[:, 1] <= -14.5) & (pv[:, 2] >= 0.0)][::2])
mod_sdfs['Stock_LegendaryTac'] = build_yz_sdf(leg_v, -36.0, -9.5, -8.0, 7.0, n_y=64, n_z=36)
mod_neck_pts.append(leg_v[(leg_v[:, 1] >= -22.5) & (leg_v[:, 1] <= -14.5) & (leg_v[:, 2] >= 0.0)][::4])
mod_neck_all = np.concatenate(mod_neck_pts, axis=0)
tree_mod_neck = cKDTree(mod_neck_all[::max(1, len(mod_neck_all) // 1600)])

# ---------------------------------------------------------------------------
# 3. Hand Kinematics Helpers
# ---------------------------------------------------------------------------
def fk_rh(p_h, eul_deg, f_deltas, base_R, base_floc):
    R_h = Rotation.from_euler('xyz', np.radians(eul_deg)).as_matrix() @ base_R
    M_h = np.eye(4, dtype='d'); M_h[:3, :3] = R_h; M_h[:3, 3] = p_h
    res = {'hand_r': M_h}
    for bn in RH_FINGERS:
        fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
        pm = res[pn]
        off = motion.V9_PAR_LOCAL[bn][:3, 3]
        R_loc = base_floc[bn].copy()
        if bn in f_deltas:
            R_loc = R_loc @ Rotation.from_euler('xyz', np.radians(f_deltas[bn])).as_matrix()
        m = np.eye(4, dtype='d')
        m[:3, 3] = pm[:3, 3] + pm[:3, :3] @ off
        m[:3, :3] = pm[:3, :3] @ R_loc
        res[bn] = m
    return res


def skin_rh(hd):
    B = np.tile(np.eye(4, dtype='d'), (len(motion.bones), 1, 1))
    M_hd = hd['hand_r'] @ BIND_INV[motion.bidx['hand_r']]
    for bn in ('lowerarm_r', 'lowerarm_twist_01_r', 'lowerarm_twist_02_r'):
        B[motion.bidx[bn]] = M_hd @ motion.bind[motion.bidx[bn]]
    for bn, M in hd.items():
        B[motion.bidx[bn]] = M
    sk = B @ BIND_INV
    mix = (WTS_H @ sk[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)
    return np.einsum('nij,nj->ni', mix[:, :, :3], REF_H) + mix[:, :, 3]


def unpack_rh(x, p0, R0, floc0):
    s = CURL_SIGN
    p_h = p0 + np.array([x[0], x[1], x[2]], dtype='d')
    eul = np.array([x[3], x[4], x[5]], dtype='d')
    fd = {
        'thumb_01_r':  [x[6],  x[7],  x[8]],
        'thumb_02_r':  [0.0,   0.0,   s * x[9]],
        'thumb_03_r':  [0.0,   0.0,   s * x[10]],
        'index_01_r':  [0.0,   0.0,   s * x[11]],
        'index_02_r':  [0.0,   0.0,   s * x[12]],
        'index_03_r':  [0.0,   0.0,   s * x[13]],
        'middle_01_r': [0.0,   0.0,   s * x[14]],
        'middle_02_r': [0.0,   0.0,   s * x[15]],
        'middle_03_r': [0.0,   0.0,   s * x[16]],
        'ring_01_r':   [0.0,   0.0,   s * x[17]],
        'ring_02_r':   [0.0,   0.0,   s * x[18]],
        'ring_03_r':   [0.0,   0.0,   s * x[19]],
        'pinky_01_r':  [0.0,   0.0,   s * x[20]],
        'pinky_02_r':  [0.0,   0.0,   s * x[21]],
        'pinky_03_r':  [0.0,   0.0,   s * x[22]],
    }
    return fk_rh(p_h, eul, fd, R0, floc0)


def pack_rh(hd, x):
    floc_out = {}
    for bn in RH_FINGERS:
        fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
        floc_out[bn] = (hd[pn][:3, :3].T @ hd[bn][:3, :3]).tolist()
    return dict(
        hand_in_wpn_bl1x=hd['hand_r'].tolist(),
        finger_locals=floc_out,
        opt_x=x.tolist(),
    )


def thumb_cmc_deg(hd):
    R_t1_loc = hd['hand_r'][:3, :3].T @ hd['thumb_01_r'][:3, :3]
    dR = V9_LOC_BIND['thumb_01_r'].T @ R_t1_loc
    return math.degrees(Rotation.from_matrix(dR).magnitude())


# ---------------------------------------------------------------------------
# 4. Solve (A) Factory Thumbhole Stock Grasp — Minimal Faithful Fit to Raw GMod c_snip_svd.mdl
# ---------------------------------------------------------------------------
# Anchor DIRECTLY at pure raw GMod P_GMOD_1X = [3.86, -18.46, 9.83] (palm is ALREADY +0.23 cm flush!).
# Keep hand_r.Y strictly near raw GMod [-19.8, -17.8] so thumb_03 sits on the wood comb (NEVER hitting receiver!)
# and fingers curl deeply under Z=+0.37 into the hollow thumbhole with zero air loop!
p0_f = P_GMOD_1X + np.array([0.45, -0.35, 0.45], dtype='d')
R0_f = R_GMOD.copy()
fl0_f = {bn: m.copy() for bn, m in FLOC_GMOD.items()}

hd_fs = unpack_rh(np.zeros(23), p0_f, R0_f, fl0_f); pts_fs = skin_rh(hd_fs)
print(f'[SEED FACTORY GMod] hand_r={np.round(hd_fs["hand_r"][:3,3],2).tolist()} '
      f'fac_min={sdf_fac_all(pts_fs,True).min():+.2f}cm rear_min={sdf_rear_body(pts_fs,True).min():+.2f}cm '
      f'th3={np.round(hd_fs["thumb_03_r"][:3,3],1).tolist()} i3={np.round(hd_fs["index_03_r"][:3,3],1).tolist()} '
      f'm3={np.round(hd_fs["middle_03_r"][:3,3],1).tolist()} cmc={thumb_cmc_deg(hd_fs):.1f}deg', flush=True)


def clip_fac(x):
    xc = x.copy()
    xc[0] = np.clip(xc[0], -0.6, 0.90)   # hand_r.X in [3.71, 5.21]
    xc[1] = np.clip(xc[1], -1.2, 0.90)   # hand_r.Y in [-20.0, -17.9] (centered on GMod -18.46!)
    xc[2] = np.clip(xc[2], -0.5, 0.60)   # hand_r.Z in [9.78, 10.88]
    # STRICT rotation fidelity to GMod mod! Hand orientation stays within +/-6 deg of raw c_snip_svd.mdl!
    xc[3:6] = np.clip(xc[3:6], -6.0, 6.0)
    # Natural thumb_01 adjustment around GMod's 26.3 deg thumb so thumb arches cleanly over Z=+5.83 comb!
    xc[6] = np.clip(xc[6], -24.0, 24.0)
    xc[7] = np.clip(xc[7], -18.0, 18.0)
    xc[8] = np.clip(xc[8], -24.0, 24.0)
    xc[9:11] = np.clip(xc[9:11], -24.0, 28.0)
    xc[11:] = np.clip(xc[11:], -26.0, 34.0)
    return xc


def loss_factory(x):
    xc = clip_fac(x)
    hd = unpack_rh(xc, p0_f, R0_f, fl0_f)
    pts = skin_rh(hd)
    sf_v = sdf_fac_all(pts, fast=True)
    sr_v = sdf_rear_body(pts, fast=True)
    sb = sdf_fac_bar(pts, fast=True)

    pen_f = np.maximum(0.0, 0.06 - sf_v)
    pen_r = np.maximum(0.0, 0.30 - sr_v)
    L = 12000.0 * float(np.sum(pen_f ** 2) + np.sum(pen_r ** 2)) + 180000.0 * float(max(np.max(pen_f), np.max(pen_r)) ** 2)

    # Pull palm, thumb (over top comb onto left side!), and ALL 4 fingers tightly flush against the wood bridge!
    for rn, w in [
        ('palm', 3600),
        ('thumb_01', 650), ('thumb_02', 1400), ('thumb_03', 1900),
        ('index_01', 900), ('index_02', 1500), ('index_03', 2000),
        ('middle_01', 700), ('middle_02', 1300), ('middle_03', 1800),
        ('ring_02', 1000), ('ring_03', 1400),
        ('pinky_02', 750), ('pinky_03', 1100),
    ]:
        s = sb[POS_MAP[rn]]
        L += w * (max(0.0, float(s.min()) - 0.06) ** 2) + 0.45 * w * (max(0.0, float(np.percentile(s, 5)) - 0.20) ** 2)

    for dig in ('index', 'middle', 'ring'):
        p3 = hd[f'{dig}_03_r'][:3, 3]
        L += 650.0 * max(0.0, p3[0] - 0.1) ** 2 + 450.0 * max(0.0, p3[2] - 0.4) ** 2
    L += 500.0 * max(0.0, hd['thumb_03_r'][0, 3] - (-2.0)) ** 2
    cmc = thumb_cmc_deg(hd)
    L += 220.0 * max(0.0, cmc - 43.0) ** 2
    L += 25.0 * float(np.sum((hd['hand_r'][:3, 3] - P_GMOD_1X) ** 2))
    L += 2.5 * float(np.sum(xc[3:6] ** 2)) + 0.08 * float(np.sum(xc[6:11] ** 2)) + 0.03 * float(np.sum(xc[11:] ** 2))
    L += 200.0 * float(np.sum((x - xc) ** 2))
    return L


t0 = time.time()
r_f = minimize(loss_factory, np.zeros(23), method='Powell', options=dict(maxiter=12, ftol=3e-3, xtol=8e-3))
xf = clip_fac(r_f.x)
hd_f = unpack_rh(xf, p0_f, R0_f, fl0_f); pts_f = skin_rh(hd_f)
sf = sdf_fac_all(pts_f); sb_f = sdf_fac_bar(pts_f); sr_f = sdf_rear_body(pts_f)
d_rot_f = math.degrees(Rotation.from_matrix(R_GMOD.T @ hd_f['hand_r'][:3, :3]).magnitude())
print(f'\n[FACTORY GMod-Faithful] ({time.time()-t0:.1f}s) dRot_vs_GMod={d_rot_f:.1f}deg thumb_cmc={thumb_cmc_deg(hd_f):.1f}deg '
      f'fac_min={sf.min():+.3f}cm rear_min={sr_f.min():+.3f}cm', flush=True)
for rn in ('palm', 'thumb_01', 'thumb_02', 'thumb_03', 'index_02', 'index_03', 'middle_02', 'middle_03', 'ring_03', 'pinky_03'):
    print(f'   {rn:10s}: bar_min={sb_f[POS_MAP[rn]].min():+.3f}cm  all_min={sf[POS_MAP[rn]].min():+.3f}cm', flush=True)
for bn in ('hand_r', 'thumb_02_r', 'thumb_03_r', 'index_01_r', 'index_03_r', 'middle_01_r', 'middle_03_r', 'pinky_03_r'):
    print(f'   {bn:12s}: {np.round(hd_f[bn][:3, 3], 2).tolist()}', flush=True)

# ---------------------------------------------------------------------------
# 5. Solve (B) Universal Modular Aftermarket Stock Grasp — Position-Adapted GMod Pose!
# ---------------------------------------------------------------------------
def sdf_all_6_mod(pts, fast=False):
    sds = [fn(pts, fast=fast) for fn in mod_sdfs.values()]
    sds.append(sdf_rear_body(pts, fast=fast))
    return np.minimum.reduce(sds)


# Seed cleanly behind the Y=-14.0 PSO-1 eyecup (hand_r.Y in [-21.6, -19.6]) so thumb_03 sits on the
# Y in [-17.5, -15.0] stock neck with ZERO PSO-1 / receiver collision and ZERO clip across all 6 stocks!
p0_m = P_GMOD_1X + np.array([1.85, -2.25, 1.45], dtype='d')
R0_m = R_GMOD.copy()
fl0_m = {bn: m.copy() for bn, m in FLOC_GMOD.items()}
# Gently open MCP by -6 deg in seed so wider 5.1cm LegendaryTac hinge clears cleanly without lifting palm
for dig in ('index', 'middle', 'ring', 'pinky'):
    fl0_m[f'{dig}_01_r'] = fl0_m[f'{dig}_01_r'] @ Rotation.from_euler('xyz', np.radians([0.0, 0.0, -CURL_SIGN * 6.0])).as_matrix()

hd_ms = unpack_rh(np.zeros(23), p0_m, R0_m, fl0_m); pts_ms = skin_rh(hd_ms)
print(f'\n[SEED MODSTOCK GMod] hand_r={np.round(hd_ms["hand_r"][:3,3],2).tolist()} '
      f'mod_min={sdf_all_6_mod(pts_ms,True).min():+.2f}cm rear_min={sdf_rear_body(pts_ms,True).min():+.2f}cm '
      f'th3={np.round(hd_ms["thumb_03_r"][:3,3],1).tolist()} m3={np.round(hd_ms["middle_03_r"][:3,3],1).tolist()}', flush=True)


def clip_mod(x):
    xc = x.copy()
    xc[0] = np.clip(xc[0], -0.9, 0.70)   # hand_r.X in [4.81, 6.41]
    xc[1] = np.clip(xc[1], -1.2, 1.10)   # hand_r.Y in [-21.9, -19.6] (cleanly behind Y=-14 PSO-1 eyecup!)
    xc[2] = np.clip(xc[2], -0.9, 0.75)   # hand_r.Z in [10.38, 12.03]
    # STRICT +/-6 deg rotation fidelity to GMod mod!
    xc[3:6] = np.clip(xc[3:6], -6.0, 6.0)
    xc[6] = np.clip(xc[6], -24.0, 24.0)
    xc[7] = np.clip(xc[7], -16.0, 16.0)
    xc[8] = np.clip(xc[8], -24.0, 24.0)
    xc[9:11] = np.clip(xc[9:11], -24.0, 28.0)
    xc[11:] = np.clip(xc[11:], -28.0, 34.0)
    return xc


def loss_modstock(x):
    xc = clip_mod(x)
    hd = unpack_rh(xc, p0_m, R0_m, fl0_m)
    pts = skin_rh(hd)
    sm = sdf_all_6_mod(pts, fast=True)
    sr = sdf_rear_body(pts, fast=True)
    d_neck, _ = tree_mod_neck.query(pts, workers=1)

    pen_m = np.maximum(0.0, 0.06 - sm)
    pen_r = np.maximum(0.0, 0.30 - sr)
    L = 14000.0 * float(np.sum(pen_m ** 2) + np.sum(pen_r ** 2)) + 220000.0 * float(max(np.max(pen_m), np.max(pen_r)) ** 2)

    # Pull palm, thumb, and fingers tightly onto the Y=[-22.5,-14.5] stock neck!
    d_snip = mod_sdfs['Stock_SniperSkel'](pts, fast=True)
    d_leg = mod_sdfs['Stock_LegendaryTac'](pts, fast=True)
    for rn, w in [
        ('palm', 3000),
        ('thumb_02', 1100), ('thumb_03', 1600),
        ('index_01', 650), ('index_02', 1100), ('index_03', 1600),
        ('middle_01', 550), ('middle_02', 1000), ('middle_03', 1500),
        ('ring_02', 800), ('ring_03', 1200),
        ('pinky_02', 600), ('pinky_03', 900),
    ]:
        s = d_neck[POS_MAP[rn]]
        L += w * (max(0.0, float(s.min()) - 0.06) ** 2) + 0.35 * w * (max(0.0, float(np.percentile(s, 5)) - 0.28) ** 2)
    for rn, w in [('palm', 450), ('thumb_03', 350), ('index_03', 350), ('middle_03', 350)]:
        L += w * (max(0.0, float(d_snip[POS_MAP[rn]].min()) - 0.45) ** 2)
        L += w * (max(0.0, float(d_leg[POS_MAP[rn]].min()) - 0.10) ** 2)

    cmc = thumb_cmc_deg(hd)
    L += 220.0 * max(0.0, cmc - 44.0) ** 2
    L += 15.0 * float(np.sum((hd['hand_r'][:3, 3] - p0_m) ** 2))
    L += 2.5 * float(np.sum(xc[3:6] ** 2)) + 0.08 * float(np.sum(xc[6:11] ** 2)) + 0.03 * float(np.sum(xc[11:] ** 2))
    L += 200.0 * float(np.sum((x - xc) ** 2))
    return L


t0 = time.time()
r_m = minimize(loss_modstock, np.zeros(23), method='Powell', options=dict(maxiter=12, ftol=3e-3, xtol=8e-3))
xm = clip_mod(r_m.x)
hd_m = unpack_rh(xm, p0_m, R0_m, fl0_m); pts_m = skin_rh(hd_m)
d_rot_m = math.degrees(Rotation.from_matrix(R_GMOD.T @ hd_m['hand_r'][:3, :3]).magnitude())
print(f'\n[MODSTOCK GMod-Faithful] ({time.time()-t0:.1f}s) dRot_vs_GMod={d_rot_m:.1f}deg thumb_cmc={thumb_cmc_deg(hd_m):.1f}deg '
      f'rear_min={sdf_rear_body(pts_m).min():+.3f}cm', flush=True)
for sk, fn in mod_sdfs.items():
    sd = fn(pts_m)
    print(f'   vs {sk:18s}: min={sd.min():+.3f}cm  palm={sd[POS_MAP["palm"]].min():+.3f}  th2={sd[POS_MAP["thumb_02"]].min():+.3f}  th3={sd[POS_MAP["thumb_03"]].min():+.3f}  idx3={sd[POS_MAP["index_03"]].min():+.3f}  mid3={sd[POS_MAP["middle_03"]].min():+.3f}', flush=True)
for bn in ('hand_r', 'thumb_02_r', 'thumb_03_r', 'index_01_r', 'index_03_r', 'middle_01_r', 'middle_03_r', 'pinky_03_r'):
    print(f'   {bn:12s}: {np.round(hd_m[bn][:3, 3], 2).tolist()}', flush=True)

out = dict(
    rh_melee_factory=pack_rh(hd_f, xf),
    rh_melee_modstock=pack_rh(hd_m, xm),
)
OUT_JSON.write_text(json.dumps(out, indent=2), encoding='utf8')
print(f'\nSAVED_MELEE_GRASPS_V2 -> {OUT_JSON}', flush=True)
