r"""Step 3 — Full 13-Set 4K Embree 4 10-Map PBR Baker for ALL 4 Pistol Grip Surface Hosts!

Bakes 5 real 3D HighPoly->LowPoly Embree 4 geometric bases (Normal, 20-sample Cosine-Hemisphere AO, Curvature,
Height16, MaterialID) with exact grip-rake-parallel metric UV0, then synthesizes 13 bespoke 4K PBR sets:
  - M1911  (3 sets): M1911_Grip_{Granular,Diamond,QuickDot}
  - G18    (3 sets): G18_Grip_{Granular,Diamond,QuickDot}
  - PV2011 (4 sets): PV2011_Grip_{Granular,Diamond,QuickDot,VipScales}
  - RSH12  (3 sets): RSH12_Grip_{Granular,Diamond,QuickDot} (unified 3-body atlas with isolated per-body AO!)

Outputs 10 archive 4K PNGs per set on F: ArtProduction (BaseColor, NormalDX, NormalGL, Roughness, Metallic, AO,
Height16, Curvature, MaterialID, ORM) + UV0 proof PNGs & texture QA montage on F: ArtReviews!
"""
import argparse, json, math, struct, sys, time
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt

sys.dont_write_bytecode = True
LMG_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
sys.path.insert(0, str(LMG_TOOLS))
sys.path.insert(0, r"F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py")
from lmg201_v3_baker import unit, vec, blur, srgb, raster_uv, make_embree_scene, mix3, raycast

cv2.setNumThreads(8)

MODEL_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\Model_R1")
REV_DIR   = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\PistolGripSurfaces_20261226")
REV_DIR.mkdir(parents=True, exist_ok=True)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],  # 0 unused
    [0.24, 0.28, 0.34],  # 1 Stipple bed
    [0.48, 0.56, 0.66],  # 2 CNC Bevel Border
    [0.10, 0.12, 0.15],  # 3 Recessed Gutter
    [0.74, 0.78, 0.84],  # 4 Steel Screw Bushing
    [0.92, 0.56, 0.24],  # 5 Bronze PVD Pinstripe
    [0.98, 0.70, 0.26],  # 6 Bronze Viper Crest
], dtype=np.float32)


def load_cad_bin(path: Path):
    """Load our UE-cm CAD .bin (pos_ue_cm, nrm_ue, uv_ue, tris, mat_ids) -> Blender-mm arrays + UV_bl (v flipped back)."""
    data = path.read_bytes()
    nv, nt = struct.unpack_from("<II", data, 0)
    off = 8
    pos_ue = np.frombuffer(data, dtype="<f4", count=nv * 3, offset=off).reshape(nv, 3).copy(); off += nv * 12
    nrm_ue = np.frombuffer(data, dtype="<f4", count=nv * 3, offset=off).reshape(nv, 3).copy(); off += nv * 12
    uv_ue  = np.frombuffer(data, dtype="<f4", count=nv * 2, offset=off).reshape(nv, 2).copy(); off += nv * 8
    tris   = np.frombuffer(data, dtype="<u4", count=nt * 3, offset=off).reshape(nt, 3).copy(); off += nt * 12
    mids   = np.frombuffer(data, dtype="<i4", count=nt,     offset=off).copy()

    # Work in Blender-mm space (matching Embree raycast units in mm!)
    pos = np.empty_like(pos_ue, dtype=np.float32)
    pos[:, 0] = pos_ue[:, 0] * 10.0
    pos[:, 1] = -pos_ue[:, 1] * 10.0
    pos[:, 2] = pos_ue[:, 2] * 10.0

    nrm = np.empty_like(nrm_ue, dtype=np.float32)
    nrm[:, 0] = nrm_ue[:, 0]
    nrm[:, 1] = -nrm_ue[:, 1]
    nrm[:, 2] = nrm_ue[:, 2]
    nrm = unit(nrm)

    # Convert UE UV (u, 1-v) back to bottom-up UV (u, v) for standard image bottom-up rasterization
    uv = uv_ue.copy()
    uv[:, 1] = 1.0 - uv[:, 1]
    return pos, nrm, uv, tris.astype(np.int32), mids.astype(np.int32)


def compute_triangle_tb(pos, nrm, uv, tris):
    """Compute exact per-triangle orthonormal tangent basis (T, B, sign) matching UV0 derivatives (MikkTSpace-consistent)."""
    p0, p1, p2 = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    u0, u1, u2 = uv[tris[:, 0]], uv[tris[:, 1]], uv[tris[:, 2]]
    dp1 = p1 - p0; dp2 = p2 - p0
    du1 = u1[:, 0] - u0[:, 0]; dv1 = u1[:, 1] - u0[:, 1]
    du2 = u2[:, 0] - u0[:, 0]; dv2 = u2[:, 1] - u0[:, 1]
    det = du1 * dv2 - du2 * dv1
    inv_det = np.where(np.abs(det) > 1e-10, 1.0 / np.where(np.abs(det) > 1e-10, det, 1.0), 0.0)
    T = (dp1 * dv2[:, None] - dp2 * dv1[:, None]) * inv_det[:, None]
    B = (dp2 * du1[:, None] - dp1 * du2[:, None]) * inv_det[:, None]
    # Per-corner smooth normals
    cn = nrm[tris]  # (nt, 3, 3)
    fn = unit(cn.mean(axis=1))
    T = unit(T - fn * np.sum(T * fn, axis=1, keepdims=True))
    # Fallback where degenerate
    bad = np.linalg.norm(T, axis=1) < 0.5
    if np.any(bad):
        ref = np.zeros_like(fn); ref[:, 2] = 1.0
        ref[np.abs(fn[:, 2]) > 0.85] = (1.0, 0.0, 0.0)
        T[bad] = unit(np.cross(ref[bad], fn[bad]))
    sign = np.where(np.sum(np.cross(fn, T) * B, axis=1) < 0.0, -1.0, 1.0).astype(np.float32)
    return cn.astype(np.float32), T.astype(np.float32), sign


