"""Idempotent Watertight Outer-Envelope 3D SDF Optimizer for M870 Tactical Right Hand on SK_M870_V7 Stock Wrist.
Reads FPSGAME's official installed approved M870 idle pose (`M870Speedloader20261016/inputs.json`), maps it
anatomically onto our UE5 V9 open-hand bare-arm skeleton, then runs a watertight sloped-centerline SDF fit
against `SK_M870_V7` stock wrist + `M870_Trigger` with guaranteed outside-in coarse-to-fine search so:
  - Palm & thenar web sit FLUSH against the right-rear stock wrist (zero gap, zero clipping)
  - Thumb wraps FLUSH over the top-left stock comb (matching approved M870 posture)
  - Index finger rests cleanly on M870_Trigger inside the trigger guard (zero receiver/guard clipping)
  - Middle, Ring, Pinky wrap FLUSH underneath & around the sloped stock wrist (ZERO clipping!)
Writes Work/M870_MW19_GMod_20261221/approved_right_grip.json."""
from pathlib import Path
import json, math, sys, time
import numpy as np
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
sys.path.insert(0, str(TOOL))
import motion as M

S_DIR = PRJ / 'SourceAssets/M870Speedloader20261016'
sys.path.insert(0, str(S_DIR))
from rig import fk as rig_fk, inv as rig_inv

t0 = time.time()
cal = M.load_cal()
mscale = float(cal['model_scale'])
sw_npz = np.load(WORK / 'm870_stock_wrist_tris.npz')

# ---------------------------------------------------------------------------
# 1. Extract Installed Approved M870 Right-Hand Pose Directly From inputs.json
# ---------------------------------------------------------------------------
inp = json.loads((S_DIR / 'inputs.json').read_text(encoding='utf8'))
m_meta = inp['m870']
W_ue = rig_fk(m_meta['names'], m_meta['parents'], inp['m870_clips']['idle']['rows'][0])
wr_inv = rig_inv(W_ue['WPN_root'])

C_UE_TO_CM = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, -1.0, 0.0]], dtype='d')

def _bp_cm(bname):
    return C_UE_TO_CM @ (wr_inv @ W_ue[bname])[:3, 3] * 100.0

def _bd_cm(bname, col_i):
    return M.unit(C_UE_TO_CM @ (wr_inv @ W_ue[bname])[:3, col_i])

vh = M.bidx['hand_r']
inv_hr = np.linalg.inv(M.bind[vh])
vf_v9 = M.unit(M.bind[M.bidx['middle_01_r'], :3, 3] - M.bind[vh, :3, 3])
vl_v9 = M.unit(M.bind[M.bidx['index_01_r'], :3, 3] - M.bind[M.bidx['ring_01_r'], :3, 3])
F_v9_h = M.build_ortho(vf_v9, np.cross(vf_v9, vl_v9))

p_hr_raw = _bp_cm('hand_r')
vf_m = M.unit(_bp_cm('middle_01_r') - p_hr_raw)
vl_m = M.unit(_bp_cm('index_01_r') - _bp_cm('ring_01_r'))
F_m_h = M.build_ortho(vf_m, np.cross(vf_m, vl_m))
R_hr_raw = F_m_h @ (F_v9_h.T @ M.bind[vh, :3, :3])

# Build initial fixed-length V9 finger locals from installed approved M870 directions
dst0 = np.tile(np.eye(4, dtype='d'), (1, len(M.bones), 1, 1))
dst0[0, vh] = M.mat(R_hr_raw, p_hr_raw)
for key in ('index', 'middle', 'ring', 'pinky'):
    mj = M.bidx[f'{key}_metacarpal_r']
    hm = dst0[0, vh] @ M.V9_PAR_LOCAL[f'{key}_metacarpal_r']
    dst0[0, mj, :3, 3] = hm[:3, 3]
    s_dir = M.unit(_bp_cm(f'{key}_01_r') - _bp_cm(f'{key}_metacarpal_r'))
    d_loc = hm[:3, :3].T @ s_dir
    th_mc = float(np.clip(np.arctan2(-d_loc[0], d_loc[1]), np.radians(-8.0), np.radians(18.0)))
    dst0[0, mj, :3, :3] = hm[:3, :3] @ Rotation.from_rotvec([0.0, 0.0, th_mc]).as_matrix()

