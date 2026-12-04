"""Generate crisp 2K/1K PBR texture sets for ForemanZombie props & companion AMineCave."""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image

OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie\Props\Textures")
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


def make_foreman_helmet(size: int = 2048) -> None:
    n_macro = fbm_2d(size, size, 6, 6, 301)
    n_med = fbm_2d(size, size, 6, 22, 302)
    n_fine = fbm_2d(size, size, 5, 70, 303)
    scratches = np.clip(
        (fbm_2d(size, size, 5, 34, 304, aspect_x=6.0) - 0.68) * 6.5
        + (fbm_2d(size, size, 5, 28, 305, aspect_x=0.18) - 0.71) * 5.0,
        0.0, 1.0,
    )
    rust = np.clip((n_macro * 0.55 + n_med * 0.45 - 0.58) * 5.8, 0.0, 1.0)
    soot = np.clip((fbm_2d(size, size, 5, 8, 306) - 0.46) * 2.4, 0.0, 1.0)
    verdigris = np.clip((fbm_2d(size, size, 5, 16, 307) - 0.68) * 5.5, 0.0, 1.0)

    # Dark heavy oiled bronze-iron foreman shell (darker & richer than rank-and-file miner enamel)
    shell = np.stack([
        0.19 + 0.06 * n_macro + 0.025 * n_fine,
        0.16 + 0.05 * n_macro + 0.02 * n_fine,
        0.11 + 0.035 * n_macro + 0.015 * n_fine,
    ], axis=-1)
    rust_c = np.stack([0.27 + 0.12 * n_med, 0.10 + 0.05 * n_med, 0.045 + 0.02 * n_fine], axis=-1)
    verd_c = np.stack([0.13, 0.24, 0.19], axis=-1)[None, None, :]
    soot_c = np.stack([0.045, 0.045, 0.042], axis=-1)[None, None, :]
    bare = np.stack([0.48 + 0.08 * n_fine, 0.44 + 0.08 * n_fine, 0.36 + 0.06 * n_fine], axis=-1)

    bc = shell * (1.0 - rust[..., None]) + rust_c * rust[..., None]
    bc = bc * (1.0 - verdigris[..., None] * 0.55) + verd_c * (verdigris[..., None] * 0.55)
    bc = bc * (1.0 - soot[..., None] * 0.45) + soot_c * (soot[..., None] * 0.45)
    bc = bc * (1.0 - scratches[..., None] * 0.65) + bare * (scratches[..., None] * 0.65)

    rough = np.clip(0.36 + 0.16 * n_fine + 0.38 * rust + 0.22 * soot + 0.25 * verdigris - 0.22 * scratches, 0.14, 0.94)
    metal = np.clip(0.68 * (1.0 - rust * 0.85) * (1.0 - verdigris * 0.7) + 0.28 * scratches, 0.05, 0.96)
    ao = np.clip(1.0 - 0.30 * rust - 0.22 * soot - 0.12 * (1.0 - n_fine), 0.30, 1.0)
    h = 0.55 + 0.10 * n_macro - 0.18 * rust - 0.12 * scratches + 0.08 * n_fine

    save_rgb("T_ForemanHelmet_BC", bc * 255.0)
    save_orm("T_ForemanHelmet_ORM", ao, rough, metal)
    save_rgb("T_ForemanHelmet_N", height_to_normal(h, 5.2))


