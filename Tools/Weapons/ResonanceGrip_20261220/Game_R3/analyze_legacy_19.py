"""Analyze all 19 exported UE legacy resonance grip OBJ meshes in exact UE cm space!
UE StaticMeshExporterOBJ writes (x_ue, z_ue, y_ue) -> swap back to exact UE (x, y, z) cm and flip tri winding.
Solves exact per-weapon orthogonal rotation R + per-axis scale (sx, sy, sz) + translation t_cm from
canonical un-canted HRX-8M space (matching legacy_RG_uncanted_mm.obj) to all 19 UE legacy meshes,
and isolates non-grip upper handguard/rail adapter faces + LMG201 bottom-bar Z offset!
"""
import json, math
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

WORK = Path(r'D:\FPS3D\FPSGAME\Work\ResonanceGrip_20261220\Game_R3\LegacyOBJ')
AUDIT = Path(r'D:\FPS3D\FPSGAME\Work\ResonanceGrip_20261220\Audit')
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

def load_obj_blender_mm_to_ue_cm(path):
    verts, faces = [], []
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            if line.startswith('v '):
                p = line.split()
                # Blender mm (x, y, z) -> UE cm (x, -y, z) * 0.1
                verts.append([float(p[1]) * 0.1, -float(p[2]) * 0.1, float(p[3]) * 0.1])
            elif line.startswith('f '):
                p = line.split()[1:]
                idx = [int(q.split('/')[0]) - 1 for q in p]
                for k in range(1, len(idx) - 1):
                    faces.append([idx[0], idx[k + 1], idx[k]])
    return np.array(verts, dtype='d'), np.array(faces, dtype='i')

def fit_rot_t(src_scaled, dst):
    mu_s = src_scaled.mean(0); mu_d = dst.mean(0)
    cs = src_scaled - mu_s; cd = dst - mu_d
    U, _, Vt = np.linalg.svd(cs.T @ cd)
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        Vt[-1] *= -1
        R = Vt.T @ U.T
    t = mu_d - (mu_s @ R.T)
    return R, t

def fit_diag_scale(src, dst_local):
    mu_s = src.mean(0); mu_d = dst_local.mean(0)
    cs = src - mu_s; cd = dst_local - mu_d
    s = np.array([
        float((cs[:, k] * cd[:, k]).sum() / max(1e-12, float((cs[:, k] ** 2).sum())))
        for k in range(3)
    ], dtype='d')
    return np.clip(s, 0.70, 1.25)

def rot_z(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype='d')