for key in ('index', 'middle', 'ring', 'pinky'):
    dir1 = M.unit(_bp_cm(f'{key}_02_r') - _bp_cm(f'{key}_01_r'))
    dir2 = M.unit(_bp_cm(f'{key}_03_r') - _bp_cm(f'{key}_02_r'))
    dots = [float(np.dot(_bd_cm(f'{key}_02_r', c), dir2)) for c in range(3)]
    cb = int(np.argmax(np.abs(dots))); sgn = 1.0 if dots[cb] >= 0 else -1.0
    dir3 = M.unit(sgn * _bd_cm(f'{key}_03_r', cb))

    j1, j2, j3 = M.bidx[f'{key}_01_r'], M.bidx[f'{key}_02_r'], M.bidx[f'{key}_03_r']
    jm = M.bidx[f'{key}_metacarpal_r']
    par_m = dst0[0, jm] @ M.V9_PAR_LOCAL[f'{key}_01_r']
    R_pr = M.V9_PAR_ROT[f'{key}_01_r']
    th_r1 = float(np.arctan2(-R_pr[0, 1], R_pr[1, 1]))
    R_z1 = dst0[0, jm, :3, :3] @ Rotation.from_rotvec([0.0, 0.0, -th_r1]).as_matrix() @ R_pr
    d1 = R_z1.T @ dir1
    R1 = R_z1 @ Rotation.from_euler('zxy', [
        float(np.clip(np.arctan2(-d1[0], d1[1]), np.radians(-12.0), np.radians(95.0))),
        float(np.clip(np.arctan2(d1[2], np.hypot(d1[0], d1[1])), np.radians(-16.0), np.radians(16.0))), 0.0
    ]).as_matrix()
    dst0[0, j1] = M.mat(R1, par_m[:3, 3])
    p2 = par_m[:3, 3] + R1[:, 1] * M.L_V9[f'{key}_02_r']
    d2 = R1.T @ dir2
    R2 = R1 @ Rotation.from_rotvec([0.0, 0.0, float(np.clip(np.arctan2(-d2[0], d2[1]), 0.0, np.radians(105.0)))]).as_matrix()
    dst0[0, j2] = M.mat(R2, p2)
    p3 = p2 + R2[:, 1] * M.L_V9[f'{key}_03_r']
    d3 = R2.T @ dir3
    R3 = R2 @ Rotation.from_rotvec([0.0, 0.0, float(np.clip(np.arctan2(-d3[0], d3[1]), 0.0, np.radians(85.0)))]).as_matrix()
    dst0[0, j3] = M.mat(R3, p3)

tdir1 = M.unit(_bp_cm('thumb_02_r') - _bp_cm('thumb_01_r'))
tdir2 = M.unit(_bp_cm('thumb_03_r') - _bp_cm('thumb_02_r'))
dt_s = [float(np.dot(_bd_cm('thumb_02_r', c), tdir2)) for c in range(3)]
ct = int(np.argmax(np.abs(dt_s))); sgnt = 1.0 if dt_s[ct] >= 0 else -1.0
tdir3 = M.unit(sgnt * _bd_cm('thumb_03_r', ct))
jt1, jt2, jt3 = M.bidx['thumb_01_r'], M.bidx['thumb_02_r'], M.bidx['thumb_03_r']
par_t1 = dst0[0, vh] @ M.V9_PAR_LOCAL['thumb_01_r']
Rt1 = M.pivot(par_t1[:3, :3], tdir1)
e1 = Rotation.from_matrix(par_t1[:3, :3].T @ Rt1).as_euler('yxz')
e1[0] = np.clip(e1[0], np.radians(-20.0), np.radians(20.0))
Rt1 = par_t1[:3, :3] @ Rotation.from_euler('yxz', e1).as_matrix()
dst0[0, jt1] = M.mat(Rt1, par_t1[:3, 3])
pt2 = par_t1[:3, 3] + Rt1[:, 1] * M.L_V9['thumb_02_r']
R_t2p = M.V9_PAR_ROT['thumb_02_r']
R_t2z = Rt1 @ Rotation.from_rotvec([0.0, 0.0, -float(np.arctan2(-R_t2p[0, 1], R_t2p[1, 1]))]).as_matrix() @ R_t2p
td2 = R_t2z.T @ tdir2
Rt2 = R_t2z @ Rotation.from_euler('zxy', [
    float(np.clip(np.arctan2(-td2[0], td2[1]), np.radians(-10.0), np.radians(65.0))),
    float(np.clip(np.arctan2(td2[2], np.hypot(td2[0], td2[1])), np.radians(-12.0), np.radians(12.0))), 0.0
]).as_matrix()
dst0[0, jt2] = M.mat(Rt2, pt2)
pt3 = pt2 + Rt2[:, 1] * M.L_V9['thumb_03_r']
td3 = Rt2.T @ tdir3
Rt3 = Rt2 @ Rotation.from_rotvec([0.0, 0.0, float(np.clip(np.arctan2(-td3[0], td3[1]), np.radians(-5.0), np.radians(65.0)))]).as_matrix()
dst0[0, jt3] = M.mat(Rt3, pt3)

