"""Generate crisp 2K PBR texture sets (BC / ORM / DX Normal) for SupportBeamBrute modular props.

Materials:
  1. T_SupportBeam_Timber_*   - Deep cracked weathered dark oak mine-support beam with coal dust & damp crevices
  2. T_SupportBeam_FreshWood_* - Bright pale-ochre freshly snapped/splintered inner wood fibers for fracture caps
  3. T_SupportBeam_Iron_*     - Heavy forged rusted dark iron (beam brace strap + spinal back brace + helmet rivets)
  4. T_SupportBeam_Helmet_*   - Crushed dark riveted oiled-steel mining helmet (lampless, scratched, mine-sooted)
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image

OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Props\Textures")
OUT.mkdir(parents=True, exist_ok=True)


def fbm_2d(h: int, w: int, octaves: int = 6, base_freq: int = 6, seed: int = 42, aspect_x: float = 1.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        fx = max(2, min(w, int(round(base_freq * (2 ** o) * aspect_x))))
        fy = max(2, min(h, int(round(base_freq * (2 ** o)))))
        grid = rng.random((fy, fx), dtype=np.float32)
        img = Image.fromarray((grid * 255.0).astype(np.uint8), mode="L")
        up = np.asarray(img.resize((w, h), Image.Resampling.BICUBIC), dtype=np.float32) / 255.0
        acc += up * amp
        norm += amp
        amp *= 0.54
    acc /= max(norm, 1e-6)
    return np.clip(acc, 0.0, 1.0)


def height_to_dx_normal(height: np.ndarray, strength: float = 4.5) -> np.ndarray:
    """DirectX (-Y green) tangent-space normal map ready for UE5."""
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, gy, np.ones_like(height)  # DX flips G channel
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx, ny, nz = nx * inv, ny * inv, nz * inv
    out = np.stack([(nx * 0.5 + 0.5), (ny * 0.5 + 0.5), (nz * 0.5 + 0.5)], axis=-1)
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def save_rgb(name: str, arr: np.ndarray) -> None:
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(OUT / f"{name}.png")


def save_orm(name: str, ao: np.ndarray, rough: np.ndarray, metal: np.ndarray) -> None:
    orm = np.stack([
        np.clip(ao * 255.0, 0, 255),
        np.clip(rough * 255.0, 0, 255),
        np.clip(metal * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    Image.fromarray(orm, mode="RGB").save(OUT / f"{name}.png")


def make_timber(size: int = 2048) -> None:
    # Strong longitudinal oak grain along U (X)
    grain_macro = fbm_2d(size, size, 6, 6, 401, aspect_x=0.14)
    grain_fine = fbm_2d(size, size, 6, 28, 402, aspect_x=0.09)
    cracks = np.clip((fbm_2d(size, size, 5, 18, 403, aspect_x=0.07) - 0.69) * 7.5, 0.0, 1.0)
    soot = np.clip((fbm_2d(size, size, 5, 8, 404) - 0.45) * 2.2, 0.0, 1.0)
    damp = np.clip((fbm_2d(size, size, 4, 5, 405) - 0.54) * 2.6, 0.0, 1.0)

    # Desaturated dark weathered mine oak
    base = np.stack([
        0.22 + 0.14 * grain_macro + 0.06 * grain_fine,
        0.16 + 0.11 * grain_macro + 0.045 * grain_fine,
        0.10 + 0.07 * grain_macro + 0.03 * grain_fine,
    ], axis=-1)
    crack_c = np.array([0.04, 0.03, 0.022], dtype=np.float32)[None, None, :]
    soot_c = np.array([0.055, 0.052, 0.048], dtype=np.float32)[None, None, :]

    bc = base * (1.0 - cracks[..., None] * 0.85) + crack_c * (cracks[..., None] * 0.85)
    bc = bc * (1.0 - soot[..., None] * 0.42) + soot_c * (soot[..., None] * 0.42)
    bc *= (1.0 - 0.18 * damp[..., None])

    height = np.clip(0.55 + 0.25 * grain_macro + 0.22 * grain_fine - 0.65 * cracks, 0.0, 1.0)
    ao = np.clip(0.88 - 0.55 * cracks - 0.16 * soot + 0.10 * grain_macro, 0.22, 1.0)
    rough = np.clip(0.86 - 0.14 * damp + 0.08 * cracks - 0.05 * grain_fine, 0.58, 0.96)
    metal = np.zeros_like(rough)

    save_rgb("T_SupportBeam_Timber_BC", bc * 255.0)
    save_orm("T_SupportBeam_Timber_ORM", ao, rough, metal)
    save_rgb("T_SupportBeam_Timber_N", height_to_dx_normal(height, 6.0))
    print("[OK] T_SupportBeam_Timber_*", flush=True)


def make_fresh_wood(size: int = 1024) -> None:
    """Pale ochre freshly snapped splintered inner wood core (high visual read during BeamBreak!)."""
    fibers = fbm_2d(size, size, 6, 14, 411, aspect_x=0.10)
    splinters = fbm_2d(size, size, 5, 36, 412, aspect_x=0.08)
    crevice = np.clip((fbm_2d(size, size, 4, 22, 413, aspect_x=0.12) - 0.65) * 5.0, 0.0, 1.0)

    bc = np.stack([
        0.58 + 0.20 * fibers + 0.08 * splinters,
        0.44 + 0.16 * fibers + 0.06 * splinters,
        0.24 + 0.10 * fibers + 0.04 * splinters,
    ], axis=-1)
    bc *= (1.0 - 0.45 * crevice[..., None])
    height = np.clip(0.45 + 0.35 * fibers + 0.25 * splinters - 0.45 * crevice, 0.0, 1.0)
    ao = np.clip(0.92 - 0.40 * crevice, 0.35, 1.0)
    rough = np.clip(0.88 + 0.06 * splinters, 0.78, 0.96)
    metal = np.zeros_like(rough)

    save_rgb("T_SupportBeam_FreshWood_BC", bc * 255.0)
    save_orm("T_SupportBeam_FreshWood_ORM", ao, rough, metal)
    save_rgb("T_SupportBeam_FreshWood_N", height_to_dx_normal(height, 5.5))
    print("[OK] T_SupportBeam_FreshWood_*", flush=True)


def make_forged_iron(size: int = 2048) -> None:
    n_macro = fbm_2d(size, size, 6, 6, 421)
    n_med = fbm_2d(size, size, 6, 24, 422)
    n_fine = fbm_2d(size, size, 5, 68, 423)
    rust = np.clip((n_macro * 0.55 + n_med * 0.45 - 0.46) * 4.5, 0.0, 1.0)
    scratch = np.clip((fbm_2d(size, size, 5, 32, 424, aspect_x=5.0) - 0.69) * 6.5, 0.0, 1.0)

    iron = np.stack([
        0.17 + 0.06 * n_macro + 0.03 * n_fine,
        0.165 + 0.055 * n_macro + 0.03 * n_fine,
        0.16 + 0.05 * n_macro + 0.025 * n_fine,
    ], axis=-1)
    rust_c = np.stack([0.28 + 0.14 * n_med, 0.11 + 0.06 * n_med, 0.05 + 0.03 * n_fine], axis=-1)
    bright = np.array([0.52, 0.50, 0.47], dtype=np.float32)[None, None, :]

    bc = iron * (1.0 - rust[..., None] * 0.78) + rust_c * (rust[..., None] * 0.78)
    bc = bc * (1.0 - scratch[..., None] * 0.62) + bright * (scratch[..., None] * 0.62)

    height = np.clip(0.5 + 0.22 * n_macro + 0.20 * n_med + 0.12 * n_fine - 0.25 * scratch, 0.0, 1.0)
    ao = np.clip(0.88 - 0.30 * rust, 0.40, 1.0)
    rough = np.clip(0.46 + 0.40 * rust - 0.20 * scratch + 0.08 * n_fine, 0.24, 0.92)
    metal = np.clip(0.88 - 0.72 * rust + 0.12 * scratch, 0.08, 0.96)

    save_rgb("T_SupportBeam_Iron_BC", bc * 255.0)
    save_orm("T_SupportBeam_Iron_ORM", ao, rough, metal)
    save_rgb("T_SupportBeam_Iron_N", height_to_dx_normal(height, 4.2))
    print("[OK] T_SupportBeam_Iron_*", flush=True)


def make_helmet(size: int = 2048) -> None:
    n_macro = fbm_2d(size, size, 6, 6, 431)
    n_med = fbm_2d(size, size, 6, 22, 432)
    n_fine = fbm_2d(size, size, 5, 64, 433)
    dents = fbm_2d(size, size, 4, 10, 434)
    scratches = np.clip(
        (fbm_2d(size, size, 5, 36, 435, aspect_x=5.5) - 0.68) * 6.0
        + (fbm_2d(size, size, 5, 28, 436, aspect_x=0.18) - 0.71) * 5.0,
        0.0, 1.0,
    )
    rust = np.clip((n_macro * 0.55 + n_med * 0.45 - 0.55) * 5.2, 0.0, 1.0)
    soot = np.clip((fbm_2d(size, size, 5, 9, 437) - 0.46) * 2.3, 0.0, 1.0)

    # Crushed dark oiled gunmetal-olive steel (matches legacy mother helmet strictly!)
    shell = np.stack([
        0.16 + 0.06 * n_macro + 0.025 * n_fine,
        0.155 + 0.055 * n_macro + 0.022 * n_fine,
        0.135 + 0.045 * n_macro + 0.02 * n_fine,
    ], axis=-1)
    rust_c = np.stack([0.27 + 0.12 * n_med, 0.11 + 0.05 * n_med, 0.048 + 0.02 * n_fine], axis=-1)
    soot_c = np.array([0.045, 0.045, 0.042], dtype=np.float32)[None, None, :]
    bare = np.array([0.46, 0.45, 0.42], dtype=np.float32)[None, None, :]

    bc = shell * (1.0 - rust[..., None] * 0.75) + rust_c * (rust[..., None] * 0.75)
    bc = bc * (1.0 - soot[..., None] * 0.45) + soot_c * (soot[..., None] * 0.45)
    bc = bc * (1.0 - scratches[..., None] * 0.65) + bare * (scratches[..., None] * 0.65)

    height = np.clip(0.50 + 0.30 * dents + 0.14 * n_med - 0.25 * scratches, 0.0, 1.0)
    ao = np.clip(0.90 - 0.26 * rust - 0.18 * soot, 0.38, 1.0)
    rough = np.clip(0.42 + 0.38 * rust + 0.15 * soot - 0.22 * scratches, 0.22, 0.90)
    metal = np.clip(0.84 - 0.68 * rust - 0.20 * soot + 0.16 * scratches, 0.08, 0.95)

    save_rgb("T_SupportBeam_Helmet_BC", bc * 255.0)
    save_orm("T_SupportBeam_Helmet_ORM", ao, rough, metal)
    save_rgb("T_SupportBeam_Helmet_N", height_to_dx_normal(height, 4.6))
    print("[OK] T_SupportBeam_Helmet_*", flush=True)


def main() -> None:
    make_timber(2048)
    make_fresh_wood(1024)
    make_forged_iron(2048)
    make_helmet(2048)
    print("ALL_SUPPORT_BEAM_BRUTE_PROP_TEXTURES_OK", flush=True)


if __name__ == "__main__":
    main()
