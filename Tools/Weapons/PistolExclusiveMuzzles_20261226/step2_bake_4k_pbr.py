r"""Step 2 — Full 10-Map 4K Embree 4 PBR Baker + MaxRects UV0 + MikkTSpace + World-Space Laser Markings
+ Exact UE-cm GeometryScript `.bin` Export for ALL 6 Pistol-Exclusive Muzzles!

4 Complete 4K Sets (4096x4096, 10 archive maps each on F: ArtProduction):
  1. `si2011c`      -> SM_PitViper2011_SICompensator.bin (dedicated 4K)
  2. `dw715_family` -> SM_dw715_muzzle_brake.bin, SM_dw715_compact_compensator.bin, SM_dw715_target_muzzle_weight.bin
                       (unified 4K family atlas -> >22 px/mm texel density, 1 shared 4K material for all 3!)
  3. `rshb12`       -> SM_RSH12_MuzzleBrake.bin (dedicated 4K)
  4. `rshs12`       -> SM_RSH12_CubeSuppressor_Long.bin (dedicated 4K)

Reuses FPSGAME's gold-standard UV packer (`lmg201_v3_uv_packer.py`), Blender 5.1 MikkTSpace (`lmg201_v3_mikk.py`),
and Embree 4 raycast + 20-sample stratified cosine-hemisphere AO (`lmg201_v3_baker.py`).
Can bake a single set via `--only <set_key>` for parallel execution across CPU cores!
"""
import argparse, json, math, shutil, subprocess, sys, time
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
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\PistolExclusiveMuzzles_20261226")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolExclusiveMuzzles_20261226\Model_R1")
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\PistolExclusiveMuzzles_20261226")
REV_ROOT.mkdir(parents=True, exist_ok=True)

# 15-ID Physically Calibrated Firearms Metal Palette (UE 5.8 ACES Filmic gunsmith-calibrated!)
# [linR, linG, linB, Metallic, Roughness, MicroGrainAmp]
PALETTE = np.array([
    [0.000,  0.000,  0.000,  0.00, 0.50, 0.0000],  # 00 unused
    [0.030,  0.032,  0.036,  0.84, 0.37, 0.0070],  # 01 MAT_DLC_CHARCOAL    (Pit Viper matte charcoal-black DLC billet)
    [0.068,  0.072,  0.079,  0.90, 0.27, 0.0052],  # 02 MAT_DLC_MACHINED    (Pit Viper CNC chamfer & pocket highlight)
    [0.455,  0.238,  0.102,  0.93, 0.22, 0.0040],  # 03 MAT_BRONZE_TIN      (Pit Viper satin copper-bronze TiN crown!)
    [0.011,  0.012,  0.014,  0.46, 0.72, 0.0085],  # 04 MAT_CARBON_RECESS   (Fouled carbon-blued port & bore cavity)
    [0.435,  0.448,  0.464,  0.96, 0.23, 0.0048],  # 05 MAT_STAINLESS_SATIN (DW715 brushed satin stainless steel)
    [0.575,  0.590,  0.608,  0.98, 0.14, 0.0028],  # 06 MAT_STAINLESS_POL   (DW715 mirror-chamfer stainless bevel)
    [0.032,  0.038,  0.050,  0.88, 0.31, 0.0052],  # 07 MAT_BLUED_PVD       (DW715 dark blued/PVD baffles & crown)
    [0.054,  0.066,  0.084,  0.82, 0.40, 0.0075],  # 08 MAT_TUNGSTEN_WEIGHT (DW715 heavy dark-blued tungsten counterweight)
    [0.027,  0.029,  0.033,  0.86, 0.43, 0.0088],  # 09 MAT_PARKER_DARK     (RSH-12 Russian matte charcoal parkerized steel)
    [0.168,  0.172,  0.162,  0.92, 0.33, 0.0068],  # 10 MAT_TITANIUM_BEAD   (RSH-12 bead-blasted titanium-gray QD collar)
    [0.042,  0.048,  0.066,  0.88, 0.34, 0.0055],  # 11 MAT_HEAT_BLUED      (RSH-12 heat-blued heavy blast baffles)
    [0.022,  0.024,  0.028,  0.88, 0.29, 0.0045],  # 12 MAT_HARDWARE_DARK   (Black-oxide hardened hex / Torx fasteners)
    [0.005,  0.0055, 0.0065, 0.22, 0.86, 0.0035],  # 13 MAT_CAVITY_DEEP     (Deep Torx/hex socket cavity)
    [0.030,  0.032,  0.036,  0.84, 0.37, 0.0060],  # 14 MAT_LASER_BED
], dtype=np.float32)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],  # 00
    [0.20, 0.24, 0.32],  # 01 DLC Charcoal
    [0.44, 0.48, 0.56],  # 02 DLC Machined
    [0.92, 0.54, 0.22],  # 03 Bronze TiN
    [0.10, 0.10, 0.12],  # 04 Carbon Recess
    [0.82, 0.85, 0.90],  # 05 Satin Stainless
    [0.96, 0.98, 1.00],  # 06 Mirror Stainless
    [0.16, 0.28, 0.48],  # 07 Blued PVD
    [0.24, 0.34, 0.52],  # 08 Tungsten Weight
    [0.18, 0.20, 0.22],  # 09 Parker Dark
    [0.64, 0.65, 0.60],  # 10 Titanium Bead
    [0.26, 0.32, 0.56],  # 11 Heat Blued
    [0.14, 0.14, 0.18],  # 12 Hardware
    [0.05, 0.05, 0.05],  # 13 Cavity
    [0.30, 0.34, 0.40],  # 14 Laser Bed
], dtype=np.float32)


