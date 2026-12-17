"""Prepare calibrated 2K DirectX PBR textures for AAA Baled Hay (SM_MillHayA & SM_MillHayB).

Outputs to F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2/TexturesAAA/:
  - T_VDV2_BaledHayAAA_BC.png   (2048x2048 sRGB, calibrated to temperate hills LinP50 ~ 0.155)
  - T_VDV2_BaledHayAAA_N.png    (2048x2048 DirectX -Y normal map)
  - T_VDV2_BaledHayAAA_ORM.png  (1024x1024 Linear AO / Roughness / Metallic=0)
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

RAW_SRC = Path("C:/Users/allan/.gemini/antigravity/brain/00a491a6-4026-47fc-b028-196a3ef48b9e/normandy_hay_bale_albedo_1797484692813.jpg")
OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2/TexturesAAA")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def srgb_to_lin(x: np.ndarray) -> np.ndarray:
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * (x ** (1.0 / 2.4)) - 0.055)


def blur_periodic(arr: np.ndarray, radius: float) -> np.ndarray:
    h, w = arr.shape
    pad = max(4, int(radius * 3))
    padded = np.pad(arr, ((pad, pad), (pad, pad)), mode="wrap")
    im = Image.fromarray(np.clip(padded * 255.0, 0, 255).astype(np.uint8), mode="L")
    b = np.asarray(im.filter(ImageFilter.GaussianBlur(radius=radius)), dtype=np.float32) / 255.0
    return b[pad:pad + h, pad:pad + w]


def make_seamless_blend(rgb: np.ndarray, border: float = 0.08) -> np.ndarray:
    """Subtle half-shift mirror-free feather so edges wrap 100% seamlessly even if source had tiny edge drift."""
    H, W = rgb.shape[:2]
    b = max(8, int(min(H, W) * border))
    # Cross-fade boundary band with rolled copy only in the outer 8% strip
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, W, dtype=np.float32)[None, :]
    wy = np.clip(np.minimum(y, 1.0 - y) / border, 0.0, 1.0)
    wx = np.clip(np.minimum(x, 1.0 - x) / border, 0.0, 1.0)
    w = (wy * wx)[..., None]
    w = w * w * (3.0 - 2.0 * w)
    rolled = np.roll(np.roll(rgb, H // 2, axis=0), W // 2, axis=1)
    # Only blend outer rim gently where w < 1
    return rgb * w + rolled * (1.0 - w)


def main():
    im = Image.open(RAW_SRC).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    rgb = np.asarray(im, dtype=np.float32) / 255.0
    rgb = make_seamless_blend(rgb, border=0.06)

    # Calibrate linear luminance p50 to warm Normandy straw (0.160) with subtle contrast & saturation polish
    lin = srgb_to_lin(rgb)
    luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]
    p50 = float(np.percentile(luma, 50))
    scale = 0.160 / max(1e-4, p50)
    lin_cal = np.clip(lin * scale, 0.0, 1.0)
    # Gentle warm-golden straw grade matching Normandy village palette
    lin_cal[..., 0] *= 1.03
    lin_cal[..., 1] *= 1.00
    lin_cal[..., 2] *= 0.91
    lin_cal = np.clip(lin_cal, 0.0, 1.0)
    rgb_cal = lin_to_srgb(lin_cal)

    # Multi-scale height synthesis for crisp individual straw stalk ridges + deep interstitial crevices
    luma_c = 0.2126 * lin_cal[..., 0] + 0.7152 * lin_cal[..., 1] + 0.0722 * lin_cal[..., 2]
    macro = blur_periodic(luma_c, 32.0)
    detail = np.clip(0.5 + (luma_c - macro) * 3.1, 0.0, 1.0)
    h_fine = detail - blur_periodic(detail, 1.8)
    h_mid  = blur_periodic(detail, 1.8) - blur_periodic(detail, 7.5)
    h_broad = blur_periodic(detail, 7.5) - blur_periodic(detail, 24.0)
    cavity = np.clip((0.055 - luma_c) / 0.055, 0.0, 1.0) ** 1.3
    height = np.clip(0.50 + h_fine * 1.55 + h_mid * 1.35 + h_broad * 0.65 - cavity * 0.35, 0.0, 1.0)

    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    h_soft = blur_periodic(height, 2.2)
    gx_s = (np.roll(h_soft, -2, axis=1) - np.roll(h_soft, 2, axis=1)) * 0.25
    gy_s = (np.roll(h_soft, -2, axis=0) - np.roll(h_soft, 2, axis=0)) * 0.25

    STRENGTH = 4.2
    nx = -(gx * 0.72 + gx_s * 0.68) * STRENGTH
    ny = +(gy * 0.72 + gy_s * 0.68) * STRENGTH  # DirectX -Y
    nz = np.ones_like(nx)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    n_rgb = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)

    ao = np.clip(0.84 + (height - 0.50) * 0.55 - cavity * 0.50, 0.24, 1.0)
    rough = np.clip(0.89 - (height - 0.50) * 0.16 + cavity * 0.08, 0.74, 0.96)
    metal = np.zeros_like(rough)
    orm = np.stack([ao, rough, metal], axis=-1)

    bc_p  = OUT_DIR / "T_VDV2_BaledHayAAA_BC.png"
    n_p   = OUT_DIR / "T_VDV2_BaledHayAAA_N.png"
    orm_p = OUT_DIR / "T_VDV2_BaledHayAAA_ORM.png"
    Image.fromarray(np.clip(rgb_cal * 255.0, 0, 255).astype(np.uint8)).save(bc_p)
    Image.fromarray(np.clip(n_rgb * 255.0, 0, 255).astype(np.uint8)).save(n_p)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8)).resize((1024, 1024), Image.Resampling.LANCZOS).save(orm_p)

    lin_final = 0.2126 * lin_cal[..., 0] + 0.7152 * lin_cal[..., 1] + 0.0722 * lin_cal[..., 2]
    print(f"BALED_HAY_TEX_OK lin_p50={float(np.percentile(lin_final,50)):.3f} out={OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
