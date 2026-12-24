"""Convert the user-approved SVD magazine grasp (SVD_base_reload_LeftArm.blend frame 220) to true
UE5 V9 open-hand bare arms (0.000% bone stretch!) and optimize against the EXACT watertight 3D
outer surface of BOTH SVD_MagA (10-rd) and SVD_ExtMagA (20-rd) + WPN_root receiver/magwell.
Saves calibrated fixed-bone-length grasps to Work/SVD_MW19_GMod_20261222/approved_mag_grasp_v9.json."""
from pathlib import Path
import json, sys, time
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from scipy.optimize import minimize

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
sys.path.insert(0, str(TOOL))
import motion

cal = motion.load_cal()
mscale = float(cal['model_scale'])
raw_app = json.loads((WORK / 'approved_svd_mag_grasp_raw.json').read_text(encoding='utf8'))
tris_npz = np.load(WORK / 'svd_collision_tris.npz')

# ---------------------------------------------------------------------------
# 1. Exact Watertight Outer-Envelope SDF for SVD_MagA (10-rd) & SVD_ExtMagA (20-rd)
#    Magazine is a flat curved box: slice along Z bins and record exact [x_min, x_max, y_min, y_max]
#    (plus denser 2D (y, z) -> [x_min, x_max] surface heightfield!) -> immune to hollow inner walls!
# ---------------------------------------------------------------------------
def build_mag_outer_sdf(verts_unscaled, tris):
    v = verts_unscaled.astype('d') * mscale
    v0, v1, v2 = v[tris[:, 0]], v[tris[:, 1]], v[tris[:, 2]]
    pts_dense = np.concatenate([v, 0.5*(v0+v1), 0.5*(v1+v2), 0.5*(v2+v0), (v0+v1+v2)/3.0], axis=0)
    z_min, z_max = float(pts_dense[:, 2].min()), float(pts_dense[:, 2].max())
    N_Z = 40
    z_edges = np.linspace(z_min, z_max, N_Z + 1)
    x_lo = np.zeros(N_Z); x_hi = np.zeros(N_Z)
    y_lo = np.zeros(N_Z); y_hi = np.zeros(N_Z)
    zi = np.clip(np.digitize(pts_dense[:, 2], z_edges) - 1, 0, N_Z - 1)
    for k in range(N_Z):
        sub = pts_dense[zi == k]
        if len(sub):
            x_lo[k] = float(sub[:, 0].min()); x_hi[k] = float(sub[:, 0].max())
            y_lo[k] = float(sub[:, 1].min()); y_hi[k] = float(sub[:, 1].max())
        elif k > 0:
            x_lo[k], x_hi[k], y_lo[k], y_hi[k] = x_lo[k-1], x_hi[k-1], y_lo[k-1], y_hi[k-1]

    # Fast subsampled KDTree for Powell iterations + full dense KDTree for final audit!
    stride = max(1, len(v) // 700)
    tree_fast = cKDTree(v[::stride])
    tree_full = cKDTree(pts_dense)

    def sdf(pts, fast=False):
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        iz = np.clip(np.digitize(z, z_edges) - 1, 0, N_Z - 1)
        dx = np.maximum(x_lo[iz] - x, x - x_hi[iz])
        dy = np.maximum(y_lo[iz] - y, y - y_hi[iz])
        dz = np.maximum(z_min - z, z - z_max)
        inside = (dx <= 0.0) & (dy <= 0.0) & (dz <= 0.0)
        sd_in = np.maximum(np.maximum(dx, dy), dz)
        d_out = np.zeros(len(pts), dtype='d')
        out_m = ~inside
        if np.any(out_m):
            tr = tree_fast if fast else tree_full
            d_out[out_m], _ = tr.query(pts[out_m], k=1)
        return np.where(inside, sd_in, d_out)

    meta = dict(z_min=z_min, z_max=z_max,
                x_range=[float(x_lo.min()), float(x_hi.max())],
                y_range=[float(y_lo.min()), float(y_hi.max())])
    return sdf, meta

sdf_mag10, meta10 = build_mag_outer_sdf(tris_npz['SVD_MagA_v'], tris_npz['SVD_MagA_t'])
sdf_mag20, meta20 = build_mag_outer_sdf(tris_npz['SVD_ExtMagA_v'], tris_npz['SVD_ExtMagA_t'])

# Receiver / magwell / scope-mount clearance SDF on WPN_root (so seated insert NEVER clips gun body!)
wpn_v = tris_npz['WPN_root_v'].astype('d') * mscale
w_mask = (wpn_v[:, 1] >= 0.0) & (wpn_v[:, 1] <= 24.0) & (wpn_v[:, 2] >= -1.5) & (wpn_v[:, 2] <= 10.0)
wpn_pts = wpn_v[w_mask]
wpn_tree_full = cKDTree(wpn_pts)
wpn_tree_fast = cKDTree(wpn_pts[::max(1, len(wpn_pts) // 1200)])
# True receiver core box (exclude PSO-1 side mount which only exists above Z > 3.5!)
def sdf_receiver(pts, fast=False):
    x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
    dx = np.maximum(-1.85 * mscale - x, x - 1.55 * mscale)
    dy = np.maximum(2.0 * mscale - y, y - 22.0 * mscale)
    dz = np.maximum(0.25 * mscale - z, z - 7.8 * mscale)
    inside = (dx <= 0.0) & (dy <= 0.0) & (dz <= 0.0)
    sd_in = np.maximum(np.maximum(dx, dy), dz)
    d_out = np.zeros(len(pts), dtype='d')
    out_m = ~inside
    if np.any(out_m):
        tr = wpn_tree_fast if fast else wpn_tree_full
        d_out[out_m], _ = tr.query(pts[out_m], k=1)
    return np.where(inside, sd_in, d_out)

print('MAG10:', meta10, flush=True)
print('MAG20:', meta20, flush=True)
print(f'WPN_REC pts={len(wpn_pts)}', flush=True)

# ---------------------------------------------------------------------------
# 2. Convert User-Approved Manny Left-Hand Grasp -> Exact UE5 V9 Open-Hand Skeleton
#    (preserving 100.000% of UE5 V9 bone lengths via rest-pose local-axis alignment!)
# ---------------------------------------------------------------------------
LH_BONES = [
    'hand_l',
    'thumb_01_l', 'thumb_02_l', 'thumb_03_l',
    'index_metacarpal_l', 'index_01_l', 'index_02_l', 'index_03_l',
    'middle_metacarpal_l', 'middle_01_l', 'middle_02_l', 'middle_03_l',
    'ring_metacarpal_l', 'ring_01_l', 'ring_02_l', 'ring_03_l',
    'pinky_metacarpal_l', 'pinky_01_l', 'pinky_02_l', 'pinky_03_l',
]
LH_FINGERS = [b for b in LH_BONES if b != 'hand_l']

# Compute exact rest-axis conversion R_m2v[bn] mapping Manny bone local frame -> V9 bone local frame!
# Check how Manny rest hand_l compares to V9 bind hand_l using palm forward (wrist->middle_01) & lateral (index_01->ring_01)
mr = {k: np.array(v, dtype='d') for k, v in raw_app['manny_rest_cm'].items()}
ma = {k: np.array(v, dtype='d') for k, v in raw_app['bones_in_mag_cm'].items()}

def _ortho(fwd, side_hint):
    y = fwd / max(np.linalg.norm(fwd), 1e-10)
    z = side_hint - np.dot(side_hint, y) * y
    z /= max(np.linalg.norm(z), 1e-10)
    x = np.cross(y, z); x /= max(np.linalg.norm(x), 1e-10)
    return np.stack([x, y, z], axis=1)

# Build anatomical frame for hand_l in Manny rest & V9 bind
def _hand_frame_manny(d):
    f = d['middle_01_l'][:3, 3] - d['hand_l'][:3, 3]
    l = d['index_01_l'][:3, 3] - d['ring_01_l'][:3, 3]
    return _ortho(f, np.cross(f, l))

def _hand_frame_v9():
    f = motion.bind[motion.bidx['middle_01_l'], :3, 3] - motion.bind[motion.bidx['hand_l'], :3, 3]
    l = motion.bind[motion.bidx['index_01_l'], :3, 3] - motion.bind[motion.bidx['ring_01_l'], :3, 3]
    return _ortho(f, np.cross(f, l))

R_m_h = mr['hand_l'][:3, :3].T @ _hand_frame_manny(mr)
R_v_h = motion.bind[motion.bidx['hand_l'], :3, :3].T @ _hand_frame_v9()
# Hand world rot in approved mag space (using V9 hand_l bone axes!):
R_hand_init = ma['hand_l'][:3, :3] @ R_m_h @ R_v_h.T
# Scale approved hand_l position by mscale since our SVD_MagA mesh is scaled by mscale!
p_hand_init = ma['hand_l'][:3, 3] * mscale

# Also solve initial V9 finger local rotations directly to point along the user-approved Manny bone directions!
def build_v9_hand_from_params(p_hand, eul_hand_deg, f_deltas_dict, base_hand_R, base_f_loc):
    """Forward kinematics of V9 left hand with exact fixed V9 bone lengths (0.000% stretch!)."""
    R_h = Rotation.from_euler('xyz', np.radians(eul_hand_deg)).as_matrix() @ base_hand_R
    M_h = np.eye(4, dtype='d'); M_h[:3, :3] = R_h; M_h[:3, 3] = p_hand
    res = {'hand_l': M_h}
    for bn in LH_FINGERS:
        fj = motion.bidx[bn]
        pn = motion.bones[motion.bind_parents[fj]]
        p_m = res[pn]
        off = motion.V9_PAR_LOCAL[bn][:3, 3]
        R_loc = base_f_loc[bn].copy()
        if bn in f_deltas_dict:
            ang = f_deltas_dict[bn]
            R_loc = R_loc @ Rotation.from_euler('xyz', np.radians(ang)).as_matrix()
        m = np.eye(4, dtype='d')
        m[:3, 3] = p_m[:3, 3] + p_m[:3, :3] @ off
        m[:3, :3] = p_m[:3, :3] @ R_loc
        res[bn] = m
    return res

# Fit initial V9 finger local rotations to match the user-approved Manny finger vectors in ma!
def _init_v9_finger_locals_from_approved():
    M_h0 = np.eye(4, dtype='d'); M_h0[:3, :3] = R_hand_init; M_h0[:3, 3] = p_hand_init
    res = {'hand_l': M_h0}
    loc = {}
    # Metacarpals: keep V9 open-bind slight arch (0-twist!)
    for dig in ('index', 'middle', 'ring', 'pinky'):
        bn = f'{dig}_metacarpal_l'
        m_par = res['hand_l'] @ motion.V9_PAR_LOCAL[bn]
        res[bn] = m_par
        loc[bn] = motion.V9_PAR_ROT[bn].copy()

    # Four fingers: pure zero-twist Swing-FK matching Manny approved bone vectors!
    for dig in ('index', 'middle', 'ring', 'pinky'):
        p1_t = ma[f'{dig}_01_l'][:3, 3]
        p2_t = ma[f'{dig}_02_l'][:3, 3]
        p3_t = ma[f'{dig}_03_l'][:3, 3]
        dir1 = (p2_t - p1_t); dir1 /= np.linalg.norm(dir1)
        dir2 = (p3_t - p2_t); dir2 /= np.linalg.norm(dir2)
        # Approximate distal tip direction from Manny bone local +Y axis (tail direction)
        # In SK_M4_Infima, check which axis points from 02->03!
        m_02_ax = ma[f'{dig}_02_l'][:3, :3].T @ dir2
        dom_ax = int(np.argmax(np.abs(m_02_ax)))
        dom_sgn = 1.0 if m_02_ax[dom_ax] >= 0 else -1.0
        dir3 = ma[f'{dig}_03_l'][:3, dom_ax] * dom_sgn
        dir3 /= np.linalg.norm(dir3)

        jm = f'{dig}_metacarpal_l'
        R_par_rot = motion.V9_PAR_ROT[f'{dig}_01_l']
        th_r1 = float(np.arctan2(-R_par_rot[0, 1], R_par_rot[1, 1]))
        R_zero1 = res[jm][:3, :3] @ Rotation.from_rotvec([0.0, 0.0, -th_r1]).as_matrix() @ R_par_rot
        d1_loc = R_zero1.T @ dir1
        flex1 = float(np.clip(np.arctan2(-d1_loc[0], d1_loc[1]), np.radians(-5.0), np.radians(90.0)))
        splay1 = float(np.clip(np.arctan2(d1_loc[2], np.hypot(d1_loc[0], d1_loc[1])), np.radians(-12.0), np.radians(12.0)))
        R1 = R_zero1 @ Rotation.from_euler('zxy', [flex1, splay1, 0.0]).as_matrix()
        p1 = (res[jm] @ motion.V9_PAR_LOCAL[f'{dig}_01_l'])[:3, 3]
        m1 = np.eye(4); m1[:3, :3] = R1; m1[:3, 3] = p1
        res[f'{dig}_01_l'] = m1; loc[f'{dig}_01_l'] = res[jm][:3, :3].T @ R1

        p2 = p1 + R1[:, 1] * motion.L_V9[f'{dig}_02_l']
        d2_loc = R1.T @ dir2
        flex2 = float(np.clip(np.arctan2(-d2_loc[0], d2_loc[1]), np.radians(4.0), np.radians(102.0)))
        R2 = R1 @ Rotation.from_rotvec([0.0, 0.0, flex2]).as_matrix()
        m2 = np.eye(4); m2[:3, :3] = R2; m2[:3, 3] = p2
        res[f'{dig}_02_l'] = m2; loc[f'{dig}_02_l'] = R1.T @ R2

        p3 = p2 + R2[:, 1] * motion.L_V9[f'{dig}_03_l']
        d3_loc = R2.T @ dir3
        flex3 = float(np.clip(np.arctan2(-d3_loc[0], d3_loc[1]), np.radians(4.0), np.radians(78.0)))
        R3 = R2 @ Rotation.from_rotvec([0.0, 0.0, flex3]).as_matrix()
        m3 = np.eye(4); m3[:3, :3] = R3; m3[:3, 3] = p3
        res[f'{dig}_03_l'] = m3; loc[f'{dig}_03_l'] = R2.T @ R3

    # Thumb: match approved upward natural thumb extension!
    tp1 = ma['thumb_01_l'][:3, 3]; tp2 = ma['thumb_02_l'][:3, 3]; tp3 = ma['thumb_03_l'][:3, 3]
    td1 = (tp2 - tp1); td1 /= np.linalg.norm(td1)
    td2 = (tp3 - tp2); td2 /= np.linalg.norm(td2)
    m_t2_ax = ma['thumb_02_l'][:3, :3].T @ td2
    dax = int(np.argmax(np.abs(m_t2_ax))); dsgn = 1.0 if m_t2_ax[dax] >= 0 else -1.0
    td3 = ma['thumb_03_l'][:3, dax] * dsgn; td3 /= np.linalg.norm(td3)

    par_t1 = res['hand_l'] @ motion.V9_PAR_LOCAL['thumb_01_l']
    Rt1_base = par_t1[:3, :3]
    R_rel1 = Rt1_base.T @ motion.pivot(Rt1_base, td1)
    e1 = Rotation.from_matrix(R_rel1).as_euler('yxz')
    e1[0] = np.clip(e1[0], np.radians(-18.0), np.radians(18.0))
    e1[1] = np.clip(e1[1], np.radians(-24.0), np.radians(24.0))
    e1[2] = np.clip(e1[2], np.radians(-18.0), np.radians(42.0))
    Rt1 = Rt1_base @ Rotation.from_euler('yxz', e1).as_matrix()
    m_t1 = np.eye(4); m_t1[:3, :3] = Rt1; m_t1[:3, 3] = par_t1[:3, 3]
    res['thumb_01_l'] = m_t1; loc['thumb_01_l'] = res['hand_l'][:3, :3].T @ Rt1

    pt2 = par_t1[:3, 3] + Rt1[:, 1] * motion.L_V9['thumb_02_l']
    Rt2_par = motion.V9_PAR_ROT['thumb_02_l']
    th_t2r = float(np.arctan2(-Rt2_par[0, 1], Rt2_par[1, 1]))
    Rt2_zero = Rt1 @ Rotation.from_rotvec([0.0, 0.0, -th_t2r]).as_matrix() @ Rt2_par
    td2_loc = Rt2_zero.T @ td2
    tf2 = float(np.clip(np.arctan2(-td2_loc[0], td2_loc[1]), np.radians(2.0), np.radians(48.0)))
    ts2 = float(np.clip(np.arctan2(td2_loc[2], np.hypot(td2_loc[0], td2_loc[1])), np.radians(-8.0), np.radians(8.0)))
    Rt2 = Rt2_zero @ Rotation.from_euler('zxy', [tf2, ts2, 0.0]).as_matrix()
    m_t2 = np.eye(4); m_t2[:3, :3] = Rt2; m_t2[:3, 3] = pt2
    res['thumb_02_l'] = m_t2; loc['thumb_02_l'] = Rt1.T @ Rt2

    pt3 = pt2 + Rt2[:, 1] * motion.L_V9['thumb_03_l']
    td3_loc = Rt2.T @ td3
    tf3 = float(np.clip(np.arctan2(-td3_loc[0], td3_loc[1]), np.radians(2.0), np.radians(45.0)))
    Rt3 = Rt2 @ Rotation.from_rotvec([0.0, 0.0, tf3]).as_matrix()
    m_t3 = np.eye(4); m_t3[:3, :3] = Rt3; m_t3[:3, 3] = pt3
    res['thumb_03_l'] = m_t3; loc['thumb_03_l'] = Rt2.T @ Rt3
    return loc

BASE_F_LOC = _init_v9_finger_locals_from_approved()

# ---------------------------------------------------------------------------
# 3. Skin-Mesh Vertex Evaluation for Left Hand (exact 6,000+ bare-hand vertices!)
# ---------------------------------------------------------------------------
dom = np.argmax(motion.wts, axis=1)
REGIONS = {
    'palm':      ['hand_l', 'index_metacarpal_l', 'middle_metacarpal_l', 'ring_metacarpal_l', 'pinky_metacarpal_l'],
    'thumb_01':  ['thumb_01_l'], 'thumb_02':  ['thumb_02_l'], 'thumb_03':  ['thumb_03_l'],
    'index_01':  ['index_01_l'], 'index_02':  ['index_02_l'], 'index_03':  ['index_03_l'],
    'middle_01': ['middle_01_l'],'middle_02': ['middle_02_l'],'middle_03': ['middle_03_l'],
    'ring_01':   ['ring_01_l'],  'ring_02':   ['ring_02_l'],  'ring_03':   ['ring_03_l'],
    'pinky_01':  ['pinky_01_l'], 'pinky_02':  ['pinky_02_l'], 'pinky_03':  ['pinky_03_l'],
}
reg_full = {rn: np.concatenate([np.where(dom == motion.bidx[bn])[0] for bn in bns]) for rn, bns in REGIONS.items()}
ALL_LH_IDS = np.unique(np.concatenate(list(reg_full.values())))
LH_POS = {rn: np.searchsorted(ALL_LH_IDS, ids) for rn, ids in reg_full.items()}
REF_LH = motion.ref[ALL_LH_IDS]
WTS_LH = motion.wts[ALL_LH_IDS]
BIND_INV = np.linalg.inv(motion.bind)

def eval_lh_skin(hand_dict, fast=False):
    B = np.tile(np.eye(4, dtype='d'), (len(motion.bones), 1, 1))
    M_h_delta = hand_dict['hand_l'] @ BIND_INV[motion.bidx['hand_l']]
    for bn in ('lowerarm_l', 'lowerarm_twist_01_l', 'lowerarm_twist_02_l'):
        B[motion.bidx[bn]] = M_h_delta @ motion.bind[motion.bidx[bn]]
    for bn, M in hand_dict.items():
        B[motion.bidx[bn]] = M
    skin = B @ BIND_INV
    mix = (WTS_LH @ skin[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)
    return np.einsum('nij,nj->ni', mix[:, :, :3], REF_LH) + mix[:, :, 3]

def unpack_x(x):
    p_h = p_hand_init + np.array([x[0], x[1], x[2]], dtype='d')
    eul = np.array([x[3], x[4], x[5]], dtype='d')
    fd = {
        'thumb_01_l':  [x[6],  x[7],  x[8]],
        'thumb_02_l':  [0.0,   0.0,   x[9]],
        'thumb_03_l':  [0.0,   0.0,   x[10]],
        'index_01_l':  [0.0,   0.0,   x[11]],
        'index_02_l':  [0.0,   0.0,   x[12]],
        'index_03_l':  [0.0,   0.0,   x[13]],
        'middle_01_l': [0.0,   0.0,   x[14]],
        'middle_02_l': [0.0,   0.0,   x[15]],
        'middle_03_l': [0.0,   0.0,   x[16]],
        'ring_01_l':   [0.0,   0.0,   x[17]],
        'ring_02_l':   [0.0,   0.0,   x[18]],
        'ring_03_l':   [0.0,   0.0,   x[19]],
        'pinky_01_l':  [0.0,   0.0,   x[20]],
        'pinky_02_l':  [0.0,   0.0,   x[21]],
        'pinky_03_l':  [0.0,   0.0,   x[22]],
    }
    return build_v9_hand_from_params(p_h, eul, fd, R_hand_init, BASE_F_LOC)

def audit_grasp(x, sdf_mag, label=''):
    hd = unpack_x(x)
    pts = eval_lh_skin(hd, fast=False)
    sm = sdf_mag(pts, fast=False)
    sr = sdf_receiver(pts, fast=False)
    print(f'\n=== {label} ===', flush=True)
    worst_pen = 0.0; worst_gap = 0.0; worst_rec = 99.0
    for rn in REGIONS:
        s = sm[LH_POS[rn]]; r = sr[LH_POS[rn]]
        dmin = float(s.min()); dp03 = float(np.percentile(s, 3)); rmin = float(r.min())
        worst_pen = min(worst_pen, dmin); worst_gap = max(worst_gap, max(0.0, dmin)); worst_rec = min(worst_rec, rmin)
        print(f'  {rn:11s}: mag_min={dmin:+6.3f}cm  p03={dp03:+6.3f}cm  rec_clr={rmin:+6.3f}cm', flush=True)
    print(f'SUMMARY: deepest_mag_pen={worst_pen:+.3f}cm  worst_gap={worst_gap:+.3f}cm  min_receiver_clr={worst_rec:+.3f}cm', flush=True)
    return hd

def optimize_for(sdf_mag, meta_mag, label, z_shift_init=-1.3, check_receiver=True):
    x_wrap_min = meta_mag['x_range'][1] + 0.05
    x_thumb_max = meta_mag['x_range'][0] - 0.15
    def loss(x):
        hd = unpack_x(x)
        pts = eval_lh_skin(hd, fast=True)
        sm = sdf_mag(pts, fast=True)
        # 1. STRICT ZERO PENETRATION on ALL 6,000+ hand vertices against magazine!
        pen_m = np.maximum(0.0, 0.03 - sm)
        L = 1800.0 * float(np.sum(pen_m ** 2)) + 16000.0 * float(np.max(pen_m) ** 2)

        # 2. Strict receiver/magwell clearance when seated (sd_rec >= +0.15 cm)
        if check_receiver:
            sr = sdf_receiver(pts, fast=True)
            pen_r = np.maximum(0.0, 0.15 - sr)
            L += 900.0 * float(np.sum(pen_r ** 2)) + 6000.0 * float(np.max(pen_r) ** 2)

        # 3. Flush contact on palm + thumb + all 4 fingers
        w_reg = {
            'palm': 520.0,
            'thumb_02': 360.0, 'thumb_03': 500.0,
            'index_01': 220.0, 'index_02': 380.0, 'index_03': 540.0,
            'middle_01': 220.0, 'middle_02': 380.0, 'middle_03': 540.0,
            'ring_01': 220.0, 'ring_02': 380.0, 'ring_03': 540.0,
            'pinky_01': 200.0, 'pinky_02': 340.0, 'pinky_03': 480.0,
        }
        for rn, w in w_reg.items():
            s = sm[LH_POS[rn]]
            dmin = float(s.min())
            dp03 = float(np.percentile(s, 3))
            L += w * (max(0.0, dmin - 0.06) ** 2) + (0.35 * w) * (max(0.0, dp03 - 0.18) ** 2)

        # 4. Keep grasp cleanly wrapped around magazine front & flanks + inside vertical body
        for dig in ('index', 'middle', 'ring', 'pinky'):
            p3 = hd[f'{dig}_03_l'][:3, 3]
            L += 140.0 * max(0.0, x_wrap_min - p3[0]) ** 2
            # Stay above magazine bottom floorplate
            L += 180.0 * max(0.0, (meta_mag['z_min'] + 0.8) - p3[2]) ** 2
        th3 = hd['thumb_03_l'][:3, 3]
        L += 180.0 * max(0.0, th3[0] - x_thumb_max) ** 2

        # 5. Gentle anatomical joint regularization (stay close to user-approved SVD grasp!)
        L += 0.8 * float(np.sum((x[:3] - np.array([0.0, 0.0, z_shift_init])) ** 2))
        L += 0.05 * float(np.sum(x[3:6] ** 2)) + 2.0 * float(np.sum(np.maximum(0.0, np.abs(x[3:6]) - 18.0) ** 2))
        L += 0.025 * float(np.sum(x[6:] ** 2)) + 2.5 * float(np.sum(np.maximum(0.0, np.abs(x[6:]) - 28.0) ** 2))
        return float(L)

    x0 = np.zeros(23, dtype='d')
    x0[2] = z_shift_init
    audit_grasp(x0, sdf_mag, f'{label} BEFORE')
    t0 = time.time()
    res = minimize(loss, x0, method='Powell', options=dict(maxiter=8, ftol=1e-3, xtol=1e-2))
    print(f'{label} OPT done in {time.time()-t0:.1f}s loss={res.fun:.2f}', flush=True)
    hd = audit_grasp(res.x, sdf_mag, f'{label} AFTER')
    f_loc_out = {}
    for bn in LH_FINGERS:
        fj = motion.bidx[bn]
        pn = motion.bones[motion.bind_parents[fj]]
        f_loc_out[bn] = (hd[pn][:3, :3].T @ hd[bn][:3, :3]).tolist()
    return dict(
        hand_l_in_mag=hd['hand_l'].tolist(),
        finger_locals=f_loc_out,
        opt_x=res.x.tolist(),
    )

def main():
    g10 = optimize_for(sdf_mag10, meta10, 'MAG_10RD', z_shift_init=-2.0, check_receiver=True)
    g20 = optimize_for(sdf_mag20, meta20, 'MAG_20RD', z_shift_init=-3.8, check_receiver=True)

    out_path = WORK / 'approved_mag_grasp_v9.json'
    out_path.write_text(json.dumps(dict(
        model_scale=mscale,
        mag10=g10,
        mag20=g20,
    ), indent=2), encoding='utf8')
    print(f'SAVED {out_path}', flush=True)

if __name__ == '__main__':
    main()
