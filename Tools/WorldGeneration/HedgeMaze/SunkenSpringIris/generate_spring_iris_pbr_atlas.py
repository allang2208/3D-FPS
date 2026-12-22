"""2048x2048 Photorealistic Botanical PBR Texture Atlas Generator for 「圣泉白鸢尾 (sunken_spring_iris)」.

Generates 3 pixel-aligned 2K PBR maps (100% lighting-free albedo + OpenGL +Y tangent Normal + ORS):
  - T_HM_SpringIris_BC.png   (sRGB BaseColor)
  - T_HM_SpringIris_N.png    (Linear OpenGL Tangent Normal; UE5 imports with flip_green_channel=True)
  - T_HM_SpringIris_ORS.png  (Linear Masks: R=AmbientOcclusion, G=Roughness, B=SubsurfaceTranslucency)

Atlas 2x2 Quadrant Layout (standard Blender UV0 space: u=0..1 left->right, v=0..1 bottom->top):
  - Q0 (Top-Left,    u=[0.00..0.50], v=[0.50..1.00]): Outer Fall Petal (alba-ivory blade + golden nectar signal + radiating amber-sepia veins + arcuate translucent venation)
  - Q1 (Top-Right,   u=[0.50..1.00], v=[0.50..1.00]): Inner Standard Petal / Style Arm / Furled Bud (glacial pearl-white + pale spring-aqua throat + delicate parallel-arcuate veins)
  - Q2 (Bottom-Left, u=[0.00..0.50], v=[0.00..0.50]):
       * Left half  (u=[0.00..0.25]): Plush Fuzzy Golden-Amber Beard Crest (dense saffron-gold filament strands)
       * Right half (u=[0.25..0.50]): Translucent Papery Spathe Bract (fresh sage base -> dry veined parchment-tan tip)
  - Q3 (Bottom-Right,u=[0.50..1.00], v=[0.00..0.50]): Aquatic Sword Leaves & Cylindrical Stem (wet mineral-stained waterline base -> glaucous blue-sage fibrous keeled blade -> slightly aged tip)

Output directory:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/SunkenSpringIris/Textures/
"""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
import cv2
from PIL import Image

OUT_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/SunkenSpringIris/Textures")
REV_DIR = Path(r"F:/FPSGAMEData/ArtReviews/HedgeMaze/20261221-SunkenSpringIris")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

TILE = 1024  # Each quadrant is 1024x1024 -> full atlas 2048x2048


# ---------------------------------------------------------------------------
# Fast Vectorized Botanical Noise & Field Primitives
# ---------------------------------------------------------------------------

