r"""SSS-26M (`sniper_skeleton_stock` Model R1) — 4K UV0 MaxRects + MikkTSpace + Embree 4 10-Map Weathered PBR Baker!

100% faithful to user-approved Concept R3 weathering & tactical material hierarchy:
  1. MaxRects UV0 packing (`4096x4096`, 7 px padding, 0 overlaps) + 2K UV layout proof PNG on F: ArtReviews.
  2. Exact Blender 5.1 MikkTSpace tangent basis (`mikk.npz`).
  3. Embree 4 per-part High->Low raycast transfer (0 cross-part bleed!) + 24-sample stratified cosine-hemisphere AO.
  4. 8-ID UE 5.8 ACES Filmic Calibrated Tactical Palette (Deep Charcoal 7075-T6 Type-III, Phosphate Recess, Warm Dark
     Titanium, Honed Stainless, DLC Diamond Knurl, Aged Phosphor-Bronze, Matte EPDM Rubber, Micro-Pebble Neoprene).
  5. Full Concept R3 Field-Weathering Stack baked directly into 4K BC / ORM / NormalDX:
       - Curvature-driven sporadic bare-aluminum edge silvering (`M -> 0.96, R -> 0.18`) with organic paint-chip mask!
       - Clustered 0.15 mm crossed hairline metal scratches (world-space anisotropic lines -> BC + Metallic + Rough + NormalDX gouge!)
       - Localized QD sling-swivel radial bezel chatter wear around `(±15.8, -16.5, -16.5) mm`!
       - Deep 20 mm crevice carbon / gun-oil grime + broad handling-oil roughness breakup + CNC bead-blast grain!
       - Tactile Voronoi micro-pebble stippling + cheek-oil sheen on neoprene cheekpad & buttpad ribs!
       - Crisp 4K World-Space Transparent Laser-Etched Markings (ZERO floating decals in UE 5.8!):
           * Both flanks recessed cartouche (`SSS-26M  SN-0482  7075-T6 / ELEV / LOP PRECISION CHASSIS MM` + 19 ticks + wear cuts)
           * Both flanks flat titanium backing plate (`+15 / 0 / -15` vertical cant scale with warm amber `0` index!)
"""
import json, math, random, shutil, subprocess, sys, time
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
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\SniperSkeletonStockV2_20261226\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperSkeletonStockV2_20261226\Model_R1")
TEX_ROOT  = PROD_ROOT / "Textures"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\SniperSkeletonStockV2_20261226\Model_R1")
for d in (TEX_ROOT, REV_ROOT):
    d.mkdir(parents=True, exist_ok=True)

# 8-ID Military Calibrated Tactical Palette (UE 5.8 ACES Filmic gunsmith & gameplay lighting calibrated!)
# [linR, linG, linB, Metallic, Roughness, MicroGrainAmp]
PALETTE = np.array([
    [0.000,  0.000,  0.000,  0.00, 0.50, 0.0000],  # 00 unused
    [0.025,  0.028,  0.034,  0.62, 0.40, 0.0110],  # 01 MAT_FRAME_7075   (Deep charcoal Type-III anodized 7075-T6, sRGB~45)
    [0.015,  0.017,  0.021,  0.50, 0.48, 0.0125],  # 02 MAT_RECESS_WEB   (Darker phosphate truss rib, collars, washers, sRGB~34)
    [0.072,  0.078,  0.088,  0.76, 0.33, 0.0095],  # 03 MAT_TITANIUM     (Bead-blasted warm dark titanium sub-hardware, sRGB~76)
    [0.310,  0.328,  0.354,  0.96, 0.20, 0.0045],  # 04 MAT_STAINLESS    (Honed nitride stainless posts, rods, screws, QD, sRGB~152)
    [0.024,  0.027,  0.033,  0.72, 0.30, 0.0075],  # 05 MAT_DLC_KNURL    (Oil-blackened DLC 9-tier diamond knurl wheels, sRGB~44)
    [0.300,  0.185,  0.072,  0.90, 0.25, 0.0055],  # 06 MAT_BRONZE       (Aged tactical phosphor-bronze click collars & pins)
    [0.015,  0.016,  0.019,  0.00, 0.74, 0.0240],  # 07 MAT_EPDM_RUBBER  (Molded matte vulcanized EPDM cheek shell & buttpad, M=0!)
    [0.011,  0.012,  0.015,  0.00, 0.78, 0.0360],  # 08 MAT_STIPPLE_PAD  (Fine micro-pebble neoprene cheek crown & buttpad ribs, M=0!)
], dtype=np.float32)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],
    [0.24, 0.30, 0.42],  # 01 Frame 7075
    [0.14, 0.18, 0.24],  # 02 Recess Web
    [0.62, 0.66, 0.72],  # 03 Titanium
    [0.92, 0.94, 0.98],  # 04 Stainless
    [0.34, 0.24, 0.48],  # 05 DLC Knurl
    [0.92, 0.62, 0.22],  # 06 Bronze
    [0.28, 0.56, 0.32],  # 07 EPDM Rubber
    [0.18, 0.42, 0.24],  # 08 Stipple Neoprene
], dtype=np.float32)


