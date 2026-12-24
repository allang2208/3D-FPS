"""Watertight 3D SDF Contact Optimizer for SVD R3 Polish:
  1. `lh_hg_brace`       : Left handguard brace for draw_first, reload_empty, reload_xmag_empty, inspect Stage B
  2. `rh_bolt_rack`      : Right hand charging-handle hook locked onto SVD_Bolt knob (draw_first, reload_empty, reload_xmag_empty)
  3. `lh_bolt_rack`      : Left hand under-gun charging-handle hook locked onto SVD_Bolt knob (reload_fast_empty, reload_xmag_fast_empty)
  4. `lh_melee_hg`       : Left hand overhand melee handguard wrap (melee, melee2, melee_modstock, melee2_modstock)
  5. `rh_melee_factory`  : Right hand melee stock grasp for SVD_FactoryStock (melee, melee2)
  6. `rh_melee_modstock` : Right hand melee stock grasp universally adapted for ALL 5 modular SVD stocks
                           (SM_SVD_core_stock, SM_SVD_qr_performance, SM_SVD_skeleton, V5 VKT68S, SM_SniperSkeleton_SVD)

Saves exact fixed-bone-length V9 hand transforms & parent-local finger rotations to
Work/SVD_MW19_GMod_20261222/approved_r3_contacts_v9.json."""
from pathlib import Path
import json, sys, time
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from scipy.optimize import minimize

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
ANIM = WORK / 'Animation'
sys.path.insert(0, str(TOOL))
import motion

cal = motion.load_cal()
mscale = float(cal['model_scale'])
col = np.load(WORK / 'svd_r3_collision.npz')

