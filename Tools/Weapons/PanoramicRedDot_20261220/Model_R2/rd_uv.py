"""RD-01 Model R2 | Step 2: Organized Multi-Set 4K UV Unwrapping & Maximal-Rectangle Nested Packing.
  Slot 0 (Housing 4K) : 4096x3856 main body + bottom 240px reserved strip for bespoke weapon rail/slide adapters
  Slot 1 (Optics 4K)  : 4096x4096 collimator emitter barrel, baffles, micro-PV solar cell, tritium pips & brass turrets
  Slot 2 (Lens AR)    : 4096x4096 curved dichroic panoramic reflex lens & collimator sapphire window
  Slot 3 (Reticle)    : Centered unit-disc UV for crisp procedural 2 MOA ruby red dot shader
"""
import sys, json, math
import numpy as np
import cv2
from pathlib import Path
from scipy.sparse import coo_matrix, csgraph
from scipy.spatial import ConvexHull

sys.dont_write_bytecode = True
rl = Path(__file__).resolve().parents[2] / 'RedLaser_20261219'
sys.path.insert(0, str(rl))
from nest import nest

dst, work = (Path(p).resolve() for p in sys.argv[1:3])
d = np.load(work / 'low.npz')
P = d['p'].astype('d')
F = d['f']
OI = d['i']
SL = d['s']
tags = json.loads((work / 'low.json').read_text(encoding='utf-8'))

def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)

def per_face(v):
    return np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])

def islands(f, typ):
    n = len(f)
    if n == 0:
        return []
    ed = np.sort(np.stack((f, np.roll(f, -1, 1)), axis=-1).reshape(-1, 2), 1)
    key = ed[:, 0].astype('int64') * (int(ed.max()) + 2) + ed[:, 1]
    order = np.argsort(key)
    a, b = order[:-1], order[1:]
    k = key[a] == key[b]
    a, b = a[k] // 3, b[k] // 3
    k = typ[a] == typ[b]
    g = coo_matrix((np.ones(k.sum()), (a[k], b[k])), shape=(n, n))
    c, ids = csgraph.connected_components(g, directed=False)
    return [np.where(ids == j)[0] for j in range(c)]

def align_rect(q):
    v = q.reshape(-1, 2)
    if len(v) < 3:
        return q
    try:
        h = v[ConvexHull(v).vertices]
    except Exception:
        return q
    e = unit(h - np.roll(h, 1, 0))
    R = np.stack([e, np.stack([-e[:, 1], e[:, 0]], axis=-1)], axis=-1)
    proj = v @ R
    area = np.prod(np.ptp(proj, axis=1), axis=1)
    j = int(area.argmin())
    base_area = float(np.prod(np.ptp(v, axis=0)))
    out = q @ R[j] if area[j] < base_area * 0.95 else q.copy()
    ext = np.ptp(out, axis=(0, 1))
    if ext[1] > ext[0] * 1.15:
        out = np.stack([out[:, :, 1], -out[:, :, 0]], axis=-1)
    return out

def planar_charts(P_all, F_sub, axis_snap=True):
    v = P_all[F_sub]
    n = unit(per_face(v))
    axes = np.eye(3)
    if not axis_snap:
        axes = np.concatenate([axes] + [unit(np.roll(axes, 1, axis=0) * s + axes) for s in (1, -1)])
    axes = np.concatenate([axes, -axes])
    group = (n @ axes.T).argmax(1)
    for ids in islands(F_sub, group):
        normal = unit(per_face(v[ids]).sum(0))
        u = unit(np.cross(np.eye(3)[int(np.abs(normal).argmin())], normal))
        R = np.stack([u, np.cross(normal, u)], axis=-1)
        q = v[ids] @ R
        cross = np.linalg.det(q[:, 1:] - q[:, :1])
        if (cross <= 1e-11).any():
            N_ax = axes[group[ids[0]]]
            U_ax = unit(np.cross(np.eye(3)[int(np.abs(N_ax).argmin())], N_ax))
            q = v[ids] @ np.stack([U_ax, np.cross(N_ax, U_ax)], axis=-1)
        yield ids, align_rect(q)

