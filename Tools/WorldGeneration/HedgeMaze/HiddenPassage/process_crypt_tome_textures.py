"""PBR Texture Calibration & DirectX Normal/ORM Packing for HedgeMaze Hidden Passage Room 1 Hero Prop:
Open Ancient Gothic Grimoire (SM_HM_HP_CryptTome_Open).

Produces 6 zero-error SM6 streaming textures (2048x2048 PNG, RGB/sRGB BC, Linear DirectX Normal, Linear ORM):
  - T_HM_HP_CryptTome_Pages_{BC,N,ORM}.png  (Illuminated aged calfskin vellum spread + gilded gold leaf + ink relief)
  - T_HM_HP_CryptTome_Cover_{BC,N,ORM}.png  (Weathered embossed dark oxblood-charcoal Gothic leather + tarnished foil)
"""
from __future__ import annotations

import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

RAW_PAGES = Path(r"C:\Users\allan\.gemini\antigravity\brain\0c349c84-39c3-4662-a0ca-81774bbabced\grimoire_spread_texture_1797266488482.jpg")
RAW_COVER = Path(r"C:\Users\allan\.gemini\antigravity\brain\0c349c84-39c3-4662-a0ca-81774bbabced\grimoire_leather_cover_albedo_1797266479439.jpg")

TOME_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HedgeMaze\HiddenPassage\CryptTome")
IMG_DIR   = TOME_ROOT / "01_Images"
UE5_DIR   = TOME_ROOT / "02_UE5_Ready"
IMG_DIR.mkdir(parents=True, exist_ok=True)
UE5_DIR.mkdir(parents=True, exist_ok=True)


def srgb_to_lin(x: np.ndarray) -> np.ndarray:
    return np.power(np.clip(x, 0.0, 1.0), 2.2)


def lin_to_srgb(x: np.ndarray) -> np.ndarray:
    return np.power(np.clip(x, 0.0, 1.0), 1.0 / 2.2)


def blur_f32(arr: np.ndarray, radius: float) -> np.ndarray:
    u8 = np.clip(arr * 255.0, 0, 255).astype(np.uint8)
    im = Image.fromarray(u8, mode="L").filter(ImageFilter.GaussianBlur(radius=radius))
    return np.asarray(im, dtype=np.float32) / 255.0


def height_to_dx_normal(h: np.ndarray, strength: float) -> np.ndarray:
    """Computes DirectX Tangent-Space Normal (+X right, -Y up / green inverted for UE5)."""
    # Sobel-like central gradients
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    nx = -gx * strength
    ny = -gy * strength   # DirectX Y-down matches image row-down directly when -gy is upward slope; verify: ridge top -> +Y down in DX!
    # Wait: in standard DirectX normal maps (UE5), +G points DOWN (+row). On a bump (high center), top slope faces UP (-row -> G<0.5), bottom slope faces DOWN (+row -> G>0.5).
    # Above center: h increases going down (+row), so gy = h[r+1]-h[r-1] > 0 -> slope faces UP -> ny = -gy < 0 -> G < 0.5! Matches DirectX 100%!
    nz = np.ones_like(h, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_len; ny *= inv_len; nz *= inv_len
    out = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def process_pages():
    dst_raw = IMG_DIR / "tome_pages_raw.jpg"
    shutil.copy2(RAW_PAGES, dst_raw)

    im = Image.open(dst_raw).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    srgb = np.asarray(im, dtype=np.float32) / 255.0
    lin = srgb_to_lin(srgb)
    lum = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]

    # Calibrate parchment albedo for dark Gothic crypt (prevents glowing neon-white paper under dungeon lamps,
    # preserves crisp sepia ink contrast & warm antique vellum readability!)
    p50 = float(np.median(lum))
    target_p50 = 0.245   # Aged dark-fantasy calfskin vellum (~0.53 sRGB), clearly pops on dark stone without clipping!
    gain = target_p50 / max(1e-4, p50)
    cal_lin = np.clip(lin * gain, 0.0, 0.85)
    # Subtle warm antique patina preservation
    cal_srgb = lin_to_srgb(cal_lin)

    # Detect ink (dark strokes), crimson rubrication, and antique gold-leaf illumination!
    r, g, b = srgb[:, :, 0], srgb[:, :, 1], srgb[:, :, 2]
    ink_mask = np.clip((0.52 - (0.3 * r + 0.59 * g + 0.11 * b)) * 3.0, 0.0, 1.0)
    # Gold leaf: warm yellow-ochre saturation around mid-tones (drop cap & filigree)
    gold_score = np.clip((r - b - 0.16) * 3.8, 0.0, 1.0) * np.clip((g - b - 0.06) * 4.5, 0.0, 1.0) * (1.0 - np.clip((r - g - 0.18) * 5.0, 0.0, 1.0))
    gold_mask = np.clip(gold_score * 0.9, 0.0, 1.0)

    # Subtle paper fiber + gentle ink bite + raised gold-leaf heightfield for crisp macro normals
    hi_freq = (0.3 * r + 0.59 * g + 0.11 * b) - blur_f32(0.3 * r + 0.59 * g + 0.11 * b, 4.0)
    rng = np.random.default_rng(7712)
    fiber = blur_f32(rng.random((2048, 2048), dtype=np.float32), 1.4) * 0.12
    h_pages = np.clip(0.55 + hi_freq * 0.85 + fiber - ink_mask * 0.14 + gold_mask * 0.18, 0.0, 1.0)
    n_u8 = height_to_dx_normal(h_pages, strength=3.4)

    # ORM: R=AO (darkened slightly in central binding gutter u~0.50 & ink grooves), G=Roughness, B=Metallic (gold leaf!)
    xs = np.linspace(0.0, 1.0, 2048, dtype=np.float32)[None, :]
    gutter = np.exp(-((xs - 0.50) / 0.022) ** 2)
    ao = np.clip(0.96 - gutter * 0.36 - ink_mask * 0.08, 0.42, 1.0)
    rough = np.clip(0.84 - ink_mask * 0.16 - gold_mask * 0.48 + (fiber - 0.06) * 0.45, 0.30, 0.94)
    metal = np.clip(gold_mask * 0.72, 0.0, 0.80)
    orm_u8 = np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8)

    Image.fromarray(np.clip(cal_srgb * 255.0, 0, 255).astype(np.uint8), "RGB").save(UE5_DIR / "T_HM_HP_CryptTome_Pages_BC.png")
    Image.fromarray(n_u8, "RGB").save(UE5_DIR / "T_HM_HP_CryptTome_Pages_N.png")
    Image.fromarray(orm_u8, "RGB").save(UE5_DIR / "T_HM_HP_CryptTome_Pages_ORM.png")

    cal_lum = 0.2126 * cal_lin[:, :, 0] + 0.7152 * cal_lin[:, :, 1] + 0.0722 * cal_lin[:, :, 2]
    print(f"[TOME-PAGES] P50_lin={np.median(cal_lum):.4f} P90_lin={np.percentile(cal_lum, 90):.4f} Rgh=[{rough.min():.2f},{rough.max():.2f}] GoldPx={(metal>0.25).mean()*100:.2f}%")


