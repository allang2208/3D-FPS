"""Generate 2K seamless anisotropic wood-grain PBR textures (BaseColor, Normal [OpenGL +Y], ORM)
for the 3 custom Pickaxe shafts:
  - T_PickaxeShaft_Walnut   (long_haft: deep seasoned dark-walnut leverage timber)
  - T_PickaxeShaft_Ash      (ash_haft: pale honey-blonde straight-grain European Ash)
  - T_PickaxeShaft_Ironwood (ironbound_haft: dense smoked/charred dark hardwood)

Reuses existing T_PickaxeGrip_ForgedIron & T_PickaxeGrip_Bronze for metal hardware (lean VRAM).
"""
from pathlib import Path
import json
import math
import numpy as np
from PIL import Image

OUT_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220/Textures")
OUT_DIR.mkdir(parents=True, exist_ok=True)
SIZE = 2048


def linear_to_srgb(arr: np.ndarray) -> np.ndarray:
    a = np.clip(arr, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1.0 / 2.4) - 0.055)


def fft_aniso_blur(img: np.ndarray, sigma_y: float, sigma_x: float) -> np.ndarray:
    """Periodic anisotropic Gaussian blur (sigma_y along grain V, sigma_x across grain U)."""
    h, w = img.shape
    fy = np.fft.fftfreq(h)
    fx = np.fft.rfftfreq(w)
    g = np.exp(-2.0 * (math.pi ** 2) * ((sigma_y * fy[:, None]) ** 2 + (sigma_x * fx[None, :]) ** 2))
    return np.fft.irfft2(np.fft.rfft2(img) * g, s=(h, w)).astype(np.float32)