def make_tarnished_brass(size: int = 1024) -> None:
    n_macro = fbm_2d(size, size, 6, 8, 311)
    n_fine = fbm_2d(size, size, 5, 48, 312)
    tarnish = np.clip((n_macro * 0.65 + n_fine * 0.35 - 0.54) * 4.5, 0.0, 1.0)
    scratches = np.clip((fbm_2d(size, size, 4, 28, 313, aspect_x=5.0) - 0.72) * 7.0, 0.0, 1.0)

    brass = np.stack([
        0.64 + 0.10 * n_macro + 0.04 * n_fine,
        0.48 + 0.08 * n_macro + 0.03 * n_fine,
        0.19 + 0.04 * n_macro + 0.02 * n_fine,
    ], axis=-1)
    dark_patina = np.stack([0.16, 0.14, 0.09], axis=-1)[None, None, :]
    bright_brass = np.stack([0.82, 0.67, 0.32], axis=-1)[None, None, :]

    bc = brass * (1.0 - tarnish[..., None] * 0.72) + dark_patina * (tarnish[..., None] * 0.72)
    bc = bc * (1.0 - scratches[..., None] * 0.65) + bright_brass * (scratches[..., None] * 0.65)

    rough = np.clip(0.24 + 0.14 * n_fine + 0.42 * tarnish - 0.14 * scratches, 0.12, 0.88)
    metal = np.clip(0.92 - 0.42 * tarnish + 0.08 * scratches, 0.35, 0.98)
    ao = np.clip(1.0 - 0.28 * tarnish - 0.10 * (1.0 - n_fine), 0.42, 1.0)
    h = 0.55 + 0.08 * n_macro + 0.08 * n_fine - 0.12 * tarnish - 0.10 * scratches

    save_rgb("T_ForemanBrass_BC", bc * 255.0)
    save_orm("T_ForemanBrass_ORM", ao, rough, metal)
    save_rgb("T_ForemanBrass_N", height_to_normal(h, 4.5))


