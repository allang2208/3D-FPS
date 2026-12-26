r"""PHANTOM-SL Model R1 — Shared 4K UV0 MaxRects Packing + MikkTSpace + Embree 4 10-Map PBR Baker.

100% synced with M24 ESR-24M & AKM AEGIS-74MC R7 formal baking gate:
  1. MaxRects concave-polygon UV0 packing (`4096x4096`, 7 px padding, 0 overlaps) + 2K UV layout proof PNG on F: ArtReviews.
  2. Exact Blender 5.1 MikkTSpace tangent basis (`mikk.npz`).
  3. Embree 4 High->Low per-part raycast transfer + 20-sample stratified cosine-hemisphere AO.
  4. ESR-24M / AEGIS-74MC R7 Calibrated 9-ID Military Palette (Graphite H-146 sRGB~68, Tungsten H-237 sRGB~107,
     Dielectric Matte Charcoal G10 sRGB~41, 17-4PH Satin Stainless sRGB~140, Anodized Crimson Aluminum Inlay Pin).
  5. Crisp World-Space 4K Laser-Etched Ordnance Nameplate (`PHANTOM-SL / 7075-T6 BILLET · 21.5° SKELETON / SN P24-07R2 · T15 · 25 IN-LBS`)
     projected directly onto BOTH Port (+X) & Starboard (-X) nameplate pocket beds (ZERO floating decal geometry in UE5!).
  6. Exports all 10 x 4K archive maps to F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Model_R1\Textures\.
"""
import json, math, shutil, subprocess, sys, time
from pathlib import Path
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt

sys.dont_write_bytecode = True
LMG_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
sys.path.insert(0, str(LMG_TOOLS))
sys.path.insert(0, r"F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py")

from lmg201_v3_uv_packer import unwrap_and_pack_npz
from lmg201_v3_baker import unit, vec, blur, srgb, raster_uv, make_embree_scene, mix3, raycast

cv2.setNumThreads(6)

BL        = r"E:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\PhantomRearGripV2_20261224\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Model_R1")
TEX_ROOT  = PROD_ROOT / "Textures"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\PhantomRearGripV2_20261224\Model_R1")
TEX_ROOT.mkdir(parents=True, exist_ok=True)
REV_ROOT.mkdir(parents=True, exist_ok=True)

# 9-ID ESR-24M / AEGIS-74MC R7 Calibrated Military Firearm Palette
# [linR, linG, linB, Metallic, Roughness, MicroGrainAmp]
PALETTE = np.array([
    [0.000, 0.000, 0.000, 0.00, 0.50, 0.0000],  # 00 unused
    [0.056, 0.058, 0.062, 0.64, 0.40, 0.0072],  # 01 MAT_GRAPHITE  (7075-T6 Cerakote H-146, sRGB~68)
    [0.148, 0.151, 0.155, 0.72, 0.34, 0.0062],  # 02 MAT_TUNGSTEN  (Warm Tactical Tungsten H-237, sRGB~107)
    [0.036, 0.038, 0.042, 0.84, 0.30, 0.0054],  # 03 MAT_NITRIDE   (Black Nitride Heel & Internal Bolt Column, sRGB~54)
    [0.028, 0.030, 0.032, 0.60, 0.56, 0.0076],  # 04 MAT_PHOSPHATE (Manganese Phosphate Top Deck, sRGB~48)
    [0.265, 0.273, 0.284, 0.95, 0.22, 0.0042],  # 05 MAT_HARDWARE  (17-4PH Satin Stainless T15 / M2.5 / Heel Bolt / Bezel)
    [0.006, 0.0065,0.007, 0.25, 0.84, 0.0038],  # 06 MAT_CAVITY    (Dark Socket Recess Interiors)
    [0.022, 0.023, 0.025, 0.00, 0.76, 0.0340],  # 07 MAT_G10       (Dielectric Matte Charcoal G10 Straps, sRGB~41, M=0.0!)
    [0.008, 0.0085,0.009, 0.00, 0.88, 0.0200],  # 08 MAT_G10_VAL   (Deep G10 Serration Valley, sRGB~22)
    [0.340, 0.018, 0.016, 0.78, 0.26, 0.0036],  # 09 MAT_CRIMSON   (Hard-Anodized Crimson Aluminum Inlay Pin)
], dtype=np.float32)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],  # 00
    [0.20, 0.30, 0.42],  # 01 Graphite H-146
    [0.60, 0.62, 0.58],  # 02 Tungsten H-237
    [0.14, 0.18, 0.28],  # 03 Nitride
    [0.34, 0.44, 0.52],  # 04 Phosphate
    [0.86, 0.90, 0.94],  # 05 Hardware 17-4PH
    [0.08, 0.08, 0.08],  # 06 Cavity
    [0.86, 0.52, 0.18],  # 07 G10 Charcoal
    [0.48, 0.26, 0.08],  # 08 G10 Valley
    [0.92, 0.14, 0.14],  # 09 Crimson Inlay
], dtype=np.float32)