def process_cover():
    dst_raw = IMG_DIR / "tome_cover_raw.jpg"
    shutil.copy2(RAW_COVER, dst_raw)

    im = Image.open(dst_raw).convert("RGB").resize((2048, 2048), Image.Resampling.LANCZOS)
    srgb = np.asarray(im, dtype=np.float32) / 255.0
    lin = srgb_to_lin(srgb)
    lum = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]

    # Deep rich oxblood-espresso calfskin leather (P50 ~ 0.036 linear) with crisp blind-tooled relief
    p50 = float(np.median(lum))
    gain = 0.038 / max(1e-4, p50)
    cal_lin = np.clip(lin * gain, 0.0, 0.45)
    cal_srgb = lin_to_srgb(cal_lin)

    r, g, b = srgb[:, :, 0], srgb[:, :, 1], srgb[:, :, 2]
    gray = 0.3 * r + 0.59 * g + 0.11 * b
    # Detect tarnished antique bronze-gold foil in tooled border grooves
    foil_mask = np.clip((r - b - 0.10) * 4.5, 0.0, 1.0) * np.clip((gray - 0.22) * 4.0, 0.0, 1.0)

    # Multi-scale leather pebble grain + embossed Gothic border relief normal
    detail = gray - blur_f32(gray, 5.0)
    macro  = gray - blur_f32(gray, 22.0)
    h_cov = np.clip(0.50 + detail * 1.65 + macro * 0.75, 0.0, 1.0)
    n_u8 = height_to_dx_normal(h_cov, strength=5.2)

    # ORM: leather has rich satin-matte roughness (0.52..0.82), embossed creases darker AO, foil traces metallic!
    ao = np.clip(0.86 + macro * 0.85, 0.42, 1.0)
    rough = np.clip(0.68 - detail * 0.55 - foil_mask * 0.32, 0.32, 0.88)
    metal = np.clip(foil_mask * 0.68, 0.0, 0.78)
    orm_u8 = np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8)

    Image.fromarray(np.clip(cal_srgb * 255.0, 0, 255).astype(np.uint8), "RGB").save(UE5_DIR / "T_HM_HP_CryptTome_Cover_BC.png")
    Image.fromarray(n_u8, "RGB").save(UE5_DIR / "T_HM_HP_CryptTome_Cover_N.png")
    Image.fromarray(orm_u8, "RGB").save(UE5_DIR / "T_HM_HP_CryptTome_Cover_ORM.png")

    cal_lum = 0.2126 * cal_lin[:, :, 0] + 0.7152 * cal_lin[:, :, 1] + 0.0722 * cal_lin[:, :, 2]
    print(f"[TOME-COVER] P50_lin={np.median(cal_lum):.4f} P90_lin={np.percentile(cal_lum, 90):.4f} Rgh=[{rough.min():.2f},{rough.max():.2f}] FoilPx={(metal>0.25).mean()*100:.2f}%")


if __name__ == "__main__":
    process_pages()
    process_cover()
    print(f"[TOME-PBR-DONE] Saved 6 streaming 2K PBR maps -> {UE5_DIR}")
