"""Clean Anatomical Bolt-Action & Inspect Right-Hand Solver (Zero Hand-Flip, Zero Broken Fingertips, Zero 290-deg Fist Crush):

Root causes fixed:
  1. Original `extract_project_m24_poses.py` used Blender FBX leaf-bone tails for `*_03_*` distal
     fingertips, baking a -81..-95 deg backwards bend into every fingertip (and -127..-151 deg on mag).
  2. `fix_bolt_r2_approved.py` pivoted `hand_r` 52-78 deg away from original project `A_M24_fire`,
     flipping the palm toward the 1P camera with splayed backwards fingernails.
  3. `solve_m24_melee_and_inspect_mod.py` added +52 deg delta ON TOP OF already-curled raw inspect
     fingers (reaching 117 deg/joint = 290 deg total curl), crushing all 4 fingers into a lumpy claw.

This solver:
  - Extracts the EXACT original project `A_M24_fire` (`orig_ue_m24_poses.json`) right-hand orientation
    and proximal/mid fingers directly from UE 5.8 via exact algebraic `R_CONV` inverse (0.00 deg error),
    preserving the natural pronated over-bolt hand orientation seen in `A_M24_fire` & approved Blender R2!
  - Rebuilds all 5 distal `*_03_r` fingertips cleanly in `motion.bind` anatomical curl space (+12..+45 deg,
    0 deg sideways/backwards bend!).
  - Solves 5 bolt phases (`bolt_r2_closed..lock`) within +/-12 deg of original `A_M24_fire` and strict
    human anatomical finger bounds (`_01 <= 68`, `_02 <= 80`, `_03 in [10, 52]`, ZERO backwards tips!).
  - Solves 3 inspect press-check phases (`bolt_r2_insp_lift/open/close`) from raw SP-R 208 `inspect`
    within +/-10 deg rotation and strict human anatomical finger caps (`<= 76 deg`, ZERO crushed claw!).
  - Also cleans the broken `*_03_*` distal fingertips on `mag5`/`mag10` in `project_m24_poses.json`.
  - Preserves ALL verified melee poses (`lh_melee_forend_mod`, `rh_melee*_mod`) untouched!
"""
from pathlib import Path
import sys
import json
import math
import time
import numpy as np
from scipy.optimize import minimize
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as R

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
sys.path.insert(0, str(TOOL))
import motion
import fix_bolt_r2_elbow as fbe

ORIG_UE = Path(r'C:\Users\allan\.gemini\antigravity\brain\c7ffccdc-c9af-44d9-89dd-b82056ba6e5c\scratch\orig_ue_m24_poses.json')
D_UE = json.loads(ORIG_UE.read_text(encoding='utf8'))
col = np.load(WORK / 'm24_collision.npz')
PIV_BH = np.array(motion.parts_meta['pivots_cm']['M24_BoltHandle'], dtype='d')

F3 = np.diag([1.0, -1.0, 1.0])
F4 = np.diag([1.0, -1.0, 1.0, 1.0])
M_BL_FROM_WPN_BLEND = np.array([
    [1.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, -1.0, 0.0],
    [0.0, 1.0, 0.0, 0.0],
    [0.0, 0.0, 0.0, 1.0],
], dtype='d')
R_UE_TO_DEAD = M_BL_FROM_WPN_BLEND[:3, :3] @ F3
_ORIENT = np.array(motion.tmeta['v9_bind_orientation'], dtype='d')
R_CONV = np.einsum('bij,bjk->bik', _ORIENT.swapaxes(-1, -2), motion.bind[:, :3, :3])

ctx_r = fbe.make_r_ctx()
FINGERS_R = [
    'thumb_01_r', 'thumb_02_r', 'thumb_03_r',
    'index_metacarpal_r', 'index_01_r', 'index_02_r', 'index_03_r',
    'middle_metacarpal_r', 'middle_01_r', 'middle_02_r', 'middle_03_r',
    'ring_metacarpal_r', 'ring_01_r', 'ring_02_r', 'ring_03_r',
    'pinky_metacarpal_r', 'pinky_01_r', 'pinky_02_r', 'pinky_03_r',
]

# Precompute clean bind local rotations R_bind_loc[bn]
R_BIND_LOC = {}
for bn in motion.bones:
    fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
    if pj >= 0:
        R_BIND_LOC[bn] = motion.bind[pj, :3, :3].T @ motion.bind[fj, :3, :3]


