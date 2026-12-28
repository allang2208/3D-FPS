r"""Step 2 — Deterministic MaxRects 4K UV0 + MikkTSpace + Full 10-Map 4K Embree 4 PBR Baker
+ World-Space Bilateral Laser Nomenclature + Exact UE-cm GeometryScript `.bin` Export for `KRS-338H` (`SM_SniperHeavySuppressor`).

Produces:
  - 10 x 4K Archive PBR Maps (4096x4096): BaseColor, ORM, NormalDX, NormalGL, Roughness, Metallic, AO, Height16, Curvature, MaterialID
    under F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperHeavySuppressor_20261227\Model_R1\Textures\
  - Exact UE-cm GeometryScript `.bin` mesh with sockets (MountFace, Muzzle=31.7cm, AimGuide=41.7cm)
    under F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperHeavySuppressor_20261227\Model_R1\Meshes\SM_SniperHeavySuppressor.bin
  - Zero-overlap 4K UV0 proof board under F:\FPSGAMEData\ArtReviews\Weapons\SniperHeavySuppressor_20261227\UV_SHS338_4K.png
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
WORK_DIR  = Path(r"D:\FPS3D\FPSGAME\Work\SniperHeavySuppressor_20261227")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperHeavySuppressor_20261227\Model_R1")
TEX_DIR   = PROD_ROOT / "Textures"
MESH_DIR  = PROD_ROOT / "Meshes"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\SniperHeavySuppressor_20261227")
for d in (TEX_DIR, MESH_DIR, REV_ROOT):
    d.mkdir(parents=True, exist_ok=True)

# 9-ID UE 5.8 ACES-Calibrated Heavy Precision Sniper Suppressor Metal Palette
# Calibrated so matte obsidian DLC reads rich velvety matte charcoal-black (NEVER washed-out silver!)
# while machined gunmetal ribs, bead-blasted titanium QD collar & burnt-Inconel core pop with crisp metallic hierarchy!
# [linR, linG, linB, Metallic, Roughness, MicroGrainAmp]
PALETTE = np.array([
    [0.000,  0.000,  0.000,  0.00, 0.50, 0.0000],  # 00 unused
    [0.020,  0.022,  0.025,  0.42, 0.50, 0.0080],  # 01 MAT_DLC_CHARCOAL  (Velvety matte obsidian-black DLC/Cerakote Ti tube)
    [0.044,  0.048,  0.055,  0.84, 0.34, 0.0058],  # 02 MAT_GUNMETAL_CNC  (Machined dark tactical gunmetal shroud, ribs & crown)
    [0.142,  0.146,  0.140,  0.90, 0.34, 0.0066],  # 03 MAT_TI_BEAD_GRAY  (Bead-blasted tactical titanium-gray QD collar & hex nut)
    [0.345,  0.212,  0.114,  0.93, 0.25, 0.0046],  # 04 MAT_HEAT_INCONEL  (Heat-tempered bronze-to-violet titanium/Inconel blast core)
    [0.018,  0.020,  0.024,  0.86, 0.30, 0.0048],  # 05 MAT_HARDWARE_BLK  (Black-oxide hardened steel QD latch & Torx screws)
    [0.008,  0.009,  0.011,  0.38, 0.78, 0.0090],  # 06 MAT_CARBON_BORE   (Fouled carbon-blued bore, baffles & flash bleed vents)
    [0.004,  0.0045, 0.0055, 0.20, 0.88, 0.0035],  # 07 MAT_CAVITY_DEEP   (Deep Torx socket & wrench-pin shadow cavity)
    [0.017,  0.019,  0.022,  0.38, 0.48, 0.0052],  # 08 MAT_CHEEK_PAD     (Milled matte obsidian DLC laser nomenclature pad)
], dtype=np.float32)

ID_COLORS = np.array([
    [0.00, 0.00, 0.00],  # 00
    [0.18, 0.20, 0.25],  # 01 DLC Charcoal
    [0.42, 0.46, 0.54],  # 02 Gunmetal CNC
    [0.68, 0.69, 0.66],  # 03 Titanium Bead Gray
    [0.88, 0.52, 0.24],  # 04 Heat-Tempered Inconel
    [0.12, 0.14, 0.18],  # 05 Hardware Black
    [0.08, 0.08, 0.10],  # 06 Carbon Bore
    [0.04, 0.04, 0.05],  # 07 Cavity Deep
    [0.24, 0.30, 0.42],  # 08 Cheek Laser Pad
], dtype=np.float32)


def load_font(sz, bold=True):
    for p in ("C:/Windows/Fonts/bahnschrift.ttf",
              "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
              "C:/Windows/Fonts/consolab.ttf"):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def build_laser_masks():
    """3 crisp bay-framed laser stencils (zero intersection with mid-tube stiffening ribs!).
    On Port (+Y_bl, muzzle on LEFT in Gunsmith icon): Bay 3 (front/left) -> Bay 2 (center) -> Bay 1 (rear/right).
    """
    def make_panel(w, h, fn):
        im = Image.new("L", (w, h), 0)
        fn(ImageDraw.Draw(im), w, h)
        return np.asarray(im, dtype=np.float32) / 255.0

    # Bay 3 (front bay X=208.5..244.5 -> 36mm x 12mm -> aspect 3:1): "KRS-338H" / "HEAVY MAGNUM"
    def d_bay3(dr, w, h):
        dr.rectangle([28, 16, w - 28, 23], fill=175)
        dr.rectangle([28, h - 23, w - 28, h - 16], fill=175)
        dr.text((48, 36),  "KRS-338H",     fill=255, font=load_font(126, True))
        dr.text((54, 178), "HEAVY MAGNUM", fill=225, font=load_font(62, False))
    m_bay3 = make_panel(840, 280, d_bay3)

    # Bay 2 (center bay X=163.5..192.5 -> 29mm x 12mm -> aspect 2.42:1): "7.62 / .338" / "DLC · TI-64"
    def d_bay2(dr, w, h):
        dr.rectangle([26, 16, w - 26, 23], fill=175)
        dr.rectangle([26, h - 23, w - 26, h - 16], fill=175)
        dr.text((40, 38),  "7.62 · .338",  fill=255, font=load_font(112, True))
        dr.text((54, 178), "DLC // TI-64", fill=225, font=load_font(62, False))
    m_bay2 = make_panel(680, 280, d_bay2)

    # Bay 1 (rear bay X=125.0..147.5 -> 22.5mm x 12mm -> aspect 1.88:1): Caution triangle + "HOT" + "SN 0419"
    def d_bay1(dr, w, h):
        dr.rectangle([24, 16, w - 24, 23], fill=175)
        dr.rectangle([24, h - 23, w - 24, h - 16], fill=175)
        cx, cy = 128, 134
        pts = [(cx, cy - 66), (cx - 72, cy + 54), (cx + 72, cy + 54)]
        dr.polygon(pts, outline=250, width=12)
        dr.text((cx - 15, cy - 38), "!", fill=250, font=load_font(70, True))
        dr.text((236, 46),  "HOT",     fill=255, font=load_font(102, True))
        dr.text((236, 166), "SN 0419", fill=220, font=load_font(60, False))
    m_bay1 = make_panel(530, 280, d_bay1)

    # Top-spine QD collar TDC alignment chevron & "LOCK" mark
    def d_top(dr, w, h):
        dr.polygon([(210, 44), (138, 172), (282, 172)], fill=245)
        dr.text((76, 226), "LOCK", fill=240, font=load_font(106, True))
    m_top = make_panel(420, 420, d_top)

    return m_bay1, m_bay2, m_bay3, m_top


def sample_flank_laser(pos_bl, wn_y, valid_mask, mask_2d, x0, x1, z0, z1, y_min_abs, y_max_abs):
    """Project crisp 2D laser stencil onto BOTH Port (+Y_bl) & Starboard (-Y_bl) flat milled cheek pads!
    Viewing Port (+Y_bl) from outside looking -Y: left->right is +X -> -X (muzzle on left, matching Gunsmith icon!).
    Viewing Starboard (-Y_bl) from outside looking +Y: left->right is -X -> +X (muzzle on right!).
    """
    px, py, pz = pos_bl[:, :, 0], pos_bl[:, :, 1], pos_bl[:, :, 2]
    mh, mw = mask_2d.shape
    out = np.zeros(pos_bl.shape[:2], dtype=np.float32)
    for side in (+1.0, -1.0):
        sel = (
            valid_mask
            & ((wn_y * side) > 0.80)
            & ((py * side) >= y_min_abs) & ((py * side) <= y_max_abs)
            & (px >= x0) & (px <= x1)
            & (pz >= z0) & (pz <= z1)
        )
        if not np.any(sel):
            continue
        u = (x1 - px[sel]) / (x1 - x0) if side > 0 else (px[sel] - x0) / (x1 - x0)
        v = (z1 - pz[sel]) / (z1 - z0)
        ix = np.clip((u * (mw - 1)).astype(np.int32), 0, mw - 1)
        iy = np.clip((v * (mh - 1)).astype(np.int32), 0, mh - 1)
        out[sel] = np.maximum(out[sel], mask_2d[iy, ix])
    return out


def apply_custom_finish_and_laser(S, M, ao_full, rgb, rough, metal, micro_h, fine_n, mid_n):
    pos = S[:, :, 0:3]
    px, py, pz = pos[:, :, 0], pos[:, :, 1], pos[:, :, 2]
    wn_y = S[:, :, 4]
    wn_z = S[:, :, 5]
    rad = np.hypot(py, pz)

    # 1) Spatial Heat-Tempering Oxide Gradient on MAT_HEAT_INCONEL (M == 4):
    #    Smooth metallurgical straw-gold -> rich burnt bronze -> subtle heat-blue violet bands!
    is_heat = (M == 4)
    if np.any(is_heat):
        # Normalized heat phase: varies across blast chamber (50..118) and exhaust collar (286..296)
        t_heat = np.where(
            px < 150.0,
            np.clip((px - 52.0) / 66.0, 0.0, 1.0),
            np.clip((px - 286.5) / 9.5, 0.0, 1.0),
        )
        # Add subtle circumferential heat wave variation
        ang = np.arctan2(pz, py)
        t_mod = np.clip(t_heat + 0.08 * np.sin(ang * 3.0 + px * 0.14) + 0.04 * mid_n, 0.0, 1.0)
        # Color ramp (linear RGB): straw-bronze -> deep burnt copper -> violet-blue temper -> dark bronze
        c0 = np.array([0.38, 0.25, 0.11], dtype=np.float32)  # straw titanium
        c1 = np.array([0.34, 0.17, 0.08], dtype=np.float32)  # burnt bronze
        c2 = np.array([0.13, 0.14, 0.30], dtype=np.float32)  # titanium violet-blue heat temper
        c3 = np.array([0.26, 0.16, 0.09], dtype=np.float32)  # warm bronze edge
        tm = t_mod[is_heat]
        col = np.zeros((len(tm), 3), dtype=np.float32)
        s1 = np.clip(tm / 0.42, 0.0, 1.0)
        s2 = np.clip((tm - 0.42) / 0.34, 0.0, 1.0)
        s3 = np.clip((tm - 0.76) / 0.24, 0.0, 1.0)
        col = c0 * (1.0 - s1)[:, None] + c1 * s1[:, None]
        m2 = tm >= 0.42
        col[m2] = c1 * (1.0 - s2[m2])[:, None] + c2 * s2[m2][:, None]
        m3 = tm >= 0.76
        col[m3] = c2 * (1.0 - s3[m3])[:, None] + c3 * s3[m3][:, None]

        # Fine radial CNC lathe turning rings on heat core
        lathe = np.sin(px[is_heat] * 28.0 + rad[is_heat] * 14.0).astype(np.float32)
        rgb[is_heat] = col * (1.0 + 0.05 * lathe)[:, None]
        rough[is_heat] += 0.025 * lathe
        micro_h[is_heat] += lathe * np.float32(0.0042)

    # 2) Fine Concentric CNC Lathe Turning Marks on Gunmetal CNC & Titanium Gray Collars (M == 2, 3)
    is_turned = (M == 2) | (M == 3)
    if np.any(is_turned):
        lathe = (np.sin(px[is_turned] * 34.0 + fine_n[is_turned] * 0.25) * 0.65
                 + np.sin(rad[is_turned] * 42.0) * 0.35).astype(np.float32)
        rgb[is_turned] *= (1.0 + lathe * 0.032)[:, None]
        rough[is_turned] += lathe * 0.020
        micro_h[is_turned] += lathe * np.float32(0.0040)

    # 3) Authentic Muzzle-Exit & Bleed-Port Carbon Soot Fouling near X > 296 mm & Bore Cavity (M == 6)
    is_bore = (M == 6)
    if np.any(is_bore):
        soot = np.clip((0.82 - ao_full[is_bore]) * 1.15, 0.0, 0.65)
        rgb[is_bore] *= (1.0 - soot * 0.38)[:, None]
        rough[is_bore] += soot * 0.15
    # Subtle carbon exhaust halo right around front bleed ports & crown rim (X > 304 mm)
    near_tip = (M == 2) & (px > 304.0) & (ao_full < 0.72)
    if np.any(near_tip):
        halo = np.clip(((px[near_tip] - 304.0) / 13.0) * (0.72 - ao_full[near_tip]) * 1.6, 0.0, 0.55)
        rgb[near_tip] *= (1.0 - halo * 0.45)[:, None]
        rough[near_tip] += halo * 0.16

    # 4) World-Space 4K Crisp Bilateral Bay-Framed Laser Nomenclature (ZERO floating decals!)
    m_bay1, m_bay2, m_bay3, top_mask = build_laser_masks()
    valid_cheek = (M == 8) | (M == 1)
    em_cheek = np.zeros(pos.shape[:2], dtype=np.float32)
    for mask_b, bx0, bx1 in [
        (m_bay1, 125.0, 147.5),
        (m_bay2, 163.5, 192.5),
        (m_bay3, 208.5, 244.5),
    ]:
        em_b = sample_flank_laser(
            pos, wn_y, valid_cheek, mask_b,
            x0=bx0, x1=bx1, z0=-6.0, z1=6.0, y_min_abs=23.6, y_max_abs=25.2,
        )
        em_cheek = np.maximum(em_cheek, em_b)
    if np.any(em_cheek > 0.02):
        e = np.clip(em_cheek * 0.94, 0.0, 1.0)
        # Crisp bright satin laser-etched silver-titanium contrast against dark obsidian DLC cheek pad!
        etch_col = np.array([0.48, 0.50, 0.54], dtype=np.float32)
        rgb[:] = rgb * (1.0 - e[:, :, None]) + etch_col * e[:, :, None]
        rough[:] = rough * (1.0 - e * 0.55) + 0.44 * (e * 0.55)
        metal[:] = metal * (1.0 - e * 0.50) + 0.30 * (e * 0.50)
        micro_h[:] = micro_h - e * np.float32(0.016)

    # Top-spine QD collar indexing mark at 12 o'clock (Z > 24.5 mm, X in [33.5..44.5], |Y| < 5.5)
    sel_top = ((M == 3) | (M == 2)) & (wn_z > 0.80) & (pz > 24.4) & (px >= 33.5) & (px <= 44.5) & (np.abs(py) <= 5.5)
    if np.any(sel_top):
        mh, mw = top_mask.shape
        u = (py[sel_top] + 5.5) / 11.0
        v = (44.5 - px[sel_top]) / 11.0
        ix = np.clip((u * (mw - 1)).astype(np.int32), 0, mw - 1)
        iy = np.clip((v * (mh - 1)).astype(np.int32), 0, mh - 1)
        et = np.clip(top_mask[iy, ix] * 0.85, 0.0, 1.0)
        # Dark laser anneal mark on medium titanium-gray QD collar!
        rgb[sel_top] = rgb[sel_top] * (1.0 - et[:, None]) + np.array([0.028, 0.030, 0.034], dtype=np.float32) * et[:, None]
        rough[sel_top] = rough[sel_top] * (1.0 - et * 0.45) + 0.54 * (et * 0.45)
        micro_h[sel_top] -= et * np.float32(0.013)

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
    cmd = [BL, "--background", "--factory-startup", "--python-exit-code", "1",
           "--python", str(LMG_TOOLS / "lmg201_v3_mikk.py"), "--", str(work_dir)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-1500:], r.stderr[-1500:])
        raise RuntimeError(f"MikkTSpace failed on {work_dir}")
    for line in r.stdout.splitlines():
        if "MIKK_OK" in line:
            print(" ", line, flush=True)


def export_ue_bin(work_dir, out_mesh_dir, bin_name, slot_name):
    L = dict(np.load(work_dir / "low.npz"))
    B = dict(np.load(work_dir / "mikk.npz"))
    UV = np.load(work_dir / "uv.npy").astype(np.float32)

    tris_sub = L["f"].astype(np.int32)
    n_sub    = B["n"].astype(np.float64)
    uv_sub   = UV.copy()

    used_v, inv_v = np.unique(tris_sub.ravel(), return_inverse=True)
    co_ue = (L["p"][used_v].astype(np.float64) * np.array([0.1, -0.1, 0.1])).astype(np.float32)
    tris_c = inv_v.reshape(-1, 3).astype(np.int32)
    n_ue = n_sub * np.array([1.0, -1.0, 1.0])
    n_ue = (n_ue / np.maximum(np.linalg.norm(n_ue, axis=2, keepdims=True), 1e-8)).astype(np.float32)
    uv0 = uv_sub.copy()
    uv0[:, :, 1] = 1.0 - uv0[:, :, 1]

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
        "sockets": {
            "MountFace": [0.0, 0.0, 0.0],
            "Muzzle":    [31.7, 0.0, 0.0],
            "AimGuide":  [41.7, 0.0, 0.0],
        },
    }
    out_mesh_dir.mkdir(parents=True, exist_ok=True)
    for bp in (work_dir / f"{bin_name}.bin", out_mesh_dir / f"{bin_name}.bin"):
        with bp.open("wb") as fp:
            fp.write((json.dumps(head) + "\n").encode("utf-8"))
            co_ue.tofile(fp)
            tris_c.tofile(fp)
            n_ue.tofile(fp)
            uv0.tofile(fp)
            uv0.tofile(fp)
            mat_ids.tofile(fp)
    print(f"EXPORTED_BIN {bin_name}.bin verts={head['vertices']:,} tris={head['triangles']:,} bbox={head['bbox_min_cm']}..{head['bbox_max_cm']}", flush=True)
    return head


def main():
    t0 = time.time()
    prefix = "SHS338"
    slot_name = "MI_SniperHeavySuppressor"
    bin_name  = "SM_SniperHeavySuppressor"

    shutil.copy2(WORK_DIR / "low_meta.json",  WORK_DIR / "low.json")
    shutil.copy2(WORK_DIR / "high_meta.json", WORK_DIR / "high.json")

    # 1. Deterministic MaxRects 4K UV0 Pack
    uv_proof = REV_ROOT / f"UV_{prefix}_4K.png"
    uv_info = unwrap_and_pack_npz(WORK_DIR, prefix, gap=7, proof_png=uv_proof, use_nest=True)

    im = Image.open(uv_proof).convert("RGB")
    dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, im.width, 46], fill=(16, 18, 22))
    fill = uv_info.get("util_pct", uv_info.get("util", 0.0))
    rate = uv_info.get("rate_px_mm", uv_info.get("rate", uv_info.get("texel_px_mm", 0.0)))
    title = f"KRS-338H ({prefix}) UV0 | 4096x4096 | Fill: {fill:.2f}% | Texel: {rate:.2f} px/mm" if rate else f"{prefix} UV0 | 4096x4096 | Fill: {fill:.2f}%"
    dr.text((18, 10), title, fill=(232, 224, 206), font=load_font(24))
    im.save(uv_proof)

    # 2. Exact Blender 5.1 MikkTSpace tangents
    run_mikk(WORK_DIR)

    # 3. Embree 4 High->Low Raycast & 20-Sample Stratified Cosine-Hemisphere AO
    N = 4096
    L = dict(np.load(WORK_DIR / "low.npz"))
    B = dict(np.load(WORK_DIR / "mikk.npz"))
    UV = np.load(WORK_DIR / "uv.npy")
    low_meta  = json.loads((WORK_DIR / "low.json").read_text(encoding="utf-8"))
    H = dict(np.load(WORK_DIR / "high.npz"))
    high_meta = json.loads((WORK_DIR / "high.json").read_text(encoding="utf-8"))
    high_by_name = {rec["name"]: idx for idx, rec in enumerate(high_meta)}

    print(f"\n=== EMBREE 4 FULL 10-MAP 4K PBR BAKE [{prefix}] ({N}x{N}) ===", flush=True)
    all_high_tri = np.arange(len(H["f"]), dtype=np.int32)
    ao_sc, _ao_m = make_embree_scene(H["p"], H["f"], all_high_tri)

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
        cage = float(rec.get("cage", 0.50))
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

    # 20-sample stratified cosine-hemisphere Embree 4 AO (ao_dist = 24 mm for heavy suppressor flutes & blast vents!)
    ao_samples = 20
    ao_dist = 24.0
    rng_ao = np.random.default_rng(261227)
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
            dist = ao_sc.run(ori, vec(dirs), query="DISTANCE")
            hits_acc += (np.maximum(0.0, 1.0 - np.maximum(0.0, dist) / ao_dist) ** 1.35) * (dist > 0)
        ao_half[grp] = 1.0 - 0.80 * hits_acc / ao_samples

    ao_2d = ao_half.reshape(base_idx.shape)
    w_ao = (ao_2d > 0).astype("f")
    ao_2d = cv2.GaussianBlur(ao_2d, (5, 5), 0.72) / np.maximum(1e-5, cv2.GaussianBlur(w_ao, (5, 5), 0.72))
    ao_full = cv2.resize(ao_2d, (N, N), interpolation=cv2.INTER_LINEAR)
    print(f"  [{prefix}] 20-sample Embree AO done ({time.time()-t0:.1f}s)", flush=True)

    S = buf.reshape(N, N, 12)
    M = S[:, :, 10].astype(np.uint8)
    valid = (M != 0)
    ij = tuple(distance_transform_edt(~valid, return_distances=False, return_indices=True))

    rng = np.random.default_rng(261227 + 109)
    raw = rng.standard_normal((N, N), dtype=np.float32)
    fine_n = blur(raw, 0.50)
    mid_n  = blur(raw, 1.40) * 3.0
    coarse_n = blur(rng.standard_normal((N, N), dtype=np.float32), 3.6) * 4.5
    lobes = np.clip(0.55 * fine_n + 0.50 * mid_n + 0.22 * coarse_n, -2.5, 2.5)

    macro_oil = cv2.resize(rng.standard_normal((48, 48), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil += 0.55 * cv2.resize(rng.standard_normal((128, 128), dtype=np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
    macro_oil = np.clip(macro_oil * 0.40, -1.0, 1.0)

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

    # Subtle realistic gunsmith handling patina + CNC chamfer edge wear + cavity grime
    wear_break = np.clip(0.45 + 0.42 * (lobes * 0.38 + 0.5) + 0.25 * macro_oil, 0.0, 1.0)
    is_coat = np.isin(M, [1, 2, 3, 5, 8])
    edge_wear = np.clip(convex * wear_break * is_coat, 0.0, 1.0)

    rgb *= (1.0 + 0.022 * np.clip(fine_n * 0.6 + mid_n * 0.4, -1.8, 1.8) + tool * 0.012 + macro_oil * 0.028)[:, :, None]
    rgb += edge_wear[:, :, None] * np.array([0.036, 0.038, 0.043], dtype=np.float32)
    grime = np.clip((0.55 - ao_full) / 0.44, 0.0, 1.0)
    rgb *= (1.0 - grime * 0.34)[:, :, None]

    rough += (lobes * 0.022 + tool * 0.010 + macro_oil * 0.036)
    rough -= edge_wear * 0.095
    rough += grime * 0.13
    metal += edge_wear * 0.045
    metal -= grime * 0.06

    rgb, rough, metal, micro_h = apply_custom_finish_and_laser(
        S, M, ao_full, rgb, rough, metal, micro_h, fine_n, mid_n
    )

    height_pad = (height + micro_h)[ij]
    ao_pad     = np.clip(ao_full[ij], 0.20, 1.0)
    rough_pad  = np.clip(blur(rough[ij], 0.30), 0.10, 0.94)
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

    write_png(TEX_DIR, prefix, "BaseColor",  bc_pad, bits=8)
    write_png(TEX_DIR, prefix, "NormalGL",   nrm_pad * 0.5 + 0.5, bits=8)
    nrm_dx = nrm_pad.copy(); nrm_dx[:, :, 1] *= -1.0
    write_png(TEX_DIR, prefix, "NormalDX",   nrm_dx * 0.5 + 0.5, bits=8)
    write_png(TEX_DIR, prefix, "Roughness",  rough_pad, bits=8)
    write_png(TEX_DIR, prefix, "Metallic",   metal_pad, bits=8)
    write_png(TEX_DIR, prefix, "AO",         ao_pad, bits=8)
    write_png(TEX_DIR, prefix, "Height16",   0.50 + height_pad / 3.20, bits=16)
    write_png(TEX_DIR, prefix, "Curvature",  curv_pad, bits=8)
    write_png(TEX_DIR, prefix, "MaterialID", id_pad, bits=8)
    write_png(TEX_DIR, prefix, "ORM",        np.stack([ao_pad, rough_pad, metal_pad], axis=2), bits=8)

    bin_head = export_ue_bin(WORK_DIR, MESH_DIR, bin_name, slot_name)

    dt = time.time() - t0
    stats = {
        "prefix": prefix, "res": N, "seconds": round(dt, 1),
        "srgb_mean": round(float(bc_pad[valid].mean() * 255), 1),
        "ao_mean":   round(float(ao_pad[valid].mean()), 3),
        "rgh_mean":  round(float(rough_pad[valid].mean()), 3),
        "met_mean":  round(float(metal_pad[valid].mean()), 3),
        "uv": uv_info, "bin": bin_head,
    }
    (PROD_ROOT / "pbr_bake_manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    (WORK_DIR  / "pbr_bake_manifest.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"BAKE_DONE [{prefix}] in {dt:.1f}s | sRGB={stats['srgb_mean']} AO={stats['ao_mean']} Rgh={stats['rgh_mean']} Met={stats['met_mean']}", flush=True)


if __name__ == "__main__":
    main()
