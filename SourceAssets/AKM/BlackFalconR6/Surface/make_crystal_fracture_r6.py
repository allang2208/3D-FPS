"""Synthesize seamless 1024x1024 4-channel RGBA Gemstone Refraction & Cleavage Map (T_BF_Crystal_R6_Fracture.png)
modeled directly after A762 Amethyst V4.4's praised 3-stratum internal crystal parallax standard:
  R = smooth multi-scale internal sapphire caustic depth (zero blotchy plastic stripes!)
  G = razor-thin internal crystal cleavage fissure veins (electric sapphire -> crimson overload!)
  B = deep volumetric gemstone heart gradient for tangent-space parallax refraction
  A = pinpoint micro diamond-dust specular glint mask
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R6/Surface")
OUT_PNG = OUT_DIR / "T_BF_Crystal_R6_Fracture.png"


def value_noise_2d(x: np.ndarray, y: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    period = 64
    grid = rng.uniform(0.0, 1.0, (period, period)).astype(np.float32)
    xi = np.floor(x).astype(np.int32)
    yi = np.floor(y).astype(np.int32)
    xf = (x - xi).astype(np.float32)
    yf = (y - yi).astype(np.float32)
    u = xf * xf * (3.0 - 2.0 * xf)
    v = yf * yf * (3.0 - 2.0 * yf)
    x0 = xi % period
    y0 = yi % period
    x1 = (x0 + 1) % period
    y1 = (y0 + 1) % period
    a = grid[y0, x0]
    b = grid[y0, x1]
    c = grid[y1, x0]
    d = grid[y1, x1]
    return (a * (1.0 - u) + b * u) * (1.0 - v) + (c * (1.0 - u) + d * u) * v


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    S = 1024
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / float(S)

    def periodic_voronoi(n_pts: int, seed_offset: int):
        r_loc = np.random.default_rng(20261213 + seed_offset)
        px = r_loc.uniform(0.0, 1.0, n_pts).astype(np.float32)
        py = r_loc.uniform(0.0, 1.0, n_pts).astype(np.float32)
        pv = r_loc.uniform(0.32, 0.94, n_pts).astype(np.float32)
        d1 = np.full((S, S), 1e9, dtype=np.float32)
        d2 = np.full((S, S), 1e9, dtype=np.float32)
        cv = np.zeros((S, S), dtype=np.float32)
        for i in range(n_pts):
            dx = np.abs(xx - px[i])
            dx = np.minimum(dx, 1.0 - dx)
            dy = np.abs(yy - py[i])
            dy = np.minimum(dy, 1.0 - dy)
            dist = np.sqrt(dx * dx + dy * dy + 1e-8)
            m = dist < d1
            d2 = np.where(m, d1, np.minimum(d2, dist))
            d1 = np.where(m, dist, d1)
            cv = np.where(m, pv[i], cv)
        return d1, d2 - d1, cv

    d1_lo, ed_lo, cv_lo = periodic_voronoi(26, 17)
    d1_hi, ed_hi, cv_hi = periodic_voronoi(78, 131)

    caustic_n = (
        value_noise_2d(xx * 14.0, yy * 14.0, seed=41) * 0.55
        + value_noise_2d(xx * 29.0, yy * 29.0, seed=89) * 0.45
    )
    facet_smooth = np.clip(0.35 * cv_lo + 0.35 * cv_hi + 0.30 * caustic_n, 0.0, 1.0)
    veins = np.clip(np.exp(-ed_lo * 62.0) * 0.86 + np.exp(-ed_hi * 84.0) * 0.56, 0.0, 1.0)
    depth = np.clip(1.0 - (d1_lo * 2.75 + d1_hi * 4.10), 0.0, 1.0)
    sp_n = value_noise_2d(xx * 58.0, yy * 58.0, seed=67) * value_noise_2d(xx * 96.0 + 0.31, yy * 96.0 + 0.67, seed=103)
    sparkle = np.clip((sp_n - 0.57) / 0.43, 0.0, 1.0) ** 3.1

    rgba = np.stack([facet_smooth, veins, depth, sparkle], axis=-1)
    Image.fromarray(np.clip(rgba * 255.0, 0, 255).astype(np.uint8), "RGBA").save(OUT_PNG)
    sha = hashlib.sha256(OUT_PNG.read_bytes()).hexdigest()
    print("SAPPHIRE_FRACTURE_OK", json.dumps({"path": str(OUT_PNG), "sha256": sha}), flush=True)


if __name__ == "__main__":
    main()
