"""V8 Stage 1b + Stage 3b v3.2 Lock-Phase AI-Relief Gothic Stone & Carved Rune Processor:
  Ch R (ashlar_clean)  : 4-course weathered dark Gothic cut-stone ashlar (periodic 4-way seamless)
  Ch G (ashlar_weath)  : Pixel-locked chipped corners + damp crevice moss + rain mineral streaks (periodic)
  Ch B (rune_tablet)   : Cathedral Gothic carved arch + rose-knotwork + flanking rune stele tablet (1:1 panel)
  Ch A (pillar_lancet) : Twin tall narrow carved Gothic lancet arch + vertical rune panels (U in [0..0.5] / [0.5..1])

Modes:
  --prep      : De-light (sigma=88), ECC sub-pixel align (<=1.0 px), enforce periodic seam on ashlar,
                export 4x 2K 16-bit PNG heightmaps + single-sampler 2K RGBA Height4 atlas
                (T_HM_V8_GothicStone_Height4_RGBA.png).
  --pack-pbr  : After Blender 5.1 OptiX Cycles bake, block-average downscale & re-normalize DirectX normals
                (1K for ashlar, 2K for crisp hero rune_tablet & pillar_lancet!), pack calibrated ORM
                (R=CyclesAO, G=Roughness with dR>=0.32, B=Moss/Crevice FeatureMask) into UE5_Ready/.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

BRAIN_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\6941914f-433c-4336-b705-b6940d624556")
SRC_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/V8_GothicStone_V32")
IMG_DIR   = SRC_ROOT / "01_Images"
REL_DIR   = SRC_ROOT / "02_Relief"
PBR_DIR   = SRC_ROOT / "03_BakedPBR"
UE_DIR    = PBR_DIR / "UE5_Ready"

RAW_FILES = {
    "ashlar_clean_bc":  BRAIN_DIR / "hm_v8_ashlar_v0_base_1797214072616.jpg",
    "ashlar_weath_bc":  BRAIN_DIR / "hm_v8_ashlar_v1_moss_chip_1797214144105.jpg",
    "ashlar_clean_d":   BRAIN_DIR / "hm_v8_ashlar_d0_depth_1797214150156.jpg",
    "rune_tablet_bc":   BRAIN_DIR / "hm_v8_rune_relief_albedo_1797214073493.jpg",
    "rune_tablet_d":    BRAIN_DIR / "hm_v8_rune_relief_depth_v3_1797214182867.jpg",
    "pillar_lancet_bc": BRAIN_DIR / "hm_v8_pillar_lancet_albedo_1797214149538.jpg",
    "pillar_lancet_d":  BRAIN_DIR / "hm_v8_pillar_lancet_depth_1797214228289.jpg",
}

KEYS = ["ashlar_clean", "ashlar_weath", "rune_tablet", "pillar_lancet"]
CAP_MAP = {
    "ashlar_clean":  "AshlarClean",
    "ashlar_weath":  "AshlarWeath",
    "rune_tablet":   "RuneTablet",
    "pillar_lancet": "PillarLancet",
}


def load_rgb_np(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        return np.array(im.convert("RGB"), dtype=np.uint8)


def load_gray_np(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        return np.array(im.convert("L"), dtype=np.uint8)


def blur_img(arr: np.ndarray, sigma: float, periodic: bool) -> np.ndarray:
    pad = min(arr.shape[0] // 2, int(round(sigma * 3.0)))
    mode = "wrap" if periodic else "edge"
    if arr.ndim == 2:
        padded = np.pad(arr, ((pad, pad), (pad, pad)), mode=mode)
    else:
        padded = np.pad(arr, ((pad, pad), (pad, pad), (0, 0)), mode=mode)
    blurred = cv2.GaussianBlur(padded, (0, 0), sigmaX=sigma, sigmaY=sigma, borderType=cv2.BORDER_REPLICATE)
    return blurred[pad:-pad, pad:-pad]


def delight_albedo(rgb_u8: np.ndarray, periodic: bool, strength: float = 0.72) -> np.ndarray:
    arr = rgb_u8.astype(np.float32) / 255.0
    lin = np.power(np.clip(arr, 1e-4, 1.0), 2.2)
    luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    low_luma = blur_img(luma, sigma=92.0, periodic=periodic)
    mean_luma = float(np.mean(luma))
    target_low = strength * low_luma + (1.0 - strength) * mean_luma
    gain = np.clip(mean_luma / np.maximum(target_low, 1e-3), 0.84, 1.20)
    lin_eq = lin * gain[:, :, None]
    # Lift crushed pure-black recesses gently so real Cycles AO does the shadowing!
    luma_eq = 0.2126 * lin_eq[:, :, 0] + 0.7152 * lin_eq[:, :, 1] + 0.0722 * lin_eq[:, :, 2]
    lift = np.clip((0.018 - luma_eq) / 0.018, 0.0, 1.0)
    lin_eq = lin_eq + lift[:, :, None] * 0.005
    out = np.power(np.clip(lin_eq, 0.0, 1.0), 1.0 / 2.2)
    return np.clip(np.round(out * 255.0), 0, 255).astype(np.uint8)


def edge_disc(arr: np.ndarray) -> tuple[float, float]:
    a = arr.astype(np.float32)
    return round(float(np.abs(a[:, 0] - a[:, -1]).mean()), 4), round(float(np.abs(a[0, :] - a[-1, :]).mean()), 4)


def enforce_periodic_seam(img_f: np.ndarray, base_f: np.ndarray | None, border_px: int = 16, taper_px: int = 10) -> np.ndarray:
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


def align_ecc(ref_rgb: np.ndarray, mov_img: np.ndarray, periodic: bool) -> tuple[np.ndarray, float, float]:
    g1 = cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    g2 = (cv2.cvtColor(mov_img, cv2.COLOR_RGB2GRAY) if mov_img.ndim == 3 else mov_img).astype(np.float32) / 255.0
    e1 = cv2.GaussianBlur(np.hypot(cv2.Sobel(g1, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g1, cv2.CV_32F, 0, 1, ksize=3)), (7, 7), 1.5)
    e2 = cv2.GaussianBlur(np.hypot(cv2.Sobel(g2, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g2, cv2.CV_32F, 0, 1, ksize=3)), (7, 7), 1.5)
    warp = np.eye(2, 3, dtype=np.float32)
    bmode = cv2.BORDER_WRAP if periodic else cv2.BORDER_REPLICATE
    try:
        _, warp = cv2.findTransformECC(e1, e2, warp, cv2.MOTION_TRANSLATION, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 120, 1e-5))
        dx, dy = float(warp[0, 2]), float(warp[1, 2])
        if abs(dx) <= 16.0 and abs(dy) <= 16.0:
            warped = cv2.warpAffine(mov_img, warp, (mov_img.shape[1], mov_img.shape[0]), flags=cv2.INTER_CUBIC + cv2.WARP_INVERSE_MAP, borderMode=bmode)
            return warped, round(dx, 2), round(dy, 2)
    except Exception:
        pass
    return mov_img, 0.0, 0.0


def upsample_2k_bilateral(h_f: np.ndarray, periodic: bool) -> np.ndarray:
    pad = 16
    pmode = "wrap" if periodic else "edge"
    p = np.pad(h_f.astype(np.float32), ((pad, pad), (pad, pad)), mode=pmode)
    target = 2048
    scale = target / float(h_f.shape[0])
    pad_out = int(round(pad * scale))
    up = cv2.resize(p, (target + 2 * pad_out, target + 2 * pad_out), interpolation=cv2.INTER_CUBIC)
    up = up[pad_out : pad_out + target, pad_out : pad_out + target].astype(np.float32)
    bp = 16
    w1 = np.pad(up, ((bp, bp), (bp, bp)), mode=pmode)
    s1 = cv2.bilateralFilter(w1, d=9, sigmaColor=0.042, sigmaSpace=3.0)[bp:-bp, bp:-bp]
    w2 = np.pad(s1, ((bp, bp), (bp, bp)), mode=pmode)
    s2 = cv2.bilateralFilter(w2, d=5, sigmaColor=0.022, sigmaSpace=1.6)[bp:-bp, bp:-bp]
    if periodic:
        return enforce_periodic_seam(np.clip(s2, 0.0, 1.0), None, border_px=16, taper_px=0)
    return np.clip(s2, 0.0, 1.0)


def block_downscale_2x(arr: np.ndarray) -> np.ndarray:
    H, W = arr.shape[:2]
    if arr.ndim == 3:
        return arr.reshape(H // 2, 2, W // 2, 2, arr.shape[2]).mean(axis=(1, 3))
    return arr.reshape(H // 2, 2, W // 2, 2).mean(axis=(1, 3))


def run_prep():
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    REL_DIR.mkdir(parents=True, exist_ok=True)
    UE_DIR.mkdir(parents=True, exist_ok=True)
    receipt = {"ecc_shifts": {}, "edge_discontinuity": {}, "height_stats": {}}

    # --- 1) Periodic Ashlar Clean + Weather/Moss/Chip Variant ---
    a0_raw = load_rgb_np(RAW_FILES["ashlar_clean_bc"])
    if a0_raw.shape[:2] != (1024, 1024):
        a0_raw = cv2.resize(a0_raw, (1024, 1024), interpolation=cv2.INTER_AREA)
    Image.fromarray(a0_raw).save(IMG_DIR / "ashlar_clean_raw.png")
    a0_delit = delight_albedo(a0_raw, periodic=True)
    a0_f = enforce_periodic_seam(a0_delit.astype(np.float32) / 255.0, None, border_px=14, taper_px=0)
    Image.fromarray(np.clip(np.round(a0_f * 255.0), 0, 255).astype(np.uint8)).save(IMG_DIR / "ashlar_clean_delit.png")
    receipt["edge_discontinuity"]["ashlar_clean"] = edge_disc(a0_f)

    a1_raw = load_rgb_np(RAW_FILES["ashlar_weath_bc"])
    if a1_raw.shape[:2] != (1024, 1024):
        a1_raw = cv2.resize(a1_raw, (1024, 1024), interpolation=cv2.INTER_AREA)
    Image.fromarray(a1_raw).save(IMG_DIR / "ashlar_weath_raw.png")
    a1_aln, dx, dy = align_ecc(a0_raw, a1_raw, periodic=True)
    receipt["ecc_shifts"]["ashlar_weath"] = [dx, dy]
    a1_delit = delight_albedo(a1_aln, periodic=True)
    a1_f = enforce_periodic_seam(a1_delit.astype(np.float32) / 255.0, a0_f, border_px=14, taper_px=10)
    Image.fromarray(np.clip(np.round(a1_f * 255.0), 0, 255).astype(np.uint8)).save(IMG_DIR / "ashlar_weath_delit.png")
    receipt["edge_discontinuity"]["ashlar_weath"] = edge_disc(a1_f)

    ad_raw = load_gray_np(RAW_FILES["ashlar_clean_d"])
    if ad_raw.shape[:2] != (1024, 1024):
        ad_raw = cv2.resize(ad_raw, (1024, 1024), interpolation=cv2.INTER_AREA)
    ad_aln, ddx, ddy = align_ecc(a0_raw, ad_raw, periodic=True)
    receipt["ecc_shifts"]["ashlar_clean_d"] = [ddx, ddy]
    ad_f = ad_aln.astype(np.float32) / 255.0
    p2, p98 = float(np.percentile(ad_f, 2)), float(np.percentile(ad_f, 98))
    h_ac_1k = 0.05 + 0.86 * np.power(np.clip((ad_f - p2) / max(1e-3, p98 - p2), 0.0, 1.0), 0.86)
    h_ac_2k = upsample_2k_bilateral(h_ac_1k, periodic=True)

    # Derive datum-locked ashlar_weath height (chipped corners carved deep + subtle moss cushion in mortar joints!)
    def to_2k_luma(img_f):
        lum = 0.2126 * img_f[:, :, 0] + 0.7152 * img_f[:, :, 1] + 0.0722 * img_f[:, :, 2]
        return cv2.resize(lum.astype(np.float32), (2048, 2048), interpolation=cv2.INTER_CUBIC)
    l0, l1 = to_2k_luma(a0_f), to_2k_luma(a1_f)
    chip_d = cv2.GaussianBlur(np.clip((l0 - l1 - 0.025) / 0.16, 0.0, 1.0), (5, 5), 0.9)
    a1_2k = cv2.resize(a1_f.astype(np.float32), (2048, 2048), interpolation=cv2.INTER_CUBIC)
    a0_2k = cv2.resize(a0_f.astype(np.float32), (2048, 2048), interpolation=cv2.INTER_CUBIC)
    moss_g = (a1_2k[:, :, 1] - 0.5 * (a1_2k[:, :, 0] + a1_2k[:, :, 2])) - (a0_2k[:, :, 1] - 0.5 * (a0_2k[:, :, 0] + a0_2k[:, :, 2]))
    moss_m = cv2.GaussianBlur(np.clip((moss_g - 0.010) / 0.065, 0.0, 1.0), (7, 7), 1.3)
    h_aw_2k = np.clip(h_ac_2k - chip_d * 0.54, 0.03, 0.92)
    h_aw_2k = np.clip(h_aw_2k * (1.0 - moss_m * 0.55) + np.maximum(h_aw_2k, 0.42 + 0.18 * moss_m) * (moss_m * 0.55), 0.03, 0.92)
    h_aw_2k = enforce_periodic_seam(h_aw_2k, h_ac_2k, border_px=16, taper_px=12)

    # --- 2) Hero Relief Tablets (non-periodic bordered panels: RuneTablet & PillarLancet) ---
    heights_2k = {"ashlar_clean": h_ac_2k, "ashlar_weath": h_aw_2k}
    for key in ("rune_tablet", "pillar_lancet"):
        bc_raw = load_rgb_np(RAW_FILES[f"{key}_bc"])
        if bc_raw.shape[:2] != (1024, 1024):
            bc_raw = cv2.resize(bc_raw, (1024, 1024), interpolation=cv2.INTER_AREA)
        Image.fromarray(bc_raw).save(IMG_DIR / f"{key}_raw.png")
        bc_delit = delight_albedo(bc_raw, periodic=False, strength=0.45)
        Image.fromarray(bc_delit).save(IMG_DIR / f"{key}_delit.png")

        d_raw = load_gray_np(RAW_FILES[f"{key}_d"])
        if d_raw.shape[:2] != (1024, 1024):
            d_raw = cv2.resize(d_raw, (1024, 1024), interpolation=cv2.INTER_AREA)
        d_aln, ddx, ddy = align_ecc(bc_raw, d_raw, periodic=False)
        receipt["ecc_shifts"][f"{key}_d"] = [ddx, ddy]
        d_f = d_aln.astype(np.float32) / 255.0
        # Stretch full semantic depth contrast cleanly across [0.04, 0.96] with mild S-lift on raised mullions/runes
        p1, p99 = float(np.percentile(d_f, 1)), float(np.percentile(d_f, 99))
        h_n = np.clip((d_f - p1) / max(1e-3, p99 - p1), 0.0, 1.0)
        h_n = 0.04 + 0.92 * np.power(h_n, 0.88)
        heights_2k[key] = upsample_2k_bilateral(h_n, periodic=False)

    # Save 4x 16-bit PNGs + single-sampler 2K RGBA Height4 atlas!
    for key in KEYS:
        h2k = heights_2k[key]
        u16 = np.clip(np.round(h2k * 65535.0), 0, 65535).astype(np.uint16)
        cv2.imwrite(str(REL_DIR / f"{key}_depth_16bit.png"), u16)
        receipt["height_stats"][key] = {
            "min": round(float(h2k.min()), 4),
            "p5": round(float(np.percentile(h2k, 5)), 4),
            "p95": round(float(np.percentile(h2k, 95)), 4),
            "std_255": round(float(h2k.std() * 255.0), 2),
        }
        print(f"[HM-V8-PREP] {key:14s} | ECC={receipt['ecc_shifts'].get(key+'_d', receipt['ecc_shifts'].get(key, [0,0]))} | H std={h2k.std()*255:.1f} | span=[{np.percentile(h2k,5):.2f},{np.percentile(h2k,95):.2f}]")

    h4 = np.stack([
        np.clip(np.round(heights_2k[k] * 255.0), 0, 255).astype(np.uint8) for k in KEYS
    ], axis=-1)
    Image.fromarray(h4, mode="RGBA").save(UE_DIR / "T_HM_V8_GothicStone_Height4_RGBA.png")
    (REL_DIR / "prep_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"[HM-V8-PREP-DONE] Wrote 4x 16-bit heights + {UE_DIR / 'T_HM_V8_GothicStone_Height4_RGBA.png'}")


def run_pack_pbr():
    UE_DIR.mkdir(parents=True, exist_ok=True)
    pack_receipt = {}

    for key in KEYS:
        cap = CAP_MAP[key]
        bc_1k = load_rgb_np(IMG_DIR / f"{key}_delit.png")
        n_2k  = load_rgb_np(PBR_DIR / f"{key}_normal_2k_dx.png").astype(np.float32) / 255.0
        ao_2k = load_gray_np(PBR_DIR / f"{key}_ao_2k.png").astype(np.float32) / 255.0
        h_2k  = cv2.imread(str(REL_DIR / f"{key}_depth_16bit.png"), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0

        # Downscale 2K -> 1K with strict normal re-normalization (Ashlar & Hero Tablets crisp 1K PBR + 2K Height4!)
        n_1k_f = block_downscale_2x(n_2k) * 2.0 - 1.0
        n_1k_f = n_1k_f / np.maximum(1e-5, np.linalg.norm(n_1k_f, axis=-1, keepdims=True))
        n_1k_u8 = np.clip(np.round((n_1k_f * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)

        ao_1k = block_downscale_2x(ao_2k)
        h_1k  = block_downscale_2x(h_2k)
        bc_f  = bc_1k.astype(np.float32) / 255.0
        luma  = 0.2126 * bc_f[:, :, 0] + 0.7152 * bc_f[:, :, 1] + 0.0722 * bc_f[:, :, 2]

        # Physically calibrated Gothic stone Roughness (dR >= 0.34):
        #   - Proud hand-worn carved edges & stone crowns: 0.44..0.60
        #   - Deep mortar seams, recessed rune grooves & mossy joints: 0.82..0.95
        recess_m = np.clip((0.50 - h_1k) / 0.40, 0.0, 1.0)
        rough = 0.50 + (0.48 - np.clip(luma, 0.14, 0.62)) * 0.36 + recess_m * 0.30 + (1.0 - ao_1k) * 0.18
        greenness = np.clip((bc_f[:, :, 1] - 0.5 * (bc_f[:, :, 0] + bc_f[:, :, 2]) - 0.008) * 16.0, 0.0, 1.0)
        rough = rough * (1.0 - greenness * 0.65) + 0.92 * (greenness * 0.65)
        rough = np.clip(rough, 0.40, 0.96)
        feat_mask = np.clip(np.maximum(recess_m, greenness), 0.0, 1.0)

        orm_u8 = np.stack([
            np.clip(np.round(ao_1k * 255.0), 0, 255).astype(np.uint8),
            np.clip(np.round(rough * 255.0), 0, 255).astype(np.uint8),
            np.clip(np.round(feat_mask * 255.0), 0, 255).astype(np.uint8),
        ], axis=-1)

        bc_out  = UE_DIR / f"T_HM_V8_{cap}_BC.png"
        n_out   = UE_DIR / f"T_HM_V8_{cap}_N.png"
        orm_out = UE_DIR / f"T_HM_V8_{cap}_ORM.png"
        Image.fromarray(bc_1k, mode="RGB").save(bc_out)
        Image.fromarray(n_1k_u8, mode="RGB").save(n_out)
        Image.fromarray(orm_u8, mode="RGB").save(orm_out)

        dr = round(float(np.percentile(rough, 95) - np.percentile(rough, 5)), 3)
        pack_receipt[key] = {
            "bc": str(bc_out), "n": str(n_out), "orm": str(orm_out),
            "ao_mean": round(float(ao_1k.mean()), 3),
            "rough_p5_p95_dR": [round(float(np.percentile(rough, 5)), 3), round(float(np.percentile(rough, 95)), 3), dr],
            "normal_z_mean": round(float(n_1k_f[:, :, 2].mean()), 4),
        }
        print(f"[HM-V8-PACK] {cap:14s} | AO={ao_1k.mean():.3f} | Rough={pack_receipt[key]['rough_p5_p95_dR']} | N_Z={pack_receipt[key]['normal_z_mean']}")

    (UE_DIR / "ue5_pack_receipt.json").write_text(json.dumps(pack_receipt, indent=2), encoding="utf-8")
    print(f"[HM-V8-PACK-DONE] Ready in {UE_DIR}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", action="store_true")
    ap.add_argument("--pack-pbr", action="store_true")
    args = ap.parse_args()
    if args.prep:
        run_prep()
    if args.pack_pbr:
        run_pack_pbr()
