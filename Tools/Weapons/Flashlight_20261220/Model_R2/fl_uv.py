"""FL-01 Model R2 | Step 2: Organized Multi-Set 4K UV Unwrapping & Maximal-Rectangle Nested Packing.
Ultra-clean straightened strips, axis-aligned orthogonal islands, split long ribbons & nested cutout packing:
  Slot 0 (Housing 4K) : 4096x3856 body + bottom 240px reserved strip for weapon-specific fitted rail shims
  Slot 1 (Optics 4K)  : 4096x4096 dedicated optical chamber (deep parabolic mirror reflector, MCPCB, quad-die LED)
  Slot 2 (Lens AR)    : 4096x4096 crystal front lens & LED primary dome

Run with system Python + cached Embree/SciPy/OpenCV PYTHONPATH:
  python -u fl_uv.py <dst-dir> <work-dir>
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

def split_long_strip(ids, q, n_splits=2):
    """Split an ultra-wide rectangular UV strip cleanly along U into n_splits balanced horizontal strips."""
    if n_splits <= 1 or len(ids) < n_splits * 4:
        return [(ids, q)]
    u_min = float(q[:, :, 0].min())
    u_max = float(q[:, :, 0].max())
    u_mid = q[:, :, 0].mean(axis=1)
    bins = np.clip(((u_mid - u_min) / max(1e-9, u_max - u_min) * n_splits).astype(int), 0, n_splits - 1)
    out = []
    for k in range(n_splits):
        m = (bins == k)
        if m.any():
            out.append((ids[m], q[m]))
    return out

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

        # --- Texel density priority weights ---
        scale = 1.0
        if slot_id == 0:
            if label.startswith('ID ceramic field'):
                scale = 1.80
            elif label.startswith(('Lamp head', 'Armored mid-body shroud', 'Strike bezel', 'Optical accent ring',
                                   'Switch rubber pad', 'Rail bracket', 'Clamp jaw', 'Clamp relief recess',
                                   'Tail plunger', 'Tailcap shroud', 'Switch metal bezel')):
                scale = 1.30
            elif label.startswith('Cooling fin'):
                scale = 0.88
            elif label.startswith(('Head seal', 'Head-neck seal', 'Tail O-ring', 'ID seam', 'Switch bed',
                                   'Switch inner', 'Saddle reveal', 'Heatsink core', '18650 battery tube',
                                   'Head vent floor', 'Head top floor', 'Grip floor', 'Front floor', 'Picatinny recoil')):
                scale = 0.44
        elif slot_id == 1:
            if label.startswith(('LED die', 'LED ceramic MCPCB', 'MCPCB solder pad')):
                scale = 2.60
            elif label.startswith('Deep parabolic reflector'):
                scale = 1.65
            elif label.startswith(('Optical floor', 'Baffle flute')):
                scale = 0.42
        else:
            scale = 1.00 if 'crystal lens' in label else 0.72

        lathe = rec.get('lathe')
        # 1) Recessed Torx sockets (-1) & rounded-racetrack EPDM rubber traction ribs (-2)
        if lathe and lathe[0] in (-1, -2):
            method, n_f, a_p, b_p, c_p = lathe
            n = int(n_f)
            local = F[ids] - F[ids].min()
            row = local // n
            col = local % n
            back = np.max(row, axis=1) == 0
            if method == -1:
                theta = col * math.tau / n
                profile = np.array([1.87, 1.80, 1.74, 1.59, 1.35, 1.26, 1.14, 1.04, .761, .653, .389, .316])
                wave = np.array([0.] * 8 + [.067, .067, .065, .056])
                rad = a_p * (profile[row] + wave[row] * (np.cos(6 * theta) + .115 * np.cos(12 * theta)))
                q = np.stack((rad * np.cos(theta), rad * np.sin(theta)), axis=2)
                prio = 1.15 if a_p >= 1.8 else 1.25
            else:
                steps = n // 2
                theta = (col % steps) * math.pi / (steps - 1)
                sign = np.where(col < steps, 1.0, -1.0)
                arc = np.array([.57 * b_p + .86 * c_p, .48 * b_p + .45 * c_p, .41 * b_p + .24 * c_p,
                                .32 * b_p + .08 * c_p, .135 * b_p])
                q = np.stack([sign * arc[row] * np.cos(theta), sign * (a_p + arc[row] * np.sin(theta))], axis=2)
                prio = 1.22
            for subset, wt in ((~back, prio), (back, 0.16)):
                if not subset.any():
                    continue
                coords = q[subset].copy()
                if np.linalg.det(coords[0, 1:] - coords[0, :1]) < 0:
                    coords[:, :, 0] *= -1.0
                add(ids[subset], coords, wt, oi_idx)
            continue

        # 2) Pure turned rings & parabolic reflector & fluted rings -> STRAIGHTENED HORIZONTAL RECTANGULAR RIBBONS!
        turn_m = rec.get('turn')
        if turn_m:
            ax, u0, v0, n_f, lv_f = turn_m
            ax, n, levels = int(ax), int(n_f), int(lv_f)
            base = int(F[ids].min())
            nv_obj = int(F[ids].max()) - base + 1
            if nv_obj == n * levels:
                grid = P[base:base + n * levels].reshape(levels, n, 3)
                a = F[ids] - base
                s = a % n
                h = a // n
                s[(np.ptp(s, axis=1) > 1)[:, None] & (s == 0)] = n
                h[(np.ptp(h, axis=1) > 1)[:, None] & (h == 0)] = levels
                rates = np.linalg.norm(grid[:, 0] - grid[:, 1], axis=1)
                length = float(rates.mean() * n)
                walk = np.r_[0.0, np.linalg.norm(np.diff(np.r_[grid[:, 0], grid[:1, 0]], axis=0), axis=1).cumsum()]
                if label.startswith('Deep parabolic reflector'):
                    # Split into 2 clean 180-deg inner mirror bricks (eliminates width cap -> 82%+ Optics UV fill!)
                    inner_mask = h.max(axis=1) <= (levels - 3)
                    for sub_m, wt, n_sp in ((inner_mask, scale, 2), (~inner_mask, 0.24, 2)):
                        if not sub_m.any():
                            continue
                        q = np.stack((s[sub_m] / n * length, walk[h[sub_m]]), axis=2)
                        if np.linalg.det(q[0, 1:] - q[0, :1]) < 0:
                            q[:, :, 0] *= -1.0
                        for sp_ids, sp_q in split_long_strip(ids[sub_m], q, n_sp):
                            add(sp_ids, sp_q, wt, oi_idx)
                else:
                    q = np.stack((s / n * length, walk[h]), axis=2)
                    if np.linalg.det(q[0, 1:] - q[0, :1]) < 0:
                        q[:, :, 0] *= -1.0
                    add(ids, q, scale, oi_idx, max_aspect=7.5)
                continue

        # 3) Cooling Fins -> UNROLL ANNULAR FIN PROFILE INTO 2 RAZOR-STRAIGHT RIBBONS (ZERO DONUT WASTE!)
        if label.startswith('Cooling fin'):
            # Separate tiny flat side relief faces (|ny| > 0.96) from annular lathe fin (top Z>=0 and bottom Z<0)
            flat_relief = np.abs(nn[:, 1]) > 0.95
            ann_ids = ids[~flat_relief]
            if len(ann_ids):
                V_a = P[F[ann_ids]]
                fx_c = float(V_a[:, :, 0].mean())
                r_a = np.hypot(V_a[:, :, 1], V_a[:, :, 2])
                ang_a = np.arctan2(V_a[:, :, 2], V_a[:, :, 1])  # [-pi, pi]: top >= 0, bottom < 0
                r_mid = float(r_a.mean())
                # Split cleanly along Z=0 plane (right across the flat side relief cuts!) -> 2 zero-wrap ribbons!
                top_m = V_a[:, :, 2].mean(axis=1) >= 0.0
                for half_m in (top_m, ~top_m):
                    if not half_m.any():
                        continue
                    sub_ids = ann_ids[half_m]
                    Vh = P[F[sub_ids]]
                    ah = np.arctan2(Vh[:, :, 2], Vh[:, :, 1])
                    wrap = (np.ptp(ah, axis=1) > math.pi)[:, None] & (ah < 0)
                    ah = ah + wrap * math.tau
                    # Unwrap front/outer/back profile smoothly via signed meridian arc around fin cross-section!
                    rh = np.hypot(Vh[:, :, 1], Vh[:, :, 2])
                    dx = Vh[:, :, 0] - fx_c
                    # Partition into front slope (nx < -0.2), outer rim (|nx| <= 0.2), back slope (nx > 0.2)
                    n_h = unit(per_face(Vh))
                    for f_mask, u_sign in ((n_h[:, 0] < -0.25, -1.0), (np.abs(n_h[:, 0]) <= 0.25, 0.0), (n_h[:, 0] > 0.25, 1.0)):
                        if not f_mask.any():
                            continue
                        ss = sub_ids[f_mask]
                        aa = ah[f_mask]
                        if u_sign == 0.0:
                            q = np.stack([aa * r_mid, Vh[f_mask, :, 0]], axis=2)
                        else:
                            q = np.stack([aa * r_mid, rh[f_mask]], axis=2)
                        if np.linalg.det(q[0, 1:] - q[0, :1]) < 0:
                            q[:, :, 0] *= -1.0
                        add(ss, q, scale, oi_idx)
            ids = ids[flat_relief]
            if not len(ids):
                continue

        # 4) Knurled extrusion (Tailcap 56 flutes) -> split into 2 neat straightened zig-zag ribbons + caps
        knurl_m = rec.get('knurl')
        if knurl_m:
            ax, n_f = int(knurl_m[0]), int(knurl_m[1])
            k_wall = np.abs(nn[:, ax]) < 0.5
            base = int(F[ids].min())
            if k_wall.any() and int(F[ids].max()) - base + 1 == n_f * 2:
                ring_pts = P[base:base + n_f]
                walk = np.r_[0.0, np.linalg.norm(np.diff(np.r_[ring_pts, ring_pts[:1]], axis=0), axis=1).cumsum()]
                s = (F[ids[k_wall]] - base) % n_f
                s[(np.ptp(s, axis=1) > 1)[:, None] & (s == 0)] = n_f
                q = np.stack((walk[s], V[k_wall, :, ax]), axis=2)
                if np.linalg.det(q[0, 1:] - q[0, :1]) < 0:
                    q[:, :, 0] *= -1.0
                add(ids[k_wall], q, scale * 1.05, oi_idx, max_aspect=6.5)
                ids = ids[~k_wall]
                V = P[F[ids]]
                nn = unit(per_face(V))

        # 5) Convex AR crystal lens & LED silicone dome -> balanced clean circles!
        if rec.get('lens_disc'):
            front = nn[:, 0] <= 0.0
            for sub_m, wt in ((front, scale), (~front, scale * 0.62)):
                if not sub_m.any():
                    continue
                q = V[sub_m][:, :, [1, 2]].copy()
                if np.linalg.det(q[0, 1:] - q[0, :1]) < 0:
                    q[:, :, 0] *= -1.0
                add(ids[sub_m], q, wt, oi_idx)
            continue

        # 6) Cylindrical discs, battery tube, strike bezel, tailcap shroud -> straight lateral ribbons!
        cyl_m = rec.get('cyl')
        if cyl_m or rec.get('cyl_bezel') or label.startswith('Tailcap shroud'):
            ax = int(cyl_m[0]) if cyl_m else 0
            c_uv = (float(cyl_m[1]), float(cyl_m[2])) if cyl_m else (0.0, 0.0)
            k_wall = np.abs(nn[:, ax]) < 0.42
            if k_wall.any():
                wall_ids = ids[k_wall]
                other = [a for a in range(3) if a != ax]
                v2 = P[F[wall_ids]][:, :, other] - np.array(c_uv)[None, None, :]
                rad = np.linalg.norm(v2, axis=2)
                if rad.max() > 0.1 and (rad.min() > 0.55 * rad.max()):
                    if label.startswith(('Strike bezel', 'Tailcap shroud')):
                        r_mid = 0.5 * (rad.min() + rad.max())
                        in_out = (rad.mean(axis=1) > r_mid).astype(np.int32)
                    else:
                        in_out = np.zeros(len(wall_ids), dtype=np.int32)
                    for sub_c in islands(F[wall_ids], in_out):
                        sub_g = wall_ids[sub_c]
                        q = unroll_cyl_wall(P[F[sub_g]], ax, c_uv)
                        wt = scale * (0.60 if (label.startswith(('Strike bezel', 'Tailcap shroud')) and in_out[sub_c[0]] == 0) else 1.0)
                        add(sub_g, q, wt, oi_idx, max_aspect=7.5)
                    ids = ids[~k_wall]

        if not len(ids):
            continue

        # 7) Axis-snapped orthogonal planar charts (axis_snap=True keeps bevels cleanly stitched -> super tidy islands!)
        # For octagonal lamp head & armored shroud, use 45-deg bands on their 4 diagonal bevel panels ONLY
        use_snap = not label.startswith(('Lamp head', 'Armored mid-body shroud'))
        for sub, q in planar_charts(P, F[ids], axis_snap=use_snap):
            a_ids = ids[sub]
            area = float(np.linalg.norm(per_face(P[F[a_ids]]), axis=1).sum() * 0.5)
            factor = 0.65 if area < 4.5 else 1.0
            nrm = unit(per_face(P[F[a_ids]]).sum(0))
            if label.startswith('ID ceramic field'):
                side_s = -1.0 if '-1' in label else 1.0
                if nrm[1] * side_s < -0.7:
                    factor = 0.18
            elif label.startswith(('Head vent floor', 'Head top floor', 'Grip floor', 'Front floor', 'Clamp relief recess')):
                if area > 2.0 and np.dot(nrm, P[F[a_ids]].mean((0, 1))) < 0:
                    factor = 0.22
            elif label.startswith(('Switch rubber pad', 'Switch metal bezel', 'Switch inner gasket', 'Switch bed')) and nrm[2] < -0.8:
                factor = 0.20
            elif label.startswith('Tail plunger') and nrm[0] < -0.8:
                factor = 0.20
            elif label.startswith(('Rail bracket', 'Saddle carrier')) and nrm[2] > 0.9:
                factor = 0.24
            elif label.startswith(('LED die', 'LED ceramic MCPCB', 'MCPCB solder pad')) and nrm[0] > 0.8:
                factor = 0.20
            elif label.startswith('Optical floor'):
                factor = 0.35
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
        img[g, :] = (34, 40, 47)
        img[:, g] = (34, 40, 47)
    if reserved_y is not None:
        ry = int((1.0 - reserved_y / 4096.0) * S)
        img[:ry, :] = (32, 37, 45)
        cv2.line(img, (0, ry), (S, ry), (60, 155, 215), 2)
        cv2.putText(img, 'RESERVED STRIP FOR WEAPON-SPECIFIC FITTED RAIL SHIMS (240 PX)', (24, max(28, ry - 14)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.72, (115, 195, 240), 2, cv2.LINE_AA)
    rng = np.random.default_rng(42)
    palette = rng.integers(75, 212, size=(len(tags) + 4, 3), dtype=np.uint8)
    sub_uv = uv_full[tri_ids]
    sub_oi = OI[tri_ids]
    pts_px = np.rint(np.stack([sub_uv[:, :, 0] * (S - 1), (1.0 - sub_uv[:, :, 1]) * (S - 1)], axis=-1)).astype(np.int32)
    for idx_t in range(len(tri_ids)):
        c = tuple(int(v) for v in palette[sub_oi[idx_t]])
        cv2.fillConvexPoly(img, pts_px[idx_t], c)
    for idx_t in range(len(tri_ids)):
        cv2.polylines(img, [pts_px[idx_t]], True, (18, 22, 26), 1, cv2.LINE_AA)
    cv2.rectangle(img, (16, S - 78), (1180, S - 16), (16, 20, 25), -1)
    cv2.rectangle(img, (16, S - 78), (1180, S - 16), (55, 155, 215), 2)
    info_txt = f'FL-01 {slot_name}  |  4096x4096  |  UV Fill: {util_pct:.2f}%  |  {n_islands} islands  |  {rate_px_mm:.1f} px/mm'
    cv2.putText(img, info_txt, (32, S - 38), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (234, 242, 248), 2, cv2.LINE_AA)
    cv2.imwrite(str(out_png), img)

uv_all = np.zeros((len(F), 3, 2), dtype='float64')
stats = {}

slot_configs = [
    (0, 'Housing_4K', 4096, 3856, 5),
    (1, 'Optics_4K',  4096, 4096, 6),
    (2, 'Lens_AR',    4096, 4096, 12),
]

for sid, sname, W_s, H_s, gap_s in slot_configs:
    raw = build_slot_charts(sid)
    placed_map, rate, n_raw, n_nest = pack_slot(raw, W_s, H_s, gap_s)
    tri_list = []
    for ids, pl in placed_map.values():
        uv_all[ids] = pl / 4096.0
        tri_list.append(ids)
    tri_ids = np.concatenate(tri_list)
    sub_uv = uv_all[tri_ids]
    area_full = float(np.abs(np.linalg.det(sub_uv[:, 1:] - sub_uv[:, :1])).sum() * 0.5)
    area_active = area_full * (4096.0 * 4096.0) / (W_s * H_s)
    stats[sname] = {
        'slot': sid,
        'triangles': int(len(tri_ids)),
        'raw_islands': int(n_raw),
        'nested_groups': int(n_nest),
        'uv_area_full_4k': round(area_full, 4),
        'uv_area_active_pct': round(area_active * 100.0, 2),
        'nominal_px_mm': round(float(rate), 2),
        'gutter_px': gap_s,
        'active_canvas': [W_s, H_s],
    }
    print(f'[UV {sname}] tris={len(tri_ids)} islands={n_raw} (nested->{n_nest}) active_fill={area_active*100:.2f}% full4K={area_full*100:.2f}% density={rate:.2f} px/mm', flush=True)
    render_uv_preview(uv_all, tri_ids, sname, work / f'UV_{sname}.png', area_active * 100.0, rate, n_raw,
                      reserved_y=H_s if H_s < 4096 else None)

np.save(work / 'uv.npy', uv_all)
(work / 'density.json').write_text(json.dumps(stats, indent=2), encoding='utf-8')
print('FL01_UV_DONE', flush=True)
