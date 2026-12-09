"""Author ALL Cooking Manual 2K/1K PBR textures & 16 Spellbook-style culinary illustrations.

Outputs (F:/FPSGAMEData/ArtProduction/CookingManual20261208/Textures/):
  1. Parchment & Page Edges:
     - T_CookingManual_Paper.png              (2048x1536 full-bleed antique European botanical spread)
     - T_CookingManual_PageEdges_BC.png       (1024x512 stacked hand-deckled vellum leaf striations w/ gilt dust)
     - T_CookingManual_PageEdges_N.png        (1024x512 crisp leaf-stack tangent normal)
  2. Bespoke 2K Leather & Gold-Leaf Cover Atlas (zero Magical Flora reuse!):
     - T_CookingManual_Cover_BC.png           (2048x2048 oiled caramel-chestnut cowhide + gold-leaf crest & title)
     - T_CookingManual_Cover_N.png            (2048x2048 pebble grain + blind-tooled & embossed gold-foil normal)
     - T_CookingManual_Cover_ORM.png          (2048x2048 R=AO, G=Roughness 0.22 foil/0.64 leather, B=Metallic 0.88 foil)
  3. 1K Seamless Inner Calfskin Leather Binding:
     - T_CookingManual_Leather_BC/N/ORM.png   (1024x1024 oiled dark-espresso pebble leather)
  4. 1K Seamless Hammered Antique Copper-Bronze (corners, rivets, cover clasp & bookmark clasps!):
     - T_CookingManual_Bronze_BC/N/ORM.png    (1024x1024 peen-hammered antique bronze, burnished edges & crevice patina)
  5. 2K Proportional Woven Herringbone Satin Silk Bookmarks (Left: 目录 Bordeaux / Right: 末页 Olive):
     - T_CookingManual_Ribbon_BC.png          (2048x1308 equal physical X/Y density woven silk + gold embroidery)
     - T_CookingManual_Ribbon_N.png           (2048x1308 fine herringbone twill weave + raised satin-stitch relief)
     - T_CookingManual_Ribbon_ORM.png         (2048x1308 R=AO, G=Roughness 0.56 silk/0.24 gold, B=Metallic 0.86 gold)
  6. 16 Spellbook-Style Sepia Pen-and-Watercolor Etchings (RGBA transparent-bg for crisp UMG alpha compositing!):
     - T_CookIllust_crest.png
     - T_CookIllust_dish_tomato_scrambled_eggs.png
     - T_CookIllust_dish_tomato_stir_fry_pork.png
     - T_CookIllust_dish_hunter_pot_stew.png
     - T_CookIllust_{tomato,egg,seasoning_oil,seasoning_salt}.png
     - T_CookIllust_{raw_meat_chunk,potato,carrot,method_simmer_stew}.png
     - T_CookIllust_{wok,cleaver,hearth,platter}.png

Also renders a QA contact sheet:
  F:/FPSGAMEData/ArtReviews/CookingManual20261208/COOKING_MANUAL_PBR_MATERIALS_QA.png
"""
from __future__ import annotations

import json
import math
import shutil
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = Path(r"D:/FPS3D/FPSGAME")
BRAIN_DIR = Path(r"C:/Users/allan/.gemini/antigravity/brain/2a35615f-f563-457c-812b-0186e34d5f9e")
SRC_ARCHIVE = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/RawIllustrations")
TEX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/CookingManual20261208/Textures")
REV_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingManual20261208")

FONT_REG = REPO_ROOT / "Content/UI/CookingManual/Fonts/LXGWWenKai-Regular.ttf"
FONT_MED = REPO_ROOT / "Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf"