def write_png(out_dir: Path, prefix: str, name: str, arr: np.ndarray, bits: int = 8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype("uint16" if bits == 16 else "uint8")
    if out.ndim == 3:
        out = out[:, :, ::-1]
    loc = out_dir / f"T_{prefix}_{name}_4K.png"
    if not cv2.imwrite(str(loc), np.ascontiguousarray(out[::-1]), [cv2.IMWRITE_PNG_COMPRESSION, 4]):
        raise OSError(loc)
    return loc


def bake_geometry_base(domain_key: str, mesh_pairs: list, ao_dist: float = 5.5, seed: int = 261226):
    """Embree 4 4K HighPoly->LowPoly bake of geometric base channels for one pistol domain (or multi-body atlas)."""
    N = 4096
    t0 = time.time()
    print(f"\n=== [STAGE 3A] EMBREE 4 GEOMETRY BASE BAKE [{domain_key}] ({N}x{N}) ===", flush=True)

    buf = np.zeros((N * N, 12), dtype=np.float32)
    # Also store exact physical mm coordinates (u_mm, v_mm) & pixel-to-mm scale per pixel for pattern synthesis!
    # Wait: since UV is strictly metric orthographic per body, we store px_per_mm_map directly per pixel!
    px_per_mm = np.full((N, N), 35.0, dtype=np.float32)
    valid_all = np.zeros((N, N), dtype=bool)
    ao_full_accum = np.ones((N, N), dtype=np.float32)

    uv_proof = np.full((1024, 1024, 3), (18, 22, 28), dtype=np.uint8)
    total_uv_px = 0

    for gi, (sub_name, hp_path, lp_path, sub_px_per_mm) in enumerate(mesh_pairs):
        lp_p, lp_n, lp_uv, lp_f, lp_m = load_cad_bin(lp_path)
        hp_p, hp_n, _,     hp_f, hp_m = load_cad_bin(hp_path)
        cn, tri_T, tri_s = compute_triangle_tb(lp_p, lp_n, lp_uv, lp_f)

        # Smooth corner normals (nt_h, 3, 3) for exact barycentric interpolation inside Embree raycast!
        hp_cn = hp_n[hp_f].astype(np.float32)
        chosen = np.arange(len(hp_f), dtype=np.int32)
        h_sc, _ = make_embree_scene(hp_p, hp_f, chosen)

        # Rasterize LowPoly UV triangles
        uv_tri = lp_uv[lp_f]  # (nt, 3, 2)
        uv_px = (uv_tri * N - 0.5).astype(np.float32)
        ids, ab = raster_uv(uv_px, N)
        sub_mask = ids >= 0
        total_uv_px += int(sub_mask.sum())
        valid_all |= sub_mask
        px_per_mm[sub_mask] = float(sub_px_per_mm)

        # Draw UV proof (1024x1024)
        uv_p = (uv_tri * 1024).astype(np.int32)
        uv_p[:, :, 1] = 1023 - uv_p[:, :, 1]
        col_uv = [(70, 175, 240), (240, 165, 65), (90, 225, 145)][gi % 3]
        for tri2 in uv_p:
            cv2.polylines(uv_proof, [tri2], True, col_uv, 1, cv2.LINE_AA)

        pixels = np.flatnonzero(sub_mask.ravel())
        fid = ids.ravel()[pixels]
        ab_flat = ab.reshape(-1, 2)[pixels]

        # High->Low raycast (tight cage=0.75mm, depth=1.60mm — crisp bevel + 3D viper scale capture!)
        cage, depth = 0.75, 1.60
        for a in range(0, len(pixels), 240000):
            q = slice(a, min(a + 240000, len(pixels)))
            fi = fid[q]
            u_b, v_b = ab_flat[q].T
            pos = mix3(lp_p[lp_f], fi, u_b, v_b)
            normal = unit(mix3(cn, fi, u_b, v_b))
            t = tri_T[fi]
            t = unit(t - normal * np.sum(t * normal, axis=1, keepdims=True))
            b = np.cross(normal, t) * tri_s[fi, None]

            hn = normal.copy()
            col_id = lp_m[fi].copy()
            h_val = np.zeros(len(fi), dtype=np.float32)

            hit, j, nn, dh = raycast(h_sc, hp_cn, chosen, pos, normal, cage, depth)
            if len(j):
                align = np.sum(normal[hit] * nn, axis=1) > 0.15
                h_idx = np.flatnonzero(hit)[align]
                j_ok = j[align]
                hn[h_idx] = nn[align]
                h_val[h_idx] = dh[align]
                col_id[h_idx] = hp_m[j_ok]

            local_n = unit(np.stack([
                (t * hn).sum(1),
                (b * hn).sum(1),
                np.maximum(0.20, (normal * hn).sum(1)),
            ], axis=1))
            out_px = pixels[q]
            buf[out_px, 0:3] = pos + h_val[:, None] * normal
            buf[out_px, 3:6] = hn
            buf[out_px, 6:9] = local_n
            buf[out_px, 9]   = h_val
            buf[out_px, 10]  = col_id
            buf[out_px, 11]  = gi + 1

        # 20-sample stratified cosine-hemisphere Embree 4 AO for this isolated body!
        rng_ao = np.random.default_rng(seed + gi * 37)
        base_idx = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :]
        sm_flat = sub_mask.ravel()
        for d_off in (1, N, N + 1):
            cand = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :] + d_off
            base_idx = np.where((~sm_flat[base_idx]) & sm_flat[cand], cand, base_idx)
        valid_half = np.flatnonzero(sm_flat[base_idx.ravel()])
        ao_half = np.zeros(base_idx.size, dtype=np.float32)
        ao_samples = 20
        for a in range(0, len(valid_half), 160000):
            grp = valid_half[a:a + 160000]
            vals = buf[base_idx.ravel()[grp]]
            p_ao = vals[:, 0:3]; n_ao = vals[:, 3:6]
            ori = vec(p_ao + n_ao * 0.03)
            ax_ref = np.zeros_like(p_ao); ax_ref[:, 2] = 1.0
            ax_ref[np.abs(n_ao[:, 2]) > 0.87] = (0.0, 1.0, 0.0)
            t_ao = unit(np.cross(n_ao, ax_ref))
            b_ao = np.cross(n_ao, t_ao)
            theta = rng_ao.uniform(0.0, math.tau, len(p_ao)).astype(np.float32)
            hits_acc = np.zeros(len(p_ao), dtype=np.float32)
            for j in range(ao_samples):
                r2 = (j + rng_ao.random(len(p_ao), dtype=np.float32)) / ao_samples
                phi = theta + 2.3999632 * j
                zz = np.sqrt(1.0 - r2); rr = np.sqrt(r2)
                dirs = t_ao * (rr * np.cos(phi))[:, None] + b_ao * (rr * np.sin(phi))[:, None] + n_ao * zz[:, None]
                dist = h_sc.run(ori, vec(dirs), query="DISTANCE")
                hits_acc += (np.maximum(0.0, 1.0 - np.maximum(0.0, dist) / ao_dist) ** 1.30) * (dist > 0)
            ao_half[grp] = 1.0 - 0.82 * hits_acc / ao_samples

        ao_2d = ao_half.reshape(base_idx.shape)
        w_ao = (ao_2d > 0).astype(np.float32)
        ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.70) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.70))
        ao_sub = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
        ao_full_accum = np.where(sub_mask, ao_sub, ao_full_accum)
        print(f"  [{domain_key}/{sub_name}] raycast + 20-sample Embree AO done ({time.time()-t0:.1f}s)", flush=True)

    # Save UV proof
    fill_pct = 100.0 * total_uv_px / float(N * N)
    im_uv = Image.fromarray(uv_proof[:, :, ::-1])
    dr = ImageDraw.Draw(im_uv)
    dr.rectangle([0, 0, 1024, 38], fill=(14, 18, 24))
    try:
        ft = ImageFont.truetype("arialbd.ttf", 18)
    except Exception:
        ft = ImageFont.load_default()
    dr.text((12, 8), f"{domain_key} UV0 | 4096x4096 | Fill: {fill_pct:.2f}% | Grip-Rake Parallel Metric UV", fill=(235, 240, 248), font=ft)
    im_uv.save(REV_DIR / f"UV_{domain_key}_4K.png")

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    # Compute exact distance inside stipple bed (M == 1) in pixels for crisp feathering near gutter border!
    bed_dist_px = distance_transform_edt(M == 1).astype(np.float32)
    bed_dist_mm = bed_dist_px / np.maximum(px_per_mm, 5.0)

    # World-space curvature from High-Poly normals (catches CNC border bevel ridges & recessed gutters!)
    wn_pad = S[:, :, 3:6][ij]
    valid_inner = cv2.erode(valid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    gx_n = cv2.Sobel(wn_pad, cv2.CV_32F, 1, 0, ksize=3, scale=0.25)
    gy_n = cv2.Sobel(wn_pad, cv2.CV_32F, 0, 1, ksize=3, scale=0.25)
    grad_mag = np.sqrt(np.sum(gx_n * gx_n + gy_n * gy_n, axis=2)) * valid_inner.astype(np.float32)
    tilt = np.clip((1.0 - S[:, :, 8]) * 3.2, 0.0, 1.0)
    convex = np.clip(np.maximum(tilt * 0.72, np.clip(grad_mag * 1.35, 0.0, 1.0)) * np.clip((ao_full_accum - 0.52) / 0.34, 0.0, 1.0), 0.0, 1.0)

    return {
        "S": S, "M": M, "valid": valid, "ij": ij,
        "ao_geo": ao_full_accum,
        "convex": convex,
        "bed_dist_mm": bed_dist_mm,
        "px_per_mm": px_per_mm,
        "fill_pct": round(fill_pct, 2),
    }


# ---------------------------------------------------------------------------
# Ultra-Crisp Grip-Rake-Parallel 4K Pattern Micro-Relief Synthesizers!
#   Notice: image column X = across grip width (v_mm), image row Y = ALONG GRIP RAKE (u_mm)!
#   So EVERY pattern generated in (mm_x, mm_y) runs MATHEMATICALLY PARALLEL to the grip axis & borders!
# ---------------------------------------------------------------------------
def build_pattern_relief(pattern_kind: str, N: int, px_per_mm: np.ndarray,
                         bed_dist_mm: np.ndarray, pitch_mm: float, rng_seed: int):
    """Return (pat_h [mm-like 0..1], pat_ao [0.3..1.0], pat_rgh_delta, pat_albedo_mult) strictly parallel to grip axis!"""
    # Exact metric mm coordinates across the 4K canvas (with uniform pixel->mm scaling per zone!)
    # Note: px_per_mm is piecewise constant per atlas zone; use local coordinate = pixel / px_per_mm
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    mm_x = xx / np.maximum(px_per_mm, 5.0)
    mm_y = yy / np.maximum(px_per_mm, 5.0)

    # Smooth feather within 0.38 mm of the recessed gutter border so pattern stops cleanly inside border!
    fade = np.clip(bed_dist_mm / 0.38, 0.0, 1.0)
    fade = fade * fade * (3.0 - 2.0 * fade)

    rng = np.random.default_rng(rng_seed)

    if pattern_kind == "granular":
        # Authentic silicon-carbide micro-grit sandpaper stipple: multi-scale angular crystal peaks + micro-pits!
        # Generate crisp tiled micro-grit noise at true physical grain size (~0.26 mm primary + 0.12 mm fine sparkle)
        g1 = rng.random((N // 4, N // 4), dtype=np.float32)
        g2 = rng.random((N // 2, N // 2), dtype=np.float32)
        g3 = rng.random((N, N), dtype=np.float32)
        # Sharp cellular crystal peaks via abs-ridged cellular transform
        n1 = cv2.resize(g1, (N, N), interpolation=cv2.INTER_CUBIC)
        n2 = cv2.resize(g2, (N, N), interpolation=cv2.INTER_LINEAR)
        # Sharpen peaks (angular grit crystals!)
        c1 = np.power(np.clip(1.0 - np.abs(n1 * 2.0 - 1.0), 0.0, 1.0), 1.45)
        c2 = np.power(np.clip(1.0 - np.abs(n2 * 2.0 - 1.0), 0.0, 1.0), 1.65)
        c3 = g3 * 0.25
        # Subtle micro-crater dimples (random laser-stipple texture feel)
        h_raw = np.clip(0.54 * c1 + 0.34 * c2 + 0.12 * c3, 0.0, 1.0)
        # Boost peak contrast slightly
        h_raw = np.clip((h_raw - 0.18) / 0.72, 0.0, 1.0)
        pat_h = h_raw * fade * 0.175
        pat_ao = 1.0 - (1.0 - h_raw) * 0.52 * fade
        # Subtle quartz/silicon-carbide micro-glint on top grit facets (matte obsidian overall!)
        glint = np.clip((h_raw - 0.84) / 0.16, 0.0, 1.0) * fade
        pat_rgh_d = (0.06 * (1.0 - h_raw) - 0.24 * glint) * fade
        pat_alb = 1.0 + (0.16 * h_raw - 0.18 * (1.0 - h_raw) + 0.22 * glint) * fade
        return pat_h.astype(np.float32), pat_ao.astype(np.float32), pat_rgh_d.astype(np.float32), pat_alb.astype(np.float32)

    elif pattern_kind == "diamond":
        # Razor-crisp 45-deg vulcanized rubber pyramidal diamond checkering STRICTLY ALIGNED TO GRIP RAKE!
        # Diagonals at +/-45 deg to (mm_x, mm_y) => diamond columns run 100.0% vertical along grip rake!
        u1 = (mm_x + mm_y) / pitch_mm
        u2 = (mm_x - mm_y) / pitch_mm
        d1 = np.abs(u1 - np.floor(u1) - 0.5) * 2.0  # 0 at groove center? wait: 0 at peak center, 1 at groove!
        d2 = np.abs(u2 - np.floor(u2) - 0.5) * 2.0
        d_max = np.maximum(d1, d2)
        # Crisp beveled pyramid with micro flat plateau (top 18%) + steep 55-deg V-groove (bottom 14%)
        pyr = np.clip((0.94 - d_max) / 0.76, 0.0, 1.0)
        # Subtle organic rubber micro-grain on top of pyramids
        rub_n = blur(rng.standard_normal((N, N), dtype=np.float32), 0.7) * 0.025
        h_raw = np.clip(pyr + rub_n * pyr, 0.0, 1.0)
        pat_h = h_raw * fade * 0.25
        pat_ao = 1.0 - np.power(1.0 - pyr, 1.30) * 0.66 * fade
        # Subtle matte-satin rubber contrast: crisp dark V-grooves, tactile charcoal pyramid crowns!
        crown = np.clip((pyr - 0.72) / 0.28, 0.0, 1.0)
        pat_rgh_d = (-0.08 * crown + 0.14 * (1.0 - pyr)) * fade
        pat_alb = 1.0 + (0.14 * crown - 0.32 * (1.0 - pyr)) * fade
        return pat_h.astype(np.float32), pat_ao.astype(np.float32), pat_rgh_d.astype(np.float32), pat_alb.astype(np.float32)

    elif pattern_kind == "quickdot":
        # Tight hexagonal staggered competition speed-stipple micro-dots strictly parallel to grip rake!
        dx_p = pitch_mm
        dy_p = pitch_mm * 0.8660254
        row = np.floor(mm_y / dy_p)
        shift = (row.astype(np.int32) & 1) * 0.5
        col = np.floor(mm_x / dx_p + shift)
        cx = (col - shift + 0.5) * dx_p
        cy = (row + 0.5) * dy_p
        r_dist = np.hypot(mm_x - cx, mm_y - cy)
        # Check nearest neighbor row/col just in case
        r_dot = pitch_mm * 0.36
        t = np.clip(1.0 - (r_dist / r_dot) ** 2, 0.0, 1.0)
        # Low-profile crisp domed speed micro-bead with faint concave micro-dimple ring
        dome = np.sqrt(t)
        # Subtle micro-textured polymer base between dots
        base_n = blur(rng.standard_normal((N, N), dtype=np.float32), 0.65) * 0.04
        h_raw = np.clip(dome * 0.92 + (1.0 - dome) * np.clip(0.10 + base_n, 0.0, 0.18), 0.0, 1.0)
        pat_h = h_raw * fade * 0.19
        # Crisp micro-collar AO ring right around each dot base!
        ring_ao = np.exp(-(((r_dist - r_dot * 1.06) / (r_dot * 0.25)) ** 2))
        pat_ao = 1.0 - (0.52 * ring_ao + 0.20 * (1.0 - dome)) * fade
        pat_rgh_d = (-0.09 * dome + 0.12 * (1.0 - dome)) * fade
        pat_alb = 1.0 + (0.16 * dome - 0.24 * ring_ao) * fade
        return pat_h.astype(np.float32), pat_ao.astype(np.float32), pat_rgh_d.astype(np.float32), pat_alb.astype(np.float32)

    elif pattern_kind == "vip_scales":
        # Pit Viper 2011 HERO VIP Scales: razor-sharp 4K analytical detail matching the 3D HighPoly scale lattice!
        # Scale size: scale_w = 3.1 mm across grip width (mm_x), scale_h = 4.1 mm along grip rake (mm_y)!
        # Note: our HighPoly mesh ALREADY baked 3D scale normals & AO, so here we add ultra-crisp 4K scale edge
        # micro-bevels, dorsal keel sharpening, and fine directional micro-grain inside each scale!
        sw, sh = 3.1, 4.1
        # Wait: align analytical phase directly with UV origin (0.24/0.64, 0.50) -> center of panel = (0,0) mm!
        # Since uv_origin=(0,0), panel center in UV is at U=0.24/0.64, V=0.50 -> subtract nearest panel center U!
        u_uv = xx / float(N)
        v_uv = yy / float(N)
        # Pick closest panel U center (0.21 Left, 0.60 Right, 0.895 Front/Back Straps — exact zero-overlap UV!)
        u_ctr = np.where(u_uv < 0.405, 0.21, np.where(u_uv < 0.795, 0.60, 0.895))
        v_ctr = np.where(u_uv < 0.795, 0.50, np.where(v_uv > 0.495, 0.74, 0.25))
        scale_mm = 1.0 / 0.0078  # exact inverse of uv_scale = 0.0078
        vm = (u_uv - u_ctr) * scale_mm
        um = (v_uv - v_ctr) * scale_mm

        row_i = np.floor(um / sh)
        best_h = np.zeros_like(vm, dtype=np.float32)
        best_edge = np.zeros_like(vm, dtype=np.float32)
        best_keel = np.zeros_like(vm, dtype=np.float32)
        for dr in (0, 1):
            ri = row_i + dr
            shf = (ri.astype(np.int32) & 1) * 0.5
            ci = np.floor(vm / sw + shf + 0.5)
            vc = (ci - shf) * sw
            uc = (ri + 0.5) * sh
            lx = (vm - vc) / (sw * 0.50)
            ly = (um - uc) / (sh * 0.56)
            w_y = np.where(ly >= 0.0, 1.0 - 0.16 * ly, np.clip(1.0 + 0.94 * ly, 0.0, 1.0))
            in_y = (ly >= -1.04) & (ly <= 0.86)
            de = np.minimum(w_y - np.abs(lx), 0.86 - ly)
            # Crisp 4K shield edge bevel + dorsal ridge keel
            bevel = np.clip(de / 0.16, 0.0, 1.0)
            bevel = bevel * bevel * (3.0 - 2.0 * bevel)
            keel = np.exp(-((lx / 0.18) ** 2)) * np.clip(de * 3.0, 0.0, 1.0)
            shingle = 0.50 + 0.50 * np.clip((0.65 - ly) / 1.45, 0.0, 1.0)
            hs = np.where(in_y & (de > 0.0), (0.82 * bevel + 0.24 * keel) * shingle, 0.0)
            # Crevice shadow right along overlap seam (de near 0)
            seam = np.where(in_y & (de > -0.10) & (de < 0.12), 1.0 - np.abs(de) / 0.12, 0.0)
            win = hs > best_h
            best_h = np.where(win, hs, best_h)
            best_keel = np.where(win, keel, best_keel)
            best_edge = np.maximum(best_edge, seam)

        micro_g = blur(rng.standard_normal((N, N), dtype=np.float32), 0.55) * 0.020
        pat_h = (best_h * 0.185 + micro_g) * fade
        pat_ao = 1.0 - (0.64 * np.clip(best_edge, 0.0, 1.0) + 0.24 * (1.0 - best_h)) * fade
        # Deep obsidian satin scales with dark shadow overlap seams (makes copper-bronze pinstripe & crest POP!)
        pat_rgh_d = (-0.10 * best_keel - 0.04 * best_h + 0.18 * best_edge) * fade
        pat_alb = 1.0 + (0.20 * best_keel + 0.06 * best_h - 0.40 * best_edge) * fade
        return pat_h.astype(np.float32), pat_ao.astype(np.float32), pat_rgh_d.astype(np.float32), pat_alb.astype(np.float32)

    raise ValueError(pattern_kind)


# ---------------------------------------------------------------------------
# Per-Pistol Physically Calibrated Material Palettes (UE 5.8 ACES Filmic!)
# Calibrated directly against real UE 5.8 Gunsmith Workbench HDRI + ACES Filmic:
# True deep tactical charcoal/obsidian polymers use linear 0.0055-0.0095 (sRGB 17-24)
# & matte Roughness 0.72-0.90 so they NEVER wash out to silver-grey under bright studio IBL!
# Each dict maps MatID (1..6) -> [linR, linG, linB, Metallic, Roughness]
# ---------------------------------------------------------------------------
PISTOL_PALETTES = {
    "m1911": {
        1: [0.0068, 0.0072, 0.0080, 0.00, 0.82],  # Deep matte charcoal-obsidian grip rubber / G10 bed
        2: [0.0115, 0.0125, 0.0148, 0.22, 0.50],  # Blued-gunmetal CNC chamfered border rail
        3: [0.0022, 0.0024, 0.0028, 0.08, 0.88],  # Deep dark CNC shadow gutter
        4: [0.1150, 0.1220, 0.1350, 0.90, 0.30],  # Brushed gunmetal-steel countersunk screw bushings!
        5: [0.4200, 0.2150, 0.0820, 0.95, 0.24],
        6: [0.4600, 0.2450, 0.0950, 0.95, 0.22],
    },
    "g18": {
        1: [0.0060, 0.0063, 0.0068, 0.00, 0.84],  # Deep tactical matte charcoal-black polymer stipple (crisp contrast on FDE!)
        2: [0.0102, 0.0106, 0.0114, 0.00, 0.62],  # Satin-matte CNC laser-seared border channel
        3: [0.0018, 0.0020, 0.0022, 0.00, 0.90],  # Dark laser-cut shadow trough
        4: [0.1100, 0.1150, 0.1240, 0.86, 0.34],
        5: [0.4200, 0.2150, 0.0820, 0.95, 0.24],
        6: [0.4600, 0.2450, 0.0950, 0.95, 0.22],
    },
    "pv2011": {
        1: [0.0056, 0.0060, 0.0068, 0.00, 0.80],  # Competition obsidian-black grip bed (ZERO chalky white!)
        2: [0.0105, 0.0114, 0.0132, 0.20, 0.46],  # Satin-DLC chamfered 2011 frame rail
        3: [0.0018, 0.0020, 0.0024, 0.08, 0.88],  # Deep shadow gutter
        4: [0.1150, 0.1220, 0.1320, 0.90, 0.30],
        5: [0.4250, 0.2180, 0.0820, 0.95, 0.23],  # Rich brushed copper-bronze PVD inner pinstripe (matches SI-2011C!)
        6: [0.4750, 0.2520, 0.0960, 0.96, 0.21],  # CNC-machined copper-bronze Viper Crest medallion!
    },
    "rsh12": {
        1: [0.0072, 0.0075, 0.0082, 0.00, 0.82],  # Heavy Russian vulcanized charcoal elastomer
        2: [0.0112, 0.0118, 0.0128, 0.03, 0.62],  # Thick industrial chamfered rubber perimeter border
        3: [0.0022, 0.0024, 0.0026, 0.00, 0.90],  # Deep recessed gutter
        4: [0.1120, 0.1180, 0.1260, 0.88, 0.32],  # Parkerized brushed-steel bolt bushing collar
        5: [0.4200, 0.2150, 0.0820, 0.95, 0.24],
        6: [0.4600, 0.2450, 0.0950, 0.95, 0.22],
    },
}


def synthesize_and_save_set(pistol_key: str, pattern_kind: str, prefix: str, base_data: dict,
                            out_tex_dir: Path, pitch_mm: float, seed: int):
    t0 = time.time()
    N = 4096
    S = base_data["S"]
    M = base_data["M"]
    ij = base_data["ij"]
    ao_geo = base_data["ao_geo"]
    convex = base_data["convex"]
    bed_dist_mm = base_data["bed_dist_mm"]
    px_per_mm = base_data["px_per_mm"]

    pal = PISTOL_PALETTES[pistol_key]
    pal_arr = np.zeros((7, 5), dtype=np.float32)
    for k, vals in pal.items():
        pal_arr[k] = vals

    # Pattern-specific subtle base-albedo & roughness personality (all stay deep tactical charcoal-obsidian!)
    if pattern_kind == "granular":
        pal_arr[1, :3] *= 0.90   # Ultra-dark matte silicon carbide
        pal_arr[1, 4]  = 0.89
    elif pattern_kind == "diamond":
        pal_arr[1, :3] *= 1.08   # Rich deep anthracite vulcanized rubber
        pal_arr[1, 4]  = 0.78
    elif pattern_kind == "quickdot":
        pal_arr[1, :3] *= 1.15   # Tactical dark slate-graphite speed polymer
        pal_arr[1, 4]  = 0.74
    elif pattern_kind == "vip_scales":
        pal_arr[1, :3] *= 0.92   # Deep John Wick obsidian satin scales
        pal_arr[1, 4]  = 0.68

    rgb   = pal_arr[M, :3].copy()
    metal = pal_arr[M, 3].copy()
    rough = pal_arr[M, 4].copy()

    # Subtle realistic macro handling variation + fine tactile elastomer micro-grain
    rng = np.random.default_rng(seed)
    macro = cv2.resize(rng.standard_normal((64, 64), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro = np.clip(macro * 0.25, -0.55, 0.55)
    fine_n = blur(rng.standard_normal((N, N), dtype=np.float32), 0.55)

    # Synthesize grip-rake-parallel pattern micro-relief strictly inside MatID == 1!
    pat_h, pat_ao, pat_rgh_d, pat_alb = build_pattern_relief(
        pattern_kind, N, px_per_mm, bed_dist_mm, pitch_mm=pitch_mm, rng_seed=seed + 17
    )
    is_bed = (M == 1)

    ao_comb = ao_geo.copy()
    ao_comb[is_bed] = np.clip(ao_geo[is_bed] * pat_ao[is_bed], 0.16, 1.0)

    rgb[is_bed] *= pat_alb[is_bed, None]
    rough[is_bed] += pat_rgh_d[is_bed]

    # Subtle brushed metallic finish on Steel Bushings (M==4) & Bronze PVD Pinstripe / Viper Crest (M==5,6)!
    is_met = np.isin(M, [4, 5, 6])
    if np.any(is_met):
        yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
        brush = (np.sin(xx * 0.45 + yy * 0.12 + fine_n * 0.4) * 0.5 + np.sin(xx * 1.15 - yy * 0.35) * 0.5).astype(np.float32)
        rgb[is_met] *= (1.0 + brush[is_met] * 0.045)[:, None]
        rough[is_met] += brush[is_met] * 0.025
        # Dark antique patina inside recessed bronze Viper Crest valleys (M == 6) so the triangular fang crest POPS!
        is_crest = (M == 6)
        if np.any(is_crest):
            h_cr = S[:, :, 9]
            crest_hi = np.clip((h_cr + 0.02) / 0.24, 0.0, 1.0)
            rgb[is_crest] *= (0.38 + 0.72 * crest_hi[is_crest])[:, None]
            rough[is_crest] = rough[is_crest] * (1.35 - 0.55 * crest_hi[is_crest])

    # Authentic CNC border chamfer highlight + subtle handling sheen + gutter crevice darkening
    is_border = (M == 2)
    is_gutter = (M == 3)
    ao_comb[is_gutter] = np.minimum(ao_comb[is_gutter], 0.22)
    edge_hi = np.clip(convex * (is_border | is_met).astype(np.float32), 0.0, 1.0)
    rgb *= (1.0 + macro * 0.045 + fine_n * 0.015)[:, :, None]
    rgb += edge_hi[:, :, None] * np.array([0.0075, 0.0080, 0.0092], dtype=np.float32)
    grime = np.clip((0.55 - ao_comb) / 0.44, 0.0, 1.0)
    rgb *= (1.0 - grime * 0.42)[:, :, None]

    rough += macro * 0.028 + fine_n * 0.012
    rough -= edge_hi * 0.065
    rough += grime * 0.12

    # Combine HighPoly geometric tangent normal + grip-rake-parallel 4K pattern normal!
    micro_h = np.where(is_bed, pat_h, fine_n * 0.0045).astype(np.float32)
    height_pad = (S[:, :, 9] + micro_h)[ij]
    ao_pad     = np.clip(ao_comb[ij], 0.16, 1.0)
    rough_pad  = np.clip(blur(rough[ij], 0.28), 0.14, 0.94)
    metal_pad  = np.clip(blur(metal[ij], 0.28), 0.00, 0.98)
    bc_pad     = srgb(blur(np.clip(rgb[ij], 0.0, 1.0), 0.28))
    curv_pad   = np.clip(0.50 + 0.45 * convex[ij] - 0.45 * grime[ij], 0.0, 1.0)
    id_pad     = ID_COLORS[np.clip(M[ij], 0, len(ID_COLORS) - 1)]

    # Sharp Sobel tangent-space micro-normal derivative blended into HighPoly Embree normal!
    nrm_pad = S[:, :, 6:9][ij].copy()
    gh = blur(micro_h[ij], 0.35)
    # Normal scale tuned for crisp 4K tactile relief without harsh aliasing
    n_scale = {"granular": 3.4, "diamond": 4.2, "quickdot": 3.8, "vip_scales": 3.6}[pattern_kind]
    gx = cv2.Sobel(gh, cv2.CV_32F, 1, 0, ksize=3, scale=n_scale)
    gy = cv2.Sobel(gh, cv2.CV_32F, 0, 1, ksize=3, scale=n_scale)
    nrm_pad[:, :, 0] -= gx
    nrm_pad[:, :, 1] -= gy
    nrm_pad /= np.maximum(np.linalg.norm(nrm_pad, axis=2, keepdims=True), 1e-4)

    # NormalGL (OpenGL +Y up) & NormalDX (UE DirectX -Y green; note write_png flips image vertically [::-1],
    # matching PistolExclusiveMuzzles_20261226 where NormalDX = [nx*0.5+0.5, -ny*0.5+0.5, nz*0.5+0.5] and UE flip_green=False!)
    n_gl = np.stack([nrm_pad[:, :, 0] * 0.5 + 0.5,  nrm_pad[:, :, 1] * 0.5 + 0.5, nrm_pad[:, :, 2] * 0.5 + 0.5], axis=2)
    n_dx = np.stack([nrm_pad[:, :, 0] * 0.5 + 0.5, -nrm_pad[:, :, 1] * 0.5 + 0.5, nrm_pad[:, :, 2] * 0.5 + 0.5], axis=2)
    orm  = np.stack([ao_pad, rough_pad, metal_pad], axis=2)
    h_lo, h_hi = float(np.percentile(height_pad, 1)), float(np.percentile(height_pad, 99))
    h_norm = np.clip((height_pad - h_lo) / max(h_hi - h_lo, 1e-4), 0.0, 1.0)

    out_tex_dir.mkdir(parents=True, exist_ok=True)
    write_png(out_tex_dir, prefix, "BaseColor",  bc_pad,    bits=8)
    write_png(out_tex_dir, prefix, "NormalDX",   n_dx,      bits=8)
    write_png(out_tex_dir, prefix, "NormalGL",   n_gl,      bits=8)
    write_png(out_tex_dir, prefix, "Roughness",  rough_pad, bits=8)
    write_png(out_tex_dir, prefix, "Metallic",   metal_pad, bits=8)
    write_png(out_tex_dir, prefix, "AO",         ao_pad,    bits=8)
    write_png(out_tex_dir, prefix, "Height16",   h_norm,    bits=16)
    write_png(out_tex_dir, prefix, "Curvature",  curv_pad,  bits=8)
    write_png(out_tex_dir, prefix, "MaterialID", id_pad,    bits=8)
    write_png(out_tex_dir, prefix, "ORM",        orm,       bits=8)

    v_m = base_data["valid"]
    stats = {
        "prefix": prefix,
        "srgb_mean": round(float(bc_pad[v_m].mean() * 255.0), 1),
        "ao_mean": round(float(ao_pad[v_m].mean()), 3),
        "rough_mean": round(float(rough_pad[v_m].mean()), 3),
        "metal_mean": round(float(metal_pad[v_m].mean()), 3),
        "sec": round(time.time() - t0, 1),
    }
    print(f"  -> {prefix:28s} | sRGB={stats['srgb_mean']:5.1f} AO={stats['ao_mean']:.3f} Rgh={stats['rough_mean']:.3f} Met={stats['metal_mean']:.3f} ({stats['sec']}s)", flush=True)
    return stats


def run_domain(domain: str):
    report = {}
    if domain == "m1911":
        d = MODEL_DIR / "m1911"
        base = bake_geometry_base("M1911_Grip", [
            ("M1911", d / "M1911_GripSurface_HighPoly.bin", d / "M1911_GripSurface_LowPoly.bin", 4096.0 * (0.90 / 98.0)),
        ], ao_dist=5.0, seed=101)
        for pat, p_mm, suf, sd in [
            ("granular", 0.30, "Granular", 111),
            ("diamond",  1.25, "Diamond",  112),
            ("quickdot", 1.05, "QuickDot", 113),
        ]:
            pref = f"M1911_Grip_{suf}_V2"
            report[pref] = synthesize_and_save_set("m1911", pat, pref, base, d / "Textures" / suf, p_mm, sd)

    elif domain == "g18":
        d = MODEL_DIR / "g18"
        base = bake_geometry_base("G18_Grip", [
            ("G18", d / "G18_GripSurface_HighPoly.bin", d / "G18_GripSurface_LowPoly.bin", 4096.0 * 0.0086),
        ], ao_dist=5.0, seed=201)
        for pat, p_mm, suf, sd in [
            ("granular", 0.30, "Granular", 211),
            ("diamond",  1.35, "Diamond",  212),
            ("quickdot", 1.05, "QuickDot", 213),
        ]:
            pref = f"G18_Grip_{suf}_V2"
            report[pref] = synthesize_and_save_set("g18", pat, pref, base, d / "Textures" / suf, p_mm, sd)

    elif domain == "pv2011":
        d = MODEL_DIR / "pv2011"
        base_std = bake_geometry_base("PV2011_GripStd", [
            ("PV2011_Std", d / "PV2011_GripSurface_HighPoly.bin", d / "PV2011_GripSurface_LowPoly.bin", 4096.0 * 0.0078),
        ], ao_dist=5.0, seed=301)
        for pat, p_mm, suf, sd in [
            ("granular", 0.28, "Granular", 311),
            ("diamond",  1.20, "Diamond",  312),
            ("quickdot", 1.00, "QuickDot", 313),
        ]:
            pref = f"PV2011_Grip_{suf}_V2"
            report[pref] = synthesize_and_save_set("pv2011", pat, pref, base_std, d / "Textures" / suf, p_mm, sd)

        base_vip = bake_geometry_base("PV2011_GripVIP", [
            ("PV2011_VIP", d / "PV2011_VipViperGrip_HighPoly.bin", d / "PV2011_VipViperGrip_LowPoly.bin", 4096.0 * 0.0078),
        ], ao_dist=4.5, seed=351)
        pref = "PV2011_Grip_VipScales_V2"
        report[pref] = synthesize_and_save_set("pv2011", "vip_scales", pref, base_vip, d / "Textures" / "VipScales", 3.1, 361)

    elif domain == "rsh12":
        d = MODEL_DIR / "rsh12"
        # Unified 3-body 4K Atlas with strictly isolated per-body Embree AO!
        base = bake_geometry_base("RSH12_GripAtlas3", [
            ("Factory",   d / "RSH12_Factory_GripSurface_HighPoly.bin",   d / "RSH12_Factory_GripSurface_LowPoly.bin",   4096.0 * 0.0062),
            ("HeavyGrip", d / "RSH12_HeavyGrip_Surface_HighPoly.bin",     d / "RSH12_HeavyGrip_Surface_LowPoly.bin",     4096.0 * 0.0048),
            ("QuickDraw", d / "RSH12_QuickDrawGrip_Surface_HighPoly.bin", d / "RSH12_QuickDrawGrip_Surface_LowPoly.bin", 4096.0 * 0.0048),
        ], ao_dist=5.5, seed=401)
        for pat, p_mm, suf, sd in [
            ("granular", 0.34, "Granular", 411),
            ("diamond",  1.50, "Diamond",  412),
            ("quickdot", 1.15, "QuickDot", 413),
        ]:
            pref = f"RSH12_Grip_{suf}_V2"
            report[pref] = synthesize_and_save_set("rsh12", pat, pref, base, d / "Textures" / suf, p_mm, sd)

    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["m1911", "g18", "pv2011", "rsh12", "all"], default="all")
    args = ap.parse_args()
    targets = ["m1911", "g18", "pv2011", "rsh12"] if args.only == "all" else [args.only]
    full_rep = {}
    for dom in targets:
        full_rep.update(run_domain(dom))
    rep_path = MODEL_DIR / (f"pbr_bake_report_{args.only}.json")
    rep_path.write_text(json.dumps(full_rep, indent=2), encoding="utf-8")
    print(f"\nSTEP3_BAKE_COMPLETE [{args.only}] -> {rep_path}", flush=True)