def load_font(sz, bold=True):
    for p in ("C:/Windows/Fonts/bahnschrift.ttf",
              "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
              "C:/Windows/Fonts/consolab.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def raster_label_mask(size_wh, draw_fn):
    im = Image.new("L", size_wh, 0)
    draw_fn(ImageDraw.Draw(im), size_wh[0], size_wh[1])
    return np.asarray(im, dtype=np.float32) / 255.0


def build_all_laser_masks():
    masks = {}
    # 1) SI-2011C lower cheek: "SI-2011C" + caution triangle "HOT"
    def d_si(dr, w, h):
        dr.text((70, 125), "SI-2011C", fill=255, font=load_font(185, True))
        # Caution triangle + HOT on muzzle-forward side
        cx, cy = 1650, 165
        pts = [(cx, cy - 82), (cx - 88, cy + 68), (cx + 88, cy + 68)]
        dr.polygon(pts, outline=255, width=16)
        dr.text((cx - 72, cy + 88), "HOT", fill=245, font=load_font(82, True))
    masks["si2011c"] = raster_label_mask((1920, 420), d_si)

    # 2) DW-357B rear cheek: "DW-357B" / ".357 MAG"
    def d_357b(dr, w, h):
        dr.text((60, 45),  "DW-357B", fill=255, font=load_font(150, True))
        dr.text((195, 220), ".357",   fill=240, font=load_font(118, False))
    masks["dw357b"] = raster_label_mask((1024, 380), d_357b)

    # 3) DW-357C lower flank: "DW-357C"
    def d_357c(dr, w, h):
        dr.text((80, 62), "DW-357C", fill=255, font=load_font(150, True))
    masks["dw357c"] = raster_label_mask((1024, 260), d_357c)

    # 4) DW-357W stainless cheek: "DW-357W" / "MATCH"
    def d_357w(dr, w, h):
        dr.text((64, 36),  "DW-357W", fill=255, font=load_font(150, True))
        dr.text((220, 212), "MATCH",  fill=238, font=load_font(104, False))
    masks["dw357w"] = raster_label_mask((1024, 360), d_357w)

    # 5) RSH-B12 upper side beam: "12.7x55 // RSH-B12"
    def d_rb12(dr, w, h):
        dr.text((70, 56), "12.7×55 // RSH-B12", fill=255, font=load_font(148, True))
    masks["rshb12"] = raster_label_mask((1920, 280), d_rb12)

    # 6) RSH-S12 mid side panel: "12.7x55 // RSH-S12"
    def d_rs12(dr, w, h):
        dr.text((70, 56), "12.7×55 // RSH-S12", fill=255, font=load_font(148, True))
    masks["rshs12"] = raster_label_mask((1920, 280), d_rs12)
    return masks


LASER_MASKS = build_all_laser_masks()


def sample_flank_laser(pos_bl, wn_y, valid_mask, mask_2d, x0, x1, z0, z1, y_min_abs, y_max_abs, flip_read_port=True):
    """Project crisp 2D laser stencil onto BOTH Port (+Y_bl) & Starboard (-Y_bl) flat vertical cheeks!
    When viewing Port (+Y_bl) from outside looking toward -Y, left->right is +X -> -X (muzzle on left!).
    When viewing Starboard (-Y_bl) from outside looking toward +Y, left->right is -X -> +X (muzzle on right!).
    """
    px = pos_bl[:, :, 0]
    py = pos_bl[:, :, 1]
    pz = pos_bl[:, :, 2]
    mh, mw = mask_2d.shape
    out = np.zeros(pos_bl.shape[:2], dtype=np.float32)

    for side in (+1.0, -1.0):
        sel = (
            valid_mask
            & ((wn_y * side) > 0.78)
            & ((py * side) >= y_min_abs) & ((py * side) <= y_max_abs)
            & (px >= x0) & (px <= x1)
            & (pz >= z0) & (pz <= z1)
        )
        if not np.any(sel):
            continue
        if side > 0:
            u = (x1 - px[sel]) / (x1 - x0) if flip_read_port else (px[sel] - x0) / (x1 - x0)
        else:
            u = (px[sel] - x0) / (x1 - x0) if flip_read_port else (x1 - px[sel]) / (x1 - x0)
        v = (z1 - pz[sel]) / (z1 - z0)
        ix = np.clip((u * (mw - 1)).astype(np.int32), 0, mw - 1)
        iy = np.clip((v * (mh - 1)).astype(np.int32), 0, mh - 1)
        out[sel] = np.maximum(out[sel], mask_2d[iy, ix])
    return out


def apply_laser_and_finish(set_key, S, M, O_idx, obj_names, ao_full, convex, rgb, rough, metal, micro_h, fine_n, mid_n):
    pos = S[:, :, 0:3]
    wn_y = S[:, :, 4]
    px, py, pz = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]

    # A) Authentic Directional Surface Anisotropy
    # 1) Brushed Stainless longitudinal micro-brush along X (DW715 stainless)
    is_ss = (M == 5)
    if np.any(is_ss):
        brush = (np.sin(pz * 34.0 + py * 34.0 + mid_n * 0.45) * 0.55
                 + np.sin(pz * 78.0 - py * 52.0 + fine_n * 0.35) * 0.45).astype(np.float32)
        rgb[is_ss] *= (1.0 + brush[is_ss] * 0.045)[:, None]
        rough[is_ss] += brush[is_ss] * 0.028
        micro_h[is_ss] += brush[is_ss] * np.float32(0.0055)

    # 2) Concentric lathe turning rings on Bronze TiN crown & circular collars (M == 3)
    is_brz = (M == 3)
    if np.any(is_brz):
        rad = np.hypot(py, pz)
        lathe = np.sin(rad * 48.0 + px * 16.0).astype(np.float32)
        rgb[is_brz] *= (1.0 + lathe[is_brz] * 0.035)[:, None]
        rough[is_brz] += lathe[is_brz] * 0.020
        micro_h[is_brz] += lathe[is_brz] * np.float32(0.0045)

    # 3) Subtle muzzle-exit carbon soot gradient near bore exit & blast ports (authentic firearm realism!)
    is_port = np.isin(M, [4, 7, 11])
    if np.any(is_port):
        soot = np.clip((0.78 - ao_full) * 1.15, 0.0, 0.65)
        rgb[is_port] *= (1.0 - soot[is_port] * 0.35)[:, None]
        rough[is_port] += soot[is_port] * 0.14

    # B) World-Space 4K Crisp Laser Markings (ZERO floating decals!)
    def paint_etch(etch_mask, etch_rgb, etch_rgh=0.40, etch_met=0.28, depth_h=0.014, dark_etch=False):
        if not np.any(etch_mask > 0.02):
            return
        e = np.clip(etch_mask * 0.90, 0.0, 1.0)
        rgb[:] = rgb * (1.0 - e[:, :, None]) + np.array(etch_rgb, dtype=np.float32) * e[:, :, None]
        rough[:] = rough * (1.0 - e * 0.55) + etch_rgh * (e * 0.55)
        metal[:] = metal * (1.0 - e * 0.55) + etch_met * (e * 0.55)
        micro_h[:] = micro_h - e * np.float32(depth_h)

    if set_key == "si2011c":
        em = sample_flank_laser(pos, wn_y, (M == 1) | (M == 2), LASER_MASKS["si2011c"],
                                x0=15.0, x1=41.5, z0=-11.8, z1=-6.0, y_min_abs=10.8, y_max_abs=12.4)
        paint_etch(em, [0.36, 0.38, 0.41], etch_rgh=0.42, etch_met=0.35, depth_h=0.015)

    elif set_key == "dw715_family":
        # Separate object index sets for DW357B, DW357C, DW357W so coordinates never bleed!
        idx_b = [i for i, n in enumerate(obj_names) if n.startswith("DW357B_")]
        idx_c = [i for i, n in enumerate(obj_names) if n.startswith("DW357C_")]
        idx_w = [i for i, n in enumerate(obj_names) if n.startswith("DW357W_")]

        mb = np.isin(O_idx, idx_b) & (M == 5)
        eb = sample_flank_laser(pos, wn_y, mb, LASER_MASKS["dw357b"],
                                x0=5.8, x1=14.0, z0=-3.4, z1=3.6, y_min_abs=8.6, y_max_abs=10.5)
        paint_etch(eb, [0.055, 0.060, 0.068], etch_rgh=0.52, etch_met=0.35, depth_h=0.014, dark_etch=True)

        mc = np.isin(O_idx, idx_c) & (M == 5)
        ec = sample_flank_laser(pos, wn_y, mc, LASER_MASKS["dw357c"],
                                x0=6.4, x1=16.0, z0=-5.5, z1=-2.2, y_min_abs=7.6, y_max_abs=9.6)
        paint_etch(ec, [0.055, 0.060, 0.068], etch_rgh=0.52, etch_met=0.35, depth_h=0.014, dark_etch=True)

        mw = np.isin(O_idx, idx_w) & (M == 5)
        ew = sample_flank_laser(pos, wn_y, mw, LASER_MASKS["dw357w"],
                                x0=-25.5, x1=-11.5, z0=1.2, z1=7.2, y_min_abs=8.6, y_max_abs=10.5)
        paint_etch(ew, [0.055, 0.060, 0.068], etch_rgh=0.52, etch_met=0.35, depth_h=0.014, dark_etch=True)

    elif set_key == "rshb12":
        em = sample_flank_laser(pos, wn_y, (M == 9), LASER_MASKS["rshb12"],
                                x0=16.0, x1=62.0, z0=35.5, z1=41.2, y_min_abs=17.2, y_max_abs=19.8)
        paint_etch(em, [0.46, 0.48, 0.50], etch_rgh=0.44, etch_met=0.25, depth_h=0.016)

    elif set_key == "rshs12":
        em = sample_flank_laser(pos, wn_y, (M == 9), LASER_MASKS["rshs12"],
                                x0=48.0, x1=136.0, z0=3.5, z1=15.5, y_min_abs=17.4, y_max_abs=19.8)
        paint_etch(em, [0.46, 0.48, 0.50], etch_rgh=0.44, etch_met=0.25, depth_h=0.016)

    return rgb, rough, metal, micro_h