def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(e1 - e0, 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise_2d(h: int, w: int, grid_y: int, grid_x: int, seed: int, periodic_x: bool = False) -> np.ndarray:
    """Smooth bicubic-interpolated value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    base = rng.random((grid_y, grid_x), dtype=np.float32)
    if periodic_x:
        # Pad seamlessly along X so stems wrap without any vertical seam!
        pad_x = max(2, grid_x // 4)
        padded = np.concatenate([base[:, -pad_x:], base, base[:, :pad_x]], axis=1)
        scale_w = int(round(w * (grid_x + 2 * pad_x) / grid_x))
        up = cv2.resize(padded, (scale_w, h), interpolation=cv2.INTER_CUBIC)
        crop_x = int(round(w * pad_x / grid_x))
        out = up[:, crop_x:crop_x + w]
        if out.shape[1] != w:
            out = cv2.resize(out, (w, h), interpolation=cv2.INTER_LINEAR)
    else:
        out = cv2.resize(base, (w, h), interpolation=cv2.INTER_CUBIC)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def fbm_2d(h: int, w: int, octaves: list[tuple[int, int, float]], seed: int, periodic_x: bool = False) -> np.ndarray:
    acc = np.zeros((h, w), dtype=np.float32)
    wsum = 0.0
    for idx, (gy, gx, amp) in enumerate(octaves):
        acc += amp * value_noise_2d(h, w, gy, gx, seed + idx * 97, periodic_x=periodic_x)
        wsum += amp
    return acc / max(wsum, 1e-6)


def height_to_normal_opengl(height: np.ndarray, strength: float = 1.0) -> np.ndarray:
    """Convert scalar height [0..1] to OpenGL tangent-space RGB normal map [0..255].
    Image row 0 is top (v=1), row H-1 is bottom (v=0).
    In OpenGL UV space (+U right, +V up):
      dH/dU = +dx,  dH/dV = -dy (since image y increases downward!)
    Tangent normal = normalize(-dH/dU * s, -dH/dV * s, 1) = normalize(-dx * s, +dy * s, 1).
    """
    h32 = height.astype(np.float32)
    dx = cv2.Sobel(h32, cv2.CV_32F, 1, 0, ksize=3) * 0.25
    dy = cv2.Sobel(h32, cv2.CV_32F, 0, 1, ksize=3) * 0.25
    nx = -dx * strength
    ny = dy * strength
    nz = np.ones_like(nx, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len
    rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(rgb, 0.0, 1.0)


def petal_arcuate_veins(u: np.ndarray, v: np.ndarray, seed: int,
                        n_primary: int = 24, n_secondary: int = 58,
                        arch_strength: float = 0.58) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute realistic iris parallel-arcuate branching petal venation!
    Returns:
      primary_vein  [0..1]: raised major veins curving smoothly from midrib toward margins
      fine_vein     [0..1]: delicate secondary anastomosing veins & longitudinal tissue striae
      midrib_ridge  [0..1]: tapered central structural midrib
    """
    H, W = u.shape
    du = u - 0.5  # [-0.5 .. +0.5]
    ad = np.abs(du)

    # Subtle taut botanical warp (real iris veins curve gracefully, NEVER squiggly!)
    warp_u = (fbm_2d(H, W, [(4, 4, 1.0), (10, 10, 0.35)], seed) - 0.5) * 0.009
    warp_v = (fbm_2d(H, W, [(5, 4, 1.0), (12, 10, 0.30)], seed + 11) - 0.5) * 0.008
    du_w = du + warp_u
    ad_w = np.abs(du_w)
    v_w = np.clip(v + warp_v, 0.0, 1.0)

    # Graceful palmate-arcuate Iris petal venation:
    # Veins emerge parallel from the narrow claw (v=0) and flare cleanly outward in smooth botanical curves!
    fan_spread = 0.28 + 0.72 * np.power(np.clip(v_w, 0.0, 1.0), 0.62)
    curve_coord = du_w / np.maximum(fan_spread, 0.20) - np.sign(du_w) * arch_strength * 0.09 * (ad_w ** 1.25) * (1.0 - 0.40 * v_w)

    # Primary slender arcuate veins (crisp fine capillaries, tapering smoothly toward margin)
    ph1 = curve_coord * n_primary * math.pi
    v1 = np.power(np.maximum(0.0, np.cos(ph1)), 22.0)
    tip_fade = 1.0 - 0.62 * smoothstep(0.68, 1.0, v)
    v1 *= tip_fade

    # Secondary bifurcating finer parallel veins (emerge gracefully above v=0.25)
    ph2 = (curve_coord * n_secondary + 0.5) * math.pi
    v2 = np.power(np.maximum(0.0, np.cos(ph2)), 18.0) * 0.55 * smoothstep(0.15, 0.55, v)

    # Ultra-delicate oblique cross-veinlets (visible mainly in backlit SSS & macro specular)
    cross_ph = (v_w * 54.0 + ad_w * 22.0 + warp_v * 20.0) * math.pi
    cross_v = np.power(np.maximum(0.0, np.cos(cross_ph)), 26.0) * 0.22 * smoothstep(0.20, 0.55, v)
    fine_vein = np.clip(v2 + cross_v, 0.0, 1.0)

    # Smooth broad tapered central midrib (strong at claw, vanishes seamlessly into blade)
    mid_w = 0.036 * (1.0 - 0.75 * v) + 0.008
    midrib = np.exp(-0.5 * ((du + warp_u * 0.35) / mid_w) ** 2) * (1.0 - 0.80 * smoothstep(0.45, 0.92, v))

    return v1.astype(np.float32), fine_vein.astype(np.float32), midrib.astype(np.float32)


def make_grid(h: int, w: int) -> tuple[np.ndarray, np.ndarray]:
    """Return (u, v) in [0..1] where u goes left->right and v goes bottom->top (Blender UV convention)."""
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :].repeat(h, axis=0)
    v = np.linspace(1.0, 0.0, h, dtype=np.float32)[:, None].repeat(w, axis=1)
    return u, v


# ---------------------------------------------------------------------------
# Quadrant Q0: Outer Fall Petal (Alabaster-Ivory + Saffron-Gold Nectar Signal + Reticulated Throat Veins)
# ---------------------------------------------------------------------------

