"""Blender 5.1 Terrain-Heightmap-Driven Culinary Authoring V2 — Photorealistic Height-Blended Relief Dishes!

Directly applies FPSGAME's terrain heightmap workflow (ground-material-layered-20260918.md) to culinary props:
  1. Synthesizes 2048x2048 continuous multi-layer Food Relief Heightfields for BOTH dishes:
       - SM_Dish_TomatoScrambledEggs (西红柿炒鸡蛋):
           * 84% generous central food island framed by a crisp 1.4-2.0 cm glowing tomato-oil broth border
           * Proud, billowing, craggy foamy wok-scrambled egg clouds (creamy pale-butter peaks, rich yolk-gold body,
             localized vermilion-orange tomato-juice staining ONLY in deep valleys & rims!)
           * Lush softened stewed-down pulpy tomato chunks w/ fibrous scarlet flesh, pale translucent pulp veins & seeds
           * Soft circular floating golden-red oil droplets in broth (zero spiderweb noise, zero flat mirror glare!)
       - SM_Dish_TomatoStirFryPork (西红柿小炒肉):
           * 84% generous central island of organically curled wok-seared marbled pork slices (natural warped lean
             grain + translucent rendered golden-ivory fat border + Maillard glaze, ZERO comb-like stripes!)
           * Softened stewed tomato chunks & rich caramelized savory tomato-pork reduction jus
  2. Displaces watertight high-density polar basin relief meshes directly from the 2K heightfield (3 explicit LODs!)
     seated seamlessly inside the deepened artisan stoneware soup-plate + 14 delicate flat-lying diagonal chopped
     spring-green scallion slivers perched organically at the central crown!
  3. Upgrades live wok-tossing pieces (SM_CookingPiece_Egg, SM_CookingPiece_Tomato) to match 1:1!
  4. Renders updated 512x512 RGBA transparent inventory icons + side-by-side reference QA contact sheet.
"""
from __future__ import annotations

import json
import math
import random
import shutil
import sys
from pathlib import Path

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

IS_TEX_ONLY = ("--gen-textures" in sys.argv)
IS_SHEET_ONLY = ("--compose-sheet" in sys.argv)

if IS_TEX_ONLY or IS_SHEET_ONLY:
    from PIL import Image, ImageDraw
else:
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Vector

import author_aaa_seasonings_and_dish as base_art
import author_egg_and_tomato_eggs as egg_art

REPO_ROOT = base_art.REPO_ROOT
SRC_ROOT = base_art.SRC_ROOT
TEX_DIR = SRC_ROOT / "HeightmapDishes"
EXPORT_DIR = base_art.EXPORT_DIR
ICON_SRC_DIR = base_art.ICON_SRC_DIR
ICON_GAME_DIR = base_art.ICON_GAME_DIR
REVIEW_DIR = base_art.REVIEW_DIR
QA_TMP = REVIEW_DIR / "_tmp_hm_qa"

for d in (TEX_DIR, EXPORT_DIR, ICON_SRC_DIR, ICON_GAME_DIR, REVIEW_DIR, QA_TMP):
    d.mkdir(parents=True, exist_ok=True)

BASIN_R_CM = 10.95  # Radius mapped to [0..1] UV edge (matches curved inner plate wall cleanly!)


# ---------------------------------------------------------------------------
# 1. Vectorized Heightmap Math Primitives (Terrain-Style Smooth-Max, Whiteout Normal, Cavity AO)
# ---------------------------------------------------------------------------
def _blur2d(arr: np.ndarray, radius_px: float) -> np.ndarray:
    """Exact float32 2D Gaussian blur via vectorized NumPy rfft2 (zero quantization, 0.1s at 2K!)."""
    h, w = arr.shape
    fy = np.fft.fftfreq(h).astype(np.float32)[:, None]
    fx = np.fft.rfftfreq(w).astype(np.float32)[None, :]
    sigma = max(0.5, float(radius_px) * 0.5)
    g = np.exp(-2.0 * (math.pi * sigma) ** 2 * (fx * fx + fy * fy))
    out = np.fft.irfft2(np.fft.rfft2(arr.astype(np.float32)) * g, s=(h, w))
    return out.astype(np.float32)


def _ridged_fbm(h: int, w: int, octaves: int = 5, base_res: int = 10, seed: int = 77) -> np.ndarray:
    """Billowing ruffled foam / craggy curd noise (1 - |2*n - 1|)^1.45 across octaves!"""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.55
    tot = 0.0
    for o in range(octaves):
        gh = max(3, min(h, base_res * (2 ** o)))
        gw = max(3, min(w, base_res * (2 ** o)))
        grid = rng.random((gh, gw), dtype=np.float32)
        im = Image.fromarray((grid * 255.0).astype(np.uint8), mode="L").resize((w, h), Image.BICUBIC)
        n = np.asarray(im, dtype=np.float32) / 255.0
        ridge = (1.0 - np.abs(n * 2.0 - 1.0)) ** 1.45
        acc += ridge * amp
        tot += amp
        amp *= 0.52
    return np.clip(acc / max(tot, 1e-6), 0.0, 1.0)


def _soft_max(a: np.ndarray, b: np.ndarray, k: float) -> np.ndarray:
    h = np.clip(0.5 + 0.5 * (b - a) / max(k, 1e-5), 0.0, 1.0)
    return a * (1.0 - h) + b * h + k * h * (1.0 - h)


def _sigmoid(x: np.ndarray, sharpness: float) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x * sharpness, -18.0, 18.0)))


def _whiteout_blend_normal(n1: np.ndarray, n2: np.ndarray, w2: float = 1.0) -> np.ndarray:
    """Exact Whiteout normal blending from ground-material-layered-20260918.md §5."""
    nx = n1[..., 0] + n2[..., 0] * w2
    ny = n1[..., 1] + n2[..., 1] * w2
    nz = n1[..., 2] * np.maximum(0.15, n2[..., 2])
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.stack([nx * inv, ny * inv, nz * inv], axis=-1)


def _height_to_dx_normal_vec(height: np.ndarray, strength: float) -> np.ndarray:
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -gx
    ny = gy  # DirectX UE5 green-down convention
    nz = np.ones_like(height, dtype=np.float32)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.stack([nx * inv, ny * inv, nz * inv], axis=-1)


def _norm_vec_to_u8(nvec: np.ndarray) -> np.ndarray:
    return np.clip((nvec * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)


def calibrate_fpsgame_pbr_albedo(rgb: np.ndarray, luma_scale: float = 0.68, lin_sat: float = 0.90,
                                 v_cap: float = 0.84, v_floor: float = 0.055) -> tuple[np.ndarray, dict]:
    """Enforce FPSGAME Prop Color & Contrast Standard (Docs/Art/prop-color-contrast-standard.md):
    Calibrates in PHYSICAL LINEAR LIGHT (Rec.709 luma, matching UE5 ACES & v3.1 film grading) rather than
    naive sRGB HSV — prevents fluorescent neon highlights while strictly avoiding chalky-pink reds or khaki eggs!
    """
    srgb = np.clip(rgb.astype(np.float32), 0.0, 1.0)
    # 1. Convert sRGB -> Linear light
    lin = np.power(srgb, 2.2)
    luma = 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]

    # 2. Gentle linear-light desaturation (preserves deep braised red & warm golden egg without lifting B into chalky pink!)
    lin_desat = luma[..., None] + (lin - luma[..., None]) * lin_sat

    # 3. Grounded medieval-realism albedo darkening (eliminates candy/neon albedo blowout under 3250K lighting!)
    lin_cal = np.clip(lin_desat * luma_scale, 0.0, 1.0)

    # 4. Back to sRGB + smooth highlight shoulder ceiling at v_cap + dark floor
    out = np.power(lin_cal, 1.0 / 2.2)
    cmax = np.maximum(np.maximum(out[..., 0], out[..., 1]), out[..., 2])
    v_knee = v_cap * 0.88
    v_over = np.maximum(0.0, cmax - v_knee)
    v_new = np.where(
        cmax <= v_knee,
        cmax,
        v_knee + (v_cap - v_knee) * np.tanh(v_over / max(v_cap - v_knee, 1e-4)),
    )
    v_new = np.maximum(v_floor, v_new)
    out = np.clip(out * np.where(cmax > 1e-5, v_new / np.maximum(cmax, 1e-5), 1.0)[..., None], 0.0, 1.0)

    # Report physical linear-luma + sRGB HSV metrics for automated standard gate!
    out_lin = np.power(out, 2.2)
    out_luma = 0.2126 * out_lin[..., 0] + 0.7152 * out_lin[..., 1] + 0.0722 * out_lin[..., 2]
    ocmax = np.maximum(np.maximum(out[..., 0], out[..., 1]), out[..., 2])
    ocmin = np.minimum(np.minimum(out[..., 0], out[..., 1]), out[..., 2])
    osat = np.where(ocmax > 1e-6, (ocmax - ocmin) / np.maximum(ocmax, 1e-6), 0.0)
    stats = {
        "LinLuma_P50": round(float(np.percentile(out_luma, 50)), 3),
        "LinLuma_P95": round(float(np.percentile(out_luma, 95)), 3),
        "P50_S": round(float(np.percentile(osat, 50)), 3),
        "P98_V": round(float(np.percentile(ocmax, 98)), 3),
    }
    return out, stats