def load_font(sz, bold=True):
    for p in (
        r"C:\Windows\Fonts\consolab.ttf" if bold else r"C:\Windows\Fonts\consola.ttf",
        r"C:\Windows\Fonts\arialbd.ttf"  if bold else r"C:\Windows\Fonts\arial.ttf",
    ):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def build_laser_etch_masks():
    """Pre-rasterize crisp 2K laser-etch alpha masks matching Concept R3 1:1 (ZERO sticker border!)."""
    rng = random.Random(261226)
    # 1) Recessed Side Cartouche (`SSS-26M  SN-0482  7075-T6 / ELEV / LOP PRECISION CHASSIS MM` + 19 ticks + wear cuts)
    im_c = Image.new("L", (2048, 512), 0)
    dr_c = ImageDraw.Draw(im_c)
    dr_c.rounded_rectangle([28, 28, 2020, 484], radius=68, outline=210, width=8)
    dr_c.text((96, 48),   "SSS-26M", fill=250, font=load_font(144, True))
    dr_c.text((876, 84),  "SN-0482  7075-T6", fill=225, font=load_font(68, False))
    dr_c.text((96, 228),  "ELEV / LOP PRECISION CHASSIS  MM", fill=215, font=load_font(68, False))
    for i in range(19):
        tx = 104 + i * 100; th = 60 if i % 5 == 0 else 32
        dr_c.line([(tx, 460), (tx, 460 - th)], fill=235, width=8)
    # Authentic wear scratches cutting across the laser lettering itself!
    for _ in range(18):
        x0 = rng.randint(48, 1920); y0 = rng.randint(36, 472)
        dr_c.line([(x0, y0), (x0 + rng.randint(70, 260), y0 + rng.randint(-28, 28))], fill=0, width=6)

    # 2) Vertical Cant Scale on Flat Titanium Backing Carriage (`+15 / 0 / -15`, white ticks + warm amber `0` index!)
    im_cw = Image.new("L", (512, 1536), 0)
    im_ca = Image.new("L", (512, 1536), 0)
    dr_w = ImageDraw.Draw(im_cw); dr_a = ImageDraw.Draw(im_ca)
    f3 = load_font(76, True)
    for i in range(13):
        yy = 128 + i * 108; w = 184 if i in (0, 6, 12) else 100
        if i == 6:
            dr_a.line([(32, yy), (32 + w, yy)], fill=255, width=10)
        else:
            dr_w.line([(32, yy), (32 + w, yy)], fill=240, width=10)
    dr_w.text((236, 88),   "+15", fill=245, font=f3)
    dr_a.text((256, 736),  " 0 ", fill=255, font=f3)
    dr_w.text((236, 1384), "-15", fill=245, font=f3)

    return (
        np.asarray(im_c,  dtype=np.float32) / 255.0,
        np.asarray(im_cw, dtype=np.float32) / 255.0,
        np.asarray(im_ca, dtype=np.float32) / 255.0,
    )


MASK_CART, MASK_CANT_W, MASK_CANT_A = build_laser_etch_masks()


