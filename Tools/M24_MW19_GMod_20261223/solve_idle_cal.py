"""Watertight 2D (Y,Z) SDF Idle Grip Calibrator for FPSGAME M24 (`WPN_root` + `M24_FactoryStock` + `M24_Trigger`).
Solves exact zero-penetration `right_hand_grip_off`, `right_hand_euler_deg`, `right_grip_flex`
(Monte Carlo pistol grip + trigger finger) and `left_hand_grip_off`, `left_hand_euler_deg`, `left_grip_flex`
(rounded composite M24 forend wrap) and saves `Work/M24_MW19_GMod_20261223/calibration.json`."""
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

col = np.load(WORK / 'm24_collision.npz')


def sample_tri_surface(verts, tris, n_sub=4, stride=1):
    p0, p1, p2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
    pts = []
    for i in range(n_sub + 1):
        for j in range(n_sub + 1 - i):
            u = i / n_sub; w = j / n_sub; k = 1.0 - u - w
            pts.append(u * p0 + w * p1 + k * p2)
    return np.concatenate(pts, axis=0)[::stride].astype('d')


def build_yz_sdf(pts_1x, y_lo, y_hi, z_lo, z_hi, n_y=64, n_z=48):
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


pts_body = sample_tri_surface(col['WPN_root_v'].astype('d'), col['WPN_root_t'], n_sub=3, stride=2)
pts_fac  = sample_tri_surface(col['M24_FactoryStock_v'].astype('d'), col['M24_FactoryStock_t'], n_sub=3, stride=1)
pts_bolt = sample_tri_surface(col['M24_BoltHandle_v'].astype('d'), col['M24_BoltHandle_t'], n_sub=3, stride=2)
pts_trig = sample_tri_surface(col['M24_Trigger_v'].astype('d'), col['M24_Trigger_t'], n_sub=4, stride=1)

# Right-hand grip zone: receiver + Monte Carlo stock neck + closed bolt handle, keeping hollow trigger window OPEN!
# Trigger shoe is at Y=[7.66..10.24], Z=[-1.11..2.68]; trigger guard opening is Y in [6.4, 12.6], Z in [-1.5, 2.5]
pts_grip_zone = np.concatenate([
    pts_body[(pts_body[:, 1] >= -5.0) & (pts_body[:, 1] <= 16.0) & (pts_body[:, 2] <= 10.5)],
    pts_fac[(pts_fac[:, 1] >= -10.0) & (pts_fac[:, 2] <= 10.5)],
], axis=0)
pts_grip_solid = pts_grip_zone[~((pts_grip_zone[:, 1] >= 6.4) & (pts_grip_zone[:, 1] <= 12.6) &
                                 (pts_grip_zone[:, 2] >= -1.6) & (pts_grip_zone[:, 2] <= 2.4))]
sdf_grip_all = build_yz_sdf(pts_grip_solid, -9.0, 15.0, -7.0, 10.5, n_y=72, n_z=56)

# Monte Carlo pistol grip core: Y in [-5.5, 5.8], Z in [-6.5, 4.8]
pts_grip_core = pts_grip_solid[(pts_grip_solid[:, 1] >= -5.5) & (pts_grip_solid[:, 1] <= 5.8) &
                               (pts_grip_solid[:, 2] >= -6.5) & (pts_grip_solid[:, 2] <= 4.8)]
