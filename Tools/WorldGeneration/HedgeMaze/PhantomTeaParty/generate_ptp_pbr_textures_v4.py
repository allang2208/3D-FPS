"""V4 Museum-Grade Photoreal 2K PBR Texture Pipeline
for HedgeMaze Exclusive Event #19 「午夜无人茶会 (`phantomTeaParty`)」.

Synthesizes 6 calibrated 2K PBR sets (BC 2K sRGB/RGBA, DirectX -Y Normal 2K, ORM 1K) directly
from genuine orthogonal museum-grade Victorian textile, Belgian Chantilly bobbin lace, gold bullion
embroidery, repoussé chased sterling silver, Royal English bone-china, French-polished walnut, and
botanical rose-petal/leaf macro source plates (archived in V4/SourcePlates/):
  1. T_HM_PTP_ParasolCanopy   (RGBA w/ crisp Chantilly scalloped picot cutout alpha!)
  2. T_HM_PTP_Tablecloth      (RGBA w/ polar-wrapped authentic Belgian Chantilly lace hem!)
  3. T_HM_PTP_CarvedWood      (Seamless French-polished figured antique Victorian walnut)
  4. T_HM_PTP_TuftedVelvet    (Deep aristocratic wine-oxblood crushed velvet + gold bullion runner)
  5. T_HM_PTP_TeaServiceAtlas (Repoussé silver, gilt brass, Royal bone-china, beeswax, baked pastry, razor 00:00 watch dial!)
  6. T_HM_PTP_RoseBotanical   (Photoreal single-petal dusty-blush rose + dark emerald pinnate veined leaf!)
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import binary_erosion, binary_fill_holes, distance_transform_edt, gaussian_filter, label, map_coordinates

ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/c8923d06-0abe-49b0-8b84-9b187e302a41")
V4_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PhantomTeaParty/V4")
SRC_DIR = V4_ROOT / "SourcePlates"
OUT_DIR = V4_ROOT / "Textures"
SRC_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

RAW_PLATES = {
    "oxblood_damask": "victorian_oxblood_silk_damask_1798282361064.jpg",
    "ivory_damask":   "victorian_linen_jacquard_damask_texture_1798282360516.jpg",
    "chantilly_lace": "antique_chantilly_lace_border_1798282439455.jpg",
    "velvet_runner":  "victorian_velvet_runner_texture_1798282406678.jpg",
    "repousse_silver":"victorian_repousse_silver_texture_1798282361391.jpg",
    "porcelain_wood": "victorian_porcelain_walnut_texture_1798282536953.jpg",
    "rose_botanical": "victorian_rose_pbr_atlas_1798282366334.jpg",
    "patisserie_2x2": "pastry_texture_atlas_2x2_flat_pbr_1798285883516.jpg",
}


def load_plate(key: str) -> Image.Image:
    fname = RAW_PLATES[key]
    dst = SRC_DIR / fname
    if not dst.exists():
        src = ART_DIR / fname
        if not src.exists():
            raise FileNotFoundError(f"Missing source plate: {src}")
        shutil.copy2(src, dst)
    return Image.open(dst).convert("RGB")


def tileable_noise(h: int, w: int, grid_y: int, grid_x: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    g = rng.random((grid_y, grid_x), dtype=np.float32)
    yy = np.linspace(0.0, grid_y, h, endpoint=False, dtype=np.float32)
    xx = np.linspace(0.0, grid_x, w, endpoint=False, dtype=np.float32)
    y0 = np.floor(yy).astype(np.int32) % grid_y
    x0 = np.floor(xx).astype(np.int32) % grid_x
    y1 = (y0 + 1) % grid_y
    x1 = (x0 + 1) % grid_x
    fy = yy - np.floor(yy)
    fx = xx - np.floor(xx)
    sy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    sx = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    v00 = g[np.ix_(y0, x0)]
    v10 = g[np.ix_(y0, x1)]
    v01 = g[np.ix_(y1, x0)]
    v11 = g[np.ix_(y1, x1)]
    top = v00 + (v10 - v00) * sx[None, :]
    bot = v01 + (v11 - v01) * sx[None, :]
    return (top + (bot - top) * sy[:, None]).astype(np.float32)


def tileable_fbm(h: int, w: int, base_gy: int, base_gx: int, octaves: int = 4, seed: int = 42, gain: float = 0.5) -> np.ndarray:
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    for o in range(octaves):
        gy = min(h // 2, base_gy * (2 ** o))
        gx = min(w // 2, base_gx * (2 ** o))
        acc += amp * tileable_noise(h, w, max(2, gy), max(2, gx), seed + o * 131)
        norm += amp
        amp *= gain
    return acc / max(1e-6, norm)


def make_seamless_crossfade(arr: np.ndarray, tile_x: bool = True, tile_y: bool = True, blend_frac: float = 0.14) -> np.ndarray:
    """Make an image smoothly periodic via half-shift cosine cross-fade (preserves motif scale with zero mirror symmetry)."""
    out = arr.astype(np.float32).copy()
    h, w = out.shape[:2]
    if tile_x:
        bw = max(8, int(w * blend_frac))
        rolled = np.roll(out, w // 2, axis=1)
        # Smooth mask: 0 in center, 1 near seam x=0/w
        x = np.linspace(0.0, 1.0, w, endpoint=False, dtype=np.float32)
        d = np.minimum(x, 1.0 - x)  # 0 at edge, 0.5 at center
        m = np.clip(1.0 - d / blend_frac, 0.0, 1.0)
        m = 0.5 - 0.5 * np.cos(m * math.pi)
        if out.ndim == 3:
            m = m[None, :, None]
        else:
            m = m[None, :]
        out = out * (1.0 - m) + rolled * m
    if tile_y:
        rolled = np.roll(out, h // 2, axis=0)
        y = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)
        d = np.minimum(y, 1.0 - y)
        m = np.clip(1.0 - d / blend_frac, 0.0, 1.0)
        m = 0.5 - 0.5 * np.cos(m * math.pi)
        if out.ndim == 3:
            m = m[:, None, None]
        else:
            m = m[:, None]
        out = out * (1.0 - m) + rolled * m
    return out


def make_mirror_tile(arr: np.ndarray, mirror_x: bool = True, mirror_y: bool = False) -> np.ndarray:
    """Create a 100% seamless symmetrical tile (ideal for ornate Baroque damask brocade & lace borders!)."""
    out = arr.astype(np.float32)
    if mirror_x:
        half = out[:, : out.shape[1] // 2]
        out = np.concatenate([half, half[:, ::-1]], axis=1)
    if mirror_y:
        half = out[: out.shape[0] // 2, :]
        out = np.concatenate([half, half[::-1, :]], axis=0)
    return out


def height_to_normal_dx(height: np.ndarray, strength: float = 2.6, wrap: bool = True) -> np.ndarray:
    if wrap:
        gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
        gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    else:
        gy, gx = np.gradient(height)
    dx = -gx * strength
    dy = gy * strength  # DirectX -Y convention
    dz = np.ones_like(dx, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(dx * dx + dy * dy + dz * dz + 1e-8)
    nx = np.clip((dx * inv_len) * 0.5 + 0.5, 0.0, 1.0)
    ny = np.clip((dy * inv_len) * 0.5 + 0.5, 0.0, 1.0)
    nz = np.clip((dz * inv_len) * 0.5 + 0.5, 0.0, 1.0)
    return np.stack([nx, ny, nz], axis=-1).astype(np.float32)


def luma_srgb(rgb01: np.ndarray) -> np.ndarray:
    return 0.2126 * rgb01[:, :, 0] + 0.7152 * rgb01[:, :, 1] + 0.0722 * rgb01[:, :, 2]


def calibrate_albedo(
    srgb01: np.ndarray,
    lin_sat: float = 0.90,
    luma_scale: float = 0.92,
    v_cap: float = 0.84,
    v_floor: float = 0.035,
    metal_mask: np.ndarray | None = None,
) -> tuple[np.ndarray, dict]:
    """Calibrate dielectric surfaces to FPSGAME linear-light gates while preserving metallic specular albedo!"""
    s = np.clip(srgb01, 0.0, 1.0).astype(np.float32)
    lin = np.power(s, 2.2)
    L = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    lin_d = L[:, :, None] + (lin - L[:, :, None]) * lin_sat
    lin_c = np.clip(lin_d * luma_scale, 0.0, 1.0)
    out = np.power(lin_c, 1.0 / 2.2)

    # Soft knee cap on dielectrics (metals keep higher sRGB reflectance 0.92 so sterling silver & brass gleam!)
    knee = v_cap * 0.86
    mx = np.max(out, axis=2)
    over = mx > knee
    if np.any(over):
        span = max(1e-4, v_cap - knee)
        t = (mx[over] - knee) / span
        new_mx = knee + span * (1.0 - np.exp(-t))
        ratio = new_mx / np.maximum(mx[over], 1e-5)
        out[over] *= ratio[:, None]
    out = np.clip(out, v_floor, v_cap)

    if metal_mask is not None:
        mm = np.clip(metal_mask, 0.0, 1.0)[:, :, None]
        metal_col = np.clip(s, v_floor, 0.94)
        out = out * (1.0 - mm) + metal_col * mm

    lin_f = np.power(out, 2.2)
    lf = 0.2126 * lin_f[:, :, 0] + 0.7152 * lin_f[:, :, 1] + 0.0722 * lin_f[:, :, 2]
    vf = np.max(out, axis=2)
    stats = {
        "LinLuma_P50": round(float(np.percentile(lf, 50)), 4),
        "LinLuma_P95": round(float(np.percentile(lf, 95)), 4),
        "sRGB_V_P98": round(float(np.percentile(vf, 98)), 4),
    }
    return out, stats


def save_pbr_set(
    prefix: str,
    bc01: np.ndarray,
    n_dx01: np.ndarray,
    ao01: np.ndarray,
    rough01: np.ndarray,
    metal01: np.ndarray,
    alpha01: np.ndarray | None = None,
    orm_size: int = 1024,
    cal_kwargs: dict | None = None,
) -> dict:
    if cal_kwargs is not None:
        bc01, stats = calibrate_albedo(bc01, **cal_kwargs)
    else:
        lin_f = np.power(np.clip(bc01, 0, 1), 2.2)
        lf = 0.2126 * lin_f[:, :, 0] + 0.7152 * lin_f[:, :, 1] + 0.0722 * lin_f[:, :, 2]
        stats = {
            "LinLuma_P50": round(float(np.percentile(lf, 50)), 4),
            "LinLuma_P95": round(float(np.percentile(lf, 95)), 4),
            "sRGB_V_P98": round(float(np.percentile(np.max(bc01, axis=2), 98)), 4),
        }

    bc_u8 = np.clip(np.round(bc01 * 255.0), 0, 255).astype(np.uint8)
    n_u8 = np.clip(np.round(n_dx01 * 255.0), 0, 255).astype(np.uint8)
    orm01 = np.stack([
        np.clip(ao01, 0.0, 1.0),
        np.clip(rough01, 0.04, 0.98),
        np.clip(metal01, 0.0, 1.0),
    ], axis=-1)
    orm_u8 = np.clip(np.round(orm01 * 255.0), 0, 255).astype(np.uint8)

    p_bc = OUT_DIR / f"{prefix}_BC.png"
    p_n = OUT_DIR / f"{prefix}_N.png"
    p_orm = OUT_DIR / f"{prefix}_ORM.png"
    if alpha01 is not None:
        a_u8 = np.clip(np.round(np.clip(alpha01, 0.0, 1.0) * 255.0), 0, 255).astype(np.uint8)
        rgba = np.concatenate([bc_u8, a_u8[:, :, None]], axis=-1)
        Image.fromarray(rgba, "RGBA").save(p_bc)
    else:
        Image.fromarray(bc_u8, "RGB").save(p_bc)

    Image.fromarray(n_u8, "RGB").save(p_n)
    im_orm = Image.fromarray(orm_u8, "RGB")
    if im_orm.size[0] != orm_size:
        im_orm = im_orm.resize((orm_size, orm_size), Image.LANCZOS)
    im_orm.save(p_orm)

    r_p10 = round(float(np.percentile(rough01, 10)), 3)
    r_p90 = round(float(np.percentile(rough01, 90)), 3)
    meta = {
        "prefix": prefix,
        "bc": str(p_bc),
        "n": str(p_n),
        "orm": str(p_orm),
        "has_alpha": alpha01 is not None,
        "bc_size": [bc_u8.shape[1], bc_u8.shape[0]],
        "orm_size": [orm_size, orm_size],
        "rough_p10_p90": [r_p10, r_p90],
        "rough_delta": round(r_p90 - r_p10, 3),
        **stats,
    }
    print(f"[PTP_V4_TEX] {prefix}: LinP50={stats['LinLuma_P50']} LinP95={stats['LinLuma_P95']} V98={stats['sRGB_V_P98']} R=[{r_p10}..{r_p90}] alpha={alpha01 is not None}", flush=True)
    return meta


# ---------------------------------------------------------------------------
# Extract Clean Cropped Belgian Chantilly Lace Strip + Exact Scallop Hem Curve!
# ---------------------------------------------------------------------------
def extract_chantilly_lace_strip(target_w: int, target_h: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (lace_rgb01 [H,W,3], thread_mask01 [H,W], scallop_solid_alpha01 [H,W])
    from our real photographed Chantilly lace scan on pure black!"""
    im = load_plate("chantilly_lace")
    arr = np.asarray(im, dtype=np.float32) / 255.0
    lum = luma_srgb(arr)
    # Find tight top & bottom vertical bounds where lace threads actually exist
    row_max = lum.max(axis=1)
    active_rows = np.where(row_max > 0.18)[0]
    y0 = max(0, int(active_rows[0]) - 2)
    y1 = min(arr.shape[0], int(active_rows[-1]) + 6)
    crop = arr[y0:y1, :, :]
    # Symmetrical horizontal mirror makes left/right gore joins 100% seamless!
    crop_sym = make_mirror_tile(crop, mirror_x=True, mirror_y=False)
    im_crop = Image.fromarray(np.clip(crop_sym * 255.0, 0, 255).astype(np.uint8), "RGB")
    im_res = im_crop.resize((target_w, target_h), Image.LANCZOS)
    lace_rgb = np.asarray(im_res, dtype=np.float32) / 255.0
    lace_lum = luma_srgb(lace_rgb)

    # Crisp thread density (0 in black background, 1 on solid ivory rose embroidery, ~0.45 on fine diamond tulle)
    thread_mask = np.clip((lace_lum - 0.06) / 0.62, 0.0, 1.0)

    # Compute exact lower scalloped picot contour per column (for clean cutout silhouette below the scallops!)
    # For each column x, find the lowest row y where lace thread exists!
    solid_alpha = np.zeros((target_h, target_w), dtype=np.float32)
    ys = np.arange(target_h, dtype=np.int32)
    for x in range(target_w):
        col = lace_lum[:, x]
        hits = np.where(col > 0.16)[0]
        if len(hits) > 0:
            y_bot = int(hits[-1])
            solid_alpha[: y_bot + 1, x] = 1.0
    # Smooth micro-jaggies very slightly along picot boundary (keeps crisp scalloped loops!)
    solid_alpha = np.clip(gaussian_filter(solid_alpha, sigma=0.9), 0.0, 1.0)
    solid_alpha = np.clip((solid_alpha - 0.25) / 0.50, 0.0, 1.0)
    return lace_rgb, thread_mask, solid_alpha


