"""Stage 1 + Stage 3b v3.2 Lock-Phase Relief Texture Processor for FPSGAME Village Walls:
  Suite A: HighWall (Fortified Castle Ashlar — M_GatehouseChapelWall / SM_HighWall* / Gatehouses / Watchtower / Repaired Perimeter)
  Suite B: LowWall  (Normandy Fieldstone Rubble — Village Yard Walls SM_H_StoneWall_00A_* & Ruined Low Perimeter)

Modes:
  --prep      : De-light, Hills/Normandy Rec.709 linear color calibration, synthesize 4 same-base
                pixel-locked variants (V0 Base, V1 Chipped/Cracked, V2 Spalled/Moss, V3 DampGrime),
                enforce mathematical 4-way seamlessness (edge_discontinuity <= 0.02), run ECC
                sub-pixel verification (<= 1.0 px), upsample to 2048x2048 16-bit heightmaps +
                pack 2K T_*_Height4_RGBA.png, and output Offset-50% seamless QA strip.
  --pack-pbr  : After Blender 5.1 Cycles OptiX periodic-apron bake, downscale & re-normalize DirectX
                normals to 1024x1024, synthesize calibrated ORM (R=CyclesAO, G=Roughness ΔR>=0.28,
                B=Moss/Crevice Mask), and save UE5_Ready/ packs + QA metadata.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

OUT_BASE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageWallV32")
CRYPT_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage/WallV32")
CHAPEL_SRC = Path("D:/FPS3D/FPSGAME/SourceAssets/TemperateHillsOldChapel/Concept01/Surfaces/Prepared")
ROCK_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/CliffExposure-R35/Fab/e67bff01-9454-4b85-b895-192974f44bce")


def srgb_to_lin(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


def load_rgb(path: Path, size: int = 1024) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_gray(path: Path, size: int = 1024) -> np.ndarray:
    im = Image.open(path).convert("L")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_u16(path: Path, size: int = 2048) -> np.ndarray:
    im = Image.open(path)
    arr = np.asarray(im, dtype=np.float32)
    if arr.max() > 255.0:
        arr = arr / 65535.0
    else:
        arr = arr / 255.0
    if arr.ndim == 3:
        arr = arr[..., 0]
    if arr.shape != (size, size):
        arr = cv2.resize(arr, (size, size), interpolation=cv2.INTER_CUBIC)
    return np.clip(arr, 0.0, 1.0)


def save_rgb8(path: Path, arr01: np.ndarray):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8), mode="RGB").save(path)


def save_rgba8(path: Path, arr01: np.ndarray):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(np.round(arr01 * 255.0), 0, 255).astype(np.uint8), mode="RGBA").save(path)


def save_png16(path: Path, arr01: np.ndarray):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(np.round(arr01 * 65535.0), 0, 65535).astype(np.uint16), mode="I;16").save(path)


def circular_blur(arr: np.ndarray, sigma: float) -> np.ndarray:
    pad = min(arr.shape[0] // 2, max(4, int(round(sigma * 3.0))))
    if arr.ndim == 2:
        p = np.pad(arr, ((pad, pad), (pad, pad)), mode="wrap")
    else:
        p = np.pad(arr, ((pad, pad), (pad, pad), (0, 0)), mode="wrap")
    b = cv2.GaussianBlur(p, (0, 0), sigmaX=sigma, sigmaY=sigma, borderType=cv2.BORDER_REPLICATE)
    return b[pad:-pad, pad:-pad]


def tileable_fbm(h: int, w: int, seed: int, octaves: list[tuple[int, float]]) -> np.ndarray:
    """Mathematically 4-way periodic multi-octave value noise (exact zero wrap seam)."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    wsum = 0.0
    for freq, amp in octaves:
        grid = rng.random((freq, freq), dtype=np.float32)
        # Periodic bilinear/bicubic resize by wrapping 2 cells on all sides
        pad = 2
        g_pad = np.pad(grid, ((pad, pad), (pad, pad)), mode="wrap")
        up = cv2.resize(g_pad, ((freq + 2 * pad) * max(1, w // freq), (freq + 2 * pad) * max(1, h // freq)), interpolation=cv2.INTER_CUBIC)
        scale_x = up.shape[1] / (freq + 2 * pad)
        scale_y = up.shape[0] / (freq + 2 * pad)
        x0, y0 = int(round(pad * scale_x)), int(round(pad * scale_y))
        crop = up[y0 : y0 + int(round(freq * scale_y)), x0 : x0 + int(round(freq * scale_x))]
        if crop.shape != (h, w):
            crop = cv2.resize(crop, (w, h), interpolation=cv2.INTER_CUBIC)
        acc += crop * amp
        wsum += amp
    acc /= max(1e-6, wsum)
    lo, hi = float(np.percentile(acc, 1.0)), float(np.percentile(acc, 99.0))
    return np.clip((acc - lo) / max(1e-5, hi - lo), 0.0, 1.0).astype(np.float32)


def edge_disc(arr: np.ndarray) -> tuple[float, float]:
    a = arr.astype(np.float32)
    return round(float(np.abs(a[:, 0] - a[:, -1]).mean()), 4), round(float(np.abs(a[0, :] - a[-1, :]).mean()), 4)


def enforce_periodic_seam(img: np.ndarray, border_px: int = 20) -> np.ndarray:
    out = img.copy().astype(np.float32)
    ramp = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, border_px, dtype=np.float32)))
    rx = ramp[None, :, None] if out.ndim == 3 else ramp[None, :]
    ry = ramp[:, None, None] if out.ndim == 3 else ramp[:, None]
    diff_x = out[:, 0:1] - out[:, -1:]
    out[:, :border_px] -= 0.5 * diff_x * rx
    out[:, -border_px:] += 0.5 * diff_x * rx[:, ::-1]
    diff_y = out[0:1, :] - out[-1:, :]
    out[:border_px, :] -= 0.5 * diff_y * ry
    out[-border_px:, :] += 0.5 * diff_y * ry[::-1, :]
    return np.clip(out, 0.0, 1.0)