def synth_q0_outer_fall(size: int = TILE) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    u, v = make_grid(size, size)
    du = u - 0.5
    ad = np.abs(du)

    v1, v2, midrib = petal_arcuate_veins(u, v, seed=101, n_primary=26, n_secondary=64, arch_strength=0.62)

    # Organic epidermal tissue micro-variation & satin velvet cell sparkle
    mottle = fbm_2d(size, size, [(6, 6, 1.0), (16, 16, 0.55), (40, 40, 0.28)], seed=121)
    cells = fbm_2d(size, size, [(128, 128, 0.65), (256, 256, 1.0), (512, 512, 0.65)], seed=131)
    # Ruffled margin longitudinal micro-pleats near outer edge (v > 0.35, ad > 0.22)
    margin_mask = smoothstep(0.20, 0.48, ad) * smoothstep(0.28, 0.72, v)
    pleats = 0.5 + 0.5 * np.sin((v * 26.0 + ad * 18.0 + (mottle - 0.5) * 3.5) * math.pi)
    pleat_h = pleats * margin_mask

    # Base petal tissue color: warm creamy alabaster near throat/center -> crisp mist-ivory -> faint cool ice-blue rim
    col_alabaster = np.array([0.935, 0.938, 0.912], dtype=np.float32)  # luminous natural white (not clipped 1.0!)
    col_ice_rim   = np.array([0.815, 0.875, 0.908], dtype=np.float32)  # cool sacred-spring mist edge tint
    col_claw_tint = np.array([0.830, 0.870, 0.780], dtype=np.float32)  # pale celadon-green chlorophyll claw base

    edge_cool = smoothstep(0.24, 0.48, ad) * 0.42 + smoothstep(0.70, 0.98, v) * 0.34
    edge_cool = np.clip(edge_cool + (mottle - 0.5) * 0.14, 0.0, 0.75)

    bc = col_alabaster * (1.0 - edge_cool[..., None]) + col_ice_rim * edge_cool[..., None]
    # Subtle celadon throat wash at extreme base (v < 0.16)
    claw_m = (1.0 - smoothstep(0.02, 0.22, v)) * (0.65 + 0.35 * (1.0 - smoothstep(0.0, 0.35, ad)))
    bc = bc * (1.0 - 0.55 * claw_m[..., None]) + col_claw_tint * (0.55 * claw_m[..., None])

    # Delicate luminous translucent vein coloration across the white blade (very subtle cool ivory-ice depth)
    vein_tint = np.array([0.820, 0.865, 0.892], dtype=np.float32)
    blade_vein_w = np.clip(v1 * 0.16 + v2 * 0.08, 0.0, 0.24) * smoothstep(0.14, 0.45, v)
    bc = bc * (1.0 - blade_vein_w[..., None]) + vein_tint * blade_vein_w[..., None]

    # --- SIGNATURE IRIS NECTAR-GUIDE SIGNAL PATCH (golden saffron patch + taut radiating amber-sepia veins!) ---
    # Elongated teardrop golden signal zone sitting along claw & shoulder (u=0.5, v=0.04..0.48)
    sig_u = du / (0.19 + 0.12 * smoothstep(0.04, 0.42, v))
    sig_v = (v - 0.22) / 0.24
    sig_r = np.sqrt(sig_u * sig_u + sig_v * sig_v)
    sig_noise = (mottle - 0.5) * 0.10
    signal_glow = (1.0 - smoothstep(0.38, 1.02, sig_r + sig_noise)) * smoothstep(0.01, 0.08, v)
    signal_core = (1.0 - smoothstep(0.10, 0.58, sig_r + sig_noise * 0.5)) * smoothstep(0.02, 0.10, v)

    col_gold_outer = np.array([0.965, 0.840, 0.380], dtype=np.float32)
    col_gold_core  = np.array([0.910, 0.590, 0.085], dtype=np.float32)
    bc = bc * (1.0 - 0.76 * signal_glow[..., None]) + col_gold_outer * (0.76 * signal_glow[..., None])
    bc = bc * (1.0 - 0.68 * signal_core[..., None]) + col_gold_core * (0.68 * signal_core[..., None])

    # Crisp taut radiating botanical nectar-guide veins fanning gracefully from claw outward (ZERO spaghetti wiggle!)
    warp_n = (fbm_2d(size, size, [(5, 5, 1.0), (12, 12, 0.30)], seed=151) - 0.5) * 0.008
    nectar_fan = (du + warp_n) / (0.11 + 0.62 * np.power(np.clip(v, 0.0, 1.0), 0.78))
    nectar_lines = np.power(np.maximum(0.0, np.cos(nectar_fan * 17.0 * math.pi)), 28.0)
    # Fine bifurcating outer forks emerging near the signal rim (real Iris pseudacorus throat veining!)
    nectar_sub = np.power(np.maximum(0.0, np.cos((nectar_fan * 34.0 + 0.5) * math.pi)), 26.0) * 0.65 * smoothstep(0.14, 0.32, v)
    # Subtle soft amber halo around each vein so it looks pigmented inside petal tissue rather than harsh ink
    nectar_halo = np.power(np.maximum(0.0, np.cos(nectar_fan * 17.0 * math.pi)), 6.0) * 0.28
    nectar_mask = (1.0 - smoothstep(0.42, 1.18, sig_r + sig_noise * 0.5)) * smoothstep(0.02, 0.09, v) * (1.0 - 0.45 * smoothstep(0.0, 0.06, ad))
    stroke_break = smoothstep(0.18, 0.62, fbm_2d(size, size, [(12, 12, 1.0), (28, 28, 0.45)], seed=161) + (1.0 - sig_r) * 0.55)
    nectar_vein = np.clip((nectar_lines + nectar_sub + nectar_halo) * nectar_mask * stroke_break, 0.0, 1.0)

    col_nectar_dark = np.array([0.485, 0.255, 0.050], dtype=np.float32)  # warm botanical amber-umber pigment
    bc = bc * (1.0 - 0.62 * nectar_vein[..., None]) + col_nectar_dark * (0.62 * nectar_vein[..., None])

    # Midrib slightly creamier-warm at lower half
    col_midrib = np.array([0.875, 0.892, 0.805], dtype=np.float32)
    bc = bc * (1.0 - 0.28 * midrib[..., None]) + col_midrib * (0.28 * midrib[..., None])

    # Delicate organic tissue micro-mottling + fine velvet papillae shimmer
    bc *= (0.960 + 0.068 * mottle[..., None])
    bc *= (0.985 + 0.028 * cells[..., None])
    bc = np.clip(bc, 0.0, 1.0)

    # --- Height -> Tangent Normal (silky living petal relief, NOT cardboard corrugation!) ---
    broad_undul = fbm_2d(size, size, [(5, 5, 1.0), (11, 11, 0.45)], seed=141)
    height = (
        0.34 * midrib
        + 0.16 * v1
        + 0.08 * v2
        + 0.16 * pleat_h
        + 0.04 * nectar_vein
        + 0.14 * broad_undul
        + 0.045 * cells
    )
    normal = height_to_normal_opengl(height, strength=2.6)

    # --- ORS (R=AO, G=Roughness, B=Subsurface Translucency) ---
    # AO: slightly darker inside throat claw & vein valleys & pleat folds
    ao = 1.0 - 0.16 * (1.0 - smoothstep(0.0, 0.20, v)) - 0.08 * (1.0 - v1) * 0.5 - 0.09 * (1.0 - pleats) * margin_mask
    ao = np.clip(ao - 0.05 * (1.0 - mottle), 0.68, 1.0)

    # Roughness: velvety satin iris tissue (0.34..0.52); veins & tiny dew spots slightly silkier, beard zone slightly more matte
    dew = smoothstep(0.74, 0.88, fbm_2d(size, size, [(22, 22, 1.0), (54, 54, 0.5)], seed=171))
    rough = 0.43 + 0.09 * (1.0 - cells) - 0.08 * v1 - 0.06 * midrib - 0.14 * dew + 0.07 * signal_core
    rough = np.clip(rough, 0.22, 0.62)

    # Subsurface translucency: paper-thin outer blade glows brilliantly (0.88), thicker midrib & veins attenuate light (realistic backlit veins!)
    sss = 0.86 - 0.34 * midrib - 0.24 * v1 - 0.10 * v2 - 0.20 * (1.0 - smoothstep(0.0, 0.24, v)) + 0.08 * margin_mask
    sss = np.clip(sss, 0.25, 0.96)

    ors = np.stack([ao, rough, sss], axis=-1).astype(np.float32)
    return bc, normal, ors


