"""Generate 2K PBR textures for DemolisherMinerZombie (blast-soot Body/Head/Hand + weathered Dynamite & FuseRope).

Reuses MineZombies master textures as read-only inputs and writes all outputs strictly to F: drive per WORKFLOW.md 4.1:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DemolisherMiner/Textures/
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image

MINER_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\BlenderMaster\Textures")
OUT_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner\Textures")
OUT_TEX.mkdir(parents=True, exist_ok=True)


def fbm_2d(h: int, w: int, octaves: int = 6, base_freq: int = 6, seed: int = 42, aspect_x: float = 1.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        fx = max(2, min(w, int(round(base_freq * (2 ** o) * aspect_x))))
        fy = max(2, min(h, int(round(base_freq * (2 ** o)))))
        grid = rng.random((fy, fx), dtype=np.float32)
        up = np.asarray(
            Image.fromarray((grid * 255.0).astype(np.uint8), mode="L").resize((w, h), Image.Resampling.BICUBIC),
            dtype=np.float32,
        ) / 255.0
        acc += up * amp
        norm += amp
        amp *= 0.54
    return np.clip(acc / max(norm, 1e-6), 0.0, 1.0)


def height_to_normal_dx(height: np.ndarray, strength: float = 4.0) -> np.ndarray:
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, gy, np.ones_like(height)  # DirectX normal (+Y down)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    out = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def save_rgb(path: Path, arr: np.ndarray) -> None:
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB").save(path)


def save_orm(path: Path, ao: np.ndarray, rough: np.ndarray, metal: np.ndarray) -> None:
    orm = np.stack([
        np.clip(ao * 255.0, 0, 255),
        np.clip(rough * 255.0, 0, 255),
        np.clip(metal * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    Image.fromarray(orm, mode="RGB").save(path)


def make_soot_body_variant(part: str, seed: int, soot_amount: float, scorch_tint: tuple[float, float, float]) -> None:
    """Create gunpowder/blast-soot weathered variant directly from MineZombies 2K/1K master textures."""
    bc_im = Image.open(MINER_TEX / f"T_MinerZombie_{part}_BC.png").convert("RGB")
    n_im = Image.open(MINER_TEX / f"T_MinerZombie_{part}_N.png").convert("RGB")
    orm_im = Image.open(MINER_TEX / f"T_MinerZombie_{part}_ORM.png").convert("RGB")

    w, h = bc_im.size
    bc = np.asarray(bc_im, dtype=np.float32) / 255.0
    orm = np.asarray(orm_im, dtype=np.float32) / 255.0

    # Multi-scale black-powder soot clouds + rust/nitro smudges
    n_macro = fbm_2d(h, w, 5, 5, seed)
    n_med = fbm_2d(h, w, 5, 16, seed + 17)
    n_speck = fbm_2d(h, w, 4, 48, seed + 31)

    soot_mask = np.clip((n_macro * 0.55 + n_med * 0.45 - 0.36) * 2.6, 0.0, 1.0) * soot_amount
    # Add fine charcoal powder grit in crevices (low AO regions)
    crevice = np.clip(1.0 - orm[..., 0], 0.0, 1.0)
    soot_mask = np.clip(soot_mask + crevice * 0.35 * soot_amount + (n_speck - 0.5) * 0.08, 0.0, 0.85)

    # Subtle warm blast-scorch shift (slightly burnt umber-charcoal, never crushed pure black)
    bc_out = bc.copy()
    bc_out[..., 0] *= scorch_tint[0]
    bc_out[..., 1] *= scorch_tint[1]
    bc_out[..., 2] *= scorch_tint[2]

    charcoal = np.array([0.065, 0.058, 0.052], dtype=np.float32)[None, None, :]
    rust_stain = np.array([0.22, 0.11, 0.065], dtype=np.float32)[None, None, :]
    rust_mask = np.clip((n_med - 0.62) * 3.4, 0.0, 1.0) * (0.35 if part == "Body" else 0.15)

    bc_out = bc_out * (1.0 - rust_mask[..., None]) + rust_stain * rust_mask[..., None]
    bc_out = bc_out * (1.0 - soot_mask[..., None]) + charcoal * soot_mask[..., None]

    # Soot dries out surface slightly (higher matte ash roughness), preserves wet blood contrast
    ao_out = np.clip(orm[..., 0] * (1.0 - 0.18 * soot_mask), 0.22, 1.0)
    rough_out = np.clip(orm[..., 1] * (1.0 - 0.40 * soot_mask) + 0.90 * (0.40 * soot_mask), 0.24, 0.97)
    metal_out = orm[..., 2]

    save_rgb(OUT_TEX / f"T_DemolisherMiner_{part}_BC.png", bc_out * 255.0)
    n_im.save(OUT_TEX / f"T_DemolisherMiner_{part}_N.png")
    save_orm(OUT_TEX / f"T_DemolisherMiner_{part}_ORM.png", ao_out, rough_out, metal_out)
    print(f"[OK] T_DemolisherMiner_{part} ({w}x{h})")


def make_dynamite_wax_paper(size: int = 2048) -> None:
    """Weathered dark oxblood/red wax-paper dynamite sticks with paper seams, soot smudges & faded hazard marks."""
    n_macro = fbm_2d(size, size, 6, 5, 301)
    n_med = fbm_2d(size, size, 6, 18, 302)
    n_fine = fbm_2d(size, size, 5, 64, 303)
    paper_fiber = fbm_2d(size, size, 4, 40, 304, aspect_x=0.25)

    u = np.linspace(0.0, 1.0, size, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]

    # Diagonal wrapped paper overlap seam + slight creases
    diag = (u * 2.0 + v * 1.15) % 1.0
    seam_ridge = np.exp(-((diag - 0.5) ** 2) / (2.0 * 0.008 ** 2))
    crease = np.clip((fbm_2d(size, size, 5, 24, 305, aspect_x=3.5) - 0.64) * 5.0, 0.0, 1.0)

    # Darkened weathered red-terracotta wax paper matching game-dev projectile.png
    base_red = np.stack([
        0.38 + 0.11 * n_macro + 0.04 * n_fine,
        0.105 + 0.045 * n_macro + 0.02 * n_fine,
        0.072 + 0.030 * n_macro + 0.015 * n_fine,
    ], axis=-1)

    # Faded dark stenciled warning band near middle
    band = ((v > 0.44) & (v < 0.56)).astype(np.float32) * (0.55 + 0.45 * n_med)
    band_col = np.array([0.14, 0.06, 0.045], dtype=np.float32)[None, None, :]

    # Heavy black-powder soot blotches + waxed edge wear
    soot = np.clip((n_macro * 0.52 + n_med * 0.48 - 0.48) * 3.8, 0.0, 1.0)
    wax_wear = np.clip((n_fine - 0.60) * 3.2 + crease * 0.45, 0.0, 1.0)

    soot_col = np.array([0.065, 0.055, 0.050], dtype=np.float32)[None, None, :]
    wax_col = np.array([0.46, 0.24, 0.16], dtype=np.float32)[None, None, :]

    bc = base_red * (1.0 - band[..., None] * 0.45) + band_col * (band[..., None] * 0.45)
    bc = bc * (1.0 - wax_wear[..., None] * 0.28) + wax_col * (wax_wear[..., None] * 0.28)
    bc = bc * (1.0 - soot[..., None] * 0.68) + soot_col * (soot[..., None] * 0.68)
    bc *= (1.0 - seam_ridge[..., None] * 0.25)

    # Waxed paper has subtle satin sheen (~0.48), roughened to ~0.82 where soot/creases sit
    rough = np.clip(0.46 + 0.14 * paper_fiber + 0.34 * soot + 0.18 * crease - 0.08 * wax_wear, 0.32, 0.94)
    metal = np.zeros((size, size), dtype=np.float32)
    ao = np.clip(1.0 - 0.30 * soot - 0.24 * seam_ridge - 0.12 * crease, 0.30, 1.0)
    height = 0.50 + 0.14 * paper_fiber + 0.28 * seam_ridge - 0.18 * crease + 0.08 * n_fine

    save_rgb(OUT_TEX / "T_Demolisher_Dynamite_BC.png", bc * 255.0)
    save_rgb(OUT_TEX / "T_Demolisher_Dynamite_N.png", height_to_normal_dx(height, strength=4.2))
    save_orm(OUT_TEX / "T_Demolisher_Dynamite_ORM.png", ao, rough, metal)
    print(f"[OK] T_Demolisher_Dynamite ({size}x{size})")


def make_fuse_rope(size: int = 1024) -> None:
    """Braided dark charred jute blasting fuse cord."""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]

    # Braided diagonal weave pattern
    twist_a = np.sin((u * 14.0 + v * 28.0) * np.pi * 2.0) * 0.5 + 0.5
    twist_b = np.sin((-u * 14.0 + v * 28.0) * np.pi * 2.0) * 0.5 + 0.5
    braid = np.maximum(twist_a, twist_b * 0.85)
    n_fib = fbm_2d(size, size, 5, 32, 401)

    bc = np.stack([
        0.19 + 0.12 * braid + 0.05 * n_fib,
        0.15 + 0.095 * braid + 0.04 * n_fib,
        0.105 + 0.065 * braid + 0.03 * n_fib,
    ], axis=-1)
    # Charred blackening toward top end (v > 0.72)
    char_m = np.clip((v - 0.68) * 3.5, 0.0, 1.0)
    bc = bc * (1.0 - char_m[..., None] * 0.82) + np.array([0.04, 0.035, 0.03], dtype=np.float32)[None, None, :] * (char_m[..., None] * 0.82)

    rough = np.clip(0.84 + 0.12 * n_fib - 0.06 * braid, 0.72, 0.98)
    metal = np.zeros((size, size), dtype=np.float32)
    ao = np.clip(0.55 + 0.45 * braid - 0.15 * char_m, 0.25, 1.0)
    height = 0.25 + 0.60 * braid + 0.15 * n_fib

    save_rgb(OUT_TEX / "T_Demolisher_FuseRope_BC.png", bc * 255.0)
    save_rgb(OUT_TEX / "T_Demolisher_FuseRope_N.png", height_to_normal_dx(height, strength=5.0))
    save_orm(OUT_TEX / "T_Demolisher_FuseRope_ORM.png", ao, rough, metal)
    print(f"[OK] T_Demolisher_FuseRope ({size}x{size})")


def main() -> None:
    # Keep head/body/hand skin harmonized so neck/wrist seams remain invisible
    make_soot_body_variant("Body", seed=501, soot_amount=0.58, scorch_tint=(0.94, 0.88, 0.83))
    make_soot_body_variant("Head", seed=502, soot_amount=0.38, scorch_tint=(0.95, 0.90, 0.86))
    make_soot_body_variant("Hand", seed=503, soot_amount=0.52, scorch_tint=(0.94, 0.89, 0.85))
    make_dynamite_wax_paper(2048)
    make_fuse_rope(1024)
    print(f"ALL TEXTURES WRITTEN TO: {OUT_TEX}")


if __name__ == "__main__":
    main()