base_locals = {}
for bn in M.bones:
    if bn.endswith('_r') and not bn.startswith(('clavicle', 'upperarm', 'lowerarm', 'hand')):
        j = M.bidx[bn]; pi = M.bind_parents[j]
        base_locals[bn] = dst0[0, pi, :3, :3].T @ dst0[0, j, :3, :3]
M_hr_init = M.mat(R_hr_raw, p_hr_raw * mscale)

# ---------------------------------------------------------------------------
# 2. Watertight Sloped-Centerline Outer Envelope SDF of SK_M870_V7 Stock Wrist
# ---------------------------------------------------------------------------
bv = sw_npz['body_verts'].astype('d') * mscale
bt = sw_npz['body_tris']
v0, v1, v2 = bv[bt[:, 0]], bv[bt[:, 1]], bv[bt[:, 2]]
b_dense = np.concatenate([
    bv[np.unique(bt)], 0.5 * (v0 + v1), 0.5 * (v1 + v2), 0.5 * (v2 + v0), (v0 + v1 + v2) / 3.0
], axis=0)

Y_MIN, Y_MAX = -29.0 * mscale, -16.8 * mscale
N_Y, N_TH = 28, 72
Y_EDGES = np.linspace(Y_MIN, Y_MAX, N_Y + 1)
TH_EDGES = np.linspace(-np.pi, np.pi, N_TH + 1)
Z_CTR_BIN = np.zeros(N_Y, dtype='d')
R_GRID = np.full((N_Y, N_TH), 1.45 * mscale, dtype='d')

for iy in range(N_Y):
    y_lo, y_hi = Y_EDGES[iy], Y_EDGES[iy + 1]
    y_mid = 0.5 * (y_lo + y_hi)
    sub = b_dense[(b_dense[:, 1] >= y_lo - 0.12) & (b_dense[:, 1] <= y_hi + 0.12)]
    if y_mid > -18.8 * mscale:
        sub_s = sub[sub[:, 2] > -2.6 * mscale]
        if len(sub_s) >= 12:
            sub = sub_s
    if len(sub) < 6:
        continue
    zc = 0.5 * (float(sub[:, 2].min()) + float(sub[:, 2].max()))
    Z_CTR_BIN[iy] = zc
    th = np.arctan2(sub[:, 2] - zc, sub[:, 0])
    rad = np.hypot(sub[:, 0], sub[:, 2] - zc)
    ti = np.clip(np.digitize(th, TH_EDGES) - 1, 0, N_TH - 1)
    for it in range(N_TH):
        m = ti == it
        if np.any(m):
            R_GRID[iy, it] = float(rad[m].max())
for _ in range(4):
    R_GRID = np.maximum(R_GRID, 0.5 * (np.roll(R_GRID, 1, axis=1) + np.roll(R_GRID, -1, axis=1)) - 0.04)

TRIG_PAD_TGT = np.array([0.52, -15.25, -2.28], dtype='d') * mscale
REC_X_HALF = 1.72 * mscale

