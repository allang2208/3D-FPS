"""Generate 2K seamless PBR textures (BaseColor, Normal [OpenGL +Y], ORM) for Phase 3 Pickaxe Fittings:
  - T_PickaxeFit_Whetstone   (whetstone_kit: fine-grit slate-blue/grey oil honing stone with honed sheen)
  - T_PickaxeFit_LuckyGem    (lucky_charm: translucent-look faceted golden-jade lucky crystal)
  - T_PickaxeFit_CrimsonCord (lucky_charm: braided deep-crimson waxed fortune cord & silk tassel)

Reuses existing ForgedIron, Bronze, and Leather textures for metal clamps, buckles, and straps.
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


def fft_blur(img: np.ndarray, sy: float, sx: float) -> np.ndarray:
    h, w = img.shape
    fy = np.fft.fftfreq(h)
    fx = np.fft.rfftfreq(w)
    g = np.exp(-2.0 * (math.pi ** 2) * ((sy * fy[:, None]) ** 2 + (sx * fx[None, :]) ** 2))
    return np.fft.irfft2(np.fft.rfft2(img) * g, s=(h, w)).astype(np.float32)


def periodic_fbm(seed: int, octaves: list[tuple[float, float, float]]) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((SIZE, SIZE), dtype=np.float32)
    w_sum = 0.0
    for sy, sx, w in octaves:
        white = rng.standard_normal((SIZE, SIZE)).astype(np.float32)
        layer = fft_blur(white, sy, sx)
        std = float(layer.std())
        if std > 1e-6:
            layer /= std
        acc += layer * w
        w_sum += w
    acc /= max(w_sum, 1e-6)
    return np.clip(acc * 0.25 + 0.5, 0.0, 1.0).astype(np.float32)


def height_to_normal(height: np.ndarray, strength: float, smooth_sigma: float = 1.0) -> tuple[np.ndarray, float]:
    h = fft_blur(height.astype(np.float32), smooth_sigma, smooth_sigma)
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


def save_set(prefix: str, base_linear: np.ndarray, height: np.ndarray, ao: np.ndarray,
             roughness: np.ndarray, metallic: np.ndarray, normal_strength: float, smooth_sigma: float = 1.0) -> dict:
    bc_srgb = np.clip(linear_to_srgb(base_linear) * 255.0 + 0.5, 0, 255).astype(np.uint8)
    nrm_u8, nz_mean = height_to_normal(height, strength=normal_strength, smooth_sigma=smooth_sigma)
    orm_u8 = np.stack([
        np.clip(ao * 255.0 + 0.5, 0, 255),
        np.clip(roughness * 255.0 + 0.5, 0, 255),
        np.clip(metallic * 255.0 + 0.5, 0, 255),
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
        "metallic_mean": round(float(metallic.mean()), 3),
    }


def build_whetstone() -> dict:
    """Fine-grit dark blue-slate honing stone with subtle oil-rubbed honing streaks & pale chalky grit."""
    macro = periodic_fbm(901, [(85.0, 85.0, 0.5), (28.0, 28.0, 0.3), (9.0, 9.0, 0.2)])
    fine_grit = periodic_fbm(902, [(2.8, 2.8, 0.6), (1.3, 1.3, 0.4)])
    # Subtle fine honing scratch streaks from sharpening iron tips
    streaks = periodic_fbm(903, [(42.0, 1.8, 0.7), (16.0, 1.0, 0.3)])
    height = (0.45 * macro + 0.35 * fine_grit + 0.20 * streaks).astype(np.float32)

    slate_dark = np.array([0.055, 0.064, 0.074], dtype=np.float32)
    slate_mid = np.array([0.125, 0.142, 0.158], dtype=np.float32)
    chalk_rub = np.array([0.230, 0.245, 0.255], dtype=np.float32)
    t = np.clip(0.45 * macro + 0.35 * fine_grit + 0.20 * streaks, 0.0, 1.0)
    bc = np.where(
        t[..., None] < 0.6,
        slate_dark + (slate_mid - slate_dark) * (t[..., None] / 0.6),
        slate_mid + (chalk_rub - slate_mid) * ((t[..., None] - 0.6) / 0.4),
    )
    ao = np.clip(0.70 + 0.30 * fine_grit, 0.52, 1.0)
    rough = np.clip(0.76 - 0.24 * streaks - 0.10 * macro, 0.42, 0.86)
    metal = np.zeros_like(rough)
    return save_set("T_PickaxeFit_Whetstone", bc, height, ao, rough, metal, normal_strength=5.8, smooth_sigma=1.0)


def build_lucky_gem() -> dict:
    """Rich faceted emerald-jade & golden-veined miner's lucky crystal (glossy mineral luster)."""
    veins = periodic_fbm(911, [(60.0, 24.0, 0.55), (20.0, 9.0, 0.30), (6.0, 3.0, 0.15)])
    cloud = periodic_fbm(912, [(120.0, 120.0, 0.6), (34.0, 34.0, 0.4)])
    micro_cleave = periodic_fbm(913, [(12.0, 4.0, 0.6), (3.5, 2.0, 0.4)])
    gold_streak = np.clip(1.0 - np.abs(veins - 0.52) * 14.0, 0.0, 1.0) ** 2.2
    height = (0.45 * cloud + 0.35 * micro_cleave + 0.20 * veins).astype(np.float32)

    deep_jade = np.array([0.022, 0.145, 0.095], dtype=np.float32)
    bright_jade = np.array([0.085, 0.380, 0.245], dtype=np.float32)
    gold_vein = np.array([0.620, 0.460, 0.125], dtype=np.float32)

    t = np.clip(0.55 * cloud + 0.45 * veins, 0.0, 1.0)
    jade = deep_jade + (bright_jade - deep_jade) * t[..., None]
    bc = jade * (1.0 - 0.72 * gold_streak[..., None]) + gold_vein * (0.72 * gold_streak[..., None])
    ao = np.clip(0.80 + 0.20 * cloud, 0.65, 1.0)
    rough = np.clip(0.24 - 0.10 * cloud + 0.08 * micro_cleave, 0.10, 0.36)
    # Subtle pyrite/gold inclusion metallic glint along gold veins!
    metal = np.clip(0.10 + 0.65 * gold_streak, 0.05, 0.80)
    return save_set("T_PickaxeFit_LuckyGem", bc, height, ao, rough, metal, normal_strength=3.6, smooth_sigma=1.1)