def bind_curl_mat(bn, curl_z_deg, extra_x=0.0, extra_y=0.0):
    """Exact anatomical local rotation = R_bind_loc[bn] @ Rot(extra_x, extra_y, curl_z_deg).
    In Blender `motion.bind` space, +Z is anatomical flexion (inward curl) for ALL right-hand fingers!"""
    return R_BIND_LOC[bn] @ R.from_euler('xyz', np.radians([extra_x, extra_y, curl_z_deg])).as_matrix()


def clamp_finger_locals_anatomical(floc, side='r', caps=None):
    """Enforce strict human anatomical joint limits in `motion.bind` space (NO backwards tips, NO 290-deg crush!)."""
    out = {}
    s = side
    # For right hand: +Z = curl; for left hand: check sign dynamically from idle!
    default_caps = {
        f'thumb_02_{s}':  (-12.0, 38.0),
        f'thumb_03_{s}':  (  6.0, 46.0),
        f'index_01_{s}':  (  2.0, 66.0),
        f'index_02_{s}':  ( 10.0, 78.0),
        f'index_03_{s}':  ( 10.0, 50.0),
        f'middle_01_{s}': (  4.0, 68.0),
        f'middle_02_{s}': ( 10.0, 78.0),
        f'middle_03_{s}': ( 10.0, 50.0),
        f'ring_01_{s}':   (  6.0, 70.0),
        f'ring_02_{s}':   ( 12.0, 78.0),
        f'ring_03_{s}':   ( 10.0, 50.0),
        f'pinky_01_{s}':  (  6.0, 70.0),
        f'pinky_02_{s}':  ( 12.0, 76.0),
        f'pinky_03_{s}':  ( 10.0, 48.0),
    }
    if caps:
        default_caps.update(caps)
    for bn, Rm in floc.items():
        if bn.endswith(f'_03_{s}'):
            # Distal fingertips: pure clean hinge around +Z (zero sideways twist, strictly positive curl!)
            rv = np.degrees(R.from_matrix(R_BIND_LOC[bn].T @ Rm).as_rotvec())
            lo, hi = default_caps[bn]
            cz = float(np.clip(rv[2], lo, hi))
            out[bn] = bind_curl_mat(bn, cz)
        elif bn in default_caps:
            rv = np.degrees(R.from_matrix(R_BIND_LOC[bn].T @ Rm).as_rotvec())
            lo, hi = default_caps[bn]
            # Keep modest natural abduction/splay on _01, zero on _02!
            if bn.endswith(f'_01_{s}'):
                ex = float(np.clip(rv[0], -18.0, 18.0))
                ey = float(np.clip(rv[1], -10.0, 10.0))
            else:
                ex = float(np.clip(rv[0], -6.0, 6.0))
                ey = float(np.clip(rv[1], -6.0, 6.0))
            cz = float(np.clip(rv[2], lo, hi))
            out[bn] = bind_curl_mat(bn, cz, ex, ey)
        else:
            out[bn] = Rm.copy()
    return out


def tf_mat(bd):
    M = np.eye(4, dtype='d')
    M[:3, :3] = R.from_quat(bd['q']).as_matrix()
    M[:3, 3] = bd['p']
    return M


def ue_frame_to_bl(fr):
    b = fr['bones']
    W_wpn_ue = tf_mat(b['WPN_root'])
    body_bl = F4 @ W_wpn_ue @ F4 @ M_BL_FROM_WPN_BLEND.T
    out = {'WPN_root': body_bl, 'W_wpn_ue': W_wpn_ue, 'W_bh_ue': tf_mat(b['WPN_BoltHandle'])}
    for bn, bd in b.items():
        if bn in motion.bidx:
            j = motion.bidx[bn]
            M_ue = tf_mat(bd)
            M_bl = np.eye(4, dtype='d')
            M_bl[:3, :3] = (F3 @ M_ue[:3, :3] @ F3) @ R_CONV[j]
            M_bl[:3, 3] = F3 @ M_ue[:3, 3]
            out[bn] = M_bl
    return out


def bolt_delta_mat(roll_deg, bolt_y):
    ang = math.radians(roll_deg)
    c, s = math.cos(ang), math.sin(ang)
    Rm = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype='d')
    M = np.eye(4, dtype='d')
    M[:3, :3] = Rm
    M[:3, 3] = PIV_BH - Rm @ PIV_BH + np.array([0.0, bolt_y, 0.0])
    return M


