"""Bake high-resolution R48 dirt-road weight atlas & terrain profile for the winding WitchHut -> LumberMill dirt trail.

Outputs into F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutOutpostR4/DirtTrail/:
  - T_WitchHut_DirtTrailMask.png (1024x2048 RGBA, ~3.5 cm/px across X in [146..182] m, Y in [-42..+82] m):
      R = organic domain-warped dirt-trail opacity (0..1, natural 2.4..3.1 m forest dirt track + clearing apron)
      G = crushed gravel & rocky slope ballast weight (higher on hillsides & junctions)
      B = damp trampled earth / shallow wheel-and-boot hollow moisture weight (drives R48 mud & rain sheen)
      A = shoulder root / forest-litter feather transition
  - T_WitchHut_DirtTrailImprintsDX.png (1024x2048 normal map for subtle trampled ruts & micro-berm relief)
  - dirt_trail_manifest.json (exact bounding box, world UV mapping, knot list, and length)
"""
import json
import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/Terrain/region.i16")
OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutOutpostR4/DirtTrail")

# World domain (cm) covering the entire winding WitchHut -> LumberMill trail + WitchHut front courtyard apron!
#   X in [14600 .. 18200] cm (36.0 m -> 3.516 cm/px at W=1024)
#   Y in [-4400 .. +8200] cm (126.0 m -> 6.152 cm/px at H=2048)
DOMAIN_X0_CM = 14600.0
DOMAIN_X1_CM = 18200.0
DOMAIN_Y0_CM = -4400.0
DOMAIN_Y1_CM =  8200.0
TEX_W = 1024
TEX_H = 2048

