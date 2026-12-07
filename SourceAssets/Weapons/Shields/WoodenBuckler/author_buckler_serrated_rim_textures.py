"""Generate 2K (2048x2048) two-zone PBR texture atlas for Wooden Buckler Serrated Bladed Rim (锯刃旋锋包边).

UV Atlas Layout:
  * Left half  U in [0.00, 0.50] : Charcoal hand-forged wrought iron (U-channel rim, 12 saddle straps,
                                   24 rivets, hammered blade roots). Multi-scale Voronoi hammer peen,
                                   forge scale grain, subtle oxide warmth, Metallic 0.88..0.92, Roughness 0.44..0.60.
  * Right half U in [0.50, 1.00] : Hand-ground bright high-carbon steel cutting bevel.
                                   U=0.52 = dark-to-bright grind shoulder ridge -> U=0.98 = razor edge.
                                   Fine directional grindstone striations perpendicular to blade edge,
                                   faint heat-tempering transition near shoulder, realistic micro-nicks
                                   near U=0.92..0.98. Metallic 0.95..0.98, Roughness 0.16..0.30.

Outputs (SourceAssets/Weapons/Shields/WoodenBuckler/Textures/Materials/):
  * T_WoodenBuckler_SerratedRim_BaseColor.png (sRGB)
  * T_WoodenBuckler_SerratedRim_ORM.png       (Linear: R=AO, G=Roughness, B=Metallic)
  * T_WoodenBuckler_SerratedRim_Normal.png    (DirectX tangent-space normal: -Y)
"""
from pathlib import Path
import numpy as np
from PIL import Image

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler\Textures\Materials")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SIZE = 2048


