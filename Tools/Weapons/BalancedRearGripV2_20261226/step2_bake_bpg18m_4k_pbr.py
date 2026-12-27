r"""BPG-18M (`balanced_reargrip` -> SM_UGR2_Balanced) Model R1 — 4K UV0 MaxRects + MikkTSpace + Embree 4 10-Map PBR Baker
+ Production UE-cm `.bin` Export!

Aligned 1:1 with ESR-24M / AEGIS-74MC / PHANTOM-SL formal 4K Embree PBR standard:
  1. MaxRects UV0 packing (`4096x4096`, 7 px padding, 0 overlaps) + 2K UV layout proof PNG on F: ArtReviews.
  2. Exact Blender 5.1 MikkTSpace tangent basis (`mikk.npz`).
  3. Embree 4 High->Low per-part raycast transfer + 20-sample stratified cosine-hemisphere AO.
  4. Calibrated 11-ID Tactical Polymer / TPE Elastomer / 6061-T6 Warm Tungsten / 17-4PH Stainless / Anodized Bronze Palette.
  5. Crisp World-Space 4K Laser-Etched `BPG-18M` Nameplate (with warm-bronze ordnance index bar) baked directly into BOTH
     Port (+X) and Starboard (-X) dark-anodized badge beds (`MAT_BADGE_BED`) -> ZERO floating decal polygons in UE 5.8!
  6. Exports all 10 x 4K archive maps to F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BalancedRearGripV2_20261226\Model_R1\Textures\
     AND writes exact UE-cm `.bin` (`SM_UGR2_Balanced.bin`) ready for GeometryScript UE 5.8 4-LOD import!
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
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\BalancedRearGripV2_20261226\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BalancedRearGripV2_20261226\Model_R1")
TEX_ROOT  = PROD_ROOT / "Textures"
MESH_ROOT = PROD_ROOT / "Meshes"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\BalancedRearGripV2_20261226\Model_R1")
for d in (TEX_ROOT, MESH_ROOT, REV_ROOT):
    d.mkdir(parents=True, exist_ok=True)

# 11-ID Calibrated Military Palette (UE 5.8 ACES Filmic gunsmith lighting calibrated!)
# [linR, linG, linB, Metallic, Roughness, MicroGrainAmp]
PALETTE = np.array([
    [0.000,  0.000,  0.000,  0.00, 0.50, 0.0000],  # 00 unused
    [0.024,  0.0255, 0.028,  0.00, 0.55, 0.0185],  # 01 MAT_POLYMER_MAIN   (PA66-GF30 tactical charcoal, sRGB~43, M=0.0!)
    [0.036,  0.0385, 0.042,  0.00, 0.47, 0.0145],  # 02 MAT_POLYMER_FRAME  (Dark slate structural bezel & heel collar, sRGB~53)
    [0.0095, 0.0102, 0.0112, 0.00, 0.84, 0.0310],  # 03 MAT_TPE_ELASTOMER  (Deep matte vulcanized rubber ribs, sRGB~26, M=0.0!)
    [0.0065, 0.0070, 0.0078, 0.00, 0.90, 0.0240],  # 04 MAT_TPE_VALLEY     (Deep recessed rubber backing/valleys, sRGB~20)
    [0.118,  0.122,  0.128,  0.78, 0.34, 0.0062],  # 05 MAT_TUNGSTEN_PLATE (6061-T6 warm-tungsten CNC spec frame, sRGB~96)
    [0.020,  0.0215, 0.024,  0.56, 0.42, 0.0052],  # 06 MAT_BADGE_BED      (Recessed dark anodized bed behind laser text, sRGB~39)
    [0.032,  0.034,  0.038,  0.86, 0.30, 0.0055],  # 07 MAT_NITRIDE_STEEL  (Black nitride trapdoor/hinge/pin ring, sRGB~50)
    [0.265,  0.273,  0.284,  0.95, 0.22, 0.0040],  # 08 MAT_STAINLESS      (17-4PH satin stainless Torx bolts & bolt boss, sRGB~140)
    [0.360,  0.185,  0.048,  0.84, 0.24, 0.0036],  # 09 MAT_BRONZE_PIN     (Hard-anodized tactical bronze index pin)
    [0.005,  0.0055, 0.006,  0.22, 0.86, 0.0035],  # 10 MAT_CAVITY         (Deep Torx stars & underside hex socket recess)
    [0.026,  0.028,  0.032,  0.60, 0.48, 0.0065],  # 11 MAT_TENON          (Hidden UGR-2 top-only light-blocker tenon)
], dtype=np.float32)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],  # 00
    [0.24, 0.30, 0.38],  # 01 PA66 Main
    [0.42, 0.48, 0.56],  # 02 Frame/Heel
    [0.86, 0.52, 0.18],  # 03 TPE Elastomer
    [0.52, 0.28, 0.08],  # 04 TPE Valley
    [0.74, 0.72, 0.66],  # 05 Tungsten Plate
    [0.18, 0.24, 0.36],  # 06 Badge Bed
    [0.14, 0.18, 0.26],  # 07 Nitride Steel
    [0.90, 0.92, 0.96],  # 08 17-4PH Stainless
    [0.94, 0.56, 0.14],  # 09 Bronze Pin
    [0.08, 0.08, 0.08],  # 10 Cavity
    [0.34, 0.50, 0.46],  # 11 UGR-2 Tenon
], dtype=np.float32)


def load_font(sz, bold=True):
    for p in ("C:/Windows/Fonts/bahnschrift.ttf",
              "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
              "C:/Windows/Fonts/consolab.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def build_nameplate_masks():
    """Pre-rasterize crisp 2K laser-etch masks (silver typography + warm bronze vertical ordnance bar)."""
    im_txt = Image.new("L", (2048, 560), 0)
    im_bar = Image.new("L", (2048, 560), 0)
    dr_t = ImageDraw.Draw(im_txt)
    dr_b = ImageDraw.Draw(im_bar)
    dr_b.rectangle([48, 56, 82, 492], fill=255)
    dr_t.text((136, 42),  "BPG-18M", fill=255, font=load_font(192, True))
    dr_t.line([(136, 268), (1950, 268)], fill=215, width=8)
    dr_t.text((136, 300), "PA66-GF30 POLYMER  ·  18.0° BALANCED", fill=242, font=load_font(80, False))
    dr_t.text((136, 408), "UGR-2 STD  ·  SN B26-18R1  ·  T15  ·  20 IN-LBS", fill=222, font=load_font(64, False))
    return (np.asarray(im_txt, dtype=np.float32) / 255.0,
            np.asarray(im_bar, dtype=np.float32) / 255.0)


MASK_TXT, MASK_BAR = build_nameplate_masks()


def sample_bpg_nameplate_both_flanks(pos_bl_mm, wn_x, mat_mask, y_ue0=-22.2, y_ue1=-9.2, z_ue0=-14.8, z_ue1=-6.6):
    """Project crisp 4K world-space laser text & bronze ordnance bar onto BOTH Port (+X) & Starboard (-X) badge beds!"""
    x_ue = pos_bl_mm[:, :, 0]
    y_ue = -pos_bl_mm[:, :, 1]
    z_ue = pos_bl_mm[:, :, 2]
    mh, mw = MASK_TXT.shape
    out_txt = np.zeros(pos_bl_mm.shape[:2], dtype=np.float32)
    out_bar = np.zeros(pos_bl_mm.shape[:2], dtype=np.float32)

    for side in (+1.0, -1.0):
        sel = (
            mat_mask
            & ((wn_x * side) > 0.65)
            & ((x_ue * side) >= 8.5) & ((x_ue * side) <= 13.5)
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
        out_txt[sel] = np.maximum(out_txt[sel], MASK_TXT[iy, ix])
        out_bar[sel] = np.maximum(out_bar[sel], MASK_BAR[iy, ix])
    return out_txt, out_bar


def bpg_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    pos = S[:, :, 0:3]
    wn_x = S[:, :, 3]
    py_ue, pz_ue = -pos[:, :, 1], pos[:, :, 2]

    # 1) World-space 4K laser-etched BPG-18M nameplate on BOTH flanks (M == 6 badge bed)
    et, eb = sample_bpg_nameplate_both_flanks(pos, wn_x, M == 6)
    if np.any(et > 0.02):
        e = np.clip(et * 0.88, 0.0, 1.0)
        etch_rgb = np.array([0.52, 0.54, 0.57], dtype=np.float32)
        rgb = rgb * (1.0 - e[:, :, None]) + etch_rgb * e[:, :, None]
        rough = rough * (1.0 - e * 0.38) + 0.40 * (e * 0.38)
        metal = metal * (1.0 - e * 0.40) + 0.30 * (e * 0.40)
        micro_h = micro_h - e * np.float32(0.016)
    if np.any(eb > 0.02):
        b = np.clip(eb * 0.92, 0.0, 1.0)
        bar_rgb = np.array([0.46, 0.24, 0.068], dtype=np.float32)
        rgb = rgb * (1.0 - b[:, :, None]) + bar_rgb * b[:, :, None]
        rough = rough * (1.0 - b * 0.50) + 0.28 * (b * 0.50)
        metal = metal * (1.0 - b * 0.55) + 0.80 * (b * 0.55)
        micro_h = micro_h - b * np.float32(0.012)

    # 2) Subtle fine stippled rubber tactile micro-texture on TPE elastomer surfaces (M == 3, 4)
    is_tpe = np.isin(M, [3, 4]).astype(np.float32)
    if np.any(is_tpe > 0.5):
        stip = np.sin((py_ue + pz_ue) * (math.tau / 0.62)) * np.cos((py_ue - pz_ue) * (math.tau / 0.62))
        micro_h = micro_h + is_tpe * stip.astype(np.float32) * np.float32(0.016)

    return rgb, rough, metal, micro_h, M


def write_png(out_dir, name, arr, bits=8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype("uint16" if bits == 16 else "uint8")
    if out.ndim == 3:
        out = out[:, :, ::-1]
    loc = Path(out_dir) / f"T_BPG18M_{name}_4K.png"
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


def bake_bpg18m_4k(work_dir, out_tex_dir, N=4096, ao_dist=16.0, ao_samples=20, seed=26181):
    t0 = time.time()
    L  = dict(np.load(work_dir / "low.npz"))
    B  = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy")
    low_meta  = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))
    H  = dict(np.load(work_dir / "high.npz"))
    high_meta = json.loads((work_dir / "high.json").read_text(encoding="utf-8"))
    high_by_name = {rec["name"]: idx for idx, rec in enumerate(high_meta)}

    print(f"\n=== EMBREE 4 FULL 10-MAP 4K PBR BAKE [BPG-18M] ({N}x{N}) ===", flush=True)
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
        ao_half[grp] = 1.0 - 0.78 * hits_acc / ao_samples
    ao_2d = ao_half.reshape(base_idx.shape)
    w_ao = (ao_2d > 0).astype("f")
    ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
    ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
    print(f"  {ao_samples}-sample Embree AO done ({time.time()-t0:.1f}s)", flush=True)

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    rng = np.random.default_rng(seed + 73)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    fine_peb = blur(raw, 0.52)
    mid_peb  = blur(raw, 1.45) * 3.0
    coarse_p = blur(rng.standard_normal((N, N), dtype=np.float32), 3.6) * 4.5
    lobes = np.clip(0.55 * fine_peb + 0.50 * mid_peb + 0.22 * coarse_p, -2.5, 2.5)

    macro_oil = cv2.resize(rng.standard_normal((48, 48), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil += 0.55 * cv2.resize(rng.standard_normal((128, 128), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil = np.clip(macro_oil * 0.42, -1.0, 1.0)

    is_metal = np.isin(M, [5, 6, 7, 8, 9, 11])
    is_poly  = np.isin(M, [1, 2, 3, 4])
    tool = (np.sin(S[:, :, 1] * 8.5 + S[:, :, 2] * 3.4 + mid_peb * 0.22) * 0.72
            + np.sin(S[:, :, 0] * 14.0 + S[:, :, 1] * 1.8) * 0.28) * is_metal

    wn_pad = S[:, :, 3:6][ij]
    valid_inner = cv2.erode(valid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    gx_n = cv2.Sobel(wn_pad, cv2.CV_32F, 1, 0, ksize=3, scale=0.25)
    gy_n = cv2.Sobel(wn_pad, cv2.CV_32F, 0, 1, ksize=3, scale=0.25)
    grad_mag = np.sqrt(np.sum(gx_n * gx_n + gy_n * gy_n, axis=2)) * valid_inner.astype(np.float32)
    tilt = np.clip((1.0 - S[:, :, 8]) * 3.0, 0.0, 1.0)
    convex = np.clip((np.maximum(tilt * 0.76, np.clip(grad_mag * 1.38, 0.0, 1.0))) * np.clip((ao_full - 0.48) / 0.36, 0.0, 1.0), 0.0, 1.0)
    cavity = np.clip((0.72 - ao_full) / 0.54, 0.0, 1.0)
    curv_map = np.clip(0.50 + 0.48 * convex - 0.46 * cavity, 0.0, 1.0)

    wear_break = np.clip(0.45 + 0.45 * (lobes * 0.40 + 0.5) + 0.25 * macro_oil, 0.0, 1.0)
    edge_wear_m = np.clip(convex * wear_break * np.isin(M, [5, 7, 8]), 0.0, 1.0)
    edge_wear_p = np.clip(convex * wear_break * is_poly, 0.0, 1.0)

    rgb    = PALETTE[M, :3].copy()
    metal  = PALETTE[M, 3].copy()
    rough  = PALETTE[M, 4].copy()
    height = S[:, :, 9].copy()
    normal = S[:, :, 6:9].copy()

    micro_amp = PALETTE[M, 5]
    poly_grain = (fine_peb * 0.58 + mid_peb * 0.42) * np.where(is_poly, 1.0, 0.34)
    micro_h = (poly_grain + tool * 0.22) * micro_amp

    speck = np.where(is_poly, 0.060, 0.022) * np.clip(fine_peb * 0.6 + mid_peb * 0.4, -1.8, 1.8)
    rgb *= (1.0 + speck + tool * 0.014 + macro_oil * np.where(is_poly, 0.036, 0.024))[:, :, None]
    rgb += edge_wear_m[:, :, None] * np.array([0.024, 0.025, 0.027], dtype=np.float32)
    rgb += edge_wear_p[:, :, None] * np.array([0.008, 0.0085, 0.0095], dtype=np.float32)
    grime = np.clip((0.54 - ao_full) / 0.44, 0.0, 1.0)
    rgb *= (1.0 - grime * 0.30)[:, :, None]

    rough += (lobes * np.where(is_poly, 0.038, 0.022) + tool * 0.012 + macro_oil * np.where(is_poly, 0.055, 0.038))
    rough -= edge_wear_m * 0.090
    rough -= edge_wear_p * 0.085
    rough += grime * 0.12

    metal += edge_wear_m * 0.04
    metal -= grime * is_metal * 0.06

    rgb, rough, metal, micro_h, M = bpg_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes)

    height_pad = (height + micro_h)[ij]
    ao_pad     = np.clip(ao_full[ij], 0.22, 1.0)
    rough_pad  = np.clip(blur(rough[ij], 0.32), 0.10, 0.96)
    metal_pad  = np.clip(blur(metal[ij], 0.32), 0.00, 0.98)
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
    print(f"  10_MAPS_SAVED [BPG-18M] in {dt:.1f}s | sRGB_mean={bc_pad[valid].mean()*255:.1f} "
          f"AO={ao_pad[valid].mean():.3f} Rgh={rough_pad[valid].mean():.3f} Met={metal_pad[valid].mean():.3f}", flush=True)
    return {
        "res": N, "seconds": round(dt, 1),
        "srgb_mean": round(float(bc_pad[valid].mean() * 255), 1),
        "ao_mean":   round(float(ao_pad[valid].mean()), 3),
        "rgh_mean":  round(float(rough_pad[valid].mean()), 3),
        "met_mean":  round(float(metal_pad[valid].mean()), 3),
    }


def export_bpg18m_ue_bin(work_dir: Path, out_bin_paths: list):
    """Export exact UE-cm GeometryScript `.bin` directly from low.npz (Blender mm) + mikk.npz + uv.npy!
    Coordinate transform (matching export_ue_bin 1:1):
      - pos_bl_mm -> co_ue_cm = pos_bl_mm * [0.1, -0.1, 0.1]
      - n_bl      -> n_ue     = n_bl      * [1.0, -1.0, 1.0]
      - uv_bl     -> uv_ue    = (u, 1.0 - v)
      - single material slot 0 (`MI_BPG18M_V2` -> 1 draw call across all 11 weapons!)
    """
    L  = dict(np.load(work_dir / "low.npz"))
    B  = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy").astype(np.float32)  # (T, 3, 2)

    co_ue = (L["p"].astype(np.float64) * np.array([0.1, -0.1, 0.1])).astype(np.float32)
    tris  = L["f"].astype(np.int32)
    n_ue  = (B["n"].astype(np.float64) * np.array([1.0, -1.0, 1.0]))
    n_ue  = (n_ue / np.maximum(np.linalg.norm(n_ue, axis=2, keepdims=True), 1e-8)).astype(np.float32)

    # Deduplicate any identical triangles (safety)
    _, inv, counts = np.unique(np.sort(tris, axis=1), axis=0, return_inverse=True, return_counts=True)
    keep = (counts[inv] == 1)
    tris = tris[keep]
    n_ue = n_ue[keep]
    uv0  = UV[keep].copy()
    uv0[:, :, 1] = 1.0 - uv0[:, :, 1]
    mat_ids = np.zeros(len(tris), dtype=np.int32)

    head = {
        "name": "SM_UGR2_Balanced",
        "file": "SM_UGR2_Balanced.bin",
        "slots": ["MI_BPG18M_V2"],
        "vertices": int(len(co_ue)),
        "triangles": int(len(tris)),
        "uv_sets": 2,
        "bbox_min_cm": [round(float(x), 3) for x in co_ue.min(axis=0)],
        "bbox_max_cm": [round(float(x), 3) for x in co_ue.max(axis=0)],
    }
    for bp in out_bin_paths:
        bp.parent.mkdir(parents=True, exist_ok=True)
        with bp.open("wb") as fp:
            fp.write((json.dumps(head) + "\n").encode("utf-8"))
            co_ue.tofile(fp)
            tris.tofile(fp)
            n_ue.tofile(fp)
            uv0.tofile(fp)
            uv0.tofile(fp)
            mat_ids.tofile(fp)
        print(f"  EXPORTED_BIN {bp} verts={head['vertices']} tris={head['triangles']} bbox={head['bbox_min_cm']}..{head['bbox_max_cm']}", flush=True)
    return head


def main():
    t_all = time.time()
    shutil.copy2(WORK_ROOT / "low_meta.json",  WORK_ROOT / "low.json")
    shutil.copy2(WORK_ROOT / "high_meta.json", WORK_ROOT / "high.json")

    uv_proof = REV_ROOT / "UV_01_BPG18M_4K.png"
    uv_info = unwrap_and_pack_npz(WORK_ROOT, "BPG18M_Hero", gap=7, proof_png=uv_proof, use_nest=True)

    im = Image.open(uv_proof).convert("RGB")
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, im.width, 46], fill=(16, 18, 22))
    fill = uv_info.get("util_pct", uv_info.get("util", 0.0))
    rate = uv_info.get("rate_px_mm", uv_info.get("rate", uv_info.get("texel_px_mm", 0.0)))
    title = f"BPG-18M Model R1 UV0  |  4096x4096  |  Fill: {fill:.2f}%  |  Texel: {rate:.2f} px/mm" if rate else f"BPG-18M Model R1 UV0  |  4096x4096  |  Fill: {fill:.2f}%"
    dr.text((18, 10), title, fill=(232, 224, 206), font=load_font(24))
    im.save(uv_proof)

    run_mikk(WORK_ROOT)
    stats = bake_bpg18m_4k(WORK_ROOT, TEX_ROOT, N=4096, ao_dist=16.0, ao_samples=20, seed=26181)
    bin_meta = export_bpg18m_ue_bin(WORK_ROOT, [WORK_ROOT / "SM_UGR2_Balanced.bin", MESH_ROOT / "SM_UGR2_Balanced.bin"])

    stats["uv"] = uv_info
    stats["bin"] = bin_meta
    stats["total_seconds"] = round(time.time() - t_all, 1)
    (PROD_ROOT / "pbr_bake_manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    (WORK_ROOT / "pbr_bake_manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("\nBPG18M_10MAP_4K_PBR_BAKE_DONE " + json.dumps({"total_s": stats["total_seconds"], "srgb_mean": stats["srgb_mean"], "tris": bin_meta["triangles"]}), flush=True)


if __name__ == "__main__":
    main()