# ---------------------------------------------------------------------------
# Quadrant Q1: Inner Standard Petal, Style Arm & Unopened Bud (Glacial Pearl-White + Spring-Aqua Throat)
# ---------------------------------------------------------------------------

def synth_q1_inner_standard(size: int = TILE) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    u, v = make_grid(size, size)
    du = u - 0.5
    ad = np.abs(du)

    v1, v2, midrib = petal_arcuate_veins(u, v, seed=201, n_primary=22, n_secondary=56, arch_strength=0.48)
    mottle = fbm_2d(size, size, [(7, 7, 1.0), (18, 18, 0.55), (44, 44, 0.25)], seed=221)
    cells = fbm_2d(size, size, [(128, 128, 0.65), (256, 256, 1.0), (512, 512, 0.65)], seed=231)

    margin_mask = smoothstep(0.22, 0.48, ad) * smoothstep(0.32, 0.78, v)
    pleats = 0.5 + 0.5 * np.sin((v * 22.0 + ad * 15.0 + (mottle - 0.5) * 3.0) * math.pi)

    col_pearl = np.array([0.930, 0.948, 0.955], dtype=np.float32)  # crisp glacial ivory-pearl
    col_aqua  = np.array([0.665, 0.800, 0.855], dtype=np.float32)  # sacred spring glacial-celadon throat wash
    col_cream = np.array([0.950, 0.945, 0.915], dtype=np.float32)  # warm ivory upper crest

    throat_w = (1.0 - smoothstep(0.02, 0.44, v)) * (0.75 + 0.25 * (1.0 - smoothstep(0.0, 0.35, ad)))
    crest_w = smoothstep(0.45, 0.92, v)
    bc = col_pearl * (1.0 - crest_w[..., None]) + col_cream * crest_w[..., None]
    bc = bc * (1.0 - 0.68 * throat_w[..., None]) + col_aqua * (0.68 * throat_w[..., None])

    # Delicate glacial-blue/silver translucent venation strongest near lower-mid standard
    vein_col = np.array([0.675, 0.800, 0.855], dtype=np.float32)
    vw = np.clip(v1 * 0.22 + v2 * 0.10, 0.0, 0.30) * (1.0 - 0.48 * smoothstep(0.60, 1.0, v))
    bc = bc * (1.0 - vw[..., None]) + vein_col * vw[..., None]

    # Subtle faint golden-ivory nectar blush right at the very bottom claw
    gold_hint = (1.0 - smoothstep(0.0, 0.14, v)) * (1.0 - smoothstep(0.0, 0.22, ad))
    bc = bc * (1.0 - 0.25 * gold_hint[..., None]) + np.array([0.90, 0.82, 0.48], dtype=np.float32) * (0.25 * gold_hint[..., None])

    bc *= (0.960 + 0.068 * mottle[..., None]) * (0.985 + 0.028 * cells[..., None])
    bc = np.clip(bc, 0.0, 1.0)

    broad_undul = fbm_2d(size, size, [(5, 5, 1.0), (12, 12, 0.45)], seed=241)
    height = 0.30 * midrib + 0.16 * v1 + 0.08 * v2 + 0.16 * pleats * margin_mask + 0.14 * broad_undul + 0.045 * cells
    normal = height_to_normal_opengl(height, strength=2.5)

    ao = np.clip(1.0 - 0.18 * throat_w - 0.08 * (1.0 - pleats) * margin_mask - 0.04 * (1.0 - mottle), 0.70, 1.0)
    dew = smoothstep(0.75, 0.89, fbm_2d(size, size, [(20, 20, 1.0), (50, 50, 0.5)], seed=271))
    rough = np.clip(0.40 + 0.08 * (1.0 - cells) - 0.08 * v1 - 0.13 * dew, 0.22, 0.56)
    sss = np.clip(0.90 - 0.30 * midrib - 0.24 * v1 - 0.10 * v2 - 0.18 * throat_w + 0.06 * margin_mask, 0.30, 0.97)

    ors = np.stack([ao, rough, sss], axis=-1).astype(np.float32)
    return bc, normal, ors