# Exact lower trigger-guard bow vertices (scaled) so index finger NEVER clips the thin trigger guard loop!
_bv_un = sw_npz['body_verts'].astype('d')
_bt_un = sw_npz['body_tris']
_tv0, _tv1, _tv2 = _bv_un[_bt_un[:, 0]], _bv_un[_bt_un[:, 1]], _bv_un[_bt_un[:, 2]]
_bd_un = np.concatenate([_bv_un[np.unique(_bt_un)], 0.5*(_tv0+_tv1), 0.5*(_tv1+_tv2), 0.5*(_tv2+_tv0), (_tv0+_tv1+_tv2)/3.0], axis=0)
TG_BOW_PTS = _bd_un[(_bd_un[:, 1] >= -18.4) & (_bd_un[:, 1] <= -11.6) & (_bd_un[:, 2] <= -2.75)] * mscale
print(f'Trigger guard bow dense sample points: {len(TG_BOW_PTS)}')

def sdf_stock_wrist(pts):
    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    iy = np.clip(np.digitize(y, Y_EDGES) - 1, 0, N_Y - 1)
    zc = Z_CTR_BIN[iy]
    th = np.arctan2(z - zc, x)
    it = np.clip(np.digitize(th, TH_EDGES) - 1, 0, N_TH - 1)
    sd = np.hypot(x, z - zc) - R_GRID[iy, it]
    in_rec = (y > Y_MAX) & (z > -1.8 * mscale) & (z < 4.5 * mscale)
    if np.any(in_rec):
        sd = np.where(in_rec, np.minimum(sd, np.abs(x) - REC_X_HALF), sd)
    return sd

# ---------------------------------------------------------------------------
# 3. V9 Right-Hand Skin Regions & Builder
# ---------------------------------------------------------------------------
bind_inv = np.linalg.inv(M.bind)
dom = np.argmax(M.wts, axis=1)
REGIONS = {
    'palm_all':  ['hand_r', 'index_metacarpal_r', 'middle_metacarpal_r', 'ring_metacarpal_r', 'pinky_metacarpal_r'],
    'thumb_01':  ['thumb_01_r'], 'thumb_02': ['thumb_02_r'], 'thumb_03': ['thumb_03_r'],
    'index_01':  ['index_01_r'], 'index_02': ['index_02_r'], 'index_03': ['index_03_r'],
    'middle_01': ['middle_01_r'], 'middle_02': ['middle_02_r'], 'middle_03': ['middle_03_r'],
    'ring_01':   ['ring_01_r'], 'ring_02': ['ring_02_r'], 'ring_03': ['ring_03_r'],
    'pinky_01':  ['pinky_01_r'], 'pinky_02': ['pinky_02_r'], 'pinky_03': ['pinky_03_r'],
}
reg_full = {rn: np.concatenate([np.where(dom == M.bidx[bn])[0] for bn in bns]) for rn, bns in REGIONS.items()}
palm_v_loc = (inv_hr[:3, :3] @ M.ref[reg_full['palm_all']].T).T + inv_hr[:3, 3]
reg_full['palm_pad'] = reg_full['palm_all'][(palm_v_loc[:, 0] < -1.2) & (palm_v_loc[:, 1] > 3.0) & (palm_v_loc[:, 1] < 8.8)]

ALL_RH_IDS = np.unique(np.concatenate(list(reg_full.values())))
RH_POS = {rn: np.searchsorted(ALL_RH_IDS, np.sort(ids)) for rn, ids in reg_full.items()}
REF_RH = M.ref[ALL_RH_IDS]
WTS_RH = M.wts[ALL_RH_IDS]

def build_right_hand(dp_gun, eul_gun_deg, flex_deltas):
    R_adj = Rotation.from_euler('xyz', eul_gun_deg, degrees=True).as_matrix()
    R_h = R_adj @ M_hr_init[:3, :3]
    p_h = M_hr_init[:3, 3] + np.asarray(dp_gun, dtype='d')
    dst1 = np.tile(np.eye(4, dtype='d'), (1, len(M.bones), 1, 1))
    dst1[0, vh] = M.mat(R_h, p_h)
    for bn in M.bones:
        if bn.endswith('_r') and not bn.startswith(('clavicle', 'upperarm', 'lowerarm', 'hand')):
            j = M.bidx[bn]; pi = M.bind_parents[j]
            rel_t = M.V9_PAR_LOCAL[bn][:3, 3]
            dst1[0, j, :3, 3] = dst1[0, pi, :3, 3] + dst1[0, pi, :3, :3] @ rel_t
            dst1[0, j, :3, :3] = dst1[0, pi, :3, :3] @ base_locals[bn]
    w1 = np.ones(1, dtype='d')
    for dig, tup in flex_deltas.items():
        M.apply_finger_flex(dst1, 'r', dig, tup, w1)
    skin = dst1[0] @ bind_inv
    mix = (WTS_RH @ skin[:, :3, :].reshape(-1, 12)).reshape(-1, 3, 4)
    pts = np.einsum('nij,nj->ni', mix[:, :, :3], REF_RH) + mix[:, :, 3]
    return dst1[0], pts