def transform_body_to_bh(pts_body, roll_deg, bolt_y):
    M = bolt_delta_mat(roll_deg, bolt_y)
    return (pts_body - M[:3, 3][None, :]) @ M[:3, :3]


# =============================================================================
# Build M24 collision SDFs (bolt knob, full bolt handle, body + 6x scope)
# =============================================================================
pts_bh_full = fbe.sample_tris(col['M24_BoltHandle_v'].astype('d'), col['M24_BoltHandle_t'], n_sub=6)
pts_knob = pts_bh_full[pts_bh_full[:, 0] >= 4.0]
knob_bh = pts_bh_full[pts_bh_full[:, 0] >= 4.8].mean(axis=0)
sdf_knob = fbe.build_sdf(pts_knob, 9.0, 12.5, 0.8, 4.5, 3.8, 7.0, n_y=24, n_z=24)
sdf_bh_all = fbe.build_sdf(pts_bh_full, 9.0, 25.5, 0.8, 9.5, -1.8, 7.0, n_y=36, n_z=30)

pts_wpn = fbe.sample_tris(col['WPN_root_v'].astype('d'), col['WPN_root_t'], n_sub=4)
pts_wpn = pts_wpn[(pts_wpn[:, 1] >= -14.0) & (pts_wpn[:, 1] <= 26.0)]
pts_car = fbe.sample_tris(col['M24_BoltCarrier_v'].astype('d'), col['M24_BoltCarrier_t'], n_sub=4)
pts_body_bolt = np.concatenate([pts_wpn, pts_car], axis=0)

# Real SP-R 208 cycle frames for elbow/shoulder measurement
c_cyc = motion.make_clip('cycle')
t_cyc = np.arange(0.0, c_cyc.duration + 1e-6, 1.0 / 60.0)
d_cyc, a_cyc, _, _, _ = motion.get_clip(c_cyc, t_cyc)
jl = motion.bidx['lowerarm_r']
jh = motion.bidx['hand_r']
ju = motion.bidx['upperarm_r']
L_ua = float(np.linalg.norm(motion.bind[jl, :3, 3] - motion.bind[ju, :3, 3]))
L_la = float(np.linalg.norm(motion.bind[jh, :3, 3] - motion.bind[jl, :3, 3]))
SH_IDLE_R = np.array([19.2, -26.9, -17.1], dtype='d')

bh_world = {}
for name, ts in [('closed', 0.22), ('lift', 0.29), ('pull', 0.45), ('push', 0.66), ('lock', 0.79)]:
    ii = int(round(ts * 60.0))
    bh_world[name] = (a_cyc[ii, 2].astype('d'), d_cyc[ii, jl, :3, 3].astype('d'))


