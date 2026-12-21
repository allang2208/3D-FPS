"""Prism Handstop (PRX-7H) Model R2 | Step 3: Full 4K PBR Texture Suite Baker (10 Maps, 4096x4096).
Bakes High-to-Low MikkTSpace Normals (GL +Y & DX -Y), 20-sample stratified cosine-hemisphere AO,
16-bit Height, Metallic, Roughness, ORM, BaseColor (sRGB), ShellMask, and MaterialID.
Features exact analytical Jacobian-projected 4K organic-labyrinth laser stipple directly from the
2048x2048 16-bit height/valley master maps (100% rotation-invariant, razor-sharp in Blender & UE 5.8 SM6!),
plus 10-turn machined cross-bolt threads, analytical hex sockets, 5-ribbed bronze core, 3-groove barricade shoe,
and razor cut-stencil industrial markings (`/// PRX-7H`, `7075-T6`, `MIL-STD-1913`, `HEX 4.0NM`).
"""
import sys, json, time
from pathlib import Path
import numpy as np, cv2, numba
from scipy.ndimage import distance_transform_edt
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh

sys.dont_write_bytecode = True
dst, work, stip_dir = (Path(p).resolve() for p in sys.argv[1:4])
TEX = dst / 'Textures'
TEX.mkdir(parents=True, exist_ok=True)

N = 4096
RESERVED_Y = 3840
PREFIX = 'PRX7H_PrismHandstop'
cv2.setNumThreads(4)

H = dict(np.load(work / 'high.npz'))
L = dict(np.load(work / 'low.npz'))
B = dict(np.load(work / 'mikk.npz'))
UV = np.load(work / 'uv.npy')
low_meta = json.loads((work / 'low.json').read_text(encoding='utf-8'))
high_meta = json.loads((work / 'high.json').read_text(encoding='utf-8'))
high_by_name = {rec['name']: idx for idx, rec in enumerate(high_meta)}

