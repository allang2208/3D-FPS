"""Author photorealistic PBR textures for the Bespoke Tailoring Workbench (V1_20261204).
Inventory art is published separately by Tools/TailoringFabrics20261225.

Dual-drive compliant (WORKFLOW.md §4.1):
  - Script: D:/FPS3D/FPSGAME/Tools/TailoringWorkbench/author_tailoring_textures.py
  - Source 2K/1K PBR textures: F:/FPSGAMEData/ArtProduction/SourceAssets/Building/TailoringWorkbench/V1_20261204/Textures/

Material sets (matching Potion Workbench R2 photorealistic Normandy/Atelier contrast):
  1. T_TW_Wood_{BC,ORM,N}        (2048) Aged European oak/walnut planks + oil sheen
  2. T_TW_CuttingMat_{BC,ORM,N}  (2048) Deep slate-green self-healing mat + 5cm grid + chalk dust & blade scores
  3. T_TW_Metal_{BC,ORM,N}       (2048) 2x2 atlas: [0,0] Black japanned cast iron w/ gold pinstripe,
                                                   [0,1] Aged brushed brass w/ engraved ruler ticks,
                                                   [1,0] Forged gunmetal shears steel,
                                                   [1,1] Brushed chrome/nickel handwheel & pins
  4. T_TW_Fabrics_{BC,ORM,N}     (2048) 2x2 atlas: [0,0] Oatmeal linen dress-form w/ black seam tape,
                                                   [0,1] Deep indigo wool twill,
                                                   [1,0] Burgundy velvet/brocade,
                                                   [1,1] Waxed olive canvas + wound thread ridge weave
  5. T_TW_ClothSurface_{BC,ORM,N}(1024) Tileable neutral woven textile for live minigame cloth swatch
"""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Building\TailoringWorkbench\V1_20261204\Textures")
OUT_TEX.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Fast tileable procedural noise & normal-map synthesis (numpy)
# ---------------------------------------------------------------------------
def _tile_noise(size: int, freq: int, rng: np.random.Generator) -> np.ndarray:
    g = rng.random((freq, freq), dtype=np.float32)
    coords = np.linspace(0, freq, size, endpoint=False, dtype=np.float32)
    ix = np.floor(coords).astype(np.int32)
    fx = coords - ix
    sx = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    ix0 = ix % freq
    ix1 = (ix0 + 1) % freq
    row0 = g[ix0][:, ix0] * (1.0 - sx)[None, :] + g[ix0][:, ix1] * sx[None, :]
    row1 = g[ix1][:, ix0] * (1.0 - sx)[None, :] + g[ix1][:, ix1] * sx[None, :]
    return row0 * (1.0 - sx)[:, None] + row1 * sx[:, None]