def unroll_cyl_wall(V_sub, ax, center_uv=(0.0, 0.0)):
    other = [a for a in range(3) if a != ax]
    v2 = V_sub[:, :, other] - np.array(center_uv)[None, None, :]
    ang = np.arctan2(v2[:, :, 1], v2[:, :, 0])
    wrap = (np.ptp(ang, axis=1) > math.pi)[:, None] & (ang < 0)
    ang = ang + wrap * math.tau
    rad = float(np.linalg.norm(v2, axis=2).mean())
    q = np.stack([ang * rad, V_sub[:, :, ax]], axis=2)
    if np.linalg.det(q[0, 1:] - q[0, :1]) < 0:
        q[:, :, 0] *= -1.0
    return q

def unroll_arch_band(V_sub, center_yz=(0.0, 32.5)):
    """Unroll panoramic optical hood & inner frame arch walls cleanly into straight horizontal ribbons!"""
    v_yz = V_sub[:, :, [1, 2]] - np.array(center_yz)[None, None, :]
    ang = np.arctan2(v_yz[:, :, 1], v_yz[:, :, 0])
    wrap = (np.ptp(ang, axis=1) > math.pi)[:, None] & (ang < 0)
    ang = ang + wrap * math.tau
    rad = float(np.linalg.norm(v_yz, axis=2).mean())
    q = np.stack([ang * rad, V_sub[:, :, 0]], axis=2)
    if np.linalg.det(q[0, 1:] - q[0, :1]) < 0:
        q[:, :, 0] *= -1.0
    return q

def split_long_strip(ids, q, n_splits=2):
    if n_splits <= 1 or len(ids) < n_splits * 4:
        return [(ids, q)]
    u_min = float(q[:, :, 0].min())
    u_max = float(q[:, :, 0].max())
    u_mid = q[:, :, 0].mean(axis=1)
    bins = np.clip(((u_mid - u_min) / max(1e-9, u_max - u_min) * n_splits).astype(int), 0, n_splits - 1)
    return [(ids[bins == k], q[bins == k]) for k in range(n_splits) if (bins == k).any()]