def sample_world_laser_markings(pos_mm, wn_x, M):
    """Project crisp 4K world-space laser markings directly into BOTH ±X flanks (ZERO floating decal geometry!):
      - Recessed Cartouche floor (`X ~ ±13.5 mm`, `Y in [-200, -156]`, `Z in [-31.2, -21.8]`, M == 1)
      - Flat Titanium Backing Plate flank (`X ~ ±19.2 mm`, `Y in [-246.8, -243.0]`, `Z in [-64.0, -34.0]`, M == 3)
    """
    px, py, pz = pos_mm[:, :, 0], pos_mm[:, :, 1], pos_mm[:, :, 2]
    out_w = np.zeros(pos_mm.shape[:2], dtype=np.float32)
    out_a = np.zeros(pos_mm.shape[:2], dtype=np.float32)

    ch, cw = MASK_CART.shape
    kh, kw = MASK_CANT_W.shape

    for side in (-1.0, +1.0):
        # 1) Cartouche (`Y=-156 -> -200` left-to-right when viewed from -X, reversed on +X!)
        sel_c = (
            (M == 1)
            & ((wn_x * side) > 0.72)
            & ((px * side) >= 12.2) & ((px * side) <= 15.0)
            & (py >= -200.0) & (py <= -156.0)
            & (pz >= -31.2)  & (pz <= -21.8)
        )
        if np.any(sel_c):
            u = ((-156.0 - py[sel_c]) / 44.0) if side < 0 else ((py[sel_c] - (-200.0)) / 44.0)
            v = (-21.8 - pz[sel_c]) / 9.4
            ix = np.clip((u * (cw - 1)).astype(np.int32), 0, cw - 1)
            iy = np.clip((v * (ch - 1)).astype(np.int32), 0, ch - 1)
            out_w[sel_c] = np.maximum(out_w[sel_c], MASK_CART[iy, ix])

        # 2) Vertical Cant Scale on flat titanium carriage (`Y=-243.0 -> -246.8`, `Z=-64.0..-34.0`)
        sel_k = (
            (M == 3)
            & ((wn_x * side) > 0.75)
            & ((px * side) >= 18.4) & ((px * side) <= 20.0)
            & (py >= -246.8) & (py <= -243.0)
            & (pz >= -64.0)  & (pz <= -34.0)
        )
        if np.any(sel_k):
            u = ((-243.0 - py[sel_k]) / 3.8) if side < 0 else ((py[sel_k] - (-246.8)) / 3.8)
            v = (-34.0 - pz[sel_k]) / 30.0
            ix = np.clip((u * (kw - 1)).astype(np.int32), 0, kw - 1)
            iy = np.clip((v * (kh - 1)).astype(np.int32), 0, kh - 1)
            out_w[sel_k] = np.maximum(out_w[sel_k], MASK_CANT_W[iy, ix])
            out_a[sel_k] = np.maximum(out_a[sel_k], MASK_CANT_A[iy, ix])

    return out_w, out_a