# ---------------------------------------------------------------------------
# 1. Exact Watertight Slice-Hull + Surface KDTree SDF Builders (Immune to hollow shells!)
# ---------------------------------------------------------------------------
def build_y_slice_sdf(verts_unscaled, y_lo_clip, y_hi_clip, z_lo_clip=-99.0, z_hi_clip=99.0, n_y=48, hollow_z_band=None):
    """Build watertight outer-envelope SDF sliced along weapon Y axis (great for handguard, receiver, stocks!)."""
    v_all = verts_unscaled.astype('d') * mscale
    m = (v_all[:, 1] >= y_lo_clip) & (v_all[:, 1] <= y_hi_clip) & (v_all[:, 2] >= z_lo_clip) & (v_all[:, 2] <= z_hi_clip)
    v = v_all[m]
    y_min, y_max = float(v[:, 1].min()), float(v[:, 1].max())
    y_edges = np.linspace(y_min, y_max, n_y + 1)
    x_lo = np.zeros(n_y); x_hi = np.zeros(n_y)
    z_lo = np.zeros(n_y); z_hi = np.zeros(n_y)
    yi = np.clip(np.digitize(v[:, 1], y_edges) - 1, 0, n_y - 1)
    for k in range(n_y):
        sub = v[yi == k]
        if len(sub):
            x_lo[k] = float(sub[:, 0].min()); x_hi[k] = float(sub[:, 0].max())
            z_lo[k] = float(sub[:, 2].min()); z_hi[k] = float(sub[:, 2].max())
        elif k > 0:
            x_lo[k], x_hi[k], z_lo[k], z_hi[k] = x_lo[k-1], x_hi[k-1], z_lo[k-1], z_hi[k-1]

    tree_fast = cKDTree(v[::max(1, len(v) // 1200)])
    tree_full = cKDTree(v)

    def sdf(pts, fast=False):
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        iy = np.clip(np.digitize(y, y_edges) - 1, 0, n_y - 1)
        dx = np.maximum(x_lo[iy] - x, x - x_hi[iy])
        dy = np.maximum(y_min - y, y - y_max)
        dz = np.maximum(z_lo[iy] - z, z - z_hi[iy])
        inside = (dx <= 0.0) & (dy <= 0.0) & (dz <= 0.0)
        if hollow_z_band is not None:
            hz_lo, hz_hi, hy_lo, hy_hi = hollow_z_band
            in_hole = (y >= hy_lo) & (y <= hy_hi) & (z >= hz_lo) & (z <= hz_hi)
            inside = inside & (~in_hole)
        sd_in = np.maximum(np.maximum(dx, dy), dz)
        d_out = np.zeros(len(pts), dtype='d')
        out_m = ~inside
        if np.any(out_m):
            tr = tree_fast if fast else tree_full
            d_out[out_m], _ = tr.query(pts[out_m], k=1)
        return np.where(inside, sd_in, d_out)
    return sdf, dict(y_range=[y_min, y_max], x_range=[float(x_lo.min()), float(x_hi.max())], z_range=[float(z_lo.min()), float(z_hi.max())])


def build_box_sdf(verts_unscaled, x_clip=None):
    v = verts_unscaled.astype('d') * mscale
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


# Extract vertex sets for WPN_body (without SVD_FactoryStock) and SVD_FactoryStock
v_all = col['WPN_all_v']
body_vi = np.unique(col['WPN_body_t'])
fac_vi = np.unique(col['WPN_fac_t'])
v_body = v_all[body_vi]
v_fac = v_all[fac_vi]

# 1A. Handguard + rear-sight-block watertight SDF (Y in [14, 46], Z in [-2, 8.5], excluding PSO-1 scope above Z>8)
sdf_hg, meta_hg = build_y_slice_sdf(v_body, 14.0, 46.0, -3.0, 8.2, n_y=64)
# 1B. Receiver + dust cover + scope mount SDF (Y in [-4, 24], Z in [-2, 12], excluding X < -2.3 scope overhang? Keep real receiver core!)
sdf_rec, meta_rec = build_y_slice_sdf(v_body, -3.0, 23.0, -1.5, 8.0, n_y=48)
# 1C. SVD_Bolt carrier plate (X <= 2.30) and charging-handle knob (X >= 2.25)
sdf_bolt_body, bb_lo, bb_hi = build_box_sdf(col['SVD_Bolt_v'], x_clip=(-5.0, 2.32))
sdf_bolt_knob, bk_lo, bk_hi = build_box_sdf(col['SVD_Bolt_v'], x_clip=(2.20, 5.0))
# 1D. Seated 10rd & 20rd mag union (for left under-gun bolt-rack clearance!)
v_mags = np.concatenate([col['SVD_MagA_v'], col['SVD_ExtMagA_v']], axis=0)
sdf_mags, _ = build_y_slice_sdf(v_mags, 5.0, 19.0, -16.0, 1.5, n_y=32)

# 1E. Factory SVD thumbhole stock SDF (with hollow thumbhole cutout Y in [-24.5, -13.5], Z in [-4.5, +1.8]!)
v_fac_and_grip = np.concatenate([v_fac, v_body[(v_body[:, 1] * mscale >= -14.0) & (v_body[:, 1] * mscale <= -2.0)]], axis=0)
# Measure factory stock hollow cutout carefully: upper strut Z=[+2.2, +5.7], lower strut Z=[-8.3, -5.0] at Y=[-24, -14]
sdf_fac_stock, meta_fac = build_y_slice_sdf(
    v_fac, -34.0, -9.5, -9.0, 7.0, n_y=48,
    hollow_z_band=(-4.8, 1.8, -26.0, -13.5),
)
# Also solid upper bar of factory stock (Y in [-26, -9.5], Z in [+1.5, +6.5]) for crisp palm/finger contact!
sdf_fac_bar, _ = build_y_slice_sdf(v_fac, -26.0, -9.5, 1.5, 6.5, n_y=32)

# 1F. UNION OF ALL 5 AFTERMARKET MODULAR SVD STOCKS + PISTOL GRIP/RECEIVER REAR!
# Build individual watertight SDF for EACH of the 5 modular stocks -> union SDF = min(sd_i) across all 5!
mod_stock_sdfs = {}
for sk in ('Stock_Core', 'Stock_QR', 'Stock_Skel', 'Stock_VKT', 'Stock_SniperSkel'):
    s_fn, s_meta = build_y_slice_sdf(col[f'{sk}_v'], -38.0, -8.8, -9.0, 7.5, n_y=56)
    mod_stock_sdfs[sk] = s_fn
    print(f'MOD_SDF {sk:16s}: {s_meta}', flush=True)

# Pistol grip + rear receiver of WPN_body (Y in [-12, +1])
sdf_rear_body, _ = build_y_slice_sdf(v_body, -12.0, 2.0, -9.0, 8.5, n_y=28)

def sdf_all_mod_stocks(pts, fast=False):
    sds = [fn(pts, fast=fast) for fn in mod_stock_sdfs.values()]
    sds.append(sdf_rear_body(pts, fast=fast))
    return np.minimum.reduce(sds)

print(f'BOLT_KNOB: lo={np.round(bk_lo,2)} hi={np.round(bk_hi,2)}', flush=True)
print(f'HG_META: {meta_hg}', flush=True)

# ---------------------------------------------------------------------------
# 2. V9 Fixed-Bone-Length Hand Kinematics & Exact Skin Evaluation (Left & Right!)
# ---------------------------------------------------------------------------
BIND_INV = np.linalg.inv(motion.bind)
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
        'palm':      [f'hand_{side}', f'index_metacarpal_{side}', f'middle_metacarpal_{side}', f'ring_metacarpal_{side}', f'pinky_metacarpal_{side}'],
        'thumb_01':  [f'thumb_01_{side}'], 'thumb_02':  [f'thumb_02_{side}'], 'thumb_03':  [f'thumb_03_{side}'],
        'index_01':  [f'index_01_{side}'], 'index_02':  [f'index_02_{side}'], 'index_03':  [f'index_03_{side}'],
        'middle_01': [f'middle_01_{side}'],'middle_02': [f'middle_02_{side}'],'middle_03': [f'middle_03_{side}'],
        'ring_01':   [f'ring_01_{side}'],  'ring_02':   [f'ring_02_{side}'],  'ring_03':   [f'ring_03_{side}'],
        'pinky_01':  [f'pinky_01_{side}'], 'pinky_02':  [f'pinky_02_{side}'], 'pinky_03':  [f'pinky_03_{side}'],
    }
    reg_ids = {rn: np.concatenate([np.where(dom == motion.bidx[bn])[0] for bn in bns]) for rn, bns in regions.items()}
    all_ids = np.unique(np.concatenate(list(reg_ids.values())))
    pos_map = {rn: np.searchsorted(all_ids, ids) for rn, ids in reg_ids.items()}
    ref_h = motion.ref[all_ids]
    wts_h = motion.wts[all_ids]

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

    def skin(hand_dict):
        B = np.tile(np.eye(4, dtype='d'), (len(motion.bones), 1, 1))
        M_hd = hand_dict[f'hand_{side}'] @ BIND_INV[motion.bidx[f'hand_{side}']]
        for bn in (f'lowerarm_{side}', f'lowerarm_twist_01_{side}', f'lowerarm_twist_02_{side}'):
            B[motion.bidx[bn]] = M_hd @ motion.bind[motion.bidx[bn]]
        for bn, M in hand_dict.items():
            B[motion.bidx[bn]] = M
        sk = B @ BIND_INV
        mix = (wts_h @ sk[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)
        return np.einsum('nij,nj->ni', mix[:, :, :3], ref_h) + mix[:, :, 3]

    def extract_seed(clip_key, t_sec, actor_idx=0):
        d = np.load(ANIM / 'Poses' / f'{clip_key}.npz')
        fi = int(np.argmin(np.abs(d['t'] - t_sec)))
        inv_a = np.linalg.inv(d['actors'][fi, actor_idx].astype('d'))
        b = d['bones'][fi].astype('d')
        hd = {bn: inv_a @ b[motion.bidx[bn]] for bn in hb}
        floc = {}
        for bn in fingers:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            floc[bn] = hd[pn][:3, :3].T @ hd[bn][:3, :3]
        return hd[f'hand_{side}'][:3, 3].copy(), hd[f'hand_{side}'][:3, :3].copy(), floc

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

    def pack_result(hd, x):
        floc_out = {}
        for bn in fingers:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            floc_out[bn] = (hd[pn][:3, :3].T @ hd[bn][:3, :3]).tolist()
        return dict(hand_in_ref=hd[f'hand_{side}'].tolist(), finger_locals=floc_out, opt_x=x.tolist())

    return dict(side=side, hb=hb, fingers=fingers, pos_map=pos_map, fk=fk, skin=skin, extract_seed=extract_seed, unpack=unpack, pack=pack_result)

LH = make_hand_evaluator('l')
RH = make_hand_evaluator('r')

# ---------------------------------------------------------------------------
# 3. Optimize All 6 R3 Contact Grips
# ---------------------------------------------------------------------------
out_path = WORK / 'approved_r3_contacts_v9.json'
ONLY_MODSTOCK = ('--only-modstock' in sys.argv) and out_path.exists()
ONLY_POLISH = (('--polish' in sys.argv) or ONLY_MODSTOCK) and out_path.exists()
results = json.loads(out_path.read_text(encoding='utf8')) if ONLY_POLISH else {}
results.pop('model_scale', None)

# --- (1) lh_hg_brace: idle handguard grip shifted -1.8cm rearward & SDF-verified on WPN_body ---
p0, R0, fl0 = LH['extract_seed']('idle', 0.0, actor_idx=0)
p0_br = p0 + np.array([0.0, -1.8, 0.0])
def loss_lh_brace(x):
    hd = LH['unpack'](x, p0_br, R0, fl0)
    pts = LH['skin'](hd)
    sm = sdf_hg(pts, fast=True)
    sr = sdf_rec(pts, fast=True)
    pen = np.maximum(0.0, 0.03 - sm)
    pen_r = np.maximum(0.0, 0.08 - sr)
    L = 2000.0 * float(np.sum(pen**2)) + 16000.0 * float(np.max(pen)**2)
    L += 1000.0 * float(np.sum(pen_r**2)) + 8000.0 * float(np.max(pen_r)**2)
    for rn, w in [('palm', 450), ('thumb_02', 300), ('thumb_03', 420),
                  ('index_02', 320), ('index_03', 450), ('middle_02', 320), ('middle_03', 450),
                  ('ring_02', 300), ('ring_03', 420), ('pinky_02', 260), ('pinky_03', 380)]:
        s = sm[LH['pos_map'][rn]]
        L += w * (max(0.0, float(s.min()) - 0.06)**2) + 0.3 * w * (max(0.0, float(np.percentile(s, 3)) - 0.22)**2)
    L += 1.5 * float(np.sum(x[:3]**2)) + 0.1 * float(np.sum(x[3:6]**2)) + 0.05 * float(np.sum(x[6:]**2))
    return L

if not ONLY_MODSTOCK:
    t0 = time.time()
    r_br = minimize(loss_lh_brace, np.zeros(23), method='Powell', options=dict(maxiter=5, ftol=1e-3, xtol=1e-2))
    hd_br = LH['unpack'](r_br.x, p0_br, R0, fl0); pts_br = LH['skin'](hd_br)
    print(f'[1] lh_hg_brace ({time.time()-t0:.1f}s): hg_min={sdf_hg(pts_br).min():+.3f}cm rec_min={sdf_rec(pts_br).min():+.3f}cm', flush=True)
    results['lh_hg_brace'] = LH['pack'](hd_br, r_br.x)

# --- (2) rh_bolt_rack: right hand hooked cleanly onto SVD_Bolt knob (in SVD_Bolt local frame!) ---
p0, R0, fl0 = RH['extract_seed']('draw_first', 0.60, actor_idx=1)
# Current draw_first t=0.60s right fist is ~4.5cm too far +X from bolt knob [2.89, 18.98, 3.90]; bring it right onto the knob!
knob_ctr = 0.5 * (bk_lo + bk_hi)
hd_tmp = RH['unpack'](np.zeros(23), p0, R0, fl0)
# Align midpoint of index_02_r & index_03_r onto rear face of bolt knob [2.95, 18.15, 3.85]
idx_mid = 0.5 * (hd_tmp['index_02_r'][:3, 3] + hd_tmp['index_03_r'][:3, 3])
p0_rb = p0 + (np.array([3.12, 18.60, 4.15]) - idx_mid)
# Check receiver clearance in BOTH rest (boltY=0) and pulled (boltY=-9.3) positions!
def loss_rh_bolt(x):
    hd = RH['unpack'](x, p0_rb, R0, fl0)
    pts = RH['skin'](hd)
    # 1. Zero clipping into receiver in BOTH rest (Y+0) and pulled (Y-9.3) positions!
    sr0 = sdf_rec(pts, fast=True)
    pts_pull = pts.copy(); pts_pull[:, 1] -= 9.3
    sr1 = sdf_rec(pts_pull, fast=True)
    pen_r = np.maximum(0.0, 0.06 - np.minimum(sr0, sr1))
    L = 1600.0 * float(np.sum(pen_r**2)) + 14000.0 * float(np.max(pen_r)**2)
    # 2. Zero clipping into flat bolt carrier plate (X <= 2.30)
    sb = sdf_bolt_body(pts, fast=True)
    pen_b = np.maximum(0.0, 0.06 - sb)
    L += 1600.0 * float(np.sum(pen_b**2)) + 14000.0 * float(np.max(pen_b)**2)
    # 3. Zero clipping through the charging handle knob itself, WITH tight hooked contact!
    sk = sdf_bolt_knob(pts, fast=True)
    pen_k = np.maximum(0.0, 0.02 - sk)
    L += 2200.0 * float(np.sum(pen_k**2)) + 18000.0 * float(np.max(pen_k)**2)
    # Tight contact on index_02, index_03 (hooking knob!) and thumb_03 / middle_02 (bracing!)
    for rn, w in [('index_02', 1600), ('index_03', 1600), ('thumb_03', 900), ('middle_02', 450)]:
        s = sk[RH['pos_map'][rn]]
        L += w * (max(0.0, float(s.min()) - 0.04)**2) + 0.35 * w * (max(0.0, float(np.percentile(s, 5)) - 0.25)**2)
    # Keep index_02 rear of knob front (pulling motion!)
    i2 = hd['index_02_r'][:3, 3]
    L += 180.0 * max(0.0, i2[1] - 19.0)**2 + 120.0 * max(0.0, 17.5 - i2[1])**2
    L += 0.8 * float(np.sum(x[:3]**2)) + 0.06 * float(np.sum(x[3:6]**2)) + 0.04 * float(np.sum(x[6:]**2))
    L += 3.0 * float(np.sum(np.maximum(0.0, np.abs(x[3:6]) - 22.0)**2))
    L += 3.0 * float(np.sum(np.maximum(0.0, np.abs(x[6:]) - 30.0)**2))
    return L

if not ONLY_MODSTOCK:
    t0 = time.time()
    r_rb = minimize(loss_rh_bolt, np.zeros(23), method='Powell', options=dict(maxiter=7, ftol=1e-3, xtol=1e-2))
    hd_rb = RH['unpack'](r_rb.x, p0_rb, R0, fl0); pts_rb = RH['skin'](hd_rb)
    pts_rb_p = pts_rb.copy(); pts_rb_p[:, 1] -= 9.3
    sk_rb = sdf_bolt_knob(pts_rb)
    print(f'[2] rh_bolt_rack ({time.time()-t0:.1f}s): knob_min={sk_rb.min():+.3f}cm idx2={sk_rb[RH["pos_map"]["index_02"]].min():+.3f} idx3={sk_rb[RH["pos_map"]["index_03"]].min():+.3f} th3={sk_rb[RH["pos_map"]["thumb_03"]].min():+.3f} rec_min={min(sdf_rec(pts_rb).min(), sdf_rec(pts_rb_p).min()):+.3f}cm carrier={sdf_bolt_body(pts_rb).min():+.3f}cm', flush=True)
    results['rh_bolt_rack'] = RH['pack'](hd_rb, r_rb.x)

# --- (3) lh_bolt_rack: left hand reaching under gun to hook SVD_Bolt knob (reload_fast_empty / xmag_fast_empty!) ---
p0, R0, fl0 = LH['extract_seed']('reload_fast_empty', 2.00, actor_idx=1)
# Shift outward +X to pull knuckles completely clear of receiver wall & bolt carrier!
p0_lb = p0 + np.array([2.2, 0.5, -0.3])
def loss_lh_bolt(x):
    hd = LH['unpack'](x, p0_lb, R0, fl0)
    pts = LH['skin'](hd)
    # Check receiver & seated mags at pulled position (boltY = -9.0) AND mid-pull (-5.0)
    pts_m9 = pts.copy(); pts_m9[:, 1] -= 9.0
    pts_m5 = pts.copy(); pts_m5[:, 1] -= 5.0
    sr = np.minimum(sdf_rec(pts_m9, fast=True), sdf_rec(pts_m5, fast=True))
    sm = np.minimum(sdf_mags(pts_m9, fast=True), sdf_mags(pts_m5, fast=True))
    sb = sdf_bolt_body(pts, fast=True)
    sk = sdf_bolt_knob(pts, fast=True)
    pen_r = np.maximum(0.0, 0.12 - sr)
    pen_m = np.maximum(0.0, 0.10 - sm)
    pen_b = np.maximum(0.0, 0.06 - sb)
    pen_k = np.maximum(0.0, 0.02 - sk)
    L = 1600.0 * float(np.sum(pen_r**2)) + 14000.0 * float(np.max(pen_r)**2)
    L += 1400.0 * float(np.sum(pen_m**2)) + 12000.0 * float(np.max(pen_m)**2)
    L += 1600.0 * float(np.sum(pen_b**2)) + 14000.0 * float(np.max(pen_b)**2)
    L += 2200.0 * float(np.sum(pen_k**2)) + 18000.0 * float(np.max(pen_k)**2)
    for rn, w in [('index_02', 900), ('index_03', 900), ('middle_02', 600), ('middle_03', 600)]:
        s = sk[LH['pos_map'][rn]]
        L += w * (max(0.0, float(s.min()) - 0.06)**2) + 0.3 * w * (max(0.0, float(np.percentile(s, 5)) - 0.45)**2)
    L += 0.8 * float(np.sum(x[:3]**2)) + 0.06 * float(np.sum(x[3:6]**2)) + 0.04 * float(np.sum(x[6:]**2))
    L += 3.0 * float(np.sum(np.maximum(0.0, np.abs(x[3:6]) - 22.0)**2))
    L += 3.0 * float(np.sum(np.maximum(0.0, np.abs(x[6:]) - 30.0)**2))
    return L

if not ONLY_POLISH:
    t0 = time.time()
    r_lb = minimize(loss_lh_bolt, np.zeros(23), method='Powell', options=dict(maxiter=7, ftol=1e-3, xtol=1e-2))
    hd_lb = LH['unpack'](r_lb.x, p0_lb, R0, fl0); pts_lb = LH['skin'](hd_lb)
    pts_lb9 = pts_lb.copy(); pts_lb9[:, 1] -= 9.0
    sk_lb = sdf_bolt_knob(pts_lb)
    print(f'[3] lh_bolt_rack ({time.time()-t0:.1f}s): knob_min={sk_lb.min():+.3f}cm idx2={sk_lb[LH["pos_map"]["index_02"]].min():+.3f} mid2={sk_lb[LH["pos_map"]["middle_02"]].min():+.3f} rec9={sdf_rec(pts_lb9).min():+.3f}cm mag9={sdf_mags(pts_lb9).min():+.3f}cm carrier={sdf_bolt_body(pts_lb).min():+.3f}cm', flush=True)
    results['lh_bolt_rack'] = LH['pack'](hd_lb, r_lb.x)

# --- (4) lh_melee_hg: left hand overhand melee wrap on vented polymer handguard ---
p0, R0, fl0 = LH['extract_seed']('melee', 0.25, actor_idx=0)
p0_lm = p0 + np.array([-0.4, 0.0, 1.0])
def loss_lh_melee(x):
    hd = LH['unpack'](x, p0_lm, R0, fl0)
    pts = LH['skin'](hd)
    sm = sdf_hg(pts, fast=True)
    pen = np.maximum(0.0, 0.03 - sm)
    L = 2000.0 * float(np.sum(pen**2)) + 16000.0 * float(np.max(pen)**2)
    for rn, w in [('palm', 450), ('thumb_02', 320), ('thumb_03', 450),
                  ('index_02', 360), ('index_03', 480), ('middle_02', 360), ('middle_03', 480),
                  ('ring_02', 320), ('ring_03', 440), ('pinky_02', 280), ('pinky_03', 400)]:
        s = sm[LH['pos_map'][rn]]
        L += w * (max(0.0, float(s.min()) - 0.07)**2) + 0.3 * w * (max(0.0, float(np.percentile(s, 3)) - 0.25)**2)
    L += 0.8 * float(np.sum(x[:3]**2)) + 0.06 * float(np.sum(x[3:6]**2)) + 0.04 * float(np.sum(x[6:]**2))
    L += 2.5 * float(np.sum(np.maximum(0.0, np.abs(x[3:6]) - 20.0)**2))
    L += 2.5 * float(np.sum(np.maximum(0.0, np.abs(x[6:]) - 28.0)**2))
    return L

if not ONLY_MODSTOCK:
    t0 = time.time()
    r_lm = minimize(loss_lh_melee, np.zeros(23), method='Powell', options=dict(maxiter=6, ftol=1e-3, xtol=1e-2))
    hd_lm = LH['unpack'](r_lm.x, p0_lm, R0, fl0); pts_lm = LH['skin'](hd_lm)
    print(f'[4] lh_melee_hg ({time.time()-t0:.1f}s): hg_min={sdf_hg(pts_lm).min():+.3f}cm palm={sdf_hg(pts_lm)[LH["pos_map"]["palm"]].min():+.3f} idx3={sdf_hg(pts_lm)[LH["pos_map"]["index_03"]].min():+.3f}', flush=True)
    results['lh_melee_hg'] = LH['pack'](hd_lm, r_lm.x)

# --- (5) rh_melee_factory: right hand over-the-top melee stock grasp on SVD_FactoryStock ---
p0, R0, fl0 = RH['extract_seed']('melee', 0.25, actor_idx=0)
p0_rf = p0 + np.array([0.3, 0.0, 0.6])
def loss_rh_fac(x):
    hd = RH['unpack'](x, p0_rf, R0, fl0)
    pts = RH['skin'](hd)
    sm = np.minimum(sdf_fac_stock(pts, fast=True), sdf_rear_body(pts, fast=True))
    sb = sdf_fac_bar(pts, fast=True)
    pen = np.maximum(0.0, 0.03 - sm)
    L = 2000.0 * float(np.sum(pen**2)) + 16000.0 * float(np.max(pen)**2)
    for rn, w in [('palm', 500), ('thumb_02', 350), ('thumb_03', 480),
                  ('index_02', 380), ('index_03', 500), ('middle_02', 380), ('middle_03', 500),
                  ('ring_02', 340), ('ring_03', 460), ('pinky_02', 300), ('pinky_03', 420)]:
        s = sb[RH['pos_map'][rn]]
        L += w * (max(0.0, float(s.min()) - 0.08)**2) + 0.3 * w * (max(0.0, float(np.percentile(s, 3)) - 0.30)**2)
    L += 0.8 * float(np.sum(x[:3]**2)) + 0.06 * float(np.sum(x[3:6]**2)) + 0.04 * float(np.sum(x[6:]**2))
    L += 2.5 * float(np.sum(np.maximum(0.0, np.abs(x[3:6]) - 20.0)**2))
    L += 2.5 * float(np.sum(np.maximum(0.0, np.abs(x[6:]) - 28.0)**2))
    return L

if not ONLY_MODSTOCK:
    t0 = time.time()
    r_rf = minimize(loss_rh_fac, np.zeros(23), method='Powell', options=dict(maxiter=6, ftol=1e-3, xtol=1e-2))
    hd_rf = RH['unpack'](r_rf.x, p0_rf, R0, fl0); pts_rf = RH['skin'](hd_rf)
    print(f'[5] rh_melee_factory ({time.time()-t0:.1f}s): fac_min={sdf_fac_stock(pts_rf).min():+.3f}cm rear_min={sdf_rear_body(pts_rf).min():+.3f}cm', flush=True)
    results['rh_melee_factory'] = RH['pack'](hd_rf, r_rf.x)

# --- (6) rh_melee_modstock: firm wrap-around right-hand melee grasp universally adapted for ALL 5 MODULAR SVD STOCKS! ---
# Keep hand squarely seated ON the modular stock neck (Y in [-19, -12], X_hand near +1.5..+3.0):
# inner palm flush against +X/+Z top-right of stock neck, 4 fingers wrapping cleanly UNDER the Z=+0.2 bottom
# up onto the -X left flank, thumb clamping cleanly over the top!
rf_d = results['rh_melee_factory']
M_rf = np.array(rf_d['hand_in_ref'], dtype='d')
# Start right on top-right of the modular stock neck (X≈+2.5, Y≈-17.0, Z≈+9.8 -> palm directly contacting stock!)
p0_rm = M_rf[:3, 3] + np.array([0.35, -0.30, 0.45], dtype='d')
R0_rm = M_rf[:3, :3].copy()
fl0_rm = {bn: np.array(m, dtype='d') for bn, m in rf_d['finger_locals'].items()}
# Slightly widen MCP (-12 deg) so 4 fingers drop cleanly under the wider 4.1cm stock neck while PIP/DIP curl inward!
x0_rm = np.zeros(23, dtype='d')
for i_mcp in (11, 14, 17, 20):
    x0_rm[i_mcp] = -14.0
for i_pip in (12, 15, 18, 21):
    x0_rm[i_pip] = -8.0

# Also give Stock_SniperSkel its real hollow window (Y in [-23, -15.5], Z in [-2.5, +3.0]) instead of fake solid box!
sdf_snip_real, _ = build_y_slice_sdf(
    col['Stock_SniperSkel_v'], -38.0, -9.5, -9.0, 7.5, n_y=56,
    hollow_z_band=(-2.5, 3.0, -23.0, -15.5),
)
mod_sdfs_v2 = dict(mod_stock_sdfs)
mod_sdfs_v2['Stock_SniperSkel'] = sdf_snip_real

def sdf_all_mod_v2(pts, fast=False):
    sds = [fn(pts, fast=fast) for fn in mod_sdfs_v2.values()]
    sds.append(sdf_rear_body(pts, fast=fast))
    return np.minimum.reduce(sds)

def loss_rh_mod(x):
    x_c = x.copy()
    x_c[3:6] = np.clip(x_c[3:6], -14.0, 14.0)
    # MCP (11,14,17,20) can open up to -22 deg to straddle wide tube; PIP/DIP stay naturally curled!
    for i_m in (11, 14, 17, 20):
        x_c[i_m] = np.clip(x_c[i_m], -22.0, 12.0)
    for i_p in (12, 15, 18, 21, 13, 16, 19, 22):
        x_c[i_p] = np.clip(x_c[i_p], -14.0, 22.0)
    x_c[6:11] = np.clip(x_c[6:11], -18.0, 18.0)

    hd = RH['unpack'](x_c, p0_rm, R0_rm, fl0_rm)
    pts = RH['skin'](hd)
    sm = sdf_all_mod_v2(pts, fast=True)
    # Strict zero penetration against ALL 5 modular stocks!
    pen = np.maximum(0.0, 0.03 - sm)
    L = 2400.0 * float(np.sum(pen**2)) + 20000.0 * float(np.max(pen)**2)
    # Strong palm seating RIGHT against stock top/right + all 4 fingers & thumb hugging stock!
    for rn, w in [('palm', 1600), ('thumb_02', 550), ('thumb_03', 750),
                  ('index_01', 420), ('index_02', 650), ('index_03', 850),
                  ('middle_01', 420), ('middle_02', 650), ('middle_03', 850),
                  ('ring_01', 360), ('ring_02', 550), ('ring_03', 720),
                  ('pinky_01', 300), ('pinky_02', 450), ('pinky_03', 600)]:
        s = sm[RH['pos_map'][rn]]
        L += w * (max(0.0, float(s.min()) - 0.05)**2) + 0.35 * w * (max(0.0, float(np.percentile(s, 3)) - 0.25)**2)
    # Anchor hand_r OVER the stock neck (NEVER drifting off to +X > 3.2!) and fingertips wrapping past X <= +0.2!
    hp = hd['hand_r'][:3, 3]
    L += 400.0 * max(0.0, hp[0] - 3.2)**2 + 150.0 * max(0.0, 0.5 - hp[0])**2
    L += 120.0 * max(0.0, hp[1] - (-15.0))**2 + 120.0 * max(0.0, (-20.0) - hp[1])**2
    for dig in ('index', 'middle', 'ring', 'pinky'):
        p3 = hd[f'{dig}_03_r'][:3, 3]
        L += 220.0 * max(0.0, p3[0] - 0.2)**2
    L += 0.4 * float(np.sum(x[:3]**2)) + 0.8 * float(np.sum(x[3:6]**2)) + 0.15 * float(np.sum((x[6:] - x0_rm[6:])**2))
    L += 50.0 * float(np.sum((x - x_c)**2))
    return L

t0 = time.time()
r_rm = minimize(loss_rh_mod, x0_rm, method='Powell', options=dict(maxiter=8, ftol=1e-3, xtol=1e-2))
x_rm = r_rm.x.copy()
x_rm[3:6] = np.clip(x_rm[3:6], -14.0, 14.0)
for i_m in (11, 14, 17, 20): x_rm[i_m] = np.clip(x_rm[i_m], -22.0, 12.0)
for i_p in (12, 15, 18, 21, 13, 16, 19, 22): x_rm[i_p] = np.clip(x_rm[i_p], -14.0, 22.0)
x_rm[6:11] = np.clip(x_rm[6:11], -18.0, 18.0)
hd_rm = RH['unpack'](x_rm, p0_rm, R0_rm, fl0_rm); pts_rm = RH['skin'](hd_rm)
print(f'[6] rh_melee_modstock ({time.time()-t0:.1f}s) hand_r={np.round(hd_rm["hand_r"][:3,3],2)} eul={np.round(x_rm[3:6],1)}:', flush=True)
for sk, fn in mod_sdfs_v2.items():
    sd = fn(pts_rm, fast=False)
    print(f'      vs {sk:16s}: min={sd.min():+.3f}cm  palm={sd[RH["pos_map"]["palm"]].min():+.3f}  idx3={sd[RH["pos_map"]["index_03"]].min():+.3f}  th3={sd[RH["pos_map"]["thumb_03"]].min():+.3f}', flush=True)
print(f'      vs rear_body       : min={sdf_rear_body(pts_rm, fast=False).min():+.3f}cm', flush=True)
results['rh_melee_modstock'] = RH['pack'](hd_rm, x_rm)

out_path.write_text(json.dumps(dict(model_scale=mscale, **results), indent=2), encoding='utf8')
print(f'SAVED {out_path}', flush=True)