def build_crimson_cord() -> dict:
    """Deep crimson waxed fortune cord & woven silk tassel texture."""
    u = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)

    # Fine vertical twisted silk strands + subtle diagonal cord braiding
    strands = 0.5 + 0.5 * np.cos(2.0 * math.pi * (uu * 96.0 + vv * 18.0))
    cross = 0.5 + 0.5 * np.cos(2.0 * math.pi * (uu * 48.0 - vv * 32.0))
    braid = 0.65 * strands + 0.35 * cross
    macro = periodic_fbm(921, [(90.0, 40.0, 0.6), (24.0, 12.0, 0.4)])
    height = (0.75 * braid + 0.25 * macro).astype(np.float32)

    dark_crim = np.array([0.075, 0.008, 0.009], dtype=np.float32)
    mid_crim = np.array([0.235, 0.024, 0.024], dtype=np.float32)
    silk_hl = np.array([0.360, 0.052, 0.042], dtype=np.float32)
    t = np.clip(0.65 * braid + 0.35 * macro, 0.0, 1.0)
    bc = np.where(
        t[..., None] < 0.55,
        dark_crim + (mid_crim - dark_crim) * (t[..., None] / 0.55),
        mid_crim + (silk_hl - mid_crim) * ((t[..., None] - 0.55) / 0.45),
    )
    ao = np.clip(0.42 + 0.58 * braid, 0.28, 1.0)
    rough = np.clip(0.74 - 0.18 * braid - 0.08 * macro, 0.48, 0.86)
    metal = np.zeros_like(rough)
    return save_set("T_PickaxeFit_CrimsonCord", bc, height, ao, rough, metal, normal_strength=6.8, smooth_sigma=1.05)


def main():
    report = [build_whetstone(), build_lucky_gem(), build_crimson_cord()]
    (OUT_DIR / "fitting_textures_manifest.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"Saved 3x3=9 2K PBR fitting textures to {OUT_DIR}")


if __name__ == "__main__":
    main()
