"""Generate crisp 2K PBR texture sets for MineZombies props (V2 high-detail micro-grain)."""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image

OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Props\Textures")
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


def height_to_normal(height: np.ndarray, strength: float = 4.0) -> np.ndarray:
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, -gy, np.ones_like(height)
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


def make_helmet_enamel(size: int = 2048) -> None:
    n_macro = fbm_2d(size, size, 6, 6, 101)
    n_med = fbm_2d(size, size, 6, 20, 102)
    n_fine = fbm_2d(size, size, 5, 64, 103)
    scratches_a = np.clip((fbm_2d(size, size, 5, 36, 104, aspect_x=6.5) - 0.69) * 6.5, 0.0, 1.0)
    scratches_b = np.clip((fbm_2d(size, size, 5, 32, 107, aspect_x=0.18) - 0.71) * 6.0, 0.0, 1.0)
    scratches = np.clip(scratches_a + scratches_b * 0.6, 0.0, 1.0)

    rust_mask = np.clip((n_macro * 0.50 + n_med * 0.50 - 0.58) * 6.0, 0.0, 1.0)
    soot_mask = np.clip((fbm_2d(size, size, 5, 8, 105) - 0.45) * 2.5, 0.0, 1.0)
    mud_mask = np.clip((fbm_2d(size, size, 5, 14, 106) - 0.58) * 3.8, 0.0, 1.0)

    enamel = np.stack([
        0.24 + 0.07 * n_macro + 0.03 * n_fine,
        0.22 + 0.06 * n_macro + 0.025 * n_fine,
        0.15 + 0.04 * n_macro + 0.02 * n_fine,
    ], axis=-1)
    rust = np.stack([
        0.26 + 0.14 * n_med + 0.04 * n_fine,
        0.10 + 0.06 * n_med,
        0.045 + 0.025 * n_fine,
    ], axis=-1)
    bare_steel = np.stack([0.46 + 0.10 * n_fine, 0.45 + 0.10 * n_fine, 0.43 + 0.09 * n_fine], axis=-1)
    mud = np.stack([0.16, 0.13, 0.085], axis=-1)[None, None, :]
    soot = np.stack([0.055, 0.055, 0.050], axis=-1)[None, None, :]

    bc = enamel * (1.0 - rust_mask[..., None]) + rust * rust_mask[..., None]
    bc = bc * (1.0 - mud_mask[..., None] * 0.52) + mud * (mud_mask[..., None] * 0.52)
    bc = bc * (1.0 - soot_mask[..., None] * 0.48) + soot * (soot_mask[..., None] * 0.48)
    bc = bc * (1.0 - scratches[..., None] * 0.65) + bare_steel * (scratches[..., None] * 0.65)

    rough = np.clip(0.42 + 0.18 * n_fine + 0.36 * rust_mask + 0.28 * mud_mask + 0.20 * soot_mask - 0.26 * scratches, 0.16, 0.96)
    metal = np.clip(0.35 * (1.0 - rust_mask) * (1.0 - mud_mask) + 0.85 * scratches, 0.0, 0.95)
    ao = np.clip(1.0 - 0.32 * rust_mask - 0.20 * soot_mask - 0.14 * (1.0 - n_fine), 0.30, 1.0)
    height = 0.55 + 0.12 * n_macro - 0.20 * rust_mask - 0.10 * scratches + 0.10 * n_fine

    save_rgb("T_MineProp_Helmet_BC", bc * 255.0)
    save_rgb("T_MineProp_Helmet_N", height_to_normal(height, strength=5.0))
    save_orm("T_MineProp_Helmet_ORM", ao, rough, metal)