# Exact WitchHutSupplyFootpath.h knots (single source of truth!)
FOOTPATH_KNOTS = [
    (15280.0, -3780.0),
    (15322.5, -3289.4),
    (15523.8, -2832.3),
    (15745.3, -2394.5),
    (15682.5, -1932.0),
    (15524.0, -1454.2),
    (15614.3,  -993.6),
    (15930.1,  -570.3),
    (16317.5,  -188.0),
    (16553.3,   206.7),
    (16468.7,   666.5),
    (16321.9,  1149.7),
    (16435.8,  1598.4),
    (16698.9,  2042.6),
    (16879.5,  2526.5),
    (16826.9,  3010.8),
    (16537.5,  3445.2),
    (16381.0,  3854.9),
    (16613.9,  4261.5),
    (17046.9,  4642.7),
    (17447.8,  5000.7),
    (17621.0,  5394.0),
    (17502.0,  5860.7),
    (17427.8,  6358.1),
    (17581.1,  6840.6),
    (17566.3,  7295.4),
    (17210.6,  7666.5),
    (16738.1,  7849.3),
    (16251.0,  7879.6),
    (15765.8,  7822.0),
    (15420.0,  7640.0),
    (15400.0,  7050.0),
]


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / np.maximum(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise(x_m, y_m, period_m, seed):
    rng = np.random.default_rng(seed)
    n_grid = 128
    g = rng.random((n_grid, n_grid), dtype=np.float32)
    gx = (x_m / period_m) % n_grid
    gy = (y_m / period_m) % n_grid
    ix = np.floor(gx).astype(np.int32)
    iy = np.floor(gy).astype(np.int32)
    fx = gx - ix
    fy = gy - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    ix1 = (ix + 1) % n_grid
    iy1 = (iy + 1) % n_grid
    v00 = g[iy, ix]
    v10 = g[iy, ix1]
    v01 = g[iy1, ix]
    v11 = g[iy1, ix1]
    return (v00 * (1.0 - ux) + v10 * ux) * (1.0 - uy) + (v01 * (1.0 - ux) + v11 * ux) * uy


def fbm(x_m, y_m, octaves, base_seed):
    acc = np.zeros_like(x_m, dtype=np.float32)
    wsum = 0.0
    for idx, (per, w) in enumerate(octaves):
        acc += w * value_noise(x_m, y_m, per, base_seed + idx * 97)
        wsum += w
    return acc / max(1e-6, wsum)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Load exact terrain slopes from region.i16 (1025x1025, WEST=-624m, SOUTH=-320m)
    z_i16 = np.fromfile(TER_I16, "<i2").reshape(1025, 1025).astype(np.float32) * 0.01
    gy_z, gx_z = np.gradient(gaussian_filter(z_i16, 1.0))
    slope_grid = np.hypot(gx_z, gy_z)

    # Build world XY grid for every texel center (row j -> Y, col i -> X)
    # Note UE Decal UV mapping when pitch=-90, yaw=0:
    #   Decal local +Z = World +X (U), Decal local +Y = World +Y (V) — we verify exact UV axis inside UE!
    #   Store U along +X (left->right) and V along +Y (top->bottom, i.e. row 0 = Y0, row H-1 = Y1).
    u_lin = (np.arange(TEX_W, dtype=np.float32) + 0.5) / TEX_W
    v_lin = (np.arange(TEX_H, dtype=np.float32) + 0.5) / TEX_H
    wx_cm = DOMAIN_X0_CM + u_lin[None, :] * (DOMAIN_X1_CM - DOMAIN_X0_CM)
    wy_cm = DOMAIN_Y0_CM + v_lin[:, None] * (DOMAIN_Y1_CM - DOMAIN_Y0_CM)
    wx_m = np.broadcast_to(wx_cm * 0.01, (TEX_H, TEX_W)).copy()
    wy_m = np.broadcast_to(wy_cm * 0.01, (TEX_H, TEX_W)).copy()

    # Exact signed distance & arc-length along the 32-knot winding woodland trail!
    knots_m = np.array(FOOTPATH_KNOTS, dtype=np.float32) * 0.01
    seg_lens = np.hypot(np.diff(knots_m[:, 0]), np.diff(knots_m[:, 1]))
    cum_s = np.r_[0.0, np.cumsum(seg_lens)]
    total_len_m = float(cum_s[-1])

    min_d2 = np.full((TEX_H, TEX_W), 1e9, dtype=np.float32)
    signed_lat = np.zeros((TEX_H, TEX_W), dtype=np.float32)
    best_s = np.zeros((TEX_H, TEX_W), dtype=np.float32)

    for k in range(len(knots_m) - 1):
        ax, ay = knots_m[k]
        bx, by = knots_m[k + 1]
        dx, dy = bx - ax, by - ay
        l2 = float(dx * dx + dy * dy)
        inv_l = 1.0 / max(1e-6, math.sqrt(l2))
        tx, ty = dx * inv_l, dy * inv_l
        t = np.clip(((wx_m - ax) * dx + (wy_m - ay) * dy) / max(1e-6, l2), 0.0, 1.0)
        qx = ax + dx * t
        qy = ay + dy * t
        rx = wx_m - qx
        ry = wy_m - qy
        d2 = rx * rx + ry * ry
        better = d2 < min_d2
        if np.any(better):
            min_d2 = np.where(better, d2, min_d2)
            lat = rx * (-ty) + ry * tx
            signed_lat = np.where(better, lat, signed_lat)
            best_s = np.where(better, cum_s[k] + t * seg_lens[k], best_s)

    dist_m = np.sqrt(min_d2)

    # Organic domain-warped woodland noise (breaks straight edges into natural footpath earth!)
    n_edge = fbm(wx_m, wy_m, [(9.5, 0.52), (3.8, 0.30), (1.4, 0.18)], 20261129) - 0.5
    n_macro = fbm(wx_m + 17.3, wy_m - 11.9, [(16.0, 0.55), (6.5, 0.30), (2.5, 0.15)], 20261201) - 0.5
    n_fine = fbm(wx_m - 6.1, wy_m + 23.4, [(2.8, 0.60), (1.0, 0.40)], 20261205) - 0.5

    # Natural forest dirt path width: ~1.35 m half-width (2.7 m wide), gently varying ±0.35 m along bends!
    # Flare softly near WitchHut clearing mouth (s < 6 m) and LumberMill gateway (s > total - 7 m)
    hut_flare = 1.0 - smoothstep(0.0, 6.5, best_s)
    mill_flare = smoothstep(total_len_m - 8.5, total_len_m - 1.5, best_s)
    half_w = 1.32 + 0.42 * n_edge + 0.22 * n_fine + 0.55 * hut_flare + 0.65 * mill_flare

    # Soft feathered endpoints (never hard-cut at WitchHut clearing or LumberMill courtyard dirt!)
    start_fade = smoothstep(-2.4, 0.8, best_s) * (1.0 - smoothstep(0.0, 2.2, np.hypot(wx_m - 152.8, wy_m + 37.8) - 2.6) * (best_s < 0.05))
    # Fade smoothly right inside LumberMill courtyard (Y < 73.5 m & inside mill yard) where LumberMill dirt already starts!
    end_fade = 1.0 - smoothstep(total_len_m - 4.8, total_len_m + 0.2, best_s)

    # Also add organic packed-earth turnout around WitchHut front clearing mouth (152.4m, -40.8m .. -38.0m)
    # leading gently from front porch steps (152.0, -42.1) into the forest dirt trail!
    apron_d = np.hypot((wx_m - 152.45) * 0.92, (wy_m - (-40.30)) * 0.68)
    apron_cov = (1.0 - smoothstep(1.95 + 0.45 * n_edge, 3.65 + 0.55 * n_edge, apron_d)) * 0.88

    # Primary feathered dirt coverage (R channel)
    trail_cov = (1.0 - smoothstep(half_w - 0.42, half_w + 0.88 + 0.28 * n_fine, dist_m)) * end_fade
    # Soft start cap behind knot 0
    behind_start = (wy_m < -37.80) & (best_s < 0.05)
    trail_cov = np.where(behind_start, trail_cov * (1.0 - smoothstep(0.0, 2.2, -37.80 - wy_m)), trail_cov)
    coverage = np.clip(np.maximum(trail_cov, apron_cov), 0.0, 1.0)
    # Border zero-safety margin (prevents clamp streaking at texture UV edges!)
    border_fade = (
        smoothstep(0.0, 0.025, u_lin[None, :])
        * smoothstep(0.0, 0.025, 1.0 - u_lin[None, :])
        * smoothstep(0.0, 0.015, v_lin[:, None])
        * smoothstep(0.0, 0.015, 1.0 - v_lin[:, None])
    )
    coverage *= border_fade

    # Sample hillside slope for realistic stony gravel ballast on steeper segments
    ix_s = np.clip(np.rint(wx_m + 624.0).astype(np.int32), 0, 1024)
    iy_s = np.clip(np.rint(wy_m + 320.0).astype(np.int32), 0, 1024)
    slope_local = slope_grid[iy_s, ix_s]

    # G channel: crushed gravel / stony trail texture (richer on slopes & outer shoulder transitions)
    shoulder_band = smoothstep(0.55, 1.25, dist_m) * (1.0 - smoothstep(1.45, 2.35, dist_m))
    gravel = np.clip((0.28 + 0.34 * smoothstep(0.08, 0.24, slope_local) + 0.24 * shoulder_band + 0.20 * np.clip(n_macro + 0.4, 0.0, 1.0)) * coverage, 0.0, 1.0)

    # B channel: damp packed center foot/cart hollow (richer dark woodland earth along worn track center!)
    lat_w = signed_lat + 0.22 * n_edge
    # Subtle natural worn twin-path / foot-beaten center depression
    center_wear = np.exp(-((lat_w) / 0.58) ** 2) * 0.72 + 0.35 * np.exp(-((np.abs(lat_w) - 0.55) / 0.28) ** 2)
    mud = np.clip(center_wear * np.clip(0.58 + 0.45 * (-n_macro), 0.15, 1.0) * (1.0 - smoothstep(0.14, 0.28, slope_local) * 0.55) * coverage, 0.0, 1.0)

    # A channel: woodland root/edge patina
    edge_roots = np.clip(shoulder_band * (0.65 + 0.35 * np.clip(n_fine + 0.5, 0.0, 1.0)) * coverage, 0.0, 1.0)

    rgba = np.stack([
        np.rint(coverage * 255.0).clip(0, 255).astype(np.uint8),
        np.rint(gravel * 255.0).clip(0, 255).astype(np.uint8),
        np.rint(mud * 255.0).clip(0, 255).astype(np.uint8),
        np.rint(edge_roots * 255.0).clip(0, 255).astype(np.uint8),
    ], axis=-1)
    mask_path = OUT_DIR / "T_WitchHut_DirtTrailMask.png"
    Image.fromarray(rgba, mode="RGBA").save(mask_path)

    # Subtle micro-berm & worn center track imprint normal map (DX green-down tangent space)
    height_imprint = (-0.55 * center_wear + 0.22 * shoulder_band + 0.18 * n_fine) * coverage
    height_imprint = gaussian_filter(height_imprint, sigma=1.6)
    dh_dy, dh_dx = np.gradient(height_imprint)
    nx = np.clip(-dh_dx * 2.8, -0.75, 0.75)
    ny = np.clip(dh_dy * 2.8, -0.75, 0.75)
    nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.1, 1.0))
    nrm_rgb = np.stack([
        np.rint((nx * 0.5 + 0.5) * 255.0).clip(0, 255).astype(np.uint8),
        np.rint((ny * 0.5 + 0.5) * 255.0).clip(0, 255).astype(np.uint8),
        np.rint((nz * 0.5 + 0.5) * 255.0).clip(0, 255).astype(np.uint8),
    ], axis=-1)
    nrm_path = OUT_DIR / "T_WitchHut_DirtTrailImprintsDX.png"
    Image.fromarray(nrm_rgb, mode="RGB").save(nrm_path)

    manifest = {
        "mask_png": str(mask_path),
        "imprints_png": str(nrm_path),
        "domain_cm": {
            "x0": DOMAIN_X0_CM, "x1": DOMAIN_X1_CM,
            "y0": DOMAIN_Y0_CM, "y1": DOMAIN_Y1_CM,
            "center_x": 0.5 * (DOMAIN_X0_CM + DOMAIN_X1_CM),
            "center_y": 0.5 * (DOMAIN_Y0_CM + DOMAIN_Y1_CM),
            "half_x": 0.5 * (DOMAIN_X1_CM - DOMAIN_X0_CM),
            "half_y": 0.5 * (DOMAIN_Y1_CM - DOMAIN_Y0_CM),
        },
        "tex_size": [TEX_W, TEX_H],
        "trail_length_m": round(total_len_m, 2),
        "knot_count": len(FOOTPATH_KNOTS),
        "covered_px_pct": round(float(np.mean(coverage > 0.15) * 100.0), 2),
    }
    (OUT_DIR / "dirt_trail_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"DIRT_TRAIL_MASK_OK len={total_len_m:.2f}m cov={manifest['covered_px_pct']}% -> {mask_path}")


if __name__ == "__main__":
    main()
