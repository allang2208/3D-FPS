"""RD-01 Model R2 | Step 3: Full 4K PBR Texture Suite Baker (Embree Raycast + MikkTSpace + Stratified AO).
Bakes independent full 4K (4096x4096) PBR texture suites per material slot:
  1) T_RD01_Housing_*_4K.png : BaseColor, NormalGL, NormalDX, ORM, AO, Roughness, Metallic, Height16, MaterialID, ShellMask
  2) T_RD01_Optics_*_4K.png  : BaseColor, NormalGL, NormalDX, ORM, AO, Roughness, Metallic, Emissive, Height16, MaterialID
  3) T_RD01_Lens_*_4K.png    : Roughness, ORM, NormalGL, NormalDX (optical-grade crystal AR maps, zero ripple!)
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

def write_png(prefix, name, arr, bits=8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype('uint16' if bits == 16 else 'uint8')
    if out.ndim == 3:
        out = out[:, :, ::-1]
    loc = TEX / f'T_RD01_{prefix}_{name}_4K.png'
    if not cv2.imwrite(str(loc), np.ascontiguousarray(out[::-1]), [cv2.IMWRITE_PNG_COMPRESSION, 4]):
        raise OSError(loc)
    print(f'  saved {loc.name}', flush=True)

@numba.njit(cache=True)
def raster_slot(uv_px, tri_ids):
    ids = np.full((N, N), -1, np.int32)
    ab = np.zeros((N, N, 2), np.float32)
    for k in range(len(tri_ids)):
        j = tri_ids[k]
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

# Material PBR Palette (linear RGB, Metallic, Roughness, Micro-grain amplitude) — Exact match to rd_high_low.py MATS 1..20!
PALETTE = np.array([
    [0.000, 0.000, 0.000, 0.0, 0.50, 0.0000],  # 00 unused
    [0.030, 0.034, 0.039, 1.0, 0.41, 0.0085],  # 01 Graphite 7075-T6 anodized
    [0.016, 0.019, 0.023, 1.0, 0.37, 0.0070],  # 02 Midnight bead blasted
    [0.062, 0.068, 0.075, 1.0, 0.33, 0.0065],  # 03 Titanium gunmetal exo brow
    [0.128, 0.138, 0.148, 1.0, 0.28, 0.0040],  # 04 Machined titanium satin
    [0.280, 0.296, 0.312, 1.0, 0.22, 0.0030],  # 05 Bright chamfered steel
    [0.340, 0.258, 0.118, 1.0, 0.25, 0.0035],  # 06 Hard brass click turret
    [0.012, 0.014, 0.017, 0.0, 0.66, 0.0200],  # 07 EPDM tactile keypad
    [0.005, 0.006, 0.007, 0.0, 0.54, 0.0110],  # 08 Nitrile lens/battery seal
    [0.002, 0.0025, 0.003, 0.0, 0.85, 0.0050], # 09 Anti-glare baffle black
    [0.460, 0.032, 0.032, 1.0, 0.28, 0.0035],  # 10 Tactical crimson anodized
    [0.660, 0.055, 0.050, 0.0, 0.32, 0.0020],  # 11 Crimson index enamel
    [0.580, 0.605, 0.625, 0.0, 0.48, 0.0045],  # 12 Laser etched white
    [0.245, 0.270, 0.292, 0.0, 0.52, 0.0045],  # 13 Muted technical etch
    [0.014, 0.017, 0.021, 0.0, 0.50, 0.0085],  # 14 Ceramic ID field
    [0.012, 0.028, 0.072, 0.15, 0.11, 0.0006], # 15 Micro-PV silicon solar cell
    [0.950, 0.080, 0.060, 0.0, 0.14, 0.0005],  # 16 Collimator ruby LED die (Emissive!)
    [0.880, 0.940, 0.910, 0.0, 0.18, 0.0005],  # 17 Backup tritium witness pip (Emissive!)
    [0.180, 0.860, 0.720, 0.0, 0.025, 0.0002], # 18 Dichroic lens (Slot 2)
    [1.000, 0.050, 0.035, 0.0, 0.05, 0.0002],  # 19 Ruby reticle (Slot 3)
    [0.024, 0.027, 0.032, 1.0, 0.40, 0.0080],  # 20 Bespoke weapon rail/slide adapter (reserved strip!)
], dtype='f')

# Global opaque AO occluder (excludes translucent AR glass Slot 2 & reticle Slot 3 so light enters cleanly!)
ao_tris = np.flatnonzero((H['s'] != 2) & (H['s'] != 3))
ao_scene, _ao_mesh = make_scene(ao_tris)

t0 = time.time()
uv_px = (UV * N - 0.5).astype('float32')

def bake_opaque_slot(slot_id, prefix, reserved_y=None, has_emissive=False, has_shell_mask=False):
    print(f'\n=== Baking Slot {slot_id}: {prefix} (4096x4096) ===', flush=True)
    slot_tris = np.flatnonzero(L['s'] == slot_id)
    ids, ab = raster_slot(uv_px, slot_tris)
    pixels = np.flatnonzero(ids.ravel() >= 0)
    fid = ids.ravel()[pixels]
    order = np.argsort(fid, kind='stable')
    pixels = pixels[order]; fid = fid[order]
    groups = L['i'][fid]
    ab_flat = ab.reshape(-1, 2)[pixels]

    buf = np.zeros((N * N, 12), dtype=np.float32)

    dec_oid_mask = np.array([rec['decal'] == 1 and rec['slot'] == slot_id for rec in high_meta])
    dec_tris = np.flatnonzero(dec_oid_mask[H['i']])
    dec_scene, _dec_mesh = make_scene(dec_tris)

    for oi_idx, rec in enumerate(low_meta):
        if rec['slot'] != slot_id:
            continue
        lo_i, hi_i = np.searchsorted(groups, [oi_idx, oi_idx + 1])
        if lo_i == hi_i:
            continue
        h_oi = high_by_name.get(rec['name'])
        chosen = np.flatnonzero(H['i'] == h_oi) if h_oi is not None else np.empty(0, dtype=np.int32)
        part_sc, _part_m = make_scene(chosen)
        is_fastener = bool(rec.get('cyl') and rec['cyl'][0] == -1)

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

            # Isolated same-part high-to-low bevel/detail transfer
            hit, j, nn, dh = raycast(part_sc, chosen, pos, normal, 0.16, 0.24)
            if len(j):
                hn[hit] = nn
                h_val[hit] = dh
                col_id[hit] = H['m'][j]

            # High-poly solid decals (cut-stencil RD-01 / 1X 2 MOA / R020 / QR / +/- / CR2032+ / PV bars / turret ticks)
            if not is_fastener and len(dec_tris):
                hit_d, jd, nnd, dhd = raycast(dec_scene, dec_tris, pos, normal, 0.45, 0.04)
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

    print(f'  transfer done ({time.time() - t0:.1f}s)', flush=True)

    # 20-sample stratified cosine hemisphere Embree AO on half-resolution grid then smooth upsample
    az = np.random.default_rng(20261221 + slot_id)
    full = (ids >= 0)
    base_idx = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :]
    for d_off in (1, N, N + 1):
        cand = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :] + d_off
        base_idx = np.where((~full.ravel()[base_idx]) & full.ravel()[cand], cand, base_idx)
    valid_half = np.flatnonzero(full.ravel()[base_idx.ravel()])
    ao_half = np.zeros(base_idx.size, dtype='f')
    samples = 20
    ao_dist = 6.0 if slot_id == 0 else 4.2
    for a in range(0, len(valid_half), 160000):
        grp = valid_half[a:a + 160000]
        vals = buf[base_idx.ravel()[grp]]
        p_ao = vals[:, :3]; n_ao = vals[:, 3:6]
        ori = vec(p_ao + n_ao * 0.025)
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
            hits_acc += (np.maximum(0.0, 1.0 - np.maximum(0.0, dist) / ao_dist) ** 1.35) * (dist > 0)
        ao_half[grp] = 1.0 - (0.88 if slot_id == 0 else 0.76) * hits_acc / samples
    ao_2d = ao_half.reshape(base_idx.shape)
    w_ao = (ao_2d > 0).astype('f')
    ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
    ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
    print(f'  AO done ({time.time() - t0:.1f}s)', flush=True)

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    if reserved_y is not None:
        M[reserved_y:, :] = 20
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    rng = np.random.default_rng(9122027 + slot_id * 19)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    mid = blur(raw, 1.35) * 4.4
    fine = blur(raw, 0.50)
    lobes = np.clip(0.52 * mid + 0.68 * fine, -2.45, 2.45)

    # Turned brass / titanium concentric CNC lathe sheen
    rad_tur = np.hypot(S[:, :, 0], S[:, :, 2])
    turned = np.isin(M, [4, 5, 6])
    tool = np.sin(rad_tur * 34.0 + mid * 0.20) * turned

    # 1) Height16
    height = S[:, :, 9].copy()
    if reserved_y is not None:
        height[reserved_y:, :] = 0.0
    etched = np.isin(M, [11, 12, 13])
    height[etched] = np.clip(height[etched], -0.025, 0.032) - 0.012
    micro = (lobes * 0.35 + tool * 0.18) * PALETTE[M, 5]
    height += micro
    write_png(prefix, 'Height16', 0.50 + height[ij] / 1.64, bits=16)

    # 2) AO, Metallic, Roughness, ORM
    if reserved_y is not None:
        ao_full[reserved_y:, :] = 1.0
    ao_pad = np.clip(ao_full[ij], 0.10, 1.0)
    metal = PALETTE[M, 3].copy()
    rough = PALETTE[M, 4].copy()
    r_mod = np.where(np.isin(M, [15, 16, 17]), 0.12, 1.0)
    rough += (lobes * 0.020 + tool * 0.009) * r_mod
    rough_pad = np.clip(blur(rough[ij], 0.34), 0.02, 0.98)
    metal_pad = np.clip(blur(metal[ij], 0.34), 0.0, 1.0)
    write_png(prefix, 'AO', ao_pad)
    write_png(prefix, 'Metallic', metal_pad)
    write_png(prefix, 'Roughness', rough_pad)
    write_png(prefix, 'ORM', np.stack([ao_pad, rough_pad, metal_pad], axis=2))

    # 3) ShellMask (allows future weapon-skin / polymer tint variants cleanly)
    if has_shell_mask:
        shell = np.isin(M, [1, 2, 3, 14]).astype('f')
        write_png(prefix, 'ShellMask', shell[ij])

    # 4) BaseColor (sRGB pure albedo)
    rgb = PALETTE[M, :3].copy()
    rgb *= (1.0 + np.minimum(PALETTE[M, 5], 0.011) * lobes * 1.35 + tool * 0.007)[:, :, None]
    write_png(prefix, 'BaseColor', srgb(blur(rgb[ij], 0.34)))

    # 5) Emissive (Optics Slot 1: ruby collimator LED + glowing rear tritium witness pips, normalized to strength 10)
    if has_emissive:
        emit = np.zeros_like(rgb)
        emit[M == 16] = np.array([1.0, 0.085, 0.055], dtype='f') * (4.8 / 10.0)
        emit[M == 17] = np.array([0.85, 0.96, 0.90], dtype='f') * (2.6 / 10.0)
        write_png(prefix, 'Emissive', srgb(blur(emit[ij], 0.30)))

    # 6) MaterialID
    write_png(prefix, 'MaterialID', M[ij].astype('f') / 255.0)

    # 7) NormalGL (+Y) & NormalDX (-Y)
    normal = S[:, :, 6:9][ij].copy()
    if reserved_y is not None:
        normal[reserved_y:, :] = [0.0, 0.0, 1.0]
    grain_h = blur((micro - etched * 0.007).astype('f')[ij], 0.48)
    grain_h = np.where(np.isin(M[ij], [15, 16, 17]), 0.0, grain_h)
    normal[:, :, 0] -= cv2.Sobel(grain_h, cv2.CV_32F, 1, 0, ksize=3, scale=2.05)
    normal[:, :, 1] -= cv2.Sobel(grain_h, cv2.CV_32F, 0, 1, ksize=3, scale=2.05)
    normal = blur(normal, 0.34)
    normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-4)
    write_png(prefix, 'NormalGL', normal * 0.5 + 0.5)
    normal[:, :, 1] *= -1.0
    write_png(prefix, 'NormalDX', normal * 0.5 + 0.5)

bake_opaque_slot(0, 'Housing', reserved_y=3856, has_emissive=False, has_shell_mask=True)
bake_opaque_slot(1, 'Optics',  reserved_y=None, has_emissive=True,  has_shell_mask=False)

# Optical-grade smooth AR Lens maps (Slot 2) — zero 8-bit normal ripple!
print('\n=== Authoring Slot 2: Lens_AR (4096x4096) ===', flush=True)
l_rough = np.full((N, N), 0.025, dtype=np.float32)
l_ao = np.ones((N, N), dtype=np.float32)
l_met = np.zeros((N, N), dtype=np.float32)
l_nrm = np.zeros((N, N, 3), dtype=np.float32)
l_nrm[:, :, 2] = 1.0
write_png('Lens', 'Roughness', l_rough)
write_png('Lens', 'ORM', np.stack([l_ao, l_rough, l_met], axis=2))
write_png('Lens', 'NormalGL', l_nrm * 0.5 + 0.5)
write_png('Lens', 'NormalDX', l_nrm * 0.5 + 0.5)

print(f'\nRD01_BAKE_DONE total={time.time() - t0:.1f}s', flush=True)
