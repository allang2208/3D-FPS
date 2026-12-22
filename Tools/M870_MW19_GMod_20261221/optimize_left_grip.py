"""Watertight Outer-Envelope 3D Signed-Distance (SDF) Optimizer for M870 Tactical Left Hand on M870_Pump.
Builds an exact watertight outer cross-section SDF of M870_Pump (immune to hollow inner tube faces!)
plus the exact outer barrel cylinder of WPN_root above it, then jointly optimizes wrist translation,
rigid gun-local wrist Euler alignment, and 5-digit curl/splay/opposition so palm, thumb, and all four
fingers wrap FLUSH around the ribbed pump forend (zero air gap, zero penetration)."""
from pathlib import Path
import json, sys, time
import numpy as np
from scipy.optimize import minimize

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
sys.path.insert(0, str(TOOL))
import motion

tris_npz = np.load(WORK / 'm870_collision_tris.npz')
cal_base = motion.load_cal()
mscale = float(cal_base['model_scale'])

# ---------------------------------------------------------------------------
# 1. Exact Watertight Outer-Envelope SDF for M870_Pump & WPN_root Barrel
# ---------------------------------------------------------------------------
pv = tris_npz['M870_Pump_v'].astype('d') * mscale
bv = tris_npz['WPN_root_v'].astype('d') * mscale

# Ribbed pump grip zone Y in [14.5, 28.6] cm (scaled): sample outer polar radius R(y_bin, theta_bin)
PUMP_Y_MIN = float(pv[pv[:, 1] >= 14.0, 1].min())
PUMP_Y_MAX = float(pv[:, 1].max())
PUMP_Z_CTR = -0.20  # geometric center of pump forend cross section
N_Y = 24
N_TH = 72
Y_EDGES = np.linspace(PUMP_Y_MIN, PUMP_Y_MAX, N_Y + 1)
TH_EDGES = np.linspace(-np.pi, np.pi, N_TH + 1)

# Dense surface points sampled on M870_Pump triangles (vertices + edge midpoints + centroids) for dense polar envelope
pt = tris_npz['M870_Pump_t']
p_v0, p_v1, p_v2 = pv[pt[:, 0]], pv[pt[:, 1]], pv[pt[:, 2]]
p_dense = np.concatenate([
    pv,
    0.5 * (p_v0 + p_v1), 0.5 * (p_v1 + p_v2), 0.5 * (p_v2 + p_v0),
    (p_v0 + p_v1 + p_v2) / 3.0,
], axis=0)
p_grip = p_dense[(p_dense[:, 1] >= PUMP_Y_MIN - 0.1) & (p_dense[:, 1] <= PUMP_Y_MAX + 0.1)]

R_GRID = np.full((N_Y, N_TH), 1.80, dtype='d')
yi_all = np.clip(np.digitize(p_grip[:, 1], Y_EDGES) - 1, 0, N_Y - 1)
th_all = np.arctan2(p_grip[:, 2] - PUMP_Z_CTR, p_grip[:, 0])
ti_all = np.clip(np.digitize(th_all, TH_EDGES) - 1, 0, N_TH - 1)
rad_all = np.hypot(p_grip[:, 0], p_grip[:, 2] - PUMP_Z_CTR)
for iy in range(N_Y):
    my = yi_all == iy
    for it in range(N_TH):
        m = my & (ti_all == it)
        if np.any(m):
            R_GRID[iy, it] = float(rad_all[m].max())
# Smoothly fill any sparse angular bin using cyclic neighbors
for _ in range(3):
    R_GRID = np.maximum(R_GRID, 0.5 * (np.roll(R_GRID, 1, axis=1) + np.roll(R_GRID, -1, axis=1)) - 0.05)

