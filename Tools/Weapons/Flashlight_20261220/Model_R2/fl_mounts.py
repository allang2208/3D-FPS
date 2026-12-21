"""FL-01 Model R2 | Step 5a: Solve mechanical rail seating across all 20 weapons / 30 body configs / 49 tactical seats
against the captured posed receiver, chassis & 224 foregrip triangle envelopes (Embree exact collision-free solver).
Run with system Python + cached Embree/SciPy PYTHONPATH:
  python -u fl_mounts.py <dst-dir> <work-dir>
"""
from pathlib import Path
import sys, os, json
import numpy as np
from scipy.ndimage import minimum_filter

sys.dont_write_bytecode = True
rl_r4 = Path(__file__).resolve().parents[2] / 'RedLaser_20261219' / 'Game_R4'
sys.path.insert(0, str(rl_r4))

dst, work = (Path(v).resolve() for v in sys.argv[1:3])
red_r3 = dst.parent.parent / 'RedLaser_20261219' / 'Model_R3'
capture = Path(os.environ.get('RL01_CAPTURE', str(dst.parents[3] / 'RedLaser_20261219' / 'Game_R4')))

# Initialize shared geometry reader against RL01 R4 captured rail/grip envelopes
sys.argv = [sys.argv[0], str(capture), str(red_r3)]
import geometry
geometry.batch = work
from geometry import *

fitted_dir = work / 'Fitted'
fitted_dir.mkdir(exist_ok=True)

stock = dict(np.load(work / 'stock0.npz'))
casting = Ray(stock['p'], stock['f'])

def scale_geometry(geom, s):
    return (geom[0] / s, geom[1])

def clip_env(pair):
    v, f = pair
    if not len(f):
        return pair
    p = v[f]
    mask = np.all((p.min(1) < [52, 50, 145]) & (p.max(1) > [-160, -50, -60]), axis=1)
    return v, f[mask]

def grid(a, b, step):
    return np.arange(a, b + 0.0001, step)

def footprint(step):
    x = grid(-122.0, 0.0, step)
    y = grid(-20.0, 20.0, step)
    depth = casting(x[None, :], y[:, None], start=44.0, sign=-1)
    return x, y, np.where(depth > 500.0, -1000.0, depth)

xs, ys, shoe = footprint(0.5)
fineX, fineY, foot = footprint(0.125)

def column(ray, x, y):
    return ray(x[None, :], y[:, None], start=-58.0)