# ---------------------------------------------------------------------------
# Quadrant Q2: Left Half = Fuzzy Golden-Amber Beard | Right Half = Translucent Papery Spathe Bract
# ---------------------------------------------------------------------------

def synth_q2_beard_and_spathe(size: int = TILE) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    half = size // 2
    # --- Left half: Plush Golden-Amber Iris Beard (u_loc=0..1, v_loc=0..1) ---
    uL, vL = make_grid(size, half)
    # Hundreds of fine vertical/fanned velvety pollen-hair filaments!
    f_warp = (fbm_2d(size, half, [(16, 12, 1.0), (40, 28, 0.5)], seed=301) - 0.5) * 0.08
    strands_fine = fbm_2d(size, half, [(12, 96, 0.5), (28, 200, 1.0), (64, 340, 0.75)], seed=311)
    tuft_clumps  = fbm_2d(size, half, [(18, 28, 1.0), (42, 64, 0.6)], seed=321)
    # Hair tip gradient: deeper saffron-ochre at root (vL=0), luminous glowing golden-honey tips (vL=1)
    tip_t = np.clip(vL * 0.75 + 0.25 * strands_fine + (tuft_clumps - 0.5) * 0.20, 0.0, 1.0)

    col_root = np.array([0.520, 0.235, 0.018], dtype=np.float32)  # rich burnt saffron-amber depth
    col_mid  = np.array([0.900, 0.545, 0.055], dtype=np.float32)  # saturated golden honey
    col_tip  = np.array([1.000, 0.855, 0.240], dtype=np.float32)  # sunlit pollen-gold velvet tip

    t1 = smoothstep(0.0, 0.58, tip_t)[..., None]
    t2 = smoothstep(0.45, 1.0, tip_t)[..., None]
    bcL = col_root * (1.0 - t1) + col_mid * t1
    bcL = bcL * (1.0 - t2) + col_tip * t2
    # Fine hair-strand contrast so it reads as velvety plush bristles even at macro distance
    bcL *= (0.78 + 0.34 * strands_fine[..., None])
    bcL = np.clip(bcL, 0.0, 1.0)

    hL = 0.55 * strands_fine + 0.30 * tuft_clumps + 0.15 * np.sin((uL * 42.0 + f_warp * 10.0) * math.pi)
    nL = height_to_normal_opengl(hL, strength=5.5)
    aoL = np.clip(0.56 + 0.44 * (0.55 * vL + 0.45 * strands_fine), 0.48, 1.0)
    rL  = np.clip(0.68 - 0.14 * strands_fine, 0.48, 0.82)
    sL  = np.clip(0.42 + 0.34 * tip_t, 0.30, 0.82)
    orsL = np.stack([aoL, rL, sL], axis=-1).astype(np.float32)

    # --- Right half: Authentic Translucent Papery Iris Spathe / Clasping Bract ---
    uR, vR = make_grid(size, half)
    duR = uR - 0.5
    adR = np.abs(duR)
    s_warp = (fbm_2d(size, half, [(5, 4, 1.0), (12, 10, 0.3)], seed=341) - 0.5) * 0.007
    mottleR = fbm_2d(size, half, [(8, 8, 1.0), (22, 18, 0.55), (56, 42, 0.28)], seed=351)

    # Ultra-fine taut parallel papery longitudinal fibers converging cleanly toward bract tip
    sp_fan = (duR + s_warp) / (0.68 + 0.32 * (1.0 - 0.42 * vR))
    sp_veins = np.power(np.maximum(0.0, np.cos(sp_fan * 58.0 * math.pi)), 14.0)
    sp_fine  = fbm_2d(size, half, [(16, 160, 0.7), (48, 300, 1.0)], seed=361)

    # Color transition: fresh herbaceous sage-green base -> papery translucent dry parchment tip/margins!
    dry_mask = smoothstep(0.36, 0.88, vR + (mottleR - 0.5) * 0.22 + smoothstep(0.24, 0.48, adR) * 0.36)
    sepia_edge = smoothstep(0.76, 0.98, vR + (mottleR - 0.5) * 0.14) * 0.65 + smoothstep(0.38, 0.49, adR) * 0.35

    col_sp_green = np.array([0.200, 0.345, 0.175], dtype=np.float32)  # fresh botanical ovary/calyx sage
    col_sp_parch = np.array([0.665, 0.618, 0.440], dtype=np.float32)  # papery translucent dried spathe parchment
    col_sp_sepia = np.array([0.415, 0.320, 0.205], dtype=np.float32)  # weathered dry bract edge

    bcR = col_sp_green * (1.0 - dry_mask[..., None]) + col_sp_parch * dry_mask[..., None]
    bcR = bcR * (1.0 - 0.52 * sepia_edge[..., None]) + col_sp_sepia * (0.52 * sepia_edge[..., None])
    # Delicate crisp papery veins + fine cellulose striation
    bcR = bcR * (0.90 + 0.15 * sp_veins[..., None]) * (0.91 + 0.16 * mottleR[..., None])
    bcR = np.clip(bcR, 0.0, 1.0)

    hR = 0.26 * sp_veins + 0.22 * sp_fine + 0.22 * mottleR + 0.16 * np.exp(-0.5 * (duR / 0.06) ** 2)
    nR = height_to_normal_opengl(hR, strength=2.8)
    aoR = np.clip(0.76 + 0.24 * sp_veins - 0.16 * (1.0 - smoothstep(0.0, 0.18, vR)), 0.56, 1.0)
    rR  = np.clip(0.48 + 0.26 * dry_mask - 0.08 * sp_veins + 0.08 * (1.0 - mottleR), 0.36, 0.84)
    sR  = np.clip(0.24 + 0.44 * dry_mask - 0.12 * sp_veins, 0.16, 0.72)
    orsR = np.stack([aoR, rR, sR], axis=-1).astype(np.float32)

    bc  = np.concatenate([bcL,  bcR],  axis=1)
    nrm = np.concatenate([nL,   nR],   axis=1)
    ors = np.concatenate([orsL, orsR], axis=1)
    return bc, nrm, ors


