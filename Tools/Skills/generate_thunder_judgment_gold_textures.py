"""Generate TRUE 4K (4096x4096) Sleek Mirror-Satin Luxury 22k Celestial Gold PBR Textures (R7 Smooth Polish Upgrade).
Designed for liquid-smooth, refined architectural luxury gold on Thunder Judgment V2 rings, collars, rivets, and sweeping horns:
  - ZERO heavy hammered crinkles, ZERO diamond crosshatch, ZERO bumpy pearl noise!
  - Pure, bright, regal champagne-royal gold with whisper-fine silk-brushed lathe luster & optical mirror-satin polish (Roughness 0.09..0.19).

Outputs (SourceAssets/ThunderJudgmentPrisonV2_20261129/Textures):
  - T_TJ_CelestialGold_4K.png      : 4096x4096 sRGB smooth luminous 22k champagne-royal gold albedo with whisper-fine brushed luster
  - T_TJ_CelestialGold_RHM_4K.png  : 4096x4096 Linear (R=Mirror-Satin Roughness 0.09..0.19, G=Ultra-Gentle Polish Micro-Height, B=Clean Sheen AO 0.90..1.00)
  - T_TJ_CelestialGold_N_4K.png    : 4096x4096 DirectX Tangent Normal Map (BC5) — optical-smooth whisper-fine silk polish micro-normal
"""
from pathlib import Path
import numpy as np
from PIL import Image

TEX_DIR = Path("d:/FPS3D/FPSGAME/SourceAssets/ThunderJudgmentPrisonV2_20261129/Textures")
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/ThunderJudgmentV2_20261129/R7_SmoothGold")


def tile_value_noise(n: int, fx: int, fy: int, rng: np.random.Generator) -> np.ndarray:
    """100% seamlessly periodic 2D value noise (supports anisotropic fx != fy for silk-brushed polish)."""
    g = rng.random((fy, fx), dtype=np.float32)
    ys = (np.arange(n, dtype=np.float32) * (fy / float(n))) % fy
    xs = (np.arange(n, dtype=np.float32) * (fx / float(n))) % fx
    y0 = np.floor(ys).astype(np.int32) % fy
    x0 = np.floor(xs).astype(np.int32) % fx
    y1 = (y0 + 1) % fy
    x1 = (x0 + 1) % fx
    ty = ys - np.floor(ys)
    tx = xs - np.floor(xs)
    sy = ty * ty * (3.0 - 2.0 * ty)
    sx = tx * tx * (3.0 - 2.0 * tx)
    v00 = g[y0[:, None], x0[None, :]]
    v10 = g[y0[:, None], x1[None, :]]
    v01 = g[y1[:, None], x0[None, :]]
    v11 = g[y1[:, None], x1[None, :]]
    return (v00 * (1.0 - sx[None, :]) + v10 * sx[None, :]) * (1.0 - sy[:, None]) + (
        v01 * (1.0 - sx[None, :]) + v11 * sx[None, :]
    ) * sy[:, None]


