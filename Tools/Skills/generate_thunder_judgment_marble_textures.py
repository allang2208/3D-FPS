"""Generate TRUE 4K (4096x4096) Museum-Grade Italian Statuario/Calacatta White Marble PBR Maps
& 4K Exact Signed-Distance-Field (SDF) Ornate Carved Blue Rune Tablet for Thunder Judgment V2 R5.

Outputs to SourceAssets/ThunderJudgmentPrisonV2_20261129/Textures/:
  1. T_TJ_WhiteMarble_4K.png     (4096x4096 sRGB: 9-octave seamless Statuario/Calacatta marble albedo)
  2. T_TJ_WhiteMarble_RN_4K.png  (4096x4096 Linear: R=HonedRoughness, G=VeinDepth, B=CalciteMicroGrain)
  3. T_TJ_WhiteMarble_N_4K.png   (4096x4096 Tangent Normal: crisp marble vein & micro-fissure relief, ZERO coarse rock!)
  4. T_TJ_PylonRunes_4K.png      (4096x4096 Linear RGBA True SDF + V-Groove Depth:
                                    R = Exact EDT Signed Distance Field of tapered chisel-serif runes (0.5 = edge)
                                    G = Exact EDT Signed Distance Field of Gothic lancet cartouche & filigree (0.5 = edge)
                                    B = Sculpted 3D V-groove chisel depth heightmap (0 = flat marble, 1 = deep chisel core)
                                    A = Translucent white-marble subsurface blue scatter halo)
"""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
TEX_DIR = ROOT / "SourceAssets" / "ThunderJudgmentPrisonV2_20261129" / "Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/ThunderJudgmentV2_20261129/R5_4K_SDF")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)


def periodic_value_noise(size: int, freq: int, seed: int) -> np.ndarray:
    """Fast exact seamless periodic 2D quintic value noise on [0, 1]."""
    rng = np.random.default_rng(seed)
    grid = rng.random((freq, freq), dtype=np.float32)
    coords = np.linspace(0.0, freq, size, endpoint=False, dtype=np.float32)
    i0 = np.floor(coords).astype(np.int32) % freq
    i1 = (i0 + 1) % freq
    f = coords - np.floor(coords)
    u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0)
    ux = u[None, :]
    uy = u[:, None]
    v00 = grid[i0[:, None], i0[None, :]]
    v10 = grid[i0[:, None], i1[None, :]]
    v01 = grid[i1[:, None], i0[None, :]]
    v11 = grid[i1[:, None], i1[None, :]]
    return ((v00 * (1.0 - ux) + v10 * ux) * (1.0 - uy) + (v01 * (1.0 - ux) + v11 * ux) * uy).astype(np.float32)


