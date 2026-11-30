"""Magic Shop R10 Comprehensive Texture & 16-Archetype Runic Book Atlas Authoring.

Upgrades ALL bespoke Magic Shop textures to WitchHut-R6 / Gunshop-R4 Normandy realism:
  1. T_MagicBooks16_{BaseColor,ORM,Normal,Mask}.png (2048px BaseColor; 1024px ORM/Normal/Mask):
     - 4x4 grid = 16 genuinely distinct antique book archetypes (12+ unique spine architectures,
       zero barcode repetition!), importing all 32 Elder Futhark & astral-alchemical vector glyphs
       (GLYPH_DEFS) directly from Tools/Skills/generate_arcane_circle_textures_v3.py!
     - T_MagicBooks16_Mask.png (Linear TC_MASKS):
         R = Primary Rune / Glyph / Arcane Seal stroke mask (drives UE5 PerInstanceRandom 8-color pigments!)
         G = Secondary Trim / Cord / Border / Clasp mask (drives independent trim accent variation!)
         B = Wear / Foil-Flake / Spine-Crack / Shelf-Dust mask (drives per-instance aging!)
  2. T_MagicCarpet_Runner_{Color,ORM,Normal}.png & T_MagicCarpet_Sapphire_{Color,ORM,Normal}.png:
     - Authentic hand-knotted 17th-c. Normandy wool-loom weave simulation (kills MS-Paint crisp vector look!),
       subtle GLYPH_DEFS woven border motifs, heavy foot-traffic fade & muted antique dyes.
  3. T_MagicDeskBlotter_Green_{Color,ORM,Normal}.png:
     - Aged dark-olive scholar calfskin with sepia ink stains near right inkwell, burnished wrist/elbow patina,
       quill scratches, and worn antique-bronze GLYPH_DEFS corner sigils.
  4. T_MagicRuin_StarChart_{Color,ORM,Normal}.png:
     - Museum-grade 17th-c. Arcane Astrolabe & 24-Rune Zodiac Cosmology Chart on creased, foxed parchment
       with dedicated ORM + Normal maps (upgrading M_MagicShop_RuinStarChart to full 3-map PBR!).
  5. T_MagicVelvet_Crimson_{Color,ORM,Normal}.png:
     - Calm antique oxblood-claret woven brocade wool-velvet (deepened, subtle nap & sheen).
  6. T_MagicShopSign_Color.png:
     - Calmed weathered slate-teal crystal & antique-ochre gold matching Village Blacksmith/Gunshop signs.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
TEX_DIR = PROJECT / "SourceAssets/HillsVillageMagicShop/Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

# Import the project's canonical 32-rune vector library directly from Arcane Circles V3!
sys.path.insert(0, str(PROJECT / "Tools/Skills"))
from generate_arcane_circle_textures_v3 import GLYPH_DEFS  # noqa: E402


ZH_FONTS = [
    r"C:\Windows\Fonts\STZHONGS.TTF",
    r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\simkai.ttf",
    r"C:\Windows\Fonts\msyhbd.ttc",
]
LATIN_FONTS = [
    r"C:\Windows\Fonts\georgiab.ttf",
    r"C:\Windows\Fonts\timesbd.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
]


def load_font(candidates, size):
    for p in candidates:
        fp = Path(p)
        if fp.exists():
            return ImageFont.truetype(str(fp), size)
    return ImageFont.load_default()


def height_to_normal_dx(height_f: np.ndarray, strength: float = 2.6) -> np.ndarray:
    """Convert float [0,1] heightmap to DirectX Normal map (Y-down green channel for UE5)."""
    gy, gx = np.gradient(height_f)
    nx = -gx * strength
    ny = gy * strength
    nz = np.ones_like(height_f)
    mag = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    r = np.clip((nx / mag * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    g = np.clip((ny / mag * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    b = np.clip((nz / mag * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    return np.stack([r, g, b], axis=-1)


def _fbm_2d(h: int, w: int, freqs, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    w_sum = 0.0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for freq, amp in freqs:
        fh = max(2, int(round(freq * h / max(h, w))))
        fw = max(2, int(round(freq * w / max(h, w))))
        g = rng.uniform(0.0, 1.0, (fh, fw)).astype(np.float32)
        fx = (xx / w) * fw
        fy = (yy / h) * fh
        ix = np.floor(fx).astype(np.int32) % fw
        iy = np.floor(fy).astype(np.int32) % fh
        tx = fx - np.floor(fx)
        ty = fy - np.floor(fy)
        tx = tx * tx * (3.0 - 2.0 * tx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        ix1 = (ix + 1) % fw
        iy1 = (iy + 1) % fh
        v00 = g[iy, ix]
        v10 = g[iy, ix1]
        v01 = g[iy1, ix]
        v11 = g[iy1, ix1]
        val = (v00 * (1.0 - tx) + v10 * tx) * (1.0 - ty) + (v01 * (1.0 - tx) + v11 * tx) * ty
        acc += val * amp
        w_sum += amp
    return acc / max(w_sum, 1e-6)


# ==============================================================================
# VECTOR ARCANE RUNE & DIVIDER RENDERERS (using GLYPH_DEFS from ArcaneCirclesV3!)
# ==============================================================================

def _draw_seg_round(draw: ImageDraw.ImageDraw, p0, p1, width_px: float, fill):
    w = max(1, int(round(width_px)))
    draw.line([p0, p1], fill=fill, width=w)
    if w >= 3:
        r = w * 0.44
        for x, y in (p0, p1):
            draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def draw_rune_2d(
    draws,
    glyph_idx: int,
    cx: float,
    cy: float,
    half_w: float,
    half_h: float,
    heavy_w: float,
    fine_w: float,
    dot_r: float,
    fills,
    rot_deg: float = 0.0,
):
    """Render an authentic Arcane Circle GLYPH_DEFS rune cleanly across multiple target layers."""
    heavy, fine, dots = GLYPH_DEFS[glyph_idx % len(GLYPH_DEFS)]
    ang = math.radians(rot_deg)
    ca, sa = math.cos(ang), math.sin(ang)

    def to_px(uv):
        # In GLYPH_DEFS, +v points "up/outward", so invert v for PIL Y-down coordinates!
        u, v = uv[0] * half_w, -uv[1] * half_h
        rx = u * ca - v * sa
        ry = u * sa + v * ca
        return (cx + rx, cy + ry)

    for dr, fl in zip(draws, fills):
        if dr is None or fl is None:
            continue
        for a, b in heavy:
            _draw_seg_round(dr, to_px(a), to_px(b), heavy_w, fl)
        for a, b in fine:
            _draw_seg_round(dr, to_px(a), to_px(b), fine_w, fl)
        for dpt in dots:
            px, py = to_px(dpt)
            dr.ellipse([px - dot_r, py - dot_r, px + dot_r, py + dot_r], fill=fl)


def draw_divider_2d(draws, style: int, cx: float, cy: float, half_w: float, lw: float, fills):
    """Render ornate Arcane Circle V3 glyph separator horizontally across a spine."""
    s = style % 3
    for dr, fl in zip(draws, fills):
        if dr is None or fl is None:
            continue
        if s == 0:
            # Diamond flanked by horizontal hairlines & center pearl
            d = half_w * 0.24
            pts = [(cx, cy - d), (cx + d * 1.4, cy), (cx, cy + d), (cx - d * 1.4, cy)]
            dr.polygon(pts, outline=fl)
            dr.line(pts + [pts[0]], fill=fl, width=max(1, int(round(lw))))
            dr.line([(cx - half_w, cy), (cx - d * 1.8, cy)], fill=fl, width=max(1, int(round(lw * 0.85))))
            dr.line([(cx + d * 1.8, cy), (cx + half_w, cy)], fill=fl, width=max(1, int(round(lw * 0.85))))
            r = max(1.8, lw * 0.9)
            dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fl)
        elif s == 1:
            # Triple constellation pearls
            for dx, r_mul in ((-half_w * 0.55, 0.72), (0.0, 1.0), (half_w * 0.55, 0.72)):
                r = max(2.2, half_w * 0.14 * r_mul)
                dr.ellipse([cx + dx - r, cy - r, cx + dx + r, cy + r], fill=fl)
        else:
            # Slender cross-bar with solid diamond core
            dr.line([(cx - half_w, cy), (cx + half_w, cy)], fill=fl, width=max(1, int(round(lw))))
            d = half_w * 0.22
            dr.polygon([(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)], fill=fl)


def draw_mini_rosette(draws, cx: float, cy: float, r: float, style: int, lw: float, fills):
    """Render miniature Arcane Circle rosette/astrolabe emblem on book spine or cover."""
    w = max(1, int(round(lw)))
    st = style % 4
    for dr, fl in zip(draws, fills):
        if dr is None or fl is None:
            continue
        dr.ellipse([cx - r, cy - r, cx + r, cy + r], outline=fl, width=w)
        r_in = r * 0.72
        if st == 0:
            # 8-point arcane astrolabe star + vernier ticks
            dr.ellipse([cx - r_in, cy - r_in, cx + r_in, cy + r_in], outline=fl, width=max(1, w - 1))
            for i in range(8):
                a = math.radians(i * 45)
                r0 = r * 0.28 if i % 2 == 0 else r * 0.48
                dr.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)),
                         (cx + r * math.cos(a), cy + r * math.sin(a))], fill=fl, width=max(1, w - 1))
            pts = []
            for i in range(8):
                a = math.radians(i * 45 - 90)
                rr = r_in if i % 2 == 0 else r * 0.30
                pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
            dr.line(pts + [pts[0]], fill=fl, width=max(1, w - 1))
        elif st == 1:
            # Hexagram star inscribed inside twin rings
            for off in (-90, 90):
                tri = [(cx + r * 0.88 * math.cos(math.radians(off + k * 120)),
                        cy + r * 0.88 * math.sin(math.radians(off + k * 120))) for k in range(3)]
                dr.line(tri + [tri[0]], fill=fl, width=w)
            dr.ellipse([cx - r * 0.22, cy - r * 0.22, cx + r * 0.22, cy + r * 0.22], fill=fl)
        elif st == 2:
            # Nested diamond & compass cross
            dr.ellipse([cx - r * 0.84, cy - r * 0.84, cx + r * 0.84, cy + r * 0.84], outline=fl, width=max(1, w - 1))
            dia = [(cx, cy - r * 0.84), (cx + r * 0.84, cy), (cx, cy + r * 0.84), (cx - r * 0.84, cy)]
            dr.line(dia + [dia[0]], fill=fl, width=w)
            dr.line([(cx - r * 0.60, cy - r * 0.60), (cx + r * 0.60, cy + r * 0.60)], fill=fl, width=max(1, w - 1))
            dr.line([(cx - r * 0.60, cy + r * 0.60), (cx + r * 0.60, cy - r * 0.60)], fill=fl, width=max(1, w - 1))
        else:
            # Lunar crescent + inner star ring
            dr.arc([cx - r * 0.78, cy - r * 0.78, cx + r * 0.78, cy + r * 0.78], start=35, end=325, fill=fl, width=w + 1)
            for i in range(6):
                a = math.radians(i * 60)
                px, py = cx + r * 0.45 * math.cos(a), cy + r * 0.45 * math.sin(a)
                dr.ellipse([px - 2.2, py - 2.2, px + 2.2, py + 2.2], fill=fl)


# ==============================================================================
# 1. 16-ARCHETYPE RUNIC MAGIC BOOKS ATLAS (4x4, 2048x2048 BaseColor + 1024 ORM/N/Mask)
# ==============================================================================

# (id, zh_title, latin, leather_rgb, patch_rgb, spine_style, rune_ids, cover_rune_id)
BOOKS_16 = [
    (1,  "以太星轨", "AETHERIS",    (38, 42, 50),  (49, 54, 64),  "ribs_4runes",       (0, 6, 14, 28),    28),
    (2,  "元素炼金", "ALCHEMY",     (40, 48, 40),  (52, 62, 51),  "rosette_3runes",    (1, 11, 21),       11),
    (3,  "圣光秘录", "LUX CODEX",   (64, 38, 37),  (46, 31, 30),  "patch_zh_diamond",  (16, 7),           16),
    (4,  "霜咏古卷", "GLACIALIS",   (42, 50, 56),  (148, 134, 108),"half_vellum",       (8, 10, 28, 31),   10),
    (5,  "炽焰符谱", "PYRO RUNE",   (64, 43, 34),  (50, 34, 27),  "diagonal_straps",   (5, 15),           5),
    (6,  "风暴导魔", "TEMPESTAS",   (50, 42, 54),  (39, 32, 43),  "triple_medallion",  (2, 19, 25),       25),
    (7,  "位面残章", "PLANAR",      (38, 49, 48),  (48, 60, 58),  "monastery_single",  (24,),             24),
    (8,  "雷纹占星", "FULGUR",      (38, 36, 35),  (52, 47, 42),  "banded_zh_star",    (15, 12, 27),      15),
    (9,  "古木附魔", "SYLVANUS",    (57, 46, 36),  (44, 35, 28),  "vine_5runes",       (3, 4, 7, 13, 20), 12),
    (10, "构装秘法", "CONSTRUCT",   (58, 40, 42),  (38, 44, 52),  "double_label",      (17, 22, 23, 30),  30),
    (11, "晶石炼成", "PRISMATA",    (56, 58, 52),  (44, 46, 41),  "hex_seal",          (26, 9, 18),       26),
    (12, "草药手记", "HERBARIUM",   (138, 124, 98),(98, 86, 68),  "stitched_vellum",   (0, 2, 14, 29),    14),
    (13, "月华星仪", "LUNARIS",     (36, 40, 52),  (48, 52, 66),  "crescent_flank",    (4, 11, 21, 27),   21),
    (14, "秘仪汇编", "ARCANA",      (62, 44, 36),  (48, 34, 28),  "medallion_zh",      (19, 6, 23),       19),
    (15, "铁箍典籍", "FERREUS",     (44, 38, 34),  (58, 52, 46),  "iron_clasps_quad",  (1, 8, 16, 28),    8),
    (16, "潮汐月谱", "AESTUS",      (68, 46, 38),  (54, 36, 30),  "lunar_phases",      (5, 13, 31),       31),
]

ROMAN_16 = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI"]


def generate_books16_atlas():
    """Generate 4x4 16-archetype runic book atlas (2x supersampled drawing per 512px cell -> razor sharp!)."""
    W, H = 2048, 2048
    CELL = 512
    SS = 2  # Draw each cell at 1024x1024 and LANCZOS-downsample to 512x512 for crisp anti-aliased runes!
    SC = CELL * SS  # 1024

    col_atlas = Image.new("RGB", (W, H), (30, 24, 20))
    hgt_atlas = Image.new("L", (W, H), 128)
    rgh_atlas = Image.new("L", (W, H), 216)
    met_atlas = Image.new("L", (W, H), 4)
    ao_atlas = Image.new("L", (W, H), 228)
    # Linear Mask atlas (R=Primary Rune/Glyph stroke mask, G=Secondary Trim/Cord/Clasp mask, B=Age/Wear)
    msk_r_atlas = Image.new("L", (W, H), 0)
    msk_g_atlas = Image.new("L", (W, H), 0)

    # Fonts sized for 1024x1024 supersampled cell!
    f_zh_cov = load_font(ZH_FONTS, 52)
    f_zh_sp = load_font(ZH_FONTS, 58)
    f_zh_sp_sm = load_font(ZH_FONTS, 48)
    f_lat_cov = load_font(LATIN_FONTS, 28)
    f_lat_sp = load_font(LATIN_FONTS, 30)

    rng = np.random.default_rng(20261130)

    # Neutral light parchment-foil base luminance for masked rune/trim strokes so shader tinting works cleanly!
    RUNE_NEUTRAL = (212, 202, 182)
    TRIM_NEUTRAL = (178, 166, 140)
    IRON_CLASP = (68, 66, 64)

    for idx, (bid, zh, lat, base_rgb, patch_rgb, style, runes, cov_rune) in enumerate(BOOKS_16):
        c_im = Image.new("RGB", (SC, SC), base_rgb)
        h_im = Image.new("L", (SC, SC), 128)
        r_im = Image.new("L", (SC, SC), 216)
        m_im = Image.new("L", (SC, SC), 4)
        a_im = Image.new("L", (SC, SC), 232)
        mr_im = Image.new("L", (SC, SC), 0)
        mg_im = Image.new("L", (SC, SC), 0)

        dc = ImageDraw.Draw(c_im)
        dh = ImageDraw.Draw(h_im)
        dr = ImageDraw.Draw(r_im)
        dm = ImageDraw.Draw(m_im)
        da = ImageDraw.Draw(a_im)
        dmr = ImageDraw.Draw(mr_im)
        dmg = ImageDraw.Draw(mg_im)

        # Sub-regions inside cell [0..1024] (matches export_magic_books_blender.py R10 UVs!):
        # Front Cover: [0, 368]    (u: 0.000..0.360)
        # Spine:       [368, 696]  (u: 0.360..0.680 -> 164x512 px crisp upright resolution!)
        # Back Cover:  [696, 900]  (u: 0.680..0.880)
        # Pages:       [900, 1024] (u: 0.880..1.000)
        fc0, fc1 = 0, 368
        sp0, sp1 = 368, 696
        bk0, bk1 = 696, 900
        pg0, pg1 = 900, SC
        scx = (sp0 + sp1) * 0.5
        spw = sp1 - sp0  # 328 px in 2x SS space!

        is_vellum_body = (style == "stitched_vellum")
        ink_col = (44, 34, 26) if is_vellum_body else RUNE_NEUTRAL
        trim_col = (84, 70, 52) if is_vellum_body else TRIM_NEUTRAL

        # Helper bundles for drawing runes (R mask) vs trim (G mask)
        rune_draws = (dc, dh, dr, dm, dmr)
        rune_fills = (ink_col, 238 if not is_vellum_body else 108, 128 if not is_vellum_body else 210, 165 if not is_vellum_body else 0, 255)
        trim_draws = (dc, dh, dr, dm, dmg)
        trim_fills = (trim_col, 224, 146, 155 if not is_vellum_body else 0, 255)

        # ==================== FRONT COVER (visible on flat tabletop stacks!) ====================
        # Subtle recessed cover frame + corner tooling + central large Arcane Rune & rosette
        dc.rectangle((fc0 + 20, 28, fc1 - 20, SC - 28), outline=trim_col, width=7)
        dh.rectangle((fc0 + 20, 28, fc1 - 20, SC - 28), outline=216, width=9)
        dmg.rectangle((fc0 + 20, 28, fc1 - 20, SC - 28), outline=240, width=7)
        dc.rectangle((fc0 + 36, 44, fc1 - 36, SC - 44), outline=trim_col, width=3)
        dmg.rectangle((fc0 + 36, 44, fc1 - 36, SC - 44), outline=200, width=3)
        # Corner metal/tooled clasps on odd books
        if idx % 2 == 0:
            for cx_c, cy_c, sx, sy in ((fc0 + 18, 26, 1, 1), (fc1 - 18, 26, -1, 1),
                                       (fc0 + 18, SC - 26, 1, -1), (fc1 - 18, SC - 26, -1, -1)):
                tri = [(cx_c, cy_c), (cx_c + sx * 52, cy_c), (cx_c, cy_c + sy * 52)]
                dc.polygon(tri, fill=trim_col)
                dh.polygon(tri, fill=236)
                dm.polygon(tri, fill=190)
                dr.polygon(tri, fill=115)
                dmg.polygon(tri, fill=255)
        # Cover title banner + crisp Chinese title + Latin subtitle
        fcx = (fc0 + fc1) * 0.5
        dc.rectangle((fc0 + 44, 72, fc1 - 44, 232), fill=patch_rgb, outline=trim_col, width=4)
        dmg.rectangle((fc0 + 44, 72, fc1 - 44, 232), outline=240, width=4)
        bb = dc.textbbox((0, 0), zh, font=f_zh_cov)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx, ty = int(fcx - tw * 0.5), 94
        dc.text((tx + 3, ty + 3), zh, font=f_zh_cov, fill=(14, 10, 8))
        dc.text((tx, ty), zh, font=f_zh_cov, fill=ink_col)
        dh.text((tx, ty), zh, font=f_zh_cov, fill=235)
        dmr.text((tx, ty), zh, font=f_zh_cov, fill=230)
        lb = dc.textbbox((0, 0), lat, font=f_lat_cov)
        dc.text((int(fcx - (lb[2] - lb[0]) * 0.5), 178), lat, font=f_lat_cov, fill=trim_col)
        dmg.text((int(fcx - (lb[2] - lb[0]) * 0.5), 178), lat, font=f_lat_cov, fill=210)
        # Cover Arcane Circle medallion + hero GLYPH_DEFS rune inside!
        draw_mini_rosette(trim_draws, fcx, 540, 126, idx, 5.0, trim_fills)
        draw_rune_2d(rune_draws, cov_rune, fcx, 540, 56, 78, 12.0, 6.5, 6.0, rune_fills)
        rtxt = f"— VOL. {ROMAN_16[idx]} —"
        rb = dc.textbbox((0, 0), rtxt, font=f_lat_cov)
        dc.text((int(fcx - (rb[2] - rb[0]) * 0.5), SC - 128), rtxt, font=f_lat_cov, fill=trim_col)
        dmg.text((int(fcx - (rb[2] - rb[0]) * 0.5), SC - 128), rtxt, font=f_lat_cov, fill=220)

        # ==================== SPINE (16 UNIQUE ARCHITECTURES!) ====================
        # Subtle spine hinge shadow grooves & rounded volume darkening near left/right edges
        hinge_col = tuple(max(8, c - 18) for c in base_rgb)
        dc.rectangle((sp0, 0, sp0 + 22, SC), fill=hinge_col)
        dc.rectangle((sp1 - 22, 0, sp1, SC), fill=hinge_col)
        da.rectangle((sp0, 0, sp0 + 26, SC), fill=142)
        da.rectangle((sp1 - 26, 0, sp1, SC), fill=142)
        dh.rectangle((sp0, 0, sp0 + 18, SC), fill=86)
        dh.rectangle((sp1 - 18, 0, sp1, SC), fill=86)

        def draw_raised_rib(yc: float, thick: float = 20.0, with_fillet: bool = True):
            dark_l = tuple(max(6, c - 14) for c in base_rgb)
            lit_l = tuple(min(220, c + 12) for c in base_rgb)
            dc.rectangle((sp0 + 8, int(yc - thick), sp1 - 8, int(yc + thick)), fill=dark_l)
            dc.rectangle((sp0 + 10, int(yc - thick * 0.55), sp1 - 10, int(yc + thick * 0.55)), fill=lit_l)
            dh.rectangle((sp0 + 8, int(yc - thick), sp1 - 8, int(yc + thick)), fill=248)
            da.rectangle((sp0 + 8, int(yc - thick - 10), sp1 - 8, int(yc - thick)), fill=132)
            da.rectangle((sp0 + 8, int(yc + thick), sp1 - 8, int(yc + thick + 10)), fill=132)
            if with_fillet:
                for off in (-thick - 4, thick + 4):
                    dc.line([(sp0 + 22, yc + off), (sp1 - 22, yc + off)], fill=trim_col, width=4)
                    dmg.line([(sp0 + 22, yc + off), (sp1 - 22, yc + off)], fill=235, width=4)

        def draw_vert_zh(text_str: str, y_top: float, y_bot: float, font_obj, fill_c, mask_draw):
            n_c = len(text_str)
            span = (y_bot - y_top)
            step = span / max(1, n_c)
            for ci, ch in enumerate(text_str):
                cb = dc.textbbox((0, 0), ch, font=font_obj)
                cw_c, ch_c = cb[2] - cb[0], cb[3] - cb[1]
                cx_ch = int(scx - cw_c * 0.5)
                cy_ch = int(y_top + ci * step + (step - ch_c) * 0.42)
                dc.text((cx_ch + 2, cy_ch + 2), ch, font=font_obj, fill=(14, 10, 8))
                dc.text((cx_ch, cy_ch), ch, font=font_obj, fill=fill_c)
                dh.text((cx_ch, cy_ch), ch, font=font_obj, fill=232)
                if mask_draw is not None:
                    mask_draw.text((cx_ch, cy_ch), ch, font=font_obj, fill=240)

        if style == "ribs_4runes":
            # 5 authentic raised leather ledger ribs framing 4 large chiseled runes!
            rib_ys = [125, 310, 495, 680, 865]
            for ry in rib_ys:
                draw_raised_rib(ry, thick=18.0, with_fillet=True)
            slot_ys = [217, 402, 587, 772]
            for r_id, sy in zip(runes, slot_ys):
                draw_rune_2d(rune_draws, r_id, scx, sy, 68, 60, 14.0, 7.5, 6.5, rune_fills)
            # Small Roman tail index
            rb = dc.textbbox((0, 0), ROMAN_16[idx], font=f_lat_sp)
            dc.text((int(scx - (rb[2] - rb[0]) * 0.5), 915), ROMAN_16[idx], font=f_lat_sp, fill=trim_col)
            dmg.text((int(scx - (rb[2] - rb[0]) * 0.5), 915), ROMAN_16[idx], font=f_lat_sp, fill=220)

        elif style == "rosette_3runes":
            # Top Arcane Circle Rosette + vertical twin pillar lines + 3 runes with dividers!
            draw_mini_rosette(rune_draws, scx, 195, 92, 0, 5.5, rune_fills)
            for lx in (sp0 + 38, sp1 - 38):
                dc.line([(lx, 325), (lx, 915)], fill=trim_col, width=5)
                dmg.line([(lx, 325), (lx, 915)], fill=235, width=5)
            ys = [415, 610, 805]
            for k, (r_id, sy) in enumerate(zip(runes, ys)):
                draw_rune_2d(rune_draws, r_id, scx, sy, 64, 62, 13.5, 7.0, 6.0, rune_fills)
                if k < len(ys) - 1:
                    draw_divider_2d(trim_draws, k, scx, sy + 98, 72, 4.5, trim_fills)

        elif style == "patch_zh_diamond":
            # Archival contrasting leather label (top) with 3 Chinese chars + large lower diamond-framed Rune!
            pbox = (sp0 + 34, 96, sp1 - 34, 468)
            dc.rectangle(pbox, fill=patch_rgb, outline=trim_col, width=5)
            dh.rectangle(pbox, outline=230, width=7)
            dmg.rectangle(pbox, outline=245, width=5)
            draw_vert_zh(zh[:3], 122, 444, f_zh_sp, RUNE_NEUTRAL, dmr)
            # Lower diamond emblem cradling oversized rune + minor tail rune
            dy_c = 672
            dia = [(scx, dy_c - 122), (scx + 104, dy_c), (scx, dy_c + 122), (scx - 104, dy_c)]
            dc.line(dia + [dia[0]], fill=trim_col, width=6)
            dmg.line(dia + [dia[0]], fill=245, width=6)
            draw_rune_2d(rune_draws, runes[0], scx, dy_c, 58, 72, 14.0, 7.5, 6.5, rune_fills)
            draw_divider_2d(trim_draws, 1, scx, 845, 76, 4.5, trim_fills)
            draw_rune_2d(rune_draws, runes[1], scx, 918, 42, 38, 10.0, 5.5, 4.5, rune_fills)

        elif style == "half_vellum":
            # Authentic Normandy half-leather / aged tea-stained vellum center panel with inked dark runes!
            dc.rectangle((sp0 + 18, 178, sp1 - 18, 842), fill=patch_rgb)
            dr.rectangle((sp0 + 18, 178, sp1 - 18, 842), fill=232)
            dm.rectangle((sp0 + 18, 178, sp1 - 18, 842), fill=0)
            # Stitched leather borders where leather meets vellum
            for by in (178, 842):
                draw_raised_rib(by, thick=14.0, with_fillet=True)
            # Dark sepia runes drawn on the pale vellum (Mask.R lets shader shift between sepia, cinnabar, indigo, verdigris!)
            vel_rune_draws = (dc, dh, dr, dm, dmr)
            vel_rune_fills = ((148, 140, 128), 112, 210, 0, 255)
            for k, r_id in enumerate(runes):
                sy = 266 + k * 164
                draw_rune_2d(vel_rune_draws, r_id, scx, sy, 66, 56, 14.0, 7.5, 6.5, vel_rune_fills)
                if k < len(runes) - 1:
                    draw_divider_2d(trim_draws, 0, scx, sy + 82, 68, 4.0, trim_fills)

        elif style == "diagonal_straps":
            # Heavy diagonal iron/bronze straps crossing the spine + 2 bold giant runes!
            for y_a, y_b in ((185, 295), (695, 805)):
                pts = [(sp0 + 10, y_a), (sp1 - 10, y_b), (sp1 - 10, y_b + 42), (sp0 + 10, y_a + 42)]
                dc.polygon(pts, fill=patch_rgb, outline=trim_col)
                dc.line(pts + [pts[0]], fill=trim_col, width=5)
                dh.polygon(pts, fill=244)
                dm.polygon(pts, fill=165)
                dr.polygon(pts, fill=125)
                dmg.polygon(pts, fill=255)
                # Rivets along diagonal strap
                for t in (0.22, 0.50, 0.78):
                    rx = sp0 + 10 + t * (spw - 20)
                    ry = y_a + 21 + t * (y_b - y_a)
                    dc.ellipse([rx - 9, ry - 9, rx + 9, ry + 9], fill=TRIM_NEUTRAL)
                    dh.ellipse([rx - 9, ry - 9, rx + 9, ry + 9], fill=255)
            draw_rune_2d(rune_draws, runes[0], scx, 488, 86, 108, 18.0, 9.0, 8.0, rune_fills)
            draw_rune_2d(rune_draws, runes[1], scx, 905, 56, 56, 12.5, 6.5, 5.5, rune_fills)
            draw_divider_2d(trim_draws, 2, scx, 96, 82, 5.0, trim_fills)

        elif style == "triple_medallion":
            # 3 stacked circular arcane rune medallions linked by vertical pearl chain!
            dc.line([(scx, 120), (scx, 904)], fill=trim_col, width=4)
            dmg.line([(scx, 120), (scx, 904)], fill=215, width=4)
            for k, (r_id, cy_m) in enumerate(zip(runes, (220, 512, 804))):
                rm = 104
                dc.ellipse([scx - rm, cy_m - rm, scx + rm, cy_m + rm], fill=patch_rgb, outline=trim_col, width=6)
                dc.ellipse([scx - rm + 14, cy_m - rm + 14, scx + rm - 14, cy_m + rm - 14], outline=trim_col, width=3)
                dh.ellipse([scx - rm, cy_m - rm, scx + rm, cy_m + rm], outline=236, width=8)
                dmg.ellipse([scx - rm, cy_m - rm, scx + rm, cy_m + rm], outline=250, width=6)
                draw_rune_2d(rune_draws, r_id, scx, cy_m, 56, 62, 13.5, 7.0, 6.0, rune_fills)
                if k < 2:
                    draw_divider_2d(trim_draws, 1, scx, cy_m + 146, 54, 4.5, trim_fills)

        elif style == "monastery_single":
            # Minimalist antique monastery folio: blind-tooled single perimeter + 1 giant hero crown rune!
            dc.rectangle((sp0 + 36, 70, sp1 - 36, SC - 70), outline=tuple(max(6, c - 15) for c in base_rgb), width=8)
            dh.rectangle((sp0 + 36, 70, sp1 - 36, SC - 70), outline=88, width=10)
            draw_rune_2d(rune_draws, runes[0], scx, 345, 92, 124, 18.0, 9.5, 8.5, rune_fills)
            draw_divider_2d(trim_draws, 2, scx, 540, 74, 4.5, trim_fills)
            rb = dc.textbbox((0, 0), ROMAN_16[idx], font=f_lat_sp)
            dc.text((int(scx - (rb[2] - rb[0]) * 0.5), 840), ROMAN_16[idx], font=f_lat_sp, fill=trim_col)
            dmg.text((int(scx - (rb[2] - rb[0]) * 0.5), 840), ROMAN_16[idx], font=f_lat_sp, fill=215)

        elif style == "banded_zh_star":
            # 3 wide geometric lattice bands dividing 2 crisp Chinese chars + Arcane Star + twin tail runes!
            for by in (85, 365, 675, 930):
                dc.rectangle((sp0 + 18, by - 22, sp1 - 18, by + 22), fill=patch_rgb, outline=trim_col, width=4)
                dmg.rectangle((sp0 + 18, by - 22, sp1 - 18, by + 22), outline=240, width=4)
                for zx in range(sp0 + 36, sp1 - 36, 36):
                    pts = [(zx, by - 14), (zx + 16, by), (zx, by + 14), (zx - 16, by)]
                    dc.line(pts + [pts[0]], fill=trim_col, width=3)
                    dmg.line(pts + [pts[0]], fill=230, width=3)
            draw_vert_zh(zh[:2], 122, 330, f_zh_sp, RUNE_NEUTRAL, dmr)
            draw_mini_rosette(trim_draws, scx, 520, 96, 1, 4.5, trim_fills)
            draw_rune_2d(rune_draws, runes[0], scx, 520, 52, 62, 13.5, 7.0, 6.0, rune_fills)
            draw_rune_2d(rune_draws, runes[1], scx - 52, 802, 36, 52, 11.0, 6.0, 5.0, rune_fills)
            draw_rune_2d(rune_draws, runes[2], scx + 52, 802, 36, 52, 11.0, 6.0, 5.0, rune_fills)

        elif style == "vine_5runes":
            # Continuous ornamental zigzag vertical scroll border cradling 5 flowing runes!
            for side_x, sgn in ((sp0 + 40, 1), (sp1 - 40, -1)):
                pts = [(side_x + (14 * sgn if (k % 2) else 0), 76 + k * 44) for k in range(21)]
                dc.line(pts, fill=trim_col, width=4)
                dmg.line(pts, fill=225, width=4)
            for k, r_id in enumerate(runes):
                sy = 148 + k * 182
                draw_rune_2d(rune_draws, r_id, scx, sy, 58, 56, 13.5, 7.0, 6.0, rune_fills)
                if k < len(runes) - 1:
                    draw_divider_2d(trim_draws, k % 3, scx, sy + 91, 56, 4.0, trim_fills)

        elif style == "double_label":
            # Two contrasting stitched morocco leather patches + horizontal 3-rune triad + single sigil!
            for y0, y1 in ((128, 368), (588, 848)):
                dc.rectangle((sp0 + 26, y0, sp1 - 26, y1), fill=patch_rgb, outline=trim_col, width=5)
                dh.rectangle((sp0 + 26, y0, sp1 - 26, y1), outline=232, width=7)
                dmg.rectangle((sp0 + 26, y0, sp1 - 26, y1), outline=245, width=5)
            # Horizontal 3-rune triad inside upper patch!
            for k, r_id in enumerate(runes[:3]):
                rx = scx + (k - 1) * 76
                draw_rune_2d(rune_draws, r_id, rx, 248, 30, 56, 10.5, 5.5, 4.5, rune_fills)
            # Ornamental divider between patches
            draw_divider_2d(trim_draws, 0, scx, 478, 86, 5.0, trim_fills)
            # Lower patch: large Ouroboros rune + Roman numeral
            draw_rune_2d(rune_draws, runes[3], scx, 692, 68, 66, 14.0, 7.5, 6.5, rune_fills)
            rb = dc.textbbox((0, 0), f"TOME {ROMAN_16[idx]}", font=f_lat_sp)
            dc.text((int(scx - (rb[2] - rb[0]) * 0.5), 788), f"TOME {ROMAN_16[idx]}", font=f_lat_sp, fill=trim_col)
            dmg.text((int(scx - (rb[2] - rb[0]) * 0.5), 788), f"TOME {ROMAN_16[idx]}", font=f_lat_sp, fill=230)

        elif style == "hex_seal":
            # Large centered hexagonal arcane seal + vertical rune pair above and below!
            for rad_h, lw_h in ((114, 6), (92, 3)):
                hex_pts = [(scx + rad_h * math.cos(math.radians(k * 60 - 90)),
                            512 + rad_h * math.sin(math.radians(k * 60 - 90))) for k in range(6)]
                dc.line(hex_pts + [hex_pts[0]], fill=trim_col, width=lw_h)
                dmg.line(hex_pts + [hex_pts[0]], fill=245, width=lw_h)
            draw_rune_2d(rune_draws, runes[0], scx, 512, 56, 66, 14.0, 7.5, 6.5, rune_fills)
            draw_rune_2d(rune_draws, runes[1], scx, 224, 62, 74, 14.0, 7.5, 6.5, rune_fills)
            draw_rune_2d(rune_draws, runes[2], scx, 800, 62, 74, 14.0, 7.5, 6.5, rune_fills)
            draw_divider_2d(trim_draws, 2, scx, 355, 76, 4.5, trim_fills)
            draw_divider_2d(trim_draws, 2, scx, 669, 76, 4.5, trim_fills)

        elif style == "stitched_vellum":
            # Raw hand-stitched vellum codex with exposed criss-cross binding twine + 4 bold inked runes!
            for sy in (92, 332, 572, 812):
                # Exposed recessed kettle-stitch leather/twine crosses
                for dx_s in (-68, 0, 68):
                    dc.line([(scx + dx_s - 20, sy - 12), (scx + dx_s + 20, sy + 12)], fill=(78, 62, 46), width=8)
                    dc.line([(scx + dx_s - 20, sy + 12), (scx + dx_s + 20, sy - 12)], fill=(78, 62, 46), width=8)
                    dh.line([(scx + dx_s - 20, sy - 12), (scx + dx_s + 20, sy + 12)], fill=236, width=10)
                    dmg.line([(scx + dx_s - 20, sy - 12), (scx + dx_s + 20, sy + 12)], fill=220, width=8)
            vel_rune_fills = ((146, 138, 126), 112, 215, 0, 255)
            for r_id, sy in zip(runes, (212, 452, 692, 912)):
                draw_rune_2d(rune_draws, r_id, scx, sy, 66, 62, 14.5, 8.0, 6.5, vel_rune_fills)

        elif style == "crescent_flank":
            # Central vertical staff-axis line + crescent head + 4 staggered alternating runes left/right!
            dc.line([(scx, 220), (scx, 910)], fill=trim_col, width=5)
            dmg.line([(scx, 220), (scx, 910)], fill=240, width=5)
            draw_mini_rosette(trim_draws, scx, 152, 74, 3, 5.5, trim_fills)
            for k, r_id in enumerate(runes):
                sy = 315 + k * 165
                sx = scx + (-62 if k % 2 == 0 else 62)
                draw_rune_2d(rune_draws, r_id, sx, sy, 46, 56, 12.5, 6.5, 5.5, rune_fills)
                # Horizontal tick linking rune to central staff axis
                dc.line([(scx, sy), (sx - (-22 if k % 2 == 0 else 22), sy)], fill=trim_col, width=4)
                dmg.line([(scx, sy), (sx - (-22 if k % 2 == 0 else 22), sy)], fill=225, width=4)

        elif style == "medallion_zh":
            # Top oval rune medallion + loose unboxed 4-char Chinese calligraphy + bottom twin-rune stamp!
            dc.ellipse([scx - 84, 78, scx + 84, 268], fill=patch_rgb, outline=trim_col, width=5)
            dmg.ellipse([scx - 84, 78, scx + 84, 268], outline=245, width=5)
            draw_rune_2d(rune_draws, runes[0], scx, 173, 48, 56, 12.5, 6.5, 5.5, rune_fills)
            draw_vert_zh(zh, 304, 742, f_zh_sp_sm, RUNE_NEUTRAL, dmr)
            draw_divider_2d(trim_draws, 0, scx, 788, 86, 4.5, trim_fills)
            draw_rune_2d(rune_draws, runes[1], scx - 54, 886, 38, 48, 11.5, 6.0, 5.0, rune_fills)
            draw_rune_2d(rune_draws, runes[2], scx + 54, 886, 38, 48, 11.5, 6.0, 5.0, rune_fills)

        elif style == "iron_clasps_quad":
            # Forged-iron headcap & tailcap metal shoes + central square stamp enclosing 4-rune quartet!
            for y0, y1 in ((0, 118), (SC - 118, SC)):
                dc.rectangle((sp0 + 4, y0, sp1 - 4, y1), fill=IRON_CLASP, outline=trim_col, width=5)
                dh.rectangle((sp0 + 4, y0, sp1 - 4, y1), fill=248)
                dm.rectangle((sp0 + 4, y0, sp1 - 4, y1), fill=220)
                dr.rectangle((sp0 + 4, y0, sp1 - 4, y1), fill=118)
                dmg.rectangle((sp0 + 4, y0, sp1 - 4, y1), fill=180)
                for rx in (sp0 + 46, sp1 - 46):
                    ry = y0 + 58
                    dc.ellipse([rx - 10, ry - 10, rx + 10, ry + 10], fill=trim_col)
                    dh.ellipse([rx - 10, ry - 10, rx + 10, ry + 10], fill=255)
            # Central recessed square panel with 2x2 rune quartet!
            dc.rectangle((sp0 + 34, 240, sp1 - 34, 784), fill=patch_rgb, outline=trim_col, width=6)
            dmg.rectangle((sp0 + 34, 240, sp1 - 34, 784), outline=245, width=6)
            dc.line([(scx, 260), (scx, 764)], fill=trim_col, width=3)
            dc.line([(sp0 + 50, 512), (sp1 - 50, 512)], fill=trim_col, width=3)
            dmg.line([(scx, 260), (scx, 764)], fill=210, width=3)
            dmg.line([(sp0 + 50, 512), (sp1 - 50, 512)], fill=210, width=3)
            coords = [(scx - 58, 376), (scx + 58, 376), (scx - 58, 648), (scx + 58, 648)]
            for r_id, (rx, ry) in zip(runes, coords):
                draw_rune_2d(rune_draws, r_id, rx, ry, 40, 62, 12.0, 6.5, 5.5, rune_fills)

        else:  # lunar_phases
            # Vertical lunar cycle (waxing, full, waning moons) interleaved with 3 crisp runes!
            moon_ys = [138, 412, 686, 912]
            for mi, my in enumerate(moon_ys):
                mr = 38
                dc.ellipse([scx - mr, my - mr, scx + mr, my + mr], outline=trim_col, width=5)
                dmg.ellipse([scx - mr, my - mr, scx + mr, my + mr], outline=245, width=5)
                if mi == 1:
                    dc.ellipse([scx - mr + 8, my - mr + 8, scx + mr - 8, my + mr - 8], fill=trim_col)
                    dmg.ellipse([scx - mr + 8, my - mr + 8, scx + mr - 8, my + mr - 8], fill=245)
                elif mi in (0, 2):
                    off_x = 18 if mi == 0 else -18
                    dc.ellipse([scx - mr + 4, my - mr + 4, scx + mr - 4, my + mr - 4], fill=trim_col)
                    dc.ellipse([scx - mr + off_x, my - mr + 2, scx + mr + off_x, my + mr - 2], fill=base_rgb)
                    dmg.ellipse([scx - mr + 4, my - mr + 4, scx + mr - 4, my + mr - 4], fill=245)
                    dmg.ellipse([scx - mr + off_x, my - mr + 2, scx + mr + off_x, my + mr - 2], fill=0)
            for r_id, sy in zip(runes, (275, 549, 800)):
                draw_rune_2d(rune_draws, r_id, scx, sy, 66, 64, 14.0, 7.5, 6.5, rune_fills)

        # ==================== BACK COVER ====================
        dc.rectangle((bk0 + 18, 28, bk1 - 18, SC - 28), outline=trim_col, width=5)
        dmg.rectangle((bk0 + 18, 28, bk1 - 18, SC - 28), outline=215, width=5)
        bcx = (bk0 + bk1) * 0.5
        draw_mini_rosette(trim_draws, bcx, SC * 0.5, 58, (idx + 2) % 4, 4.0, trim_fills)

        # ==================== AGED FOXED PAGES ====================
        pg_base = (152, 138, 112)
        dc.rectangle((pg0, 0, pg1, SC), fill=pg_base)
        dr.rectangle((pg0, 0, pg1, SC), fill=238)
        dm.rectangle((pg0, 0, pg1, SC), fill=0)
        da.rectangle((pg0, 0, pg1, SC), fill=194)
        for py in range(4, SC, 6):
            sh = int(rng.integers(-24, 12))
            pcol = tuple(int(np.clip(c + sh, 92, 174)) for c in pg_base)
            dc.line([(pg0, py), (pg1, py)], fill=pcol, width=3)
            dh.line([(pg0, py), (pg1, py)], fill=int(128 + sh * 1.4), width=2)
        dc.rectangle((pg0, 0, pg0 + 14, SC), fill=(110, 96, 76))
        dc.rectangle((pg1 - 14, 0, pg1, SC), fill=(110, 96, 76))

        # Century-old spine crease cracks + headcap/tailcap finger wear!
        for cx_cr in (sp0 + 32, sp1 - 32):
            for seg_y in range(32, SC - 32, 48):
                jx = int(rng.integers(-6, 7))
                dc.line([(cx_cr, seg_y), (cx_cr + jx, seg_y + 42)], fill=hinge_col, width=3)
                dh.line([(cx_cr, seg_y), (cx_cr + jx, seg_y + 42)], fill=84, width=4)
        if style != "iron_clasps_quad":
            dc.rectangle((sp0, 0, sp1, 28), fill=(34, 28, 24))
            dc.rectangle((sp0, SC - 28, sp1, SC), fill=(34, 28, 24))
            da.rectangle((sp0, 0, sp1, 34), fill=136)
            da.rectangle((sp0, SC - 34, sp1, SC), fill=136)

        # Downsample 1024x1024 cell -> 512x512 with crisp LANCZOS anti-aliasing & paste into 4x4 atlas
        gx = (idx % 4) * CELL
        gy = (idx // 4) * CELL
        col_atlas.paste(c_im.resize((CELL, CELL), Image.Resampling.LANCZOS), (gx, gy))
        hgt_atlas.paste(h_im.resize((CELL, CELL), Image.Resampling.LANCZOS), (gx, gy))
        rgh_atlas.paste(r_im.resize((CELL, CELL), Image.Resampling.LANCZOS), (gx, gy))
        met_atlas.paste(m_im.resize((CELL, CELL), Image.Resampling.LANCZOS), (gx, gy))
        ao_atlas.paste(a_im.resize((CELL, CELL), Image.Resampling.LANCZOS), (gx, gy))
        msk_r_atlas.paste(mr_im.resize((CELL, CELL), Image.Resampling.LANCZOS), (gx, gy))
        msk_g_atlas.paste(mg_im.resize((CELL, CELL), Image.Resampling.LANCZOS), (gx, gy))

    # Global organic leather pebble grain, mottling, hand-oil grime, dust film & foil flaking mask!
    arr_c = np.asarray(col_atlas, dtype=np.float32)
    arr_h = np.asarray(hgt_atlas, dtype=np.float32)
    arr_r = np.asarray(rgh_atlas, dtype=np.float32)
    arr_m = np.asarray(met_atlas, dtype=np.float32)
    arr_a = np.asarray(ao_atlas, dtype=np.float32)
    arr_mr = np.asarray(msk_r_atlas, dtype=np.float32)
    arr_mg = np.asarray(msk_g_atlas, dtype=np.float32)

    pebble = rng.normal(0.0, 5.0, (H, W)).astype(np.float32)
    pebble = np.asarray(Image.fromarray(np.clip(pebble + 128, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.75)), dtype=np.float32) - 128.0
    mottle = _fbm_2d(H, W, [(10, 0.45), (24, 0.35), (56, 0.20)], seed=10101)
    wear_flake = _fbm_2d(H, W, [(28, 0.45), (72, 0.35), (160, 0.20)], seed=10102)

    # Preserve crisp neutral luminance under R/G masks while aging the surrounding leather heavily!
    mask_any = np.clip(np.maximum(arr_mr, arr_mg) / 255.0, 0.0, 1.0)
    leather_only = 1.0 - mask_any
    grime_mul = 0.72 + 0.36 * mottle
    arr_c = arr_c * (1.0 - leather_only[:, :, None] * (1.0 - grime_mul[:, :, None]))
    dust_blend = np.clip((mottle - 0.52) * 0.44, 0.0, 0.25)[:, :, None] * leather_only[:, :, None]
    arr_c = arr_c * (1.0 - dust_blend) + np.array([82.0, 74.0, 64.0], dtype=np.float32) * dust_blend

    # Soft desaturation on leather only (22% calm Normandy tone)
    luma = (arr_c[:, :, 0] * 0.299 + arr_c[:, :, 1] * 0.587 + arr_c[:, :, 2] * 0.114)[:, :, None]
    arr_c = arr_c * (1.0 - 0.20 * leather_only[:, :, None]) + luma * (0.20 * leather_only[:, :, None])
    arr_c = np.clip(arr_c + pebble[:, :, None] * 1.15, 10, 224).astype(np.uint8)
    arr_h = np.clip(arr_h + pebble * 2.1 + (mottle - 0.5) * 14.0, 0, 255)
    arr_r = np.clip(arr_r + (mottle - 0.4) * 28.0 + pebble * 0.8, 108, 246).astype(np.uint8)
    arr_a = np.clip(arr_a * (0.84 + 0.16 * mottle), 84, 245).astype(np.uint8)
    arr_m = np.clip(arr_m * (0.68 + 0.32 * wear_flake), 0, 196).astype(np.uint8)

    # Save 2048px BaseColor + 1024px ORM / Normal / Mask!
    Image.fromarray(arr_c).save(TEX_DIR / "T_MagicBooks16_BaseColor.png")

    ao_1k = np.asarray(Image.fromarray(arr_a).resize((1024, 1024), Image.Resampling.BILINEAR), dtype=np.uint8)
    r_1k = np.asarray(Image.fromarray(arr_r).resize((1024, 1024), Image.Resampling.BILINEAR), dtype=np.uint8)
    m_1k = np.asarray(Image.fromarray(arr_m).resize((1024, 1024), Image.Resampling.BILINEAR), dtype=np.uint8)
    Image.fromarray(np.stack([ao_1k, r_1k, m_1k], axis=-1)).save(TEX_DIR / "T_MagicBooks16_ORM.png")

    h_1k = np.asarray(
        Image.fromarray(arr_h.astype(np.uint8)).resize((1024, 1024), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(0.55)),
        dtype=np.float32,
    ) / 255.0
    Image.fromarray(height_to_normal_dx(h_1k, strength=3.6)).save(TEX_DIR / "T_MagicBooks16_Normal.png")

    mr_1k = np.asarray(Image.fromarray(np.clip(arr_mr, 0, 255).astype(np.uint8)).resize((1024, 1024), Image.Resampling.LANCZOS), dtype=np.uint8)
    mg_1k = np.asarray(Image.fromarray(np.clip(arr_mg, 0, 255).astype(np.uint8)).resize((1024, 1024), Image.Resampling.LANCZOS), dtype=np.uint8)
    # B channel = combined organic wear/flake/dust map for shader per-instance foil wear!
    wear_b = np.clip((1.0 - wear_flake) * 0.65 + (1.0 - mottle) * 0.35, 0.0, 1.0)
    mb_1k = np.asarray(Image.fromarray((wear_b * 255).astype(np.uint8)).resize((1024, 1024), Image.Resampling.BILINEAR), dtype=np.uint8)
    Image.fromarray(np.stack([mr_1k, mg_1k, mb_1k], axis=-1)).save(TEX_DIR / "T_MagicBooks16_Mask.png")
    print(f"Saved T_MagicBooks16_{{BaseColor,ORM,Normal,Mask}}.png -> {TEX_DIR}")


# ==============================================================================
# 2. HAND-KNOTTED WOVEN NORMANDY CARPETS WITH SUBTLE RUNE BORDERS & FOOT WEAR
# ==============================================================================

def _apply_wool_loom_aging(img: Image.Image, tread_mask: np.ndarray, seed: int, norm_size):
    """Transform crisp vector rug art into authentic hand-knotted 17th-c. Normandy wool tapestry!"""
    W, H = img.size
    rng = np.random.default_rng(seed)

    # 1) Woven knot grid quantization + subtle dye-bleed soften (kills crisp digital MS-Paint edges!)
    knot_im = img.resize((W // 3, H // 3), Image.Resampling.BILINEAR).resize((W, H), Image.Resampling.NEAREST)
    soft_im = img.filter(ImageFilter.GaussianBlur(1.1))
    arr = np.asarray(knot_im, dtype=np.float32) * 0.52 + np.asarray(soft_im, dtype=np.float32) * 0.48

    # 2) Multi-scale wool slub, warp/weft thread relief, and organic damp/dust mottling
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    mottle = _fbm_2d(H, W, [(6, 0.48), (16, 0.32), (40, 0.20)], seed=seed + 11)
    fine_slub = _fbm_2d(H, W, [(64, 0.55), (140, 0.45)], seed=seed + 22)

    warp = np.sin(xx * 2.094) * 0.5 + 0.5  # 3px pitch
    weft = np.sin(yy * 2.094 + (np.floor(xx / 3.0) % 2) * math.pi) * 0.5 + 0.5
    knot_relief = 0.55 * warp + 0.45 * weft

    # Pull saturation down & darken toward warm aged wool umber; fade foot-traffic zones toward dusty taupe!
    luma = (arr[:, :, 0] * 0.299 + arr[:, :, 1] * 0.587 + arr[:, :, 2] * 0.114)[:, :, None]
    arr = arr * 0.74 + luma * 0.26  # calm Normandy antique dye saturation!
    arr *= (0.76 + 0.30 * mottle)[:, :, None]
    # Heavy organic foot-traffic wear: pale dusty threadbare warp showing through!
    wear_amt = np.clip(tread_mask * (0.45 + 0.75 * mottle), 0.0, 0.52)[:, :, None]
    dust_wool = np.array([76.0, 68.0, 58.0], dtype=np.float32)
    arr = arr * (1.0 - wear_amt) + dust_wool * wear_amt
    # Darkened dust shadow along extreme carpet outer edges
    ex = np.minimum(xx / W, 1.0 - xx / W)
    ey = np.minimum(yy / H, 1.0 - yy / H)
    edge_d = np.minimum(ex, ey)
    edge_grime = np.clip(1.0 - edge_d / 0.045, 0.0, 1.0)[:, :, None]
    arr *= (1.0 - 0.32 * edge_grime)
    # Thread-level knot modulation
    arr = arr + (knot_relief[:, :, None] - 0.5) * 14.0 + (fine_slub[:, :, None] - 0.5) * 10.0 + rng.normal(0.0, 3.2, (H, W, 1))
    col_out = Image.fromarray(np.clip(arr, 14, 152).astype(np.uint8))

    # Height / Normal / ORM maps
    h_f = np.clip(0.45 + (knot_relief - 0.5) * 0.34 + (fine_slub - 0.5) * 0.18 - wear_amt[:, :, 0] * 0.22, 0.0, 1.0).astype(np.float32)
    h_s = np.asarray(Image.fromarray((h_f * 255).astype(np.uint8)).resize(norm_size, Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    norm_out = Image.fromarray(height_to_normal_dx(h_s, strength=3.4))
    ao_s = np.clip((0.76 + h_s * 0.22) * 255, 0, 255).astype(np.uint8)
    rg_s = np.clip((0.94 - h_s * 0.05) * 255, 0, 255).astype(np.uint8)
    orm_out = Image.fromarray(np.stack([ao_s, rg_s, np.zeros_like(ao_s)], axis=-1))
    return col_out, orm_out, norm_out


def generate_carpets_r10():
    """R10 Aged Normandy Woven Tapestry Carpets (1F Runner & 2F Sapphire Office Carpet)."""
    ochre = (114, 98, 72)
    ochre_dim = (88, 76, 56)
    claret = (60, 37, 37)
    claret_hi = (72, 44, 43)
    indigo = (35, 42, 52)
    indigo_hi = (44, 52, 64)
    cord_dark = (28, 23, 20)

    # --- 1) 1F Entry Runner Carpet (512 x 1024) ---
    W, H = 512, 1024
    img = Image.new("RGB", (W, H), cord_dark)
    d = ImageDraw.Draw(img)
    # Woven selvedge outer trim + double antique border + woven rune guards!
    d.rectangle((8, 8, W - 8, H - 8), fill=claret, outline=ochre_dim, width=5)
    d.rectangle((24, 24, W - 24, H - 24), fill=indigo, outline=ochre, width=4)
    d.rectangle((62, 62, W - 62, H - 62), fill=claret, outline=ochre_dim, width=4)
    d.rectangle((74, 74, W - 74, H - 74), outline=ochre, width=2)

    # Subtle woven GLYPH_DEFS runes running along left & right navy border channels!
    for idx_r, by in enumerate(range(100, H - 90, 56)):
        draw_rune_2d((d,), (idx_r * 3) % 32, 43, by, 10, 14, 3.0, 2.0, 1.5, (ochre,))
        draw_rune_2d((d,), (idx_r * 3 + 11) % 32, W - 43, by, 10, 14, 3.0, 2.0, 1.5, (ochre,))
    for idx_r, bx in enumerate(range(108, W - 96, 56)):
        draw_rune_2d((d,), (idx_r * 5) % 32, bx, 43, 10, 12, 2.8, 1.8, 1.4, (ochre,))
        draw_rune_2d((d,), (idx_r * 5 + 7) % 32, bx, H - 43, 10, 12, 2.8, 1.8, 1.4, (ochre,))

    # 3 aged woven lozenge medallions with arcane rosettes inside
    cx = W // 2
    for mi, cy in enumerate((234, 512, 790)):
        poly = [(cx, cy - 108), (cx + 124, cy), (cx, cy + 108), (cx - 124, cy)]
        d.polygon(poly, fill=indigo, outline=ochre)
        d.line(poly + [poly[0]], fill=ochre, width=4)
        poly2 = [(cx, cy - 78), (cx + 90, cy), (cx, cy + 78), (cx - 90, cy)]
        d.polygon(poly2, fill=claret_hi, outline=ochre_dim)
        d.line(poly2 + [poly2[0]], fill=ochre_dim, width=3)
        draw_mini_rosette((d,), cx, cy, 42, mi, 3.0, (ochre,))
        draw_rune_2d((d,), mi * 7 + 6, cx, cy, 16, 18, 3.2, 2.0, 1.8, (ochre_dim,))

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # Heavy organic foot-traffic fade lane down center of hallway runner!
    tread_runner = np.exp(-(((xx / W - 0.5) / 0.26) ** 2)) * (0.65 + 0.35 * np.exp(-(((yy / H - 0.5) / 0.45) ** 2)))
    c_out, o_out, n_out = _apply_wool_loom_aging(img, tread_runner, seed=10201, norm_size=(256, 512))
    c_out.save(TEX_DIR / "T_MagicCarpet_Runner_Color.png")
    o_out.save(TEX_DIR / "T_MagicCarpet_Runner_ORM.png")
    n_out.save(TEX_DIR / "T_MagicCarpet_Runner_Normal.png")

    # --- 2) 2F Archmage Executive Office & Salon Woven Tapestry Carpet (1024 x 1024) ---
    N = 1024
    simg = Image.new("RGB", (N, N), cord_dark)
    sd = ImageDraw.Draw(simg)
    sd.rectangle((12, 12, N - 12, N - 12), fill=claret, outline=ochre_dim, width=7)
    sd.rectangle((42, 42, N - 42, N - 42), fill=indigo, outline=ochre, width=5)
    sd.rectangle((106, 106, N - 106, N - 106), fill=indigo_hi, outline=ochre_dim, width=4)
    sd.rectangle((132, 132, N - 132, N - 132), fill=indigo, outline=ochre, width=4)

    # Woven Arcane Rune frieze running completely around the outer carpet border!
    for k, pos in enumerate(range(140, N - 120, 58)):
        draw_rune_2d((sd,), k % 32, pos, 74, 13, 18, 3.6, 2.2, 1.8, (ochre,))
        draw_rune_2d((sd,), (k + 16) % 32, pos, N - 74, 13, 18, 3.6, 2.2, 1.8, (ochre,))
        draw_rune_2d((sd,), (k + 8) % 32, 74, pos, 13, 18, 3.6, 2.2, 1.8, (ochre,))
        draw_rune_2d((sd,), (k + 24) % 32, N - 74, pos, 13, 18, 3.6, 2.2, 1.8, (ochre,))

    # 4 ornate corner tapestry medallions with subtle runes
    for ci, (kx, ky) in enumerate(((226, 226), (N - 226, 226), (226, N - 226), (N - 226, N - 226))):
        sd.ellipse((kx - 58, ky - 58, kx + 58, ky + 58), fill=claret, outline=ochre, width=4)
        draw_mini_rosette((sd,), kx, ky, 44, ci, 3.0, (ochre_dim,))

    # Central faded woven celestial compass medallion (muted, calm contrast!)
    cc = N // 2
    pts = []
    for i in range(16):
        a = math.radians(i * 22.5 - 90)
        rr = 248 if i % 2 == 0 else 138
        pts.append((cc + int(rr * math.cos(a)), cc + int(rr * math.sin(a))))
    sd.polygon(pts, fill=indigo_hi, outline=ochre_dim)
    sd.line(pts + [pts[0]], fill=ochre, width=4)
    sd.ellipse((cc - 118, cc - 118, cc + 118, cc + 118), fill=claret, outline=ochre, width=5)
    sd.ellipse((cc - 68, cc - 68, cc + 68, cc + 68), fill=indigo, outline=ochre_dim, width=4)
    draw_mini_rosette((sd,), cc, cc, 52, 0, 3.5, (ochre,))

    yy2, xx2 = np.mgrid[0:N, 0:N].astype(np.float32) / N
    # Worn foot-traffic patina around salon walking path (center ring + stair entry south side!)
    d_ctr = np.hypot(xx2 - 0.5, yy2 - 0.5)
    tread_sap = np.exp(-(((d_ctr - 0.24) / 0.16) ** 2)) * 0.72 + np.exp(-(((xx2 - 0.65) ** 2 + (yy2 - 0.80) ** 2) / 0.08)) * 0.55
    sc_out, so_out, sn_out = _apply_wool_loom_aging(simg, np.clip(tread_sap, 0.0, 1.0), seed=10202, norm_size=(512, 512))
    sc_out.save(TEX_DIR / "T_MagicCarpet_Sapphire_Color.png")
    so_out.save(TEX_DIR / "T_MagicCarpet_Sapphire_ORM.png")
    sn_out.save(TEX_DIR / "T_MagicCarpet_Sapphire_Normal.png")
    print("Saved R10 woven Normandy T_MagicCarpet_{Runner,Sapphire}_{Color,ORM,Normal}")


# ==============================================================================
# 3. SCHOLAR'S LIVED-IN LEATHER DESK BLOTTER (Ink Stains, Elbow Patina, Runes)
# ==============================================================================

def generate_desk_blotter_r10():
    """1024x512 lived-in aged dark-olive scholar's calfskin desk blotter with ink stains & worn corner runes."""
    W, H = 1024, 512
    img = Image.new("RGB", (W, H), (31, 39, 34))
    h_im = Image.new("L", (W, H), 128)
    r_im = Image.new("L", (W, H), 192)  # ~0.75 matte outer leather
    m_im = Image.new("L", (W, H), 2)
    dc, dh, dr, dm = ImageDraw.Draw(img), ImageDraw.Draw(h_im), ImageDraw.Draw(r_im), ImageDraw.Draw(m_im)
    gold = (118, 102, 74)
    gold_dim = (88, 76, 56)

    # Double antique blind-tooled & tarnished-bronze perimeter border
    for pad, lw, col in ((16, 5, gold), (28, 2, gold_dim), (38, 2, gold)):
        box = (pad, pad, W - pad, H - pad)
        dc.rectangle(box, outline=col, width=lw)
        dh.rectangle(box, outline=218, width=lw + 2)
        dr.rectangle(box, outline=138, width=lw)
        dm.rectangle(box, outline=128, width=lw)

    # Subtle antique-bronze GLYPH_DEFS corner sigils inside framed corner medallions!
    for ci, (cx_c, cy_c) in enumerate(((74, 74), (W - 74, 74), (74, H - 74), (W - 74, H - 74))):
        dc.ellipse((cx_c - 30, cy_c - 30, cx_c + 30, cy_c + 30), outline=gold_dim, width=2)
        dh.ellipse((cx_c - 30, cy_c - 30, cx_c + 30, cy_c + 30), outline=212, width=3)
        draw_rune_2d((dc, dh, dr, dm), ci * 6 + 3, cx_c, cy_c, 15, 18, 3.2, 2.0, 1.5, (gold, 224, 134, 125))

    rng = np.random.default_rng(10301)
    # Fine quill-nib scratches & leather wear marks across the center writing area
    for _ in range(95):
        x0 = rng.uniform(140, W - 140)
        y0 = rng.uniform(80, H - 80)
        ang = rng.uniform(-0.8, 0.8)
        ln = rng.uniform(16, 78)
        x1, y1 = x0 + math.cos(ang) * ln, y0 + math.sin(ang) * ln
        dc.line([(x0, y0), (x1, y1)], fill=(44, 50, 42), width=1)
        dh.line([(x0, y0), (x1, y1)], fill=104, width=1)

    arr_c = np.asarray(img, dtype=np.float32)
    arr_h = np.asarray(h_im, dtype=np.float32)
    arr_r = np.asarray(r_im, dtype=np.float32)
    arr_m = np.asarray(m_im, dtype=np.float32)

    pebble = _fbm_2d(H, W, [(64, 0.5), (140, 0.5)], seed=10302) - 0.5
    mottle = _fbm_2d(H, W, [(6, 0.5), (16, 0.3), (36, 0.2)], seed=10303)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    # Worn wrist/elbow burnished patina in center-bottom writing zone (warmer olive-umber + smoother satin roughness!)
    d_write = np.sqrt(((xx / W - 0.48) * 1.45) ** 2 + ((yy / H - 0.58) * 1.75) ** 2)
    patina = np.clip(1.0 - d_write, 0.0, 1.0) ** 1.4

    # Dark sepia ink drips & rings near inkwell side (ExecDesk rotated 180 -> inkwell near corner!)
    ink_mask = np.zeros((H, W), dtype=np.float32)
    for ix_f, iy_f, ir_f, strength in (
        (0.82, 0.72, 0.042, 0.68), (0.79, 0.65, 0.018, 0.58), (0.85, 0.67, 0.014, 0.52),
        (0.18, 0.30, 0.030, 0.45), (0.56, 0.48, 0.012, 0.38),
    ):
        dist = np.sqrt(((xx / W - ix_f) * 2.0) ** 2 + (yy / H - iy_f) ** 2)
        ink_mask = np.maximum(ink_mask, np.exp(-((dist / ir_f) ** 2) * 2.2) * strength)

    # Flake worn gold tooling organically
    is_foil = arr_m > 60
    flake = is_foil & (mottle < 0.44)
    arr_c[flake] = arr_c[flake] * 0.52 + np.array([34, 40, 35], dtype=np.float32) * 0.48
    arr_m[flake] = 10.0

    # Combine leather grain, mottling, burnished wrist warmth & sepia ink stains
    arr_c = arr_c * (0.78 + 0.30 * mottle)[:, :, None]
    arr_c += patina[:, :, None] * np.array([9.0, 8.0, 4.5], dtype=np.float32)
    arr_c = arr_c * (1.0 - ink_mask[:, :, None]) + np.array([15.0, 14.0, 13.0], dtype=np.float32) * ink_mask[:, :, None]
    arr_c = np.clip(arr_c + pebble[:, :, None] * 14.0, 10, 165).astype(np.uint8)

    ao_arr = np.clip((0.84 + pebble * 0.14 - ink_mask * 0.10) * 255, 0, 255).astype(np.uint8)
    r_arr = np.clip(arr_r - patina * 36.0 - ink_mask * 26.0 + (mottle - 0.5) * 22.0 + pebble * 22.0, 118, 232).astype(np.uint8)
    m_arr = np.clip(arr_m, 0, 140).astype(np.uint8)

    Image.fromarray(arr_c).save(TEX_DIR / "T_MagicDeskBlotter_Green_Color.png")
    Image.fromarray(np.stack([ao_arr, r_arr, m_arr], axis=-1)).save(TEX_DIR / "T_MagicDeskBlotter_Green_ORM.png")
    h_arr = np.clip(arr_h / 255.0 + pebble * 0.14, 0.0, 1.0).astype(np.float32)
    Image.fromarray(height_to_normal_dx(h_arr, strength=3.4)).save(TEX_DIR / "T_MagicDeskBlotter_Green_Normal.png")
    print("Saved R10 lived-in T_MagicDeskBlotter_Green_{Color,ORM,Normal}")