# Load 2K 16-bit organic-labyrinth stipple Height & Valley maps (flip vertically to match Blender UV V=0 bottom -> V=1 top!)
stip_h_img = cv2.imread(str(stip_dir / 'stipple_height_2k.png'), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0
stip_v_img = cv2.imread(str(stip_dir / 'stipple_valley_2k.png'), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255.0
stip_h_img = np.ascontiguousarray(stip_h_img[::-1])  # row 0 = V=0 (bottom tip), row H-1 = V=1 (neck)
stip_v_img = np.ascontiguousarray(stip_v_img[::-1])
SH, SW = stip_h_img.shape
# Precompute exact finite-difference gradients in UVStipple coordinates (mm per unit UVStipple!)
STIP_DEPTH_MM = 0.56  # Matches Cycles Distance=0.68 crisp laser-etched relief!
dh_du_img = (np.roll(stip_h_img, -1, axis=1) - np.roll(stip_h_img, 1, axis=1)) * (0.5 * SW * STIP_DEPTH_MM)
dh_dv_img = np.zeros_like(stip_h_img)
dh_dv_img[1:-1, :] = (stip_h_img[2:, :] - stip_h_img[:-2, :]) * (0.5 * SH * STIP_DEPTH_MM)

def sample_bilinear(img, u, v):
    x = np.mod(u, 1.0) * (SW - 1)
    y = np.clip(v, 0.0, 1.0) * (SH - 1)
    x0 = np.floor(x).astype(np.int32); x1 = (x0 + 1) % SW
    y0 = np.floor(y).astype(np.int32); y1 = np.minimum(SH - 1, y0 + 1)
    fx = x - x0; fy = y - y0
    return (img[y0, x0] * (1.0 - fx) * (1.0 - fy) +
            img[y0, x1] * fx * (1.0 - fy) +
            img[y1, x0] * (1.0 - fx) * fy +
            img[y1, x1] * fx * fy)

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

# Material PBR Palette (linear RGB, Metallic, Roughness, Micro-grain amplitude) — Exact match to prx_high_low.py MATS 1..13!
PALETTE = np.array([
    [0.000, 0.000, 0.000, 0.00, 0.50, 0.0000],  # 00 unused
    [0.165, 0.180, 0.200, 0.97, 0.27, 0.0052],  # 01 MAT_ALUM_GUNM (7075-T6 satin gunmetal clamp saddle)
    [0.114, 0.126, 0.142, 0.97, 0.29, 0.0056],  # 02 MAT_TITAN_CLM (smoked dark titanium jaw/backstrap/shoe)
    [0.215, 0.232, 0.252, 0.98, 0.24, 0.0044],  # 03 MAT_TITAN_ACC (bright satin titanium bezels & pin collars)
    [0.062, 0.069, 0.080, 0.94, 0.34, 0.0064],  # 04 MAT_ALUM_MAIN (matte graphite anodized Prism throat collar)
    [0.018, 0.021, 0.026, 0.90, 0.37, 0.0058],  # 05 MAT_DLC_DARK (deep dark DLC plaques & hex socket recesses)
    [0.038, 0.042, 0.049, 0.00, 0.48, 0.0110],  # 06 MAT_POLY_PEAK (Nylon-66 satin polymer frame & stipple islands)
    [0.007, 0.008, 0.010, 0.00, 0.86, 0.0140],  # 07 MAT_POLY_VALLEY (Nylon-66 deep jet-black laser-etched valleys)
    [0.460, 0.312, 0.144, 0.96, 0.25, 0.0040],  # 08 MAT_BRONZE (Ordnance Bronze 5-rib core & witness dots)
    [0.450, 0.470, 0.495, 1.00, 0.20, 0.0030],  # 09 MAT_STEEL_HW (machined stainless cross-bolts & hex screws)
    [0.740, 0.415, 0.058, 0.30, 0.25, 0.0028],  # 10 MAT_AMBER (amber-bronze lead slash & HEX 4.0NM)
    [0.815, 0.840, 0.870, 0.05, 0.40, 0.0032],  # 11 MAT_ETCH_WHT (razor-white laser cut-stencil)
    [0.530, 0.560, 0.595, 0.05, 0.44, 0.0032],  # 12 MAT_ETCH_MUTE (muted technical laser etch 7075-T6)
    [0.056, 0.062, 0.072, 0.94, 0.35, 0.0060],  # 13 MAT_ADAPTER (reserved 256px CNC handguard/rail adapter strip)
], dtype='f')

t0 = time.time()
print(f'\n=== Baking PRX-7H Prism Handstop (4096x4096) ===', flush=True)

# Precompute per-triangle world-space dP/du_stip and dP/dv_stip for exact Jacobian normal perturbation!
tri_p_all = L['p'][L['f']].astype('d')      # (n_f, 3, 3)
tri_s_all = L['uv_stip'].astype('d')        # (n_f, 3, 2)
e1 = tri_p_all[:, 1] - tri_p_all[:, 0]
e2 = tri_p_all[:, 2] - tri_p_all[:, 0]
ds1 = tri_s_all[:, 1] - tri_s_all[:, 0]
ds2 = tri_s_all[:, 2] - tri_s_all[:, 0]
det_s = ds1[:, 0] * ds2[:, 1] - ds1[:, 1] * ds2[:, 0]
safe_det = np.where(np.abs(det_s) > 1e-10, det_s, 1.0)
dP_du_all = ((ds2[:, 1:2] * e1 - ds1[:, 1:2] * e2) / safe_det[:, None]).astype('f')
dP_dv_all = ((-ds2[:, 0:1] * e1 + ds1[:, 0:1] * e2) / safe_det[:, None]).astype('f')
inv_du2_all = (1.0 / np.maximum(1e-4, np.sum(dP_du_all * dP_du_all, axis=1))).astype('f')
inv_dv2_all = (1.0 / np.maximum(1e-4, np.sum(dP_dv_all * dP_dv_all, axis=1))).astype('f')
valid_jac_all = (np.abs(det_s) > 1e-10)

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

buf = np.zeros((N * N, 13), dtype=np.float32)  # col 12 stores stipple valley factor [0..1] for smooth anti-aliased shading!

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

    nm = rec['name']
    is_stip  = bool(rec.get('is_stip', 0))
    is_screw = nm.startswith('PRX_HexScrew_') or nm.startswith('PRX_BodyPin_')
    is_nut   = nm.startswith('PRX_HexNut_')
    is_bolt  = nm.startswith('PRX_CrossBoltShaft_')
    is_shoe  = (nm == 'PRX_BarricadeNoseShoe')
    is_brz   = nm.startswith('PRX_NeckBronzeBar_')
    cage  = 0.55 if (is_stip or is_shoe) else (0.35 if (is_screw or is_nut or is_bolt or is_brz) else 0.32)
    depth = 2.40 if is_screw else (1.40 if is_nut else (0.80 if (is_bolt or is_brz or is_shoe) else 0.55))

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
        val_fac = np.zeros(len(fi), dtype='f')

        # 1) Isolated same-part High-to-Low CNC bevel / thread / hex-socket / bronze-flute / barricade-groove transfer
        hit, j, nn, dh = raycast(part_sc, chosen, pos, normal, cage, depth)
        if len(j):
            hn[hit] = nn
            h_val[hit] = dh
            col_id[hit] = H['m'][j]
            if is_screw or is_nut:
                # Deep inside analytical hex socket / nut bore -> dark DLC cavity contrast for razor readability!
                hit_idx = np.flatnonzero(hit)
                deep = dh < -0.25
                col_id[hit_idx[deep]] = MAT_DLC_DARK if 'MAT_DLC_DARK' in globals() else 5

        # 2) Exact Analytical 4K Organic-Labyrinth Laser Stipple on PRX_PolymerStippleBody!
        if is_stip:
            uvs = mix3(L['uv_stip'], fi, u, v)
            h_st = sample_bilinear(stip_h_img, uvs[:, 0], uvs[:, 1])
            v_st = sample_bilinear(stip_v_img, uvs[:, 0], uvs[:, 1])
            g_u  = sample_bilinear(dh_du_img,  uvs[:, 0], uvs[:, 1])
            g_v  = sample_bilinear(dh_dv_img,  uvs[:, 0], uvs[:, 1])
            vj   = valid_jac_all[fi]
            # World-space height gradient along surface tangent plane -> exact rotation-invariant normal perturbation!
            g_world = ((g_u * inv_du2_all[fi])[:, None] * dP_du_all[fi] +
                       (g_v * inv_dv2_all[fi])[:, None] * dP_dv_all[fi])
            # Project g_world cleanly orthogonal to hn so perturbation stays tangent to curved grip
            g_world -= hn * np.sum(g_world * hn, axis=1, keepdims=True)
            hn_pert = unit(hn - g_world * vj[:, None])
            hn = hn_pert
            h_val += (h_st - 0.5) * STIP_DEPTH_MM
            val_fac = np.clip(v_st, 0.0, 1.0)

        # 3) High-poly solid cut-stencil decals (/// PRX-7H, 7075-T6, MIL-STD-1913, HEX 4.0NM & bronze witness dots)
        if (not is_stip) and (not is_screw) and (not is_nut) and (not is_bolt) and len(dec_tris):
            hit_d, jd, nnd, dhd = raycast(dec_scene, dec_tris, pos, normal, 0.50, 0.14)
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
            np.maximum(0.18, (normal * hn).sum(1)),
        ], axis=1))
        out_px = pixels[q]
        buf[out_px, :3] = pos + np.clip(h_val, -0.4, 0.4)[:, None] * normal
        buf[out_px, 3:6] = hn
        buf[out_px, 6:9] = local_n
        buf[out_px, 9] = h_val
        buf[out_px, 10] = col_id
        buf[out_px, 11] = oi_idx
        buf[out_px, 12] = val_fac