def make_world_hairline_scratches(pos_mm, valid_mask, seed=26033):
    """Generate crisp world-space clustered 0.15 mm hairline metal scratches (ZERO UV-seam breaks, ZERO chalky webs!).
    Uses 140 randomized finite 3D line segments projected onto the stock flanks & top/bottom rails so scratches look
    like authentic sling/case/bipod field marks instead of repetitive procedural grids!"""
    rng = np.random.default_rng(seed)
    px, py, pz = pos_mm[:, :, 0], pos_mm[:, :, 1], pos_mm[:, :, 2]
    sc = np.zeros(pos_mm.shape[:2], dtype=np.float32)

    # Evaluate only valid pixels for blazing speed (<1.5s at 4K!)
    vp = np.flatnonzero(valid_mask.ravel())
    x = px.ravel()[vp]; y = py.ravel()[vp]; z = pz.ravel()[vp]
    acc = np.zeros(len(vp), dtype=np.float32)

    # 110 organic field scratches concentrated on flanks, cheek rails, bag-rider & QD bay
    for _ in range(110):
        # Random center along stock body (Y in [-246, +12], Z in [-96, -2])
        yc = rng.uniform(-244.0, +10.0)
        zc = rng.uniform(-92.0, -2.0)
        # Skip empty space below front beam
        if yc > -120.0 and zc < -34.0:
            zc = rng.uniform(-32.0, -2.0)
        xc = rng.choice([-15.8, +15.8]) + rng.uniform(-1.5, 1.5)
        length = rng.uniform(5.0, 26.0)
        ang = rng.uniform(-0.65, 0.65) + (0.0 if rng.random() < 0.65 else rng.choice([-1.15, +1.15]))
        dy = math.cos(ang); dz = math.sin(ang)
        width = rng.uniform(0.14, 0.28)
        inten = rng.uniform(0.45, 0.92)

        # Quick bounding reject (3D slab around segment)
        rx = np.abs(x - xc)
        m_box = (rx < 4.5) & (np.abs(y - yc) < length * 0.65 + 2.0) & (np.abs(z - zc) < length * 0.65 + 2.0)
        if not np.any(m_box):
            continue
        ly = y[m_box] - yc; lz = z[m_box] - zc
        t_proj = ly * dy + lz * dz
        d_perp = np.abs(-ly * dz + lz * dy)
        half_l = 0.5 * length
        # Tapered ends + sharp razor profile
        end_fade = np.clip(1.0 - np.maximum(0.0, np.abs(t_proj) - half_l * 0.72) / max(0.5, half_l * 0.28), 0.0, 1.0)
        line_val = np.clip(1.0 - d_perp / width, 0.0, 1.0) ** 1.4
        # Slight organic skip along scratch
        skip = np.clip(0.75 + 0.45 * np.sin(t_proj * 0.9 + yc), 0.0, 1.0)
        acc[m_box] = np.maximum(acc[m_box], (line_val * end_fade * skip * inten).astype(np.float32))

    # Add 24 fine radial QD sling-swivel chatter ticks right around BOTH QD bezels `(±15.8, -16.5, -16.5)`!
    for side in (-1.0, +1.0):
        for _ in range(12):
            ang = rng.uniform(0.0, math.tau)
            r0 = rng.uniform(5.7, 7.2); r1 = r0 + rng.uniform(1.0, 2.8)
            y0 = -16.5 + r0 * math.cos(ang); z0 = -16.5 + r0 * math.sin(ang)
            y1 = -16.5 + r1 * math.cos(ang + rng.uniform(-0.3, 0.3)); z1 = -16.5 + r1 * math.sin(ang + rng.uniform(-0.3, 0.3))
            ym = 0.5*(y0+y1); zm = 0.5*(z0+z1)
            seg_l = math.hypot(y1-y0, z1-z0)
            dy = (y1-y0)/max(1e-4, seg_l); dz = (z1-z0)/max(1e-4, seg_l)
            m_box = (np.abs(x - side*15.8) < 2.2) & (np.abs(y - ym) < 3.5) & (np.abs(z - zm) < 3.5)
            if not np.any(m_box):
                continue
            ly = y[m_box] - ym; lz = z[m_box] - zm
            tp = ly*dy + lz*dz; dp = np.abs(-ly*dz + lz*dy)
            ef = np.clip(1.0 - np.maximum(0.0, np.abs(tp) - seg_l*0.35) / max(0.2, seg_l*0.20), 0.0, 1.0)
            lv = np.clip(1.0 - dp / 0.22, 0.0, 1.0) ** 1.3
            acc[m_box] = np.maximum(acc[m_box], (lv * ef * 0.78).astype(np.float32))

    sc.ravel()[vp] = acc
    return sc


