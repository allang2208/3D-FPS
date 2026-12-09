"""High-Detail Seamless PBR Texture Bakery for Hilltop Hunting Lodge (HunterLodge-R3).

Generates 7 dedicated, physically calibrated, 100% tileable PBR texture sets
(BaseColor sRGB, DirectX Normal Map, and ORM=[AO, Roughness, Metallic]) saved to:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R2_20261208/Textures/

Sets:
  1. T_HL_CedarShakes       (2048x2048) - Hand-split overlapping Normandy oak/cedar roof shakes w/ moss laps
  2. T_HL_FieldstoneMasonry (2048x2048) - Dry-stacked mountain fieldstone & mortar chimney/plinth masonry
  3. T_HL_HandHewnTimber    (2048x2048) - Adze-hewn weathered oak timber beams & planks w/ deep grain checks
  4. T_HL_PineBark          (2048x2048) - Deeply furrowed mountain pine/oak bark plates w/ lichen crevices
  5. T_HL_WildPeltFur       (2048x2048) - Combed directional deer/wolf pelt fur strands w/ soft matte roughness
  6. T_HL_WovenStraw        (1024x1024) - Coiled bound archery target straw bundles w/ helical fiber normals
  7. T_HL_StagAntlerBone    (1024x1024) - Sculpted pearled & fluted stag antler bone micro-relief

All normal maps use DirectX convention (+X right, -Y up / flipped green for UE5 TC_NORMALMAP).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R2_20261208/Textures")


# =============================================================================
# VECTORIZED SEAMLESS TILEABLE NOISE & NORMAL MAP ENGINE
# =============================================================================
def _tile_noise(shape: tuple[int, int], period_y: int, period_x: int, seed: int) -> np.ndarray:
    """Smooth C2-continuous seamless periodic value noise on [0, 1]."""
    rng = np.random.default_rng(seed)
    grid = rng.random((period_y, period_x), dtype=np.float32)
    h, w = shape
    ys = (np.arange(h, dtype=np.float32) / h) * period_y
    xs = (np.arange(w, dtype=np.float32) / w) * period_x
    iy0 = np.floor(ys).astype(np.int32) % period_y
    ix0 = np.floor(xs).astype(np.int32) % period_x
    iy1 = (iy0 + 1) % period_y
    ix1 = (ix0 + 1) % period_x
    fy = ys - np.floor(ys)
    fx = xs - np.floor(xs)
    # Quintic smoothstep
    sy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    sx = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)

    v00 = grid[iy0[:, None], ix0[None, :]]
    v10 = grid[iy0[:, None], ix1[None, :]]
    v01 = grid[iy1[:, None], ix0[None, :]]
    v11 = grid[iy1[:, None], ix1[None, :]]
    top = v00 + (v10 - v00) * sx[None, :]
    bot = v01 + (v11 - v01) * sx[None, :]
    return (top + (bot - top) * sy[:, None]).astype(np.float32)


def tile_fbm(shape: tuple[int, int], py: int, px: int, octaves: int, seed: int, gain: float = 0.5) -> np.ndarray:
    acc = np.zeros(shape, dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        mul = 1 << o
        acc += amp * _tile_noise(shape, py * mul, px * mul, seed + o * 97)
        norm += amp
        amp *= gain
    return acc / max(norm, 1e-6)


def height_to_normal_dx(height: np.ndarray, strength: float = 6.0) -> np.ndarray:
    """Convert tileable float32 height [0..1] to uint8 RGB DirectX Normal Map (Sobel 3x3 wrap)."""
    # Wrap-around Sobel derivatives for seamless edges
    h_l = np.roll(height, 1, axis=1)
    h_r = np.roll(height, -1, axis=1)
    h_u = np.roll(height, 1, axis=0)
    h_d = np.roll(height, -1, axis=0)
    h_ul = np.roll(h_u, 1, axis=1)
    h_ur = np.roll(h_u, -1, axis=1)
    h_dl = np.roll(h_d, 1, axis=1)
    h_dr = np.roll(h_d, -1, axis=1)

    dx = ((h_ur + 2.0 * h_r + h_dr) - (h_ul + 2.0 * h_l + h_dl)) * (0.25 * strength)
    dy = ((h_dl + 2.0 * h_d + h_dr) - (h_ul + 2.0 * h_u + h_ur)) * (0.25 * strength)

    # DirectX normal: nx = -dx, ny = -dy (green points DOWN in image space = +V in UE DirectX!)
    nx = -dx
    ny = -dy
    nz = np.ones_like(height, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=2)
    return np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)


def height_to_ao(height: np.ndarray, radius_px: int = 8, strength: float = 0.65) -> np.ndarray:
    """Fast box-blur local concavity AO on seamless heightfield."""
    blur = height.copy()
    for shift in (1, 2, 4, radius_px):
        blur = (
            np.roll(blur, shift, axis=0)
            + np.roll(blur, -shift, axis=0)
            + np.roll(blur, shift, axis=1)
            + np.roll(blur, -shift, axis=1)
        ) * 0.25
    cavity = np.clip((blur - height) * 3.8 * strength, 0.0, 0.72)
    return np.clip(1.0 - cavity, 0.25, 1.0).astype(np.float32)


def save_pbr_set(stem: str, bc_f: np.ndarray, height_f: np.ndarray, rough_f: np.ndarray,
                 ao_f: np.ndarray, metal_f: np.ndarray | None = None, normal_strength: float = 7.0) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bc_u8 = np.clip(bc_f * 255.0 + 0.5, 0, 255).astype(np.uint8)
    n_u8 = height_to_normal_dx(height_f, strength=normal_strength)
    if metal_f is None:
        metal_f = np.zeros_like(rough_f, dtype=np.float32)
    orm_u8 = np.clip(np.stack([ao_f, rough_f, metal_f], axis=2) * 255.0 + 0.5, 0, 255).astype(np.uint8)

    p_bc = OUT_DIR / f"{stem}_BC.png"
    p_n = OUT_DIR / f"{stem}_N.png"
    p_orm = OUT_DIR / f"{stem}_ORM.png"
    Image.fromarray(bc_u8, mode="RGB").save(p_bc)
    Image.fromarray(n_u8, mode="RGB").save(p_n)
    Image.fromarray(orm_u8, mode="RGB").save(p_orm)
    print(f"[HL-TEX] Saved {stem:<24s} ({bc_u8.shape[1]}x{bc_u8.shape[0]})", flush=True)
    return {"bc": str(p_bc), "n": str(p_n), "orm": str(p_orm), "size": [bc_u8.shape[1], bc_u8.shape[0]]}


# =============================================================================
# 1. HAND-SPLIT OVERLAPPING NORMANDY CEDAR / OAK ROOF SHAKES (2048x2048)
# =============================================================================
def gen_cedar_shakes(sz: int = 2048) -> dict:
    shape = (sz, sz)
    rows = 8
    cols = 12
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz

    # Slight organic wave in course lines
    course_jitter = (tile_fbm(shape, 4, 8, 3, 101) - 0.5) * 0.012
    row_f = (yy + course_jitter) * rows
    row_i = np.floor(row_f).astype(np.int32) % rows
    row_t = row_f - np.floor(row_f)  # 0=top tucked under upper shake, 1=bottom thick drip butt

    # Stagger alternate rows by half a shingle + per-row seed offset
    rng = np.random.default_rng(20261208)
    row_shifts = (np.arange(rows) % 2) * 0.5 + rng.uniform(-0.18, 0.18, rows)
    col_f = (xx * cols + row_shifts[row_i])
    col_i = np.floor(col_f).astype(np.int32) % cols
    col_t = col_f - np.floor(col_f)

    # Per-shingle random variation (tilt, brightness, warmth, grain offset)
    sh_id = row_i * cols + col_i
    sh_tone = rng.uniform(0.76, 1.18, rows * cols).astype(np.float32)[sh_id]
    sh_warm = rng.uniform(-0.04, 0.05, rows * cols).astype(np.float32)[sh_id]
    sh_tilt = rng.uniform(-0.08, 0.08, rows * cols).astype(np.float32)[sh_id]

    # Split cedar vertical wood grain (anisotropic fine fibers along Y!)
    grain = tile_fbm(shape, 10, 96, 4, 117, gain=0.55)
    fine_grain = tile_fbm(shape, 24, 192, 3, 131, gain=0.55)

    # Height profile: sloped overlap ramp + crisp deep vertical gap between shakes + deep bottom drip lip!
    gap_x = np.minimum(col_t, 1.0 - col_t)
    side_bevel = np.clip(gap_x / 0.055, 0.0, 1.0)
    bot_shadow = np.clip((1.0 - row_t) / 0.06, 0.0, 1.0)
    top_tuck = np.clip(row_t / 0.14, 0.0, 1.0)

    # Shingle face height slopes UP toward bottom butt edge (row_t: 0.25 -> 0.85) then drops sharply at lap!
    h_base = (0.28 + 0.58 * row_t + sh_tilt * (col_t - 0.5)) * (0.25 + 0.75 * side_bevel) * (0.20 + 0.80 * bot_shadow)
    height = np.clip(h_base + (grain - 0.5) * 0.16 + (fine_grain - 0.5) * 0.07, 0.0, 1.0)

    # Weathering: subtle mossy dampness tucked under upper drip edges + weathered silver-brown aged oak/cedar
    moss_noise = tile_fbm(shape, 8, 8, 4, 149)
    moss_mask = np.clip((1.0 - top_tuck) * 0.9 + (1.0 - side_bevel) * 0.5 + (moss_noise - 0.52) * 1.4, 0.0, 1.0)
    moss_mask = np.clip((moss_mask - 0.35) * 1.6, 0.0, 0.65)

    # Rich weathered chestnut-slate cedar shakes (warm aged wood, never muddy black!)
    base_r = (0.29 + 0.10 * grain + sh_warm) * sh_tone
    base_g = (0.24 + 0.08 * grain + sh_warm * 0.5) * sh_tone
    base_b = (0.19 + 0.06 * grain) * sh_tone
    lap_ao = (0.42 + 0.58 * top_tuck) * (0.45 + 0.55 * side_bevel) * (0.55 + 0.45 * bot_shadow)

    bc = np.stack([base_r, base_g, base_b], axis=2) * lap_ao[:, :, None]
    moss_col = np.array([0.13, 0.17, 0.08], dtype=np.float32)
    bc = bc * (1.0 - moss_mask[:, :, None]) + moss_col[None, None, :] * moss_mask[:, :, None]

    ao = np.clip(lap_ao * height_to_ao(height, 10, 0.55), 0.22, 1.0)
    rough = np.clip(0.76 + (1.0 - grain) * 0.14 + moss_mask * 0.10, 0.55, 0.96)
    return save_pbr_set("T_HL_CedarShakes", bc, height, rough, ao, normal_strength=11.0)


# =============================================================================
# 2. DRY-STACKED MOUNTAIN FIELDSTONE & CHIMNEY MASONRY (2048x2048)
# =============================================================================
def gen_fieldstone_masonry(sz: int = 2048) -> dict:
    """Coursed irregular mountain granite/fieldstone ashlar blocks w/ deep recessed lime mortar & moss."""
    shape = (sz, sz)
    rng = np.random.default_rng(20261209)
    n_rows = 10
    n_cols = 7

    # Generate jittered tileable Voronoi cell centers in coursed stone rows
    pts_y, pts_x, stone_tone, stone_hue = [], [], [], []
    for r in range(n_rows):
        row_off = (r % 2) * 0.5
        for c in range(n_cols):
            py = (r + 0.5 + rng.uniform(-0.18, 0.18)) / n_rows
            px = ((c + row_off + 0.5 + rng.uniform(-0.24, 0.24)) % n_cols) / n_cols
            pts_y.append(py)
            pts_x.append(px)
            stone_tone.append(rng.uniform(0.74, 1.24))
            stone_hue.append(rng.uniform(-0.04, 0.05))
    pts_y = np.array(pts_y, dtype=np.float32)
    pts_x = np.array(pts_x, dtype=np.float32)
    stone_tone = np.array(stone_tone, dtype=np.float32)
    stone_hue = np.array(stone_hue, dtype=np.float32)

    # Evaluate tileable distance on 512x512 then upsample smoothly for crisp fast Voronoi, plus 2K rock detail!
    low = 512
    yy_l, xx_l = np.mgrid[0:low, 0:low].astype(np.float32) / low
    # Subtle organic stone edge warp
    warp_y = (tile_fbm((low, low), 8, 8, 3, 211) - 0.5) * 0.022
    warp_x = (tile_fbm((low, low), 8, 8, 3, 223) - 0.5) * 0.022
    wy = (yy_l + warp_y) % 1.0
    wx = (xx_l + warp_x) % 1.0

    d1 = np.full((low, low), 1e9, dtype=np.float32)
    d2 = np.full((low, low), 1e9, dtype=np.float32)
    cid = np.zeros((low, low), dtype=np.int32)

    # Stretch Y slightly so stones are wider rectangular mountain fieldstones (aspect ~1.6:1)
    for idx in range(len(pts_y)):
        dy = np.abs(wy - pts_y[idx])
        dy = np.minimum(dy, 1.0 - dy) * 1.45
        dx = np.abs(wx - pts_x[idx])
        dx = np.minimum(dx, 1.0 - dx) * 0.92
        dist = np.sqrt(dx * dx + dy * dy)
        closer1 = dist < d1
        d2 = np.where(closer1, d1, np.minimum(d2, dist))
        d1 = np.where(closer1, dist, d1)
        cid = np.where(closer1, idx, cid)

    edge_dist = d2 - d1
    # Upsample edge_dist & cell tones to 2048x2048
    edge_hi = np.asarray(Image.fromarray(np.clip(edge_dist * 12.0, 0, 1)).resize((sz, sz), Image.Resampling.BILINEAR), dtype=np.float32)
    tone_hi = np.asarray(Image.fromarray(stone_tone[cid]).resize((sz, sz), Image.Resampling.NEAREST), dtype=np.float32)
    hue_hi = np.asarray(Image.fromarray(stone_hue[cid] + 0.5).resize((sz, sz), Image.Resampling.NEAREST), dtype=np.float32) - 0.5

    # 2K fractured granite rock surface micro-relief + chipped ridges!
    rock_macro = tile_fbm(shape, 12, 12, 5, 239, gain=0.55)
    rock_micro = tile_fbm(shape, 48, 48, 4, 251, gain=0.58)
    mortar_mask = np.clip(1.0 - edge_hi / 0.22, 0.0, 1.0)
    stone_dome = np.clip(edge_hi / 0.34, 0.0, 1.0)
    stone_dome = np.sqrt(stone_dome)  # rounded sculpted stone face bevel!

    height = np.clip(
        0.16 * mortar_mask + (0.34 + 0.52 * stone_dome + (rock_macro - 0.5) * 0.24 + (rock_micro - 0.5) * 0.10) * (1.0 - mortar_mask),
        0.0, 1.0,
    )

    # Rich cool-warm mountain granite & slate fieldstone with recessed sandy-grey lime mortar & crevice moss!
    st_r = (0.34 + 0.14 * rock_macro + hue_hi) * tone_hi
    st_g = (0.33 + 0.13 * rock_macro + hue_hi * 0.4) * tone_hi
    st_b = (0.29 + 0.11 * rock_macro - hue_hi * 0.6) * tone_hi
    mortar_col = np.array([0.22, 0.21, 0.18], dtype=np.float32) * (0.85 + 0.30 * rock_micro[:, :, None])

    bc = np.stack([st_r, st_g, st_b], axis=2) * (1.0 - mortar_mask[:, :, None]) + mortar_col * mortar_mask[:, :, None]
    moss_n = tile_fbm(shape, 10, 10, 4, 269)
    moss = np.clip((mortar_mask * 0.85 + (1.0 - stone_dome) * 0.35) * np.clip((moss_n - 0.42) * 2.4, 0.0, 1.0), 0.0, 0.58)
    moss_col = np.array([0.12, 0.16, 0.075], dtype=np.float32)
    bc = bc * (1.0 - moss[:, :, None]) + moss_col[None, None, :] * moss[:, :, None]

    ao = np.clip((1.0 - mortar_mask * 0.55) * height_to_ao(height, 12, 0.72), 0.20, 1.0)
    rough = np.clip(0.78 + mortar_mask * 0.16 + (0.5 - rock_micro) * 0.12, 0.58, 0.98)
    return save_pbr_set("T_HL_FieldstoneMasonry", bc, height, rough, ao, normal_strength=13.5)


# =============================================================================
# 3. ADZE-HEWN WEATHERED NORMANDY OAK TIMBER (2048x2048)
# =============================================================================
def gen_hand_hewn_timber(sz: int = 2048) -> dict:
    """Rich weathered oak timber planks w/ deep grain fibers, adze scallops, growth knots & drying checks."""
    shape = (sz, sz)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz

    # 6 plank bands along Y with subtle per-plank tone & bevel seam
    n_planks = 6
    pf = yy * n_planks
    pi = np.floor(pf).astype(np.int32) % n_planks
    pt = pf - np.floor(pf)
    rng = np.random.default_rng(20261210)
    p_tone = rng.uniform(0.84, 1.15, n_planks).astype(np.float32)[pi]

    seam = np.clip(np.minimum(pt, 1.0 - pt) / 0.025, 0.0, 1.0)

    # Long wavy wood grain running along X!
    warp = (tile_fbm(shape, 6, 4, 3, 307) - 0.5) * 0.10
    ring_f = (yy * 28.0 + warp * 12.0 + tile_fbm(shape, 16, 6, 4, 313) * 2.2)
    rings = 0.5 + 0.5 * np.sin(ring_f * math.tau)
    fibers = tile_fbm(shape, 96, 12, 4, 331, gain=0.56)
    fine_pores = tile_fbm(shape, 192, 24, 3, 347, gain=0.58)
    # Adze-hewn subtle broad chisel facets along X
    adze = tile_fbm(shape, 12, 18, 3, 353)
    # Deep longitudinal drying cracks
    crack_src = tile_fbm(shape, 36, 4, 3, 367)
    cracks = np.clip((0.12 - np.abs(crack_src - 0.5)) / 0.12, 0.0, 1.0) ** 3

    height = np.clip(
        (0.55 + 0.16 * rings + 0.16 * fibers + 0.07 * fine_pores + 0.08 * (adze - 0.5) - 0.38 * cracks)
        * (0.28 + 0.72 * seam),
        0.0, 1.0,
    )

    # Neutral warm-oak base (designed to accept StyleTint cleanly for DarkWood / Oak / OiledOak / Sawn!)
    base_r = (0.48 + 0.14 * rings + 0.08 * fibers - 0.20 * cracks) * p_tone
    base_g = (0.39 + 0.12 * rings + 0.06 * fibers - 0.17 * cracks) * p_tone
    base_b = (0.29 + 0.09 * rings + 0.05 * fibers - 0.13 * cracks) * p_tone
    seam_ao = 0.42 + 0.58 * seam
    bc = np.stack([base_r, base_g, base_b], axis=2) * seam_ao[:, :, None]

    ao = np.clip(seam_ao * (1.0 - 0.45 * cracks) * height_to_ao(height, 8, 0.55), 0.22, 1.0)
    rough = np.clip(0.68 + (1.0 - rings) * 0.14 + cracks * 0.18 + (0.5 - fine_pores) * 0.10, 0.45, 0.96)
    return save_pbr_set("T_HL_HandHewnTimber", bc, height, rough, ao, normal_strength=10.5)


# =============================================================================
# 4. DEEPLY FURROWED MOUNTAIN PINE / OAK BARK (2048x2048)
# =============================================================================
def gen_pine_bark(sz: int = 2048) -> dict:
    shape = (sz, sz)
    macro = tile_fbm(shape, 8, 22, 4, 401, gain=0.55)
    ridges = np.abs(tile_fbm(shape, 10, 36, 4, 419, gain=0.55) - 0.5) * 2.0
    plates = np.clip(ridges ** 0.72, 0.0, 1.0)
    flakes = tile_fbm(shape, 48, 96, 4, 431, gain=0.58)
    height = np.clip(0.15 + 0.62 * plates + 0.14 * macro + 0.12 * flakes, 0.0, 1.0)

    crev = np.clip(1.0 - plates * 1.4, 0.0, 1.0)
    bc_r = 0.25 + 0.14 * plates + 0.06 * flakes - 0.10 * crev
    bc_g = 0.20 + 0.11 * plates + 0.05 * flakes - 0.08 * crev
    bc_b = 0.15 + 0.08 * plates + 0.04 * flakes - 0.06 * crev
    bc = np.stack([bc_r, bc_g, bc_b], axis=2)

    lichen = np.clip((tile_fbm(shape, 12, 12, 3, 449) - 0.58) * 3.0 * (1.0 - crev * 0.5), 0.0, 0.40)
    bc = bc * (1.0 - lichen[:, :, None]) + np.array([0.16, 0.20, 0.11], dtype=np.float32)[None, None, :] * lichen[:, :, None]
    ao = np.clip((1.0 - crev * 0.55) * height_to_ao(height, 10, 0.65), 0.18, 1.0)
    rough = np.clip(0.84 + crev * 0.10 + (0.5 - flakes) * 0.08, 0.68, 0.98)
    return save_pbr_set("T_HL_PineBark", bc, height, rough, ao, normal_strength=13.0)


# =============================================================================
# 5. COMBED WILD DEER / WOLF PELT FUR (2048x2048)
# =============================================================================
def gen_wild_pelt_fur(sz: int = 2048) -> dict:
    """High-frequency directional animal pelt hair tufts & soft matte roughness."""
    shape = (sz, sz)
    clump = tile_fbm(shape, 12, 24, 4, 503, gain=0.55)
    strands = tile_fbm(shape, 20, 144, 4, 521, gain=0.60)
    micro_hair = tile_fbm(shape, 48, 256, 3, 541, gain=0.60)
    patch = tile_fbm(shape, 4, 4, 3, 557)

    height = np.clip(0.35 + 0.28 * clump + 0.26 * strands + 0.14 * micro_hair, 0.0, 1.0)
    # Neutral warm-grey-brown fur base so MI_HL_DeerPeltRusset & MI_HL_WolfPeltDark tint cleanly!
    luma = 0.44 + 0.18 * patch + 0.22 * strands + 0.10 * micro_hair
    bc = np.stack([luma * 1.06, luma * 0.96, luma * 0.84], axis=2)
    ao = np.clip(0.55 + 0.45 * height, 0.30, 1.0)
    rough = np.clip(0.82 + (1.0 - strands) * 0.12, 0.72, 0.97)
    return save_pbr_set("T_HL_WildPeltFur", bc, height, rough, ao, normal_strength=8.5)


# =============================================================================
# 6. WOVEN COILED ARCHERY STRAW (1024x1024)
# =============================================================================
def gen_woven_straw(sz: int = 1024) -> dict:
    shape = (sz, sz)
    yy, _ = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    coils = 0.5 + 0.5 * np.sin(yy * 24.0 * math.tau)
    stalks = tile_fbm(shape, 96, 14, 4, 601, gain=0.58)
    cross_tie = tile_fbm(shape, 16, 48, 3, 617)
    height = np.clip(0.28 + 0.34 * (coils ** 0.65) + 0.26 * stalks + 0.10 * cross_tie, 0.0, 1.0)

    bc = np.stack([
        0.58 + 0.18 * stalks + 0.08 * coils,
        0.48 + 0.15 * stalks + 0.07 * coils,
        0.26 + 0.10 * stalks + 0.04 * coils,
    ], axis=2)
    ao = np.clip(0.45 + 0.55 * (coils ** 0.5), 0.28, 1.0)
    rough = np.clip(0.82 + (1.0 - stalks) * 0.12, 0.68, 0.96)
    return save_pbr_set("T_HL_WovenStraw", bc, height, rough, ao, normal_strength=9.5)


# =============================================================================
# 7. PEARLED & FLUTED STAG ANTLER BONE (1024x1024)
# =============================================================================
def gen_stag_antler_bone(sz: int = 1024) -> dict:
    shape = (sz, sz)
    flutes = tile_fbm(shape, 10, 48, 4, 701, gain=0.55)
    pearls = tile_fbm(shape, 36, 36, 4, 719, gain=0.58)
    height = np.clip(0.32 + 0.42 * flutes + 0.24 * pearls, 0.0, 1.0)

    bc = np.stack([
        0.64 + 0.14 * flutes - 0.08 * (1.0 - pearls),
        0.59 + 0.13 * flutes - 0.09 * (1.0 - pearls),
        0.48 + 0.10 * flutes - 0.08 * (1.0 - pearls),
    ], axis=2)
    ao = np.clip(height_to_ao(height, 6, 0.55), 0.35, 1.0)
    rough = np.clip(0.62 + (1.0 - flutes) * 0.18, 0.46, 0.88)
    return save_pbr_set("T_HL_StagAntlerBone", bc, height, rough, ao, normal_strength=7.5)


def main():
    manifest = {
        "T_HL_CedarShakes": gen_cedar_shakes(2048),
        "T_HL_FieldstoneMasonry": gen_fieldstone_masonry(2048),
        "T_HL_HandHewnTimber": gen_hand_hewn_timber(2048),
        "T_HL_PineBark": gen_pine_bark(2048),
        "T_HL_WildPeltFur": gen_wild_pelt_fur(2048),
        "T_HL_WovenStraw": gen_woven_straw(1024),
        "T_HL_StagAntlerBone": gen_stag_antler_bone(1024),
    }
    mf_path = OUT_DIR / "pbr_textures_manifest.json"
    mf_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"HUNTER_LODGE_PBR_TEXTURES_OK -> {mf_path} ({len(manifest)} sets / {len(manifest)*3} PNGs)", flush=True)


if __name__ == "__main__":
    main()