print(f'  High->Low + 4K Stipple transfer done ({time.time() - t0:.1f}s)', flush=True)

# 20-sample stratified cosine-hemisphere Embree AO
az = np.random.default_rng(20261221)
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
    ori = vec(p_ao + n_ao * 0.035)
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

S = buf.reshape(N, N, 13)
M = S[:, :, 10].astype(np.uint8)
V_STIP = S[:, :, 12].copy()
M[RESERVED_Y:, :] = 13  # MAT_ADAPTER
valid = (M != 0)
ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

rng = np.random.default_rng(77072026)
raw = rng.standard_normal((N, N), dtype=np.float32)
mid = blur(raw, 1.35) * 4.2
fine = blur(raw, 0.48)
lobes = np.clip(0.52 * mid + 0.68 * fine, -2.45, 2.45)

machined = np.isin(M, [1, 2, 3, 4, 5, 8, 9])
tool = np.sin(S[:, :, 0] * 14.0 + S[:, :, 2] * 14.0 + mid * 0.25) * machined
yy = np.arange(N - RESERVED_Y, dtype=np.float32)[:, None]
tool[RESERVED_Y:, :] = np.sin(yy * 0.55) * 0.60

# Subtle metallic chamfer sheen derived from High-to-Low normal tilt on billet metals
n_loc = S[:, :, 6:9]
edge_tilt = np.clip((1.0 - n_loc[:, :, 2]) * 3.0, 0.0, 1.0) * np.isin(M, [1, 2, 3, 4])
edge_wear = np.clip(edge_tilt * (0.65 + 0.35 * np.clip(lobes * 0.5 + 0.5, 0.0, 1.0)), 0.0, 1.0)

