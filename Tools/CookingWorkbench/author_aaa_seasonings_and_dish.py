"""Blender 5.1 AAA Photorealistic Authoring — 4 Chef Shop Seasonings + Tomato Stir-Fry Pork + Live Wok Food Pieces.

Upgrades all 4 seasonings (Salt, Sugar, Oil, Vinegar), the plated hero dish (西红柿小炒肉),
serving plate, and live wok pieces from flat 0-texture primitives to AAA photorealistic tavern props:
  - 2 shared 2048x2048 PBR texture atlases (BaseColor + DirectX Normal + ORM):
      1. T_Cook_Seasonings_{BC,N,ORM}.png  (Kiln-glazed stoneware, cobalt brush band, honey glaze drips,
         crazing cracks, cork pores, twisted hemp twine, aged inked parchment labels, crystalline salt/sugar,
         burgundy sealing wax, hammered aged brass)
      2. T_Cook_FoodDish_{BC,N,ORM}.png    (Hand-thrown iron-rimmed stoneware plate, marbled seared pork
         slices with Maillard wok-char, glossy crimson tomato skin & seed-chamber pulp, garlic-flecked
         tomato-oil sauce glaze, crisp diagonal green scallion rings)
  - Real two-layer hand-blown fluted glass cruet for SM_Seasoning_Oil (translucent outer glass wall +
    visible inner golden-amber rapeseed oil volume w/ concave meniscus + brass swan-neck spout + cork + tag)
  - High-craft sculpted details: potter's wheel ribs, 3-strand helical hemp twine, hanging parchment tags,
    organic melted burgundy wax drips on Vinegar jug, sculpted hollow wooden salt spoon & brass sugar scoop,
    natural low-settled granular cane sugar bed (NO cartoon cone!), thin curled seared pork slices & true
    crescent tomato wedges with inner flesh/seeds!
  - Exports 3 explicit LODs per mesh (SM_Seasoning_{Salt,Sugar,Oil,Vinegar}, SM_Dish_TomatoStirFryPork,
    SM_CookingPlate, SM_CookingPiece_{Meat,Tomato}) + renders 5 studio 512x512 RGBA transparent backpack icons.
"""
from __future__ import annotations

import json
import math
import random
import shutil
import sys
from pathlib import Path

import numpy as np

IS_TEX_ONLY = ("--gen-textures" in sys.argv)
IS_SHEET_ONLY = ("--compose-sheet" in sys.argv)
if IS_TEX_ONLY or IS_SHEET_ONLY:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
else:
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Vector

REPO_ROOT = Path(r"D:/FPS3D/FPSGAME")
SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish")
TEX_DIR = SRC_ROOT / "Textures"
EXPORT_DIR = SRC_ROOT / "Export"
ICON_SRC_DIR = SRC_ROOT / "Icons"
ICON_GAME_DIR = REPO_ROOT / "Content" / "ColdSteelData" / "Icons" / "CookingWorkbench20261207"
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207")