# ==============================================================================
# 4. MUSEUM-GRADE 17TH-C. 24-RUNE ARCANE ASTROLABE STAR CHART (3-MAP PBR!)
# ==============================================================================

def generate_star_chart_r10():
    """1024x1024 antique folded parchment Arcane Astrolabe & 24-Rune Cosmology Chart + ORM & Normal."""
    N = 1024
    img = Image.new("RGB", (N, N), (156, 138, 108))
    h_im = Image.new("L", (N, N), 128)
    d = ImageDraw.Draw(img)
    dh = ImageDraw.Draw(h_im)

    ink = (48, 36, 26)
    ink_mid = (84, 66, 48)
    ochre_ink = (128, 96, 48)
    slate_ink = (50, 60, 74)
    cx, cy = N // 2, N // 2

    # Double engraved cartography frame with degree graduation ticks
    d.rectangle((26, 26, N - 26, N - 26), outline=ink, width=7)
    d.rectangle((44, 44, N - 44, N - 44), outline=ochre_ink, width=3)
    d.rectangle((56, 56, N - 56, N - 56), outline=ink_mid, width=2)
    for t in range(56, N - 56, 24):
        d.line([(t, 44), (t, 56)], fill=ink, width=2)
        d.line([(t, N - 56), (t, N - 44)], fill=ink, width=2)
        d.line([(44, t), (56, t)], fill=ink, width=2)
        d.line([(N - 56, t), (N - 44, t)], fill=ink, width=2)

    # Concentric astrolabe rings & zodiac rune annulus (r = 322..386)
    for rad, lw, col in ((392, 5, ink), (380, 2, ochre_ink), (316, 4, ink), (304, 2, ochre_ink),
                         (236, 3, slate_ink), (162, 2, ink_mid), (84, 3, ochre_ink)):
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=col, width=lw)

    # 24 authentic GLYPH_DEFS runes arranged radially around the zodiac ring!
    for i in range(24):
        ang = math.radians(i * 15.0 - 90.0)
        # Sector divider hairlines
        a_sep = math.radians(i * 15.0 + 7.5 - 90.0)
        d.line([(cx + 316 * math.cos(a_sep), cy + 316 * math.sin(a_sep)),
                (cx + 380 * math.cos(a_sep), cy + 380 * math.sin(a_sep))], fill=ink_mid, width=2)
        rx = cx + 348 * math.cos(ang)
        ry = cy + 348 * math.sin(ang)
        draw_rune_2d((d,), i, rx, ry, 13, 18, 3.2, 1.8, 1.5, (ink,), rot_deg=i * 15.0)

    # 12 Celestial house rays + tilted ecliptic ellipse + inscribed sacred hexagram
    for i in range(12):
        a = math.radians(i * 30)
        d.line([(cx + 84 * math.cos(a), cy + 84 * math.sin(a)),
                (cx + 304 * math.cos(a), cy + 304 * math.sin(a))], fill=ink_mid, width=2)
    for off in (-90, 90):
        tri = [(cx + 236 * math.cos(math.radians(off + k * 120)),
                cy + 236 * math.sin(math.radians(off + k * 120))) for k in range(3)]
        d.line(tri + [tri[0]], fill=ochre_ink, width=3)
    d.ellipse((cx - 240, cy - 188, cx + 276, cy + 252), outline=slate_ink, width=3)

    # Curated constellation arcs inside r < 290 (never messy random spaghetti!)
    rng = np.random.default_rng(10401)
    for ci in range(6):
        base_a = math.radians(ci * 60 + 18)
        pts_c = []
        for si in range(4):
            a = base_a + math.radians(si * 12 - 16)
            rr = 115 + si * 42 + rng.uniform(-14, 14)
            pts_c.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.line(pts_c, fill=slate_ink, width=2)
        for px, py in pts_c:
            r_s = 5
            d.ellipse((px - r_s, py - r_s, px + r_s, py + r_s), fill=ink, outline=ochre_ink)

    # Center solar compass rose
    draw_mini_rosette((d,), cx, cy, 62, 0, 3.0, (ink,))

    # 4 corner wind-rose medallions + sepia Latin marginalia lines
    for ci, (kx, ky) in enumerate(((124, 124), (N - 124, 124), (124, N - 124), (N - 124, N - 124))):
        draw_mini_rosette((d,), kx, ky, 44, ci, 2.5, (ink_mid,))
        draw_rune_2d((d,), ci + 24, kx, ky, 13, 16, 2.6, 1.6, 1.4, (ochre_ink,))

    # Subtle paper fold creases (vertical center + horizontal center + slight diagonal) baked into Normal!
    dh.line([(cx, 0), (cx, N)], fill=92, width=10)
    dh.line([(0, cy), (N, cy)], fill=96, width=10)
    dh.line([(cx + 3, 0), (cx + 3, N)], fill=158, width=4)
    dh.line([(0, cy + 3), (N, cy + 3)], fill=156, width=4)
    d.line([(cx, 26), (cx, N - 26)], fill=(116, 98, 74), width=3)
    d.line([(26, cy), (N - 26, cy)], fill=(118, 100, 76), width=3)

    # Heavy parchment foxing, edge vignette, damp water-rings & paper fiber grain!
    arr = np.asarray(img, dtype=np.float32)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
    mottle = _fbm_2d(N, N, [(5, 0.48), (14, 0.32), (38, 0.20)], seed=10402)
    paper = _fbm_2d(N, N, [(48, 0.5), (120, 0.5)], seed=10403) - 0.5
    edge_d = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2) * 1.48
    vig = np.clip(1.0 - np.maximum(0.0, edge_d - 0.42) * 0.90, 0.34, 1.0)
    arr = arr * vig[:, :, None] * (0.80 + 0.28 * mottle)[:, :, None]

    for _ in range(14):
        sx, sy = rng.uniform(0.08, 0.92), rng.uniform(0.08, 0.92)
        sr = rng.uniform(0.06, 0.20)
        dist = np.hypot(xx - sx, yy - sy)
        blotch = np.exp(-((dist / sr) ** 2) * 2.2) * rng.uniform(0.16, 0.38)
        ring = np.exp(-(((dist - sr * 0.85) / (sr * 0.14)) ** 2)) * 0.16
        arr = arr * (1.0 - (blotch + ring)[:, :, None]) + np.array([76.0, 60.0, 42.0]) * (blotch + ring)[:, :, None]

    arr = np.clip(arr + paper[:, :, None] * 16.0, 18, 188).astype(np.uint8)
    Image.fromarray(arr).save(TEX_DIR / "T_MagicRuin_StarChart_Color.png")

    h_f = np.clip(np.asarray(h_im.filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32) / 255.0 + paper * 0.16, 0.0, 1.0)
    h_512 = np.asarray(Image.fromarray((h_f * 255).astype(np.uint8)).resize((512, 512), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    Image.fromarray(height_to_normal_dx(h_512, strength=2.6)).save(TEX_DIR / "T_MagicRuin_StarChart_Normal.png")
    ao_512 = np.clip((0.84 + (h_512 - 0.5) * 0.24) * 255, 0, 255).astype(np.uint8)
    rg_512 = np.clip((0.91 - (mottle[::2, ::2] - 0.5) * 0.08) * 255, 0, 255).astype(np.uint8)
    Image.fromarray(np.stack([ao_512, rg_512, np.zeros_like(ao_512)], axis=-1)).save(TEX_DIR / "T_MagicRuin_StarChart_ORM.png")
    print("Saved R10 museum-grade T_MagicRuin_StarChart_{Color,ORM,Normal}")


# ==============================================================================
# 5. AGED CLARET BROCADE WOOL-VELVET (Calmer, Deeper Upholstery Depth!)
# ==============================================================================

def generate_velvet_crimson_r10():
    """512x512 muted antique claret-oxblood brocade wool-velvet PBR (zero bright flat red!)."""
    N = 512
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    u = xx / N * math.tau
    v = yy / N * math.tau

    # Subtle woven diamond damask brocade pattern (low contrast, authentic antique parlor chair fabric!)
    damask = 0.5 + 0.5 * np.cos(u * 4.0) * np.cos(v * 4.0)
    damask = np.power(damask, 1.6) * 0.35 + 0.65 * (0.5 + 0.5 * np.sin((u + v) * 2.0) * np.sin((u - v) * 2.0))
    nap = _fbm_2d(N, N, [(4, 0.50), (10, 0.30), (24, 0.20)], seed=10501)
    pile = _fbm_2d(N, N, [(64, 0.55), (128, 0.45)], seed=10502) - 0.5
    twill = (np.sin(xx * 1.55 + yy * 1.55) * 0.5 + np.cos(xx * 1.55 - yy * 1.55) * 0.35) * 0.12

    # Deep muted Normandy oxblood-claret (luma calm ~36..56, low saturation!)
    shade = 0.72 + 0.20 * nap + 0.12 * damask + twill * 0.45 + pile * 0.12
    r = np.clip(56.0 * shade, 18, 78)
    g = np.clip(27.0 * shade, 11, 44)
    b = np.clip(28.0 * shade, 11, 46)
    Image.fromarray(np.stack([r, g, b], axis=-1).astype(np.uint8)).save(TEX_DIR / "T_MagicVelvet_Crimson_Color.png")

    ao = np.clip((0.78 + 0.14 * nap + 0.06 * damask) * 255, 0, 255).astype(np.uint8)
    rough = np.clip((0.93 - 0.08 * damask - 0.06 * nap) * 255, 0, 255).astype(np.uint8)
    Image.fromarray(np.stack([ao, rough, np.zeros((N, N), dtype=np.uint8)], axis=-1)).save(TEX_DIR / "T_MagicVelvet_Crimson_ORM.png")

    h_f = np.clip(0.5 + (damask - 0.5) * 0.16 + (nap - 0.5) * 0.14 + twill * 0.12 + pile * 0.14, 0.0, 1.0).astype(np.float32)
    Image.fromarray(height_to_normal_dx(h_f, strength=2.6)).save(TEX_DIR / "T_MagicVelvet_Crimson_Normal.png")
    print("Saved R10 brocade T_MagicVelvet_Crimson_{Color,ORM,Normal}")


# ==============================================================================
# 6. CALMED WEATHERED TRADE SIGN (Matches Village Blacksmith/Gunshop Cohesion!)
# ==============================================================================

def generate_trade_sign_r10():
    """Calm weathered Normandy oak Magic Shop trade sign (subdued slate-teal crystal & antique gold)."""
    sys.path.insert(0, str(PROJECT / "Tools/WorldGeneration/VillageBlacksmith/ForgeR2"))
    from weather_wood import grain, n

    S = 2 * n
    canvas = Image.new("RGB", (S, S), (0, 0, 0))
    d = ImageDraw.Draw(canvas)

    def p(x, y):
        return (round(x * S / 100.0), round(y * S / 100.0))

    shield = [
        p(4, 5), p(96, 5), p(96, 76),
        p(88, 84), p(74, 91), p(50, 96),
        p(26, 91), p(12, 84), p(4, 76),
    ]
    d.polygon(shield, fill="#222b44")
    d.line(shield + [shield[0]], fill="#b49250", width=round(1.9 * S / 100.0), joint="curve")

    inner = [
        p(9, 10), p(91, 10), p(91, 73),
        p(82, 81), p(69, 87), p(50, 91),
        p(31, 87), p(18, 81), p(9, 73),
    ]
    d.line(inner + [inner[0]], fill="#947640", width=round(0.8 * S / 100.0), joint="curve")

    # Subdued antique-ochre crescent moon
    d.ellipse((p(20, 17)[0], p(20, 17)[1], p(68, 65)[0], p(68, 65)[1]), fill="#be9d58")
    d.ellipse((p(30, 19)[0], p(30, 19)[1], p(72, 61)[0], p(72, 61)[1]), fill="#222b44")

    # Diagonal oak & tarnished-brass staff
    d.line([p(24, 80), p(74, 24)], fill="#7d532d", width=round(4.6 * S / 100.0))
    d.line([p(24, 80), p(74, 24)], fill="#b69250", width=round(1.6 * S / 100.0))

    # Calmed slate-teal crystal diamond head (zero cartoon sky-blue!)
    c_pts = [p(76, 14), p(85, 24), p(75, 34), p(66, 24)]
    d.polygon(c_pts, fill="#58828e", outline="#c2a460")

    def star4(cx, cy, r_out, r_in, fill):
        pts = []
        for i in range(8):
            a = math.radians(i * 45)
            rr = r_out if i % 2 == 0 else r_in
            pts.append(p(cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(pts, fill=fill)

    star4(58, 38, 10.2, 3.0, "#c8aa62")
    star4(32, 46, 5.0, 1.5, "#b49654")
    star4(78, 56, 5.8, 1.8, "#b49654")

    # Tea-stained open grimoire at lower center
    book_l = [p(38, 66), p(56, 70), p(56, 84), p(36, 80)]
    book_r = [p(56, 70), p(74, 66), p(76, 80), p(56, 84)]
    d.polygon(book_l, fill="#b9a47e", outline="#9c7b42")
    d.polygon(book_r, fill="#ad9872", outline="#9c7b42")
    d.line([p(56, 70), p(56, 84)], fill="#664626", width=round(1.2 * S / 100.0))

    paint = np.asarray(canvas.resize((n, n), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    faces = [grain(side, paint)[0] for side in (0, 1)]
    out_img = Image.fromarray(np.concatenate(faces, axis=1))
    out_img.save(TEX_DIR / "T_MagicShopSign_Color.png")
    print(f"Saved R10 calmed T_MagicShopSign_Color.png ({out_img.size})")


if __name__ == "__main__":
    generate_books16_atlas()
    generate_carpets_r10()
    generate_desk_blotter_r10()
    generate_star_chart_r10()
    generate_velvet_crimson_r10()
    generate_trade_sign_r10()
