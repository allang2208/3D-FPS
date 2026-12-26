r"""M24 先进枪机系统 (ESR-24M Model R1) — 高利用率 4K UV 规整排布 + MikkTSpace + Embree 4 十通道 PBR 烘焙管线。

对 Receiver & Forend 双套 4K 材质集执行全链路标准生产流程：
  1. MaxRects 凹多边形高利用率正交 UV 排布（零倾斜碎岛、零重叠、7 px 4K 安全槽距），输出 2K UV 排布诊断图至 F 盘 ArtReviews。
  2. Blender 原生精确 MikkTSpace 切线基提取（mikk.npz）。
  3. Embree 4 高模→低模精确射线烘焙 + 跨组邻居遮挡 20 采样分层余弦半球 AO（确保机匣与护木交界处 AO 100% 连续无断层！）。
  4. 世界空间 4K 军规激光蚀刻铭文（ESR-24M 机匣铭文、T25 · 45 IN-LBS 耳轴扭矩标、顶轨 T2..T48 刻度）+ 哑光 G10 微粒质感。
  5. 完整落盘 2 × 10 = 20 张 4K PBR 归档贴图至 F 盘 ArtProduction/.../Model_R1/Textures/{Receiver,Forend}/：
       BaseColor, NormalDX (-Y UE5), NormalGL (+Y Blender), Roughness, Metallic, AO, Height16, Curvature, MaterialID, ORM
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

from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
from lmg201_v3_uv_packer import unwrap_and_pack_npz
from lmg201_v3_baker import unit, vec, blur, srgb, raster_uv, make_embree_scene, mix3, raycast

cv2.setNumThreads(6)

BL = r"E:\Program Files\Blender Foundation\Blender 5.1\blender.exe"
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\M24AdvancedAction_20261224\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M24AdvancedAction_20261224\Model_R1")
TEX_ROOT  = PROD_ROOT / "Textures"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M24AdvancedAction_20261224\Model_R1")
REV_ROOT.mkdir(parents=True, exist_ok=True)

# ==============================================================================
# 1. PHYSICALLY CALIBRATED ESR-24M MILITARY FIREARM PBR PALETTE (11 Material IDs)
#    Synced 1:1 with build_esr24m_hilo.py! Warm-neutral military Cerakote — ZERO cartoon blue/white outlines!
#    [linR, linG, linB, Metallic, Roughness, MicroGrainAmp]
# ==============================================================================
PALETTE = np.array([
    [0.000, 0.000, 0.000, 0.00, 0.50, 0.0000],  # 00 unused
    [0.020, 0.021, 0.0225,0.74, 0.45, 0.0068],  # 01 MAT_CHASSIS_GRAPHITE (H-146 Mil-Spec Graphite Cerakote)
    [0.046, 0.045, 0.043, 0.78, 0.41, 0.0064],  # 02 MAT_SHROUD_TUNGSTEN  (H-237 Warm Sniper Tungsten Cerakote)
    [0.013, 0.0135,0.015, 0.91, 0.32, 0.0056],  # 03 MAT_NITRIDE_STEEL    (Black Nitride Action/Rails/Arca)
    [0.026, 0.027, 0.029, 0.92, 0.37, 0.0062],  # 04 MAT_PHOSPHATE_STEEL  (Manganese Phosphate Tool Steel)
    [0.042, 0.044, 0.048, 0.95, 0.25, 0.0044],  # 05 MAT_HARDWARE_OXIDE   (Crisp Satin Black-Oxide Turned Torx SHCS!)
    [0.210, 0.214, 0.218, 0.96, 0.24, 0.0042],  # 06 MAT_HARDWARE_SS      (Satin 17-4PH Stainless Pins/QD)
    [0.0062,0.0065,0.0069,0.00, 0.72, 0.0360],  # 07 MAT_G10_POLYMER      (True Stealth Matte Black G10 / PA66!)
    [0.0022,0.0023,0.0025,0.00, 0.88, 0.0260],  # 08 MAT_G10_VALLEY       (Deep G10 Groove Valleys)
    [0.012, 0.0125,0.0135,0.00, 0.72, 0.0300],  # 09 MAT_STOCK_MATCH      (Matte Polymer-Matched Rear Tenon!)
    [0.004, 0.0042,0.0046,0.30, 0.82, 0.0040],  # 10 MAT_CAVITY_DARK      (Inner Thermal Liner / Star Sockets)
    [0.280, 0.022, 0.018, 0.06, 0.34, 0.0022],  # 11 MAT_WITNESS_RED      (Crimson Mechanical Witness Dot)
], dtype=np.float32)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],  # 00
    [0.22, 0.32, 0.44],  # 01 Chassis Graphite
    [0.54, 0.56, 0.52],  # 02 Shroud Tungsten
    [0.14, 0.18, 0.28],  # 03 Nitride Steel
    [0.36, 0.46, 0.56],  # 04 Phosphate Steel
    [0.26, 0.20, 0.36],  # 05 Oxide Hardware
    [0.82, 0.86, 0.90],  # 06 Satin Stainless
    [0.85, 0.52, 0.18],  # 07 G10 Polymer
    [0.48, 0.26, 0.08],  # 08 G10 Valley
    [0.34, 0.58, 0.38],  # 09 Stock Match
    [0.10, 0.10, 0.10],  # 10 Cavity Dark
    [0.95, 0.14, 0.14],  # 11 Witness Red
], dtype=np.float32)


def load_font(sz):
    for p in ("C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/consolab.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def build_laser_masks():
    """Pre-rasterize crisp 2K laser-etch alpha masks in PIL for world-space 3D projection into 4K PBR maps."""
    # 1) Receiver Ordnance Nomenclature (mapped to Y=[127.5..183.5], Z=[74.0..91.5] mm)
    im_r = Image.new("L", (1400, 440), 0)
    dr = ImageDraw.Draw(im_r)
    dr.rectangle([48, 72, 68, 214], fill=245)
    dr.text((98, 56),  "ESR-24M", fill=250, font=load_font(108))
    dr.text((100, 178), "M24A3 MODULAR CHASSIS  ·  7.62×51 NATO", fill=215, font=load_font(44))
    dr.line([(98, 246), (1260, 246)], fill=155, width=3)
    dr.text((100, 268), "SN 0419-24M   ·   7075-T6 BILLET   ·   ACTION TORQUE 65 IN-LBS", fill=200, font=load_font(35))
    arr_r = np.asarray(im_r, dtype=np.float32) / 255.0

    # 2) Trunnion Torque Spec (mapped to Y=[275.5..303.5], Z=[98.8..104.2] mm)
    im_t = Image.new("L", (720, 220), 0)
    dr2 = ImageDraw.Draw(im_t)
    dr2.text((38, 36),  "T25 · 45 IN-LBS", fill=240, font=load_font(62))
    dr2.text((40, 118), "LOCK-COLLAR SPEC", fill=190, font=load_font(36))
    arr_t = np.asarray(im_t, dtype=np.float32) / 255.0

    # 3) MIL-STD-1913 Top Rail T-Numbers (even slots T2..T48 rendered crisp onto a strip!)
    im_tn = {}
    f_tn = load_font(34)
    for num in range(2, 50, 2):
        im_n = Image.new("L", (96, 48), 0)
        ImageDraw.Draw(im_n).text((12, 6), f"T{num}", fill=225, font=f_tn)
        im_tn[num] = np.asarray(im_n, dtype=np.float32) / 255.0
    return arr_r, arr_t, im_tn


MASK_RECV, MASK_TRUN, MASKS_TNUM = build_laser_masks()


def sample_mask_world_yz(mask_2d, pos, wn_x, y0, y1, z0, z1, x_min, x_max, mat_mask):
    """Project a 2D PIL mask cleanly onto BOTH +X (starboard) and -X (port) flat machined surfaces."""
    px, py, pz = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]
    ax = np.abs(px)
    sel = mat_mask & (np.abs(wn_x) > 0.78) & (ax >= x_min) & (ax <= x_max) & (py >= y0) & (py <= y1) & (pz >= z0) & (pz <= z1)
    if not np.any(sel):
        return np.zeros(pos.shape[:2], dtype=np.float32)
    mh, mw = mask_2d.shape
    # Viewer looking at +X sees -Y on left (+Y on right) -> u = (py - y0)/(y1 - y0)
    # Viewer looking at -X sees +Y on left (-Y on right) -> u = (y1 - py)/(y1 - y0)
    u = np.where(px >= 0.0, (py - y0) / (y1 - y0), (y1 - py) / (y1 - y0))
    v = (z1 - pz) / (z1 - z0)  # top of image = z1, bottom = z0
    ix = np.clip((u[sel] * (mw - 1)).astype(np.int32), 0, mw - 1)
    iy = np.clip((v[sel] * (mh - 1)).astype(np.int32), 0, mh - 1)
    out = np.zeros(pos.shape[:2], dtype=np.float32)
    out[sel] = mask_2d[iy, ix]
    return out


def stamp_rail_tnumbers(pos, wn_z, mat_mask, y_start, y_end):
    """Project crisp authentic MIL-STD-1913 T-slot numbers (T2..T48) onto the top rail lug flanks/spine."""
    px, py, pz = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]
    out = np.zeros(pos.shape[:2], dtype=np.float32)
    # Top rail teeth sit at Z = 144.83 mm (central valley Z = 143.38 mm; lugs around yy = 108 + 10*k)
    sel_all = mat_mask & (wn_z > 0.85) & (pz > 143.0) & (np.abs(px) <= 2.3) & (py >= y_start) & (py <= y_end)
    if not np.any(sel_all):
        return out
    for slot_idx in range(2, 50, 2):
        # Align each T-number neatly centered on its corresponding 10 mm recoil lug valley!
        yc = 108.0 + slot_idx * 10.0
        if yc < y_start + 2.0 or yc > y_end - 2.0:
            continue
        m = sel_all & (np.abs(py - yc) <= 2.2) & (np.abs(px) <= 1.85)
        if not np.any(m):
            continue
        mk = MASKS_TNUM[slot_idx]
        mh, mw = mk.shape
        # Oriented upright reading from shooter rear (-Y) looking forward (+Y): left = -X, right = +X, top = +Y
        u = (px[m] + 1.85) / 3.70
        v = (yc + 2.2 - py[m]) / 4.40
        ix = np.clip((u * (mw - 1)).astype(np.int32), 0, mw - 1)
        iy = np.clip((v * (mh - 1)).astype(np.int32), 0, mh - 1)
        out[m] = mk[iy, ix]
    return out


def apply_laser_etch(rgb, rough, metal, micro_h, etch_f, strength=0.72):
    if not np.any(etch_f > 0.02):
        return rgb, rough, metal, micro_h
    e = np.clip(etch_f * strength, 0.0, 1.0)
    etch_rgb = np.array([0.38, 0.385, 0.39], dtype=np.float32)  # authentic subtle silver-oxide laser mark!
    rgb = rgb * (1.0 - e[:, :, None]) + etch_rgb * e[:, :, None]
    rough = rough * (1.0 - e * 0.45) + 0.44 * (e * 0.45)
    metal = metal * (1.0 - e * 0.50) + 0.25 * (e * 0.50)
    micro_h = micro_h - e * np.float32(0.016)
    return rgb, rough, metal, micro_h


def receiver_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    pos = S[:, :, 0:3]
    wn_x, wn_z = S[:, :, 3], S[:, :, 5]
    # Crisp 4K world-space laser nomenclature inside BOTH flanks of Recv_BilletCradle rear pocket!
    em_r = sample_mask_world_yz(MASK_RECV, pos, wn_x, 127.0, 184.0, 74.0, 91.8, 22.8, 24.4, M == 1)
    rgb, rough, metal, micro_h = apply_laser_etch(rgb, rough, metal, micro_h, em_r, strength=0.72)
    # Rear top rail T-numbers (T2..T14)
    em_tn = stamp_rail_tnumbers(pos, wn_z, M == 3, 110.0, 266.0)
    rgb, rough, metal, micro_h = apply_laser_etch(rgb, rough, metal, micro_h, em_tn, strength=0.55)
    return rgb, rough, metal, micro_h, M


def forend_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    pos = S[:, :, 0:3]
    px, py, pz = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]
    wn_x, wn_z = S[:, :, 3], S[:, :, 5]
    # Crisp 4K trunnion torque spec ("T25 · 45 IN-LBS") on BOTH flanks of Trun_BarrelNutClampBlock!
    em_t = sample_mask_world_yz(MASK_TRUN, pos, wn_x, 275.0, 304.0, 98.5, 104.5, 27.6, 29.0, M == 2)
    rgb, rough, metal, micro_h = apply_laser_etch(rgb, rough, metal, micro_h, em_t, strength=0.68)
    # Forward top rail T-numbers (T16..T48)
    em_tn = stamp_rail_tnumbers(pos, wn_z, M == 3, 270.0, 610.0)
    rgb, rough, metal, micro_h = apply_laser_etch(rgb, rough, metal, micro_h, em_tn, strength=0.55)
    # Subtle micro-diamond G10 tactical texture strictly on raised G10 grip skin islands (M == 7)!
    is_g10 = (M == 7).astype(np.float32)
    if np.any(is_g10 > 0.5):
        g_tex = (np.sin((py + pz) * (math.tau / 0.85)) * np.cos((py - pz) * (math.tau / 0.85)))
        micro_h = micro_h + is_g10 * g_tex.astype(np.float32) * np.float32(0.016)
    return rgb, rough, metal, micro_h, M


def write_png(out_dir, prefix, name, arr, bits=8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype("uint16" if bits == 16 else "uint8")
    if out.ndim == 3:
        out = out[:, :, ::-1]
    loc = Path(out_dir) / f"T_ESR24M_{prefix}_{name}_4K.png"
    if not cv2.imwrite(str(loc), np.ascontiguousarray(out[::-1]), [cv2.IMWRITE_PNG_COMPRESSION, 4]):
        raise OSError(loc)
    return loc


def bake_esr24m_set(work_dir, out_tex_dir, prefix, N=4096, ao_dist=18.0, ao_samples=20, seed=24001,
                    custom_post_fn=None, neighbor_high_npz=None):
    t0 = time.time()
    work_dir = Path(work_dir)
    out_tex_dir = Path(out_tex_dir)
    out_tex_dir.mkdir(parents=True, exist_ok=True)

    L = dict(np.load(work_dir / "low.npz"))
    B = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy")
    low_meta  = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))
    H = dict(np.load(work_dir / "high.npz"))
    high_meta = json.loads((work_dir / "high.json").read_text(encoding="utf-8"))
    high_by_name = {rec["name"]: idx for idx, rec in enumerate(high_meta)}

    print(f"\n=== EMBREE 4 FULL 10-MAP 4K PBR BAKE [{prefix}] ({N}x{N}) ===", flush=True)

    # Cross-set AO scene (includes neighbor High-Poly occluder so Receiver <-> Forend joint has seamless AO!)
    if neighbor_high_npz and Path(neighbor_high_npz).exists():
        nb = np.load(neighbor_high_npz)
        ao_p = np.concatenate([H["p"], nb["p"]], axis=0)
        ao_f = np.concatenate([H["f"], nb["f"] + len(H["p"])], axis=0)
    else:
        ao_p, ao_f = H["p"], H["f"]
    ao_scene, _ao_m = make_embree_scene(ao_p, ao_f, np.arange(len(ao_f), dtype=np.int32))

    # Rasterize UV triangles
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
                    align = np.sum(normal[hit] * nn, axis=1) > -0.10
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

    # 20-sample stratified cosine-hemisphere Embree 4 AO (2K -> smooth valid upsample to 4K!)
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
        p_ao = vals[:, :3]
        n_ao = vals[:, 3:6]
        ori = vec(p_ao + n_ao * 0.04)
        ax_ref = np.zeros_like(p_ao)
        ax_ref[:, 2] = 1.0
        ax_ref[np.abs(n_ao[:, 2]) > 0.87] = (0.0, 1.0, 0.0)
        t_ao = unit(np.cross(n_ao, ax_ref))
        b_ao = np.cross(n_ao, t_ao)
        theta = rng_ao.uniform(0.0, math.tau, len(p_ao)).astype("f")
        hits_acc = np.zeros(len(p_ao), dtype="f")
        for j in range(ao_samples):
            r2 = (j + rng_ao.random(len(p_ao), dtype=np.float32)) / ao_samples
            phi = theta + 2.3999632 * j
            zz = np.sqrt(1.0 - r2)
            rr = np.sqrt(r2)
            dirs = t_ao * (rr * np.cos(phi))[:, None] + b_ao * (rr * np.sin(phi))[:, None] + n_ao * zz[:, None]
            dist = ao_scene.run(ori, vec(dirs), query="DISTANCE")
            hits_acc += (np.maximum(0.0, 1.0 - np.maximum(0.0, dist) / ao_dist) ** 1.35) * (dist > 0)
        ao_half[grp] = 1.0 - 0.84 * hits_acc / ao_samples
    ao_2d = ao_half.reshape(base_idx.shape)
    w_ao = (ao_2d > 0).astype("f")
    ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
    ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
    print(f"  {ao_samples}-sample cross-occluded Embree AO done ({time.time()-t0:.1f}s)", flush=True)

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    # Multi-scale physically realistic surface micro-texture (zero cartoon noise, authentic Cerakote & G10!)
    rng = np.random.default_rng(seed + 91)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    fine_peb = blur(raw, 0.52)
    mid_peb  = blur(raw, 1.45) * 3.2
    coarse_p = blur(rng.standard_normal((N, N), dtype=np.float32), 3.6) * 4.8
    lobes = np.clip(0.55 * fine_peb + 0.50 * mid_peb + 0.22 * coarse_p, -2.5, 2.5)

    # Organic gun-oil / tactical handling roughness breakup
    macro_oil = cv2.resize(rng.standard_normal((48, 48), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil += 0.55 * cv2.resize(rng.standard_normal((128, 128), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil = np.clip(macro_oil * 0.45, -1.0, 1.0)

    # World-space 3D CNC directional tool grain on machined metals (seam-free across UV islands!)
    is_metal = np.isin(M, [1, 2, 3, 4, 5, 6])
    is_poly  = np.isin(M, [7, 9])
    tool = (np.sin(S[:, :, 1] * 8.5 + S[:, :, 2] * 3.4 + mid_peb * 0.22) * 0.72
            + np.sin(S[:, :, 0] * 14.0 + S[:, :, 1] * 1.8) * 0.28) * is_metal

    # Curvature from High-Poly world normal gradient + AO cavity (strictly inside UV islands!)
    wn_pad = S[:, :, 3:6][ij]
    valid_inner = cv2.erode(valid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    gx_n = cv2.Sobel(wn_pad, cv2.CV_32F, 1, 0, ksize=3, scale=0.25)
    gy_n = cv2.Sobel(wn_pad, cv2.CV_32F, 0, 1, ksize=3, scale=0.25)
    grad_mag = np.sqrt(np.sum(gx_n * gx_n + gy_n * gy_n, axis=2)) * valid_inner.astype(np.float32)
    tilt = np.clip((1.0 - S[:, :, 8]) * 3.0, 0.0, 1.0)
    convex = np.clip((np.maximum(tilt * 0.80, np.clip(grad_mag * 1.45, 0.0, 1.0))) * np.clip((ao_full - 0.48) / 0.36, 0.0, 1.0), 0.0, 1.0)
    cavity = np.clip((0.72 - ao_full) / 0.54, 0.0, 1.0)
    curv_map = np.clip(0.50 + 0.48 * convex - 0.46 * cavity, 0.0, 1.0)

    # RESTRAINED organic handling burnish (ZERO white cartoon edge outlines — subtle realistic satin sheen!)
    wear_break = np.clip(0.45 + 0.45 * (lobes * 0.40 + 0.5) + 0.28 * macro_oil, 0.0, 1.0)
    edge_wear_m = np.clip(convex * wear_break * is_metal, 0.0, 1.0)
    edge_wear_p = np.clip(convex * wear_break * is_poly, 0.0, 1.0)

    rgb = PALETTE[M, :3].copy()
    metal = PALETTE[M, 3].copy()
    rough = PALETTE[M, 4].copy()
    height = S[:, :, 9].copy()
    normal = S[:, :, 6:9].copy()

    micro_amp = PALETTE[M, 5]
    poly_grain = (fine_peb * 0.58 + mid_peb * 0.42) * np.where(is_poly | (M == 8), 1.0, 0.35)
    micro_h = (poly_grain + tool * 0.22) * micro_amp

    speck = np.where(is_poly, 0.075, 0.022) * np.clip(fine_peb * 0.6 + mid_peb * 0.4, -1.8, 1.8)
    rgb *= (1.0 + speck + tool * 0.014 + macro_oil * np.where(is_poly, 0.042, 0.026))[:, :, None]
    # Ultra-restrained metallic burnish (warm neutral, NEVER chalky white!)
    rgb += edge_wear_m[:, :, None] * np.array([0.020, 0.0205, 0.0215], dtype=np.float32)
    rgb += edge_wear_p[:, :, None] * np.array([0.008, 0.0085, 0.0090], dtype=np.float32)
    grime = np.clip((0.56 - ao_full) / 0.44, 0.0, 1.0) * (M != 11)
    rgb *= (1.0 - grime * 0.36)[:, :, None]

    # Dynamic realistic roughness variation (oil smears + subtle satin handling on bevels + dry crevices!)
    rough += (lobes * np.where(is_poly, 0.045, 0.022) + tool * 0.012 + macro_oil * np.where(is_poly, 0.068, 0.042))
    rough -= edge_wear_m * 0.105
    rough -= edge_wear_p * 0.110
    rough += grime * 0.15

    metal += edge_wear_m * 0.04
    metal -= grime * is_metal * 0.08

    if custom_post_fn is not None:
        rgb, rough, metal, micro_h, M = custom_post_fn(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes)

    # Nearest-valid EDT dilation across UV gutters (zero black bleeding at mipmaps!)
    height_pad = (height + micro_h)[ij]
    ao_pad     = np.clip(ao_full[ij], 0.14, 1.0)
    rough_pad  = np.clip(blur(rough[ij], 0.32), 0.08, 0.96)
    metal_pad  = np.clip(blur(metal[ij], 0.32), 0.0, 0.98)
    curv_pad   = np.clip(blur(curv_map[ij], 0.35), 0.0, 1.0)
    bc_pad     = srgb(blur(rgb[ij], 0.32))
    id_pad     = ID_COLORS[np.clip(M[ij], 0, len(ID_COLORS) - 1)]

    # Tangent NormalGL (+Y) & DirectX NormalDX (-Y) combining High-Poly baked normal + micro-height Sobel!
    nrm_pad = normal[ij].copy()
    gh = blur(micro_h[ij].astype("f"), 0.48)
    nrm_pad[:, :, 0] -= cv2.Sobel(gh, cv2.CV_32F, 1, 0, ksize=3, scale=2.10)
    nrm_pad[:, :, 1] -= cv2.Sobel(gh, cv2.CV_32F, 0, 1, ksize=3, scale=2.10)
    nrm_pad = blur(nrm_pad, 0.28)
    nrm_pad /= np.maximum(np.linalg.norm(nrm_pad, axis=2, keepdims=True), 1e-4)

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
    print(f"  10_MAPS_SAVED [{prefix}] in {dt:.1f}s | sRGB_mean={bc_pad[valid].mean()*255:.1f} "
          f"AO={ao_pad[valid].mean():.3f} Rgh={rough_pad[valid].mean():.3f} Met={metal_pad[valid].mean():.3f}", flush=True)
    return {"prefix": prefix, "res": N, "seconds": round(dt, 1),
            "srgb_mean": round(float(bc_pad[valid].mean() * 255), 1),
            "ao_mean": round(float(ao_pad[valid].mean()), 3),
            "rgh_mean": round(float(rough_pad[valid].mean()), 3),
            "met_mean": round(float(metal_pad[valid].mean()), 3)}


def run_mikk(work_dir):
    cmd = [BL, "--background", "--factory-startup", "--python", str(LMG_TOOLS / "lmg201_v3_mikk.py"), "--", str(work_dir)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1200:], r.stderr[-1200:])
        raise RuntimeError(f"MikkTSpace extraction failed on {work_dir}")
    for line in r.stdout.splitlines():
        if "MIKK_OK" in line:
            print(" ", line, flush=True)


def main():
    t_all = time.time()
    # Ensure low.json / high.json aliases exist for lmg201_v3_uv_packer
    for name in ("Receiver", "Forend"):
        wd = WORK_ROOT / name
        shutil.copy2(wd / "low_meta.json",  wd / "low.json")
        shutil.copy2(wd / "high_meta.json", wd / "high.json")

    stats = {}
    # 1) Receiver 4K UV + MikkTSpace + Cross-Occluded 10-Map Bake
    w_r = WORK_ROOT / "Receiver"
    w_f = WORK_ROOT / "Forend"
    def relabel_uv_proof(png_p, label, uv_dict):
        im = Image.open(png_p).convert("RGB")
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, im.width, 46], fill=(16, 18, 22))
        fill = uv_dict.get("util_pct", uv_dict.get("util", 0.0))
        rate = uv_dict.get("rate_px_mm", uv_dict.get("rate", uv_dict.get("texel_px_mm", 0.0)))
        title = f"ESR-24M Model R1 UV0 [{label}]  |  4096x4096  |  Fill: {fill:.2f}%  |  Texel: {rate:.2f} px/mm" if rate else f"ESR-24M Model R1 UV0 [{label}]  |  4096x4096  |  Fill: {fill:.2f}%"
        dr.text((18, 10), title, fill=(232, 224, 206), font=load_font(24))
        im.save(png_p)

    uv_r = unwrap_and_pack_npz(w_r, "ESR24M_Receiver", gap=7,
                               proof_png=REV_ROOT / "UV_01_ESR24M_Receiver_4K.png", use_nest=True)
    relabel_uv_proof(REV_ROOT / "UV_01_ESR24M_Receiver_4K.png", "Receiver", uv_r)
    run_mikk(w_r)
    stats["Receiver"] = bake_esr24m_set(
        w_r, TEX_ROOT / "Receiver", "Receiver", N=4096, ao_dist=18.0, ao_samples=20, seed=24101,
        custom_post_fn=receiver_post, neighbor_high_npz=w_f / "high.npz"
    )
    stats["Receiver"]["uv"] = uv_r

    # 2) Forend 4K UV + MikkTSpace + Cross-Occluded 10-Map Bake
    uv_f = unwrap_and_pack_npz(w_f, "ESR24M_Forend", gap=7,
                               proof_png=REV_ROOT / "UV_02_ESR24M_Forend_4K.png", use_nest=True)
    relabel_uv_proof(REV_ROOT / "UV_02_ESR24M_Forend_4K.png", "Forend", uv_f)
    run_mikk(w_f)
    stats["Forend"] = bake_esr24m_set(
        w_f, TEX_ROOT / "Forend", "Forend", N=4096, ao_dist=18.0, ao_samples=20, seed=24102,
        custom_post_fn=forend_post, neighbor_high_npz=w_r / "high.npz"
    )
    stats["Forend"]["uv"] = uv_f

    stats["total_seconds"] = round(time.time() - t_all, 1)
    (PROD_ROOT / "pbr_bake_manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("\nESR24M_20MAP_4K_PBR_BAKE_DONE " + json.dumps({"total_s": stats["total_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