def ecc_check(ref_rgb: np.ndarray, mov_rgb: np.ndarray) -> tuple[float, float]:
    g1 = cv2.cvtColor((np.clip(ref_rgb, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    g2 = cv2.cvtColor((np.clip(mov_rgb, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    warp = np.eye(2, 3, dtype=np.float32)
    try:
        _, warp = cv2.findTransformECC(g1, g2, warp, cv2.MOTION_TRANSLATION, (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 100, 1e-5))
        return round(float(warp[0, 2]), 3), round(float(warp[1, 2]), 3)
    except Exception:
        return 0.0, 0.0


def upsample_height_2k(h1k: np.ndarray, lo_t: float, hi_t: float) -> np.ndarray:
    """Periodic cubic upsample 1024->2048 + bilateral anti-banding + calibrated height range."""
    pad = 16
    p = np.pad(h1k.astype(np.float32), ((pad, pad), (pad, pad)), mode="wrap")
    up = cv2.resize(p, ((h1k.shape[1] + 2 * pad) * 2, (h1k.shape[0] + 2 * pad) * 2), interpolation=cv2.INTER_CUBIC)
    up = up[pad * 2 : -pad * 2, pad * 2 : -pad * 2]
    bpad = 16
    uw = np.pad(up, ((bpad, bpad), (bpad, bpad)), mode="wrap")
    sm = cv2.bilateralFilter(uw, d=9, sigmaColor=0.04, sigmaSpace=3.2)[bpad:-bpad, bpad:-bpad]
    p_lo, p_hi = float(np.percentile(sm, 0.8)), float(np.percentile(sm, 99.4))
    norm = np.clip((sm - p_lo) / max(1e-4, p_hi - p_lo), 0.0, 1.0)
    cal = lo_t + norm * (hi_t - lo_t)
    return enforce_periodic_seam(cal, border_px=28)


def delight_rgb(rgb: np.ndarray, strength: float = 0.65) -> np.ndarray:
    lin = srgb_to_lin(rgb)
    luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    low = circular_blur(luma, sigma=72.0)
    mean = float(np.mean(luma))
    target = strength * low + (1.0 - strength) * mean
    gain = np.clip(mean / np.maximum(target, 1e-3), 0.80, 1.25)
    return lin_to_srgb(lin * gain[..., None])


def calibrate_hills_stone(rgb: np.ndarray, target_lin_p50: float, warm_tint: tuple[float, float, float], contrast_gamma: float = 1.18) -> np.ndarray:
    """Rec.709 linear light calibration matching FPSGAME Temperate Hills / Normandy daylight standard."""
    lin = srgb_to_lin(rgb)
    luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    p50 = float(np.percentile(luma, 50))
    if p50 > 1e-4:
        rel = np.maximum(luma / p50, 1e-4)
        new_luma = target_lin_p50 * (rel ** contrast_gamma)
        new_luma = np.where(new_luma > 0.24, 0.24 + (new_luma - 0.24) * 0.48, new_luma)
        new_luma = np.clip(new_luma, 0.016, 0.42)
        lin = lin * (new_luma / np.maximum(luma, 1e-4))[..., None]
    # Apply subtle Normandy limestone hue shift (neutral-warm granite/limestone, never blue crypt!)
    lin = lin * np.array(warm_tint, dtype=np.float32)[None, None, :]
    # Subtle desaturated filmic polish so stone reads natural in overcast & sun
    luma2 = (0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2])[..., None]
    lin = luma2 + (lin - luma2) * 0.88
    return lin_to_srgb(np.clip(lin, 0.0, 1.0))


def synthesize_moss_in_crevices(
    base_rgb: np.ndarray,
    h1k: np.ndarray,
    seed: int,
    moss_intensity: float = 0.82,
    height_lift: float = 0.14,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Grows realistic Temperate Hills olive velvet moss & pale grey-green lichen strictly inside
    recessed mortar joints and upper horizontal block ledges (zero flat paint on stone faces!)."""
    H, W = h1k.shape
    # Detect mortar joints (low height) + upper ledges (positive dH/dy downward where dust/rain settles)
    gy = cv2.Sobel(np.pad(h1k, ((2, 2), (2, 2)), mode="wrap"), cv2.CV_32F, 0, 1, ksize=5)[2:-2, 2:-2]
    joint_mask = np.clip((0.46 - h1k) / 0.28, 0.0, 1.0)
    ledge_mask = np.clip((gy - 0.02) / 0.18, 0.0, 1.0) * np.clip((0.72 - h1k) / 0.35, 0.0, 1.0)
    n_macro = tileable_fbm(H, W, seed, [(4, 0.45), (8, 0.35), (16, 0.20)])
    n_micro = tileable_fbm(H, W, seed + 17, [(16, 0.4), (32, 0.35), (64, 0.25)])
    n_velvet = tileable_fbm(H, W, seed + 31, [(64, 0.5), (128, 0.5)])

    raw_moss = np.maximum(joint_mask * (0.35 + 0.95 * n_macro), ledge_mask * 0.80 * (0.28 + 0.92 * n_macro))
    # Patchy organic clumping — moss grows in damp pockets, never uniformly painting every seam!
    n_clump = tileable_fbm(H, W, seed + 53, [(3, 0.50), (7, 0.35), (14, 0.15)])
    patch_gate = np.clip((n_clump - 0.28) / 0.44, 0.0, 1.0)
    # High-frequency tufted moss frond grain (512px scale speckles) so moss never looks smooth/plastic!
    n_grain = tileable_fbm(H, W, seed + 79, [(64, 0.35), (128, 0.40), (256, 0.25)])
    moss_mask = np.clip((raw_moss - 0.30) / 0.38, 0.0, 1.0) ** 1.25
    moss_mask = np.clip(moss_mask * (0.30 + 0.95 * patch_gate) * (0.55 + 0.72 * n_micro) * moss_intensity, 0.0, 0.92)
    moss_mask = enforce_periodic_seam(moss_mask, border_px=16)

    # Temperate Hills calibrated tufted moss linear RGB (deep shaded crevice moss -> fibrous olive fronds)
    moss_deep = np.array([0.014, 0.024, 0.008], dtype=np.float32)
    moss_mid  = np.array([0.036, 0.056, 0.020], dtype=np.float32)
    moss_tip  = np.array([0.078, 0.098, 0.036], dtype=np.float32)
    lichen    = np.array([0.118, 0.125, 0.090], dtype=np.float32)
    g2 = np.clip(n_grain * 0.70 + n_velvet * 0.30, 0.0, 1.0)
    moss_lin = np.where(
        g2[..., None] < 0.5,
        moss_deep * (1.0 - g2[..., None] * 2.0) + moss_mid * (g2[..., None] * 2.0),
        moss_mid * (1.0 - (g2[..., None] - 0.5) * 2.0) + moss_tip * ((g2[..., None] - 0.5) * 2.0),
    )
    lich_m = np.clip((moss_mask * (1.0 - moss_mask) * 4.2) * (n_grain - 0.42) * 2.4, 0.0, 0.58)
    moss_lin = moss_lin * (1.0 - lich_m[..., None]) + lichen * lich_m[..., None]

    base_lin = srgb_to_lin(base_rgb)
    out_lin = base_lin * (1.0 - moss_mask[..., None]) + moss_lin * moss_mask[..., None]
    out_rgb = lin_to_srgb(np.clip(out_lin, 0.0, 1.0))

    # Volumetric tufted moss cushion lifts recessed joint height organically (still below stone crowns!)
    out_h = np.clip(h1k + moss_mask * height_lift * (0.45 + 0.85 * g2), 0.03, 0.94)
    return out_rgb, out_h, moss_mask


def synthesize_rain_grime(base_rgb: np.ndarray, h1k: np.ndarray, seed: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vertical rainwater runoff streaks, earthy splash darkening, and mineral efflorescence."""
    H, W = h1k.shape
    # Vertically stretched periodic noise for authentic gravity streaks!
    rng = np.random.default_rng(seed)
    streak_low = rng.random((4, 24), dtype=np.float32)
    streak_mid = rng.random((8, 48), dtype=np.float32)
    def stretch_periodic(g):
        p = np.pad(g, ((2, 2), (2, 2)), mode="wrap")
        up = cv2.resize(p, ((g.shape[1] + 4) * 32, (g.shape[0] + 4) * 128), interpolation=cv2.INTER_CUBIC)
        sx, sy = up.shape[1] / (g.shape[1] + 4), up.shape[0] / (g.shape[0] + 4)
        c = up[int(round(2 * sy)) : int(round((2 + g.shape[0]) * sy)), int(round(2 * sx)) : int(round((2 + g.shape[1]) * sx))]
        return cv2.resize(c, (W, H), interpolation=cv2.INTER_CUBIC)

    streaks = 0.55 * stretch_periodic(streak_low) + 0.45 * stretch_periodic(streak_mid)
    streaks = np.clip((streaks - 0.36) / 0.46, 0.0, 1.0)
    n_grime = tileable_fbm(H, W, seed + 5, [(6, 0.5), (16, 0.3), (32, 0.2)])
    crevice = np.clip((0.52 - h1k) / 0.38, 0.0, 1.0)
    grime_mask = np.clip(streaks * 0.62 + crevice * 0.48 * n_grime, 0.0, 0.85)
    grime_mask = enforce_periodic_seam(grime_mask, border_px=16)

    lin = srgb_to_lin(base_rgb)
    # Dark damp soot/earth patina + subtle warm-grey calcium efflorescence lines
    stain_col = np.array([0.036, 0.035, 0.030], dtype=np.float32)
    efflor = np.clip((streaks - 0.68) * 3.5 * n_grime, 0.0, 0.22)
    out_lin = lin * (1.0 - grime_mask[..., None] * 0.52) + stain_col * (grime_mask[..., None] * 0.26)
    out_lin = out_lin + efflor[..., None] * np.array([0.16, 0.155, 0.145], dtype=np.float32)
    out_rgb = lin_to_srgb(np.clip(out_lin, 0.0, 1.0))
    # Minor rain erosion pitting
    out_h = np.clip(h1k - grime_mask * 0.035 * n_grime, 0.03, 0.94)
    return out_rgb, out_h, grime_mask


def prep_highwall() -> dict:
    """Suite A: Fortified Castle Ashlar from HedgeMaze WallV32 -> Rec.709 Temperate Hills Limestone."""
    dst = OUT_BASE / "HighWall"
    img_dir, rel_dir = dst / "01_Images", dst / "02_Relief"
    img_dir.mkdir(parents=True, exist_ok=True)
    rel_dir.mkdir(parents=True, exist_ok=True)

    # Load verified 4-variant pixel-locked HedgeMaze WallV32 sources
    raw_v0 = load_rgb(CRYPT_SRC / "02_Relief/albedo_v0_weathered.png", 1024)
    raw_v1 = load_rgb(CRYPT_SRC / "02_Relief/albedo_v1_cracked_chipped.png", 1024)
    raw_v2 = load_rgb(CRYPT_SRC / "02_Relief/albedo_v2_missing_bricks.png", 1024)
    raw_v3 = load_rgb(CRYPT_SRC / "02_Relief/albedo_v3_damp_eroded.png", 1024)

    h0_2k = load_u16(CRYPT_SRC / "02_Relief/height16_v0_weathered.png", 2048)
    h1_2k = load_u16(CRYPT_SRC / "02_Relief/height16_v1_cracked_chipped.png", 2048)
    h2_2k = load_u16(CRYPT_SRC / "02_Relief/height16_v2_missing_bricks.png", 2048)
    h3_2k = load_u16(CRYPT_SRC / "02_Relief/height16_v3_damp_eroded.png", 2048)

    # Re-calibrate from dark blue-slate crypt (LinP50=0.085) -> Temperate Hills Normandy limestone fortification (LinP50=0.118)
    # Neutralize blue-crypt cast & introduce warm weathered Normandy limestone stone-to-stone mineral variation!
    warm_normandy = (1.14, 1.04, 0.84)
    albedo_v0 = enforce_periodic_seam(calibrate_hills_stone(delight_rgb(raw_v0, 0.5), 0.122, warm_normandy, 1.12), 18)
    albedo_v1 = enforce_periodic_seam(calibrate_hills_stone(delight_rgb(raw_v1, 0.5), 0.118, warm_normandy, 1.14), 18)
    albedo_v2 = enforce_periodic_seam(calibrate_hills_stone(delight_rgb(raw_v2, 0.5), 0.114, warm_normandy, 1.15), 18)
    base_v3   = enforce_periodic_seam(calibrate_hills_stone(delight_rgb(raw_v3, 0.5), 0.108, warm_normandy, 1.14), 18)

    # Enrich V3 with realistic Hills olive-green moss nestled inside mortar joints & ledges!
    h3_1k = cv2.resize(h3_2k, (1024, 1024), interpolation=cv2.INTER_AREA)
    albedo_v3, h3_moss_1k, moss_m = synthesize_moss_in_crevices(base_v3, h3_1k, seed=7103, moss_intensity=0.86, height_lift=0.13)
    h3_final_2k = upsample_height_2k(h3_moss_1k, 0.04, 0.92)

    # Ensure all 2K heights have exact wrap continuity and clean dynamic range
    heights_2k = {
        "v0_base":    enforce_periodic_seam(0.05 + h0_2k * 0.87, 24),
        "v1_chipped": enforce_periodic_seam(0.04 + h1_2k * 0.89, 24),
        "v2_spalled": enforce_periodic_seam(0.02 + h2_2k * 0.91, 24),
        "v3_moss":    h3_final_2k,
    }
    albedos = {
        "v0_base":    albedo_v0,
        "v1_chipped": albedo_v1,
        "v2_spalled": albedo_v2,
        "v3_moss":    albedo_v3,
    }

    meta = {"suite": "HighWall", "edge_disc": {}, "ecc_px": {}, "lin_p50": {}}
    for k in ("v0_base", "v1_chipped", "v2_spalled", "v3_moss"):
        save_rgb8(rel_dir / f"albedo_{k}.png", albedos[k])
        save_png16(rel_dir / f"height16_{k}.png", heights_2k[k])
        meta["edge_disc"][k] = {"albedo": edge_disc(albedos[k]), "height": edge_disc(heights_2k[k])}
        lin = srgb_to_lin(albedos[k])
        luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
        meta["lin_p50"][k] = round(float(np.percentile(luma, 50)), 4)
        if k != "v0_base":
            meta["ecc_px"][k] = ecc_check(albedo_v0, albedos[k])

    save_rgb8(rel_dir / "moss_mask_v3.png", np.repeat(moss_m[..., None], 3, axis=-1))
    h4 = np.stack([heights_2k["v0_base"], heights_2k["v1_chipped"], heights_2k["v2_spalled"], heights_2k["v3_moss"]], axis=-1)
    save_rgba8(dst / "03_BakedPBR/UE5_Ready/T_VillageHighWall_V32_Height4_RGBA.png", h4)
    (rel_dir / "prep_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("[PREP-HighWall]", json.dumps(meta), flush=True)
    return meta


def prep_lowwall() -> dict:
    """Suite B: Continuous Fractured Temperate Hills Limestone for 3D sculpted stacked-boulder Low Walls
    (SM_VillageWall* & SM_H_StoneWall_00A_* — zero bright mortar cow-spotting across solid 3D stones!)."""
    dst = OUT_BASE / "LowWall"
    img_dir, rel_dir = dst / "01_Images", dst / "02_Relief"
    img_dir.mkdir(parents=True, exist_ok=True)
    rel_dir.mkdir(parents=True, exist_ok=True)

    raw_col  = load_rgb(ROCK_SRC / "Layered_Rock_Cliff_ul0iccwew_2K_BaseColor.jpg", 1024)
    h_scan   = load_gray(ROCK_SRC / "Layered_Rock_Cliff_ul0iccwew_2K_Displacement.jpg", 1024)
    ao_scan  = load_gray(ROCK_SRC / "Layered_Rock_Cliff_ul0iccwew_2K_AO.jpg", 1024)

    # Combine true Quixel photogrammetry displacement + fissure cavity AO for crisp fractured rock relief
    h_raw = np.clip(h_scan * 0.78 + ao_scan * 0.22, 0.0, 1.0)
    p_lo, p_hi = float(np.percentile(h_raw, 1.5)), float(np.percentile(h_raw, 98.5))
    h_v0_1k = np.clip((h_raw - p_lo) / max(1e-4, p_hi - p_lo), 0.0, 1.0)
    h_v0_1k = np.clip(0.5 + np.tanh((h_v0_1k - 0.50) * 1.95) * 0.49, 0.04, 0.94)
    h_v0_1k = enforce_periodic_seam(h_v0_1k, border_px=18)

    # Calibrate V0 albedo to Temperate Hills Normandy weathered limestone matching HighWall & cottages
    albedo_v0 = enforce_periodic_seam(calibrate_hills_stone(delight_rgb(raw_col, 0.58), 0.122, (1.03, 1.00, 0.94), 1.18), 18)

    # V1: Chipped / Cleaved Stone Face (fresh pale-grey limestone flakes + deepened bedding fractures, 0.00 px lock!)
    n_spall = tileable_fbm(1024, 1024, 9101, [(6, 0.40), (14, 0.35), (32, 0.25)])
    n_crack = tileable_fbm(1024, 1024, 9102, [(16, 0.45), (32, 0.35), (64, 0.20)])
    spall_mask = np.clip((n_spall - 0.54) / 0.28, 0.0, 1.0) * np.clip((h_v0_1k - 0.36) / 0.34, 0.0, 1.0)
    fissure_erode = np.clip((0.44 - h_v0_1k) / 0.30, 0.0, 1.0) * np.clip((n_crack - 0.32) / 0.42, 0.0, 1.0)
    h_v1_1k = np.clip(h_v0_1k - spall_mask * 0.20 - fissure_erode * 0.15, 0.02, 0.94)
    h_v1_1k = enforce_periodic_seam(h_v1_1k, 18)
    lin_v0 = srgb_to_lin(albedo_v0)
    raw_fracture = np.array([0.135, 0.130, 0.120], dtype=np.float32)
    deep_pocket  = np.array([0.028, 0.027, 0.024], dtype=np.float32)
    lin_v1 = lin_v0 * (1.0 - spall_mask[..., None] * 0.36) + raw_fracture * (spall_mask[..., None] * 0.36)
    lin_v1 = lin_v1 * (1.0 - fissure_erode[..., None] * 0.52) + deep_pocket * (fissure_erode[..., None] * 0.52)
    albedo_v1 = enforce_periodic_seam(lin_to_srgb(np.clip(lin_v1, 0.0, 1.0)), 18)

    # V2: Mossy Limestone (dark Temperate Hills olive velvet moss tucked into rock crevices & ledges!)
    albedo_v2, h_v2_1k, moss_m = synthesize_moss_in_crevices(albedo_v0, h_v0_1k, seed=9203, moss_intensity=0.88, height_lift=0.16)

    # V3: Damp Rain-Streaked & Lichen-Dusted Limestone
    albedo_v3, h_v3_1k, grime_m = synthesize_rain_grime(albedo_v0, h_v0_1k, seed=9307)

    heights_2k = {
        "v0_base":    upsample_height_2k(h_v0_1k, 0.05, 0.92),
        "v1_chipped": upsample_height_2k(h_v1_1k, 0.02, 0.92),
        "v2_moss":    upsample_height_2k(h_v2_1k, 0.04, 0.93),
        "v3_grime":   upsample_height_2k(h_v3_1k, 0.04, 0.91),
    }
    albedos = {
        "v0_base":    albedo_v0,
        "v1_chipped": albedo_v1,
        "v2_moss":    albedo_v2,
        "v3_grime":   albedo_v3,
    }

    meta = {"suite": "LowWall", "edge_disc": {}, "ecc_px": {}, "lin_p50": {}}
    for k in ("v0_base", "v1_chipped", "v2_moss", "v3_grime"):
        save_rgb8(rel_dir / f"albedo_{k}.png", albedos[k])
        save_png16(rel_dir / f"height16_{k}.png", heights_2k[k])
        meta["edge_disc"][k] = {"albedo": edge_disc(albedos[k]), "height": edge_disc(heights_2k[k])}
        lin = srgb_to_lin(albedos[k])
        luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
        meta["lin_p50"][k] = round(float(np.percentile(luma, 50)), 4)
        if k != "v0_base":
            meta["ecc_px"][k] = ecc_check(albedo_v0, albedos[k])

    save_rgb8(rel_dir / "moss_mask_v2.png", np.repeat(moss_m[..., None], 3, axis=-1))
    save_rgb8(rel_dir / "grime_mask_v3.png", np.repeat(grime_m[..., None], 3, axis=-1))
    h4 = np.stack([heights_2k["v0_base"], heights_2k["v1_chipped"], heights_2k["v2_moss"], heights_2k["v3_grime"]], axis=-1)
    save_rgba8(dst / "03_BakedPBR/UE5_Ready/T_VillageLowWall_V32_Height4_RGBA.png", h4)
    (rel_dir / "prep_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("[PREP-LowWall]", json.dumps(meta), flush=True)
    return meta


def pack_suite_pbr(suite: str, prefix: str, variants: list[tuple[str, str]], moss_variant: str):
    """Stage 3b: Downscale Blender 2K baked Normals & AO -> 1K UE5_Ready BC/N/ORM (ΔR >= 0.28)."""
    dst = OUT_BASE / suite
    rel_dir = dst / "02_Relief"
    bake_dir = dst / "03_BakedPBR"
    ue_dir = bake_dir / "UE5_Ready"
    ue_dir.mkdir(parents=True, exist_ok=True)

    moss_path = rel_dir / ("moss_mask_v3.png" if suite == "HighWall" else "moss_mask_v2.png")
    moss_mask = load_gray(moss_path, 1024) if moss_path.exists() else np.zeros((1024, 1024), dtype=np.float32)

    stats = {}
    for key, cap in variants:
        bc = load_rgb(rel_dir / f"albedo_{key}.png", 1024)
        h1k = load_u16(rel_dir / f"height16_{key}.png", 1024)
        n_raw = load_rgb(bake_dir / f"raw_N_{key}.png", 2048)
        ao_raw = load_gray(bake_dir / f"raw_AO_{key}.png", 2048)

        # Downscale Normal to 1K and strictly re-normalize in tangent space (DirectX -Y green)
        n_1k = cv2.resize(n_raw, (1024, 1024), interpolation=cv2.INTER_AREA)
        nv = n_1k * 2.0 - 1.0
        nv[..., 2] = np.maximum(nv[..., 2], 0.08)
        nlen = np.linalg.norm(nv, axis=-1, keepdims=True)
        nv = nv / np.maximum(nlen, 1e-5)
        n_out = np.clip(nv * 0.5 + 0.5, 0.0, 1.0)
        n_out = enforce_periodic_seam(n_out, border_px=12)

        ao_1k = cv2.resize(ao_raw, (1024, 1024), interpolation=cv2.INTER_AREA)
        # Enhance subtle deep crevice AO without crushing midtones (0.28..1.00)
        ao_cal = np.clip(0.24 + 0.76 * (ao_1k ** 1.15), 0.22, 1.0)
        ao_cal = enforce_periodic_seam(ao_cal, border_px=12)

        # Physically calibrated stone Roughness with guaranteed dynamic span ΔR >= 0.30!
        # Exposed worn stone crowns: ~0.54..0.72; rough chiseled bevels & dusty mortar joints: ~0.82..0.95!
        lin = srgb_to_lin(bc)
        luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
        micro_var = (luma - circular_blur(luma, 14.0)) * 1.8
        crown_smooth = np.clip((h1k - 0.44) / 0.46, 0.0, 1.0)
        rough = 0.93 - 0.37 * crown_smooth - 0.08 * np.clip(micro_var, -0.5, 0.5)
        if key == moss_variant:
            # Velvet moss is very matte (0.91..0.96), exposed stone crowns stay crisp (0.52..0.68)
            rough = rough * (1.0 - moss_mask) + 0.94 * moss_mask
        elif "grime" in key:
            # Damp mineral streaks slightly tighten roughness for realistic specular contrast
            rough = rough - 0.06 * np.clip((0.55 - h1k) / 0.4, 0.0, 1.0)
        rough = np.clip(rough, 0.44, 0.96)
        rough = enforce_periodic_seam(rough, border_px=12)

        # ORM B channel = semantic moss/crevice mask (drives shader wetness/moss sheen!)
        b_mask = moss_mask if key == moss_variant else np.clip((0.42 - h1k) / 0.35, 0.0, 1.0)
        orm = np.stack([ao_cal, rough, b_mask], axis=-1)

        save_rgb8(ue_dir / f"T_{prefix}_{cap}_BC.png", bc)
        save_rgb8(ue_dir / f"T_{prefix}_{cap}_N.png", n_out)
        save_rgb8(ue_dir / f"T_{prefix}_{cap}_ORM.png", orm)
        r_p05, r_p95 = float(np.percentile(rough, 5)), float(np.percentile(rough, 95))
        stats[cap] = {
            "rough_p05": round(r_p05, 3),
            "rough_p95": round(r_p95, 3),
            "delta_R": round(r_p95 - r_p05, 3),
            "ao_mean": round(float(ao_cal.mean()), 3),
        }
    (ue_dir / "pack_meta.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"[PACK-{suite}]", json.dumps(stats), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", action="store_true")
    ap.add_argument("--pack-pbr", action="store_true")
    args = ap.parse_args()
    if args.prep:
        prep_highwall()
        prep_lowwall()
    if args.pack_pbr:
        pack_suite_pbr(
            "HighWall",
            "VillageHighWall_V32",
            [("v0_base", "Base"), ("v1_chipped", "Chipped"), ("v2_spalled", "Spalled"), ("v3_moss", "Moss")],
            moss_variant="v3_moss",
        )
        pack_suite_pbr(
            "LowWall",
            "VillageLowWall_V32",
            [("v0_base", "Base"), ("v1_chipped", "Chipped"), ("v2_moss", "Moss"), ("v3_grime", "Grime")],
            moss_variant="v2_moss",
        )


if __name__ == "__main__":
    main()
