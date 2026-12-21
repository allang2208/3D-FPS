"""Prism Handstop (PRX-7H) Model R2 | Step 2: Organized 4K UV Packing (4096x3840 Active + 256px Adapter Strip).
Unwraps PRX_PolymerStippleBody directly from its clean UVStipple parameterization (split cleanly into
2 symmetrical Port & Starboard halves) for distortion-free, ultra-crisp 4K organic-labyrinth laser stippling!
Reserves top 256px (y >= 3840) for bespoke dark-anodized CNC handguard/rail adapters (1 Draw Call!).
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
UVS = d['uv_stip'].astype('d')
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

def planar_charts(P_use, F_sub, axis_snap=True):
    v = P_use[F_sub]
    n = unit(per_face(v))
    axes = np.eye(3)
    if not axis_snap:
        diags = [unit(np.roll(axes, 1, axis=0) * s + axes) for s in (1, -1)]
        axes = np.concatenate([axes] + diags)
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

def split_long_strip(ids, q, n_splits=2):
    if n_splits <= 1 or len(ids) < n_splits * 4:
        return [(ids, q)]
    u_min, u_max = float(q[:, :, 0].min()), float(q[:, :, 0].max())
    u_mid = q[:, :, 0].mean(axis=1)
    bins = np.clip(((u_mid - u_min) / max(1e-9, u_max - u_min) * n_splits).astype(int), 0, n_splits - 1)
    return [(ids[bins == k], q[bins == k]) for k in range(n_splits) if (bins == k).any()]

def build_charts():
    charts = []
    def add(ids, uv_arr, weight, oi_idx, max_aspect=None):
        if len(ids) == 0:
            return
        uv_c = (uv_arr - uv_arr.min((0, 1))) * weight
        ext = np.ptp(uv_c, axis=(0, 1))
        if ext.max() < 1e-6:
            return
        if max_aspect and ext[0] > ext[1] * max_aspect and len(ids) >= 12:
            splits = min(4, max(2, int(round(math.sqrt(ext[0] / max(1e-6, ext[1] * 2.1))))))
            for s_ids, s_uv in split_long_strip(ids, uv_c, splits):
                charts.append((s_ids, s_uv - s_uv.min((0, 1)), oi_idx))
        else:
            charts.append((ids, uv_c, oi_idx))

    for oi_idx, rec in enumerate(tags):
        ids = np.flatnonzero(OI == oi_idx)
        if not len(ids):
            continue
        label = rec['name']
        V = P[F[ids]]
        nn = unit(per_face(V))

        # Special clean parametric unwrap for PRX_PolymerStippleBody -> 2 distortion-free symmetrical shells!
        if rec.get('is_stip', 0):
            # Separate top/bottom caps from side sleeve
            is_cap = (np.abs(nn[:, 2]) > 0.92) & (V[:, :, 2].mean(axis=1) > -16.0)
            is_bot = (V[:, :, 2].min(axis=1) < -76.55)
            side_mask = (~is_cap) & (~is_bot)
            s_ids = ids[side_mask]
            # Map UVStipple to metric mm (perimeter ~ 76mm, height ~ 63mm) and split into Port (u>=0.5) & Stbd (u<0.5)!
            uv_s = UVS[s_ids].copy()
            q_s = np.stack([uv_s[:, :, 0] * 78.0, uv_s[:, :, 1] * 64.0], axis=-1)
            u_mid = uv_s[:, :, 0].mean(axis=1)
            port_m = u_mid >= 0.5
            for sub_m in (port_m, ~port_m):
                if sub_m.any():
                    sub_ids = s_ids[sub_m]
                    sub_q = q_s[sub_m]
                    # Ensure positive winding in UV space
                    det = np.linalg.det(sub_q[:, 1:] - sub_q[:, :1])
                    if (det < 0).mean() > 0.5:
                        sub_q[:, :, 0] = -sub_q[:, :, 0]
                    add(sub_ids, sub_q, 1.48, oi_idx)
            # Small hidden top cap + tip cap via planar chart
            rem_ids = ids[~side_mask]
            if len(rem_ids):
                for sub, q in planar_charts(P, F[rem_ids], axis_snap=True):
                    a_ids = rem_ids[sub]
                    z_avg = P[F[a_ids]][:, :, 2].mean()
                    add(a_ids, q, 0.22 if z_avg > -25.0 else 0.70, oi_idx)
            continue

        # Hero texel-density prioritization
        scale = 1.0
        if label in ('PRX_PortPlaque', 'PRX_StbdPlaque'):
            scale = 2.00  # Ultra-crisp /// PRX-7H & MIL-STD-1913 / HEX 4.0NM stencils!
        elif label in ('PRX_ClampSaddle', 'PRX_ClampJaw'):
            scale = 1.18
        elif label.startswith('PRX_HexScrew_') or label.startswith('PRX_HexNut_'):
            scale = 1.45  # Crisp 4K analytical hex socket & nut faces!
        elif label.startswith('PRX_CrossBoltShaft_') or label.startswith('PRX_NeckBronzeBar_'):
            scale = 1.38  # Crisp 10-turn stainless threads & 5-ribbed bronze core!
        elif label == 'PRX_BarricadeNoseShoe':
            scale = 1.35  # Crisp 3-groove conformal barricade shoe!
        elif label in ('PRX_RearPrismBackstrap', 'PRX_PrismNeckCollar'):
            scale = 1.08
        elif label.startswith('PRX_BodyPin_') or label.startswith('PRX_PinCollar_') or label.startswith('PRX_NeckBezel_'):
            scale = 1.20

        cyl_m = rec.get('cyl')
        if cyl_m and cyl_m[0] >= 0:
            ax, c_u, c_v = int(cyl_m[0]), float(cyl_m[1]), float(cyl_m[2])
            k_wall = np.abs(nn[:, ax]) < 0.45
            if k_wall.any():
                w_ids = ids[k_wall]
                q = unroll_cyl_wall(P[F[w_ids]], ax, (c_u, c_v))
                add(w_ids, q, scale, oi_idx, max_aspect=4.2)
                ids = ids[~k_wall]
                if not len(ids):
                    continue

        use_snap = label not in ('PRX_RearPrismBackstrap', 'PRX_BarricadeNoseShoe', 'PRX_PrismNeckCollar')
        for sub, q in planar_charts(P, F[ids], axis_snap=use_snap):
            a_ids = ids[sub]
            v_sub = P[F[a_ids]]
            area = float(np.linalg.norm(per_face(v_sub), axis=1).sum() * 0.5)
            nrm = unit(per_face(v_sub).sum(0))
            factor = 0.72 if area < 4.0 else 1.0
            # Down-weight hidden internal backsides & buried faces
            if label == 'PRX_PortPlaque' and nrm[1] < -0.5:
                factor = 0.18
            elif label == 'PRX_StbdPlaque' and nrm[1] > 0.5:
                factor = 0.18
            elif label == 'PRX_ClampSaddle' and nrm[1] > 0.90 and area > 20.0:
                factor = 1.40  # Port outer face carrying 7075-T6 & bronze witness dots!
            elif label == 'PRX_ClampJaw' and nrm[1] < -0.90 and area > 20.0:
                factor = 1.30  # Starboard outer face carrying bronze witness dots!
            elif label == 'PRX_ClampJaw' and nrm[1] > 0.85:
                factor = 0.28  # Hidden rail-facing back of jaw
            elif label == 'PRX_PrismNeckCollar' and abs(nrm[2]) > 0.90:
                factor = 0.22  # Buried top/bottom cap inside clamp/body
            elif label == 'PRX_RearPrismBackstrap' and nrm[0] > 0.70:
                factor = 0.20  # Buried inner face of backstrap inside polymer body
            elif label == 'PRX_BarricadeNoseShoe' and nrm[0] < -0.55:
                factor = 0.20  # Buried inner face of barricade shoe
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
                s1, s2 = c - a - dx, d_r - b - dy
                val = (min(s1, s2), max(s1, s2), b, a, False)
                if best is None or val < best:
                    best = val
            if dy <= c - a and dx <= d_r - b:
                s1, s2 = c - a - dy, d_r - b - dx
                val = (min(s1, s2), max(s1, s2), b, a, True)
                if best is None or val < best:
                    best = val
        if best is None:
            return None
        _, _, y, x, rot = best
        if rot:
            dx, dy = dy, dx
        chosen[int(i)] = (x + gap, y + gap, rot, dx - 2 * gap, dy - 2 * gap)
        X1, Y1 = x + dx, y + dy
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

def pack_slot(raw_charts, W, H, gap, iters=15):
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

def render_uv_preview(uv_full, out_png, util_pct, rate_px_mm, n_islands, reserved_y=3840):
    S = 2048
    img = np.full((S, S, 3), (24, 28, 33), dtype=np.uint8)
    for k in range(1, 16):
        g = int(k * S / 16)
        cv2.line(img, (g, 0), (g, S), (34, 39, 46), 1)
        cv2.line(img, (0, g), (S, g), (34, 39, 46), 1)
    ry = int(reserved_y * S / 4096)
    cv2.rectangle(img, (0, ry), (S, S), (36, 48, 56), -1)
    cv2.line(img, (0, ry), (S, ry), (60, 120, 220), 2)
    rng = np.random.default_rng(20261221)
    cols = rng.integers(68, 225, size=(len(tags) + 4, 3), dtype=np.uint8)
    pts_px = (uv_full * S).astype(np.int32)
    for k in range(len(F)):
        cv2.fillConvexPoly(img, pts_px[k], tuple(int(v) for v in cols[OI[k]]))
    for k in range(len(F)):
        cv2.polylines(img, [pts_px[k]], True, (18, 22, 26), 1, cv2.LINE_AA)
    img = img[::-1].copy()
    cv2.rectangle(img, (0, 0), (S, 62), (16, 20, 24), -1)
    cv2.putText(img, f'PRX-7H Prism Handstop 4K  |  4096x4096  |  Active Fill: {util_pct:.2f}%  |  {rate_px_mm:.1f} px/mm  |  {n_islands} islands',
                (26, 42), cv2.FONT_HERSHEY_SIMPLEX, 0.90, (230, 238, 244), 2, cv2.LINE_AA)
    cv2.putText(img, 'RESERVED 256px TOP STRIP (y>=3840): BESPOKE CNC HANDGUARD / RAIL ADAPTERS',
                (28, 108), cv2.FONT_HERSHEY_SIMPLEX, 0.84, (140, 195, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(out_png), img)

W, H, gap = 4096, 3840, 7
raw_c = build_charts()
uv_map, rate, n_raw, n_nest = pack_slot(raw_c, W, H, gap)

uv_all = np.zeros((len(F), 3, 2), dtype='d')
area_uv = 0.0
for j, (ids, placed) in uv_map.items():
    uv_all[ids] = placed / 4096.0
    v0, v1, v2 = placed[:, 0], placed[:, 1], placed[:, 2]
    area_uv += float(np.abs((v1[:, 0] - v0[:, 0]) * (v2[:, 1] - v0[:, 1]) - (v2[:, 0] - v0[:, 0]) * (v1[:, 1] - v0[:, 1])).sum() * 0.5)

util = 100.0 * area_uv / (W * H)
stats = {
    'name': 'PRX-7H Prism Handstop 4K (Slot 0)',
    'active_box': [W, H], 'util_pct': round(util, 2),
    'px_per_mm': round(float(rate), 2), 'raw_charts': n_raw, 'nested_islands': n_nest, 'tris': int(len(F)),
}
print(f'PRX_UV_DONE | fill={util:.2f}% ({W}x{H}) | rate={rate:.2f} px/mm | islands={n_nest} (raw {n_raw}) | tris={len(F)}', flush=True)
render_uv_preview(uv_all, work / 'uv_prx7h.png', util, rate, n_nest, 3840)
np.save(work / 'uv.npy', uv_all.astype('f'))
(work / 'uv_stats.json').write_text(json.dumps(stats, indent=2), encoding='utf-8')
