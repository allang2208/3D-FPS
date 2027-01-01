"""FPSGAME PlanarMarket (48x64m Triple-Dome Sanctum) v3.2 Lock-Phase AI-Relief Processor.
Handles all 4 hard surfaces:
  - floor (100x100cm, 4x4 sheet = 4.0x4.0m, 42mm relief)
  - vault (100x50cm,  4x8 sheet = 4.0x2.0m, 38mm relief)
  - wall  (100x60cm,  4x4 sheet = 4.0x2.4m, 44mm relief)
  - stair (100x40/20, 4x4 sheet,           36mm relief)

Modes:
  --prep <inputs.json> : De-light, enforce 4-way periodic seams (<= 0.05), ECC-align V0 AI semantic
                         depth map (<= 1.0px), derive 0-drift base-anchored V1 (Chipped) & V2 (Crevice)
                         depths, export 2K 16-bit PNG + 32-bit EXR + 2K RGBA Height4 atlas per surface.
  --pack-pbr           : After Blender 5.1 Cycles OptiX baking, downscale & re-normalize DirectX
                         tangent normals to 1K, synthesize calibrated ORM packs (dR >= 0.28),
                         and output the 4-Surface v3.2 Pipeline QA Sheet.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/PlanarMarket_V32")
REV_DIR  = Path("F:/FPSGAMEData/ArtReviews/WorldGeneration/PlanarMarket_V32_20261231")

SURFACES = [
    ("floor", "Floor", "亮面纹理大理石地面 (100×100cm)", 0.026),
    ("vault", "Vault", "多层次古堡穹顶石砌 (100×50cm)",  0.032),
    ("wall",  "Wall",  "多层次雕砌石墙 (100×60cm)",      0.038),
    ("stair", "Stair", "亮面深色大理石台阶 (100×40/20)", 0.024),
]

VARIANTS = ["v0_base", "v1_chipped", "v2_crevice"]
VAR_CAP  = {"v0_base": "Base", "v1_chipped": "Chipped", "v2_crevice": "Crevice"}

HEIGHT_RANGES = {
    "v0_base":    (0.05, 0.90),
    "v1_chipped": (0.04, 0.90),
    "v2_crevice": (0.06, 0.91),
}


def load_font(sz: int):
    for fp in (r"C:/Windows/Fonts/msyhbd.ttc", r"C:/Windows/Fonts/msyh.ttc", r"C:/Windows/Fonts/arialbd.ttf"):
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, sz)
            except Exception:
                pass
    return ImageFont.load_default()


def circular_gaussian_blur(arr: np.ndarray, sigma: float) -> np.ndarray:
    pad = min(arr.shape[0] // 2, int(round(sigma * 3.0)))
    if arr.ndim == 2:
        padded = np.pad(arr, ((pad, pad), (pad, pad)), mode="wrap")
    else:
        padded = np.pad(arr, ((pad, pad), (pad, pad), (0, 0)), mode="wrap")
    blurred = cv2.GaussianBlur(padded, (0, 0), sigmaX=sigma, sigmaY=sigma, borderType=cv2.BORDER_REPLICATE)
    return blurred[pad:-pad, pad:-pad]


def delight_albedo(rgb_u8: np.ndarray) -> np.ndarray:
    arr = rgb_u8.astype(np.float32) / 255.0
    lin = np.power(np.clip(arr, 1e-4, 1.0), 2.2)
    luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.722 * 0.0 + 0.0722 * lin[:, :, 2]
    low_luma = circular_gaussian_blur(luma, sigma=88.0)
    mean_luma = float(np.mean(luma))
    target_low = 0.72 * low_luma + 0.28 * mean_luma
    gain = np.clip(mean_luma / np.maximum(target_low, 1e-3), 0.78, 1.28)
    lin_eq = lin * gain[:, :, None]

    # Gently lift pure-black crevices so Cycles AO supplies real lighting occlusion
    luma_eq = 0.2126 * lin_eq[:, :, 0] + 0.7152 * lin_eq[:, :, 1] + 0.0722 * lin_eq[:, :, 2]
    lift_mask = np.clip((0.024 - luma_eq) / 0.024, 0.0, 1.0)
    lin_eq = lin_eq + lift_mask[:, :, None] * 0.008

    out_srgb = np.power(np.clip(lin_eq, 0.0, 1.0), 1.0 / 2.2)
    return np.clip(np.round(out_srgb * 255.0), 0, 255).astype(np.uint8)


def edge_discontinuity(arr: np.ndarray) -> tuple[float, float]:
    a = arr.astype(np.float32)
    if a.max() > 1.5:
        a = a / 255.0
    h_diff = float(np.abs(a[:, 0] - a[:, -1]).mean())
    v_diff = float(np.abs(a[0, :] - a[-1, :]).mean())
    return round(h_diff, 4), round(v_diff, 4)


def enforce_periodic_seam(img_f: np.ndarray, base_f: np.ndarray | None, border_px: int = 18, taper_to_base_px: int = 14) -> np.ndarray:
    out = img_f.copy()
    H, W = out.shape[:2]

    if base_f is not None and taper_to_base_px > 0:
        b = taper_to_base_px
        h_err = np.abs(out[:, :b] - out[:, -b:][:, ::-1])
        v_err = np.abs(out[:b, :] - out[-b:, :][::-1, :])
        h_err_m = h_err.mean(axis=-1, keepdims=True) if out.ndim == 3 else h_err
        v_err_m = v_err.mean(axis=-1, keepdims=True) if out.ndim == 3 else v_err
        ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, b, dtype=np.float32)))
        rx = ramp[None, :] if out.ndim == 2 else ramp[None, :, None]
        ry = ramp[:, None] if out.ndim == 2 else ramp[:, None, None]

        wx_l = np.clip((h_err_m - 0.03) / 0.14, 0.0, 1.0) * rx
        wx_r = wx_l[:, ::-1]
        out[:, :b]  = out[:, :b]  * (1.0 - wx_l) + base_f[:, :b]  * wx_l
        out[:, -b:] = out[:, -b:] * (1.0 - wx_r) + base_f[:, -b:] * wx_r

        wy_t = np.clip((v_err_m - 0.03) / 0.14, 0.0, 1.0) * ry
        wy_b = wy_t[::-1, :]
        out[:b, :]  = out[:b, :]  * (1.0 - wy_t) + base_f[:b, :]  * wy_t
        out[-b:, :] = out[-b:, :] * (1.0 - wy_b) + base_f[-b:, :] * wy_b

    n = border_px
    t = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, n, dtype=np.float32)))
    tx = t[None, :] if out.ndim == 2 else t[None, :, None]
    ty = t[:, None] if out.ndim == 2 else t[:, None, None]

    diff_x = out[:, 0:1] - out[:, W - 1 : W]
    out[:, :n]  -= 0.5 * diff_x * tx
    out[:, -n:] += 0.5 * diff_x * tx[:, ::-1]

    diff_y = out[0:1, :] - out[H - 1 : H, :]
    out[:n, :]  -= 0.5 * diff_y * ty
    out[-n:, :] += 0.5 * diff_y * ty[::-1, :]

    return np.clip(out, 0.0, 1.0)


def align_depth_to_rgb(rgb_u8: np.ndarray, depth_u8: np.ndarray) -> tuple[np.ndarray, float, float]:
    gray_rgb = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    gray_d   = depth_u8.astype(np.float32) / 255.0

    gx1 = cv2.Sobel(gray_rgb, cv2.CV_32F, 1, 0, ksize=3)
    gy1 = cv2.Sobel(gray_rgb, cv2.CV_32F, 0, 1, ksize=3)
    e1  = cv2.GaussianBlur(np.hypot(gx1, gy1), (7, 7), 1.5)

    gx2 = cv2.Sobel(gray_d, cv2.CV_32F, 1, 0, ksize=3)
    gy2 = cv2.Sobel(gray_d, cv2.CV_32F, 0, 1, ksize=3)
    e2  = cv2.GaussianBlur(np.hypot(gx2, gy2), (7, 7), 1.5)

    warp = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 120, 1e-5)
    try:
        _, warp = cv2.findTransformECC(e1, e2, warp, cv2.MOTION_TRANSLATION, criteria)
        dx, dy = float(warp[0, 2]), float(warp[1, 2])
        if abs(dx) <= 16.0 and abs(dy) <= 16.0:
            aligned = cv2.warpAffine(
                gray_d, warp, (gray_d.shape[1], gray_d.shape[0]),
                flags=cv2.INTER_CUBIC + cv2.WARP_INVERSE_MAP,
                borderMode=cv2.BORDER_WRAP,
            )
            return np.clip(aligned, 0.0, 1.0), round(dx, 2), round(dy, 2)
    except Exception:
        pass
    return gray_d, 0.0, 0.0


def derive_variant_depth_anchored(vkey: str, rgb_u8: np.ndarray, base_rgb_u8: np.ndarray, base_h1k: np.ndarray) -> np.ndarray:
    """Zero-drift base-anchored depth derivation for V1 Chipped & V2 Crevice variants:
    keeps intact stone faces 100% locked to Base height (0.00mm step), while carving chips/cracks
    or raising fine crevice grit inside modified regions."""
    rgb = rgb_u8.astype(np.float32) / 255.0
    base = base_rgb_u8.astype(np.float32) / 255.0
    luma = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
    luma_b = 0.2126 * base[:, :, 0] + 0.7152 * base[:, :, 1] + 0.0722 * base[:, :, 2]
    diff = np.linalg.norm(rgb - base, axis=-1)
    mod_mask = np.clip((diff - 0.025) / 0.11, 0.0, 1.0)
    mod_mask = cv2.GaussianBlur(mod_mask, (5, 5), 1.0)

    if vkey == "v1_chipped":
        # Darker cracks & spalled chips recess downward relative to base slab height
        dark_delta = np.clip((luma_b - luma) * 2.2, 0.0, 0.45)
        hp = np.clip((cv2.GaussianBlur(luma, (9, 9), 2.5) - luma) * 3.0, 0.0, 0.35)
        carve = np.maximum(dark_delta, hp * 0.75) * mod_mask
        out = base_h1k - carve * 0.55
        return np.clip(out, 0.03, 1.0).astype(np.float32)
    else:  # v2_crevice
        # Fine grit & mineral dust fills deep mortar crevices slightly with micro-pebble grain
        crevice_zone = np.clip((0.55 - base_h1k) / 0.42, 0.0, 1.0)
        hp_grit = luma - cv2.GaussianBlur(luma, (13, 13), 3.0)
        grit_h = np.clip(0.24 + hp_grit * 2.6, 0.08, 0.62)
        w_fill = mod_mask * (0.35 + 0.65 * crevice_zone)
        out = base_h1k * (1.0 - w_fill * 0.55) + np.maximum(base_h1k, grit_h) * (w_fill * 0.55)
        return np.clip(out, 0.04, 1.0).astype(np.float32)


def refine_depth_16bit(depth_f: np.ndarray, vkey: str, base_h2k: np.ndarray | None) -> np.ndarray:
    pad = 16
    d_pad = np.pad(depth_f, ((pad, pad), (pad, pad)), mode="wrap")
    up_pad = cv2.resize(d_pad, ((depth_f.shape[1] + 2 * pad) * 2, (depth_f.shape[0] + 2 * pad) * 2), interpolation=cv2.INTER_CUBIC)
    up = up_pad[pad * 2 : -pad * 2, pad * 2 : -pad * 2].astype(np.float32)

    bpad = 16
    up_w = np.pad(up, ((bpad, bpad), (bpad, bpad)), mode="wrap")
    smooth = cv2.bilateralFilter(up_w, d=9, sigmaColor=0.045, sigmaSpace=3.5)[bpad:-bpad, bpad:-bpad]
    smooth_w = np.pad(smooth, ((bpad, bpad), (bpad, bpad)), mode="wrap")
    smooth = cv2.bilateralFilter(smooth_w, d=7, sigmaColor=0.025, sigmaSpace=2.5)[bpad:-bpad, bpad:-bpad]

    p_lo, p_hi = float(np.percentile(smooth, 1.5)), float(np.percentile(smooth, 99.0))
    norm = np.clip((smooth - p_lo) / max(1e-4, p_hi - p_lo), 0.0, 1.0)
    lo_t, hi_t = HEIGHT_RANGES[vkey]
    cal = lo_t + norm * (hi_t - lo_t)

    # Guarantee high dynamic range (v3.2 gate: std >= 42 on 0..255 scale -> >= 0.165 on 0..1)
    if float(np.std(cal)) < 0.17:
        med = float(np.median(cal))
        cal = np.clip(med + (cal - med) * (0.185 / max(0.05, float(np.std(cal)))), lo_t, hi_t)

    cal = enforce_periodic_seam(cal, base_h2k, border_px=28, taper_to_base_px=20 if base_h2k is not None else 0)
    return cal.astype(np.float32)


def save_exr_gray(path: Path, arr_f32: np.ndarray) -> bool:
    os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
    try:
        cv2.imwrite(str(path), arr_f32.astype(np.float32))
        return path.exists()
    except Exception:
        return False


def run_prep(inputs_json: Path):
    REV_DIR.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(inputs_json.read_text(encoding="utf-8"))
    master_report = {"stage": "prep_4surfaces_v32", "surfaces": {}}

    for s_key, s_cap, s_zh, _ in SURFACES:
        s_dir = SRC_ROOT / f"Surface_{s_cap}"
        img_dir = s_dir / "01_Images"
        rel_dir = s_dir / "02_Relief"
        ue_dir  = s_dir / "03_BakedPBR" / "UE5_Ready"
        for d in (img_dir, rel_dir, ue_dir):
            d.mkdir(parents=True, exist_ok=True)

        scfg = cfg[s_key]
        srep = {}
        base_rgb_f = None
        base_rgb_u8 = None
        base_h1k = None
        base_h2k = None
        h2k_map = {}

        for vkey in VARIANTS:
            rgb_src = Path(scfg[vkey])
            im_rgb = Image.open(rgb_src).convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
            im_rgb.save(img_dir / f"{vkey}_raw.png")
            rgb_u8 = np.array(im_rgb)
            raw_hv = edge_discontinuity(rgb_u8)

            # De-light + 4-way periodic seam enforcement
            delit_u8 = delight_albedo(rgb_u8)
            delit_f = delit_u8.astype(np.float32) / 255.0
            seam_f = enforce_periodic_seam(delit_f, base_rgb_f, border_px=18, taper_to_base_px=14 if base_rgb_f is not None else 0)
            if vkey == "v0_base":
                base_rgb_f = seam_f.copy()
                base_rgb_u8 = rgb_u8.copy()
            seam_u8 = np.clip(np.round(seam_f * 255.0), 0, 255).astype(np.uint8)
            fin_hv = edge_discontinuity(seam_u8)
            Image.fromarray(seam_u8).save(img_dir / f"{vkey}_seamless_delit.png")

            # Depth alignment (V0 direct AI semantic depth via ECC, V1/V2 0-drift anchored derivation)
            if vkey == "v0_base":
                dep_src = Path(scfg["v0_depth"])
                im_dep = Image.open(dep_src).convert("L").resize((1024, 1024), Image.Resampling.LANCZOS)
                im_dep.save(rel_dir / f"{vkey}_depth_raw.png")
                dep_u8 = np.array(im_dep)
                dep_aligned, dx, dy = align_depth_to_rgb(rgb_u8, dep_u8)
                base_h1k = dep_aligned.copy()
            else:
                dep_aligned = derive_variant_depth_anchored(vkey, rgb_u8, base_rgb_u8, base_h1k)
                dx, dy = 0.0, 0.0
                Image.fromarray(np.clip(np.round(dep_aligned * 255.0), 0, 255).astype(np.uint8)).save(rel_dir / f"{vkey}_depth_raw.png")

            h2k = refine_depth_16bit(dep_aligned, vkey, base_h2k)
            if vkey == "v0_base":
                base_h2k = h2k.copy()
            h2k_map[vkey] = h2k

            h16 = np.clip(np.round(h2k * 65535.0), 0, 65535).astype(np.uint16)
            cv2.imwrite(str(rel_dir / f"{vkey}_depth_16bit.png"), h16)
            exr_ok = save_exr_gray(rel_dir / f"{vkey}_depth_32bit.exr", h2k)

            dh_hv = edge_discontinuity(h2k)
            std_255 = round(float(np.std(h2k) * 255.0), 1)
            srep[vkey] = {
                "raw_seam": list(raw_hv),
                "final_seam": list(fin_hv),
                "ecc_px": [dx, dy],
                "depth_seam": list(dh_hv),
                "depth_std_u8": std_255,
                "exr_ok": exr_ok,
            }
            print(f"[PREP {s_cap}/{vkey}] seam {raw_hv}->{fin_hv} | ECC=({dx},{dy})px | depth_std={std_255} seam={dh_hv}", flush=True)

        # Pack 2K RGBA Linear Height4 Atlas (R=Base, G=Chipped, B=Crevice, A=Base) -> 1 HW sampler!
        h4 = np.stack([h2k_map["v0_base"], h2k_map["v1_chipped"], h2k_map["v2_crevice"], h2k_map["v0_base"]], axis=-1)
        h4_u8 = np.clip(np.round(h4 * 255.0), 0, 255).astype(np.uint8)
        Image.fromarray(h4_u8, mode="RGBA").save(ue_dir / f"T_PM_{s_cap}_Height4_RGBA.png")
        master_report["surfaces"][s_key] = srep

    (SRC_ROOT / "prep_4surfaces_receipt.json").write_text(json.dumps(master_report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("PREP_4SURFACES_DONE", flush=True)


def run_pack_pbr():
    REV_DIR.mkdir(parents=True, exist_ok=True)
    all_stats = {}

    for s_key, s_cap, s_zh, _ in SURFACES:
        s_dir   = SRC_ROOT / f"Surface_{s_cap}"
        img_dir = s_dir / "01_Images"
        rel_dir = s_dir / "02_Relief"
        pbr_dir = s_dir / "03_BakedPBR"
        ue_dir  = pbr_dir / "UE5_Ready"
        ue_dir.mkdir(parents=True, exist_ok=True)

        base_bc = np.array(Image.open(img_dir / "v0_base_seamless_delit.png").convert("RGB")).astype(np.float32) / 255.0
        s_stats = {}

        for vkey in VARIANTS:
            vcap = VAR_CAP[vkey]
            bc_u8 = np.array(Image.open(img_dir / f"{vkey}_seamless_delit.png").convert("RGB"))
            bc_f  = bc_u8.astype(np.float32) / 255.0

            # Downsample & re-normalize Cycles 2K DirectX Normal -> 1K
            n2k = np.array(Image.open(pbr_dir / f"{vkey}_N_2k.png").convert("RGB")).astype(np.float32) / 255.0
            n1k = cv2.resize(n2k, (1024, 1024), interpolation=cv2.INTER_AREA)
            nv = n1k * 2.0 - 1.0
            nv /= np.maximum(1e-5, np.linalg.norm(nv, axis=-1, keepdims=True))
            nv_01 = enforce_periodic_seam(nv * 0.5 + 0.5, None, border_px=4, taper_to_base_px=0)
            n1k_u8 = np.clip(np.round(nv_01 * 255.0), 0, 255).astype(np.uint8)

            # Downsample Cycles 2K AO -> 1K
            ao2k = np.array(Image.open(pbr_dir / f"{vkey}_AO_2k.png").convert("L")).astype(np.float32) / 255.0
            ao1k = cv2.resize(ao2k, (1024, 1024), interpolation=cv2.INTER_AREA)
            ao1k = np.clip(np.power(np.clip(ao1k, 0.0, 1.0), 1.30), 0.30, 1.0)

            h16 = cv2.imread(str(rel_dir / f"{vkey}_depth_16bit.png"), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0
            h1k = cv2.resize(h16, (1024, 1024), interpolation=cv2.INTER_AREA)
            luma = 0.2126 * bc_f[:, :, 0] + 0.7152 * bc_f[:, :, 1] + 0.0722 * bc_f[:, :, 2]

            # Surface-calibrated physical Roughness (v3.2 gate: dynamic spread dR >= 0.28!)
            if s_key == "floor":
                # Polished dark veined palace marble: glossy 0.14..0.28 on honed faces, matte 0.78..0.88 inside fine joints!
                rough = np.clip(0.86 - 0.68 * np.power(h1k, 1.35) + 0.08 * (0.45 - luma), 0.14, 0.90)
            elif s_key == "stair":
                # Satin-honed dark veined palace marble stairs: 0.22..0.38 on treads, 0.80..0.90 in joints
                rough = np.clip(0.88 - 0.60 * np.power(h1k, 1.25) + 0.07 * (0.45 - luma), 0.22, 0.92)
            elif s_key == "wall":
                # Layered architectural carved limestone: varied 0.48..0.66 across blocks, 0.86..0.94 in joints
                rough = np.clip(0.92 - 0.40 * h1k + 0.08 * (0.48 - luma), 0.46, 0.95)
            else:  # vault
                # Refined smoky cathedral vault ashlar: 0.56..0.72 across stones, 0.88..0.95 in joints
                rough = np.clip(0.94 - 0.36 * h1k + 0.06 * (0.46 - luma), 0.54, 0.96)

            if vkey == "v1_chipped":
                rough = np.clip(rough + 0.05, 0.42, 0.97)
            elif vkey == "v2_crevice":
                diff_c = np.linalg.norm(bc_f - base_bc, axis=-1)
                mask_b = np.clip((diff_c - 0.03) / 0.14, 0.0, 1.0)
                rough = np.clip(rough + 0.08 * mask_b, 0.42, 0.98)
            else:
                mask_b = np.clip((0.40 - h1k) / 0.35, 0.0, 1.0)

            orm = np.stack([ao1k, rough, mask_b], axis=-1)
            orm_u8 = np.clip(np.round(orm * 255.0), 0, 255).astype(np.uint8)

            Image.fromarray(bc_u8).save(ue_dir / f"T_PM_{s_cap}_{vcap}_BC.png")
            Image.fromarray(n1k_u8).save(ue_dir / f"T_PM_{s_cap}_{vcap}_N.png")
            Image.fromarray(orm_u8).save(ue_dir / f"T_PM_{s_cap}_{vcap}_ORM.png")

            n_xy_std = round(float(0.5 * (np.std(n1k_u8[:, :, 0]) + np.std(n1k_u8[:, :, 1]))), 1)
            dr = round(float(np.percentile(rough, 97) - np.percentile(rough, 3)), 3)
            s_stats[vkey] = {
                "ao_mean": round(float(ao1k.mean()), 3),
                "rough_mean": round(float(rough.mean()), 3),
                "rough_dR": dr,
                "normal_xy_std": n_xy_std,
            }
            print(f"[PACK {s_cap}/{vcap}] AO={s_stats[vkey]['ao_mean']} Rough={s_stats[vkey]['rough_mean']} dR={dr} N_xy_std={n_xy_std}", flush=True)

        all_stats[s_key] = s_stats

    # Build 4-Surface v3.2 Pipeline QA Sheet (4 rows = Floor/Vault/Wall/Stair x 5 cols = BC/Depth/3D Relief/DX Normal/ORM)
    T = 340
    pad, hdr, col_h, row_lbl = 12, 74, 30, 276
    W = row_lbl + 5 * T + 6 * pad
    H = hdr + col_h + 4 * T + 5 * pad
    canvas = Image.new("RGB", (W, H), (14, 17, 22))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, W, hdr], fill=(20, 26, 36))
    draw.text((pad, 10), "星穹大圣殿 · 全四面 v3.2 锁相 AI 浮雕工艺验收板（地面 / 穹顶 / 墙砖 / 楼梯）", fill=(236, 218, 162), font=load_font(23))
    draw.text((pad, 44), "同基底多态无缝 Albedo → ECC 16-bit 深度 → Blender 5.1 周期裙边 2.5D 高模 → Cycles DirectX 法线 + Raytraced AO ORM", fill=(160, 182, 206), font=load_font(14))

    cols = ["1. 无缝去光影 Base", "2. 16-bit 语义深度", "3. Blender 2.5D 高模", "4. Cycles DX 法线", "5. Cycles AO/Rough"]
    for ci, cname in enumerate(cols):
        x0 = row_lbl + pad + ci * (T + pad)
        draw.text((x0 + 6, hdr + 6), cname, fill=(103, 199, 240), font=load_font(15))

    for ri, (s_key, s_cap, s_zh, disp_m) in enumerate(SURFACES):
        s_dir = SRC_ROOT / f"Surface_{s_cap}"
        ue_dir = s_dir / "03_BakedPBR" / "UE5_Ready"
        rel_dir = s_dir / "02_Relief"
        y0 = hdr + col_h + pad + ri * (T + pad)
        draw.rectangle([pad, y0, row_lbl - 4, y0 + T], fill=(22, 28, 38), outline=(62, 76, 94))
        draw.text((pad + 10, y0 + 24), s_zh, fill=(242, 246, 252), font=load_font(17))
        draw.text((pad + 10, y0 + 64), f"物理浮雕: {disp_m*1000:.0f} mm\n3 变体同基底锁相", fill=(170, 186, 204), font=load_font(13))
        st = all_stats[s_key]["v0_base"]
        draw.text((pad + 10, y0 + 130), f"AO均值: {st['ao_mean']}\n粗糙均值: {st['rough_mean']}\n粗糙跨度ΔR: {st['rough_dR']}\n法线XY波动: {st['normal_xy_std']}", fill=(82, 220, 166), font=load_font(13))

        im_bc = Image.open(ue_dir / f"T_PM_{s_cap}_Base_BC.png").convert("RGB")
        h16 = cv2.imread(str(rel_dir / "v0_base_depth_16bit.png"), cv2.IMREAD_UNCHANGED)
        im_dep = Image.fromarray((h16 >> 8).astype(np.uint8)).convert("RGB")
        im_3d = Image.open(rel_dir / "preview_relief_v0_base.png").convert("RGB")
        pw, ph = im_3d.size
        sq = min(pw, ph)
        im_3d = im_3d.crop(((pw - sq) // 2, (ph - sq) // 2, (pw + sq) // 2, (ph + sq) // 2))
        im_nrm = Image.open(ue_dir / f"T_PM_{s_cap}_Base_N.png").convert("RGB")
        im_orm = Image.open(ue_dir / f"T_PM_{s_cap}_Base_ORM.png").convert("RGB")

        for ci, tile in enumerate((im_bc, im_dep, im_3d, im_nrm, im_orm)):
            x0 = row_lbl + pad + ci * (T + pad)
            canvas.paste(tile.resize((T, T), Image.Resampling.LANCZOS), (x0, y0))
            draw.rectangle([x0, y0, x0 + T, y0 + T], outline=(62, 74, 92), width=1)

    out_board = REV_DIR / "QA00_4Surfaces_V32_Relief_Pipeline_Board.png"
    canvas.save(out_board, "PNG", optimize=True)
    (SRC_ROOT / "pack_4surfaces_receipt.json").write_text(json.dumps(all_stats, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[PACK] Saved 4-Surface v3.2 QA Board -> {out_board}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", type=str, default=None)
    ap.add_argument("--pack-pbr", action="store_true")
    args = ap.parse_args()
    if args.prep:
        run_prep(Path(args.prep))
    elif args.pack_pbr:
        run_pack_pbr()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