# ---------------------------------------------------------------------------
# Quadrant Q3: Aquatic Sword Leaves & Fibrous Cylindrical Stem (Periodic-X Seamless!)
# ---------------------------------------------------------------------------

def synth_q3_leaf_and_stem(size: int = TILE) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    u, v = make_grid(size, size)
    du = u - 0.5
    ad = np.abs(du)

    # Periodic-X multi-scale botanical textures so BOTH sword leaves AND round cylindrical stems wrap cleanly!
    mottle_macro = fbm_2d(size, size, [(6, 6, 1.0), (14, 14, 0.6), (32, 32, 0.32)], seed=401, periodic_x=True)
    waxy_bloom   = fbm_2d(size, size, [(10, 12, 1.0), (26, 30, 0.55), (64, 72, 0.25)], seed=411, periodic_x=True)
    micro_grain  = fbm_2d(size, size, [(64, 128, 0.6), (160, 256, 1.0)], seed=421, periodic_x=True)

    # Sleek fine parallel botanical vascular fibers (76 tight periodic cycles across U -> realistic monocot iris blade!)
    rib_warp = (fbm_2d(size, size, [(6, 6, 1.0), (14, 14, 0.35)], seed=431, periodic_x=True) - 0.5) * 0.004
    ribs_main = np.power(0.5 + 0.5 * np.cos((u + rib_warp) * 76.0 * math.tau), 2.4)
    ribs_fine = np.power(0.5 + 0.5 * np.cos((u - rib_warp * 0.6) * 168.0 * math.tau), 2.0)
    # Raised smooth central keel/midrib along u=0.5 (strongest on lower-mid blade, gently tapering at tip)
    keel = np.exp(-0.5 * ((du + rib_warp * 0.3) / 0.052) ** 2) * (1.0 - 0.58 * smoothstep(0.62, 1.0, v))

    # --- Natural Aquatic Iris Botanical Color Zones (v=0 submerged root -> v=1 leaf tip) ---
    # 1. Submerged/waterline mineral-stained dark wet moss-slate base (v = 0.00 .. 0.20)
    wet_mask = 1.0 - smoothstep(0.05, 0.24, v + (mottle_macro - 0.5) * 0.12)
    # 2. Delicate subtle golden-olive natural tip aging ONLY at extreme needle tip (v > 0.90)
    tip_age = smoothstep(0.90, 0.995, v + (mottle_macro - 0.5) * 0.06)
    # 3. Very faint longitudinal organic chlorophyll/mineral streaks (NO blotchy polka dots!)
    streak_n = fbm_2d(size, size, [(10, 48, 0.7), (28, 128, 1.0)], seed=441, periodic_x=True)
    streaks = smoothstep(0.55, 0.85, streak_n) * (1.0 - wet_mask) * 0.22

    col_wet_base  = np.array([0.078, 0.130, 0.088], dtype=np.float32)  # wet peat/algae-stained stem base
    col_deep_leaf = np.array([0.115, 0.240, 0.168], dtype=np.float32)  # deep marsh blue-green
    col_mid_sage  = np.array([0.195, 0.360, 0.238], dtype=np.float32)  # healthy aquatic iris leaf
    col_glaucous  = np.array([0.295, 0.448, 0.372], dtype=np.float32)  # powdery blue-sage waxy bloom
    col_keel_lite = np.array([0.290, 0.455, 0.255], dtype=np.float32)  # slightly yellower-pale central vascular keel
    col_tip_dry   = np.array([0.390, 0.325, 0.165], dtype=np.float32)  # realistic weathered dry tip
    col_streak    = np.array([0.120, 0.210, 0.130], dtype=np.float32)  # subtle chlorophyll vein depth

    # Blend deep emerald <-> healthy mid sage by macro chlorophyll variation + vertical sunlight gradient
    sun_t = np.clip(0.36 + 0.48 * smoothstep(0.16, 0.78, v) + (mottle_macro - 0.5) * 0.42, 0.0, 1.0)
    bc = col_deep_leaf * (1.0 - sun_t[..., None]) + col_mid_sage * sun_t[..., None]

    # Glaucous epicuticular waxy bloom patches (classic Iris powdery blue-green sheen!)
    bloom_m = smoothstep(0.36, 0.74, waxy_bloom) * (1.0 - wet_mask) * (1.0 - 0.7 * tip_age) * 0.54
    bc = bc * (1.0 - bloom_m[..., None]) + col_glaucous * bloom_m[..., None]

    # Vascular ribs & central keel brighten subtly along ridge crests, darken gently in narrow grooves
    bc = bc * (0.90 + 0.14 * ribs_main[..., None] + 0.05 * ribs_fine[..., None])
    bc = bc * (1.0 - 0.38 * keel[..., None]) + col_keel_lite * (0.38 * keel[..., None])

    # Wet darkened root base + weathered tip + subtle chlorophyll streaks
    bc = bc * (1.0 - 0.82 * wet_mask[..., None]) + col_wet_base * (0.82 * wet_mask[..., None])
    bc = bc * (1.0 - 0.65 * tip_age[..., None]) + col_tip_dry * (0.65 * tip_age[..., None])
    bc = bc * (1.0 - streaks[..., None]) + col_streak * streaks[..., None]

    bc *= (0.95 + 0.09 * micro_grain[..., None])
    bc = np.clip(bc, 0.0, 1.0)

    # --- Height -> Tangent Normal (smooth waxy iris blade with fine fibrous micro-ribs, NOT corrugated!) ---
    height = 0.44 * keel + 0.18 * ribs_main + 0.09 * ribs_fine + 0.14 * mottle_macro + 0.06 * micro_grain
    normal = height_to_normal_opengl(height, strength=2.6)

    # --- ORS ---
    ao = np.clip(0.84 + 0.16 * ribs_main - 0.18 * wet_mask, 0.58, 1.0)
    # Wet waterline base is glossy/damp (0.24); waxy powdery bloom is satin-matte (0.56); exposed green cuticle is waxy-glossy (0.36); dry tips matte (0.72)
    rough = 0.37 + 0.20 * bloom_m - 0.14 * wet_mask + 0.32 * tip_age - 0.06 * ribs_main + 0.06 * (1.0 - micro_grain)
    rough = np.clip(rough, 0.20, 0.78)
    # Leaves have moderate backlit chlorophyll translucency (0.38 near margins, 0.18 at thick keel/wet base)
    sss = np.clip(0.36 - 0.16 * keel - 0.20 * wet_mask + 0.14 * smoothstep(0.18, 0.48, ad) - 0.14 * tip_age, 0.10, 0.56)

    ors = np.stack([ao, rough, sss], axis=-1).astype(np.float32)
    return bc, normal, ors