def load_font(sz, bold=True):
    for p in ("C:/Windows/Fonts/bahnschrift.ttf",
              "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
              "C:/Windows/Fonts/consolab.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def build_nameplate_mask():
    """Pre-rasterize crisp 2K laser-etch alpha mask matching Concept R2 nameplate 1:1!"""
    im = Image.new("L", (2048, 560), 0)
    dr = ImageDraw.Draw(im)
    dr.rectangle([48, 56, 76, 488], fill=248)
    dr.text((132, 46),  "PHANTOM-SL", fill=255, font=load_font(184, True))
    dr.line([(132, 268), (1950, 268)], fill=210, width=7)
    dr.text((132, 300), "7075-T6 BILLET  ·  21.5° SKELETON", fill=238, font=load_font(82, False))
    dr.text((132, 408), "SN P24-07R2  ·  T15  ·  25 IN-LBS", fill=218, font=load_font(68, False))
    return np.asarray(im, dtype=np.float32) / 255.0


MASK_NAMEPLATE = build_nameplate_mask()


def sample_nameplate_both_flanks(pos_bl_mm, wn_x, mat_mask, y_ue0=-0.4, y_ue1=18.6, z_ue0=5.6, z_ue1=11.8):
    """Project crisp laser-etched nameplate onto BOTH Port (+X) & Starboard (-X) nameplate pocket beds (`PH_03b`)."""
    x_ue = pos_bl_mm[:, :, 0]
    y_ue = -pos_bl_mm[:, :, 1]
    z_ue = pos_bl_mm[:, :, 2]
    mh, mw = MASK_NAMEPLATE.shape
    out = np.zeros(pos_bl_mm.shape[:2], dtype=np.float32)

    for side in (+1.0, -1.0):
        sel = (
            mat_mask
            & ((wn_x * side) > 0.72)
            & ((x_ue * side) >= 13.0) & ((x_ue * side) <= 16.5)
            & (y_ue >= y_ue0) & (y_ue <= y_ue1)
            & (z_ue >= z_ue0) & (z_ue <= z_ue1)
        )
        if not np.any(sel):
            continue
        # Port (+X): looking from +X left->right is +Y -> -Y; Starboard (-X): left->right is -Y -> +Y
        u = ((y_ue1 - y_ue[sel]) / (y_ue1 - y_ue0)) if side > 0 else ((y_ue[sel] - y_ue0) / (y_ue1 - y_ue0))
        v = (z_ue1 - z_ue[sel]) / (z_ue1 - z_ue0)
        ix = np.clip((u * (mw - 1)).astype(np.int32), 0, mw - 1)
        iy = np.clip((v * (mh - 1)).astype(np.int32), 0, mh - 1)
        out[sel] = np.maximum(out[sel], MASK_NAMEPLATE[iy, ix])
    return out


def phantom_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    pos = S[:, :, 0:3]
    wn_x = S[:, :, 3]
    py_ue, pz_ue = -pos[:, :, 1], pos[:, :, 2]

    # 1) World-space 4K laser-etched PHANTOM-SL nameplate on BOTH flanks (M == 1 pocket bed)
    em = sample_nameplate_both_flanks(pos, wn_x, M == 1)
    if np.any(em > 0.02):
        e = np.clip(em * 0.84, 0.0, 1.0)
        etch_rgb = np.array([0.48, 0.50, 0.52], dtype=np.float32)
        rgb = rgb * (1.0 - e[:, :, None]) + etch_rgb * e[:, :, None]
        rough = rough * (1.0 - e * 0.42) + 0.42 * (e * 0.42)
        metal = metal * (1.0 - e * 0.45) + 0.28 * (e * 0.45)
        micro_h = micro_h - e * np.float32(0.016)

    # 2) Tactile woven fiberglass G10 micro-texture strictly on Dielectric G10 Straps (M == 7)
    is_g10 = (M == 7).astype(np.float32)
    if np.any(is_g10 > 0.5):
        g_weave = np.sin((py_ue + pz_ue) * (math.tau / 0.72)) * np.cos((py_ue - pz_ue) * (math.tau / 0.72))
        micro_h = micro_h + is_g10 * g_weave.astype(np.float32) * np.float32(0.015)

    return rgb, rough, metal, micro_h, M


def write_png(out_dir, name, arr, bits=8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype("uint16" if bits == 16 else "uint8")
    if out.ndim == 3:
        out = out[:, :, ::-1]
    loc = Path(out_dir) / f"T_PhantomSL_{name}_4K.png"
    if not cv2.imwrite(str(loc), np.ascontiguousarray(out[::-1]), [cv2.IMWRITE_PNG_COMPRESSION, 4]):
        raise OSError(loc)
    return loc


def run_mikk(work_dir):
    cmd = [BL, "--background", "--factory-startup", "--python", str(LMG_TOOLS / "lmg201_v3_mikk.py"), "--", str(work_dir)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1200:], r.stderr[-1200:])
        raise RuntimeError(f"MikkTSpace extraction failed on {work_dir}")
    for line in r.stdout.splitlines():
        if "MIKK_OK" in line:
            print(" ", line, flush=True)


def bake_phantom_4k(work_dir, out_tex_dir, N=4096, ao_dist=16.0, ao_samples=20, seed=24071):
    t0 = time.time()
    L  = dict(np.load(work_dir / "low.npz"))
    B  = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy")
    low_meta  = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))
    H  = dict(np.load(work_dir / "high.npz"))
    high_meta = json.loads((work_dir / "high.json").read_text(encoding="utf-8"))
    high_by_name = {rec["name"]: idx for idx, rec in enumerate(high_meta)}

    print(f"\n=== EMBREE 4 FULL 10-MAP 4K PBR BAKE [PHANTOM-SL] ({N}x{N}) ===", flush=True)
    ao_scene, _ao_m = make_embree_scene(H["p"], H["f"], np.arange(len(H["f"]), dtype=np.int32))

    uv_px = (UV * N - 0.5).astype("float32")
    ids, ab = raster_uv(uv_px, N)
    pixels = np.flatnonzero(ids.ravel() >= 0)
    fid = ids.ravel()[pixels]
    order = np.argsort(fid, kind="stable")
    pixels = pixels[order]
    fid = fid[order]
    groups = L["i"][fid]
    ab_flat = ab.reshape(-1, 2)[pixels]

    buf = np.zeros((N * N, 12), dtype=np.float32)

    for oi_idx, rec in enumerate(low_meta):
        lo_i, hi_i = np.searchsorted(groups, [oi_idx, oi_idx + 1])
        if lo_i == hi_i:
            continue
        name = rec["name"]
        cage = float(rec.get("cage", 0.65))
        depth = float(rec.get("depth", 2.40))
        h_ids = [high_by_name[name]] if name in high_by_name else []
        chosen = np.flatnonzero(np.isin(H["i"], h_ids)) if h_ids else np.empty(0, dtype=np.int32)
        part_sc, _pm = make_embree_scene(H["p"], H["f"], chosen) if len(chosen) else (None, None)

        for a in range(lo_i, hi_i, 240000):
            q = slice(a, min(a + 240000, hi_i))
            fi = fid[q]
            u, v = ab_flat[q].T
            pos = mix3(L["p"][L["f"]], fi, u, v)
            normal = unit(mix3(B["n"], fi, u, v))
            t = mix3(B["t"], fi, u, v)
            t = unit(t - normal * np.sum(t * normal, axis=1)[:, None])
            b = np.cross(normal, t) * B["s"][fi, 0]

            hn = normal.copy()
            col_id = L["m"][fi].copy()
            h_val = np.zeros(len(fi), dtype="f")

            if len(chosen):
                hit, j, nn, dh = raycast(part_sc, H["n"], chosen, pos, normal, cage, depth)
                if len(j):
                    align = np.sum(normal[hit] * nn, axis=1) > -0.15
                    h_idx = np.flatnonzero(hit)[align]
                    j_ok = j[align]
                    hn[h_idx] = nn[align]
                    h_val[h_idx] = dh[align]
                    col_id[h_idx] = H["m"][j_ok]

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

    # 20-sample stratified cosine-hemisphere Embree 4 AO
    rng_ao = np.random.default_rng(seed)
    full = (ids >= 0)
    base_idx = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :]
    for d_off in (1, N, N + 1):
        cand = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :] + d_off
        base_idx = np.where((~full.ravel()[base_idx]) & full.ravel()[cand], cand, base_idx)
    valid_half = np.flatnonzero(full.ravel()[base_idx.ravel()])
    ao_half = np.zeros(base_idx.size, dtype="f")
    for a in range(0, len(valid_half), 160000):
        grp = valid_half[a:a + 160000]
        vals = buf[base_idx.ravel()[grp]]
        p_ao = vals[:, :3]; n_ao = vals[:, 3:6]
        ori = vec(p_ao + n_ao * 0.04)
        ax_ref = np.zeros_like(p_ao); ax_ref[:, 2] = 1.0
        ax_ref[np.abs(n_ao[:, 2]) > 0.87] = (0.0, 1.0, 0.0)
        t_ao = unit(np.cross(n_ao, ax_ref))
        b_ao = np.cross(n_ao, t_ao)
        theta = rng_ao.uniform(0.0, math.tau, len(p_ao)).astype("f")
        hits_acc = np.zeros(len(p_ao), dtype="f")
        for j in range(ao_samples):
            r2 = (j + rng_ao.random(len(p_ao), dtype=np.float32)) / ao_samples
            phi = theta + 2.3999632 * j
            zz = np.sqrt(1.0 - r2); rr = np.sqrt(r2)
            dirs = t_ao * (rr * np.cos(phi))[:, None] + b_ao * (rr * np.sin(phi))[:, None] + n_ao * zz[:, None]
            dist = ao_scene.run(ori, vec(dirs), query="DISTANCE")
            hits_acc += (np.maximum(0.0, 1.0 - np.maximum(0.0, dist) / ao_dist) ** 1.35) * (dist > 0)
        ao_half[grp] = 1.0 - 0.80 * hits_acc / ao_samples
    ao_2d = ao_half.reshape(base_idx.shape)
    w_ao = (ao_2d > 0).astype("f")
    ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
    ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
    print(f"  {ao_samples}-sample Embree AO done ({time.time()-t0:.1f}s)", flush=True)

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    rng = np.random.default_rng(seed + 91)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    fine_peb = blur(raw, 0.52)
    mid_peb  = blur(raw, 1.45) * 3.2
    coarse_p = blur(rng.standard_normal((N, N), dtype=np.float32), 3.6) * 4.8
    lobes = np.clip(0.55 * fine_peb + 0.50 * mid_peb + 0.22 * coarse_p, -2.5, 2.5)

    macro_oil = cv2.resize(rng.standard_normal((48, 48), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil += 0.55 * cv2.resize(rng.standard_normal((128, 128), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil = np.clip(macro_oil * 0.45, -1.0, 1.0)

    is_metal = np.isin(M, [1, 2, 3, 4, 5, 9])
    is_poly  = np.isin(M, [7, 8])
    tool = (np.sin(S[:, :, 1] * 8.5 + S[:, :, 2] * 3.4 + mid_peb * 0.22) * 0.72
            + np.sin(S[:, :, 0] * 14.0 + S[:, :, 1] * 1.8) * 0.28) * is_metal

    wn_pad = S[:, :, 3:6][ij]
    valid_inner = cv2.erode(valid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    gx_n = cv2.Sobel(wn_pad, cv2.CV_32F, 1, 0, ksize=3, scale=0.25)
    gy_n = cv2.Sobel(wn_pad, cv2.CV_32F, 0, 1, ksize=3, scale=0.25)
    grad_mag = np.sqrt(np.sum(gx_n * gx_n + gy_n * gy_n, axis=2)) * valid_inner.astype(np.float32)
    tilt = np.clip((1.0 - S[:, :, 8]) * 3.0, 0.0, 1.0)
    convex = np.clip((np.maximum(tilt * 0.78, np.clip(grad_mag * 1.40, 0.0, 1.0))) * np.clip((ao_full - 0.48) / 0.36, 0.0, 1.0), 0.0, 1.0)
    cavity = np.clip((0.72 - ao_full) / 0.54, 0.0, 1.0)
    curv_map = np.clip(0.50 + 0.48 * convex - 0.46 * cavity, 0.0, 1.0)

    wear_break = np.clip(0.45 + 0.45 * (lobes * 0.40 + 0.5) + 0.28 * macro_oil, 0.0, 1.0)
    edge_wear_m = np.clip(convex * wear_break * np.isin(M, [1, 2, 3, 4, 5]), 0.0, 1.0)
    edge_wear_p = np.clip(convex * wear_break * is_poly, 0.0, 1.0)

    rgb    = PALETTE[M, :3].copy()
    metal  = PALETTE[M, 3].copy()
    rough  = PALETTE[M, 4].copy()
    height = S[:, :, 9].copy()
    normal = S[:, :, 6:9].copy()

    micro_amp = PALETTE[M, 5]
    poly_grain = (fine_peb * 0.58 + mid_peb * 0.42) * np.where(is_poly, 1.0, 0.36)
    micro_h = (poly_grain + tool * 0.22) * micro_amp

    speck = np.where(is_poly, 0.070, 0.022) * np.clip(fine_peb * 0.6 + mid_peb * 0.4, -1.8, 1.8)
    rgb *= (1.0 + speck + tool * 0.014 + macro_oil * np.where(is_poly, 0.040, 0.024))[:, :, None]
    rgb += edge_wear_m[:, :, None] * np.array([0.024, 0.025, 0.027], dtype=np.float32)
    rgb += edge_wear_p[:, :, None] * np.array([0.009, 0.0095, 0.0105], dtype=np.float32)
    grime = np.clip((0.54 - ao_full) / 0.44, 0.0, 1.0)
    rgb *= (1.0 - grime * 0.32)[:, :, None]

    rough += (lobes * np.where(is_poly, 0.042, 0.022) + tool * 0.012 + macro_oil * np.where(is_poly, 0.062, 0.040))
    rough -= edge_wear_m * 0.095
    rough -= edge_wear_p * 0.100
    rough += grime * 0.14

    metal += edge_wear_m * 0.04
    metal -= grime * is_metal * 0.07

    rgb, rough, metal, micro_h, M = phantom_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes)

    height_pad = (height + micro_h)[ij]
    ao_pad     = np.clip(ao_full[ij], 0.18, 1.0)
    rough_pad  = np.clip(blur(rough[ij], 0.32), 0.08, 0.96)
    metal_pad  = np.clip(blur(metal[ij], 0.32), 0.0, 0.98)
    curv_pad   = np.clip(blur(curv_map[ij], 0.35), 0.0, 1.0)
    bc_pad     = srgb(blur(rgb[ij], 0.32))
    id_pad     = ID_COLORS[np.clip(M[ij], 0, len(ID_COLORS) - 1)]

    nrm_pad = normal[ij].copy()
    gh = blur(micro_h[ij].astype("f"), 0.48)
    nrm_pad[:, :, 0] -= cv2.Sobel(gh, cv2.CV_32F, 1, 0, ksize=3, scale=2.05)
    nrm_pad[:, :, 1] -= cv2.Sobel(gh, cv2.CV_32F, 0, 1, ksize=3, scale=2.05)
    nrm_pad = blur(nrm_pad, 0.28)
    nrm_pad /= np.maximum(np.linalg.norm(nrm_pad, axis=2, keepdims=True), 1e-4)

    write_png(out_tex_dir, "BaseColor",  bc_pad, bits=8)
    write_png(out_tex_dir, "NormalGL",   nrm_pad * 0.5 + 0.5, bits=8)
    nrm_dx = nrm_pad.copy(); nrm_dx[:, :, 1] *= -1.0
    write_png(out_tex_dir, "NormalDX",   nrm_dx * 0.5 + 0.5, bits=8)
    write_png(out_tex_dir, "Roughness",  rough_pad, bits=8)
    write_png(out_tex_dir, "Metallic",   metal_pad, bits=8)
    write_png(out_tex_dir, "AO",         ao_pad, bits=8)
    write_png(out_tex_dir, "Height16",   0.50 + height_pad / 3.20, bits=16)
    write_png(out_tex_dir, "Curvature",  curv_pad, bits=8)
    write_png(out_tex_dir, "MaterialID", id_pad, bits=8)
    write_png(out_tex_dir, "ORM",        np.stack([ao_pad, rough_pad, metal_pad], axis=2), bits=8)

    dt = time.time() - t0
    print(f"  10_MAPS_SAVED [PHANTOM-SL] in {dt:.1f}s | sRGB_mean={bc_pad[valid].mean()*255:.1f} "
          f"AO={ao_pad[valid].mean():.3f} Rgh={rough_pad[valid].mean():.3f} Met={metal_pad[valid].mean():.3f}", flush=True)
    return {
        "res": N, "seconds": round(dt, 1),
        "srgb_mean": round(float(bc_pad[valid].mean() * 255), 1),
        "ao_mean":   round(float(ao_pad[valid].mean()), 3),
        "rgh_mean":  round(float(rough_pad[valid].mean()), 3),
        "met_mean":  round(float(metal_pad[valid].mean()), 3),
    }


def main():
    t_all = time.time()
    shutil.copy2(WORK_ROOT / "low_meta.json",  WORK_ROOT / "low.json")
    shutil.copy2(WORK_ROOT / "high_meta.json", WORK_ROOT / "high.json")

    uv_proof = REV_ROOT / "UV_01_PhantomSL_4K.png"
    uv_info = unwrap_and_pack_npz(WORK_ROOT, "PhantomSL_Hero", gap=7, proof_png=uv_proof, use_nest=True)

    # Relabel UV proof cleanly
    im = Image.open(uv_proof).convert("RGB")
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, im.width, 46], fill=(16, 18, 22))
    fill = uv_info.get("util_pct", uv_info.get("util", 0.0))
    rate = uv_info.get("rate_px_mm", uv_info.get("rate", uv_info.get("texel_px_mm", 0.0)))
    title = f"PHANTOM-SL Model R1 UV0  |  4096x4096  |  Fill: {fill:.2f}%  |  Texel: {rate:.2f} px/mm" if rate else f"PHANTOM-SL Model R1 UV0  |  4096x4096  |  Fill: {fill:.2f}%"
    dr.text((18, 10), title, fill=(232, 224, 206), font=load_font(24))
    im.save(uv_proof)

    run_mikk(WORK_ROOT)
    stats = bake_phantom_4k(WORK_ROOT, TEX_ROOT, N=4096, ao_dist=16.0, ao_samples=20, seed=24071)
    stats["uv"] = uv_info
    stats["total_seconds"] = round(time.time() - t_all, 1)
    (PROD_ROOT / "pbr_bake_manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("\nPHANTOM_SL_10MAP_4K_PBR_BAKE_DONE " + json.dumps({"total_s": stats["total_seconds"], "srgb_mean": stats["srgb_mean"]}), flush=True)


if __name__ == "__main__":
    main()