def tileable_value_noise(h: int, w: int, gy: int, gx: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    grid = rng.random((gy, gx), dtype=np.float32)
    ys = (np.arange(h, dtype=np.float32) / h) * gy
    xs = (np.arange(w, dtype=np.float32) / w) * gx
    y0 = np.floor(ys).astype(np.int32) % gy
    x0 = np.floor(xs).astype(np.int32) % gx
    y1 = (y0 + 1) % gy
    x1 = (x0 + 1) % gx
    fy = ys - np.floor(ys)
    fx = xs - np.floor(xs)
    sy = fy * fy * (3.0 - 2.0 * fy)
    sx = fx * fx * (3.0 - 2.0 * fx)

    v00 = grid[y0[:, None], x0[None, :]]
    v10 = grid[y0[:, None], x1[None, :]]
    v01 = grid[y1[:, None], x0[None, :]]
    v11 = grid[y1[:, None], x1[None, :]]
    top = v00 * (1.0 - sx[None, :]) + v10 * sx[None, :]
    bot = v01 * (1.0 - sx[None, :]) + v11 * sx[None, :]
    return top * (1.0 - sy[:, None]) + bot * sy[:, None]


def fbm(h: int, w: int, base_y: int, base_x: int, octaves: int, seed: int) -> np.ndarray:
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for k in range(octaves):
        acc += amp * tileable_value_noise(h, w, base_y * (1 << k), base_x * (1 << k), seed + k * 97)
        norm += amp
        amp *= 0.5
    return acc / norm


def hammer_peen_height(h: int, w: int, cells_y: int, cells_x: int, seed: int) -> np.ndarray:
    """Fast vectorized tileable Worley-like hammer-peen dimple field."""
    rng = np.random.default_rng(seed)
    px = rng.random((cells_y, cells_x), dtype=np.float32) * 0.72 + 0.14
    py = rng.random((cells_y, cells_x), dtype=np.float32) * 0.72 + 0.14
    pr = rng.random((cells_y, cells_x), dtype=np.float32) * 0.35 + 0.70

    ys = (np.arange(h, dtype=np.float32) / h) * cells_y
    xs = (np.arange(w, dtype=np.float32) / w) * cells_x
    cy = np.floor(ys).astype(np.int32)
    cx = np.floor(xs).astype(np.int32)
    fy = ys - cy
    fx = xs - cx

    best_d2 = np.full((h, w), 10.0, dtype=np.float32)
    for dy in (-1, 0, 1):
        ny = (cy + dy) % cells_y
        for dx in (-1, 0, 1):
            nx = (cx + dx) % cells_x
            oy = py[ny[:, None], nx[None, :]] + dy - fy[:, None]
            ox = px[ny[:, None], nx[None, :]] + dx - fx[None, :]
            rad = pr[ny[:, None], nx[None, :]]
            d2 = (ox * ox + oy * oy) / (rad * rad)
            best_d2 = np.minimum(best_d2, d2)

    # Smooth shallow concave hammer dents with softly raised forged rims
    d = np.sqrt(np.clip(best_d2, 0.0, 2.0))
    return np.clip(d * 0.85, 0.0, 1.0)


def height_to_dx_normal(height: np.ndarray, strength: float) -> np.ndarray:
    """Compute DirectX tangent-space normal map (R=+X, G=-Y, B=+Z) from height field."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy  # DirectX green channel flip (-Y_OpenGL = +dy)
    nz = np.ones_like(height, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len
    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def main():
    h = SIZE
    w_half = SIZE // 2

    # =========================================================================
    # LEFT HALF (U in [0.0, 0.5]): Hammer-forged dark wrought iron
    # =========================================================================
    peen_lg = hammer_peen_height(h, w_half, 22, 11, seed=101)
    peen_sm = hammer_peen_height(h, w_half, 48, 24, seed=202)
    scale_fbm = fbm(h, w_half, 16, 8, 5, seed=303)
    fine_grain = fbm(h, w_half, 64, 32, 4, seed=404)
    scratches_iron = fbm(h, w_half, 96, 12, 3, seed=505)
    warm_patina = fbm(h, w_half, 8, 4, 4, seed=606)

    iron_h = (
        0.44 * peen_lg
        + 0.20 * peen_sm
        + 0.22 * scale_fbm
        + 0.10 * fine_grain
        + 0.04 * scratches_iron
    )

    # Dark charcoal hand-forged wrought iron matching Wooden Buckler dome boss (~#2D3138..#494F58)
    # Raised hammered ridges slightly lighter burnished grey; pits darker carbon forge scale
    ridge = np.clip((iron_h - 0.35) / 0.55, 0.0, 1.0)
    base_v = 0.155 + 0.145 * ridge + 0.045 * (scratches_iron - 0.5)
    # Subtle warm forge-oxide variation in pits, cool gunmetal on raised flats
    ir_r = base_v * (1.01 + 0.08 * (1.0 - ridge) * warm_patina)
    ir_g = base_v * (1.00 + 0.02 * (1.0 - ridge) * warm_patina)
    ir_b = base_v * (1.04 - 0.04 * (1.0 - ridge) * warm_patina)
    iron_bc = np.stack([ir_r, ir_g, ir_b], axis=-1)

    iron_ao = np.clip(0.76 + 0.24 * ridge, 0.65, 1.0)
    iron_rough = np.clip(0.57 - 0.14 * ridge + 0.06 * (scale_fbm - 0.5), 0.36, 0.66)
    iron_metal = np.clip(0.86 + 0.08 * ridge, 0.82, 0.95)

    # =========================================================================
    # RIGHT HALF (U in [0.5, 1.0]): Hand-ground bright carbon-steel cutting bevel
    # Local u_loc in [0..1]: 0 = grind shoulder ridge, 1 = razor cutting edge!
    # =========================================================================
    u_loc = np.linspace(0.0, 1.0, w_half, dtype=np.float32)[None, :]
    v_loc = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]

    # Fine directional grindstone striations running across the bevel (along U -> high freq in V, low freq in U!)
    stria_fine = fbm(h, w_half, 256, 8, 3, seed=707)
    stria_med = fbm(h, w_half, 128, 4, 3, seed=808)
    stria_coarse = tileable_value_noise(h, w_half, 420, 6, seed=909)
    steel_cloud = fbm(h, w_half, 14, 7, 4, seed=1010)

    # Crisp micro-wavy hand-forged grind shoulder transition near u_loc in [0.00..0.11]
    shoulder_jitter = 0.028 * (fbm(h, w_half, 28, 4, 3, seed=1111) - 0.5)
    bevel_mask = np.clip((u_loc - (0.045 + shoulder_jitter)) / 0.055, 0.0, 1.0)
    bevel_mask = bevel_mask * bevel_mask * (3.0 - 2.0 * bevel_mask)

    # Subtle realistic battle micro-nicks right along the razor cutting edge (u_loc > 0.88)
    nick_noise = tileable_value_noise(h, w_half, 72, 2, seed=1212)
    nick_trigger = np.clip((nick_noise - 0.84) / 0.16, 0.0, 1.0)
    edge_zone = np.clip((u_loc - 0.86) / 0.14, 0.0, 1.0)
    nicks = nick_trigger * (edge_zone ** 1.6)

    # Bright gleaming ground carbon steel (#B8C1CC..#E2E8F0) tapering brighter toward razor apex
    stria_mix = 0.50 * stria_fine + 0.30 * stria_med + 0.20 * stria_coarse
    edge_polish = 0.72 + 0.14 * u_loc + 0.09 * (stria_mix - 0.5) + 0.05 * (steel_cloud - 0.5) - 0.22 * nicks
    # Slight dark-steel temper halo right at the grind shoulder
    temper_band = np.exp(-((u_loc - 0.085) / 0.045) ** 2) * 0.07

    # Blend dark forged root at u_loc < 0.045 cleanly into bright ground steel bevel
    root_v = 0.22 + 0.06 * steel_cloud
    st_v = root_v * (1.0 - bevel_mask) + (edge_polish - temper_band) * bevel_mask
    st_r = st_v * 0.975
    st_g = st_v * 0.992
    st_b = st_v * 1.025
    steel_bc = np.stack([st_r, st_g, st_b], axis=-1)

    steel_ao = np.clip(0.86 + 0.14 * bevel_mask - 0.25 * nicks, 0.55, 1.0)
    steel_rough = np.clip(
        0.48 * (1.0 - bevel_mask)
        + (0.24 - 0.06 * u_loc + 0.10 * (stria_mix - 0.5) + 0.22 * nicks) * bevel_mask,
        0.14,
        0.58,
    )
    steel_metal = np.clip(0.90 * (1.0 - bevel_mask) + (0.97 - 0.04 * nicks) * bevel_mask, 0.88, 0.98)

    # Height for ground-steel normal: crisp grindstone grooves + tiny shoulder step + edge nicks
    steel_h = (
        0.35 * bevel_mask
        + 0.38 * stria_mix * bevel_mask
        + 0.12 * steel_cloud
        - 0.30 * nicks
    )

    # Assemble full 2048x2048 atlas (keep clean gutter separation; zero bleed across U=0.50)
    full_bc = np.concatenate([iron_bc, steel_bc], axis=1)
    full_ao = np.concatenate([iron_ao, steel_ao], axis=1)
    full_rough = np.concatenate([iron_rough, steel_rough], axis=1)
    full_metal = np.concatenate([iron_metal, steel_metal], axis=1)

    # Convert linear albedo targets to sRGB PNG cleanly (or directly encode sRGB reflectance)
    # Note: iron_bc (~0.16..0.30 linear -> sRGB ~0.43..0.58? Wait: metallic basecolor in sRGB space
    # for dark iron in UE5 should be sRGB ~70..110/255 [linear ~0.06..0.16], bright steel sRGB ~185..225/255 [linear ~0.49..0.75]!)
    # Calibrate explicitly in sRGB pixel values [0..1] for realistic UE5 metallic F0:
    # Deep charcoal hammered wrought iron matching WoodenBuckler dome boss (sRGB ~0.14..0.28)
    # vs gleaming hand-ground bright steel cutting bevel (sRGB ~0.76..0.93) for unmistakable 2-tone contrast!
    iron_bc_srgb = np.clip(iron_bc * 0.84 + 0.028, 0.0, 1.0)
    steel_bc_srgb = np.clip(steel_bc * 1.10 + 0.02, 0.0, 1.0)
    full_bc_srgb = np.concatenate([iron_bc_srgb, steel_bc_srgb], axis=1)

    bc_u8 = np.clip(full_bc_srgb * 255.0, 0, 255).astype(np.uint8)
    orm_u8 = np.stack([
        np.clip(full_ao * 255.0, 0, 255).astype(np.uint8),
        np.clip(full_rough * 255.0, 0, 255).astype(np.uint8),
        np.clip(full_metal * 255.0, 0, 255).astype(np.uint8),
    ], axis=-1)

    # Compute normals separately per half so U=0.50 seam never creates a giant gradient spike!
    nrm_iron = height_to_dx_normal(iron_h, strength=3.4)
    nrm_steel = height_to_dx_normal(steel_h, strength=1.55)
    nrm_u8 = np.concatenate([nrm_iron, nrm_steel], axis=1)

    p_bc = OUT_DIR / "T_WoodenBuckler_SerratedRim_BaseColor.png"
    p_orm = OUT_DIR / "T_WoodenBuckler_SerratedRim_ORM.png"
    p_nrm = OUT_DIR / "T_WoodenBuckler_SerratedRim_Normal.png"
    Image.fromarray(bc_u8, "RGB").save(p_bc)
    Image.fromarray(orm_u8, "RGB").save(p_orm)
    Image.fromarray(nrm_u8, "RGB").save(p_nrm)

    print(
        f"SERRATED_TEX_OK "
        f"iron_srgb_mean={iron_bc_srgb.mean():.3f} steel_srgb_mean={steel_bc_srgb.mean():.3f} "
        f"iron_rough={iron_rough.mean():.3f} steel_rough={steel_rough.mean():.3f} "
        f"normZ_min={((nrm_u8[:,:,2]/255.0)*2.0-1.0).min():.3f}"
    )
    for p in (p_bc, p_orm, p_nrm):
        print(f"  SAVED {p} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
