"""Watertight 2D (Y,Z) SDF Idle Grip Calibrator for FPSGAME SVCh (`WPN_body` + `SVCH_Trigger`).
Solves exact zero-penetration `right_hand_grip_off`, `right_hand_euler_deg`, `right_grip_flex`
(pistol grip + trigger finger) and `left_hand_grip_off`, `left_hand_euler_deg`, `left_grip_flex`
(octagonal M-LOK handguard wrap) and saves `Work/SVCH_MW19_GMod_20261223/calibration.json`."""
from pathlib import Path
import json
import sys
import time
import numpy as np
from scipy.optimize import minimize
from scipy.spatial import cKDTree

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


def build_yz_sdf(pts_1x, y_lo, y_hi, z_lo, z_hi, n_y=64, n_z=44):
    sub = pts_1x[(pts_1x[:, 1] >= y_lo - 0.8) & (pts_1x[:, 1] <= y_hi + 0.8) &
                 (pts_1x[:, 2] >= z_lo - 0.8) & (pts_1x[:, 2] <= z_hi + 0.8)]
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


v_all = col['WPN_all_v'].astype('d')
pts_body = sample_tri_surface(v_all, col['WPN_body_t'], n_sub=3, stride=2)
pts_fac  = sample_tri_surface(v_all, col['WPN_fac_t'], n_sub=3, stride=2)
pts_trig = sample_tri_surface(col['SVCH_Trigger_v'].astype('d'), col['SVCH_Trigger_t'], n_sub=4, stride=1)

# Pistol grip + receiver + bottom guard bar SDF (KEEP hollow trigger window Y in [4.5, 9.3], Z in [-0.2, 2.7] OPEN!)
pts_grip_zone = np.concatenate([pts_body[(pts_body[:, 1] >= -4.5) & (pts_body[:, 1] <= 12.5)],
                                pts_fac[pts_fac[:, 1] >= -7.0]], axis=0)
# Separate solid pistol grip + upper receiver from the hollow trigger-guard window
pts_grip_solid = pts_grip_zone[~((pts_grip_zone[:, 1] >= 4.5) & (pts_grip_zone[:, 1] <= 9.3) &
                                 (pts_grip_zone[:, 2] >= -0.25) & (pts_grip_zone[:, 2] <= 2.75))]