def make_braided_whip_leather(size: int = 2048) -> None:
    """Authentic seamless 8-plait diamond-braided bullwhip cowhide leather."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size

    # Seamless integer-cycle diamond plait weave (8 plaits around U, 16 twists along V)
    p1 = 2.0 * np.pi * (8.0 * u + 16.0 * v)
    p2 = 2.0 * np.pi * (8.0 * u - 16.0 * v)
    # Over-under herringbone interlock
    s1 = np.abs(np.sin(p1))
    s2 = np.abs(np.sin(p2))
    checker = np.sin(p1 * 0.5) * np.sin(p2 * 0.5)
    strand_a = np.power(np.clip(np.sin(p1), 0.0, 1.0), 0.55)
    strand_b = np.power(np.clip(np.sin(p2), 0.0, 1.0), 0.55)
    over_a = 1.0 / (1.0 + np.exp(-6.0 * checker))
    weave_h = np.maximum(
        np.power(s1, 0.65) * (0.68 + 0.32 * over_a),
        np.power(s2, 0.65) * (0.68 + 0.32 * (1.0 - over_a)),
    )
    crease = np.clip(1.0 - weave_h, 0.0, 1.0)
    crevice = np.power(crease, 1.6)

    n_macro = fbm_2d(size, size, 5, 8, 321)
    n_pores = fbm_2d(size, size, 5, 96, 322)
    grime = np.clip((fbm_2d(size, size, 5, 12, 323) - 0.52) * 3.0 + crevice * 0.55, 0.0, 1.0)

    # Rich oiled dark oxblood-chestnut cowhide with worn tan ridge highlights
    ridge = np.clip((weave_h - 0.62) * 2.8, 0.0, 1.0)
    leather = np.stack([
        0.20 + 0.14 * ridge + 0.05 * n_macro + 0.02 * n_pores,
        0.105 + 0.085 * ridge + 0.03 * n_macro + 0.015 * n_pores,
        0.058 + 0.045 * ridge + 0.018 * n_macro,
    ], axis=-1)
    grime_c = np.stack([0.055, 0.042, 0.032], axis=-1)[None, None, :]
    bc = leather * (1.0 - grime[..., None] * 0.62) + grime_c * (grime[..., None] * 0.62)

    rough = np.clip(0.46 - 0.14 * ridge + 0.24 * grime + 0.12 * n_pores, 0.24, 0.88)
    metal = np.zeros((size, size), dtype=np.float32)
    ao = np.clip(1.0 - 0.58 * crevice - 0.16 * grime, 0.22, 1.0)
    h = 0.25 + 0.62 * weave_h + 0.07 * n_pores - 0.06 * grime

    save_rgb("T_ForemanWhipLeather_BC", bc * 255.0)
    save_orm("T_ForemanWhipLeather_ORM", ao, rough, metal)
    save_rgb("T_ForemanWhipLeather_N", height_to_normal(h, 8.5))


def make_minecave_rock(size: int = 2048) -> None:
    n_strat = fbm_2d(size, size, 6, 7, 331, aspect_x=0.35)
    n_crag = fbm_2d(size, size, 6, 16, 332)
    n_fine = fbm_2d(size, size, 5, 72, 333)
    cracks = np.clip(1.0 - np.abs(fbm_2d(size, size, 5, 14, 334) - 0.5) * 14.0, 0.0, 1.0)
    moss = np.clip((fbm_2d(size, size, 5, 10, 335) - 0.63) * 4.2, 0.0, 1.0)

    # Dark charcoal-slate mine basalt with dusty grey fracture highlights and faint damp jade mineral veins
    slate = np.stack([
        0.13 + 0.09 * n_crag + 0.05 * n_strat + 0.03 * n_fine,
        0.135 + 0.095 * n_crag + 0.05 * n_strat + 0.03 * n_fine,
        0.145 + 0.09 * n_crag + 0.045 * n_strat + 0.03 * n_fine,
    ], axis=-1)
    crack_c = np.stack([0.04, 0.045, 0.048], axis=-1)[None, None, :]
    moss_c = np.stack([0.09, 0.15, 0.10], axis=-1)[None, None, :]

    bc = slate * (1.0 - moss[..., None] * 0.45) + moss_c * (moss[..., None] * 0.45)
    bc = bc * (1.0 - cracks[..., None] * 0.72) + crack_c * (cracks[..., None] * 0.72)

    rough = np.clip(0.68 + 0.18 * n_fine + 0.14 * cracks - 0.16 * moss, 0.42, 0.96)
    metal = np.clip(0.06 * (1.0 - cracks) * n_crag, 0.0, 0.12)
    ao = np.clip(1.0 - 0.52 * cracks - 0.22 * (1.0 - n_crag), 0.24, 1.0)
    h = 0.45 + 0.25 * n_strat + 0.22 * n_crag + 0.08 * n_fine - 0.35 * cracks

    save_rgb("T_MineCave_Rock_BC", bc * 255.0)
    save_orm("T_MineCave_Rock_ORM", ao, rough, metal)
    save_rgb("T_MineCave_Rock_N", height_to_normal(h, 9.0))


def make_minecave_timber(size: int = 2048) -> None:
    grain_a = fbm_2d(size, size, 6, 8, 341, aspect_x=8.5)
    grain_b = fbm_2d(size, size, 5, 28, 342, aspect_x=10.0)
    knots = np.clip((fbm_2d(size, size, 4, 6, 343) - 0.62) * 3.5, 0.0, 1.0)
    grime = np.clip((fbm_2d(size, size, 5, 10, 344) - 0.48) * 2.5, 0.0, 1.0)

    wood = np.stack([
        0.22 + 0.11 * grain_a + 0.04 * grain_b - 0.06 * knots,
        0.15 + 0.08 * grain_a + 0.03 * grain_b - 0.045 * knots,
        0.095 + 0.05 * grain_a + 0.02 * grain_b - 0.03 * knots,
    ], axis=-1)
    soot = np.stack([0.065, 0.055, 0.045], axis=-1)[None, None, :]
    bc = wood * (1.0 - grime[..., None] * 0.48) + soot * (grime[..., None] * 0.48)

    rough = np.clip(0.66 + 0.18 * (1.0 - grain_b) + 0.14 * grime, 0.45, 0.96)
    metal = np.zeros((size, size), dtype=np.float32)
    ao = np.clip(1.0 - 0.30 * (1.0 - grain_a) - 0.22 * grime, 0.32, 1.0)
    h = 0.45 + 0.32 * grain_a + 0.18 * grain_b - 0.14 * knots

    save_rgb("T_MineCave_Timber_BC", bc * 255.0)
    save_orm("T_MineCave_Timber_ORM", ao, rough, metal)
    save_rgb("T_MineCave_Timber_N", height_to_normal(h, 6.8))


def make_minecave_iron(size: int = 1024) -> None:
    n_macro = fbm_2d(size, size, 5, 8, 351)
    n_fine = fbm_2d(size, size, 5, 48, 352)
    rust = np.clip((n_macro * 0.6 + n_fine * 0.4 - 0.46) * 4.2, 0.0, 1.0)

    iron = np.stack([0.24 + 0.10 * n_fine, 0.25 + 0.10 * n_fine, 0.27 + 0.10 * n_fine], axis=-1)
    rust_c = np.stack([0.28 + 0.12 * n_macro, 0.11 + 0.05 * n_macro, 0.05 + 0.02 * n_fine], axis=-1)
    bc = iron * (1.0 - rust[..., None]) + rust_c * rust[..., None]

    rough = np.clip(0.32 + 0.48 * rust + 0.14 * n_fine, 0.20, 0.94)
    metal = np.clip(0.86 * (1.0 - rust * 0.85), 0.08, 0.92)
    ao = np.clip(1.0 - 0.32 * rust - 0.12 * (1.0 - n_fine), 0.32, 1.0)
    h = 0.55 + 0.12 * n_fine - 0.20 * rust

    save_rgb("T_MineCave_Iron_BC", bc * 255.0)
    save_orm("T_MineCave_Iron_ORM", ao, rough, metal)
    save_rgb("T_MineCave_Iron_N", height_to_normal(h, 5.0))


def make_minecave_crystal(size: int = 1024) -> None:
    n_macro = fbm_2d(size, size, 5, 6, 361)
    veins = np.clip(1.0 - np.abs(fbm_2d(size, size, 5, 16, 362) - 0.5) * 10.0, 0.0, 1.0)
    facet = fbm_2d(size, size, 4, 24, 363, aspect_x=0.3)

    # Rich translucent-look emerald mine crystal with bright jade core veins
    bc = np.stack([
        0.04 + 0.07 * veins + 0.03 * facet,
        0.42 + 0.36 * n_macro + 0.20 * veins,
        0.22 + 0.18 * n_macro + 0.14 * veins,
    ], axis=-1)
    emissive = np.stack([
        0.04 + 0.14 * veins,
        0.55 + 0.42 * np.clip(n_macro * 0.6 + veins * 0.6, 0.0, 1.0),
        0.26 + 0.24 * np.clip(n_macro * 0.5 + veins * 0.5, 0.0, 1.0),
    ], axis=-1)
    rough = np.clip(0.12 + 0.16 * (1.0 - facet) + 0.10 * veins, 0.08, 0.38)
    metal = np.full((size, size), 0.15, dtype=np.float32)
    ao = np.clip(0.82 + 0.18 * n_macro, 0.72, 1.0)
    h = 0.50 + 0.22 * facet + 0.18 * veins

    save_rgb("T_MineCave_Crystal_BC", bc * 255.0)
    save_rgb("T_MineCave_Crystal_E", emissive * 255.0)
    save_orm("T_MineCave_Crystal_ORM", ao, rough, metal)
    save_rgb("T_MineCave_Crystal_N", height_to_normal(h, 4.5))


def main() -> None:
    make_foreman_helmet(2048)
    print("[OK] T_ForemanHelmet 2K", flush=True)
    make_tarnished_brass(1024)
    print("[OK] T_ForemanBrass 1K", flush=True)
    make_braided_whip_leather(2048)
    print("[OK] T_ForemanWhipLeather 2K", flush=True)
    make_minecave_rock(2048)
    print("[OK] T_MineCave_Rock 2K", flush=True)
    make_minecave_timber(2048)
    print("[OK] T_MineCave_Timber 2K", flush=True)
    make_minecave_iron(1024)
    print("[OK] T_MineCave_Iron 1K", flush=True)
    make_minecave_crystal(1024)
    print("[OK] T_MineCave_Crystal 1K", flush=True)
    print("ALL_FOREMAN_PROP_TEXTURES_OK", flush=True)


if __name__ == "__main__":
    main()