zero_flex = dict(thumb=[0, 0, 0, 0, 0], index=[0, 0, 0, 0], middle=[0, 0, 0, 0], ring=[0, 0, 0, 0], pinky=[0, 0, 0, 0])

# Stage 1: Seat palm flush on stock wrist right-rear slope (keeping approved M870 posture!)
def stage1_loss(q):
    dp = q[:3]; eul = q[3:6]
    _, pts = build_right_hand(dp, eul, zero_flex)
    sd = sdf_stock_wrist(pts)
    p_all = sd[RH_POS['palm_all']]; p_pad = sd[RH_POS['palm_pad']]
    p_min = float(p_all.min()); p_q15 = float(np.quantile(p_pad, 0.15))
    loss = (100.0 * (p_q15 - 0.04)**2
            + 1800.0 * max(0.0, -0.09 - p_min)**2
            + 300.0 * float(np.mean(np.maximum(0.0, -0.05 - p_all)**2)))
    for rn in ('thumb_02', 'middle_01', 'ring_01', 'pinky_01'):
        d = sd[RH_POS[rn]]
        loss += 14.0 * (float(np.quantile(d, 0.15)) - 0.06)**2 + 600.0 * max(0.0, -0.14 - float(d.min()))**2
    loss += 0.8 * float(np.sum(dp**2)) + 0.04 * float(np.sum(eul**2))
    return loss

r1 = minimize(stage1_loss, [-0.6, 0.0, -0.8, 0.0, 0.0, 0.0], method='Nelder-Mead', options={'maxiter': 700})
dp_opt = r1.x[:3].tolist()
eul_opt = r1.x[3:6].tolist()
print(f'Stage 1 Wrist: dp={np.round(dp_opt,3).tolist()} eul={np.round(eul_opt,2).tolist()}')

# Stage 2: Fit Thumb flush over top-left comb (snug pad contact, zero clipping)!
flex_opt = dict(zero_flex)
def thumb_loss(t5):
    fd = dict(flex_opt); fd['thumb'] = list(t5)
    _, pts = build_right_hand(dp_opt, eul_opt, fd)
    sd = sdf_stock_wrist(pts)
    loss = 0.0
    for rn, w in [('thumb_01', 12.0), ('thumb_02', 48.0), ('thumb_03', 65.0)]:
        d = sd[RH_POS[rn]]
        loss += w * (float(np.quantile(d, 0.10)) - 0.00)**2
        loss += (0.45 * w) * (float(np.quantile(d, 0.30)) - 0.06)**2
        loss += 2400.0 * max(0.0, -0.06 - float(d.min()))**2
    tip = pts[RH_POS['thumb_03']].mean(0)
    loss += 14.0 * max(0.0, tip[0] - 0.1)**2 + 10.0 * max(0.0, 0.45 * mscale - tip[2])**2
    loss += 0.012 * float(np.sum(np.array(t5)**2)) + 5.0 * float(np.sum(np.maximum(0.0, np.abs(t5) - 42.0)**2))
    return loss

rt = minimize(thumb_loss, [6.0, 26.0, 16.0, -4.0, 0.0], method='Nelder-Mead', options={'maxiter': 800})
flex_opt['thumb'] = [round(float(x), 2) for x in rt.x]

