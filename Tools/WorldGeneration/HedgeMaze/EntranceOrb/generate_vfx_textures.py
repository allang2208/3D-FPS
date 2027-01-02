"""Generates two high-resolution seamless 1024x1024 4-channel procedural VFX textures
for the photorealistic V3 Hedge Maze Abyssal Singularity Orb:

  1. T_HM_Orb_Turbulence_RGBA.png (1024x1024 seamless RGBA):
       R = 7-octave domain-warped billowy storm/ether FBM smoke
       G = 6-octave ridged multifractal plasma filaments (sharp organic energy veins)
       B = multi-scale periodic Voronoi caustic / convection cells
       A = high-frequency wispy edge breakup / turbulent erosion mask

  2. T_HM_Orb_TendrilPlasma_RGBA.png (1024x1024 seamless RGBA):
       R = anisotropic streaked vortex smoke & frayed mist (stretched along V)
       G = jagged high-frequency forked arcane lightning / electric plasma arcs
       B = billowing soft volumetric storm-cloud mist
       A = photographic velocity-streaked spark & glowing ember sprite
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
from PIL import Image

OUT_DIR = Path(
    os.environ.get(
        "FPSGAME_ISOLATED_OUT_DIR",
        r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/EntranceOrb_20261230/Textures",
    )
)
OUT_DIR.mkdir(parents=True, exist_ok=True)
SZ = 1024


def tileable_value_noise(size: int, freq_x: int, freq_y: int, rng: np.random.Generator) -> np.ndarray:
    """Fast vectorized bicubic/quintic smoothstep tileable 2D value noise in [0, 1]."""
    grid = rng.random((freq_y, freq_x), dtype=np.float32)
    ys = np.linspace(0.0, freq_y, size, endpoint=False, dtype=np.float32)
    xs = np.linspace(0.0, freq_x, size, endpoint=False, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32)
    x0 = np.floor(xs).astype(np.int32)
    y1 = (y0 + 1) % freq_y
    x1 = (x0 + 1) % freq_x
    fy = ys - y0
    fx = xs - x0
    # Quintic Hermite fade: 6t^5 - 15t^4 + 10t^3 (C2 continuous, zero grid banding!)
    sy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    sx = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)

    c00 = grid[np.ix_(y0, x0)]
    c10 = grid[np.ix_(y0, x1)]
    c01 = grid[np.ix_(y1, x0)]
    c11 = grid[np.ix_(y1, x1)]
    top = c00 + (c10 - c00) * sx[None, :]
    bot = c01 + (c11 - c01) * sx[None, :]
    return top + (bot - top) * sy[:, None]


def warp_field(field: np.ndarray, wx: np.ndarray, wy: np.ndarray, strength_px: float) -> np.ndarray:
    """Seamless bilinear domain warp on a periodic 2D array."""
    h, w = field.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sx = (xx + (wx - 0.5) * 2.0 * strength_px) % w
    sy = (yy + (wy - 0.5) * 2.0 * strength_px) % h
    x0 = np.floor(sx).astype(np.int32) % w
    y0 = np.floor(sy).astype(np.int32) % h
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    fx = np.clip(sx - np.floor(sx), 0.0, 1.0)
    fy = np.clip(sy - np.floor(sy), 0.0, 1.0)
    return (
        field[y0, x0] * (1.0 - fx) * (1.0 - fy)
        + field[y0, x1] * fx * (1.0 - fy)
        + field[y1, x0] * (1.0 - fx) * fy
        + field[y1, x1] * fx * fy
    )


def fbm_periodic(size: int, octaves: list[tuple[int, int, float]], seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    wsum = 0.0
    for fx, fy, w in octaves:
        acc += tileable_value_noise(size, fx, fy, rng) * w
        wsum += w
    acc /= max(wsum, 1e-6)
    return normalize01(acc)


def ridged_multifractal(size: int, octaves: list[tuple[int, int, float]], seed: int, power: float = 2.2) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    wsum = 0.0
    for fx, fy, w in octaves:
        n = tileable_value_noise(size, fx, fy, rng)
        r = 1.0 - np.abs(n * 2.0 - 1.0)
        r = np.power(np.clip(r, 0.0, 1.0), power)
        acc += r * w
        wsum += w
    acc /= max(wsum, 1e-6)
    return normalize01(acc)


def periodic_voronoi_edges(size: int, cells: int, seed: int) -> np.ndarray:
    """Fast tiled Voronoi cellular edge distance (F2 - F1) for organic plasma convection & caustics."""
    rng = np.random.default_rng(seed)
    pts_x = (np.arange(cells)[None, :] + rng.uniform(0.12, 0.88, (cells, cells))).astype(np.float32)
    pts_y = (np.arange(cells)[:, None] + rng.uniform(0.12, 0.88, (cells, cells))).astype(np.float32)

    ys = np.linspace(0.0, cells, size, endpoint=False, dtype=np.float32)
    xs = np.linspace(0.0, cells, size, endpoint=False, dtype=np.float32)
    gx, gy = np.meshgrid(xs, ys)
    ix = np.floor(gx).astype(np.int32)
    iy = np.floor(gy).astype(np.int32)

    d1 = np.full((size, size), 1e9, dtype=np.float32)
    d2 = np.full((size, size), 1e9, dtype=np.float32)

    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            nx = (ix + dx) % cells
            ny = (iy + dy) % cells
            px = pts_x[ny, nx] + (ix + dx - nx)
            py = pts_y[ny, nx] + (iy + dy - ny)
            dist = np.sqrt((gx - px) ** 2 + (gy - py) ** 2)
            mask = dist < d1
            d2 = np.where(mask, d1, np.minimum(d2, dist))
            d1 = np.where(mask, dist, d1)

    edge = np.exp(-np.clip(d2 - d1, 0.0, 1.0) * 9.5)
    return normalize01(edge)


def normalize01(arr: np.ndarray, p_lo: float = 1.0, p_hi: float = 99.2) -> np.ndarray:
    lo = float(np.percentile(arr, p_lo))
    hi = float(np.percentile(arr, p_hi))
    if hi - lo < 1e-6:
        return np.zeros_like(arr)
    return np.clip((arr - lo) / (hi - lo), 0.0, 1.0)


def build_turbulence_rgba() -> Path:
    # Two-stage domain warp fields for liquid swirling storm turbulence
    wx1 = fbm_periodic(SZ, [(4, 4, 0.55), (8, 8, 0.30), (16, 16, 0.15)], seed=101)
    wy1 = fbm_periodic(SZ, [(4, 4, 0.55), (8, 8, 0.30), (16, 16, 0.15)], seed=102)
    wx2 = fbm_periodic(SZ, [(10, 10, 0.50), (22, 22, 0.32), (48, 48, 0.18)], seed=103)
    wy2 = fbm_periodic(SZ, [(10, 10, 0.50), (22, 22, 0.32), (48, 48, 0.18)], seed=104)

    # R: 7-octave domain-warped billowy storm/ether FBM smoke
    raw_smoke = fbm_periodic(
        SZ,
        [(4, 4, 0.32), (8, 8, 0.24), (16, 16, 0.18), (32, 32, 0.12), (64, 64, 0.08), (128, 128, 0.04), (256, 256, 0.02)],
        seed=201,
    )
    r_smoke = warp_field(raw_smoke, wx1, wy1, strength_px=96.0)
    r_smoke = warp_field(r_smoke, wx2, wy2, strength_px=34.0)
    r_smoke = normalize01(r_smoke, 1.5, 98.8)

    # G: 6-octave domain-warped ridged multifractal plasma filaments (sharp swirling solar/nebula veins!)
    raw_ridge = ridged_multifractal(
        SZ,
        [(5, 5, 0.34), (10, 10, 0.26), (20, 20, 0.18), (40, 40, 0.12), (80, 80, 0.07), (160, 160, 0.03)],
        seed=301,
        power=2.6,
    )
    g_plasma = warp_field(raw_ridge, wx1, wy1, strength_px=84.0)
    g_plasma = warp_field(g_plasma, wx2, wy2, strength_px=26.0)
    g_plasma = np.power(normalize01(g_plasma, 2.0, 99.4), 1.35)

    # B: Multi-scale warped cellular caustic / plasma convection web
    v_lo = periodic_voronoi_edges(SZ, cells=12, seed=401)
    v_hi = periodic_voronoi_edges(SZ, cells=28, seed=402)
    b_caustic = warp_field(v_lo * 0.65 + v_hi * 0.35, wx1, wy1, strength_px=54.0)
    b_caustic = normalize01(b_caustic, 1.0, 99.2)

    # A: High-frequency wispy erosion mask (breaks up ALL silhouette edges into tattered ethereal vapor!)
    a_erode = fbm_periodic(
        SZ,
        [(8, 8, 0.26), (16, 16, 0.24), (32, 32, 0.22), (64, 64, 0.16), (128, 128, 0.08), (256, 256, 0.04)],
        seed=501,
    )
    a_erode = warp_field(a_erode, wx2, wy2, strength_px=42.0)
    a_erode = normalize01(a_erode, 2.0, 98.5)

    rgba = np.stack([r_smoke, g_plasma, b_caustic, a_erode], axis=-1)
    img = Image.fromarray(np.clip(rgba * 255.0, 0, 255).astype(np.uint8), mode="RGBA")
    out = OUT_DIR / "T_HM_Orb_Turbulence_RGBA.png"
    img.save(out, "PNG")
    print(f"[TEX] Saved {out} ({SZ}x{SZ} RGBA)")
    return out


def build_tendril_plasma_rgba() -> Path:
    # Anisotropic warp fields (streaked strongly along V = Y axis for spiraling wind/smoke ribbons!)
    wx = fbm_periodic(SZ, [(8, 3, 0.55), (18, 6, 0.30), (36, 12, 0.15)], seed=601)
    wy = fbm_periodic(SZ, [(6, 4, 0.55), (14, 10, 0.30), (28, 20, 0.15)], seed=602)

    # R: Streaked billowing vortex smoke & frayed mist (stretched along V)
    raw_streak = fbm_periodic(
        SZ,
        [(10, 3, 0.30), (20, 6, 0.24), (40, 12, 0.20), (80, 24, 0.14), (160, 48, 0.08), (256, 96, 0.04)],
        seed=701,
    )
    r_streak = warp_field(raw_streak, wx, wy, strength_px=52.0)
    r_streak = normalize01(r_streak, 3.0, 98.5)

    # G: High-frequency jagged electric plasma / forked lightning filaments (stretched along V)
    bolt1 = ridged_multifractal(
        SZ,
        [(12, 3, 0.36), (24, 6, 0.28), (48, 12, 0.20), (96, 24, 0.10), (192, 48, 0.06)],
        seed=801,
        power=4.2,
    )
    bolt2 = ridged_multifractal(
        SZ,
        [(18, 4, 0.38), (36, 9, 0.30), (72, 18, 0.20), (144, 36, 0.12)],
        seed=802,
        power=5.0,
    )
    wx_j = fbm_periodic(SZ, [(16, 12, 0.6), (48, 32, 0.4)], seed=803)
    wy_j = fbm_periodic(SZ, [(16, 12, 0.6), (48, 32, 0.4)], seed=804)
    g_elec = warp_field(np.maximum(bolt1, bolt2 * 0.88), wx_j, wy_j, strength_px=28.0)
    g_elec = np.power(normalize01(g_elec, 15.0, 99.6), 2.4)

    # B: Soft billowing volumetric storm mist (low-to-mid frequency fluffy clouds)
    b_mist = fbm_periodic(
        SZ,
        [(3, 3, 0.38), (6, 6, 0.28), (12, 12, 0.18), (24, 24, 0.10), (48, 48, 0.06)],
        seed=901,
    )
    b_mist = warp_field(b_mist, wx, wy, strength_px=64.0)
    b_mist = normalize01(b_mist, 2.0, 98.5)

    # A: Photographic glowing energy ember & micro-spark profile (clean radial + subtle soft tail)
    yy, xx = np.mgrid[0:SZ, 0:SZ].astype(np.float32) / float(SZ)
    dx = (xx - 0.5) * 2.0
    dy = (yy - 0.5) * 2.0
    # Slight elliptical velocity-streak glow + razor hot pinpoint core + soft atmospheric halo
    r_ell = np.sqrt((dx * 1.45) ** 2 + (dy * 0.92) ** 2)
    r_cir = np.sqrt(dx ** 2 + dy ** 2)
    core = np.exp(-r_cir * r_cir * 26.0)
    streak = np.exp(-r_ell * r_ell * 5.2) * 0.72
    halo = np.exp(-r_cir * r_cir * 2.6) * 0.28
    edge_kill = np.clip(1.0 - np.clip((r_cir - 0.62) / 0.36, 0.0, 1.0), 0.0, 1.0)
    a_spark = np.clip((core + streak + halo) * edge_kill, 0.0, 1.0)

    rgba = np.stack([r_streak, g_elec, b_mist, a_spark], axis=-1)
    img = Image.fromarray(np.clip(rgba * 255.0, 0, 255).astype(np.uint8), mode="RGBA")
    out = OUT_DIR / "T_HM_Orb_TendrilPlasma_RGBA.png"
    img.save(out, "PNG")
    print(f"[TEX] Saved {out} ({SZ}x{SZ} RGBA)")
    return out


def main():
    t1 = build_turbulence_rgba()
    t2 = build_tendril_plasma_rgba()
    receipt = {"textures": [str(t1), str(t2)], "resolution": SZ}
    (OUT_DIR / "vfx_textures_receipt.json").write_text(
        json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
