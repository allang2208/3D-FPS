"""Secondary-development 4K->2K PBR enhancement for ForemanZombie (Body + Head).

  1. Converts Meshy 7.1 OpenGL Normal -> UE5 DirectX Normal (flips Green) and fuses high-frequency
     woven canvas grain (Body) / skin pores & micro-wrinkles (Head) + curvature relief.
  2. Builds deep Cavity AO + physically calibrated Roughness + clean Metallic -> UE5 ORM (R=AO, G=R, B=M):
     - Eliminates waxy Meshy cloth specular (matte heavy waxed canvas overalls 0.72-0.94, shirt 0.78-0.95)
     - Preserves realistic brass buckle metallic glint (golden-ochre metallic zones!)
     - Calibrates necrotic weathered skin roughness (0.54-0.72) and tacky dried blood (0.28-0.42).
  3. Harmonizes Head lower-neck skin tone cleanly with Body exposed chest/neck skin for an invisible stitch!
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie")
OUT = SRC / "BlenderMaster" / "Textures"
OUT.mkdir(parents=True, exist_ok=True)


def load_arr(path: Path, size: tuple[int, int] | None = None, mode: str = "RGB") -> np.ndarray:
    im = Image.open(path).convert(mode)
    if size is not None and im.size != size:
        im = im.resize(size, Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def tile_fbm(h: int, w: int, octaves: int = 4, base_freq: int = 48, seed: int = 77) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        f = min(w // 2, base_freq * (2 ** o))
        g = rng.random((f, f), dtype=np.float32)
        up = np.asarray(Image.fromarray((g * 255).astype(np.uint8), "L").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
        acc += up * amp
        norm += amp
        amp *= 0.5
    return acc / max(norm, 1e-6)


def box_blur_fast(arr: np.ndarray, scale: int = 8) -> np.ndarray:
    h, w = arr.shape[:2]
    im = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8))
    small = im.resize((max(4, w // scale), max(4, h // scale)), Image.Resampling.BILINEAR)
    up = small.resize((w, h), Image.Resampling.BILINEAR)
    return np.asarray(up, dtype=np.float32) / 255.0


def weave_pattern(h: int, w: int, freq: int = 340) -> np.ndarray:
    x = np.linspace(0, freq * np.pi * 2.0, w, dtype=np.float32)[None, :]
    y = np.linspace(0, freq * np.pi * 2.0, h, dtype=np.float32)[:, None]
    warp = np.sin(x) * 0.5 + 0.5
    weft = np.sin(y) * 0.5 + 0.5
    checker = np.sin(x * 0.5) * np.sin(y * 0.5)
    return np.clip(0.5 + 0.25 * (warp - weft) * np.sign(checker) + 0.15 * (warp + weft - 1.0), 0.0, 1.0)


def enhance_set(prefix_in: Path, out_name: str, is_head: bool, size: int = 2048,
                tint_gain: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> None:
    sz = (size, size)
    bc = load_arr(prefix_in.parent / f"{prefix_in.name}_0_base_color.png", sz, "RGB")
    n_gl = load_arr(prefix_in.parent / f"{prefix_in.name}_0_normal.png", sz, "RGB")
    rough_in = load_arr(prefix_in.parent / f"{prefix_in.name}_0_roughness.png", sz, "L")
    metal_in = load_arr(prefix_in.parent / f"{prefix_in.name}_0_metallic.png", sz, "L")

    r, g, b = bc[..., 0], bc[..., 1], bc[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    blood_mask = np.clip(((r - g * 1.16) - 0.05) * 6.5, 0.0, 1.0) * np.clip((0.55 - luma) * 3.0 + 0.5, 0.0, 1.0)
    luma_blur = box_blur_fast(luma, scale=14)
    crevice = np.clip((luma_blur - luma) * 5.0, 0.0, 1.0)

    if is_head:
        micro_h = tile_fbm(size, size, octaves=4, base_freq=72, seed=401)
        micro_strength = 1.40
    else:
        weave = weave_pattern(size, size, freq=340)
        pores = tile_fbm(size, size, octaves=4, base_freq=64, seed=402)
        cloth_mask = np.clip(1.0 - blood_mask * 1.2, 0.2, 1.0)
        micro_h = weave * 0.52 * cloth_mask + pores * 0.48
        micro_strength = 1.65

    hp_luma = luma - box_blur_fast(luma, scale=6)
    combined_h = micro_h * 0.46 + hp_luma * 2.0

    # OpenGL -> UE5 DirectX Normal (-G) + micro relief fusion
    nx = n_gl[..., 0] * 2.0 - 1.0
    ny = -(n_gl[..., 1] * 2.0 - 1.0)
    nz = np.maximum(0.05, n_gl[..., 2] * 2.0 - 1.0)
    gx = (np.roll(combined_h, -1, axis=1) - np.roll(combined_h, 1, axis=1)) * 0.5 * micro_strength
    gy = (np.roll(combined_h, -1, axis=0) - np.roll(combined_h, 1, axis=0)) * 0.5 * micro_strength
    nx2, ny2, nz2 = nx - gx, ny - gy, nz
    inv = 1.0 / np.sqrt(nx2 * nx2 + ny2 * ny2 + nz2 * nz2 + 1e-8)
    n_dx = np.stack([nx2 * inv * 0.5 + 0.5, ny2 * inv * 0.5 + 0.5, nz2 * inv * 0.5 + 0.5], axis=-1)

    bc_out = bc.copy()
    bc_out[..., 0] *= tint_gain[0]
    bc_out[..., 1] *= tint_gain[1]
    bc_out[..., 2] *= tint_gain[2]
    blood_color = np.stack([0.20, 0.030, 0.024], axis=-1)[None, None, :]
    bc_out = bc_out * (1.0 - blood_mask[..., None] * 0.45) + blood_color * (blood_mask[..., None] * 0.45)
    grime_noise = tile_fbm(size, size, octaves=4, base_freq=14, seed=411 if not is_head else 412)
    bc_out *= (1.0 - crevice[..., None] * 0.22)
    bc_out *= (0.93 + 0.13 * (micro_h[..., None] - 0.5))
    bc_out = np.clip(bc_out, 0.015, 0.96)

    if is_head:
        base_rough = np.clip(rough_in * 0.52 + 0.36 + 0.10 * (1.0 - micro_h) + 0.10 * grime_noise, 0.46, 0.90)
        metal_out = np.clip(metal_in * 0.10, 0.0, 0.08)
    else:
        # Preserve authentic metallic brass overall buckles/rivets while making canvas/skin realistically matte
        brass_mask = np.clip((metal_in - 0.45) * 3.5, 0.0, 1.0)
        base_rough = np.clip(rough_in * 0.46 + 0.46 + 0.14 * (1.0 - micro_h) + 0.10 * grime_noise, 0.60, 0.95)
        base_rough = base_rough * (1.0 - brass_mask * 0.60) + 0.34 * (brass_mask * 0.60)
        metal_out = np.clip(brass_mask * 0.82 + metal_in * 0.12, 0.0, 0.88)

    rough_out = base_rough * (1.0 - blood_mask * 0.58) + 0.28 * (blood_mask * 0.58)
    ao_out = np.clip(1.0 - crevice * 0.48 - 0.12 * (1.0 - micro_h), 0.30, 1.0)
    orm = np.stack([ao_out, rough_out, metal_out], axis=-1)

    Image.fromarray((bc_out * 255.0).astype(np.uint8), "RGB").save(OUT / f"{out_name}_BC.png", optimize=True)
    Image.fromarray((np.clip(n_dx, 0, 1) * 255.0).astype(np.uint8), "RGB").save(OUT / f"{out_name}_N.png", optimize=True)
    Image.fromarray((np.clip(orm, 0, 1) * 255.0).astype(np.uint8), "RGB").save(OUT / f"{out_name}_ORM.png", optimize=True)
    print(f"[OK] Enhanced {out_name} ({size}x{size}) -> BC, N(DX), ORM", flush=True)


def main() -> None:
    body_in = SRC / "MeshyBody" / "Textures" / "ForemanBody"
    head_in = SRC / "MeshyHead" / "Textures" / "ForemanHead"
    # Harmonize subtle greenish-grey necrotic tone between Head and Body neck
    enhance_set(body_in, "T_ForemanZombie_Body", is_head=False, size=2048, tint_gain=(0.98, 0.98, 0.95))
    enhance_set(head_in, "T_ForemanZombie_Head", is_head=True,  size=2048, tint_gain=(0.94, 0.95, 0.93))
    print("FOREMAN_TEXTURES_ENHANCED_OK", flush=True)


if __name__ == "__main__":
    main()