def make_forged_iron(size: int = 2048) -> None:
    n_macro = fbm_2d(size, size, 6, 8, 201)
    n_hammer = fbm_2d(size, size, 5, 28, 202)
    n_pit = fbm_2d(size, size, 5, 72, 203)
    scratch = np.clip((fbm_2d(size, size, 5, 40, 204, aspect_x=5.5) - 0.66) * 5.8, 0.0, 1.0)
    rust_m = np.clip((n_macro * 0.50 + n_hammer * 0.50 - 0.55) * 5.2, 0.0, 1.0)

    dark_iron = np.stack([
        0.12 + 0.07 * n_hammer + 0.03 * n_pit,
        0.115 + 0.065 * n_hammer + 0.03 * n_pit,
        0.11 + 0.06 * n_hammer + 0.028 * n_pit,
    ], axis=-1)
    rust = np.stack([
        0.28 + 0.13 * n_pit,
        0.11 + 0.055 * n_pit,
        0.045 + 0.025 * n_pit,
    ], axis=-1)
    bright_edge = np.stack([0.54, 0.53, 0.51], axis=-1)[None, None, :]

    bc = dark_iron * (1.0 - rust_m[..., None] * 0.72) + rust * (rust_m[..., None] * 0.72)
    bc = bc * (1.0 - scratch[..., None] * 0.62) + bright_edge * (scratch[..., None] * 0.62)

    rough = np.clip(0.34 + 0.24 * n_pit + 0.44 * rust_m - 0.22 * scratch, 0.14, 0.96)
    metal = np.clip(0.90 * (1.0 - rust_m * 0.82) + 0.12 * scratch, 0.06, 0.98)
    ao = np.clip(1.0 - 0.34 * rust_m - 0.18 * (1.0 - n_hammer), 0.28, 1.0)
    height = 0.50 + 0.24 * n_hammer - 0.16 * rust_m - 0.11 * scratch + 0.12 * n_pit

    save_rgb("T_MineProp_Iron_BC", bc * 255.0)
    save_rgb("T_MineProp_Iron_N", height_to_normal(height, strength=5.6))
    save_orm("T_MineProp_Iron_ORM", ao, rough, metal)


def make_weathered_wood(size: int = 2048) -> None:
    y = np.linspace(0, 1, size, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, size, dtype=np.float32)[None, :]
    warp = fbm_2d(size, size, 5, 5, 301) * 0.14
    rings = np.sin((x * 26.0 + warp * 16.0) * math.pi * 2.0) * 0.5 + 0.5
    fibers = fbm_2d(size, size, 6, 18, 302, aspect_x=0.12)
    fine_grain = fbm_2d(size, size, 5, 64, 306, aspect_x=0.15)
    cracks = np.clip((fbm_2d(size, size, 5, 24, 303, aspect_x=0.08) - 0.74) * 8.0, 0.0, 1.0)
    grime = np.clip((fbm_2d(size, size, 5, 7, 304) - 0.44) * 2.4, 0.0, 1.0)
    blood = np.clip((fbm_2d(size, size, 5, 8, 305) - 0.66) * 5.2, 0.0, 1.0) * np.exp(-((y - 0.36) ** 2) / 0.05)

    grain = 0.48 * fibers + 0.32 * rings + 0.20 * fine_grain
    wood = np.stack([
        0.20 + 0.17 * grain,
        0.13 + 0.11 * grain,
        0.075 + 0.06 * grain,
    ], axis=-1)
    soot = np.stack([0.055, 0.048, 0.040], axis=-1)[None, None, :]
    dried_blood = np.stack([0.13, 0.022, 0.018], axis=-1)[None, None, :]

    bc = wood * (1.0 - grime[..., None] * 0.48) + soot * (grime[..., None] * 0.48)
    bc = bc * (1.0 - cracks[..., None] * 0.70)
    bc = bc * (1.0 - blood[..., None] * 0.78) + dried_blood * (blood[..., None] * 0.78)

    rough = np.clip(0.56 + 0.26 * (1.0 - fibers) + 0.18 * cracks - 0.18 * blood, 0.28, 0.96)
    metal = np.zeros_like(rough)
    ao = np.clip(1.0 - 0.46 * cracks - 0.24 * grime, 0.22, 1.0)
    height = 0.55 + 0.18 * fibers + 0.12 * fine_grain + 0.08 * rings - 0.34 * cracks

    save_rgb("T_MineProp_Wood_BC", bc * 255.0)
    save_rgb("T_MineProp_Wood_N", height_to_normal(height, strength=5.4))
    save_orm("T_MineProp_Wood_ORM", ao, rough, metal)