def _add_warped_blob(field: np.ndarray, X: np.ndarray, Y: np.ndarray,
                     cx: float, cy: float, rx: float, ry: float, ang_rad: float,
                     amp: float, power: float, warp_x: np.ndarray, warp_y: np.ndarray,
                     warp_amt: float, k_blend: float = 0.22) -> np.ndarray:
    dx = (X - cx) + warp_x * warp_amt
    dy = (Y - cy) + warp_y * warp_amt
    ca, sa = math.cos(ang_rad), math.sin(ang_rad)
    lx = (dx * ca + dy * sa) / max(rx, 0.1)
    ly = (-dx * sa + dy * ca) / max(ry, 0.1)
    d2 = lx * lx + ly * ly
    blob = amp * np.power(np.clip(1.0 - d2, 0.0, 1.0), power)
    return _soft_max(field, blob, k_blend)


def _scatter_oil_droplets(X: np.ndarray, Y: np.ndarray, seed: int, count: int = 85) -> np.ndarray:
    """Soft round floating golden-orange oil droplets in the outer broth ring (ZERO cracked-mud spiderwebs!)."""
    rng = random.Random(seed)
    acc = np.zeros_like(X, dtype=np.float32)
    for _ in range(count):
        a = rng.uniform(0.0, math.tau)
        r = rng.uniform(6.8, 10.45)
        cx, cy = math.cos(a) * r, math.sin(a) * r
        rad = rng.uniform(0.16, 0.52)
        d2 = ((X - cx) ** 2 + (Y - cy) ** 2) / (rad * rad)
        drop = np.clip(1.0 - d2, 0.0, 1.0) ** 1.6
        acc = np.maximum(acc, drop)
    return acc