for d in (TEX_DIR, EXPORT_DIR, ICON_SRC_DIR, ICON_GAME_DIR, REVIEW_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Procedural 2K PBR Atlas Synthesis (NumPy + PIL -> BC / DirectX Normal / ORM)
# ---------------------------------------------------------------------------
def _fbm(h: int, w: int, octaves: int = 5, base_res: int = 8, seed: int = 42, tile: bool = True) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    tot = 0.0
    for o in range(octaves):
        gh = max(2, min(h, base_res * (2 ** o)))
        gw = max(2, min(w, base_res * (2 ** o)))
        grid = rng.random((gh, gw), dtype=np.float32)
        im = Image.fromarray((grid * 255.0).astype(np.uint8), mode="L").resize((w, h), Image.BICUBIC)
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * amp
        tot += amp
        amp *= 0.5
    out = acc / max(tot, 1e-6)
    return np.clip(out, 0.0, 1.0)


def _height_to_dx_normal(height: np.ndarray, strength: float = 3.0) -> np.ndarray:
    """Convert [0..1] heightmap to DirectX (UE5 green-down) RGB uint8 tangent normal map."""
    gx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    # DirectX tangent normal: +X right, -Y down (so +gy in image downward = -ny, inverted vs OpenGL)
    nx = -gx
    ny = gy
    nz = np.ones_like(height, dtype=np.float32)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def _load_cjk_font(size: int):
    candidates = [
        r"C:/Windows/Fonts/msyhbd.ttc",
        r"C:/Windows/Fonts/simhei.ttf",
        r"C:/Windows/Fonts/STXINGKA.TTF",
        r"C:/Windows/Fonts/simkai.ttf",
        r"C:/Windows/Fonts/simsun.ttc",
    ]
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _load_serif_font(size: int):
    candidates = [
        r"C:/Windows/Fonts/georgiab.ttf",
        r"C:/Windows/Fonts/timesbd.ttf",
        r"C:/Windows/Fonts/palab.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def generate_seasonings_atlas() -> tuple[Path, Path, Path]:
    """Build 2048x2048 4x2 tile PBR atlas for all 4 seasonings (zero cartoon flat colors!).

    UV layout (Blender V=0 bottom -> PIL y=H-1 bottom; each tile = 512x1024 px):
      Top row    (V in [0.5, 1.0], PIL y in [0, 1024]):
        Col 0 (U 0.00..0.25): Salt Stoneware Body (iron-speckled ash glaze + hand-brushed deep indigo band + wheel ribs + unglazed foot)
        Col 1 (U 0.25..0.50): Sugar Crock Body (kiln honey-amber glaze + dark drips + warm terracotta lower foot + vertical flutes)
        Col 2 (U 0.50..0.75): Vinegar Jug Body (dark roasted-espresso salt-glazed stoneware + mottled shoulder + clay foot)
        Col 3 (U 0.75..1.00): Wax & Oil Inner (top half: glossy burgundy sealing wax; bottom half: rich golden rapeseed oil)
      Bottom row (V in [0.0, 0.5], PIL y in [1024, 2048]):
        Col 0 (U 0.00..0.25): Salt & Sugar Granular Crystals (top half: sparkling coarse sea salt; bottom half: warm ivory-amber cane sugar)
        Col 1 (U 0.25..0.50): Aged Parchment Labels (4 crisp inked vintage tavern tags: 盐/SALT, 糖/SUGAR, 油/OIL, 醋/VINEGAR)
        Col 2 (U 0.50..0.75): Natural Porous Cork (top half) & Twisted Hemp Twine (bottom half)
        Col 3 (U 0.75..1.00): Turned Dark Walnut Wood (top half: lids/spoon) & Aged Forged Brass (bottom half: spout/scoop/collar)
    """
    S = 2048
    bc = np.zeros((S, S, 3), dtype=np.float32)
    hmap = np.full((S, S), 0.5, dtype=np.float32)
    ao = np.ones((S, S), dtype=np.float32)
    rough = np.full((S, S), 0.5, dtype=np.float32)
    metal = np.zeros((S, S), dtype=np.float32)

    def set_tile(x0, y0, w, h, rgb, ht, ao_t, rg_t, mt_t=None):
        bc[y0:y0+h, x0:x0+w] = np.clip(rgb, 0.0, 1.0)
        hmap[y0:y0+h, x0:x0+w] = np.clip(ht, 0.0, 1.0)
        ao[y0:y0+h, x0:x0+w] = np.clip(ao_t, 0.0, 1.0)
        rough[y0:y0+h, x0:x0+w] = np.clip(rg_t, 0.04, 0.98)
        if mt_t is not None:
            metal[y0:y0+h, x0:x0+w] = np.clip(mt_t, 0.0, 1.0)

    W, H = 512, 1024
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]  # 0=rim(top), 1=foot(bottom)
    xx = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]

    # --- Tile (0,0): SALT STONEWARE CELLAR ---
    n1 = _fbm(H, W, 6, 8, seed=101)
    n2 = _fbm(H, W, 5, 32, seed=102)
    speck = (_fbm(H, W, 3, 96, seed=103) > 0.79).astype(np.float32)
    wheel = 0.5 + 0.5 * np.sin(yy * 2.0 * math.pi * 26.0 + n1 * 1.4)
    # Warm stone-ash ceramic base
    base = np.stack([
        0.64 + 0.10 * n1 - 0.06 * n2,
        0.60 + 0.09 * n1 - 0.06 * n2,
        0.52 + 0.08 * n1 - 0.05 * n2,
    ], axis=-1)
    # Iron kiln speckles
    base -= speck[..., None] * np.array([0.28, 0.24, 0.20], dtype=np.float32)
    # Hand-brushed deep indigo/cobalt band in mid-belly (organic brush wobble!)
    wob = (n1 - 0.5) * 0.055
    band_top = 0.38 + wob
    band_bot = 0.62 + wob * 0.8
    band_m = np.clip((yy - band_top) * 42.0, 0.0, 1.0) * np.clip((band_bot - yy) * 42.0, 0.0, 1.0)
    # Fine accent pinstripe above & below cobalt band
    pin1 = np.exp(-((yy - (band_top - 0.042)) / 0.008) ** 2) * 0.85
    pin2 = np.exp(-((yy - (band_bot + 0.042)) / 0.008) ** 2) * 0.85
    cobalt_m = np.clip(band_m + pin1 + pin2, 0.0, 1.0)
    brush_str = 0.82 + 0.30 * _fbm(H, W, 4, 16, seed=104)
    cobalt_col = np.stack([
        0.095 + 0.05 * n2,
        0.185 + 0.06 * n2,
        0.315 + 0.09 * n1,
    ], axis=-1) * brush_str[..., None]
    col = base * (1.0 - cobalt_m[..., None]) + cobalt_col * cobalt_m[..., None]
    # Unglazed raw toasted stoneware foot (bottom 15%)
    foot_m = np.clip((yy - 0.83 + (n1 - 0.5) * 0.04) * 28.0, 0.0, 1.0)
    foot_col = np.stack([0.42 + 0.08 * n2, 0.33 + 0.07 * n2, 0.25 + 0.06 * n2], axis=-1)
    col = col * (1.0 - foot_m[..., None]) + foot_col * foot_m[..., None]
    # Slight rim kiln browning
    rim_m = np.exp(-(yy / 0.055) ** 2) * 0.45
    col = col * (1.0 - rim_m[..., None]) + np.array([0.36, 0.25, 0.16]) * rim_m[..., None]
    ht = 0.5 + 0.14 * (wheel - 0.5) + 0.08 * (n2 - 0.5) - 0.10 * speck + 0.06 * foot_m * (n2 - 0.5)
    rg = (0.24 + 0.12 * n2 - 0.05 * cobalt_m) * (1.0 - foot_m) + (0.84 + 0.08 * n2) * foot_m
    ao_t = 0.96 - 0.12 * foot_m - 0.06 * (1.0 - wheel)
    set_tile(0, 0, W, H, col, ht, ao_t, rg)

    # --- Tile (1,0): SUGAR HONEY-GLAZED STONEWARE CROCK ---
    n1 = _fbm(H, W, 6, 8, seed=201)
    n2 = _fbm(H, W, 5, 28, seed=202)
    flute = 0.5 + 0.5 * np.cos(xx * 2.0 * math.pi * 16.0)
    flute_zone = np.clip((yy - 0.36) * 14.0, 0.0, 1.0) * np.clip((0.86 - yy) * 14.0, 0.0, 1.0)
    # Warm honey-caramel stoneware glaze over toasted terracotta
    drip_wave = 0.46 + 0.11 * np.sin(xx * 2.0 * math.pi * 7.0 + 0.8) + 0.07 * np.sin(xx * 2.0 * math.pi * 13.0) + (n1 - 0.5) * 0.10
    upper_glaze = np.clip((drip_wave - yy) * 26.0, 0.0, 1.0)
    clay_lower = np.stack([0.46 + 0.10 * n1, 0.26 + 0.07 * n1, 0.13 + 0.04 * n2], axis=-1)
    honey_upper = np.stack([0.48 + 0.12 * n1, 0.24 + 0.08 * n2, 0.075 + 0.04 * n2], axis=-1)
    # Darker caramelized shoulder drip pooling
    drip_edge = np.exp(-((yy - drip_wave) / 0.025) ** 2)
    col = clay_lower * (1.0 - upper_glaze[..., None]) + honey_upper * upper_glaze[..., None]
    col = col * (1.0 - 0.38 * drip_edge[..., None]) + np.array([0.16, 0.075, 0.03]) * (0.38 * drip_edge[..., None])
    # Darken inside flute valleys
    col *= (1.0 - 0.16 * flute_zone[..., None] * (1.0 - flute[..., None]))
    foot_m = np.clip((yy - 0.85 + (n2 - 0.5) * 0.03) * 28.0, 0.0, 1.0)
    col = col * (1.0 - foot_m[..., None]) + np.array([0.32, 0.20, 0.12]) * foot_m[..., None]
    ht = 0.5 + 0.22 * flute_zone * (flute - 0.5) + 0.09 * upper_glaze + 0.07 * (n2 - 0.5) + 0.06 * drip_edge
    rg = (0.20 + 0.10 * n2) * upper_glaze + (0.44 + 0.14 * n2) * (1.0 - upper_glaze)
    rg = rg * (1.0 - foot_m) + 0.86 * foot_m
    ao_t = 0.96 - 0.18 * flute_zone * (1.0 - flute) - 0.12 * foot_m
    set_tile(512, 0, W, H, col, ht, ao_t, rg)

    # --- Tile (2,0): VINEGAR DARK ESPRESSO SALT-GLAZED JUG ---
    n1 = _fbm(H, W, 6, 8, seed=301)
    n2 = _fbm(H, W, 5, 36, seed=302)
    wheel = 0.5 + 0.5 * np.sin(yy * 2.0 * math.pi * 32.0 + n1 * 1.2)
    # Rich dark-chestnut/espresso salt glaze (lighter chestnut highlights on shoulder, dark kiln umber below)
    shld = np.exp(-((yy - 0.34) / 0.22) ** 2)
    col = np.stack([
        0.13 + 0.12 * shld + 0.06 * n1 - 0.03 * n2,
        0.075 + 0.065 * shld + 0.04 * n1 - 0.02 * n2,
        0.045 + 0.035 * shld + 0.025 * n1,
    ], axis=-1)
    # Subtle toasted stoneware foot
    foot_m = np.clip((yy - 0.84 + (n1 - 0.5) * 0.04) * 26.0, 0.0, 1.0)
    foot_c = np.stack([0.28 + 0.06 * n2, 0.19 + 0.05 * n2, 0.13 + 0.04 * n2], axis=-1)
    col = col * (1.0 - foot_m[..., None]) + foot_c * foot_m[..., None]
    # Salt-glaze orange-peel micro-pitting
    peel = _fbm(H, W, 4, 64, seed=303)
    ht = 0.5 + 0.10 * (wheel - 0.5) + 0.11 * (peel - 0.5) + 0.05 * (n2 - 0.5)
    rg = (0.22 + 0.12 * peel) * (1.0 - foot_m) + (0.82 + 0.08 * n2) * foot_m
    ao_t = 0.95 - 0.10 * foot_m - 0.05 * (1.0 - wheel)
    set_tile(1024, 0, W, H, col, ht, ao_t, rg)

    # --- Tile (3,0): TOP HALF = BURGUNDY SEALING WAX, BOTTOM HALF = GOLDEN RAPESEED OIL ---
    H2 = 512
    nw = _fbm(H2, W, 5, 14, seed=401)
    nw2 = _fbm(H2, W, 4, 40, seed=402)
    wax_col = np.stack([
        0.38 + 0.12 * nw - 0.05 * nw2,
        0.045 + 0.025 * nw,
        0.038 + 0.022 * nw,
    ], axis=-1)
    set_tile(1536, 0, W, H2, wax_col, 0.5 + 0.14 * (nw - 0.5), np.full((H2, W), 0.96, np.float32), 0.19 + 0.10 * nw2)

    # Golden cold-pressed rapeseed oil (luminous clear golden-amber so it shines brightly through blown glass!)
    yy2 = np.linspace(0.0, 1.0, H2, dtype=np.float32)[:, None]
    no = _fbm(H2, W, 4, 10, seed=403)
    oil_col = np.stack([
        0.92 - 0.14 * yy2 + 0.06 * no,
        0.60 - 0.16 * yy2 + 0.05 * no,
        0.055 + 0.025 * no,
    ], axis=-1)
    set_tile(1536, 512, W, H2, oil_col, 0.5 + 0.03 * (no - 0.5), np.full((H2, W), 0.98, np.float32), np.full((H2, W), 0.06, np.float32))

    # --- Tile (0,1): TOP HALF = COARSE SEA SALT CRYSTALS, BOTTOM HALF = WARM CANE SUGAR CRYSTALS ---
    rng = np.random.default_rng(501)
    salt_gr = _fbm(H2, W, 5, 48, seed=502)
    salt_fl = _fbm(H2, W, 3, 128, seed=503)
    sparkle = (rng.random((H2, W)) > 0.93).astype(np.float32)
    salt_col = np.stack([
        0.84 + 0.10 * salt_gr + 0.06 * sparkle,
        0.84 + 0.10 * salt_gr + 0.06 * sparkle,
        0.82 + 0.11 * salt_gr + 0.06 * sparkle,
    ], axis=-1)
    salt_ht = 0.35 + 0.45 * salt_gr + 0.20 * salt_fl
    salt_rg = 0.48 - 0.30 * sparkle - 0.12 * salt_fl
    set_tile(0, 1024, W, H2, salt_col, salt_ht, 0.78 + 0.22 * salt_gr, salt_rg)

    sug_gr = _fbm(H2, W, 5, 56, seed=504)
    sug_fl = _fbm(H2, W, 3, 140, seed=505)
    sug_sp = (rng.random((H2, W)) > 0.91).astype(np.float32)
    # Warm unbleached golden-ivory cane sugar crystals
    sug_col = np.stack([
        0.82 + 0.11 * sug_gr + 0.05 * sug_sp,
        0.72 + 0.11 * sug_gr + 0.05 * sug_sp,
        0.52 + 0.10 * sug_gr + 0.05 * sug_sp,
    ], axis=-1)
    sug_ht = 0.32 + 0.46 * sug_gr + 0.22 * sug_fl
    sug_rg = 0.44 - 0.28 * sug_sp - 0.12 * sug_fl
    set_tile(0, 1536, W, H2, sug_col, sug_ht, 0.76 + 0.24 * sug_gr, sug_rg)

    # --- Tile (1,1): 4 ANTIQUE HAND-STAMPED PARCHMENT SPICE LABELS (512x256 each!) ---
    lbl_img = Image.new("RGB", (W, H), (206, 186, 148))
    np_p = _fbm(H, W, 5, 18, seed=601)
    np_f = _fbm(H, W, 4, 64, seed=602)
    parch = np.stack([
        0.76 - 0.14 * np_p + 0.04 * np_f,
        0.67 - 0.15 * np_p + 0.03 * np_f,
        0.50 - 0.14 * np_p + 0.02 * np_f,
    ], axis=-1)
    lbl_img = Image.fromarray(np.clip(parch * 255.0, 0, 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(lbl_img)
    f_big = _load_cjk_font(76)
    f_sub = _load_serif_font(26)
    f_tiny = _load_serif_font(18)

    label_specs = [
        (0,   "细海盐", "SEA SALT",       (34, 62, 102), (48, 36, 26)),
        (256, "细蔗糖", "CANE SUGAR",     (126, 72, 24), (52, 34, 22)),
        (512, "菜籽油", "RAPESEED OIL",   (142, 92, 18), (48, 34, 20)),
        (768, "陈酿醋", "AGED VINEGAR",   (112, 26, 24), (44, 28, 22)),
    ]
    for y_off, zh, en, accent_c, ink_c in label_specs:
        # Deckled tea-stained edge darkening
        draw.rectangle([8, y_off + 8, W - 9, y_off + 247], outline=(118, 92, 62), width=4)
        draw.rectangle([18, y_off + 18, W - 19, y_off + 237], outline=accent_c, width=3)
        draw.rectangle([26, y_off + 26, W - 27, y_off + 229], outline=ink_c, width=1)
        # Corner diamond ornaments
        for cx in (34, W - 35):
            for cy in (y_off + 34, y_off + 221):
                draw.polygon([(cx, cy - 6), (cx + 6, cy), (cx, cy + 6), (cx - 6, cy)], fill=accent_c)
        # Centered Chinese calligraphy + English apothecary subtitle
        bb = draw.textbbox((0, 0), zh, font=f_big)
        tw = bb[2] - bb[0]
        draw.text(((W - tw) // 2, y_off + 46), zh, font=f_big, fill=ink_c)
        draw.line([(84, y_off + 148), (W - 84, y_off + 148)], fill=accent_c, width=2)
        bb2 = draw.textbbox((0, 0), en, font=f_sub)
        tw2 = bb2[2] - bb2[0]
        draw.text(((W - tw2) // 2, y_off + 160), en, font=f_sub, fill=accent_c)
        sub_b = "BARNABY'S TAVERN LARDER"
        bb3 = draw.textbbox((0, 0), sub_b, font=f_tiny)
        draw.text(((W - (bb3[2] - bb3[0])) // 2, y_off + 196), sub_b, font=f_tiny, fill=(92, 72, 52))

    lbl_arr = np.asarray(lbl_img, dtype=np.float32) / 255.0
    lbl_ht = 0.5 + 0.10 * (np_f - 0.5) + 0.05 * (np_p - 0.5)
    lbl_rg = 0.80 + 0.12 * np_p
    set_tile(512, 1024, W, H, lbl_arr, lbl_ht, 0.90 + 0.10 * np_f, lbl_rg)

    # --- Tile (2,1): TOP HALF = POROUS NATURAL CORK, BOTTOM HALF = TWISTED HEMP TWINE ---
    nc1 = _fbm(H2, W, 5, 24, seed=701)
    nc2 = _fbm(H2, W, 4, 72, seed=702)
    pores = (nc2 < 0.34).astype(np.float32)
    cork_col = np.stack([
        0.50 + 0.12 * nc1 - 0.22 * pores,
        0.34 + 0.09 * nc1 - 0.16 * pores,
        0.20 + 0.06 * nc1 - 0.10 * pores,
    ], axis=-1)
    set_tile(1024, 1024, W, H2, cork_col, 0.58 - 0.34 * pores + 0.08 * (nc1 - 0.5), 0.95 - 0.35 * pores, 0.82 + 0.14 * pores)

    # Diagonal multi-strand hemp twine
    xx2 = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    nt1 = _fbm(H2, W, 5, 32, seed=703)
    twist = 0.5 + 0.5 * np.sin((xx2 * 18.0 + yy2 * 26.0) * 2.0 * math.pi + nt1 * 2.2)
    fiber = 0.5 + 0.5 * np.sin((xx2 * 54.0 - yy2 * 16.0) * 2.0 * math.pi + nt1 * 3.0)
    tw_col = np.stack([
        0.46 + 0.14 * twist + 0.05 * fiber - 0.08 * nt1,
        0.37 + 0.11 * twist + 0.04 * fiber - 0.07 * nt1,
        0.23 + 0.08 * twist + 0.03 * fiber - 0.05 * nt1,
    ], axis=-1)
    set_tile(1024, 1536, W, H2, tw_col, 0.35 + 0.45 * twist + 0.12 * fiber, 0.72 + 0.28 * twist, 0.86 + 0.08 * (1.0 - twist))

    # --- Tile (3,1): TOP HALF = OILED DARK WALNUT WOOD, BOTTOM HALF = HAND-FORGED AGED BRASS ---
    nw1 = _fbm(H2, W, 5, 10, seed=801)
    nw2 = _fbm(H2, W, 4, 48, seed=802)
    grain = 0.5 + 0.5 * np.sin((xx2 * 12.0 + nw1 * 2.8) * 2.0 * math.pi)
    wood_col = np.stack([
        0.16 + 0.09 * grain + 0.04 * nw2,
        0.095 + 0.055 * grain + 0.025 * nw2,
        0.052 + 0.030 * grain + 0.015 * nw2,
    ], axis=-1)
    set_tile(1536, 1024, W, H2, wood_col, 0.5 + 0.16 * (grain - 0.5) + 0.06 * (nw2 - 0.5), 0.86 + 0.14 * grain, 0.48 + 0.18 * (1.0 - grain))

    nb1 = _fbm(H2, W, 5, 18, seed=803)
    nb2 = _fbm(H2, W, 4, 52, seed=804)
    patina = np.clip((nb1 - 0.62) * 3.0, 0.0, 1.0)
    brass_col = np.stack([
        0.64 - 0.24 * patina + 0.08 * nb2,
        0.46 - 0.18 * patina + 0.06 * nb2,
        0.18 - 0.06 * patina + 0.04 * nb2,
    ], axis=-1)
    set_tile(1536, 1536, W, H2, brass_col, 0.5 + 0.14 * (nb2 - 0.5), 0.92 - 0.16 * patina,
             0.26 + 0.28 * patina + 0.08 * nb2, np.full((H2, W), 0.90, np.float32) - 0.35 * patina)

    bc_path = TEX_DIR / "T_Cook_Seasonings_BC.png"
    n_path = TEX_DIR / "T_Cook_Seasonings_N.png"
    orm_path = TEX_DIR / "T_Cook_Seasonings_ORM.png"

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(bc_path)
    Image.fromarray(_height_to_dx_normal(hmap, strength=4.2), mode="RGB").save(n_path)
    orm = np.stack([ao, rough, metal], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(orm_path)
    return bc_path, n_path, orm_path


def generate_food_dish_atlas() -> tuple[Path, Path, Path]:
    """Build 2048x2048 2x2 tile PBR atlas for Tomato Stir-Fry Pork, Wok Pieces & Artisan Plate.

    Quadrants (1024x1024 each):
      TL (U 0.0..0.5, V 0.5..1.0): Marbled Seared Pork Slice (realistic muscle fibers, ivory fat band, golden-brown Maillard wok-char!)
      TR (U 0.5..1.0, V 0.5..1.0): Ripe Tomato Wedge (left half: glossy crimson skin; right half: translucent red flesh + pale seed chambers & seeds!)
      BL (U 0.0..0.5, V 0.0..0.5): Artisanal Stoneware Plate (warm cream speckled inner glaze + hand-toasted iron-brown outer rim!)
      BR (U 0.5..1.0, V 0.0..0.5): Rich Glossy Tomato-Oil Glaze Sauce (left half: deep red-orange reduced jus w/ garlic flecks) + Fresh Green Scallions (right half)
    """
    S = 2048
    Q = 1024
    bc = np.zeros((S, S, 3), dtype=np.float32)
    hmap = np.full((S, S), 0.5, dtype=np.float32)
    ao = np.ones((S, S), dtype=np.float32)
    rough = np.full((S, S), 0.4, dtype=np.float32)
    metal = np.zeros((S, S), dtype=np.float32)

    yy = np.linspace(0.0, 1.0, Q, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, Q, dtype=np.float32)[None, :]

    # --- TL: MARBLED WOK-SEARED PORK SLICE ---
    n1 = _fbm(Q, Q, 6, 10, seed=901)
    n2 = _fbm(Q, Q, 5, 36, seed=902)
    fibers = 0.5 + 0.5 * np.sin((yy * 38.0 + n1 * 4.5) * 2.0 * math.pi)
    # Realistic pork loin/belly lean-to-fat marbling ribbon near one edge (xx < 0.28)
    fat_edge = np.clip((0.28 + (n1 - 0.5) * 0.14 - xx) * 14.0, 0.0, 1.0)
    vein = np.clip((n2 - 0.68) * 5.0, 0.0, 1.0) * 0.45
    fat_m = np.clip(fat_edge + vein, 0.0, 1.0)
    # Maillard caramelized sear + crispy wok-char spots!
    sear = np.clip((n1 - 0.52) * 3.0, 0.0, 1.0)
    char = np.clip((n2 - 0.72) * 4.5, 0.0, 1.0) * sear
    lean = np.stack([
        0.48 - 0.14 * sear - 0.18 * char + 0.08 * fibers,
        0.22 - 0.09 * sear - 0.10 * char + 0.05 * fibers,
        0.13 - 0.06 * sear - 0.06 * char + 0.03 * fibers,
    ], axis=-1)
    fat = np.stack([
        0.78 - 0.18 * sear + 0.05 * n2,
        0.64 - 0.22 * sear + 0.05 * n2,
        0.44 - 0.20 * sear + 0.04 * n2,
    ], axis=-1)
    pork_col = lean * (1.0 - fat_m[..., None]) + fat * fat_m[..., None]
    # Glossy stir-fry oil sheen (roughness 0.18..0.34!)
    pork_ht = 0.5 + 0.18 * (fibers - 0.5) + 0.14 * (n2 - 0.5) - 0.08 * char
    pork_rg = 0.20 + 0.14 * (1.0 - fibers) + 0.18 * char
    bc[0:Q, 0:Q] = np.clip(pork_col, 0, 1)
    hmap[0:Q, 0:Q] = np.clip(pork_ht, 0, 1)
    ao[0:Q, 0:Q] = np.clip(0.86 + 0.14 * fibers - 0.15 * char, 0, 1)
    rough[0:Q, 0:Q] = np.clip(pork_rg, 0.10, 0.75)

    # --- TR: RIPE TOMATO WEDGE (LEFT = GLOSSY SKIN, RIGHT = JUICY FLESH & SEEDS!) ---
    nt1 = _fbm(Q, Q, 5, 14, seed=911)
    nt2 = _fbm(Q, Q, 5, 44, seed=912)
    is_flesh = (xx >= 0.5).astype(np.float32)
    # Glossy crimson tomato skin with subtle blanched softening
    skin = np.stack([
        0.76 + 0.12 * nt1 - 0.06 * nt2,
        0.10 + 0.06 * nt1,
        0.04 + 0.03 * nt2,
    ], axis=-1)
    # Juicy translucent pulp + golden-tan tomato seeds + pale fibrous septa
    seed_cells = (_fbm(Q, Q, 3, 72, seed=913) > 0.76).astype(np.float32)
    septa = np.clip((nt1 - 0.62) * 4.0, 0.0, 1.0) * 0.55
    flesh = np.stack([
        0.72 + 0.12 * septa + 0.12 * seed_cells - 0.10 * nt2,
        0.16 + 0.22 * septa + 0.44 * seed_cells - 0.04 * nt2,
        0.07 + 0.12 * septa + 0.14 * seed_cells,
    ], axis=-1)
    tom_col = skin * (1.0 - is_flesh[..., None]) + flesh * is_flesh[..., None]
    tom_ht = (0.52 + 0.06 * (nt2 - 0.5)) * (1.0 - is_flesh) + (0.48 + 0.18 * (nt2 - 0.5) + 0.18 * seed_cells) * is_flesh
    tom_rg = (0.14 + 0.08 * nt2) * (1.0 - is_flesh) + (0.10 + 0.10 * septa + 0.06 * nt2) * is_flesh
    bc[0:Q, Q:S] = np.clip(tom_col, 0, 1)
    hmap[0:Q, Q:S] = np.clip(tom_ht, 0, 1)
    ao[0:Q, Q:S] = np.clip(0.94 - 0.12 * is_flesh * (1.0 - nt1), 0, 1)
    rough[0:Q, Q:S] = np.clip(tom_rg, 0.06, 0.55)

    # --- BL: ARTISAN HAND-THROWN STONEWARE PLATE (RADIAL MAPPED!) ---
    dx = xx - 0.5
    dy = yy - 0.5
    rad = np.sqrt(dx * dx + dy * dy) * 2.0  # 0 at center -> 1 at outer rim
    np1 = _fbm(Q, Q, 6, 10, seed=921)
    np2 = _fbm(Q, Q, 5, 42, seed=922)
    sp = (_fbm(Q, Q, 3, 96, seed=923) > 0.78).astype(np.float32)
    ring = 0.5 + 0.5 * np.sin(rad * 2.0 * math.pi * 16.0 + np1 * 1.1)
    rim_m = np.clip((rad - 0.80 + (np1 - 0.5) * 0.04) * 18.0, 0.0, 1.0)
    cream = np.stack([
        0.74 + 0.08 * np1 - 0.04 * np2 - 0.24 * sp,
        0.70 + 0.08 * np1 - 0.04 * np2 - 0.22 * sp,
        0.61 + 0.07 * np1 - 0.04 * np2 - 0.18 * sp,
    ], axis=-1)
    iron_rim = np.stack([
        0.32 + 0.09 * np1 - 0.05 * np2,
        0.16 + 0.06 * np1 - 0.03 * np2,
        0.09 + 0.04 * np1,
    ], axis=-1)
    pl_col = cream * (1.0 - rim_m[..., None]) + iron_rim * rim_m[..., None]
    pl_ht = 0.5 + 0.08 * (ring - 0.5) + 0.06 * (np2 - 0.5) - 0.08 * sp
    pl_rg = (0.24 + 0.10 * np2) * (1.0 - rim_m) + (0.48 + 0.14 * np2) * rim_m
    bc[Q:S, 0:Q] = np.clip(pl_col, 0, 1)
    hmap[Q:S, 0:Q] = np.clip(pl_ht, 0, 1)
    ao[Q:S, 0:Q] = np.clip(0.96 - 0.08 * rim_m, 0, 1)
    rough[Q:S, 0:Q] = np.clip(pl_rg, 0.12, 0.80)

    # --- BR: LEFT = RICH REDUCED TOMATO-OIL JUS SAUCE, RIGHT = FRESH SCALLION & GARLIC ---
    ns1 = _fbm(Q, Q, 5, 16, seed=931)
    ns2 = _fbm(Q, Q, 4, 52, seed=932)
    is_scal = (xx >= 0.5).astype(np.float32)
    # Deep glossy caramelized red-amber tomato oil jus with tiny golden garlic flecks!
    oil_spot = (ns1 > 0.64).astype(np.float32)
    garlic = (_fbm(Q, Q, 3, 96, seed=933) > 0.85).astype(np.float32)
    sauce = np.stack([
        0.58 + 0.18 * oil_spot + 0.24 * garlic - 0.12 * ns2,
        0.12 + 0.22 * oil_spot + 0.56 * garlic - 0.04 * ns2,
        0.025 + 0.04 * oil_spot + 0.28 * garlic,
    ], axis=-1)
    # Fresh emerald green scallions with pale-white inner leaf ribs
    rib = 0.5 + 0.5 * np.sin((yy * 28.0 + ns1 * 2.0) * 2.0 * math.pi)
    scal = np.stack([
        0.10 + 0.16 * ns1 + 0.08 * rib,
        0.44 + 0.16 * ns1 + 0.10 * rib,
        0.08 + 0.08 * ns1 + 0.04 * rib,
    ], axis=-1)
    br_col = sauce * (1.0 - is_scal[..., None]) + scal * is_scal[..., None]
    br_ht = (0.5 + 0.12 * (ns2 - 0.5) + 0.10 * garlic) * (1.0 - is_scal) + (0.5 + 0.14 * (rib - 0.5)) * is_scal
    br_rg = (0.07 + 0.07 * (1.0 - oil_spot) + 0.12 * garlic) * (1.0 - is_scal) + (0.28 + 0.10 * ns2) * is_scal
    bc[Q:S, Q:S] = np.clip(br_col, 0, 1)
    hmap[Q:S, Q:S] = np.clip(br_ht, 0, 1)
    ao[Q:S, Q:S] = np.clip(0.95 - 0.06 * ns2, 0, 1)
    rough[Q:S, Q:S] = np.clip(br_rg, 0.05, 0.60)

    bc_path = TEX_DIR / "T_Cook_FoodDish_BC.png"
    n_path = TEX_DIR / "T_Cook_FoodDish_N.png"
    orm_path = TEX_DIR / "T_Cook_FoodDish_ORM.png"

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(bc_path)
    Image.fromarray(_height_to_dx_normal(hmap, strength=3.6), mode="RGB").save(n_path)
    orm = np.stack([ao, rough, metal], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(orm_path)
    return bc_path, n_path, orm_path


# ---------------------------------------------------------------------------
# 2. High-Craft BMesh Builder (Explicit Per-Part UV Atlas Mapping, Watertight!)
# ---------------------------------------------------------------------------
def ue_to_bl(x_cm: float, y_cm: float, z_cm: float) -> Vector:
    return Vector((x_cm * 0.01, -y_cm * 0.01, z_cm * 0.01))


class HighCraftMesh:
    """Builds smooth, watertight high-craft meshes with explicit UV atlas tiles per sub-part."""

    def __init__(self, name: str):
        self.name = name
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.mat_slots: list[str] = []

    def _mat_idx(self, mat_name: str) -> int:
        if mat_name not in self.mat_slots:
            self.mat_slots.append(mat_name)
        return self.mat_slots.index(mat_name)

    def add_lathed(self, cx: float, cy: float, z0: float, profile: list[tuple[float, float]],
                   segs: int, mat: str, uv_rect: tuple[float, float, float, float],
                   cap_bottom: bool = True, cap_top: bool = True,
                   flute_amp: float = 0.0, flute_n: int = 16, flute_z: tuple[float, float] = (0.0, 999.0),
                   rib_amp: float = 0.0, rib_freq: float = 18.0,
                   pose: Matrix | None = None, radial_uv: bool = False):
        """Lathed surface with optional optical fluting & potter's-wheel micro-ribs, clean seam-free UV mapping."""
        mi = self._mat_idx(mat)
        u0, v0, u1, v1 = uv_rect
        rings = []
        z_min = profile[0][0]
        z_max = max(z_min + 1e-4, profile[-1][0])
        # Compute arc length along profile for distortion-free V
        arcs = [0.0]
        for i in range(1, len(profile)):
            dz = profile[i][0] - profile[i - 1][0]
            dr = profile[i][1] - profile[i - 1][1]
            arcs.append(arcs[-1] + math.hypot(dz, dr))
        tot_arc = max(arcs[-1], 1e-4)

        for idx, (dz, r) in enumerate(profile):
            ring = []
            frac = (dz - z_min) / (z_max - z_min)
            rib = rib_amp * math.sin(frac * 2.0 * math.pi * rib_freq)
            in_flute = (flute_z[0] <= dz <= flute_z[1]) and flute_amp > 0.0
            f_fade = 1.0
            if in_flute:
                span = max(0.5, flute_z[1] - flute_z[0])
                t = (dz - flute_z[0]) / span
                f_fade = math.sin(min(1.0, max(0.0, t)) * math.pi) ** 0.55
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                fl = flute_amp * f_fade * math.cos(a * flute_n) if in_flute else 0.0
                rr = max(0.04, r + rib + fl)
                pt = Vector((cx + math.cos(a) * rr, cy + math.sin(a) * rr, z0 + dz))
                if pose is not None:
                    pt = pose @ pt
                v = self.bm.verts.new(ue_to_bl(pt.x, pt.y, pt.z))
                ring.append((v, s / segs, arcs[idx] / tot_arc, math.cos(a) * rr, math.sin(a) * rr))
            rings.append(ring)

        max_r = max(p[1] for p in profile) + 1e-4
        for ri in range(len(rings) - 1):
            rA, rB = rings[ri], rings[ri + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                v00, uA0, tA, x00, y00 = rA[s]
                v10, uA1, _,  x10, y10 = rA[sn]
                v11, uB1, tB, x11, y11 = rB[sn]
                v01, uB0, _,  x01, y01 = rB[s]
                # Flip winding if needed; ue_to_bl mirrors Y so (v00, v01, v11, v10) faces outward!
                try:
                    f = self.bm.faces.new((v00, v01, v11, v10))
                except ValueError:
                    continue
                f.smooth = True
                f.material_index = mi
                # v_coord: profile[0]=bottom(v0), profile[-1]=top(v1)
                if radial_uv:
                    pts = [(x00, y00), (x01, y01), (x11, y11), (x10, y10)]
                    for lp, (px, py) in zip(f.loops, pts):
                        lu = u0 + (u1 - u0) * (0.5 + 0.48 * px / max_r)
                        lv = v0 + (v1 - v0) * (0.5 + 0.48 * py / max_r)
                        lp[self.uv_layer].uv = (lu, lv)
                else:
                    ua = s / segs
                    ub = (s + 1) / segs
                    va = v0 + (v1 - v0) * tA
                    vb = v0 + (v1 - v0) * tB
                    uvs = [
                        (u0 + (u1 - u0) * ua, va),
                        (u0 + (u1 - u0) * ua, vb),
                        (u0 + (u1 - u0) * ub, vb),
                        (u0 + (u1 - u0) * ub, va),
                    ]
                    for lp, uv in zip(f.loops, uvs):
                        lp[self.uv_layer].uv = uv

        if cap_bottom:
            c_pt = Vector((cx, cy, z0 + profile[0][0]))
            if pose is not None:
                c_pt = pose @ c_pt
            vc = self.bm.verts.new(ue_to_bl(c_pt.x, c_pt.y, c_pt.z))
            r0 = rings[0]
            for s in range(segs):
                sn = (s + 1) % segs
                try:
                    f = self.bm.faces.new((vc, r0[s][0], r0[sn][0]))
                    f.smooth = False
                    f.material_index = mi
                    for lp in f.loops:
                        lp[self.uv_layer].uv = (u0 + (u1 - u0) * 0.5, v0 + (v1 - v0) * 0.04)
                except ValueError:
                    pass

        if cap_top:
            c_pt = Vector((cx, cy, z0 + profile[-1][0]))
            if pose is not None:
                c_pt = pose @ c_pt
            vc = self.bm.verts.new(ue_to_bl(c_pt.x, c_pt.y, c_pt.z))
            rt = rings[-1]
            for s in range(segs):
                sn = (s + 1) % segs
                try:
                    f = self.bm.faces.new((vc, rt[sn][0], rt[s][0]))
                    f.smooth = False
                    f.material_index = mi
                    for lp in f.loops:
                        lp[self.uv_layer].uv = (u0 + (u1 - u0) * 0.5, v0 + (v1 - v0) * 0.96)
                except ValueError:
                    pass

    def add_hollow_vessel(self, cx: float, cy: float, z0: float, outer_profile: list[tuple[float, float]],
                          wall: float, segs: int, mat: str, uv_rect: tuple[float, float, float, float],
                          flute_amp: float = 0.0, flute_n: int = 16, flute_z: tuple[float, float] = (0.0, 999.0),
                          rib_amp: float = 0.0, rib_freq: float = 20.0, pose: Matrix | None = None,
                          radial_uv: bool = False):
        """Closed watertight thick-walled hollow vessel (outer wall + rounded lip + inner wall + bottom)."""
        z_bot, r_bot = outer_profile[0]
        z_top, r_top = outer_profile[-1]
        inner = []
        # Rounded thick rolled rim lip
        inner.append((z_top + wall * 0.18, max(0.3, r_top - wall * 0.45)))
        inner.append((z_top - wall * 0.12, max(0.25, r_top - wall)))
        # Inner cavity descending smoothly to thick base floor
        inner_floor_z = z_bot + max(wall * 1.15, 0.8)
        for dz, r in reversed(outer_profile[:-1]):
            if dz > inner_floor_z:
                inner.append((dz, max(0.25, r - wall)))
        inner.append((inner_floor_z, max(0.25, r_bot - wall * 1.1)))
        full_prof = list(outer_profile) + inner
        # Outer wall gets ribs/flutes; inner stays smooth
        mi = self._mat_idx(mat)
        u0, v0, u1, v1 = uv_rect
        n_out = len(outer_profile)
        rings = []
        z_min = outer_profile[0][0]
        z_max = max(z_min + 1e-4, outer_profile[-1][0])
        max_r = max(p[1] for p in outer_profile) + 1e-4

        for idx, (dz, r) in enumerate(full_prof):
            is_outer = idx < n_out
            frac = min(1.0, max(0.0, (dz - z_min) / (z_max - z_min)))
            rib = (rib_amp * math.sin(frac * 2.0 * math.pi * rib_freq)) if is_outer else 0.0
            in_flute = is_outer and (flute_z[0] <= dz <= flute_z[1]) and flute_amp > 0.0
            f_fade = 1.0
            if in_flute:
                span = max(0.5, flute_z[1] - flute_z[0])
                t = (dz - flute_z[0]) / span
                f_fade = math.sin(min(1.0, max(0.0, t)) * math.pi) ** 0.55
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                fl = flute_amp * f_fade * math.cos(a * flute_n) if in_flute else 0.0
                rr = max(0.08, r + rib + fl)
                pt = Vector((cx + math.cos(a) * rr, cy + math.sin(a) * rr, z0 + dz))
                if pose is not None:
                    pt = pose @ pt
                v = self.bm.verts.new(ue_to_bl(pt.x, pt.y, pt.z))
                ring.append((v, frac, math.cos(a) * rr, math.sin(a) * rr))
            rings.append(ring)

        for ri in range(len(rings) - 1):
            rA, rB = rings[ri], rings[ri + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                v00, fA, x00, y00 = rA[s]
                v10, _,  x10, y10 = rA[sn]
                v11, fB, x11, y11 = rB[sn]
                v01, _,  x01, y01 = rB[s]
                try:
                    f = self.bm.faces.new((v00, v01, v11, v10))
                except ValueError:
                    continue
                f.smooth = True
                f.material_index = mi
                if radial_uv:
                    for lp, (px, py) in zip(f.loops, [(x00, y00), (x01, y01), (x11, y11), (x10, y10)]):
                        lp[self.uv_layer].uv = (
                            u0 + (u1 - u0) * (0.5 + 0.48 * px / max_r),
                            v0 + (v1 - v0) * (0.5 + 0.48 * py / max_r),
                        )
                else:
                    ua, ub = s / segs, (s + 1) / segs
                    va = v0 + (v1 - v0) * fA
                    vb = v0 + (v1 - v0) * fB
                    for lp, uv in zip(f.loops, [
                        (u0 + (u1 - u0) * ua, va),
                        (u0 + (u1 - u0) * ua, vb),
                        (u0 + (u1 - u0) * ub, vb),
                        (u0 + (u1 - u0) * ub, va),
                    ]):
                        lp[self.uv_layer].uv = uv

        # Cap outer bottom & inner floor
        c_bot = Vector((cx, cy, z0 + z_bot))
        c_in = Vector((cx, cy, z0 + inner_floor_z))
        if pose is not None:
            c_bot = pose @ c_bot
            c_in = pose @ c_in
        vb_c = self.bm.verts.new(ue_to_bl(c_bot.x, c_bot.y, c_bot.z))
        vi_c = self.bm.verts.new(ue_to_bl(c_in.x, c_in.y, c_in.z))
        r0, r_end = rings[0], rings[-1]
        for s in range(segs):
            sn = (s + 1) % segs
            for tri, uv_c in (((vb_c, r0[s][0], r0[sn][0]), (0.5, 0.03)), ((vi_c, r_end[sn][0], r_end[s][0]), (0.5, 0.50))):
                try:
                    f = self.bm.faces.new(tri)
                    f.smooth = False
                    f.material_index = mi
                    for lp in f.loops:
                        lp[self.uv_layer].uv = (u0 + (u1 - u0) * uv_c[0], v0 + (v1 - v0) * uv_c[1])
                except ValueError:
                    pass

    def add_swept_tube(self, ctrl_pts: list[tuple[float, float, float]], radii: float | list[float],
                       segs: int, mat: str, uv_rect: tuple[float, float, float, float],
                       samples_per_seg: int = 8, cap_ends: bool = True, pose: Matrix | None = None):
        """Smooth Catmull-Rom parallel-transport swept tube (handles, spouts, twine, spoons, wax drips!)."""
        pts = [Vector(p) for p in ctrl_pts]
        if len(pts) < 2:
            return
        ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
        sampled = []
        for i in range(1, len(ext) - 2):
            p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
            steps = samples_per_seg if i < len(ext) - 3 else samples_per_seg + 1
            for k in range(steps):
                t = k / samples_per_seg
                t2, t3 = t * t, t * t * t
                q = 0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3)
                sampled.append(q)

        n = len(sampled)
        r_list = [float(radii)] * n if isinstance(radii, (int, float)) else [
            float(radii[min(len(radii) - 1, int(i / max(1, n - 1) * (len(radii) - 1)))]) for i in range(n)
        ]

        tans = []
        for i in range(n):
            d = sampled[min(n - 1, i + 1)] - sampled[max(0, i - 1)]
            tans.append(d.normalized() if d.length > 1e-6 else Vector((0, 0, 1)))
        ref = Vector((0, 0, 1)) if abs(tans[0].z) < 0.85 else Vector((1, 0, 0))
        norm = (ref - tans[0] * ref.dot(tans[0])).normalized()
        binorm = tans[0].cross(norm).normalized()

        mi = self._mat_idx(mat)
        u0, v0, u1, v1 = uv_rect
        rings = []
        for i in range(n):
            if i > 0:
                ax = tans[i - 1].cross(tans[i])
                if ax.length > 1e-6:
                    ang = math.acos(max(-1.0, min(1.0, tans[i - 1].dot(tans[i]))))
                    rot = Matrix.Rotation(ang, 3, ax.normalized())
                    norm = (rot @ norm).normalized()
                    binorm = tans[i].cross(norm).normalized()
            r = r_list[i]
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                p = sampled[i] + (norm * math.cos(a) + binorm * math.sin(a)) * r
                if pose is not None:
                    p = pose @ p
                ring.append(self.bm.verts.new(ue_to_bl(p.x, p.y, p.z)))
            rings.append(ring)

        for i in range(n - 1):
            va = v0 + (v1 - v0) * (i / (n - 1))
            vb = v0 + (v1 - v0) * ((i + 1) / (n - 1))
            for s in range(segs):
                sn = (s + 1) % segs
                try:
                    f = self.bm.faces.new((rings[i][s], rings[i + 1][s], rings[i + 1][sn], rings[i][sn]))
                    f.smooth = True
                    f.material_index = mi
                    ua, ub = u0 + (u1 - u0) * (s / segs), u0 + (u1 - u0) * ((s + 1) / segs)
                    for lp, uv in zip(f.loops, [(ua, va), (ua, vb), (ub, vb), (ub, va)]):
                        lp[self.uv_layer].uv = uv
                except ValueError:
                    pass

        if cap_ends:
            for ring, flip, pt in ((rings[0], False, sampled[0]), (rings[-1], True, sampled[-1])):
                c = pose @ pt if pose is not None else pt
                vc = self.bm.verts.new(ue_to_bl(c.x, c.y, c.z))
                for s in range(segs):
                    sn = (s + 1) % segs
                    tri = (vc, ring[sn], ring[s]) if flip else (vc, ring[s], ring[sn])
                    try:
                        f = self.bm.faces.new(tri)
                        f.smooth = True
                        f.material_index = mi
                        for lp in f.loops:
                            lp[self.uv_layer].uv = ((u0 + u1) * 0.5, (v0 + v1) * 0.5)
                    except ValueError:
                        pass

    def add_curved_label_patch(self, cx: float, cy: float, z0: float, z1: float,
                               radius_fn, yaw_center_deg: float, half_span_deg: float,
                               thick: float, mat: str, uv_rect: tuple[float, float, float, float],
                               u_segs: int = 16, v_segs: int = 6):
        """Thick curved parchment apothecary label hugging a curved ceramic belly cleanly with zero Z-fighting!"""
        mi = self._mat_idx(mat)
        u0, v0, u1, v1 = uv_rect
        outer_grid = []
        inner_grid = []
        for iv in range(v_segs + 1):
            tv = iv / v_segs
            zz = z0 + (z1 - z0) * tv
            rr = radius_fn(zz)
            row_o, row_i = [], []
            for iu in range(u_segs + 1):
                tu = iu / u_segs
                ang = math.radians(yaw_center_deg + (tu - 0.5) * 2.0 * half_span_deg)
                po = Vector((cx + math.cos(ang) * (rr + thick), cy + math.sin(ang) * (rr + thick), zz))
                pi = Vector((cx + math.cos(ang) * (rr + 0.06), cy + math.sin(ang) * (rr + 0.06), zz))
                row_o.append(self.bm.verts.new(ue_to_bl(po.x, po.y, po.z)))
                row_i.append(self.bm.verts.new(ue_to_bl(pi.x, pi.y, pi.z)))
            outer_grid.append(row_o)
            inner_grid.append(row_i)

        # Front face (facing viewer at -Y UE / +Y Blender: +X is viewer-LEFT, -X is viewer-RIGHT -> flip U = 1-tu!)
        for iv in range(v_segs):
            va = v0 + (v1 - v0) * (iv / v_segs)
            vb = v0 + (v1 - v0) * ((iv + 1) / v_segs)
            for iu in range(u_segs):
                ua = u0 + (u1 - u0) * (1.0 - iu / u_segs)
                ub = u0 + (u1 - u0) * (1.0 - (iu + 1) / u_segs)
                try:
                    f = self.bm.faces.new((outer_grid[iv][iu], outer_grid[iv + 1][iu], outer_grid[iv + 1][iu + 1], outer_grid[iv][iu + 1]))
                    f.smooth = True
                    f.material_index = mi
                    for lp, uv in zip(f.loops, [(ua, va), (ua, vb), (ub, vb), (ub, va)]):
                        lp[self.uv_layer].uv = uv
                except ValueError:
                    pass
                try:
                    fb = self.bm.faces.new((inner_grid[iv][iu], inner_grid[iv][iu + 1], inner_grid[iv + 1][iu + 1], inner_grid[iv + 1][iu]))
                    fb.smooth = True
                    fb.material_index = mi
                    for lp in fb.loops:
                        lp[self.uv_layer].uv = (u0 + 0.02, v0 + 0.02)
                except ValueError:
                    pass
        # Stitch 4 thin paper edges for watertight manifold
        for iu in range(u_segs):
            for rowA, rowB, rev in ((outer_grid[0], inner_grid[0], False), (outer_grid[-1], inner_grid[-1], True)):
                quad = (rowA[iu], rowA[iu + 1], rowB[iu + 1], rowB[iu]) if not rev else (rowA[iu], rowB[iu], rowB[iu + 1], rowA[iu + 1])
                try:
                    f = self.bm.faces.new(quad); f.material_index = mi
                    for lp in f.loops: lp[self.uv_layer].uv = (u0 + 0.02, v0 + 0.02)
                except ValueError:
                    pass
        for iv in range(v_segs):
            for col, rev in ((0, True), (u_segs, False)):
                quad = (outer_grid[iv][col], outer_grid[iv + 1][col], inner_grid[iv + 1][col], inner_grid[iv][col]) if not rev else (outer_grid[iv][col], inner_grid[iv][col], inner_grid[iv + 1][col], outer_grid[iv + 1][col])
                try:
                    f = self.bm.faces.new(quad); f.material_index = mi
                    for lp in f.loops: lp[self.uv_layer].uv = (u0 + 0.02, v0 + 0.02)
                except ValueError:
                    pass

    def add_hanging_tag(self, top_pt: Vector, normal_yaw_deg: float, w: float, h: float, thick: float,
                        mat: str, uv_rect: tuple[float, float, float, float], tilt_deg: float = 12.0):
        """Die-cut antique parchment hanging tag tied to bottle neck!"""
        mi = self._mat_idx(mat)
        u0, v0, u1, v1 = uv_rect
        pose = Matrix.Translation(top_pt) @ Euler((math.radians(tilt_deg), 0.0, math.radians(normal_yaw_deg))).to_matrix().to_4x4()
        # Local X = width, Local Z = -h..0, Local Y = -thick/2..+thick/2 (front at -Y facing viewer!)
        hw, ht = w * 0.5, thick * 0.5
        # Chamfered top tag corners
        poly = [(-hw * 0.45, 0.0), (hw * 0.45, 0.0), (hw, -h * 0.18), (hw, -h), (-hw, -h), (-hw, -h * 0.18)]
        front_v = [self.bm.verts.new(ue_to_bl(*(pose @ Vector((px, -ht, pz))))) for px, pz in poly]
        back_v = [self.bm.verts.new(ue_to_bl(*(pose @ Vector((px, ht, pz))))) for px, pz in poly]
        # Front face (note ue_to_bl flips Y so front at -Y maps to +Y in Blender -> keep outward normal)
        for verts, is_front in ((front_v, True), (list(reversed(back_v)), False)):
            try:
                f = self.bm.faces.new(verts)
                f.smooth = False
                f.material_index = mi
                src = poly if is_front else list(reversed(poly))
                for lp, (px, pz) in zip(f.loops, src):
                    lu = u0 + (u1 - u0) * (0.5 - px / (2.0 * hw))
                    lv = v0 + (v1 - v0) * (1.0 + pz / h)
                    lp[self.uv_layer].uv = (lu, lv)
            except ValueError:
                pass
        n = len(poly)
        for i in range(n):
            ni = (i + 1) % n
            try:
                f = self.bm.faces.new((front_v[ni], front_v[i], back_v[i], back_v[ni]))
                f.material_index = mi
                for lp in f.loops:
                    lp[self.uv_layer].uv = (u0 + 0.02, v0 + 0.02)
            except ValueError:
                pass

    def add_sculpted_mound(self, cx: float, cy: float, z_base: float, radius: float, height: float,
                           radial_rings: int, segs: int, mat: str, uv_rect: tuple[float, float, float, float],
                           seed: int, scoop_dip: tuple[float, float, float] | None = None,
                           crystal_scatter: int = 0):
        """Organic granular crystalline mound (natural settled slope + subtle scoop depression + scattered grains!)."""
        mi = self._mat_idx(mat)
        u0, v0, u1, v1 = uv_rect
        rng = random.Random(seed)
        # Center vertex
        def h_at(x, y):
            r = math.hypot(x, y)
            t = min(1.0, r / max(radius, 1e-4))
            # Soft natural settled mound (cosine^1.4 — NEVER a sharp ice-cream cone!)
            base_h = height * (math.cos(t * math.pi * 0.5) ** 1.35)
            # Multi-frequency granular undulation
            ang = math.atan2(y, x)
            n = (0.28 * math.sin(ang * 3.0 + seed) + 0.20 * math.cos(ang * 7.0 - r * 1.4) + 0.14 * math.sin(r * 3.2 + ang * 5.0)) * (1.0 - t * 0.7)
            dip = 0.0
            if scoop_dip is not None:
                dx, dy, dr = x - scoop_dip[0], y - scoop_dip[1], scoop_dip[2]
                d2 = (dx * dx + dy * dy) / max(dr * dr, 0.1)
                if d2 < 1.0:
                    dip = -height * 0.52 * ((1.0 - d2) ** 1.5)
            return z_base + max(-0.4, base_h + n * height * 0.22 + dip)

        vc = self.bm.verts.new(ue_to_bl(cx, cy, h_at(0.0, 0.0)))
        rings = []
        for ir in range(1, radial_rings + 1):
            tr = ir / radial_rings
            rr = radius * tr
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                px, py = math.cos(a) * rr, math.sin(a) * rr
                pz = h_at(px, py) if ir < radial_rings else z_base - 0.5
                ring.append((self.bm.verts.new(ue_to_bl(cx + px, cy + py, pz)), px / radius, py / radius))
            rings.append(ring)

        # Center fan
        r0 = rings[0]
        for s in range(segs):
            sn = (s + 1) % segs
            try:
                f = self.bm.faces.new((vc, r0[sn][0], r0[s][0]))
                f.smooth = True
                f.material_index = mi
                for lp, (ux, uy) in zip(f.loops, [(0.0, 0.0), (r0[sn][1], r0[sn][2]), (r0[s][1], r0[s][2])]):
                    lp[self.uv_layer].uv = (u0 + (u1 - u0) * (0.5 + 0.45 * ux), v0 + (v1 - v0) * (0.5 + 0.45 * uy))
            except ValueError:
                pass
        for ir in range(len(rings) - 1):
            rA, rB = rings[ir], rings[ir + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                try:
                    f = self.bm.faces.new((rA[s][0], rA[sn][0], rB[sn][0], rB[s][0]))
                    f.smooth = True
                    f.material_index = mi
                    for lp, (ux, uy) in zip(f.loops, [
                        (rA[s][1], rA[s][2]), (rA[sn][1], rA[sn][2]), (rB[sn][1], rB[sn][2]), (rB[s][1], rB[s][2])
                    ]):
                        lp[self.uv_layer].uv = (u0 + (u1 - u0) * (0.5 + 0.45 * ux), v0 + (v1 - v0) * (0.5 + 0.45 * uy))
                except ValueError:
                    pass
        # Close bottom of mound cleanly
        vbot = self.bm.verts.new(ue_to_bl(cx, cy, z_base - 0.6))
        rend = rings[-1]
        for s in range(segs):
            sn = (s + 1) % segs
            try:
                f = self.bm.faces.new((vbot, rend[s][0], rend[sn][0]))
                f.material_index = mi
                for lp in f.loops:
                    lp[self.uv_layer].uv = ((u0 + u1) * 0.5, (v0 + v1) * 0.5)
            except ValueError:
                pass

        # Scatter crisp macro crystal flakes across mound surface!
        for _ in range(crystal_scatter):
            rr = radius * math.sqrt(rng.uniform(0.04, 0.72))
            aa = rng.uniform(0.0, 2.0 * math.pi)
            px, py = math.cos(aa) * rr, math.sin(aa) * rr
            pz = h_at(px, py) + 0.08
            sz = rng.uniform(0.24, 0.48)
            rot = Euler((rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28))).to_matrix().to_4x4()
            tf = Matrix.Translation(ue_to_bl(cx + px, cy + py, pz)) @ rot @ Matrix.Scale(sz * 0.01, 4)
            ret = bmesh.ops.create_icosphere(self.bm, subdivisions=1, radius=1.0, matrix=tf)
            for v in ret["verts"]:
                for f in v.link_faces:
                    f.smooth = False
                    f.material_index = mi
                    for lp in f.loops:
                        lp[self.uv_layer].uv = (
                            u0 + (u1 - u0) * rng.uniform(0.2, 0.8),
                            v0 + (v1 - v0) * rng.uniform(0.2, 0.8),
                        )

    def add_twine_collar(self, cx: float, cy: float, z0: float, radius: float, turns: int,
                         pitch: float, cord_r: float, segs_ring: int, segs_tube: int,
                         mat: str, uv_rect: tuple[float, float, float, float]):
        """Multi-turn helical hemp twine wrapped snugly around jar neck with hanging knotted ends!"""
        pts = []
        total = turns * segs_ring
        for i in range(total + 1):
            t = i / total
            ang = t * turns * 2.0 * math.pi - math.pi * 0.5
            z = z0 + t * turns * pitch
            pts.append((cx + math.cos(ang) * (radius + cord_r * 0.85), cy + math.sin(ang) * (radius + cord_r * 0.85), z))
        self.add_swept_tube(pts, cord_r, segs=segs_tube, mat=mat, uv_rect=uv_rect, samples_per_seg=2, cap_ends=True)

    def add_sculpted_spoon(self, base_pose: Matrix, bowl_len: float, bowl_w: float, bowl_d: float,
                           handle_len: float, mat: str, uv_rect: tuple[float, float, float, float], segs: int = 12):
        """Real carved concave spoon/scoop (hollowed oval bowl + tapered curved stem + knobbed tip)."""
        mi = self._mat_idx(mat)
        u0, v0, u1, v1 = uv_rect
        # Concave ellipsoidal bowl shell via lathed + deformed vertices
        rings = []
        for ir in range(5):
            t = ir / 4.0  # 0=bottom center, 1=rim
            phi = t * math.pi * 0.52
            r_x = bowl_w * 0.5 * math.sin(phi)
            r_y = bowl_len * 0.5 * math.sin(phi)
            zz = -bowl_d * math.cos(phi)
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                px = math.cos(a) * r_x
                py = math.sin(a) * r_y
                pt = base_pose @ Vector((px, py, zz))
                ring.append(self.bm.verts.new(ue_to_bl(pt.x, pt.y, pt.z)))
            rings.append(ring)
        # Inner bowl shell slightly inset
        for ir in range(4, 0, -1):
            t = ir / 4.0
            phi = t * math.pi * 0.50
            r_x = max(0.08, bowl_w * 0.5 * math.sin(phi) - 0.16)
            r_y = max(0.08, bowl_len * 0.5 * math.sin(phi) - 0.16)
            zz = -bowl_d * math.cos(phi) + 0.18
            ring = []
            for s in range(segs):
                a = 2.0 * math.pi * s / segs
                pt = base_pose @ Vector((math.cos(a) * r_x, math.sin(a) * r_y, zz))
                ring.append(self.bm.verts.new(ue_to_bl(pt.x, pt.y, pt.z)))
            rings.append(ring)

        for ri in range(len(rings) - 1):
            for s in range(segs):
                sn = (s + 1) % segs
                try:
                    f = self.bm.faces.new((rings[ri][s], rings[ri + 1][s], rings[ri + 1][sn], rings[ri][sn]))
                    f.smooth = True
                    f.material_index = mi
                    for lp in f.loops:
                        lp[self.uv_layer].uv = (u0 + (u1 - u0) * (s / segs), v0 + (v1 - v0) * (ri / len(rings)))
                except ValueError:
                    pass
        for ring, zc, flip in ((rings[0], -bowl_d, False), (rings[-1], -bowl_d + 0.22, True)):
            c = base_pose @ Vector((0, 0, zc))
            vc = self.bm.verts.new(ue_to_bl(c.x, c.y, c.z))
            for s in range(segs):
                sn = (s + 1) % segs
                try:
                    f = self.bm.faces.new((vc, ring[sn], ring[s]) if flip else (vc, ring[s], ring[sn]))
                    f.smooth = True; f.material_index = mi
                    for lp in f.loops: lp[self.uv_layer].uv = ((u0 + u1) * 0.5, (v0 + v1) * 0.5)
                except ValueError:
                    pass

        # Gently arched tapered handle emerging from +Y rim of bowl
        h_pts = [
            (0.0, bowl_len * 0.44, 0.05),
            (0.0, bowl_len * 0.50 + handle_len * 0.30, 0.38),
            (0.0, bowl_len * 0.50 + handle_len * 0.72, 0.72),
            (0.0, bowl_len * 0.50 + handle_len, 0.90),
        ]
        self.add_swept_tube(h_pts, [0.28, 0.24, 0.30, 0.38], segs=max(8, segs // 2), mat=mat,
                            uv_rect=uv_rect, samples_per_seg=4, cap_ends=True, pose=base_pose)

    def add_curled_pork_slice(self, center: Vector, rot_deg: tuple[float, float, float],
                              length: float, width: float, thick: float, curl: float,
                              mat: str, uv_rect: tuple[float, float, float, float], seed: int,
                              u_segs: int = 8, v_segs: int = 5):
        """Thin organically cupped/curled wok-seared pork slice (ZERO thick cookie blobs!)."""
        mi = self._mat_idx(mat)
        u0, v0, u1, v1 = uv_rect
        rng = random.Random(seed)
        pose = Matrix.Translation(center) @ Euler([math.radians(a) for a in rot_deg]).to_matrix().to_4x4()

        top_g, bot_g = [], []
        for iv in range(v_segs + 1):
            tv = iv / v_segs  # 0..1 across width
            v_s = (tv - 0.5) * 2.0
            row_t, row_b = [], []
            for iu in range(u_segs + 1):
                tu = iu / u_segs  # 0..1 along length
                u_s = (tu - 0.5) * 2.0
                # Organic irregular oval meat-slice contour
                edge_r = math.hypot(u_s * 0.92, v_s * 1.05)
                wob = 0.92 + 0.14 * math.sin(tu * 7.0 + seed) + 0.10 * math.cos(tv * 5.0 - seed)
                scale_in = min(1.0, 1.0 / max(edge_r / wob, 1.0)) if edge_r > 0.75 else 1.0
                px = u_s * length * 0.5 * scale_in
                py = v_s * width * 0.5 * scale_in
                # Wok-seared saddle curl!
                pz_mid = curl * (u_s * u_s * 0.65 - v_s * v_s * 0.35) + 0.16 * math.sin(u_s * 2.8 + seed)
                # Tapered crispy edges
                ht = thick * 0.5 * max(0.28, 1.0 - 0.65 * (edge_r ** 2))
                pt = pose @ Vector((px, py, pz_mid + ht))
                pb = pose @ Vector((px, py, pz_mid - ht))
                row_t.append(self.bm.verts.new(ue_to_bl(pt.x, pt.y, pt.z)))
                row_b.append(self.bm.verts.new(ue_to_bl(pb.x, pb.y, pb.z)))
            top_g.append(row_t)
            bot_g.append(row_b)

        for iv in range(v_segs):
            va = v0 + (v1 - v0) * (iv / v_segs)
            vb = v0 + (v1 - v0) * ((iv + 1) / v_segs)
            for iu in range(u_segs):
                ua = u0 + (u1 - u0) * (iu / u_segs)
                ub = u0 + (u1 - u0) * ((iu + 1) / u_segs)
                for quad, flip in (((top_g[iv][iu], top_g[iv + 1][iu], top_g[iv + 1][iu + 1], top_g[iv][iu + 1]), False),
                                   ((bot_g[iv][iu], bot_g[iv][iu + 1], bot_g[iv + 1][iu + 1], bot_g[iv + 1][iu]), True)):
                    try:
                        f = self.bm.faces.new(quad)
                        f.smooth = True; f.material_index = mi
                        uvs = [(ua, va), (ua, vb), (ub, vb), (ub, va)] if not flip else [(ua, va), (ub, va), (ub, vb), (ua, vb)]
                        for lp, uv in zip(f.loops, uvs):
                            lp[self.uv_layer].uv = uv
                    except ValueError:
                        pass
        # Stitch perimeter rim cleanly
        for iu in range(u_segs):
            for rT, rB, rev in ((top_g[0], bot_g[0], True), (top_g[-1], bot_g[-1], False)):
                q = (rT[iu], rB[iu], rB[iu + 1], rT[iu + 1]) if rev else (rT[iu], rT[iu + 1], rB[iu + 1], rB[iu])
                try:
                    f = self.bm.faces.new(q); f.smooth = True; f.material_index = mi
                    for lp in f.loops: lp[self.uv_layer].uv = (u0 + (u1 - u0) * 0.5, v0 + (v1 - v0) * 0.5)
                except ValueError:
                    pass
        for iv in range(v_segs):
            for col, rev in ((0, False), (u_segs, True)):
                q = (top_g[iv][col], top_g[iv + 1][col], bot_g[iv + 1][col], bot_g[iv][col]) if not rev else (top_g[iv][col], bot_g[iv][col], bot_g[iv + 1][col], top_g[iv + 1][col])
                try:
                    f = self.bm.faces.new(q); f.smooth = True; f.material_index = mi
                    for lp in f.loops: lp[self.uv_layer].uv = (u0 + (u1 - u0) * 0.5, v0 + (v1 - v0) * 0.5)
                except ValueError:
                    pass

    def add_tomato_wedge(self, center: Vector, rot_deg: tuple[float, float, float],
                         radius: float, arc_deg: float, mat: str,
                         skin_uv: tuple[float, float, float, float],
                         flesh_uv: tuple[float, float, float, float],
                         u_segs: int = 8, v_segs: int = 6):
        """Authentic crescent-cut tomato wedge (curved crimson outer skin + two flat juicy seeded cut faces!)."""
        mi = self._mat_idx(mat)
        pose = Matrix.Translation(center) @ Euler([math.radians(a) for a in rot_deg]).to_matrix().to_4x4()
        half_phi = math.radians(arc_deg * 0.5)

        # Build spherical wedge: theta in [-0.42*pi, +0.42*pi] (stem to blossom), phi in [-half_phi, +half_phi]
        skin_grid = []
        core_line = []
        for iv in range(v_segs + 1):
            tv = iv / v_segs
            th = (tv - 0.5) * math.pi * 0.88
            r_lat = radius * math.cos(th)
            pz = radius * 0.82 * math.sin(th)
            # Softly curved inner core spine (slightly recessed from center so it looks hand-cut)
            pc = pose @ Vector((radius * 0.14 * math.cos(th), 0.0, pz * 0.85))
            core_line.append(self.bm.verts.new(ue_to_bl(pc.x, pc.y, pc.z)))
            row = []
            for iu in range(u_segs + 1):
                tu = iu / u_segs
                phi = -half_phi + tu * 2.0 * half_phi
                pt = pose @ Vector((r_lat * math.cos(phi), r_lat * math.sin(phi), pz))
                row.append(self.bm.verts.new(ue_to_bl(pt.x, pt.y, pt.z)))
            skin_grid.append(row)

        su0, sv0, su1, sv1 = skin_uv
        fu0, fv0, fu1, fv1 = flesh_uv
        # Outer curved tomato skin
        for iv in range(v_segs):
            va, vb = sv0 + (sv1 - sv0) * (iv / v_segs), sv0 + (sv1 - sv0) * ((iv + 1) / v_segs)
            for iu in range(u_segs):
                ua, ub = su0 + (su1 - su0) * (iu / u_segs), su0 + (su1 - su0) * ((iu + 1) / u_segs)
                try:
                    f = self.bm.faces.new((skin_grid[iv][iu], skin_grid[iv + 1][iu], skin_grid[iv + 1][iu + 1], skin_grid[iv][iu + 1]))
                    f.smooth = True; f.material_index = mi
                    for lp, uv in zip(f.loops, [(ua, va), (ua, vb), (ub, vb), (ub, va)]):
                        lp[self.uv_layer].uv = uv
                except ValueError:
                    pass
        # Two juicy cut flesh faces (col=0 and col=u_segs connecting to core_line!)
        for col, flip in ((0, True), (u_segs, False)):
            for iv in range(v_segs):
                va, vb = fv0 + (fv1 - fv0) * (iv / v_segs), fv0 + (fv1 - fv0) * ((iv + 1) / v_segs)
                q = (core_line[iv], core_line[iv + 1], skin_grid[iv + 1][col], skin_grid[iv][col]) if not flip else (core_line[iv], skin_grid[iv][col], skin_grid[iv + 1][col], core_line[iv + 1])
                try:
                    f = self.bm.faces.new(q)
                    f.smooth = True; f.material_index = mi
                    uvs = [(fu0 + 0.05*(fu1-fu0), va), (fu0 + 0.05*(fu1-fu0), vb), (fu1 - 0.05*(fu1-fu0), vb), (fu1 - 0.05*(fu1-fu0), va)]
                    if flip:
                        uvs = [uvs[0], uvs[3], uvs[2], uvs[1]]
                    for lp, uv in zip(f.loops, uvs):
                        lp[self.uv_layer].uv = uv
                except ValueError:
                    pass
        # Cap stem & blossom ends
        for iv, flip in ((0, True), (v_segs, False)):
            for iu in range(u_segs):
                tri = (core_line[iv], skin_grid[iv][iu], skin_grid[iv][iu + 1]) if not flip else (core_line[iv], skin_grid[iv][iu + 1], skin_grid[iv][iu])
                try:
                    f = self.bm.faces.new(tri); f.smooth = True; f.material_index = mi
                    for lp in f.loops: lp[self.uv_layer].uv = ((fu0 + fu1) * 0.5, (fv0 + fv1) * 0.5)
                except ValueError:
                    pass

    def finish(self, mats: dict[str, bpy.types.Material], seat_z0: bool = True) -> bpy.types.Object:
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts[:], dist=0.00015)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        if seat_z0 and len(me.vertices) > 0:
            min_z = min(v.co.z for v in me.vertices)
            if abs(min_z) > 1e-6:
                for v in me.vertices:
                    v.co.z -= min_z
        me.update()
        obj = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(obj)
        for mname in self.mat_slots:
            obj.data.materials.append(mats[mname])
        return obj


# ---------------------------------------------------------------------------
# 3. UV Atlas Rect Constants (Blender V=0 bottom, V=1 top!)
# ---------------------------------------------------------------------------
# Seasonings Atlas (2048x2048)
UV_SALT_BODY   = (0.01, 0.51, 0.24, 0.99)
UV_SUGAR_BODY  = (0.26, 0.51, 0.49, 0.99)
UV_VIN_BODY    = (0.51, 0.51, 0.74, 0.99)
UV_WAX_RED     = (0.76, 0.76, 0.99, 0.99)
UV_OIL_LIQUID  = (0.76, 0.51, 0.99, 0.74)
UV_SALT_CRYST  = (0.01, 0.26, 0.24, 0.49)
UV_SUGAR_CRYST = (0.01, 0.01, 0.24, 0.24)
# Parchment labels (Col 1 bottom: PIL y 1024..2048 -> Blender V 0.0..0.5; top label = highest V!)
UV_LBL_SALT    = (0.258, 0.380, 0.492, 0.495)
UV_LBL_SUGAR   = (0.258, 0.255, 0.492, 0.370)
UV_LBL_OIL     = (0.258, 0.130, 0.492, 0.245)
UV_LBL_VINEGAR = (0.258, 0.005, 0.492, 0.120)
UV_CORK        = (0.51, 0.26, 0.74, 0.49)
UV_TWINE       = (0.51, 0.01, 0.74, 0.24)
UV_WALNUT      = (0.76, 0.26, 0.99, 0.49)
UV_BRASS       = (0.76, 0.01, 0.99, 0.24)

# Food & Dish Atlas (2048x2048)
UV_PORK        = (0.02, 0.52, 0.48, 0.98)
UV_TOM_SKIN    = (0.52, 0.52, 0.73, 0.98)
UV_TOM_FLESH   = (0.77, 0.52, 0.98, 0.98)
UV_PLATE       = (0.02, 0.02, 0.48, 0.48)
UV_SAUCE       = (0.52, 0.02, 0.73, 0.48)
UV_SCALLION    = (0.77, 0.02, 0.98, 0.48)


# ---------------------------------------------------------------------------
# 4. 8 AAA Mesh Builders (LOD0 / LOD1 / LOD2)
# ---------------------------------------------------------------------------
def build_seasoning_salt(lod: int) -> HighCraftMesh:
    """细海盐 — Hand-thrown stoneware salt cellar w/ indigo brush band, hemp twine tag, tilted oak lid,
    sculpted olive-wood salt spoon, and organic crystalline sea-salt mound."""
    hc = HighCraftMesh("SM_Seasoning_Salt")
    segs = (40, 24, 14)[lod]
    prof = [
        (0.0, 5.2), (0.6, 5.5), (1.3, 5.35), (2.4, 6.2), (5.0, 7.05),
        (8.2, 7.25), (11.2, 6.85), (13.4, 6.10), (14.4, 6.35), (15.1, 6.55), (15.6, 6.35),
    ]
    hc.add_hollow_vessel(0, 0, 0.0, prof, wall=0.88, segs=segs, mat="CookSeasoning", uv_rect=UV_SALT_BODY,
                         rib_amp=0.08 if lod == 0 else 0.0, rib_freq=18.0)

    # Organic crystalline sea-salt bed (low settled mound with scoop indentation + crystal flakes!)
    hc.add_sculpted_mound(0, 0, 13.8, radius=5.45, height=2.25, radial_rings=(7, 4, 3)[lod], segs=segs,
                          mat="CookSeasoning", uv_rect=UV_SALT_CRYST, seed=11,
                          scoop_dip=(1.1, -0.8, 2.3), crystal_scatter=(28, 10, 0)[lod])

    # Carved hollow walnut salt spoon nestled naturally in the salt
    sp_pose = Matrix.Translation(Vector((1.0, -0.7, 15.1))) @ Euler((math.radians(-42.0), math.radians(14.0), math.radians(26.0))).to_matrix().to_4x4()
    hc.add_sculpted_spoon(sp_pose, bowl_len=3.4, bowl_w=2.4, bowl_d=0.95, handle_len=7.4,
                          mat="CookSeasoning", uv_rect=UV_WALNUT, segs=(12, 8, 6)[lod])

    # Turned dark walnut lid resting obliquely against back rim
    lid_pose = Matrix.Translation(Vector((-0.8, 5.4, 15.6))) @ Euler((math.radians(-60.0), math.radians(-10.0), math.radians(12.0))).to_matrix().to_4x4()
    hc.add_lathed(0, 0, 0.0, [
        (0.0, 5.2), (0.5, 5.4), (0.7, 6.4), (1.3, 6.65), (2.2, 5.5), (2.9, 2.4), (3.1, 0.9),
        (3.4, 1.35), (4.4, 1.65), (4.9, 1.1), (5.1, 0.2),
    ], segs=(28, 18, 10)[lod], mat="CookSeasoning", uv_rect=UV_WALNUT, pose=lid_pose)

    # 3-turn helical hemp twine around neck + hanging antique parchment tag ("细海盐 / SEA SALT")
    hc.add_twine_collar(0, 0, 12.6, radius=6.12, turns=3, pitch=0.38, cord_r=0.22,
                        segs_ring=(24, 14, 10)[lod], segs_tube=(8, 6, 4)[lod], mat="CookSeasoning", uv_rect=UV_TWINE)
    if lod <= 1:
        # Hanging twine string + die-cut parchment tag resting naturally against front belly
        hc.add_swept_tube([(0.0, -6.35, 13.0), (0.2, -7.25, 11.4), (0.3, -7.55, 10.2)], 0.14,
                          segs=6, mat="CookSeasoning", uv_rect=UV_TWINE, samples_per_seg=3)
        hc.add_hanging_tag(Vector((0.3, -7.55, 10.3)), normal_yaw_deg=6.0, w=4.8, h=3.2, thick=0.16,
                           mat="CookSeasoning", uv_rect=UV_LBL_SALT, tilt_deg=-8.0)
    return hc


def build_seasoning_sugar(lod: int) -> HighCraftMesh:
    """细蔗糖 — Kiln honey-glazed fluted double-eared sugar crock w/ natural settled golden cane sugar bed,
    forged brass sugar scoop, propped walnut lid, hemp twine & belly parchment label."""
    hc = HighCraftMesh("SM_Seasoning_Sugar")
    segs = (44, 24, 14)[lod]
    prof = [
        (0.0, 5.4), (0.6, 5.7), (1.4, 5.55), (2.8, 6.7), (5.8, 7.65),
        (9.2, 7.55), (11.8, 6.75), (13.4, 5.95), (14.4, 6.45), (15.1, 6.55), (15.5, 6.20),
    ]
    hc.add_hollow_vessel(0, 0, 0.0, prof, wall=0.88, segs=segs, mat="CookSeasoning", uv_rect=UV_SUGAR_BODY,
                         flute_amp=0.18 if lod == 0 else (0.10 if lod == 1 else 0.0), flute_n=16, flute_z=(2.4, 10.2),
                         rib_amp=0.05 if lod == 0 else 0.0, rib_freq=14.0)

    # Twin hand-pulled thick curved stoneware ear handles
    for sign in (-1.0, 1.0):
        pts = [
            (sign * 6.45, 0.0, 12.2),
            (sign * 8.85, 0.0, 11.8),
            (sign * 9.35, 0.0, 9.5),
            (sign * 8.65, 0.0, 7.4),
            (sign * 7.15, 0.0, 6.8),
        ]
        hc.add_swept_tube(pts, [0.74, 0.58, 0.56, 0.60, 0.72], segs=(12, 8, 6)[lod],
                          mat="CookSeasoning", uv_rect=UV_SUGAR_BODY, samples_per_seg=(7, 4, 3)[lod])

    # LOW, natural settled cane sugar crystal bed (gently recessed w/ scoop crater — ZERO ice-cream cone!)
    hc.add_sculpted_mound(0, 0, 13.7, radius=5.4, height=1.75, radial_rings=(7, 4, 3)[lod], segs=segs,
                          mat="CookSeasoning", uv_rect=UV_SUGAR_CRYST, seed=22,
                          scoop_dip=(-1.0, -0.8, 2.2), crystal_scatter=(32, 12, 0)[lod])

    # Forged brass miniature sugar scoop resting in the sugar bed!
    sc_pose = Matrix.Translation(Vector((-0.9, -0.7, 14.9))) @ Euler((math.radians(-38.0), math.radians(-16.0), math.radians(-22.0))).to_matrix().to_4x4()
    hc.add_sculpted_spoon(sc_pose, bowl_len=3.2, bowl_w=2.3, bowl_d=0.9, handle_len=7.0,
                          mat="CookSeasoning", uv_rect=UV_BRASS, segs=(12, 8, 6)[lod])

    # Propped walnut lid resting neatly behind rim
    lid_pose = Matrix.Translation(Vector((1.2, 5.5, 15.5))) @ Euler((math.radians(-58.0), math.radians(12.0), math.radians(-14.0))).to_matrix().to_4x4()
    hc.add_lathed(0, 0, 0.0, [
        (0.0, 5.1), (0.5, 5.3), (0.7, 6.3), (1.3, 6.55), (2.2, 5.2), (2.8, 2.2), (3.1, 0.8),
    ], segs=(28, 18, 10)[lod], mat="CookSeasoning", uv_rect=UV_WALNUT, pose=lid_pose)
    # Brass arch pull on lid
    hc.add_swept_tube([(-1.2, 0.0, 2.8), (-0.9, 0.0, 4.3), (0.9, 0.0, 4.3), (1.2, 0.0, 2.8)], 0.24,
                      segs=(8, 6, 4)[lod], mat="CookSeasoning", uv_rect=UV_BRASS, samples_per_seg=4, pose=lid_pose)

    # Hemp twine neck wrap + curved antique parchment waist label on front belly ("细蔗糖 / CANE SUGAR")
    hc.add_twine_collar(0, 0, 12.8, radius=6.05, turns=2, pitch=0.38, cord_r=0.22,
                        segs_ring=(24, 14, 10)[lod], segs_tube=(8, 6, 4)[lod], mat="CookSeasoning", uv_rect=UV_TWINE)
    def sugar_r(z):
        # Smooth interpolation of outer radius along front belly
        for i in range(len(prof) - 1):
            if prof[i][0] <= z <= prof[i + 1][0]:
                t = (z - prof[i][0]) / max(1e-4, prof[i + 1][0] - prof[i][0])
                return prof[i][1] + t * (prof[i + 1][1] - prof[i][1]) + 0.14
        return 7.6
    hc.add_curved_label_patch(0, 0, 4.8, 9.8, sugar_r, yaw_center_deg=-90.0, half_span_deg=34.0,
                              thick=0.16, mat="CookSeasoning", uv_rect=UV_LBL_SUGAR,
                              u_segs=(14, 8, 6)[lod], v_segs=(5, 3, 2)[lod])
    return hc


def build_seasoning_oil(lod: int) -> HighCraftMesh:
    """菜籽清油 — Two-layer hand-blown 16-flute glass cruet w/ translucent outer glass wall revealing
    rich golden rapeseed oil inside, forged brass pouring spout & S-scroll handle, cork stopper & tag!"""
    hc = HighCraftMesh("SM_Seasoning_Oil")
    segs = (44, 24, 16)[lod]

    # 1. Outer hand-blown smooth fluted glass bottle (22 vertical stations for silky blown-glass silhouette!)
    glass_prof = [
        (0.0, 4.4), (0.35, 4.95), (0.95, 5.65), (1.8, 6.32), (3.0, 6.84), (4.4, 7.08),
        (5.8, 7.12), (7.2, 6.96), (8.6, 6.56), (10.0, 5.92), (11.3, 5.08), (12.5, 4.10),
        (13.6, 3.18), (14.6, 2.55), (15.5, 2.30), (17.6, 2.28), (18.4, 2.60), (19.0, 2.92),
        (19.5, 2.96), (19.9, 2.55),
    ]
    hc.add_hollow_vessel(0, 0, 0.0, glass_prof, wall=0.40, segs=segs, mat="CookGlass", uv_rect=(0.0, 0.0, 1.0, 1.0),
                         flute_amp=0.10 if lod == 0 else (0.06 if lod == 1 else 0.0), flute_n=16, flute_z=(1.6, 11.4))

    # 2. Inner golden-amber rapeseed oil liquid volume (~76% full w/ realistic concave top meniscus!)
    oil_prof = [
        (0.85, 4.15), (1.5, 5.20), (2.8, 6.15), (4.4, 6.48), (6.0, 6.50), (7.6, 6.26),
        (9.2, 5.72), (10.8, 4.86), (12.1, 3.85), (12.25, 3.70), (11.98, 2.40), (11.90, 0.80), (11.88, 0.12),
    ]
    hc.add_lathed(0, 0, 0.0, oil_prof, segs=(32, 20, 12)[lod], mat="CookSeasoning", uv_rect=UV_OIL_LIQUID,
                  cap_bottom=True, cap_top=True)

    # 3. Forged aged brass shoulder collar, rolled lip ferrule, swan-neck pouring spout & graceful S-scroll handle
    hc.add_lathed(0, 0, 14.8, [
        (0.0, 2.55), (0.4, 2.82), (2.2, 2.75), (2.8, 2.95), (3.4, 2.72), (3.8, 2.50),
    ], segs=(28, 18, 10)[lod], mat="CookSeasoning", uv_rect=UV_BRASS, cap_bottom=False, cap_top=False)

    # Tapered drip-free swan-neck brass pouring spout on +X
    spout_pts = [(2.45, 0.0, 16.4), (4.4, 0.0, 17.1), (6.5, 0.0, 19.0), (8.2, 0.0, 20.6)]
    hc.add_swept_tube(spout_pts, [0.85, 0.68, 0.52, 0.40], segs=(12, 8, 6)[lod],
                      mat="CookSeasoning", uv_rect=UV_BRASS, samples_per_seg=(6, 4, 3)[lod])

    # Graceful hand-forged brass S-scroll handle on -X
    handle_pts = [
        (-2.55, 0.0, 16.9), (-5.4, 0.0, 17.5), (-7.9, 0.0, 15.2),
        (-8.6, 0.0, 11.4), (-7.9, 0.0, 7.6), (-6.3, 0.0, 6.2),
    ]
    hc.add_swept_tube(handle_pts, [0.56, 0.44, 0.42, 0.44, 0.48, 0.56], segs=(12, 8, 6)[lod],
                      mat="CookSeasoning", uv_rect=UV_BRASS, samples_per_seg=(8, 5, 3)[lod])

    # 4. Natural porous tapered cork stopper
    hc.add_lathed(0, 0, 18.8, [
        (0.0, 1.75), (1.3, 1.98), (2.8, 2.25), (3.4, 2.12), (3.6, 1.65),
    ], segs=(22, 14, 10)[lod], mat="CookSeasoning", uv_rect=UV_CORK)

    # 5. Hemp twine collar + hanging antique parchment oil tag ("菜籽油 / RAPESEED OIL")
    hc.add_twine_collar(0, 0, 13.7, radius=2.95, turns=3, pitch=0.34, cord_r=0.20,
                        segs_ring=(20, 14, 8)[lod], segs_tube=(7, 5, 4)[lod], mat="CookSeasoning", uv_rect=UV_TWINE)
    if lod <= 1:
        hc.add_swept_tube([(0.0, -3.15, 14.0), (0.3, -5.0, 11.8), (0.4, -6.45, 9.8)], 0.13,
                          segs=6, mat="CookSeasoning", uv_rect=UV_TWINE, samples_per_seg=3)
        hc.add_hanging_tag(Vector((0.4, -6.55, 9.9)), normal_yaw_deg=8.0, w=4.8, h=3.2, thick=0.16,
                           mat="CookSeasoning", uv_rect=UV_LBL_OIL, tilt_deg=-16.0)
    return hc


def build_seasoning_vinegar(lod: int) -> HighCraftMesh:
    """陈酿香醋 — Dark roasted-espresso salt-glazed stoneware jug w/ sculpted asymmetric melted burgundy
    wax drips, stout pulled clay handle, hemp neck tie & curved vintage inked parchment apothecary label!"""
    hc = HighCraftMesh("SM_Seasoning_Vinegar")
    segs = (44, 24, 14)[lod]
    prof = [
        (0.0, 4.9), (0.7, 5.35), (1.5, 5.20), (3.2, 6.45), (6.6, 7.35),
        (10.4, 7.15), (13.4, 5.75), (15.4, 3.65), (16.6, 2.65), (18.4, 2.55), (19.5, 3.05), (20.1, 2.70),
    ]
    hc.add_hollow_vessel(0, 0, 0.0, prof, wall=0.72, segs=segs, mat="CookSeasoning", uv_rect=UV_VIN_BODY,
                         rib_amp=0.07 if lod == 0 else 0.0, rib_freq=22.0)

    # Stout pulled ceramic ear handle on -X
    hc.add_swept_tube([
        (-2.55, 0.0, 17.6), (-5.25, 0.0, 17.2), (-6.75, 0.0, 14.8), (-6.35, 0.0, 12.2), (-5.10, 0.0, 11.2),
    ], [0.76, 0.62, 0.60, 0.64, 0.78], segs=(12, 8, 6)[lod],
        mat="CookSeasoning", uv_rect=UV_VIN_BODY, samples_per_seg=(7, 4, 3)[lod])

    # Cork slightly peeking under wax dip
    hc.add_lathed(0, 0, 19.6, [(0.0, 1.9), (1.3, 2.1), (1.7, 1.8)], segs=(20, 12, 8)[lod],
                  mat="CookSeasoning", uv_rect=UV_CORK)

    # Sculpted glossy burgundy sealing wax cap + 9 organic asymmetric melted wax drips running down the neck!
    hc.add_lathed(0, 0, 16.5, [
        (0.0, 2.85), (0.6, 3.05), (1.8, 3.00), (2.9, 3.35), (3.8, 3.22), (4.4, 2.45), (4.85, 2.25), (5.05, 1.4),
    ], segs=(28, 18, 10)[lod], mat="CookSeasoning", uv_rect=UV_WAX_RED, rib_amp=0.06, rib_freq=4.0)

    drip_angles = [-115, -82, -55, -24, 15, 52, 95, 138, 170]
    drip_lens = [3.6, 2.4, 4.4, 2.1, 3.2, 2.8, 3.9, 2.3, 3.1]
    n_drips = (9, 5, 0)[lod]
    for i in range(n_drips):
        a = math.radians(drip_angles[i])
        dlen = drip_lens[i]
        # Hugging neck curve downward to rounded teardrop bead!
        p_drip = []
        for k in range(5):
            tk = k / 4.0
            zz = 17.4 - tk * dlen
            # Approximate jug radius at zz
            rr = 2.65 if zz > 16.4 else (2.65 + (16.4 - zz) * 0.85)
            p_drip.append((math.cos(a) * (rr + 0.16), math.sin(a) * (rr + 0.16), zz))
        hc.add_swept_tube(p_drip, [0.46, 0.34, 0.28, 0.36, 0.44], segs=(8, 6, 4)[lod],
                          mat="CookSeasoning", uv_rect=UV_WAX_RED, samples_per_seg=3)

    # Hemp twine collar below wax drips + curved vintage apothecary label on front belly ("陈酿醋 / AGED VINEGAR")
    hc.add_twine_collar(0, 0, 14.3, radius=4.65, turns=2, pitch=0.38, cord_r=0.22,
                        segs_ring=(22, 14, 8)[lod], segs_tube=(7, 5, 4)[lod], mat="CookSeasoning", uv_rect=UV_TWINE)
    def vin_r(z):
        for i in range(len(prof) - 1):
            if prof[i][0] <= z <= prof[i + 1][0]:
                t = (z - prof[i][0]) / max(1e-4, prof[i + 1][0] - prof[i][0])
                return prof[i][1] + t * (prof[i + 1][1] - prof[i][1])
        return 7.3
    hc.add_curved_label_patch(0, 0, 5.2, 10.6, vin_r, yaw_center_deg=-90.0, half_span_deg=38.0,
                              thick=0.16, mat="CookSeasoning", uv_rect=UV_LBL_VINEGAR,
                              u_segs=(16, 8, 6)[lod], v_segs=(5, 3, 2)[lod])
    return hc


def build_cooking_plate(lod: int) -> HighCraftMesh:
    """Clean artisanal hand-thrown stoneware serving plate (radial iron-rim glaze UV!)."""
    hc = HighCraftMesh("SM_CookingPlate")
    segs = (44, 24, 14)[lod]
    prof = [
        (0.0, 8.2), (0.35, 8.6), (0.85, 10.6), (1.75, 12.6), (2.45, 13.6), (2.75, 13.75),
    ]
    hc.add_hollow_vessel(0, 0, 0.0, prof, wall=0.55, segs=segs, mat="CookFood", uv_rect=UV_PLATE,
                         rib_amp=0.04 if lod == 0 else 0.0, rib_freq=10.0, radial_uv=True)
    return hc


def build_dish_tomato_stir_fry_pork(lod: int) -> HighCraftMesh:
    """西红柿小炒肉 — Artisanal stoneware plate heaped with glistening reduced tomato-oil jus,
    11 thin curled seared marbled pork slices, 10 crescent tomato wedges w/ juicy seeded flesh, & scallions!"""
    hc = build_cooking_plate(lod)
    hc.name = "SM_Dish_TomatoStirFryPork"
    rng = random.Random(20261208)

    # 1. Organic glossy tomato-oil sauce pool inside plate center
    hc.add_sculpted_mound(0.0, 0.0, 1.05, radius=9.4, height=0.62, radial_rings=(6, 4, 2)[lod],
                          segs=(32, 20, 12)[lod], mat="CookFood", uv_rect=UV_SAUCE, seed=44)

    # 2. 13 generous curled wok-seared pork slices heaped organically across the rich tomato jus!
    pork_specs = [
        (-5.2, -3.0, 1.9, (12, 22, -14), 6.2, 3.5),
        ( 4.9, -3.4, 2.0, (-12, -18, 12), 6.4, 3.6),
        (-4.6,  3.8, 2.0, (14, 108, -12), 6.0, 3.4),
        ( 5.2,  3.1, 1.9, (-14, -112, 16), 6.1, 3.5),
        ( 0.2, -5.6, 1.8, (15, 82, 8), 5.8, 3.3),
        (-0.6,  5.5, 1.8, (-13, -75, -10), 6.0, 3.4),
        (-2.6, -1.0, 3.1, (18, 38, -20), 6.0, 3.5),
        ( 2.8, -0.5, 3.2, (-18, -44, 18), 6.0, 3.5),
        (-0.4,  2.2, 3.4, (16, 154, -14), 5.8, 3.3),
        ( 1.0, -2.4, 3.6, (-20, 12, 16), 5.6, 3.2),
        (-2.8,  1.8, 2.8, (14, -60, 18), 5.6, 3.2),
        ( 3.0,  2.2, 2.9, (-16, 52, -15), 5.5, 3.2),
        (-0.3,  0.2, 4.3, (14, -28, -12), 5.4, 3.1),
    ]
    n_pork = (13, 9, 5)[lod]
    for i in range(n_pork):
        px, py, pz, rot, ln, wd = pork_specs[i]
        hc.add_curled_pork_slice(Vector((px, py, pz)), rot, length=ln, width=wd, thick=0.55, curl=0.62,
                                 mat="CookFood", uv_rect=UV_PORK, seed=100 + i,
                                 u_segs=(7, 5, 3)[lod], v_segs=(4, 3, 2)[lod])

    # 3. 11 authentic crescent-cut tomato wedges (glossy crimson skin + juicy seeded inner faces!)
    tom_specs = [
        (-6.2,  0.5, 2.1, (25, 18, -32), 2.7),
        ( 6.0, -0.5, 2.1, (-22, 145, 28), 2.6),
        (-2.8, -5.8, 2.0, (34, -55, 18), 2.5),
        ( 3.0,  5.6, 2.0, (-28, 112, -24), 2.6),
        (-5.0,  4.4, 2.3, (18, 64, 42), 2.45),
        ( 5.2, -4.1, 2.3, (-30, -125, -18), 2.55),
        (-3.0,  2.1, 3.6, (42, 28, -26), 2.55),
        ( 3.1,  1.7, 3.7, (-36, -158, 34), 2.50),
        ( 1.0, -3.4, 3.5, (28, -82, 46), 2.45),
        (-1.2,  0.7, 4.7, (-32, 74, -40), 2.40),
        ( 1.8, -0.8, 4.5, (24, -140, 22), 2.30),
    ]
    n_tom = (11, 8, 4)[lod]
    for i in range(n_tom):
        tx, ty, tz, rot, rad = tom_specs[i]
        hc.add_tomato_wedge(Vector((tx, ty, tz)), rot, radius=rad, arc_deg=68.0,
                            mat="CookFood", skin_uv=UV_TOM_SKIN, flesh_uv=UV_TOM_FLESH,
                            u_segs=(7, 5, 3)[lod], v_segs=(5, 4, 2)[lod])

    # 4. Flat diagonal-cut fresh green scallion slice discs scattered naturally on top (ZERO top-hats!)
    n_scal = (18, 9, 0)[lod]
    for i in range(n_scal):
        ang = i * 2.39996
        rad = 1.2 + 5.8 * math.sqrt((i + 0.5) / max(1, n_scal))
        sx, sy = math.cos(ang) * rad, math.sin(ang) * rad
        sz = 4.7 - (rad / 7.5) * 2.4 + rng.uniform(-0.15, 0.22)
        sc_pose = Matrix.Translation(Vector((sx, sy, sz))) @ Euler((
            math.radians(rng.uniform(-24, 24)), math.radians(rng.uniform(-24, 24)), rng.uniform(0, 6.28)
        )).to_matrix().to_4x4()
        hc.add_lathed(0, 0, 0.0, [(0.0, 0.52), (0.14, 0.56), (0.20, 0.44)], segs=8,
                      mat="CookFood", uv_rect=UV_SCALLION, pose=sc_pose)
    return hc


def build_cooking_piece_meat(lod: int) -> HighCraftMesh:
    """Single tossed curled marbled pork slice for live wok-tossing physics."""
    hc = HighCraftMesh("SM_CookingPiece_Meat")
    hc.add_curled_pork_slice(Vector((0, 0, 0.6)), (8, 12, -10), length=5.2, width=3.1, thick=0.62, curl=0.62,
                             mat="CookFood", uv_rect=UV_PORK, seed=77,
                             u_segs=(7, 5, 3)[lod], v_segs=(4, 3, 2)[lod])
    return hc


def build_cooking_piece_tomato(lod: int) -> HighCraftMesh:
    """Single tossed juicy crescent tomato wedge for live wok-tossing physics."""
    hc = HighCraftMesh("SM_CookingPiece_Tomato")
    hc.add_tomato_wedge(Vector((0, 0, 1.4)), (24, -18, 14), radius=2.35, arc_deg=70.0,
                        mat="CookFood", skin_uv=UV_TOM_SKIN, flesh_uv=UV_TOM_FLESH,
                        u_segs=(7, 5, 3)[lod], v_segs=(5, 4, 2)[lod])
    return hc


# ---------------------------------------------------------------------------
# 5. Cycles Studio Material Wiring (Using the EXACT 2K Baked PBR Textures!)
# ---------------------------------------------------------------------------
def build_cycles_pbr_materials(seas_tex, food_tex) -> dict[str, bpy.types.Material]:
    mats = {}

    def make_pbr(name: str, bc_p: Path, n_p: Path, orm_p: Path):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])

        im_bc = bpy.data.images.load(str(bc_p), check_existing=True)
        im_n = bpy.data.images.load(str(n_p), check_existing=True); im_n.colorspace_settings.name = "Non-Color"
        im_orm = bpy.data.images.load(str(orm_p), check_existing=True); im_orm.colorspace_settings.name = "Non-Color"

        t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = im_bc
        t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = im_n
        t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = im_orm

        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

        # Multiply AO into BaseColor subtly for studio Cycles renders
        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.65
        nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
        nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
        nt.links.new(mix_ao.outputs["Result"], bs.inputs["Base Color"])

        nt.links.new(sep.outputs["Green"], bs.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bs.inputs["Metallic"])

        # Flip green channel from DirectX (UE5) -> OpenGL (Blender Cycles) so Cycles studio icons match UE5 1:1!
        sep_n = nt.nodes.new("ShaderNodeSeparateColor")
        inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
        cmb_n = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
        nt.links.new(sep_n.outputs["Red"], cmb_n.inputs["Red"])
        nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
        nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
        nt.links.new(sep_n.outputs["Blue"], cmb_n.inputs["Blue"])
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.0
        nt.links.new(cmb_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bs.inputs["Normal"])
        mats[name] = m

    make_pbr("CookSeasoning", *seas_tex)
    make_pbr("CookFood", *food_tex)

    # Crystal-clear subtly warm-sage hand-blown medieval glass for SM_Seasoning_Oil outer wall!
    mg = bpy.data.materials.get("CookGlass") or bpy.data.materials.new("CookGlass")
    mg.use_nodes = True
    nt = mg.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bs.inputs["Base Color"].default_value = (0.94, 0.97, 0.90, 1.0)
    bs.inputs["Roughness"].default_value = 0.045
    bs.inputs["IOR"].default_value = 1.51
    if "Transmission Weight" in bs.inputs:
        bs.inputs["Transmission Weight"].default_value = 0.96
    elif "Transmission" in bs.inputs:
        bs.inputs["Transmission"].default_value = 0.96
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
    mats["CookGlass"] = mg
    return mats


# ---------------------------------------------------------------------------
# 6. Export 3 Explicit LODs + Studio 512x512 RGBA Transparent Icon Renders
# ---------------------------------------------------------------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def export_fbx(obj: bpy.types.Object, path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )


def render_studio_icon(obj: bpy.types.Object, out_path: Path, elev_deg: float, azim_deg: float, dist_mul: float = 2.38):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.cycles.transmission_bounces = 8
    sc.cycles.transparent_max_bounces = 8
    sc.render.resolution_x = 512
    sc.render.resolution_y = 512
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = 0.22

    # Warm medieval studio world for glass & glaze reflections
    world = bpy.data.worlds.new("IconWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.13, 0.11, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    # Compute exact object center & bounding sphere
    verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    mn = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
    mx = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
    center = (mn + mx) * 0.5
    rad = max((mx - mn).length * 0.5, 0.04)

    # 3-point photographic lighting (key warm-neutral, soft cool fill, golden rim highlight!)
    lights = []
    for name, loc_off, energy, color, sz in (
        ("Key",  Vector((1.9, 1.8, 2.2)), 14.0, (1.00, 0.94, 0.85), 0.7),
        ("Fill", Vector((-2.1, 1.2, 1.1)), 5.8, (0.80, 0.88, 1.00), 1.1),
        ("Rim",  Vector((-0.4, -2.2, 1.9)), 9.5, (1.00, 0.84, 0.62), 0.55),
    ):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy * (rad / 0.14) ** 2
        ld.color = color
        ld.size = sz * (rad / 0.14)
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = center + loc_off * (rad / 0.14) * 0.45
        lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()
        lights.append(lo)

    cd = bpy.data.cameras.new("IconCam")
    cd.lens = 68.0
    co = bpy.data.objects.new("IconCam", cd)
    bpy.context.collection.objects.link(co)
    sc.camera = co

    el = math.radians(elev_deg)
    az = math.radians(azim_deg)
    # Note: in Blender, UE -Y (front of our labels!) maps to +Y!
    d = rad * dist_mul
    co.location = center + Vector((math.sin(az) * math.cos(el) * d, math.cos(az) * math.cos(el) * d, math.sin(el) * d))
    co.rotation_euler = (center - co.location).to_track_quat("-Z", "Y").to_euler()

    sc.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)

    for o in lights + [co]:
        bpy.data.objects.remove(o, do_unlink=True)


def compose_icon_sheet():
    icons = [
        ("seasoning_salt.png", "细海盐 (Salt)"),
        ("seasoning_sugar.png", "细蔗糖 (Sugar)"),
        ("seasoning_oil.png", "菜籽清油 (Oil)"),
        ("seasoning_vinegar.png", "陈酿香醋 (Vinegar)"),
        ("dish_tomato_stir_fry_pork.png", "西红柿小炒肉 (Dish)"),
    ]
    cell = 340
    pad = 16
    bar = 40
    sheet = Image.new("RGB", (len(icons) * cell + (len(icons) + 1) * pad, cell + bar + pad * 2), (20, 22, 27))
    draw = ImageDraw.Draw(sheet)
    f_lbl = _load_cjk_font(20)
    for i, (fn, title) in enumerate(icons):
        x = pad + i * (cell + pad)
        y = pad
        draw.rectangle([x, y, x + cell, y + cell + bar], fill=(32, 35, 42), outline=(120, 110, 92), width=2)
        im = Image.open(ICON_GAME_DIR / fn).convert("RGBA").resize((cell - 16, cell - 16), Image.LANCZOS)
        sheet.paste(im, (x + 8, y + 8), im)
        bb = draw.textbbox((0, 0), title, font=f_lbl)
        draw.text((x + (cell - (bb[2] - bb[0])) // 2, y + cell + 8), title, font=f_lbl, fill=(232, 212, 160))
    sheet_out = REVIEW_DIR / "SeasoningsAndDish_Icons_512.png"
    sheet.save(sheet_out)
    print("AAA_SEASONINGS_SHEET_DONE:", sheet_out)


def main():
    if IS_TEX_ONLY:
        print("=== Generating 2K PBR Atlases ===")
        seas_tex = generate_seasonings_atlas()
        food_tex = generate_food_dish_atlas()
        print("TEXTURES_OK:", [p.name for p in seas_tex + food_tex])
        return
    if IS_SHEET_ONLY:
        compose_icon_sheet()
        return

    seas_tex = (TEX_DIR / "T_Cook_Seasonings_BC.png", TEX_DIR / "T_Cook_Seasonings_N.png", TEX_DIR / "T_Cook_Seasonings_ORM.png")
    food_tex = (TEX_DIR / "T_Cook_FoodDish_BC.png", TEX_DIR / "T_Cook_FoodDish_N.png", TEX_DIR / "T_Cook_FoodDish_ORM.png")
    for p in seas_tex + food_tex:
        if not p.exists():
            raise FileNotFoundError(f"Run --gen-textures first! Missing {p}")

    SPECS = [
        ("SM_Seasoning_Salt",         build_seasoning_salt,         "seasoning_salt.png",           (22.0,  12.0, 2.86)),
        ("SM_Seasoning_Sugar",        build_seasoning_sugar,        "seasoning_sugar.png",          (20.0, -10.0, 2.88)),
        ("SM_Seasoning_Oil",          build_seasoning_oil,          "seasoning_oil.png",            (15.0,  10.0, 2.92)),
        ("SM_Seasoning_Vinegar",      build_seasoning_vinegar,      "seasoning_vinegar.png",        (16.0, -12.0, 2.90)),
        ("SM_Dish_TomatoStirFryPork", build_dish_tomato_stir_fry_pork, "dish_tomato_stir_fry_pork.png", (44.0, 10.0, 2.32)),
        ("SM_CookingPlate",           build_cooking_plate,          None,                           None),
        ("SM_CookingPiece_Meat",      build_cooking_piece_meat,     None,                           None),
        ("SM_CookingPiece_Tomato",    build_cooking_piece_tomato,   None,                           None),
    ]

    # Load existing manifest to preserve other cookware entries (Wok, Spatula, StewPot, etc.)
    manifest_path = EXPORT_DIR / "cooking_props_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    manifest.setdefault("props", {})
    manifest["pbr_textures"] = {
        "seasonings": [str(p) for p in seas_tex],
        "food_dish":  [str(p) for p in food_tex],
    }

    for mesh_name, builder, icon_name, cam_cfg in SPECS:
        tris = []
        slots = []
        size_cm = [0, 0, 0]
        for lod in (0, 1, 2):
            clear_scene()
            mats = build_cycles_pbr_materials(seas_tex, food_tex)
            hc = builder(lod)
            obj = hc.finish(mats, seat_z0=True)
            t_cnt = sum(len(p.vertices) - 2 for p in obj.data.polygons)
            tris.append(t_cnt)
            if lod == 0:
                slots = list(hc.mat_slots)
                xs = [v.co.x * 100.0 for v in obj.data.vertices]
                ys = [-v.co.y * 100.0 for v in obj.data.vertices]
                zs = [v.co.z * 100.0 for v in obj.data.vertices]
                size_cm = [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs) - min(zs), 2)]
                if icon_name and cam_cfg:
                    out_ic = ICON_SRC_DIR / icon_name
                    render_studio_icon(obj, out_ic, *cam_cfg)
                    shutil.copy2(out_ic, ICON_GAME_DIR / icon_name)
                    print(f"ICON_RENDERED: {icon_name} ({size_cm} cm, {t_cnt} tris)")
            fbx_out = EXPORT_DIR / f"{mesh_name}_LOD{lod}.fbx"
            export_fbx(obj, fbx_out)

        manifest["props"][mesh_name] = {
            "lod_tris": tris,
            "size_cm": size_cm,
            "materials": slots,
            "fbx": [str(EXPORT_DIR / f"{mesh_name}_LOD{l}.fbx") for l in (0, 1, 2)],
            "aaa_pbr_v2": True,
        }
        print(f"EXPORTED_AAA: {mesh_name} tris={tris} size={size_cm} slots={slots}")

    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("AAA_SEASONINGS_BLENDER_DONE:", manifest_path)


if __name__ == "__main__":
    main()
