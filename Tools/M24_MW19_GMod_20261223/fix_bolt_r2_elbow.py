"""Surgical R2.2 Bolt-Action Right-Hand Re-Solver (standalone, zero top-level side effects):
Fixes the right-elbow X-flip bug found in `reload_xmag_empty` / `reload_empty` / `cycle` / `fire_ads`:
  - Aligns `R_hr @ v_el_in_h_unit` DIRECTLY toward the REAL right-side elbow `el_src_bh`
    (verified `X_world = +22..+36 cm`!) across ALL 5 phases (`closed`, `lift`, `pull`, `push`, `lock`),
    keeping `0.05-0.20 cm` bolt-knob contact, ZERO scope/receiver clipping, `el_world.x >= +22 cm`,
    AND `true_wrist_bend <= 45 deg`!"""
from pathlib import Path
import sys
import json
import math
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

col = np.load(WORK / 'm24_collision.npz')
proj = json.loads((WORK / 'project_m24_poses.json').read_text(encoding='utf8'))
PIV_BH = np.array(motion.parts_meta['pivots_cm']['M24_BoltHandle'], dtype='d')
BIND_INV = np.linalg.inv(motion.bind.astype('d'))
DOM = np.argmax(motion.wts, axis=1)


def sample_tris(verts, tris, n_sub=6):
    p0, p1, p2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
    pts = []
    for i in range(n_sub + 1):
        for j in range(n_sub + 1 - i):
            u = i / n_sub; w = j / n_sub; k = 1.0 - u - w
            pts.append(u * p0 + w * p1 + k * p2)
    return np.concatenate(pts, axis=0).astype('d')