def tile_fbm_aniso(n: int, octaves: list, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((n, n), dtype=np.float32)
    wsum = 0.0
    for fx, fy, w in octaves:
        acc += tile_value_noise(n, fx, fy, rng) * w
        wsum += w
    return acc / max(wsum, 1e-6)


def generate_4k_smooth_celestial_gold(size: int = 4096) -> None:
    print(f"Generating TRUE {size}x{size} Sleek Mirror-Satin Luxury 22k Celestial Gold PBR Textures...", flush=True)
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Whisper-fine silky directional lathe-polish striations (ultra-smooth luxury jewelry/palace gold finish!)
    silk_fine = tile_fbm_aniso(
        size,
        [(12, 160, 0.34), (24, 320, 0.30), (48, 640, 0.22), (96, 1024, 0.14)],
        seed=7020261,
    )
    # 2) Broad, subtle warm luster undulation (prevents sterile flat CG look while staying 100% glossy-smooth!)
    luster_broad = tile_fbm_aniso(
        size,
        [(4, 4, 0.45), (8, 8, 0.30), (16, 16, 0.15), (32, 32, 0.10)],
        seed=7020262,
    )
    # 3) Ultra-delicate microscopic crystalline polish sheen
    micro_sheen = tile_fbm_aniso(
        size,
        [(128, 128, 0.50), (384, 384, 0.32), (1024, 1024, 0.18)],
        seed=7020263,
    )

    # Ultra-gentle polished surface height (near-flat optical smoothness, zero dents/grooves/crinkles!)
    H = np.clip(
        0.50
        + (silk_fine - 0.5) * 0.065
        + (luster_broad - 0.5) * 0.040
        + (micro_sheen - 0.5) * 0.025,
        0.0,
        1.0,
    ).astype(np.float32)

    # Optical-smooth DirectX Tangent Normal (BC5) — whisper-soft brushed silk glint, zero foil crinkle!
    gx = (np.roll(H, -1, axis=1) - np.roll(H, 1, axis=1)) * 0.5
    gy = (np.roll(H, -1, axis=0) - np.roll(H, 1, axis=0)) * 0.5
    strength = 1.6  # ultra-subtle optical silk sheen (vs 18.0 hammered crinkle in R6!)
    nx = -gx * strength
    ny = gy * strength
    nz = np.ones_like(H, dtype=np.float32)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm_rgb = np.stack([
        np.clip((nx / nlen) * 0.5 + 0.5, 0.0, 1.0),
        np.clip((ny / nlen) * 0.5 + 0.5, 0.0, 1.0),
        np.clip((nz / nlen) * 0.5 + 0.5, 0.0, 1.0),
    ], axis=-1)

    # Mirror-satin luxury gold roughness (0.09..0.19): smooth liquid specular reflections with subtle silk polish streaks!
    rough = np.clip(
        0.132
        + (silk_fine - 0.5) * 0.068
        + (luster_broad - 0.5) * 0.042
        + (micro_sheen - 0.5) * 0.018,
        0.09,
        0.20,
    ).astype(np.float32)

    # Clean, bright micro-AO (0.92..1.00 — zero dark dirty blotches!)
    clean_ao = np.clip(0.955 + (luster_broad - 0.5) * 0.07 + (silk_fine - 0.5) * 0.03, 0.90, 1.0).astype(np.float32)

    # Luminous, refined 20k/22k Champagne-Royal Gold Albedo (sRGB):
    # Clean, bright imperial champagne gold that gleams richly beside snow-white Italian Statuario marble & royal blue runes!
    col_hi  = np.array([0.99, 0.86, 0.50], dtype=np.float32)  # bright champagne-gold mirror sheen
    col_mid = np.array([0.96, 0.79, 0.39], dtype=np.float32)  # refined solid 22k palace gold
    col_low = np.array([0.91, 0.72, 0.31], dtype=np.float32)  # warm subtle royal gold undertone

    t_l = np.clip(luster_broad * 0.65 + silk_fine * 0.35, 0.0, 1.0)[..., None]
    albedo = np.where(
        t_l >= 0.5,
        col_mid * (2.0 - 2.0 * t_l) + col_hi * (2.0 * t_l - 1.0),
        col_low * (1.0 - 2.0 * t_l) + col_mid * (2.0 * t_l),
    )
    albedo = np.clip(albedo * (0.985 + micro_sheen[..., None] * 0.03), 0.0, 1.0).astype(np.float32)

    out_bc = TEX_DIR / "T_TJ_CelestialGold_4K.png"
    out_rhm = TEX_DIR / "T_TJ_CelestialGold_RHM_4K.png"
    out_n = TEX_DIR / "T_TJ_CelestialGold_N_4K.png"

    Image.fromarray(np.clip(albedo * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(out_bc)
    Image.fromarray(np.clip(np.stack([rough, H, clean_ao], axis=-1) * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(out_rhm)
    Image.fromarray(np.clip(nrm_rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(out_n)

    cs = 768
    c_bc = np.clip(albedo[:cs, :cs] * 255.0, 0, 255).astype(np.uint8)
    c_h  = np.repeat(np.clip(H[:cs, :cs, None] * 255.0, 0, 255).astype(np.uint8), 3, axis=-1)
    c_n  = np.clip(nrm_rgb[:cs, :cs] * 255.0, 0, 255).astype(np.uint8)
    c_r  = np.repeat(np.clip(rough[:cs, :cs, None] * 255.0, 0, 255).astype(np.uint8), 3, axis=-1)
    quad = np.concatenate([np.concatenate([c_bc, c_h], axis=1), np.concatenate([c_n, c_r], axis=1)], axis=0)
    prev_path = REVIEW_DIR / "crop_4k_smooth_gold_1to1.png"
    Image.fromarray(quad, mode="RGB").save(prev_path)

    print(f"Saved {out_bc}")
    print(f"Saved {out_rhm} (R min={rough.min():.3f} max={rough.max():.3f}, H min={H.min():.3f} max={H.max():.3f})")
    print(f"Saved {out_n} (N mean={nrm_rgb.mean(axis=(0,1)).round(4)})")
    print(f"Saved 1:1 preview {prev_path}")
    print("TJ_R7_4K_SMOOTH_GOLD_TEXTURES_DONE", flush=True)


if __name__ == "__main__":
    generate_4k_smooth_celestial_gold(4096)