# 1) Height16
height = S[:, :, 9].copy()
height[RESERVED_Y:, :] = 0.0
etched = np.isin(M, [10, 11, 12])
height[etched] = np.clip(height[etched], -0.025, 0.032) - 0.014
micro = (lobes * 0.32 + tool * 0.16) * PALETTE[M, 5] * np.where(M == 6, 0.35, 1.0)
height += micro
write_png('Height16', 0.50 + height[ij] / 2.20, bits=16)

# 2) AO, Metallic, Roughness, ORM (includes deep laser-stipple valley AO & matte roughness!)
ao_full[RESERVED_Y:, :] = 0.96
ao_full *= (1.0 - 0.52 * V_STIP)  # Crisp cavity occlusion inside etched stipple labyrinth!
ao_pad = np.clip(ao_full[ij], 0.14, 1.0)

metal = PALETTE[M, 3].copy()
rough = PALETTE[M, 4].copy()
# Smoothly blend Nylon-66 stipple plateaus (0.48) -> deep etched valleys (0.86)
is_poly_px = (M == 6)
rough[is_poly_px] = rough[is_poly_px] * (1.0 - V_STIP[is_poly_px]) + PALETTE[7, 4] * V_STIP[is_poly_px]

rough += (lobes * 0.022 + tool * 0.010) * np.where(etched, 0.22, 1.0)
rough -= edge_wear * 0.042
grime = np.clip((0.54 - ao_full) / 0.42, 0.0, 1.0) * (~etched) * (M != 13) * (~is_poly_px)
rough += grime * 0.12
rough_pad = np.clip(blur(rough[ij], 0.30), 0.06, 0.96)
metal_pad = np.clip(blur(metal[ij], 0.30), 0.0, 1.0)
write_png('AO', ao_pad)
write_png('Metallic', metal_pad)
write_png('Roughness', rough_pad)
write_png('ORM', np.stack([ao_pad, rough_pad, metal_pad], axis=2))

# 3) ShellMask (metal clamp, throat, backstrap, barricade shoe & adapter)
shell = np.isin(M, [1, 2, 3, 4, 5, 13]).astype('f')
write_png('ShellMask', shell[ij])

# 4) BaseColor (sRGB pure albedo — crisp satin Nylon-66 vs jet-black etched stipple + billet sheen)
rgb = PALETTE[M, :3].copy()
v3 = V_STIP[is_poly_px, None]
rgb[is_poly_px] = rgb[is_poly_px] * (1.0 - v3) + PALETTE[7, :3] * v3
rgb *= (1.0 + np.minimum(PALETTE[M, 5], 0.011) * lobes * 1.25 + tool * 0.008)[:, :, None]
rgb += edge_wear[:, :, None] * np.array([0.024, 0.027, 0.031], dtype='f')
rgb *= (1.0 - grime * 0.22)[:, :, None]
write_png('BaseColor', srgb(blur(rgb[ij], 0.28)))

# 5) MaterialID
write_png('MaterialID', M[ij].astype('f') / 255.0)

# 6) NormalGL (+Y) & NormalDX (-Y)
normal = S[:, :, 6:9][ij].copy()
normal[RESERVED_Y:, :] = [0.0, 0.0, 1.0]
grain_h = blur((micro - etched * 0.008).astype('f')[ij], 0.44)
normal[:, :, 0] -= cv2.Sobel(grain_h, cv2.CV_32F, 1, 0, ksize=3, scale=2.0)
normal[:, :, 1] -= cv2.Sobel(grain_h, cv2.CV_32F, 0, 1, ksize=3, scale=2.0)
# Keep ultra-sharp 4K stipple normals unblurred (light 0.22 sigma AA only!)
normal = blur(normal, 0.22)
normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-4)
write_png('NormalGL', normal * 0.5 + 0.5)
normal[:, :, 1] *= -1.0
write_png('NormalDX', normal * 0.5 + 0.5)

print(f'\nPRX_BAKE_DONE total={time.time() - t0:.1f}s', flush=True)