def wood_fbm(seed: int, octaves: list[tuple[float, float, float]]) -> np.ndarray:
    """Anisotropic periodic noise: octaves are (sigma_y_along_grain, sigma_x_across, weight)."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((SIZE, SIZE), dtype=np.float32)
    w_sum = 0.0
    for sy, sx, w in octaves:
        white = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
        layer = fft_aniso_blur(white, sy, sx)
        std = float(layer.std())
        if std > 1e-6:
            layer /= std
        acc += layer * w
        w_sum += w
    acc /= max(w_sum, 1e-6)
    return np.clip(acc * 0.25 + 0.5, 0.0, 1.0).astype(np.float32)


def height_to_normal(height: np.ndarray, strength: float, smooth_sigma: float = 0.9) -> tuple[np.ndarray, float]:
    h = fft_aniso_blur(height.astype(np.float32), smooth_sigma, smooth_sigma)
    dhdx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dhdy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    nx = -dhdx * strength
    ny = dhdy * strength
    nz = np.ones_like(h, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len
    nz_mean = float(nz.mean())
    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8), nz_mean


def save_wood_set(prefix: str, base_linear: np.ndarray, height: np.ndarray, ao: np.ndarray,
                  roughness: np.ndarray, normal_strength: float, smooth_sigma: float = 1.0) -> dict:
    bc_srgb = np.clip(linear_to_srgb(base_linear) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    nrm_u8, nz_mean = height_to_normal(height, strength=normal_strength, smooth_sigma=smooth_sigma)
    metal = np.zeros_like(roughness)
    orm_u8 = np.stack([
        np.clip(ao * 255.0 + 0.5, 0, 255),
        np.clip(roughness * 255.0 + 0.5, 0, 255),
        np.clip(metal * 255.0 + 0.5, 0, 255),
    ], axis=-1).astype(np.uint8)

    Image.fromarray(bc_srgb, mode="RGB").save(OUT_DIR / f"{prefix}_BaseColor.png", optimize=False)
    Image.fromarray(nrm_u8, mode="RGB").save(OUT_DIR / f"{prefix}_Normal.png", optimize=False)
    Image.fromarray(orm_u8, mode="RGB").save(OUT_DIR / f"{prefix}_ORM.png", optimize=False)
    assert nz_mean >= 0.90, f"{prefix} normal Z-mean too low ({nz_mean:.4f})"
    return {
        "prefix": prefix,
        "base_color_mean_srgb": [round(float(bc_srgb[..., c].mean()), 1) for c in range(3)],
        "normal_nz_mean": round(nz_mean, 4),
        "ao_mean": round(float(ao.mean()), 3),
        "roughness_mean": round(float(roughness.mean()), 3),
    }


def make_timber_fields(seed: int, ring_freq: float, warp_amp: float, pore_strength: float):
    """Synthesize realistic straight-grain hardwood cathedral rings, vessel pores, and longitudinal fibers.
    Grain runs vertically along V (image rows Y) so cylindrical shaft UVs map grain cleanly along shaft Z!
    """
    u = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # Smooth macro warp along grain
    warp = wood_fbm(seed, [(180.0, 42.0, 0.65), (65.0, 18.0, 0.35)]) - 0.5
    # Longitudinal cathedral growth rings
    phase = (uu * ring_freq + warp * warp_amp) * 2.0 * math.pi
    rings = 0.5 + 0.5 * np.sin(phase + 0.45 * np.sin(phase * 2.0))
    rings = np.power(np.clip(rings, 0.0, 1.0), 0.72)

    # Fine vertical wood fibers
    fibers = wood_fbm(seed + 1, [(52.0, 2.2, 0.60), (18.0, 1.1, 0.40)])
    # Elongated vessel pores (dark recessed streaks along grain)
    pore_raw = wood_fbm(seed + 2, [(16.0, 1.4, 0.7), (6.0, 0.8, 0.3)])
    pores = np.clip((0.36 - pore_raw) / 0.36, 0.0, 1.0) ** 1.8 * pore_strength

    # Subtle macro handling sheen / aging variation
    macro = wood_fbm(seed + 3, [(110.0, 80.0, 0.6), (36.0, 28.0, 0.4)])
    height = (0.42 * rings + 0.38 * fibers + 0.14 * macro - 0.34 * pores).astype(np.float32)
    return rings, fibers, pores, macro, height


def build_walnut() -> dict:
    """Deep seasoned oiled American/European dark walnut for long_haft."""
    rings, fibers, pores, macro, height = make_timber_fields(seed=601, ring_freq=10.0, warp_amp=2.2, pore_strength=0.9)
    dark_ring = np.array([0.022, 0.011, 0.005], dtype=np.float32)
    mid_wood = np.array([0.068, 0.036, 0.016], dtype=np.float32)
    warm_heart = np.array([0.118, 0.066, 0.030], dtype=np.float32)

    t = np.clip(0.50 * rings + 0.30 * fibers + 0.20 * macro - 0.35 * pores, 0.0, 1.0)
    bc = np.where(
        t[..., None] < 0.5,
        dark_ring + (mid_wood - dark_ring) * (t[..., None] * 2.0),
        mid_wood + (warm_heart - mid_wood) * ((t[..., None] - 0.5) * 2.0),
    )
    ao = np.clip(0.66 + 0.34 * rings - 0.45 * pores, 0.30, 1.0)
    rough = np.clip(0.58 - 0.14 * rings - 0.08 * macro + 0.20 * pores, 0.36, 0.80)
    return save_wood_set("T_PickaxeShaft_Walnut", bc, height, ao, rough, normal_strength=6.2, smooth_sigma=1.05)


def build_ash() -> dict:
    """Pale honey-blonde straight-grain lightweight European Ash for ash_haft."""
    rings, fibers, pores, macro, height = make_timber_fields(seed=701, ring_freq=14.0, warp_amp=1.6, pore_strength=0.65)
    # Crisp light blonde-wheat timber (high contrast against walnut, original brown, and ironwood!)
    grain_col = np.array([0.165, 0.118, 0.064], dtype=np.float32)
    blonde_col = np.array([0.355, 0.278, 0.172], dtype=np.float32)
    silky_col = np.array([0.465, 0.378, 0.245], dtype=np.float32)

    t = np.clip(0.52 * rings + 0.28 * fibers + 0.20 * macro - 0.28 * pores, 0.0, 1.0)
    bc = np.where(
        t[..., None] < 0.45,
        grain_col + (blonde_col - grain_col) * (t[..., None] / 0.45),
        blonde_col + (silky_col - blonde_col) * ((t[..., None] - 0.45) / 0.55),
    )
    ao = np.clip(0.72 + 0.28 * rings - 0.36 * pores, 0.42, 1.0)
    rough = np.clip(0.52 - 0.12 * rings - 0.06 * macro + 0.16 * pores, 0.34, 0.72)
    return save_wood_set("T_PickaxeShaft_Ash", bc, height, ao, rough, normal_strength=5.4, smooth_sigma=1.05)


def build_ironwood() -> dict:
    """Dense smoked/scorched dark ironwood hardwood for ironbound_haft."""
    rings, fibers, pores, macro, height = make_timber_fields(seed=801, ring_freq=12.0, warp_amp=2.6, pore_strength=1.15)
    # Deep charred espresso-mahogany hardwood with subtle dark-amber grain streaks
    char_col = np.array([0.009, 0.006, 0.005], dtype=np.float32)
    dense_col = np.array([0.028, 0.016, 0.010], dtype=np.float32)
    rub_col = np.array([0.056, 0.032, 0.019], dtype=np.float32)

    t = np.clip(0.48 * rings + 0.32 * fibers + 0.20 * macro - 0.40 * pores, 0.0, 1.0)
    bc = np.where(
        t[..., None] < 0.55,
        char_col + (dense_col - char_col) * (t[..., None] / 0.55),
        dense_col + (rub_col - dense_col) * ((t[..., None] - 0.55) / 0.45),
    )
    ao = np.clip(0.56 + 0.44 * rings - 0.48 * pores, 0.22, 1.0)
    rough = np.clip(0.66 - 0.18 * rings - 0.08 * macro + 0.22 * pores, 0.38, 0.86)
    return save_wood_set("T_PickaxeShaft_Ironwood", bc, height, ao, rough, normal_strength=7.2, smooth_sigma=1.1)


def main():
    report = [build_walnut(), build_ash(), build_ironwood()]
    (OUT_DIR / "shaft_textures_manifest.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"Saved 3x3=9 2K wood PBR textures to {OUT_DIR}")


if __name__ == "__main__":
    main()
