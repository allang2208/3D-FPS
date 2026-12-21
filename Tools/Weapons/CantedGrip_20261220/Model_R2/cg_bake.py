"""Canted Foregrip (KAG-45M) Model R2 | Step 3: Full 4K PBR Texture Suite Baker (10 Maps, 4096x4096).
Bakes High-to-Low MikkTSpace Normals (GL +Y & DX -Y), 20-sample stratified cosine-hemisphere AO,
16-bit Height, Metallic, Roughness, ORM, BaseColor (sRGB), ShellMask, and MaterialID.
Includes valley-aware 3D helical diamond Nylon-66 polymer stipple shading, crisp Torx T25 star bake,
laser-etched cut-stencil micro-recess, CNC milling micro-grain, and subtle metallic chamfer edge polish.
"""
import sys, json, time
from pathlib import Path
import numpy as np, cv2, numba
from scipy.ndimage import distance_transform_edt
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh

sys.dont_write_bytecode = True
dst, work = (Path(p).resolve() for p in sys.argv[1:3])
TEX = dst / 'Textures'
TEX.mkdir(parents=True, exist_ok=True)

N = 4096
RESERVED_Y = 3840
PREFIX = 'KAG45M_CantedGrip'
cv2.setNumThreads(4)

H = dict(np.load(work / 'high.npz'))
L = dict(np.load(work / 'low.npz'))
B = dict(np.load(work / 'mikk.npz'))
UV = np.load(work / 'uv.npy')
low_meta = json.loads((work / 'low.json').read_text(encoding='utf-8'))
high_meta = json.loads((work / 'high.json').read_text(encoding='utf-8'))
high_by_name = {rec['name']: idx for idx, rec in enumerate(high_meta)}

def unit(v):
    return v / np.maximum(1e-9, np.linalg.norm(v, axis=-1, keepdims=True))

def vec(v):
    return np.ascontiguousarray(v, dtype='f')

def blur(a, s):
    return cv2.GaussianBlur(a, (0, 0), s)

def srgb(a):
    a = np.clip(a, 0.0, 1.0)
    return np.where(a < 0.0031308, a * 12.92, 1.055 * (a ** (1.0 / 2.4)) - 0.055)