# Measure exact WPN_root barrel cylinder above pump (Y in [12, 34])
b_bar = bv[(bv[:, 1] >= 12.0) & (bv[:, 1] <= 34.0) & (bv[:, 2] >= 1.2)]
BAR_Z_CTR = float(0.5 * (b_bar[:, 2].min() + b_bar[:, 2].max()))
BAR_RAD = float(np.hypot(b_bar[:, 0], b_bar[:, 2] - BAR_Z_CTR).max())
print(f'PUMP ENVELOPE: Y=[{PUMP_Y_MIN:.2f},{PUMP_Y_MAX:.2f}] R_outer=[{R_GRID.min():.2f},{R_GRID.max():.2f}] | BARREL Z_ctr={BAR_Z_CTR:.2f} R={BAR_RAD:.2f}')


def sdf_pump_outer(pts):
    """Watertight outer SDF (cm) to M870_Pump ribbed forend (+ outside, - inside)."""
    x = pts[:, 0]; y = pts[:, 1]; z = pts[:, 2]
    iy = np.clip(np.digitize(y, Y_EDGES) - 1, 0, N_Y - 1)
    th = np.arctan2(z - PUMP_Z_CTR, x)
    it = np.clip(np.digitize(th, TH_EDGES) - 1, 0, N_TH - 1)
    r = np.hypot(x, z - PUMP_Z_CTR)
    r_surf = R_GRID[iy, it]
    sd_rad = r - r_surf
    # Account for longitudinal ends of pump forend
    dy = np.maximum(0.0, np.maximum(PUMP_Y_MIN - y, y - PUMP_Y_MAX))
    return np.where((sd_rad > 0.0) & (dy > 0.0), np.hypot(sd_rad, dy), np.where(dy > 0.0, dy, sd_rad))


def sdf_barrel_outer(pts):
    """Watertight outer SDF (cm) to WPN_root barrel directly above pump."""
    x = pts[:, 0]; z = pts[:, 2]
    return np.hypot(x, z - BAR_Z_CTR) - BAR_RAD


# ---------------------------------------------------------------------------
# 2. V9 Left-Hand Skin Vertex Regions
# ---------------------------------------------------------------------------
dom = np.argmax(motion.wts, axis=1)
REGIONS = {
    'palm':      ['hand_l', 'index_metacarpal_l', 'middle_metacarpal_l', 'ring_metacarpal_l', 'pinky_metacarpal_l'],
    'thumb_02':  ['thumb_02_l'],
    'thumb_03':  ['thumb_03_l'],
    'index_01':  ['index_01_l'],
    'index_02':  ['index_02_l'],
    'index_03':  ['index_03_l'],
    'middle_01': ['middle_01_l'],
    'middle_02': ['middle_02_l'],
    'middle_03': ['middle_03_l'],
    'ring_01':   ['ring_01_l'],
    'ring_02':   ['ring_02_l'],
    'ring_03':   ['ring_03_l'],
    'pinky_01':  ['pinky_01_l'],
    'pinky_02':  ['pinky_02_l'],
    'pinky_03':  ['pinky_03_l'],
}

reg_full = {rn: np.concatenate([np.where(dom == motion.bidx[bn])[0] for bn in bns]) for rn, bns in REGIONS.items()}
ALL_LH_IDS = np.unique(np.concatenate(list(reg_full.values())))
LH_POS = {rn: np.searchsorted(ALL_LH_IDS, ids) for rn, ids in reg_full.items()}
REF_LH = motion.ref[ALL_LH_IDS]
WTS_LH = motion.wts[ALL_LH_IDS]
BIND_INV = np.linalg.inv(motion.bind)

c_idle = motion.make_clip('idle')
t0 = np.array([0.0])


def unpack_cal(x):
    cal = json.loads(json.dumps(cal_base))
    cal['left_hand_grip_off'] = [float(x[0]), float(x[1]), float(x[2])]
    cal['left_hand_euler_deg'] = [float(x[3]), float(x[4]), float(x[5])]
    cal['left_grip_flex'] = {
        'thumb':  [float(x[6]),  float(x[7]),  float(x[8]),  float(x[9]),  float(x[10])],
        'index':  [float(x[11]), float(x[12]), float(x[13]), 0.0],
        'middle': [float(x[14]), float(x[15]), float(x[16]), 0.0],
        'ring':   [float(x[17]), float(x[18]), float(x[19]), 0.0],
        'pinky':  [float(x[20]), float(x[21]), float(x[22]), 0.0],
    }
    return cal


