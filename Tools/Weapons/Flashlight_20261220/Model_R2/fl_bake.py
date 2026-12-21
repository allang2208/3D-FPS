"""FL-01 Model R2 | Step 3: Full 4K PBR Texture Suite Baker (Embree Raycast + MikkTSpace + Stratified AO).
Bakes independent full 4K (4096x4096) PBR texture suites per material slot:
  1) T_FL01_Housing_*_4K.png : BaseColor, NormalGL, NormalDX, ORM, AO, Roughness, Metallic, Height16, MaterialID, ShellMask
  2) T_FL01_Optics_*_4K.png  : BaseColor, NormalGL, NormalDX, ORM, AO, Roughness, Metallic, Emissive, Height16, MaterialID
  3) T_FL01_Lens_*_4K.png    : Roughness, NormalGL, NormalDX, ORM (subtle micro-polished optical glass maps)

Run with system Python + cached Embree/Numba/OpenCV PYTHONPATH:
  python -u fl_bake.py <dst-dir> <work-dir>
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
    loc = TEX / f'T_FL01_{prefix}_{name}_4K.png'
    # Flip Y so UV v=0 is bottom (standard Blender/UE texture layout)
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

# Material PBR Palette (linear RGB, Metallic, Roughness, Micro-grain amplitude)
# Index matches Material ID 0..22
PALETTE = np.array([
    [0.000, 0.000, 0.000, 0.0, 0.50, 0.0000],  # 00 unused
    [0.030, 0.035, 0.040, 1.0, 0.42, 0.0090],  # 01 Graphite clean anodized
    [0.016, 0.019, 0.024, 1.0, 0.37, 0.0070],  # 02 Midnight bead blasted
    [0.052, 0.059, 0.067, 1.0, 0.35, 0.0070],  # 03 Smoked gunmetal
    [0.115, 0.128, 0.142, 1.0, 0.29, 0.0040],  # 04 Machined titanium satin
    [0.265, 0.285, 0.302, 1.0, 0.23, 0.0030],  # 05 Bright chamfered steel
    [0.011, 0.013, 0.016, 0.0, 0.68, 0.0220],  # 06 EPDM tactile switch
    [0.004, 0.005, 0.006, 0.0, 0.56, 0.0110],  # 07 Nitrile IPX8 seal
    [0.002, 0.0025, 0.003, 0.0, 0.82, 0.0050], # 08 Inner optical baffle
    [0.035, 0.280, 0.480, 1.0, 0.29, 0.0035],  # 09 Tactical ice-cyan anodized
    [0.060, 0.440, 0.720, 0.0, 0.34, 0.0020],  # 10 Cyan index enamel
    [0.680, 0.340, 0.020, 0.0, 0.36, 0.0020],  # 11 Thermal caution enamel
    [0.540, 0.570, 0.590, 0.0, 0.52, 0.0050],  # 12 Laser etched white
    [0.230, 0.260, 0.285, 0.0, 0.54, 0.0050],  # 13 Muted technical etch
    [0.014, 0.017, 0.021, 0.0, 0.52, 0.0090],  # 14 Ceramic ID field
    [0.880, 0.905, 0.930, 1.0, 0.055, 0.0008], # 15 Parabolic reflector Al mirror
    [0.760, 0.780, 0.800, 0.0, 0.34, 0.0020],  # 16 LED MCPCB ceramic
    [0.780, 0.540, 0.180, 1.0, 0.24, 0.0015],  # 17 Gold solder pad
    [1.000, 0.840, 0.420, 0.0, 0.18, 0.0005],  # 18 Quad-die 5500K LED
    [1.000, 0.950, 0.820, 0.0, 0.14, 0.0002],  # 19 LED active phosphor hotcore
    [0.940, 0.970, 1.000, 0.0, 0.03, 0.0002],  # 20 AR glass (Slot 2)
    [0.014, 0.016, 0.019, 0.0, 0.61, 0.0180],  # 21 EPDM raised ribs
    [0.022, 0.025, 0.029, 1.0, 0.42, 0.0090],  # 22 Fitted rail shim (reserved bottom strip)
], dtype='f')

# Global opaque AO occluder scene (excludes transparent AR crystal lens Slot 2 so light enters the reflector!)
ao_tris = np.flatnonzero(H['s'] != 2)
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

    # Build decal Embree scene for this slot (all decal=1 high objects in this slot)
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
        is_fastener_or_rib = bool(rec.get('lathe') and rec['lathe'][0] in (-1, -2))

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
            hit, j, nn, dh = raycast(part_sc, chosen, pos, normal, 0.14, 0.24)
            if len(j):
                hn[hit] = nn
                h_val[hit] = dh
                col_id[hit] = H['m'][j]

            # High-poly solid decals (cut-stencil lettering, caution triangle, DataMatrix, cyan bars, LED hotcore)
            if not is_fastener_or_rib and len(dec_tris):
                hit_d, jd, nnd, dhd = raycast(dec_scene, dec_tris, pos, normal, 0.55, 0.03)
                if len(jd):
                    g = np.flatnonzero(hit_d)
                    align = np.sum(normal[g] * nnd, axis=1) > 0.15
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
    az = np.random.default_rng(20261220 + slot_id)
    full = (ids >= 0)
    base_idx = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :]
    for d_off in (1, N, N + 1):
        cand = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :] + d_off
        base_idx = np.where((~full.ravel()[base_idx]) & full.ravel()[cand], cand, base_idx)
    valid_half = np.flatnonzero(full.ravel()[base_idx.ravel()])
    ao_half = np.zeros(base_idx.size, dtype='f')
    samples = 20
    ao_dist = 6.2 if slot_id == 0 else 4.5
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
        ao_half[grp] = 1.0 - (0.90 if slot_id == 0 else 0.72) * hits_acc / samples
    ao_2d = ao_half.reshape(base_idx.shape)
    w_ao = (ao_2d > 0).astype('f')
    ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
    ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
    print(f'  AO done ({time.time() - t0:.1f}s)', flush=True)

    # Synthesize crisp linear-space PBR channels with Voronoi/EDT edge padding (zero seam bleed!)
    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    if reserved_y is not None:
        M[reserved_y:, :] = 22
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    rng = np.random.default_rng(9122026 + slot_id * 17)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    mid = blur(raw, 1.35) * 4.4
    fine = blur(raw, 0.50)
    lobes = np.clip(0.52 * mid + 0.68 * fine, -2.45, 2.45)

    # Concentric CNC lathe micro-turn lines on turned titanium, cyan anodized ring & parabolic mirror aluminum!
    rad_yz = np.hypot(S[:, :, 1], S[:, :, 2])
    turned = np.isin(M, [4, 5, 9, 15])
    tool_freq = np.where(M == 15, 52.0, 32.0)
    tool = np.sin(rad_yz * tool_freq + mid * 0.20) * turned

    # 1) Height16 (16-bit micro-surface + machined relief + etched borders)
    height = S[:, :, 9].copy()
    if reserved_y is not None:
        height[reserved_y:, :] = 0.0
    etched = np.isin(M, [10, 11, 12, 13])
    height[etched] = np.clip(height[etched], -0.025, 0.032) - 0.014
    micro = (lobes * 0.36 + tool * 0.20) * PALETTE[M, 5]
    height += micro
    write_png(prefix, 'Height16', 0.50 + height[ij] / 1.64, bits=16)

    # 2) AO, Metallic, Roughness, ORM
    if reserved_y is not None:
        ao_full[reserved_y:, :] = 1.0
    ao_pad = np.clip(ao_full[ij], 0.08, 1.0)
    metal = PALETTE[M, 3].copy()
    rough = PALETTE[M, 4].copy()
    # Keep parabolic reflector mirror smooth (low roughness modulation!)
    r_mod = np.where(M == 15, 0.08, np.where(np.isin(M, [18, 19]), 0.15, 1.0))
    rough += (lobes * 0.022 + tool * 0.010) * r_mod
    rough_pad = np.clip(blur(rough[ij], 0.36), 0.02, 0.98)
    metal_pad = np.clip(blur(metal[ij], 0.36), 0.0, 1.0)
    write_png(prefix, 'AO', ao_pad)
    write_png(prefix, 'Metallic', metal_pad)
    write_png(prefix, 'Roughness', rough_pad)
    write_png(prefix, 'ORM', np.stack([ao_pad, rough_pad, metal_pad], axis=2))

    # 3) ShellMask (for polymer body variant like DanWesson715)
    if has_shell_mask:
        shell = np.isin(M, [1, 2, 3, 14]).astype('f')
        write_png(prefix, 'ShellMask', shell[ij])

    # 4) BaseColor (sRGB, pure albedo without baked lighting)
    rgb = PALETTE[M, :3].copy()
    rgb *= (1.0 + np.minimum(PALETTE[M, 5], 0.012) * lobes * 1.40 + tool * 0.008)[:, :, None]
    write_png(prefix, 'BaseColor', srgb(blur(rgb[ij], 0.38)))

    # 5) Emissive (Optics Slot 1: quad-die 5500K LED phosphor + active hotcore, normalized to strength 12)
    if has_emissive:
        emit = np.zeros_like(rgb)
        emit[M == 18] = np.array([1.0, 0.89, 0.64], dtype='f') * (3.6 / 12.0)
        emit[M == 19] = np.array([1.0, 0.95, 0.84], dtype='f') * (6.8 / 12.0)
        write_png(prefix, 'Emissive', srgb(blur(emit[ij], 0.32)))

    # 6) MaterialID
    write_png(prefix, 'MaterialID', M[ij].astype('f') / 255.0)

    # 7) NormalGL (+Y) & NormalDX (-Y) MikkTSpace tangent-space normals + micro-relief
    normal = S[:, :, 6:9][ij].copy()
    if reserved_y is not None:
        normal[reserved_y:, :] = [0.0, 0.0, 1.0]
    grain_h = blur((micro - etched * 0.008).astype('f')[ij], 0.50)
    # Keep optical mirror parabolic reflector (M==15) free of stochastic Sobel noise
    grain_h = np.where(M[ij] == 15, 0.0, grain_h)
    normal[:, :, 0] -= cv2.Sobel(grain_h, cv2.CV_32F, 1, 0, ksize=3, scale=2.15)
    normal[:, :, 1] -= cv2.Sobel(grain_h, cv2.CV_32F, 0, 1, ksize=3, scale=2.15)
    normal = blur(normal, 0.36)
    normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-4)
    write_png(prefix, 'NormalGL', normal * 0.5 + 0.5)
    normal[:, :, 1] *= -1.0
    write_png(prefix, 'NormalDX', normal * 0.5 + 0.5)

# Bake Slot 0 (Housing 4K) & Slot 1 (Optics 4K)
bake_opaque_slot(0, 'Housing', reserved_y=3856, has_emissive=False, has_shell_mask=True)
bake_opaque_slot(1, 'Optics',  reserved_y=None, has_emissive=True,  has_shell_mask=False)

# Author precision optical-grade crystal lens PBR maps for Slot 2 (Lens AR) — zero 8-bit normal ripple!
print('\n=== Authoring Slot 2: Lens_AR (4096x4096) ===', flush=True)
l_rough = np.full((N, N), 0.030, dtype=np.float32)
l_ao = np.ones((N, N), dtype=np.float32)
l_met = np.zeros((N, N), dtype=np.float32)
l_nrm = np.zeros((N, N, 3), dtype=np.float32)
l_nrm[:, :, 2] = 1.0
write_png('Lens', 'Roughness', l_rough)
write_png('Lens', 'ORM', np.stack([l_ao, l_rough, l_met], axis=2))
write_png('Lens', 'NormalGL', l_nrm * 0.5 + 0.5)
write_png('Lens', 'NormalDX', l_nrm * 0.5 + 0.5)

print(f'\nFL01_BAKE_DONE total={time.time() - t0:.1f}s', flush=True)
