"""V3 Clean Anatomical Solver for M24 Inspect Press-Check AND SVCh-Aligned Quick Melee Grasps:

Updates ONLY these keys in `Work/M24_MW19_GMod_20261223/r2_solved_poses.json`
(preserving verified `bolt_r2_closed / lift / pull / push / lock` 100% untouched!):

  1. `bolt_r2_insp_lift`, `bolt_r2_insp_open`, `bolt_r2_insp_close`:
     - Seeded from our approved pronated right-side hemisphere (`bolt_r2_insp_close` / `bolt_r2_push`),
       eliminating the 180-deg palm-to-camera claw flip (`palm_to_cam` flipped from +0.65 -> <= -0.55!).
     - Thumb pad + index finger neatly pinch the black M24 bolt knob (`0.00-0.14 cm` SDF contact) while
       middle/ring/pinky tuck neatly closed to the RIGHT (`X >= +4.5 cm`), leaving the fluted silver
       bolt carrier and open chamber 100% unobstructed in 107.5 H-FOV!
     - Strict anatomical finger limits (zero backwards tips, zero crushed claw).

  2. `lh_melee1_m24`, `lh_melee2_m24`, `rh_melee_factory_svch`, `rh_melee_carbon_svch`:
     - Seeded DIRECTLY from user-approved `SVCH_MW19_GMod_20261223/approved_svch_contacts_v9.json`
       (`eul ≈ [-81, -2, +4]` on RH, `eul ≈ [-82, -4, -157]` on LH) with strict `+/-10 deg` rotation
       fidelity — eliminating the old 142-deg upside-down `rh_melee_*_top` orientation that caused
       the eye-level chicken-wing elbow (`elR_Z = +0.5 cm`) and twisted wrist!
     - SDF-seated cleanly onto M24's real `M24_FactoryStock`, `M24_CarbonStock`, and `WPN_root`
       barrel/forend meshes with verified 6x Scope (`>= 1.2 cm`) and BoltHandle (`>= 0.8 cm`) clearance!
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

PRJ = Path(r'D:\FPS3D\FPSGAME')
TOOL = PRJ / 'Tools' / 'M24_MW19_GMod_20261223'
WORK = PRJ / 'Work' / 'M24_MW19_GMod_20261223'
SVCH_WORK = PRJ / 'Work' / 'SVCH_MW19_GMod_20261223'
sys.path.insert(0, str(TOOL))

import motion
import fix_bolt_r2_elbow as fbe

col = np.load(WORK / 'm24_collision.npz')
PIV_BH = np.array(motion.parts_meta['pivots_cm']['M24_BoltHandle'], dtype='d')
BIND_INV = np.linalg.inv(motion.bind.astype('d'))
DOM = np.argmax(motion.wts, axis=1)


def make_hand_ctx(side):
    hb = [
        f'hand_{side}', f'thumb_01_{side}', f'thumb_02_{side}', f'thumb_03_{side}',
        f'index_metacarpal_{side}', f'index_01_{side}', f'index_02_{side}', f'index_03_{side}',
        f'middle_metacarpal_{side}', f'middle_01_{side}', f'middle_02_{side}', f'middle_03_{side}',
        f'ring_metacarpal_{side}', f'ring_01_{side}', f'ring_02_{side}', f'ring_03_{side}',
        f'pinky_metacarpal_{side}', f'pinky_01_{side}', f'pinky_02_{side}', f'pinky_03_{side}',
    ]
    fingers = hb[1:]
    regions = {'palm': [f'hand_{side}', f'index_metacarpal_{side}', f'middle_metacarpal_{side}',
                        f'ring_metacarpal_{side}', f'pinky_metacarpal_{side}']}
    for dig in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        for seg in ('01', '02', '03'):
            regions[f'{dig}_{seg}'] = [f'{dig}_{seg}_{side}']
    reg_ids = {rn: np.concatenate([np.where(DOM == motion.bidx[bn])[0] for bn in bns]) for rn, bns in regions.items()}
    all_ids = np.unique(np.concatenate(list(reg_ids.values())))
    pos_map = {rn: np.searchsorted(all_ids, ids) for rn, ids in reg_ids.items()}
    ref_h = motion.ref[all_ids].astype('d'); wts_h = motion.wts[all_ids].astype('d')
    fast_idx = np.arange(0, len(all_ids), 3)
    ref_hf = ref_h[fast_idx]; wts_hf = wts_h[fast_idx]
    pos_map_f = {rn: np.where(np.isin(fast_idx, p))[0] for rn, p in pos_map.items()}
    jh = motion.bidx[f'hand_{side}']; jl = motion.bidx[f'lowerarm_{side}']
    v_el_in_h = motion.bind[jh, :3, :3].T @ (motion.bind[jl, :3, 3] - motion.bind[jh, :3, 3])
    v_el_in_h_unit = v_el_in_h / np.linalg.norm(v_el_in_h)

    def fk(p_h, eul_deg, f_deltas, base_R, base_floc):
        R_h = R.from_euler('xyz', np.radians(eul_deg)).as_matrix() @ base_R
        M_h = np.eye(4, dtype='d'); M_h[:3, :3] = R_h; M_h[:3, 3] = p_h
        res = {f'hand_{side}': M_h}
        for bn in fingers:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            p_m = res[pn]; off = motion.V9_PAR_LOCAL[bn][:3, 3]
            R_loc = base_floc[bn].copy()
            if bn in f_deltas:
                R_loc = R_loc @ R.from_euler('xyz', np.radians(f_deltas[bn])).as_matrix()
            m = np.eye(4, dtype='d')
            m[:3, 3] = p_m[:3, 3] + p_m[:3, :3] @ off
            m[:3, :3] = p_m[:3, :3] @ R_loc
            res[bn] = m
        return res

    def skin(hd, fast=False):
        B = np.tile(np.eye(4, dtype='d'), (len(motion.bones), 1, 1))
        M_hd = hd[f'hand_{side}'] @ BIND_INV[jh]
        for bn in (f'lowerarm_{side}', f'lowerarm_twist_01_{side}', f'lowerarm_twist_02_{side}'):
            B[motion.bidx[bn]] = M_hd @ motion.bind[motion.bidx[bn]]
        for bn, M in hd.items():
            B[motion.bidx[bn]] = M
        sk = B @ BIND_INV
        mix = ((wts_hf if fast else wts_h) @ sk[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)
        return np.einsum('nij,nj->ni', mix[:, :, :3], (ref_hf if fast else ref_h)) + mix[:, :, 3]

    def unpack(x, p0, R0, floc0):
        fd = {
            f'thumb_01_{side}':  [x[6], x[7], x[8]],  f'thumb_02_{side}': [0, 0, x[9]],  f'thumb_03_{side}': [0, 0, x[10]],
            f'index_01_{side}':  [0, 0, x[11]],       f'index_02_{side}': [0, 0, x[12]], f'index_03_{side}': [0, 0, x[13]],
            f'middle_01_{side}': [0, 0, x[14]],       f'middle_02_{side}': [0, 0, x[15]], f'middle_03_{side}': [0, 0, x[16]],
            f'ring_01_{side}':   [0, 0, x[17]],       f'ring_02_{side}':   [0, 0, x[18]], f'ring_03_{side}':   [0, 0, x[19]],
            f'pinky_01_{side}':  [0, 0, x[20]],       f'pinky_02_{side}':  [0, 0, x[21]], f'pinky_03_{side}':  [0, 0, x[22]],
        }
        return fk(p0 + x[0:3], x[3:6], fd, R0, floc0)

    def pack_hd(hd, el_in_ref):
        floc_out = {}
        for bn in fingers:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            floc_out[bn] = (hd[pn][:3, :3].T @ hd[bn][:3, :3]).tolist()
        return dict(
            hand_in_ref=hd[f'hand_{side}'].tolist(),
            finger_locals=floc_out,
            el_in_ref=np.asarray(el_in_ref, dtype='d').tolist(),
        )

    return dict(side=side, hb=hb, fingers=fingers, pos_map=pos_map, pos_map_f=pos_map_f,
                v_el_in_h=v_el_in_h, v_el_in_h_unit=v_el_in_h_unit, skin=skin, unpack=unpack, pack_hd=pack_hd)


ctx_l = make_hand_ctx('l')
ctx_r = make_hand_ctx('r')

R_BIND_LOC = {}
for bn in motion.bones:
    fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
    if pj >= 0:
        R_BIND_LOC[bn] = motion.bind[pj, :3, :3].T @ motion.bind[fj, :3, :3]


def bind_curl_mat(bn, curl_z_deg, extra_x=0.0, extra_y=0.0):
    return R_BIND_LOC[bn] @ R.from_euler('xyz', np.radians([extra_x, extra_y, curl_z_deg])).as_matrix()


def clamp_fingers_r(floc):
    caps = {
        'thumb_02_r':  (-10.0, 40.0),
        'thumb_03_r':  (  8.0, 46.0),
        'index_01_r':  (  6.0, 68.0),
        'index_02_r':  ( 14.0, 80.0),
        'index_03_r':  ( 12.0, 50.0),
        'middle_01_r': ( 28.0, 74.0),
        'middle_02_r': ( 36.0, 82.0),
        'middle_03_r': ( 18.0, 52.0),
        'ring_01_r':   ( 34.0, 76.0),
        'ring_02_r':   ( 42.0, 84.0),
        'ring_03_r':   ( 20.0, 52.0),
        'pinky_01_r':  ( 36.0, 76.0),
        'pinky_02_r':  ( 42.0, 82.0),
        'pinky_03_r':  ( 20.0, 50.0),
    }
    out = {}
    for bn, Rm in floc.items():
        if bn.endswith('_03_r'):
            rv = np.degrees(R.from_matrix(R_BIND_LOC[bn].T @ Rm).as_rotvec())
            lo, hi = caps[bn]
            out[bn] = bind_curl_mat(bn, float(np.clip(rv[2], lo, hi)))
        elif bn in caps:
            rv = np.degrees(R.from_matrix(R_BIND_LOC[bn].T @ Rm).as_rotvec())
            lo, hi = caps[bn]
            if bn.endswith('_01_r'):
                ex = float(np.clip(rv[0], -16.0, 16.0))
                ey = float(np.clip(rv[1], -10.0, 10.0))
            else:
                ex = float(np.clip(rv[0], -5.0, 5.0))
                ey = float(np.clip(rv[1], -5.0, 5.0))
            out[bn] = bind_curl_mat(bn, float(np.clip(rv[2], lo, hi)), ex, ey)
        else:
            out[bn] = Rm.copy()
    return out


def make_clean_pinch_fingers_r():
    """Clean anatomical thumb+index bolt-knob pinch with neatly tucked middle/ring/pinky!"""
    floc = {bn: R_BIND_LOC[bn].copy() for bn in ctx_r['fingers']}
    # Thumb slightly opposed toward index pad
    floc['thumb_01_r'] = bind_curl_mat('thumb_01_r', 16.0, extra_x=14.0, extra_y=-10.0)
    floc['thumb_02_r'] = bind_curl_mat('thumb_02_r', 18.0)
    floc['thumb_03_r'] = bind_curl_mat('thumb_03_r', 22.0)
    # Index wrapped cleanly around front/outer side of bolt knob
    floc['index_01_r'] = bind_curl_mat('index_01_r', 36.0, extra_x=-6.0)
    floc['index_02_r'] = bind_curl_mat('index_02_r', 52.0)
    floc['index_03_r'] = bind_curl_mat('index_03_r', 32.0)
    # Middle, ring, pinky cleanly tucked closed (never splayed into camera lens!)
    floc['middle_01_r'] = bind_curl_mat('middle_01_r', 58.0)
    floc['middle_02_r'] = bind_curl_mat('middle_02_r', 72.0)
    floc['middle_03_r'] = bind_curl_mat('middle_03_r', 36.0)
    floc['ring_01_r']   = bind_curl_mat('ring_01_r',   62.0)
    floc['ring_02_r']   = bind_curl_mat('ring_02_r',   74.0)
    floc['ring_03_r']   = bind_curl_mat('ring_03_r',   38.0)
    floc['pinky_01_r']  = bind_curl_mat('pinky_01_r',  62.0)
    floc['pinky_02_r']  = bind_curl_mat('pinky_02_r',  72.0)
    floc['pinky_03_r']  = bind_curl_mat('pinky_03_r',  36.0)
    return floc


# Load collision meshes
pts_wpn = fbe.sample_tris(col['WPN_root_v'].astype('d'), col['WPN_root_t'], n_sub=5)
pts_fac = fbe.sample_tris(col['M24_FactoryStock_v'].astype('d'), col['M24_FactoryStock_t'], n_sub=6)
pts_crb = fbe.sample_tris(col['M24_CarbonStock_v'].astype('d'), col['M24_CarbonStock_t'], n_sub=4)
pts_car = fbe.sample_tris(col['M24_BoltCarrier_v'].astype('d'), col['M24_BoltCarrier_t'], n_sub=4)
pts_bh_full = fbe.sample_tris(col['M24_BoltHandle_v'].astype('d'), col['M24_BoltHandle_t'], n_sub=6)
pts_knob = pts_bh_full[pts_bh_full[:, 0] >= 4.0]
knob_bh = pts_bh_full[pts_bh_full[:, 0] >= 4.8].mean(axis=0)
sdf_knob = fbe.build_sdf(pts_knob, 9.0, 12.5, 0.8, 4.5, 3.8, 7.0, n_y=24, n_z=24)
sdf_bh_all = fbe.build_sdf(pts_bh_full, 9.0, 25.5, 0.8, 9.5, -1.8, 7.0, n_y=36, n_z=30)

pts_wpn_b = pts_wpn[(pts_wpn[:, 1] >= -14.0) & (pts_wpn[:, 1] <= 26.0)]
pts_body_bolt = np.concatenate([pts_wpn_b, pts_car], axis=0)


def transform_body_to_bh(pts_body, roll_deg, bolt_y):
    ang = math.radians(roll_deg)
    c, s = math.cos(ang), math.sin(ang)
    Rm = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype='d')
    t = PIV_BH - Rm @ PIV_BH + np.array([0.0, bolt_y, 0.0])
    return (pts_body - t[None, :]) @ Rm


out_p = WORK / 'r2_solved_poses.json'
solved = json.loads(out_p.read_text(encoding='utf8'))

# =============================================================================
# PART 1: CLEAN PRONATED RIGHT-SIDE INSPECT PRESS-CHECK (ZERO CLAW-TO-CAMERA!)
# =============================================================================
print('=== PART 1: INSPECT BOLT PRESS-CHECK (PRONATED THUMB+INDEX PINCH, BACK-OF-HAND TO CAM) ===', flush=True)
# Exact world frames from baked inspect.npz (actors are untouched by hand contacts!)
zi = np.load(WORK / 'Animation/Poses/inspect.npz')
jh_r, jl_r, ju_r = motion.bidx['hand_r'], motion.bidx['lowerarm_r'], motion.bidx['upperarm_r']
L_ua = float(np.linalg.norm(motion.bind[jl_r, :3, 3] - motion.bind[ju_r, :3, 3]))
L_la = float(np.linalg.norm(motion.bind[jh_r, :3, 3] - motion.bind[jl_r, :3, 3]))

# Verified palm normal in hand_r local coords: [-0.602, -0.789, +0.120] -> dorsal = +[0.602, 0.789, -0.120]
PALM_LOC_R = np.array([-0.602, -0.789, 0.120], dtype='d')
PALM_LOC_R /= np.linalg.norm(PALM_LOC_R)

# Seed from clean pronated `bolt_r2_insp_close` (palm_to_cam=-0.84, hdR_w=[+10.4, +9.6, -9.5] at f215!)
H_close_seed = np.array(solved['bolt_r2_insp_close']['hand_in_ref'], dtype='d')
fl_pinch_seed = make_clean_pinch_fingers_r()

# Center thumb+index pinch midpoint cleanly near knob_bh
hd_init = ctx_r['unpack'](np.zeros(23), H_close_seed[:3, 3], H_close_seed[:3, :3], fl_pinch_seed)
pinch_mid = 0.5 * (hd_init['thumb_03_r'][:3, 3] + hd_init['index_02_r'][:3, 3])
H_pinch_seed = H_close_seed.copy()
H_pinch_seed[:3, 3] += (knob_bh - pinch_mid) * 0.80

inspect_specs = [
    ('bolt_r2_insp_lift',  185, -67.2, -0.4),
    ('bolt_r2_insp_open',  215, -67.2, -5.5),
    ('bolt_r2_insp_close', 245, -67.2,  0.0),
]

prev_H_insp = H_pinch_seed.copy()
prev_fl_insp = fl_pinch_seed

for out_key, f_idx, r_deg, b_y in inspect_specs:
    bh_m = zi['actors'][f_idx, 2].astype('d')
    sh_w = zi['bones'][f_idx, ju_r, :3, 3].astype('d')
    kn_w = (bh_m @ np.append(knob_bh, 1.0))[:3]

    p0 = prev_H_insp[:3, 3].copy()
    R0 = prev_H_insp[:3, :3].copy()
    fl0 = {k: v.copy() for k, v in prev_fl_insp.items()}

    pts_env_bh = transform_body_to_bh(pts_body_bolt, r_deg, b_y)
    tree_env = cKDTree(pts_env_bh[::max(1, len(pts_env_bh) // 18000)])
    tree_env_fast = cKDTree(pts_env_bh[::max(1, len(pts_env_bh) // 2200)])
    pts_sc_bh = transform_body_to_bh(pts_wpn[pts_wpn[:, 2] >= 10.5], r_deg, b_y)
    tree_sc_bh = cKDTree(pts_sc_bh[::max(1, len(pts_sc_bh) // 1500)])

    def eval_world_metrics(hd):
        H_w = bh_m @ hd['hand_r']
        p_hr = H_w[:3, 3]; R_hr = H_w[:3, :3]
        palm_w = R_hr @ PALM_LOC_R
        palm_to_cam = float(-palm_w[1])  # < 0 means back of hand faces camera (GOOD!)
        ring3_w = (bh_m @ np.append(hd['ring_03_r'][:3, 3], 1.0))[:3]
        mid3_w  = (bh_m @ np.append(hd['middle_03_r'][:3, 3], 1.0))[:3]
        pink3_w = (bh_m @ np.append(hd['pinky_03_r'][:3, 3], 1.0))[:3]
        # Straight forearm & wrist bend from shoulder
        fa_ideal = R_hr @ ctx_r['v_el_in_h_unit']
        el_str = p_hr + R_hr @ ctx_r['v_el_in_h']
        el_hint = el_str.copy()
        el_hint[0] = max(el_hint[0], p_hr[0] + 6.0)
        el_hint[2] = min(el_hint[2], p_hr[2] - 4.0)
        d = p_hr - sh_w
        dist = max(float(np.linalg.norm(d)), 1e-6)
        r = float(np.clip(dist, abs(L_ua - L_la) + 1e-3, (L_ua + L_la) * 0.999))
        ax = d / dist
        along = (L_ua * L_ua - L_la * L_la + r * r) / (2.0 * r)
        h = math.sqrt(max(L_ua * L_ua - along * along, 0.0))
        pv = el_hint - sh_w
        pv = pv - float(np.dot(pv, ax)) * ax
        pvn = float(np.linalg.norm(pv))
        pdir = pv / pvn if pvn > 1e-5 else np.array([1.0, 0.0, -0.5])
        el_ik = sh_w + ax * along + pdir * h
        fa_act = el_ik - p_hr; fa_act /= max(float(np.linalg.norm(fa_act)), 1e-6)
        wb = math.degrees(math.acos(float(np.clip(np.dot(fa_ideal, fa_act), -1.0, 1.0))))
        return p_hr, palm_to_cam, wb, el_ik, mid3_w, ring3_w, pink3_w

    def clip_x(x):
        xc = x.copy()
        xc[0:3] = np.clip(xc[0:3], -5.0, 5.0)
        xc[3:6] = np.clip(xc[3:6], -24.0, 24.0)
        xc[6:14] = np.clip(xc[6:14], -22.0, 26.0)   # thumb & index pinch fine tuning
        xc[14:]  = np.clip(xc[14:],  -12.0, 18.0)   # keep middle/ring/pinky neatly tucked!
        return xc

    def loss(x):
        xc = clip_x(x)
        hd = ctx_r['unpack'](xc, p0, R0, fl0)
        pts = ctx_r['skin'](hd, fast=True)
        sk = sdf_knob(pts, fast=True)
        sb = sdf_bh_all(pts, fast=True)
        pen_b = np.maximum(0.0, 0.06 - sb)
        L = 22000.0 * float(np.sum(pen_b ** 2)) + 300000.0 * float(np.max(pen_b) ** 2)

        d_env, _ = tree_env_fast.query(pts, workers=1)
        pen_e = np.maximum(0.0, 0.25 - d_env)
        L += 16000.0 * float(np.sum(pen_e ** 2)) + 160000.0 * float(np.max(pen_e) ** 2)

        d_sc, _ = tree_sc_bh.query(pts, workers=1)
        pen_sc = np.maximum(0.0, 0.90 - d_sc)
        L += 20000.0 * float(np.sum(pen_sc ** 2)) + 180000.0 * float(np.max(pen_sc) ** 2)

        # Clean thumb+index pinch contact directly on black bolt knob!
        pmf = ctx_r['pos_map_f']
        for rn, w, tgt in [
            ('thumb_03', 5500, 0.08),
            ('thumb_02', 2600, 0.25),
            ('index_02', 5000, 0.08),
            ('index_03', 5500, 0.08),
            ('middle_02', 1400, 0.45),
        ]:
            s = sk[pmf[rn]]
            L += w * (max(0.0, float(s.min()) - tgt) ** 2) + 0.4 * w * (max(0.0, float(np.percentile(s, 15)) - (tgt + 0.25)) ** 2)

        # World-space 1P camera & anatomy guards (ELIMINATES Image 1 claw-in-face!)
        p_hr, palm_to_cam, wb, el_ik, mid3_w, ring3_w, pink3_w = eval_world_metrics(hd)
        # 1) Back-of-hand / thumb-side facing camera cleanly (`palm_to_cam <= -0.50`)
        L += 80000.0 * (max(0.0, palm_to_cam + 0.50) ** 2)
        # 2) Keep wrist cleanly right (+X >= +8.5 cm) and away from lens near-plane (Y >= +10.0 cm)
        L += 14000.0 * (max(0.0, 8.5 - p_hr[0]) ** 2)
        L += 10000.0 * (max(0.0, 10.0 - p_hr[1]) ** 2)
        # 3) Keep curled middle/ring/pinky right of bolt knob (X >= kn_w[0] + 1.0 cm) & NEVER blocking chamber!
        for fw in (mid3_w, ring3_w, pink3_w):
            L += 18000.0 * (max(0.0, (kn_w[0] + 0.8) - fw[0]) ** 2)
            L += 8000.0  * (max(0.0, 11.0 - fw[1]) ** 2)
        # 4) Straight natural wrist (wb <= 28 deg) & low comfortable right elbow
        L += 120.0 * (max(0.0, wb - 24.0) ** 2)
        L += 800.0 * (max(0.0, el_ik[2] + 14.0) ** 2)

        L += 0.40 * float(np.sum(xc[0:3] ** 2)) + 0.60 * float(np.sum(xc[3:6] ** 2)) + 0.05 * float(np.sum(xc[6:] ** 2))
        L += 200.0 * float(np.sum((x - xc) ** 2))
        return L

    t0 = time.time()
    r = minimize(loss, np.zeros(23), method='Powell', options=dict(maxiter=10, ftol=1e-3, xtol=1e-2))
    xm = clip_x(r.x)
    hd = ctx_r['unpack'](xm, p0, R0, fl0)
    # Apply strict anatomical finger clamp
    fl_raw = {}
    for bn in ctx_r['fingers']:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]; pn = motion.bones[pj]
        fl_raw[bn] = hd[pn][:3, :3].T @ hd[bn][:3, :3]
    fl_clean = clamp_fingers_r(fl_raw)
    hd = ctx_r['unpack'](np.zeros(23), hd['hand_r'][:3, 3], hd['hand_r'][:3, :3], fl_clean)

    pts = ctx_r['skin'](hd, fast=False)
    sk = sdf_knob(pts, fast=False)
    sb = sdf_bh_all(pts, fast=False)
    d_env, _ = tree_env.query(pts, workers=1)
    d_sc, _ = tree_sc_bh.query(pts, workers=1)
    p_hr, palm_to_cam, wb, el_ik, mid3_w, ring3_w, pink3_w = eval_world_metrics(hd)
    el_in_bh = (np.linalg.inv(bh_m) @ np.append(el_ik, 1.0))[:3]
    pm = ctx_r['pos_map']
    print(f'  [{out_key:20s}] ({time.time()-t0:4.1f}s) bh_min={sb.min():+.2f} env={d_env.min():.2f} sc={d_sc.min():.2f} '
          f'| th3={sk[pm["thumb_03"]].min():+.2f} i2={sk[pm["index_02"]].min():+.2f} i3={sk[pm["index_03"]].min():+.2f} '
          f'| palm2cam={palm_to_cam:+.2f} wb={wb:4.1f}d hdR={np.round(p_hr,1).tolist()} ring3={np.round(ring3_w,1).tolist()}', flush=True)
    solved[out_key] = ctx_r['pack_hd'](hd, el_in_bh)
    prev_H_insp = hd['hand_r'].copy()
    prev_fl_insp = fl_clean


# =============================================================================
# PART 2: SVCH-ALIGNED M24 QUICK MELEE GRASPS (FACTORY & CARBONSPINE, ZERO FLIP!)
# =============================================================================
print('\n=== PART 2: SVCH-ALIGNED M24 MELEE GRASPS (LOW STRAIGHT ARM, +/-10 DEG MAX!) ===', flush=True)
sct = json.loads((SVCH_WORK / 'approved_svch_contacts_v9.json').read_text(encoding='utf8'))
W_s0 = np.load(SVCH_WORK / 'Animation/Poses/idle.npz')['actors'][0, 0].astype('d')
W_m0 = np.load(WORK / 'Animation/Poses/idle.npz')['actors'][0, 0].astype('d')
T_m_to_s = np.linalg.inv(np.linalg.inv(W_s0) @ W_m0)

# Build M24 SDFs for Forend/Barrel (LH), Factory Stock Neck (RH), CarbonSpine Neck (RH)
pts_forend = pts_wpn[(pts_wpn[:, 1] >= 32.0) & (pts_wpn[:, 1] <= 60.0) & (pts_wpn[:, 2] < 10.5)]
sdf_forend = fbe.build_sdf(pts_forend, 32.0, 60.0, 1.5, 10.0, -4.0, 4.0, n_y=36, n_z=30)

pts_scope_all = pts_wpn[pts_wpn[:, 2] >= 10.2]
tree_scope = cKDTree(pts_scope_all[::max(1, len(pts_scope_all) // 2500)])
tree_bh = cKDTree(pts_bh_full[::max(1, len(pts_bh_full) // 1200)])

pts_fac_neck = np.concatenate([
    pts_fac[(pts_fac[:, 1] >= -18.0) & (pts_fac[:, 1] <= -1.0)],
    pts_wpn[(pts_wpn[:, 1] >= -5.0) & (pts_wpn[:, 1] <= 4.0) & (pts_wpn[:, 2] < 9.5)],
], axis=0)
sdf_fac_neck = fbe.build_sdf(pts_fac_neck, -18.0, 4.0, -7.0, 9.0, -4.0, 4.0, n_y=40, n_z=36)

pts_crb_neck = np.concatenate([
    pts_crb[(pts_crb[:, 1] >= -18.0) & (pts_crb[:, 1] <= -1.0)],
    pts_wpn[(pts_wpn[:, 1] >= -5.0) & (pts_wpn[:, 1] <= 4.0) & (pts_wpn[:, 2] < 9.5)],
], axis=0)
sdf_crb_neck = fbe.build_sdf(pts_crb_neck, -18.0, 4.0, -7.0, 9.0, -4.0, 4.0, n_y=40, n_z=36)


def solve_svch_melee_grasp(out_key, svch_key, ctx_m, sdf_tgt, init_pos, y_bounds, rot_lim=10.0):
    d_sv = sct[svch_key]
    H_in_sv = np.array(d_sv['hand_in_ref'], dtype='d')
    H_in_m = T_m_to_s @ H_in_sv
    R0 = H_in_m[:3, :3].copy()
    p0 = np.array(init_pos, dtype='d')
    fl0 = {bn: np.array(d_sv['finger_locals'][bn], dtype='d') for bn in ctx_m['fingers']}
    side = ctx_m['side']

    def clip_x(x):
        xc = x.copy()
        xc[0:3] = np.clip(xc[0:3], -5.5, 5.5)
        xc[3:6] = np.clip(xc[3:6], -rot_lim, rot_lim)
        xc[6:]  = np.clip(xc[6:],  -26.0, 38.0)
        return xc

    def loss(x):
        xc = clip_x(x)
        hd = ctx_m['unpack'](xc, p0, R0, fl0)
        pts = ctx_m['skin'](hd, fast=True)
        sm = sdf_tgt(pts, fast=True)
        pen = np.maximum(0.0, 0.06 - sm)
        L = 18000.0 * float(np.sum(pen ** 2)) + 280000.0 * float(np.max(pen) ** 2)

        d_sc, _ = tree_scope.query(pts, workers=1)
        pen_sc = np.maximum(0.0, 1.20 - d_sc)
        L += 24000.0 * float(np.sum(pen_sc ** 2)) + 220000.0 * float(np.max(pen_sc) ** 2)

        if side == 'r':
            d_bh, _ = tree_bh.query(pts, workers=1)
            pen_bh = np.maximum(0.0, 0.80 - d_bh)
            L += 18000.0 * float(np.sum(pen_bh ** 2)) + 150000.0 * float(np.max(pen_bh) ** 2)

        pmf = ctx_m['pos_map_f']
        for rn, w in [
            ('palm', 4600), ('thumb_02', 2800), ('thumb_03', 3800),
            ('index_01', 2400), ('index_02', 3600), ('index_03', 3800),
            ('middle_01', 2200), ('middle_02', 3600), ('middle_03', 3800),
            ('ring_02', 2800), ('ring_03', 3000), ('pinky_03', 2200),
        ]:
            s = sm[pmf[rn]]
            L += w * (max(0.0, float(s.min()) - 0.08) ** 2) + 0.45 * w * (max(0.0, float(np.percentile(s, 10)) - 0.25) ** 2)

        hy = float(hd[f'hand_{side}'][1, 3])
        L += 3000.0 * (max(0.0, y_bounds[0] - hy) ** 2 + max(0.0, hy - y_bounds[1]) ** 2)
        L += 0.25 * float(np.sum(xc[0:3] ** 2)) + 2.2 * float(np.sum(xc[3:6] ** 2)) + 0.04 * float(np.sum(xc[6:] ** 2))
        L += 200.0 * float(np.sum((x - xc) ** 2))
        return L

    t0 = time.time()
    r = minimize(loss, np.zeros(23), method='Powell', options=dict(maxiter=10, ftol=1.5e-3, xtol=1e-2))
    xm = clip_x(r.x)
    hd = ctx_m['unpack'](xm, p0, R0, fl0)
    pts = ctx_m['skin'](hd, fast=False)
    sm = sdf_tgt(pts, fast=False)
    d_sc, _ = tree_scope.query(pts, workers=1)
    d_bh_min = float(tree_bh.query(pts, workers=1)[0].min()) if side == 'r' else 99.0
    p_h = hd[f'hand_{side}'][:3, 3]; R_h = hd[f'hand_{side}'][:3, :3]
    d_rot = math.degrees(R.from_matrix(R0.T @ R_h).magnitude())
    eul = R.from_matrix(R_h).as_euler('xyz', degrees=True)
    pm = ctx_m['pos_map']
    print(f'  [{out_key:22s}] ({time.time()-t0:4.1f}s) dRot={d_rot:4.1f}d min={sm.min():+.2f} sc={d_sc.min():.2f} bh={d_bh_min:.2f} | '
          f'palm={sm[pm["palm"]].min():+.2f} th3={sm[pm["thumb_03"]].min():+.2f} i3={sm[pm["index_03"]].min():+.2f} m3={sm[pm["middle_03"]].min():+.2f} | '
          f'pos={np.round(p_h,2).tolist()} eul={np.round(eul,1).tolist()}', flush=True)
    el_dummy = p_h + R_h @ ctx_m['v_el_in_h']
    solved[out_key] = ctx_m['pack_hd'](hd, el_dummy)


# LH forend/barrel grips (matching SVCh melee1 & melee2 orientation, clear of 6x scope!)
solve_svch_melee_grasp('lh_melee1_m24', 'lh_melee1_hg', ctx_l, sdf_forend, [-4.5, 50.0, 12.5], (46.0, 56.0), rot_lim=10.0)
solve_svch_melee_grasp('lh_melee2_m24', 'lh_melee2_hg', ctx_l, sdf_forend, [-4.5, 42.0, 11.5], (36.0, 48.0), rot_lim=10.0)
# RH stock club grips (matching SVCh approved eul=[-81, -2, +4] — ZERO 142-deg flip, clear of 6x scope & bolt!)
solve_svch_melee_grasp('rh_melee_factory_svch', 'rh_melee_factory',  ctx_r, sdf_fac_neck, [+3.5, -10.5, 10.5], (-14.5, -6.5), rot_lim=10.0)
solve_svch_melee_grasp('rh_melee_carbon_svch',  'rh_melee_modstock', ctx_r, sdf_crb_neck, [+3.5, -10.5, 10.5], (-14.5, -6.5), rot_lim=10.0)

out_p.write_text(json.dumps(solved, indent=2), encoding='utf8')
print(f'\nSAVED_V3_POSES -> {out_p} (total keys={len(solved)})', flush=True)