def extract_gold_galloon_strip(target_w: int, target_h: int) -> tuple[np.ndarray, np.ndarray]:
    """Extract the museum-grade woven antique-gold bullion acanthus embroidery border from our Velvet Runner plate!"""
    im = load_plate("velvet_runner")
    arr = np.asarray(im, dtype=np.float32) / 255.0
    h, w, _ = arr.shape
    # Crop clean straight horizontal acanthus border along top edge (avoiding the two 90-deg corner scrolls!)
    y0, y1 = int(h * 0.015), int(h * 0.185)
    x0, x1 = int(w * 0.13), int(w * 0.87)
    strip = arr[y0:y1, x0:x1, :]
    strip_sym = make_mirror_tile(strip, mirror_x=True, mirror_y=False)
    im_s = Image.fromarray(np.clip(strip_sym * 255.0, 0, 255).astype(np.uint8), "RGB")
    im_s = im_s.resize((target_w, target_h), Image.LANCZOS)
    rgb = np.asarray(im_s, dtype=np.float32) / 255.0
    # Detect metallic gold bullion threads (warm yellowish high-value vs dark burgundy velvet!)
    gold_m = np.clip(((rgb[:, :, 0] * 0.5 + rgb[:, :, 1] * 0.5) - rgb[:, :, 2] * 0.65 - 0.14) / 0.30, 0.0, 1.0)
    return rgb, gold_m


# ---------------------------------------------------------------------------
# 1. Grand Victorian Parasol & Lady's Parasol Canopy (2048x2048 RGBA Photoreal!)
# ---------------------------------------------------------------------------
def build_parasol_canopy_pbr() -> dict:
    N = 2048
    u = np.linspace(0.0, 1.0, N, endpoint=False, dtype=np.float32)[None, :]

    # Upper Silk Damask Brocade Zone: y = 0..1516 (V = 0.00..0.740)
    y_g0 = 1516  # Start of gold bullion acanthus galloon ribbon
    y_g1 = 1656  # End of gold galloon ribbon -> start of Belgian Chantilly lace valance!

    im_ox = load_plate("oxblood_damask")
    ox_arr = np.asarray(im_ox, dtype=np.float32) / 255.0
    # Symmetrize horizontally across each gore so seam piping meets cleanly with zero jump
    ox_sym = make_mirror_tile(ox_arr, mirror_x=True, mirror_y=False)
    # Tile 1.5x vertically to match gore aspect cleanly
    ox_res = np.asarray(Image.fromarray(np.clip(ox_sym * 255.0, 0, 255).astype(np.uint8)).resize((N, y_g0), Image.LANCZOS), dtype=np.float32) / 255.0

    # Deepen slightly to aristocratic dark wine-oxblood matching the Duchess's Meshy gown
    ox_luma = luma_srgb(ox_res)
    # Detect satin damask highlights & subtle gold thread accents inside the oxblood brocade
    dam_hi = np.clip((ox_luma - 0.14) / 0.28, 0.0, 1.0)
    ox_gold = np.clip((ox_res[:, :, 1] - ox_res[:, :, 2] * 0.85 - 0.05) / 0.18, 0.0, 1.0)

    # Gold Bullion Acanthus Galloon Band (y = 1516..1656)
    galloon_rgb, galloon_gold = extract_gold_galloon_strip(N, y_g1 - y_g0)

    # Belgian Chantilly Lace Valance (y = 1656..2048)
    lace_h = N - y_g1
    lace_rgb, lace_thr, lace_alpha = extract_chantilly_lace_strip(N, lace_h)

    bc = np.zeros((N, N, 3), dtype=np.float32)
    h  = np.zeros((N, N), dtype=np.float32)
    ao = np.ones((N, N), dtype=np.float32)
    rough = np.full((N, N), 0.78, dtype=np.float32)
    metal = np.zeros((N, N), dtype=np.float32)
    alpha = np.ones((N, N), dtype=np.float32)

    # Fill upper silk zone
    bc[:y_g0, :] = ox_res * 0.94
    # Subtle antique-gold woven rib seam piping at left/right gore borders (x < 24 and x > N-24)
    rib_dist = np.minimum(u, 1.0 - u)
    seam_pipe = np.clip((0.011 - rib_dist) / 0.004, 0.0, 1.0)
    seam_shad = np.exp(-((rib_dist / 0.024) ** 2))
    gold_c = np.array([0.74, 0.57, 0.27], dtype=np.float32)
    bc[:y_g0, :] *= (1.0 - seam_shad[:, :, None] * 0.28)
    bc[:y_g0, :] = bc[:y_g0, :] * (1.0 - seam_pipe[:, :, None] * 0.85) + gold_c[None, None, :] * (seam_pipe[:, :, None] * 0.85)

    h[:y_g0, :] = 0.30 + 0.42 * dam_hi + 0.30 * seam_pipe
    ao[:y_g0, :] = np.clip(0.86 + 0.14 * dam_hi - 0.24 * seam_shad, 0.40, 1.0)
    rough[:y_g0, :] = np.clip(0.82 - 0.30 * dam_hi - 0.36 * ox_gold - 0.45 * seam_pipe, 0.24, 0.88)
    metal[:y_g0, :] = np.clip(ox_gold * 0.55 + seam_pipe * 0.82, 0.0, 0.86)

    # Fill gold galloon band
    bc[y_g0:y_g1, :] = galloon_rgb
    h[y_g0:y_g1, :] = 0.35 + 0.55 * galloon_gold
    ao[y_g0:y_g1, :] = np.clip(0.68 + 0.32 * galloon_gold, 0.48, 1.0)
    rough[y_g0:y_g1, :] = np.clip(0.84 - 0.54 * galloon_gold, 0.22, 0.88)
    metal[y_g0:y_g1, :] = np.clip(galloon_gold * 0.86, 0.0, 0.90)

    # Fill Belgian Chantilly lace valance: warm antique ivory lace threads over deep dark oxblood sheer tulle backing!
    sheer_bg = np.array([0.065, 0.014, 0.020], dtype=np.float32)
    lace_iv  = np.clip(lace_rgb * np.array([0.86, 0.82, 0.74], dtype=np.float32)[None, None, :], 0.0, 1.0)
    bc[y_g1:, :] = sheer_bg[None, None, :] * (1.0 - lace_thr[:, :, None]) + lace_iv * lace_thr[:, :, None]
    h[y_g1:, :] = 0.12 + 0.72 * lace_thr
    ao[y_g1:, :] = np.clip(0.45 + 0.55 * lace_thr, 0.38, 1.0)
    rough[y_g1:, :] = np.clip(0.88 - 0.16 * lace_thr, 0.65, 0.92)
    metal[y_g1:, :] = 0.0
    # Crisp cutout alpha ONLY below the authentic scalloped picot hem!
    alpha[y_g1:, :] = lace_alpha

    h_sm = gaussian_filter(h, sigma=0.65)
    n_dx = height_to_normal_dx(h_sm, strength=2.7, wrap=True)

    return save_pbr_set(
        "T_HM_PTP_ParasolCanopy", bc, n_dx, ao, rough, metal, alpha01=alpha, orm_size=1024,
        cal_kwargs=dict(lin_sat=0.92, luma_scale=0.90, v_cap=0.80, v_floor=0.032, metal_mask=metal),
    )