def pick(host, grip, key):
    # Broad host/grip envelope covering FL-01's 120 mm length + longitudinal shift range
    x = grid(-146.0, 44.0, 0.5)
    y = grid(-32.0, 32.0, 0.5)
    h = column(host, x, y)
    g = minimum_filter(column(grip, x, y), size=7)
    barrier = np.minimum(h, g - 1.65)
    scores = []

    is_pistol = any(k in key for k in ('rsh12', 'm1911', 'pit_viper', 'g18', 'dan_wesson'))
    if is_pistol:
        dys = [0]
        dxs = range(0, 28, 3)
    else:
        dys = range(-8, 9, 1)
        dxs = range(-12, 37, 3)

    # Seat band in shoe array: X in [-79.5, -45.5] -> c in [85..153], Y in [-6.5, +6.5] -> r in [27..54]
    for dx in dxs:
        for dy in dys:
            r = int(round((dy - (-12.0)) * 2))
            c = int(round((dx - (-24.0)) * 2))
            if r < 0 or c < 0 or r + len(ys) > len(y) or c + len(xs) > len(x):
                continue
            section = np.s_[r:r + len(ys), c:c + len(xs)]
            z = float(np.min(barrier[section] - shoe))
            if abs(z) > 40.0:
                continue
            shell = h[section]
            seat = shell[27:54, 85:153]
            metal = seat[seat < 90.0]
            if len(metal) < seat.size * 0.40:
                continue
            gap = metal - z - 22.20
            jaw = (shoe > 23.45) & (shell - z - shoe < 0.48)
            purchase = np.count_nonzero(jaw) / max(1, np.count_nonzero(shoe > 23.45))
            gclear = float(np.min(g[section] - shoe) - z)
            guard = np.maximum(0.0, 3.0 - gclear)
            min_gap = float(np.percentile(gap, 5))
            if min_gap < -0.20:
                continue
            # Prefer resting near natural clamp alignment (~dx=15..18 where FL-01 clamp matches RL-01 clamp center)
            dx_ref = 16.0 if not is_pistol else 12.0
            score = abs(dx - dx_ref) * 0.11 + abs(dy) * 0.19 + abs(z) * 0.06 + 0.48 * min_gap - 3.2 * purchase + guard
            if 'svch' in key or 'm16a2' in key:
                score += abs(dy) * 0.15
            scores.append((score, dx, dy, z))

    if not scores:
        # Fallback wider search for extreme curved mounts
        for dx in range(-18, 43, 3):
            for dy in range(-10, 11, 2):
                r = int(round((dy + 12.0) * 2))
                c = int(round((dx + 24.0) * 2))
                if r < 0 or c < 0 or r + len(ys) > len(y) or c + len(xs) > len(x):
                    continue
                section = np.s_[r:r + len(ys), c:c + len(xs)]
                z = float(np.min(barrier[section] - shoe))
                if abs(z) > 45.0:
                    continue
                shell = h[section]
                seat = shell[27:54, 85:153]
                metal = seat[seat < 95.0]
                if len(metal) < seat.size * 0.25:
                    continue
                gap = metal - z - 22.20
                min_gap = float(np.percentile(gap, 5))
                if min_gap < -0.25:
                    continue
                scores.append((abs(dx - 16.0) * 0.12 + abs(dy) * 0.20 + abs(z) * 0.08 + 0.5 * min_gap, dx, dy, z))
    if not scores:
        raise RuntimeError('No unobstructed longitudinal seat for FL-01 on ' + key)
    return min(scores)[1:]

def depth_check(host, grip, x, y):
    h = column(host, x + fineX, y + fineY)
    g = minimum_filter(column(grip, x + fineX, y + fineY), size=13)
    a = np.min(h - foot)
    b = np.min(g - foot)
    z = float(min(a - 0.045, b - 1.65))
    jaw = (foot >= 23.45) & ((h - foot - z) < 0.30)
    return z, float(b - z), float(jaw.sum() * (0.125 ** 2))

def build_shim(host, grip, offset, jaw):
    # Direct Picatinny jaw contact requires no extra shim block
    if jaw >= 26.0:
        return None
    dx, dy, dz = offset
    xs_p = grid(-79.0, -46.0, 1.0)
    ys_p = grid(-6.0, 6.0, 1.0)
    Xg, Yg = np.meshgrid(xs_p, ys_p)
    hx = grid(-79.75, -45.25, 0.125)
    hy = grid(-6.75, 6.75, 0.125)
    h = column(host, hx + dx, hy + dy) - dz
    g = column(grip, hx + dx, hy + dy) - dz
    hh = minimum_filter(h, size=13)[6::8, 6::8][:len(ys_p), :len(xs_p)]
    gg = minimum_filter(g, size=17)[6::8, 6::8][:len(ys_p), :len(xs_p)]
    limit = np.minimum(hh - 0.024, gg - 1.12)
    low_v = float(limit.min())
    if low_v < 22.35:
        return None
    trim = min(float(np.percentile(limit, 20)), low_v + 1.9)
    if trim > 48.0:
        return None
    top = minimum_filter(np.minimum(limit, trim), size=3)
    frame_d = np.minimum(np.minimum(Xg + 79.0, -46.0 - Xg), np.minimum(Yg + 6.0, 6.0 - Yg))
    top -= np.where(frame_d < 0.01, min(0.26, (low_v - 22.28) * 0.5), 0.0)
    P = np.stack([Xg, Yg, top], -1).reshape(-1, 3)
    W, H_g = len(xs_p), len(ys_p)
    ring = (list(range(W))
            + [i * W + W - 1 for i in range(1, H_g)]
            + list(range(W * H_g - 2, W * (H_g - 1) - 1, -1))
            + [i * W for i in range(H_g - 2, 0, -1)])
    T = []
    for j in range(H_g - 1):
        for i in range(W - 1):
            a = j * W + i
            T.extend([(a, a + 1, a + 1 + W), (a, a + 1 + W, a + W)])
    n = len(P); m = len(ring)
    base = P[ring].copy(); base[:, 2] = 21.95
    base[:, :2] = ([-62.5, 0.0] + (base[:, :2] - [-62.5, 0.0]) * [1.02, 1.04])
    P = np.vstack([P, base, [-62.5, 0.0, 21.95]])
    for i, a in enumerate(ring):
        j = (i + 1) % m
        T.extend([(a, n + i, n + j), (a, n + j, ring[j]), (n + m, n + j, n + i)])
    return P, np.array(T, dtype='i')