def write_png(name, arr, bits=8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype('uint16' if bits == 16 else 'uint8')
    if out.ndim == 3:
        out = out[:, :, ::-1]
    loc = TEX / f'T_{PREFIX}_{name}_4K.png'
    if not cv2.imwrite(str(loc), np.ascontiguousarray(out[::-1]), [cv2.IMWRITE_PNG_COMPRESSION, 4]):
        raise OSError(loc)
    print(f'  saved {loc.name}', flush=True)

@numba.njit(cache=True)
def raster_uv(uv_px):
    ids = np.full((N, N), -1, np.int32)
    ab = np.zeros((N, N, 2), np.float32)
    for j in range(len(uv_px)):
        u, v = uv_px[j, 0, 0], uv_px[j, 0, 1]
        b, c = uv_px[j, 1, 0] - u, uv_px[j, 1, 1] - v
        d, e = uv_px[j, 2, 0] - u, uv_px[j, 2, 1] - v
        denom = b * e - d * c
        if abs(denom) < 1e-10:
            continue
        x0 = max(0, int(np.floor(min(uv_px[j, 0, 0], uv_px[j, 1, 0], uv_px[j, 2, 0]))))
        x1 = min(N - 1, int(np.ceil(max(uv_px[j, 0, 0], uv_px[j, 1, 0], uv_px[j, 2, 0]))))
        y0 = max(0, int(np.floor(min(uv_px[j, 0, 1], uv_px[j, 1, 1], uv_px[j, 2, 1]))))
        y1 = min(N - 1, int(np.ceil(max(uv_px[j, 0, 1], uv_px[j, 1, 1], uv_px[j, 2, 1]))))
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                r = ((x - u) * e - (y - v) * d) / denom
                s = ((y - v) * b - (x - u) * c) / denom
                if r >= -1e-5 and s >= -1e-5 and r + s <= 1.00001:
                    ids[y, x] = j
                    ab[y, x, 0] = r
                    ab[y, x, 1] = s
    return ids, ab

def make_scene(tri_idx):
    sc = EmbreeScene()
    if len(tri_idx) == 0:
        return sc, None
    obj = TriangleMesh(sc, vec(H['p']), np.ascontiguousarray(H['f'][tri_idx], dtype='i'))
    return sc, obj

def mix3(attr, idx, u, v):
    z = attr[idx]
    return z[:, 0] + (z[:, 1] - z[:, 0]) * u[:, None] + (z[:, 2] - z[:, 0]) * v[:, None]

def raycast(sc, idx_map, p, n, cage, depth):
    if len(idx_map) == 0:
        empty = np.zeros(len(p), dtype=bool)
        return empty, np.empty(0, dtype=np.int32), np.empty((0, 3), dtype='f'), np.empty(0, dtype='f')
    hits = sc.run(vec(p + n * cage), vec(-n), output=1)
    f = hits['primID']
    delta = cage - hits['tfar']
    good = (f >= 0) & (delta >= -depth)
    j = idx_map[f[good]]
    norm = unit(mix3(H['n'], j, hits['u'][good], hits['v'][good]))
    return good, j, norm, delta[good]

# Material PBR Palette (linear RGB, Metallic, Roughness, Micro-grain amplitude) — Exact match to cg_high_low.py MATS 1..11!
PALETTE = np.array([
    [0.000, 0.000, 0.000, 0.00, 0.50, 0.0000],  # 00 unused
    [0.066, 0.073, 0.086, 0.94, 0.34, 0.0068],  # 01 MAT_ALUM_MAIN (matte charcoal 7075-T6 aluminum)
    [0.145, 0.160, 0.178, 0.98, 0.31, 0.0052],  # 02 MAT_ALUM_GUNM (satin anodized gunmetal)
    [0.025, 0.029, 0.035, 0.90, 0.38, 0.0060],  # 03 MAT_DLC_DARK (deep dark DLC coating)
    [0.034, 0.038, 0.044, 0.00, 0.54, 0.0135],  # 04 MAT_POLY_PEAK (Nylon-66 diamond crowns — satin grip polymer)
    [0.015, 0.017, 0.020, 0.00, 0.76, 0.0160],  # 05 MAT_POLY_VALLEY (Nylon-66 deep V-groove valleys)
    [0.420, 0.440, 0.465, 1.00, 0.22, 0.0032],  # 06 MAT_STEEL_HW (machined stainless hardware)
    [0.014, 0.015, 0.017, 0.00, 0.74, 0.0070],  # 07 MAT_ORING (matte black EPDM rubber O-ring)
    [0.580, 0.038, 0.032, 0.20, 0.28, 0.0028],  # 08 MAT_CRIMSON (tactical crimson accent)
    [0.760, 0.785, 0.815, 0.05, 0.42, 0.0035],  # 09 MAT_ETCH_WHT (razor-white laser cut-stencil)
    [0.460, 0.490, 0.525, 0.05, 0.46, 0.0035],  # 10 MAT_ETCH_MUTE (muted technical laser etch)
    [0.056, 0.062, 0.072, 0.94, 0.35, 0.0062],  # 11 MAT_ADAPTER (reserved 256px CNC rail adapter strip)
], dtype='f')

t0 = time.time()
print(f'\n=== Baking KAG-45M Canted Foregrip (4096x4096) ===', flush=True)

ao_tris = np.arange(len(H['f']), dtype=np.int32)
ao_scene, _ao_mesh = make_scene(ao_tris)

uv_px = (UV * N - 0.5).astype('float32')
ids, ab = raster_uv(uv_px)
pixels = np.flatnonzero(ids.ravel() >= 0)
fid = ids.ravel()[pixels]
order = np.argsort(fid, kind='stable')
pixels = pixels[order]; fid = fid[order]
groups = L['i'][fid]
ab_flat = ab.reshape(-1, 2)[pixels]

buf = np.zeros((N * N, 12), dtype=np.float32)

dec_oid_mask = np.array([rec['decal'] == 1 for rec in high_meta])
dec_tris = np.flatnonzero(dec_oid_mask[H['i']])
dec_scene, _dec_mesh = make_scene(dec_tris)

for oi_idx, rec in enumerate(low_meta):
    lo_i, hi_i = np.searchsorted(groups, [oi_idx, oi_idx + 1])
    if lo_i == hi_i:
        continue
    h_oi = high_by_name.get(rec['name'])
    chosen = np.flatnonzero(H['i'] == h_oi) if h_oi is not None else np.empty(0, dtype=np.int32)
    part_sc, _part_m = make_scene(chosen)

    is_poly = (rec['name'] == 'KAG_DiamondPoly_Upper')
    is_torx = rec['name'].startswith('KAG_TorxBolt_')
    cage  = 0.55 if is_poly else (0.35 if is_torx else 0.28)
    depth = 0.85 if is_poly else (1.75 if is_torx else 0.42)

    for a in range(lo_i, hi_i, 220000):
        q = slice(a, min(a + 220000, hi_i))
        fi = fid[q]; u, v = ab_flat[q].T
        pos = mix3(L['p'][L['f']], fi, u, v)
        normal = unit(mix3(B['n'], fi, u, v))
        t = mix3(B['t'], fi, u, v)
        t = unit(t - normal * np.sum(t * normal, axis=1)[:, None])
        b = np.cross(normal, t) * B['s'][fi, 0]
        hn = normal.copy()
        col_id = L['m'][fi].copy()
        h_val = np.zeros(len(fi), dtype='f')

        # 1) Isolated same-part High-to-Low CNC bevel / 3D diamond polymer / Torx T25 star transfer
        hit, j, nn, dh = raycast(part_sc, chosen, pos, normal, cage, depth)
        if len(j):
            hn[hit] = nn
            h_val[hit] = dh
            col_id[hit] = H['m'][j]
            if is_poly:
                hit_idx = np.flatnonzero(hit)
                valley = dh < -0.10
                col_id[hit_idx[valley]] = 5  # MAT_POLY_VALLEY
            elif is_torx:
                # Deep inside Torx T25 6-lobe recess -> darker socket wall & floor shadow boost
                hit_idx = np.flatnonzero(hit)
                deep = dh < -0.22
                col_id[hit_idx[deep]] = 3    # MAT_DLC_DARK inside star recess for razor legibility!

        # 2) High-poly solid cut-stencil decals (/// KAG-45M, 7075-T6, 45D CANT, SN-4508K, MIL-STD-1913, T25 3.5NM)
        if (not is_poly) and (not is_torx) and len(dec_tris):
            hit_d, jd, nnd, dhd = raycast(dec_scene, dec_tris, pos, normal, 0.50, 0.12)
            if len(jd):
                g = np.flatnonzero(hit_d)
                align = np.sum(normal[g] * nnd, axis=1) > 0.25
                g = g[align]
                col_id[g] = H['m'][jd[align]]
                hn[g] = nnd[align]
                h_val[g] = dhd[align]

        local_n = unit(np.stack([
            (t * hn).sum(1),
            (b * hn).sum(1),
            np.maximum(0.20, (normal * hn).sum(1)),
        ], axis=1))
        out_px = pixels[q]
        buf[out_px, :3] = pos + h_val[:, None] * normal
        buf[out_px, 3:6] = hn
        buf[out_px, 6:9] = local_n
        buf[out_px, 9] = h_val
        buf[out_px, 10] = col_id
        buf[out_px, 11] = oi_idx

print(f'  High->Low transfer done ({time.time() - t0:.1f}s)', flush=True)

# 20-sample stratified cosine-hemisphere Embree AO
az = np.random.default_rng(20261226)
full = (ids >= 0)
base_idx = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :]
for d_off in (1, N, N + 1):
    cand = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :] + d_off
    base_idx = np.where((~full.ravel()[base_idx]) & full.ravel()[cand], cand, base_idx)