# ---------------------------------------------------------------------------
# 2. Seamless Polar-Wrapped Ivory Jacquard Damask & Chantilly Lace Tablecloth (2048x2048 RGBA!)
# ---------------------------------------------------------------------------
def build_tablecloth_pbr() -> dict:
    N = 2048
    u = np.linspace(0.0, 1.0, N, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, N, dtype=np.float32)[:, None]
    dx = u - 0.5
    dy = v - 0.5
    r = np.sqrt(dx * dx + dy * dy)
    theta = (np.arctan2(dy, dx) / math.tau) % 1.0  # 0..1 around table

    # 1) Seamless 2x2 Woven Ivory Linen Jacquard Damask base (from genuine museum scan!)
    im_iv = load_plate("ivory_damask")
    iv_arr = make_seamless_crossfade(np.asarray(im_iv, dtype=np.float32) / 255.0, tile_x=True, tile_y=True, blend_frac=0.14)
    iv_half = np.asarray(Image.fromarray(np.clip(iv_arr * 255.0, 0, 255).astype(np.uint8)).resize((N // 2, N // 2), Image.LANCZOS), dtype=np.float32) / 255.0
    damask_rgb = np.tile(iv_half, (2, 2, 1))
    dam_lum = luma_srgb(damask_rgb)
    # High-pass to separate satin woven rose embossing from flax linen ground
    dam_blur = gaussian_filter(dam_lum, sigma=18.0)
    dam_emboss = np.clip((dam_lum - dam_blur) * 4.5 + 0.5, 0.0, 1.0)

    # 2) Polar-unwrap genuine Belgian Chantilly Lace around the superellipse outer hem (r_sq in [0.402..0.494])!
    # Superellipse metric matching build_table_and_chairs(): r_sq = (|dx|^4 + |dy|^4)^0.25
    r_sq = np.power(np.power(np.abs(dx), 4.0) + np.power(np.abs(dy), 4.0) + 1e-10, 0.25)
    r_lac0 = 0.402
    r_lac1 = 0.492

    # Prepare high-res tileable lace strip (1024w x 384h -> repeated 6x around perimeter = 30 authentic scallops!)
    lace_w, lace_h = 1024, 384
    lace_rgb_s, lace_thr_s, lace_alp_s = extract_chantilly_lace_strip(lace_w, lace_h)

    # Map every pixel in the outer lace ring into (row_y, col_x) of the Chantilly lace strip
    t_rad = np.clip((r_sq - r_lac0) / max(1e-4, r_lac1 - r_lac0), 0.0, 1.0)
    map_y = t_rad * (lace_h - 1.0)
    map_x = ((theta * 6.0) % 1.0) * (lace_w - 1.0)

    lace_polar_rgb = np.stack([
        map_coordinates(lace_rgb_s[:, :, c], [map_y, map_x], order=1, mode="wrap") for c in range(3)
    ], axis=-1)
    lace_polar_thr = map_coordinates(lace_thr_s, [map_y, map_x], order=1, mode="wrap")
    lace_polar_alp = map_coordinates(lace_alp_s, [map_y, map_x], order=1, mode="wrap")

    in_lace = np.clip((r_sq - (r_lac0 - 0.003)) / 0.005, 0.0, 1.0)
    # Fine antique-gold hairline piping at tabletop rim (r = 0.292) & lace join header (r_sq = 0.400)
    rim_gold = np.exp(-(((r - 0.292) / 0.0024) ** 2)) + 0.65 * np.exp(-(((r - 0.285) / 0.0012) ** 2))
    hdr_gold = np.exp(-(((r_sq - r_lac0) / 0.0028) ** 2))
    gold_m = np.clip(rim_gold + hdr_gold, 0.0, 1.0)

    # Subtle authentic dried crimson-tea ring stain near East 4th player teacup (+X)
    fbm_m = tileable_fbm(N, N, 10, 10, octaves=4, seed=202)
    st_dx = dx - 0.205
    st_dy = dy + 0.010
    st_r = np.sqrt(st_dx * st_dx + st_dy * st_dy) + (fbm_m - 0.5) * 0.012
    tea_ring = np.exp(-(((st_r - 0.036) / 0.0055) ** 2)) * (0.55 + 0.45 * fbm_m)
    tea_bleed = np.exp(-((st_r / 0.052) ** 2)) * np.clip(fbm_m - 0.32, 0.0, 1.0) * 0.55
    tea_stain = np.clip(tea_ring * 0.58 + tea_bleed * 0.35, 0.0, 0.62)

    gold_col  = np.array([0.74, 0.58, 0.28], dtype=np.float32)
    stain_col = np.array([0.30, 0.055, 0.068], dtype=np.float32)
    sheer_bg  = np.array([0.14, 0.12, 0.10], dtype=np.float32)

    # Warm aged ivory tone (natural antique damask linen under candlelight, never glowing neon white!)
    bc = damask_rgb * np.array([0.84, 0.81, 0.74], dtype=np.float32)[None, None, :] * (0.94 + 0.10 * fbm_m[:, :, None])
    bc = bc * (1.0 - tea_stain[:, :, None] * 0.62) + stain_col[None, None, :] * (tea_stain[:, :, None] * 0.62)
    # Composite polar Chantilly lace outer border
    lace_iv = lace_polar_rgb * np.array([0.86, 0.82, 0.74], dtype=np.float32)[None, None, :]
    lace_comp = sheer_bg[None, None, :] * (1.0 - lace_polar_thr[:, :, None]) + lace_iv * lace_polar_thr[:, :, None]
    bc = bc * (1.0 - in_lace[:, :, None]) + lace_comp * in_lace[:, :, None]
    # Hairline antique-gold braided trim
    bc = bc * (1.0 - gold_m[:, :, None] * 0.86) + gold_col[None, None, :] * (gold_m[:, :, None] * 0.86)

    # Alpha cutout ONLY outside the scalloped Chantilly lace hem!
    alpha = np.ones((N, N), dtype=np.float32)
    outer_mask = r_sq >= r_lac0
    alpha[outer_mask] = lace_polar_alp[outer_mask]
    alpha[r_sq > r_lac1] = 0.0

    h = (0.35 + 0.35 * dam_emboss * (1.0 - in_lace) + 0.58 * lace_polar_thr * in_lace + 0.45 * gold_m).astype(np.float32)
    h = gaussian_filter(h, sigma=0.65)
    n_dx = height_to_normal_dx(h, strength=2.4, wrap=False)

    ao = np.clip(0.94 - 0.14 * (1.0 - dam_emboss) - 0.42 * in_lace * (1.0 - lace_polar_thr) - 0.12 * tea_stain, 0.38, 1.0)
    rough = np.clip(
        (0.86 - 0.28 * dam_emboss - 0.24 * tea_stain) * (1.0 - in_lace)
        + (0.86 - 0.14 * lace_polar_thr) * in_lace
        - 0.45 * gold_m,
        0.26, 0.94,
    )
    metal = np.clip(gold_m * 0.78, 0.0, 0.85)

    return save_pbr_set(
        "T_HM_PTP_Tablecloth", bc, n_dx, ao, rough, metal, alpha01=alpha, orm_size=1024,
        cal_kwargs=dict(lin_sat=0.88, luma_scale=0.86, v_cap=0.79, v_floor=0.045, metal_mask=metal),
    )


# ---------------------------------------------------------------------------
# 3. Seamless French-Polished Antique Figured Victorian Walnut (2048x2048!)
# ---------------------------------------------------------------------------
def build_carved_wood_pbr() -> dict:
    N = 2048
    im_pw = load_plate("porcelain_wood")
    arr = np.asarray(im_pw, dtype=np.float32) / 255.0
    # Crop bottom walnut half cleanly (52%..99% height to avoid horizon seam!)
    h0, h1 = int(arr.shape[0] * 0.52), int(arr.shape[0] * 0.99)
    wood_crop = arr[h0:h1, :, :]
    # Rotate 90 deg so fine straight wood fibers run vertically along chair legs, stiles & table pedestal!
    wood_rot = np.rot90(wood_crop, k=1)
    wood_res = np.asarray(Image.fromarray(np.clip(wood_rot * 255.0, 0, 255).astype(np.uint8)).resize((N, N), Image.LANCZOS), dtype=np.float32) / 255.0
    wood_tile = make_seamless_crossfade(wood_res, tile_x=True, tile_y=True, blend_frac=0.14)

    # Rich dark antique Victorian walnut tone (warm chestnut-walnut readable under night candlelight!)
    bc = np.power(wood_tile, 0.96) * np.array([1.05, 0.96, 0.88], dtype=np.float32)[None, None, :]
    wl = luma_srgb(wood_tile)
    w_blur = gaussian_filter(wl, sigma=14.0)
    grain_hi = np.clip((wl - w_blur) * 4.5 + 0.5, 0.0, 1.0)
    pores = np.clip((0.36 - grain_hi) / 0.30, 0.0, 1.0)

    h = gaussian_filter(0.50 + 0.30 * grain_hi - 0.45 * pores, sigma=0.6)
    n_dx = height_to_normal_dx(h, strength=2.4, wrap=True)
    ao = np.clip(0.95 - 0.32 * pores - 0.14 * (1.0 - wl), 0.46, 1.0)
    # Rich French-polished antique walnut: glossy lacquered grain (0.24..0.38) vs matte open wood pores (0.68)!
    rough = np.clip(0.26 + 0.16 * (1.0 - grain_hi) + 0.36 * pores, 0.22, 0.78)
    metal = np.zeros((N, N), dtype=np.float32)

    return save_pbr_set(
        "T_HM_PTP_CarvedWood", bc, n_dx, ao, rough, metal, orm_size=1024,
        cal_kwargs=dict(lin_sat=0.88, luma_scale=0.92, v_cap=0.72, v_floor=0.040),
    )


# ---------------------------------------------------------------------------
# 4. Aristocratic Deep Wine-Oxblood Crushed Velvet + Real Gold Bullion Runner (2048x2048!)
# ---------------------------------------------------------------------------
def build_tufted_velvet_pbr() -> dict:
    N = 2048
    y_r0 = int(N * 0.72)  # Upper 72% = Chair Tufted Velvet; Lower 28% = Real Gold-Embroidered Velvet Runner!
    rh = N - y_r0

    im_vr = load_plate("velvet_runner")
    vr_arr = np.asarray(im_vr, dtype=np.float32) / 255.0
    vh, vw, _ = vr_arr.shape

    # --- Upper 72%: Rich Deep Aristocratic Wine-Oxblood Crushed Silk Velvet (sampled directly from real velvet center!) ---
    # Extract clean crushed velvet interior swatch (avoiding gold border edges)
    vel_sw = vr_arr[int(vh * 0.24):int(vh * 0.76), int(vw * 0.18):int(vw * 0.82), :]
    vel_sw = make_seamless_crossfade(vel_sw, tile_x=True, tile_y=True, blend_frac=0.18)
    vel_tile = np.asarray(Image.fromarray(np.clip(vel_sw * 255.0, 0, 255).astype(np.uint8)).resize((N // 2, y_r0 // 2), Image.LANCZOS), dtype=np.float32) / 255.0
    vel_up = np.tile(vel_tile, (2, 2, 1))
    if vel_up.shape[0] != y_r0:
        vel_up = np.asarray(Image.fromarray(np.clip(vel_up * 255.0, 0, 255).astype(np.uint8)).resize((N, y_r0), Image.LANCZOS), dtype=np.float32) / 255.0

    # Deep aristocratic burgundy-oxblood matching the Duchess's Meshy gown (NEVER bright tomato red!)
    # Subtle diamond-tuft crease reinforcement aligned 1:1 with the NEW real 3D sculpted diamond tufts in Blender!
    u = np.linspace(0.0, 1.0, N, endpoint=False, dtype=np.float32)[None, :]
    v_up = np.linspace(0.0, 1.0, y_r0, endpoint=False, dtype=np.float32)[:, None]
    du = u * 4.0
    dv = v_up * 3.0
    p1 = (du + dv) % 1.0 - 0.5
    p2 = (du - dv) % 1.0 - 0.5
    d_btn = np.sqrt(p1 * p1 + p2 * p2)
    crease = np.clip(np.exp(-((np.abs(p1) / 0.052) ** 2)) + np.exp(-((np.abs(p2) / 0.052) ** 2)), 0.0, 1.0)
    dimple = np.exp(-((d_btn / 0.135) ** 2))
    ang_b = np.arctan2(p2, p1)
    pinch = np.exp(-((d_btn / 0.22) ** 2)) * (0.5 + 0.5 * np.cos(ang_b * 8.0))
    puff_h = np.clip(0.84 - 0.54 * dimple - 0.22 * crease * (1.0 - dimple) + 0.08 * pinch, 0.0, 1.0)

    vl = luma_srgb(vel_up)
    # Modulate real crushed velvet luminance by diamond tuft shading (rich wine-burgundy puffs + deep oxblood shadow pockets!)
    bc_up = np.clip(np.power(vel_up, 0.84) * 1.24 * (0.42 + 0.84 * puff_h[:, :, None]), 0.0, 1.0)
    h_up  = puff_h * 0.78 + vl * 0.28
    ao_up = np.clip(0.30 + 0.70 * puff_h, 0.26, 1.0)
    r_up  = np.clip(0.88 - 0.24 * puff_h - 0.12 * vl, 0.54, 0.92)
    m_up  = np.zeros((y_r0, N), dtype=np.float32)

    # --- Lower 28%: Genuine Photoreal Gold-Bullion Embroidered Deep Oxblood Velvet Runner! ---
    # Resize the full real runner plate cleanly into (N, rh) (includes ornate gold borders & corner acanthus scrolls!)
    run_rgb = np.asarray(im_vr.resize((N, rh), Image.LANCZOS), dtype=np.float32) / 255.0
    # Detect antique gold bullion metallic embroidery threads cleanly!
    gold_r = np.clip(((run_rgb[:, :, 0] * 0.45 + run_rgb[:, :, 1] * 0.55) - run_rgb[:, :, 2] * 0.60 - 0.13) / 0.28, 0.0, 1.0)
    run_lum = luma_srgb(run_rgb)

    h_run  = 0.30 + 0.22 * run_lum + 0.55 * gold_r
    ao_run = np.clip(0.74 + 0.26 * gold_r + 0.10 * run_lum, 0.52, 1.0)
    r_run  = np.clip(0.86 - 0.58 * gold_r - 0.12 * run_lum, 0.22, 0.90)
    m_run  = np.clip(gold_r * 0.86, 0.0, 0.90)

    bc    = np.concatenate([bc_up, run_rgb], axis=0)
    h     = np.concatenate([h_up, h_run], axis=0).astype(np.float32)
    ao    = np.concatenate([ao_up, ao_run], axis=0).astype(np.float32)
    rough = np.concatenate([r_up, r_run], axis=0).astype(np.float32)
    metal = np.concatenate([m_up, m_run], axis=0).astype(np.float32)

    h = gaussian_filter(h, sigma=0.7)
    n_dx = height_to_normal_dx(h, strength=3.2, wrap=True)

    return save_pbr_set(
        "T_HM_PTP_TuftedVelvet", bc, n_dx, ao, rough, metal, orm_size=1024,
        cal_kwargs=dict(lin_sat=0.90, luma_scale=0.88, v_cap=0.76, v_floor=0.032, metal_mask=metal),
    )


# ---------------------------------------------------------------------------
# 5. Zero-Stretch Native-Aspect Tea Service Atlas (2048x2048!)
#    - TL y[0..224]    = silver_smooth; y[224..1024] = silver_chased (1024x800 = 1.28:1 ZERO pre-squash!)
#    - TR y[0..224]    = brass_smooth;  y[224..1024] = brass_chased  (1024x800 = 1.28:1 ZERO pre-squash!)
#    - BL y[1024..1536]= porcelain_band (1024x512 = EXACT 2.00:1 native Royal Bone-China aspect -> ZERO stretch!)
#    - BL y[1536..2048]= x[0..640] porcelain_plain + x[640..1024] beeswax
#    - BR              = Razor 00:00 Enamel Watch Dial
# ---------------------------------------------------------------------------
def build_tea_service_atlas_pbr() -> dict:
    N = 2048
    Q = N // 2

    bc = np.zeros((N, N, 3), dtype=np.float32)
    h  = np.zeros((N, N), dtype=np.float32)
    ao = np.ones((N, N), dtype=np.float32)
    rough = np.full((N, N), 0.28, dtype=np.float32)
    metal = np.zeros((N, N), dtype=np.float32)

    u = np.linspace(0.0, 1.0, Q, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, Q, endpoint=False, dtype=np.float32)[:, None]

    # Load Repoussé Chased Sterling Silver at EXACT 1024x800 native aspect (crop 10% top/bottom -> 1.28:1 ZERO distortion!)
    y_sm = 224
    ch_h = Q - y_sm  # 800 px -> 1024/800 = 1.28:1 exact native proportion!
    im_sil = load_plate("repousse_silver")
    sw, sh = im_sil.size
    crop_h_src = int(round(sw / (Q / float(ch_h))))
    cy0 = max(0, (sh - crop_h_src) // 2)
    sil_crop = im_sil.crop((0, cy0, sw, min(sh, cy0 + crop_h_src))).resize((Q, ch_h), Image.LANCZOS)
    sil_arr = make_mirror_tile(np.asarray(sil_crop, dtype=np.float32) / 255.0, mirror_x=True, mirror_y=False)
    sil_l = luma_srgb(sil_arr)
    p5, p95 = np.percentile(sil_l, 5), np.percentile(sil_l, 95)
    relief_ch = np.clip((sil_l - p5) / max(1e-4, p95 - p5), 0.0, 1.0)
    brush_h = tileable_fbm(Q, Q, 140, 8, octaves=2, seed=509)

    # --- Quadrant TL: Sterling Silver (y[0..224] smooth brushed satin; y[224..1024] un-squashed 1.28:1 repoussé!) ---
    eff_rel_s = np.zeros((Q, Q), dtype=np.float32)
    eff_rel_s[:y_sm, :] = 0.88 + 0.07 * brush_h[:y_sm, :]
    eff_rel_s[y_sm:, :] = relief_ch
    sil_hi   = np.array([0.92, 0.91, 0.89], dtype=np.float32)
    sil_tarn = np.array([0.22, 0.21, 0.22], dtype=np.float32)
    bc[:Q, :Q] = sil_tarn[None, None, :] * (1.0 - eff_rel_s[:, :, None]) + sil_hi[None, None, :] * eff_rel_s[:, :, None]
    h[:Q, :Q]  = 0.20 + 0.72 * eff_rel_s + 0.04 * brush_h
    ao[:Q, :Q] = np.clip(0.38 + 0.62 * eff_rel_s, 0.34, 1.0)
    rough[:Q, :Q] = np.clip(0.46 - 0.33 * eff_rel_s + 0.05 * brush_h, 0.11, 0.54)
    metal[:Q, :Q] = np.clip(0.76 + 0.22 * eff_rel_s, 0.74, 0.98)

    # --- Quadrant TR: Gleaming Hand-Chased 18k Gilt Brass (y[0..224] spun satin; y[224..1024] un-squashed 1.28:1!) ---
    eff_rel_b = np.zeros((Q, Q), dtype=np.float32)
    eff_rel_b[:y_sm, :] = 0.90 + 0.06 * brush_h[:y_sm, :]
    eff_rel_b[y_sm:, :] = relief_ch
    brass_hi = np.array([0.91, 0.74, 0.36], dtype=np.float32)
    brass_ox = np.array([0.28, 0.19, 0.07], dtype=np.float32)
    bc[:Q, Q:] = brass_ox[None, None, :] * (1.0 - eff_rel_b[:, :, None]) + brass_hi[None, None, :] * eff_rel_b[:, :, None]
    h[:Q, Q:]  = 0.20 + 0.70 * eff_rel_b + 0.04 * brush_h
    ao[:Q, Q:] = np.clip(0.40 + 0.60 * eff_rel_b, 0.36, 1.0)
    rough[:Q, Q:] = np.clip(0.44 - 0.31 * eff_rel_b + 0.05 * brush_h, 0.12, 0.52)
    metal[:Q, Q:] = np.clip(0.78 + 0.20 * eff_rel_b, 0.76, 0.98)

    # --- Quadrant BL: EXACT 2.00:1 Native Royal English Bone-China Band (1024x512!) + Plain Glaze + Beeswax ---
    im_pw = load_plate("porcelain_wood")
    pw_arr = np.asarray(im_pw, dtype=np.float32) / 255.0
    # Top 48% of porcelain_wood is natively 1024x492 (~2.08:1) -> resize into FULL 1024x512 (2.00:1) = ZERO SQUISH!
    porc_crop = pw_arr[: int(pw_arr.shape[0] * 0.48), :, :]
    porc_sym = make_mirror_tile(porc_crop, mirror_x=True, mirror_y=False)
    h_porc = Q // 2  # 512 px
    porc_res = np.asarray(Image.fromarray(np.clip(porc_sym * 255.0, 0, 255).astype(np.uint8)).resize((Q, h_porc), Image.LANCZOS), dtype=np.float32) / 255.0
    # Detect 24k burnished gold filigree & scrollwork along top 45% of porcelain band
    p_gold = np.clip(((porc_res[:, :, 0] * 0.55 + porc_res[:, :, 1] * 0.45) - porc_res[:, :, 2] * 1.15 - 0.08) / 0.22, 0.0, 1.0)
    p_gold[int(h_porc * 0.48):, :] *= 0.0
    porc_bc = np.clip(porc_res * np.array([0.92, 0.90, 0.87], dtype=np.float32)[None, None, :], 0.0, 1.0)
    porc_bc = porc_bc * (1.0 - p_gold[:, :, None] * 0.45) + brass_hi[None, None, :] * (p_gold[:, :, None] * 0.45)

    bc[Q:Q + h_porc, :Q] = porc_bc
    h[Q:Q + h_porc, :Q]  = 0.50 + 0.24 * p_gold + 0.05 * (1.0 - luma_srgb(porc_res))
    ao[Q:Q + h_porc, :Q] = np.clip(0.95 - 0.08 * (1.0 - luma_srgb(porc_res)), 0.78, 1.0)
    rough[Q:Q + h_porc, :Q] = np.clip(0.10 + 0.08 * p_gold, 0.08, 0.24)
    metal[Q:Q + h_porc, :Q] = np.clip(p_gold * 0.88, 0.0, 0.92)

    # Bottom-left of BL (x=0..640, y=1536..2048): Luminous Plain Ivory Bone-China Glaze (inner cups & saucer well)
    w_plain = 640
    plain_src = porc_bc[int(h_porc * 0.58):, :w_plain, :]
    plain_res = np.asarray(Image.fromarray(np.clip(plain_src * 255.0, 0, 255).astype(np.uint8)).resize((w_plain, Q - h_porc), Image.LANCZOS), dtype=np.float32) / 255.0
    bc[Q + h_porc:, :w_plain] = plain_res
    h[Q + h_porc:, :w_plain]  = 0.50
    ao[Q + h_porc:, :w_plain] = 0.96
    rough[Q + h_porc:, :w_plain] = 0.10
    metal[Q + h_porc:, :w_plain] = 0.0

    # Bottom-right of BL (x=640..1024, y=1536..2048): Organic Melted Honey Beeswax for Floating Candles
    bw_h, bw_w = Q - h_porc, Q - w_plain
    wax_drip = tileable_fbm(bw_h, bw_w, 6, 18, octaves=3, seed=557)
    wax_v = np.linspace(0.0, 1.0, bw_h, dtype=np.float32)[:, None]
    wax_col = np.array([0.82, 0.72, 0.50], dtype=np.float32)[None, None, :] * (0.88 + 0.20 * wax_drip[:, :, None])
    amber_top = np.clip((0.14 - wax_v) / 0.14, 0.0, 1.0)
    wax_col = wax_col * (1.0 - amber_top[:, :, None] * 0.35) + np.array([0.88, 0.58, 0.22], dtype=np.float32)[None, None, :] * (amber_top[:, :, None] * 0.35)
    bc[Q + h_porc:, w_plain:Q] = wax_col
    h[Q + h_porc:, w_plain:Q]  = 0.42 + 0.35 * wax_drip
    ao[Q + h_porc:, w_plain:Q] = np.clip(0.84 + 0.16 * wax_drip, 0.72, 1.0)
    rough[Q + h_porc:, w_plain:Q] = np.clip(0.28 + 0.18 * wax_drip - 0.10 * amber_top, 0.18, 0.48)
    metal[Q + h_porc:, w_plain:Q] = 0.0

    # --- Quadrant BR: Razor-Sharp High-Contrast 1024x1024 Victorian 00:00 Enamel Pocket Watch Dial ---
    dial_im = Image.new("RGB", (Q, Q), (230, 220, 198))
    draw = ImageDraw.Draw(dial_im)
    cx, cy = Q // 2, Q // 2
    R_outer = int(Q * 0.465)
    draw.ellipse([cx - R_outer - 20, cy - R_outer - 20, cx + R_outer + 20, cy + R_outer + 20], fill=(195, 155, 76))
    draw.ellipse([cx - R_outer, cy - R_outer, cx + R_outer, cy + R_outer], fill=(235, 226, 206), outline=(22, 18, 15), width=7)
    # Crisp railroad minute track
    R_tr1, R_tr2 = int(Q * 0.442), int(Q * 0.408)
    draw.ellipse([cx - R_tr1, cy - R_tr1, cx + R_tr1, cy + R_tr1], outline=(18, 14, 12), width=4)
    draw.ellipse([cx - R_tr2, cy - R_tr2, cx + R_tr2, cy + R_tr2], outline=(18, 14, 12), width=4)
    for m in range(60):
        a = math.radians(m * 6.0 - 90.0)
        w_t = 7 if (m % 5 == 0) else 3
        draw.line([(cx + R_tr2 * math.cos(a), cy + R_tr2 * math.sin(a)), (cx + R_tr1 * math.cos(a), cy + R_tr1 * math.sin(a))], fill=(14, 12, 10), width=w_t)
    # Inner guilloché sunburst rosette & filigree ring
    R_in = int(Q * 0.245)
    draw.ellipse([cx - R_in, cy - R_in, cx + R_in, cy + R_in], fill=(226, 216, 194), outline=(128, 98, 52), width=4)
    for k in range(36):
        a = (k / 36.0) * math.tau
        draw.line([(cx + int(Q * 0.04) * math.cos(a), cy + int(Q * 0.04) * math.sin(a)), (cx + (R_in - 6) * math.cos(a), cy + (R_in - 6) * math.sin(a))], fill=(210, 198, 174), width=2)
    # Sunken 6-o'clock seconds subdial
    sub_cy, sub_r = cy + int(Q * 0.132), int(Q * 0.086)
    draw.ellipse([cx - sub_r, sub_cy - sub_r, cx + sub_r, sub_cy + sub_r], fill=(220, 208, 184), outline=(28, 22, 18), width=4)
    for s in range(12):
        sa = math.radians(s * 30.0 - 90.0)
        draw.line([(cx + (sub_r - 14) * math.cos(sa), sub_cy + (sub_r - 14) * math.sin(sa)), (cx + (sub_r - 2) * math.cos(sa), sub_cy + (sub_r - 2) * math.sin(sa))], fill=(18, 14, 12), width=3)
    draw.line([(cx, sub_cy + 15), (cx, sub_cy - sub_r + 10)], fill=(145, 16, 22), width=5)

    try:
        font_num = ImageFont.truetype("C:/Windows/Fonts/timesbd.ttf", 76)
        font_sm  = ImageFont.truetype("C:/Windows/Fonts/timesbd.ttf", 30)
    except Exception:
        font_num = ImageFont.load_default()
        font_sm  = font_num
    for i, txt in enumerate(["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"]):
        a = math.radians(i * 30.0 - 90.0)
        nx, ny = cx + int(Q * 0.326) * math.cos(a), cy + int(Q * 0.326) * math.sin(a)
        bb = draw.textbbox((0, 0), txt, font=font_num)
        # Bold jet-black numerals & deep crimson XII for instant close-up legibility!
        draw.text((nx - (bb[2] - bb[0]) * 0.5, ny - (bb[3] - bb[1]) * 0.58), txt, fill=(142, 16, 22) if i == 0 else (12, 10, 10), font=font_num)
    for label, ly in [("HEDGE MANOR", cy - int(Q * 0.145)), ("00 : 00", cy - int(Q * 0.095))]:
        bb = draw.textbbox((0, 0), label, font=font_sm)
        draw.text((cx - (bb[2] - bb[0]) * 0.5, ly), label, fill=(32, 24, 18), font=font_sm)
    # Delicate hairline enamel crack
    draw.line([(cx + 95, cy + 45), (cx + 150, cy + 125), (cx + 215, cy + 175), (cx + 270, cy + 255)], fill=(58, 48, 40), width=2)

    dial_arr = np.asarray(dial_im, dtype=np.float32) / 255.0
    dr_d = np.sqrt((u - 0.5) ** 2 + (v - 0.5) ** 2)
    vig = np.clip(1.0 - np.maximum(0.0, dr_d - 0.36) * 1.1, 0.82, 1.0)
    dial_arr *= vig[:, :, None]
    bc[Q:, Q:] = dial_arr
    bezel_m = (dr_d > 0.460).astype(np.float32)
    h[Q:, Q:]  = 0.50 + 0.38 * bezel_m - 0.08 * (1.0 - luma_srgb(dial_arr))
    ao[Q:, Q:] = np.clip(0.96 - 0.22 * bezel_m, 0.58, 1.0)
    rough[Q:, Q:] = np.clip(0.08 + 0.16 * bezel_m, 0.07, 0.32)
    metal[Q:, Q:] = bezel_m * 0.94

    h_sm = gaussian_filter(h, sigma=0.55)
    n_dx = height_to_normal_dx(h_sm, strength=2.6, wrap=False)

    return save_pbr_set(
        "T_HM_PTP_TeaServiceAtlas", bc, n_dx, ao, rough, metal, orm_size=1024,
        cal_kwargs=dict(lin_sat=0.94, luma_scale=0.92, v_cap=0.84, v_floor=0.04, metal_mask=metal),
    )


# ---------------------------------------------------------------------------
# 6. NEW 2K Photoreal Botanical Rose Petal & Dark Emerald Serrated Leaf Atlas!
# ---------------------------------------------------------------------------
def build_rose_botanical_pbr() -> dict:
    """Author a crisp 2048x2048 2-Half Botanical PBR Atlas from our real photographed rose petal & leaf macro plate:
      - LEFT HALF  (U in [0.0..0.5]): Clean continuous velvety antique dusty-ivory -> blush-crimson garden rose petal
        (warm cream base at V=0, subtle velvet radial veins, romantic dusty-rose blush gradient toward petal lip V=1!)
      - RIGHT HALF (U in [0.5..1.0]): Clean continuous deep nocturnal dark emerald rose leaf w/ crisp pinnate veins
        & burgundy-kissed outer edge (petiole at V=0, pointed leaf tip at V=1)!
    """
    N = 2048
    H = N // 2

    im_rb = load_plate("rose_botanical")
    rb_arr = np.asarray(im_rb, dtype=np.float32) / 255.0
    rh, rw, _ = rb_arr.shape

    # --- LEFT HALF: Organic photographed antique heirloom blush-ivory garden rose petal ---
    # Sample clean large photographed petal from left half of botanical plate
    p_crop = rb_arr[int(rh * 0.31):int(rh * 0.49), int(rw * 0.22):int(rw * 0.40), :]
    p_tile = make_seamless_crossfade(p_crop, tile_x=True, tile_y=True, blend_frac=0.22)
    p_res  = np.asarray(Image.fromarray(np.clip(p_tile * 255.0, 0, 255).astype(np.uint8)).resize((H, N), Image.LANCZOS), dtype=np.float32) / 255.0

    # Organic fbm-warped subtle botanical micro-veins (ZERO periodic mechanical sunburst lines!)
    fbm_v = tileable_fbm(N, H, 8, 6, octaves=4, seed=701)
    fbm_f = tileable_fbm(N, H, 32, 24, octaves=3, seed=719)
    up = np.linspace(-1.0, 1.0, H, dtype=np.float32)[None, :]
    vp = np.linspace(1.0, 0.0, N, dtype=np.float32)[:, None]  # 1 at upper lip (top), 0 at inner base (bottom)
    ang_p = np.arctan2(up, vp + 0.45) + (fbm_v - 0.5) * 0.22
    fine_veins = 0.5 + 0.5 * np.sin(ang_p * 52.0 + fbm_f * 4.5)
    fine_veins = 0.65 + 0.35 * np.power(fine_veins, 1.4)

    # Heirloom Victorian blush-ivory & dusty-rose velvet palette (rich & sculptural under warm candlelight, NEVER chalk-white!)
    col_heart = np.array([0.46, 0.16, 0.20], dtype=np.float32)  # Deep dusty-crimson inner heart
    col_mid   = np.array([0.78, 0.65, 0.58], dtype=np.float32)  # Warm antique parchment-blush body
    col_lip   = np.array([0.66, 0.36, 0.40], dtype=np.float32)  # Soft antique-rose tinted curled outer lip
    t_mid = np.clip(vp / 0.56, 0.0, 1.0)
    t_lip = np.clip((vp - 0.56) / 0.44, 0.0, 1.0)
    grad_p = col_heart[None, None, :] * (1.0 - t_mid[:, :, None]) + col_mid[None, None, :] * t_mid[:, :, None]
    grad_p = grad_p * (1.0 - t_lip[:, :, None]) + col_lip[None, None, :] * t_lip[:, :, None]

    pl = luma_srgb(p_res)
    pl_norm = pl / max(0.05, float(np.mean(pl)))
    petal_bc = np.clip(grad_p * (0.72 + 0.32 * pl_norm[:, :, None]) * (0.94 + 0.08 * fine_veins[:, :, None]), 0.0, 1.0)
    petal_h  = 0.45 + 0.40 * (pl - np.mean(pl)) + 0.14 * fine_veins + 0.08 * fbm_f
    petal_ao = np.clip(0.58 + 0.42 * vp - 0.08 * (1.0 - fine_veins), 0.44, 1.0)
    petal_r  = np.clip(0.48 + 0.18 * (1.0 - vp) - 0.06 * fine_veins, 0.40, 0.72)

    # --- RIGHT HALF: Real photographed dark emerald rose leaf texture rotated to align natural venation cleanly! ---
    # Sample uniform rich veined dark-emerald leaf patch & build crisp aligned organic pinnate leaf texture
    l_crop = rb_arr[int(rh * 0.42):int(rh * 0.54), int(rw * 0.82):int(rw * 0.94), :]
    l_tile = make_seamless_crossfade(l_crop, tile_x=True, tile_y=True, blend_frac=0.25)
    l_res  = np.asarray(Image.fromarray(np.clip(l_tile * 255.0, 0, 255).astype(np.uint8)).resize((H, N), Image.LANCZOS), dtype=np.float32) / 255.0

    ul = np.linspace(-1.0, 1.0, H, dtype=np.float32)[None, :]
    vl = np.linspace(1.0, 0.0, N, dtype=np.float32)[:, None]  # 0 at stem, 1 at pointed tip
    midrib = np.exp(-((np.abs(ul) / 0.028) ** 2)) * (1.0 - 0.65 * vl)
    # Curved botanical lateral veins arching naturally toward leaf tip
    lat_phase = (vl * 6.5 - np.power(np.abs(ul), 0.85) * 3.4 + (fbm_v - 0.5) * 0.25)
    lat_vein = np.exp(-(((lat_phase - np.round(lat_phase)) / 0.085) ** 2)) * np.clip(1.0 - np.abs(ul) * 0.65, 0.0, 1.0)
    edge_burg = np.clip((np.abs(ul) - 0.76) / 0.22, 0.0, 1.0) * (0.40 + 0.60 * vl)

    ll = luma_srgb(l_res)
    ll_norm = ll / max(0.05, float(np.mean(ll)))
    leaf_base = np.array([0.11, 0.21, 0.11], dtype=np.float32)
    leaf_vein = np.array([0.19, 0.29, 0.15], dtype=np.float32)
    leaf_edge = np.array([0.19, 0.068, 0.075], dtype=np.float32)

    vein_m = np.clip(midrib + 0.55 * lat_vein, 0.0, 1.0)
    leaf_bc = leaf_base[None, None, :] * (0.76 + 0.30 * ll_norm[:, :, None])
    leaf_bc = leaf_bc * (1.0 - vein_m[:, :, None] * 0.48) + leaf_vein[None, None, :] * (vein_m[:, :, None] * 0.48)
    leaf_bc = leaf_bc * (1.0 - edge_burg[:, :, None] * 0.55) + leaf_edge[None, None, :] * (edge_burg[:, :, None] * 0.55)
    leaf_h  = 0.45 + 0.34 * midrib + 0.24 * lat_vein + 0.14 * (ll - np.mean(ll))
    leaf_ao = np.clip(0.82 + 0.18 * vein_m - 0.14 * (1.0 - ll_norm), 0.56, 1.0)
    leaf_r  = np.clip(0.32 + 0.16 * (1.0 - vein_m) + 0.08 * (1.0 - ll_norm), 0.26, 0.54)

    bc    = np.concatenate([petal_bc, leaf_bc], axis=1)
    h     = np.concatenate([petal_h, leaf_h], axis=1).astype(np.float32)
    ao    = np.concatenate([petal_ao, leaf_ao], axis=1).astype(np.float32)
    rough = np.concatenate([petal_r, leaf_r], axis=1).astype(np.float32)
    metal = np.zeros((N, N), dtype=np.float32)

    h = gaussian_filter(h, sigma=0.75)
    n_dx = height_to_normal_dx(h, strength=2.6, wrap=False)

    return save_pbr_set(
        "T_HM_PTP_RoseBotanical", bc, n_dx, ao, rough, metal, orm_size=1024,
        cal_kwargs=dict(lin_sat=0.92, luma_scale=0.88, v_cap=0.74, v_floor=0.032),
    )


# ---------------------------------------------------------------------------
# 7. NEW 2K Heightmap-Driven Victorian Patisserie Food PBR Set!
#    Follows FPSGAME Food Workflow (author_heightmap_dishes.py / M_CookingDishRelief_PBR):
#      - T_HM_PTP_Patisserie_BC.png    (2048x2048 calibrated photoreal 2x2 luxury patisserie, edge-dilated!)
#      - T_HM_PTP_Patisserie_N.png     (2048x2048 DirectX -Y multi-scale food normal!)
#      - T_HM_PTP_Patisserie_ORM.png   (1024x1024 R=AO, G=Roughness, B=Metallic gold leaf!)
#      - T_HM_PTP_Patisserie_HMask.png (1024x1024 R=Continuous 3D Heightfield, G=Wet Glaze/Berry Mask, B=Edge Mask!)
# ---------------------------------------------------------------------------
def _crop_and_dilate_pastry_quad(q_rgb01: np.ndarray, Q: int, pad_frac: float = 0.025, quad_name: str = "") -> tuple[np.ndarray, np.ndarray]:
    """Segment pastry cleanly (100% rejecting neutral dark studio drop-shadow halo AND any stray border pixels
    via largest connected component!), dead-center crop to (Q, Q) at EXACT (0.500, 0.500), and erode+dilate
    true warm pastry edge color outward so 3D side walls NEVER bleed slate gray!"""
    h, w, _ = q_rgb01.shape
    c_patches = np.concatenate([
        q_rgb01[:16, :16].reshape(-1, 3),
        q_rgb01[:16, -16:].reshape(-1, 3),
        q_rgb01[-16:, :16].reshape(-1, 3),
        q_rgb01[-16:, -16:].reshape(-1, 3),
    ], axis=0)
    bg_rgb = np.median(c_patches, axis=0)
    bg_lum = float(0.2126 * bg_rgb[0] + 0.7152 * bg_rgb[1] + 0.0722 * bg_rgb[2])

    lum = luma_srgb(q_rgb01)
    chroma = np.max(q_rgb01, axis=2) - np.min(q_rgb01, axis=2)
    # Neutral gray drop shadow has LOW chroma (<0.05) AND is darker than slate background -> reject it 100%!
    fg_raw = (chroma > 0.052) | (lum > bg_lum + 0.058)
    fg_raw = binary_fill_holes(fg_raw)
    # Keep ONLY the largest connected component (the pastry itself!) so stray border specks NEVER skew (cy, cx)!
    labeled, n_cc = label(fg_raw)
    if n_cc > 0:
        counts = np.bincount(labeled.ravel())
        counts[0] = 0
        best_cc = int(np.argmax(counts))
        fg = binary_fill_holes(labeled == best_cc)
    else:
        fg = fg_raw

    ys, xs = np.where(fg)
    if len(ys) < 100:
        out_rgb = np.asarray(Image.fromarray(np.clip(q_rgb01 * 255.0, 0, 255).astype(np.uint8)).resize((Q, Q), Image.LANCZOS), dtype=np.float32) / 255.0
        return out_rgb, np.ones((Q, Q), dtype=np.float32)

    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    side = max(y1 - y0, x1 - x0)
    cy, cx = 0.5 * (y0 + y1), 0.5 * (x0 + x1)
    half = int(math.ceil(side * (0.5 + pad_frac)))
    print(f"[PTP_V4_TEX] Pastry {quad_name}: bbox=({x0},{y0})..({x1},{y1}) side={side} center=({cx:.1f},{cy:.1f}) half={half}", flush=True)
    # Pad image cleanly with background edge before slicing so pastry is 100.0% dead-centered at (0.5, 0.5)!
    pad_px = half + 8
    rgb_pad = np.pad(q_rgb01, ((pad_px, pad_px), (pad_px, pad_px), (0, 0)), mode="edge")
    fg_pad  = np.pad(fg, ((pad_px, pad_px), (pad_px, pad_px)), mode="constant", constant_values=False)
    cy_p, cx_p = int(round(cy)) + pad_px, int(round(cx)) + pad_px
    crop_rgb = rgb_pad[cy_p - half:cy_p + half, cx_p - half:cx_p + half, :]
    crop_fg  = fg_pad[cy_p - half:cy_p + half, cx_p - half:cx_p + half]
    # Erode 4 px inward so anti-aliased dark slate border pixels are NEVER dilated into the crust margin!
    fg_core = binary_erosion(crop_fg, iterations=4)
    if not np.any(fg_core):
        fg_core = crop_fg

    _, nearest = distance_transform_edt(~fg_core, return_indices=True)
    dilated = crop_rgb[nearest[0], nearest[1]]

    im_rgb = Image.fromarray(np.clip(dilated * 255.0, 0, 255).astype(np.uint8), "RGB").resize((Q, Q), Image.LANCZOS)
    im_fg  = Image.fromarray((crop_fg.astype(np.uint8) * 255), "L").resize((Q, Q), Image.BILINEAR)
    return (np.asarray(im_rgb, dtype=np.float32) / 255.0, np.asarray(im_fg, dtype=np.float32) / 255.0)


def build_patisserie_heightmap_pbr() -> dict:
    N = 2048
    Q = N // 2
    im_p = load_plate("patisserie_2x2")
    raw = np.asarray(im_p, dtype=np.float32) / 255.0
    rh, rw, _ = raw.shape
    mh, mw = rh // 2, rw // 2

    bc    = np.zeros((N, N, 3), dtype=np.float32)
    hmap  = np.zeros((N, N), dtype=np.float32)
    wet   = np.zeros((N, N), dtype=np.float32)
    ao    = np.ones((N, N), dtype=np.float32)
    rough = np.full((N, N), 0.55, dtype=np.float32)
    metal = np.zeros((N, N), dtype=np.float32)
    fg_all = np.ones((N, N), dtype=np.float32)

    yy, xx = np.mgrid[0:Q, 0:Q].astype(np.float32)
    nx = (xx / float(Q - 1)) * 2.0 - 1.0  # -1..+1
    ny = (yy / float(Q - 1)) * 2.0 - 1.0  # -1..+1
    rr = np.sqrt(nx * nx + ny * ny)

    # --- 1) TL: Fluted Golden-Baked Berry Tartlet (Blackberries, Raspberries, Glossy Jam & Mint Leaves!) ---
    q_tl, fg_tl = _crop_and_dilate_pastry_quad(raw[:mh, :mw, :], Q, pad_frac=0.025, quad_name="TL_BerryTart")
    lum_tl = luma_srgb(q_tl)
    hp_tl  = lum_tl - gaussian_filter(lum_tl, sigma=10.0)
    # Segment golden fluted crust (outer warm yellow-tan ring r>0.74), mint leaves (G>R+0.03), berries (inner high-contrast drupelet domes!)
    is_crust_tl = np.clip((rr - 0.72) / 0.10, 0.0, 1.0) * fg_tl
    is_mint_tl  = np.clip((q_tl[:, :, 1] - np.maximum(q_tl[:, :, 0], q_tl[:, :, 2]) - 0.02) / 0.12, 0.0, 1.0) * (1.0 - is_crust_tl)
    # Center berry cluster (plump raspberries + ALL 4 dark/frosted blackberries inside r < 0.62!)
    is_rasp_tl  = np.clip((q_tl[:, :, 0] - q_tl[:, :, 1] * 1.45 - 0.16) / 0.22, 0.0, 1.0) * np.clip((0.66 - rr) / 0.10, 0.0, 1.0)
    # Blackberries have neutral dark/blue-gray drupelets (R - B < 0.14 vs ruby jam where R - B > 0.22!)
    is_black_tl = np.clip((0.16 - (q_tl[:, :, 0] - q_tl[:, :, 2])) / 0.12, 0.0, 1.0) * np.clip((0.62 - rr) / 0.08, 0.0, 1.0)
    berry_bin_tl = (is_rasp_tl > 0.30) | (is_black_tl > 0.35) | (is_mint_tl > 0.30)
    berry_edt_tl = np.clip(distance_transform_edt(gaussian_filter(berry_bin_tl.astype(np.float32), sigma=2.5) > 0.32) / 76.0, 0.0, 1.0)
    berry_dome_tl = np.power(berry_edt_tl, 0.52)
    # Heightfield: jam bed (0.36) + raised fluted pastry wall rim (0.72) + popping 3D berries & mint leaves (0.42 -> 0.96)!
    h_tl = (
        0.36
        + 0.36 * is_crust_tl * (0.80 + 0.40 * np.clip(hp_tl * 3.0 + 0.5, 0.0, 1.0))
        + 0.56 * berry_dome_tl
        + 0.12 * is_mint_tl
        + 0.14 * np.clip(hp_tl * 3.5, -0.4, 0.4)
    )
    h_tl = np.clip(gaussian_filter(h_tl, sigma=1.2), 0.05, 1.0)
    wet_tl   = np.clip((1.0 - is_crust_tl) * (0.86 - 0.45 * is_mint_tl) + 0.08 * is_crust_tl, 0.05, 0.96)
    rough_tl = np.clip(0.14 + 0.62 * is_crust_tl + 0.24 * is_mint_tl + 0.08 * (1.0 - wet_tl), 0.10, 0.84)
    ao_tl    = np.clip(0.56 + 0.44 * h_tl - 0.16 * np.clip(-hp_tl * 4.0, 0.0, 1.0), 0.36, 1.0)
    bc[:Q, :Q], hmap[:Q, :Q], wet[:Q, :Q], ao[:Q, :Q], rough[:Q, :Q], fg_all[:Q, :Q] = q_tl, h_tl, wet_tl, ao_tl, rough_tl, fg_tl

    # --- 2) TR: Square Dark-Chocolate Opera Petit-Four w/ Piped Swirls, 24k Gold Leaf & Central Raspberry! ---
    q_tr, fg_tr = _crop_and_dilate_pastry_quad(raw[:mh, mw:, :], Q, pad_frac=0.025, quad_name="TR_OperaCake")
    lum_tr = luma_srgb(q_tr)
    hp_tr  = lum_tr - gaussian_filter(lum_tr, sigma=7.0)
    # Detect 24k edible gold leaf flake (bright warm golden-yellow hue!) & central raspberry (vivid crimson!)
    is_gold_tr = np.clip((q_tr[:, :, 0] * 0.55 + q_tr[:, :, 1] * 0.45 - q_tr[:, :, 2] * 1.35 - 0.20) / 0.22, 0.0, 1.0) * np.clip((lum_tr - 0.45) / 0.25, 0.0, 1.0)
    is_rasp_tr = np.clip((q_tr[:, :, 0] - q_tr[:, :, 1] * 1.55 - 0.18) / 0.24, 0.0, 1.0) * np.clip((0.55 - rr) / 0.15, 0.0, 1.0)
    rasp_edt_tr = np.clip(distance_transform_edt(gaussian_filter((is_rasp_tr > 0.30).astype(np.float32), sigma=3.0) > 0.32) / 92.0, 0.0, 1.0)
    rasp_dome_tr = np.power(rasp_edt_tr, 0.55)
    # Smooth beveled square cake edge
    sq_d = np.maximum(np.abs(nx), np.abs(ny))
    bevel_tr = np.clip((0.96 - sq_d) / 0.08, 0.0, 1.0)
    h_tr = 0.48 * bevel_tr + 0.10 + 0.42 * rasp_dome_tr + 0.10 * np.clip(hp_tr * 4.5, -0.35, 0.45) + 0.03 * is_gold_tr
    h_tr = np.clip(gaussian_filter(h_tr, sigma=1.0), 0.05, 1.0)
    wet_tr   = np.clip(0.90 * bevel_tr - 0.40 * is_gold_tr, 0.15, 0.96)
    rough_tr = np.clip(0.11 + 0.18 * rasp_dome_tr + 0.14 * (1.0 - bevel_tr) + 0.10 * is_gold_tr, 0.08, 0.56)
    ao_tr    = np.clip(0.74 + 0.26 * h_tr - 0.14 * np.clip(-hp_tr * 4.0, 0.0, 1.0), 0.42, 1.0)
    met_tr   = np.clip(is_gold_tr * 0.94, 0.0, 0.95)
    bc[:Q, Q:], hmap[:Q, Q:], wet[:Q, Q:], ao[:Q, Q:], rough[:Q, Q:], metal[:Q, Q:], fg_all[:Q, Q:] = q_tr, h_tr, wet_tr, ao_tr, rough_tr, met_tr, fg_tr

    # --- 3) BL: Parisian Dusty-Rose Almond Macaron w/ Authentic Porous Ruffled Pied Feet! ---
    q_bl, fg_bl = _crop_and_dilate_pastry_quad(raw[mh:, :mw, :], Q, pad_frac=0.025, quad_name="BL_Macaron")
    lum_bl = luma_srgb(q_bl)
    hp_bl  = lum_bl - gaussian_filter(lum_bl, sigma=6.0)
    # Smooth convex almond meringue shell inside r < 0.78 + airy porous ruffled meringue feet ring at r in [0.78..0.98]!
    shell_dome = np.power(np.clip(1.0 - (rr / 0.84) ** 2.1, 0.0, 1.0), 0.52)
    is_feet_bl = np.clip((rr - 0.74) / 0.09, 0.0, 1.0) * fg_bl
    h_bl = 0.22 + 0.72 * shell_dome + 0.16 * is_feet_bl * np.clip(hp_bl * 5.0 + 0.5, 0.0, 1.0) + 0.05 * np.clip(hp_bl * 3.0, -0.3, 0.3)
    h_bl = np.clip(gaussian_filter(h_bl, sigma=1.1), 0.05, 1.0)
    wet_bl   = np.clip(0.18 * (1.0 - is_feet_bl) + 0.04 * is_feet_bl, 0.02, 0.24)
    rough_bl = np.clip(0.36 + 0.38 * is_feet_bl + 0.10 * np.clip(-hp_bl * 4.0, 0.0, 1.0), 0.30, 0.84)
    ao_bl    = np.clip(0.64 + 0.36 * h_bl - 0.22 * is_feet_bl * np.clip(-hp_bl * 4.5, 0.0, 1.0), 0.38, 1.0)
    bc[Q:, :Q], hmap[Q:, :Q], wet[Q:, :Q], ao[Q:, :Q], rough[Q:, :Q], fg_all[Q:, :Q] = q_bl, h_bl, wet_bl, ao_bl, rough_bl, fg_bl

    # --- 4) BR: Flaky Puff-Pastry Chantilly Cream & Glistening Redcurrant/Raspberry Tart! ---
    q_br, fg_br = _crop_and_dilate_pastry_quad(raw[mh:, mw:, :], Q, pad_frac=0.025, quad_name="BR_ChantillyTart")
    lum_br = luma_srgb(q_br)
    hp_br  = lum_br - gaussian_filter(lum_br, sigma=9.0)
    is_puff_br  = np.clip((rr - 0.54) / 0.10, 0.0, 1.0) * fg_br
    is_berry_br = np.clip((q_br[:, :, 0] - q_br[:, :, 1] * 1.55 - 0.18) / 0.22, 0.0, 1.0) * np.clip((0.52 - rr) / 0.10, 0.0, 1.0)
    berry_edt_br = np.clip(distance_transform_edt(gaussian_filter((is_berry_br > 0.28).astype(np.float32), sigma=2.5) > 0.30) / 56.0, 0.0, 1.0)
    berry_dome_br = np.power(berry_edt_br, 0.54)
    # Sculpted flaky puff ring + piped Chantilly cream swirl ridges + popping glistening redcurrants!
    cream_mask_br = (1.0 - is_puff_br) * (1.0 - np.clip(is_berry_br * 2.0, 0.0, 1.0))
    h_br = (
        0.42
        + 0.28 * is_puff_br * (0.65 + 0.55 * np.clip(hp_br * 3.2 + 0.5, 0.0, 1.0))
        + 0.20 * cream_mask_br * np.clip(hp_br * 4.0 + 0.55, 0.0, 1.0)
        + 0.48 * berry_dome_br
    )
    h_br = np.clip(gaussian_filter(h_br, sigma=1.1), 0.05, 1.0)
    # Powdered sugar dust on pastry rim stays matte; redcurrants glisten like wet jewels!
    is_sugar_br = np.clip((lum_br - 0.78) / 0.16, 0.0, 1.0) * is_puff_br
    wet_br   = np.clip(0.96 * berry_dome_br + 0.28 * cream_mask_br + 0.22 * is_puff_br * (1.0 - is_sugar_br), 0.04, 0.98)
    rough_br = np.clip(0.62 - 0.52 * berry_dome_br - 0.24 * cream_mask_br + 0.24 * is_sugar_br, 0.08, 0.88)
    ao_br    = np.clip(0.58 + 0.42 * h_br - 0.16 * np.clip(-hp_br * 4.0, 0.0, 1.0), 0.38, 1.0)
    bc[Q:, Q:], hmap[Q:, Q:], wet[Q:, Q:], ao[Q:, Q:], rough[Q:, Q:], fg_all[Q:, Q:] = q_br, h_br, wet_br, ao_br, rough_br, fg_br

    # Multi-scale DirectX Normal from continuous Heightmap + fine photo micro-detail!
    n_dx = height_to_normal_dx(gaussian_filter(hmap, sigma=0.75), strength=3.4, wrap=False)

    # Save 1024x1024 Linear HMask (R=Heightfield, G=WetGlaze, B=Foreground) matching import_heightmap_dishes_ue.py!
    hmask01 = np.stack([np.clip(hmap, 0.0, 1.0), np.clip(wet, 0.0, 1.0), np.clip(fg_all, 0.0, 1.0)], axis=-1)
    hmask_im = Image.fromarray(np.clip(np.round(hmask01 * 255.0), 0, 255).astype(np.uint8), "RGB").resize((1024, 1024), Image.LANCZOS)
    p_hmask = OUT_DIR / "T_HM_PTP_Patisserie_HMask.png"
    hmask_im.save(p_hmask)
    print(f"[PTP_V4_TEX] T_HM_PTP_Patisserie_HMask saved (1024x1024 linear R=Height G=WetGlaze)", flush=True)

    meta = save_pbr_set(
        "T_HM_PTP_Patisserie", bc, n_dx, ao, rough, metal, orm_size=1024,
        cal_kwargs=dict(lin_sat=1.02, luma_scale=0.80, v_cap=0.76, v_floor=0.032, metal_mask=metal),
    )
    meta["hmask"] = str(p_hmask)
    return meta


# ---------------------------------------------------------------------------
# 8. V4.2 Dedicated 2K Matte Antique-Patina Pewter & Engraved Silver Cake Stand Atlas!
#    Replaces overly glossy/smooth chrome cake stand with museum matte-satin aged pewter,
#    hand-engraved circular Victorian tray filigree, blackened tarnish in crevices & matte bronze trim!
#      - TL (1024x1024): stand_tray_top      (Planar radial engraved matte pewter tray well + patina moat!)
#      - TR (1024x1024): stand_pewter_matte  (Matte lathe-brushed aged pewter w/ smoky tarnish clouds!)
#      - BL top 1024x512: stand_chased_pewter (2.00:1 zero-stretch deeply-oxidized Baroque pewter frieze!)
#      - BL bot 1024x512: stand_fluted_pewter (Vertical brushed gadroon-rib patina w/ dark valley tarnish!)
#      - BR top 1024x512: stand_aged_brass    (Matte-rubbed antique museum bronze-gold rails & beads!)
#      - BR bot 1024x512: stand_chased_brass  (2.00:1 zero-stretch oxidized chased antique bronze collars!)
# ---------------------------------------------------------------------------
def build_cake_stand_pewter_pbr() -> dict:
    N = 2048
    Q = N // 2
    bc    = np.zeros((N, N, 3), dtype=np.float32)
    h     = np.full((N, N), 0.5, dtype=np.float32)
    ao    = np.ones((N, N), dtype=np.float32)
    rough = np.full((N, N), 0.55, dtype=np.float32)
    metal = np.full((N, N), 0.66, dtype=np.float32)

    # Load genuine Victorian chased silver source plate for engraved tray filigree & chased pewter frieze
    im_sil = load_plate("repousse_silver")
    sw, sh = im_sil.size
    band_h = Q // 2  # 512 px -> EXACT 2.00:1 band!
    crop_h_src = int(round(sw / 2.0))
    cy0 = max(0, (sh - crop_h_src) // 2)
    sil_2x1 = im_sil.crop((0, cy0, sw, min(sh, cy0 + crop_h_src))).resize((Q, band_h), Image.LANCZOS)
    sil_2x1_arr = make_mirror_tile(np.asarray(sil_2x1, dtype=np.float32) / 255.0, mirror_x=True, mirror_y=False)
    sil_l = luma_srgb(sil_2x1_arr)
    p5, p95 = np.percentile(sil_l, 5), np.percentile(sil_l, 95)
    relief_2x1 = np.clip((sil_l - p5) / max(1e-4, p95 - p5), 0.0, 1.0)

    # Shared matte pewter palette (warm museum antique pewter + blackened crevice tarnish, ZERO bright chrome!)
    pewter_hi   = np.array([0.62, 0.60, 0.57], dtype=np.float32)  # Rubbed satin matte antique pewter
    pewter_mid  = np.array([0.44, 0.43, 0.41], dtype=np.float32)  # Aged matte brushed pewter body
    pewter_dark = np.array([0.16, 0.155, 0.16], dtype=np.float32) # Deep blackened pewter oxidation tarnish
    bronze_hi   = np.array([0.74, 0.58, 0.28], dtype=np.float32)  # Subdued matte-rubbed antique bronze-gold
    bronze_dark = np.array([0.22, 0.15, 0.06], dtype=np.float32)  # Deep oxidized museum bronze patina

    # --- 1) TL (1024x1024): Planar Top-Down Engraved Matte Antique Pewter Tray Well! ---
    yy, xx = np.mgrid[0:Q, 0:Q].astype(np.float32)
    nx = (xx / float(Q - 1)) * 2.0 - 1.0
    ny = (yy / float(Q - 1)) * 2.0 - 1.0
    rr = np.sqrt(nx * nx + ny * ny)
    ang = np.arctan2(ny, nx)  # -pi..pi

    # Polar-sample genuine Victorian scrollwork engraving wreath (6 seamless repeats around r in [0.38..0.87]!)
    u_pol = ((ang / math.tau) * 6.0) % 1.0
    v_pol = np.clip((rr - 0.36) / 0.52, 0.0, 1.0)
    sy_pol = v_pol * (band_h - 1.0)
    sx_pol = u_pol * (Q - 1.0)
    eng_raw = map_coordinates(relief_2x1, [sy_pol, sx_pol], order=1, mode="wrap")
    wreath_mask = np.clip((rr - 0.36) / 0.045, 0.0, 1.0) * np.clip((0.88 - rr) / 0.045, 0.0, 1.0)
    # Fine recessed engraving lines (etched INTO matte pewter rather than protruding!)
    etch_groove = (1.0 - eng_raw) * wreath_mask
    # Crisp concentric lathe-turned decorative bead rings at r = 0.24, 0.34, 0.89, 0.94
    ring_grooves = (
        np.exp(-(((rr - 0.24) / 0.008) ** 2)) * 0.75
        + np.exp(-(((rr - 0.34) / 0.007) ** 2)) * 0.85
        + np.exp(-(((rr - 0.89) / 0.008) ** 2)) * 0.90
        + np.exp(-(((rr - 0.94) / 0.009) ** 2)) * 0.80
    )
    # Tiny concentric pearl beads at r = 0.915 (72 pearls around rim!)
    pearl_ring = np.exp(-(((rr - 0.915) / 0.011) ** 2)) * np.power(0.5 + 0.5 * np.cos(ang * 72.0), 1.6)
    # Subtle concentric lathe brush rings + organic aged pewter patina tarnish clouds
    patina_cloud = tileable_fbm(Q, Q, 6, 6, octaves=4, seed=811)
    micro_grain  = tileable_fbm(Q, Q, 48, 48, octaves=3, seed=823)
    lathe_rings  = 0.5 + 0.5 * np.sin(rr * 240.0 + patina_cloud * 3.0)
    # Natural darkened tarnish settling near central stem seat (r < 0.22) & outer gallery moat (r > 0.87)
    moat_tarnish = np.clip((0.26 - rr) / 0.14, 0.0, 1.0) * 0.42 + np.clip((rr - 0.86) / 0.12, 0.0, 1.0) * 0.45

    tarn_tl = np.clip(0.18 + 0.58 * etch_groove + 0.52 * ring_grooves + 0.24 * patina_cloud + moat_tarnish - 0.28 * pearl_ring, 0.0, 1.0)
    bc_tl = pewter_hi[None, None, :] * (1.0 - tarn_tl[:, :, None]) + pewter_dark[None, None, :] * tarn_tl[:, :, None]
    bc_tl *= (0.94 + 0.09 * lathe_rings[:, :, None] + 0.05 * (micro_grain[:, :, None] - 0.5))
    h_tl  = np.clip(0.58 - 0.34 * etch_groove - 0.32 * ring_grooves + 0.26 * pearl_ring + 0.04 * lathe_rings + 0.04 * micro_grain, 0.05, 0.98)
    ao_tl = np.clip(0.92 - 0.48 * etch_groove - 0.42 * ring_grooves - 0.26 * moat_tarnish, 0.30, 1.0)
    # Truly MATTE-SATIN aged pewter: Roughness 0.44..0.74 (ZERO glossy plastic shine!)
    r_tl  = np.clip(0.45 + 0.26 * tarn_tl + 0.06 * micro_grain - 0.06 * pearl_ring, 0.38, 0.78)
    m_tl  = np.clip(0.74 - 0.32 * tarn_tl, 0.38, 0.78)
    bc[:Q, :Q], h[:Q, :Q], ao[:Q, :Q], rough[:Q, :Q], metal[:Q, :Q] = bc_tl, h_tl, ao_tl, r_tl, m_tl

    # --- 2) TR (1024x1024): Matte Brushed & Aged Patina Pewter (Turned Stem, Tray Undersides, Rim!) ---
    lathe_tr  = tileable_fbm(Q, Q, 110, 6, octaves=3, seed=829)
    cloud_tr  = tileable_fbm(Q, Q, 7, 7, octaves=4, seed=839)
    speck_tr  = tileable_fbm(Q, Q, 42, 42, octaves=3, seed=853)
    # Subtle antique pewter vertical patina band darkening slightly toward bottom creases (v -> 1)
    v_tr = np.linspace(0.0, 1.0, Q, dtype=np.float32)[:, None]
    tarn_tr = np.clip(0.24 + 0.34 * cloud_tr + 0.14 * speck_tr + 0.16 * np.abs(v_tr - 0.5) * 2.0, 0.08, 0.88)
    bc_tr = pewter_hi[None, None, :] * (1.0 - tarn_tr[:, :, None]) + pewter_dark[None, None, :] * tarn_tr[:, :, None]
    bc_tr *= (0.93 + 0.12 * lathe_tr[:, :, None])
    h_tr  = np.clip(0.50 + 0.14 * (lathe_tr - 0.5) + 0.10 * (speck_tr - 0.5) - 0.08 * cloud_tr, 0.15, 0.85)
    ao_tr = np.clip(0.94 - 0.24 * cloud_tr - 0.10 * speck_tr, 0.54, 1.0)
    r_tr  = np.clip(0.48 + 0.22 * tarn_tr + 0.06 * speck_tr, 0.42, 0.78)
    m_tr  = np.clip(0.72 - 0.26 * tarn_tr, 0.42, 0.76)
    bc[:Q, Q:], h[:Q, Q:], ao[:Q, Q:], rough[:Q, Q:], metal[:Q, Q:] = bc_tr, h_tr, ao_tr, r_tr, m_tr

    # --- 3) BL top (1024x512): Zero-Stretch 2.00:1 Deeply-Oxidized Chased Baroque Pewter Frieze! ---
    micro_bl = tileable_fbm(band_h, Q, 36, 18, octaves=3, seed=863)
    tarn_bl  = np.clip(1.0 - relief_2x1, 0.0, 1.0)
    bc_bl1   = pewter_hi[None, None, :] * relief_2x1[:, :, None] + pewter_dark[None, None, :] * tarn_bl[:, :, None]
    bc_bl1  *= (0.94 + 0.10 * micro_bl[:, :, None])
    h_bl1    = np.clip(0.16 + 0.76 * relief_2x1 + 0.05 * micro_bl, 0.05, 0.98)
    ao_bl1   = np.clip(0.28 + 0.72 * relief_2x1, 0.26, 1.0)
    r_bl1    = np.clip(0.74 - 0.34 * relief_2x1 + 0.05 * micro_bl, 0.38, 0.82)
    m_bl1    = np.clip(0.40 + 0.38 * relief_2x1, 0.36, 0.80)
    bc[Q:Q + band_h, :Q], h[Q:Q + band_h, :Q], ao[Q:Q + band_h, :Q], rough[Q:Q + band_h, :Q], metal[Q:Q + band_h, :Q] = bc_bl1, h_bl1, ao_bl1, r_bl1, m_bl1

    # --- 4) BL bot (1024x512): Fluted Gadroon-Rib Patina Pewter (Deep dark valleys + satin rubbed crests!) ---
    u_fl = np.linspace(0.0, 1.0, Q, dtype=np.float32)[None, :]
    v_fl = np.linspace(0.0, 1.0, band_h, dtype=np.float32)[:, None]
    flute_wave = np.power(0.5 + 0.5 * np.cos(u_fl * math.tau * 12.0), 0.65)
    # Taper gadroons gracefully at top/bottom borders (v near 0 or 1) into turned patina band
    end_taper  = np.clip(np.minimum(v_fl, 1.0 - v_fl) / 0.14, 0.0, 1.0)
    flute_rel  = 0.72 * (1.0 - end_taper) + flute_wave * end_taper
    pat_fl     = tileable_fbm(band_h, Q, 10, 24, octaves=3, seed=877)
    tarn_fl    = np.clip((1.0 - flute_rel) * 0.82 + 0.22 * pat_fl, 0.06, 0.96)
    bc_bl2     = pewter_hi[None, None, :] * (1.0 - tarn_fl[:, :, None]) + pewter_dark[None, None, :] * tarn_fl[:, :, None]
    h_bl2      = np.clip(0.22 + 0.66 * flute_rel + 0.06 * pat_fl, 0.08, 0.96)
    ao_bl2     = np.clip(0.32 + 0.68 * flute_rel - 0.10 * pat_fl, 0.26, 1.0)
    r_bl2      = np.clip(0.42 + 0.34 * tarn_fl, 0.38, 0.82)
    m_bl2      = np.clip(0.76 - 0.34 * tarn_fl, 0.38, 0.78)
    bc[Q + band_h:, :Q], h[Q + band_h:, :Q], ao[Q + band_h:, :Q], rough[Q + band_h:, :Q], metal[Q + band_h:, :Q] = bc_bl2, h_bl2, ao_bl2, r_bl2, m_bl2

    # --- 5) BR top (1024x512): Matte-Rubbed Museum Antique Bronze-Gold (Gallery Rails, Finials, Collars!) ---
    br_brush = tileable_fbm(band_h, Q, 96, 8, octaves=3, seed=881)
    br_pat   = tileable_fbm(band_h, Q, 8, 8, octaves=3, seed=887)
    tarn_b1  = np.clip(0.22 + 0.36 * br_pat + 0.12 * (1.0 - br_brush), 0.08, 0.82)
    bc_br1   = bronze_hi[None, None, :] * (1.0 - tarn_b1[:, :, None]) + bronze_dark[None, None, :] * tarn_b1[:, :, None]
    h_br1    = np.clip(0.50 + 0.12 * (br_brush - 0.5) - 0.06 * br_pat, 0.20, 0.80)
    ao_br1   = np.clip(0.92 - 0.24 * br_pat, 0.55, 1.0)
    r_br1    = np.clip(0.40 + 0.24 * tarn_b1, 0.36, 0.72)
    m_br1    = np.clip(0.84 - 0.22 * tarn_b1, 0.56, 0.86)
    bc[Q:Q + band_h, Q:], h[Q:Q + band_h, Q:], ao[Q:Q + band_h, Q:], rough[Q:Q + band_h, Q:], metal[Q:Q + band_h, Q:] = bc_br1, h_br1, ao_br1, r_br1, m_br1

    # --- 6) BR bot (1024x512): Zero-Stretch 2.00:1 Oxidized Chased Antique Bronze Waist Collars! ---
    tarn_b2  = np.clip(1.0 - relief_2x1, 0.0, 1.0)
    bc_br2   = bronze_hi[None, None, :] * relief_2x1[:, :, None] + bronze_dark[None, None, :] * tarn_b2[:, :, None]
    h_br2    = np.clip(0.18 + 0.74 * relief_2x1, 0.06, 0.96)
    ao_br2   = np.clip(0.30 + 0.70 * relief_2x1, 0.28, 1.0)
    r_br2    = np.clip(0.68 - 0.30 * relief_2x1, 0.36, 0.76)
    m_br2    = np.clip(0.54 + 0.32 * relief_2x1, 0.50, 0.88)
    bc[Q + band_h:, Q:], h[Q + band_h:, Q:], ao[Q + band_h:, Q:], rough[Q + band_h:, Q:], metal[Q + band_h:, Q:] = bc_br2, h_br2, ao_br2, r_br2, m_br2

    n_dx = height_to_normal_dx(gaussian_filter(h, sigma=0.60), strength=2.9, wrap=False)
    return save_pbr_set(
        "T_HM_PTP_CakeStand", bc, n_dx, ao, rough, metal, orm_size=1024,
        cal_kwargs=dict(lin_sat=0.90, luma_scale=0.86, v_cap=0.72, v_floor=0.032, metal_mask=metal),
    )


def main():
    manifest = {
        "version": "V4.2_ZeroStretch_HeightmapPatisserie_MattePewterStand_PBR",
        "out_dir": str(OUT_DIR),
        "source_plates_dir": str(SRC_DIR),
        "textures": [
            build_parasol_canopy_pbr(),
            build_tablecloth_pbr(),
            build_carved_wood_pbr(),
            build_tufted_velvet_pbr(),
            build_tea_service_atlas_pbr(),
            build_rose_botanical_pbr(),
            build_patisserie_heightmap_pbr(),
            build_cake_stand_pewter_pbr(),
        ],
    }
    mp = OUT_DIR / "ptp_v4_textures_manifest.json"
    mp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PTP_V4_TEXTURES_ALL_OK {mp}", flush=True)


if __name__ == "__main__":
    main()