# ---------------------------------------------------------------------------
# 2A. 2K Heightmap Synthesis V2 — 西红柿炒鸡蛋 (Matches Reference Photo!)
# ---------------------------------------------------------------------------
def generate_tomato_scrambled_eggs_heightmap() -> dict[str, Path]:
    S = 2048
    lin = np.linspace(-BASIN_R_CM, BASIN_R_CM, S, dtype=np.float32)
    X, Y = np.meshgrid(lin, -lin)
    R = np.sqrt(X * X + Y * Y)
    R_norm = R / BASIN_R_CM

    wx = (base_art._fbm(S, S, 5, 10, seed=2101) - 0.5) * 2.0
    wy = (base_art._fbm(S, S, 5, 10, seed=2102) - 0.5) * 2.0
    n_med = base_art._fbm(S, S, 5, 22, seed=2103)
    n_fine = base_art._fbm(S, S, 4, 72, seed=2104)
    n_micro = base_art._fbm(S, S, 3, 190, seed=2105)
    foam_macro = _ridged_fbm(S, S, 5, 16, seed=2106)
    foam_fine = _ridged_fbm(S, S, 4, 54, seed=2107)
    foam_pores = base_art._fbm(S, S, 3, 150, seed=2108)
    oil_drops = _scatter_oil_droplets(X, Y, seed=2199, count=95)

    # --- Layer 0: Rich Simmered Tomato-Oil Broth Sea (subtle viscous puree ripples, NO mirror flat plane!) ---
    meniscus = 0.14 * np.clip((R_norm - 0.90) / 0.10, 0.0, 1.0) ** 2.0
    broth_ripple = 0.055 * (n_med - 0.5) + 0.025 * (n_fine - 0.5) + 0.03 * oil_drops
    H_broth = 1.66 + 0.22 * np.clip(1.0 - R_norm * 1.05, 0.0, 1.0) + meniscus + broth_ripple

    # Generous 84% dish island filling R ~ 0..9.5 cm, leaving a luscious 1.3-2.0 cm gleaming broth ring!
    r_warp = np.sqrt((X + 0.25 + wx * 1.15) ** 2 + (Y - 0.20 + wy * 1.15) ** 2)
    island_lift = 1.65 * np.clip(1.0 - (r_warp / 9.85) ** 2.35, 0.0, 1.0) ** 1.15

    # --- Layer 1: Lush Softened Stewed-Down Tomato Pulp Chunks INTERWEAVING RIGHT ACROSS THE CROWN! ---
    # Key composition matching user's photo: bold crimson stewed tomato chunks crown upper-left, top-center,
    # and cut vibrant red rivers between distinct golden scrambled egg clumps across the whole mound!
    H_tom_local = np.zeros((S, S), dtype=np.float32)
    tom_blobs = [
        # HERO CROWN & CENTER INTERLEAVED TOMATO CHUNKS (tall enough to win height battle cleanly over egg carpet!)
        (-1.6,  4.8, 3.2, 2.3,  18, 3.35),  # Signature lush red tomato crown upper-left (exact match to photo!)
        ( 1.2,  3.6, 2.8, 2.0, -24, 3.22),  # Upper-center tomato drape
        ( 3.4,  1.2, 2.9, 2.1,  36, 3.15),  # Mid-right juicy stewed tomato mound cutting into egg heap
        (-4.2,  1.8, 2.8, 2.0, -32, 3.05),  # Mid-left red tomato pocket
        (-0.3,  0.6, 2.3, 1.7,  12, 2.92),  # Central red tomato river dividing the central egg curds!
        ( 1.8, -1.8, 2.7, 1.9, -20, 2.95),  # Lower-right interior red tomato chunk
        (-2.8, -2.4, 2.6, 1.9,  28, 2.82),  # Lower-left interior red tomato chunk
        # Mid-ring & skirt stewed tomato chunks
        (-5.6,  4.0, 2.7, 1.9, -38, 2.28),
        ( 5.0,  3.8, 2.8, 2.0,  34, 2.30),
        (-6.4, -0.6, 2.6, 1.9,  16, 2.12),
        ( 6.2, -1.2, 2.7, 2.0, -24, 2.14),
        (-4.8, -4.6, 2.7, 1.9, -18, 2.02),
        ( 4.6, -4.8, 2.9, 2.1, -30, 2.08),
        ( 0.2, -5.2, 2.8, 2.0,  14, 2.15),
        # Soft half-submerged stewed tomato chunks peeking out in outer broth rim (bottom-right signature detail!)
        ( 6.5, -5.2, 2.5, 1.9, -28, 1.55),
        ( 2.6, -7.2, 2.5, 1.8,  20, 1.48),
        (-2.8, -7.0, 2.4, 1.8, -24, 1.44),
        (-7.2,  1.2, 2.3, 1.7,  40, 1.42),
        ( 7.3,  1.0, 2.3, 1.7, -44, 1.42),
        ( 0.2,  7.1, 2.4, 1.8,  10, 1.52),
    ]
    for cx, cy, rx, ry, deg, amp in tom_blobs:
        H_tom_local = _add_warped_blob(H_tom_local, X, Y, cx, cy, rx, ry, math.radians(deg),
                                       amp, power=0.72, warp_x=wx, warp_y=wy, warp_amt=1.18, k_blend=0.28)
    tom_pulp_mod = 0.76 + 0.34 * n_med + 0.16 * (n_fine - 0.5)
    H_tom = 1.42 + island_lift * 0.72 + H_tom_local * tom_pulp_mod

    # --- Layer 2: DISTINCT, CHUNKY, GOLDEN WOK-SCRAMBLED EGG CURDS (Separated by Red Tomato Valleys!) ---
    # Spaced organically so gleaming crimson tomato pulp weaves between golden-cream egg clouds just like photo!
    H_egg_local = np.zeros((S, S), dtype=np.float32)
    egg_blobs = [
        # Hero prominent golden scrambled-egg curds (matching photo's iconic left-center & bottom-center clouds!)
        (-1.8, -0.4, 2.15, 1.50,  72, 3.25),  # Hero bright fluffy center-left curd!
        ( 1.2,  0.5, 2.05, 1.45, -34, 3.12),  # Hero center-right golden curd
        ( 0.2, -3.2, 2.25, 1.55,  22, 3.18),  # Hero lower-center ruffled scrambled egg cloud!
        (-3.6, -0.6, 2.00, 1.40, -28, 2.88),
        ( 3.8, -0.8, 2.05, 1.42,  52, 2.90),
        ( 2.2,  4.2, 2.00, 1.40, -18, 2.86),  # Upper-right golden curd peeking next to red tomato crown
        (-3.4,  3.8, 1.95, 1.38,  44, 2.82),
        (-2.6, -4.4, 2.10, 1.48, -38, 2.85),
        ( 3.4, -3.4, 2.05, 1.45,  34, 2.82),
        ( 5.4,  2.2, 1.90, 1.35,  64, 2.58),
        (-5.6,  1.2, 1.90, 1.32, -48, 2.55),
        (-5.4, -2.6, 1.95, 1.35,  46, 2.56),
        ( 5.4, -2.6, 1.90, 1.35, -58, 2.52),
        (-0.4,  5.6, 1.85, 1.30,  16, 2.52),
        ( 1.8, -5.8, 1.95, 1.38,  48, 2.54),
        (-4.4, -5.6, 1.85, 1.30, -22, 2.40),
        # Ragged lacy golden egg scraps near outer edge of the dish island
        (-7.0, -2.0, 1.70, 1.20,  62, 2.18),
        ( 7.0,  0.6, 1.70, 1.22, -32, 2.18),
        ( 4.6,  5.2, 1.75, 1.24,  28, 2.22),
        (-5.6,  5.0, 1.70, 1.20, -40, 2.16),
        (-1.2, -7.0, 1.80, 1.26,  18, 2.22),
    ]
    for cx, cy, rx, ry, deg, amp in egg_blobs:
        H_egg_local = _add_warped_blob(H_egg_local, X, Y, cx, cy, rx, ry, math.radians(deg),
                                       amp, power=0.64, warp_x=wx, warp_y=wy, warp_amt=1.08, k_blend=0.12)

    egg_foam_relief = (0.58 + 0.54 * foam_macro + 0.24 * foam_fine - 0.10 * (foam_pores < 0.30).astype(np.float32))
    H_egg = 1.24 + island_lift * 0.80 + H_egg_local * egg_foam_relief

    # --- Terrain Height-Competition Blending (ground-material-layered-20260918.md §3!) ---
    H_food = _soft_max(H_tom, H_egg, k=0.15)
    H_total = _soft_max(H_broth, H_food, k=0.10)

    w_food = _sigmoid(H_food - H_broth - 0.04, sharpness=9.5)
    w_egg_raw = _sigmoid(H_egg - H_tom + 0.18, sharpness=6.2)
    w_egg = w_egg_raw * w_food
    w_tom = (1.0 - w_egg_raw) * w_food
    w_broth = 1.0 - w_food

    # --- Cavity Self-Shadowing AO directly from the 2K Heightfield! ---
    # Keep egg AO bright (warm translucent bounce in egg folds, NEVER muddy grey-olive!)
    h_blur_macro = _blur2d(H_total, radius_px=24.0)
    h_blur_micro = _blur2d(H_total, radius_px=5.0)
    cav_macro = np.clip((H_total - h_blur_macro) * 0.68 + 0.64, 0.0, 1.0)
    cav_micro = np.clip((H_total - h_blur_micro) * 1.55 + 0.70, 0.0, 1.0)
    ao = np.clip(0.50 + 0.30 * cav_macro + 0.22 * cav_micro, 0.46, 1.0)
    # Eggs scatter warm light internally -> lift AO floor on eggs to [0.76..1.0] while tinting valleys warm tangerine!
    ao = ao * (1.0 - w_egg * 0.55) + (0.76 + 0.24 * cav_micro) * (w_egg * 0.55)
    ao = ao * (1.0 - w_broth * 0.78) + 0.96 * (w_broth * 0.78)

    # --- Photorealistic Multi-Layer Albedo (Calibrated 1:1 to User's Reference Photo!) ---
    # 1. Broth: deep luminous simmered tomato-red + warm golden-amber outer rim + circular floating oil droplets!
    rim_halo = np.clip((R_norm - 0.78) / 0.22, 0.0, 1.0) ** 1.3
    pulp_cloud = base_art._fbm(S, S, 4, 34, seed=2115)
    col_broth = np.stack([
        0.68 + 0.17 * rim_halo + 0.12 * oil_drops - 0.06 * (pulp_cloud > 0.62).astype(np.float32),
        0.14 + 0.22 * rim_halo + 0.20 * oil_drops - 0.03 * (pulp_cloud > 0.62).astype(np.float32),
        0.022 + 0.045 * rim_halo + 0.035 * oil_drops,
    ], axis=-1)

    # 2. Stewed collapsed tomato pulp: luminous scarlet-vermilion flesh + translucent coral-pink pulp fibers + tiny seeds!
    tom_peak = np.clip((H_tom - H_broth) / 2.8, 0.0, 1.0)
    pulp_vein = np.clip((n_fine - 0.56) * 3.2, 0.0, 1.0) * (0.5 + 0.5 * tom_peak)
    tom_seeds = (base_art._fbm(S, S, 3, 135, seed=2110) > 0.85).astype(np.float32) * (0.4 + 0.6 * n_med)
    col_tom = np.stack([
        0.86 + 0.10 * tom_peak + 0.07 * pulp_vein - 0.14 * (1.0 - cav_micro) + 0.05 * tom_seeds,
        0.16 + 0.12 * tom_peak + 0.14 * pulp_vein - 0.06 * (1.0 - cav_micro) + 0.42 * tom_seeds,
        0.045 + 0.035 * tom_peak + 0.07 * pulp_vein + 0.16 * tom_seeds,
    ], axis=-1)

    # 3. LUMINOUS SUNNY GOLDEN-YELLOW SCRAMBLED EGG CURDS (Exact Reference Vibrancy — Zero Muddy Olive!)
    egg_margin = np.clip((H_egg - np.maximum(H_tom, H_broth)) / 1.15, 0.0, 1.0)
    egg_ridge = np.clip(0.55 * foam_macro + 0.32 * foam_fine + 0.38 * egg_margin - 0.14, 0.0, 1.0)
    creamy_peak = np.clip((egg_ridge - 0.56) * 3.0, 0.0, 1.0)
    wok_sear = np.clip((foam_fine - 0.72) * 4.0, 0.0, 1.0) * (1.0 - creamy_peak * 0.85) * 0.36
    # Warm glowing tangerine-orange tomato-egg glaze inside crevices & lower borders!
    sauce_soak = np.clip((0.46 - egg_margin) * 2.2 + (0.50 - cav_micro) * 1.15, 0.0, 1.0) ** 1.35

    col_egg_mid = np.stack([
        np.full_like(n_fine, 1.00),
        0.84 + 0.07 * foam_macro - 0.03 * n_micro,
        0.22 + 0.08 * foam_macro,
    ], axis=-1)
    col_egg_peak = np.stack([
        np.full_like(n_fine, 1.00),
        0.96 + 0.03 * n_fine,
        0.58 + 0.16 * n_fine,
    ], axis=-1)
    col_egg_sear = np.stack([
        0.94 + 0.04 * n_fine,
        0.56 + 0.06 * n_fine,
        0.09 + 0.03 * n_fine,
    ], axis=-1)
    col_egg_soaked = np.stack([
        0.98 + 0.02 * n_fine,
        0.44 + 0.14 * egg_margin,
        0.06 + 0.03 * n_fine,
    ], axis=-1)

    col_egg = col_egg_mid * (1.0 - creamy_peak[..., None]) + col_egg_peak * creamy_peak[..., None]
    col_egg = col_egg * (1.0 - wok_sear[..., None]) + col_egg_sear * wok_sear[..., None]
    col_egg = col_egg * (1.0 - sauce_soak[..., None] * 0.65) + col_egg_soaked * (sauce_soak[..., None] * 0.65)

    bc = (col_broth * w_broth[..., None]
          + col_tom * w_tom[..., None]
          + col_egg * w_egg[..., None])
    # Warm crimson-amber crevice tint (lighter & warmer on eggs so they stay glowing golden!)
    crev_dark = np.clip(1.0 - cav_micro, 0.0, 1.0) * (w_tom + 0.45 * w_egg)
    bc = bc * (1.0 - 0.22 * crev_dark[..., None]) + np.array([0.74, 0.18, 0.025], dtype=np.float32) * (0.22 * crev_dark[..., None])

    # --- Calibrated Thick-Sauce & Fluffy-Egg Roughness (ZERO flat mirror glare!) ---
    # Thick stewed tomato broth has soft sparkling sheen (0.14..0.20, brighter on floating oil droplets 0.08)
    rough_broth = 0.16 + 0.04 * n_fine - 0.07 * oil_drops
    rough_tom = 0.14 + 0.07 * (1.0 - cav_micro) + 0.05 * n_fine
    rough_egg = (0.18 + 0.22 * creamy_peak + 0.07 * (foam_pores < 0.30).astype(np.float32)) * (1.0 - sauce_soak * 0.35) + 0.12 * (sauce_soak * 0.35)
    rough = np.clip(rough_broth * w_broth + rough_tom * w_tom + rough_egg * w_egg, 0.075, 0.56)

    # ClearCoat Wet-Glaze Mask (subtle glistening oil sheen, never plastic mirror!)
    wet_mask = np.clip(
        (0.56 + 0.28 * oil_drops) * w_broth
        + 0.62 * w_tom
        + (0.18 + 0.44 * sauce_soak - 0.14 * creamy_peak) * w_egg,
        0.05, 0.88,
    )

    # --- Multi-Scale Whiteout DirectX Normal Map ---
    h_detail_meso = (H_total - _blur2d(H_total, radius_px=10.0))
    n_meso = _height_to_dx_normal_vec(h_detail_meso, strength=7.2)
    micro_h = (
        (0.06 * n_med + 0.04 * oil_drops) * w_broth
        + (0.28 * n_fine + 0.16 * n_micro + 0.18 * tom_seeds) * w_tom
        + (0.42 * foam_fine + 0.24 * n_micro - 0.22 * (foam_pores < 0.32).astype(np.float32)) * w_egg
    )
    n_micro_vec = _height_to_dx_normal_vec(micro_h, strength=5.4)
    n_final = _whiteout_blend_normal(n_meso, n_micro_vec, w2=0.95)

    h_min, h_max = float(H_total.min()), float(H_total.max())
    h_norm = np.clip((H_total - h_min) / max(h_max - h_min, 1e-4), 0.0, 1.0)

    p_bc = TEX_DIR / "T_Dish_TomatoEggs_BC.png"
    p_n = TEX_DIR / "T_Dish_TomatoEggs_N.png"
    p_orm = TEX_DIR / "T_Dish_TomatoEggs_ORM.png"
    p_h = TEX_DIR / "T_Dish_TomatoEggs_HMask.png"
    p_npy = TEX_DIR / "tomato_eggs_height_cm.npy"

    # Apply physical linear-light FPSGAME Color & Contrast calibration (deep rich braised crimson + warm golden eggs, zero chalk/neon!)
    bc, te_stats = calibrate_fpsgame_pbr_albedo(bc, luma_scale=0.68, lin_sat=0.92, v_cap=0.84, v_floor=0.055)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_bc)
    Image.fromarray(_norm_vec_to_u8(n_final), mode="RGB").save(p_n)
    orm = np.stack([ao, rough, np.zeros_like(ao)], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_orm)
    hmask = np.stack([h_norm, wet_mask, w_egg], axis=-1)
    Image.fromarray(np.clip(hmask * 255.0, 0, 255).astype(np.uint8), mode="RGB").resize((1024, 1024), Image.BICUBIC).save(p_h)
    np.save(p_npy, H_total.astype(np.float32))
    print(f"HM_TOMATO_EGGS_V4_CAL_OK: H=[{h_min:.2f}..{h_max:.2f}] cm, egg={float(w_egg.mean())*100:.1f}%, tom={float(w_tom.mean())*100:.1f}%, stats={te_stats}")
    return {"bc": p_bc, "n": p_n, "orm": p_orm, "hmask": p_h, "npy": p_npy}