valid_half = np.flatnonzero(full.ravel()[base_idx.ravel()])
ao_half = np.zeros(base_idx.size, dtype='f')
samples = 20
ao_dist = 8.5
for a in range(0, len(valid_half), 160000):
    grp = valid_half[a:a + 160000]
    vals = buf[base_idx.ravel()[grp]]
    p_ao = vals[:, :3]; n_ao = vals[:, 3:6]
    ori = vec(p_ao + n_ao * 0.03)
    ax_ref = np.zeros_like(p_ao); ax_ref[:, 2] = 1.0
    ax_ref[np.abs(n_ao[:, 2]) > 0.87] = (0.0, 1.0, 0.0)
    t_ao = unit(np.cross(n_ao, ax_ref)); b_ao = np.cross(n_ao, t_ao)
    theta = az.uniform(0.0, np.pi * 2.0, len(p_ao)).astype('f')
    hits_acc = np.zeros(len(p_ao), dtype='f')
    for j in range(samples):
        r2 = (j + az.random(len(p_ao), dtype=np.float32)) / samples
        phi = theta + 2.3999632 * j
        zz = np.sqrt(1.0 - r2); rr = np.sqrt(r2)
        dirs = t_ao * (rr * np.cos(phi))[:, None] + b_ao * (rr * np.sin(phi))[:, None] + n_ao * zz[:, None]
        dist = ao_scene.run(ori, vec(dirs), query='DISTANCE')
        hits_acc += (np.maximum(0.0, 1.0 - np.maximum(0.0, dist) / ao_dist) ** 1.30) * (dist > 0)
    ao_half[grp] = 1.0 - 0.85 * hits_acc / samples
ao_2d = ao_half.reshape(base_idx.shape)
w_ao = (ao_2d > 0).astype('f')
ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
print(f'  20-sample Embree AO done ({time.time() - t0:.1f}s)', flush=True)

