"""Generate photorealistic seamless 1024x1024 PBR wood-fuel texture sets for SM_TavernCookHearth:
  - T_Hearth_SplitOak_{BC,N,ORM,E}: deeply furrowed rustic dark oak bark (U in [0, 0.52]),
    aged warm-walnut split oak heartwood (U in [0.52, 1.0]), and physically-mapped matte
    carbon-black alligator charring + soft powdery ash halo + ultra-restrained deep recess
    ember smolder strictly at the fire-core zone (zero lava-grid look!).
  - T_Hearth_Endgrain_{BC,N,ORM}: radial axe-chopped seasoned oak end-grain with concentric
    growth rings, drying checks, and dark outer bark collar matching the adjacent firewood rack.
  - T_Hearth_WoodBrand_{BC,N,ORM,E}: matte blackened alligator-charred wood-brand chunks
    dusted with fine wood ash and sparse organic glowing ember recesses (100% burned wood).

Pure numpy + PIL, zero external dependencies, deterministic seeds.
"""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image

OUT_DIR = Path(__file__).resolve().parents[4] / "SourceAssets/HillsVillageTavern/KitchenHearth/Textures"
SIZE = 1024


def _sample_periodic_noise(gx: np.ndarray, gy: np.ndarray, grid_nx: int, grid_ny: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    g = rng.random((grid_ny, grid_nx), dtype=np.float32)
    sx = (gx % 1.0) * grid_nx
    sy = (gy % 1.0) * grid_ny
    x0 = np.floor(sx).astype(np.int32) % grid_nx
    y0 = np.floor(sy).astype(np.int32) % grid_ny
    x1 = (x0 + 1) % grid_nx
    y1 = (y0 + 1) % grid_ny
    fx = sx - np.floor(sx)
    fy = sy - np.floor(sy)
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    c00 = g[y0, x0]
    c10 = g[y0, x1]
    c01 = g[y1, x0]
    c11 = g[y1, x1]
    return (c00 * (1.0 - ux) + c10 * ux) * (1.0 - uy) + (c01 * (1.0 - ux) + c11 * ux) * uy


def fbm_warped(
    gx: np.ndarray,
    gy: np.ndarray,
    octaves: list[tuple[int, int, float]],
    seed: int,
) -> np.ndarray:
    acc = np.zeros_like(gx, dtype=np.float32)
    w_sum = 0.0
    for k, (fx, fy, amp) in enumerate(octaves):
        acc += amp * _sample_periodic_noise(gx, gy, fx, fy, seed + k * 131)
        w_sum += amp
    return acc / max(w_sum, 1e-6)


def organic_cracks(
    gx: np.ndarray,
    gy: np.ndarray,
    nx: int,
    ny: int,
    seed: int,
    warp_amp: float = 0.042,
) -> tuple[np.ndarray, np.ndarray]:
    wx = fbm_warped(gx, gy, [(4, 4, 0.55), (8, 8, 0.30), (16, 16, 0.15)], seed + 17) - 0.5
    wy = fbm_warped(gx, gy, [(4, 4, 0.55), (8, 8, 0.30), (16, 16, 0.15)], seed + 53) - 0.5
    ux = (gx + wx * warp_amp) % 1.0
    uy = (gy + wy * warp_amp) % 1.0

    rng = np.random.default_rng(seed)
    px = rng.random((ny, nx), dtype=np.float32)
    py = rng.random((ny, nx), dtype=np.float32)

    sx = ux * nx
    sy = uy * ny
    ix = np.floor(sx).astype(np.int32)
    iy = np.floor(sy).astype(np.int32)
    fx = sx - ix
    fy = sy - iy

    d1 = np.full(gx.shape, 1e6, dtype=np.float32)
    d2 = np.full(gx.shape, 1e6, dtype=np.float32)
    for dy in (-1, 0, 1):
        cy = (iy + dy) % ny
        for dx in (-1, 0, 1):
            cx = (ix + dx) % nx
            rx = dx + px[cy, cx] - fx
            ry = dy + py[cy, cx] - fy
            dist = np.sqrt(rx * rx + ry * ry)
            m1 = dist < d1
            d2 = np.where(m1, d1, np.minimum(d2, dist))
            d1 = np.where(m1, dist, d1)
    return d1, d2 - d1


def height_to_normal_dx(h: np.ndarray, strength: float = 9.0) -> np.ndarray:
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy
    nz = np.ones_like(h, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.clip(
        np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1),
        0.0,
        1.0,
    )


def lin2srgb(x: np.ndarray) -> np.ndarray:
    c = np.clip(x, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1.0 / 2.4) - 0.055)