# ---------------------------------------------------------------------------
# Assemble 2048x2048 Atlas & QA Preview Sheet
# ---------------------------------------------------------------------------

def linear_to_srgb_u8(arr: np.ndarray) -> np.ndarray:
    a = np.clip(arr, 0.0, 1.0)
    s = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(np.maximum(a, 1e-8), 1.0 / 2.4) - 0.055)
    return np.clip(np.round(s * 255.0), 0, 255).astype(np.uint8)


def raw_to_u8(arr: np.ndarray) -> np.ndarray:
    return np.clip(np.round(np.clip(arr, 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8)


def main():
    print("[SpringIris PBR] Synthesizing Q0 Outer Fall (1024x1024)...", flush=True)
    bc0, n0, ors0 = synth_q0_outer_fall(TILE)
    print("[SpringIris PBR] Synthesizing Q1 Inner Standard (1024x1024)...", flush=True)
    bc1, n1, ors1 = synth_q1_inner_standard(TILE)
    print("[SpringIris PBR] Synthesizing Q2 Beard + Papery Spathe (1024x1024)...", flush=True)
    bc2, n2, ors2 = synth_q2_beard_and_spathe(TILE)
    print("[SpringIris PBR] Synthesizing Q3 Aquatic Sword Leaf & Stem (1024x1024)...", flush=True)
    bc3, n3, ors3 = synth_q3_leaf_and_stem(TILE)

    # Assemble 2048x2048 (Top row: Q0 | Q1 ; Bottom row: Q2 | Q3)
    # Note: In our synthesis functions, colors were crafted directly in sRGB perceptual reflectance space
    # so we save BC directly as sRGB uint8 (just like painted/photographed albedo maps!).
    bc_full  = np.vstack([np.hstack([bc0,  bc1]),  np.hstack([bc2,  bc3])])
    n_full   = np.vstack([np.hstack([n0,   n1]),   np.hstack([n2,   n3])])
    ors_full = np.vstack([np.hstack([ors0, ors1]), np.hstack([ors2, ors3])])

    p_bc  = OUT_DIR / "T_HM_SpringIris_BC.png"
    p_n   = OUT_DIR / "T_HM_SpringIris_N.png"
    p_ors = OUT_DIR / "T_HM_SpringIris_ORS.png"

    Image.fromarray(raw_to_u8(bc_full),  mode="RGB").save(p_bc,  optimize=True)
    Image.fromarray(raw_to_u8(n_full),   mode="RGB").save(p_n,   optimize=True)
    Image.fromarray(raw_to_u8(ors_full), mode="RGB").save(p_ors, optimize=True)

    # Save a compact 1536x512 triptych QA preview (BC | Normal | ORS) on F:/ArtReviews for instant visual audit!
    qa = np.hstack([
        cv2.resize(raw_to_u8(bc_full),  (512, 512), interpolation=cv2.INTER_AREA),
        cv2.resize(raw_to_u8(n_full),   (512, 512), interpolation=cv2.INTER_AREA),
        cv2.resize(raw_to_u8(ors_full), (512, 512), interpolation=cv2.INTER_AREA),
    ])
    p_qa = REV_DIR / "T_HM_SpringIris_Atlas_QA.png"
    Image.fromarray(qa, mode="RGB").save(p_qa)

    print(
        f"SPRING_IRIS_PBR_ATLAS_OK=1 "
        f"bc={p_bc.stat().st_size} n={p_n.stat().st_size} ors={p_ors.stat().st_size} qa={p_qa}",
        flush=True,
    )


if __name__ == "__main__":
    main()