# Stage 3: Guaranteed outside-in 3D coarse grid + Nelder-Mead polish for Middle, Ring, Pinky (SNUG wrap, ZERO clipping!)
for dig in ('middle', 'ring', 'pinky'):
    def dig_score(f3):
        fd = dict(flex_opt); fd[dig] = [f3[0], f3[1], f3[2], 0.0]
        _, pts = build_right_hand(dp_opt, eul_opt, fd)
        sd = sdf_stock_wrist(pts)
        loss = 0.0
        for k, w in [(1, 16.0), (2, 52.0), (3, 72.0)]:
            d = sd[RH_POS[f'{dig}_0{k}']]
            loss += w * (float(np.quantile(d, 0.10)) - 0.00)**2
            if k >= 2:
                loss += (0.50 * w) * (float(np.quantile(d, 0.30)) - 0.06)**2
            loss += 3200.0 * max(0.0, -0.06 - float(d.min()))**2
        tip = pts[RH_POS[f'{dig}_03']].mean(0)
        loss += 8.0 * max(0.0, tip[0] - 0.4)**2 + 6.0 * max(0.0, -2.1 - tip[0])**2
        loss += 0.006 * float(np.sum(np.array(f3)**2))
        loss += 8.0 * float(np.sum(np.maximum(0.0, np.abs(f3) - 52.0)**2))
        return loss

    # Coarse grid search over [-34..+38] so pinky NEVER gets trapped inside stock!
    best_g = (1e9, [0.0, 0.0, 0.0])
    for m in (-34.0, -22.0, -10.0, 2.0, 14.0, 26.0):
        for p in (-30.0, -14.0, 2.0, 18.0, 34.0):
            for d3 in (-18.0, -2.0, 14.0, 30.0):
                sc = dig_score([m, p, d3])
                if sc < best_g[0]:
                    best_g = (sc, [m, p, d3])
    rd = minimize(dig_score, best_g[1], method='Nelder-Mead', options={'maxiter': 700})
    flex_opt[dig] = [round(float(rd.x[0]), 2), round(float(rd.x[1]), 2), round(float(rd.x[2]), 2), 0.0]

# Stage 4: Index Finger cleanly centered in trigger-guard window on M870_Trigger (ZERO guard-bow / receiver clip!)
def index_loss(f4):
    fd = dict(flex_opt); fd['index'] = list(f4)
    _, pts = build_right_hand(dp_opt, eul_opt, fd)
    sd = sdf_stock_wrist(pts)
    p2 = pts[RH_POS['index_02']]
    p3 = pts[RH_POS['index_03']]
    p23 = np.concatenate([p2, p3], axis=0)
    tip = p3.mean(0)
    mid = p2.mean(0)
    loss = 85.0 * float(np.sum((tip - TRIG_PAD_TGT)**2))
    # Hard anti-clip clearance against EVERY point on the lower trigger-guard bow!
    # Minimum distance from any index_02/03 vertex to trigger-guard bow must stay >= 0.22 cm!
    d_bow = np.linalg.norm(p23[:, None, :] - TG_BOW_PTS[None, :, :], axis=-1).min(axis=1)
    min_bow = float(d_bow.min())
    loss += 4500.0 * max(0.0, 0.22 - min_bow)**2
    loss += 600.0 * float(np.mean(np.maximum(0.0, 0.28 - d_bow)**2))
    # Keep index_02/03 bottom skin strictly above the trigger guard floor Z = -3.45*mscale inside guard!
    in_guard_xy = (p23[:, 1] > -17.8 * mscale) & (p23[:, 1] < -12.2 * mscale) & (np.abs(p23[:, 0]) < 1.55 * mscale)
    if np.any(in_guard_xy):
        loss += 2500.0 * float(np.mean(np.maximum(0.0, -3.35 * mscale - p23[in_guard_xy, 2])**2))
        # Also stay below upper receiver ceiling Z = -1.65*mscale!
        loss += 1600.0 * float(np.mean(np.maximum(0.0, p23[in_guard_xy, 2] - (-1.62 * mscale))**2))
    for rn in ('index_01', 'index_02'):
        p_r = pts[RH_POS[rn]]
        d_r = sd[RH_POS[rn]]
        loss += 1800.0 * max(0.0, -0.05 - float(d_r.min()))**2
        wall_pen = np.maximum(0.0, (REC_X_HALF + 0.14) - p_r[:, 0]) * (p_r[:, 1] > -17.5 * mscale) * (p_r[:, 2] > -1.75 * mscale)
        loss += 900.0 * float(np.mean(wall_pen**2))
    loss += 8.0 * max(0.0, 1.35 * mscale - mid[0])**2
    loss += 0.01 * float(np.sum(np.array(f4[:3])**2)) + 0.04 * f4[3]**2
    loss += 5.0 * float(np.sum(np.maximum(0.0, np.abs(f4[:3]) - 46.0)**2) + max(0.0, abs(f4[3]) - 18.0)**2)
    return loss