# Load canonical un-canted legacy grip in exact UE cm space!
c_v, c_f = load_obj_blender_mm_to_ue_cm(AUDIT / 'legacy_RG_uncanted_mm.obj')
# Sample 2400 points across the grip body (below Z = -1.6 cm to ignore upper rail adapters!)
c_body = c_v[c_v[:, 2] < -1.6]
step = max(1, len(c_body) // 2400)
c_sub = c_body[::step]
c_all_tree = cKDTree(c_v)
c_mid = c_sub.mean(0)
print(f'Canonical legacy RG (UE cm): verts={len(c_v)} min={c_v.min(0).round(3)} max={c_v.max(0).round(3)} size={(c_v.max(0)-c_v.min(0)).round(3)}', flush=True)

CAND_R = [rot_z(d) for d in (0, 90, 180, -90)]
results = {}

for key, info in manifest.items():
    v, f = load_obj_ue(WORK / f'legacy_{key}.obj')
    bb_err = float(max(np.abs(v.min(0) - info['min_cm']).max(), np.abs(v.max(0) - info['max_cm']).max()))
    if bb_err > 0.01:
        raise RuntimeError(f'UE axis mismatch on {key}: err={bb_err}')

    # Subsample legacy mesh for ultra-fast KDTree query (112k tris -> ~30k verts)
    v_sub = v[::max(1, len(v) // 32000)]
    tree = cKDTree(v_sub)

    # Estimate target body centroid (excluding top 2cm where adapters sit)
    z_top = v[:, 2].max()
    v_body = v[v[:, 2] < z_top - 2.0]
    v_mid = v_body.mean(0) if len(v_body) > 100 else v.mean(0)

    # Check target horizontal span to seed compact (0.8355) vs full (1.0)
    span_xy = max(float(np.ptp(v[:, 0])), float(np.ptp(v[:, 1])))
    cand_sx = [0.8355, 1.0] if span_xy < 14.3 else [1.0, 0.8355]

    best = None
    for R0 in CAND_R:
        for sx0 in cand_sx:
            sv = np.array([sx0, 1.0, 1.0], dtype='d')
            R = R0.copy()
            t = v_mid - ((c_mid * sv) @ R.T)
            for it in range(36):
                pred = (c_sub * sv) @ R.T + t
                dists, idx = tree.query(pred)
                pct = 82 if it < 10 else (88 if it < 22 else 92)
                thr = max(0.06, float(np.percentile(dists, pct)))
                inlier = dists <= thr
                if inlier.sum() < 120:
                    break
                R, t = fit_rot_t(c_sub[inlier] * sv, v_sub[idx[inlier]])
                if it >= 10:
                    dst_loc = (v_sub[idx[inlier]] - t) @ R
                    sv_new = fit_diag_scale(c_sub[inlier], dst_loc)
                    # Only allow slight X/Y/Z anisotropic fit; keep clean
                    sv = 0.5 * sv + 0.5 * sv_new
                    t = v_sub[idx[inlier]].mean(0) - ((c_sub[inlier] * sv).mean(0) @ R.T)
            pred_full = (c_sub * sv) @ R.T + t
            d_full, _ = tree.query(pred_full)
            med = float(np.median(d_full))
            p90 = float(np.percentile(d_full, 90))
            if best is None or med < best[0]:
                best = (med, p90, R, t, sv)

    med, p90, R, t, sv = best
    # Map target mesh back into unscaled canonical UE-cm space to isolate adapters & LMG201 bottom bar!
    v_canon = ((v - t) @ R) / sv
    d_to_c, _ = c_all_tree.query(v_canon)
    tri_d = d_to_c[f].mean(axis=1)
    tri_z_max = v_canon[f, 2].max(axis=1)
    tri_z_min = v_canon[f, 2].min(axis=1)
    # Upper adapter geometry (rising above rail crown or > 1.2mm away near top)
    adap_top = ((tri_d > 0.14) & (tri_z_max > -2.5)) | (tri_z_max > 0.12)
    adap_bot = (tri_d > 0.18) & (tri_z_min < -11.5)
    n_top = int(adap_top.sum())
    n_bot = int(adap_bot.sum())
    top_bb = None
    if n_top > 0:
        av = v_canon[np.unique(f[adap_top])]
        top_bb = {'min_cm': av.min(0).round(3).tolist(), 'max_cm': av.max(0).round(3).tolist()}
    bot_bb = None
    if n_bot > 0:
        bv = v_canon[np.unique(f[adap_bot])]
        bot_bb = {'min_cm': bv.min(0).round(3).tolist(), 'max_cm': bv.max(0).round(3).tolist()}

    yaw   = math.degrees(math.atan2(R[1, 0], R[0, 0]))
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, -R[2, 0]))))
    roll  = math.degrees(math.atan2(R[2, 1], R[2, 2]))

    results[key] = {
        'legacy_path': info['path'],
        'bb_verify_err_cm': round(bb_err, 5),
        'tris_total': int(len(f)),
        'adapter_top_tris': n_top,
        'adapter_bot_tris': n_bot,
        'median_err_mm': round(med * 10.0, 4),
        'p90_err_mm': round(p90 * 10.0, 4),
        'scale_xyz': [round(float(x), 6) for x in sv],
        'R': R.tolist(),
        't_cm': t.tolist(),
        'euler_deg': [round(roll, 2), round(pitch, 2), round(yaw, 2)],
        'legacy_min_cm': info['min_cm'],
        'legacy_max_cm': info['max_cm'],
        'adapter_top_bb': top_bb,
        'adapter_bot_bb': bot_bb,
    }
    print(f'{key:10s} | med={med*10:5.2f}mm p90={p90*10:5.2f}mm | s=({sv[0]:.4f},{sv[1]:.4f},{sv[2]:.4f}) | rpy=({roll:6.2f},{pitch:6.2f},{yaw:7.2f}) | top={n_top:5d} bot={n_bot:5d} | top_bb={top_bb}', flush=True)

(WORK / 'fit_transforms.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
print('ANALYZE_19_RG_DONE', flush=True)
