"""Author hand-aged 17th-century Normandy PBR texture sets for WitchHut-R6 refined props.

Produces 3 compact, low-contrast, weathered 1024x1024 PBR texture sets (Color, ORM, Normal)
under F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR6/Textures/:
  1. T_WH_HerbariumPage_* : Open botanical folio spread — tea-stained foxed parchment (NO pure white!),
     spine gutter crease, hand-inked sepia botanical root/leaf sketch, Latin marginalia & alchemical seal.
  2. T_WH_AgedBook_*      : Worn damp-woodland leather cover + darkened foxed vellum page-edge strips.
  3. T_WH_Stoneware_*     : Wheel-thrown Normandy ash-umber salt-glazed stoneware with kiln-soot gradient,
     turning grooves, mineral speckles & weathered terracotta-umber warmth (NO cartoon bright orange!).
"""
from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR6/Textures")
OUT_DIR.mkdir(parents=True, exist_ok=True)
SZ = 1024


def fbm2d(h: int, w: int, seed: int, octaves=(8, 16, 32, 64, 128)) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 0.5
    tot = 0.0
    for freq in octaves:
        grid = rng.random((freq + 1, freq + 1), dtype=np.float32)
        grid[-1, :] = grid[0, :]
        grid[:, -1] = grid[:, 0]
        im = Image.fromarray((grid[:-1, :-1] * 255.0).astype(np.uint8), mode="L").resize((w, h), Image.Resampling.BICUBIC)
        acc += (np.asarray(im, dtype=np.float32) / 255.0) * amp
        tot += amp
        amp *= 0.52
    return acc / max(tot, 1e-6)