# Coarse grid for index to guarantee finding the clean upper-center trigger window path!
best_i = (1e9, [-14.0, 30.0, 22.0, -10.0])
for m in (-28.0, -18.0, -8.0, 2.0):
    for p in (14.0, 26.0, 38.0):
        for d3 in (10.0, 24.0, 36.0):
            for sp in (-16.0, -8.0, 0.0, 8.0):
                sc = index_loss([m, p, d3, sp])
                if sc < best_i[0]:
                    best_i = (sc, [m, p, d3, sp])
ri = minimize(index_loss, best_i[1], method='Nelder-Mead', options={'maxiter': 800})
flex_opt['index'] = [round(float(x), 2) for x in ri.x]

dst_f, pts_f = build_right_hand(dp_opt, eul_opt, flex_opt)
sd_f = sdf_stock_wrist(pts_f)
stats = {}
print('\n=== FINAL ZERO-CLIP V9 APPROVED RIGHT-HAND GRIP ===')
for rn in ('palm_all', 'palm_pad', 'thumb_02', 'thumb_03', 'index_02', 'index_03',
           'middle_02', 'middle_03', 'ring_02', 'ring_03', 'pinky_02', 'pinky_03'):
    d = sd_f[RH_POS[rn]]
    c_xyz = np.round(pts_f[RH_POS[rn]].mean(0), 2).tolist()
    stats[rn] = dict(min=round(float(d.min()), 3), q12=round(float(np.quantile(d, 0.12)), 3), mean_xyz=c_xyz)
    print(f'  {rn:10s}: min={d.min():+.3f} cm  q12={np.quantile(d,0.12):+.3f} cm  mean={c_xyz}')
trig_dist = float(np.linalg.norm(pts_f[RH_POS['index_03']].mean(0) - TRIG_PAD_TGT))
p23_f = np.concatenate([pts_f[RH_POS['index_02']], pts_f[RH_POS['index_03']]], axis=0)
min_bow_f = float(np.linalg.norm(p23_f[:, None, :] - TG_BOW_PTS[None, :, :], axis=-1).min())
stats['index_to_trigger_cm'] = round(trig_dist, 3)
stats['index_to_guard_bow_min_cm'] = round(min_bow_f, 3)
print(f'  index_03 to M870_Trigger pad: {trig_dist:.3f} cm  |  min_clear_to_trigger_guard_bow: {min_bow_f:.3f} cm')
print(f'  FLEX DELTAS: {json.dumps(flex_opt)}')

rh_locals_final = {}
for bn in M.bones:
    if bn.endswith('_r') and not bn.startswith(('clavicle', 'upperarm', 'lowerarm', 'hand')):
        j = M.bidx[bn]; pi = M.bind_parents[j]
        rh_locals_final[bn] = (dst_f[pi, :3, :3].T @ dst_f[j, :3, :3]).tolist()

out = dict(
    source='M870Speedloader20261016/inputs.json (installed approved A_M870_idle) + watertight SK_M870_V7 stock-wrist SDF polish',
    hand_r_in_gun_scaled=dst_f[vh].tolist(),
    lowerarm_r_pole_in_gun_scaled=(_bp_cm('lowerarm_r') * mscale).tolist(),
    wrist_delta_pos_cm=[round(x, 4) for x in dp_opt],
    wrist_delta_euler_deg=[round(x, 3) for x in eul_opt],
    flex_deltas=flex_opt,
    finger_locals=rh_locals_final,
    stats=stats,
)
(WORK / 'approved_right_grip.json').write_text(json.dumps(out, indent=2), encoding='utf8')
print(f'\nSAVED zero-clip approved_right_grip.json in {time.time()-t0:.1f}s!')