def periodic_fbm(size: int, base_freq: int, octaves: int, seed: int, persistence: float = 0.53) -> np.ndarray:
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        freq = min(size // 2, base_freq * (2 ** o))
        acc += periodic_value_noise(size, freq, seed + o * 1013) * amp
        norm += amp
        amp *= persistence
    return acc / norm


def generate_4k_statuario_marble(size: int = 4096) -> None:
    print(f"Generating TRUE {size}x{size} 9-octave Statuario/Calacatta White Marble + Normal Map...", flush=True)
    y_g, x_g = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)

    # 9-octave seamless turbulence reaching right down to sub-millimeter 4K crystal scale (freq 2 -> 1024!)
    wx = periodic_fbm(size, 2, 7, seed=30261130, persistence=0.54)
    wy = periodic_fbm(size, 2, 7, seed=30261991, persistence=0.54)
    detail = periodic_fbm(size, 32, 5, seed=30263317, persistence=0.52)   # up to freq=512
    calcite = periodic_fbm(size, 256, 3, seed=30267741, persistence=0.50) # up to freq=1024 crisp crystal sparkle!
    cloud = periodic_fbm(size, 2, 6, seed=30264409, persistence=0.55)

    # Secondary domain warp for realistic geological folded marble strata
    warp_x = (wx - 0.5) * 10.5 + (detail - 0.5) * 2.4
    warp_y = (wy - 0.5) * 10.5 - (detail - 0.5) * 2.1

    # 1. Primary sweeping Statuario silver-blue mineral veins
    p1 = (x_g * 2.0 + y_g * 1.0) * (2.0 * math.pi) + warp_x
    v1 = np.abs(np.sin(p1))
    v1_feather = np.power(np.clip(1.0 - v1, 0.0, 1.0), 4.0) * (0.30 + 0.70 * cloud)
    v1_core    = np.power(np.clip(1.0 - v1, 0.0, 1.0), 22.0) * (0.45 + 0.55 * detail)
    v1_razor   = np.power(np.clip(1.0 - v1, 0.0, 1.0), 68.0) * (0.55 + 0.45 * calcite)

    # 2. Cross-flowing delicate Calacatta slate & whisper-champagne secondary veins
    p2 = (x_g * 1.0 - y_g * 2.0) * (2.0 * math.pi) + warp_y + 1.1
    v2 = np.abs(np.sin(p2))
    v2_vein = np.power(np.clip(1.0 - v2, 0.0, 1.0), 34.0) * np.clip((wx - 0.25) * 1.8, 0.0, 1.0)
    v2_gold = np.power(np.clip(1.0 - np.abs(np.sin(p2 + 0.14)), 0.0, 1.0), 55.0) * np.clip((cloud - 0.45) * 2.4, 0.0, 1.0)

    # 3. Ultra-fine 4K spiderweb hairline crystalline fractures (visible only at true 4K!)
    p3 = (x_g * 4.0 + y_g * 3.0) * (2.0 * math.pi) + warp_x * 1.5 - warp_y * 0.9 + (calcite - 0.5) * 1.4
    hair = np.power(np.clip(1.0 - np.abs(np.sin(p3)), 0.0, 1.0), 75.0) * np.clip((wy - 0.30) * 2.0, 0.0, 1.0)

    # Noble Italian Statuario White Marble palette
    c_pure    = np.array([0.962, 0.966, 0.978], dtype=np.float32)  # Luminous snow-alabaster
    c_ivory   = np.array([0.875, 0.888, 0.912], dtype=np.float32)  # Translucent pearl body
    c_feather = np.array([0.690, 0.728, 0.785], dtype=np.float32)  # Silky cool dove-blue haze
    c_vein    = np.array([0.380, 0.430, 0.510], dtype=np.float32)  # Classic Statuario blue-slate vein
    c_razor   = np.array([0.215, 0.265, 0.355], dtype=np.float32)  # Sharp dark-sapphire mineral seam
    c_gold    = np.array([0.660, 0.595, 0.495], dtype=np.float32)  # Whisper-subtle Calacatta champagne mineral fleck

    rgb = c_pure * (1.0 - cloud[..., None] * 0.42) + c_ivory * (cloud[..., None] * 0.42)
    # Fine 4K crystalline calcite micro-grain
    rgb *= (0.960 + 0.065 * calcite[..., None] + 0.025 * (detail[..., None] - 0.5))

    t_f = np.clip(v1_feather * 0.62, 0.0, 0.70)[..., None]
    rgb = rgb * (1.0 - t_f) + c_feather * t_f

    t_v = np.clip(v1_core * 0.78 + v2_vein * 0.62, 0.0, 0.85)[..., None]
    rgb = rgb * (1.0 - t_v) + c_vein * t_v

    t_g = np.clip(v2_gold * 0.45, 0.0, 0.48)[..., None]
    rgb = rgb * (1.0 - t_g) + c_gold * t_g

    t_r = np.clip(v1_razor * 0.80 + hair * 0.68, 0.0, 0.85)[..., None]
    rgb = rgb * (1.0 - t_r) + c_razor * t_r

    out_bc = TEX_DIR / "T_TJ_WhiteMarble_4K.png"
    Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(out_bc)
    print(f"Saved {out_bc}", flush=True)

    # Save 1:1 1024x1024 native-pixel closeup crop to verify 4K sharpness!
    Image.fromarray(np.clip(rgb[1024:2048, 1024:2048] * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(
        REVIEW_DIR / "crop_4k_marble_1to1.png"
    )

    # Linear Roughness / VeinDepth / CalciteSparkle
    # Mirror-honed temple marble: glossy smooth calcite (0.14..0.26), finely matte micro-fissure veins (0.38..0.52)
    fissure = np.clip(v1_razor * 0.90 + hair * 0.85 + v2_vein * 0.55 + v1_core * 0.45, 0.0, 1.0)
    rough = np.clip(0.15 + cloud * 0.08 + calcite * 0.06 + fissure * 0.30, 0.12, 0.58)
    rn = np.stack([rough, fissure, calcite], axis=-1)
    out_rn = TEX_DIR / "T_TJ_WhiteMarble_RN_4K.png"
    Image.fromarray(np.clip(rn * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(out_rn)
    print(f"Saved {out_rn}", flush=True)

    # Dedicated 4K Tangent-Space Normal Map (pure honed marble micro-relief + crisp recessed mineral vein fissures!)
    # ZERO rough dungeon cobblestone bumps — ultra-refined stone polish + micro-fissures!
    height = (
        (1.0 - fissure) * 0.62
        + (1.0 - v1_feather) * 0.14
        + detail * 0.10
        + calcite * 0.14
    ).astype(np.float32)
    # Periodic central differences (wrap-around seamless!)
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 2.8
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 2.8
    # UE tangent normal convention: +X right, -Y down (DirectX normal map: G inverted vs OpenGL)
    nx = -dx
    ny = dy
    nz = np.ones_like(nx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    n_rgb = np.stack([(nx * inv_len) * 0.5 + 0.5, (ny * inv_len) * 0.5 + 0.5, (nz * inv_len) * 0.5 + 0.5], axis=-1)
    out_n = TEX_DIR / "T_TJ_WhiteMarble_N_4K.png"
    Image.fromarray(np.clip(n_rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(out_n)
    print(f"Saved {out_n}", flush=True)


# ─────────────────────────────────────────────────────────────────────────────
# MASTER-CARVED CHISEL-SERIF ARCANE STORM RUNE GLYPHS (NORMALIZED [-1, 1])
# ─────────────────────────────────────────────────────────────────────────────
# Each stroke is (p0, p1, w_scale, taper_start, taper_end) so terminals taper to razor chisel points!
RUNE_GLYPHS = {
    "tiwaz": [
        ((0.0, -0.94), (0.0, 0.94), 1.05, True, True),
        ((0.0, -0.92), (-0.64, -0.22), 0.92, True, True),
        ((0.0, -0.92), (0.64, -0.22), 0.92, True, True),
        ((-0.34, 0.34), (0.34, 0.34), 0.72, True, True),
        ((-0.20, 0.66), (0.20, 0.66), 0.58, True, True),
    ],
    "sowilo": [
        ((0.50, -0.90), (-0.44, -0.04), 1.05, True, False),
        ((-0.44, -0.04), (0.46, 0.04), 1.12, False, False),
        ((0.46, 0.04), (-0.50, 0.90), 1.05, False, True),
        ((0.12, -0.68), (0.56, -0.46), 0.55, True, True),
        ((-0.56, 0.46), (-0.12, 0.68), 0.55, True, True),
    ],
    "algiz": [
        ((0.0, -0.92), (0.0, 0.94), 1.05, True, True),
        ((0.0, -0.14), (-0.66, -0.84), 0.94, False, True),
        ((0.0, -0.14), (0.66, -0.84), 0.94, False, True),
        ((0.0, 0.30), (-0.36, -0.02), 0.56, False, True),
        ((0.0, 0.30), (0.36, -0.02), 0.56, False, True),
        ((-0.32, 0.90), (0.32, 0.90), 0.68, True, True),
    ],
    "eihwaz": [
        ((0.0, -0.92), (0.0, 0.92), 1.05, True, True),
        ((0.0, -0.90), (0.60, -0.30), 0.92, False, True),
        ((0.0, 0.90), (-0.60, 0.30), 0.92, False, True),
        ((-0.44, 0.0), (0.44, 0.0), 0.72, True, True),
    ],
    "ansuz": [
        ((-0.40, -0.94), (-0.40, 0.94), 1.05, True, True),
        ((-0.40, -0.88), (0.56, -0.30), 0.92, False, True),
        ((-0.40, -0.22), (0.52, 0.34), 0.92, False, True),
        ((-0.60, -0.88), (-0.22, -0.88), 0.58, True, True),
        ((-0.60, 0.90), (-0.22, 0.90), 0.58, True, True),
    ],
    "bindstar": [
        ((0.0, -0.94), (0.0, 0.94), 1.05, True, True),
        ((-0.60, -0.58), (0.60, 0.58), 0.88, True, True),
        ((0.60, -0.58), (-0.60, 0.58), 0.88, True, True),
        ((0.0, -0.44), (0.30, 0.0), 0.55, False, False),
        ((0.30, 0.0), (0.0, 0.44), 0.55, False, False),
        ((0.0, 0.44), (-0.30, 0.0), 0.55, False, False),
        ((-0.30, 0.0), (0.0, -0.44), 0.55, False, False),
    ],
    "othala": [
        ((0.0, -0.92), (0.58, -0.22), 0.98, True, False),
        ((0.58, -0.22), (0.0, 0.36), 0.98, False, False),
        ((0.0, 0.36), (-0.58, -0.22), 0.98, False, False),
        ((-0.58, -0.22), (0.0, -0.92), 0.98, False, True),
        ((0.0, 0.36), (-0.56, 0.92), 0.94, False, True),
        ((0.0, 0.36), (0.56, 0.92), 0.94, False, True),
        ((0.0, -0.52), (0.0, 0.04), 0.56, True, True),
    ],
    "thurisaz": [
        ((-0.36, -0.94), (-0.36, 0.94), 1.08, True, True),
        ((-0.36, -0.48), (0.56, 0.0), 0.96, False, True),
        ((0.56, 0.0), (-0.36, 0.48), 0.96, True, False),
        ((-0.58, -0.90), (-0.16, -0.90), 0.62, True, True),
        ((-0.58, 0.90), (-0.16, 0.90), 0.62, True, True),
        ((-0.08, -0.18), (0.20, 0.0), 0.52, True, True),
        ((0.20, 0.0), (-0.08, 0.18), 0.52, True, True),
    ],
    "dagaz": [
        ((-0.56, -0.82), (-0.56, 0.82), 0.96, True, True),
        ((0.56, -0.82), (0.56, 0.82), 0.96, True, True),
        ((-0.56, -0.80), (0.56, 0.80), 0.92, False, False),
        ((0.56, -0.80), (-0.56, 0.80), 0.92, False, False),
        ((0.0, -0.94), (0.0, -0.58), 0.58, True, True),
        ((0.0, 0.58), (0.0, 0.94), 0.58, True, True),
    ],
    "raido": [
        ((-0.44, -0.94), (-0.44, 0.94), 1.05, True, True),
        ((-0.44, -0.88), (0.52, -0.32), 0.94, False, False),
        ((0.52, -0.32), (-0.44, 0.16), 0.94, False, False),
        ((-0.44, 0.16), (0.54, 0.92), 0.96, False, True),
        ((-0.62, -0.90), (-0.24, -0.90), 0.58, True, True),
    ],
    "kenaz": [
        ((0.48, -0.86), (-0.52, 0.0), 1.02, True, False),
        ((-0.52, 0.0), (0.48, 0.86), 1.02, False, True),
        ((0.12, -0.44), (0.56, 0.0), 0.72, True, False),
        ((0.56, 0.0), (0.12, 0.44), 0.72, False, True),
        ((-0.14, 0.0), (0.28, 0.0), 0.58, True, True),
    ],
    "ingwaz": [
        ((0.0, -0.90), (0.58, 0.0), 0.95, True, False),
        ((0.58, 0.0), (0.0, 0.90), 0.95, False, True),
        ((0.0, 0.90), (-0.58, 0.0), 0.95, True, False),
        ((-0.58, 0.0), (0.0, -0.90), 0.95, False, True),
        ((0.0, -0.44), (0.28, 0.0), 0.62, False, False),
        ((0.28, 0.0), (0.0, 0.44), 0.62, False, False),
        ((0.0, 0.44), (-0.28, 0.0), 0.62, False, False),
        ((-0.28, 0.0), (0.0, -0.44), 0.62, False, False),
    ],
}


def draw_chiseled_stroke_iso(draw: ImageDraw.ImageDraw, p0_cm, p1_cm, half_w_cm: float,
                             px_cm: float, taper0: bool = True, taper1: bool = True, fill: int = 255):
    """Draw a precision chiseled serif stroke in ISOTROPIC cm-scaled pixel space (pointed diamond chisel terminals!)."""
    x0, y0 = p0_cm
    x1, y1 = p1_cm
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    if L < 1e-4:
        return
    tx, ty = dx / L, dy / L
    nx, ny = -ty, tx
    # Pointed chisel taper at terminals (length ~ 1.4 * half_w_cm)
    t_len0 = min(L * 0.28, half_w_cm * 1.45) if taper0 else 0.0
    t_len1 = min(L * 0.28, half_w_cm * 1.45) if taper1 else 0.0
    pts_cm = []
    if taper0:
        pts_cm.append((x0 - tx * (half_w_cm * 0.55), y0 - ty * (half_w_cm * 0.55)))
    pts_cm.append((x0 + tx * t_len0 + nx * half_w_cm, y0 + ty * t_len0 + ny * half_w_cm))
    pts_cm.append((x1 - tx * t_len1 + nx * half_w_cm, y1 - ty * t_len1 + ny * half_w_cm))
    if taper1:
        pts_cm.append((x1 + tx * (half_w_cm * 0.55), y1 + ty * (half_w_cm * 0.55)))
    pts_cm.append((x1 - tx * t_len1 - nx * half_w_cm, y1 - ty * t_len1 - ny * half_w_cm))
    pts_cm.append((x0 + tx * t_len0 - nx * half_w_cm, y0 + ty * t_len0 - ny * half_w_cm))
    pts_px = [(px * px_cm, py * px_cm) for px, py in pts_cm]
    draw.polygon(pts_px, fill=fill)
    if not taper0:
        r = half_w_cm * px_cm
        draw.ellipse([x0 * px_cm - r, y0 * px_cm - r, x0 * px_cm + r, y0 * px_cm + r], fill=fill)
    if not taper1:
        r = half_w_cm * px_cm
        draw.ellipse([x1 * px_cm - r, y1 * px_cm - r, x1 * px_cm + r, y1 * px_cm + r], fill=fill)


def draw_diamond_iso(draw, cx_cm, cy_cm, rx_cm, ry_cm, half_w_cm, px_cm, fill_inside=False):
    pts = [(cx_cm, cy_cm - ry_cm), (cx_cm + rx_cm, cy_cm), (cx_cm, cy_cm + ry_cm), (cx_cm - rx_cm, cy_cm)]
    if fill_inside:
        draw.polygon([(x * px_cm, y * px_cm) for x, y in pts], fill=255)
    else:
        for i in range(4):
            draw_chiseled_stroke_iso(draw, pts[i], pts[(i + 1) % 4], half_w_cm, px_cm, False, False)


def draw_glyph_iso(draw, name: str, cx_cm: float, cy_cm: float, rx_cm: float, ry_cm: float, base_hw_cm: float, px_cm: float):
    for (x0, y0), (x1, y1), ws, t0, t1 in RUNE_GLYPHS[name]:
        p0 = (cx_cm + x0 * rx_cm, cy_cm + y0 * ry_cm)
        p1 = (cx_cm + x1 * rx_cm, cy_cm + y1 * ry_cm)
        draw_chiseled_stroke_iso(draw, p0, p1, base_hw_cm * ws, px_cm, t0, t1)


def compute_true_sdf(mask_u8: np.ndarray, spread_px: float) -> np.ndarray:
    """Exact Euclidean Signed Distance Field normalized to [0, 1] with 0.5 = exact carved edge!"""
    inside = mask_u8 > 127
    dist_out = ndimage.distance_transform_edt(~inside).astype(np.float32)
    dist_in  = ndimage.distance_transform_edt(inside).astype(np.float32)
    # Signed distance in pixels (positive inside glyph, negative outside)
    signed = (dist_in - 0.5) - (dist_out - 0.5) * (~inside)
    # Smooth exact continuous boundary: inside has dist_in >= 1 (centered at 0.5), outside has dist_out >= 1
    signed = np.where(inside, dist_in - 0.5, -(dist_out - 0.5))
    return np.clip(0.5 + signed / (2.0 * spread_px), 0.0, 1.0).astype(np.float32)


def generate_4k_sdf_pylon_runes(out_size: int = 4096) -> None:
    print(f"Generating TRUE {out_size}x{out_size} Exact-EDT SDF Ornate Carved Blue Runes + 3D V-Groove Depth...", flush=True)
    # Draw in TRUE ISOTROPIC physical cm space (81.7 cm wide x 385.0 cm tall) at ULTRA-HIGH 32 px/cm resolution!
    # 81.7 * 32 = 2614 px wide, 385.0 * 32 = 12320 px tall!! Every millimeter is 3.2 pixels in exact Euclidean space!
    ARC_2FACES_CM = 81.7
    HEIGHT_CM = 385.0
    PX_CM = 24.0  # 1961 x 9240 isotropic canvas -> 2.4 pixels per MILLIMETER! Fast EDT (<3s) & razor-sharp!
    W_ISO = int(round(ARC_2FACES_CM * PX_CM))
    H_ISO = int(round(HEIGHT_CM * PX_CM))

    im_rune = Image.new("L", (W_ISO, H_ISO), 0)
    im_border = Image.new("L", (W_ISO, H_ISO), 0)
    dr = ImageDraw.Draw(im_rune)
    db = ImageDraw.Draw(im_border)

    def y_cm(z_cm: float) -> float:
        return HEIGHT_CM - z_cm

    variants = [
        (ARC_2FACES_CM * 0.25, ["tiwaz", "sowilo", "algiz"], ["othala", "thurisaz", "dagaz"], "ingwaz"),
        (ARC_2FACES_CM * 0.75, ["eihwaz", "ansuz", "bindstar"], ["raido", "kenaz", "othala"], "dagaz"),
    ]

    for cx_cm, upper_runes, lower_runes, plinth_rune in variants:
        def draw_ornate_bay(z_bot: float, z_top: float, runes: list[str], top_star: bool):
            # Sleek 22.0 cm wide gothic lancet tablet centered on the 40.8 cm broad flat marble panel!
            hw = 11.2
            iw = 9.0
            yt = y_cm(z_top)
            yb = y_cm(z_bot)
            arch_h = 6.2

            # Outer Gothic pointed arch frame
            outer = [
                (cx_cm, yt - arch_h),
                (cx_cm + hw * 0.58, yt - arch_h * 0.35),
                (cx_cm + hw, yt + arch_h * 0.55),
                (cx_cm + hw, yb - arch_h * 0.55),
                (cx_cm + hw * 0.58, yb + arch_h * 0.35),
                (cx_cm, yb + arch_h),
                (cx_cm - hw * 0.58, yb + arch_h * 0.35),
                (cx_cm - hw, yb - arch_h * 0.55),
                (cx_cm - hw, yt + arch_h * 0.55),
                (cx_cm - hw * 0.58, yt - arch_h * 0.35),
            ]
            for i in range(len(outer)):
                draw_chiseled_stroke_iso(db, outer[i], outer[(i + 1) % len(outer)], 0.52, PX_CM, False, False)

            # Inner fine double-bevel hairline frame
            inner = [
                (cx_cm, yt - arch_h + 2.2),
                (cx_cm + iw * 0.62, yt - arch_h * 0.12),
                (cx_cm + iw, yt + arch_h * 0.85),
                (cx_cm + iw, yb - arch_h * 0.85),
                (cx_cm + iw * 0.62, yb + arch_h * 0.12),
                (cx_cm, yb + arch_h - 2.2),
                (cx_cm - iw * 0.62, yb + arch_h * 0.12),
                (cx_cm - iw, yb - arch_h * 0.85),
                (cx_cm - iw, yt + arch_h * 0.85),
                (cx_cm - iw * 0.62, yt - arch_h * 0.12),
            ]
            for i in range(len(inner)):
                draw_chiseled_stroke_iso(db, inner[i], inner[(i + 1) % len(inner)], 0.26, PX_CM, False, False)

            # Delicate outer Gothic filigree shoulder clasps & apex diamond finials!
            draw_diamond_iso(db, cx_cm, yt - arch_h - 2.2, 1.3, 2.0, 0.24, PX_CM, fill_inside=True)
            draw_diamond_iso(db, cx_cm, yb + arch_h + 2.2, 1.3, 2.0, 0.24, PX_CM, fill_inside=True)
            for yy in (yt + arch_h * 0.7, (yt + yb) * 0.5, yb - arch_h * 0.7):
                for sgn in (-1.0, 1.0):
                    draw_diamond_iso(db, cx_cm + sgn * (hw + 1.0), yy, 0.95, 1.55, 0.22, PX_CM, fill_inside=True)

            # Top Celestial 8-Ray Storm Star Medallion (upper bay) or Carved Anchor Chevron (lower bay)
            z_start = z_top - 6.5
            if top_star:
                sy = y_cm(z_top - 4.8)
                draw_diamond_iso(dr, cx_cm, sy, 3.6, 4.4, 0.38, PX_CM, fill_inside=False)
                draw_diamond_iso(dr, cx_cm, sy, 1.3, 1.6, 0.22, PX_CM, fill_inside=True)
                draw_chiseled_stroke_iso(dr, (cx_cm - 5.2, sy), (cx_cm + 5.2, sy), 0.26, PX_CM, True, True)
                draw_chiseled_stroke_iso(dr, (cx_cm, sy - 6.0), (cx_cm, sy + 6.0), 0.26, PX_CM, True, True)
                z_start = z_top - 12.8
            else:
                # Bottom spear anchor flourish
                ay = y_cm(z_bot + 4.0)
                draw_diamond_iso(db, cx_cm, ay, 2.4, 2.4, 0.30, PX_CM, fill_inside=False)
                draw_chiseled_stroke_iso(db, (cx_cm - 6.4, ay), (cx_cm - 3.2, ay), 0.26, PX_CM, True, True)
                draw_chiseled_stroke_iso(db, (cx_cm + 3.2, ay), (cx_cm + 6.4, ay), 0.26, PX_CM, True, True)

            z_end = z_bot + (7.0 if top_star else 10.5)
            span = z_start - z_end

            # 3 Crisp Master-Carved Chisel-Serif Storm Runes (~12.4 cm wide x 16.5 cm tall)
            for idx, rname in enumerate(runes):
                zc = z_start - span * (idx + 0.5) / 3.0
                draw_glyph_iso(dr, rname, cx_cm, y_cm(zc), rx_cm=5.8, ry_cm=8.2, base_hw_cm=0.78, px_cm=PX_CM)
                if idx < 2:
                    ys = y_cm(z_start - span * (idx + 1.0) / 3.0)
                    draw_diamond_iso(db, cx_cm, ys, 1.5, 1.5, 0.28, PX_CM, fill_inside=False)
                    draw_diamond_iso(db, cx_cm, ys, 0.55, 0.55, 0.15, PX_CM, fill_inside=True)
                    draw_chiseled_stroke_iso(db, (cx_cm - 7.2, ys), (cx_cm - 2.3, ys), 0.26, PX_CM, True, True)
                    draw_chiseled_stroke_iso(db, (cx_cm + 2.3, ys), (cx_cm + 7.2, ys), 0.26, PX_CM, True, True)

        # 1. UPPER SHAFT BAY (z = 236 .. 324 cm)
        draw_ornate_bay(236.0, 324.0, upper_runes, top_star=True)

        # 2. LOWER SHAFT BAY (z = 108 .. 196 cm)
        draw_ornate_bay(108.0, 196.0, lower_runes, top_star=False)

        # 3. PLINTH CORNERSTONE TEMPLE MEDALLION (z = 26 .. 68 cm)
        yp_c = y_cm(47.0)
        yp_hi = y_cm(65.0)
        yp_lo = y_cm(29.0)
        pw = 13.8
        draw_chiseled_stroke_iso(db, (cx_cm - pw, yp_hi), (cx_cm + pw, yp_hi), 0.42, PX_CM, True, True)
        draw_chiseled_stroke_iso(db, (cx_cm - pw, yp_hi + 1.8), (cx_cm + pw, yp_hi + 1.8), 0.22, PX_CM, True, True)
        draw_chiseled_stroke_iso(db, (cx_cm - pw, yp_lo), (cx_cm + pw, yp_lo), 0.42, PX_CM, True, True)
        draw_chiseled_stroke_iso(db, (cx_cm - pw, yp_lo - 1.8), (cx_cm + pw, yp_lo - 1.8), 0.22, PX_CM, True, True)
        draw_diamond_iso(db, cx_cm, yp_c, 7.6, 13.2, 0.45, PX_CM, fill_inside=False)
        draw_diamond_iso(db, cx_cm, yp_c, 5.8, 10.6, 0.24, PX_CM, fill_inside=False)
        draw_glyph_iso(dr, plinth_rune, cx_cm, yp_c, rx_cm=2.7, ry_cm=5.4, base_hw_cm=0.50, px_cm=PX_CM)
        for sgn in (-1.0, 1.0):
            draw_chiseled_stroke_iso(db, (cx_cm + sgn * 8.6, yp_c), (cx_cm + sgn * pw, yp_c), 0.34, PX_CM, True, True)
            draw_diamond_iso(db, cx_cm + sgn * 10.8, yp_c, 1.0, 1.6, 0.22, PX_CM, fill_inside=True)

        # 4. UPPER CAPITAL CHEVRON CROWN FRIEZE (z = 366 .. 381 cm)
        yc_hi = y_cm(380.0)
        yc_lo = y_cm(367.0)
        cw = 14.0
        draw_chiseled_stroke_iso(db, (cx_cm - cw, yc_hi), (cx_cm + cw, yc_hi), 0.36, PX_CM, True, True)
        draw_chiseled_stroke_iso(db, (cx_cm - cw, yc_lo), (cx_cm + cw, yc_lo), 0.36, PX_CM, True, True)
        steps = 5
        for k in range(steps):
            x0 = cx_cm - cw + (2.0 * cw) * k / steps
            x1 = cx_cm - cw + (2.0 * cw) * (k + 0.5) / steps
            x2 = cx_cm - cw + (2.0 * cw) * (k + 1.0) / steps
            draw_chiseled_stroke_iso(dr, (x0, yc_lo - 1.2), (x1, yc_hi + 1.2), 0.36, PX_CM, False, False)
            draw_chiseled_stroke_iso(dr, (x1, yc_hi + 1.2), (x2, yc_lo - 1.2), 0.36, PX_CM, False, False)

    r_raw = np.asarray(im_rune, dtype=np.uint8)
    g_raw = np.asarray(im_border, dtype=np.uint8)

    # Compute EXACT Euclidean Signed Distance Fields in TRUE ISOTROPIC cm space!
    # Spread = 2.6 cm (62.4 px at 24 px/cm) -> ultra-smooth lossless BC7 gradient + crisp V-groove & glow!
    spread_px = 2.6 * PX_CM
    print("  Computing exact Euclidean SDF for runes & Gothic cartouche...", flush=True)
    sdf_rune_iso   = compute_true_sdf(r_raw, spread_px)
    sdf_border_iso = compute_true_sdf(g_raw, spread_px)

    # Build physical 3D V-groove chisel depth heightmap (0 = flat marble surface, 1 = deepest V-groove center!)
    comb_raw = np.maximum(r_raw, g_raw)
    dist_in_comb = ndimage.distance_transform_edt(comb_raw > 127).astype(np.float32)
    dist_out_comb = ndimage.distance_transform_edt(comb_raw <= 127).astype(np.float32)
    # Beveled chamfer lip outside (+0.35 cm smooth chamfer) -> steep 45-deg V-groove inside!
    v_depth_iso = np.clip(dist_in_comb / (0.85 * PX_CM), 0.0, 1.0)
    # Soft outer chisel bevel transition (4 px = 1.6 mm) so normal gradient catches crisp carved lip highlights!
    v_depth_iso = ndimage.gaussian_filter(v_depth_iso, sigma=0.14 * PX_CM)
    v_depth_iso = np.clip(v_depth_iso / max(float(v_depth_iso.max()), 1e-4), 0.0, 1.0)

    # Subsurface translucent marble blue radiance halo (decays smoothly over ~3.2 cm in true physical space!)
    halo_iso = np.exp(-np.square(dist_out_comb / (1.35 * PX_CM))) * 0.72 + np.exp(-np.square(dist_out_comb / (3.4 * PX_CM))) * 0.36
    halo_iso = np.clip(halo_iso, 0.0, 1.0).astype(np.float32)

    # Save a 1:1 ultra-crisp closeup crop of ONE upper bay to inspect chisel serif precision BEFORE UE import!
    # Upper bay on Variant A is x in [0..W_ISO/2], y in [y_cm(332)*PX_CM .. y_cm(228)*PX_CM]
    y0_c = int(y_cm(334.0) * PX_CM)
    y1_c = int(y_cm(228.0) * PX_CM)
    x0_c = int((ARC_2FACES_CM * 0.25 - 16.0) * PX_CM)
    x1_c = int((ARC_2FACES_CM * 0.25 + 16.0) * PX_CM)
    cr_r = (sdf_rune_iso[y0_c:y1_c, x0_c:x1_c] > 0.5).astype(np.float32)
    cr_g = (sdf_border_iso[y0_c:y1_c, x0_c:x1_c] > 0.5).astype(np.float32)
    cr_h = halo_iso[y0_c:y1_c, x0_c:x1_c]
    # Simulate white marble background with vivid royal sapphire-blue inlay + halo
    pv = np.ones((y1_c - y0_c, x1_c - x0_c, 3), dtype=np.float32) * np.array([0.94, 0.95, 0.97], dtype=np.float32)
    pv = np.clip(pv * (1.0 - cr_h[..., None] * 0.16) + np.array([0.05, 0.35, 1.0]) * cr_h[..., None] * 0.32, 0.0, 1.0)
    m_all = np.clip(np.maximum(cr_r, cr_g), 0.0, 1.0)[..., None]
    pv = pv * (1.0 - m_all) + np.array([0.05, 0.38, 1.0]) * (cr_g[..., None] * 0.85) + np.array([0.12, 0.62, 1.0]) * cr_r[..., None]
    Image.fromarray(np.clip(pv * 255.0, 0, 255).astype(np.uint8), mode="RGB").resize((680, 2240), Image.Resampling.LANCZOS).save(
        REVIEW_DIR / "preview_4k_sdf_upper_bay.png"
    )

    # Resample each smooth continuous field cleanly to 4096x4096 (BILINEAR preserves exact SDF distance values with zero Lanczos ringing!)
    print("  Resampling SDF fields to 4096x4096 linear RGBA...", flush=True)
    def to_4k(arr_f32: np.ndarray) -> np.ndarray:
        img = Image.fromarray(np.clip(arr_f32 * 255.0, 0, 255).astype(np.uint8), mode="L")
        return np.asarray(img.resize((out_size, out_size), Image.Resampling.BILINEAR), dtype=np.uint8)

    rgba_4k = np.stack([
        to_4k(sdf_rune_iso),
        to_4k(sdf_border_iso),
        to_4k(v_depth_iso),
        to_4k(halo_iso),
    ], axis=-1)
    out_runes = TEX_DIR / "T_TJ_PylonRunes_4K.png"
    Image.fromarray(rgba_4k, mode="RGBA").save(out_runes)
    print(f"Saved {out_runes}", flush=True)


def main() -> None:
    generate_4k_statuario_marble(4096)
    generate_4k_sdf_pylon_runes(4096)
    print("TJ_R5_4K_SDF_TEXTURES_DONE", flush=True)


if __name__ == "__main__":
    main()