def build_slot_charts(slot_id):
    charts = []
    def add(ids, uv_arr, weight, oi_idx, max_aspect=None):
        if len(ids) == 0:
            return
        uv_c = (uv_arr - uv_arr.min((0, 1))) * weight
        ext = np.ptp(uv_c, axis=(0, 1))
        if ext.max() < 1e-6:
            return
        if max_aspect and ext[0] > ext[1] * max_aspect and len(ids) >= 12:
            splits = min(4, max(2, int(round(math.sqrt(ext[0] / max(1e-6, ext[1] * 2.5))))))
            for s_ids, s_uv in split_long_strip(ids, uv_c, splits):
                charts.append((s_ids, s_uv - s_uv.min((0, 1)), oi_idx))
        else:
            charts.append((ids, uv_c, oi_idx))

    for oi_idx, rec in enumerate(tags):
        if rec['slot'] != slot_id:
            continue
        ids = np.flatnonzero(OI == oi_idx)
        if not len(ids):
            continue
        label = rec['name']
        V = P[F[ids]]
        nn = unit(per_face(V))

        # Hero texel-density priority weights
        scale = 1.0
        if slot_id == 0:
            if label == 'Port ID ceramic plate':
                scale = 2.05
            elif label in ('CR2032 cap crown', 'Keypad button plus', 'Keypad button minus', 'Port rail clamp bar'):
                scale = 1.55
            elif label in ('Titanium armor hood', 'Front armor nose bumper', 'Billet receiver chassis',
                           'Clamp relief recess', 'Keypad anti-snag guard', 'Optical inner frame'):
                scale = 1.25
            elif 'Torx' in label or 'screw' in label or 'cross-bolt' in label:
                scale = 1.20
            elif label in ('Lens nitrile seal gasket', 'Battery O-ring', 'Picatinny recoil lug', 'Upper rail clamp deck'):
                scale = 0.52
        elif slot_id == 1:
            if label == 'Ambient PV silicon cell':
                scale = 1.80
            elif 'brass dial' in label or 'collar' in label:
                scale = 1.65
            elif 'Collimator' in label:
                scale = 1.35
            elif label == 'Emitter canyon floor':
                scale = 0.55

        # 1) Panoramic Optical Arch Tubes -> unroll outer/inner curved bands cleanly into straight strips!
        if label in ('Titanium armor hood', 'Optical inner frame', 'Lens nitrile seal gasket'):
            wall_m = np.abs(nn[:, 0]) < 0.52
            if wall_m.any():
                w_ids = ids[wall_m]
                Vw = P[F[w_ids]]
                rad_w = np.hypot(Vw[:, :, 1], Vw[:, :, 2] - 32.5)
                r_mid = float(rad_w.mean())
                io_grp = (rad_w.mean(axis=1) > r_mid).astype(np.int32)
                for sub_c in islands(F[w_ids], io_grp):
                    sg = w_ids[sub_c]
                    q = unroll_arch_band(P[F[sg]])
                    wt = scale * (0.72 if io_grp[sub_c[0]] == 0 else 1.0)
                    add(sg, q, wt, oi_idx, max_aspect=6.0)
                ids = ids[~wall_m]
                if not len(ids):
                    continue
                V = P[F[ids]]; nn = unit(per_face(V))

        # 2) Cylindrical bosses, knurled CR2032 cap, washers & click turret collars -> straight lateral ribbons!
        cyl_m = rec.get('cyl')
        if cyl_m and cyl_m[0] >= 0:
            ax, c_u, c_v = int(cyl_m[0]), float(cyl_m[1]), float(cyl_m[2])
            k_wall = np.abs(nn[:, ax]) < 0.45
            if k_wall.any():
                w_ids = ids[k_wall]
                other = [a for a in range(3) if a != ax]
                v2 = P[F[w_ids]][:, :, other] - np.array([c_u, c_v])[None, None, :]
                rad = np.linalg.norm(v2, axis=2)
                if rad.max() > 0.1 and rad.min() > 0.48 * rad.max():
                    for sub_c in islands(F[w_ids], np.zeros(len(w_ids), dtype=np.int32)):
                        sg = w_ids[sub_c]
                        q = unroll_cyl_wall(P[F[sg]], ax, (c_u, c_v))
                        add(sg, q, scale, oi_idx, max_aspect=6.5)
                    ids = ids[~k_wall]
                    if not len(ids):
                        continue
                    V = P[F[ids]]; nn = unit(per_face(V))

        # 3) Curved AR Panoramic Glass (Slot 2) -> clean zero-stretch planar YZ projection!
        if slot_id == 2:
            if 'panoramic lens' in label:
                front = nn[:, 0] <= 0.0
                for sub_m, wt in ((front, 1.0), (~front, 0.72)):
                    if not sub_m.any():
                        continue
                    q = V[sub_m][:, :, [1, 2]].copy()
                    if np.linalg.det(q[0, 1:] - q[0, :1]) < 0:
                        q[:, :, 0] *= -1.0
                    add(ids[sub_m], q, wt, oi_idx)
            else:
                # Tiny collimator sapphire window
                for sub, q in planar_charts(P, F[ids], axis_snap=True):
                    add(ids[sub], q, 0.85, oi_idx)
            continue

        # 4) Reticle (Slot 3) -> handled analytically after pack_slot
        if slot_id == 3:
            continue

        # 5) Axis-snapped orthogonal planar charts (crisp, aligned, zero distortion!)
        use_snap = not label.startswith(('Billet receiver chassis', 'Hood buttress'))
        for sub, q in planar_charts(P, F[ids], axis_snap=use_snap):
            a_ids = ids[sub]
            area = float(np.linalg.norm(per_face(P[F[a_ids]]), axis=1).sum() * 0.5)
            nrm = unit(per_face(P[F[a_ids]]).sum(0))
            factor = 0.70 if area < 3.5 else 1.0
            # Shrink hidden back-faces of plates/buttons/clamp bars so hero faces get maximum 4K pixels!
            if label == 'Port ID ceramic plate' and nrm[1] > 0.7:
                factor = 0.16
            elif label == 'CR2032 cap crown' and nrm[1] < -0.7:
                factor = 0.18
            elif label.startswith('Keypad button') and nrm[1] > 0.7:
                factor = 0.18
            elif label == 'Ambient PV silicon cell' and nrm[2] < -0.7:
                factor = 0.18
            elif label == 'Billet receiver chassis' and nrm[2] < -0.85:
                factor = 0.25
            add(a_ids, q, scale * factor, oi_idx)

    return charts