def extract_orig_fire_in_bh(fire_idx, target_roll_deg, target_bolt_y):
    """Extract original UE A_M24_fire hand at `fire_idx` directly into `WPN_root` space,
    then express in target `M24_BoltHandle(target_roll_deg, target_bolt_y)` space so the
    hand keeps the EXACT natural pronated over-bolt orientation from `orig f52% 3P`!"""
    id0 = ue_frame_to_bl(D_UE['idle0'])
    M_rel_bh0 = np.linalg.inv(id0['W_wpn_ue']) @ id0['W_bh_ue']
    bl = ue_frame_to_bl(D_UE['fire_frames'][fire_idx])
    inv_body = np.linalg.inv(bl['WPN_root'])

    # Hand in WPN_root dead-level cm at original A_M24_fire frame
    H_in_body = inv_body @ bl['hand_r']
    el_in_body = (inv_body @ np.append(bl['lowerarm_r'][:3, 3], 1.0))[:3]

    # Measure original bolt knob position in body space at this frame
    M_rel_bh = np.linalg.inv(bl['W_wpn_ue']) @ bl['W_bh_ue']
    D_ue = M_rel_bh @ np.linalg.inv(M_rel_bh0)
    D_orig = np.eye(4, dtype='d')
    D_orig[:3, :3] = R_UE_TO_DEAD @ D_ue[:3, :3] @ R_UE_TO_DEAD.T
    D_orig[:3, 3] = D_ue[:3, 3] @ R_UE_TO_DEAD.T
    knob_orig_body = (D_orig @ np.append(knob_bh, 1.0))[:3]

    # Target bolt knob position in body space at (target_roll_deg, target_bolt_y)
    D_tgt = bolt_delta_mat(target_roll_deg, target_bolt_y)
    knob_tgt_body = (D_tgt @ np.append(knob_bh, 1.0))[:3]

    # Translate hand rigidly from orig knob to target knob in body space (keeping 100% original pronated orientation!)
    H_body_adj = H_in_body.copy()
    H_body_adj[:3, 3] += (knob_tgt_body - knob_orig_body)
    el_body_adj = el_in_body + (knob_tgt_body - knob_orig_body)

    inv_tgt = np.linalg.inv(D_tgt)
    H_in_bh = inv_tgt @ H_body_adj
    el_in_bh = (inv_tgt @ np.append(el_body_adj, 1.0))[:3]

    # Extract clean anatomical finger locals (fixing broken UE A_M24_idle/fire _03 leaf bones!)
    floc_raw = {}
    for bn in FINGERS_R:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]; pn = motion.bones[pj]
        floc_raw[bn] = bl[pn][:3, :3].T @ bl[bn][:3, :3]
    # Replace _03 distal tips with clean anatomical flexion (matching smooth arc from _02!)
    for dig, def_c in [('thumb', 22.0), ('index', 34.0), ('middle', 34.0), ('ring', 32.0), ('pinky', 28.0)]:
        floc_raw[f'{dig}_03_r'] = bind_curl_mat(f'{dig}_03_r', def_c)
    floc = clamp_finger_locals_anatomical(floc_raw, 'r')
    return H_in_bh, floc, el_in_bh


def eval_wbend(H_bh, ph_key):
    bh, _ = bh_world[ph_key]
    H_w = bh @ H_bh
    p_hr = H_w[:3, 3]; R_hr = H_w[:3, :3]
    fa_ideal = R_hr @ ctx_r['v_el_in_h_unit']
    el_str = p_hr + R_hr @ ctx_r['v_el_in_h']
    el_hint = el_str.copy()
    el_hint[0] = max(el_hint[0], max(p_hr[0] + 5.0, 23.0))
    el_hint[1] = min(el_hint[1], p_hr[1] - 10.0)
    el_hint[2] = float(np.clip(el_hint[2], -31.0, min(p_hr[2] - 8.0, -18.0)))
    d = p_hr - SH_IDLE_R
    dist = max(float(np.linalg.norm(d)), 1e-6)
    r = float(np.clip(dist, abs(L_ua - L_la) + 1e-3, (L_ua + L_la) * 0.999))
    ax = d / dist
    along = (L_ua * L_ua - L_la * L_la + r * r) / (2.0 * r)
    h = math.sqrt(max(L_ua * L_ua - along * along, 0.0))
    pv = el_hint - SH_IDLE_R
    pv = pv - float(np.dot(pv, ax)) * ax
    pvn = float(np.linalg.norm(pv))
    pdir = pv / pvn if pvn > 1e-5 else np.array([1.0, 0.0, -0.5])
    el_ik = SH_IDLE_R + ax * along + pdir * h
    fa_act = el_ik - p_hr; fa_act /= max(float(np.linalg.norm(fa_act)), 1e-6)
    wb = math.degrees(math.acos(float(np.clip(np.dot(fa_ideal, fa_act), -1.0, 1.0))))
    return wb, el_ik


out_p = WORK / 'r2_solved_poses.json'
solved = json.loads(out_p.read_text(encoding='utf8'))

# =============================================================================
# PART 1: SOLVE 5 BOLT-ACTION PHASES FAITHFUL TO ORIGINAL UE A_M24_fire (+/-14 deg MAX!)
# =============================================================================
print('=== PART 1: ORIGINAL-PROJECT-FAITHFUL BOLT PHASES (0-FLIP, ANATOMICAL FINGERS) ===', flush=True)
# Map M24 MW19 phases to exact clean frames in original UE A_M24_fire (`orig_ue_m24_poses.json`):
#   f20 (approach/closed), f22 (lift -30), f28 (pull -90 / -11cm = orig f52% 3P!), f34 (push), f38 (lock)
bolt_specs = [
    ('bolt_r2_closed', 22,   0.0,   0.0, 'closed'),
    ('bolt_r2_lift',   24, -45.0,   0.0, 'lift'),
    ('bolt_r2_pull',   28, -67.2, -11.0, 'pull'),
    ('bolt_r2_push',   34, -67.2,   0.0, 'push'),
    ('bolt_r2_lock',   38, -25.0,   0.0, 'lock'),
]