def write_png(out_dir, prefix, name, arr, bits=8):
    vmax = 65535 if bits == 16 else 255
    out = (np.clip(arr, 0.0, 1.0) * vmax + 0.5).astype("uint16" if bits == 16 else "uint8")
    if out.ndim == 3:
        out = out[:, :, ::-1]
    loc = Path(out_dir) / f"T_{prefix}_{name}_4K.png"
    if not cv2.imwrite(str(loc), np.ascontiguousarray(out[::-1]), [cv2.IMWRITE_PNG_COMPRESSION, 4]):
        raise OSError(loc)
    return loc


def run_mikk(work_dir):
    cmd = [BL, "--background", "--factory-startup", "--python", str(LMG_TOOLS / "lmg201_v3_mikk.py"), "--", str(work_dir)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1200:], r.stderr[-1200:])
        raise RuntimeError(f"MikkTSpace failed on {work_dir}")
    for line in r.stdout.splitlines():
        if "MIKK_OK" in line:
            print(" ", line, flush=True)


def export_ue_bins(set_key, work_dir, out_mesh_dir, slot_name, exports):
    """Export one or multiple UE-cm `.bin` meshes from low.npz + mikk.npz + uv.npy."""
    L = dict(np.load(work_dir / "low.npz"))
    B = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy").astype(np.float32)
    low_meta = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))

    out_mesh_dir.mkdir(parents=True, exist_ok=True)
    reports = {}
    for bin_name, prefix_filter in exports:
        if prefix_filter is None:
            keep_tri = np.ones(len(L["f"]), dtype=bool)
        else:
            keep_oids = [idx for idx, r in enumerate(low_meta) if r["name"].startswith(prefix_filter)]
            keep_tri = np.isin(L["i"], keep_oids)

        tris_sub = L["f"][keep_tri].astype(np.int32)
        n_sub    = B["n"][keep_tri].astype(np.float64)
        uv_sub   = UV[keep_tri].copy()

        # Compact vertex array per exported StaticMesh
        # NOTE: Blender RH (CCW) -> UE LH (CW) via Y -> -Y reflection preserves outward front-facing winding WITHOUT flipping tris!
        used_v, inv_v = np.unique(tris_sub.ravel(), return_inverse=True)
        co_ue = (L["p"][used_v].astype(np.float64) * np.array([0.1, -0.1, 0.1])).astype(np.float32)
        tris_c = inv_v.reshape(-1, 3).astype(np.int32)
        n_ue = n_sub * np.array([1.0, -1.0, 1.0])
        n_ue = (n_ue / np.maximum(np.linalg.norm(n_ue, axis=2, keepdims=True), 1e-8)).astype(np.float32)
        uv0 = uv_sub.copy()
        uv0[:, :, 1] = 1.0 - uv0[:, :, 1]

        # Deduplicate degenerate/duplicate tris safely
        _, inv_d, cnts = np.unique(np.sort(tris_c, axis=1), axis=0, return_inverse=True, return_counts=True)
        ok = (cnts[inv_d] == 1) & (tris_c[:, 0] != tris_c[:, 1]) & (tris_c[:, 1] != tris_c[:, 2]) & (tris_c[:, 2] != tris_c[:, 0])
        tris_c = tris_c[ok]
        n_ue   = n_ue[ok]
        uv0    = uv0[ok]
        mat_ids = np.zeros(len(tris_c), dtype=np.int32)

        head = {
            "name": bin_name,
            "file": f"{bin_name}.bin",
            "slots": [slot_name],
            "vertices": int(len(co_ue)),
            "triangles": int(len(tris_c)),
            "uv_sets": 2,
            "bbox_min_cm": [round(float(x), 4) for x in co_ue.min(axis=0)],
            "bbox_max_cm": [round(float(x), 4) for x in co_ue.max(axis=0)],
        }
        for bp in (work_dir / f"{bin_name}.bin", out_mesh_dir / f"{bin_name}.bin"):
            with bp.open("wb") as fp:
                fp.write((json.dumps(head) + "\n").encode("utf-8"))
                co_ue.tofile(fp)
                tris_c.tofile(fp)
                n_ue.tofile(fp)
                uv0.tofile(fp)
                uv0.tofile(fp)
                mat_ids.tofile(fp)
        print(f"  EXPORTED_BIN {bin_name}.bin verts={head['vertices']} tris={head['triangles']} bbox={head['bbox_min_cm']}..{head['bbox_max_cm']}", flush=True)
        reports[bin_name] = head
    return reports