# ---------------------------------------------------------------------------
# 2B. 2K Heightmap Synthesis V2 — 西红柿小炒肉 (Organic Seared Pork Slices + Stewed Tomato!)
# ---------------------------------------------------------------------------
def generate_tomato_stir_fry_pork_heightmap() -> dict[str, Path]:
    S = 2048
    lin = np.linspace(-BASIN_R_CM, BASIN_R_CM, S, dtype=np.float32)
    X, Y = np.meshgrid(lin, -lin)
    R = np.sqrt(X * X + Y * Y)
    R_norm = R / BASIN_R_CM

    wx = (base_art._fbm(S, S, 5, 10, seed=3101) - 0.5) * 2.0
    wy = (base_art._fbm(S, S, 5, 10, seed=3102) - 0.5) * 2.0
    n_med = base_art._fbm(S, S, 5, 22, seed=3103)
    n_fine = base_art._fbm(S, S, 4, 72, seed=3104)
    n_micro = base_art._fbm(S, S, 3, 190, seed=3105)
    ridge_sear = _ridged_fbm(S, S, 5, 18, seed=3106)
    ridge_fine = _ridged_fbm(S, S, 4, 52, seed=3107)
    oil_drops = _scatter_oil_droplets(X, Y, seed=3199, count=90)

    # Layer 0: Rich savory caramelized tomato-pork reduction jus sea
    meniscus = 0.14 * np.clip((R_norm - 0.90) / 0.10, 0.0, 1.0) ** 2.0
    H_broth = 1.65 + 0.22 * np.clip(1.0 - R_norm * 1.05, 0.0, 1.0) + meniscus + 0.05 * (n_med - 0.5) + 0.03 * oil_drops

    # Generous 84% central food island!
    r_warp = np.sqrt((X - 0.20 + wx * 1.15) ** 2 + (Y + 0.15 + wy * 1.15) ** 2)
    island_lift = 1.62 * np.clip(1.0 - (r_warp / 9.85) ** 2.35, 0.0, 1.0) ** 1.15

    # Layer 1: Lush softened stewed tomato chunks INTERWEAVING RIGHT AMONG THE PORK SLICES!
    H_tom_local = np.zeros((S, S), dtype=np.float32)
    tom_blobs = [
        # Bold interior scarlet stewed tomato chunks breaking up the seared meat center!
        (-2.2,  4.4, 2.9, 2.1,  20, 3.05),
        ( 2.8,  2.4, 2.7, 1.9, -28, 2.95),
        (-3.2, -0.4, 2.6, 1.9,  36, 2.90),
        ( 0.4, -2.4, 2.7, 1.9, -18, 2.88),
        ( 0.6,  1.2, 2.3, 1.6,  14, 2.82),
        # Mid & outer stewed tomato chunks
        ( 5.4,  2.8, 2.8, 2.0,  42, 2.32),
        (-5.6,  2.6, 2.8, 2.0, -32, 2.28),
        ( 5.8, -1.8, 2.7, 2.0, -48, 2.18),
        (-5.8, -2.2, 2.7, 1.9,  44, 2.16),
        (-0.2, -5.0, 2.9, 2.0,  10, 2.18),
        (-5.0, -4.8, 2.6, 1.9, -40, 2.02),
        ( 5.2, -4.6, 2.7, 2.0,  32, 2.02),
        ( 2.4, -7.2, 2.4, 1.8, -18, 1.52),
        (-2.4, -7.0, 2.4, 1.8,  22, 1.48),
        ( 0.0,  7.0, 2.4, 1.8,  12, 1.54),
    ]
    for cx, cy, rx, ry, deg, amp in tom_blobs:
        H_tom_local = _add_warped_blob(H_tom_local, X, Y, cx, cy, rx, ry, math.radians(deg),
                                       amp, power=0.74, warp_x=wx, warp_y=wy, warp_amt=1.15, k_blend=0.30)
    H_tom = 1.40 + island_lift * 0.72 + H_tom_local * (0.76 + 0.34 * n_med + 0.14 * (n_fine - 0.5))

    # Layer 2: 24 Proud Organically Curled, Wok-Seared Marbled Pork Slices (interwoven with vibrant red tomato chunks!)
    H_pork_local = np.zeros((S, S), dtype=np.float32)
    pork_fat_acc = np.zeros((S, S), dtype=np.float32)
    pork_edge_acc = np.zeros((S, S), dtype=np.float32)

    pork_specs = [
        # Center hero seared pork slices framing the interior red tomato chunks
        (-1.4,  1.2, 2.9, 1.50,  32, 3.05),
        ( 2.0, -0.4, 2.8, 1.45, -42, 3.00),
        (-0.8, -1.0, 2.7, 1.45,  16, 2.95),
        (-4.2,  2.2, 2.7, 1.42, -24, 2.76),
        ( 3.6,  4.0, 2.7, 1.42,  52, 2.74),
        (-4.2, -2.4, 2.7, 1.42,  66, 2.72),
        ( 4.0, -2.4, 2.7, 1.42, -60, 2.70),
        ( 0.6,  4.4, 2.6, 1.38, -12, 2.72),
        ( 1.8, -4.4, 2.7, 1.42,  36, 2.72),
        (-2.4, -4.6, 2.6, 1.38, -30, 2.64),
        ( 4.8,  0.6, 2.5, 1.35,  22, 2.58),
        (-5.6,  0.8, 2.5, 1.35, -46, 2.52),
        ( 5.4, -3.4, 2.5, 1.32,  14, 2.40),
        (-5.2, -3.8, 2.4, 1.30,  42, 2.38),
        ( 2.6,  5.6, 2.4, 1.30, -54, 2.36),
        (-3.2,  5.6, 2.4, 1.30,  28, 2.32),
        (-0.8, -6.2, 2.4, 1.30,  20, 2.24),
        (-6.8, -1.4, 2.3, 1.25,  58, 2.18),
        ( 6.8, -1.0, 2.3, 1.25, -52, 2.18),
        (-6.2,  4.0, 2.2, 1.22, -18, 2.12),
        ( 6.2,  3.8, 2.2, 1.22,  24, 2.12),
        (-4.0, -6.2, 2.2, 1.22,  34, 2.10),
        ( 4.2, -6.0, 2.2, 1.22, -40, 2.10),
    ]
    for cx, cy, rx, ry, deg, amp in pork_specs:
        ang = math.radians(deg)
        dx = (X - cx) + wx * 0.85
        dy = (Y - cy) + wy * 0.85
        ca, sa = math.cos(ang), math.sin(ang)
        lx = (dx * ca + dy * sa) / max(rx, 0.1)
        ly = (-dx * sa + dy * ca) / max(ry, 0.1)
        d2 = lx * lx + ly * ly
        mask = np.clip(1.0 - d2, 0.0, 1.0)
        # Organic cupped slice rim (crispy curled fat edge!)
        curl_rim = 1.0 + 0.20 * np.clip(d2, 0.0, 0.82) * (0.6 + 0.4 * ridge_sear)
        blob = amp * np.power(mask, 0.56) * curl_rim
        winner = (blob > H_pork_local).astype(np.float32)
        # Rendered translucent golden-ivory pork belly fat strip along one side (ly > 0.25)
        fat_band = np.clip((ly - 0.22 + (n_med - 0.5) * 0.30) * 4.2, 0.0, 1.0) * (mask > 0.08).astype(np.float32)
        rim_char = np.clip((d2 - 0.52) * 2.5, 0.0, 1.0) * (mask > 0.04).astype(np.float32)
        pork_fat_acc = pork_fat_acc * (1.0 - winner) + fat_band * winner
        pork_edge_acc = pork_edge_acc * (1.0 - winner) + rim_char * winner
        H_pork_local = _soft_max(H_pork_local, blob, 0.13)

    # Organic seared meat surface modulation (NO artificial parallel sine stripes!)
    H_pork = 1.30 + island_lift * 0.88 + H_pork_local * (0.82 + 0.22 * ridge_sear + 0.10 * (n_fine - 0.5))

    H_food = _soft_max(H_tom, H_pork, k=0.14)
    H_total = _soft_max(H_broth, H_food, k=0.10)

    w_food = _sigmoid(H_food - H_broth - 0.04, sharpness=9.5)
    w_pork_raw = _sigmoid(H_pork - H_tom + 0.08, sharpness=6.5)
    w_pork = w_pork_raw * w_food
    w_tom = (1.0 - w_pork_raw) * w_food
    w_broth = 1.0 - w_food

    # Cavity AO
    h_blur_macro = _blur2d(H_total, radius_px=24.0)
    h_blur_micro = _blur2d(H_total, radius_px=5.0)
    cav_macro = np.clip((H_total - h_blur_macro) * 0.68 + 0.64, 0.0, 1.0)
    cav_micro = np.clip((H_total - h_blur_micro) * 1.55 + 0.70, 0.0, 1.0)
    ao = np.clip(0.46 + 0.32 * cav_macro + 0.24 * cav_micro, 0.42, 1.0)
    ao = ao * (1.0 - w_broth * 0.78) + 0.96 * (w_broth * 0.78)

    # 1. Broth: rich reddish-amber savory tomato-pork reduction jus + round floating oil droplets
    rim_halo = np.clip((R_norm - 0.78) / 0.22, 0.0, 1.0) ** 1.3
    col_broth = np.stack([
        0.60 + 0.19 * rim_halo + 0.14 * oil_drops,
        0.12 + 0.19 * rim_halo + 0.18 * oil_drops,
        0.022 + 0.038 * rim_halo + 0.03 * oil_drops,
    ], axis=-1)

    # 2. Stewed collapsed tomato pulp (same luscious juicy stewed look!)
    tom_peak = np.clip((H_tom - H_broth) / 2.8, 0.0, 1.0)
    pulp_vein = np.clip((n_fine - 0.56) * 3.2, 0.0, 1.0) * (0.5 + 0.5 * tom_peak)
    tom_seeds = (base_art._fbm(S, S, 3, 135, seed=3110) > 0.85).astype(np.float32) * (0.4 + 0.6 * n_med)
    col_tom = np.stack([
        0.84 + 0.10 * tom_peak + 0.07 * pulp_vein - 0.14 * (1.0 - cav_micro) + 0.05 * tom_seeds,
        0.15 + 0.12 * tom_peak + 0.13 * pulp_vein - 0.06 * (1.0 - cav_micro) + 0.40 * tom_seeds,
        0.042 + 0.032 * tom_peak + 0.06 * pulp_vein + 0.15 * tom_seeds,
    ], axis=-1)

    # 3. Wok-seared marbled pork slices (warm rosy-brown braised lean + luminous golden-cream rendered fat!)
    pork_margin = np.clip((H_pork - np.maximum(H_tom, H_broth)) / 1.1, 0.0, 1.0)
    sear_m = np.clip((ridge_fine - 0.58) * 2.8, 0.0, 1.0)
    char_rim = np.clip(pork_edge_acc * (0.5 + 0.5 * ridge_fine), 0.0, 1.0) * 0.55
    glaze_soak = np.clip((0.36 - pork_margin) * 2.4 + (0.45 - cav_micro) * 1.0, 0.0, 1.0) ** 1.4

    # Appetizing warm stir-fried pork lean (NOT overly dark charcoal-grey!)
    col_lean = np.stack([
        0.58 + 0.08 * n_med - 0.14 * sear_m - 0.18 * char_rim + 0.04 * n_fine,
        0.31 + 0.06 * n_med - 0.10 * sear_m - 0.12 * char_rim + 0.03 * n_fine,
        0.19 + 0.04 * n_med - 0.06 * sear_m - 0.07 * char_rim,
    ], axis=-1)
    # Glistening rendered golden-ivory pork belly fat edge (makes slices instantly read as authentic stir-fried pork!)
    col_fat = np.stack([
        0.89 - 0.12 * sear_m + 0.04 * n_fine,
        0.73 - 0.15 * sear_m + 0.04 * n_fine,
        0.48 - 0.14 * sear_m + 0.04 * n_fine,
    ], axis=-1)
    col_pork = col_lean * (1.0 - pork_fat_acc[..., None]) + col_fat * pork_fat_acc[..., None]
    col_pork_glaze = np.array([0.74, 0.19, 0.042], dtype=np.float32)
    col_pork = col_pork * (1.0 - glaze_soak[..., None] * 0.52) + col_pork_glaze * (glaze_soak[..., None] * 0.52)

    bc = (col_broth * w_broth[..., None]
          + col_tom * w_tom[..., None]
          + col_pork * w_pork[..., None])
    crev_dark = np.clip(1.0 - cav_micro, 0.0, 1.0) * w_food
    bc = bc * (1.0 - 0.24 * crev_dark[..., None]) + np.array([0.46, 0.08, 0.018], dtype=np.float32) * (0.24 * crev_dark[..., None])

    # Calibrated appetizing glossy stir-fry oil sheen (ZERO mirror sheet!)
    rough = (
        (0.16 + 0.04 * n_fine - 0.07 * oil_drops) * w_broth
        + (0.14 + 0.07 * (1.0 - cav_micro) + 0.05 * n_fine) * w_tom
        + (0.19 + 0.12 * (1.0 - pork_fat_acc) + 0.12 * char_rim - 0.05 * glaze_soak) * w_pork
    )
    rough = np.clip(rough, 0.075, 0.54)
    wet_mask = np.clip(
        (0.56 + 0.28 * oil_drops) * w_broth
        + 0.62 * w_tom
        + (0.48 + 0.26 * pork_fat_acc + 0.14 * glaze_soak - 0.22 * char_rim) * w_pork,
        0.16, 0.88,
    )

    h_detail_meso = (H_total - _blur2d(H_total, radius_px=10.0))
    n_meso = _height_to_dx_normal_vec(h_detail_meso, strength=6.8)
    micro_h = (
        (0.06 * n_med + 0.04 * oil_drops) * w_broth
        + (0.28 * n_fine + 0.16 * n_micro + 0.18 * tom_seeds) * w_tom
        + (0.22 * ridge_fine + 0.16 * n_fine + 0.12 * n_micro) * w_pork
    )
    n_micro_vec = _height_to_dx_normal_vec(micro_h, strength=4.8)
    n_final = _whiteout_blend_normal(n_meso, n_micro_vec, w2=0.92)

    h_min, h_max = float(H_total.min()), float(H_total.max())
    h_norm = np.clip((H_total - h_min) / max(h_max - h_min, 1e-4), 0.0, 1.0)

    p_bc = TEX_DIR / "T_Dish_TomatoPork_BC.png"
    p_n = TEX_DIR / "T_Dish_TomatoPork_N.png"
    p_orm = TEX_DIR / "T_Dish_TomatoPork_ORM.png"
    p_h = TEX_DIR / "T_Dish_TomatoPork_HMask.png"
    p_npy = TEX_DIR / "tomato_pork_height_cm.npy"

    # Apply physical linear-light FPSGAME Color & Contrast calibration (rich braised tomato-pork jus + savory caramelized meat!)
    bc, tp_stats = calibrate_fpsgame_pbr_albedo(bc, luma_scale=0.66, lin_sat=0.92, v_cap=0.82, v_floor=0.055)

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_bc)
    Image.fromarray(_norm_vec_to_u8(n_final), mode="RGB").save(p_n)
    orm = np.stack([ao, rough, np.zeros_like(ao)], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_orm)
    hmask = np.stack([h_norm, wet_mask, w_pork], axis=-1)
    Image.fromarray(np.clip(hmask * 255.0, 0, 255).astype(np.uint8), mode="RGB").resize((1024, 1024), Image.BICUBIC).save(p_h)
    np.save(p_npy, H_total.astype(np.float32))
    print(f"HM_TOMATO_PORK_V4_CAL_OK: H=[{h_min:.2f}..{h_max:.2f}] cm, pork={float(w_pork.mean())*100:.1f}%, tom={float(w_tom.mean())*100:.1f}%, stats={tp_stats}")
    return {"bc": p_bc, "n": p_n, "orm": p_orm, "hmask": p_h, "npy": p_npy}


