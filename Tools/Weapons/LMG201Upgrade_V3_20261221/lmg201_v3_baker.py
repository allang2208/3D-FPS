"""QJB-201 V3 AAA Upgrade | Full 10-Map 4K PBR Embree 4 Raycast Baker (4096x4096).
Outputs ALL 10 Full-Pipeline 4K PBR Texture Maps for every UV Set:
  1. BaseColor_4K.png   (sRGB 8-bit — physically calibrated military matte albedo)
  2. NormalDX_4K.png    (Linear DirectX -Y for UE 5.8 SM6)
  3. NormalGL_4K.png    (Linear OpenGL +Y for Blender Cycles)
  4. Roughness_4K.png   (Linear 8-bit)
  5. Metallic_4K.png    (Linear 8-bit)
  6. AO_4K.png          (Linear 8-bit — 20-sample stratified cosine-hemisphere Embree raytraced AO!)
  7. Height16_4K.png    (Linear 16-bit precision raycast height!)
  8. Curvature_4K.png   (Linear 8-bit — High-Poly normal convexity & crevice curvature!)
  9. MaterialID_4K.png  (Color-coded Material ID mask!)
  10. ORM_4K.png        (UE 5.8 packed R=AO, G=Roughness, B=Metallic)
"""
import json, time, math
from pathlib import Path
import numpy as np
import cv2
import numba
from scipy.ndimage import distance_transform_edt
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh

cv2.setNumThreads(6)

# Physically Calibrated QJB-201 V4 AAA Military PBR Palette (multi-tone VKT-68S / HRX-8M / Concept R1 contrast!):
# [linR, linG, linB, Metallic, Roughness, MicroGrainAmp]
PALETTE = np.array([
    [0.000, 0.000, 0.000, 0.00, 0.50, 0.0000],  # 00 unused
    [0.032, 0.036, 0.042, 0.88, 0.38, 0.0075],  # 01 MAT_ANODIZED_ALU (forged 7075 receiver & feed cover)
    [0.022, 0.025, 0.031, 0.91, 0.35, 0.0070],  # 02 MAT_PARKER_STEEL (forged hinge, rack rail, barrel, gas block, bipod)
    [0.148, 0.158, 0.175, 0.96, 0.24, 0.0052],  # 03 MAT_MACHINED_STL (brushed guide rod, Torx bolts, QD cup, roll pins!)
    [0.011, 0.013, 0.016, 0.86, 0.34, 0.0050],  # 04 MAT_BLACK_OXIDE (fastener star sockets, sight bore, steel clips)
    [0.004, 0.005, 0.006, 0.20, 0.84, 0.0035],  # 05 MAT_CAVITY_DARK (deep shadowed interior cavities)
    [0.016, 0.0175,0.0205,0.00, 0.52, 0.0320],  # 06 MAT_NYLON_POLY (structural glass-filled Nylon-66 chassis — rich EDM grain!)
    [0.004, 0.0045,0.0055,0.00, 0.84, 0.0260],  # 07 MAT_POLY_VALLEY (deep checkering/waffle/groove valleys)
    [0.006, 0.0065,0.0075,0.00, 0.84, 0.0380],  # 08 MAT_EPDM_RUBBER (jet-black vulcanized matte recoil rubber!)
    [0.340, 0.248, 0.102, 0.92, 0.28, 0.0045],  # 09 MAT_BRASS_CASE (5.8x42mm brass casing)
    [0.375, 0.160, 0.074, 0.94, 0.26, 0.0042],  # 10 MAT_COPPER_JACKET (5.8x42mm copper bullet)
    [0.024, 0.034, 0.017, 0.00, 0.88, 0.0220],  # 11 MAT_CORDURA_1000D (1000D Ranger-Green Cordura)
    [0.016, 0.022, 0.012, 0.00, 0.84, 0.0200],  # 12 MAT_WEBBING_NYLON (25mm heavy nylon webbing)
    [0.095, 0.098, 0.068, 0.00, 0.82, 0.0140],  # 13 MAT_STITCH_THREAD (3D khaki-olive stitched thread)
    [0.300, 0.315, 0.335, 0.12, 0.42, 0.0032],  # 14 MAT_LASER_ETCH (crisp muted industrial laser markings)
    [0.280, 0.022, 0.018, 0.04, 0.34, 0.0022],  # 15 MAT_RED_ENAMEL (selector red dot)
    [0.010, 0.011, 0.013, 0.00, 0.67, 0.0440],  # 16 MAT_NYLON_CHEEK (coarser ultra-matte textured cheek saddle / grip accents!)
], dtype=np.float32)

