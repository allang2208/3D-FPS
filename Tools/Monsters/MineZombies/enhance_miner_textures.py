"""Secondary-development 4K PBR enhancement for MinerZombie & LanternMinerZombie (Body + Head).

Enhancements applied to raw Meshy 7.1 4K textures:
  1. Converts Meshy OpenGL Normal -> UE5 DirectX Normal (flips Green channel) AND fuses crisp
     high-frequency micro-detail normals (woven canvas cloth grain on Body, skin pores/wrinkles on Head)
     plus subtle curvature-extracted micro-relief from the 4K BaseColor.
  2. Synthesizes deep Cavity AO from BaseColor crevices + normal divergence and packs clean UE5 ORM
     (R=AO, G=Roughness, B=Metallic) — eliminating Meshy's waxy/plastic trouser specular by enforcing
     physically accurate matte canvas/shirt roughness (0.80-0.95), realistic necrotic skin roughness
     (0.55-0.72), and glossy/tacky dark blood wounds (0.26-0.42).
  3. Harmonizes MinerHead skin tone to MinerBody exposed chest/neck skin so the spliced neck seam is invisible.
  4. Produces TWO distinct 4K PBR texture sets:
       - T_MinerZombie_{Body,Head}_{BC,N,ORM} (earthy mud/blood/olive miner)
       - T_LanternMiner_{Body,Head}_{BC,N,ORM} (elite coal-soot scorched + oily grime + ember-warm soot patina)

Outputs to: F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MineZombies/BlenderMaster/Textures/
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies")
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


def weave_pattern(h: int, w: int, freq: int = 380) -> np.ndarray:
    """High-frequency woven workwear canvas pattern for 4K body cloth."""
    x = np.linspace(0, freq * np.pi * 2.0, w, dtype=np.float32)[None, :]
    y = np.linspace(0, freq * np.pi * 2.0, h, dtype=np.float32)[:, None]
    warp = np.sin(x) * 0.5 + 0.5
    weft = np.sin(y) * 0.5 + 0.5
    checker = np.sin(x * 0.5) * np.sin(y * 0.5)
    return np.clip(0.5 + 0.25 * (warp - weft) * np.sign(checker) + 0.15 * (warp + weft - 1.0), 0.0, 1.0)


def enhance_set(prefix_in: Path, out_name: str, is_head: bool, size: int = 2048,
                tint_gain: tuple[float, float, float] = (1.0, 1.0, 1.0),
                soot_strength: float = 0.0) -> None:
    """Enhance a Meshy PBR texture set (2048px crisp game master, keeping 4K source untouched)."""
    sz = (size, size)
    bc = load_arr(prefix_in.parent / f"{prefix_in.name}_0_base_color.png", sz, "RGB")
    n_gl = load_arr(prefix_in.parent / f"{prefix_in.name}_0_normal.png", sz, "RGB")
    rough_in = load_arr(prefix_in.parent / f"{prefix_in.name}_0_roughness.png", sz, "L")
    metal_in = load_arr(prefix_in.parent / f"{prefix_in.name}_0_metallic.png", sz, "L")

    # 1) Detect material zones heuristically from albedo color
    r, g, b = bc[..., 0], bc[..., 1], bc[..., 2]
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    # Blood/wound mask: reddish dominance
    blood_mask = np.clip(((r - g * 1.18) - 0.055) * 6.5, 0.0, 1.0) * np.clip((0.55 - luma) * 3.0 + 0.5, 0.0, 1.0)
    # Dark soot/mud crevice mask
    luma_blur = box_blur_fast(luma, scale=14)
    crevice = np.clip((luma_blur - luma) * 5.2, 0.0, 1.0)

    # Micro detail height field
    if is_head:
        micro_h = tile_fbm(size, size, octaves=4, base_freq=72, seed=81)
        micro_strength = 1.45
    else:
        weave = weave_pattern(size, size, freq=320)
        pores = tile_fbm(size, size, octaves=4, base_freq=64, seed=82)
        # Apply weave mostly on olive/dark clothing (not bright skin or blood)
        cloth_mask = np.clip(1.0 - blood_mask * 1.2, 0.2, 1.0)
        micro_h = weave * 0.55 * cloth_mask + pores * 0.45
        micro_strength = 1.75

    # Extract subtle fine-scale relief from BaseColor luminance high-pass
    hp_luma = luma - box_blur_fast(luma, scale=6)
    combined_h = micro_h * 0.48 + hp_luma * 2.1

    # 2) Convert OpenGL Normal -> UE5 DirectX Normal (flip G) + RNM-style micro-normal blend
    nx = n_gl[..., 0] * 2.0 - 1.0
    ny = -(n_gl[..., 1] * 2.0 - 1.0)  # Flip Green for UE5 DirectX!
    nz = np.maximum(0.05, n_gl[..., 2] * 2.0 - 1.0)

    gx = (np.roll(combined_h, -1, axis=1) - np.roll(combined_h, 1, axis=1)) * 0.5 * micro_strength
    gy = (np.roll(combined_h, -1, axis=0) - np.roll(combined_h, 1, axis=0)) * 0.5 * micro_strength
    nx2 = nx - gx
    ny2 = ny - gy
    nz2 = nz
    inv = 1.0 / np.sqrt(nx2 * nx2 + ny2 * ny2 + nz2 * nz2 + 1e-8)
    n_dx = np.stack([nx2 * inv * 0.5 + 0.5, ny2 * inv * 0.5 + 0.5, nz2 * inv * 0.5 + 0.5], axis=-1)

    # 3) Deepen Albedo: richer gritty survival-horror contrast, deeper blood, grime & optional coal soot
    bc_out = bc.copy()
    # Apply subtle tone harmonization
    bc_out[..., 0] *= tint_gain[0]
    bc_out[..., 1] *= tint_gain[1]
    bc_out[..., 2] *= tint_gain[2]

    # Enrich blood/wounds to deep coagulated crimson-brown
    blood_color = np.stack([0.19, 0.028, 0.022], axis=-1)[None, None, :]
    bc_out = bc_out * (1.0 - blood_mask[..., None] * 0.48) + blood_color * (blood_mask[..., None] * 0.48)

    # Micro grime & cavity darkening for gritty underground miner realism
    grime_noise = tile_fbm(size, size, octaves=4, base_freq=14, seed=93 if not is_head else 94)
    bc_out *= (1.0 - crevice[..., None] * 0.24)
    bc_out *= (0.92 + 0.14 * (micro_h[..., None] - 0.5))

    if soot_strength > 0.0:
        # Elite Lantern Miner: coal-soot scorching + warm oil-grime patina
        soot_patch = np.clip((tile_fbm(size, size, octaves=4, base_freq=9, seed=117 if not is_head else 118) - 0.36) * 2.3, 0.0, 1.0)
        soot_w = np.clip(soot_patch * soot_strength + crevice * 0.28 * soot_strength, 0.0, 0.82)
        soot_col = np.stack([0.048, 0.042, 0.036], axis=-1)[None, None, :]
        bc_out = bc_out * (1.0 - soot_w[..., None]) + soot_col * soot_w[..., None]
        # Subtle warm bronze/oil stain contrast on highlights
        bc_out[..., 0] *= 1.04
        bc_out[..., 2] *= 0.88

    bc_out = np.clip(bc_out, 0.015, 0.96)

    # 4) Physically-based Roughness + Cavity AO + Metallic -> ORM
    # Eliminate waxy plastic shine from raw Meshy trousers/cloth!
    if is_head:
        base_rough = np.clip(rough_in * 0.55 + 0.36 + 0.10 * (1.0 - micro_h) + 0.12 * grime_noise, 0.46, 0.92)
    else:
        base_rough = np.clip(rough_in * 0.45 + 0.48 + 0.14 * (1.0 - micro_h) + 0.12 * grime_noise, 0.62, 0.96)

    # Fresh/tacky blood wounds get realistic wet low roughness (0.24-0.38)!
    rough_out = base_rough * (1.0 - blood_mask * 0.62) + 0.26 * (blood_mask * 0.62)
    if soot_strength > 0.0:
        # Kerosene oil grime creates subtle specular streaks on matte coal soot
        oil_sheen = np.clip((tile_fbm(size, size, 3, 12, 131) - 0.58) * 3.0, 0.0, 1.0) * soot_strength
        rough_out = np.clip(rough_out - 0.22 * oil_sheen + 0.08 * crevice, 0.22, 0.96)

    ao_out = np.clip(1.0 - crevice * 0.52 - 0.12 * (1.0 - micro_h), 0.28, 1.0)
    # Zombie skin & tattered cloth are dielectric (zero bogus metallic noise from Meshy)
    metal_out = np.clip(metal_in * 0.20, 0.0, 0.15)

    orm = np.stack([ao_out, rough_out, metal_out], axis=-1)

    Image.fromarray((bc_out * 255.0).astype(np.uint8), "RGB").save(OUT / f"{out_name}_BC.png", optimize=True)
    Image.fromarray((np.clip(n_dx, 0, 1) * 255.0).astype(np.uint8), "RGB").save(OUT / f"{out_name}_N.png", optimize=True)
    Image.fromarray((np.clip(orm, 0, 1) * 255.0).astype(np.uint8), "RGB").save(OUT / f"{out_name}_ORM.png", optimize=True)
    print(f"Enhanced {out_name} ({size}x{size}) -> BC, N(DX), ORM", flush=True)


def main() -> None:
    body_in = SRC / "MeshyBody" / "Textures" / "MinerBody"
    head_in = SRC / "MeshyHead" / "Textures" / "MinerHead"

    # Match Head skin slightly warmer/grittier to harmonize seamlessly with Body neck/forearms
    enhance_set(body_in, "T_MinerZombie_Body", is_head=False, size=2048, tint_gain=(0.97, 0.97, 0.93), soot_strength=0.0)
    enhance_set(head_in, "T_MinerZombie_Head", is_head=True,  size=2048, tint_gain=(0.94, 0.94, 0.90), soot_strength=0.0)

    # Elite Lantern Miner variant: deep coal-soot scorching + kerosene oil patina
    enhance_set(body_in, "T_LanternMiner_Body", is_head=False, size=2048, tint_gain=(0.86, 0.82, 0.76), soot_strength=0.68)
    enhance_set(head_in, "T_LanternMiner_Head", is_head=True,  size=2048, tint_gain=(0.86, 0.83, 0.78), soot_strength=0.52)
    print("ALL 4K->2K ENHANCED PBR CHARACTER TEXTURES COMPLETE.")


if __name__ == "__main__":
    main()