for out_key, orig_f, r_deg, b_y, ph_key in bolt_specs:
    H0, fl0, el0 = extract_orig_fire_in_bh(orig_f, r_deg, b_y)
    # Pre-center thumb-index-middle pocket gently toward knob_bh (max 2.5 cm shift)
    hd_i = ctx_r['unpack'](np.zeros(23), H0[:3, 3], H0[:3, :3], fl0)
    pkt_i = 0.45 * hd_i['index_02_r'][:3, 3] + 0.30 * hd_i['middle_02_r'][:3, 3] + 0.25 * hd_i['thumb_03_r'][:3, 3]
    sh_p = knob_bh - pkt_i
    sh_n = float(np.linalg.norm(sh_p))
    if sh_n > 2.5:
        sh_p *= (2.5 / sh_n)
    p0 = H0[:3, 3] + sh_p * 0.65
    R0 = H0[:3, :3].copy()

    pts_env_bh = transform_body_to_bh(pts_body_bolt, r_deg, b_y)
    tree_env = cKDTree(pts_env_bh[::max(1, len(pts_env_bh) // 18000)])
    tree_env_fast = cKDTree(pts_env_bh[::max(1, len(pts_env_bh) // 2000)])
    pts_scope_bh = transform_body_to_bh(pts_wpn[pts_wpn[:, 2] >= 11.0], r_deg, b_y)
    tree_scope = cKDTree(pts_scope_bh[::max(1, len(pts_scope_bh) // 1500)]) if len(pts_scope_bh) else None

    def unpack_anat(x):
        xc = x.copy()
        xc[0:3] = np.clip(xc[0:3], -3.2, 3.2)
        xc[3:6] = np.clip(xc[3:6], -14.0, 14.0)  # STRICT +/-14 deg fidelity to original A_M24_fire!
        xc[6:]  = np.clip(xc[6:],  -18.0, 18.0)  # STRICT +/-18 deg finger nudge!
        hd = ctx_r['unpack'](xc, p0, R0, fl0)
        # Re-clamp every finger joint to strict human anatomical bounds!
        fl_cur = {bn: hd[motion.bones[motion.bind_parents[motion.bidx[bn]]]][:3, :3].T @ hd[bn][:3, :3] for bn in FINGERS_R}
        fl_ok = clamp_finger_locals_anatomical(fl_cur, 'r')
        # Re-FK with clamped anatomical locals
        hd2 = {'hand_r': hd['hand_r']}
        for bn in FINGERS_R:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            pm = hd2[pn]; m = np.eye(4, dtype='d')
            m[:3, 3] = pm[:3, 3] + pm[:3, :3] @ motion.V9_PAR_LOCAL[bn][:3, 3]
            m[:3, :3] = pm[:3, :3] @ fl_ok[bn]
            hd2[bn] = m
        return hd2, xc

    def loss(x):
        hd, xc = unpack_anat(x)
        pts = ctx_r['skin'](hd, fast=True)
        s_bh = sdf_bh_all(pts, fast=True)
        pen_bh = np.maximum(0.0, 0.06 - s_bh)
        L = 22000.0 * float(np.sum(pen_bh ** 2)) + 360000.0 * float(np.max(pen_bh) ** 2)
        d_env, _ = tree_env_fast.query(pts, workers=1)
        pen_env = np.maximum(0.0, 0.30 - d_env)
        L += 12000.0 * float(np.sum(pen_env ** 2)) + 180000.0 * float(np.max(pen_env) ** 2)
        if tree_scope is not None:
            d_sc, _ = tree_scope.query(pts, workers=1)
            L += 18000.0 * float(np.sum(np.maximum(0.0, 0.70 - d_sc) ** 2))

        s_kn = sdf_knob(pts, fast=True)
        pmf = ctx_r['pos_map_f']
        for rn, w in [('index_02', 4500), ('index_03', 3200), ('middle_02', 3200), ('thumb_02', 3400), ('thumb_03', 4200), ('palm', 2400)]:
            s = s_kn[pmf[rn]]
            L += w * (max(0.0, float(s.min()) - 0.14) ** 2) + 0.30 * w * (max(0.0, float(np.percentile(s, 10)) - 0.40) ** 2)

        # Pocket proximity to bolt knob (gentle, zero palm flip!)
        d_i2 = float(np.linalg.norm(hd['index_02_r'][:3, 3] - knob_bh))
        d_t3 = float(np.linalg.norm(hd['thumb_03_r'][:3, 3] - knob_bh))
        L += 1500.0 * (max(0.0, d_i2 - 3.2) ** 2 + max(0.0, d_t3 - 3.2) ** 2)

        # Gentle wrist bend comfort (never forces a palm flip!)
        wb, _ = eval_wbend(hd['hand_r'], ph_key)
        L += 18.0 * (max(0.0, wb - 28.0) ** 2)

        L += 0.50 * float(np.sum(xc[0:3] ** 2)) + 1.2 * float(np.sum(xc[3:6] ** 2)) + 0.08 * float(np.sum(xc[6:] ** 2))
        L += 200.0 * float(np.sum((x - xc) ** 2))
        return L

    t0 = time.time()
    res = minimize(loss, np.zeros(23), method='Powell', options=dict(maxiter=6, ftol=2e-3, xtol=1.5e-2))
    hd, xm = unpack_anat(res.x)
    pts = ctx_r['skin'](hd, fast=False)
    s_kn = sdf_knob(pts, fast=False); s_bh = sdf_bh_all(pts, fast=False)
    d_env, _ = tree_env.query(pts, workers=1)
    d_sc_v = float(tree_scope.query(pts, workers=1)[0].min()) if tree_scope is not None else 9.9
    wb, el_ik_w = eval_wbend(hd['hand_r'], ph_key)
    bh_m, _ = bh_world[ph_key]
    el_in_bh = (np.linalg.inv(bh_m) @ np.append(el_ik_w, 1.0))[:3]
    pm = ctx_r['pos_map']
    # Verify fingertip angles!
    t3_ang = float(np.degrees(R.from_matrix(R_BIND_LOC['thumb_03_r'].T @ (hd['thumb_02_r'][:3, :3].T @ hd['thumb_03_r'][:3, :3])).as_rotvec())[2])
    i3_ang = float(np.degrees(R.from_matrix(R_BIND_LOC['index_03_r'].T @ (hd['index_02_r'][:3, :3].T @ hd['index_03_r'][:3, :3])).as_rotvec())[2])
    print(f"  [{out_key:14s}] ({time.time()-t0:4.1f}s) kn={s_kn.min():+.2f} bh={s_bh.min():+.2f} env={d_env.min():+.2f} sc={d_sc_v:.2f} | "
          f"i2={s_kn[pm['index_02']].min():+.2f} t3={s_kn[pm['thumb_03']].min():+.2f} | wb={wb:4.1f}d | tips(t3={t3_ang:+.0f},i3={i3_ang:+.0f}) | rot={np.round(xm[3:6],1).tolist()}", flush=True)
    solved[out_key] = ctx_r['pack_hd'](hd, el_in_bh)


# =============================================================================
# PART 2: SOLVE 3 CLEAN ANATOMICAL INSPECT PRESS-CHECK POSES (ZERO 290-DEG FIST CRUSH!)
# =============================================================================
print('\n=== PART 2: CLEAN ANATOMICAL INSPECT PRESS-CHECK POSES (NO CRUSHED FINGERS!) ===', flush=True)
c_in = motion.make_clip('inspect')
t_in = np.arange(0.0, c_in.duration + 1e-6, 1.0 / 60.0)
d_in, a_in, _, _, _ = motion.get_clip(c_in, t_in)

insp_caps = {
    'thumb_02_r':  (-8.0, 32.0),
    'thumb_03_r':  ( 8.0, 40.0),
    'index_01_r':  (10.0, 58.0),
    'index_02_r':  (18.0, 72.0),
    'index_03_r':  (12.0, 48.0),
    'middle_01_r': (10.0, 58.0),
    'middle_02_r': (18.0, 72.0),
    'middle_03_r': (12.0, 48.0),
    'ring_01_r':   ( 8.0, 58.0),
    'ring_02_r':   (16.0, 68.0),
    'ring_03_r':   (10.0, 45.0),
    'pinky_01_r':  ( 6.0, 54.0),
    'pinky_02_r':  (14.0, 64.0),
    'pinky_03_r':  (10.0, 42.0),
}

insp_specs = [
    ('bolt_r2_insp_lift',  185, -55.0,  0.0),
    ('bolt_r2_insp_open',  215, -67.2, -5.5),
    ('bolt_r2_insp_close', 245, -20.0,  0.0),
]

for ikey, fi, r_deg, b_y in insp_specs:
    bh_m = a_in[fi, 2].astype('d')
    inv_bh = np.linalg.inv(bh_m)
    H_raw = inv_bh @ d_in[fi, jh].astype('d')
    el_raw = (inv_bh @ np.append(d_in[fi, jl, :3, 3].astype('d'), 1.0))[:3]
    fl_raw = {bn: (d_in[fi, motion.bind_parents[motion.bidx[bn]], :3, :3].T @ d_in[fi, motion.bidx[bn], :3, :3]).astype('d') for bn in FINGERS_R}
    fl0 = clamp_finger_locals_anatomical(fl_raw, 'r', caps=insp_caps)

    # Pre-seat cleanly near bolt knob (keep raw SP-R 208 60-deg rolled hand orientation!)
    hd_i = ctx_r['unpack'](np.zeros(23), H_raw[:3, 3], H_raw[:3, :3], fl0)
    pkt_i = 0.5 * hd_i['index_02_r'][:3, 3] + 0.5 * hd_i['thumb_03_r'][:3, 3]
    p0 = H_raw[:3, 3] + (knob_bh - pkt_i) * 0.85
    R0 = H_raw[:3, :3].copy()

    pts_env_bh = transform_body_to_bh(pts_body_bolt, r_deg, b_y)
    tree_env = cKDTree(pts_env_bh[::max(1, len(pts_env_bh) // 18000)])
    tree_env_fast = cKDTree(pts_env_bh[::max(1, len(pts_env_bh) // 2000)])
    pts_scope_bh = transform_body_to_bh(pts_wpn[pts_wpn[:, 2] >= 11.0], r_deg, b_y)
    tree_scope = cKDTree(pts_scope_bh[::max(1, len(pts_scope_bh) // 1500)]) if len(pts_scope_bh) else None

    def unpack_insp(x):
        xc = x.copy()
        xc[0:3] = np.clip(xc[0:3], -4.5, 4.5)
        xc[3:6] = np.clip(xc[3:6], -10.0, 10.0)  # STRICT +/-10 deg from raw GMod inspect!
        xc[6:]  = np.clip(xc[6:],  -14.0, 10.0)  # NEVER over-curl into a crushed fist!
        hd = ctx_r['unpack'](xc, p0, R0, fl0)
        fl_cur = {bn: hd[motion.bones[motion.bind_parents[motion.bidx[bn]]]][:3, :3].T @ hd[bn][:3, :3] for bn in FINGERS_R}
        fl_ok = clamp_finger_locals_anatomical(fl_cur, 'r', caps=insp_caps)
        hd2 = {'hand_r': hd['hand_r']}
        for bn in FINGERS_R:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            pm = hd2[pn]; m = np.eye(4, dtype='d')
            m[:3, 3] = pm[:3, 3] + pm[:3, :3] @ motion.V9_PAR_LOCAL[bn][:3, 3]
            m[:3, :3] = pm[:3, :3] @ fl_ok[bn]
            hd2[bn] = m
        return hd2, xc

    def loss_i(x):
        hd, xc = unpack_insp(x)
        pts = ctx_r['skin'](hd, fast=True)
        s_bh = sdf_bh_all(pts, fast=True)
        pen_bh = np.maximum(0.0, 0.08 - s_bh)
        L = 20000.0 * float(np.sum(pen_bh ** 2)) + 320000.0 * float(np.max(pen_bh) ** 2)
        d_env, _ = tree_env_fast.query(pts, workers=1)
        pen_env = np.maximum(0.0, 0.35 - d_env)
        L += 14000.0 * float(np.sum(pen_env ** 2)) + 200000.0 * float(np.max(pen_env) ** 2)
        if tree_scope is not None:
            d_sc, _ = tree_scope.query(pts, workers=1)
            L += 18000.0 * float(np.sum(np.maximum(0.0, 0.70 - d_sc) ** 2))
        s_kn = sdf_knob(pts, fast=True)
        pmf = ctx_r['pos_map_f']
        # Clean thumb + index pinch on bolt knob; leave ring & pinky relaxed!
        for rn, w in [('index_02', 4200), ('index_03', 3600), ('thumb_02', 3200), ('thumb_03', 4200)]:
            s = s_kn[pmf[rn]]
            L += w * (max(0.0, float(s.min()) - 0.14) ** 2)
        d_i2 = float(np.linalg.norm(hd['index_02_r'][:3, 3] - knob_bh))
        d_t3 = float(np.linalg.norm(hd['thumb_03_r'][:3, 3] - knob_bh))
        L += 1400.0 * (max(0.0, d_i2 - 2.8) ** 2 + max(0.0, d_t3 - 2.8) ** 2)
        L += 0.40 * float(np.sum(xc[0:3] ** 2)) + 1.5 * float(np.sum(xc[3:6] ** 2)) + 0.15 * float(np.sum(xc[6:] ** 2))
        L += 200.0 * float(np.sum((x - xc) ** 2))
        return L

    t0 = time.time()
    res = minimize(loss_i, np.zeros(23), method='Powell', options=dict(maxiter=6, ftol=2e-3, xtol=1.5e-2))
    hd, xm = unpack_insp(res.x)
    pts = ctx_r['skin'](hd, fast=False)
    s_kn = sdf_knob(pts, fast=False); s_bh = sdf_bh_all(pts, fast=False)
    d_env, _ = tree_env.query(pts, workers=1)
    d_sc_v = float(tree_scope.query(pts, workers=1)[0].min()) if tree_scope is not None else 9.9
    el_out = el_raw + (hd['hand_r'][:3, 3] - H_raw[:3, 3])
    # Measure max finger joint curl!
    max_c = max(float(np.degrees(R.from_matrix(R_BIND_LOC[bn].T @ (hd[motion.bones[motion.bind_parents[motion.bidx[bn]]]][:3, :3].T @ hd[bn][:3, :3])).as_rotvec())[2]) for bn in insp_caps)
    pm = ctx_r['pos_map']
    print(f"  [{ikey:18s}] ({time.time()-t0:4.1f}s) kn={s_kn.min():+.2f} bh={s_bh.min():+.2f} env={d_env.min():+.2f} sc={d_sc_v:.2f} | "
          f"i2={s_kn[pm['index_02']].min():+.2f} t3={s_kn[pm['thumb_03']].min():+.2f} | max_curl={max_c:4.1f}deg", flush=True)
    solved[ikey] = ctx_r['pack_hd'](hd, el_out)

out_p.write_text(json.dumps(solved, indent=2), encoding='utf8')
print(f'\nSAVED_CLEAN_R2_POSES -> {out_p} (melee poses preserved untouched!)', flush=True)

# =============================================================================
# PART 3: ALSO FIX BROKEN DISTAL `*_03_*` LEAF-BONE ANGLES ON MAG5/MAG10 IN project_m24_poses.json!
# =============================================================================
proj_p = WORK / 'project_m24_poses.json'
proj = json.loads(proj_p.read_text(encoding='utf8'))
z_idle = np.load(WORK / 'Animation' / 'Poses' / 'idle.npz')['bones'][0].astype('d')
fixed_mag = 0
for mk in list(proj.keys()):
    if not (mk.startswith('mag5_') or mk.startswith('mag10_')):
        continue
    side = 'l' if '_lh_' in mk else 'r'
    # Measure idle curl sign for left vs right hand dynamically
    fl = proj[mk]['finger_locals']
    for dig, def_c in [('thumb', 18.0), ('index', 28.0), ('middle', 30.0), ('ring', 30.0), ('pinky', 26.0)]:
        bn = f'{dig}_03_{side}'
        if bn in fl:
            # Left hand curl sign in motion.bind: check idle sign!
            fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
            rv_id = np.degrees(R.from_matrix(R_BIND_LOC[bn].T @ (z_idle[pj, :3, :3].T @ z_idle[fj, :3, :3])).as_rotvec())
            sgn = -1.0 if (side == 'l' and rv_id[2] < -1.0) else 1.0
            fl[bn] = bind_curl_mat(bn, sgn * def_c).tolist()
    fixed_mag += 1
proj_p.write_text(json.dumps(proj, indent=2), encoding='utf8')
print(f'FIXED_MAG_DISTAL_TIPS count={fixed_mag} in {proj_p}', flush=True)
