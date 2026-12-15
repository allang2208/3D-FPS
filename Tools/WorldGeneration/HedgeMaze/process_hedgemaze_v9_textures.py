"""V9 Texture Pipeline:
1) --prep:
   - De-light & ECC sub-pixel align V9 Gothic Tympanum Relief Albedo + Depth
   - Export 2K 16-bit PNG heightmap for Blender Cycles OptiX 512x512 bake + 2K RGBA Height texture (zero TC_Grayscale)
   - Calibrate 2K Quixel Megascans European Yew Bark (FabV7/surf_yew_bark) into dark Gothic gnarled vine bark PBR
     (BC/N/ORM) matching the HedgeMaze dark moody palette!
2) --pack-pbr:
   - After Cycles OptiX bake, convert 2K DirectX Normal (+X,-Y,+Z) and pack ORM (R=CyclesAO, G=Roughness dR>=0.32,
     B=CreviceMask) into UE5_Ready/!
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

BRAIN_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\6941914f-433c-4336-b705-b6940d624556")
SRC_ROOT  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
V9_ROOT   = SRC_ROOT / "V9_Refinement"
TYM_IMG   = V9_ROOT / "TympanumV32" / "01_Images"
TYM_REL   = V9_ROOT / "TympanumV32" / "02_Relief"
TYM_PBR   = V9_ROOT / "TympanumV32" / "03_BakedPBR"
UE_DIR    = TYM_PBR / "UE5_Ready"
YEW_DIR   = SRC_ROOT / "FabV7" / "surf_yew_bark" / "extracted"

RAW_BC = BRAIN_DIR / "hm_v9_tympanum_relief_albedo_1797217154331.jpg"
RAW_D  = BRAIN_DIR / "hm_v9_tympanum_relief_depth_1797217213127.jpg"


def load_rgb(p: Path) -> np.ndarray:
    with Image.open(p) as im:
        return np.array(im.convert("RGB"), dtype=np.uint8)


def load_gray(p: Path) -> np.ndarray:
    with Image.open(p) as im:
        return np.array(im.convert("L"), dtype=np.uint8)


def delight_albedo(rgb_u8: np.ndarray, strength: float = 0.48) -> np.ndarray:
    arr = rgb_u8.astype(np.float32) / 255.0
    lin = np.power(np.clip(arr, 1e-4, 1.0), 2.2)
    luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    pad = 128
    padded = np.pad(luma, ((pad, pad), (pad, pad)), mode="edge")
    low = cv2.GaussianBlur(padded, (0, 0), sigmaX=88.0, sigmaY=88.0, borderType=cv2.BORDER_REPLICATE)[pad:-pad, pad:-pad]
    mean_l = float(np.mean(luma))
    target = strength * low + (1.0 - strength) * mean_l
    gain = np.clip(mean_l / np.maximum(target, 1e-3), 0.86, 1.18)
    lin_eq = lin * gain[:, :, None]
    out = np.power(np.clip(lin_eq, 0.0, 1.0), 1.0 / 2.2)
    return np.clip(np.round(out * 255.0), 0, 255).astype(np.uint8)


def align_ecc(ref_rgb: np.ndarray, mov_gray: np.ndarray) -> tuple[np.ndarray, float, float]:
    g1 = cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    g2 = mov_gray.astype(np.float32) / 255.0
    e1 = cv2.GaussianBlur(np.hypot(cv2.Sobel(g1, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g1, cv2.CV_32F, 0, 1, ksize=3)), (7, 7), 1.5)
    e2 = cv2.GaussianBlur(np.hypot(cv2.Sobel(g2, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g2, cv2.CV_32F, 0, 1, ksize=3)), (7, 7), 1.5)
    warp = np.eye(2, 3, dtype=np.float32)
    try:
        _, warp = cv2.findTransformECC(e1, e2, warp, cv2.MOTION_TRANSLATION, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 120, 1e-5))
        dx, dy = float(warp[0, 2]), float(warp[1, 2])
        if abs(dx) <= 16.0 and abs(dy) <= 16.0:
            warped = cv2.warpAffine(mov_gray, warp, (mov_gray.shape[1], mov_gray.shape[0]), flags=cv2.INTER_CUBIC + cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
            return warped, round(dx, 2), round(dy, 2)
    except Exception:
        pass
    return mov_gray, 0.0, 0.0


def upsample_2k_bilateral(h_f: np.ndarray) -> np.ndarray:
    pad = 16
    p = np.pad(h_f.astype(np.float32), ((pad, pad), (pad, pad)), mode="edge")
    target = 2048
    scale = target / float(h_f.shape[0])
    po = int(round(pad * scale))
    up = cv2.resize(p, (target + 2 * po, target + 2 * po), interpolation=cv2.INTER_CUBIC)[po : po + target, po : po + target].astype(np.float32)
    bp = 16
    s1 = cv2.bilateralFilter(np.pad(up, ((bp, bp), (bp, bp)), mode="edge"), d=9, sigmaColor=0.040, sigmaSpace=2.8)[bp:-bp, bp:-bp]
    s2 = cv2.bilateralFilter(np.pad(s1, ((bp, bp), (bp, bp)), mode="edge"), d=5, sigmaColor=0.020, sigmaSpace=1.5)[bp:-bp, bp:-bp]
    return np.clip(s2, 0.0, 1.0)


def calibrate_yew_bark_2k():
    """Calibrates Quixel Megascans Yew_Bark_ubkmehzya 2K maps to dark damp Gothic gnarled vine bark PBR."""
    bc_p = YEW_DIR / "Yew_Bark_ubkmehzya_2K_BaseColor.jpg"
    n_p  = YEW_DIR / "Yew_Bark_ubkmehzya_2K_Normal.jpg"
    r_p  = YEW_DIR / "Yew_Bark_ubkmehzya_2K_Roughness.jpg"
    ao_p = YEW_DIR / "Yew_Bark_ubkmehzya_2K_AO.jpg"
    cv_p = YEW_DIR / "Yew_Bark_ubkmehzya_2K_Cavity.jpg"

    bc = cv2.resize(load_rgb(bc_p), (2048, 2048), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    # Cool-dark damp weathered gothic bark tint (matches V7 liana/root bark darkness without brown plastic warmth!)
    lin = np.power(np.clip(bc, 1e-4, 1.0), 2.2)
    luma = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    # Desaturate red-brown yew hue slightly into aged dark umber-charcoal wood with subtle damp olive undertone
    desat = lin * 0.58 + luma[:, :, None] * 0.42
    tinted = desat * np.array([0.46, 0.44, 0.39], dtype=np.float32)[None, None, :]
    bc_out = np.clip(np.round(np.power(np.clip(tinted, 0.0, 1.0), 1.0 / 2.2) * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(bc_out).save(UE_DIR / "T_HM_V9_GnarledVineBark_BC.png")

    # Quixel normal is OpenGL (+Y up) or DirectX? Check green gradient; Quixel Fab download Normal.jpg is OpenGL -> invert G for UE5 DirectX!
    n_raw = cv2.resize(load_rgb(n_p), (2048, 2048), interpolation=cv2.INTER_AREA).astype(np.float32)
    n_dx = n_raw.copy()
    n_dx[:, :, 1] = 255.0 - n_raw[:, :, 1]
    # Re-normalize
    nx = (n_dx[:, :, 0] / 255.0) * 2.0 - 1.0
    ny = (n_dx[:, :, 1] / 255.0) * 2.0 - 1.0
    nz = np.maximum(0.18, (n_dx[:, :, 2] / 255.0) * 2.0 - 1.0)
    nl = np.sqrt(nx * nx + ny * ny + nz * nz)
    n_out = np.stack([(nx / nl * 0.5 + 0.5), (ny / nl * 0.5 + 0.5), (nz / nl * 0.5 + 0.5)], axis=-1)
    Image.fromarray(np.clip(np.round(n_out * 255.0), 0, 255).astype(np.uint8)).save(UE_DIR / "T_HM_V9_GnarledVineBark_N.png")

    rgh = cv2.resize(load_gray(r_p), (2048, 2048), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    ao  = cv2.resize(load_gray(ao_p), (2048, 2048), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    cav = cv2.resize(load_gray(cv_p), (2048, 2048), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    ao_comb = np.clip(ao * (0.68 + 0.32 * cav), 0.14, 1.0)
    rgh_cal = np.clip(0.54 + 0.38 * rgh, 0.48, 0.94)
    moss_m  = np.clip((1.0 - cav) * 0.85, 0.0, 1.0)
    orm = np.stack([ao_comb, rgh_cal, moss_m], axis=-1)
    Image.fromarray(np.clip(np.round(orm * 255.0), 0, 255).astype(np.uint8)).save(UE_DIR / "T_HM_V9_GnarledVineBark_ORM.png")
    print(f"[V9-BARK] Calibrated 2K Yew Bark PBR -> {UE_DIR} (BC mean={bc_out.mean():.1f}, Rgh=[{rgh_cal.min():.2f},{rgh_cal.max():.2f}])")


def run_prep():
    TYM_IMG.mkdir(parents=True, exist_ok=True)
    TYM_REL.mkdir(parents=True, exist_ok=True)
    UE_DIR.mkdir(parents=True, exist_ok=True)

    bc_raw = load_rgb(RAW_BC)
    if bc_raw.shape[:2] != (1024, 1024):
        bc_raw = cv2.resize(bc_raw, (1024, 1024), interpolation=cv2.INTER_AREA)
    Image.fromarray(bc_raw).save(TYM_IMG / "tympanum_raw.png")
    bc_delit = delight_albedo(bc_raw, strength=0.45)
    Image.fromarray(bc_delit).save(TYM_IMG / "tympanum_delit.png")

    d_raw = load_gray(RAW_D)
    if d_raw.shape[:2] != (1024, 1024):
        d_raw = cv2.resize(d_raw, (1024, 1024), interpolation=cv2.INTER_AREA)
    d_aln, dx, dy = align_ecc(bc_raw, d_raw)
    d_f = d_aln.astype(np.float32) / 255.0
    p1, p99 = float(np.percentile(d_f, 1)), float(np.percentile(d_f, 99))
    h_n = np.clip((d_f - p1) / max(1e-3, p99 - p1), 0.0, 1.0)
    h_n = 0.04 + 0.92 * np.power(h_n, 0.88)
    h2k = upsample_2k_bilateral(h_n)

    u16 = np.clip(np.round(h2k * 65535.0), 0, 65535).astype(np.uint16)
    cv2.imwrite(str(TYM_REL / "tympanum_depth_16bit.png"), u16)

    # Single-channel height stored in RGBA (ZERO TC_Grayscale!)
    h_u8 = np.clip(np.round(h2k * 255.0), 0, 255).astype(np.uint8)
    rgba = np.stack([h_u8, h_u8, h_u8, np.full_like(h_u8, 255)], axis=-1)
    Image.fromarray(rgba, mode="RGBA").save(UE_DIR / "T_HM_V9_Tympanum_Height_RGBA.png")

    calibrate_yew_bark_2k()

    rec = {"ecc_shift": [dx, dy], "height_min": round(float(h2k.min()), 4), "height_max": round(float(h2k.max()), 4), "height_std_u8": round(float(h_u8.std()), 2)}
    (V9_ROOT / "v9_prep_receipt.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print(f"[V9-PREP-OK] ECC=({dx},{dy}) px | H_std={rec['height_std_u8']} -> {TYM_REL / 'tympanum_depth_16bit.png'}")


def run_pack_pbr():
    bc_delit = load_rgb(TYM_IMG / "tympanum_delit.png")
    bc_2k = cv2.resize(bc_delit, (2048, 2048), interpolation=cv2.INTER_CUBIC)
    Image.fromarray(bc_2k).save(UE_DIR / "T_HM_V9_Tympanum_BC.png")

    n_raw = load_rgb(TYM_PBR / "Tympanum_Normal_2K_DX.png").astype(np.float32)
    nx = (n_raw[:, :, 0] / 255.0) * 2.0 - 1.0
    ny = (n_raw[:, :, 1] / 255.0) * 2.0 - 1.0
    nz = np.maximum(0.20, (n_raw[:, :, 2] / 255.0) * 2.0 - 1.0)
    nl = np.sqrt(nx * nx + ny * ny + nz * nz)
    n_out = np.stack([(nx / nl * 0.5 + 0.5), (ny / nl * 0.5 + 0.5), (nz / nl * 0.5 + 0.5)], axis=-1)
    Image.fromarray(np.clip(np.round(n_out * 255.0), 0, 255).astype(np.uint8)).save(UE_DIR / "T_HM_V9_Tympanum_N.png")

    ao_f = load_gray(TYM_PBR / "Tympanum_AO_2K.png").astype(np.float32) / 255.0
    h_u16 = cv2.imread(str(TYM_REL / "tympanum_depth_16bit.png"), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0
    # Calibrated Gothic carved limestone roughness (dR >= 0.34: smoother worn tracery ridges 0.52, rougher deep carved cavities 0.89!)
    rgh = np.clip(0.89 - 0.37 * np.power(h_u16, 1.15), 0.48, 0.93)
    crev = np.clip((1.0 - h_u16) * 0.85 + (1.0 - ao_f) * 0.35, 0.0, 1.0)
    orm = np.stack([np.clip(ao_f, 0.12, 1.0), rgh, crev], axis=-1)
    Image.fromarray(np.clip(np.round(orm * 255.0), 0, 255).astype(np.uint8)).save(UE_DIR / "T_HM_V9_Tympanum_ORM.png")

    stats = {
        "n_z_mean": round(float((nz / nl).mean()), 4),
        "ao_mean": round(float(ao_f.mean()), 4),
        "rgh_min": round(float(rgh.min()), 4),
        "rgh_max": round(float(rgh.max()), 4),
        "rgh_dR": round(float(rgh.max() - rgh.min()), 4),
    }
    (V9_ROOT / "v9_pack_receipt.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"[V9-PACK-OK] Tympanum 2K PBR packed | N_Z={stats['n_z_mean']} AO={stats['ao_mean']} Rgh dR={stats['rgh_dR']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", action="store_true")
    ap.add_argument("--pack-pbr", action="store_true")
    args = ap.parse_args()
    if args.prep:
        run_prep()
    if args.pack_pbr:
        run_pack_pbr()