# Vivid distinguishable RGB colors for MaterialID map (for archival / Substance inspection!)
ID_COLORS = np.array([
    [0.00, 0.00, 0.00],  # 00
    [0.28, 0.42, 0.62],  # 01 Anodized Alu
    [0.18, 0.24, 0.34],  # 02 Parker Steel
    [0.72, 0.78, 0.86],  # 03 Machined Steel
    [0.20, 0.18, 0.28],  # 04 Black Oxide
    [0.10, 0.10, 0.10],  # 05 Cavity
    [0.85, 0.55, 0.20],  # 06 Nylon Polymer Chassis
    [0.55, 0.30, 0.10],  # 07 Polymer Valley
    [0.25, 0.62, 0.68],  # 08 EPDM Rubber
    [0.92, 0.78, 0.22],  # 09 Brass
    [0.88, 0.42, 0.18],  # 10 Copper
    [0.24, 0.58, 0.26],  # 11 Cordura
    [0.15, 0.38, 0.18],  # 12 Webbing
    [0.86, 0.84, 0.46],  # 13 Stitch
    [0.95, 0.95, 0.95],  # 14 Laser Etch
    [0.95, 0.14, 0.14],  # 15 Red Enamel
    [0.72, 0.42, 0.62],  # 16 Nylon Cheek / Overmold
], dtype=np.float32)


def unit(v):
    return v / np.maximum(1e-9, np.linalg.norm(v, axis=-1, keepdims=True))


def vec(v):
    return np.ascontiguousarray(v, dtype='f')


def blur(a, s):
    return cv2.GaussianBlur(a, (0, 0), s)


def srgb(a):
    a = np.clip(a, 0.0, 1.0)
    return np.where(a < 0.0031308, a * 12.92, 1.055 * np.power(np.maximum(a, 1e-8), 1.0 / 2.4) - 0.055)


@numba.njit(cache=True)
def raster_uv(uv_px, N):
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


def make_embree_scene(H_p, H_f, tri_idx):
    sc = EmbreeScene()
    if len(tri_idx) == 0:
        return sc, None
    mesh = TriangleMesh(sc, vec(H_p), np.ascontiguousarray(H_f[tri_idx], dtype='i'))
    return sc, mesh


def mix3(attr, idx, u, v):
    z = attr[idx]
    return z[:, 0] + (z[:, 1] - z[:, 0]) * u[:, None] + (z[:, 2] - z[:, 0]) * v[:, None]


def raycast(sc, H_n, idx_map, p, n, cage, depth):
    if len(idx_map) == 0:
        empty = np.zeros(len(p), dtype=bool)
        return empty, np.empty(0, dtype=np.int32), np.empty((0, 3), dtype='f'), np.empty(0, dtype='f')
    hits = sc.run(vec(p + n * cage), vec(-n), output=1)
    f = hits['primID']
    delta = cage - hits['tfar']
    good = (f >= 0) & (delta >= -depth)
    j = idx_map[f[good]]
    norm = unit(mix3(H_n, j, hits['u'][good], hits['v'][good]))
    return good, j, norm, delta[good]