def fbm(size: int, freqs: list[int], weights: list[float], seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    wsum = 0.0
    for f, w in zip(freqs, weights):
        acc += _tile_noise(size, f, rng) * w
        wsum += w
    return acc / max(wsum, 1e-6)


def aniso_fbm(size: int, fx_list: list[int], fy_list: list[int], weights: list[float], seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    wsum = 0.0
    for fx, fy, w in zip(fx_list, fy_list, weights):
        g = rng.random((fy, fx), dtype=np.float32)
        cx = np.linspace(0, fx, size, endpoint=False, dtype=np.float32)
        cy = np.linspace(0, fy, size, endpoint=False, dtype=np.float32)
        ix = np.floor(cx).astype(np.int32)
        iy = np.floor(cy).astype(np.int32)
        tx = cx - ix
        ty = cy - iy
        sx = tx * tx * tx * (tx * (tx * 6.0 - 15.0) + 10.0)
        sy = ty * ty * ty * (ty * (ty * 6.0 - 15.0) + 10.0)
        ix0, ix1 = ix % fx, (ix + 1) % fx
        iy0, iy1 = iy % fy, (iy + 1) % fy
        r0 = g[iy0][:, ix0] * (1.0 - sx)[None, :] + g[iy0][:, ix1] * sx[None, :]
        r1 = g[iy1][:, ix0] * (1.0 - sx)[None, :] + g[iy1][:, ix1] * sx[None, :]
        acc += (r0 * (1.0 - sy)[:, None] + r1 * sy[:, None]) * w
        wsum += w
    return acc / max(wsum, 1e-6)


def height_to_normal(h: np.ndarray, strength: float = 3.0) -> np.ndarray:
    """Periodic Sobel height->DirectX tangent-space normal map (uint8 RGB)."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * strength
    nx = -dx
    ny = -dy  # DirectX (+Y down)
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv
    ny *= inv
    nz *= inv
    out = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def save_pbr(prefix: str, bc: np.ndarray, ao: np.ndarray, rough: np.ndarray, metal: np.ndarray, height: np.ndarray, normal_strength: float = 3.2):
    bc_u8 = np.clip(bc * 255.0, 0, 255).astype(np.uint8)
    orm_u8 = np.clip(np.stack([ao, rough, metal], axis=-1) * 255.0, 0, 255).astype(np.uint8)
    nrm_u8 = height_to_normal(height, normal_strength)
    Image.fromarray(bc_u8, "RGB").save(OUT_TEX / f"{prefix}_BaseColor.png", compress_level=6)
    Image.fromarray(orm_u8, "RGB").save(OUT_TEX / f"{prefix}_ORM.png", compress_level=6)
    Image.fromarray(nrm_u8, "RGB").save(OUT_TEX / f"{prefix}_Normal.png", compress_level=6)
    print(f"TEX_OK {prefix} {bc_u8.shape[1]}x{bc_u8.shape[0]}", flush=True)


# ---------------------------------------------------------------------------
# 1. Aged European Walnut / Oak Workbench Wood (2048x2048)
# ---------------------------------------------------------------------------
def build_wood():
    S = 2048
    y = np.linspace(0, 1, S, endpoint=False, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, endpoint=False, dtype=np.float32)[None, :]

    warp = fbm(S, [4, 8, 16, 32], [0.45, 0.30, 0.16, 0.09], seed=101)
    rings = np.sin((y * 28.0 + warp * 3.8 + np.sin(x * 2.0 * math.pi) * 0.35) * 2.0 * math.pi) * 0.5 + 0.5
    rings = np.power(rings, 0.72)
    fibers = aniso_fbm(S, [8, 16, 48, 128], [64, 128, 256, 512], [0.25, 0.30, 0.25, 0.20], seed=102)
    pores = aniso_fbm(S, [16, 64], [192, 512], [0.4, 0.6], seed=103)
    pore_mask = np.clip((pores - 0.68) * 3.6, 0.0, 1.0)
    macro_stain = fbm(S, [2, 5, 11], [0.5, 0.3, 0.2], seed=104)

    # Rich warm-dark European walnut matching Potion Workbench R2 / Village shops
    dark = np.array([0.19, 0.125, 0.078], dtype=np.float32)
    mid = np.array([0.33, 0.225, 0.145], dtype=np.float32)
    light = np.array([0.45, 0.32, 0.21], dtype=np.float32)

    t = np.clip(rings * 0.62 + fibers * 0.38, 0.0, 1.0)
    bc = dark * (1.0 - t)[:, :, None] + light * t[:, :, None]
    bc = bc * (0.84 + 0.30 * macro_stain[:, :, None])
    bc *= (1.0 - pore_mask[:, :, None] * 0.36)

    # Subtle tailor's chalk dust wear patches on work wood
    dust = np.clip((fbm(S, [4, 12, 32], [0.5, 0.3, 0.2], seed=105) - 0.64) * 1.4, 0.0, 0.16)
    bc = bc * (1.0 - dust[:, :, None]) + np.array([0.74, 0.72, 0.68], dtype=np.float32) * dust[:, :, None]

    ao = np.clip(0.92 - pore_mask * 0.22 + rings * 0.06, 0.55, 1.0)
    rough = np.clip(0.50 + (1.0 - rings) * 0.16 + pore_mask * 0.18 + dust * 0.45, 0.36, 0.88)
    metal = np.zeros((S, S), dtype=np.float32)
    height = np.clip(0.55 + rings * 0.24 + fibers * 0.14 - pore_mask * 0.32, 0.0, 1.0)
    save_pbr("T_TW_Wood", bc, ao, rough, metal, height, normal_strength=3.6)


# ---------------------------------------------------------------------------
# 2. Deep Slate-Forest Self-Healing Cutting Mat w/ Metric Grid & Chalk Dust (2048)
# ---------------------------------------------------------------------------
def build_cutting_mat():
    S = 2048
    micro = fbm(S, [16, 48, 128, 256], [0.22, 0.28, 0.28, 0.22], seed=201)
    wear = fbm(S, [3, 7, 15], [0.5, 0.3, 0.2], seed=202)
    # Deep matte tailor's slate-emerald so luminous white chalk lines pop sharply
    base_col = np.array([0.115, 0.185, 0.160], dtype=np.float32)
    worn_col = np.array([0.155, 0.225, 0.198], dtype=np.float32)
    bc = base_col * (1.0 - wear[:, :, None]) + worn_col * wear[:, :, None]
    bc *= (0.92 + 0.16 * micro[:, :, None])

    # Subtle tailor's chalk smudges near center of cutting bed
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S
    center_falloff = np.exp(-(((xx - 0.5) * 2.1) ** 2 + ((yy - 0.5) * 2.1) ** 2))
    chalk_noise = fbm(S, [6, 18, 48], [0.45, 0.35, 0.20], seed=203)
    chalk_dust = np.clip((chalk_noise - 0.52) * 0.55, 0.0, 0.16) * center_falloff
    bc = bc * (1.0 - chalk_dust[:, :, None]) + np.array([0.78, 0.80, 0.77], dtype=np.float32) * chalk_dust[:, :, None]

    # Crisp muted tailor's cutting grid (22 x 16 cells across 112x78 cm mat)
    grid_img = Image.new("L", (S, S), 0)
    dr = ImageDraw.Draw(grid_img)
    pad = int(S * 0.035)
    # Outer double border frame
    dr.rectangle([pad, pad, S - pad, S - pad], outline=210, width=5)
    dr.rectangle([pad + 14, pad + 14, S - pad - 14, S - pad - 14], outline=125, width=2)
    cols, rows = 20, 14
    gx0, gx1 = pad + 14, S - pad - 14
    gy0, gy1 = pad + 14, S - pad - 14
    for i in range(1, cols):
        px = int(gx0 + (gx1 - gx0) * i / cols)
        w = 3 if (i % 5 == 0) else 2
        val = 155 if (i % 5 == 0) else 80
        dr.line([(px, gy0), (px, gy1)], fill=val, width=w)
    for j in range(1, rows):
        py = int(gy0 + (gy1 - gy0) * j / rows)
        w = 3 if (j % 5 == 0) else 2
        val = 155 if (j % 5 == 0) else 80
        dr.line([(gx0, py), (gx1, py)], fill=val, width=w)
    # Subtle 45-degree bias guide diagonals across center
    dr.line([(gx0, gy1), (gx0 + (gy1 - gy0), gy0)], fill=65, width=2)
    dr.line([(gx1, gy1), (gx1 - (gy1 - gy0), gy0)], fill=65, width=2)
    # Corner registration crosshairs & tick marks
    for i in range(cols * 2 + 1):
        px = int(gx0 + (gx1 - gx0) * i / (cols * 2))
        tick = 16 if (i % 2 == 0) else 9
        dr.line([(px, pad), (px, pad + tick)], fill=185, width=2)
        dr.line([(px, S - pad - tick), (px, S - pad)], fill=185, width=2)
    for j in range(rows * 2 + 1):
        py = int(gy0 + (gy1 - gy0) * j / (rows * 2))
        tick = 16 if (j % 2 == 0) else 9
        dr.line([(pad, py), (pad + tick, py)], fill=185, width=2)
        dr.line([(S - pad - tick, py), (S - pad, py)], fill=185, width=2)
    grid_mask = np.asarray(grid_img, dtype=np.float32) / 255.0

    # Faint rotary-cutter / shears micro-score grooves near center
    score_img = Image.new("L", (S, S), 0)
    sdr = ImageDraw.Draw(score_img)
    rng = np.random.default_rng(204)
    for _ in range(95):
        cx = rng.uniform(0.18, 0.82) * S
        cy = rng.uniform(0.18, 0.82) * S
        ang = rng.uniform(0, math.pi)
        ln = rng.uniform(45, 220)
        x0, y0 = cx - math.cos(ang) * ln * 0.5, cy - math.sin(ang) * ln * 0.5
        x1, y1 = cx + math.cos(ang) * ln * 0.5, cy + math.sin(ang) * ln * 0.5
        sdr.line([(x0, y0), (x1, y1)], fill=int(rng.integers(70, 175)), width=1)
    scores = np.asarray(score_img.filter(ImageFilter.GaussianBlur(0.5)), dtype=np.float32) / 255.0

    # Print muted warm-ivory grid ink (low contrast vs bright white active chalk!)
    ink = np.array([0.46, 0.54, 0.49], dtype=np.float32)
    bc = bc * (1.0 - grid_mask[:, :, None] * 0.52) + ink * (grid_mask[:, :, None] * 0.52)
    bc *= (1.0 - scores[:, :, None] * 0.14)

    ao = np.clip(0.95 - scores * 0.18 - micro * 0.05, 0.65, 1.0)
    rough = np.clip(0.76 + micro * 0.10 + chalk_dust * 0.14 - grid_mask * 0.08, 0.58, 0.94)
    metal = np.zeros((S, S), dtype=np.float32)
    height = np.clip(0.52 + micro * 0.12 - scores * 0.30 + grid_mask * 0.04, 0.0, 1.0)
    save_pbr("T_TW_CuttingMat", bc, ao, rough, metal, height, normal_strength=2.2)


# ---------------------------------------------------------------------------
# 3. 2x2 Tailor Metal Atlas (2048x2048):
#    [0,0] Black Japanned Cast Iron + antique gold filigree pinstripe (Sewing machine & tripod)
#    [0,1] Aged Brushed Brass + engraved metric ruler ticks (Ruler bars, shears handles, lamp)
#    [1,0] Forged Gunmetal Tool Steel (Shears blades, drawer handles, iron fittings)
#    [1,1] Turned Brushed Chrome/Nickel (Sewing handwheel, needle bar, pin heads)
# ---------------------------------------------------------------------------
def build_metal_atlas():
    S = 2048
    H = S // 2
    bc = np.zeros((S, S, 3), dtype=np.float32)
    ao = np.ones((S, S), dtype=np.float32)
    rough = np.full((S, S), 0.35, dtype=np.float32)
    metal = np.full((S, S), 0.90, dtype=np.float32)
    height = np.full((S, S), 0.5, dtype=np.float32)

    # [0,0] Black Japanned Cast Iron w/ gold scroll filigree bands
    n0 = fbm(H, [8, 24, 64, 160], [0.3, 0.3, 0.25, 0.15], seed=301)
    c0 = np.array([0.075, 0.078, 0.084], dtype=np.float32) * (0.82 + 0.36 * n0[:, :, None])
    fil_img = Image.new("L", (H, H), 0)
    fdr = ImageDraw.Draw(fil_img)
    for y_band in (120, H - 120):
        fdr.line([(40, y_band), (H - 40, y_band)], fill=230, width=4)
        fdr.line([(40, y_band + 14), (H - 40, y_band + 14)], fill=165, width=2)
        for px in range(80, H - 80, 64):
            fdr.ellipse([px - 10, y_band - 22, px + 10, y_band - 6], outline=210, width=2)
    fil = np.asarray(fil_img, dtype=np.float32) / 255.0
    gold = np.array([0.66, 0.50, 0.21], dtype=np.float32)
    bc[:H, :H] = c0 * (1.0 - fil[:, :, None]) + gold * fil[:, :, None]
    ao[:H, :H] = 0.88 + 0.12 * n0
    rough[:H, :H] = np.clip(0.28 + n0 * 0.16 - fil * 0.06, 0.18, 0.52)
    metal[:H, :H] = np.clip(0.55 + fil * 0.40, 0.5, 0.96)
    height[:H, :H] = 0.50 + n0 * 0.18 + fil * 0.12

    # [0,1] Aged Brushed Brass w/ engraved ruler scale ticks along top/bottom
    b_aniso = aniso_fbm(H, [64, 192], [8, 24], [0.55, 0.45], seed=302)
    b_patina = fbm(H, [4, 12, 32], [0.45, 0.35, 0.20], seed=303)
    brass_hi = np.array([0.68, 0.53, 0.26], dtype=np.float32)
    brass_lo = np.array([0.42, 0.31, 0.14], dtype=np.float32)
    c1 = brass_lo * (1.0 - b_patina[:, :, None]) + brass_hi * b_patina[:, :, None]
    c1 *= (0.90 + 0.20 * b_aniso[:, :, None])
    ruler_img = Image.new("L", (H, H), 0)
    rdr = ImageDraw.Draw(ruler_img)
    for i in range(64):
        px = int(i * H / 64.0)
        ln = 74 if (i % 10 == 0) else (48 if (i % 5 == 0) else 28)
        w = 4 if (i % 10 == 0) else 2
        rdr.line([(px, 0), (px, ln)], fill=235, width=w)
        rdr.line([(px, H - ln), (px, H)], fill=235, width=w)
    ticks = np.asarray(ruler_img, dtype=np.float32) / 255.0
    bc[:H, H:] = c1 * (1.0 - ticks[:, :, None] * 0.72)
    ao[:H, H:] = np.clip(0.92 - ticks * 0.35, 0.5, 1.0)
    rough[:H, H:] = np.clip(0.30 + (1.0 - b_patina) * 0.22 + ticks * 0.35, 0.22, 0.78)
    metal[:H, H:] = np.clip(0.93 - ticks * 0.55, 0.3, 0.96)
    height[:H, H:] = 0.54 + b_aniso * 0.12 - ticks * 0.34

    # [1,0] Forged Gunmetal Tool Steel (Shears blades & handles)
    s_aniso = aniso_fbm(H, [96, 256], [12, 32], [0.5, 0.5], seed=304)
    s_var = fbm(H, [6, 18], [0.55, 0.45], seed=305)
    steel = np.array([0.36, 0.38, 0.40], dtype=np.float32) * (0.76 + 0.40 * s_var[:, :, None])
    steel *= (0.90 + 0.20 * s_aniso[:, :, None])
    bc[H:, :H] = steel
    ao[H:, :H] = 0.86 + 0.14 * s_var
    rough[H:, :H] = np.clip(0.28 + (1.0 - s_var) * 0.20 + s_aniso * 0.08, 0.20, 0.58)
    metal[H:, :H] = 0.94
    height[H:, :H] = 0.50 + s_aniso * 0.16 + s_var * 0.12

    # [1,1] Turned Brushed Nickel / Chrome (Sewing machine handwheel & pins)
    k_aniso = aniso_fbm(H, [12, 32], [128, 256], [0.5, 0.5], seed=306)
    chrome = np.array([0.74, 0.75, 0.76], dtype=np.float32) * (0.88 + 0.20 * k_aniso[:, :, None])
    bc[H:, H:] = chrome
    ao[H:, H:] = 0.95
    rough[H:, H:] = np.clip(0.18 + k_aniso * 0.12, 0.14, 0.34)
    metal[H:, H:] = 0.97
    height[H:, H:] = 0.50 + k_aniso * 0.10

    save_pbr("T_TW_Metal", bc, ao, rough, metal, height, normal_strength=2.8)


# ---------------------------------------------------------------------------
# 4. 2x2 Tailor Fabrics & Thread Atlas (2048x2048):
#    [0,0] Unbleached Oatmeal Dress-Form Linen w/ woven twill + black seam guide lines
#    [0,1] Deep Indigo Wool Suiting (bolts & cloth drape)
#    [1,0] Rich Burgundy Velvet / Pincushion & brocade bolt
#    [1,1] Horizontal Wound Thread / Waxed Olive Canvas
# ---------------------------------------------------------------------------
def _woven_pattern(size: int, pitch: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    warp = np.sin(xx * 2.0 * math.pi / pitch)
    weft = np.sin(yy * 2.0 * math.pi / pitch)
    checker = np.sin((xx + yy) * math.pi / pitch)
    weave = 0.5 + 0.25 * (warp * (checker >= 0) + weft * (checker < 0))
    fuzz = fbm(size, [16, 48, 128], [0.35, 0.35, 0.30], seed=seed)
    return np.clip(weave * 0.65 + fuzz * 0.35, 0.0, 1.0), fuzz


def build_fabrics_atlas():
    S = 2048
    H = S // 2
    bc = np.zeros((S, S, 3), dtype=np.float32)
    ao = np.ones((S, S), dtype=np.float32)
    rough = np.full((S, S), 0.85, dtype=np.float32)
    metal = np.zeros((S, S), dtype=np.float32)
    height = np.full((S, S), 0.5, dtype=np.float32)

    # [0,0] Oatmeal Dress-Form Linen + crisp black twill seam tapes
    w0, f0 = _woven_pattern(H, 6.0, seed=401)
    linen = np.array([0.66, 0.60, 0.49], dtype=np.float32) * (0.84 + 0.28 * w0[:, :, None])
    tape_img = Image.new("L", (H, H), 0)
    tdr = ImageDraw.Draw(tape_img)
    # Princess seam vertical lines + waist/bust horizontal seam tape
    for px in (H // 4, H // 2, (3 * H) // 4):
        tdr.line([(px, 0), (px, H)], fill=230, width=7)
    for py in (int(H * 0.34), int(H * 0.62)):
        tdr.line([(0, py), (H, py)], fill=235, width=9)
    tape = np.asarray(tape_img, dtype=np.float32) / 255.0
    bc[:H, :H] = linen * (1.0 - tape[:, :, None]) + np.array([0.09, 0.09, 0.10], dtype=np.float32) * tape[:, :, None]
    ao[:H, :H] = np.clip(0.84 + 0.16 * w0 - tape * 0.08, 0.6, 1.0)
    rough[:H, :H] = np.clip(0.84 + (1.0 - w0) * 0.10, 0.72, 0.96)
    height[:H, :H] = 0.48 + w0 * 0.24 + tape * 0.16

    # [0,1] Deep Indigo Wool Suiting
    w1, f1 = _woven_pattern(H, 5.0, seed=402)
    wool = np.array([0.14, 0.19, 0.29], dtype=np.float32) * (0.78 + 0.40 * w1[:, :, None])
    bc[:H, H:] = wool
    ao[:H, H:] = 0.82 + 0.18 * w1
    rough[:H, H:] = np.clip(0.86 + (1.0 - f1) * 0.10, 0.76, 0.97)
    height[:H, H:] = 0.46 + w1 * 0.28

    # [1,0] Burgundy Velvet / Brocade (Pincushion & luxury cloth bolt)
    w2, f2 = _woven_pattern(H, 4.5, seed=403)
    velvet = np.array([0.39, 0.095, 0.125], dtype=np.float32) * (0.76 + 0.44 * f2[:, :, None])
    bc[H:, :H] = velvet
    ao[H:, :H] = 0.80 + 0.20 * f2
    rough[H:, :H] = np.clip(0.82 + (1.0 - w2) * 0.12, 0.72, 0.95)
    height[H:, :H] = 0.48 + w2 * 0.22 + f2 * 0.12

    # [1,1] Horizontal Wound Thread Ridges / Heavy Waxed Canvas
    yy = np.linspace(0, 1, H, endpoint=False, dtype=np.float32)[:, None]
    ridge = np.sin(yy * 140.0 * 2.0 * math.pi) * 0.5 + 0.5
    t_var = aniso_fbm(H, [32, 96], [8, 24], [0.5, 0.5], seed=404)
    # Neutral warm-light base so vertex color tints spools into 12 vibrant thread colors!
    bc[H:, H:] = np.array([0.78, 0.75, 0.70], dtype=np.float32) * (0.78 + 0.28 * ridge[:, :, None]) * (0.90 + 0.18 * t_var[:, :, None])
    ao[H:, H:] = 0.78 + 0.22 * ridge
    rough[H:, H:] = np.clip(0.62 + (1.0 - ridge) * 0.24, 0.48, 0.90)
    height[H:, H:] = 0.35 + ridge * 0.50 + t_var * 0.10

    save_pbr("T_TW_Fabrics", bc, ao, rough, metal, height, normal_strength=3.4)


# ---------------------------------------------------------------------------
# 5. Live Minigame Tileable Neutral Cloth Sheet (1024x1024)
# ---------------------------------------------------------------------------
def build_cloth_surface():
    S = 1024
    w, f = _woven_pattern(S, 5.0, seed=501)
    # Neutral high-detail grey-ivory cloth so Material Instance ClothTint tints cleanly
    bc = np.repeat((0.76 + 0.20 * w)[:, :, None], 3, axis=-1)
    ao = 0.84 + 0.16 * w
    rough = np.clip(0.84 + (1.0 - w) * 0.10, 0.74, 0.96)
    metal = np.zeros((S, S), dtype=np.float32)
    height = 0.42 + w * 0.38 + f * 0.14
    save_pbr("T_TW_ClothSurface", bc, ao, rough, metal, height, normal_strength=3.0)


# ---------------------------------------------------------------------------
# 5b. Atelier Accents Atlas (1024x1024):
#     Top-left  [0,0]: Dark emerald banker's enamel lampshade
#     Top-right [0,1]: Cream-yellow tailor's measuring tape w/ metric ticks
#     Bot-left  [1,0]: White & sky-blue tailor's chalk wedges
#     Bot-right [1,1]: 8-band silk thread spool palette (wound horizontal ridges)
# ---------------------------------------------------------------------------
def build_accents_atlas():
    S = 1024
    H = S // 2
    bc = np.zeros((S, S, 3), dtype=np.float32)
    ao = np.ones((S, S), dtype=np.float32)
    rough = np.full((S, S), 0.50, dtype=np.float32)
    metal = np.zeros((S, S), dtype=np.float32)
    height = np.full((S, S), 0.5, dtype=np.float32)

    # [0,0] Dark emerald enameled banker's shade
    n0 = fbm(H, [6, 18, 48], [0.5, 0.3, 0.2], seed=601)
    bc[:H, :H] = np.array([0.055, 0.21, 0.135], dtype=np.float32) * (0.88 + 0.24 * n0[:, :, None])
    rough[:H, :H] = np.clip(0.20 + n0 * 0.12, 0.14, 0.36)
    metal[:H, :H] = 0.08
    height[:H, :H] = 0.50 + n0 * 0.06

    # [0,1] Yellowed ivory cloth measuring tape w/ black metric scale ticks
    t_n = fbm(H, [12, 36], [0.5, 0.5], seed=602)
    tape_col = np.array([0.78, 0.69, 0.42], dtype=np.float32) * (0.90 + 0.18 * t_n[:, :, None])
    t_img = Image.new("L", (H, H), 0)
    tdr = ImageDraw.Draw(t_img)
    for i in range(48):
        px = int(i * H / 48.0)
        ln = 80 if (i % 5 == 0) else 44
        tdr.line([(px, 0), (px, ln)], fill=240, width=3)
        tdr.line([(px, H - ln), (px, H)], fill=240, width=3)
    tm = np.asarray(t_img, dtype=np.float32) / 255.0
    bc[:H, H:] = tape_col * (1.0 - tm[:, :, None] * 0.85)
    rough[:H, H:] = 0.72 + t_n * 0.12
    height[:H, H:] = 0.50 + t_n * 0.10

    # [1,0] Left half white tailor's chalk, right half powder-blue tailor's chalk
    cn = fbm(H, [16, 48, 128], [0.35, 0.35, 0.30], seed=603)
    c_white = np.array([0.88, 0.87, 0.84], dtype=np.float32) * (0.90 + 0.14 * cn[:, :, None])
    c_blue = np.array([0.52, 0.68, 0.80], dtype=np.float32) * (0.88 + 0.18 * cn[:, :, None])
    bc[H:, :H // 2] = c_white[:, :H // 2]
    bc[H:, H // 2:H] = c_blue[:, H // 2:]
    rough[H:, :H] = 0.92 + cn * 0.06
    height[H:, :H] = 0.46 + cn * 0.24

    # [1,1] 8 horizontal silk-thread color bands (U-indexed) w/ fine horizontal wound ridges
    palette = [
        (0.62, 0.14, 0.16),  # Crimson
        (0.76, 0.58, 0.20),  # Antique Gold
        (0.16, 0.30, 0.56),  # Cobalt Blue
        (0.16, 0.42, 0.28),  # Forest Emerald
        (0.42, 0.20, 0.48),  # Royal Plum
        (0.82, 0.78, 0.68),  # Natural Ivory
        (0.18, 0.44, 0.48),  # Atelier Teal
        (0.22, 0.23, 0.26),  # Slate Charcoal
    ]
    yy = np.linspace(0, 1, H, endpoint=False, dtype=np.float32)[:, None]
    ridge = np.sin(yy * 96.0 * 2.0 * math.pi) * 0.5 + 0.5
    band_w = H // len(palette)
    for idx, col in enumerate(palette):
        x0 = idx * band_w
        x1 = H if idx == len(palette) - 1 else (idx + 1) * band_w
        c_arr = np.array(col, dtype=np.float32)[None, None, :] * (0.76 + 0.32 * ridge[:, :, None])
        bc[H:, H + x0:H + x1] = c_arr
    ao[H:, H:] = 0.78 + 0.22 * ridge
    rough[H:, H:] = 0.56 + (1.0 - ridge) * 0.24
    height[H:, H:] = 0.34 + ridge * 0.52

    save_pbr("T_TW_Accents", bc, ao, rough, metal, height, normal_strength=2.8)


if __name__ == "__main__":
    build_wood()
    build_cutting_mat()
    build_metal_atlas()
    build_fabrics_atlas()
    build_cloth_surface()
    build_accents_atlas()
    print("ALL_TAILORING_TEXTURES_OK")
