"""
Step 1: Synthesize 2K AAA Procedural PBR Textures for CandleHusk 5-Candle Gothic Candelabra.

Outputs on F: (WORKFLOW.md §4.1):
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CandleHusk/Textures/
    - T_CandleHusk_CandelabraIron_{BC,N,ORM}.png  (2048x2048)
    - T_CandleHusk_TallowWax_{BC,N,ORM}.png       (2048x2048)
    - T_CandleHusk_GripLeather_{BC,N,ORM}.png     (1024x1024)
"""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\CandleHusk\Textures")


def tile_value_noise(h: int, w: int, gy: int, gx: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    grid = rng.random((gy, gx), dtype=np.float32)
    ys = np.linspace(0, gy, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, gx, w, endpoint=False, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32) % gy
    x0 = np.floor(xs).astype(np.int32) % gx
    y1 = (y0 + 1) % gy
    x1 = (x0 + 1) % gx
    ty = ys - np.floor(ys)
    tx = xs - np.floor(xs)
    sy = (ty * ty * ty * (ty * (ty * 6.0 - 15.0) + 10.0))[:, None]
    sx = (tx * tx * tx * (tx * (tx * 6.0 - 15.0) + 10.0))[None, :]
    c00 = grid[y0[:, None], x0[None, :]]
    c10 = grid[y0[:, None], x1[None, :]]
    c01 = grid[y1[:, None], x0[None, :]]
    c11 = grid[y1[:, None], x1[None, :]]
    top = c00 * (1.0 - sx) + c10 * sx
    bot = c01 * (1.0 - sx) + c11 * sx
    return (top * (1.0 - sy) + bot * sy).astype(np.float32)


def fbm_tile(h: int, w: int, base_y: int, base_x: int, octaves: int, seed: int, persistence: float = 0.52) -> np.ndarray:
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for i in range(octaves):
        gy = min(h // 2, max(2, base_y * (2 ** i)))
        gx = min(w // 2, max(2, base_x * (2 ** i)))
        acc += amp * tile_value_noise(h, w, gy, gx, seed + i * 97)
        norm += amp
        amp *= persistence
    return acc / max(1e-6, norm)


def worley_hammer_dimples(h: int, w: int, cells: int, seed: int) -> np.ndarray:
    """Fast tiled cellular hammer-dimple field for hand-forged wrought iron."""
    rng = np.random.default_rng(seed)
    pts_y = (np.arange(cells)[:, None] + rng.uniform(0.15, 0.85, (cells, cells))).astype(np.float32)
    pts_x = (np.arange(cells)[None, :] + rng.uniform(0.15, 0.85, (cells, cells))).astype(np.float32)

    ys = np.linspace(0.0, float(cells), h, endpoint=False, dtype=np.float32)[:, None]
    xs = np.linspace(0.0, float(cells), w, endpoint=False, dtype=np.float32)[None, :]
    cy = np.floor(ys).astype(np.int32) % cells
    cx = np.floor(xs).astype(np.int32) % cells

    dmin = np.full((h, w), 1e6, dtype=np.float32)
    for dy in (-1, 0, 1):
        ny = (cy + dy) % cells
        for dx in (-1, 0, 1):
            nx = (cx + dx) % cells
            py = pts_y[ny, nx]
            px = pts_x[ny, nx]
            dd_y = ys - py
            dd_y = dd_y - np.round(dd_y / cells) * cells
            dd_x = xs - px
            dd_x = dd_x - np.round(dd_x / cells) * cells
            d2 = dd_y * dd_y + dd_x * dd_x
            dmin = np.minimum(dmin, d2)
    return np.clip(np.sqrt(dmin) * 1.15, 0.0, 1.0)


def height_to_normal(height: np.ndarray, strength: float, flip_y_for_ue: bool = True) -> np.ndarray:
    """Convert periodic height map [0,1] into tangent-space RGB normal map (DX/UE green-down when flip_y_for_ue=True)."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy if flip_y_for_ue else -dy
    nz = np.ones_like(height, dtype=np.float32)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv
    ny *= inv
    nz *= inv
    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)


def save_rgb(arr01: np.ndarray, path: Path) -> None:
    img = Image.fromarray(np.clip(arr01 * 255.0 + 0.5, 0, 255).astype(np.uint8), mode="RGB")
    img.save(path, optimize=True)


def synth_candelabra_iron(size: int = 2048) -> None:
    """Forged blackened cathedral iron + subtle antique bronze edge patina + hammer dimples + tiny wax flecks."""
    dimples = worley_hammer_dimples(size, size, 28, seed=7101)
    dimples_fine = worley_hammer_dimples(size, size, 64, seed=7109)
    n_macro = fbm_tile(size, size, 6, 6, 5, seed=7121, persistence=0.55)
    n_grain = fbm_tile(size, size, 24, 24, 5, seed=7133, persistence=0.58)
    n_streak = fbm_tile(size, size, 10, 40, 4, seed=7147, persistence=0.52)
    n_patina = fbm_tile(size, size, 8, 8, 5, seed=7159, persistence=0.50)
    n_wax = fbm_tile(size, size, 18, 18, 4, seed=7177, persistence=0.48)

    # Hammered forged iron height field
    pits = np.clip((0.36 - n_grain) * 2.8, 0.0, 1.0) ** 2.0
    height = (
        0.52
        + 0.19 * (dimples ** 1.35)
        + 0.09 * (dimples_fine ** 1.2)
        + 0.12 * n_macro
        + 0.08 * n_streak
        - 0.16 * pits
    )
    wax_mask = np.clip((n_wax - 0.72) / 0.12, 0.0, 1.0) ** 1.6
    height = np.clip(height + 0.12 * wax_mask, 0.0, 1.0)

    # Rich blackened forged iron with antique tarnished bronze-pewter sheen (never crushed pure black!)
    iron_dark = np.array([0.078, 0.074, 0.072], dtype=np.float32)
    iron_mid = np.array([0.145, 0.138, 0.132], dtype=np.float32)
    bronze_rub = np.array([0.275, 0.215, 0.148], dtype=np.float32)
    soot_pit = np.array([0.042, 0.040, 0.038], dtype=np.float32)
    wax_fleck = np.array([0.66, 0.57, 0.42], dtype=np.float32)

    ridge_t = np.clip((dimples - 0.35) * 1.45, 0.0, 1.0)
    bronze_t = np.clip((n_patina - 0.48) * 1.8, 0.0, 1.0) * (0.35 + 0.65 * ridge_t)

    bc = iron_dark[None, None, :] * (1.0 - ridge_t[:, :, None]) + iron_mid[None, None, :] * ridge_t[:, :, None]
    bc = bc * (1.0 - 0.42 * bronze_t[:, :, None]) + bronze_rub[None, None, :] * (0.42 * bronze_t[:, :, None])
    bc = bc * (1.0 - 0.65 * pits[:, :, None]) + soot_pit[None, None, :] * (0.65 * pits[:, :, None])
    # Very sparse warm tallow droplets on iron bobeches/arms
    bc = bc * (1.0 - 0.45 * wax_mask[:, :, None]) + wax_fleck[None, None, :] * (0.45 * wax_mask[:, :, None])

    ao = np.clip(0.86 + 0.14 * dimples - 0.35 * pits, 0.45, 1.0)
    rough = np.clip(0.46 - 0.16 * ridge_t - 0.06 * bronze_t + 0.24 * pits + 0.10 * (n_grain - 0.5), 0.24, 0.78)
    rough = rough * (1.0 - 0.45 * wax_mask) + 0.42 * (0.45 * wax_mask)
    metal = np.clip(0.90 - 0.35 * pits - 0.08 * (1.0 - ridge_t), 0.42, 0.96) * (1.0 - 0.80 * wax_mask)

    save_rgb(bc, OUT_DIR / "T_CandleHusk_CandelabraIron_BC.png")
    Image.fromarray(height_to_normal(height, strength=6.8, flip_y_for_ue=True), mode="RGB").save(
        OUT_DIR / "T_CandleHusk_CandelabraIron_N.png", optimize=True
    )
    save_rgb(np.stack([ao, rough, metal], axis=-1), OUT_DIR / "T_CandleHusk_CandelabraIron_ORM.png")
    print("[PBR] T_CandleHusk_CandelabraIron_{BC,N,ORM} (2048) saved", flush=True)


def synth_tallow_wax(size: int = 2048) -> None:
    """
    Hand-dipped aged church beeswax / tallow texture:
    - V=0 (base at drip pan) -> V=1 (molten crater rim near flame).
    - Warm honey-amber subsurface glow gradient near top (V in 0.76..0.98) + delicate dark soot lip at V > 0.97!
    - Vertical molten wax rivulets & organic pitted micro-texture.
    """
    v_lin = np.linspace(1.0, 0.0, size, dtype=np.float32)[:, None]  # Image top row = UV V=1.0 (candle top!)
    u_lin = np.linspace(0.0, 1.0, size, dtype=np.float32)[None, :]

    n_vert = fbm_tile(size, size, 4, 28, 5, seed=8201, persistence=0.56)
    n_drip = fbm_tile(size, size, 6, 18, 4, seed=8213, persistence=0.52)
    n_micro = fbm_tile(size, size, 28, 28, 4, seed=8229, persistence=0.55)
    n_blotch = fbm_tile(size, size, 6, 8, 4, seed=8243, persistence=0.50)

    # Organic dripping curtain streaks descending from V=1.0
    drip_len = 0.25 + 0.55 * n_drip[0:1, :]
    drip_t = np.clip((v_lin - (1.0 - drip_len)) / np.maximum(0.08, drip_len), 0.0, 1.0)
    drip_bead = np.exp(-((drip_t - 0.06) / 0.06) ** 2) * (drip_t > 0.0)
    rivulet = np.clip((n_vert - 0.44) * 2.1, 0.0, 1.0) * (0.35 + 0.65 * drip_t)

    # Height field for crisp wax drip normal
    height = np.clip(0.48 + 0.24 * rivulet + 0.16 * drip_bead + 0.07 * n_micro + 0.05 * n_blotch, 0.0, 1.0)

    # Aged bone-cream tallow base -> warm honey-amber glow near top -> charcoal soot kiss inside crater rim
    wax_base = np.array([0.74, 0.65, 0.49], dtype=np.float32)
    wax_old = np.array([0.56, 0.47, 0.34], dtype=np.float32)
    wax_honey = np.array([0.88, 0.64, 0.28], dtype=np.float32)
    wax_drip_hi = np.array([0.83, 0.75, 0.59], dtype=np.float32)
    soot_col = np.array([0.16, 0.13, 0.11], dtype=np.float32)

    age_t = np.clip((1.0 - v_lin) * 0.72 + (n_blotch - 0.5) * 0.45, 0.0, 1.0)
    bc = wax_base[None, None, :] * (1.0 - age_t[:, :, None]) + wax_old[None, None, :] * age_t[:, :, None]
    # Fresh milky-cream highlights on raised wax drips
    bc = bc * (1.0 - 0.36 * rivulet[:, :, None]) + wax_drip_hi[None, None, :] * (0.36 * rivulet[:, :, None])
    # Warm honey subsurface scattering band near flame (V = 0.72..0.97)
    glow_band = np.clip((v_lin - 0.70) / 0.24, 0.0, 1.0) ** 1.35 * np.clip((1.0 - v_lin) / 0.04, 0.25, 1.0)
    bc = bc * (1.0 - 0.52 * glow_band[:, :, None]) + wax_honey[None, None, :] * (0.52 * glow_band[:, :, None])
    # Subtle soot darkening right around inner crater rim (V > 0.965)
    soot_t = np.clip((v_lin - 0.962) / 0.038, 0.0, 1.0) * (0.45 + 0.55 * n_micro)
    bc = bc * (1.0 - 0.48 * soot_t[:, :, None]) + soot_col[None, None, :] * (0.48 * soot_t[:, :, None])

    ao = np.clip(0.84 + 0.14 * rivulet - 0.18 * (1.0 - v_lin) * 0.5 - 0.18 * soot_t, 0.55, 1.0)
    # Glossy molten wax near top (rough ~0.26), semi-matte waxy sheen along shaft (rough ~0.46-0.58)
    rough = np.clip(0.54 - 0.12 * rivulet - 0.22 * glow_band + 0.08 * (n_micro - 0.5) + 0.18 * soot_t, 0.22, 0.76)
    metal = np.zeros_like(rough, dtype=np.float32)

    save_rgb(bc, OUT_DIR / "T_CandleHusk_TallowWax_BC.png")
    Image.fromarray(height_to_normal(height, strength=5.4, flip_y_for_ue=True), mode="RGB").save(
        OUT_DIR / "T_CandleHusk_TallowWax_N.png", optimize=True
    )
    save_rgb(np.stack([ao, rough, metal], axis=-1), OUT_DIR / "T_CandleHusk_TallowWax_ORM.png")
    print("[PBR] T_CandleHusk_TallowWax_{BC,N,ORM} (2048) saved", flush=True)


def synth_grip_leather(size: int = 1024) -> None:
    """Weathered dark espresso-soot calfskin leather wrap for candelabra handle grip."""
    n_grain = fbm_tile(size, size, 32, 32, 4, seed=9301, persistence=0.58)
    n_pebble = worley_hammer_dimples(size, size, 52, seed=9311)
    n_wear = fbm_tile(size, size, 6, 12, 4, seed=9323, persistence=0.52)

    # Diagonal leather wrap overlap groove + stitched edge
    y = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)[None, :]
    seam_phase = (y * 6.0 + x * 1.0) % 1.0
    seam_groove = np.exp(-((seam_phase - 0.05) / 0.025) ** 2)
    edge_ridge = np.exp(-((seam_phase - 0.10) / 0.035) ** 2)

    height = np.clip(0.55 + 0.14 * n_pebble + 0.08 * n_grain + 0.14 * edge_ridge - 0.26 * seam_groove, 0.0, 1.0)

    c_dark = np.array([0.072, 0.050, 0.038], dtype=np.float32)
    c_mid = np.array([0.145, 0.098, 0.068], dtype=np.float32)
    c_worn = np.array([0.215, 0.152, 0.102], dtype=np.float32)

    bc = c_dark[None, None, :] * (1.0 - n_wear[:, :, None]) + c_mid[None, None, :] * n_wear[:, :, None]
    bc = bc * (1.0 - 0.35 * edge_ridge[:, :, None]) + c_worn[None, None, :] * (0.35 * edge_ridge[:, :, None])
    bc *= (1.0 - 0.55 * seam_groove[:, :, None])

    ao = np.clip(0.92 - 0.42 * seam_groove + 0.08 * n_pebble, 0.42, 1.0)
    rough = np.clip(0.58 - 0.14 * n_wear - 0.08 * edge_ridge + 0.18 * seam_groove + 0.06 * (n_grain - 0.5), 0.34, 0.84)
    metal = np.zeros_like(rough, dtype=np.float32)

    save_rgb(bc, OUT_DIR / "T_CandleHusk_GripLeather_BC.png")
    Image.fromarray(height_to_normal(height, strength=5.0, flip_y_for_ue=True), mode="RGB").save(
        OUT_DIR / "T_CandleHusk_GripLeather_N.png", optimize=True
    )
    save_rgb(np.stack([ao, rough, metal], axis=-1), OUT_DIR / "T_CandleHusk_GripLeather_ORM.png")
    print("[PBR] T_CandleHusk_GripLeather_{BC,N,ORM} (1024) saved", flush=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    synth_candelabra_iron(2048)
    synth_tallow_wax(2048)
    synth_grip_leather(1024)
    print("[DONE] All CandleHusk Candelabra PBR textures synthesized ->", OUT_DIR, flush=True)


if __name__ == "__main__":
    main()
