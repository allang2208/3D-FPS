"""Author 2K PBR Cover, Hammered Alchemical Brass, Woven Silk Bookmarks & 3D Cycles Preview for 《炼金手记》 V2.

Produces production-faithful 2K PBR textures matching SM_CookingManual_Closed / AlchemyManualGeometry UV layout:
  F:/FPSGAMEData/ArtProduction/AlchemyManual20261221/Textures/
    - T_AlchemyManual_Cover_{BC,N,ORM}.png        (2048x2048 Deep Forest-Emerald Morocco Leather + 24K Gold Leaf)
    - T_AlchemyManual_Brass_{BC,N,ORM}.png        (1024x1024 Hammered Burnished Alchemical Gold-Brass)
    - T_AlchemyManual_PageEdges_{BC,N}.png        (1024x512  Warm Gilt-Dusted Deckled Vellum Leaves)
    - T_AlchemyManual_Ribbon_{BC,N,ORM}.png       (2048x1308 Woven Herringbone Silk: 目录 Crimson / 末页 Cobalt)
    - T_AlchemyManual_Leather_{BC,N,ORM}.png      (1024x1024 Deep Espresso-Emerald Inner Calfskin Liner)

And renders a 1024x1024 Blender 5.1 Cycles AgX 3/4 Hardcover 3D Preview + Cover Presentation Board:
  F:/FPSGAMEData/ArtReviews/AlchemyManual20261221/01_AlchemyManual_Cover_3D.png
  F:/FPSGAMEData/ArtReviews/AlchemyManual20261221/01_AlchemyManual_Cover_Preview.png

Modes:
  python author_alchemy_cover_preview.py --mode textures --crest <raw_cover_emblem_path>
  blender --background --python author_alchemy_cover_preview.py -- --mode render
  python author_alchemy_cover_preview.py --mode board
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from pathlib import Path

REPO_ROOT  = Path(r"D:/FPS3D/FPSGAME")
SRC_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/AlchemyManual20261221")
TEX_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/AlchemyManual20261221/Textures")
REV_DIR    = Path(r"F:/FPSGAMEData/ArtReviews/AlchemyManual20261221")
COOK_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208/CookingManual_Master.blend")
COOK_ICON  = Path(r"F:/FPSGAMEData/ArtProduction/CookingManual20261208/Icons/cooking_manual.png")
EQUIP_ICON = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EquipmentBlueprint/20261212-V1/Icons/equipment_blueprint_book.png")

FONT_REG = REPO_ROOT / "Content/UI/CookingManual/Fonts/LXGWWenKai-Regular.ttf"
FONT_MED = REPO_ROOT / "Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf"

COVER_UV = {
    "front": (0.02, 0.46, 0.16, 0.84),
    "spine": (0.47, 0.53, 0.16, 0.84),
    "back":  (0.54, 0.98, 0.16, 0.84),
}


def run_textures(crest_path: Path) -> None:
    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

    for d in (SRC_DIR / "RawIllustrations", TEX_DIR, REV_DIR):
        d.mkdir(parents=True, exist_ok=True)

    archived_crest = SRC_DIR / "RawIllustrations" / "cover_emblem.jpg"
    if crest_path.resolve() != archived_crest.resolve():
        shutil.copy2(crest_path, archived_crest)

    def seamless_value_noise(h: int, w: int, gy: int, gx: int, seed: int) -> np.ndarray:
        rng = np.random.default_rng(seed)
        g = rng.random((gy, gx), dtype=np.float32)
        ys = np.linspace(0, gy, h, endpoint=False, dtype=np.float32)
        xs = np.linspace(0, gx, w, endpoint=False, dtype=np.float32)
        y0 = np.floor(ys).astype(np.int32) % gy
        x0 = np.floor(xs).astype(np.int32) % gx
        y1 = (y0 + 1) % gy
        x1 = (x0 + 1) % gx
        ty = (ys - np.floor(ys))[:, None]
        tx = (xs - np.floor(xs))[None, :]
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

    def seamless_voronoi(size: int, cells: int, seed: int, jitter: float = 0.84) -> tuple[np.ndarray, np.ndarray]:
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
                diff_y = yy - pts_y[ny, nx]
                diff_y -= cells * np.round(diff_y / cells)
                diff_x = xx - pts_x[ny, nx]
                diff_x -= cells * np.round(diff_x / cells)
                dist = np.sqrt(diff_x * diff_x + diff_y * diff_y)
                m1 = dist < d1
                d2 = np.where(m1, d1, np.minimum(d2, dist))
                d1 = np.where(m1, dist, d1)
        return d1, (d2 - d1)

    def height_to_normal_dx(height: np.ndarray, strength: float, tileable: bool = False) -> np.ndarray:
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

    # 1. Deckled Vellum Page Edges (1024x512)
    w, h = 1024, 512
    rng = np.random.default_rng(20261221)
    y_norm = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    wobble = seamless_fbm(h, w, [(8, 8, 0.5), (16, 16, 0.3), (32, 32, 0.2)], seed=101)
    y_warp = np.clip(y_norm * h + (wobble - 0.5) * 3.2, 0, h - 1)
    leaf_prof = rng.uniform(0.68, 1.0, size=h).astype(np.float32)
    for s in range(18, h, 32):
        leaf_prof[max(0, s - 1):min(h, s + 2)] *= 0.62
    striation = leaf_prof[np.clip(np.round(y_warp).astype(np.int32), 0, h - 1)]
    age = seamless_fbm(h, w, [(4, 8, 0.6), (12, 24, 0.4)], seed=202)
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[:, :, 0] = (208.0 + 18.0 * age) * (0.76 + 0.24 * striation)
    base[:, :, 1] = (188.0 + 16.0 * age) * (0.74 + 0.26 * striation)
    base[:, :, 2] = (146.0 + 14.0 * age) * (0.70 + 0.30 * striation)
    shadow = 0.72 + 0.28 * np.maximum(0.0, np.sin(np.pi * np.clip(y_norm, 0.0, 1.0))) ** 0.25
    base *= shadow[:, :, None]
    Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_AlchemyManual_PageEdges_BC.png", compress_level=3)
    Image.fromarray(height_to_normal_dx(striation * 0.75 + wobble * 0.25, strength=7.2, tileable=True), mode="RGB").save(TEX_DIR / "T_AlchemyManual_PageEdges_N.png", compress_level=3)

    # 2. Hammered Burnished Alchemical Gold-Brass (1024x1024)
    sz = 1024
    d1_a, _ = seamless_voronoi(sz, cells=18, seed=313, jitter=0.78)
    d1_b, _ = seamless_voronoi(sz, cells=42, seed=414, jitter=0.85)
    dimple = np.clip(d1_a * 1.25, 0.0, 1.0) ** 1.55
    micro = seamless_fbm(sz, sz, [(16, 16, 0.45), (48, 48, 0.35), (128, 128, 0.20)], seed=515)
    scratch = seamless_fbm(sz, sz, [(8, 64, 0.6), (24, 128, 0.4)], seed=616)
    height = np.clip(dimple * 0.60 + (d1_b ** 1.4) * 0.16 + micro * 0.18 + scratch * 0.06, 0.0, 1.0)
    ridge = np.clip((height - 0.35) / 0.55, 0.0, 1.0)
    patina = np.clip(1.0 - ridge, 0.0, 1.0)
    macro_patina = seamless_fbm(sz, sz, [(4, 4, 0.55), (12, 12, 0.30), (32, 32, 0.15)], seed=666)
    col_hi = np.array([220.0, 178.0, 102.0], dtype=np.float32)
    col_lo = np.array([138.0, 104.0, 52.0], dtype=np.float32)
    blend = np.clip(0.55 * macro_patina + 0.30 * ridge + 0.15 * micro, 0.0, 1.0)
    bc_b = (col_lo[None, None, :] * (1.0 - blend[:, :, None]) + col_hi[None, None, :] * blend[:, :, None]) * (0.94 + 0.12 * scratch[:, :, None])
    Image.fromarray(np.clip(bc_b, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_AlchemyManual_Brass_BC.png", compress_level=3)
    Image.fromarray(height_to_normal_dx(height, strength=3.3, tileable=True), mode="RGB").save(TEX_DIR / "T_AlchemyManual_Brass_N.png", compress_level=3)
    save_orm(
        TEX_DIR / "T_AlchemyManual_Brass_ORM.png",
        np.clip(0.76 + 0.24 * ridge, 0.0, 1.0),
        np.clip(0.21 + 0.20 * patina + (1.0 - macro_patina) * 0.09 + (micro - 0.5) * 0.08, 0.18, 0.52),
        np.clip(0.95 - 0.08 * (patina ** 2), 0.82, 0.96),
    )

    # 3. Inner Deep Forest-Espresso Calfskin (1024x1024)
    _, edge_big = seamless_voronoi(sz, cells=54, seed=717, jitter=0.88)
    _, edge_sm  = seamless_voronoi(sz, cells=114, seed=818, jitter=0.90)
    pebble_in = np.clip(edge_big * 3.2, 0.0, 1.0) ** 0.45 * 0.72 + np.clip(edge_sm * 3.0, 0.0, 1.0) ** 0.5 * 0.28
    macro_in = seamless_fbm(sz, sz, [(6, 6, 0.55), (16, 16, 0.30), (48, 48, 0.15)], seed=919)
    col_in_lo = np.array([14.0, 32.0, 26.0], dtype=np.float32)
    col_in_hi = np.array([34.0, 68.0, 56.0], dtype=np.float32)
    t_in = np.clip(pebble_in * 0.55 + macro_in * 0.45, 0.0, 1.0)
    bc_in = col_in_lo[None, None, :] * (1.0 - t_in[:, :, None]) + col_in_hi[None, None, :] * t_in[:, :, None]
    Image.fromarray(np.clip(bc_in, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_AlchemyManual_Leather_BC.png", compress_level=3)
    Image.fromarray(height_to_normal_dx(np.clip(pebble_in * 0.74 + macro_in * 0.26, 0, 1), strength=5.8, tileable=True), mode="RGB").save(TEX_DIR / "T_AlchemyManual_Leather_N.png", compress_level=3)
    save_orm(
        TEX_DIR / "T_AlchemyManual_Leather_ORM.png",
        np.clip(0.54 + 0.46 * pebble_in, 0.0, 1.0),
        np.clip(0.54 + 0.20 * (1.0 - pebble_in) + (macro_in - 0.5) * 0.08, 0.44, 0.78),
        np.zeros((sz, sz), dtype=np.float32),
    )

    # 4. 2K Bespoke Deep Forest-Emerald Morocco Leather + 24K Gold-Leaf Cover Atlas
    csz = 2048
    _, peb1 = seamless_voronoi(1024, cells=72, seed=1121, jitter=0.88)
    _, peb2 = seamless_voronoi(1024, cells=146, seed=1222, jitter=0.90)
    peb_tile = np.clip(peb1 * 3.1, 0.0, 1.0) ** 0.46 * 0.70 + np.clip(peb2 * 3.0, 0.0, 1.0) ** 0.50 * 0.30
    pebble = np.tile(peb_tile, (2, 2))
    macro = seamless_fbm(csz, csz, [(6, 6, 0.50), (16, 16, 0.30), (48, 48, 0.20)], seed=1323)
    scuff = seamless_fbm(csz, csz, [(12, 32, 0.5), (36, 96, 0.5)], seed=1424)

    # Heirloom Deep Alchemical Emerald-Teal Morocco Goatskin (distinct from Cooking Caramel & Folio Prussian Blue!)
    c_deep = np.array([15.0, 38.0, 32.0], dtype=np.float32)
    c_mid  = np.array([29.0, 68.0, 56.0], dtype=np.float32)
    c_warm = np.array([48.0, 94.0, 76.0], dtype=np.float32)
    lt = np.clip(macro * 0.65 + pebble * 0.35, 0.0, 1.0)
    bc = c_deep[None, None, :] * (1.0 - lt[:, :, None]) + c_mid[None, None, :] * lt[:, :, None]
    burnish = np.clip((scuff - 0.52) * 2.4, 0.0, 1.0)
    bc = bc * (1.0 - 0.28 * burnish[:, :, None]) + c_warm[None, None, :] * (0.28 * burnish[:, :, None])

    yy, xx = np.mgrid[0:csz, 0:csz].astype(np.float32) / csz
    panel_shade = np.ones((csz, csz), dtype=np.float32)
    for key, (u0, u1, v0, v1) in COVER_UV.items():
        in_p = (xx >= u0) & (xx <= u1) & (yy >= v0) & (yy <= v1)
        lu = (xx - u0) / max(1e-5, u1 - u0)
        lv = (yy - v0) / max(1e-5, v1 - v0)
        edge_d = np.minimum(np.minimum(lu, 1.0 - lu), np.minimum(lv, 1.0 - lv))
        vig = np.clip(0.68 + 0.44 * np.clip(edge_d / 0.14, 0.0, 1.0), 0.68, 1.08)
        if key == "spine":
            vig = np.clip(0.72 + 0.34 * np.sin(np.pi * np.clip(lu, 0.0, 1.0)), 0.68, 1.06)
        panel_shade = np.where(in_p, vig, panel_shade)
    bc *= panel_shade[:, :, None]

    blind_img  = Image.new("L", (csz, csz), 0)
    gold_img   = Image.new("L", (csz, csz), 0)
    stitch_img = Image.new("L", (csz, csz), 0)
    db = ImageDraw.Draw(blind_img)
    dg = ImageDraw.Draw(gold_img)
    ds = ImageDraw.Draw(stitch_img)

    def px_rect(u0: float, u1: float, v0: float, v1: float) -> tuple[int, int, int, int]:
        return (int(round(u0 * csz)), int(round(v0 * csz)), int(round(u1 * csz)), int(round(v1 * csz)))

    def draw_alch_corner(draw: ImageDraw.ImageDraw, cx: int, cy: int, sx: int, sy: int, rad: int) -> None:
        # Alchemical astrolabe quarter-arc & star corner flourish
        pts = [
            (cx, cy),
            (cx + sx * rad, cy),
            (cx + sx * int(rad * 0.74), cy + sy * int(rad * 0.22)),
            (cx + sx * int(rad * 0.22), cy + sy * int(rad * 0.74)),
            (cx, cy + sy * rad),
        ]
        draw.line(pts, fill=240, width=5)
        mx, my = cx + sx * int(rad * 0.38), cy + sy * int(rad * 0.38)
        r2 = max(12, rad // 5)
        # 8-point miniature star in corner
        draw.polygon([(mx, my - r2), (mx + r2 // 3, my - r2 // 3), (mx + r2, my), (mx + r2 // 3, my + r2 // 3),
                      (mx, my + r2), (mx - r2 // 3, my + r2 // 3), (mx - r2, my), (mx - r2 // 3, my - r2 // 3)], fill=245)
        for ox, oy in ((0.68, 0.12), (0.12, 0.68), (0.58, 0.58)):
            px_, py_ = cx + sx * int(rad * ox), cy + sy * int(rad * oy)
            draw.ellipse((px_ - 6, py_ - 6, px_ + 6, py_ + 6), fill=220)

    def draw_board(u0: float, u1: float, v0: float, v1: float, is_front: bool) -> None:
        x0, y0, x1, y1 = px_rect(u0, u1, v0, v1)
        h_b = y1 - y0
        # Perimeter saddle stitching
        st_m, step = 40, 18
        for x in range(x0 + st_m, x1 - st_m, step):
            ds.line((x, y0 + st_m, x + 9, y0 + st_m), fill=230, width=3)
            ds.line((x, y1 - st_m, x + 9, y1 - st_m), fill=230, width=3)
        for y in range(y0 + st_m, y1 - st_m, step):
            ds.line((x0 + st_m, y, x0 + st_m, y + 9), fill=230, width=3)
            ds.line((x1 - st_m, y, x1 - st_m, y + 9), fill=230, width=3)

        # Recessed blind-tooled double leather frame
        db.rectangle((x0 + 68, y0 + 68, x1 - 68, y1 - 68), outline=240, width=10)
        db.rectangle((x0 + 96, y0 + 96, x1 - 96, y1 - 96), outline=210, width=6)

        # Gold-leaf inner hairline double frame + astrolabe corners
        g1, g2 = 114, 128
        dg.rectangle((x0 + g1, y0 + g1, x1 - g1, y1 - g1), outline=245, width=6)
        dg.rectangle((x0 + g2, y0 + g2, x1 - g2, y1 - g2), outline=205, width=3)
        db.rectangle((x0 + g1 - 3, y0 + g1 - 3, x1 - g1 + 3, y1 - g1 + 3), outline=160, width=12)

        for cx, cy, sx, sy in [
            (x0 + g2 + 8, y0 + g2 + 8,  1,  1),
            (x1 - g2 - 8, y0 + g2 + 8, -1,  1),
            (x0 + g2 + 8, y1 - g2 - 8,  1, -1),
            (x1 - g2 - 8, y1 - g2 - 8, -1, -1),
        ]:
            draw_alch_corner(dg, cx, cy, sx, sy, 94)

        cx_mid = (x0 + x1) // 2

        if is_front:
            f_title = ImageFont.truetype(str(FONT_MED), 96)
            f_sub   = ImageFont.truetype(str(FONT_REG), 38)
            f_foot  = ImageFont.truetype(str(FONT_REG), 30)

            ty = y0 + 245
            dg.line((cx_mid - 255, ty - 74, cx_mid + 255, ty - 74), fill=225, width=4)
            # 8-point celestial star ornament above title
            dg.polygon([(cx_mid, ty - 90), (cx_mid + 8, ty - 80), (cx_mid + 18, ty - 74), (cx_mid + 8, ty - 68),
                        (cx_mid, ty - 58), (cx_mid - 8, ty - 68), (cx_mid - 18, ty - 74), (cx_mid - 8, ty - 80)], fill=248)

            title_str = "炼 金 手 记"
            db.text((cx_mid, ty), title_str, font=f_title, fill=215, anchor="mm", stroke_width=4, stroke_fill=215)
            dg.text((cx_mid, ty), title_str, font=f_title, fill=255, anchor="mm")

            sub_str = "药 剂 与 萃 取 录"
            dg.text((cx_mid, ty + 82), sub_str, font=f_sub, fill=238, anchor="mm")
            dg.line((cx_mid - 215, ty + 118, cx_mid + 215, ty + 118), fill=215, width=3)

            # Recessed circular astrolabe gold medallion housing our hand-engraved Alchemy Cover Emblem!
            med_cy = y0 + int(h_b * 0.562)
            med_r = 258
            db.ellipse((cx_mid - med_r - 14, med_cy - med_r - 14, cx_mid + med_r + 14, med_cy + med_r + 14), outline=235, width=16)
            dg.ellipse((cx_mid - med_r, med_cy - med_r, cx_mid + med_r, med_cy + med_r), outline=245, width=6)
            dg.ellipse((cx_mid - med_r + 14, med_cy - med_r + 14, cx_mid + med_r - 14, med_cy + med_r - 14), outline=200, width=3)
            # Fine radial astrolabe degree ticks between the two medallion rings
            for k in range(36):
                ang = math.radians(k * 10.0)
                r_a = med_r - 12 if (k % 3 == 0) else med_r - 8
                r_b = med_r - 2
                dg.line((cx_mid + r_a * math.cos(ang), med_cy + r_a * math.sin(ang),
                         cx_mid + r_b * math.cos(ang), med_cy + r_b * math.sin(ang)),
                        fill=225 if (k % 3 == 0) else 175, width=3 if (k % 3 == 0) else 2)

            # Extract crisp monochrome dark-ink engraving alpha from archived_crest
            crest_raw = Image.open(archived_crest).convert("RGB")
            c_arr = np.asarray(crest_raw, dtype=np.float32)
            c_lum = 0.299 * c_arr[:, :, 0] + 0.587 * c_arr[:, :, 1] + 0.114 * c_arr[:, :, 2]
            c_ink = np.clip((232.0 - c_lum) / 145.0, 0.0, 1.0)
            c_ink = np.where(c_lum > 232.0, 0.0, c_ink)
            ys_c, xs_c = np.where(c_ink > 0.12)
            c_crop = c_ink[ys_c.min():ys_c.max() + 1, xs_c.min():xs_c.max() + 1]
            c_pil = Image.fromarray(np.clip(c_crop * 255.0, 0, 255).astype(np.uint8), mode="L")
            cw, ch = c_pil.size
            cs = 428.0 / max(cw, ch)
            c_res = c_pil.resize((int(cw * cs), int(ch * cs)), Image.Resampling.LANCZOS)
            c_halo = c_res.filter(ImageFilter.GaussianBlur(radius=3.2))
            px0 = cx_mid - c_res.width // 2
            py0 = med_cy - c_res.height // 2
            blind_crop = blind_img.crop((px0, py0, px0 + c_res.width, py0 + c_res.height))
            blind_img.paste(ImageChops.lighter(blind_crop, c_halo), (px0, py0))
            gold_crop = gold_img.crop((px0, py0, px0 + c_res.width, py0 + c_res.height))
            gold_img.paste(ImageChops.lighter(gold_crop, c_res), (px0, py0))

            # Bottom engraved colophon matching Lin Zhi Herbalist lore!
            fy = y1 - 205
            dg.line((cx_mid - 240, fy - 34, cx_mid + 240, fy - 34), fill=208, width=3)
            dg.text((cx_mid, fy), "林溪镇草药铺珍藏 · 林芷药师辑录", font=f_foot, fill=235, anchor="mm")
            dg.line((cx_mid - 165, fy + 34, cx_mid + 165, fy + 34), fill=185, width=2)
        else:
            cy_mid = (y0 + y1) // 2
            db.polygon([(cx_mid, cy_mid - 245), (cx_mid + 185, cy_mid), (cx_mid, cy_mid + 245), (cx_mid - 185, cy_mid)], outline=215, width=10)
            dg.polygon([(cx_mid, cy_mid - 185), (cx_mid + 138, cy_mid), (cx_mid, cy_mid + 185), (cx_mid - 138, cy_mid)], outline=222, width=4)
            dg.ellipse((cx_mid - 46, cy_mid - 46, cx_mid + 46, cy_mid + 46), outline=235, width=4)
            f_back = ImageFont.truetype(str(FONT_REG), 36)
            dg.text((cx_mid, cy_mid), "药", font=f_back, fill=240, anchor="mm")

    draw_board(*COVER_UV["front"], is_front=True)
    draw_board(*COVER_UV["back"],  is_front=False)

    # Spine Strip (5 raised hub bands + vertical gilded 「炼金手记」)
    sx0, sy0, sx1, sy1 = px_rect(*COVER_UV["spine"])
    scx = (sx0 + sx1) // 2
    sh = sy1 - sy0
    for rf in (0.14, 0.30, 0.56, 0.72, 0.86):
        ry = sy0 + int(sh * rf)
        db.rectangle((sx0 + 6, ry - 18, sx1 - 6, ry + 18), fill=190)
        dg.line((sx0 + 14, ry - 20, sx1 - 14, ry - 20), fill=240, width=4)
        dg.line((sx0 + 14, ry + 20, sx1 - 14, ry + 20), fill=240, width=4)
    f_spine = ImageFont.truetype(str(FONT_MED), 54)
    for idx, ch in enumerate("炼金手记"):
        cy = sy0 + int(sh * (0.345 + idx * 0.052))
        db.text((scx, cy), ch, font=f_spine, fill=200, anchor="mm", stroke_width=3, stroke_fill=200)
        dg.text((scx, cy), ch, font=f_spine, fill=252, anchor="mm")
    for rf in (0.07, 0.22, 0.64, 0.79, 0.93):
        fy = sy0 + int(sh * rf)
        dg.polygon([(scx, fy - 14), (scx + 14, fy), (scx, fy + 14), (scx - 14, fy)], fill=232)

    blind  = np.asarray(blind_img.filter(ImageFilter.GaussianBlur(radius=1.5)), dtype=np.float32) / 255.0
    gold   = np.asarray(gold_img.filter(ImageFilter.GaussianBlur(radius=0.55)), dtype=np.float32) / 255.0
    stitch = np.asarray(stitch_img, dtype=np.float32) / 255.0

    gold_wear = np.clip(0.86 + 0.24 * scuff - 0.12 * (1.0 - pebble), 0.66, 1.0)
    gold_eff = np.clip(gold * gold_wear, 0.0, 1.0)

    bc *= (1.0 - 0.48 * blind[:, :, None])
    stitch_col = np.array([196.0, 170.0, 118.0], dtype=np.float32)
    bc = bc * (1.0 - 0.78 * stitch[:, :, None]) + stitch_col[None, None, :] * (0.78 * stitch[:, :, None])
    gold_col = np.stack([
        234.0 - 26.0 * (1.0 - gold_wear),
        194.0 - 28.0 * (1.0 - gold_wear),
        106.0 - 20.0 * (1.0 - gold_wear),
    ], axis=-1)
    bc = bc * (1.0 - gold_eff[:, :, None]) + gold_col * gold_eff[:, :, None]

    height_c = np.clip(pebble * 0.46 + macro * 0.16 - blind * 0.34 + stitch * 0.14 + gold_eff * 0.12, 0.0, 1.0)
    ao_c = np.clip(0.58 + 0.42 * pebble - 0.36 * blind + 0.18 * gold_eff, 0.18, 1.0)
    rough_l = np.clip(0.60 + 0.20 * (1.0 - pebble) - 0.06 * burnish + 0.12 * blind, 0.48, 0.84)
    rough_c = rough_l * (1.0 - gold_eff) + (0.20 + 0.08 * (1.0 - gold_wear)) * gold_eff
    metal_c = np.clip(gold_eff * 0.90, 0.0, 0.92)

    Image.fromarray(np.clip(bc, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_AlchemyManual_Cover_BC.png", compress_level=3)
    Image.fromarray(height_to_normal_dx(height_c, strength=6.5, tileable=False), mode="RGB").save(TEX_DIR / "T_AlchemyManual_Cover_N.png", compress_level=3)
    save_orm(TEX_DIR / "T_AlchemyManual_Cover_ORM.png", ao_c, rough_c, metal_c)

    # 5. 2K Proportional Woven Herringbone Silk Bookmarks (Left: 目录 Ruby-Crimson / Right: 末页 Sapphire-Cobalt!)
    tile = 1024
    rw, rh = tile * 2, round(tile * 2.35 / 1.84)
    rng_r = np.random.default_rng(20261221)
    ryy, rxx = np.mgrid[0:rh, 0:rw].astype(np.float32)
    chev = np.abs(((rxx % tile) % 36.0) - 18.0)
    twill = np.sin((ryy * 0.92 + chev * 1.15) * (2.0 * math.pi / 11.0))
    weave = np.clip(0.5 + 0.24 * twill + 0.14 * np.sin(rxx * (2.0 * math.pi / 5.5)) + 0.10 * np.sin(ryy * (2.0 * math.pi / 6.2))
                    + rng_r.normal(0, 0.025, (rh, rw)).astype(np.float32), 0.0, 1.0)
    bc_r = np.zeros((rh, rw, 3), dtype=np.float32)
    palettes = [
        (np.array([104.0, 20.0, 28.0], dtype=np.float32), np.array([146.0, 34.0, 42.0], dtype=np.float32)),   # Potion Crimson
        (np.array([22.0, 48.0, 92.0], dtype=np.float32),  np.array([38.0, 76.0, 134.0], dtype=np.float32)),  # Mana Cobalt
    ]
    ux = np.linspace(0.0, 1.0, tile, dtype=np.float32)[None, :]
    edge_vig = 0.84 + 0.16 * np.maximum(0.0, np.sin(np.pi * ux)) ** 0.35
    for side, (c0, c1) in enumerate(palettes):
        a, b = side * tile, (side + 1) * tile
        w_sl = weave[:, a:b, None]
        bc_r[:, a:b] = (c0 * (1.0 - w_sl) + c1 * w_sl) * edge_vig[:, :, None]

    emb_img = Image.new("L", (rw, rh), 0)
    de = ImageDraw.Draw(emb_img)
    font_lbl = ImageFont.truetype(str(FONT_MED), 232)
    for side, label in enumerate(("目录", "末页")):
        s = side * tile
        cx = s + tile // 2
        for ex in (s + 44, s + 980):
            de.line((ex, 0, ex, rh), fill=215, width=7)
        for ex in (s + 66, s + 958):
            de.line((ex, 0, ex, rh), fill=185, width=3)
            for j in range(14, rh - 14, 28):
                de.line((ex + (10 if ex < cx else -10), j, ex + (10 if ex < cx else -10), j + 13), fill=235, width=5)
        y_top = int(rh * 0.145)
        de.line((s + 280, y_top, s + 744, y_top), fill=210, width=5)
        de.polygon([(cx, y_top - 18), (cx + 20, y_top), (cx, y_top + 18), (cx - 20, y_top)], fill=245)
        de.text((cx, int(rh * 0.365)), label, font=font_lbl, fill=255, anchor="mm")
        y_bot = int(rh * 0.515)
        de.line((s + 250, y_bot, s + 774, y_bot), fill=225, width=5)
        y_fl = int(rh * 0.585)
        de.polygon([(cx, y_fl - 22), (cx + 22, y_fl), (cx, y_fl + 22), (cx - 22, y_fl)], fill=248)
        for ox in (-96, 96):
            de.polygon([(cx + ox, y_fl - 11), (cx + ox + 11, y_fl), (cx + ox, y_fl + 11), (cx + ox - 11, y_fl)], fill=210)
        y_hem = int(rh * 0.720)
        de.line((s + 110, y_hem, s + 914, y_hem), fill=190, width=4)
        for hx in range(s + 130, s + 900, 32):
            de.rectangle((hx, y_hem + 12, hx + 14, y_hem + 20), fill=205)

    emb = np.asarray(emb_img.filter(ImageFilter.GaussianBlur(radius=0.5)), dtype=np.float32) / 255.0
    emb_eff = np.clip(emb * (0.86 + 0.14 * np.sin(rxx * (2.0 * math.pi / 4.2))), 0.0, 1.0)
    gold_thread = np.array([234.0, 200.0, 124.0], dtype=np.float32)
    bc_r = bc_r * (1.0 - emb_eff[:, :, None]) + gold_thread[None, None, :] * emb_eff[:, :, None]
    Image.fromarray(np.clip(bc_r, 0, 255).astype(np.uint8), mode="RGB").save(TEX_DIR / "T_AlchemyManual_Ribbon_BC.png", compress_level=3)
    Image.fromarray(height_to_normal_dx(np.clip(weave * 0.52 + emb_eff * 0.48, 0, 1), strength=5.0, tileable=False), mode="RGB").save(TEX_DIR / "T_AlchemyManual_Ribbon_N.png", compress_level=3)
    save_orm(
        TEX_DIR / "T_AlchemyManual_Ribbon_ORM.png",
        np.clip(0.76 + 0.24 * weave, 0.0, 1.0),
        np.clip((0.52 + 0.14 * (1.0 - weave)) * (1.0 - emb_eff) + 0.25 * emb_eff, 0.20, 0.72),
        np.clip(emb_eff * 0.86, 0.0, 0.88),
    )
    print(f"COVER_TEXTURES_OK dir={TEX_DIR}")


def run_render() -> None:
    import bpy
    from mathutils import Euler, Vector

    REV_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(COOK_BLEND))
    book = bpy.data.objects.get("SM_CookingManual_Closed")
    if not book:
        raise RuntimeError("SM_CookingManual_Closed missing in CookingManual_Master.blend")
    for obj in list(bpy.data.objects):
        if obj != book:
            bpy.data.objects.remove(obj, do_unlink=True)

    def load_img(p: Path, cs: str = "sRGB"):
        img = bpy.data.images.load(str(p), check_existing=True)
        img.colorspace_settings.name = cs
        return img

    def wire_pbr(mat, prefix: str, n_str: float, r_scale: float, m_boost: float, coat: float):
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        tex_bc = nt.nodes.new("ShaderNodeTexImage")
        tex_bc.image = load_img(TEX_DIR / f"{prefix}_BC.png", "sRGB")

        orm_p = TEX_DIR / f"{prefix}_ORM.png"
        if orm_p.exists():
            tex_orm = nt.nodes.new("ShaderNodeTexImage")
            tex_orm.image = load_img(orm_p, "Non-Color")
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])

            mix_ao = nt.nodes.new("ShaderNodeMix")
            mix_ao.data_type = "RGBA"
            mix_ao.blend_type = "MULTIPLY"
            mix_ao.inputs["Factor"].default_value = 0.50
            nt.links.new(tex_bc.outputs["Color"], mix_ao.inputs["A"])
            nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
            nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

            mr = nt.nodes.new("ShaderNodeMath")
            mr.operation = "MULTIPLY"
            mr.use_clamp = True
            mr.inputs[1].default_value = r_scale
            nt.links.new(sep.outputs["Green"], mr.inputs[0])
            nt.links.new(mr.outputs["Value"], bsdf.inputs["Roughness"])

            if m_boost > 0.0:
                mm = nt.nodes.new("ShaderNodeMath")
                mm.operation = "ADD"
                mm.use_clamp = True
                mm.inputs[1].default_value = m_boost
                nt.links.new(sep.outputs["Blue"], mm.inputs[0])
                nt.links.new(mm.outputs["Value"], bsdf.inputs["Metallic"])
            else:
                nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        else:
            nt.links.new(tex_bc.outputs["Color"], bsdf.inputs["Base Color"])
            bsdf.inputs["Roughness"].default_value = 0.88

        if coat > 0.0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.22

        n_p = TEX_DIR / f"{prefix}_N.png"
        if n_p.exists():
            tex_n = nt.nodes.new("ShaderNodeTexImage")
            tex_n.image = load_img(n_p, "Non-Color")
            sep_n = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(tex_n.outputs["Color"], sep_n.inputs["Color"])
            inv_g = nt.nodes.new("ShaderNodeMath")
            inv_g.operation = "SUBTRACT"
            inv_g.inputs[0].default_value = 1.0
            nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
            comb = nt.nodes.new("ShaderNodeCombineColor")
            nt.links.new(sep_n.outputs["Red"], comb.inputs["Red"])
            nt.links.new(inv_g.outputs["Value"], comb.inputs["Green"])
            nt.links.new(sep_n.outputs["Blue"], comb.inputs["Blue"])
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.inputs["Strength"].default_value = n_str
            nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    mat_specs = {
        "CookingCover":     ("T_AlchemyManual_Cover",     0.92, 1.00, 0.0,  0.0),
        "CookingBronze":    ("T_AlchemyManual_Brass",     0.85, 0.84, 0.06, 0.0),
        "CookingPageEdges": ("T_AlchemyManual_PageEdges", 0.70, 1.00, 0.0,  0.0),
        "CookingRibbon":    ("T_AlchemyManual_Ribbon",    0.75, 0.96, 0.0,  0.0),
    }
    for m in book.data.materials:
        if m and m.name in mat_specs:
            wire_pbr(m, *mat_specs[m.name])

    book.location = (0.0, 0.0, 0.0)
    book.rotation_mode = "XYZ"
    book.rotation_euler = Euler((math.radians(90.0), 0.0, math.radians(16.5)), "XYZ")
    bpy.context.view_layer.update()

    corners = [book.matrix_world @ Vector(c) for c in book.bound_box]
    bmin = Vector((min(v.x for v in corners), min(v.y for v in corners), min(v.z for v in corners)))
    bmax = Vector((max(v.x for v in corners), max(v.y for v in corners), max(v.z for v in corners)))
    book.location -= 0.5 * (bmin + bmax)
    bpy.context.view_layer.update()

    corners = [book.matrix_world @ Vector(c) for c in book.bound_box]
    max_x = max(abs(v.x) for v in corners)
    max_z = max(abs(v.z) for v in corners)
    min_y = min(v.y for v in corners)

    cam_data = bpy.data.cameras.new("CoverCam")
    cam_data.lens = 85.0
    cam_data.sensor_width = 36.0
    cam_obj = bpy.data.objects.new("CoverCam", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    half_fov = math.atan((cam_data.sensor_width * 0.5) / cam_data.lens)
    req_half = max(max_x, max_z) / 0.905
    cam_dist = req_half / math.tan(half_fov) + abs(min_y) * 0.45
    cam_obj.location = Vector((-0.4, -cam_dist, 0.35))
    cam_obj.rotation_euler = (Vector((0.0, 0.0, -0.20)) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam_obj

    def add_light(name, loc, tgt, energy, color, sx, sy):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.shape = "RECTANGLE"
        ld.size, ld.size_y = sx, sy
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(lo)

    add_light("Key",    (26.0, -38.0, 28.0), (0.0, 0.0, 0.0),   32000.0, (1.0, 0.91, 0.76), 26.0, 26.0)
    add_light("Spine",  (-28.0, -34.0, 8.0), (-4.0, 0.0, 0.0),  12500.0, (0.98, 0.93, 0.84), 22.0, 30.0)
    add_light("Bottom", (0.0, -36.0, -24.0), (0.0, 0.0, -6.0),   8500.0, (0.96, 0.92, 0.86), 30.0, 18.0)
    add_light("Rim",    (-24.0, 22.0, 10.0), (-8.0, 0.0, 0.0),  14500.0, (1.0, 0.88, 0.66), 14.0, 34.0)

    scene = bpy.context.scene
    if not scene.world:
        scene.world = bpy.data.worlds.new("StudioWorld")
    scene.world.use_nodes = True
    wnt = scene.world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = (0.24, 0.23, 0.20, 1.0)
    wbg.inputs["Strength"].default_value = 0.48
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 112
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.render.film_transparent = True
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.04

    out_3d = REV_DIR / "01_AlchemyManual_Cover_3D.png"
    scene.render.filepath = str(out_3d)
    bpy.ops.render.render(write_still=True)
    print(f"COVER_3D_OK path={out_3d}")


def run_board() -> None:
    from PIL import Image, ImageDraw, ImageFont

    W, H = 2400, 1480
    board = Image.new("RGB", (W, H), (24, 22, 20))
    draw = ImageDraw.Draw(board)
    f_h1  = ImageFont.truetype(str(FONT_MED), 40)
    f_h2  = ImageFont.truetype(str(FONT_MED), 26)
    f_sub = ImageFont.truetype(str(FONT_REG), 21)

    draw.text((48, 30), "《炼金手记》V2 封皮参考方案  ·  深墨翡绿擦色古皮 × 24K 烫金炼金公徽 × 锤纹鎏金护角", font=f_h1, fill=(238, 208, 138))
    draw.text((48, 84), "与已认可《主厨手记》（焦糖牛皮）及《设计图册》（普鲁士蓝羊皮）同架对比  ·  焦糖棕 / 普鲁士蓝 / 深墨翡绿三书鼎立", font=f_sub, fill=(192, 182, 166))
    draw.line((48, 122, W - 48, 122), fill=(116, 92, 56), width=2)

    # Left Hero: 3D Hardcover Alchemy Manual on subtle warm studio pedestal card
    card_l = (48, 148, 960, 1080)
    draw.rounded_rectangle(card_l, radius=14, fill=(35, 33, 30), outline=(128, 102, 62), width=2)
    alch_3d = Image.open(REV_DIR / "01_AlchemyManual_Cover_3D.png").convert("RGBA").resize((840, 840), Image.Resampling.LANCZOS)
    board.paste(alch_3d, (84, 172), alch_3d)
    draw.text((504, 1038), "《炼金手记》3D 精装立体封皮实拍（Blender Cycles AgX）", font=f_h2, fill=(236, 214, 158), anchor="mm")

    # Top-Right: 2K Unfolded Cover Atlas (Front + Spine + Back)
    card_tr = (996, 148, 2352, 928)
    draw.rounded_rectangle(card_tr, radius=14, fill=(32, 30, 28), outline=(104, 86, 56), width=2)
    cov_bc = Image.open(TEX_DIR / "T_AlchemyManual_Cover_BC.png").convert("RGB")
    # Crop just the leather book cover wrap band (u=0..1, v=0.13..0.87) for crisp display
    cov_crop = cov_bc.crop((0, int(2048 * 0.13), 2048, int(2048 * 0.87)))
    cov_fit = cov_crop.resize((920, 680), Image.Resampling.LANCZOS)
    board.paste(cov_fit, (1024, 174))
    draw.text((1484, 892), "2K 封面 / 5肋书脊 / 封底展开图（盲压 + 24K 烫金）", font=f_h2, fill=(224, 212, 188), anchor="mm")

    # Right-Edge Silk Bookmarks Preview inside Top-Right Card
    rib = Image.open(TEX_DIR / "T_AlchemyManual_Ribbon_BC.png").convert("RGB")
    rib_fit = rib.resize((354, 232), Image.Resampling.LANCZOS)
    board.paste(rib_fit, (1970, 200))
    draw.rectangle((1970, 200, 1970 + 354, 200 + 232), outline=(120, 96, 60), width=2)
    draw.text((2147, 456), "双鱼骨真丝书签（24K 金线）", font=f_sub, fill=(234, 208, 146), anchor="mm")
    draw.text((2147, 488), "左：绯红「目录」 / 右：钴蓝「末页」", font=f_sub, fill=(190, 180, 165), anchor="mm")

    # Material swatches (Brass + Leather + Page Edges) below ribbon
    sw_y = 540
    for idx, (fname, lbl) in enumerate([
        ("T_AlchemyManual_Brass_BC.png", "锤纹黄铜"),
        ("T_AlchemyManual_PageEdges_BC.png", "手撕书口"),
    ]):
        im = Image.open(TEX_DIR / fname).convert("RGB").resize((166, 166), Image.Resampling.LANCZOS)
        sx = 1970 + idx * 188
        board.paste(im, (sx, sw_y))
        draw.rectangle((sx, sw_y, sx + 166, sw_y + 166), outline=(104, 86, 56), width=2)
        draw.text((sx + 83, sw_y + 186), lbl, font=f_sub, fill=(202, 192, 176), anchor="mm")

    # Bottom Strip: Trilogy Comparison Lineup (《主厨手记》 | 《设计图册》 | 新《炼金手记》)
    card_bot = (48, 1110, 2352, 1440)
    draw.rounded_rectangle(card_bot, radius=14, fill=(32, 30, 28), outline=(104, 86, 56), width=2)
    draw.text((84, 1134), "FPSGAME 三大典籍同架视觉对照", font=f_h2, fill=(235, 206, 138))
    draw.text((84, 1172), "· 同源 3D 精装装帧规格与锤纹金属护角", font=f_sub, fill=(192, 184, 170))
    draw.text((84, 1206), "· 三色分明，背包与桌面一眼区分", font=f_sub, fill=(192, 184, 170))
    draw.text((84, 1240), "· 焦糖牛皮（主厨）× 普鲁士蓝（图册）", font=f_sub, fill=(192, 184, 170))
    draw.text((84, 1274), "  × 深墨翡绿（炼金）", font=f_sub, fill=(142, 214, 178))
    draw.text((84, 1326), "· 书内 3K 羊皮纸 + 霞鹜文楷 + 专属星仪框", font=f_sub, fill=(192, 184, 170))

    trio = [
        (COOK_ICON, "《主厨手记》（焦糖牛皮）"),
        (EQUIP_ICON, "《设计图册》（普鲁士蓝羊皮）"),
        (REV_DIR / "01_AlchemyManual_Cover_3D.png", "新《炼金手记》（深墨翡绿皮）"),
    ]
    for i, (p, lbl) in enumerate(trio):
        bx = 640 + i * 560
        if p.exists():
            im = Image.open(p).convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS)
            board.paste(im, (bx + 120, 1126), im)
        draw.text((bx + 248, 1406), lbl, font=f_sub, fill=(236, 214, 158) if i == 2 else (206, 198, 184), anchor="mm")

    out_board = REV_DIR / "01_AlchemyManual_Cover_Preview.png"
    board.save(out_board, compress_level=3)
    print(f"COVER_BOARD_OK path={out_board}")


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("textures", "render", "board"), required=True)
    ap.add_argument("--crest", type=Path, default=SRC_DIR / "RawIllustrations" / "cover_emblem.jpg")
    args = ap.parse_args(argv)
    if args.mode == "textures":
        run_textures(args.crest)
    elif args.mode == "render":
        run_render()
    else:
        run_board()


if __name__ == "__main__":
    main()