def fit_rects(dims, w, h, gap, scale, policy=0.62):
    sizes = np.maximum(np.ceil(dims * scale), 2).astype(int) + 2 * gap
    free = [(0, 0, w, h)]
    chosen = {}
    if policy == -2:
        order = np.argsort(-sizes[:, 1] * 10000 - sizes[:, 0])
    elif policy == -1:
        order = np.argsort(-np.prod(sizes, axis=1))
    else:
        order = np.argsort(-(sizes.max(1) + sizes.min(1) * policy))
    for i in order:
        dx, dy = sizes[i].tolist()
        best = None
        for a, b, c, d_r in free:
            if dx <= c - a and dy <= d_r - b:
                s1 = c - a - dx; s2 = d_r - b - dy
                val = (min(s1, s2), max(s1, s2), b, a, False)
                if best is None or val < best:
                    best = val
            if dy <= c - a and dx <= d_r - b:
                s1 = c - a - dy; s2 = d_r - b - dx
                val = (min(s1, s2), max(s1, s2), b, a, True)
                if best is None or val < best:
                    best = val
        if best is None:
            return None
        _, _, y, x, rot = best
        if rot:
            dx, dy = dy, dx
        chosen[int(i)] = (x + gap, y + gap, rot, dx - 2 * gap, dy - 2 * gap)
        X1 = x + dx; Y1 = y + dy
        orig, new = [], []
        for a, b, c, d_r in free:
            if x >= c or y >= d_r or X1 <= a or Y1 <= b:
                orig.append((a, b, c, d_r)); continue
            if b < y: new.append((a, b, c, y))
            if a < x: new.append((a, b, x, d_r))
            if d_r > Y1: new.append((a, Y1, c, d_r))
            if c > X1: new.append((X1, b, c, d_r))
        for a, b, c, d_r in sorted(set(new), key=lambda r: -(r[2] - r[0]) * (r[3] - r[1])):
            if c - a < 2 * gap + 2 or d_r - b < 2 * gap + 2:
                continue
            if not any(l <= a and t <= b and r >= c and u >= d_r for l, t, r, u in orig):
                orig.append((a, b, c, d_r))
        free = orig
    return chosen

def pack_slot(raw_charts, W, H, gap, iters=14):
    nested = nest([(ids, q) for ids, q, _ in raw_charts])
    dims = np.array([np.ptp(q, axis=(0, 1)) for _, q in nested])
    best_res = None
    for pol in (-2, -1, 0.0, 0.18, 0.36, 0.55, 0.72, 0.92, 1.15):
        lo = 0.0
        hi = float(np.sqrt((W * H) / max(1e-6, np.prod(dims, axis=1).sum()))) * 1.05
        win = None
        for _ in range(iters):
            mid = 0.5 * (lo + hi)
            if np.prod(np.ceil(dims * mid) + 2 * gap, axis=1).sum() > W * H:
                hi = mid; continue
            res = fit_rects(dims, W, H, gap, mid, pol)
            if res is None:
                hi = mid
            else:
                win = res; lo = mid
        if win is not None and (best_res is None or lo > best_res[0]):
            best_res = (lo, win, nested)
    if best_res is None:
        raise RuntimeError(f'Failed to pack {len(nested)} charts into {W}x{H}')
    rate, win, nested_use = best_res
    uv_out = {}
    for j, (x, y, rot, dx, dy) in win.items():
        ids, q = nested_use[j]
        if rot:
            q = np.stack([q[:, :, 1], q[:, :, 0].max() - q[:, :, 0]], axis=-1)
        q_norm = q / np.maximum(q.max((0, 1)), 1e-14)
        placed = np.array([x, y], dtype='d') + q_norm * np.array([dx, dy], dtype='d')
        uv_out[j] = (ids, placed)
    return uv_out, rate, len(raw_charts), len(nested_use)

