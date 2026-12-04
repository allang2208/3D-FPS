"""Generate seamless 1024px zombie hand PBR maps (MinerZombie & LanternMiner coal-soot variant)
color-matched directly to T_MinerZombie_Body_BC wrist skin tone [74, 67, 58]."""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

TEX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\BlenderMaster\Textures")
TEX_DIR.mkdir(parents=True, exist_ok=True)


def fbm(h: int, w: int, seed: int, octaves: tuple[tuple[int, float], ...]) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    wsum = 0.0
    for grid, weight in octaves:
        base = rng.random((grid, grid), dtype=np.float32)
        im = Image.fromarray((base * 255.0).astype(np.uint8), mode="L").resize((w, h), Image.Resampling.BICUBIC)
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * weight
        wsum += weight
    return np.clip(acc / max(1e-5, wsum), 0.0, 1.0)


def height_to_normal_dx(height: np.ndarray, strength: float = 2.4) -> np.ndarray:
    """Tangent-space normal map in UE5 DirectX convention (+X right, -Y down -> inverted G)."""
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nx = -gx
    ny = gy  # DirectX -G flip for UE5
    nz = np.ones_like(height)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    out = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def build_hand_set(prefix: str, soot_boost: float, blood_boost: float, seed: int) -> None:
    sz = 1024
    # UV layout of sculpted hand:
    #   v = 0.0 (bottom of image -> array row sz-1) = wrist cuff (MUST match Body wrist RGB [74, 67, 58]!)
    #   v = 0.0..0.42 = palm & dorsum; v = 0.42..0.95 = fingers; v = 0.90..1.0 = fingertips & dark fingernails!
    yy = np.linspace(1.0, 0.0, sz, dtype=np.float32)[:, None]  # v: 1 at top (tips), 0 at bottom (wrist)
    xx = np.linspace(0.0, 1.0, sz, dtype=np.float32)[None, :]

    mottle = fbm(sz, sz, seed + 1, ((8, 0.45), (18, 0.30), (48, 0.17), (128, 0.08)))
    pores = fbm(sz, sz, seed + 2, ((96, 0.50), (220, 0.35), (420, 0.15)))
    creases = fbm(sz, sz, seed + 3, ((24, 0.45), (64, 0.35), (140, 0.20)))
    veins_raw = np.abs(fbm(sz, sz, seed + 4, ((14, 0.55), (32, 0.45))) - 0.5) * 2.0
    vein_mask = np.clip(1.0 - veins_raw * 6.5, 0.0, 1.0) ** 2.2

    # Base undead wrist tone [74, 67, 58] normalized to 0..1
    base = np.array([74.0, 67.0, 58.0], dtype=np.float32) / 255.0
    pale_rot = np.array([96.0, 92.0, 78.0], dtype=np.float32) / 255.0
    bruise = np.array([56.0, 44.0, 46.0], dtype=np.float32) / 255.0
    soot = np.array([28.0, 26.0, 24.0], dtype=np.float32) / 255.0
    blood = np.array([82.0, 18.0, 14.0], dtype=np.float32) / 255.0

    # Smooth transition mask away from wrist seam (v < 0.12 stays very close to wrist tone!)
    away_wrist = np.clip((yy - 0.08) / 0.25, 0.0, 1.0)
    away_wrist = away_wrist * away_wrist * (3.0 - 2.0 * away_wrist)

    bc = np.broadcast_to(base[None, None, :], (sz, sz, 3)).copy()
    # Mottled pallor & necrotic bruising
    bc = bc * (1.0 - 0.38 * away_wrist[:, :, None] * mottle[:, :, None]) + pale_rot * (0.38 * away_wrist[:, :, None] * mottle[:, :, None])
    bc = bc * (1.0 - 0.32 * away_wrist[:, :, None] * vein_mask[:, :, None]) + bruise * (0.32 * away_wrist[:, :, None] * vein_mask[:, :, None])

    # Knuckle crease bands (at v ~ 0.45 MCP, 0.65 PIP, 0.80 DIP)
    knuckle_wrinkle = (
        np.exp(-((yy - 0.46) / 0.035) ** 2)
        + np.exp(-((yy - 0.66) / 0.030) ** 2)
        + np.exp(-((yy - 0.81) / 0.025) ** 2)
    ) * (0.5 + 0.5 * creases)
    bc *= (1.0 - 0.18 * knuckle_wrinkle[:, :, None])

    # Coal soot & oil grime heavier toward fingers & palm creases
    tip_soot = np.clip((yy - 0.40) / 0.58, 0.0, 1.0) ** 1.3 * (0.45 + 0.55 * creases) * soot_boost
    bc = bc * (1.0 - tip_soot[:, :, None]) + soot * tip_soot[:, :, None]

    # Dried blood streaks near knuckles & nails
    blood_noise = fbm(sz, sz, seed + 5, ((12, 0.5), (36, 0.5)))
    blood_mask = np.clip((blood_noise - 0.62) / 0.28, 0.0, 1.0) * np.clip((yy - 0.35) / 0.55, 0.0, 1.0) * blood_boost
    bc = bc * (1.0 - blood_mask[:, :, None]) + blood * blood_mask[:, :, None]

    # Dark jagged fingernails ONLY on the dorsal side of fingertips (u in [0.14, 0.36], v > 0.89),
    # keeping palmar fingertip pads natural pale zombie skin (zero metallic bullet-tip cone look!)
    u_dors = np.exp(-((xx - 0.25) / 0.095) ** 2)
    nail_mask = np.clip((yy - 0.89) / 0.04, 0.0, 1.0) * np.clip((0.975 - yy) / 0.02, 0.0, 1.0) * u_dors
    nail_col = np.array([38.0, 32.0, 27.0], dtype=np.float32) / 255.0
    bc = bc * (1.0 - nail_mask[:, :, None] * 0.72) + nail_col * (nail_mask[:, :, None] * 0.72)

    bc_u8 = np.clip(bc * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(bc_u8, mode="RGB").save(TEX_DIR / f"{prefix}_BC.png")

    # Micro-height for DirectX Normal (skin pores + knuckle horizontal creases + veins)
    wrinkle_wave = np.sin(yy * 210.0 + creases * 5.0) * 0.5 + 0.5
    height = (
        0.45 * pores
        + 0.25 * (1.0 - vein_mask)
        + 0.20 * (knuckle_wrinkle * wrinkle_wave)
        + 0.10 * mottle
    )
    normal_u8 = height_to_normal_dx(height, strength=3.0)
    Image.fromarray(normal_u8, mode="RGB").save(TEX_DIR / f"{prefix}_N.png")

    # ORM: R=AO, G=Roughness, B=Metallic
    ao = np.clip(0.95 - 0.28 * knuckle_wrinkle - 0.18 * tip_soot - 0.10 * (1.0 - pores), 0.35, 1.0)
    rough = np.clip(0.72 + 0.10 * (1.0 - mottle) - 0.35 * blood_mask - 0.22 * nail_mask - 0.12 * (soot_boost > 0.55) * tip_soot, 0.25, 0.92)
    metal = np.zeros_like(ao)
    orm_u8 = np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(orm_u8, mode="RGB").save(TEX_DIR / f"{prefix}_ORM.png")
    print(f"Generated {prefix} (BC/N/ORM) 1024px")


def main() -> None:
    build_hand_set("T_MinerZombie_Hand", soot_boost=0.45, blood_boost=0.65, seed=710)
    build_hand_set("T_LanternMiner_Hand", soot_boost=0.78, blood_boost=0.45, seed=720)


if __name__ == "__main__":
    main()
