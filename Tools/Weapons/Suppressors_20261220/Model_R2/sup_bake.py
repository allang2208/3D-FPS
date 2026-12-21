"""Suppressors Model R2 | Step 3: Full 4K PBR Texture Suite Baker (30 Maps: 10 Maps x 3 Suppressors).
  1) T_NT4S_Suppressor_*_4K.png      (Slot 0: Parkerized military welded can + laser-etched NT4-S)
  2) T_KESTREL9K_Suppressor_*_4K.png (Slot 1: 3D helical diamond-knurl normal/AO/peak-valley contrast + KESTREL-9K)
  3) T_VEX30M_Heavy_*_4K.png         (Slot 2: Legendary Heavy Ti-6Al-4V + DLC + TiN + burnt-Ti heat gradient + VEX-30M HEAVY)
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
    loc = TEX / f'T_{prefix}_{name}_4K.png'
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

# Material PBR Palette (linear RGB, Metallic, Roughness, Micro-grain amplitude) — Exact match to sup_high_low.py MATS 1..22!
PALETTE = np.array([
    [0.000, 0.000, 0.000, 0.0, 0.50, 0.0000],  # 00 unused
    [0.056, 0.062, 0.070, 1.0, 0.40, 0.0085],  # 01 MAT_NT_STEEL (parkerized 4140 ordnance steel)
    [0.118, 0.125, 0.135, 1.0, 0.29, 0.0065],  # 02 MAT_NT_WELD (orbital laser-weld bead ribs)
    [0.026, 0.030, 0.036, 1.0, 0.42, 0.0075],  # 03 MAT_NT_DLC (DLC front cap & hex rear mount)
    [0.320, 0.335, 0.352, 1.0, 0.23, 0.0035],  # 04 MAT_NT_STAINLESS (stainless QD gate & pins)
    [0.009, 0.009, 0.010, 0.7, 0.76, 0.0140],  # 05 MAT_CARBON_BORE (carbon-fouled bore liner)
    [0.580, 0.040, 0.036, 0.25, 0.28, 0.0030], # 06 MAT_CRIMSON (crimson index pip)
    [0.700, 0.725, 0.750, 0.05, 0.44, 0.0040], # 07 MAT_ETCH_WHT (razor-white cut-stencil)
    [0.460, 0.488, 0.520, 0.05, 0.48, 0.0040], # 08 MAT_ETCH_MUTE (muted technical laser etch)
    [0.032, 0.036, 0.042, 1.0, 0.40, 0.0065],  # 09 MAT_NT_ADAPTER (reserved steel collar strip)

    [0.022, 0.026, 0.032, 1.0, 0.45, 0.0085],  # 10 MAT_KS_CORE (deep charcoal V-groove valleys & QD collar)
    [0.125, 0.136, 0.150, 1.0, 0.27, 0.0055],  # 11 MAT_KS_KNURL (bright gunmetal diamond knurl peaks)
    [0.150, 0.162, 0.178, 1.0, 0.26, 0.0050],  # 12 MAT_KS_BAND (satin gunmetal armor band & stabilizer rings)
    [0.360, 0.376, 0.395, 1.0, 0.21, 0.0035],  # 13 MAT_KS_LATCH (bright spring-steel QD latch lever)
    [0.095, 0.104, 0.116, 1.0, 0.34, 0.0065],  # 14 MAT_KS_ADAPTER (reserved gunmetal collar strip)

    [0.440, 0.458, 0.482, 1.0, 0.27, 0.0055],  # 15 MAT_VX_TI_RAW (brushed aerospace Ti-6Al-4V octagonal core)
    [0.275, 0.292, 0.312, 1.0, 0.33, 0.0070],  # 16 MAT_VX_TI_SATIN (bead-blasted satin Ti-6Al-4V HUB nut)
    [0.028, 0.033, 0.040, 1.0, 0.31, 0.0060],  # 17 MAT_VX_DLC (dark-DLC slotted cooling armor & barrel collar)
    [0.575, 0.430, 0.175, 1.0, 0.20, 0.0035],  # 18 MAT_VX_TIN_GOLD (champagne-TiN HUB ring & axial inlay rails)
    [0.160, 0.220, 0.340, 1.0, 0.24, 0.0050],  # 19 MAT_VX_HEAT_TI (burnt titanium — overridden by X-ramp!)
    [0.110, 0.265, 0.530, 1.0, 0.22, 0.0035],  # 20 MAT_VX_COBALT (cobalt-blue lead stripe)
    [0.014, 0.016, 0.020, 0.92, 0.42, 0.0040], # 21 MAT_VX_ETCH_DRK (MOPA laser-annealed black titanium oxide: zero white dielectric glare!)
    [0.042, 0.048, 0.056, 1.0, 0.34, 0.0065],  # 22 MAT_VX_ADAPTER (reserved DLC/Ti barrel adapter collar)
], dtype='f')

def heat_titanium_ramp(x_mm):
    """Physical burnt-titanium heat-anodization gradient along VEX-30M front vortex & diffuser (X in [-200..-174] mm)."""
    t = np.clip((x_mm - (-200.0)) / ((-174.0) - (-200.0)), 0.0, 1.0)
    stops_t = np.array([0.00, 0.38, 0.72, 1.00], dtype='f')
    stops_c = np.array([
        [0.12, 0.19, 0.34],  # vivid heat-anodized titanium steel-blue at front vortex
        [0.36, 0.26, 0.14],  # warm straw-bronze transition
        [0.50, 0.37, 0.17],  # champagne-gold thermal band
        [0.26, 0.22, 0.19],  # bronze root inside diffuser
    ], dtype='f')
    out = np.empty((len(t), 3), dtype='f')
    for c in range(3):
        out[:, c] = np.interp(t, stops_t, stops_c[:, c])
    return out

t0 = time.time()
uv_px = (UV * N - 0.5).astype('float32')

def bake_suppressor(slot_id, prefix, adapter_mat_id, reserved_y=3840):
    print(f'\n=== Baking Slot {slot_id}: {prefix} (4096x4096) ===', flush=True)
    # Isolate each suppressor's AO occluder strictly to its own slot!
    ao_tris = np.flatnonzero(H['s'] == slot_id)
    ao_scene, _ao_mesh = make_scene(ao_tris)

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

        is_knurl = ('DiagKnurl' in rec['name'])
        is_ratchet = ('QDRatchet' in rec['name'] or 'QDCollar' in rec['name'])
        is_stab = ('StabRing' in rec['name'])
        is_hub = ('TiN_HUB_Ring' in rec['name'])
        cage = 0.72 if is_knurl else (0.55 if is_ratchet else 0.28)
        depth = 1.25 if is_knurl else (0.95 if (is_ratchet or is_hub or is_stab) else 0.35)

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

            # 1) Isolated same-part High-to-Low CNC bevel / 3D diamond knurl / ratchet transfer
            hit, j, nn, dh = raycast(part_sc, chosen, pos, normal, cage, depth)
            if len(j):
                hn[hit] = nn
                h_val[hit] = dh
                col_id[hit] = H['m'][j]
                if is_knurl:
                    # Peak diamond facets stay bright gunmetal (11), deep V-groove valleys switch cleanly to matte charcoal (10)!
                    hit_idx = np.flatnonzero(hit)
                    valley = dh < -0.14
                    col_id[hit_idx[valley]] = 10
            if is_hub:
                miss = ~hit
                if miss.any():
                    h_val[miss] = -0.50
                    col_id[miss] = 17  # dark spanner hole interior

            # 2) High-poly solid cut-stencil decals
            if (not is_knurl) and len(dec_tris):
                hit_d, jd, nnd, dhd = raycast(dec_scene, dec_tris, pos, normal, 0.55, 0.08)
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

    # 20-sample stratified cosine-hemisphere Embree AO
    az = np.random.default_rng(20261224 + slot_id)
    full = (ids >= 0)
    base_idx = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :]
    for d_off in (1, N, N + 1):
        cand = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :] + d_off
        base_idx = np.where((~full.ravel()[base_idx]) & full.ravel()[cand], cand, base_idx)
    valid_half = np.flatnonzero(full.ravel()[base_idx.ravel()])
    ao_half = np.zeros(base_idx.size, dtype='f')
    samples = 20
    ao_dist = 9.5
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
    print(f'  AO done ({time.time() - t0:.1f}s)', flush=True)

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    if reserved_y is not None:
        M[reserved_y:, :] = adapter_mat_id
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    rng = np.random.default_rng(9422027 + slot_id * 37)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    mid = blur(raw, 1.35) * 4.4
    fine = blur(raw, 0.48)
    lobes = np.clip(0.52 * mid + 0.68 * fine, -2.45, 2.45)

    # Turned CNC lathe concentric micro-grooves along tubes, weld ribs, TiN HUB & adapter strip!
    rad_ax = np.hypot(S[:, :, 1], S[:, :, 2])
    turned = np.isin(M, [1, 2, 4, 12, 13, 15, 16, 18, 19])
    tool = np.sin(S[:, :, 0] * 16.0 + rad_ax * 18.0 + mid * 0.22) * turned
    if reserved_y is not None:
        yy = np.arange(N - reserved_y, dtype=np.float32)[:, None]
        tool[reserved_y:, :] = np.sin(yy * 0.55) * 0.65

    # 1) Height16
    height = S[:, :, 9].copy()
    if reserved_y is not None:
        height[reserved_y:, :] = 0.0
    etched = np.isin(M, [6, 7, 8, 20, 21])
    height[etched] = np.clip(height[etched], -0.025, 0.032) - 0.014
    micro = (lobes * 0.34 + tool * 0.20) * PALETTE[M, 5]
    height += micro
    write_png(prefix, 'Height16', 0.50 + height[ij] / 2.20, bits=16)

    # 2) AO, Metallic, Roughness, ORM
    if reserved_y is not None:
        ao_full[reserved_y:, :] = 0.96
    ao_pad = np.clip(ao_full[ij], 0.14, 1.0)
    metal = PALETTE[M, 3].copy()
    rough = PALETTE[M, 4].copy()
    rough += (lobes * 0.022 + tool * 0.010) * np.where(etched, 0.25, 1.0)
    soot = np.clip((0.52 - ao_full) / 0.42, 0.0, 1.0) * (~etched) * (M != adapter_mat_id)
    rough += soot * 0.12
    rough_pad = np.clip(blur(rough[ij], 0.34), 0.04, 0.96)
    metal_pad = np.clip(blur(metal[ij], 0.34), 0.0, 1.0)
    write_png(prefix, 'AO', ao_pad)
    write_png(prefix, 'Metallic', metal_pad)
    write_png(prefix, 'Roughness', rough_pad)
    write_png(prefix, 'ORM', np.stack([ao_pad, rough_pad, metal_pad], axis=2))

    # 3) ShellMask
    shell_ids = [1, 2, 3, 9] if slot_id == 0 else ([10, 11, 12, 14] if slot_id == 1 else [15, 16, 17, 22])
    shell = np.isin(M, shell_ids).astype('f')
    write_png(prefix, 'ShellMask', shell[ij])

    # 4) BaseColor (sRGB pure albedo) + Physical X-axis Burnt-Titanium Gradient on VEX-30M Heavy!
    rgb = PALETTE[M, :3].copy()
    if slot_id == 2:
        hm = (M == 19)
        if hm.any():
            rgb[hm] = heat_titanium_ramp(S[:, :, 0][hm])
    rgb *= (1.0 + np.minimum(PALETTE[M, 5], 0.011) * lobes * 1.35 + tool * 0.008)[:, :, None]
    rgb *= (1.0 - soot * 0.22)[:, :, None]
    write_png(prefix, 'BaseColor', srgb(blur(rgb[ij], 0.34)))

    # 5) MaterialID
    write_png(prefix, 'MaterialID', M[ij].astype('f') / 255.0)

    # 6) NormalGL (+Y) & NormalDX (-Y)
    normal = S[:, :, 6:9][ij].copy()
    if reserved_y is not None:
        normal[reserved_y:, :] = [0.0, 0.0, 1.0]
    grain_h = blur((micro - etched * 0.008).astype('f')[ij], 0.48)
    normal[:, :, 0] -= cv2.Sobel(grain_h, cv2.CV_32F, 1, 0, ksize=3, scale=2.10)
    normal[:, :, 1] -= cv2.Sobel(grain_h, cv2.CV_32F, 0, 1, ksize=3, scale=2.10)
    normal = blur(normal, 0.32)
    normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-4)
    write_png(prefix, 'NormalGL', normal * 0.5 + 0.5)
    normal[:, :, 1] *= -1.0
    write_png(prefix, 'NormalDX', normal * 0.5 + 0.5)

bake_suppressor(0, 'NT4S_Suppressor',      adapter_mat_id=9,  reserved_y=3840)
bake_suppressor(1, 'KESTREL9K_Suppressor', adapter_mat_id=14, reserved_y=3840)
bake_suppressor(2, 'VEX30M_Heavy',         adapter_mat_id=22, reserved_y=3840)
print(f'\nSUP_BAKE_DONE total={time.time() - t0:.1f}s', flush=True)