S = buf.reshape(N, N, 12)
M = S[:, :, 10].astype(np.uint8)
M[RESERVED_Y:, :] = 11  # MAT_ADAPTER
valid = (M != 0)
ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

rng = np.random.default_rng(77452026)
raw = rng.standard_normal((N, N), dtype=np.float32)
mid = blur(raw, 1.35) * 4.2
fine = blur(raw, 0.48)
lobes = np.clip(0.52 * mid + 0.68 * fine, -2.45, 2.45)

# Fine CNC milling & bead-blast directional grain on machined billet metals
S2 = np.sqrt(0.5)
s_coord = (S[:, :, 1] + 6.647) * S2 - (S[:, :, 2] + 6.647) * S2
machined = np.isin(M, [1, 2, 3, 6])
tool = np.sin(S[:, :, 0] * 14.0 + s_coord * 14.0 + mid * 0.25) * machined
yy = np.arange(N - RESERVED_Y, dtype=np.float32)[:, None]
tool[RESERVED_Y:, :] = np.sin(yy * 0.55) * 0.60

# Subtle chamfer edge highlight mask derived from High-to-Low tangent-normal tilt on billet metals
n_loc = S[:, :, 6:9]
edge_tilt = np.clip((1.0 - n_loc[:, :, 2]) * 3.2, 0.0, 1.0) * np.isin(M, [1, 2, 3])
edge_wear = np.clip(edge_tilt * (0.65 + 0.35 * np.clip(lobes * 0.5 + 0.5, 0.0, 1.0)), 0.0, 1.0)

# 1) Height16
height = S[:, :, 9].copy()
height[RESERVED_Y:, :] = 0.0
etched = np.isin(M, [8, 9, 10])
height[etched] = np.clip(height[etched], -0.025, 0.032) - 0.014
micro = (lobes * 0.34 + tool * 0.18) * PALETTE[M, 5]
height += micro
write_png('Height16', 0.50 + height[ij] / 2.20, bits=16)

# 2) AO, Metallic, Roughness, ORM
ao_full[RESERVED_Y:, :] = 0.96
ao_pad = np.clip(ao_full[ij], 0.14, 1.0)
metal = PALETTE[M, 3].copy()
rough = PALETTE[M, 4].copy()
rough += (lobes * 0.024 + tool * 0.010) * np.where(etched, 0.22, 1.0)
# Subtle metallic chamfer polish (slightly lower roughness on sharp CNC edges) + crevice dust/grime
rough -= edge_wear * 0.045
grime = np.clip((0.54 - ao_full) / 0.42, 0.0, 1.0) * (~etched) * (M != 11)
rough += grime * 0.13
rough_pad = np.clip(blur(rough[ij], 0.34), 0.06, 0.96)
metal_pad = np.clip(blur(metal[ij], 0.34), 0.0, 1.0)
write_png('AO', ao_pad)
write_png('Metallic', metal_pad)
write_png('Roughness', rough_pad)
write_png('ORM', np.stack([ao_pad, rough_pad, metal_pad], axis=2))

# 3) ShellMask (aluminum & DLC outer housing)
shell = np.isin(M, [1, 2, 3, 11]).astype('f')
write_png('ShellMask', shell[ij])

# 4) BaseColor (sRGB pure albedo with subtle CNC anodized edge sheen & crevice darkening)
rgb = PALETTE[M, :3].copy()
rgb *= (1.0 + np.minimum(PALETTE[M, 5], 0.012) * lobes * 1.35 + tool * 0.008)[:, :, None]
rgb += edge_wear[:, :, None] * np.array([0.026, 0.029, 0.033], dtype='f')
rgb *= (1.0 - grime * 0.24)[:, :, None]
write_png('BaseColor', srgb(blur(rgb[ij], 0.34)))

# 5) MaterialID
write_png('MaterialID', M[ij].astype('f') / 255.0)

# 6) NormalGL (+Y) & NormalDX (-Y)
normal = S[:, :, 6:9][ij].copy()
normal[RESERVED_Y:, :] = [0.0, 0.0, 1.0]
grain_h = blur((micro - etched * 0.008).astype('f')[ij], 0.48)
normal[:, :, 0] -= cv2.Sobel(grain_h, cv2.CV_32F, 1, 0, ksize=3, scale=2.20)
normal[:, :, 1] -= cv2.Sobel(grain_h, cv2.CV_32F, 0, 1, ksize=3, scale=2.20)
normal = blur(normal, 0.32)
normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-4)
write_png('NormalGL', normal * 0.5 + 0.5)
normal[:, :, 1] *= -1.0
write_png('NormalDX', normal * 0.5 + 0.5)

print(f'\nCG_BAKE_DONE total={time.time() - t0:.1f}s', flush=True)