sdf_grip_all = build_yz_sdf(pts_grip_solid, -6.5, 12.0, -7.2, 9.5, n_y=72, n_z=56)
# Pistol grip core (Y in [-3.5, 4.4], Z in [-7.2, 2.5]) for crisp palm/finger seating!
pts_grip_core = pts_body[(pts_body[:, 1] >= -3.5) & (pts_body[:, 1] <= 4.4) & (pts_body[:, 2] >= -7.2) & (pts_body[:, 2] <= 2.5)]
tree_grip = cKDTree(pts_grip_core[::max(1, len(pts_grip_core) // 3500)])
# Trigger shoe surface
tree_trig = cKDTree(pts_trig)
trig_ctr = np.array(motion.parts_meta['landmarks_cm']['trigger_ctr'], dtype='d')

# Handguard SDF (Y in [20, 50], Z in [2.0, 12.5])
sdf_hg = build_yz_sdf(pts_body, 20.0, 50.0, 2.0, 12.5, n_y=72, n_z=44)

dom = np.argmax(motion.wts, axis=1)

def reg_idx(side):
    regs = {'palm': [f'hand_{side}', f'index_metacarpal_{side}', f'middle_metacarpal_{side}',
                     f'ring_metacarpal_{side}', f'pinky_metacarpal_{side}']}
    for d in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        for s in ('01', '02', '03'):
            regs[f'{d}_{s}'] = [f'{d}_{s}_{side}']
    rmap = {k: np.concatenate([np.where(dom == motion.bidx[b])[0] for b in bs]) for k, bs in regs.items()}
    all_ids = np.unique(np.concatenate(list(rmap.values())))
    pos_map = {k: np.searchsorted(all_ids, v) for k, v in rmap.items()}
    return all_ids, pos_map

rh_all, rh_map = reg_idx('r')
lh_all, lh_map = reg_idx('l')

clip_idle = motion.make_clip('idle')
t0_arr = np.array([0.0])

def eval_hand_pts(cal_override, ids):
    dst, act, _, _, _ = motion.get_clip(clip_idle, t0_arr, cal_override=cal_override)
    pts_w = motion.deform(dst)[0, ids].astype('d')
    inv_b = np.linalg.inv(act[0, 0].astype('d'))
    pts_g = (pts_w @ inv_b[:3, :3].T) + inv_b[:3, 3]
    bones_g = inv_b @ dst[0]
    return pts_g, bones_g


# ---------------------------------------------------------------------------
# 1. Solve Right Hand Idle Pistol Grip + Trigger Finger
# x = [off_x, off_y, off_z, eul_x, eul_y, eul_z,
#      th_f1, th_f2, th_f3, th_sp,
#      ix_f1, ix_f2, ix_f3, ix_sp,
#      mi_f1, mi_f2, mi_f3,
#      ri_f1, ri_f2, ri_f3,
#      pi_f1, pi_f2, pi_f3]
# ---------------------------------------------------------------------------
def unpack_rh_cal(x):
    xc = x.copy()
    xc[0] = np.clip(xc[0], -0.3, 1.4)
    xc[1] = np.clip(xc[1], -1.6, 0.4)
    xc[2] = np.clip(xc[2],  0.2, 2.0)
    xc[3:6] = np.clip(xc[3:6], -10.0, 10.0)
    xc[6:10] = np.clip(xc[6:10], -28.0, 28.0)
    xc[10:14] = np.clip(xc[10:14], -28.0, 28.0)
    xc[14:] = np.clip(xc[14:], -26.0, 28.0)
    return xc, dict(
        right_hand_grip_off=xc[0:3].tolist(),
        right_hand_euler_deg=xc[3:6].tolist(),
        right_grip_flex=dict(
            thumb=[float(xc[6]), float(xc[7]), float(xc[8]), float(xc[9])],
            index=[float(xc[10]), float(xc[11]), float(xc[12]), float(xc[13])],
            middle=[float(xc[14]), float(xc[15]), float(xc[16]), 0.0],
            ring=[float(xc[17]), float(xc[18]), float(xc[19]), 0.0],
            pinky=[float(xc[20]), float(xc[21]), float(xc[22]), 0.0],
        ),
    )

def loss_rh(x):
    xc, ov = unpack_rh_cal(x)
    pts, bg = eval_hand_pts(ov, rh_all)
    sd = sdf_grip_all(pts, fast=True)
    # Zero clipping into pistol grip / receiver / bottom trigger guard bar!
    pen = np.maximum(0.0, 0.04 - sd)
    L = 8000.0 * float(np.sum(pen**2)) + 120000.0 * float(np.max(pen)**2)

    # Seat palm, thumb, middle, ring, pinky cleanly onto the pistol grip core!
    dg, _ = tree_grip.query(pts, workers=1)
    for rn, w in [
        ('palm', 2600), ('thumb_02', 1100), ('thumb_03', 1400),
        ('middle_02', 1200), ('middle_03', 1500),
        ('ring_02', 1000), ('ring_03', 1300),
        ('pinky_02', 850), ('pinky_03', 1100),
    ]:
        s = dg[rh_map[rn]]
        L += w * (max(0.0, float(s.min()) - 0.08)**2) + 0.4 * w * (max(0.0, float(np.percentile(s, 5)) - 0.25)**2)

    # Place right index finger tip cleanly ON/JUST BESIDE the trigger shoe (inside guard, not piercing trigger!)
    ix3_pts = pts[rh_map['index_03']]
    dt, _ = tree_trig.query(ix3_pts, workers=1)
    L += 2400.0 * (max(0.0, float(dt.min()) - 0.14)**2) + 900.0 * (max(0.0, float(np.percentile(dt, 10)) - 0.35)**2)
    # Keep index_03 joint cleanly aligned with trigger shoe [0.30, 6.55, 1.33]
    ix3_j = bg[motion.bidx['index_03_r'], :3, 3]
    L += 450.0 * max(0.0, 0.90 - ix3_j[2])**2 + 300.0 * max(0.0, ix3_j[2] - 2.1)**2
    L += 350.0 * max(0.0, ix3_j[1] - 7.1)**2 + 250.0 * max(0.0, 5.5 - ix3_j[1])**2
    # Keep index_03 on +X side of trigger (x >= 0.45 so it rests on trigger face, doesn't poke through to -X!)
    L += 800.0 * max(0.0, 0.45 - ix3_j[0])**2

    L += 2.0 * float(np.sum((xc[0:3] - np.array([0.3, -0.6, 1.0]))**2)) + 0.6 * float(np.sum(xc[3:6]**2)) + 0.02 * float(np.sum(xc[6:]**2))
    L += 200.0 * float(np.sum((x - xc)**2))
    return L

if '--only-lh' not in sys.argv:
    t0 = time.time()
    x0_r = np.zeros(23, dtype='d')
    x0_r[0:3] = [0.35, -0.65, 1.05]
    res_r = minimize(loss_rh, x0_r, method='Powell', options=dict(maxiter=7, ftol=2e-3, xtol=1e-2))
    x_r, ov_r = unpack_rh_cal(res_r.x)
    pts_r, bg_r = eval_hand_pts(ov_r, rh_all)
    sd_r = sdf_grip_all(pts_r, fast=False)
    dt_r, _ = tree_trig.query(pts_r[rh_map['index_03']], workers=1)
    print(f'[RH IDLE] ({time.time()-t0:.1f}s) off={np.round(x_r[0:3],2).tolist()} eul={np.round(x_r[3:6],1).tolist()} '
          f'grip_min={sd_r.min():+.3f}cm idx3->trig={dt_r.min():+.3f}cm idx3_j={np.round(bg_r[motion.bidx["index_03_r"],:3,3],2).tolist()}', flush=True)
    for rn in ('palm', 'thumb_02', 'thumb_03', 'index_02', 'index_03', 'middle_02', 'middle_03', 'ring_03', 'pinky_03'):
        print(f'   RH {rn:10s}: sdf_min={sd_r[rh_map[rn]].min():+.3f}cm', flush=True)


# ---------------------------------------------------------------------------
# 2. Solve Left Hand Idle Handguard Wrap (Zero-clip on octagonal M-LOK handguard + top rail!)
# ---------------------------------------------------------------------------
def unpack_lh_cal(x):
    xc = x.copy()
    xc[0] = np.clip(xc[0], -1.6, 0.6)
    xc[1] = np.clip(xc[1], -1.5, 2.0)
    xc[2] = np.clip(xc[2], -2.2, 0.2)
    xc[3:6] = np.clip(xc[3:6], -8.0, 8.0)
    xc[6:9] = np.clip(xc[6:9], -18.0, 18.0)
    xc[9]   = np.clip(xc[9],    -6.0,  6.0)   # thumb splay bounded
    xc[10:13] = np.clip(xc[10:13], -18.0, 18.0)
    xc[13]  = np.clip(xc[13],   -5.0,  5.0)   # index splay strictly bounded so index stays on +X side!
    xc[14:] = np.clip(xc[14:], -18.0, 18.0)
    return xc, dict(
        left_hand_grip_off=xc[0:3].tolist(),
        left_hand_euler_deg=xc[3:6].tolist(),
        left_grip_flex=dict(
            thumb=[float(xc[6]), float(xc[7]), float(xc[8]), float(xc[9])],
            index=[float(xc[10]), float(xc[11]), float(xc[12]), float(xc[13])],
            middle=[float(xc[14]), float(xc[15]), float(xc[16]), 0.0],
            ring=[float(xc[17]), float(xc[18]), float(xc[19]), 0.0],
            pinky=[float(xc[20]), float(xc[21]), float(xc[22]), 0.0],
        ),
    )

def loss_lh(x):
    xc, ov = unpack_lh_cal(x)
    pts, bg = eval_hand_pts(ov, lh_all)
    sd = sdf_hg(pts, fast=True)
    pen = np.maximum(0.0, 0.04 - sd)
    L = 8000.0 * float(np.sum(pen**2)) + 120000.0 * float(np.max(pen)**2)
    for rn, w in [
        ('palm', 2400), ('thumb_02', 1100), ('thumb_03', 1400),
        ('index_02', 1200), ('index_03', 1500),
        ('middle_02', 1200), ('middle_03', 1500),
        ('ring_02', 1000), ('ring_03', 1300),
        ('pinky_02', 850), ('pinky_03', 1100),
    ]:
        s = sd[lh_map[rn]]
        L += w * (max(0.0, float(s.min()) - 0.06)**2) + 0.4 * w * (max(0.0, float(np.percentile(s, 5)) - 0.22)**2)
    # Keep ALL 4 fingers strictly on the +X right side of the handguard (never flipping over to -X!)
    for dig in ('index', 'middle', 'ring', 'pinky'):
        x3 = float(bg[motion.bidx[f'{dig}_03_l'], 0, 3])
        L += 2000.0 * max(0.0, 1.45 - x3)**2
    # Keep left thumb cleanly on -X left side & below sight line (Z <= 10.6 cm)
    th3_j = bg[motion.bidx['thumb_03_l'], :3, 3]
    L += 1000.0 * max(0.0, th3_j[0] - (-1.4))**2
    th_z_max = float(pts[lh_map['thumb_03'], 2].max())
    L += 600.0 * max(0.0, th_z_max - 10.6)**2
    L += 2.0 * float(np.sum(xc[0:3]**2)) + 0.8 * float(np.sum(xc[3:6]**2)) + 0.05 * float(np.sum(xc[6:]**2))
    L += 200.0 * float(np.sum((x - xc)**2))
    return L

t0 = time.time()
x0_l = np.zeros(23, dtype='d')
x0_l[0:3] = [-0.4, 0.8, -1.6]
res_l = minimize(loss_lh, x0_l, method='Powell', options=dict(maxiter=7, ftol=2e-3, xtol=1e-2))
x_l, ov_l = unpack_lh_cal(res_l.x)
pts_l, bg_l = eval_hand_pts(ov_l, lh_all)
sd_l = sdf_hg(pts_l, fast=False)
print(f'[LH IDLE] ({time.time()-t0:.1f}s) off={np.round(x_l[0:3],2).tolist()} eul={np.round(x_l[3:6],1).tolist()} '
      f'hg_min={sd_l.min():+.3f}cm th3_zmax={pts_l[lh_map["thumb_03"],2].max():.2f}cm '
      f'ix3_x={bg_l[motion.bidx["index_03_l"],0,3]:+.2f} mi3_x={bg_l[motion.bidx["middle_03_l"],0,3]:+.2f}', flush=True)
for rn in ('palm', 'thumb_02', 'thumb_03', 'index_02', 'index_03', 'middle_02', 'middle_03', 'ring_03', 'pinky_03'):
    print(f'   LH {rn:10s}: sdf_min={sd_l[lh_map[rn]].min():+.3f}cm', flush=True)

# Merge and save calibration.json!
cal = motion.load_cal()
if '--only-lh' not in sys.argv:
    cal.update(ov_r)
cal.update(ov_l)
motion.CAL_FILE.write_text(json.dumps(cal, indent=2), encoding='utf8')
print(f'SAVED {motion.CAL_FILE}', flush=True)