# ---------------------------------------------------------------------------
# 2C. Upgrade Shared Wok-Piece Textures (Frothy Egg Curds + Pulpy Stewed Tomato!)
# ---------------------------------------------------------------------------
def upgrade_wok_piece_textures():
    bc_p, n_p, orm_p = egg_art.generate_egg_and_dish_atlas()
    S, Q = 2048, 1024
    bc = np.asarray(Image.open(bc_p), dtype=np.float32) / 255.0
    orm = np.asarray(Image.open(orm_p), dtype=np.float32) / 255.0
    n_img = np.asarray(Image.open(n_p), dtype=np.float32) / 255.0

    f_mac = _ridged_fbm(Q, Q, 5, 12, seed=4101)
    f_fin = _ridged_fbm(Q, Q, 4, 42, seed=4102)
    f_por = base_art._fbm(Q, Q, 3, 136, seed=4103)
    n1 = base_art._fbm(Q, Q, 5, 16, seed=4104)

    peak = np.clip((f_mac * 0.65 + f_fin * 0.35 - 0.44) * 2.7, 0.0, 1.0)
    sear = np.clip((f_fin - 0.68) * 3.8, 0.0, 1.0) * (1.0 - peak * 0.85) * 0.50
    soak = np.clip((0.36 - f_mac) * 2.8, 0.0, 1.0) * 0.48
    pores = (f_por < 0.30).astype(np.float32)

    mid_c = np.stack([0.99 + 0.01 * n1, 0.74 + 0.08 * f_mac, 0.11 + 0.05 * f_mac], axis=-1)
    pk_c = np.stack([np.full_like(n1, 1.00), 0.92 + 0.03 * n1, 0.44 + 0.12 * n1], axis=-1)
    sr_c = np.array([0.85, 0.43, 0.06], dtype=np.float32)
    sk_c = np.array([0.94, 0.35, 0.045], dtype=np.float32)

    curd = mid_c * (1.0 - peak[..., None]) + pk_c * peak[..., None]
    curd = curd * (1.0 - sear[..., None]) + sr_c * sear[..., None]
    curd = curd * (1.0 - soak[..., None]) + sk_c * soak[..., None]
    curd_cal, egg_st = calibrate_fpsgame_pbr_albedo(curd, luma_scale=0.72, lin_sat=0.90, v_cap=0.84, v_floor=0.06)
    bc[Q:S, 0:Q] = np.clip(curd_cal, 0.0, 1.0)

    ao_bl = np.clip(0.74 + 0.26 * f_mac - 0.10 * pores, 0.56, 1.0)
    rg_bl = np.clip((0.20 + 0.20 * peak + 0.07 * pores) * (1.0 - soak * 0.35) + 0.13 * (soak * 0.35), 0.12, 0.48)
    orm[Q:S, 0:Q, 0] = ao_bl
    orm[Q:S, 0:Q, 1] = rg_bl

    h_bl = np.clip(0.45 + 0.36 * (f_mac - 0.5) + 0.24 * (f_fin - 0.5) - 0.18 * pores, 0.0, 1.0)
    n_bl = base_art._height_to_dx_normal(h_bl, strength=5.4).astype(np.float32) / 255.0
    n_img[Q:S, 0:Q] = n_bl

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(bc_p)
    Image.fromarray(np.clip(n_img * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(n_p)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(orm_p)

    # Also regenerate & calibrate T_Cook_FoodDish_BC (TL pork, TR tomato, BR sauce & scallions) in physical linear light!
    f_bc_p, f_n_p, f_orm_p = base_art.generate_food_dish_atlas()
    f_bc = np.asarray(Image.open(f_bc_p), dtype=np.float32) / 255.0
    f_orm = np.asarray(Image.open(f_orm_p), dtype=np.float32) / 255.0
    f_bc[0:Q, 0:Q], pk_st = calibrate_fpsgame_pbr_albedo(f_bc[0:Q, 0:Q], luma_scale=0.76, lin_sat=0.90, v_cap=0.78)
    f_bc[0:Q, Q:S], tm_st = calibrate_fpsgame_pbr_albedo(f_bc[0:Q, Q:S], luma_scale=0.64, lin_sat=0.92, v_cap=0.76)
    f_bc[Q:S, Q:S], sc_st = calibrate_fpsgame_pbr_albedo(f_bc[Q:S, Q:S], luma_scale=0.74, lin_sat=0.88, v_cap=0.68)
    # Soften overly glossy raw tomato wax highlight on TR roughness channel (0.16..0.28)
    f_orm[0:Q, Q:S, 1] = np.clip(f_orm[0:Q, Q:S, 1] + 0.08, 0.16, 0.55)
    Image.fromarray(np.clip(f_bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(f_bc_p)
    Image.fromarray(np.clip(f_orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(f_orm_p)
    print(f"UPGRADED_WOK_PIECES_CAL_OK: egg={egg_st}, pork={pk_st}, tom={tm_st}, scal={sc_st}")


# ---------------------------------------------------------------------------
# 3. Blender 5.1 Displaced Heightmap Dish Builder + Flat-Lying Delicate Scallion Slivers
# ---------------------------------------------------------------------------
def _sample_height_bilinear(H: np.ndarray, x_cm: float, y_cm: float) -> float:
    S = H.shape[0]
    u = (x_cm / (2.0 * BASIN_R_CM)) + 0.5
    v = 0.5 - (y_cm / (2.0 * BASIN_R_CM))
    fx = max(0.0, min(S - 1.001, u * (S - 1)))
    fy = max(0.0, min(S - 1.001, v * (S - 1)))
    x0, y0 = int(fx), int(fy)
    tx, ty = fx - x0, fy - y0
    v00 = float(H[y0, x0])
    v10 = float(H[y0, x0 + 1])
    v01 = float(H[y0 + 1, x0])
    v11 = float(H[y0 + 1, x0 + 1])
    return (v00 * (1 - tx) + v10 * tx) * (1 - ty) + (v01 * (1 - tx) + v11 * tx) * ty


def build_deep_soup_plate(lod: int) -> base_art.HighCraftMesh:
    hc = base_art.HighCraftMesh("SM_Dish_SoupPlate")
    segs = (48, 28, 16)[lod]
    prof = [
        (0.0, 7.6), (0.38, 8.1), (0.95, 10.2), (1.85, 12.15), (2.75, 13.45), (3.15, 13.75),
    ]
    hc.add_hollow_vessel(0.0, 0.0, 0.0, prof, wall=0.58, segs=segs, mat="CookFood",
                         uv_rect=base_art.UV_PLATE, rib_amp=0.04 if lod == 0 else 0.0,
                         rib_freq=10.0, radial_uv=True)
    return hc


def add_displaced_food_relief(hc: base_art.HighCraftMesh, H: np.ndarray, mat: str, lod: int):
    mi = hc._mat_idx(mat)
    n_rings = (52, 28, 14)[lod]
    n_segs = (104, 56, 28)[lod]

    z_c = _sample_height_bilinear(H, 0.0, 0.0)
    vc = hc.bm.verts.new(base_art.ue_to_bl(0.0, 0.0, z_c))
    rings = []
    for ir in range(1, n_rings + 1):
        tf = ir / n_rings
        rr = BASIN_R_CM * (0.94 * (tf ** 0.94) + 0.06 * tf)
        tuck = 0.0 if ir < n_rings else -0.35
        ring = []
        for s in range(n_segs):
            a = math.tau * s / n_segs
            px = math.cos(a) * rr
            py = math.sin(a) * rr
            pz = _sample_height_bilinear(H, px, py) + tuck
            u = 0.5 + px / (2.0 * BASIN_R_CM)
            v = 0.5 + py / (2.0 * BASIN_R_CM)
            vtx = hc.bm.verts.new(base_art.ue_to_bl(px, py, pz))
            ring.append((vtx, u, v))
        rings.append(ring)

    r0 = rings[0]
    for s in range(n_segs):
        sn = (s + 1) % n_segs
        try:
            f = hc.bm.faces.new((vc, r0[sn][0], r0[s][0]))
            f.smooth = True
            f.material_index = mi
            for lp, uv in zip(f.loops, [(0.5, 0.5), (r0[sn][1], r0[sn][2]), (r0[s][1], r0[s][2])]):
                lp[hc.uv_layer].uv = uv
        except ValueError:
            pass

    for ir in range(len(rings) - 1):
        rA, rB = rings[ir], rings[ir + 1]
        for s in range(n_segs):
            sn = (s + 1) % n_segs
            try:
                f = hc.bm.faces.new((rA[s][0], rA[sn][0], rB[sn][0], rB[s][0]))
                f.smooth = True
                f.material_index = mi
                for lp, uv in zip(f.loops, [
                    (rA[s][1], rA[s][2]), (rA[sn][1], rA[sn][2]),
                    (rB[sn][1], rB[sn][2]), (rB[s][1], rB[s][2]),
                ]):
                    lp[hc.uv_layer].uv = uv
            except ValueError:
                pass

    vbot = hc.bm.verts.new(base_art.ue_to_bl(0.0, 0.0, 0.95))
    rend = rings[-1]
    for s in range(n_segs):
        sn = (s + 1) % n_segs
        try:
            f = hc.bm.faces.new((vbot, rend[s][0], rend[sn][0]))
            f.smooth = False
            f.material_index = mi
            for lp in f.loops:
                lp[hc.uv_layer].uv = (0.5, 0.5)
        except ValueError:
            pass


def add_delicate_crown_scallions(hc: base_art.HighCraftMesh, H: np.ndarray, lod: int, seed: int = 55):
    """14 delicate FLAT-LYING thin curved chopped spring-green scallion slivers perched organically on the central crown!
    (Matches the real sliced green onions in the user's photo — ZERO upright beads or green discs!)"""
    n_bits = (15, 8, 0)[lod]
    if n_bits == 0:
        return
    rng = random.Random(seed)
    mi = hc._mat_idx("CookFood")
    u0, v0, u1, v1 = base_art.UV_SCALLION

    for i in range(n_bits):
        # Natural casual pinch clustered right across the upper-center peak (r in 0.2..3.6 cm)
        ang = i * 2.39996 + rng.uniform(-0.4, 0.4)
        rad = 0.25 + 3.25 * (rng.random() ** 0.78)
        sx = math.cos(ang) * rad - 0.10
        sy = math.sin(ang) * rad + 0.65
        sz = _sample_height_bilinear(H, sx, sy) + 0.05

        hx = (_sample_height_bilinear(H, sx + 0.35, sy) - _sample_height_bilinear(H, sx - 0.35, sy)) / 0.70
        hy = (_sample_height_bilinear(H, sx, sy + 0.35) - _sample_height_bilinear(H, sx, sy - 0.35)) / 0.70
        tilt_x = math.atan(hy) * 0.85 + math.radians(rng.uniform(-10, 10))
        tilt_y = -math.atan(hx) * 0.85 + math.radians(rng.uniform(-10, 10))
        yaw = rng.uniform(0.0, math.tau)
        pose = Matrix.Translation(Vector((sx, sy, sz))) @ Euler((tilt_x, tilt_y, yaw)).to_matrix().to_4x4()

        # Thin curved leaf-slice sliver (bright spring-green chopped scallion perched crisply on the crown!)
        sl_len = rng.uniform(0.80, 1.42)
        sl_wid = rng.uniform(0.40, 0.66)
        sl_thk = 0.11
        hc.add_curled_pork_slice(
            Vector((sx, sy, sz + 0.12)),
            (math.degrees(tilt_x), math.degrees(tilt_y), math.degrees(yaw)),
            length=sl_len, width=sl_wid, thick=sl_thk, curl=0.16,
            mat="CookFood", uv_rect=(u0, v0, u1, v1), seed=seed + i * 7,
            u_segs=4, v_segs=2,
        )


def build_heightmap_tomato_scrambled_eggs(lod: int, H: np.ndarray) -> base_art.HighCraftMesh:
    hc = build_deep_soup_plate(lod)
    hc.name = "SM_Dish_TomatoScrambledEggs"
    add_displaced_food_relief(hc, H, mat="DishTomatoEggs", lod=lod)
    add_delicate_crown_scallions(hc, H, lod=lod, seed=801)
    return hc


def build_heightmap_tomato_stir_fry_pork(lod: int, H: np.ndarray) -> base_art.HighCraftMesh:
    hc = build_deep_soup_plate(lod)
    hc.name = "SM_Dish_TomatoStirFryPork"
    add_displaced_food_relief(hc, H, mat="DishTomatoPork", lod=lod)
    add_delicate_crown_scallions(hc, H, lod=lod, seed=902)
    return hc


# ---------------------------------------------------------------------------
# 4. Upgraded Organic Wok-Tossing Pieces (Craggy Foamy Egg + Soft Juicy Stewed Tomato!)
# ---------------------------------------------------------------------------
def build_upgraded_wok_egg_piece(lod: int) -> base_art.HighCraftMesh:
    hc = base_art.HighCraftMesh("SM_CookingPiece_Egg")
    mi = hc._mat_idx("CookEgg")
    u0, v0, u1, v1 = egg_art.UV_EGG_CURD
    subdiv = (3, 2, 1)[lod]

    ret = bmesh.ops.create_icosphere(hc.bm, subdivisions=subdiv, radius=1.0)
    verts = ret["verts"]
    faces = set()
    length, width, height = 5.1, 3.8, 2.45
    for v in verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        ang = math.atan2(y, x)
        # Pronounced ruffled cauliflower-curd omelette lobes!
        lobe = (1.0
                + 0.24 * math.sin(ang * 3.0 + 0.7)
                + 0.16 * math.cos(ang * 5.0 - 1.1)
                + 0.10 * math.sin(ang * 7.0 + 2.3))
        crinkle = 0.22 * abs(math.sin(x * 4.8 + y * 3.6 + 0.5)) + 0.15 * abs(math.cos(y * 5.8 - z * 4.2))
        fold = 0.20 * (x * x - 0.35 * y * y)
        px = x * (length * 0.50) * lobe * (0.90 + 0.18 * crinkle)
        py = y * (width * 0.50) * lobe * (0.90 + 0.18 * crinkle)
        pz = ((z * (0.76 if z < 0 else 1.20)) * (height * 0.50) * (0.82 + 0.34 * crinkle)) + fold * 0.65 + 1.20
        v.co = base_art.ue_to_bl(px, py, pz)
        for f in v.link_faces:
            faces.add(f)

    bmesh.ops.reverse_faces(hc.bm, faces=list(faces))
    for f in faces:
        f.smooth = True
        f.material_index = mi
        for lp in f.loops:
            p = lp.vert.co
            tu = max(0.05, min(0.95, 0.5 + (p.x * 100.0 / length) * 0.80))
            tv = max(0.05, min(0.95, 0.5 + (-p.y * 100.0 / width) * 0.80))
            lp[hc.uv_layer].uv = (u0 + (u1 - u0) * tu, v0 + (v1 - v0) * tv)
    return hc


def build_upgraded_wok_tomato_piece(lod: int) -> base_art.HighCraftMesh:
    """Softened, juicy, pulpy stewed tomato chunk (organic blanched flesh + subtle seeds, zero wax sheen!)."""
    hc = base_art.HighCraftMesh("SM_CookingPiece_Tomato")
    mi = hc._mat_idx("CookFood")
    su0, sv0, su1, sv1 = base_art.UV_TOM_SKIN
    fu0, fv0, fu1, fv1 = base_art.UV_TOM_FLESH
    subdiv = (3, 2, 1)[lod]

    ret = bmesh.ops.create_icosphere(hc.bm, subdivisions=subdiv, radius=1.0)
    verts = ret["verts"]
    faces = set()
    length, width, height = 4.4, 3.2, 2.25
    for v in verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        ang = math.atan2(y, x)
        wob = 1.0 + 0.15 * math.sin(ang * 3.0 + 1.4) + 0.10 * math.cos(x * 4.5 + z * 3.8)
        y_shaped = y * (0.72 if y > 0.0 else 1.10)
        pulp_bump = 0.14 * math.sin(x * 5.6 + y * 4.8) * math.cos(z * 5.2)
        px = x * (length * 0.50) * wob
        py = y_shaped * (width * 0.50) * wob
        pz = (z * (height * 0.50) * wob) + 0.22 * (x * x - 0.45) + pulp_bump + 1.15
        v.co = base_art.ue_to_bl(px, py, pz)
        for f in v.link_faces:
            faces.add(f)

    bmesh.ops.reverse_faces(hc.bm, faces=list(faces))
    for f in faces:
        f.smooth = True
        f.material_index = mi
        # Use juicy seeded stewed tomato flesh across top/cut faces, curved skin strictly on underside/back
        fc = f.calc_center_median()
        use_skin = (-fc.y * 100.0 < -0.85)
        u0, v0, u1, v1 = (su0, sv0, su1, sv1) if use_skin else (fu0, fv0, fu1, fv1)
        for lp in f.loops:
            p = lp.vert.co
            tu = max(0.06, min(0.94, 0.5 + (p.x * 100.0 / length) * 0.78))
            tv = max(0.06, min(0.94, 0.5 + (-p.y * 100.0 / width) * 0.78))
            lp[hc.uv_layer].uv = (u0 + (u1 - u0) * tu, v0 + (v1 - v0) * tv)
    return hc


# ---------------------------------------------------------------------------
# 5. Cycles ClearCoat Culinary Studio Materials (Calibrated Sparkling Glaze, ZERO Mirror Sheet!)
# ---------------------------------------------------------------------------
def build_cycles_culinary_materials(te_maps, tp_maps) -> dict[str, bpy.types.Material]:
    food_tex = (
        base_art.TEX_DIR / "T_Cook_FoodDish_BC.png",
        base_art.TEX_DIR / "T_Cook_FoodDish_N.png",
        base_art.TEX_DIR / "T_Cook_FoodDish_ORM.png",
    )
    egg_tex = (
        base_art.TEX_DIR / "T_Cook_EggAndDish_BC.png",
        base_art.TEX_DIR / "T_Cook_EggAndDish_N.png",
        base_art.TEX_DIR / "T_Cook_EggAndDish_ORM.png",
    )
    mats = egg_art.build_cycles_egg_and_food_materials(egg_tex, food_tex)

    def make_relief_dish_mat(name: str, maps: dict[str, Path]):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])

        im_bc = bpy.data.images.load(str(maps["bc"]), check_existing=True)
        im_n = bpy.data.images.load(str(maps["n"]), check_existing=True); im_n.colorspace_settings.name = "Non-Color"
        im_orm = bpy.data.images.load(str(maps["orm"]), check_existing=True); im_orm.colorspace_settings.name = "Non-Color"
        im_hm = bpy.data.images.load(str(maps["hmask"]), check_existing=True); im_hm.colorspace_settings.name = "Non-Color"

        t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = im_bc
        t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = im_n
        t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = im_orm
        t_hm = nt.nodes.new("ShaderNodeTexImage"); t_hm.image = im_hm

        sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep_orm.inputs["Color"])
        sep_hm = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_hm.outputs["Color"], sep_hm.inputs["Color"])

        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.72
        nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
        nt.links.new(sep_orm.outputs["Red"], mix_ao.inputs["B"])
        nt.links.new(mix_ao.outputs["Result"], bs.inputs["Base Color"])

        nt.links.new(sep_orm.outputs["Green"], bs.inputs["Roughness"])

        # Calibrated Sparkling Tomato-Oil ClearCoat per Docs/Art/prop-color-contrast-standard.md §4
        if "Coat Weight" in bs.inputs:
            nt.links.new(sep_hm.outputs["Green"], bs.inputs["Coat Weight"])
            bs.inputs["Coat Roughness"].default_value = 0.15
            bs.inputs["Coat IOR"].default_value = 1.45
        if "Subsurface Weight" in bs.inputs:
            bs.inputs["Subsurface Weight"].default_value = 0.12
            if "Subsurface Scale" in bs.inputs:
                bs.inputs["Subsurface Scale"].default_value = 0.006

        sep_n = nt.nodes.new("ShaderNodeSeparateColor")
        inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
        cmb_n = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
        nt.links.new(sep_n.outputs["Red"], cmb_n.inputs["Red"])
        nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
        nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
        nt.links.new(sep_n.outputs["Blue"], cmb_n.inputs["Blue"])
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.25
        nt.links.new(cmb_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bs.inputs["Normal"])
        mats[name] = m

    make_relief_dish_mat("DishTomatoEggs", te_maps)
    make_relief_dish_mat("DishTomatoPork", tp_maps)
    return mats


# ---------------------------------------------------------------------------
# 6. Side-by-Side Reference QA Contact Sheet Composer
# ---------------------------------------------------------------------------
def compose_qa_sheet():
    ref_photo = Path(r"C:/Users/allan/.gemini/antigravity/brain/89ac3031-d18c-4a0e-943c-e7dc607d2ff4/.user_uploaded/media_1796740414756_3c03c4a8.jpg")
    panels = [
        (ref_photo,                                         "用户参考实拍 · 西红柿炒鸡蛋"),
        (ICON_GAME_DIR / "dish_tomato_scrambled_eggs.png",  "写实校色版 · 西红柿炒鸡蛋 (3/4)"),
        (QA_TMP / "hm_eggs_top.png",                        "写实校色版 · 西红柿炒鸡蛋 (俯视)"),
        (ICON_GAME_DIR / "dish_tomato_stir_fry_pork.png",   "写实校色版 · 西红柿小炒肉 (3/4)"),
        (QA_TMP / "hm_pork_top.png",                        "写实校色版 · 西红柿小炒肉 (俯视)"),
        (QA_TMP / "hm_wok_pieces.png",                      "写实校色 · 锅内颠勺蛋块 & 炖软番茄"),
    ]
    cols, rows = 3, 2
    cell = 400
    bar = 42
    pad = 16
    W = cols * cell + (cols + 1) * pad
    H = rows * (cell + bar) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (20, 22, 27))
    draw = ImageDraw.Draw(sheet)
    f_lbl = base_art._load_cjk_font(19)

    p_egg = QA_TMP / "wok_egg_new.png"
    p_tom = QA_TMP / "wok_tom_new.png"
    if p_egg.exists() and p_tom.exists():
        comb = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        ie = Image.open(p_egg).convert("RGBA").resize((248, 248), Image.LANCZOS)
        it = Image.open(p_tom).convert("RGBA").resize((248, 248), Image.LANCZOS)
        comb.paste(ie, (8, 132), ie)
        comb.paste(it, (256, 132), it)
        comb.save(QA_TMP / "hm_wok_pieces.png")

    for idx, (img_path, title) in enumerate(panels):
        c = idx % cols
        r = idx // cols
        x = pad + c * (cell + pad)
        y = pad + r * (cell + bar + pad)
        draw.rectangle([x, y, x + cell, y + cell + bar], fill=(32, 35, 42), outline=(124, 112, 92), width=2)
        if img_path.exists():
            im = Image.open(img_path).convert("RGBA")
            if im.width != im.height:
                mn = min(im.width, im.height)
                l = (im.width - mn) // 2
                t = (im.height - mn) // 2
                im = im.crop((l, t, l + mn, t + mn))
            im = im.resize((cell - 16, cell - 16), Image.LANCZOS)
            sheet.paste(im, (x + 8, y + 8), im)
        bb = draw.textbbox((0, 0), title, font=f_lbl)
        draw.text((x + (cell - (bb[2] - bb[0])) // 2, y + cell + 9), title, font=f_lbl, fill=(232, 212, 160))

    sheet_out = REVIEW_DIR / "HeightmapDishes_QA.png"
    sheet.save(sheet_out)
    print("HEIGHTMAP_DISHES_V2_QA_DONE:", sheet_out)


def main():
    if IS_TEX_ONLY:
        print("=== Generating V2 2K Heightmap-Driven Culinary Relief PBR Atlases ===")
        generate_tomato_scrambled_eggs_heightmap()
        generate_tomato_stir_fry_pork_heightmap()
        upgrade_wok_piece_textures()
        return
    if IS_SHEET_ONLY:
        compose_qa_sheet()
        return

    te_maps = {
        "bc": TEX_DIR / "T_Dish_TomatoEggs_BC.png",
        "n": TEX_DIR / "T_Dish_TomatoEggs_N.png",
        "orm": TEX_DIR / "T_Dish_TomatoEggs_ORM.png",
        "hmask": TEX_DIR / "T_Dish_TomatoEggs_HMask.png",
        "npy": TEX_DIR / "tomato_eggs_height_cm.npy",
    }
    tp_maps = {
        "bc": TEX_DIR / "T_Dish_TomatoPork_BC.png",
        "n": TEX_DIR / "T_Dish_TomatoPork_N.png",
        "orm": TEX_DIR / "T_Dish_TomatoPork_ORM.png",
        "hmask": TEX_DIR / "T_Dish_TomatoPork_HMask.png",
        "npy": TEX_DIR / "tomato_pork_height_cm.npy",
    }
    H_eggs = np.load(te_maps["npy"])
    H_pork = np.load(tp_maps["npy"])

    SPECS = [
        (
            "SM_Dish_TomatoScrambledEggs",
            lambda lod: build_heightmap_tomato_scrambled_eggs(lod, H_eggs),
            "dish_tomato_scrambled_eggs.png",
            (46.0, 10.0, 2.26),
            [(QA_TMP / "hm_eggs_top.png", 78.0, 6.0, 2.08)],
        ),
        (
            "SM_Dish_TomatoStirFryPork",
            lambda lod: build_heightmap_tomato_stir_fry_pork(lod, H_pork),
            "dish_tomato_stir_fry_pork.png",
            (46.0, 10.0, 2.26),
            [(QA_TMP / "hm_pork_top.png", 78.0, 6.0, 2.08)],
        ),
        (
            "SM_CookingPiece_Egg",
            build_upgraded_wok_egg_piece,
            None,
            None,
            [(QA_TMP / "wok_egg_new.png", 34.0, 22.0, 2.45)],
        ),
        (
            "SM_CookingPiece_Tomato",
            build_upgraded_wok_tomato_piece,
            None,
            None,
            [(QA_TMP / "wok_tom_new.png", 34.0, 22.0, 2.45)],
        ),
    ]

    manifest_out = EXPORT_DIR / "heightmap_dishes_manifest.json"
    manifest = {
        "dish_textures": {
            "TomatoEggs": {k: str(v) for k, v in te_maps.items() if k != "npy"},
            "TomatoPork": {k: str(v) for k, v in tp_maps.items() if k != "npy"},
        },
        "assets": {},
    }

    for mesh_name, builder, icon_name, cam_cfg, extra_qa in SPECS:
        lods = []
        slots = []
        size_cm = [0.0, 0.0, 0.0]
        colliders = []
        for lod in (0, 1, 2):
            base_art.clear_scene()
            mats = build_cycles_culinary_materials(te_maps, tp_maps)
            hc = builder(lod)
            obj = hc.finish(mats, seat_z0=True)
            t_cnt = sum(len(p.vertices) - 2 for p in obj.data.polygons)
            fbx_out = EXPORT_DIR / f"{mesh_name}_LOD{lod}.fbx"
            base_art.export_fbx(obj, fbx_out)
            lods.append({"file": str(fbx_out), "tris": t_cnt})

            if lod == 0:
                slots = list(hc.mat_slots)
                xs = [v.co.x * 100.0 for v in obj.data.vertices]
                ys = [-v.co.y * 100.0 for v in obj.data.vertices]
                zs = [v.co.z * 100.0 for v in obj.data.vertices]
                min_x, max_x = min(xs), max(xs)
                min_y, max_y = min(ys), max(ys)
                min_z, max_z = min(zs), max(zs)
                size_cm = [round(max_x - min_x, 2), round(max_y - min_y, 2), round(max_z - min_z, 2)]
                colliders = [{
                    "center": [round((min_x + max_x) * 0.5, 2), round((min_y + max_y) * 0.5, 2), round((min_z + max_z) * 0.5, 2)],
                    "size": size_cm,
                    "yaw": 0.0,
                }]
                if icon_name and cam_cfg and ("--legacy-icons" in sys.argv):
                    # Authoritative 640x320 unified top-down 2x1 dish icons are rendered by render_dish_icons_2x1_topdown.py
                    out_ic = ICON_SRC_DIR / icon_name
                    egg_art.render_studio_icon_close(obj, out_ic, *cam_cfg)
                    shutil.copy2(out_ic, ICON_GAME_DIR / icon_name)
                    print(f"HM_V2_ICON_RENDERED: {icon_name} ({size_cm} cm, {t_cnt} tris)")
                for qa_path, qa_el, qa_az, qa_dist in extra_qa:
                    egg_art.render_studio_icon_close(obj, qa_path, qa_el, qa_az, qa_dist)
                    print(f"HM_V2_QA_RENDERED: {qa_path.name}")

        manifest["assets"][mesh_name] = {
            "lods": lods,
            "size_cm": size_cm,
            "slots": slots,
            "colliders": colliders,
        }
        print(f"EXPORTED_HM_V2_ASSET: {mesh_name} tris={[l['tris'] for l in lods]} size={size_cm} slots={slots}")

    manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("HEIGHTMAP_DISHES_V2_BLENDER_DONE:", manifest_out)


if __name__ == "__main__":
    main()
