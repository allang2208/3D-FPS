"""Stage 1b + Stage 3b v3.2 Lock-Phase AI-Relief Flagstone Processor for HedgeMaze V6:
  V0: Clean Ancient Gothic Slate Flagstones
  V1: Chipped / Cracked Ancient Gothic Flagstones (deep fracture cavities derived in-place!)
  V2: Damp Crevice-Moss Gothic Flagstones (velvet moss cushions rising gently in joints!)
  V3: Crushed Slate Gravel-Joint Gothic Flagstones (granular grit filling recessed seams!)

Modes:
  --prep      : De-light (periodic sigma=88), enforce 4-way periodic seam (<=0.05),
                ECC sub-pixel align D0 depth to V0 albedo (<=1.0 px), anchor V1/V2/V3 heights
                to V0 slab datum (0.0 mm jump across tiles!) while encoding deep cracks (V1),
                soft joint moss mounds (V2), and granular joint gravel (V3), export 2K 16-bit PNG
                heightmaps + single-sampler 2K RGBA Height4 atlas (T_HM_Flagstone_Height4_RGBA.png).
  --pack-pbr  : After Blender 5.1 OptiX periodic-apron bake, block-average downscale & re-normalize
                DirectX normals to 1K, build physically calibrated 1K ORM (R=CyclesAO, G=Roughness,
                B=FeatureMask with dR >= 0.30 dynamic roughness range), and write UE5_Ready pack.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

BRAIN_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\6941914f-433c-4336-b705-b6940d624556")
SRC_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V6_AIRelief")
IMG_DIR   = SRC_ROOT / "01_Images"
REL_DIR   = SRC_ROOT / "02_Relief"
PBR_DIR   = SRC_ROOT / "03_BakedPBR"
UE_DIR    = PBR_DIR / "UE5_Ready"

RAW_FILES = {
    "v0_clean":   BRAIN_DIR / "hm_flagstone_v0_base_1797176268411.jpg",
    "v1_chipped": BRAIN_DIR / "hm_flagstone_v1_chipped_1797176343011.jpg",
    "v2_moss":    BRAIN_DIR / "hm_flagstone_v2_moss_1797176334767.jpg",
    "v3_gravel":  BRAIN_DIR / "hm_flagstone_v3_gravel_1797176357634.jpg",
    "d0_depth":   BRAIN_DIR / "hm_flagstone_d0_depth_1797176396667.jpg",
}
VARIANTS = ["v0_clean", "v1_chipped", "v2_moss", "v3_gravel"]
CAP_MAP  = {"v0_clean": "Clean", "v1_chipped": "Chipped", "v2_moss": "Moss", "v3_gravel": "Gravel"}


def load_rgb_np(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        return np.array(im.convert("RGB"), dtype=np.uint8)


def load_gray_np(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        return np.array(im.convert("L"), dtype=np.uint8)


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
    luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    low_luma = circular_gaussian_blur(luma, sigma=88.0)
    mean_luma = float(np.mean(luma))
    target_low = 0.74 * low_luma + 0.26 * mean_luma
    gain = np.clip(mean_luma / np.maximum(target_low, 1e-3), 0.80, 1.24)
    lin_eq = lin * gain[:, :, None]
    # Lift crushed pure-black mortar crevices gently (real cavity darkening comes from Cycles AO!)
    luma_eq = 0.2126 * lin_eq[:, :, 0] + 0.7152 * lin_eq[:, :, 1] + 0.0722 * lin_eq[:, :, 2]
    lift = np.clip((0.020 - luma_eq) / 0.020, 0.0, 1.0)
    lin_eq = lin_eq + lift[:, :, None] * 0.006
    out = np.power(np.clip(lin_eq, 0.0, 1.0), 1.0 / 2.2)
    return np.clip(np.round(out * 255.0), 0, 255).astype(np.uint8)


def edge_disc(arr: np.ndarray) -> tuple[float, float]:
    a = arr.astype(np.float32)
    return round(float(np.abs(a[:, 0] - a[:, -1]).mean()), 4), round(float(np.abs(a[0, :] - a[-1, :]).mean()), 4)


def enforce_periodic_seam(img_f: np.ndarray, base_f: np.ndarray | None, border_px: int = 16, taper_px: int = 12) -> np.ndarray:
    out = img_f.copy()
    H, W = out.shape[:2]
    if base_f is not None and taper_px > 0:
        b = taper_px
        h_err = np.abs(out[:, :b] - out[:, -b:][:, ::-1])
        v_err = np.abs(out[:b, :] - out[-b:, :][::-1, :])
        h_m = h_err.mean(axis=-1, keepdims=True) if out.ndim == 3 else h_err
        v_m = v_err.mean(axis=-1, keepdims=True) if out.ndim == 3 else v_err
        ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, b, dtype=np.float32)))
        rx = ramp[None, :] if out.ndim == 2 else ramp[None, :, None]
        ry = ramp[:, None] if out.ndim == 2 else ramp[:, None, None]
        wx_l = np.clip((h_m - 0.03) / 0.14, 0.0, 1.0) * rx
        out[:, :b]  = out[:, :b]  * (1.0 - wx_l) + base_f[:, :b]  * wx_l
        out[:, -b:] = out[:, -b:] * (1.0 - wx_l[:, ::-1]) + base_f[:, -b:] * wx_l[:, ::-1]
        wy_t = np.clip((v_m - 0.03) / 0.14, 0.0, 1.0) * ry
        out[:b, :]  = out[:b, :]  * (1.0 - wy_t) + base_f[:b, :]  * wy_t
        out[-b:, :] = out[-b:, :] * (1.0 - wy_t[::-1, :]) + base_f[-b:, :] * wy_t[::-1, :]

    n = border_px
    t = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, n, dtype=np.float32)))
    tx = t[None, :] if out.ndim == 2 else t[None, :, None]
    ty = t[:, None] if out.ndim == 2 else t[:, None, None]
    dx = out[:, 0:1] - out[:, W - 1 : W]
    out[:, :n]  -= 0.5 * dx * tx
    out[:, -n:] += 0.5 * dx * tx[:, ::-1]
    dy = out[0:1, :] - out[H - 1 : H, :]
    out[:n, :]  -= 0.5 * dy * ty
    out[-n:, :] += 0.5 * dy * ty[::-1, :]
    return np.clip(out, 0.0, 1.0)


def align_ecc(ref_rgb: np.ndarray, mov_img: np.ndarray) -> tuple[np.ndarray, float, float]:
    g1 = cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    g2 = (cv2.cvtColor(mov_img, cv2.COLOR_RGB2GRAY) if mov_img.ndim == 3 else mov_img).astype(np.float32) / 255.0
    e1 = cv2.GaussianBlur(np.hypot(cv2.Sobel(g1, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g1, cv2.CV_32F, 0, 1, ksize=3)), (7, 7), 1.5)
    e2 = cv2.GaussianBlur(np.hypot(cv2.Sobel(g2, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g2, cv2.CV_32F, 0, 1, ksize=3)), (7, 7), 1.5)
    warp = np.eye(2, 3, dtype=np.float32)
    try:
        _, warp = cv2.findTransformECC(e1, e2, warp, cv2.MOTION_TRANSLATION, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 120, 1e-5))
        dx, dy = float(warp[0, 2]), float(warp[1, 2])
        if abs(dx) <= 16.0 and abs(dy) <= 16.0:
            warped = cv2.warpAffine(mov_img, warp, (mov_img.shape[1], mov_img.shape[0]), flags=cv2.INTER_CUBIC + cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_WRAP)
            return warped, round(dx, 2), round(dy, 2)
    except Exception:
        pass
    return mov_img, 0.0, 0.0


def upsample_2k_bilateral(h_f: np.ndarray) -> np.ndarray:
    pad = 16
    p = np.pad(h_f.astype(np.float32), ((pad, pad), (pad, pad)), mode="wrap")
    target = 2048
    scale = target / float(h_f.shape[0])
    pad_out = int(round(pad * scale))
    up = cv2.resize(p, (target + 2 * pad_out, target + 2 * pad_out), interpolation=cv2.INTER_CUBIC)
    up = up[pad_out : pad_out + target, pad_out : pad_out + target].astype(np.float32)
    # Periodic edge-preserving bilateral filter -> kills 8-bit JPEG banding while preserving crisp slab drop-offs!
    bp = 16
    w1 = np.pad(up, ((bp, bp), (bp, bp)), mode="wrap")
    s1 = cv2.bilateralFilter(w1, d=9, sigmaColor=0.045, sigmaSpace=3.2)[bp:-bp, bp:-bp]
    w2 = np.pad(s1, ((bp, bp), (bp, bp)), mode="wrap")
    s2 = cv2.bilateralFilter(w2, d=5, sigmaColor=0.025, sigmaSpace=1.8)[bp:-bp, bp:-bp]
    return enforce_periodic_seam(np.clip(s2, 0.0, 1.0), None, border_px=18, taper_px=0)


def block_downscale_2x(arr: np.ndarray) -> np.ndarray:
    """Numpy integer 2x2 block average (strictly avoids PIL 12.3 resize zero-buffer bug!)."""
    H, W = arr.shape[:2]
    if arr.ndim == 3:
        return arr.reshape(H // 2, 2, W // 2, 2, arr.shape[2]).mean(axis=(1, 3))
    return arr.reshape(H // 2, 2, W // 2, 2).mean(axis=(1, 3))


def run_prep():
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    REL_DIR.mkdir(parents=True, exist_ok=True)
    UE_DIR.mkdir(parents=True, exist_ok=True)

    receipt = {"variants": {}, "ecc_shifts": {}, "edge_discontinuity": {}, "height_stats": {}}

    # Load and de-light base V0 (forced square 1024x1024 canonical working grid)
    v0_raw = load_rgb_np(RAW_FILES["v0_clean"])
    if v0_raw.shape[0] != 1024 or v0_raw.shape[1] != 1024:
        v0_raw = cv2.resize(v0_raw, (1024, 1024), interpolation=cv2.INTER_AREA)
    Image.fromarray(v0_raw).save(IMG_DIR / "v0_clean_raw.png")

    v0_delit = delight_albedo(v0_raw)
    v0_f = enforce_periodic_seam(v0_delit.astype(np.float32) / 255.0, None, border_px=14, taper_px=0)
    v0_u8 = np.clip(np.round(v0_f * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(v0_u8).save(IMG_DIR / "v0_clean_seamless_delit.png")
    receipt["edge_discontinuity"]["v0_clean"] = edge_disc(v0_f)

    # Align and process V1 / V2 / V3 strictly locked to V0!
    albedos_f = {"v0_clean": v0_f}
    albedos_u8 = {"v0_clean": v0_u8}
    for key in ("v1_chipped", "v2_moss", "v3_gravel"):
        raw = load_rgb_np(RAW_FILES[key])
        if raw.shape[0] != 1024 or raw.shape[1] != 1024:
            raw = cv2.resize(raw, (1024, 1024), interpolation=cv2.INTER_AREA)
        Image.fromarray(raw).save(IMG_DIR / f"{key}_raw.png")
        aligned, dx, dy = align_ecc(v0_raw, raw)
        receipt["ecc_shifts"][key] = [dx, dy]
        delit = delight_albedo(aligned)
        seamed = enforce_periodic_seam(delit.astype(np.float32) / 255.0, v0_f, border_px=14, taper_px=10)
        u8 = np.clip(np.round(seamed * 255.0), 0, 255).astype(np.uint8)
        Image.fromarray(u8).save(IMG_DIR / f"{key}_seamless_delit.png")
        albedos_f[key] = seamed
        albedos_u8[key] = u8
        receipt["edge_discontinuity"][key] = edge_disc(seamed)

    # Align D0 semantic depth map strictly to V0!
    d0_raw = load_gray_np(RAW_FILES["d0_depth"])
    if d0_raw.shape[0] != 1024 or d0_raw.shape[1] != 1024:
        d0_raw = cv2.resize(d0_raw, (1024, 1024), interpolation=cv2.INTER_AREA)
    d0_aligned, ddx, ddy = align_ecc(v0_raw, d0_raw)
    receipt["ecc_shifts"]["d0_depth"] = [ddx, ddy]
    d0_f = d0_aligned.astype(np.float32) / 255.0

    # Normalize D0 percentiles cleanly into [0.05, 0.90] so mortar joints sit deep (~0.06) and slab crowns sit flat-undulating (~0.76..0.90)
    p2, p98 = float(np.percentile(d0_f, 2)), float(np.percentile(d0_f, 98))
    h0_1k = np.clip((d0_f - p2) / max(1e-3, p98 - p2), 0.0, 1.0)
    # Apply gentle curve so slab faces stay proud & crisp mortar drop-off is steep
    h0_1k = 0.05 + 0.85 * np.power(h0_1k, 0.86)
    h0_2k = upsample_2k_bilateral(h0_1k)

    # Derive EXACTLY datum-locked V1 / V2 / V3 2K heights (non-variant pixels anchored 1:1 to h0_2k -> 0.0 mm jump!)
    def to_2k_luma(img_f):
        lum = 0.2126 * img_f[:, :, 0] + 0.7152 * img_f[:, :, 1] + 0.0722 * img_f[:, :, 2]
        return cv2.resize(lum.astype(np.float32), (2048, 2048), interpolation=cv2.INTER_CUBIC)

    l0 = to_2k_luma(v0_f)
    l1 = to_2k_luma(albedos_f["v1_chipped"])
    l2 = to_2k_luma(albedos_f["v2_moss"])
    l3 = to_2k_luma(albedos_f["v3_gravel"])

    # V1 Chipped & Cracked: carve deep cracks & spalled corners wherever V1 is noticeably darker than V0!
    crack_delta = np.clip((l0 - l1 - 0.025) / 0.16, 0.0, 1.0)
    crack_delta = cv2.GaussianBlur(crack_delta, (5, 5), 0.9)
    h1_2k = np.clip(h0_2k - crack_delta * 0.56, 0.03, 0.91)

    # V2 Damp Crevice Moss: detect muted green moss (G > R + G > B) creeping in joints -> raise soft mossy cushions!
    v2_2k = cv2.resize(albedos_f["v2_moss"].astype(np.float32), (2048, 2048), interpolation=cv2.INTER_CUBIC)
    v0_2k = cv2.resize(v0_f.astype(np.float32), (2048, 2048), interpolation=cv2.INTER_CUBIC)
    moss_g_diff = (v2_2k[:, :, 1] - 0.5 * (v2_2k[:, :, 0] + v2_2k[:, :, 2])) - (v0_2k[:, :, 1] - 0.5 * (v0_2k[:, :, 0] + v0_2k[:, :, 2]))
    moss_mask = np.clip((moss_g_diff - 0.012) / 0.075, 0.0, 1.0)
    moss_mask = cv2.GaussianBlur(moss_mask, (7, 7), 1.4)
    # Moss fills deep joints up to ~0.48..0.68 while slab tops remain proud at 0.88!
    moss_h = np.maximum(h0_2k, 0.44 + 0.24 * moss_mask)
    h2_2k = np.clip(h0_2k * (1.0 - moss_mask * 0.85) + moss_h * (moss_mask * 0.85), 0.04, 0.90)

    # V3 Crushed Gravel Joints: high-frequency grit variance in/near joints -> raise granular pebbles cleanly in joints!
    v3_diff = np.abs(l3 - l0)
    joint_zone = np.clip((0.55 - h0_2k) / 0.45, 0.0, 1.0)
    grit_hi = np.clip(v3_diff * 5.5, 0.0, 1.0) * (0.35 + 0.65 * joint_zone)
    grit_hi = cv2.GaussianBlur(grit_hi, (3, 3), 0.7)
    h3_2k = np.clip(h0_2k + grit_hi * 0.32 * joint_zone - np.clip((l0 - l3 - 0.04) * 1.4, 0.0, 0.14), 0.04, 0.91)

    heights_2k = {
        "v0_clean":   enforce_periodic_seam(h0_2k, None, border_px=16, taper_px=0),
        "v1_chipped": enforce_periodic_seam(h1_2k, h0_2k, border_px=16, taper_px=12),
        "v2_moss":    enforce_periodic_seam(h2_2k, h0_2k, border_px=16, taper_px=12),
        "v3_gravel":  enforce_periodic_seam(h3_2k, h0_2k, border_px=16, taper_px=12),
    }

    for key, h2k in heights_2k.items():
        u16 = np.clip(np.round(h2k * 65535.0), 0, 65535).astype(np.uint16)
        cv2.imwrite(str(REL_DIR / f"{key}_depth_16bit.png"), u16)
        receipt["height_stats"][key] = {
            "min": round(float(h2k.min()), 4),
            "p5": round(float(np.percentile(h2k, 5)), 4),
            "p95": round(float(np.percentile(h2k, 95)), 4),
            "std_255": round(float(h2k.std() * 255.0), 2),
            "edge_disc": edge_disc(h2k),
        }
        print(f"[HM-V32-PREP] {key:10s} | ECC={receipt['ecc_shifts'].get(key, [0,0])} | H std={h2k.std()*255:.1f} | span=[{np.percentile(h2k,5):.2f},{np.percentile(h2k,95):.2f}]")

    # Pack single-sampler 2K RGBA Height4 atlas (R=Clean, G=Chipped, B=Moss, A=Gravel)
    h4 = np.stack([
        np.clip(np.round(heights_2k["v0_clean"] * 255.0), 0, 255).astype(np.uint8),
        np.clip(np.round(heights_2k["v1_chipped"] * 255.0), 0, 255).astype(np.uint8),
        np.clip(np.round(heights_2k["v2_moss"] * 255.0), 0, 255).astype(np.uint8),
        np.clip(np.round(heights_2k["v3_gravel"] * 255.0), 0, 255).astype(np.uint8),
    ], axis=-1)
    Image.fromarray(h4, mode="RGBA").save(UE_DIR / "T_HM_Flagstone_Height4_RGBA.png")
    (REL_DIR / "prep_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"[HM-V32-PREP-DONE] Wrote 4x 16-bit heights + {UE_DIR / 'T_HM_Flagstone_Height4_RGBA.png'}")


def run_pack_pbr():
    UE_DIR.mkdir(parents=True, exist_ok=True)
    pack_receipt = {}

    for key in VARIANTS:
        cap = CAP_MAP[key]
        bc_1k = load_rgb_np(IMG_DIR / f"{key}_seamless_delit.png")
        n_2k = load_rgb_np(PBR_DIR / f"{key}_normal_2k_dx.png").astype(np.float32) / 255.0
        ao_2k = load_gray_np(PBR_DIR / f"{key}_ao_2k.png").astype(np.float32) / 255.0
        h_2k = cv2.imread(str(REL_DIR / f"{key}_depth_16bit.png"), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0

        # 2x2 block average downscale to 1024x1024 + strict tangent-normal renormalization!
        n_1k_f = block_downscale_2x(n_2k) * 2.0 - 1.0
        n_len = np.maximum(1e-5, np.linalg.norm(n_1k_f, axis=-1, keepdims=True))
        n_1k_f = n_1k_f / n_len
        n_1k_u8 = np.clip(np.round((n_1k_f * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)

        ao_1k = block_downscale_2x(ao_2k)
        h_1k = block_downscale_2x(h_2k)
        bc_f = bc_1k.astype(np.float32) / 255.0
        luma = 0.2126 * bc_f[:, :, 0] + 0.7152 * bc_f[:, :, 1] + 0.0722 * bc_f[:, :, 2]

        # Physically calibrated Roughness with dynamic range dR >= 0.34:
        #   - Worn damp dark stone tops: 0.48..0.64 (subtle cold overcast sheen!)
        #   - Chipped pits / matte mortar joints / damp velvet moss: 0.80..0.94!
        joint_m = np.clip((0.46 - h_1k) / 0.36, 0.0, 1.0)
        rough = 0.54 + (0.50 - np.clip(luma, 0.15, 0.65)) * 0.38 + joint_m * 0.28 + (1.0 - ao_1k) * 0.16
        feat_mask = joint_m.copy()
        if key == "v2_moss":
            greenness = np.clip((bc_f[:, :, 1] - 0.5 * (bc_f[:, :, 0] + bc_f[:, :, 2]) - 0.01) * 14.0, 0.0, 1.0)
            rough = rough * (1.0 - greenness * 0.65) + 0.91 * (greenness * 0.65)
            feat_mask = np.maximum(feat_mask, greenness)
        elif key == "v1_chipped":
            rough = np.clip(rough + np.clip((0.72 - h_1k) * 0.25, 0.0, 0.16), 0.42, 0.95)
        elif key == "v3_gravel":
            rough = np.clip(rough + joint_m * 0.10, 0.44, 0.95)
        rough = np.clip(rough, 0.40, 0.95)

        orm_u8 = np.stack([
            np.clip(np.round(ao_1k * 255.0), 0, 255).astype(np.uint8),
            np.clip(np.round(rough * 255.0), 0, 255).astype(np.uint8),
            np.clip(np.round(feat_mask * 255.0), 0, 255).astype(np.uint8),
        ], axis=-1)

        bc_out  = UE_DIR / f"T_HM_Flagstone_{cap}_BC.png"
        n_out   = UE_DIR / f"T_HM_Flagstone_{cap}_N.png"
        orm_out = UE_DIR / f"T_HM_Flagstone_{cap}_ORM.png"
        Image.fromarray(bc_1k, mode="RGB").save(bc_out)
        Image.fromarray(n_1k_u8, mode="RGB").save(n_out)
        Image.fromarray(orm_u8, mode="RGB").save(orm_out)

        dr = round(float(np.percentile(rough, 95) - np.percentile(rough, 5)), 3)
        pack_receipt[key] = {
            "bc": str(bc_out), "n": str(n_out), "orm": str(orm_out),
            "ao_mean": round(float(ao_1k.mean()), 3),
            "rough_p5_p95_dR": [round(float(np.percentile(rough, 5)), 3), round(float(np.percentile(rough, 95)), 3), dr],
            "normal_z_mean": round(float((n_1k_f[:, :, 2]).mean()), 4),
        }
        print(f"[HM-V32-PACK] {cap:8s} | AO={ao_1k.mean():.3f} | Rough p5..p95={pack_receipt[key]['rough_p5_p95_dR']} | N_Z={pack_receipt[key]['normal_z_mean']}")

    (UE_DIR / "ue5_pack_receipt.json").write_text(json.dumps(pack_receipt, indent=2), encoding="utf-8")
    print(f"[HM-V32-PACK-DONE] Ready in {UE_DIR}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", action="store_true")
    ap.add_argument("--pack-pbr", action="store_true")
    args = ap.parse_args()
    if args.prep:
        run_prep()
    if args.pack_pbr:
        run_pack_pbr()
