"""Analyze all 40 exported UE legacy vertical & tactical_vertical foregrip OBJ meshes in exact UE cm space!
Computes exact 1:1 Procrustes (R, t_cm, s) relative to canonical M4 (VG_M4 & TVG_M4) and audits upper handguard adapters.
"""
import json, math
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

WORK = Path(r'D:\FPS3D\FPSGAME\Work\VerticalGrips_20261220\Game_R3\LegacyOBJ')
manifest = json.loads((WORK / 'legacy_manifest.json').read_text(encoding='utf-8'))

def load_obj_ue(path):
    verts, faces = [], []
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            if line.startswith('v '):
                p = line.split()
                verts.append([float(p[1]), float(p[3]), float(p[2])])
            elif line.startswith('f '):
                p = line.split()[1:]
                idx = [int(q.split('/')[0]) - 1 for q in p]
                for k in range(1, len(idx) - 1):
                    faces.append([idx[0], idx[k + 1], idx[k]])
    return np.array(verts, dtype='d'), np.array(faces, dtype='i')

def procrustes_fit(src, dst, allow_scale=True):
    mu_s = src.mean(0); mu_d = dst.mean(0)
    cs = src - mu_s; cd = dst - mu_d
    U, S, Vt = np.linalg.svd(cs.T @ cd)
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        Vt[-1] *= -1
        R = Vt.T @ U.T
    s = float(((cs @ R.T) * cd).sum() / max(1e-12, float((cs * cs).sum()))) if allow_scale else 1.0
    t = mu_d - s * (mu_s @ R.T)
    return R, t, s

def rot_z(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype='d')

CAND_R = [rot_z(d) for d in (0, 90, 180, -90)]
all_results = {}

for kind, z_cut, z_top_thr in (
    ('vertical',          -1.6, 0.12),
    ('tactical_vertical', -1.5, 0.48),
):
    print(f'\n=== Analyzing {kind} (20 legacy meshes) ===')
    m4_v, m4_f = load_obj_ue(WORK / f'legacy_{kind}_M4.obj')
    # Include both saddle & shaft points (excluding extreme top adapter area) so circular vertical shaft locks yaw uniquely via clamp saddle!
    m4_body = m4_v[m4_v[:, 2] < z_top_thr]
    step = max(1, len(m4_body) // 1400)
    m4_sub = m4_body[::step]
    m4_all_tree = cKDTree(m4_v)
    m4_bot = m4_v[m4_v[:, 2] < m4_v[:, 2].min() + 0.5].mean(0)

    results = {}
    for key, info in manifest[kind].items():
        if not info.get('exists'):
            raise RuntimeError(f'Missing legacy mesh {kind}/{key}: {info}')
        v, f = load_obj_ue(WORK / f'legacy_{kind}_{key}.obj')
        bb_err = float(max(np.abs(v.min(0) - info['min_cm']).max(), np.abs(v.max(0) - info['max_cm']).max()))
        if bb_err > 0.01:
            raise RuntimeError(f'UE axis mismatch on {kind}/{key}: err={bb_err}')

        tree = cKDTree(v)
        v_bot = v[v[:, 2] < v[:, 2].min() + 0.5].mean(0)
        best = None
        for R0 in CAND_R:
            t0 = v_bot - (m4_bot @ R0.T)
            R, t, s = R0.copy(), t0.copy(), 1.0
            for it in range(36):
                pred = s * (m4_sub @ R.T) + t
                dists, idx = tree.query(pred)
                thr = np.percentile(dists, 86) if it < 14 else max(0.05, np.percentile(dists, 94))
                inlier = dists <= max(thr, 1e-4)
                if inlier.sum() < 40:
                    break
                R, t, s = procrustes_fit(m4_sub[inlier], v[idx[inlier]], allow_scale=(it >= 8))
            pred_full = s * (m4_sub @ R.T) + t
            d_full, _ = tree.query(pred_full)
            med = float(np.median(d_full))
            p95 = float(np.percentile(d_full, 95))
            # Prefer exact yaw match (evaluate upper clamp saddle region too!)
            m4_top = m4_v[(m4_v[:, 2] > z_cut) & (m4_v[:, 2] < z_top_thr)]
            top_med = float(np.median(tree.query(s * (m4_top[::max(1, len(m4_top)//300)] @ R.T) + t)[0])) if len(m4_top) else med
            score = med + 0.5 * top_med
            if best is None or score < best[0]:
                best = (score, med, p95, R, t, s)

        _, med, p95, R, t, s = best
        v_canon = ((v - t) @ R) / s
        d_to_m4, _ = m4_all_tree.query(v_canon)
        tri_d = d_to_m4[f].mean(axis=1)
        tri_z_max = v_canon[f, 2].max(axis=1)
        adap_mask = (tri_d > 0.10) | (tri_z_max > z_top_thr)
        n_adap = int(adap_mask.sum())
        adap_bb = None
        if n_adap > 0:
            av = v_canon[np.unique(f[adap_mask])]
            adap_bb = {'min_cm': av.min(0).round(3).tolist(), 'max_cm': av.max(0).round(3).tolist()}

        yaw = math.degrees(math.atan2(R[1, 0], R[0, 0]))
        pitch = math.degrees(math.asin(max(-1.0, min(1.0, -R[2, 0]))))
        roll = math.degrees(math.atan2(R[2, 1], R[2, 2]))

        results[key] = {
            'legacy_path': info['path'],
            'bb_verify_err_cm': round(bb_err, 5),
            'tris_total': int(len(f)),
            'adapter_tris': n_adap,
            'median_err_mm': round(med * 10.0, 4),
            'p95_err_mm': round(p95 * 10.0, 4),
            'scale': round(float(s), 6),
            'R': R.tolist(),
            't_cm': t.tolist(),
            'euler_deg': [round(roll, 2), round(pitch, 2), round(yaw, 2)],
            'adapter_canon_bb': adap_bb,
        }
        print(f'{key:10s} | med={med*10:5.3f}mm p95={p95*10:5.3f}mm | s={s:.4f} | rpy=({roll:6.2f},{pitch:6.2f},{yaw:7.2f}) | t=({t[0]:6.2f},{t[1]:7.2f},{t[2]:7.2f}) | adap={n_adap:4d}/{len(f):5d} | adap_bb={adap_bb}')

    all_results[kind] = results

(WORK / 'fit_transforms.json').write_text(json.dumps(all_results, indent=2), encoding='utf-8')
print('\nANALYZE_40_UE_DONE')