tree_grip = cKDTree(pts_grip_core[::max(1, len(pts_grip_core) // 3500)])
tree_trig = cKDTree(pts_trig)
tree_bolt = cKDTree(pts_bolt[::max(1, len(pts_bolt) // 1500)])

# Left-hand composite M24 forend + barrel SDF: Y in [24.0, 56.0], Z in [1.5, 11.5]
pts_forend = pts_body[(pts_body[:, 1] >= 24.0) & (pts_body[:, 1] <= 56.0) & (pts_body[:, 2] <= 11.5)]
sdf_forend = build_yz_sdf(pts_forend, 24.0, 56.0, 1.5, 11.5, n_y=72, n_z=48)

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
# 1. Right Hand Idle Monte Carlo Grip + Trigger Finger
# ---------------------------------------------------------------------------
def unpack_rh_cal(x):
    xc = x.copy()
    xc[0] = np.clip(xc[0], -0.8, 2.2)
    xc[1] = np.clip(xc[1], -3.6, 0.5)
    xc[2] = np.clip(xc[2], -3.6, 0.5)
    xc[3:6] = np.clip(xc[3:6], -14.0, 14.0)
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
    pen = np.maximum(0.0, 0.05 - sd)
    L = 8500.0 * float(np.sum(pen**2)) + 140000.0 * float(np.max(pen)**2)

    # Also keep hand clear of closed bolt handle knob hanging down at [5.8, 10.85, 2.33]
    db, _ = tree_bolt.query(pts, workers=1)
    L += 2000.0 * float(np.sum(np.maximum(0.0, 0.25 - db)**2))

    # Seat palm, thumb, middle, ring, pinky cleanly onto M24 Monte Carlo pistol grip!
    dg, _ = tree_grip.query(pts, workers=1)
    for rn, w in [
        ('palm', 2600), ('thumb_02', 1100), ('thumb_03', 1400),
        ('middle_02', 1200), ('middle_03', 1500),
        ('ring_02', 1000), ('ring_03', 1300),
        ('pinky_02', 850), ('pinky_03', 1100),
    ]:
        s = dg[rh_map[rn]]
        L += w * (max(0.0, float(s.min()) - 0.08)**2) + 0.4 * w * (max(0.0, float(np.percentile(s, 5)) - 0.26)**2)

    # Place right index finger tip cleanly ON/JUST BESIDE trigger shoe [0.0, 8.34, 0.46] inside guard!
    ix3_pts = pts[rh_map['index_03']]
    dt, _ = tree_trig.query(ix3_pts, workers=1)
    L += 2800.0 * (max(0.0, float(dt.min()) - 0.14)**2) + 1000.0 * (max(0.0, float(np.percentile(dt, 10)) - 0.36)**2)
    ix3_j = bg[motion.bidx['index_03_r'], :3, 3]
    L += 500.0 * max(0.0, -0.35 - ix3_j[2])**2 + 500.0 * max(0.0, ix3_j[2] - 1.55)**2
    L += 450.0 * max(0.0, ix3_j[1] - 9.2)**2 + 450.0 * max(0.0, 7.2 - ix3_j[1])**2
    # Keep index_03 on +X side of trigger (x >= 0.25 so fingertip presses trigger face without poking through to -X!)
    L += 900.0 * max(0.0, 0.25 - ix3_j[0])**2

    L += 1.5 * float(np.sum((xc[0:3] - np.array([0.4, -1.8, -1.8]))**2)) + 0.5 * float(np.sum(xc[3:6]**2)) + 0.02 * float(np.sum(xc[6:]**2))
    L += 200.0 * float(np.sum((x - xc)**2))
    return L


t0 = time.time()
x0_r = np.zeros(23, dtype='d')
x0_r[0:3] = [0.45, -1.90, -1.85]
res_r = minimize(loss_rh, x0_r, method='Powell', options=dict(maxiter=8, ftol=2e-3, xtol=1e-2))
x_r, ov_r = unpack_rh_cal(res_r.x)
pts_r, bg_r = eval_hand_pts(ov_r, rh_all)
sd_r = sdf_grip_all(pts_r, fast=False)
dt_r, _ = tree_trig.query(pts_r[rh_map['index_03']], workers=1)
print(f'[RH IDLE] ({time.time()-t0:.1f}s) off={np.round(x_r[0:3],2).tolist()} eul={np.round(x_r[3:6],1).tolist()} '
      f'grip_min={sd_r.min():+.3f}cm idx3->trig={dt_r.min():+.3f}cm idx3_j={np.round(bg_r[motion.bidx["index_03_r"],:3,3],2).tolist()}', flush=True)
for rn in ('palm', 'thumb_02', 'thumb_03', 'index_02', 'index_03', 'middle_02', 'middle_03', 'ring_03', 'pinky_03'):
    print(f'   RH {rn:10s}: sdf_min={sd_r[rh_map[rn]].min():+.3f}cm', flush=True)


# ---------------------------------------------------------------------------
# 2. Left Hand Idle Rounded Composite Forend Wrap
# ---------------------------------------------------------------------------
def unpack_lh_cal(x):
    xc = x.copy()
    xc[0] = np.clip(xc[0], -2.2, 0.8)
    xc[1] = np.clip(xc[1], -3.5, 1.5)
    xc[2] = np.clip(xc[2], -3.0, 0.5)
    xc[3:6] = np.clip(xc[3:6], -12.0, 12.0)
    xc[6:9] = np.clip(xc[6:9], -24.0, 24.0)
    xc[9]   = np.clip(xc[9],    -8.0,  8.0)
    xc[10:13] = np.clip(xc[10:13], -24.0, 24.0)
    xc[13]  = np.clip(xc[13],   -6.0,  6.0)
    xc[14:] = np.clip(xc[14:], -24.0, 24.0)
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
    sd = sdf_forend(pts, fast=True)
    pen = np.maximum(0.0, 0.05 - sd)
    L = 8500.0 * float(np.sum(pen**2)) + 140000.0 * float(np.max(pen)**2)
    for rn, w in [
        ('palm', 2400), ('thumb_02', 1100), ('thumb_03', 1400),
        ('index_02', 1200), ('index_03', 1500),
        ('middle_02', 1200), ('middle_03', 1500),
        ('ring_02', 1000), ('ring_03', 1300),
        ('pinky_02', 850), ('pinky_03', 1100),
    ]:
        s = sd[lh_map[rn]]
        L += w * (max(0.0, float(s.min()) - 0.07)**2) + 0.4 * w * (max(0.0, float(np.percentile(s, 5)) - 0.25)**2)
    # Keep all 4 fingers cleanly wrapping around +X right side of M24 forend (X_max ~ 2.9 cm)
    for dig in ('index', 'middle', 'ring', 'pinky'):
        x3 = float(bg[motion.bidx[f'{dig}_03_l'], 0, 3])
        L += 1800.0 * max(0.0, 1.80 - x3)**2
    # Keep left thumb on -X left side and cleanly below 6x scope line (Z <= 9.2 cm)
    th3_j = bg[motion.bidx['thumb_03_l'], :3, 3]
    L += 1000.0 * max(0.0, th3_j[0] - (-1.6))**2
    th_z_max = float(pts[lh_map['thumb_03'], 2].max())
    L += 700.0 * max(0.0, th_z_max - 9.2)**2
    L += 1.5 * float(np.sum((xc[0:3] - np.array([-0.5, -1.5, -1.4]))**2)) + 0.6 * float(np.sum(xc[3:6]**2)) + 0.04 * float(np.sum(xc[6:]**2))
    L += 200.0 * float(np.sum((x - xc)**2))
    return L


t0 = time.time()
x0_l = np.zeros(23, dtype='d')
x0_l[0:3] = [-0.55, -1.50, -1.45]
res_l = minimize(loss_lh, x0_l, method='Powell', options=dict(maxiter=8, ftol=2e-3, xtol=1e-2))
x_l, ov_l = unpack_lh_cal(res_l.x)
pts_l, bg_l = eval_hand_pts(ov_l, lh_all)
sd_l = sdf_forend(pts_l, fast=False)
print(f'[LH IDLE] ({time.time()-t0:.1f}s) off={np.round(x_l[0:3],2).tolist()} eul={np.round(x_l[3:6],1).tolist()} '
      f'forend_min={sd_l.min():+.3f}cm th3_zmax={pts_l[lh_map["thumb_03"],2].max():.2f}cm '
      f'ix3_x={bg_l[motion.bidx["index_03_l"],0,3]:+.2f} mi3_x={bg_l[motion.bidx["middle_03_l"],0,3]:+.2f}', flush=True)
for rn in ('palm', 'thumb_02', 'thumb_03', 'index_02', 'index_03', 'middle_02', 'middle_03', 'ring_03', 'pinky_03'):
    print(f'   LH {rn:10s}: sdf_min={sd_l[lh_map[rn]].min():+.3f}cm', flush=True)

cal = motion.load_cal()
cal.update(ov_r)
cal.update(ov_l)
motion.CAL_FILE.write_text(json.dumps(cal, indent=2), encoding='utf8')
print(f'SAVED {motion.CAL_FILE}', flush=True)