for d in (SRC_ARCHIVE, TEX_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

RAW_FILES = {
    "parchment":   BRAIN_DIR / "raw_cookmanual_parchment_1796742323217.jpg",
    "tomato_eggs": BRAIN_DIR / "raw_cookmanual_tomato_eggs_1796742325234.jpg",
    "tomato_pork": BRAIN_DIR / "raw_cookmanual_tomato_pork_1796742980147.jpg",
    "hunter_stew": BRAIN_DIR / "raw_cookmanual_hunter_stew_1796742932764.jpg",
    "ingredients": BRAIN_DIR / "raw_cookmanual_ingredients_1796742327872.jpg",
    "extra_items": BRAIN_DIR / "raw_cookmanual_extra_items_1796742999599.jpg",
    "utensils":          BRAIN_DIR / "raw_cookmanual_utensils_1796742329877.jpg",
    "crest":             BRAIN_DIR / "raw_cookmanual_crest_1796743008824.jpg",
    "crystal_dumplings": SRC_ARCHIVE / "crystal_dumplings.jpg",
    "flour":             SRC_ARCHIVE / "flour.jpg",
}


# ---------------------------------------------------------------------------
# Math & Image Helpers (DirectX/UE tangent normal + multi-octave seamless noise)
# ---------------------------------------------------------------------------
def seamless_value_noise(h: int, w: int, grid_y: int, grid_x: int, seed: int) -> np.ndarray:
    """Fast tileable bilinear-interpolated value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    g = rng.random((grid_y, grid_x), dtype=np.float32)
    ys = np.linspace(0, grid_y, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, grid_x, w, endpoint=False, dtype=np.float32)
    y0 = np.floor(ys).astype(np.int32) % grid_y
    x0 = np.floor(xs).astype(np.int32) % grid_x
    y1 = (y0 + 1) % grid_y
    x1 = (x0 + 1) % grid_x
    ty = (ys - np.floor(ys))[:, None]
    tx = (xs - np.floor(xs))[None, :]
    # Quintic smoothstep
    sy = ty * ty * ty * (ty * (ty * 6.0 - 15.0) + 10.0)
    sx = tx * tx * tx * (tx * (tx * 6.0 - 15.0) + 10.0)
    c00 = g[np.ix_(y0, x0)]
    c10 = g[np.ix_(y0, x1)]
    c01 = g[np.ix_(y1, x0)]
    c11 = g[np.ix_(y1, x1)]
    return ((c00 * (1.0 - sx) + c10 * sx) * (1.0 - sy) + (c01 * (1.0 - sx) + c11 * sx) * sy).astype(np.float32)


def seamless_fbm(h: int, w: int, octaves: list[tuple[int, int, float]], seed: int) -> np.ndarray:
    acc = np.zeros((h, w), dtype=np.float32)
    wsum = 0.0
    for i, (gy, gx, wt) in enumerate(octaves):
        acc += seamless_value_noise(h, w, gy, gx, seed + i * 97) * wt
        wsum += wt
    return acc / max(wsum, 1e-6)


def seamless_voronoi_pebble(size: int, cells: int, seed: int, jitter: float = 0.82) -> tuple[np.ndarray, np.ndarray]:
    """Tileable cellular Voronoi (F1, F2-F1) for pebble cowhide leather & hammered bronze dimples."""
    rng = np.random.default_rng(seed)
    pts_y = (np.arange(cells)[:, None] + 0.5 + (rng.random((cells, cells)) - 0.5) * jitter) % cells
    pts_x = (np.arange(cells)[None, :] + 0.5 + (rng.random((cells, cells)) - 0.5) * jitter) % cells

    yy = np.linspace(0, cells, size, endpoint=False, dtype=np.float32)[:, None]
    xx = np.linspace(0, cells, size, endpoint=False, dtype=np.float32)[None, :]
    cy = np.floor(yy).astype(np.int32)
    cx = np.floor(xx).astype(np.int32)

    d1 = np.full((size, size), 1e6, dtype=np.float32)
    d2 = np.full((size, size), 1e6, dtype=np.float32)

    for dy in (-1, 0, 1):
        ny = (cy + dy) % cells
        for dx in (-1, 0, 1):
            nx = (cx + dx) % cells
            py = pts_y[ny, nx]
            px = pts_x[ny, nx]
            diff_y = yy - py
            diff_y -= cells * np.round(diff_y / cells)
            diff_x = xx - px
            diff_x -= cells * np.round(diff_x / cells)
            dist = np.sqrt(diff_x * diff_x + diff_y * diff_y)
            mask1 = dist < d1
            d2 = np.where(mask1, d1, np.minimum(d2, dist))
            d1 = np.where(mask1, dist, d1)

    return d1, (d2 - d1)


def height_to_normal_ue(height: np.ndarray, strength: float, tileable: bool = False) -> np.ndarray:
    """Convert scalar height [0..1] to OpenGL-style normal (UE import sets flip_green_channel=True or we encode DX directly).
    Here we encode DIRECTX tangent-space normal directly (R=+X right, G=+Y down, B=+Z up) so flip_green_channel=False!
    Wait: UE5 TC_Normalmap expects DirectX (+Y down = green increases when height slopes upward along -Y -> gy = dH/dy).
    Let's verify: surface z = H(x,y), normal n = (-dH/dx, -dH/dy, 1) in math (+Y up), so in image coords (+Y down):
      nx = -dH/dx, ny_dx = +dH/dy (wait: in UE tangent space, V goes top->bottom = +Y_img, so +Y_tangent points DOWN.
      A bump facing UP (top edge of raised ridge, dH/dy_img > 0) has normal pointing toward -Y_img = -Y_tangent -> ny = -dH/dy_img!)
    So nx = -dH/dx, ny = -dH/dy_img gives standard DirectX normal map (+G = facing bottom, -G = facing top)!
    """
    if tileable:
        dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5
        dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5
    else:
        dx = np.zeros_like(height)
        dy = np.zeros_like(height)
        dx[:, 1:-1] = (height[:, 2:] - height[:, :-2]) * 0.5
        dy[1:-1, :] = (height[2:, :] - height[:-2, :]) * 0.5
    nx = -dx * strength
    ny = -dy * strength
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv) * 0.5 + 0.5, (ny * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def save_orm(path: Path, ao: np.ndarray, rough: np.ndarray, metal: np.ndarray) -> None:
    orm = np.stack([
        np.clip(ao * 255.0, 0, 255),
        np.clip(rough * 255.0, 0, 255),
        np.clip(metal * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    Image.fromarray(orm, mode="RGB").save(path, compress_level=3)


# ---------------------------------------------------------------------------
# 1. Parchment Spread + 16 Culinary Illustrations (Transparent-Alpha Sepia Ink!)
# ---------------------------------------------------------------------------
def build_parchment_and_illustrations() -> dict[str, Path]:
    out: dict[str, Path] = {}
    # Archive raw masters to F:/SourceAssets for clean reproducibility
    for key, src in RAW_FILES.items():
        if not src.exists():
            raise FileNotFoundError(f"Missing raw illustration source: {src}")
        dst = SRC_ARCHIVE / f"{key}.jpg"
        if not dst.exists():
            shutil.copy2(src, dst)

    # A. Full-bleed 3072x2304 (1.5x super-sharp!) expanded-frame antique parchment spread
    # Trims outer dead blank paper edge (56..1144, 46..844) while keeping FULL Baroque corners + ~30px outer margin,
    # widening the usable inner typography canvas symmetrically (+30 logical px wider, +60 logical px taller)!
    raw_p = Image.open(RAW_FILES["parchment"]).convert("RGB")
    paper = raw_p.crop((56, 46, 1144, 844)).resize((3072, 2304), Image.Resampling.LANCZOS)
    paper = paper.filter(ImageFilter.UnsharpMask(radius=1.5, percent=80, threshold=3))
    p_arr = np.asarray(paper, dtype=np.float32)
    # Warm archival candle-lit contrast & clean center spine gutter shadow
    p_arr = np.clip((p_arr - 128.0) * 1.07 + 129.0, 0, 255)
    xg = np.linspace(-1.0, 1.0, 3072, dtype=np.float32)[None, :]
    gutter = 1.0 - 0.14 * np.exp(-((xg / 0.036) ** 2))
    p_arr = np.clip(p_arr * gutter[:, :, None], 0, 255).astype(np.uint8)
    paper_path = TEX_DIR / "T_CookingManual_Paper.png"
    Image.fromarray(p_arr, mode="RGB").save(paper_path, compress_level=3)
    out["T_CookingManual_Paper"] = paper_path

    # Helper: convert white-bg sepia pen-and-watercolor art into crisp lossless RGBA transparent texture
    # (RGB-only unsharp mask + enriched sepia ink keeps fine pen lines razor-sharp even down to 48px step icons!)
    def extract_etching_rgba(img: Image.Image, target_size: int, white_cut: float = 236.0, protect_interior: bool = False) -> Image.Image:
        rgb = np.asarray(img.convert("RGB"), dtype=np.float32)
        lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
        wpt = float(np.percentile(lum, 94))
        scale = 255.0 / max(200.0, min(252.0, wpt))
        rgb = np.clip(rgb * scale, 0, 255)
        lum2 = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
        sat = np.max(rgb, axis=2) - np.min(rgb, axis=2)
        darkness = np.clip((248.0 - lum2) / max(1.0, 248.0 - 146.0), 0.0, 1.0)
        chroma = np.clip((sat - 9.0) / 36.0, 0.0, 1.0)
        ink_alpha = np.clip(np.maximum(darkness * 1.42, chroma * 1.18), 0.0, 1.0)
        ink_alpha = np.where((lum2 > white_cut) & (sat < 14.0), 0.0, ink_alpha)
        if protect_interior:
            h, w = lum2.shape
            ext = np.zeros((h, w), dtype=bool)
            passable = (lum2 > 228.0) & (sat < 18.0)
            q: deque[tuple[int, int]] = deque()
            for x in range(w):
                if passable[0, x] and not ext[0, x]:
                    ext[0, x] = True; q.append((0, x))
                if passable[h - 1, x] and not ext[h - 1, x]:
                    ext[h - 1, x] = True; q.append((h - 1, x))
            for y in range(h):
                if passable[y, 0] and not ext[y, 0]:
                    ext[y, 0] = True; q.append((y, 0))
                if passable[y, w - 1] and not ext[y, w - 1]:
                    ext[y, w - 1] = True; q.append((y, w - 1))
            while q:
                cy, cx = q.popleft()
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < h and 0 <= nx < w and passable[ny, nx] and not ext[ny, nx]:
                        ext[ny, nx] = True
                        q.append((ny, nx))
            ext_d = ext.copy()
            ext_d[1:, :] |= ext[:-1, :]
            ext_d[:-1, :] |= ext[1:, :]
            ext_d[:, 1:] |= ext[:, :-1]
            ext_d[:, :-1] |= ext[:, 1:]
            ink_alpha = np.where(~ext_d, np.maximum(ink_alpha, 0.90), ink_alpha)
        # Richer iron-gall sepia ink on dark strokes so pen lines never wash out in 3D capture
        darken = np.clip((lum2 - 24.0) / 231.0, 0.0, 1.0)
        out_rgb = np.clip(rgb * (0.88 + 0.12 * darken[:, :, None]), 0, 255)

        mask = ink_alpha > 0.08
        ys_m, xs_m = np.where(mask)
        if len(xs_m) > 20:
            pad_x = max(6, int((xs_m.max() - xs_m.min()) * 0.04))
            pad_y = max(6, int((ys_m.max() - ys_m.min()) * 0.04))
            bx0 = max(0, int(xs_m.min()) - pad_x)
            by0 = max(0, int(ys_m.min()) - pad_y)
            bx1 = min(rgb.shape[1], int(xs_m.max()) + pad_x)
            by1 = min(rgb.shape[0], int(ys_m.max()) + pad_y)
            out_rgb = out_rgb[by0:by1, bx0:bx1]
            ink_alpha = ink_alpha[by0:by1, bx0:bx1]

        rgba = np.dstack([out_rgb, np.clip(ink_alpha * 255.0, 0, 255)]).astype(np.uint8)
        pil_rgba = Image.fromarray(rgba, mode="RGBA")
        cw, ch = pil_rgba.size
        s = (target_size * 0.95) / max(cw, ch)
        nw, nh = max(1, int(round(cw * s))), max(1, int(round(ch * s)))
        resized = pil_rgba.resize((nw, nh), Image.Resampling.LANCZOS)
        # Crisp RGB-only unsharp mask (keeps transparent alpha edges 100% halo-free!)
        r_rgb = resized.convert("RGB").filter(ImageFilter.UnsharpMask(radius=1.1, percent=95, threshold=3))
        r_a = resized.split()[3]
        sharpened = Image.merge("RGBA", (*r_rgb.split(), r_a))
        canvas = Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))
        canvas.paste(sharpened, ((target_size - nw) // 2, (target_size - nh) // 2))
        return canvas

    # B. Hero Dishes + Guild Crest (1024x1024 native lossless RGBA!)
    for out_name, raw_key, prot in [
        ("T_CookIllust_dish_tomato_scrambled_eggs", "tomato_eggs",       False),
        ("T_CookIllust_dish_tomato_stir_fry_pork",  "tomato_pork",       False),
        ("T_CookIllust_dish_hunter_pot_stew",       "hunter_stew",       False),
        ("T_CookIllust_dish_crystal_dumplings",     "crystal_dumplings", True),
        ("T_CookIllust_crest",                      "crest",             False),
    ]:
        if RAW_FILES[raw_key].exists():
            im = extract_etching_rgba(Image.open(RAW_FILES[raw_key]), 1024, protect_interior=prot)
            p = TEX_DIR / f"{out_name}.png"
            im.save(p, compress_level=3)
            out[out_name] = p

    if RAW_FILES["flour"].exists():
        im = extract_etching_rgba(Image.open(RAW_FILES["flour"]), 512, protect_interior=True)
        p = TEX_DIR / "T_CookIllust_flour.png"
        im.save(p, compress_level=3)
        out["T_CookIllust_flour"] = p

    # C. 2x2 Quadrant Sheets -> 12 Crisp 512x512 RGBA Etchings
    def split_quad(raw_key: str, names: list[str], center_inset: int = 8, outer_inset: int = 10) -> None:
        sheet = Image.open(RAW_FILES[raw_key]).convert("RGB")
        sw, sh = sheet.size
        mx, my = sw // 2, sh // 2
        boxes = [
            (outer_inset,       outer_inset,       mx - center_inset, my - center_inset),
            (mx + center_inset, outer_inset,       sw - outer_inset,  my - center_inset),
            (outer_inset,       my + center_inset, mx - center_inset, sh - outer_inset),
            (mx + center_inset, my + center_inset, sw - outer_inset,  sh - outer_inset),
        ]
        for nm, box in zip(names, boxes):
            im = extract_etching_rgba(sheet.crop(box), 512)
            p = TEX_DIR / f"{nm}.png"
            im.save(p, compress_level=3)
            out[nm] = p

    split_quad("ingredients", [
        "T_CookIllust_tomato", "T_CookIllust_egg",
        "T_CookIllust_seasoning_oil", "T_CookIllust_seasoning_salt",
    ], center_inset=10, outer_inset=12)

    # NOTE: raw_cookmanual_extra_items has thin black 2x2 grid lines -> 22px center inset eliminates every divider pixel!
    split_quad("extra_items", [
        "T_CookIllust_raw_meat_chunk", "T_CookIllust_potato",
        "T_CookIllust_carrot", "T_CookIllust_method_simmer_stew",
    ], center_inset=24, outer_inset=16)

    split_quad("utensils", [
        "T_CookIllust_wok", "T_CookIllust_cleaver",
        "T_CookIllust_hearth", "T_CookIllust_platter",
    ], center_inset=10, outer_inset=12)

    return out


# ---------------------------------------------------------------------------
# 2. 1K Gilded Deckled Page Edges (Warm Stacked Vellum Leaf Striations)
# ---------------------------------------------------------------------------
def build_page_edges() -> dict[str, Path]:
    w, h = 1024, 512
    rng = np.random.default_rng(20261208)
    # 220 organic individual vellum page layers along Y
    y_norm = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    x_norm = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    # Subtle paper deckle wobble along X
    wobble = seamless_fbm(h, w, [(8, 8, 0.5), (16, 16, 0.3), (32, 32, 0.2)], seed=101)
    y_warp = np.clip((y_norm * h + (wobble - 0.5) * 3.2), 0, h - 1)

    # High-frequency leaf thickness profile
    leaf_profile = rng.uniform(0.68, 1.0, size=h).astype(np.float32)
    # Periodic signature bundle gaps (every ~28 sheets a subtle stitched gathering shadow)
    for s in range(18, h, 32):
        leaf_profile[max(0, s - 1):min(h, s + 2)] *= 0.62
    # Interpolate along warped Y
    yi = np.clip(np.round(y_warp).astype(np.int32), 0, h - 1)
    striation = leaf_profile[yi]

    # Warm tea-aged cream vellum with subtle gilt dust edge burnish
    age = seamless_fbm(h, w, [(4, 8, 0.6), (12, 24, 0.4)], seed=202)
    edge_gilt = np.exp(-((y_norm - 0.5) / 0.48) ** 6)
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[:, :, 0] = (206.0 + 18.0 * age) * (0.76 + 0.24 * striation)
    base[:, :, 1] = (184.0 + 16.0 * age) * (0.74 + 0.26 * striation)
    base[:, :, 2] = (142.0 + 14.0 * age) * (0.70 + 0.30 * striation)
    # Faint warm top/bottom cover-contact shadow
    shadow = 0.72 + 0.28 * np.maximum(0.0, np.sin(np.pi * np.clip(y_norm, 0.0, 1.0))) ** 0.25
    base *= shadow[:, :, None]

    bc_path = TEX_DIR / "T_CookingManual_PageEdges_BC.png"
    n_path = TEX_DIR / "T_CookingManual_PageEdges_N.png"
    Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB").save(bc_path, compress_level=3)
    n_arr = height_to_normal_ue(striation * 0.75 + wobble * 0.25, strength=7.5, tileable=True)
    Image.fromarray(n_arr, mode="RGB").save(n_path, compress_level=3)
    return {"T_CookingManual_PageEdges_BC": bc_path, "T_CookingManual_PageEdges_N": n_path}


# ---------------------------------------------------------------------------
# 3. 1K Seamless Hammered Antique Copper-Bronze (Corners, Rivets & Clasps)
# ---------------------------------------------------------------------------
def build_hammered_bronze() -> dict[str, Path]:
    sz = 1024
    # Multi-scale peen-hammer dimples (coarse artisan strikes + fine forging texture)
    d1_a, edge_a = seamless_voronoi_pebble(sz, cells=18, seed=303, jitter=0.78)
    d1_b, _      = seamless_voronoi_pebble(sz, cells=42, seed=404, jitter=0.85)
    # Each hammer strike leaves a shallow concave dimple with raised burnished ridge around edge
    dimple = np.clip(d1_a * 1.25, 0.0, 1.0) ** 1.55
    micro  = seamless_fbm(sz, sz, [(16, 16, 0.45), (48, 48, 0.35), (128, 128, 0.20)], seed=505)
    scratch = seamless_fbm(sz, sz, [(8, 64, 0.6), (24, 128, 0.4)], seed=606)

    height = np.clip(dimple * 0.62 + (d1_b ** 1.4) * 0.16 + micro * 0.16 + scratch * 0.06, 0.0, 1.0)
    # Crevice patina darkens deepest hollows & tiny pits; raised hammer ridges shine warm burnished copper-gold!
    ridge = np.clip((height - 0.35) / 0.55, 0.0, 1.0)
    patina = np.clip(1.0 - ridge, 0.0, 1.0)

    # Authentic hand-forged antique copper-bronze: smooth rich bronze basecolor (no leopard spots!),
    # subtle macro patina waves, letting hammered normal dimples & roughness carry metallic specular sheen!
    macro_patina = seamless_fbm(sz, sz, [(4, 4, 0.55), (12, 12, 0.30), (32, 32, 0.15)], seed=656)
    col_hi = np.array([208.0, 160.0, 92.0], dtype=np.float32)   # burnished antique bronze highlight
    col_lo = np.array([132.0, 94.0, 48.0], dtype=np.float32)    # warm aged bronze mid-shadow
    blend = np.clip(0.55 * macro_patina + 0.30 * ridge + 0.15 * micro, 0.0, 1.0)
    bc = col_lo[None, None, :] * (1.0 - blend[:, :, None]) + col_hi[None, None, :] * blend[:, :, None]
    # Fine subtle brushed-metal micro-variation (no high-contrast spots)
    bc *= (0.94 + 0.12 * scratch[:, :, None])

    ao = np.clip(0.76 + 0.24 * ridge, 0.0, 1.0)
    rough = np.clip(0.22 + 0.20 * patina + (1.0 - macro_patina) * 0.10 + (micro - 0.5) * 0.08, 0.18, 0.54)
    metal = np.clip(0.94 - 0.08 * (patina ** 2), 0.80, 0.96)

    bc_p = TEX_DIR / "T_CookingManual_Bronze_BC.png"
    n_p  = TEX_DIR / "T_CookingManual_Bronze_N.png"
    orm_p = TEX_DIR / "T_CookingManual_Bronze_ORM.png"
    Image.fromarray(np.clip(bc, 0, 255).astype(np.uint8), mode="RGB").save(bc_p, compress_level=3)
    Image.fromarray(height_to_normal_ue(height, strength=3.4, tileable=True), mode="RGB").save(n_p, compress_level=3)
    save_orm(orm_p, ao, rough, metal)
    return {
        "T_CookingManual_Bronze_BC": bc_p,
        "T_CookingManual_Bronze_N": n_p,
        "T_CookingManual_Bronze_ORM": orm_p,
    }


# ---------------------------------------------------------------------------
# 4. 1K Seamless Oiled Espresso Calfskin Leather (Inner Binding & Spine Liner)
# ---------------------------------------------------------------------------
def build_inner_leather() -> dict[str, Path]:
    sz = 1024
    _, edge_big = seamless_voronoi_pebble(sz, cells=52, seed=707, jitter=0.88)
    _, edge_sm  = seamless_voronoi_pebble(sz, cells=110, seed=808, jitter=0.90)
    pebble = np.clip(edge_big * 3.2, 0.0, 1.0) ** 0.45 * 0.72 + np.clip(edge_sm * 3.0, 0.0, 1.0) ** 0.5 * 0.28
    macro  = seamless_fbm(sz, sz, [(6, 6, 0.55), (16, 16, 0.30), (48, 48, 0.15)], seed=909)
    height = np.clip(pebble * 0.74 + macro * 0.26, 0.0, 1.0)

    # Warm dark roasted-chestnut calfskin (reads rich & tactile, never pitch-black mud!)
    col_lo = np.array([46.0, 24.0, 13.0], dtype=np.float32)
    col_hi = np.array([96.0, 52.0, 28.0], dtype=np.float32)
    t = np.clip(pebble * 0.55 + macro * 0.45, 0.0, 1.0)
    bc = col_lo[None, None, :] * (1.0 - t[:, :, None]) + col_hi[None, None, :] * t[:, :, None]

    ao = np.clip(0.54 + 0.46 * pebble, 0.0, 1.0)
    rough = np.clip(0.54 + 0.20 * (1.0 - pebble) + (macro - 0.5) * 0.08, 0.44, 0.78)
    metal = np.zeros((sz, sz), dtype=np.float32)

    bc_p = TEX_DIR / "T_CookingManual_Leather_BC.png"
    n_p  = TEX_DIR / "T_CookingManual_Leather_N.png"
    orm_p = TEX_DIR / "T_CookingManual_Leather_ORM.png"
    Image.fromarray(np.clip(bc, 0, 255).astype(np.uint8), mode="RGB").save(bc_p, compress_level=3)
    Image.fromarray(height_to_normal_ue(height, strength=6.0, tileable=True), mode="RGB").save(n_p, compress_level=3)
    save_orm(orm_p, ao, rough, metal)
    return {
        "T_CookingManual_Leather_BC": bc_p,
        "T_CookingManual_Leather_N": n_p,
        "T_CookingManual_Leather_ORM": orm_p,
    }


# ---------------------------------------------------------------------------
# 5. Bespoke 2K Leather & Gold-Leaf Cover Atlas (Front + Spine + Back + Turn-ins)
# ---------------------------------------------------------------------------
# Exact UV layout shared 1:1 with author_cooking_manual_meshes.py:
#   Front Cover : u in [0.02, 0.46], v_top_down in [0.16, 0.84]  (px: x=41..942,   y=328..1720 -> 901 x 1392)
#   Spine Strip : u in [0.47, 0.53], v_top_down in [0.16, 0.84]  (px: x=963..1085, y=328..1720 -> 122 x 1392)
#   Back Cover  : u in [0.54, 0.98], v_top_down in [0.16, 0.84]  (px: x=1106..2007,y=328..1720 -> 901 x 1392)
#   Top/Bot Edge: v_top_down in [0.0, 0.15] & [0.85, 1.0]        (clean oiled leather wrap for bevels/inner lips)
COVER_UV = {
    "front": (0.02, 0.46, 0.16, 0.84),
    "spine": (0.47, 0.53, 0.16, 0.84),
    "back":  (0.54, 0.98, 0.16, 0.84),
}


def build_cover_atlas() -> dict[str, Path]:
    sz = 2048
    # Base tiled 1024 pebble cowhide repeated 2x2 for ultra-sharp leather grain at 2048px
    _, peb1 = seamless_voronoi_pebble(1024, cells=68, seed=1111, jitter=0.88)
    _, peb2 = seamless_voronoi_pebble(1024, cells=140, seed=1212, jitter=0.90)
    peb_tile = np.clip(peb1 * 3.1, 0.0, 1.0) ** 0.46 * 0.70 + np.clip(peb2 * 3.0, 0.0, 1.0) ** 0.50 * 0.30
    pebble = np.tile(peb_tile, (2, 2))
    macro = seamless_fbm(sz, sz, [(6, 6, 0.50), (16, 16, 0.30), (48, 48, 0.20)], seed=1313)
    scuff = seamless_fbm(sz, sz, [(12, 32, 0.5), (36, 96, 0.5)], seed=1414)

    # Rich oiled caramel-chestnut saddle leather base
    c_deep = np.array([62.0, 30.0, 15.0], dtype=np.float32)
    c_mid  = np.array([112.0, 58.0, 29.0], dtype=np.float32)
    c_warm = np.array([146.0, 82.0, 42.0], dtype=np.float32)
    lt = np.clip(macro * 0.65 + pebble * 0.35, 0.0, 1.0)
    bc = c_deep[None, None, :] * (1.0 - lt[:, :, None]) + c_mid[None, None, :] * lt[:, :, None]
    # Subtle warm rub-up highlights on raised leather grain & gentle edge wear
    burnish_mask = np.clip((scuff - 0.54) * 2.4, 0.0, 1.0)
    bc = bc * (1.0 - 0.24 * burnish_mask[:, :, None]) + c_warm[None, None, :] * (0.24 * burnish_mask[:, :, None])

    # Panel vignettes (dark hand-rubbed border patina around Front, Spine & Back panels!)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    panel_shade = np.ones((sz, sz), dtype=np.float32)
    for key, (u0, u1, v0, v1) in COVER_UV.items():
        in_p = (xx >= u0) & (xx <= u1) & (yy >= v0) & (yy <= v1)
        lu = (xx - u0) / max(1e-5, u1 - u0)
        lv = (yy - v0) / max(1e-5, v1 - v0)
        edge_d = np.minimum(np.minimum(lu, 1.0 - lu), np.minimum(lv, 1.0 - lv))
        # Darken outer border bevel slightly, warm highlight gently toward center
        vig = np.clip(0.68 + 0.42 * np.clip(edge_d / 0.14, 0.0, 1.0), 0.68, 1.06)
        if key == "spine":
            # Vertical cylindrical spine edge darkening + 5 raised leather hub highlights
            vig = np.clip(0.72 + 0.32 * np.sin(np.pi * np.clip(lu, 0.0, 1.0)), 0.68, 1.04)
        panel_shade = np.where(in_p, vig, panel_shade)
    bc *= panel_shade[:, :, None]

    # Masks for Blind-Tooling (recessed darkened leather grooves) & Gold-Leaf Hot-Stamping!
    blind_img = Image.new("L", (sz, sz), 0)
    gold_img  = Image.new("L", (sz, sz), 0)
    stitch_img = Image.new("L", (sz, sz), 0)
    db = ImageDraw.Draw(blind_img)
    dg = ImageDraw.Draw(gold_img)
    ds = ImageDraw.Draw(stitch_img)

    def px_rect(u0: float, u1: float, v0: float, v1: float) -> tuple[int, int, int, int]:
        return (int(round(u0 * sz)), int(round(v0 * sz)), int(round(u1 * sz)), int(round(v1 * sz)))

    def draw_filigree_corner(draw: ImageDraw.ImageDraw, cx: int, cy: int, sx: int, sy: int, rad: int) -> None:
        # Elegant Renaissance scroll corner flourish (pure vector geometry -> crisp at 2K!)
        pts = [
            (cx, cy),
            (cx + sx * rad, cy),
            (cx + sx * int(rad * 0.72), cy + sy * int(rad * 0.24)),
            (cx + sx * int(rad * 0.24), cy + sy * int(rad * 0.72)),
            (cx, cy + sy * rad),
        ]
        draw.line(pts, fill=240, width=5)
        # Inner scroll diamond & botanical trefoil dots
        mx, my = cx + sx * int(rad * 0.36), cy + sy * int(rad * 0.36)
        r2 = max(10, rad // 5)
        draw.polygon([(mx, my - r2), (mx + r2, my), (mx, my + r2), (mx - r2, my)], fill=235)
        for ox, oy in ((0.62, 0.14), (0.14, 0.62), (0.54, 0.54)):
            px_, py_ = cx + sx * int(rad * ox), cy + sy * int(rad * oy)
            draw.ellipse((px_ - 6, py_ - 6, px_ + 6, py_ + 6), fill=220)

    def draw_board_frame(u0: float, u1: float, v0: float, v1: float, is_front: bool) -> None:
        x0, y0, x1, y1 = px_rect(u0, u1, v0, v1)
        w = x1 - x0
        h = y1 - y0
        # 1. Saddle stitching running along perimeter (44 px inside board edge)
        st_m = 40
        step = 18
        for x in range(x0 + st_m, x1 - st_m, step):
            ds.line((x, y0 + st_m, x + 9, y0 + st_m), fill=230, width=3)
            ds.line((x, y1 - st_m, x + 9, y1 - st_m), fill=230, width=3)
        for y in range(y0 + st_m, y1 - st_m, step):
            ds.line((x0 + st_m, y, x0 + st_m, y + 9), fill=230, width=3)
            ds.line((x1 - st_m, y, x1 - st_m, y + 9), fill=230, width=3)

        # 2. Deep blind-tooled Renaissance double frame (recessed darkened leather border)
        b1 = 68
        b2 = 96
        db.rectangle((x0 + b1, y0 + b1, x1 - b1, y1 - b1), outline=240, width=10)
        db.rectangle((x0 + b2, y0 + b2, x1 - b2, y1 - b2), outline=210, width=6)

        # 3. Gold-leaf hairline inner frame + Renaissance corner scrolls (clear of 3D corner metal caps!)
        g1 = 114
        g2 = 128
        dg.rectangle((x0 + g1, y0 + g1, x1 - g1, y1 - g1), outline=245, width=6)
        dg.rectangle((x0 + g2, y0 + g2, x1 - g2, y1 - g2), outline=200, width=3)
        db.rectangle((x0 + g1 - 3, y0 + g1 - 3, x1 - g1 + 3, y1 - g1 + 3), outline=160, width=12)

        for cx, cy, sx, sy in [
            (x0 + g2 + 8, y0 + g2 + 8,  1,  1),
            (x1 - g2 - 8, y0 + g2 + 8, -1,  1),
            (x0 + g2 + 8, y1 - g2 - 8,  1, -1),
            (x1 - g2 - 8, y1 - g2 - 8, -1, -1),
        ]:
            draw_filigree_corner(dg, cx, cy, sx, sy, 92)

        cx_mid = (x0 + x1) // 2

        if is_front:
            # --- FRONT COVER: Hot-Stamped Gold-Leaf Title + Master-Chef Crest + Colophon ---
            f_title = ImageFont.truetype(str(FONT_MED), 96)
            f_sub   = ImageFont.truetype(str(FONT_REG), 38)
            f_foot  = ImageFont.truetype(str(FONT_REG), 30)

            # Top decorative divider + title cartouche
            ty = y0 + 245
            dg.line((cx_mid - 250, ty - 74, cx_mid + 250, ty - 74), fill=225, width=4)
            dg.polygon([(cx_mid, ty - 84), (cx_mid + 12, ty - 74), (cx_mid, ty - 64), (cx_mid - 12, ty - 74)], fill=245)

            title_str = "主 厨 手 记"
            # Blind-tooled press halo slightly wider than gold ink
            db.text((cx_mid, ty), title_str, font=f_title, fill=210, anchor="mm", stroke_width=4, stroke_fill=210)
            dg.text((cx_mid, ty), title_str, font=f_title, fill=255, anchor="mm")

            sub_str = "炉 火 与 百 味 录"
            dg.text((cx_mid, ty + 82), sub_str, font=f_sub, fill=235, anchor="mm")
            dg.line((cx_mid - 210, ty + 118, cx_mid + 210, ty + 118), fill=215, width=3)

            # Recessed circular blind-tooled medallion housing our verified Master-Chef Guild Crest!
            med_cy = y0 + int(h * 0.555)
            med_r = 250
            db.ellipse((cx_mid - med_r - 12, med_cy - med_r - 12, cx_mid + med_r + 12, med_cy + med_r + 12), outline=235, width=16)
            dg.ellipse((cx_mid - med_r, med_cy - med_r, cx_mid + med_r, med_cy + med_r), outline=240, width=6)
            dg.ellipse((cx_mid - med_r + 14, med_cy - med_r + 14, cx_mid + med_r - 14, med_cy + med_r - 14), outline=195, width=3)

            # Paste gold-foil ink alpha from raw_cookmanual_crest_1796743008824.jpg!
            crest_raw = Image.open(RAW_FILES["crest"]).convert("RGB")
            c_arr = np.asarray(crest_raw, dtype=np.float32)
            c_lum = 0.299 * c_arr[:, :, 0] + 0.587 * c_arr[:, :, 1] + 0.114 * c_arr[:, :, 2]
            c_ink = np.clip((236.0 - c_lum) / 145.0, 0.0, 1.0)
            c_ink = np.where(c_lum > 234.0, 0.0, c_ink)
            # Crop crest tightly
            ys_c, xs_c = np.where(c_ink > 0.12)
            c_crop = c_ink[ys_c.min():ys_c.max() + 1, xs_c.min():xs_c.max() + 1]
            c_pil = Image.fromarray(np.clip(c_crop * 255.0, 0, 255).astype(np.uint8), mode="L")
            cw, ch = c_pil.size
            cs = 412.0 / max(cw, ch)
            c_res = c_pil.resize((int(cw * cs), int(ch * cs)), Image.Resampling.LANCZOS)
            c_halo = c_res.filter(ImageFilter.GaussianBlur(radius=3.5))
            px0 = cx_mid - c_res.width // 2
            py0 = med_cy - c_res.height // 2
            # Combine into blind-tooled halo & bright gold-foil stamp
            blind_crop = blind_img.crop((px0, py0, px0 + c_res.width, py0 + c_res.height))
            blind_img.paste(ImageChops.lighter(blind_crop, c_halo), (px0, py0))
            gold_crop = gold_img.crop((px0, py0, px0 + c_res.width, py0 + c_res.height))
            gold_img.paste(ImageChops.lighter(gold_crop, c_res), (px0, py0))

            # Bottom engraved plaque line
            fy = y1 - 210
            dg.line((cx_mid - 230, fy - 34, cx_mid + 230, fy - 34), fill=205, width=3)
            dg.text((cx_mid, fy), "林溪镇灶房珍藏 · 巴纳比主厨辑录", font=f_foot, fill=230, anchor="mm")
            dg.line((cx_mid - 160, fy + 34, cx_mid + 160, fy + 34), fill=185, width=2)
        else:
            # --- BACK COVER: Restrained Blind-Tooled Diamond Trellis + Small Gold Colophon Emblem ---
            cy_mid = (y0 + y1) // 2
            db.polygon([(cx_mid, cy_mid - 240), (cx_mid + 180, cy_mid), (cx_mid, cy_mid + 240), (cx_mid - 180, cy_mid)], outline=215, width=10)
            dg.polygon([(cx_mid, cy_mid - 180), (cx_mid + 135, cy_mid), (cx_mid, cy_mid + 180), (cx_mid - 135, cy_mid)], outline=220, width=4)
            dg.ellipse((cx_mid - 42, cy_mid - 42, cx_mid + 42, cy_mid + 42), outline=230, width=4)
            f_back = ImageFont.truetype(str(FONT_REG), 34)
            dg.text((cx_mid, cy_mid), "灶", font=f_back, fill=235, anchor="mm")

    draw_board_frame(*COVER_UV["front"], is_front=True)
    draw_board_frame(*COVER_UV["back"],  is_front=False)

    # --- SPINE STRIP: 5 Raised Stitched Leather Bands + Gold Spine Rules + Vertical Title ---
    sx0, sy0, sx1, sy1 = px_rect(*COVER_UV["spine"])
    scx = (sx0 + sx1) // 2
    sh = sy1 - sy0
    # 5 horizontal spine hub bands matching 3D raised ribs on SM_CookingManual_Closed!
    rib_fracs = [0.14, 0.30, 0.56, 0.72, 0.86]
    for rf in rib_fracs:
        ry = sy0 + int(sh * rf)
        db.rectangle((sx0 + 6, ry - 18, sx1 - 6, ry + 18), fill=190)
        dg.line((sx0 + 14, ry - 20, sx1 - 14, ry - 20), fill=235, width=4)
        dg.line((sx0 + 14, ry + 20, sx1 - 14, ry + 20), fill=235, width=4)
    # Vertical gilded spine title between ribs 2 & 3 ("主厨手记")
    f_spine = ImageFont.truetype(str(FONT_MED), 54)
    for idx, ch in enumerate("主厨手记"):
        cy = sy0 + int(sh * (0.345 + idx * 0.052))
        db.text((scx, cy), ch, font=f_spine, fill=200, anchor="mm", stroke_width=3, stroke_fill=200)
        dg.text((scx, cy), ch, font=f_spine, fill=250, anchor="mm")
    # Small gold spine fleurons in top & bottom panels
    for rf in (0.07, 0.22, 0.64, 0.79, 0.93):
        fy = sy0 + int(sh * rf)
        dg.polygon([(scx, fy - 14), (scx + 14, fy), (scx, fy + 14), (scx - 14, fy)], fill=230)

    # Composite Blind-Tooling, Saddle Stitching & 24K Burnished Gold Leaf into BC / N / ORM!
    blind  = np.asarray(blind_img.filter(ImageFilter.GaussianBlur(radius=1.5)), dtype=np.float32) / 255.0
    gold   = np.asarray(gold_img.filter(ImageFilter.GaussianBlur(radius=0.6)), dtype=np.float32) / 255.0
    stitch = np.asarray(stitch_img, dtype=np.float32) / 255.0

    # Subtle authentic foil wear so gold leaf looks centuries-treasured rather than CGI plastic
    gold_wear = np.clip(0.84 + 0.28 * scuff - 0.14 * (1.0 - pebble), 0.62, 1.0)
    gold_eff = np.clip(gold * gold_wear, 0.0, 1.0)

    # Darken recessed blind-tooled leather
    bc *= (1.0 - 0.44 * blind[:, :, None])
    # Warm waxed linen thread for saddle stitching
    stitch_col = np.array([178.0, 146.0, 102.0], dtype=np.float32)
    bc = bc * (1.0 - 0.78 * stitch[:, :, None]) + stitch_col[None, None, :] * (0.78 * stitch[:, :, None])
    # Gleaming antique burnished 24K gold leaf
    gold_col = np.stack([
        228.0 - 28.0 * (1.0 - gold_wear),
        186.0 - 30.0 * (1.0 - gold_wear),
        98.0  - 20.0 * (1.0 - gold_wear),
    ], axis=-1)
    bc = bc * (1.0 - gold_eff[:, :, None]) + gold_col * gold_eff[:, :, None]

    # Height for embossed Normal map: leather grain + recessed blind tooling + slightly recessed stamped foil bed w/ crisp foil ridge!
    height = np.clip(
        pebble * 0.46 + macro * 0.16 - blind * 0.34 + stitch * 0.14 + gold_eff * 0.10,
        0.0, 1.0,
    )
    ao = np.clip(0.58 + 0.42 * pebble - 0.36 * blind + 0.18 * gold_eff, 0.18, 1.0)
    rough_leather = np.clip(0.56 + 0.18 * (1.0 - pebble) - 0.08 * burnish_mask + 0.12 * blind, 0.42, 0.80)
    rough = rough_leather * (1.0 - gold_eff) + (0.22 + 0.10 * (1.0 - gold_wear)) * gold_eff
    metal = np.clip(gold_eff * 0.90, 0.0, 0.92)

    bc_p = TEX_DIR / "T_CookingManual_Cover_BC.png"
    n_p  = TEX_DIR / "T_CookingManual_Cover_N.png"
    orm_p = TEX_DIR / "T_CookingManual_Cover_ORM.png"
    Image.fromarray(np.clip(bc, 0, 255).astype(np.uint8), mode="RGB").save(bc_p, compress_level=3)
    Image.fromarray(height_to_normal_ue(height, strength=6.5, tileable=False), mode="RGB").save(n_p, compress_level=3)
    save_orm(orm_p, ao, rough, metal)
    return {
        "T_CookingManual_Cover_BC": bc_p,
        "T_CookingManual_Cover_N": n_p,
        "T_CookingManual_Cover_ORM": orm_p,
    }


# ---------------------------------------------------------------------------
# 6. 2K Proportional Woven Herringbone Satin Silk Bookmarks (Left: 目录 / Right: 末页)
# ---------------------------------------------------------------------------
def build_silk_bookmarks() -> dict[str, Path]:
    tile = 1024
    w = tile * 2
    h = round(tile * 2.35 / 1.84)  # 1308 px — exact physical 1:1 pixel density with SM_CookingManual_Bookmarks!
    rng = np.random.default_rng(20261208)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Fine woven herringbone silk twill (diagonal chevron shifts every 24 px across ribbon width!)
    chev_phase = np.abs(((xx % tile) % 36.0) - 18.0)
    twill = np.sin((yy * 0.92 + chev_phase * 1.15) * (2.0 * math.pi / 11.0))
    warp  = np.sin(xx * (2.0 * math.pi / 5.5))
    weft  = np.sin(yy * (2.0 * math.pi / 6.2))
    weave = 0.5 + 0.24 * twill + 0.14 * warp + 0.10 * weft + rng.normal(0, 0.025, (h, w)).astype(np.float32)
    weave = np.clip(weave, 0.0, 1.0)

    # Rich culinary heirloom silk dyes:
    #   Left (目录): Deep Bordeaux Burgundy Wine Silk  RGB(108, 30, 38) -> warm sheen RGB(132, 42, 48)
    #   Right(末页): Rich Antique Sage-Olive Herb Silk RGB(46, 78, 56)  -> warm sheen RGB(64, 102, 74)
    bc = np.zeros((h, w, 3), dtype=np.float32)
    silk_palettes = [
        (np.array([92.0, 26.0, 34.0], dtype=np.float32), np.array([128.0, 42.0, 48.0], dtype=np.float32)),
        (np.array([38.0, 68.0, 48.0], dtype=np.float32), np.array([62.0, 96.0, 70.0], dtype=np.float32)),
    ]
    for side, (c0, c1) in enumerate(silk_palettes):
        a, b = side * tile, (side + 1) * tile
        w_sl = weave[:, a:b, None]
        # Subtle silk sheen gradient + slight selvedge darkening along left/right ribbon edges
        ux = np.linspace(0.0, 1.0, tile, dtype=np.float32)[None, :]
        edge_vig = 0.84 + 0.16 * np.maximum(0.0, np.sin(np.pi * ux)) ** 0.35
        bc[:, a:b] = (c0 * (1.0 - w_sl) + c1 * w_sl) * edge_vig[:, :, None]

    # Gold-thread woven embroidery mask (selvedge borders, woven dash-braid, diamond fleurons & LXGW WenKai lettering!)
    emb_img = Image.new("L", (w, h), 0)
    de = ImageDraw.Draw(emb_img)
    font_lbl = ImageFont.truetype(str(FONT_MED), 232)

    for side, label in enumerate(("目录", "末页")):
        s = side * tile
        cx = s + tile // 2
        # Woven antique-gold selvedge borders (double metallic thread rails + woven stitch dashes!)
        for ex in (s + 44, s + 980):
            de.line((ex, 0, ex, h), fill=215, width=7)
        for ex in (s + 66, s + 958):
            de.line((ex, 0, ex, h), fill=185, width=3)
            for j in range(14, h - 14, 28):
                de.line((ex + (10 if ex < cx else -10), j, ex + (10 if ex < cx else -10), j + 13), fill=235, width=5)

        # Top woven chef chevron accent near outer visible ribbon tip
        y_top = int(h * 0.145)
        de.line((s + 280, y_top, s + 744, y_top), fill=210, width=5)
        de.polygon([(cx, y_top - 18), (cx + 20, y_top), (cx, y_top + 18), (cx - 20, y_top)], fill=245)

        # Crisp LXGW WenKai woven gold-thread title positioned in the 100% unobstructed upper visible ribbon window!
        de.text((cx, int(h * 0.365)), label, font=font_lbl, fill=255, anchor="mm")

        # Bottom woven rule + triple diamond fleuron + hem bar cleanly visible above page top edge
        y_bot = int(h * 0.515)
        de.line((s + 250, y_bot, s + 774, y_bot), fill=225, width=5)
        y_fl = int(h * 0.585)
        de.polygon([(cx, y_fl - 22), (cx + 22, y_fl), (cx, y_fl + 22), (cx - 22, y_fl)], fill=248)
        for ox in (-96, 96):
            de.polygon([(cx + ox, y_fl - 11), (cx + ox + 11, y_fl), (cx + ox, y_fl + 11), (cx + ox - 11, y_fl)], fill=210)
        # Fine woven hem accent in lower ribbon band
        y_hem = int(h * 0.720)
        de.line((s + 110, y_hem, s + 914, y_hem), fill=190, width=4)
        for hx in range(s + 130, s + 900, 32):
            de.rectangle((hx, y_hem + 12, hx + 14, y_hem + 20), fill=205)

    emb = np.asarray(emb_img.filter(ImageFilter.GaussianBlur(radius=0.5)), dtype=np.float32) / 255.0
    # Modulate gold embroidery slightly with thread stitch texture so it looks WOVEN, not painted!
    stitch_tex = 0.86 + 0.14 * np.sin(xx * (2.0 * math.pi / 4.2))
    emb_eff = np.clip(emb * stitch_tex, 0.0, 1.0)

    gold_thread = np.array([232.0, 198.0, 122.0], dtype=np.float32)
    bc = bc * (1.0 - emb_eff[:, :, None]) + gold_thread[None, None, :] * emb_eff[:, :, None]

    # Raised embroidery height over herringbone silk weave
    height = np.clip(weave * 0.52 + emb_eff * 0.48, 0.0, 1.0)
    ao = np.clip(0.76 + 0.24 * weave, 0.0, 1.0)
    # Satin silk roughness (0.50..0.64) vs gleaming metallic woven gold thread (0.24..0.32)!
    rough = np.clip((0.52 + 0.14 * (1.0 - weave)) * (1.0 - emb_eff) + 0.25 * emb_eff, 0.20, 0.72)
    metal = np.clip(emb_eff * 0.86, 0.0, 0.88)

    bc_p  = TEX_DIR / "T_CookingManual_Ribbon_BC.png"
    n_p   = TEX_DIR / "T_CookingManual_Ribbon_N.png"
    orm_p = TEX_DIR / "T_CookingManual_Ribbon_ORM.png"
    Image.fromarray(np.clip(bc, 0, 255).astype(np.uint8), mode="RGB").save(bc_p, compress_level=3)
    Image.fromarray(height_to_normal_ue(height, strength=5.0, tileable=False), mode="RGB").save(n_p, compress_level=3)
    save_orm(orm_p, ao, rough, metal)
    return {
        "T_CookingManual_Ribbon_BC": bc_p,
        "T_CookingManual_Ribbon_N": n_p,
        "T_CookingManual_Ribbon_ORM": orm_p,
    }


# ---------------------------------------------------------------------------
# 7. QA Contact Sheet (Inspect ALL PBR Textures & New Illustrations Visually!)
# ---------------------------------------------------------------------------
def build_qa_sheet(manifest: dict[str, Path]) -> Path:
    W, H = 2048, 1380
    sheet = Image.new("RGB", (W, H), (22, 20, 18))
    draw = ImageDraw.Draw(sheet)
    f_hdr = ImageFont.truetype(str(FONT_MED), 26)
    f_lbl = ImageFont.truetype(str(FONT_REG), 18)

    draw.text((28, 18), "COOKING MANUAL — 2K COVER, WOVEN SILK BOOKMARKS, BRONZE & 16 ETCHINGS PBR QA", font=f_hdr, fill=(235, 204, 134))

    def paste_tile(key: str, x: int, y: int, tw: int, th: int, title: str, bg=(236, 224, 198)) -> None:
        im = Image.open(manifest[key])
        if im.mode == "RGBA":
            card = Image.new("RGB", im.size, bg)
            card.paste(im, (0, 0), im)
            im = card
        im = im.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y))
        draw.rectangle((x, y, x + tw, y + th), outline=(92, 78, 56), width=2)
        draw.text((x + 6, y + th + 4), title, font=f_lbl, fill=(224, 214, 196))

    # Row 1: 2K Cover BC, Cover Normal, Cover ORM (Gold Metallic), Silk Ribbon BC, Silk Ribbon ORM
    paste_tile("T_CookingManual_Cover_BC",  28,  64, 420, 420, "Cover BaseColor (2K Caramel Cowhide + Gold Foil)")
    paste_tile("T_CookingManual_Cover_N",  468,  64, 420, 420, "Cover Normal (Pebble + Blind-Tooled Emboss)")
    paste_tile("T_CookingManual_Cover_ORM",908,  64, 420, 420, "Cover ORM (R=AO G=Rough B=Gold Metallic)")
    paste_tile("T_CookingManual_Ribbon_BC",1348, 64, 672, 420, "Woven Silk Ribbons BC (目录 Bordeaux / 末页 Olive)")

    # Row 2: Hammered Bronze BC/N, Inner Leather BC/N, Page Edges BC, Ribbon ORM
    paste_tile("T_CookingManual_Bronze_BC",    28,  526, 260, 260, "Hammered Bronze BC")
    paste_tile("T_CookingManual_Bronze_N",    304,  526, 260, 260, "Hammered Bronze N")
    paste_tile("T_CookingManual_Leather_BC",  580,  526, 260, 260, "Inner Calfskin BC")
    paste_tile("T_CookingManual_PageEdges_BC",856,  526, 472, 260, "Deckled Vellum Page Edges BC")
    paste_tile("T_CookingManual_Ribbon_ORM", 1348,  526, 672, 260, "Silk Ribbon ORM (Blue=Woven Gold Metallic!)")

    # Row 3: All 12 new/verified etchings composited over parchment cream!
    etchings = [
        ("T_CookIllust_crest", "Crest"),
        ("T_CookIllust_dish_tomato_scrambled_eggs", "西红柿炒鸡蛋"),
        ("T_CookIllust_dish_tomato_stir_fry_pork",  "西红柿小炒肉"),
        ("T_CookIllust_dish_hunter_pot_stew",       "乡野炖肉锅"),
        ("T_CookIllust_raw_meat_chunk",             "生肉块"),
        ("T_CookIllust_potato",                     "土豆"),
        ("T_CookIllust_carrot",                     "胡萝卜"),
        ("T_CookIllust_method_simmer_stew",         "铜炖锅"),
        ("T_CookIllust_tomato",                     "番茄"),
        ("T_CookIllust_egg",                        "鸡蛋"),
        ("T_CookIllust_seasoning_oil",              "清油"),
        ("T_CookIllust_seasoning_salt",             "细海盐"),
    ]
    for idx, (k, lbl) in enumerate(etchings):
        col = idx % 6
        row = idx // 6
        paste_tile(k, 28 + col * 334, 834 + row * 268, 224, 224, lbl)

    qa_path = REV_DIR / "COOKING_MANUAL_PBR_MATERIALS_QA.png"
    sheet.save(qa_path, compress_level=3)
    return qa_path


def main() -> None:
    manifest: dict[str, Path] = {}
    manifest.update(build_parchment_and_illustrations())
    manifest.update(build_page_edges())
    manifest.update(build_hammered_bronze())
    manifest.update(build_inner_leather())
    manifest.update(build_cover_atlas())
    manifest.update(build_silk_bookmarks())
    qa_path = build_qa_sheet(manifest)

    rec = {
        "texture_count": len(manifest),
        "textures": {k: str(v) for k, v in manifest.items()},
        "cover_uv": COVER_UV,
        "qa_sheet": str(qa_path),
    }
    (TEX_DIR.parent / "textures-manifest.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"COOKING_MANUAL_TEXTURES_AUTHORED count={len(manifest)} qa={qa_path}")


if __name__ == "__main__":
    main()