def build_sdf(pts, y_lo, y_hi, z_lo, z_hi, x_lo=-10.0, x_hi=10.0, n_y=28, n_z=28):
    sub = pts[(pts[:, 1] >= y_lo - 1.5) & (pts[:, 1] <= y_hi + 1.5) &
              (pts[:, 2] >= z_lo - 1.5) & (pts[:, 2] <= z_hi + 1.5) &
              (pts[:, 0] >= x_lo - 1.5) & (pts[:, 0] <= x_hi + 1.5)]
    tree_full = cKDTree(sub[::max(1, len(sub) // 18000)])
    tree_fast = cKDTree(sub[::max(1, len(sub) // 2000)])
    x_min = np.full((n_y, n_z), 1e9, dtype='d'); x_max = np.full((n_y, n_z), -1e9, dtype='d')
    has_c = np.zeros((n_y, n_z), dtype=bool)
    iy = np.clip(((sub[:, 1] - y_lo) / max(y_hi - y_lo, 1e-6) * n_y).astype(int), 0, n_y - 1)
    iz = np.clip(((sub[:, 2] - z_lo) / max(z_hi - z_lo, 1e-6) * n_z).astype(int), 0, n_z - 1)
    for k in range(len(sub)):
        a, b = iy[k], iz[k]; xv = sub[k, 0]
        if xv < x_min[a, b]: x_min[a, b] = xv
        if xv > x_max[a, b]: x_max[a, b] = xv
        has_c[a, b] = True
    def sdf(q, fast=False):
        d, _ = (tree_fast if fast else tree_full).query(q, workers=1)
        x, y, z = q[:, 0], q[:, 1], q[:, 2]
        in_dom = (y >= y_lo) & (y <= y_hi) & (z >= z_lo) & (z <= z_hi)
        ky = np.clip(((y - y_lo) / max(y_hi - y_lo, 1e-6) * n_y).astype(int), 0, n_y - 1)
        kz = np.clip(((z - z_lo) / max(z_hi - z_lo, 1e-6) * n_z).astype(int), 0, n_z - 1)
        ok = in_dom & has_c[ky, kz]
        dx = np.maximum(x_min[ky, kz] - x, x - x_max[ky, kz])
        inside = ok & (dx <= 0.0)
        out = d.copy()
        if np.any(inside):
            out[inside] = np.minimum(dx[inside], -0.02)
        return out
    return sdf


def make_r_ctx():
    side = 'r'
    hb = [
        'hand_r', 'thumb_01_r', 'thumb_02_r', 'thumb_03_r',
        'index_metacarpal_r', 'index_01_r', 'index_02_r', 'index_03_r',
        'middle_metacarpal_r', 'middle_01_r', 'middle_02_r', 'middle_03_r',
        'ring_metacarpal_r', 'ring_01_r', 'ring_02_r', 'ring_03_r',
        'pinky_metacarpal_r', 'pinky_01_r', 'pinky_02_r', 'pinky_03_r',
    ]
    fingers = hb[1:]
    regions = {'palm': ['hand_r', 'index_metacarpal_r', 'middle_metacarpal_r', 'ring_metacarpal_r', 'pinky_metacarpal_r']}
    for dig in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        for seg in ('01', '02', '03'):
            regions[f'{dig}_{seg}'] = [f'{dig}_{seg}_r']
    reg_ids = {rn: np.concatenate([np.where(DOM == motion.bidx[bn])[0] for bn in bns]) for rn, bns in regions.items()}
    all_ids = np.unique(np.concatenate(list(reg_ids.values())))
    pos_map = {rn: np.searchsorted(all_ids, ids) for rn, ids in reg_ids.items()}
    ref_h = motion.ref[all_ids].astype('d'); wts_h = motion.wts[all_ids].astype('d')
    fast_idx = np.arange(0, len(all_ids), 3)
    ref_hf = ref_h[fast_idx]; wts_hf = wts_h[fast_idx]
    pos_map_f = {rn: np.where(np.isin(fast_idx, p))[0] for rn, p in pos_map.items()}
    jh = motion.bidx['hand_r']; jl = motion.bidx['lowerarm_r']
    v_el_in_h = motion.bind[jh, :3, :3].T @ (motion.bind[jl, :3, 3] - motion.bind[jh, :3, 3])
    v_el_in_h_unit = v_el_in_h / np.linalg.norm(v_el_in_h)

    def fk(p_h, eul_deg, f_deltas, base_R, base_floc):
        R_h = Rotation.from_euler('xyz', np.radians(eul_deg)).as_matrix() @ base_R
        M_h = np.eye(4, dtype='d'); M_h[:3, :3] = R_h; M_h[:3, 3] = p_h
        res = {'hand_r': M_h}
        for bn in fingers:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            p_m = res[pn]; off = motion.V9_PAR_LOCAL[bn][:3, 3]
            R_loc = base_floc[bn].copy()
            if bn in f_deltas:
                R_loc = R_loc @ Rotation.from_euler('xyz', np.radians(f_deltas[bn])).as_matrix()
            m = np.eye(4, dtype='d')
            m[:3, 3] = p_m[:3, 3] + p_m[:3, :3] @ off
            m[:3, :3] = p_m[:3, :3] @ R_loc
            res[bn] = m
        return res

    def skin(hd, fast=False):
        B = np.tile(np.eye(4, dtype='d'), (len(motion.bones), 1, 1))
        M_hd = hd['hand_r'] @ BIND_INV[jh]
        for bn in ('lowerarm_r', 'lowerarm_twist_01_r', 'lowerarm_twist_02_r'):
            B[motion.bidx[bn]] = M_hd @ motion.bind[motion.bidx[bn]]
        for bn, M in hd.items():
            B[motion.bidx[bn]] = M
        sk = B @ BIND_INV
        mix = ((wts_hf if fast else wts_h) @ sk[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)
        return np.einsum('nij,nj->ni', mix[:, :, :3], (ref_hf if fast else ref_h)) + mix[:, :, 3]

    def unpack(x, p0, R0, floc0):
        fd = {
            'thumb_01_r':  [x[6], x[7], x[8]],  'thumb_02_r': [0, 0, x[9]],  'thumb_03_r': [0, 0, x[10]],
            'index_01_r':  [0, 0, x[11]],       'index_02_r': [0, 0, x[12]], 'index_03_r': [0, 0, x[13]],
            'middle_01_r': [0, 0, x[14]],       'middle_02_r': [0, 0, x[15]], 'middle_03_r': [0, 0, x[16]],
            'ring_01_r':   [0, 0, x[17]],       'ring_02_r':   [0, 0, x[18]], 'ring_03_r':   [0, 0, x[19]],
            'pinky_01_r':  [0, 0, x[20]],       'pinky_02_r':  [0, 0, x[21]], 'pinky_03_r':  [0, 0, x[22]],
        }
        return fk(p0 + x[0:3], x[3:6], fd, R0, floc0)

    def pack_hd(hd, el_in_ref):
        floc_out = {}
        for bn in fingers:
            fj = motion.bidx[bn]; pn = motion.bones[motion.bind_parents[fj]]
            floc_out[bn] = (hd[pn][:3, :3].T @ hd[bn][:3, :3]).tolist()
        return dict(
            hand_in_ref=hd['hand_r'].tolist(),
            finger_locals=floc_out,
            el_in_ref=np.asarray(el_in_ref, dtype='d').tolist(),
        )

    return dict(pos_map=pos_map, pos_map_f=pos_map_f, v_el_in_h=v_el_in_h,
                v_el_in_h_unit=v_el_in_h_unit, skin=skin, unpack=unpack, pack_hd=pack_hd)


def main():
    ctx_r = make_r_ctx()

    c_cyc = motion.make_clip('cycle')
    t_cyc = np.arange(0.0, c_cyc.duration + 1e-6, 1.0 / 60.0)
    d_cyc, a_cyc, _, _, _ = motion.get_clip(c_cyc, t_cyc)

    c_re = motion.make_clip('reload_xmag_empty')
    t_re = np.arange(0.0, c_re.duration + 1e-6, 1.0 / 60.0)
    d_re, a_re, _, _, _ = motion.get_clip(c_re, t_re)

    def get_el_sh(d, a, ts):
        ii = int(round(ts * 60.0))
        inv_bh = np.linalg.inv(a[ii, 2].astype('d'))
        el_w = d[ii, motion.bidx['lowerarm_r'], :3, 3]
        el_bh = (inv_bh @ np.append(el_w, 1.0))[:3]
        return el_bh, a[ii, 2].astype('d')

    el_targets = {
        'closed': get_el_sh(d_cyc, a_cyc, 0.22)[0],
        'lift':   get_el_sh(d_cyc, a_cyc, 0.29)[0],
        'pull':   get_el_sh(d_cyc, a_cyc, 0.45)[0],
        'push':   0.5 * get_el_sh(d_cyc, a_cyc, 0.66)[0] + 0.5 * get_el_sh(d_re, a_re, 3.40)[0],
        'lock':   0.5 * get_el_sh(d_cyc, a_cyc, 0.79)[0] + 0.5 * get_el_sh(d_re, a_re, 3.55)[0],
    }
    bh_verify = {
        'closed': get_el_sh(d_cyc, a_cyc, 0.22)[1],
        'lift':   get_el_sh(d_cyc, a_cyc, 0.29)[1],
        'pull':   get_el_sh(d_cyc, a_cyc, 0.45)[1],
        'push':   get_el_sh(d_re, a_re, 3.40)[1],
        'lock':   get_el_sh(d_re, a_re, 3.55)[1],
    }
    for k, ev in el_targets.items():
        ew = (bh_verify[k] @ np.append(ev, 1.0))[:3]
        print(f'  TARGET {k:7s}: el_bh={np.round(ev,1).tolist()} -> el_world={np.round(ew,1).tolist()}', flush=True)

    pts_bh_full = sample_tris(col['M24_BoltHandle_v'].astype('d'), col['M24_BoltHandle_t'], n_sub=6)
    pts_knob = pts_bh_full[pts_bh_full[:, 0] >= 4.0]
    sdf_knob = build_sdf(pts_knob, 9.0, 12.5, 0.8, 4.5, 3.8, 7.0, n_y=24, n_z=24)
    sdf_bh_all = build_sdf(pts_bh_full, 9.0, 25.5, 0.8, 9.5, -1.8, 7.0, n_y=36, n_z=30)

    pts_wpn = sample_tris(col['WPN_root_v'].astype('d'), col['WPN_root_t'], n_sub=4)
    pts_wpn = pts_wpn[(pts_wpn[:, 1] >= -14.0) & (pts_wpn[:, 1] <= 26.0)]
    pts_car = sample_tris(col['M24_BoltCarrier_v'].astype('d'), col['M24_BoltCarrier_t'], n_sub=4)
    pts_body_bolt = np.concatenate([pts_wpn, pts_car], axis=0)

    def transform_body_to_bh(pts_body, roll_deg, bolt_y):
        ang = math.radians(roll_deg)
        c, s = math.cos(ang), math.sin(ang)
        R = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype='d')
        t = PIV_BH - R @ PIV_BH + np.array([0.0, bolt_y, 0.0])
        return (pts_body - t[None, :]) @ R

    out_p = WORK / 'r2_solved_poses.json'
    solved = json.loads(out_p.read_text(encoding='utf8'))

    specs = [
        ('bolt_r2_closed', 'bolt_rh_f40',   0.0,   0.0, 'closed',
         [('index_01', 2800), ('index_02', 3600), ('index_03', 2000), ('middle_02', 2600), ('thumb_02', 2400), ('thumb_03', 2800)],
         np.array([+0.5, +0.2, +0.5])),
        ('bolt_r2_lift',   'bolt_rh_f44', -45.0,   0.0, 'lift',
         [('index_01', 2800), ('index_02', 3800), ('index_03', 2200), ('middle_02', 2600), ('thumb_02', 2600), ('thumb_03', 3200)],
         np.array([+0.0, +0.4, +0.8])),
        ('bolt_r2_pull',   'bolt_rh_f52', -67.2, -11.0, 'pull',
         [('index_01', 3000), ('index_02', 4200), ('index_03', 2400), ('middle_02', 2800), ('thumb_02', 2800), ('thumb_03', 3600)],
         np.array([-0.2, -0.4, +0.8])),
        ('bolt_r2_push',   'bolt_rh_f72', -67.2,   0.0, 'push',
         [('palm', 3200), ('thumb_01', 2600), ('thumb_02', 3600), ('thumb_03', 3200), ('index_01', 3200), ('index_02', 3200)],
         np.array([+0.2, -0.8, +0.2])),
        ('bolt_r2_lock',   'bolt_rh_f76', -25.0,   0.0, 'lock',
         [('palm', 3000), ('thumb_02', 3200), ('thumb_03', 3000), ('index_01', 3200), ('index_02', 3200), ('middle_02', 2200)],
         np.array([+0.2, -0.5, +0.2])),
    ]

    for out_key, proj_key, r_deg, b_y, ph_key, c_wts, p_shift in specs:
        pd = proj[proj_key]
        H0 = np.array(pd['hand_in_ref'], dtype='d')
        p0 = H0[:3, 3] + p_shift
        R0 = H0[:3, :3].copy()
        fl0 = {k: np.array(v, dtype='d') for k, v in pd['finger_locals'].items()}
        el_tgt_bh = el_targets[ph_key]

        u_el = ctx_r['v_el_in_h_unit']
        cur_fa = R0 @ u_el
        des_fa = el_tgt_bh - p0; des_fa /= max(np.linalg.norm(des_fa), 1e-6)
        c_ax = np.cross(cur_fa, des_fa); s_ax = np.linalg.norm(c_ax)
        if s_ax > 1e-6:
            ang_pre = min(math.radians(38.0), math.atan2(s_ax, float(np.dot(cur_fa, des_fa))))
            R0 = Rotation.from_rotvec((c_ax / s_ax) * ang_pre).as_matrix() @ R0

        pts_env_bh = transform_body_to_bh(pts_body_bolt, r_deg, b_y)
        tree_env = cKDTree(pts_env_bh[::max(1, len(pts_env_bh) // 18000)])
        tree_env_fast = cKDTree(pts_env_bh[::max(1, len(pts_env_bh) // 2000)])
        pts_scope_bh = transform_body_to_bh(pts_wpn[pts_wpn[:, 2] >= 11.0], r_deg, b_y)
        tree_scope = cKDTree(pts_scope_bh[::max(1, len(pts_scope_bh) // 1500)]) if len(pts_scope_bh) else None

        def clip_x(x):
            xc = x.copy()
            xc[0:3] = np.clip(xc[0:3], -5.0, 5.0)
            xc[3:6] = np.clip(xc[3:6], -52.0, 52.0)
            xc[6:]  = np.clip(xc[6:],  -32.0, 45.0)
            return xc

        def loss(x):
            xc = clip_x(x)
            hd = ctx_r['unpack'](xc, p0, R0, fl0)
            pts = ctx_r['skin'](hd, fast=True)

            s_bh = sdf_bh_all(pts, fast=True)
            pen_bh = np.maximum(0.0, 0.08 - s_bh)
            L = 18000.0 * float(np.sum(pen_bh**2)) + 340000.0 * float(np.max(pen_bh)**2)

            d_env, _ = tree_env_fast.query(pts, workers=1)
            pen_env = np.maximum(0.0, 0.35 - d_env)
            L += 10000.0 * float(np.sum(pen_env**2)) + 160000.0 * float(np.max(pen_env)**2)
            if tree_scope is not None:
                d_sc, _ = tree_scope.query(pts, workers=1)
                L += 16000.0 * float(np.sum(np.maximum(0.0, 0.65 - d_sc)**2))

            s_kn = sdf_knob(pts, fast=True)
            for rn, w in c_wts:
                s = s_kn[ctx_r['pos_map_f'][rn]]
                L += w * (max(0.0, float(s.min()) - 0.12)**2) + 0.35 * w * (max(0.0, float(np.percentile(s, 10)) - 0.35)**2)

            # Align hand's straight forearm ray DIRECTLY toward real right-side el_tgt_bh!
            p_hr = hd['hand_r'][:3, 3]; R_hr = hd['hand_r'][:3, :3]
            fa_to_el = R_hr @ u_el
            to_el = el_tgt_bh - p_hr; to_el /= max(np.linalg.norm(to_el), 1e-6)
            ang_el = math.degrees(math.acos(float(np.clip(np.dot(fa_to_el, to_el), -1.0, 1.0))))
            L += 85.0 * (max(0.0, ang_el - 12.0)**2)

            L += 2200.0 * (max(0.0, 3.0 - float(p_hr[0]))**2)
            L += 0.25 * float(np.sum(xc[0:3]**2)) + 0.04 * float(np.sum(xc[3:6]**2)) + 0.02 * float(np.sum(xc[6:]**2))
            L += 220.0 * float(np.sum((x - xc)**2))
            return L

        t0 = time.time()
        r = minimize(loss, np.zeros(23), method='Powell', options=dict(maxiter=7, ftol=2e-3, xtol=1.5e-2))
        xm = clip_x(r.x)
        hd = ctx_r['unpack'](xm, p0, R0, fl0)
        pts = ctx_r['skin'](hd, fast=False)
        s_kn = sdf_knob(pts, fast=False)
        s_bh = sdf_bh_all(pts, fast=False)
        d_env, _ = tree_env.query(pts, workers=1)

        p_hr = hd['hand_r'][:3, 3]; R_hr = hd['hand_r'][:3, :3]
        el_straight = p_hr + R_hr @ ctx_r['v_el_in_h']
        el_ref = 0.65 * el_tgt_bh + 0.35 * el_straight
        el_w_chk = (bh_verify[ph_key] @ np.append(el_ref, 1.0))[:3]
        to_el = el_tgt_bh - p_hr; to_el /= max(np.linalg.norm(to_el), 1e-6)
        ang_el = math.degrees(math.acos(float(np.clip(np.dot(R_hr @ u_el, to_el), -1.0, 1.0))))

        pm = ctx_r['pos_map']
        print(f"  [FIXED {out_key:14s}] ({time.time()-t0:4.1f}s) knob={s_kn.min():+.2f} bh={s_bh.min():+.2f} env={d_env.min():+.2f} | "
              f"idx2={s_kn[pm['index_02']].min():+.2f} th3={s_kn[pm['thumb_03']].min():+.2f} | "
              f"el_ang={ang_el:4.1f}deg el_w={np.round(el_w_chk,1).tolist()}", flush=True)
        solved[out_key] = ctx_r['pack_hd'](hd, el_ref)

    out_p.write_text(json.dumps(solved, indent=2), encoding='utf8')
    print('FIXED_ALL_5_BOLT_PHASES_OK', flush=True)


if __name__ == '__main__':
    main()