def make_worn_leather(size: int = 1024) -> None:
    """Dark oil-soaked leather grip wrap with pebble grain & grime."""
    n_peb = fbm_2d(size, size, 5, 42, 601)
    n_crease = fbm_2d(size, size, 5, 10, 602, aspect_x=0.35)
    wear = np.clip((fbm_2d(size, size, 4, 8, 603) - 0.52) * 2.5, 0.0, 1.0)

    dark = np.stack([0.11 + 0.06 * n_peb, 0.075 + 0.04 * n_peb, 0.05 + 0.025 * n_peb], axis=-1)
    worn = np.stack([0.22 + 0.05 * n_peb, 0.14 + 0.04 * n_peb, 0.08 + 0.025 * n_peb], axis=-1)
    bc = dark * (1.0 - wear[..., None] * 0.55) + worn * (wear[..., None] * 0.55)
    bc *= (0.78 + 0.22 * n_crease)[..., None]

    rough = np.clip(0.45 + 0.32 * (1.0 - wear) + 0.14 * n_peb, 0.26, 0.94)
    metal = np.zeros_like(rough)
    ao = np.clip(0.65 + 0.35 * n_crease, 0.35, 1.0)
    height = 0.50 + 0.18 * n_peb + 0.20 * n_crease

    save_rgb("T_MineProp_Leather_BC", bc * 255.0)
    save_rgb("T_MineProp_Leather_N", height_to_normal(height, strength=4.2))
    save_orm("T_MineProp_Leather_ORM", ao, rough, metal)


def make_tarnished_brass(size: int = 1024) -> None:
    n1 = fbm_2d(size, size, 6, 8, 401)
    n2 = fbm_2d(size, size, 5, 36, 402)
    patina = np.clip((n1 - 0.54) * 3.8, 0.0, 1.0)
    brass = np.stack([0.58 + 0.14 * n2, 0.44 + 0.11 * n2, 0.19 + 0.06 * n2], axis=-1)
    tarnish = np.stack([0.15, 0.13, 0.08], axis=-1)[None, None, :]
    bc = brass * (1.0 - patina[..., None] * 0.72) + tarnish * (patina[..., None] * 0.72)
    rough = np.clip(0.24 + 0.48 * patina + 0.14 * n2, 0.16, 0.90)
    metal = np.clip(0.94 * (1.0 - patina * 0.62), 0.25, 0.98)
    ao = np.clip(1.0 - 0.28 * patina, 0.40, 1.0)
    height = 0.50 + 0.14 * n2 - 0.12 * patina
    save_rgb("T_MineProp_Brass_BC", bc * 255.0)
    save_rgb("T_MineProp_Brass_N", height_to_normal(height, strength=3.2))
    save_orm("T_MineProp_Brass_ORM", ao, rough, metal)


def make_lantern_glass_and_flame(size: int = 1024) -> None:
    y = np.linspace(0, 1, size, dtype=np.float32)[:, None]
    n = fbm_2d(size, size, 5, 12, 501)
    soot = np.clip((1.0 - y * 2.1) + 0.28 * n, 0.0, 1.0) * 0.78
    glow = np.exp(-((y - 0.56) ** 2) / 0.062) * (0.85 + 0.15 * n)
    bc = np.stack([
        0.54 * (1.0 - soot) + 0.07 * soot,
        0.44 * (1.0 - soot) + 0.055 * soot,
        0.30 * (1.0 - soot) + 0.04 * soot,
    ], axis=-1)
    emissive = np.stack([1.0 * glow, 0.54 * glow, 0.14 * glow], axis=-1)
    rough = np.clip(0.12 + 0.52 * soot + 0.14 * n, 0.08, 0.88)
    metal = np.zeros_like(rough)
    ao = np.clip(1.0 - 0.38 * soot, 0.42, 1.0)
    save_rgb("T_MineProp_LanternGlass_BC", bc * 255.0)
    save_rgb("T_MineProp_LanternGlass_Emissive", emissive * 255.0)
    save_rgb("T_MineProp_LanternGlass_N", height_to_normal(n * 0.45, strength=1.8))
    save_orm("T_MineProp_LanternGlass_ORM", ao, rough, metal)


if __name__ == "__main__":
    make_helmet_enamel(2048)
    make_forged_iron(2048)
    make_weathered_wood(2048)
    make_worn_leather(1024)
    make_tarnished_brass(1024)
    make_lantern_glass_and_flame(1024)
    print("Generated crisp 2K V2 MineZombies prop PBR texture sets in", OUT)