def write_png(out_dir, name, arr, bits=8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype("uint16" if bits == 16 else "uint8")
    if out.ndim == 3:
        out = out[:, :, ::-1]
    loc = Path(out_dir) / f"T_SSS26M_{name}_4K.png"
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


def bake_sss26m_4k(work_dir, out_tex_dir, N=4096, ao_dist=20.0, ao_samples=24, seed=26026):
    t0 = time.time()
    L  = dict(np.load(work_dir / "low.npz"))
    B  = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy")
    low_meta  = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))
    H  = dict(np.load(work_dir / "high.npz"))
    high_meta = json.loads((work_dir / "high.json").read_text(encoding="utf-8"))
    high_by_name = {rec["name"]: idx for idx, rec in enumerate(high_meta)}

    print(f"\n=== EMBREE 4 FULL 10-MAP 4K PBR BAKE [SSS-26M] ({N}x{N}) ===", flush=True)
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
        cage = float(rec.get("cage", 0.75))
        depth = float(rec.get("depth", 2.60))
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

    # 24-sample stratified cosine-hemisphere Embree 4 AO (global HighPoly scene!)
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
        ori = vec(p_ao + n_ao * 0.05)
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
            hits_acc += (np.maximum(0.0, 1.0 - np.maximum(0.0, dist) / ao_dist) ** 1.30) * (dist > 0)
        ao_half[grp] = 1.0 - 0.82 * hits_acc / ao_samples
    ao_2d = ao_half.reshape(base_idx.shape)
    w_ao = (ao_2d > 0).astype("f")
    ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
    ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
    print(f"  {ao_samples}-sample Embree AO done ({time.time()-t0:.1f}s)", flush=True)

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    # Multi-scale bead-blast micro-grain + organic chip breakup + broad handling-oil variation
    rng = np.random.default_rng(seed + 91)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    fine_peb = blur(raw, 0.55)
    mid_peb  = blur(raw, 1.55) * 3.1
    coarse_p = blur(rng.standard_normal((N, N), dtype=np.float32), 4.2) * 4.8
    lobes = np.clip(0.55 * fine_peb + 0.50 * mid_peb + 0.25 * coarse_p, -2.5, 2.5)

    macro_oil = cv2.resize(rng.standard_normal((44, 44), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil += 0.55 * cv2.resize(rng.standard_normal((112, 112), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil = np.clip(macro_oil * 0.45, -1.0, 1.0)

    chip_pat = cv2.resize(rng.standard_normal((160, 160), dtype=np.float32), (N, N), interpolation=cv2.INTER_LINEAR)
    chip_pat += 0.60 * blur(raw, 2.2) * 3.0
    chip_mask = np.clip((chip_pat - 0.12) / 0.85, 0.0, 1.0)

    is_anod   = np.isin(M, [1, 2])
    is_ti     = (M == 3)
    is_steel  = (M == 4)
    is_knurl  = (M == 5)
    is_bronze = (M == 6)
    is_metal  = np.isin(M, [1, 2, 3, 4, 5, 6])
    is_rub    = np.isin(M, [7, 8])

    # World-space directional CNC milling sheen
    tool = (np.sin(S[:, :, 1] * 6.5 + S[:, :, 2] * 2.2 + mid_peb * 0.22) * 0.72
            + np.sin(S[:, :, 0] * 12.0 + S[:, :, 1] * 1.6) * 0.28) * is_metal

    # Curvature detection (high-detail Sobel on world normal + baked tangent tilt -> catches EVERY chamfer & diamond knurl crest!)
    wn_pad = S[:, :, 3:6][ij]
    valid_inner = cv2.erode(valid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    gx_n = cv2.Sobel(wn_pad, cv2.CV_32F, 1, 0, ksize=3, scale=0.25)
    gy_n = cv2.Sobel(wn_pad, cv2.CV_32F, 0, 1, ksize=3, scale=0.25)
    grad_mag = np.sqrt(np.sum(gx_n * gx_n + gy_n * gy_n, axis=2)) * valid_inner.astype(np.float32)
    tilt = np.clip((1.0 - S[:, :, 8]) * 3.4, 0.0, 1.0)
    convex = np.clip((np.maximum(tilt * 0.82, np.clip(grad_mag * 1.55, 0.0, 1.0))) * np.clip((ao_full - 0.42) / 0.38, 0.0, 1.0), 0.0, 1.0)
    cavity = np.clip((0.72 - ao_full) / 0.54, 0.0, 1.0)
    curv_map = np.clip(0.50 + 0.48 * convex - 0.46 * cavity, 0.0, 1.0)

    # 1) Curvature-driven sporadic bare-metal edge silvering (Concept R3 signature look!)
    wear_anod = np.clip(convex * (0.20 + 0.85 * chip_mask) * is_anod, 0.0, 1.0)
    wear_ti   = np.clip(convex * (0.25 + 0.75 * chip_mask) * is_ti,   0.0, 1.0)
    # Diamond knurl tooth crests catch strong bright silver wear directly from baked height & convexity!
    knurl_crest = np.clip((S[:, :, 9] + 0.12) / 0.52, 0.0, 1.0) * is_knurl
    wear_knurl = np.clip(np.maximum(convex * 0.85, knurl_crest * 0.78) * is_knurl, 0.0, 1.0)
    wear_brz   = np.clip(convex * 0.72 * is_bronze, 0.0, 1.0)
    wear_rub   = np.clip(convex * (0.30 + 0.70 * chip_mask) * is_rub, 0.0, 1.0)

    # 2) World-space clustered 0.15 mm hairline metal scratches + radial QD bezel chatter!
    sc_raw = make_world_hairline_scratches(S[:, :, 0:3], valid & np.isin(M, [1, 2, 3]), seed=seed + 33)
    sc_mask = sc_raw * np.isin(M, [1, 2, 3]).astype(np.float32)

    bare_alu = np.clip(np.maximum(wear_anod * 0.82, sc_mask * 0.85), 0.0, 1.0)
    bare_ti  = np.clip(np.maximum(wear_ti * 0.72,   sc_mask * is_ti * 0.75), 0.0, 1.0)

    # 3) Assemble BaseColor / Metallic / Roughness / Micro-Height
    rgb    = PALETTE[M, :3].copy()
    metal  = PALETTE[M, 3].copy()
    rough  = PALETTE[M, 4].copy()
    height = S[:, :, 9].copy()
    normal = S[:, :, 6:9].copy()

    # Tactile bead-blast grain (metal) + fine micro-pebble stippling (neoprene cheekpad & buttpad ribs!)
    micro_amp = PALETTE[M, 5]
    stip_freq = np.sin((S[:, :, 1] + S[:, :, 2]) * (math.tau / 0.72)) * np.cos((S[:, :, 1] - S[:, :, 2]) * (math.tau / 0.72))
    stip_2    = np.sin((S[:, :, 0] * 1.4 + S[:, :, 1]) * (math.tau / 0.65)) * np.cos((S[:, :, 0] * 1.4 - S[:, :, 2]) * (math.tau / 0.65))
    pebble = (0.55 * fine_peb + 0.45 * mid_peb + 0.65 * (stip_freq + 0.5 * stip_2)) * np.where(M == 8, 1.0, np.where(M == 7, 0.55, 0.28))
    micro_h = (pebble + tool * 0.24) * micro_amp - sc_mask * np.float32(0.022)

    # Subtle mottled anodize & handling oil variation
    speck = np.where(is_rub, 0.065, 0.032) * np.clip(fine_peb * 0.6 + mid_peb * 0.4, -1.8, 1.8)
    rgb *= (1.0 + speck + tool * 0.018 + macro_oil * np.where(is_rub, 0.045, 0.085))[:, :, None]

    # Blend gleaming bare aluminum / titanium / knurl crests / bright bronze / chalky rubber edge scuffs!
    bare_alu_rgb = np.array([0.46, 0.49, 0.53], dtype=np.float32)
    bare_ti_rgb  = np.array([0.48, 0.50, 0.54], dtype=np.float32)
    bare_brz_rgb = np.array([0.62, 0.46, 0.22], dtype=np.float32)
    scuff_rub    = np.array([0.056, 0.058, 0.062], dtype=np.float32)

    rgb = rgb * (1.0 - bare_alu[:, :, None]) + bare_alu_rgb * bare_alu[:, :, None]
    rgb = rgb * (1.0 - bare_ti[:, :, None])  + bare_ti_rgb  * bare_ti[:, :, None]
    rgb = rgb * (1.0 - wear_knurl[:, :, None] * 0.72) + bare_alu_rgb * (wear_knurl[:, :, None] * 0.72)
    rgb = rgb * (1.0 - wear_brz[:, :, None] * 0.65)   + bare_brz_rgb * (wear_brz[:, :, None] * 0.65)
    rgb = rgb * (1.0 - wear_rub[:, :, None] * 0.62)   + scuff_rub    * (wear_rub[:, :, None] * 0.62)

    # Deep crevice gun-oil / carbon grime (driven by 24-sample AO!)
    grime = np.clip((0.58 - ao_full) / 0.46, 0.0, 1.0) * (0.55 + 0.45 * np.clip(macro_oil * 0.5 + 0.5, 0.0, 1.0))
    grime_rgb = np.array([0.005, 0.0045, 0.004], dtype=np.float32)
    rgb = rgb * (1.0 - grime[:, :, None] * 0.65) + grime_rgb * (grime[:, :, None] * 0.65)

    # Metallic & Roughness physical contrast (Hand-oil glossy smudges vs matte bead-blast vs gleaming bare aluminum!)
    metal = metal * (1.0 - bare_alu) + 0.96 * bare_alu
    metal = metal * (1.0 - bare_ti)  + 0.96 * bare_ti
    metal = np.clip(metal + wear_knurl * 0.24 - grime * is_metal * 0.28, 0.0, 0.98)
    metal[is_rub] = 0.0

    rough += (lobes * np.where(is_rub, 0.045, 0.032) + tool * 0.015 + macro_oil * np.where(is_rub, 0.14, 0.12))
    rough = rough * (1.0 - bare_alu) + 0.18 * bare_alu
    rough = rough * (1.0 - bare_ti)  + 0.20 * bare_ti
    rough -= wear_knurl * 0.14
    rough -= wear_brz * 0.08
    rough += grime * 0.22

    # 4) World-Space Transparent Laser-Etched Markings (`SSS-26M` Cartouche + `+15/0/-15` Cant Scale — ZERO decals!)
    lw, la = sample_world_laser_markings(S[:, :, 0:3], S[:, :, 3], M)
    if np.any(lw > 0.02):
        e = np.clip(lw * 0.90, 0.0, 1.0)
        etch_w = np.array([0.56, 0.58, 0.62], dtype=np.float32)
        rgb   = rgb * (1.0 - e[:, :, None]) + etch_w * e[:, :, None]
        rough = rough * (1.0 - e * 0.45) + 0.38 * (e * 0.45)
        metal = metal * (1.0 - e * 0.50) + 0.25 * (e * 0.50)
        micro_h = micro_h - e * np.float32(0.014)
    if np.any(la > 0.02):
        ea = np.clip(la * 0.94, 0.0, 1.0)
        etch_a = np.array([0.74, 0.46, 0.14], dtype=np.float32)
        rgb   = rgb * (1.0 - ea[:, :, None]) + etch_a * ea[:, :, None]
        rough = rough * (1.0 - ea * 0.45) + 0.34 * (ea * 0.45)
        metal = metal * (1.0 - ea * 0.40) + 0.35 * (ea * 0.40)
        micro_h = micro_h - ea * np.float32(0.014)

    # Pad dilated gutters via EDT & export all 10 archive maps
    height_pad = (height + micro_h)[ij]
    ao_pad     = np.clip(ao_full[ij], 0.18, 1.0)
    rough_pad  = np.clip(blur(rough[ij], 0.30), 0.12, 0.94)
    metal_pad  = np.clip(blur(metal[ij], 0.30), 0.00, 0.98)
    curv_pad   = np.clip(blur(curv_map[ij], 0.35), 0.0, 1.0)
    bc_pad     = srgb(blur(rgb[ij], 0.28))
    id_pad     = ID_COLORS[np.clip(M[ij], 0, len(ID_COLORS) - 1)]

    nrm_pad = normal[ij].copy()
    gh = blur(micro_h[ij].astype("f"), 0.45)
    nrm_pad[:, :, 0] -= cv2.Sobel(gh, cv2.CV_32F, 1, 0, ksize=3, scale=2.20)
    nrm_pad[:, :, 1] -= cv2.Sobel(gh, cv2.CV_32F, 0, 1, ksize=3, scale=2.20)
    nrm_pad = blur(nrm_pad, 0.26)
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
    print(f"  10_MAPS_SAVED [SSS-26M] in {dt:.1f}s | sRGB_mean={bc_pad[valid].mean()*255:.1f} "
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

    uv_proof = REV_ROOT / "UV_01_SSS26M_4K.png"
    uv_info = unwrap_and_pack_npz(WORK_ROOT, "SSS26M_Hero", gap=7, proof_png=uv_proof, use_nest=True)

    im = Image.open(uv_proof).convert("RGB")
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, im.width, 46], fill=(16, 18, 22))
    fill = uv_info.get("util_pct", uv_info.get("util", 0.0))
    rate = uv_info.get("rate_px_mm", uv_info.get("rate", uv_info.get("texel_px_mm", 0.0)))
    title = f"SSS-26M Model R1 UV0  |  4096x4096  |  Fill: {fill:.2f}%  |  Texel: {rate:.2f} px/mm" if rate else f"SSS-26M Model R1 UV0  |  4096x4096  |  Fill: {fill:.2f}%"
    dr.text((18, 10), title, fill=(232, 224, 206), font=load_font(24))
    im.save(uv_proof)

    run_mikk(WORK_ROOT)
    stats = bake_sss26m_4k(WORK_ROOT, TEX_ROOT, N=4096, ao_dist=20.0, ao_samples=24, seed=26026)
    stats["uv"] = uv_info
    stats["total_seconds"] = round(time.time() - t_all, 1)
    (PROD_ROOT / "pbr_bake_manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    (WORK_ROOT / "pbr_bake_manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("\nSSS26M_10MAP_4K_PBR_BAKE_DONE " + json.dumps({"total_s": stats["total_seconds"], "srgb_mean": stats["srgb_mean"]}), flush=True)


if __name__ == "__main__":
    main()