def save_rgb(arr: np.ndarray, path: Path, is_srgb: bool = False) -> None:
    data = lin2srgb(arr) if is_srgb else np.clip(arr, 0.0, 1.0)
    Image.fromarray(np.round(data * 255.0).clip(0, 255).astype(np.uint8), mode="RGB").save(path, optimize=True)


def make_grid() -> tuple[np.ndarray, np.ndarray]:
    lin = np.linspace(0.0, 1.0, SIZE, endpoint=False, dtype=np.float32)
    return np.meshgrid(lin, lin)


def make_split_oak_firewood(gx: np.ndarray, gy: np.ndarray) -> None:
    """Photorealistic aged split-oak firewood:
      - U in [0.00..0.52]: deeply furrowed rough dark oak bark with weathered lichen/grey highlights
      - U in [0.52..1.00]: dark-streaked rustic seasoned split oak heartwood (zero bright yellow plank look!)
      - V_ue = 1 - gy: 0.0 = deeply blackened matte charcoal fire core -> 1.0 = unburned seasoned oak outer end
      - Ultra-restrained deep ember whisper ONLY in tiny sheltered pockets (NO lava web!).
    """
    v_ue = 1.0 - gy

    wx = fbm_warped(gx, gy, [(6, 2, 0.62), (16, 4, 0.38)], seed=301) - 0.5
    wy = fbm_warped(gx, gy, [(6, 2, 0.62), (16, 4, 0.38)], seed=302) - 0.5
    ux, uy = (gx + 0.032 * wx) % 1.0, (gy + 0.024 * wy) % 1.0

    # Deep longitudinal oak bark plates & dark fissure grooves
    bark_macro = fbm_warped(ux, uy, [(24, 4, 0.46), (52, 8, 0.34), (112, 16, 0.20)], seed=310)
    bark_ridge = 1.0 - np.abs(2.0 * bark_macro - 1.0)
    bark_groove = np.clip((0.46 - bark_ridge) / 0.46, 0.0, 1.0) ** 1.40
    bark_crust = fbm_warped(gx, gy, [(44, 22, 0.48), (110, 56, 0.32), (240, 120, 0.20)], seed=315)

    # Rich fibrous split oak heartwood with deep dark grain streaks, splinters & medullary rays
    grain_long = fbm_warped(ux, uy, [(38, 4, 0.40), (88, 8, 0.34), (200, 18, 0.26)], seed=320)
    grain_fine = fbm_warped(gx, gy, [(120, 10, 0.45), (260, 24, 0.35), (420, 40, 0.20)], seed=325)
    split_splinter = np.abs(fbm_warped(ux, uy, [(18, 3, 0.65), (42, 6, 0.35)], seed=328) - 0.5) * 2.0
    wood_rings = 0.5 + 0.5 * np.sin((ux * 22.0 + 2.2 * grain_long) * math.tau)
    dark_streaks = np.clip((0.42 - grain_long) / 0.34, 0.0, 1.0) ** 1.35

    # Bark vs split heartwood mask (with organic bark-peel transition edge)
    edge_jit = (fbm_warped(gx, gy, [(4, 8, 0.6), (8, 16, 0.4)], seed=332) - 0.5) * 0.028
    s_lo = np.clip(((gx + edge_jit) - 0.505) / 0.022, 0.0, 1.0)
    s_hi = np.clip((0.985 - (gx + edge_jit)) / 0.022, 0.0, 1.0)
    split_mask = s_lo * s_hi

    # Fire-core proximity char zone strictly at V_ue < 0.40 with natural smoke-toasted wood border
    char_jit = (fbm_warped(gx, gy, [(5, 5, 0.55), (14, 14, 0.30), (32, 32, 0.15)], seed=335) - 0.5) * 0.20
    v_eff = v_ue + char_jit
    char_zone = np.clip((0.36 - v_eff) / 0.20, 0.0, 1.0) ** 1.30
    scorch_zone = np.clip((0.56 - v_eff) / 0.22, 0.0, 1.0) * (1.0 - char_zone)
    ash_halo = np.exp(-((v_eff - 0.28) / 0.065) ** 2) * (0.40 + 0.60 * bark_crust)

    # Anisotropic rectangular alligator-charred wood blocks inside char_zone
    _, char_e1 = organic_cracks(gx, gy, 18, 32, seed=340, warp_amp=0.036)
    _, char_e2 = organic_cracks(gx, gy, 36, 58, seed=345, warp_amp=0.026)
    char_crack_deep = np.clip(1.0 - char_e1 / 0.082, 0.0, 1.0) ** 1.65 * char_zone
    char_crack = np.clip(
        char_crack_deep * 0.90 + np.clip(1.0 - char_e2 / 0.075, 0.0, 1.0) ** 1.85 * 0.42 * char_zone,
        0.0,
        1.0,
    )

    h_bark = np.clip(0.56 * bark_ridge + 0.24 * bark_crust - 0.48 * bark_groove, 0.0, 1.0)
    h_split = np.clip(0.44 + 0.26 * grain_long + 0.18 * grain_fine + 0.16 * split_splinter - 0.14 * dark_streaks, 0.0, 1.0)
    h_raw = h_bark * (1.0 - split_mask) + h_split * split_mask
    h = np.clip(h_raw * (1.0 - 0.32 * char_zone) + 0.44 * char_zone - 0.42 * char_crack, 0.0, 1.0)

    # Rich aged tavern oak palette (deep seasoned walnut-oak matching M_VillageR2_Oak, zero pale yellow!)
    bark_fissure = np.array([0.015, 0.010, 0.007], dtype=np.float32)
    bark_brown = np.array([0.048, 0.032, 0.019], dtype=np.float32)
    bark_grey = np.array([0.092, 0.076, 0.056], dtype=np.float32)

    heart_dark = np.array([0.068, 0.038, 0.018], dtype=np.float32)
    heart_mid = np.array([0.128, 0.076, 0.036], dtype=np.float32)
    heart_pale = np.array([0.178, 0.112, 0.056], dtype=np.float32)

    scorch_brown = np.array([0.034, 0.019, 0.010], dtype=np.float32)
    char_black = np.array([0.011, 0.010, 0.009], dtype=np.float32)
    ash_pale = np.array([0.155, 0.146, 0.135], dtype=np.float32)

    col_bark = (
        bark_brown[None, None, :] * (0.62 + 0.38 * bark_ridge[:, :, None])
        + (bark_grey - bark_brown)[None, None, :] * (bark_crust[:, :, None] * 0.52)
    )
    col_bark = col_bark * (1.0 - 0.76 * bark_groove[:, :, None]) + bark_fissure[None, None, :] * (0.76 * bark_groove[:, :, None])

    grain_t = np.clip(0.50 * grain_long + 0.25 * wood_rings + 0.25 * grain_fine, 0.0, 1.0)
    col_split = heart_dark[None, None, :] * (1.0 - grain_t[:, :, None]) + heart_mid[None, None, :] * grain_t[:, :, None]
    col_split = col_split + (heart_pale - heart_mid)[None, None, :] * np.clip((grain_fine - 0.54) * 1.5, 0.0, 1.0)[:, :, None] * 0.45
    col_split *= 1.0 - 0.48 * dark_streaks[:, :, None]

    bc = col_bark * (1.0 - split_mask[:, :, None]) + col_split * split_mask[:, :, None]
    bc = bc * (1.0 - 0.76 * scorch_zone[:, :, None]) + scorch_brown[None, None, :] * (0.76 * scorch_zone[:, :, None])
    bc = bc * (1.0 - 0.95 * char_zone[:, :, None]) + char_black[None, None, :] * (0.95 * char_zone[:, :, None])
    # Natural pale grey wood-ash dusting on charred wood edges & transition ring!
    ash_char_dust = char_zone * np.clip((bark_crust - 0.58) / 0.30, 0.0, 1.0) * (1.0 - char_crack) * 0.32
    ash_total = np.clip(0.36 * ash_halo + ash_char_dust, 0.0, 0.52)
    bc = bc * (1.0 - ash_total[:, :, None]) + ash_pale[None, None, :] * ash_total[:, :, None]
    bc *= 1.0 - 0.62 * char_crack[:, :, None]

    # ULTRA-RESTRAINED organic ember whisper ONLY in small sparse pockets deep inside the flame core (V_ue < 0.17)!
    heat_mask = np.clip((0.18 - v_eff) / 0.13, 0.0, 1.0) ** 1.65
    heat_patch = np.clip((fbm_warped(ux, uy, [(3, 3, 0.55), (7, 7, 0.45)], seed=355) - 0.54) / 0.30, 0.0, 1.0) ** 1.5
    e_scalar = np.clip(char_crack_deep * heat_mask * heat_patch * 1.25, 0.0, 1.0)
    e_r = np.clip(e_scalar * 1.10, 0.0, 1.0)
    e_g = np.clip(np.power(e_scalar, 1.85) * 0.36, 0.0, 1.0)
    e_b = np.clip(np.power(e_scalar, 3.60) * 0.04, 0.0, 1.0)
    emissive = np.stack([e_r, e_g, e_b], axis=-1)

    ao = np.clip(
        1.0 - 0.66 * bark_groove * (1.0 - split_mask) - 0.22 * dark_streaks * split_mask - 0.62 * char_crack,
        0.15,
        1.0,
    )
    rough = np.clip(
        0.86 * (1.0 - split_mask) + 0.78 * split_mask + 0.09 * bark_crust + 0.08 * char_zone,
        0.68,
        0.98,
    )
    metal = np.zeros_like(ao)

    save_rgb(bc, OUT_DIR / "T_Hearth_SplitOak_BC.png", is_srgb=True)
    save_rgb(height_to_normal_dx(h, strength=11.5), OUT_DIR / "T_Hearth_SplitOak_N.png", is_srgb=False)
    save_rgb(np.stack([ao, rough, metal], axis=-1), OUT_DIR / "T_Hearth_SplitOak_ORM.png", is_srgb=False)
    save_rgb(emissive, OUT_DIR / "T_Hearth_SplitOak_E.png", is_srgb=False)


