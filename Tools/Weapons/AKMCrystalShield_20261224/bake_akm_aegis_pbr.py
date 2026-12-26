r"""AKM 魔晶护盾系统 R7 (AEGIS-74MC Model R1) — 双 4K UV 高利用率排布 + MikkTSpace + Embree 4 十通道 PBR 烘焙 + 2K 晶脉图管线。

100% 复刻 M24 ESR-24M 正式烘焙门禁：
  1. MaxRects 凹多边形高利用率正交 UV 排布（Receiver_4K & Forend_4K 零重叠、7 px 4K 安全边距），输出 2K UV 排布验收图至 F 盘 ArtReviews。
  2. Blender 5.1 原生精确 MikkTSpace 切线基提取（mikk.npz）。
  3. Embree 4 高模→低模精确射线烘焙 + 跨组邻居遮挡 20 采样分层余弦半球 AO（确保 Y=199.3 mm 机匣↔弧形护木交界处 AO 100% 连续无缝！）。
  4. 世界空间 4K 军规激光蚀刻直写（零悬浮贴花片）：
       - 左侧铭牌座 `AEGIS-74MC // MODULAR CRYSTAL-SHIELD CHASSIS // 7.62x39`
       - 左侧耳轴锁块 `T25 · 45 IN-LBS / LOCK COLLAR SPEC · TI-6AL-4V`
       - 右侧保险定位板 `SAFE / AUTO / SEMI`
       - 顶后 1913 导轨 `T2..T22` 槽号刻度
  5. 额外生成 2K 精细多切面晶脉纹理 `T_AKM_Aegis_Crystal_Fracture_2K.png`（R: 细发丝解理晶脉, G: 深层晶面层次, B: 内部折射光泽），供 UE 5.8 `M_AKM_Aegis_Crystal` 驱动蓝↔绯红实时同步变色。
  6. 完整落盘 2 × 10 = 20 张 4K PBR 归档贴图 + 2K 晶脉图至 F 盘 ArtProduction/.../Model_R1/Textures/。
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
X_C       = 0.80
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\AKM_CrystalShield_20261224\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMCrystalShield_20261224\Model_R1")
TEX_ROOT  = PROD_ROOT / "Textures"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\AKMCrystalShield_20261224\Model_R1")
REV_ROOT.mkdir(parents=True, exist_ok=True)

# ==============================================================================
# 1. ESR-24M CALIBRATED MILITARY FIREARM PBR PALETTE (8 Material IDs — ZERO BLUE PLASTIC!)
#    [linR, linG, linB, Metallic, Roughness, MicroGrainAmp]
# ==============================================================================
PALETTE = np.array([
    [0.000, 0.000, 0.000, 0.00, 0.50, 0.0000],  # 00 unused
    [0.052, 0.054, 0.058, 0.64, 0.42, 0.0074],  # 01 MAT_CHASSIS_GRAPHITE (Deep Warm-Neutral Cerakote H-146, sRGB~65)
    [0.128, 0.130, 0.133, 0.72, 0.35, 0.0064],  # 02 MAT_SHROUD_TUNGSTEN  (Warm Tactical Tungsten Cerakote H-237, sRGB~100)
    [0.036, 0.038, 0.042, 0.82, 0.33, 0.0056],  # 03 MAT_NITRIDE_STEEL    (Black Nitride 1913 Rails & Flared Magwell, sRGB~54)
    [0.028, 0.030, 0.032, 0.62, 0.56, 0.0078],  # 04 MAT_PHOSPHATE_STEEL  (Matte Manganese Phosphate Liner & Pocket Beds, sRGB~48)
    [0.072, 0.076, 0.082, 0.86, 0.26, 0.0046],  # 05 MAT_DARK_PVD         (Dark Gunmetal-Nitride Shear Lug & Lip Trim, sRGB~76)
    [0.240, 0.246, 0.254, 0.94, 0.24, 0.0044],  # 06 MAT_HARDWARE_OXIDE   (Satin 17-4PH Turned Torx SHCS & Hinge Pin, sRGB~134)
    [0.008, 0.0085,0.009, 0.35, 0.80, 0.0040],  # 07 MAT_CAVITY_DARK      (6-Lobe Torx Star Recesses / QD Well / Detents)
    [0.020, 0.021, 0.023, 0.00, 0.74, 0.0380],  # 08 MAT_G10_POLYMER      (True Stealth Dark-Matte Dielectric G10 M=0.0, sRGB~39!)
], dtype=np.float32)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],  # 00
    [0.20, 0.30, 0.42],  # 01 Chassis Graphite H-146
    [0.56, 0.58, 0.54],  # 02 Shroud Tungsten H-237
    [0.14, 0.18, 0.28],  # 03 Nitride Steel
    [0.34, 0.44, 0.52],  # 04 Phosphate Steel
    [0.26, 0.24, 0.38],  # 05 Dark PVD
    [0.82, 0.86, 0.90],  # 06 Oxide Hardware
    [0.10, 0.10, 0.10],  # 07 Cavity Dark
    [0.86, 0.52, 0.18],  # 08 Dielectric G10
], dtype=np.float32)


def load_font(sz, bold=True):
    cands = (
        "C:/Windows/Fonts/bahnschrift.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/consolab.ttf",
    )
    for p in cands:
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def build_laser_masks():
    """Pre-rasterize ultra-crisp 2K laser-etch alpha masks in PIL for world-space 3D projection into 4K PBR maps."""
    # 1) Port Receiver Ordnance Nameplate (AEGIS-74MC // 7.62x39)
    im_r = Image.new("L", (1400, 380), 0)
    dr = ImageDraw.Draw(im_r)
    dr.rectangle([42, 46, 58, 316], fill=245)
    dr.text((92, 42),  "AEGIS-74MC", fill=252, font=load_font(106, True))
    dr.text((94, 162), "MODULAR CRYSTAL-SHIELD CHASSIS  //  7.62x39", fill=218, font=load_font(42, False))
    dr.line([(94, 224), (1295, 224)], fill=165, width=4)
    dr.text((94, 248), "SN A74-MC07   ·   7075-T6 BILLET   ·   ACTION TORQUE 45 IN-LBS", fill=208, font=load_font(36, False))
    arr_r = np.asarray(im_r, dtype=np.float32) / 255.0

    # 2) Port Trunnion Lock Block Torque Spec (T25 · 45 IN-LBS)
    im_t = Image.new("L", (720, 260), 0)
    dr2 = ImageDraw.Draw(im_t)
    dr2.text((28, 34),  "T25 · 45 IN-LBS", fill=248, font=load_font(76, True))
    dr2.line([(28, 134), (668, 134)], fill=190, width=5)
    dr2.text((28, 158), "LOCK COLLAR SPEC · TI-6AL-4V", fill=210, font=load_font(38, False))
    arr_t = np.asarray(im_t, dtype=np.float32) / 255.0

    # 3) Starboard Fire-Selector Markings (SAFE / AUTO / SEMI)
    im_s = Image.new("L", (420, 340), 0)
    dr3 = ImageDraw.Draw(im_s)
    dr3.text((26, 22),  "SAFE", fill=215, font=load_font(46, True))
    dr3.text((26, 128), "AUTO", fill=248, font=load_font(50, True))
    dr3.text((26, 236), "SEMI", fill=248, font=load_font(50, True))
    dr3.line([(208, 48),  (270, 48)],  fill=210, width=5)
    dr3.line([(208, 156), (270, 156)], fill=245, width=5)
    dr3.line([(208, 264), (270, 264)], fill=245, width=5)
    arr_s = np.asarray(im_s, dtype=np.float32) / 255.0

    # 4) MIL-STD-1913 Top Rail T-Numbers (T2..T42)
    im_tn = {}
    f_tn = load_font(34, True)
    for num in range(2, 46, 2):
        im_n = Image.new("L", (96, 48), 0)
        ImageDraw.Draw(im_n).text((12, 6), f"T{num}", fill=230, font=f_tn)
        im_tn[num] = np.asarray(im_n, dtype=np.float32) / 255.0
    return arr_r, arr_t, arr_s, im_tn


MASK_RECV, MASK_TRUN, MASK_SEL, MASKS_TNUM = build_laser_masks()


def sample_mask_ue_xface(mask_2d, pos_bl_mm, wn_x, side_sign, x_ue_min, x_ue_max, y_ue0, y_ue1, z_ue0, z_ue1, mat_mask):
    """Project a 2D PIL mask cleanly onto a Port (+X, side_sign=+1) or Starboard (-X, side_sign=-1) flat CNC face.
    Note: pos_bl_mm stores (x_ue, -y_ue, z_ue) in mm!
    """
    x_ue = pos_bl_mm[:, :, 0]
    y_ue = -pos_bl_mm[:, :, 1]
    z_ue = pos_bl_mm[:, :, 2]
    sel = (
        mat_mask
        & ((wn_x * side_sign) > 0.78)
        & (x_ue >= x_ue_min) & (x_ue <= x_ue_max)
        & (y_ue >= y_ue0) & (y_ue <= y_ue1)
        & (z_ue >= z_ue0) & (z_ue <= z_ue1)
    )
    if not np.any(sel):
        return np.zeros(pos_bl_mm.shape[:2], dtype=np.float32)
    mh, mw = mask_2d.shape
    # Port (+1): viewer sees muzzle (+Y_ue) on LEFT, rear (-Y_ue) on RIGHT -> u = (y1 - y) / (y1 - y0)
    # Stbd (-1): viewer sees rear (-Y_ue) on LEFT, muzzle (+Y_ue) on RIGHT -> u = (y - y0) / (y1 - y0)
    if side_sign > 0:
        u = (y_ue1 - y_ue[sel]) / (y_ue1 - y_ue0)
    else:
        u = (y_ue[sel] - y_ue0) / (y_ue1 - y_ue0)
    v = (z_ue1 - z_ue[sel]) / (z_ue1 - z_ue0)
    ix = np.clip((u * (mw - 1)).astype(np.int32), 0, mw - 1)
    iy = np.clip((v * (mh - 1)).astype(np.int32), 0, mh - 1)
    out = np.zeros(pos_bl_mm.shape[:2], dtype=np.float32)
    out[sel] = mask_2d[iy, ix]
    return out


def stamp_rail_tnumbers_akm(pos_bl_mm, wn_z, mat_mask, y_ue0, y_ue1, z_trough_min, z_trough_max, slot_base_y, t_start=2):
    """Project crisp authentic MIL-STD-1913 T-slot numbers onto AKM top rail central trough (reading upright from 1P eye!)."""
    x_ue = pos_bl_mm[:, :, 0]
    y_ue = -pos_bl_mm[:, :, 1]
    z_ue = pos_bl_mm[:, :, 2]
    out = np.zeros(pos_bl_mm.shape[:2], dtype=np.float32)
    sel_all = (
        mat_mask & (wn_z > 0.85)
        & (z_ue >= z_trough_min) & (z_ue <= z_trough_max)
        & (np.abs(x_ue - X_C) <= 2.15)
        & (y_ue >= y_ue0) & (y_ue <= y_ue1)
    )
    if not np.any(sel_all):
        return out
    for k in range(22):
        t_num = t_start + k * 2
        if t_num not in MASKS_TNUM:
            break
        yc = slot_base_y + k * 10.0
        if yc < y_ue0 + 2.0 or yc > y_ue1 - 2.0:
            continue
        m = sel_all & (np.abs(y_ue - yc) <= 2.2) & (np.abs(x_ue - X_C) <= 1.85)
        if not np.any(m):
            continue
        mk = MASKS_TNUM[t_num]
        mh, mw = mk.shape
        # Looking forward (+Y_ue) from 1P eye: LEFT = +X_ue (Port), RIGHT = -X_ue (Stbd), TOP = +Y_ue (Muzzle)
        u = ((X_C + 1.85) - x_ue[m]) / 3.70
        v = (yc + 2.2 - y_ue[m]) / 4.40
        ix = np.clip((u * (mw - 1)).astype(np.int32), 0, mw - 1)
        iy = np.clip((v * (mh - 1)).astype(np.int32), 0, mh - 1)
        out[m] = mk[iy, ix]
    return out


def apply_laser_etch(rgb, rough, metal, micro_h, etch_f, strength=0.78):
    if not np.any(etch_f > 0.02):
        return rgb, rough, metal, micro_h
    e = np.clip(etch_f * strength, 0.0, 1.0)
    etch_rgb = np.array([0.46, 0.47, 0.48], dtype=np.float32)  # crisp neutral-silver military laser etch!
    rgb = rgb * (1.0 - e[:, :, None]) + etch_rgb * e[:, :, None]
    rough = rough * (1.0 - e * 0.45) + 0.44 * (e * 0.45)
    metal = metal * (1.0 - e * 0.50) + 0.25 * (e * 0.50)
    micro_h = micro_h - e * np.float32(0.018)
    return rgb, rough, metal, micro_h


def receiver_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    pos = S[:, :, 0:3]
    wn_x, wn_z = S[:, :, 3], S[:, :, 5]
    py_ue, pz_ue = -pos[:, :, 1], pos[:, :, 2]

    # 1) Port Receiver Nameplate Boss: AEGIS-74MC // 7.62x39 (x_ue = X_C + 22.2 = +23.0 mm)
    em_r = sample_mask_ue_xface(MASK_RECV, pos, wn_x, +1.0, 22.3, 23.6, 27.5, 137.0, 30.5, 46.8, M == 2)
    rgb, rough, metal, micro_h = apply_laser_etch(rgb, rough, metal, micro_h, em_r, strength=0.80)

    # 2) Port Trunnion Lock Block Torque Spec: T25 · 45 IN-LBS (x_ue = X_C + 27.6 = +28.4 mm)
    em_t = sample_mask_ue_xface(MASK_TRUN, pos, wn_x, +1.0, 27.6, 29.0, 176.5, 195.8, 39.2, 47.4, M == 1)
    rgb, rough, metal, micro_h = apply_laser_etch(rgb, rough, metal, micro_h, em_t, strength=0.82)

    # 3) Starboard Fire Selector Stop Plate: SAFE / AUTO / SEMI (x_ue = X_C - 22.3 = -21.5 mm)
    em_s = sample_mask_ue_xface(MASK_SEL, pos, wn_x, -1.0, -22.2, -20.8, 64.0, 85.0, 29.5, 44.8, M == 2)
    rgb, rough, metal, micro_h = apply_laser_etch(rgb, rough, metal, micro_h, em_s, strength=0.82)

    # 4) Rear Top 1913 Rail T-numbers (T2..T22)
    em_tn = stamp_rail_tnumbers_akm(pos, wn_z, M == 3, -58.0, 156.0, 95.8, 97.8, -51.8, t_start=2)
    rgb, rough, metal, micro_h = apply_laser_etch(rgb, rough, metal, micro_h, em_tn, strength=0.58)

    # 5) Fine G10 tactical micro-diamond texture strictly on Dielectric Matte G10 panel (M == 8)!
    is_g10 = (M == 8).astype(np.float32)
    if np.any(is_g10 > 0.5):
        g_tex = np.sin((py_ue + pz_ue) * (math.tau / 0.80)) * np.cos((py_ue - pz_ue) * (math.tau / 0.80))
        micro_h = micro_h + is_g10 * g_tex.astype(np.float32) * np.float32(0.018)
    return rgb, rough, metal, micro_h, M


def forend_post(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes):
    pos = S[:, :, 0:3]
    wn_z = S[:, :, 5]
    # Forward Top 1913 Rail T-numbers (T24..T44)
    em_tn = stamp_rail_tnumbers_akm(pos, wn_z, M == 3, 256.0, 480.0, 96.5, 98.8, 265.0, t_start=24)
    rgb, rough, metal, micro_h = apply_laser_etch(rgb, rough, metal, micro_h, em_tn, strength=0.55)
    return rgb, rough, metal, micro_h, M


def write_png(out_dir, prefix, name, arr, bits=8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype("uint16" if bits == 16 else "uint8")
    if out.ndim == 3:
        out = out[:, :, ::-1]
    loc = Path(out_dir) / f"T_AKM_Aegis_{prefix}_{name}_4K.png"
    if not cv2.imwrite(str(loc), np.ascontiguousarray(out[::-1]), [cv2.IMWRITE_PNG_COMPRESSION, 4]):
        raise OSError(loc)
    return loc


def bake_akm_set(work_dir, out_tex_dir, prefix, N=4096, ao_dist=18.0, ao_samples=20, seed=74001,
                 custom_post_fn=None, neighbor_high_npz=None):
    t0 = time.time()
    work_dir = Path(work_dir)
    out_tex_dir = Path(out_tex_dir)
    out_tex_dir.mkdir(parents=True, exist_ok=True)

    L  = dict(np.load(work_dir / "low.npz"))
    B  = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy")
    low_meta  = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))
    H  = dict(np.load(work_dir / "high.npz"))
    high_meta = json.loads((work_dir / "high.json").read_text(encoding="utf-8"))
    high_by_name = {rec["name"]: idx for idx, rec in enumerate(high_meta)}

    print(f"\n=== EMBREE 4 FULL 10-MAP 4K PBR BAKE [{prefix}] ({N}x{N}) ===", flush=True)

    # Cross-set AO scene (Receiver <-> Forend seam receives 100% seamless cross-occluded AO!)
    if neighbor_high_npz and Path(neighbor_high_npz).exists():
        nb = np.load(neighbor_high_npz)
        ao_p = np.concatenate([H["p"], nb["p"]], axis=0)
        ao_f = np.concatenate([H["f"], nb["f"] + len(H["p"])], axis=0)
    else:
        ao_p, ao_f = H["p"], H["f"]
    ao_scene, _ao_m = make_embree_scene(ao_p, ao_f, np.arange(len(ao_f), dtype=np.int32))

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

    rng = np.random.default_rng(seed + 91)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    fine_peb = blur(raw, 0.52)
    mid_peb  = blur(raw, 1.45) * 3.2
    coarse_p = blur(rng.standard_normal((N, N), dtype=np.float32), 3.6) * 4.8
    lobes = np.clip(0.55 * fine_peb + 0.50 * mid_peb + 0.22 * coarse_p, -2.5, 2.5)

    macro_oil = cv2.resize(rng.standard_normal((48, 48), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil += 0.55 * cv2.resize(rng.standard_normal((128, 128), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil = np.clip(macro_oil * 0.45, -1.0, 1.0)

    is_metal = np.isin(M, [1, 2, 3, 4, 5, 6])
    is_poly  = (M == 8)
    tool = (np.sin(S[:, :, 1] * 8.5 + S[:, :, 2] * 3.4 + mid_peb * 0.22) * 0.72
            + np.sin(S[:, :, 0] * 14.0 + S[:, :, 1] * 1.8) * 0.28) * is_metal

    wn_pad = S[:, :, 3:6][ij]
    valid_inner = cv2.erode(valid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    gx_n = cv2.Sobel(wn_pad, cv2.CV_32F, 1, 0, ksize=3, scale=0.25)
    gy_n = cv2.Sobel(wn_pad, cv2.CV_32F, 0, 1, ksize=3, scale=0.25)
    grad_mag = np.sqrt(np.sum(gx_n * gx_n + gy_n * gy_n, axis=2)) * valid_inner.astype(np.float32)
    tilt = np.clip((1.0 - S[:, :, 8]) * 3.0, 0.0, 1.0)
    convex = np.clip((np.maximum(tilt * 0.80, np.clip(grad_mag * 1.45, 0.0, 1.0))) * np.clip((ao_full - 0.48) / 0.36, 0.0, 1.0), 0.0, 1.0)
    cavity = np.clip((0.72 - ao_full) / 0.54, 0.0, 1.0)
    curv_map = np.clip(0.50 + 0.48 * convex - 0.46 * cavity, 0.0, 1.0)

    wear_break = np.clip(0.45 + 0.45 * (lobes * 0.40 + 0.5) + 0.28 * macro_oil, 0.0, 1.0)
    edge_wear_m = np.clip(convex * wear_break * is_metal, 0.0, 1.0)
    edge_wear_p = np.clip(convex * wear_break * is_poly, 0.0, 1.0)

    rgb = PALETTE[M, :3].copy()
    metal = PALETTE[M, 3].copy()
    rough = PALETTE[M, 4].copy()
    height = S[:, :, 9].copy()
    normal = S[:, :, 6:9].copy()

    micro_amp = PALETTE[M, 5]
    poly_grain = (fine_peb * 0.58 + mid_peb * 0.42) * np.where(is_poly, 1.0, 0.36)
    micro_h = (poly_grain + tool * 0.22) * micro_amp

    speck = np.where(is_poly, 0.075, 0.022) * np.clip(fine_peb * 0.6 + mid_peb * 0.4, -1.8, 1.8)
    rgb *= (1.0 + speck + tool * 0.014 + macro_oil * np.where(is_poly, 0.042, 0.026))[:, :, None]
    rgb += edge_wear_m[:, :, None] * np.array([0.026, 0.027, 0.029], dtype=np.float32)
    rgb += edge_wear_p[:, :, None] * np.array([0.010, 0.0105, 0.0115], dtype=np.float32)
    grime = np.clip((0.56 - ao_full) / 0.44, 0.0, 1.0)
    rgb *= (1.0 - grime * 0.36)[:, :, None]

    rough += (lobes * np.where(is_poly, 0.045, 0.022) + tool * 0.012 + macro_oil * np.where(is_poly, 0.068, 0.042))
    rough -= edge_wear_m * 0.105
    rough -= edge_wear_p * 0.110
    rough += grime * 0.15

    metal += edge_wear_m * 0.04
    metal -= grime * is_metal * 0.08

    if custom_post_fn is not None:
        rgb, rough, metal, micro_h, M = custom_post_fn(S, M, ao_full, convex, cavity, rgb, rough, metal, micro_h, lobes)

    height_pad = (height + micro_h)[ij]
    ao_pad     = np.clip(ao_full[ij], 0.14, 1.0)
    rough_pad  = np.clip(blur(rough[ij], 0.32), 0.08, 0.96)
    metal_pad  = np.clip(blur(metal[ij], 0.32), 0.0, 0.98)
    curv_pad   = np.clip(blur(curv_map[ij], 0.35), 0.0, 1.0)
    bc_pad     = srgb(blur(rgb[ij], 0.32))
    id_pad     = ID_COLORS[np.clip(M[ij], 0, len(ID_COLORS) - 1)]

    nrm_pad = normal[ij].copy()
    gh = blur(micro_h[ij].astype("f"), 0.48)
    nrm_pad[:, :, 0] -= cv2.Sobel(gh, cv2.CV_32F, 1, 0, ksize=3, scale=2.10)
    nrm_pad[:, :, 1] -= cv2.Sobel(gh, cv2.CV_32F, 0, 1, ksize=3, scale=2.10)
    nrm_pad = blur(nrm_pad, 0.28)
    nrm_pad /= np.maximum(np.linalg.norm(nrm_pad, axis=2, keepdims=True), 1e-4)

    write_png(out_tex_dir, prefix, "BaseColor",  bc_pad, bits=8)
    write_png(out_tex_dir, prefix, "NormalGL",   nrm_pad * 0.5 + 0.5, bits=8)
    nrm_dx = nrm_pad.copy(); nrm_dx[:, :, 1] *= -1.0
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


def generate_crystal_fracture_2k(out_dir):
    """Generate crisp tileable 2048x2048 3-channel crystalline cleavage map (R=hairline veins, G=facet depth, B=sparkle)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    S = 2048
    rng = np.random.default_rng(7477)

    def voronoi_edge_tile(n_pts, grid_res=512, seed_off=0):
        r2 = np.random.default_rng(7477 + seed_off)
        pts = r2.random((n_pts, 2), dtype=np.float32)
        # 3x3 periodic wrap for 100% seamless tiling!
        tiled = []
        for dx in (-1.0, 0.0, 1.0):
            for dy in (-1.0, 0.0, 1.0):
                tiled.append(pts + np.array([dx, dy], dtype=np.float32))
        tiled = np.concatenate(tiled, axis=0)
        yy, xx = np.mgrid[0:grid_res, 0:grid_res].astype(np.float32) / grid_res
        coords = np.stack([xx.ravel(), yy.ravel()], axis=1)
        d1 = np.full(len(coords), 1e9, dtype=np.float32)
        d2 = np.full(len(coords), 1e9, dtype=np.float32)
        idx1 = np.zeros(len(coords), dtype=np.int32)
        for ci, pt in enumerate(tiled):
            dist = np.hypot(coords[:, 0] - pt[0], coords[:, 1] - pt[1])
            m1 = dist < d1
            d2 = np.where(m1, d1, np.minimum(d2, dist))
            d1 = np.where(m1, dist, d1)
            idx1 = np.where(m1, ci % n_pts, idx1)
        edge = (d2 - d1).reshape(grid_res, grid_res)
        facet_val = (r2.random(n_pts, dtype=np.float32)[idx1]).reshape(grid_res, grid_res)
        return edge, facet_val

    e1, f1 = voronoi_edge_tile(36, 512, seed_off=1)
    e2, f2 = voronoi_edge_tile(84, 512, seed_off=2)
    e1 = cv2.resize(e1, (S, S), interpolation=cv2.INTER_CUBIC)
    e2 = cv2.resize(e2, (S, S), interpolation=cv2.INTER_CUBIC)
    f1 = cv2.resize(f1, (S, S), interpolation=cv2.INTER_LINEAR)
    f2 = cv2.resize(f2, (S, S), interpolation=cv2.INTER_LINEAR)

    # Delicate hairline crystalline veins (NEVER thick cartoony white stripes!)
    v1 = np.clip(1.0 - e1 / 0.0085, 0.0, 1.0) ** 1.65
    v2 = np.clip(1.0 - e2 / 0.0055, 0.0, 1.0) ** 1.85
    veins = np.clip(v1 * 0.85 + v2 * 0.45, 0.0, 1.0)
    depth = np.clip(0.65 * f1 + 0.35 * f2, 0.0, 1.0)
    spark = np.clip((1.0 - e1 * 4.5) * 0.45 + f2 * 0.55, 0.0, 1.0)

    rgb_out = (np.stack([spark, depth, veins], axis=2) * 255.0 + 0.5).astype(np.uint8)  # BGR -> R=veins, G=depth, B=spark
    out_p = out_dir / "T_AKM_Aegis_Crystal_Fracture_2K.png"
    cv2.imwrite(str(out_p), rgb_out, [cv2.IMWRITE_PNG_COMPRESSION, 4])
    print(f"  SAVED_CRYSTAL_2K: {out_p}", flush=True)
    return str(out_p)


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
    for name in ("Receiver", "Forend"):
        wd = WORK_ROOT / name
        shutil.copy2(wd / "low_meta.json",  wd / "low.json")
        shutil.copy2(wd / "high_meta.json", wd / "high.json")

    def relabel_uv_proof(png_p, label, uv_dict):
        im = Image.open(png_p).convert("RGB")
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, im.width, 46], fill=(16, 18, 22))
        fill = uv_dict.get("util_pct", uv_dict.get("util", 0.0))
        rate = uv_dict.get("rate_px_mm", uv_dict.get("rate", uv_dict.get("texel_px_mm", 0.0)))
        title = f"AKM AEGIS-74MC R7 UV0 [{label}]  |  4096x4096  |  Fill: {fill:.2f}%  |  Texel: {rate:.2f} px/mm" if rate else f"AKM AEGIS-74MC R7 UV0 [{label}]  |  4096x4096  |  Fill: {fill:.2f}%"
        dr.text((18, 10), title, fill=(232, 224, 206), font=load_font(24))
        im.save(png_p)

    stats = {}
    w_r, w_f = WORK_ROOT / "Receiver", WORK_ROOT / "Forend"

    # 1) Receiver 4K UV + MikkTSpace + Cross-Occluded 10-Map Embree Bake
    uv_r = unwrap_and_pack_npz(w_r, "AKM_Aegis_Receiver", gap=7,
                               proof_png=REV_ROOT / "UV_01_AKM_Aegis_Receiver_4K.png", use_nest=True)
    relabel_uv_proof(REV_ROOT / "UV_01_AKM_Aegis_Receiver_4K.png", "Receiver", uv_r)
    run_mikk(w_r)
    stats["Receiver"] = bake_akm_set(
        w_r, TEX_ROOT / "Receiver", "Receiver", N=4096, ao_dist=18.0, ao_samples=20, seed=74101,
        custom_post_fn=receiver_post, neighbor_high_npz=w_f / "high.npz"
    )
    stats["Receiver"]["uv"] = uv_r

    # 2) Forend 4K UV + MikkTSpace + Cross-Occluded 10-Map Embree Bake (Preserved R6 Curved Forend!)
    uv_f = unwrap_and_pack_npz(w_f, "AKM_Aegis_Forend", gap=7,
                               proof_png=REV_ROOT / "UV_02_AKM_Aegis_Forend_4K.png", use_nest=True)
    relabel_uv_proof(REV_ROOT / "UV_02_AKM_Aegis_Forend_4K.png", "Forend", uv_f)
    run_mikk(w_f)
    stats["Forend"] = bake_akm_set(
        w_f, TEX_ROOT / "Forend", "Forend", N=4096, ao_dist=18.0, ao_samples=20, seed=74102,
        custom_post_fn=forend_post, neighbor_high_npz=w_r / "high.npz"
    )
    stats["Forend"]["uv"] = uv_f

    # 3) Upgraded 2K Faceted Crystal Cleavage Map
    stats["Crystal2K"] = generate_crystal_fracture_2k(TEX_ROOT / "Crystal")
    stats["total_seconds"] = round(time.time() - t_all, 1)
    (PROD_ROOT / "pbr_bake_manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print("\nAKM_AEGIS_20MAP_4K_PBR_BAKE_DONE " + json.dumps({"total_s": stats["total_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