def write_png(out_dir, prefix, name, arr, bits=8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype('uint16' if bits == 16 else 'uint8')
    if out.ndim == 3:
        out = out[:, :, ::-1]  # RGB -> BGR for OpenCV
    loc = Path(out_dir) / f"T_LMG201_V3_{prefix}_{name}_4K.png"
    if not cv2.imwrite(str(loc), np.ascontiguousarray(out[::-1]), [cv2.IMWRITE_PNG_COMPRESSION, 4]):
        raise OSError(loc)
    return loc


def bake_full_10map_pbr(
    work_dir,
    out_tex_dir,
    prefix,
    N=4096,
    ao_dist=14.0,
    ao_samples=20,
    seed=20261221,
    custom_post_fn=None,
    self_bake=False,
    valley_parts=None,
    torx_parts=None,
    extra_ao_npz=None,
):
    """Execute full High->Low Embree 4 bake + 10-map 4K PBR synthesis.
    If self_bake=True (e.g. when High==Low with procedural surface micro-detail), uses low.npz as H directly.
    """
    t0 = time.time()
    work_dir = Path(work_dir)
    out_tex_dir = Path(out_tex_dir)
    out_tex_dir.mkdir(parents=True, exist_ok=True)

    L = dict(np.load(work_dir / "low.npz"))
    B = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy")
    low_meta = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))

    if self_bake or not (work_dir / "high.npz").exists():
        H = L
        high_meta = low_meta
    else:
        H = dict(np.load(work_dir / "high.npz"))
        high_meta = json.loads((work_dir / "high.json").read_text(encoding="utf-8"))
    high_by_name = {rec["name"]: idx for idx, rec in enumerate(high_meta)}

    print(f"\n=== EMBREE 4 FULL 10-MAP 4K PBR BAKE [{prefix}] ({N}x{N}) ===", flush=True)

    # Build AO scene (High-Poly + optional neighbor context occluders!)
    if extra_ao_npz and Path(extra_ao_npz).exists():
        ex = np.load(extra_ao_npz)
        ao_p = np.concatenate([H['p'], ex['p']], axis=0)
        ao_f = np.concatenate([H['f'], ex['f'] + len(H['p'])], axis=0)
    else:
        ao_p, ao_f = H['p'], H['f']
    ao_scene, _ao_m = make_embree_scene(ao_p, ao_f, np.arange(len(ao_f), dtype=np.int32))

    # Rasterize UV triangles
    uv_px = (UV * N - 0.5).astype('float32')
    ids, ab = raster_uv(uv_px, N)
    pixels = np.flatnonzero(ids.ravel() >= 0)
    fid = ids.ravel()[pixels]
    order = np.argsort(fid, kind='stable')
    pixels = pixels[order]
    fid = fid[order]
    groups = L['i'][fid]
    ab_flat = ab.reshape(-1, 2)[pixels]

    # buf channels: 0..2 pos, 3..5 world_hn, 6..8 tangent_n, 9 height, 10 mat_id, 11 oi_idx
    buf = np.zeros((N * N, 12), dtype=np.float32)

    dec_oid_mask = np.array([rec.get("is_decal", 0) == 1 for rec in high_meta])
    dec_tris = np.flatnonzero(dec_oid_mask[H['i']]) if dec_oid_mask.any() else np.empty(0, dtype=np.int32)
    dec_scene, _dec_m = make_embree_scene(H['p'], H['f'], dec_tris)

    valley_parts = set(valley_parts or ())
    torx_parts = set(torx_parts or ())

    for oi_idx, rec in enumerate(low_meta):
        lo_i, hi_i = np.searchsorted(groups, [oi_idx, oi_idx + 1])
        if lo_i == hi_i:
            continue
        name = rec["name"]
        cage = float(rec.get("cage", 0.50))
        depth = float(rec.get("depth", 2.00))

        if not self_bake:
            h_ids = []
            if name in high_by_name:
                h_ids.append(high_by_name[name])
            for ex_nm in rec.get("extra_high", ()):
                if ex_nm in high_by_name:
                    h_ids.append(high_by_name[ex_nm])
            chosen = np.flatnonzero(np.isin(H['i'], h_ids)) if h_ids else np.empty(0, dtype=np.int32)
            part_sc, _part_m = make_embree_scene(H['p'], H['f'], chosen)
        else:
            chosen = np.empty(0, dtype=np.int32)
            part_sc = None

        is_val = (name in valley_parts) or ('Checkering' in name) or ('Stipple' in name) or ('GripShell' in name)
        is_torx = (name in torx_parts) or ('Torx' in name) or ('Bolt' in name) or ('Pin' in name) or ('Screw' in name)

        for a in range(lo_i, hi_i, 240000):
            q = slice(a, min(a + 240000, hi_i))
            fi = fid[q]
            u, v = ab_flat[q].T
            pos = mix3(L['p'][L['f']], fi, u, v)
            normal = unit(mix3(B['n'], fi, u, v))
            t = mix3(B['t'], fi, u, v)
            t = unit(t - normal * np.sum(t * normal, axis=1)[:, None])
            b = np.cross(normal, t) * B['s'][fi, 0]

            hn = normal.copy()
            col_id = L['m'][fi].copy()
            h_val = np.zeros(len(fi), dtype='f')

            if not self_bake and len(chosen) == 0:
                print(f"  WARNING: Low part '{name}' matched 0 High-Poly triangles!", flush=True)
            if not self_bake and len(chosen):
                hit, j, nn, dh = raycast(part_sc, H['n'], chosen, pos, normal, cage, depth)
                if len(j):
                    # Guard against back-face ray leaks (ensure dot > -0.15)
                    align = np.sum(normal[hit] * nn, axis=1) > -0.10
                    h_idx = np.flatnonzero(hit)[align]
                    j_ok = j[align]
                    nn_ok = nn[align]
                    dh_ok = dh[align]
                    hn[h_idx] = nn_ok
                    h_val[h_idx] = dh_ok
                    col_id[h_idx] = H['m'][j_ok]
                    if is_val:
                        valley = (dh_ok < -0.20) & (col_id[h_idx] == 6)
                        col_id[h_idx[valley]] = 7  # MAT_POLY_VALLEY
                    elif is_torx:
                        deep = (dh_ok < -0.22) & (col_id[h_idx] == 3)
                        col_id[h_idx[deep]] = 4   # MAT_BLACK_OXIDE inside Torx star!

            if len(dec_tris):
                hit_d, jd, nnd, dhd = raycast(dec_scene, H['n'], dec_tris, pos, normal, 0.55, 0.30)
                if len(jd):
                    g = np.flatnonzero(hit_d)
                    align = np.sum(normal[g] * nnd, axis=1) > 0.35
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
            buf[out_px, :3] = pos + h_val[:, None] * normal
            buf[out_px, 3:6] = hn
            buf[out_px, 6:9] = local_n
            buf[out_px, 9] = h_val
            buf[out_px, 10] = col_id
            buf[out_px, 11] = oi_idx

    print(f"  High->Low raycast transfer done ({time.time()-t0:.1f}s)", flush=True)

    # 20-sample stratified cosine-hemisphere Embree AO (computed at 2K half-res -> bilateral-style valid upsample to 4K!)
    rng_ao = np.random.default_rng(seed)
    full = (ids >= 0)
    base_idx = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :]
    for d_off in (1, N, N + 1):
        cand = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :] + d_off
        base_idx = np.where((~full.ravel()[base_idx]) & full.ravel()[cand], cand, base_idx)
    valid_half = np.flatnonzero(full.ravel()[base_idx.ravel()])
    ao_half = np.zeros(base_idx.size, dtype='f')
    for a in range(0, len(valid_half), 160000):
        grp = valid_half[a:a + 160000]
        vals = buf[base_idx.ravel()[grp]]
        p_ao = vals[:, :3]
        n_ao = vals[:, 3:6]
        ori = vec(p_ao + n_ao * 0.04)
        ax_ref = np.zeros_like(p_ao)
        ax_ref[:, 2] = 1.0
        ax_ref[np.abs(n_ao[:, 2]) > 0.87] = (0.0, 1.0, 0.0)
        t_ao = unit(np.cross(n_ao, ax_ref))
        b_ao = np.cross(n_ao, t_ao)
        theta = rng_ao.uniform(0.0, math.tau, len(p_ao)).astype('f')
        hits_acc = np.zeros(len(p_ao), dtype='f')
        for j in range(ao_samples):
            r2 = (j + rng_ao.random(len(p_ao), dtype=np.float32)) / ao_samples
            phi = theta + 2.3999632 * j
            zz = np.sqrt(1.0 - r2)
            rr = np.sqrt(r2)
            dirs = t_ao * (rr * np.cos(phi))[:, None] + b_ao * (rr * np.sin(phi))[:, None] + n_ao * zz[:, None]
            dist = ao_scene.run(ori, vec(dirs), query='DISTANCE')
            hits_acc += (np.maximum(0.0, 1.0 - np.maximum(0.0, dist) / ao_dist) ** 1.32) * (dist > 0)
        ao_half[grp] = 1.0 - 0.84 * hits_acc / ao_samples
    ao_2d = ao_half.reshape(base_idx.shape)
    w_ao = (ao_2d > 0).astype('f')
    ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
    ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
    print(f"  {ao_samples}-sample Embree AO done ({time.time()-t0:.1f}s)", flush=True)

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    # Multi-scale physically realistic surface micro-texture:
    # 1) Fine EDM-sparked injection-mold pebble grain (PA66-GF30 glass-filled polymer & vulcanized EPDM!)
    rng = np.random.default_rng(seed + 77)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    fine_peb = blur(raw, 0.52)                                   # ultra-crisp 2px spark grain
    mid_peb  = blur(raw, 1.45) * 3.4                             # tactile 0.5mm mold pebble
    coarse_p = blur(rng.standard_normal((N, N), dtype=np.float32), 3.6) * 5.2  # subtle matte molding undulation
    lobes = np.clip(0.55 * fine_peb + 0.50 * mid_peb + 0.22 * coarse_p, -2.5, 2.5)

    # 2) Organic hand-oil / tactical handling roughness breakup (never cheap uniform clay!)
    macro_oil = cv2.resize(rng.standard_normal((48, 48), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil += 0.55 * cv2.resize(rng.standard_normal((128, 128), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil = np.clip(macro_oil * 0.45, -1.0, 1.0)

    # 3) World-space 3D CNC directional brushing grain on machined metals (seam-free across UV islands!)
    machined = np.isin(M, [1, 2, 3, 4, 9, 10])
    tool = (np.sin(S[:, :, 1] * 8.5 + S[:, :, 2] * 3.4 + mid_peb * 0.22) * 0.72
            + np.sin(S[:, :, 0] * 14.0 + S[:, :, 1] * 1.8) * 0.28) * machined

    # True Curvature map from High-Poly world normal spatial gradient + High->Low tangent tilt + AO cavity!
    wn = S[:, :, 3:6].copy()
    wn_pad = wn[ij]
    # Compute smooth divergence of world normal strictly INSIDE UV islands (NEVER across UV seam gutters!)
    valid_inner = cv2.erode(valid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    gx_n = cv2.Sobel(wn_pad, cv2.CV_32F, 1, 0, ksize=3, scale=0.25)
    gy_n = cv2.Sobel(wn_pad, cv2.CV_32F, 0, 1, ksize=3, scale=0.25)
    grad_mag = np.sqrt(np.sum(gx_n * gx_n + gy_n * gy_n, axis=2)) * valid_inner.astype(np.float32)
    n_loc = S[:, :, 6:9]
    tilt = np.clip((1.0 - n_loc[:, :, 2]) * 3.4, 0.0, 1.0)
    # Distinguish convex edges (high AO + normal bend) vs concave crevices (low AO + normal bend)
    convex = np.clip((np.maximum(tilt * 0.85, np.clip(grad_mag * 1.55, 0.0, 1.0))) * np.clip((ao_full - 0.44) / 0.38, 0.0, 1.0), 0.0, 1.0)
    cavity = np.clip((0.72 - ao_full) / 0.54, 0.0, 1.0)
    curv_map = np.clip(0.50 + 0.48 * convex - 0.46 * cavity, 0.0, 1.0)

    # Edge-polish / handling sheen on real convex metal & polymer ridges (modulated by organic breakup!)
    is_metal = np.isin(M, [1, 2, 3, 4])
    is_poly  = np.isin(M, [6, 16])
    is_rub   = np.isin(M, [8])
    wear_break = np.clip(0.58 + 0.42 * (lobes * 0.42 + 0.5) + 0.22 * macro_oil, 0.0, 1.0)
    edge_wear_m = np.clip(convex * wear_break * is_metal, 0.0, 1.0)
    edge_wear_p = np.clip(convex * wear_break * is_poly, 0.0, 1.0)
    edge_wear_r = np.clip(convex * wear_break * is_rub, 0.0, 1.0)

    # Build Base Arrays
    rgb = PALETTE[M, :3].copy()
    metal = PALETTE[M, 3].copy()
    rough = PALETTE[M, 4].copy()
    height = S[:, :, 9].copy()
    normal = S[:, :, 6:9].copy()

    # Tactile micro-surface displacement: crisp EDM mold pebble on PA66-GF30 / EPDM + fine brushing on steel!
    micro_amp = PALETTE[M, 5]
    # Glass-fiber micro-stipple uses crisp high-freq spark + tactile mid pebble
    poly_grain = (fine_peb * 0.58 + mid_peb * 0.42) * np.where(is_poly | is_rub | (M == 7), 1.0, 0.36)
    micro_h = (poly_grain + tool * 0.22) * micro_amp
    etched = np.isin(M, [14, 15])
    micro_h[etched] *= 0.22

    # Albedo: authentic dark military charcoal/steel + tactile micro-speckle + crisp handled ridge highlights + deep AO crevices!
    speck = np.where(is_poly | is_rub, 0.085, 0.025) * np.clip(fine_peb * 0.6 + mid_peb * 0.4, -1.8, 1.8)
    rgb *= (1.0 + speck + tool * 0.015 + macro_oil * np.where(is_poly, 0.045, 0.025))[:, :, None]
    rgb += edge_wear_m[:, :, None] * np.array([0.058, 0.064, 0.072], dtype=np.float32)  # worn gunmetal/steel chamfer sheen
    rgb += edge_wear_p[:, :, None] * np.array([0.014, 0.0155, 0.0175], dtype=np.float32)  # satin-handled Nylon-66 ridge sheen!
    rgb += edge_wear_r[:, :, None] * np.array([0.005, 0.0055, 0.006], dtype=np.float32)
    grime = np.clip((0.58 - ao_full) / 0.46, 0.0, 1.0) * (~etched)
    rgb *= (1.0 - grime * 0.38)[:, :, None]

    # Roughness: dynamic skin-oil & handling variation (0.42..0.72 on polymer!) + polished bevels + dry dusty crevices!
    rough += (lobes * np.where(is_poly | is_rub, 0.045, 0.024) + tool * 0.014 + macro_oil * np.where(is_poly, 0.075, 0.038)) * np.where(etched, 0.2, 1.0)
    rough -= edge_wear_m * 0.120
    rough -= edge_wear_p * 0.135  # crucial! Handled polymer edges catch crisp satin sheen while flats stay tactile matte!
    rough -= edge_wear_r * 0.065
    rough += grime * 0.15

    # Metallic: subtle sheen boost on worn anodized steel chamfers, drop in dusty crevices
    metal += edge_wear_m * 0.06
    metal -= grime * is_metal * 0.10

    # Optional set-specific bespoke surface pass (e.g. laser markings, 1000D Cordura weave, barrel soot/heat!)
    if custom_post_fn is not None:
        rgb, rough, metal, micro_h, M = custom_post_fn(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes)

    # Pad across UV gutters cleanly via nearest-valid EDT
    height_pad = (height + micro_h)[ij]
    ao_pad = np.clip(ao_full[ij], 0.14, 1.0)
    rough_pad = np.clip(blur(rough[ij], 0.32), 0.08, 0.96)
    metal_pad = np.clip(blur(metal[ij], 0.32), 0.0, 0.98)
    curv_pad = np.clip(blur(curv_map[ij], 0.35), 0.0, 1.0)
    bc_pad = srgb(blur(rgb[ij], 0.32))
    id_pad = ID_COLORS[np.clip(M[ij], 0, len(ID_COLORS) - 1)]

    # Tangent NormalGL (+Y) & NormalDX (-Y) combining High-Poly baked normal + micro-height Sobel!
    nrm_pad = normal[ij].copy()
    gh = blur(micro_h[ij].astype('f'), 0.48)
    nrm_pad[:, :, 0] -= cv2.Sobel(gh, cv2.CV_32F, 1, 0, ksize=3, scale=2.10)
    nrm_pad[:, :, 1] -= cv2.Sobel(gh, cv2.CV_32F, 0, 1, ksize=3, scale=2.10)
    nrm_pad = blur(nrm_pad, 0.28)
    nrm_pad /= np.maximum(np.linalg.norm(nrm_pad, axis=2, keepdims=True), 1e-4)

    # Save ALL 10 Full-Pipeline 4K PBR Maps!
    write_png(out_tex_dir, prefix, "BaseColor",  bc_pad, bits=8)
    write_png(out_tex_dir, prefix, "NormalGL",   nrm_pad * 0.5 + 0.5, bits=8)
    nrm_dx = nrm_pad.copy()
    nrm_dx[:, :, 1] *= -1.0
    write_png(out_tex_dir, prefix, "NormalDX",   nrm_dx * 0.5 + 0.5, bits=8)
    write_png(out_tex_dir, prefix, "Roughness",  rough_pad, bits=8)
    write_png(out_tex_dir, prefix, "Metallic",   metal_pad, bits=8)
    write_png(out_tex_dir, prefix, "AO",         ao_pad, bits=8)
    write_png(out_tex_dir, prefix, "Height16",   0.50 + height_pad / 3.20, bits=16)
    write_png(out_tex_dir, prefix, "Curvature",  curv_pad, bits=8)
    write_png(out_tex_dir, prefix, "MaterialID", id_pad, bits=8)
    write_png(out_tex_dir, prefix, "ORM",        np.stack([ao_pad, rough_pad, metal_pad], axis=2), bits=8)

    dt = time.time() - t0
    v_m = valid
    print(f"  10_MAPS_SAVED [{prefix}] in {dt:.1f}s | sRGB_mean={bc_pad[v_m].mean()*255:.1f} "
          f"AO={ao_pad[v_m].mean():.3f} Rgh={rough_pad[v_m].mean():.3f} Met={metal_pad[v_m].mean():.3f}", flush=True)
    return {
        "prefix": prefix,
        "res": N,
        "seconds": round(dt, 1),
        "maps": [
            "BaseColor", "NormalDX", "NormalGL", "Roughness", "Metallic",
            "AO", "Height16", "Curvature", "MaterialID", "ORM"
        ],
    }