def eval_lh_full(cal):
    d, a, _, _, _ = motion.get_clip(c_idle, t0, cal_override=cal)
    skin = d[0] @ BIND_INV
    mix = (WTS_LH @ skin[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)
    pts_w = np.einsum('nij,nj->ni', mix[:, :, :3], REF_LH) + mix[:, :, 3]
    inv_g = np.linalg.inv(a[0, 0])
    pts_g = (pts_w @ inv_g[:3, :3].T) + inv_g[:3, 3]
    return pts_g, inv_g, d[0]


def loss_fn(x):
    cal = unpack_cal(x)
    pts_g, inv_g, d0 = eval_lh_full(cal)
    sd_p = sdf_pump_outer(pts_g)
    sd_b = sdf_barrel_outer(pts_g)

    loss = 0.0

    # 1. Strict anti-penetration on ALL 6,000+ left-hand skin vertices against pump & barrel!
    # Allow max 0.05 cm (0.5 mm) natural soft-tissue compression on ribbed pump; >= 0.12 cm clear of barrel above
    pen_p = np.maximum(0.0, -0.05 - sd_p)
    pen_b = np.maximum(0.0, 0.12 - sd_b)
    loss += 700.0 * float(np.sum(pen_p ** 2)) + 3000.0 * float(np.max(pen_p) ** 2)
    loss += 600.0 * float(np.sum(pen_b ** 2)) + 2500.0 * float(np.max(pen_b) ** 2)

    # 2. Flush surface contact on EVERY single region (palm + thumb + all 4 fingers x 3 phalanges!)
    weights = {
        'palm': 500.0,
        'thumb_02': 300.0, 'thumb_03': 380.0,
        'index_01': 280.0, 'index_02': 320.0, 'index_03': 420.0,
        'middle_01': 280.0, 'middle_02': 320.0, 'middle_03': 420.0,
        'ring_01': 360.0, 'ring_02': 340.0, 'ring_03': 420.0,
        'pinky_01': 400.0, 'pinky_02': 360.0, 'pinky_03': 420.0,
    }
    for rn, w in weights.items():
        s = sd_p[LH_POS[rn]]
        dmin = float(s.min())
        dp03 = float(np.percentile(s, 3))
        gap = max(0.0, dmin - 0.02)
        gap_patch = max(0.0, dp03 - 0.12)
        loss += w * (gap * gap) + (0.30 * w) * (gap_patch * gap_patch)

    # 3. Anatomical posture & 4-finger closed-cradle cohesion guards:
    # - Keep ALL 4 fingers solidly ON the ribbed forend (Y in [15.8..26.2], NEVER hanging off front collar!),
    #   wrapping upward onto the right flank (X > +1.65, Z in [0.05..+1.65])
    tips = []
    mids = []
    for dig in ('index', 'middle', 'ring', 'pinky'):
        tip = (inv_g @ d0[motion.bidx[f'{dig}_03_l']])[:3, 3]
        mid = (inv_g @ d0[motion.bidx[f'{dig}_02_l']])[:3, 3]
        tips.append(tip); mids.append(mid)
        loss += 120.0 * max(0.0, 1.70 - tip[0]) ** 2
        loss += 160.0 * max(0.0, 0.15 - tip[2]) ** 2 + 120.0 * max(0.0, tip[2] - 1.65) ** 2
        loss += 150.0 * max(0.0, 15.8 - tip[1]) ** 2 + 180.0 * max(0.0, tip[1] - 26.0) ** 2
        loss += 120.0 * max(0.0, 15.5 - mid[1]) ** 2 + 150.0 * max(0.0, mid[1] - 26.2) ** 2

    # - STRICT 4-finger closed-cradle cohesion (ZERO scissors-split between index/middle/ring/pinky!)
    #   Adjacent fingertips should stay within 1.5..2.4 cm and share nearly the same height Z (|dZ| <= 0.45 cm)!
    for k in range(3):
        dtip = float(np.linalg.norm(tips[k] - tips[k + 1]))
        dmid = float(np.linalg.norm(mids[k] - mids[k + 1]))
        dz_tip = abs(float(tips[k][2] - tips[k + 1][2]))
        dz_mid = abs(float(mids[k][2] - mids[k + 1][2]))
        loss += 260.0 * max(0.0, dtip - 2.35) ** 2 + 180.0 * max(0.0, 1.45 - dtip) ** 2
        loss += 220.0 * max(0.0, dmid - 2.25) ** 2 + 150.0 * max(0.0, 1.35 - dmid) ** 2
        loss += 280.0 * max(0.0, dz_tip - 0.40) ** 2
        loss += 200.0 * max(0.0, dz_mid - 0.45) ** 2
        # Monotonic Y ordering along forend: index forward of middle forward of ring forward of pinky!
        dy = float(tips[k][1] - tips[k + 1][1])
        loss += 200.0 * max(0.0, 1.2 - dy) ** 2 + 180.0 * max(0.0, dy - 2.4) ** 2

    # - Keep thumb_02/03 on LEFT upper shoulder of pump (X < -1.65, Z in [0.25..+1.55]) pointing forward
    th2 = (inv_g @ d0[motion.bidx['thumb_02_l']])[:3, 3]
    th3 = (inv_g @ d0[motion.bidx['thumb_03_l']])[:3, 3]
    loss += 140.0 * max(0.0, th3[0] - (-1.65)) ** 2
    loss += 140.0 * max(0.0, 0.25 - th3[2]) ** 2 + 160.0 * max(0.0, th3[2] - 1.50) ** 2
    loss += 80.0 * max(0.0, th2[1] - th3[1] + 1.0) ** 2

    # 4. Natural joint regularity (keep wrist angle ergonomic & enforce CONVEX natural curl on PIP/DIP joints!)
    eul = x[3:6]
    loss += 0.04 * float(np.sum(eul ** 2)) + 3.0 * float(np.sum(np.maximum(0.0, np.abs(eul) - 32.0) ** 2))
    flex_all = x[6:]
    loss += 0.012 * float(np.sum(flex_all ** 2)) + 2.5 * float(np.sum(np.maximum(0.0, np.abs(flex_all) - 36.0) ** 2))
    # Prevent PIP (_02) or DIP (_03) from over-straightening / going concave (keep flex_delta >= -18 deg!)
    for idx_dig in (11, 14, 17, 20):
        f1, f2, f3 = x[idx_dig], x[idx_dig + 1], x[idx_dig + 2]
        loss += 40.0 * max(0.0, -18.0 - f2) ** 2 + 40.0 * max(0.0, -14.0 - f3) ** 2
        loss += 25.0 * max(0.0, f1 - 26.0) ** 2 + 25.0 * max(0.0, -18.0 - f1) ** 2
    return float(loss)


def full_audit(cal, tag=''):
    pts_g, inv_g, d0 = eval_lh_full(cal)
    sd_p = sdf_pump_outer(pts_g)
    sd_b = sdf_barrel_outer(pts_g)
    print(f'\n=== {tag} WATERTIGHT OUTER-ENVELOPE LEFT-HAND AUDIT ===')
    worst_gap = 0.0; worst_pen = 0.0; min_bar = 99.0
    for rn in REGIONS:
        sp = sd_p[LH_POS[rn]]; sb = sd_b[LH_POS[rn]]
        pmin = float(sp.min()); pp03 = float(np.percentile(sp, 3)); bmin = float(sb.min())
        worst_gap = max(worst_gap, max(0.0, pmin))
        worst_pen = min(worst_pen, pmin)
        min_bar = min(min_bar, bmin)
        print(f'  {rn:11s}: pump_min={pmin:+6.3f}cm  patch_p03={pp03:+6.3f}cm  barrel_clr={bmin:+6.3f}cm')
    print(f'SUMMARY: worst_gap={worst_gap:+.3f}cm  deepest_pump_pen={worst_pen:+.3f}cm  min_barrel_clr={min_bar:+.3f}cm')


def main():
    t_s = time.time()
    full_audit(cal_base, tag='BEFORE (V2)')

    # Warm-start right from v4's great alignment, lifted slightly UP (+Z) and convex-curved on PIP/DIP!
    x0 = np.array([
        1.15, 0.90, -0.05,             # left_hand_grip_off (lifted UP flush against underside of forend!)
        -10.0, -4.0, -9.0,             # left_hand_euler_deg
        -18.0, -6.0, -12.0, 5.0, -12.0,# thumb
        6.0, 2.0, -8.0,                # index
        14.0, -4.0, 4.0,               # middle
        18.0, -10.0, 12.0,             # ring (convex natural curl!)
        20.0, -14.0, 10.0,             # pinky (convex natural curl!)
    ], dtype='d')

    # Quick coarse grid around lifted palm & roll/pitch to eliminate bottom palm/knuckle gap!
    best_x = x0.copy(); best_f = loss_fn(x0)
    for dx in (0.80, 1.15, 1.45):
        for dz in (-0.30, 0.0, 0.30):
            for roll in (-12, -4, 4):
                for pitch in (-16, -8, 0):
                    xt = x0.copy(); xt[0] = dx; xt[2] = dz; xt[3] = pitch; xt[4] = roll
                    ft = loss_fn(xt)
                    if ft < best_f:
                        best_f = ft; best_x = xt.copy()
    print(f'\nCoarse grid best loss={best_f:.2f} off={np.round(best_x[:3],2).tolist()} eul={np.round(best_x[3:6],1).tolist()} ({time.time()-t_s:.1f}s)', flush=True)

    # Stage 1: Wrist 6-DOF Powell
    def loss_w(xw):
        xx = best_x.copy(); xx[:6] = xw
        return loss_fn(xx)
    res1 = minimize(loss_w, best_x[:6], method='Powell', options=dict(maxiter=40, ftol=1e-3, xtol=1e-3))
    x1 = best_x.copy(); x1[:6] = res1.x
    print(f'Stage 1 (wrist 6-DOF) loss={res1.fun:.2f} off={np.round(x1[:3],3).tolist()} eul={np.round(x1[3:6],2).tolist()} ({time.time()-t_s:.1f}s)', flush=True)

    # Stage 2: Full 23-DOF Powell (wrist + all 5 digits simultaneously!)
    res2 = minimize(loss_fn, x1, method='Powell', options=dict(maxiter=60, ftol=1e-3, xtol=1e-3))
    x_opt = res2.x
    print(f'Stage 2 (full 23-DOF) loss={res2.fun:.2f} ({time.time()-t_s:.1f}s)', flush=True)

    cal_opt = unpack_cal(x_opt)
    cal_opt['left_hand_grip_off'] = [round(v, 3) for v in cal_opt['left_hand_grip_off']]
    cal_opt['left_hand_euler_deg'] = [round(v, 2) for v in cal_opt['left_hand_euler_deg']]
    for k in cal_opt['left_grip_flex']:
        cal_opt['left_grip_flex'][k] = [round(v, 2) for v in cal_opt['left_grip_flex'][k]]

    print('\nOPTIMIZED V3 LEFT CALIBRATION:')
    print(json.dumps({
        'left_hand_grip_off': cal_opt['left_hand_grip_off'],
        'left_hand_euler_deg': cal_opt['left_hand_euler_deg'],
        'left_grip_flex': cal_opt['left_grip_flex'],
    }, indent=2))

    full_audit(cal_opt, tag='AFTER (OPTIMIZED V3)')
    (WORK / 'calibration.json').write_text(json.dumps(cal_opt, indent=2), encoding='utf8')
    print('SAVED calibration.json', flush=True)


if __name__ == '__main__':
    main()