def make_oak_endgrain(gx: np.ndarray, gy: np.ndarray) -> None:
    """Radial axe-chopped seasoned oak end-grain matching our aged rustic oak heartwood."""
    dx = gx - 0.5
    dy = gy - 0.5
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    ang01 = (ang + math.pi) / math.tau

    wob = (
        0.020 * np.sin(ang * 2.0 + 0.6)
        + 0.014 * np.cos(ang * 3.0 - 1.1)
        + 0.008 * np.sin(ang * 5.0 + 2.2)
        + 0.018 * (fbm_warped(gx, gy, [(4, 4, 0.6), (10, 10, 0.4)], seed=410) - 0.5)
    )
    r_w = np.clip(r + wob, 0.0, 0.75)

    ring_phase = r_w * 30.0 + 0.65 * fbm_warped(gx, gy, [(8, 8, 0.6), (20, 20, 0.4)], seed=415)
    rings = np.power(0.5 + 0.5 * np.sin(ring_phase * math.tau), 1.35)

    rays = fbm_warped(ang01, np.clip(r * 2.0, 0.0, 0.99), [(96, 4, 0.55), (220, 8, 0.45)], seed=420)
    check_angles = [0.35, 1.82, -0.78, -2.15, 2.75, -1.35]
    checks = np.zeros_like(r)
    for k, ca in enumerate(check_angles):
        da = np.abs(np.arctan2(np.sin(ang - ca), np.cos(ang - ca)))
        arc_dist = da * np.maximum(r, 0.015)
        len_lim = 0.26 + 0.14 * ((k * 37) % 5) / 4.0
        c_k = np.clip(1.0 - arc_dist / 0.0062, 0.0, 1.0) ** 1.65 * np.clip(1.0 - r / len_lim, 0.0, 1.0)
        checks = np.maximum(checks, c_k)

    axe_marks = fbm_warped(gx, gy, [(4, 44, 0.55), (8, 96, 0.45)], seed=430)
    bark_w = np.clip((r_w - 0.385) / 0.032, 0.0, 1.0)
    sap_w = np.clip((r_w - 0.25) / 0.13, 0.0, 1.0) * (1.0 - bark_w)

    heart_dark = np.array([0.070, 0.039, 0.019], dtype=np.float32)
    heart_warm = np.array([0.138, 0.084, 0.041], dtype=np.float32)
    sap_pale = np.array([0.192, 0.124, 0.064], dtype=np.float32)
    bark_dark = np.array([0.032, 0.021, 0.013], dtype=np.float32)

    bc = heart_dark[None, None, :] * (1.0 - rings[:, :, None]) + heart_warm[None, None, :] * rings[:, :, None]
    bc = bc * (1.0 - 0.42 * sap_w[:, :, None]) + sap_pale[None, None, :] * (0.42 * sap_w[:, :, None])
    bc *= 0.84 + 0.24 * rays[:, :, None]
    bc = bc * (1.0 - bark_w[:, :, None]) + bark_dark[None, None, :] * bark_w[:, :, None]
    bc *= 1.0 - 0.84 * checks[:, :, None]

    h = np.clip(0.55 + 0.18 * rings + 0.14 * axe_marks + 0.08 * rays - 0.50 * checks - 0.15 * bark_w, 0.0, 1.0)
    ao = np.clip(1.0 - 0.80 * checks - 0.20 * (1.0 - rings) - 0.22 * bark_w, 0.16, 1.0)
    rough = np.clip(0.78 + 0.10 * (1.0 - rings) + 0.10 * bark_w + 0.08 * checks, 0.70, 0.96)
    metal = np.zeros_like(ao)

    save_rgb(bc, OUT_DIR / "T_Hearth_Endgrain_BC.png", is_srgb=True)
    save_rgb(height_to_normal_dx(h, strength=9.0), OUT_DIR / "T_Hearth_Endgrain_N.png", is_srgb=False)
    save_rgb(np.stack([ao, rough, metal], axis=-1), OUT_DIR / "T_Hearth_Endgrain_ORM.png", is_srgb=False)