def height_to_normal(hmap: np.ndarray, strength: float = 2.4) -> Image.Image:
    gy, gx = np.gradient(hmap.astype(np.float32))
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(nx)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    rgb = np.stack([(nx / ln) * 0.5 + 0.5, (ny / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=-1)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB")


def save_orm(ao: np.ndarray, rough: np.ndarray, metal: np.ndarray, path: Path):
    orm = np.stack([
        np.clip(ao * 255.0, 0, 255).astype(np.uint8),
        np.clip(rough * 255.0, 0, 255).astype(np.uint8),
        np.clip(metal * 255.0, 0, 255).astype(np.uint8),
    ], axis=-1)
    Image.fromarray(orm, mode="RGB").save(path)


def make_herbarium_page():
    """Open book two-page botanical spread (UV X in [0..1]: left page 0..0.5, gutter 0.5, right page 0.5..1)."""
    n_broad = fbm2d(SZ, SZ, seed=6011, octaves=(6, 12, 24, 48))
    n_fine = fbm2d(SZ, SZ, seed=6012, octaves=(32, 64, 128))
    n_fox = fbm2d(SZ, SZ, seed=6013, octaves=(10, 22, 46))

    yy, xx = np.mgrid[0:SZ, 0:SZ].astype(np.float32) / float(SZ)

    # Tea-stained muted antique parchment (max luminance strictly capped ~0.58 sRGB -> ZERO glowing white!)
    base_r = 0.54 + (n_broad - 0.5) * 0.14 + (n_fine - 0.5) * 0.05
    base_g = 0.46 + (n_broad - 0.5) * 0.12 + (n_fine - 0.5) * 0.04
    base_b = 0.34 + (n_broad - 0.5) * 0.10 + (n_fine - 0.5) * 0.03

    # Darken outer margins & thumb-worn corners + central sewn spine gutter
    edge_d = np.minimum(np.minimum(xx, 1.0 - xx), np.minimum(yy, 1.0 - yy))
    edge_stain = np.clip(1.0 - edge_d / 0.14, 0.0, 1.0) ** 1.7
    gutter = np.exp(-((xx - 0.5) / 0.045) ** 2)
    fox_spots = np.clip((n_fox - 0.64) / 0.25, 0.0, 1.0) ** 1.6

    stain = 0.34 * edge_stain + 0.46 * gutter + 0.24 * fox_spots
    r = np.clip(base_r * (1.0 - stain * 0.72), 0.10, 0.62)
    g = np.clip(base_g * (1.0 - stain * 0.78), 0.08, 0.54)
    b = np.clip(base_b * (1.0 - stain * 0.84), 0.06, 0.40)

    img = Image.fromarray((np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8), mode="RGB")
    dr = ImageDraw.Draw(img)

    ink_dark = (58, 43, 31)
    ink_mid = (84, 64, 46)
    ink_leaf = (66, 74, 52)
    ink_root = (92, 62, 42)
    ink_seal = (104, 50, 42)

    # Double ruled antique border on each page
    for px0, px1 in ((52, 476), (548, 972)):
        dr.rectangle([px0, 64, px1, 956], outline=ink_mid, width=3)
        dr.rectangle([px0 + 10, 74, px1 - 10, 946], outline=ink_mid, width=1)

    # LEFT PAGE: Hand-inked sepia herbalist botanical illustration (root, stem, sage leaves, seed pods, notes)
    cx = 264
    # Gnarled taproot & side rootlets
    dr.line([(cx, 620), (cx - 8, 700), (cx + 12, 770), (cx - 4, 835)], fill=ink_root, width=7)
    for rx, ry, ex, ey in (
        (cx - 4, 650, cx - 78, 710), (cx + 4, 675, cx + 82, 735),
        (cx - 10, 725, cx - 64, 795), (cx + 10, 750, cx + 58, 820),
        (cx - 42, 682, cx - 95, 755), (cx + 46, 708, cx + 96, 775),
    ):
        dr.line([(rx, ry), (ex, ey)], fill=ink_root, width=3)
    # Main curved herb stem
    stem = [(cx, 620), (cx - 14, 510), (cx + 6, 390), (cx - 6, 265), (cx + 4, 175)]
    dr.line(stem, fill=ink_dark, width=5)
    # Paired shaded botanical sage leaves
    for lx, ly, ang, llen in (
        (cx - 10, 530, -145, 92), (cx - 4, 515, -35, 88),
        (cx + 2, 435, -150, 96), (cx + 6, 425, -30, 90),
        (cx - 2, 340, -142, 82), (cx + 2, 330, -38, 78),
        (cx - 4, 250, -135, 62), (cx + 2, 242, -45, 58),
    ):
        rad = math.radians(ang)
        ex, ey = lx + llen * math.cos(rad), ly + llen * math.sin(rad)
        nx, ny = -math.sin(rad) * 20.0, math.cos(rad) * 20.0
        mx, my = 0.5 * (lx + ex), 0.5 * (ly + ey)
        poly = [(lx, ly), (mx + nx, my + ny), (ex, ey), (mx - nx, my - ny)]
        dr.polygon(poly, fill=ink_leaf, outline=ink_dark)
        dr.line([(lx, ly), (ex, ey)], fill=ink_dark, width=2)
    # Top blossom/seed cluster
    for bx, by, br in ((cx + 4, 165, 16), (cx - 16, 185, 12), (cx + 22, 188, 12), (cx + 2, 142, 11)):
        dr.ellipse([bx - br, by - br, bx + br, by + br], fill=ink_seal, outline=ink_dark, width=2)
    # Handwritten botanical title & bottom caption lines
    for y_l in (104, 118, 868, 884, 902, 918):
        rng_w = 180 if y_l < 200 else 320
        x0 = cx - rng_w // 2
        for seg in range(0, rng_w, 26):
            w_seg = min(20, rng_w - seg)
            if (seg + y_l) % 3 != 0:
                dr.line([(x0 + seg, y_l), (x0 + seg + w_seg, y_l + ((seg % 5) - 2))], fill=ink_dark, width=3)

    # RIGHT PAGE: Alchemical proportion diagram + dense handwritten research notes + wax ink stamp
    rcx, rcy = 760, 275
    dr.ellipse([rcx - 110, rcy - 110, rcx + 110, rcy + 110], outline=ink_dark, width=3)
    dr.ellipse([rcx - 86, rcy - 86, rcx + 86, rcy + 86], outline=ink_mid, width=2)
    tri = [(rcx, rcy - 84), (rcx + 73, rcy + 44), (rcx - 73, rcy + 44), (rcx, rcy - 84)]
    dr.line(tri, fill=ink_dark, width=2)
    dr.ellipse([rcx - 24, rcy - 24, rcx + 24, rcy + 24], outline=ink_seal, width=2)
    # Simulated calligraphic research paragraphs
    rng = np.random.default_rng(6019)
    for row in range(18):
        y_row = 430 + row * 26
        if y_row > 915:
            break
        x_cur = 584 if (row % 5 != 0) else 612
        x_end = 932 if (row % 5 != 4) else int(rng.integers(760, 880))
        while x_cur < x_end:
            w_word = int(rng.integers(18, 52))
            x_nxt = min(x_end, x_cur + w_word)
            pts = []
            for k in range(0, x_nxt - x_cur + 1, 6):
                pts.append((x_cur + k, y_row + int(rng.integers(-3, 4))))
            if len(pts) >= 2:
                dr.line(pts, fill=ink_dark if (row % 5 != 0) else ink_mid, width=2)
            x_cur = x_nxt + int(rng.integers(9, 16))
    # Subtle red-brown apothecary seal stamp bottom-right
    dr.ellipse([858, 845, 926, 913], outline=ink_seal, width=3)
    dr.ellipse([868, 855, 916, 903], outline=ink_seal, width=1)

    img = img.filter(ImageFilter.GaussianBlur(radius=0.35))
    img.save(OUT_DIR / "T_WH_HerbariumPage_Color.png")

    hmap = 0.5 + (n_fine - 0.5) * 0.25 + (n_broad - 0.5) * 0.15 - gutter * 0.45
    height_to_normal(hmap, strength=2.0).save(OUT_DIR / "T_WH_HerbariumPage_Normal.png")
    ao = np.clip(1.0 - 0.42 * gutter - 0.18 * edge_stain, 0.35, 1.0)
    rough = np.clip(0.84 + (n_fine - 0.5) * 0.10 + 0.06 * fox_spots, 0.76, 0.96)
    save_orm(ao, rough, np.zeros_like(ao), OUT_DIR / "T_WH_HerbariumPage_ORM.png")


def make_aged_book_leather():
    """Damp-forest aged leather bookbinding & vellum texture (low contrast, scuffed leather grain)."""
    n_grain = fbm2d(SZ, SZ, seed=6021, octaves=(24, 48, 96, 192))
    n_scuff = fbm2d(SZ, SZ, seed=6022, octaves=(6, 14, 28))
    n_crease = fbm2d(SZ, SZ, seed=6023, octaves=(12, 32))

    # Rich aged dark saddle-leather base (tinted per book via VertexColor / MI!)
    r = np.clip(0.28 + (n_grain - 0.5) * 0.08 + (n_scuff - 0.5) * 0.11, 0.09, 0.46)
    g = np.clip(0.22 + (n_grain - 0.5) * 0.07 + (n_scuff - 0.5) * 0.09, 0.07, 0.38)
    b = np.clip(0.17 + (n_grain - 0.5) * 0.05 + (n_scuff - 0.5) * 0.07, 0.05, 0.30)

    Image.fromarray((np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8), mode="RGB").save(OUT_DIR / "T_WH_AgedLeather_Color.png")
    hmap = n_grain * 0.55 + n_crease * 0.25 + n_scuff * 0.20
    height_to_normal(hmap, strength=3.0).save(OUT_DIR / "T_WH_AgedLeather_Normal.png")
    ao = np.clip(0.75 + 0.25 * n_grain - 0.18 * (1.0 - n_scuff), 0.45, 1.0)
    rough = np.clip(0.72 + (1.0 - n_scuff) * 0.16 + (n_grain - 0.5) * 0.10, 0.58, 0.94)
    save_orm(ao, rough, np.zeros_like(ao), OUT_DIR / "T_WH_AgedLeather_ORM.png")


def make_stoneware():
    """Wheel-thrown Normandy ash-umber stoneware clay/glaze texture (subtle turning rings + kiln soot)."""
    n_clay = fbm2d(SZ, SZ, seed=6031, octaves=(12, 28, 64, 140))
    n_speck = fbm2d(SZ, SZ, seed=6032, octaves=(48, 128))
    yy, _ = np.mgrid[0:SZ, 0:SZ].astype(np.float32) / float(SZ)

    # Subtle horizontal potter's wheel turning grooves
    rings = 0.5 + 0.5 * np.sin(yy * math.tau * 34.0 + n_clay * 2.2)
    soot_bot = np.clip(1.0 - yy / 0.35, 0.0, 1.0) ** 1.5
    specks = (n_speck > 0.76).astype(np.float32) * 0.14

    # Grounded muted Normandy stoneware umber-grey (zero bright cartoon orange!)
    base_r = 0.33 + (n_clay - 0.5) * 0.09 + (rings - 0.5) * 0.03 - specks
    base_g = 0.29 + (n_clay - 0.5) * 0.08 + (rings - 0.5) * 0.03 - specks
    base_b = 0.24 + (n_clay - 0.5) * 0.07 + (rings - 0.5) * 0.02 - specks

    r = np.clip(base_r * (1.0 - 0.48 * soot_bot), 0.07, 0.46)
    g = np.clip(base_g * (1.0 - 0.50 * soot_bot), 0.06, 0.42)
    b = np.clip(base_b * (1.0 - 0.52 * soot_bot), 0.05, 0.36)

    Image.fromarray((np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8), mode="RGB").save(OUT_DIR / "T_WH_Stoneware_Color.png")
    hmap = 0.45 * rings + 0.40 * n_clay - 0.15 * specks
    height_to_normal(hmap, strength=2.8).save(OUT_DIR / "T_WH_Stoneware_Normal.png")
    ao = np.clip(0.84 + 0.12 * rings - 0.26 * soot_bot, 0.45, 1.0)
    # Semi-matte kiln stoneware glaze (roughness 0.58..0.82 -> natural ceramic sheen, never plastic!)
    rough = np.clip(0.64 + 0.16 * soot_bot + (n_clay - 0.5) * 0.12, 0.52, 0.88)
    save_orm(ao, rough, np.zeros_like(ao), OUT_DIR / "T_WH_Stoneware_ORM.png")


if __name__ == "__main__":
    make_herbarium_page()
    make_aged_book_leather()
    make_stoneware()
    print("WITCH_HUT_R6_PROP_TEXTURES_OK", OUT_DIR)