def bake_set(set_key, prefix, slot_name, exports, ao_dist=14.0, seed=261226):
    t0 = time.time()
    work_dir = WORK_ROOT / set_key
    prod_dir = PROD_ROOT / set_key
    tex_dir  = prod_dir / "Textures"
    mesh_dir = prod_dir / "Meshes"
    for d in (tex_dir, mesh_dir):
        d.mkdir(parents=True, exist_ok=True)

    shutil.copy2(work_dir / "low_meta.json",  work_dir / "low.json")
    shutil.copy2(work_dir / "high_meta.json", work_dir / "high.json")

    uv_proof = REV_ROOT / f"UV_{prefix}_4K.png"
    uv_info = unwrap_and_pack_npz(work_dir, prefix, gap=7, proof_png=uv_proof, use_nest=True)

    im = Image.open(uv_proof).convert("RGB")
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, im.width, 46], fill=(16, 18, 22))
    fill = uv_info.get("util_pct", uv_info.get("util", 0.0))
    rate = uv_info.get("rate_px_mm", uv_info.get("rate", uv_info.get("texel_px_mm", 0.0)))
    title = f"{prefix} UV0 | 4096x4096 | Fill: {fill:.2f}% | Texel: {rate:.2f} px/mm" if rate else f"{prefix} UV0 | 4096x4096 | Fill: {fill:.2f}%"
    dr.text((18, 10), title, fill=(232, 224, 206), font=load_font(24))
    im.save(uv_proof)

    run_mikk(work_dir)

    N = 4096
    L = dict(np.load(work_dir / "low.npz"))
    B = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy")
    low_meta  = json.loads((work_dir / "low.json").read_text(encoding="utf-8"))
    H = dict(np.load(work_dir / "high.npz"))
    high_meta = json.loads((work_dir / "high.json").read_text(encoding="utf-8"))
    high_by_name = {rec["name"]: idx for idx, rec in enumerate(high_meta)}
    obj_names = [rec["name"] for rec in low_meta]

    print(f"\n=== EMBREE 4 FULL 10-MAP 4K PBR BAKE [{prefix}] ({N}x{N}) ===", flush=True)
    # For dw715_family (3 independent muzzles sharing 1 atlas), build separate AO scenes per part_group
    # so DW-357B, DW-357C, and DW-357W do NOT shadow each other at overlapping X coordinates!
    groups_map = {}
    for idx, rec in enumerate(high_meta):
        g = rec.get("part_group", "all")
        groups_map.setdefault(g, []).append(idx)
    ao_scenes = {}
    for g, h_idxs in groups_map.items():
        ch = np.flatnonzero(np.isin(H["i"], h_idxs))
        ao_scenes[g] = make_embree_scene(H["p"], H["f"], ch)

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
        cage = float(rec.get("cage", 0.55))
        depth = float(rec.get("depth", 2.20))
        h_ids = [high_by_name[name]] if name in high_by_name else []
        chosen = np.flatnonzero(np.isin(H["i"], h_ids)) if h_ids else np.empty(0, dtype=np.int32)
        part_sc, _pm = make_embree_scene(H["p"], H["f"], chosen) if len(chosen) else (None, None)

        for a in range(lo_i, hi_i, 240000):
            q = slice(a, min(a + 240000, hi_i))
            fi = fid[q]
            u_b, v_b = ab_flat[q].T
            pos = mix3(L["p"][L["f"]], fi, u_b, v_b)
            normal = unit(mix3(B["n"], fi, u_b, v_b))
            t = mix3(B["t"], fi, u_b, v_b)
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

    print(f"  [{prefix}] High->Low raycast done ({time.time()-t0:.1f}s)", flush=True)

    # 20-sample stratified cosine-hemisphere Embree 4 AO (per part_group so family atlas parts never self-occlude!)
    ao_samples = 20
    rng_ao = np.random.default_rng(seed)
    full = (ids >= 0)
    base_idx = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :]
    for d_off in (1, N, N + 1):
        cand = np.arange(0, N, 2)[:, None] * N + np.arange(0, N, 2)[None, :] + d_off
        base_idx = np.where((~full.ravel()[base_idx]) & full.ravel()[cand], cand, base_idx)
    valid_half = np.flatnonzero(full.ravel()[base_idx.ravel()])
    ao_half = np.zeros(base_idx.size, dtype="f")

    oi_to_group = [rec.get("part_group", "all") for rec in low_meta]
    half_px = base_idx.ravel()[valid_half]
    half_oi = buf[half_px, 11].astype(np.int32)
    for g_name, (g_sc, _gm) in ao_scenes.items():
        g_oids = [i for i, gn in enumerate(oi_to_group) if gn == g_name]
        g_mask = np.isin(half_oi, g_oids)
        g_valid = valid_half[g_mask]
        for a in range(0, len(g_valid), 160000):
            grp = g_valid[a:a + 160000]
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
                dist = g_sc.run(ori, vec(dirs), query="DISTANCE")
                hits_acc += (np.maximum(0.0, 1.0 - np.maximum(0.0, dist) / ao_dist) ** 1.35) * (dist > 0)
            ao_half[grp] = 1.0 - 0.78 * hits_acc / ao_samples

    ao_2d = ao_half.reshape(base_idx.shape)
    w_ao = (ao_2d > 0).astype("f")
    ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
    ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
    print(f"  [{prefix}] 20-sample Embree AO done ({time.time()-t0:.1f}s)", flush=True)

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    O_idx = S[:, :, 11].astype(np.int32)
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    rng = np.random.default_rng(seed + 109)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    fine_n = blur(raw, 0.50)
    mid_n  = blur(raw, 1.40) * 3.0
    coarse_n = blur(rng.standard_normal((N, N), dtype=np.float32), 3.6) * 4.5
    lobes = np.clip(0.55 * fine_n + 0.50 * mid_n + 0.22 * coarse_n, -2.5, 2.5)

    macro_oil = cv2.resize(rng.standard_normal((48, 48), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil += 0.55 * cv2.resize(rng.standard_normal((128, 128), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil = np.clip(macro_oil * 0.40, -1.0, 1.0)

    # World-space curvature from High-Poly normals (edge wear & cavity grime!)
    wn_pad = S[:, :, 3:6][ij]
    valid_inner = cv2.erode(valid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    gx_n = cv2.Sobel(wn_pad, cv2.CV_32F, 1, 0, ksize=3, scale=0.25)
    gy_n = cv2.Sobel(wn_pad, cv2.CV_32F, 0, 1, ksize=3, scale=0.25)
    grad_mag = np.sqrt(np.sum(gx_n * gx_n + gy_n * gy_n, axis=2)) * valid_inner.astype(np.float32)
    tilt = np.clip((1.0 - S[:, :, 8]) * 3.0, 0.0, 1.0)
    convex = np.clip((np.maximum(tilt * 0.72, np.clip(grad_mag * 1.35, 0.0, 1.0))) * np.clip((ao_full - 0.50) / 0.34, 0.0, 1.0), 0.0, 1.0)
    cavity = np.clip((0.72 - ao_full) / 0.54, 0.0, 1.0)
    curv_map = np.clip(0.50 + 0.48 * convex - 0.46 * cavity, 0.0, 1.0)

    rgb    = PALETTE[M, :3].copy()
    metal  = PALETTE[M, 3].copy()
    rough  = PALETTE[M, 4].copy()
    height = S[:, :, 9].copy()
    normal = S[:, :, 6:9].copy()
    micro_amp = PALETTE[M, 5]

    tool = (np.sin(S[:, :, 0] * 12.0 + S[:, :, 1] * 4.5 + mid_n * 0.20) * 0.65
            + np.sin(S[:, :, 2] * 14.0 + S[:, :, 0] * 2.5) * 0.35).astype(np.float32)
    micro_h = ((fine_n * 0.55 + mid_n * 0.45) * 0.42 + tool * 0.25) * micro_amp

    # Subtle realistic gunsmith handling patina + CNC chamfer edge sheen + recessed cavity grime
    wear_break = np.clip(0.45 + 0.42 * (lobes * 0.38 + 0.5) + 0.25 * macro_oil, 0.0, 1.0)
    is_dark_coat = np.isin(M, [1, 2, 7, 8, 9, 10, 11, 12])
    edge_wear = np.clip(convex * wear_break * is_dark_coat, 0.0, 1.0)

    rgb *= (1.0 + 0.022 * np.clip(fine_n * 0.6 + mid_n * 0.4, -1.8, 1.8) + tool * 0.012 + macro_oil * 0.028)[:, :, None]
    rgb += edge_wear[:, :, None] * np.array([0.032, 0.034, 0.038], dtype=np.float32)
    grime = np.clip((0.55 - ao_full) / 0.44, 0.0, 1.0)
    rgb *= (1.0 - grime * 0.34)[:, :, None]

    rough += (lobes * 0.022 + tool * 0.010 + macro_oil * 0.036)
    rough -= edge_wear * 0.095
    rough += grime * 0.13
    metal += edge_wear * 0.045
    metal -= grime * 0.06

    rgb, rough, metal, micro_h = apply_laser_and_finish(
        set_key, S, M, O_idx, obj_names, ao_full, convex, rgb, rough, metal, micro_h, fine_n, mid_n
    )

    height_pad = (height + micro_h)[ij]
    ao_pad     = np.clip(ao_full[ij], 0.20, 1.0)
    rough_pad  = np.clip(blur(rough[ij], 0.30), 0.09, 0.94)
    metal_pad  = np.clip(blur(metal[ij], 0.30), 0.00, 0.99)
    curv_pad   = np.clip(blur(curv_map[ij], 0.35), 0.0, 1.0)
    bc_pad     = srgb(blur(rgb[ij], 0.30))
    id_pad     = ID_COLORS[np.clip(M[ij], 0, len(ID_COLORS) - 1)]

    nrm_pad = normal[ij].copy()
    gh = blur(micro_h[ij].astype("f"), 0.45)
    nrm_pad[:, :, 0] -= cv2.Sobel(gh, cv2.CV_32F, 1, 0, ksize=3, scale=2.15)
    nrm_pad[:, :, 1] -= cv2.Sobel(gh, cv2.CV_32F, 0, 1, ksize=3, scale=2.15)
    nrm_pad = blur(nrm_pad, 0.26)
    nrm_pad /= np.maximum(np.linalg.norm(nrm_pad, axis=2, keepdims=True), 1e-4)

    write_png(tex_dir, prefix, "BaseColor",  bc_pad, bits=8)
    write_png(tex_dir, prefix, "NormalGL",   nrm_pad * 0.5 + 0.5, bits=8)
    nrm_dx = nrm_pad.copy(); nrm_dx[:, :, 1] *= -1.0
    write_png(tex_dir, prefix, "NormalDX",   nrm_dx * 0.5 + 0.5, bits=8)
    write_png(tex_dir, prefix, "Roughness",  rough_pad, bits=8)
    write_png(tex_dir, prefix, "Metallic",   metal_pad, bits=8)
    write_png(tex_dir, prefix, "AO",         ao_pad, bits=8)
    write_png(tex_dir, prefix, "Height16",   0.50 + height_pad / 3.20, bits=16)
    write_png(tex_dir, prefix, "Curvature",  curv_pad, bits=8)
    write_png(tex_dir, prefix, "MaterialID", id_pad, bits=8)
    write_png(tex_dir, prefix, "ORM",        np.stack([ao_pad, rough_pad, metal_pad], axis=2), bits=8)

    bins = export_ue_bins(set_key, work_dir, mesh_dir, slot_name, exports)

    dt = time.time() - t0
    stats = {
        "set_key": set_key, "prefix": prefix, "res": N, "seconds": round(dt, 1),
        "srgb_mean": round(float(bc_pad[valid].mean() * 255), 1),
        "ao_mean":   round(float(ao_pad[valid].mean()), 3),
        "rgh_mean":  round(float(rough_pad[valid].mean()), 3),
        "met_mean":  round(float(metal_pad[valid].mean()), 3),
        "uv": uv_info, "bins": bins,
    }
    (prod_dir / "pbr_bake_manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    (work_dir / "pbr_bake_manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"BAKE_SET_DONE [{prefix}] in {dt:.1f}s | sRGB={stats['srgb_mean']} AO={stats['ao_mean']} Rgh={stats['rgh_mean']} Met={stats['met_mean']}", flush=True)
    return stats


SETS = {
    "si2011c": ("SI2011C", "MI_SI2011C_V2", [("SM_PitViper2011_SICompensator", None)], 14.0, 26101),
    "dw715_family": ("DW715_Muzzles", "MI_DW715_Muzzles_V2", [
        ("SM_dw715_muzzle_brake",          "DW357B_"),
        ("SM_dw715_compact_compensator",   "DW357C_"),
        ("SM_dw715_target_muzzle_weight",  "DW357W_"),
    ], 12.0, 26202),
    "rshb12": ("RSHB12", "MI_RSHB12_V2", [("SM_RSH12_MuzzleBrake", None)], 22.0, 26303),
    "rshs12": ("RSHS12", "MI_RSHS12_V2", [("SM_RSH12_CubeSuppressor_Long", None)], 26.0, 26404),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="all", choices=["all", *SETS.keys()])
    args = ap.parse_args()
    keys = list(SETS.keys()) if args.only == "all" else [args.only]
    for k in keys:
        prefix, slot_name, exports, ao_d, sd = SETS[k]
        bake_set(k, prefix, slot_name, exports, ao_dist=ao_d, seed=sd)


if __name__ == "__main__":
    main()