def render_uv_preview(uv_full, tri_ids, slot_name, out_png, util_pct, rate_px_mm, n_islands, reserved_y=None):
    S = 2048
    img = np.full((S, S, 3), (24, 28, 33), dtype=np.uint8)
    for k in range(1, 16):
        g = int(k * S / 16)
        cv2.line(img, (g, 0), (g, S), (34, 39, 46), 1)
        cv2.line(img, (0, g), (S, g), (34, 39, 46), 1)
    if reserved_y is not None:
        ry = int(reserved_y * S / 4096)
        cv2.rectangle(img, (0, ry), (S, S), (36, 48, 56), -1)
        cv2.line(img, (0, ry), (S, ry), (60, 120, 220), 2)
        cv2.putText(img, 'RESERVED 240px STRIP: BESPOKE WEAPON RAIL / SLIDE ADAPTERS', (40, ry + 68),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.05, (140, 195, 255), 2, cv2.LINE_AA)
    rng = np.random.default_rng(20261220)
    cols = rng.integers(68, 225, size=(len(tags) + 4, 3), dtype=np.uint8)
    pts_px = (uv_full[tri_ids] * S).astype(np.int32)
    oi_sub = OI[tri_ids]
    for k in range(len(tri_ids)):
        c = tuple(int(v) for v in cols[oi_sub[k]])
        cv2.fillConvexPoly(img, pts_px[k], c)
    for k in range(len(tri_ids)):
        cv2.polylines(img, [pts_px[k]], True, (18, 22, 26), 1, cv2.LINE_AA)
    img = img[::-1].copy()
    cv2.rectangle(img, (0, 0), (S, 68), (16, 20, 24), -1)
    cv2.putText(img, f'{slot_name}  |  4096x4096  |  Fill: {util_pct:.2f}%  |  {rate_px_mm:.1f} px/mm  |  {n_islands} islands',
                (28, 46), cv2.FONT_HERSHEY_SIMPLEX, 1.12, (230, 238, 244), 2, cv2.LINE_AA)
    cv2.imwrite(str(out_png), img)

uv_all = np.zeros((len(F), 3, 2), dtype='d')
stats = {}

for slot_id, sname, W, H, gap, res_y in [
    (0, 'Slot 0 • M_RD01_Housing_4K', 4096, 3856, 7, 3856),
    (1, 'Slot 1 • M_RD01_Optics_4K',  4096, 4096, 8, None),
    (2, 'Slot 2 • M_RD01_Lens_AR',    4096, 4096, 12, None),
]:
    raw_c = build_slot_charts(slot_id)
    uv_map, rate, n_raw, n_nest = pack_slot(raw_c, W, H, gap)
    tri_list = []
    area_uv = 0.0
    for j, (ids, placed) in uv_map.items():
        uv_all[ids] = placed / 4096.0
        tri_list.append(ids)
        v0, v1, v2 = placed[:, 0], placed[:, 1], placed[:, 2]
        area_uv += float(np.abs((v1[:, 0] - v0[:, 0]) * (v2[:, 1] - v0[:, 1]) - (v2[:, 0] - v0[:, 0]) * (v1[:, 1] - v0[:, 1])).sum() * 0.5)
    t_ids = np.concatenate(tri_list)
    util = 100.0 * area_uv / (W * H)
    stats[f'slot{slot_id}'] = {
        'name': sname, 'active_box': [W, H], 'util_pct': round(util, 2),
        'px_per_mm': round(float(rate), 2), 'raw_charts': n_raw, 'nested_islands': n_nest, 'tris': int(len(t_ids)),
    }
    print(f'UV {sname:30s}: fill={util:.2f}% ({W}x{H}) rate={rate:.2f} px/mm islands={n_nest} (raw {n_raw}) tris={len(t_ids)}', flush=True)
    render_uv_preview(uv_all, t_ids, sname, work / f'uv_slot{slot_id}.png', util, rate, n_nest, res_y)

# Slot 3 (Reticle): exact unit-disc UV centered at (0.5, 0.5) for r_dot = 2.40 mm
rt_ids = np.flatnonzero(SL == 3)
if len(rt_ids):
    Vr = P[F[rt_ids]]
    # Y in [-2.40..+2.40], Z in [30.10..34.90] -> inscribed circle radius 0.5 around (0.5, 0.5)
    u_r = 0.5 + Vr[:, :, 1] / (2.0 * 2.40)
    v_r = 0.5 + (Vr[:, :, 2] - 32.50) / (2.0 * 2.40)
    uv_all[rt_ids] = np.stack([u_r, v_r], axis=-1)
    stats['slot3'] = {'name': 'Slot 3 • M_RD01_Reticle', 'tris': int(len(rt_ids)), 'uv': 'centered_unit_disc_r2.40mm'}

np.save(work / 'uv.npy', uv_all.astype('f'))
(work / 'uv_stats.json').write_text(json.dumps(stats, indent=2), encoding='utf-8')
print('RD01_UV_DONE', flush=True)