def keyname(job, part, key):
    d = job['definition'][3:].replace('pkm_lowpoly', 'pkm')
    if d == 'dan_wesson715':
        return 'DanWesson715'
    body = job['body']
    suffix = '' if body == 'false' else '_' + body.replace('_system', '').removeprefix(d + '_')
    return d.upper() + suffix + '_' + key[-1]

def solve_all():
    data = {}
    outputs = {}
    for p in sorted(rails.glob('*/sources.txt')):
        key = p.parent.name
        job, part, T, s, bore, B, G = read_job(key)
        if job['definition'] == 'ue_akm' and not (rails / key / 'chassis.bin').is_file():
            raise RuntimeError('AKM needs outer rail chassis.bin')
        bb = clip_env(scale_geometry(B, s))
        gg = clip_env(scale_geometry(G, s))
        host = Ray(*bb); grip = Ray(*gg)
        x, y, _ = pick(host, grip, key)
        z, g_clr, jaw = depth_check(host, grip, x, y)
        trans = np.array([x, y, z])
        extra = build_shim(host, grip, trans, jaw)
        label = keyname(job, part, key)
        if extra is not None:
            np.savez(fitted_dir / (label + '.npz'), p=extra[0], f=extra[1])
        T_out = T.copy()
        T_out[:3, 3] += T_out[:3, :3] @ (trans * s)
        prev = manifest['variants'][part]
        length = float(np.linalg.norm(np.subtract(prev['sockets_blender_mm']['Emitter'], prev['sockets_blender_mm']['AimGuide'])))
        sockets = {tag: ((T_out[:3, 3] + T_out[:3, 0] * dist) * [0.1, -0.1, 0.1]).tolist()
                   for tag, dist in [('Emitter', 0.0), ('AimGuide', length)]}
        datum = dict(
            job=key, ref=part, frame=T_out.tolist(), scale=float(s), sockets_ue_cm=sockets,
            insert=extra is not None, shift_mm=(trans * s).tolist(), jaw_mm2=float(jaw * s * s),
            clearance_along_mount_mm=float(min(g_clr * s, 200.0)),
            grips=len(list((rails / key).glob('*foregrip*.bin'))) + len(list((rails / key).glob('*handstop*.bin'))),
            direction_in_original=bore.tolist(),
        )
        data[label] = datum
        outputs[key] = label
        print(f'  {label:28s} scale={s:.2f} delta={np.round(trans*s, 1)} grip={min(99.0, g_clr*s):4.1f}mm jaw={jaw*s*s:5.1f}mm2 shim={extra is not None}', flush=True)

    (fitted_dir / 'seats.json').write_text(json.dumps(data, indent=2), encoding='utf-8')
    (fitted_dir / 'routing.json').write_text(json.dumps(outputs, indent=2), encoding='utf-8')
    print(f'FL01_MOUNTS_DONE total_seats={len(data)} direct={sum(not r["insert"] for r in data.values())} shimmed={sum(r["insert"] for r in data.values())}', flush=True)

if __name__ == '__main__':
    solve_all()