def make_burning_wood_brand(gx: np.ndarray, gy: np.ndarray) -> None:
    """Matte blackened alligator-charred burning wood-brand chunks dusted with pale ash
    and SPARSE realistic glowing ember pockets (only ~15% area gently glowing — zero lava grid!)."""
    wx = fbm_warped(gx, gy, [(4, 4, 0.55), (10, 10, 0.30), (24, 24, 0.15)], seed=501) - 0.5
    wy = fbm_warped(gx, gy, [(4, 4, 0.55), (10, 10, 0.30), (24, 24, 0.15)], seed=502) - 0.5
    ux, uy = (gx + 0.040 * wx) % 1.0, (gy + 0.040 * wy) % 1.0

    _, e_big = organic_cracks(gx, gy, 12, 24, seed=510, warp_amp=0.040)
    _, e_small = organic_cracks(gx, gy, 24, 44, seed=520, warp_amp=0.030)
    wood_fiber = fbm_warped(ux, uy, [(36, 6, 0.38), (92, 14, 0.34), (190, 28, 0.28)], seed=530)
    ash_veil = fbm_warped(ux, uy, [(5, 5, 0.55), (16, 16, 0.45)], seed=540)

    crack_thin = np.clip(1.0 - e_big / 0.088, 0.0, 1.0) ** 1.65
    crack_small = np.clip(1.0 - e_small / 0.072, 0.0, 1.0) ** 1.85
    cracks = np.clip(crack_thin * 0.90 + crack_small * 0.45, 0.0, 1.0)

    plates = 1.0 - cracks
    h = np.clip(plates * (0.64 + 0.26 * wood_fiber) - 0.34 * cracks, 0.0, 1.0)

    c_deep = np.array([0.011, 0.010, 0.009], dtype=np.float32)
    c_ridge = np.array([0.032, 0.029, 0.027], dtype=np.float32)
    ash_dust = np.array([0.175, 0.165, 0.154], dtype=np.float32)

    # Powdery ash resting on cooled outer ridges gives authentic wood-fire realism!
    dust = np.clip((ash_veil - 0.52) / 0.32, 0.0, 1.0) * plates * 0.52
    bc = c_deep[None, None, :] * (1.0 - wood_fiber[:, :, None]) + c_ridge[None, None, :] * wood_fiber[:, :, None]
    bc = bc * (1.0 - dust[:, :, None]) + ash_dust[None, None, :] * dust[:, :, None]
    bc *= 1.0 - 0.58 * cracks[:, :, None]

    # Sparse organic glowing ember pockets ONLY inside sheltered hot spots (NEVER full red Voronoi grid!)
    heat_patches = fbm_warped(ux, uy, [(3, 3, 0.50), (7, 7, 0.35), (16, 16, 0.15)], seed=560)
    hot_spot = np.clip((heat_patches - 0.56) / 0.26, 0.0, 1.0) ** 1.45
    vein_glow = crack_thin * hot_spot * 1.15
    pocket_glow = np.clip((heat_patches - 0.68) / 0.24, 0.0, 1.0) ** 1.80 * (1.0 - dust) * 0.45
    e_scalar = np.clip(vein_glow + pocket_glow, 0.0, 1.0)

    e_r = np.clip(e_scalar * 1.12, 0.0, 1.0)
    e_g = np.clip(np.power(e_scalar, 1.85) * 0.42, 0.0, 1.0)
    e_b = np.clip(np.power(e_scalar, 3.60) * 0.05, 0.0, 1.0)
    emissive = np.stack([e_r, e_g, e_b], axis=-1)

    bc_lit = bc * (1.0 - 0.42 * e_scalar[:, :, None]) + np.array([0.055, 0.010, 0.002], dtype=np.float32)[None, None, :] * e_scalar[:, :, None]
    ao = np.clip(1.0 - 0.76 * cracks - 0.14 * (1.0 - wood_fiber), 0.16, 1.0)
    rough = np.clip(0.82 + 0.12 * dust + 0.08 * cracks, 0.74, 0.98)
    metal = np.zeros_like(ao)

    save_rgb(bc_lit, OUT_DIR / "T_Hearth_WoodBrand_BC.png", is_srgb=True)
    save_rgb(height_to_normal_dx(h, strength=10.0), OUT_DIR / "T_Hearth_WoodBrand_N.png", is_srgb=False)
    save_rgb(np.stack([ao, rough, metal], axis=-1), OUT_DIR / "T_Hearth_WoodBrand_ORM.png", is_srgb=False)
    save_rgb(emissive, OUT_DIR / "T_Hearth_WoodBrand_E.png", is_srgb=False)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    gx, gy = make_grid()
    make_split_oak_firewood(gx, gy)
    make_oak_endgrain(gx, gy)
    make_burning_wood_brand(gx, gy)
    files = sorted(p.name for p in OUT_DIR.glob("T_Hearth_*.png"))
    print(f"HEARTH_WOOD_TEXTURES_V2_OK count={len(files)} dir={OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
