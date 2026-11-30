"""Author textures for HillsVillageMagicShop:
1. 10 custom titled magic book cover/spine/back/page atlas (2048x2048 BaseColor, 1024x1024 ORM & Normal)
2. Weathered double-sided trade sign (T_MagicShopSign_Color.png) using VillageBlacksmith/ForgeR2 weather_wood
3. Luxury herringbone walnut floor PBR maps (1024x1024 Color, ORM, Normal)
4. Arcane stained glass texture (512x512 Color)
5. Celestial astrolabe circular carpet texture (1024x1024 Color)
"""
from pathlib import Path
import math
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
TEX_DIR = PROJECT / "SourceAssets/HillsVillageMagicShop/Textures"
TEX_DIR.mkdir(parents=True, exist_ok=True)

# R5 Aged 17th-century antique leather palette (desaturated, low-contrast, weathered realism!)
# (id, zh_title, latin_sub, base_rgb, accent_rgb, gold_rgb, emblem)
BOOKS = [
    (1,  "以太星轨论", "AETHERIS ORBITS",    (38, 40, 48),   (49, 52, 62),   (148, 132, 96),  "orrery"),
    (2,  "元素炼金典", "ELEMENTAL ALCHEMY",  (38, 46, 39),   (50, 60, 50),   (146, 132, 96),  "alchemy"),
    (3,  "圣光祈祷录", "CANTICLES OF LIGHT", (62, 37, 36),   (78, 47, 45),   (152, 135, 98),  "sunburst"),
    (4,  "永冻霜咏集", "GLACIAL CANTOS",     (41, 49, 55),   (53, 63, 70),   (142, 146, 144), "snowflake"),
    (5,  "炽焰符文谱", "PYROMANCER CODEX",   (64, 42, 33),   (81, 54, 41),   (148, 128, 92),  "flame"),
    (6,  "风暴导魔学", "TEMPEST CONDUITS",   (49, 41, 52),   (63, 52, 66),   (144, 134, 122), "bolt"),
    (7,  "秘境位面志", "PLANAR ATLAS",       (38, 48, 47),   (50, 62, 60),   (144, 130, 96),  "portal"),
    (8,  "星象占验书", "ZODIAC MAGICA",      (37, 35, 34),   (49, 46, 44),   (148, 132, 94),  "zodiac"),
    (9,  "古木附魔卷", "SYLVAN RUNES",       (55, 45, 35),   (70, 58, 44),   (146, 130, 96),  "leaf"),
    (10, "秘法构装纪", "ARCANE CONSTRUCTS",  (56, 39, 41),   (70, 50, 52),   (146, 128, 96),  "gear"),
]


def load_font(candidates, size):
    for p in candidates:
        fp = Path(p)
        if fp.exists():
            return ImageFont.truetype(str(fp), size)
    return ImageFont.load_default()


ZH_FONTS = [
    r"C:\Windows\Fonts\STZHONGS.TTF",
    r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simkai.ttf",
]
ZH_SERIF_FONTS = [
    r"C:\Windows\Fonts\STXINGKA.TTF",
    r"C:\Windows\Fonts\simkai.ttf",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]
LATIN_FONTS = [
    r"C:\Windows\Fonts\georgiab.ttf",
    r"C:\Windows\Fonts\timesbd.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
]


def draw_emblem(draw, kind, cx, cy, r, gold, accent, height_draw=None):
    def line(pts, w=4):
        draw.line(pts, fill=gold, width=w, joint="curve")
        if height_draw:
            height_draw.line(pts, fill=230, width=w + 2, joint="curve")

    def ellipse(box, w=4, fill=None):
        draw.ellipse(box, fill=fill, outline=gold, width=w)
        if height_draw:
            height_draw.ellipse(box, fill=None, outline=230, width=w + 2)

    if kind == "orrery":
        ellipse((cx - r, cy - r, cx + r, cy + r), 4)
        ellipse((cx - int(r * 0.72), cy - int(r * 0.36), cx + int(r * 0.72), cy + int(r * 0.36)), 3)
        ellipse((cx - int(r * 0.36), cy - int(r * 0.72), cx + int(r * 0.36), cy + int(r * 0.72)), 3)
        ellipse((cx - 10, cy - 10, cx + 10, cy + 10), 2, fill=gold)
        for a in (30, 150, 270):
            rad = math.radians(a)
            px, py = cx + int(r * 0.72 * math.cos(rad)), cy + int(r * 0.72 * math.sin(rad))
            ellipse((px - 5, py - 5, px + 5, py + 5), 2, fill=gold)
    elif kind == "alchemy":
        pts = [(cx, cy - r), (cx + int(r * 0.88), cy + int(r * 0.65)), (cx - int(r * 0.88), cy + int(r * 0.65)), (cx, cy - r)]
        line(pts, 4)
        ellipse((cx - int(r * 0.42), cy - int(r * 0.25), cx + int(r * 0.42), cy + int(r * 0.59)), 3)
        line([(cx - r, cy + int(r * 0.12)), (cx + r, cy + int(r * 0.12))], 3)
    elif kind == "sunburst":
        ellipse((cx - int(r * 0.42), cy - int(r * 0.42), cx + int(r * 0.42), cy + int(r * 0.42)), 4, fill=accent)
        for i in range(12):
            a = math.radians(i * 30)
            r0 = int(r * 0.52)
            r1 = r if i % 2 == 0 else int(r * 0.78)
            line([(cx + int(r0 * math.cos(a)), cy + int(r0 * math.sin(a))),
                  (cx + int(r1 * math.cos(a)), cy + int(r1 * math.sin(a)))], 4 if i % 2 == 0 else 2)
    elif kind == "snowflake":
        for i in range(6):
            a = math.radians(i * 60)
            x1, y1 = cx + int(r * math.cos(a)), cy + int(r * math.sin(a))
            line([(cx, cy), (x1, y1)], 4)
            mx, my = cx + int(r * 0.62 * math.cos(a)), cy + int(r * 0.62 * math.sin(a))
            for da in (-45, 45):
                ba = math.radians(i * 60 + da)
                line([(mx, my), (mx + int(r * 0.28 * math.cos(ba)), my + int(r * 0.28 * math.sin(ba)))], 3)
        ellipse((cx - 8, cy - 8, cx + 8, cy + 8), 2, fill=gold)
    elif kind == "flame":
        outer = [(cx, cy - r), (cx + int(r * 0.55), cy - int(r * 0.1)), (cx + int(r * 0.45), cy + int(r * 0.68)),
                 (cx, cy + r), (cx - int(r * 0.45), cy + int(r * 0.68)), (cx - int(r * 0.55), cy - int(r * 0.1)), (cx, cy - r)]
        line(outer, 4)
        inner = [(cx, cy - int(r * 0.48)), (cx + int(r * 0.28), cy + int(r * 0.15)),
                 (cx, cy + int(r * 0.62)), (cx - int(r * 0.28), cy + int(r * 0.15)), (cx, cy - int(r * 0.48))]
        line(inner, 3)
        ellipse((cx - r, cy - r, cx + r, cy + r), 2)
    elif kind == "bolt":
        ellipse((cx - r, cy - r, cx + r, cy + r), 3)
        bolt = [(cx + int(r * 0.2), cy - int(r * 0.85)), (cx - int(r * 0.35), cy + int(r * 0.05)),
                (cx + int(r * 0.08), cy + int(r * 0.05)), (cx - int(r * 0.25), cy + int(r * 0.85)),
                (cx + int(r * 0.42), cy - int(r * 0.12)), (cx - int(r * 0.02), cy - int(r * 0.12)),
                (cx + int(r * 0.2), cy - int(r * 0.85))]
        draw.polygon(bolt, fill=gold)
        if height_draw:
            height_draw.polygon(bolt, fill=235)
    elif kind == "portal":
        for s in (1.0, 0.72, 0.45):
            rr = int(r * s)
            diamond = [(cx, cy - rr), (cx + rr, cy), (cx, cy + rr), (cx - rr, cy), (cx, cy - rr)]
            line(diamond, 4 if s == 1.0 else 3)
        ellipse((cx - 9, cy - 9, cx + 9, cy + 9), 2, fill=gold)
    elif kind == "zodiac":
        ellipse((cx - r, cy - r, cx + r, cy + r), 4)
        ellipse((cx - int(r * 0.72), cy - int(r * 0.72), cx + int(r * 0.72), cy + int(r * 0.72)), 3)
        for i in range(8):
            a = math.radians(i * 45)
            line([(cx + int(r * 0.72 * math.cos(a)), cy + int(r * 0.72 * math.sin(a))),
                  (cx + int(r * math.cos(a)), cy + int(r * math.sin(a)))], 3)
        star = []
        for i in range(9):
            a = math.radians(i * 45 - 90)
            rr = int(r * (0.64 if i % 2 == 0 else 0.26))
            star.append((cx + int(rr * math.cos(a)), cy + int(rr * math.sin(a))))
        line(star, 3)
    elif kind == "leaf":
        leaf = [(cx, cy - r), (cx + int(r * 0.65), cy - int(r * 0.15)), (cx + int(r * 0.42), cy + int(r * 0.65)),
                (cx, cy + r), (cx - int(r * 0.42), cy + int(r * 0.65)), (cx - int(r * 0.65), cy - int(r * 0.15)), (cx, cy - r)]
        line(leaf, 4)
        line([(cx, cy - int(r * 0.85)), (cx, cy + r)], 3)
        for dy in (-0.3, 0.1, 0.45):
            y = cy + int(r * dy)
            line([(cx, y), (cx + int(r * 0.38), y - int(r * 0.18))], 2)
            line([(cx, y), (cx - int(r * 0.38), y - int(r * 0.18))], 2)
    elif kind == "gear":
        ellipse((cx - int(r * 0.76), cy - int(r * 0.76), cx + int(r * 0.76), cy + int(r * 0.76)), 4)
        ellipse((cx - int(r * 0.34), cy - int(r * 0.34), cx + int(r * 0.34), cy + int(r * 0.34)), 4)
        for i in range(8):
            a = math.radians(i * 45)
            line([(cx + int(r * 0.76 * math.cos(a)), cy + int(r * 0.76 * math.sin(a))),
                  (cx + int(r * 1.02 * math.cos(a)), cy + int(r * 1.02 * math.sin(a)))], 7)
            line([(cx + int(r * 0.34 * math.cos(a)), cy + int(r * 0.34 * math.sin(a))),
                  (cx + int(r * 0.76 * math.cos(a)), cy + int(r * 0.76 * math.sin(a)))], 3)


def height_to_normal_dx(height_f, strength=2.2):
    """Convert float [0,1] heightmap to DirectX Normal map (Y-down green channel for UE)."""
    gy, gx = np.gradient(height_f)
    nx = -gx * strength
    ny = gy * strength  # DX green flipped vs OpenGL
    nz = np.ones_like(height_f)
    mag = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    r = np.clip((nx / mag * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    g = np.clip((ny / mag * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    b = np.clip((nz / mag * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    return np.stack([r, g, b], axis=-1)


def generate_books_atlas():
    W, H = 2048, 2048
    cell_w, cell_h = 1024, 409  # 2 cols x 5 rows (row 4 uses 412 px to fill 2048)
    color = Image.new("RGB", (W, H), (30, 24, 20))
    height = Image.new("L", (W, H), 128)
    rough = Image.new("L", (W, H), 216)  # ~0.85 aged matte worn leather
    metal = Image.new("L", (W, H), 2)
    ao = Image.new("L", (W, H), 228)

    dc = ImageDraw.Draw(color)
    dh = ImageDraw.Draw(height)
    dr = ImageDraw.Draw(rough)
    dm = ImageDraw.Draw(metal)
    da = ImageDraw.Draw(ao)

    f_zh_cover = load_font(ZH_FONTS, 44)
    f_zh_spine = load_font(ZH_FONTS, 30)
    f_lat_cover = load_font(LATIN_FONTS, 19)

    rng = np.random.default_rng(20261128)

    for idx, (bid, zh, lat, base, accent, gold, emblem) in enumerate(BOOKS):
        col = idx % 2
        row = idx // 2
        x0 = col * cell_w
        y0 = row * cell_h
        ch = cell_h if row < 4 else (H - row * cell_h)

        # Sub-regions inside cell [0..1024]:
        # Front Cover: [0, 430]   (u: 0.000..0.420)
        # Spine:       [430, 594] (u: 0.420..0.580)
        # Back Cover:  [594, 860] (u: 0.580..0.840)
        # Pages:       [860, 1024](u: 0.840..1.000)
        fc_x0, fc_x1 = x0, x0 + 430
        sp_x0, sp_x1 = x0 + 430, x0 + 594
        bk_x0, bk_x1 = x0 + 594, x0 + 860
        pg_x0, pg_x1 = x0 + 860, x0 + cell_w

        # Fill leather covers & spine
        dc.rectangle((x0, y0, pg_x0, y0 + ch), fill=base)
        # Inner subtle gradient vignette panel on front cover
        dc.rectangle((fc_x0 + 22, y0 + 20, fc_x1 - 22, y0 + ch - 20), fill=accent)
        dc.rectangle((fc_x0 + 30, y0 + 28, fc_x1 - 30, y0 + ch - 28), fill=base)

        # Gilded double frame & corner clasps on Front Cover
        for pad, lw in ((16, 5), (28, 2)):
            box = (fc_x0 + pad, y0 + pad, fc_x1 - pad, y0 + ch - pad)
            dc.rectangle(box, outline=gold, width=lw)
            dh.rectangle(box, outline=228, width=lw + 2)
            dr.rectangle(box, outline=64, width=lw)
            dm.rectangle(box, outline=225, width=lw)

        # Ornate corner brass brackets on front cover
        for cx_c, cy_c, sx, sy in (
            (fc_x0 + 16, y0 + 16, 1, 1),
            (fc_x1 - 16, y0 + 16, -1, 1),
            (fc_x0 + 16, y0 + ch - 16, 1, -1),
            (fc_x1 - 16, y0 + ch - 16, -1, -1),
        ):
            tri = [(cx_c, cy_c), (cx_c + sx * 42, cy_c), (cx_c, cy_c + sy * 42)]
            dc.polygon(tri, fill=gold)
            dh.polygon(tri, fill=236)
            dr.polygon(tri, fill=58)
            dm.polygon(tri, fill=235)
            dc.ellipse((cx_c + sx * 10 - 3, cy_c + sy * 10 - 3, cx_c + sx * 10 + 3, cy_c + sy * 10 + 3), fill=base)

        # Front Cover Title Banner
        banner = (fc_x0 + 44, y0 + 46, fc_x1 - 44, y0 + 144)
        dc.rectangle(banner, fill=accent, outline=gold, width=3)
        dh.rectangle(banner, outline=220, width=4)
        dr.rectangle(banner, outline=64, width=3)
        dm.rectangle(banner, outline=220, width=3)

        # Crisp Chinese title centered in banner
        bbox = dc.textbbox((0, 0), zh, font=f_zh_cover)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tx = (fc_x0 + fc_x1) // 2 - tw // 2
        ty = y0 + 54
        dc.text((tx + 2, ty + 2), zh, font=f_zh_cover, fill=(14, 10, 8))
        dc.text((tx, ty), zh, font=f_zh_cover, fill=gold)
        dh.text((tx, ty), zh, font=f_zh_cover, fill=235)
        dr.text((tx, ty), zh, font=f_zh_cover, fill=62)
        dm.text((tx, ty), zh, font=f_zh_cover, fill=215)

        # Arcane Latin subtitle
        lb = dc.textbbox((0, 0), lat, font=f_lat_cover)
        lw_t = lb[2] - lb[0]
        lx = (fc_x0 + fc_x1) // 2 - lw_t // 2
        ly = y0 + 112
        dc.text((lx, ly), lat, font=f_lat_cover, fill=(238, 224, 190))

        # Emblem in lower center of front cover
        ecx = (fc_x0 + fc_x1) // 2
        ecy = y0 + 258
        draw_emblem(dc, emblem, ecx, ecy, 74, gold, accent, height_draw=dh)
        # Mark emblem metallic & smoother rough
        draw_emblem(dm, emblem, ecx, ecy, 74, 220, 20)
        draw_emblem(dr, emblem, ecx, ecy, 74, 65, 175)

        # Volume Roman numeral at bottom
        romans = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
        rtxt = f"— VOL. {romans[idx]} —"
        rb = dc.textbbox((0, 0), rtxt, font=f_lat_cover)
        dc.text((ecx - (rb[2] - rb[0]) // 2, y0 + ch - 56), rtxt, font=f_lat_cover, fill=gold)

        # ================= SPINE =================
        # Spine background slightly darker at hinge grooves
        dc.rectangle((sp_x0, y0, sp_x0 + 12, y0 + ch), fill=tuple(max(0, c - 14) for c in base))
        dc.rectangle((sp_x1 - 12, y0, sp_x1, y0 + ch), fill=tuple(max(0, c - 14) for c in base))
        da.rectangle((sp_x0, y0, sp_x0 + 10, y0 + ch), fill=150)
        da.rectangle((sp_x1 - 10, y0, sp_x1, y0 + ch), fill=150)

        # Raised leather & gold spine cords (top/bottom bands framing the vertical title)
        for cord_frac in (0.08, 0.14, 0.84, 0.90):
            cy_b = y0 + int(ch * cord_frac)
            dc.rectangle((sp_x0 + 6, cy_b - 6, sp_x1 - 6, cy_b + 6), fill=gold)
            dh.rectangle((sp_x0 + 6, cy_b - 7, sp_x1 - 6, cy_b + 7), fill=248)
            dr.rectangle((sp_x0 + 6, cy_b - 6, sp_x1 - 6, cy_b + 6), fill=62)
            dm.rectangle((sp_x0 + 6, cy_b - 6, sp_x1 - 6, cy_b + 6), fill=228)

        # Spine gold cartouche box for vertical Chinese title
        sc_box = (sp_x0 + 22, y0 + int(ch * 0.18), sp_x1 - 22, y0 + int(ch * 0.80))
        dc.rectangle(sc_box, fill=accent, outline=gold, width=3)
        dh.rectangle(sc_box, outline=220, width=4)

        # Draw Chinese characters vertically down the spine (crisp & readable on shelf!)
        scx = (sp_x0 + sp_x1) // 2
        n_ch = len(zh)
        span_y = (sc_box[3] - sc_box[1]) - 18
        step_y = span_y / max(1, n_ch)
        for ci, ch_char in enumerate(zh):
            cb = dc.textbbox((0, 0), ch_char, font=f_zh_spine)
            cw_c, ch_c = cb[2] - cb[0], cb[3] - cb[1]
            cx_ch = scx - cw_c // 2
            cy_ch = int(sc_box[1] + 9 + ci * step_y + (step_y - ch_c) * 0.35)
            dc.text((cx_ch + 2, cy_ch + 2), ch_char, font=f_zh_spine, fill=(14, 10, 8))
            dc.text((cx_ch, cy_ch), ch_char, font=f_zh_spine, fill=gold)
            dh.text((cx_ch, cy_ch), ch_char, font=f_zh_spine, fill=236)
            dr.text((cx_ch, cy_ch), ch_char, font=f_zh_spine, fill=64)
            dm.text((cx_ch, cy_ch), ch_char, font=f_zh_spine, fill=215)

        # ================= BACK COVER =================
        for pad, lw in ((16, 4), (30, 2)):
            box = (bk_x0 + pad, y0 + pad, bk_x1 - pad, y0 + ch - pad)
            dc.rectangle(box, outline=gold, width=lw)
            dh.rectangle(box, outline=220, width=lw + 1)
            dr.rectangle(box, outline=68, width=lw)
            dm.rectangle(box, outline=215, width=lw)
        bcx, bcy = (bk_x0 + bk_x1) // 2, y0 + ch // 2
        dc.ellipse((bcx - 42, bcy - 42, bcx + 42, bcy + 42), outline=gold, width=3)
        dc.ellipse((bcx - 24, bcy - 24, bcx + 24, bcy + 24), outline=gold, width=2)

        # ================= PAGES BLOCK =================
        # R5 Tea-stained, foxed, dust-darkened antique parchment pages (zero crisp modern white!)
        pg_base = (158, 144, 118)
        dc.rectangle((pg_x0, y0, pg_x1, y0 + ch), fill=pg_base)
        dr.rectangle((pg_x0, y0, pg_x1, y0 + ch), fill=236)  # matte paper ~0.92
        dm.rectangle((pg_x0, y0, pg_x1, y0 + ch), fill=0)
        da.rectangle((pg_x0, y0, pg_x1, y0 + ch), fill=198)
        for py in range(y0 + 2, y0 + ch, 4):
            shade = int(rng.integers(-22, 10))
            col_ln = tuple(int(np.clip(c + shade, 96, 178)) for c in pg_base)
            dc.line([(pg_x0, py), (pg_x1, py)], fill=col_ln, width=2)
            dh.line([(pg_x0, py), (pg_x1, py)], fill=int(128 + shade * 1.4), width=1)
        # Dust & hand-oil darkened fore-edges
        dc.rectangle((pg_x0, y0, pg_x0 + 12, y0 + ch), fill=(116, 102, 80))
        dc.rectangle((pg_x1 - 12, y0, pg_x1, y0 + ch), fill=(116, 102, 80))

        # R5 Century-old scuffing along cover outer borders & spine hinges
        scuff_col = (84, 71, 56)
        for pad_s in (0, 3, 6):
            dc.rectangle((fc_x0 + pad_s, y0 + pad_s, fc_x1 - pad_s, y0 + ch - pad_s), outline=scuff_col, width=2)
            dc.rectangle((bk_x0 + pad_s, y0 + pad_s, bk_x1 - pad_s, y0 + ch - pad_s), outline=scuff_col, width=2)
        # Darkened wear along spine top/bottom headcaps and hinge folds
        dc.rectangle((sp_x0, y0, sp_x1, y0 + 16), fill=(36, 30, 26))
        dc.rectangle((sp_x0, y0 + ch - 16, sp_x1, y0 + ch), fill=(36, 30, 26))
        da.rectangle((sp_x0, y0, sp_x1, y0 + 18), fill=140)
        da.rectangle((sp_x0, y0 + ch - 18, sp_x1, y0 + ch), fill=140)

    # R5 Heavy realistic aging: mottled patina, dust film, foil wear/tarnish & fine leather pebble grain
    arr_c = np.asarray(color, dtype=np.float32)
    arr_h = np.asarray(height, dtype=np.float32)
    arr_r = np.asarray(rough, dtype=np.float32)
    arr_m = np.asarray(metal, dtype=np.float32)
    arr_a = np.asarray(ao, dtype=np.float32)

    # 1) Fine leather pebble grain
    pebble = rng.normal(0.0, 5.2, (H, W)).astype(np.float32)
    pebble_im = Image.fromarray(np.clip(pebble + 128, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8))
    pebble = (np.asarray(pebble_im, dtype=np.float32) - 128.0)

    # 2) Organic low-frequency aging mottling & shelf-dust wear (zero uniform digital flat fills!)
    coarse_rng = rng.uniform(0.0, 255.0, (H // 8, W // 8)).astype(np.uint8)
    mottle_im = Image.fromarray(coarse_rng).resize((W, H), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(10.0))
    mottle = (np.asarray(mottle_im, dtype=np.float32) / 255.0)  # 0..1

    scratch_rng = rng.uniform(0.0, 255.0, (H // 2, W // 2)).astype(np.uint8)
    scratch_im = Image.fromarray(scratch_rng).resize((W, H), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(1.4))
    wear_f = np.asarray(scratch_im, dtype=np.float32) / 255.0

    # Tarnish & flake metallic gold foil so lettering/emblems look genuinely antique (never neon yellow!)
    is_foil = arr_m > 90.0
    flake = is_foil & (wear_f < 0.34)
    arr_c[flake] = arr_c[flake] * 0.56 + np.array([58.0, 48.0, 38.0], dtype=np.float32) * 0.44
    arr_m[is_foil] = np.clip(arr_m[is_foil] * 0.58, 0.0, 145.0)
    arr_m[flake] = 14.0
    arr_r[is_foil] = np.clip(arr_r[is_foil] + 72.0, 118.0, 225.0)

    # Apply dark hand-oil grime + subtle warm dusty film across whole atlas, pulling contrast down
    grime_mul = 0.74 + 0.34 * mottle  # 0.74..1.08
    arr_c = arr_c * grime_mul[:, :, None]
    dust_blend = np.clip((mottle - 0.55) * 0.42, 0.0, 0.24)[:, :, None]
    arr_c = arr_c * (1.0 - dust_blend) + np.array([86.0, 78.0, 68.0], dtype=np.float32) * dust_blend
    # Soft desaturation pass (~22% further calm toward warm grey-umber)
    luma = (arr_c[:, :, 0] * 0.299 + arr_c[:, :, 1] * 0.587 + arr_c[:, :, 2] * 0.114)[:, :, None]
    arr_c = arr_c * 0.78 + luma * 0.22
    arr_c = np.clip(arr_c + pebble[:, :, None] * 1.25, 10, 198).astype(np.uint8)
    arr_h = np.clip(arr_h + pebble * 2.0 + (mottle - 0.5) * 14.0, 0, 255)
    arr_r = np.clip(arr_r + (mottle - 0.4) * 26.0 + pebble * 0.8, 120, 245).astype(np.uint8)
    arr_a = np.clip(arr_a * (0.86 + 0.14 * mottle), 90, 245).astype(np.uint8)

    color_out = Image.fromarray(arr_c)
    color_out.save(TEX_DIR / "T_MagicBooks10_BaseColor.png")

    # Downsample ORM & Normal to 1024x1024 for light VRAM footprint
    ao_1k = np.asarray(Image.fromarray(arr_a).resize((1024, 1024), Image.Resampling.BILINEAR), dtype=np.uint8)
    r_1k = np.asarray(Image.fromarray(arr_r).resize((1024, 1024), Image.Resampling.BILINEAR), dtype=np.uint8)
    m_1k = np.asarray(Image.fromarray(arr_m.astype(np.uint8)).resize((1024, 1024), Image.Resampling.BILINEAR), dtype=np.uint8)
    orm = np.stack([ao_1k, r_1k, m_1k], axis=-1)
    Image.fromarray(orm).save(TEX_DIR / "T_MagicBooks10_ORM.png")

    h_1k = np.asarray(
        Image.fromarray(arr_h.astype(np.uint8)).resize((1024, 1024), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(0.6)),
        dtype=np.float32,
    ) / 255.0
    norm = height_to_normal_dx(h_1k, strength=3.4)
    Image.fromarray(norm).save(TEX_DIR / "T_MagicBooks10_Normal.png")
    print(f"Saved T_MagicBooks10_* in {TEX_DIR}")


def generate_trade_sign():
    """Generate double-sided weathered oak Magic Shop trade sign matching village standard."""
    sys.path.insert(0, str(PROJECT / "Tools/WorldGeneration/VillageBlacksmith/ForgeR2"))
    from weather_wood import grain, n

    S = 2 * n
    canvas = Image.new("RGB", (S, S), (0, 0, 0))
    d = ImageDraw.Draw(canvas)

    # Shield field in deep midnight arcane indigo (matching Gunshop/Tavern shield silhouette)
    def p(x, y):
        return (round(x * S / 100.0), round(y * S / 100.0))

    shield = [
        p(4, 5), p(96, 5), p(96, 76),
        p(88, 84), p(74, 91), p(50, 96),
        p(26, 91), p(12, 84), p(4, 76),
    ]
    d.polygon(shield, fill="#243156")
    d.line(shield + [shield[0]], fill="#d7ad5c", width=round(1.9 * S / 100.0), joint="curve")

    # Inner ornate corner filigree arcs
    inner = [
        p(9, 10), p(91, 10), p(91, 73),
        p(82, 81), p(69, 87), p(50, 91),
        p(31, 87), p(18, 81), p(9, 73),
    ]
    d.line(inner + [inner[0]], fill="#b58d46", width=round(0.8 * S / 100.0), joint="curve")

    # Crescent Moon (upper left-center) in warm gold
    d.ellipse((p(20, 17)[0], p(20, 17)[1], p(68, 65)[0], p(68, 65)[1]), fill="#e2bc6b")
    d.ellipse((p(30, 19)[0], p(30, 19)[1], p(72, 61)[0], p(72, 61)[1]), fill="#243156")

    # Diagonal Arcane Staff crossing the crescent
    d.line([p(24, 80), p(74, 24)], fill="#9a6434", width=round(4.6 * S / 100.0))
    d.line([p(24, 80), p(74, 24)], fill="#d9ad5b", width=round(1.6 * S / 100.0))
    # Glowing crystal diamond head + crown prongs on staff
    c_pts = [p(76, 14), p(85, 24), p(75, 34), p(66, 24)]
    d.polygon(c_pts, fill="#8ad8f0", outline="#f0d484")
    # 4-point arcane star burst near crystal
    def star4(cx, cy, r_out, r_in, fill):
        pts = []
        for i in range(8):
            a = math.radians(i * 45)
            rr = r_out if i % 2 == 0 else r_in
            pts.append(p(cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(pts, fill=fill)

    star4(58, 38, 10.5, 3.0, "#f2d682")
    star4(32, 46, 5.2, 1.5, "#e6c46d")
    star4(78, 56, 6.0, 1.8, "#e6c46d")

    # Open grimoire silhouette at lower right-center
    book_l = [p(38, 66), p(56, 70), p(56, 84), p(36, 80)]
    book_r = [p(56, 70), p(74, 66), p(76, 80), p(56, 84)]
    d.polygon(book_l, fill="#ead8b0", outline="#c99b4a")
    d.polygon(book_r, fill="#dfd0a4", outline="#c99b4a")
    d.line([p(56, 70), p(56, 84)], fill="#7a5228", width=round(1.2 * S / 100.0))

    paint = np.asarray(canvas.resize((n, n), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    faces = [grain(side, paint)[0] for side in (0, 1)]
    out_img = Image.fromarray(np.concatenate(faces, axis=1))
    out_img.save(TEX_DIR / "T_MagicShopSign_Color.png")
    print(f"Saved T_MagicShopSign_Color.png ({out_img.size})")


def _tileable_fbm(N, freqs, seed):
    """Fast seamless periodic 2D fBm noise in [0, 1] via FFT-free multi-octave periodic value grids."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((N, N), dtype=np.float32)
    w_sum = 0.0
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    for freq, amp in freqs:
        g = rng.uniform(0.0, 1.0, (freq, freq)).astype(np.float32)
        fx = (xx / N) * freq
        fy = (yy / N) * freq
        ix = np.floor(fx).astype(np.int32) % freq
        iy = np.floor(fy).astype(np.int32) % freq
        tx = fx - np.floor(fx)
        ty = fy - np.floor(fy)
        tx = tx * tx * (3.0 - 2.0 * tx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        ix1 = (ix + 1) % freq
        iy1 = (iy + 1) % freq
        v00 = g[iy, ix]
        v10 = g[iy, ix1]
        v01 = g[iy1, ix]
        v11 = g[iy1, ix1]
        val = (v00 * (1.0 - tx) + v10 * tx) * (1.0 - ty) + (v01 * (1.0 - tx) + v11 * tx) * ty
        acc += val * amp
        w_sum += amp
    return acc / max(w_sum, 1e-6)


def generate_herringbone_walnut():
    """R6 AAA 2048x2048 realistic aged Normandy smoked walnut-oak herringbone parquet (2K Color, 1K ORM/Normal).
    Features real domain-warped cathedral growth rings, open wood pores, tight pin-knots, end-grain darkening,
    antique wooden dowel pegs, chamfered dusty V-grooves, subtle plank height micro-steps, and worn boot scuffs.
    """
    N = 2048
    W_p = 128
    k = 4
    L_p = k * W_p  # 512 px per plank (4:1 ratio)
    yy, xx = np.mgrid[0:N, 0:N]
    u = xx // W_p
    v = yy // W_p
    r = (u - v) % (2 * k)
    is_horiz = r < k

    t_v = (2 * k - 1) - r
    anchor_x = np.where(is_horiz, (u - r) % 16, u % 16)
    anchor_y = np.where(is_horiz, v % 16, (v - t_v) % 16)
    pid = anchor_x * 37 + anchor_y * 19 + is_horiz.astype(np.int32) * 701

    along = np.where(is_horiz, r * W_p + (xx % W_p), t_v * W_p + (yy % W_p)).astype(np.float32)
    across = np.where(is_horiz, yy % W_p, xx % W_p).astype(np.float32)

    # Rich per-plank deterministic hashes
    h1 = ((np.sin(pid * 12.9898 + 78.233) * 43758.5453) % 1.0).astype(np.float32)
    h2 = ((np.sin(pid * 93.9898 + 19.191) * 23421.6317) % 1.0).astype(np.float32)
    h3 = ((np.sin(pid * 41.1234 + 63.712) * 19843.2713) % 1.0).astype(np.float32)
    h4 = ((np.sin(pid * 73.4512 + 11.337) * 31991.5123) % 1.0).astype(np.float32)

    # Seamless macro wear/dust/grime fields across the tile
    macro_wear = _tileable_fbm(N, [(4, 0.50), (8, 0.30), (16, 0.20)], seed=6011)
    fine_grain_n = _tileable_fbm(N, [(32, 0.45), (64, 0.35), (128, 0.20)], seed=6022)
    micro_pore_n = _tileable_fbm(N, [(128, 0.55), (256, 0.45)], seed=6033)

    # Slightly organic chamfered plank V-groove (micro edge wobble for hand-planed antique boards!)
    edge_wobble = (fine_grain_n - 0.5) * 1.4
    seam_a = np.minimum(along, L_p - 1.0 - along) + edge_wobble * 0.5
    seam_b = np.minimum(across, W_p - 1.0 - across) + edge_wobble * 0.5
    seam_d = np.maximum(0.0, np.minimum(seam_a, seam_b))
    # Crisp 2px dark crack + 5px soft worn bevel shoulder
    groove_dark = np.clip((seam_d - 1.2) / 3.2, 0.0, 1.0)
    bevel_h = np.clip((seam_d - 0.8) / 5.5, 0.0, 1.0)
    bevel_h = bevel_h * bevel_h * (3.0 - 2.0 * bevel_h)
    # Subtle worn bright-tan arris on bevel shoulders (authentic foot-rubbed antique edges!)
    edge_rub = np.exp(-(((seam_d - 5.2) / 2.6) ** 2)) * (0.28 + 0.55 * macro_wear)

    # Domain-warped cathedral annual growth rings running along each plank
    ua = along / L_p       # 0..1 along plank
    vb = across / W_p      # 0..1 across plank
    ring_cy = (h2 - 0.5) * 2.4 + 0.5
    ring_cx = (h3 - 0.5) * 1.6 + 0.5
    warp = (fine_grain_n - 0.5) * 0.38 + np.sin(ua * math.tau * (1.0 + h1 * 2.0) + h4 * 6.28) * 0.14
    dist_ring = np.sqrt(((vb - ring_cy) * (1.8 + h1 * 1.6)) ** 2 + ((ua - ring_cx) * 0.42) ** 2) + warp * 0.28
    ring_freq = 16.0 + h4 * 14.0
    ring_phase = dist_ring * ring_freq * math.tau
    # Asymmetric earlywood/latewood sawtooth profile (sharp dark latewood bands!)
    cathedral = 0.5 + 0.5 * np.sin(ring_phase + 0.35 * np.sin(ring_phase))
    latewood = np.power(np.clip(cathedral, 0.0, 1.0), 1.8)

    # Fine longitudinal open wood fibers & pores
    fiber_coord = across * (0.85 + h2 * 0.35) + np.sin(ua * 5.0 + h1 * 6.28) * 3.0
    pores = (
        np.sin(fiber_coord * 1.9 + h3 * 15.0) * 0.45
        + np.sin(fiber_coord * 4.7 + fine_grain_n * 3.5) * 0.35
        + (micro_pore_n - 0.5) * 0.70
    )
    pore_pits = np.clip((pores + 0.45) * 0.85, 0.0, 1.0)
    dark_pore_lines = np.clip((micro_pore_n - 0.72) * 3.5, 0.0, 1.0) * np.clip(0.5 + 0.5 * np.sin(fiber_coord * 3.2), 0.0, 1.0)

    # Occasional tight dark walnut pin-knots (~18% of planks)
    has_knot = (h3 > 0.82).astype(np.float32)
    ku = 0.22 + h1 * 0.56
    kv = 0.24 + h2 * 0.52
    kd = np.sqrt(((ua - ku) * 3.8) ** 2 + ((vb - kv) * 1.0) ** 2)
    knot_core = np.exp(-((kd / 0.11) ** 2)) * has_knot
    knot_halo = np.exp(-((kd / 0.24) ** 2)) * has_knot * (1.0 - knot_core)

    # End-grain darkening near plank butt ends + twin antique wooden dowel pegs
    end_d = np.minimum(ua, 1.0 - ua)
    end_dark = np.exp(-((end_d / 0.065) ** 2)) * 0.14
    peg_mask = np.zeros((N, N), dtype=np.float32)
    for pu in (0.048, 0.952):
        for pv in (0.28, 0.72):
            pd = np.sqrt(((along - pu * L_p) ** 2) + ((across - pv * W_p) ** 2))
            peg_mask = np.maximum(peg_mask, np.clip(1.0 - (pd - 3.6) / 1.4, 0.0, 1.0))

    # Subtle authentic cross-grain boot scuffs & micro-scratches (drawn onto tileable scuff buffer)
    scuff_im = Image.new("L", (N, N), 0)
    sd = ImageDraw.Draw(scuff_im)
    rng_s = np.random.default_rng(6099)
    for _ in range(180):
        x0 = int(rng_s.integers(0, N))
        y0 = int(rng_s.integers(0, N))
        ang = rng_s.uniform(0, math.tau)
        ln = rng_s.uniform(18, 92)
        x1 = int(x0 + math.cos(ang) * ln)
        y1 = int(y0 + math.sin(ang) * ln)
        val = int(rng_s.integers(55, 165))
        w_s = int(rng_s.integers(1, 3))
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                sd.line([(x0 + ox, y0 + oy), (x1 + ox, y1 + oy)], fill=val, width=w_s)
    scuff_f = np.asarray(scuff_im.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0

    # Grounded Normandy aged dark walnut-oak palette (rich plank tonal variance, low saturation, antique warmth)
    # Mix cool smoked-umber & warm weathered-chestnut planks authentically
    warmth = (h2 - 0.5) * 1.0
    plank_val = (h1 - 0.5) * 18.0 + (macro_wear - 0.5) * 11.0
    base_r = 58.0 + plank_val + warmth * 6.5
    base_g = 46.0 + plank_val * 0.82 + warmth * 3.0
    base_b = 35.0 + plank_val * 0.64 - warmth * 1.5

    # Apply cathedral latewood dark bands, pore pits, knots, pegs, and end-grain
    grain_mul = 1.0 - latewood * 0.24 - dark_pore_lines * 0.16 - end_dark - knot_core * 0.52 - knot_halo * 0.14 - peg_mask * 0.30
    grain_mul = grain_mul + (pore_pits - 0.5) * 0.08
    r_c = base_r * grain_mul
    g_c = base_g * grain_mul
    b_c = base_b * grain_mul

    # Soft worn edge highlight + pale-tan scuff scratches + dusty groove patina
    r_c = r_c + edge_rub * 10.0 + scuff_f * 13.0
    g_c = g_c + edge_rub * 8.5 + scuff_f * 11.0
    b_c = b_c + edge_rub * 6.5 + scuff_f * 8.5

    # Dust/grime trapped inside chamfered plank grooves (matte dark taupe-brown, not harsh pitch-black!)
    groove_col = np.array([22.0, 19.0, 16.0], dtype=np.float32)
    mix_g = groove_dark
    r_c = r_c * mix_g + groove_col[0] * (1.0 - mix_g)
    g_c = g_c * mix_g + groove_col[1] * (1.0 - mix_g)
    b_c = b_c * mix_g + groove_col[2] * (1.0 - mix_g)

    col = np.stack([
        np.clip(r_c, 16, 118),
        np.clip(g_c, 14, 98),
        np.clip(b_c, 11, 80),
    ], axis=-1).astype(np.uint8)
    Image.fromarray(col).save(TEX_DIR / "T_MagicFloor_Walnut_Color.png")

    # Authentic worn beeswax patina roughness: 0.50..0.68 on worn satin centers, 0.78 on scuffs, 0.94 in dusty grooves!
    rough_f = (
        0.54 + h2 * 0.12 + (1.0 - macro_wear) * 0.07
        + latewood * 0.05 + dark_pore_lines * 0.10 + scuff_f * 0.16 + peg_mask * 0.14
    )
    rough_f = np.where(groove_dark < 0.72, 0.94, np.clip(rough_f, 0.48, 0.88))
    ao_f = np.clip((0.36 + 0.64 * groove_dark) * (1.0 - dark_pore_lines * 0.12 - peg_mask * 0.18), 0.25, 1.0)

    # Heightmap with per-plank micro-step (±0.04) so glancing light reveals individual parquet boards!
    plank_step = (h4 - 0.5) * 0.08
    height_f = np.clip(
        0.15 + bevel_h * (0.72 + plank_step) - latewood * 0.045 - dark_pore_lines * 0.055
        - scuff_f * 0.04 - peg_mask * 0.07 + (pore_pits - 0.5) * 0.03,
        0.0, 1.0,
    ).astype(np.float32)

    # Save crisp 1024x1024 ORM & Normal (optimal VRAM + crisp bevel specular catches)
    ao_1k = np.asarray(Image.fromarray(np.clip(ao_f * 255, 0, 255).astype(np.uint8)).resize((1024, 1024), Image.Resampling.LANCZOS))
    rg_1k = np.asarray(Image.fromarray(np.clip(rough_f * 255, 0, 255).astype(np.uint8)).resize((1024, 1024), Image.Resampling.LANCZOS))
    orm = np.stack([ao_1k, rg_1k, np.zeros((1024, 1024), dtype=np.uint8)], axis=-1)
    Image.fromarray(orm).save(TEX_DIR / "T_MagicFloor_Walnut_ORM.png")

    h_1k = np.asarray(Image.fromarray(np.clip(height_f * 255, 0, 255).astype(np.uint8)).resize((1024, 1024), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    norm = height_to_normal_dx(h_1k, strength=5.4)
    Image.fromarray(norm).save(TEX_DIR / "T_MagicFloor_Walnut_Normal.png")
    print("Saved R6 2K T_MagicFloor_Walnut_{Color,ORM,Normal}")


def generate_celestial_carpet():
    """R5 1024x1024 weathered faded Normandy slate-indigo & muted antique-ochre astrolabe rug."""
    N = 1024
    img = Image.new("RGB", (N, N), (36, 42, 52))
    d = ImageDraw.Draw(img)
    cx, cy = N // 2, N // 2
    gold = (128, 114, 86)
    gold_soft = (104, 92, 70)
    sapphire_mid = (43, 50, 62)
    crimson_ring = (64, 42, 43)

    # Outer concentric woven borders
    d.ellipse((14, 14, N - 14, N - 14), fill=crimson_ring, outline=gold, width=10)
    d.ellipse((46, 46, N - 46, N - 46), fill=(36, 42, 52), outline=gold, width=6)
    d.ellipse((78, 78, N - 78, N - 78), fill=sapphire_mid, outline=gold_soft, width=4)
    d.ellipse((150, 150, N - 150, N - 150), fill=(34, 40, 50), outline=gold, width=5)

    # 12 Zodiac sector ticks & small diamonds
    for i in range(12):
        a = math.radians(i * 30)
        x0, y0 = cx + int(362 * math.cos(a)), cy + int(362 * math.sin(a))
        x1, y1 = cx + int(434 * math.cos(a)), cy + int(434 * math.sin(a))
        d.line([(x0, y0), (x1, y1)], fill=gold, width=4)
        ma = math.radians(i * 30 + 15)
        mx, my = cx + int(398 * math.cos(ma)), cy + int(398 * math.sin(ma))
        d.polygon([(mx, my - 12), (mx + 12, my), (mx, my + 12), (mx - 12, my)], fill=gold)

    # 8-point central compass star
    pts = []
    for i in range(16):
        a = math.radians(i * 22.5 - 90)
        rr = 310 if i % 2 == 0 else 125
        pts.append((cx + int(rr * math.cos(a)), cy + int(rr * math.sin(a))))
    d.polygon(pts, fill=(46, 54, 66), outline=gold)
    d.line(pts + [pts[0]], fill=gold, width=5)
    d.ellipse((cx - 90, cy - 90, cx + 90, cy + 90), fill=crimson_ring, outline=gold, width=5)
    d.ellipse((cx - 42, cy - 42, cx + 42, cy + 42), fill=gold_soft)

    # Weathered woven wool dust & foot-traffic fade
    rng = np.random.default_rng(777)
    arr = np.asarray(img, dtype=np.float32)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    warp = np.sin(xx * 1.1) * 0.5 + np.cos(yy * 1.1) * 0.5
    weave = rng.normal(0.0, 5.2, (N, N, 1)) + warp[:, :, None] * 2.2
    arr = arr * 0.88 + np.array([62.0, 58.0, 52.0], dtype=np.float32) * 0.12 + weave
    Image.fromarray(np.clip(arr, 16, 175).astype(np.uint8)).save(TEX_DIR / "T_MagicCarpet_Celestial_Color.png")

    h_w = np.clip(0.5 + warp * 0.14 + rng.normal(0.0, 0.06, (N, N)), 0.0, 1.0).astype(np.float32)
    h_512 = np.asarray(Image.fromarray((h_w * 255).astype(np.uint8)).resize((512, 512), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    Image.fromarray(height_to_normal_dx(h_512, strength=2.6)).save(TEX_DIR / "T_MagicCarpet_Celestial_Normal.png")
    ao_512 = np.clip((0.80 + h_512 * 0.20) * 255, 0, 255).astype(np.uint8)
    r_512 = np.clip((0.92 - h_512 * 0.05) * 255, 0, 255).astype(np.uint8)
    m_512 = np.zeros((512, 512), dtype=np.uint8)
    Image.fromarray(np.stack([ao_512, r_512, m_512], axis=-1)).save(TEX_DIR / "T_MagicCarpet_Celestial_ORM.png")
    print("Saved T_MagicCarpet_Celestial_{Color,ORM,Normal}")


def generate_velvet_crimson_pbr():
    """R5 Seamless 512x512 muted antique oxblood-taupe woven wool-velvet PBR (calm, zero neon red!)."""
    N = 512
    rng = np.random.default_rng(4041)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    u = xx / N * math.tau
    v = yy / N * math.tau
    nap = (
        np.sin(u * 2.0 + np.cos(v * 2.0) * 1.1) * 0.45
        + np.cos(v * 3.0 - u * 1.0 + np.sin(u * 2.0) * 0.7) * 0.35
        + np.sin((u + v) * 5.0) * 0.12
    )
    nap_01 = np.clip(nap * 0.5 + 0.5, 0.0, 1.0)
    twill = (np.sin(xx * 1.55 + yy * 1.55) * 0.5 + np.cos(xx * 1.55 - yy * 1.55) * 0.35) * 0.12
    pile = rng.normal(0.0, 1.0, (N, N)).astype(np.float32)
    pile_im = Image.fromarray(np.clip(pile * 28 + 128, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.55))
    pile_f = (np.asarray(pile_im, dtype=np.float32) - 128.0) / 128.0

    # Deep desaturated antique oxblood/claret wool-velvet (low saturation, calm realism!)
    r = 58.0 + nap_01 * 12.0 + (twill + pile_f * 0.5) * 6.0
    g = 32.0 + nap_01 * 7.0 + (twill + pile_f * 0.5) * 4.0
    b = 33.0 + nap_01 * 7.0 + (twill + pile_f * 0.5) * 4.0
    col = np.stack([np.clip(r, 18, 96), np.clip(g, 14, 62), np.clip(b, 14, 64)], axis=-1).astype(np.uint8)
    Image.fromarray(col).save(TEX_DIR / "T_MagicVelvet_Crimson_Color.png")

    ao = np.clip((0.80 + 0.14 * nap_01 + pile_f * 0.05) * 255, 0, 255).astype(np.uint8)
    rough = np.clip((0.93 - 0.06 * nap_01 - twill * 0.04) * 255, 0, 255).astype(np.uint8)
    metal = np.zeros((N, N), dtype=np.uint8)
    Image.fromarray(np.stack([ao, rough, metal], axis=-1)).save(TEX_DIR / "T_MagicVelvet_Crimson_ORM.png")

    h_f = np.clip(0.5 + nap_01 * 0.14 + twill * 0.14 + pile_f * 0.10, 0.0, 1.0).astype(np.float32)
    Image.fromarray(height_to_normal_dx(h_f, strength=2.2)).save(TEX_DIR / "T_MagicVelvet_Crimson_Normal.png")
    print("Saved T_MagicVelvet_Crimson_{Color,ORM,Normal}")


def generate_ornate_runner_and_sapphire_carpets():
    """R5 Weathered, sun-faded Normandy woven wool 1F entry runner & 2F slate-indigo Persian carpet."""
    # --- 1) 1F Entry Runner Carpet (512x1024, muted dusty burgundy & slate wool!) ---
    W, H = 512, 1024
    img = Image.new("RGB", (W, H), (62, 40, 41))
    d = ImageDraw.Draw(img)
    gold = (128, 114, 86)
    gold_dim = (100, 90, 68)
    navy = (40, 46, 56)
    crimson_hi = (74, 48, 48)

    d.rectangle((14, 14, W - 14, H - 14), outline=gold, width=8)
    d.rectangle((32, 32, W - 32, H - 32), fill=navy, outline=gold_dim, width=4)
    d.rectangle((56, 56, W - 56, H - 56), fill=(64, 42, 42), outline=gold, width=4)
    for by in range(44, H - 44, 32):
        for bx in (44, W - 44):
            d.polygon([(bx, by - 7), (bx + 7, by), (bx, by + 7), (bx - 7, by)], fill=gold)
    for bx in range(44, W - 44, 32):
        for by in (44, H - 44):
            d.polygon([(bx, by - 7), (bx + 7, by), (bx, by + 7), (bx - 7, by)], fill=gold)
    cx = W // 2
    for cy in (230, 512, 794):
        poly = [(cx, cy - 110), (cx + 128, cy), (cx, cy + 110), (cx - 128, cy)]
        d.polygon(poly, fill=navy, outline=gold)
        d.line(poly + [poly[0]], fill=gold, width=5)
        poly2 = [(cx, cy - 76), (cx + 88, cy), (cx, cy + 76), (cx - 88, cy)]
        d.polygon(poly2, fill=crimson_hi, outline=gold_dim)
        d.line(poly2 + [poly2[0]], fill=gold_dim, width=3)
        d.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), fill=gold_dim, outline=gold, width=3)

    rng = np.random.default_rng(4042)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    warp = np.sin(xx * 1.3) * 0.5 + np.cos(yy * 1.3) * 0.5
    # Subtle faded center foot-traffic patina along the hallway runner!
    tread = np.exp(-(((xx / W - 0.5) / 0.28) ** 2)) * 0.16
    arr = np.asarray(img, dtype=np.float32)
    arr = arr * (1.0 - tread[:, :, None]) + np.array([72.0, 66.0, 58.0], dtype=np.float32) * tread[:, :, None]
    arr = arr + rng.normal(0.0, 5.2, (H, W, 1)) + warp[:, :, None] * 2.2
    Image.fromarray(np.clip(arr, 18, 175).astype(np.uint8)).save(TEX_DIR / "T_MagicCarpet_Runner_Color.png")

    h_r = np.clip(0.5 + warp * 0.14 + rng.normal(0.0, 0.06, (H, W)), 0.0, 1.0).astype(np.float32)
    h_r_s = np.asarray(Image.fromarray((h_r * 255).astype(np.uint8)).resize((256, 512), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    Image.fromarray(height_to_normal_dx(h_r_s, strength=2.6)).save(TEX_DIR / "T_MagicCarpet_Runner_Normal.png")
    ao_r = np.clip((0.80 + h_r_s * 0.20) * 255, 0, 255).astype(np.uint8)
    rg_r = np.clip((0.92 - h_r_s * 0.05) * 255, 0, 255).astype(np.uint8)
    Image.fromarray(np.stack([ao_r, rg_r, np.zeros_like(ao_r)], axis=-1)).save(TEX_DIR / "T_MagicCarpet_Runner_ORM.png")

    # --- 2) 2F Executive Office Weathered Slate-Indigo Carpet (1024x1024) ---
    N = 1024
    simg = Image.new("RGB", (N, N), (36, 42, 52))
    sd = ImageDraw.Draw(simg)
    sd.rectangle((18, 18, N - 18, N - 18), fill=(64, 42, 43), outline=gold, width=10)
    sd.rectangle((48, 48, N - 48, N - 48), fill=(38, 45, 56), outline=gold, width=6)
    sd.rectangle((92, 92, N - 92, N - 92), fill=(44, 51, 63), outline=gold_dim, width=4)
    sd.rectangle((132, 132, N - 132, N - 132), fill=(35, 41, 51), outline=gold, width=5)
    for t in range(70, N - 70, 44):
        for fixed in (70, N - 70):
            sd.polygon([(t, fixed - 10), (t + 10, fixed), (t, fixed + 10), (t - 10, fixed)], fill=gold)
            sd.polygon([(fixed, t - 10), (fixed + 10, t), (fixed, t + 10), (fixed - 10, t)], fill=gold)
    for kx, ky in ((210, 210), (N - 210, 210), (210, N - 210), (N - 210, N - 210)):
        sd.ellipse((kx - 52, ky - 52, kx + 52, ky + 52), fill=(64, 42, 43), outline=gold, width=4)
        sd.ellipse((kx - 24, ky - 24, kx + 24, ky + 24), fill=(42, 49, 60), outline=gold_dim, width=3)
    cc = N // 2
    pts = []
    for i in range(16):
        a = math.radians(i * 22.5 - 90)
        rr = 260 if i % 2 == 0 else 135
        pts.append((cc + int(rr * math.cos(a)), cc + int(rr * math.sin(a))))
    sd.polygon(pts, fill=(46, 53, 66), outline=gold)
    sd.line(pts + [pts[0]], fill=gold, width=5)
    sd.ellipse((cc - 112, cc - 112, cc + 112, cc + 112), fill=(64, 42, 43), outline=gold, width=5)
    sd.ellipse((cc - 54, cc - 54, cc + 54, cc + 54), fill=(38, 44, 55), outline=gold, width=4)
    sd.ellipse((cc - 22, cc - 22, cc + 22, cc + 22), fill=gold_dim)

    yy2, xx2 = np.mgrid[0:N, 0:N].astype(np.float32)
    warp2 = np.sin(xx2 * 1.15) * 0.5 + np.cos(yy2 * 1.15) * 0.5
    sarr = np.asarray(simg, dtype=np.float32) * 0.88 + np.array([62.0, 58.0, 52.0], dtype=np.float32) * 0.12
    sarr = sarr + rng.normal(0.0, 5.2, (N, N, 1)) + warp2[:, :, None] * 2.2
    Image.fromarray(np.clip(sarr, 18, 175).astype(np.uint8)).save(TEX_DIR / "T_MagicCarpet_Sapphire_Color.png")

    hs = np.clip(0.5 + warp2 * 0.14 + rng.normal(0.0, 0.06, (N, N)), 0.0, 1.0).astype(np.float32)
    hs_512 = np.asarray(Image.fromarray((hs * 255).astype(np.uint8)).resize((512, 512), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
    Image.fromarray(height_to_normal_dx(hs_512, strength=2.6)).save(TEX_DIR / "T_MagicCarpet_Sapphire_Normal.png")
    ao_s = np.clip((0.80 + hs_512 * 0.20) * 255, 0, 255).astype(np.uint8)
    rg_s = np.clip((0.92 - hs_512 * 0.05) * 255, 0, 255).astype(np.uint8)
    Image.fromarray(np.stack([ao_s, rg_s, np.zeros_like(ao_s)], axis=-1)).save(TEX_DIR / "T_MagicCarpet_Sapphire_ORM.png")
    print("Saved T_MagicCarpet_Runner_* & T_MagicCarpet_Sapphire_*")


def generate_desk_blotter_leather_pbr():
    """R5 1024x512 aged dark olive-slate calfskin desk blotter with tarnished bronze tooling."""
    W, H = 1024, 512
    img = Image.new("RGB", (W, H), (36, 44, 39))
    h_im = Image.new("L", (W, H), 128)
    r_im = Image.new("L", (W, H), 178)  # worn matte-satin leather ~0.70
    m_im = Image.new("L", (W, H), 2)
    dc, dh, dr, dm = ImageDraw.Draw(img), ImageDraw.Draw(h_im), ImageDraw.Draw(r_im), ImageDraw.Draw(m_im)
    gold = (132, 118, 86)

    for pad, lw in ((18, 5), (32, 2), (42, 2)):
        box = (pad, pad, W - pad, H - pad)
        dc.rectangle(box, outline=gold, width=lw)
        dh.rectangle(box, outline=224, width=lw + 1)
        dr.rectangle(box, outline=126, width=lw)
        dm.rectangle(box, outline=138, width=lw)
    for cx_c, cy_c, sx, sy in ((32, 32, 1, 1), (W - 32, 32, -1, 1), (32, H - 32, 1, -1), (W - 32, H - 32, -1, -1)):
        for rad in (28, 46):
            dc.ellipse((cx_c + sx * 12 - rad // 2, cy_c + sy * 12 - rad // 2,
                        cx_c + sx * 12 + rad // 2, cy_c + sy * 12 + rad // 2), outline=gold, width=2)
            dh.ellipse((cx_c + sx * 12 - rad // 2, cy_c + sy * 12 - rad // 2,
                        cx_c + sx * 12 + rad // 2, cy_c + sy * 12 + rad // 2), outline=216, width=2)

    rng = np.random.default_rng(4043)
    peb = rng.normal(0.0, 5.5, (H, W)).astype(np.float32)
    peb_im = Image.fromarray(np.clip(peb * 4 + 128, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    peb_f = (np.asarray(peb_im, dtype=np.float32) - 128.0) / 128.0

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist = np.sqrt(((xx / W - 0.5) * 1.4) ** 2 + ((yy / H - 0.5) * 1.6) ** 2)
    patina = np.clip(1.0 - dist, 0.0, 1.0)

    arr_c = np.asarray(img, dtype=np.float32) + peb_f[:, :, None] * 7.5 + patina[:, :, None] * np.array([5.0, 6.0, 4.0])
    Image.fromarray(np.clip(arr_c, 12, 175).astype(np.uint8)).save(TEX_DIR / "T_MagicDeskBlotter_Green_Color.png")

    ao_arr = np.clip((0.86 + peb_f * 0.10) * 255, 0, 255).astype(np.uint8)
    r_arr = np.clip(np.asarray(r_im, dtype=np.float32) - patina * 18.0 + peb_f * 14.0, 118, 228).astype(np.uint8)
    m_arr = np.asarray(m_im, dtype=np.uint8)
    Image.fromarray(np.stack([ao_arr, r_arr, m_arr], axis=-1)).save(TEX_DIR / "T_MagicDeskBlotter_Green_ORM.png")

    h_arr = np.clip(np.asarray(h_im, dtype=np.float32) / 255.0 + peb_f * 0.10, 0.0, 1.0)
    Image.fromarray(height_to_normal_dx(h_arr, strength=3.0)).save(TEX_DIR / "T_MagicDeskBlotter_Green_Normal.png")
    print("Saved T_MagicDeskBlotter_Green_{Color,ORM,Normal}")


def generate_stained_glass():
    """512x512 lead-came arcane stained glass pattern for arched storefront transoms."""
    N = 512
    img = Image.new("RGB", (N, N), (26, 36, 72))
    d = ImageDraw.Draw(img)
    lead = (24, 24, 28)
    palette = [(48, 86, 168), (156, 48, 66), (218, 168, 62), (44, 132, 128), (112, 62, 152)]
    # Diamond leaded grid
    step = 64
    for gy in range(-step, N + step, step):
        for gx in range(-step, N + step, step):
            col = palette[((gx // step) * 3 + (gy // step) * 5) % len(palette)]
            poly = [(gx, gy - step // 2), (gx + step // 2, gy), (gx, gy + step // 2), (gx - step // 2, gy)]
            d.polygon(poly, fill=col, outline=lead)
            d.line(poly + [poly[0]], fill=lead, width=5)
    # Central glowing golden rosette
    cx, cy = N // 2, N // 2
    d.ellipse((cx - 110, cy - 110, cx + 110, cy + 110), fill=(44, 72, 146), outline=lead, width=8)
    for i in range(8):
        a = math.radians(i * 45)
        px, py = cx + int(76 * math.cos(a)), cy + int(76 * math.sin(a))
        d.ellipse((px - 28, py - 28, px + 28, py + 28), fill=(232, 186, 84) if i % 2 == 0 else (178, 56, 74), outline=lead, width=5)
    d.ellipse((cx - 40, cy - 40, cx + 40, cy + 40), fill=(246, 214, 118), outline=lead, width=6)
    img.save(TEX_DIR / "T_MagicStainedGlass_Color.png")
    print("Saved T_MagicStainedGlass_Color.png")


def generate_ruin_torn_rug():
    """1024x1024 dusty, faded, mud-stained ornate crimson-gold runner rug for ruined interior."""
    N = 1024
    img = Image.new("RGB", (N, N), (64, 26, 28))
    d = ImageDraw.Draw(img)
    gold_dim = (138, 112, 68)
    gold_dark = (98, 80, 48)
    crimson_mid = (82, 32, 34)
    dark_trim = (38, 22, 22)

    # Ornate woven double border
    d.rectangle((22, 22, N - 22, N - 22), outline=gold_dim, width=10)
    d.rectangle((48, 48, N - 48, N - 48), fill=crimson_mid, outline=gold_dark, width=6)
    d.rectangle((86, 86, N - 86, N - 86), fill=(68, 28, 30), outline=gold_dim, width=4)

    # Repeating central arcane diamond medallions
    for cy in (240, 512, 784):
        cx = N // 2
        poly = [(cx, cy - 105), (cx + 180, cy), (cx, cy + 105), (cx - 180, cy)]
        d.polygon(poly, fill=(52, 24, 34), outline=gold_dim)
        d.line(poly + [poly[0]], fill=gold_dim, width=5)
        d.ellipse((cx - 48, cy - 48, cx + 48, cy + 48), outline=gold_dark, width=4)

    # Heavy dust, soot, dampness blotches & threadbare grime patches
    rng = np.random.default_rng(20261128)
    arr = np.asarray(img, dtype=np.float32)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
    dust_mask = (
        0.5 + 0.5 * np.sin(xx * 9.0 + np.cos(yy * 7.5) * 1.8) * np.cos(yy * 11.0 - xx * 5.0)
    )
    # Add several localized muddy/ashy stains
    for _ in range(18):
        sx, sy = rng.uniform(0.05, 0.95), rng.uniform(0.05, 0.95)
        sr = rng.uniform(0.06, 0.22)
        dist2 = ((xx - sx) ** 2 + (yy - sy) ** 2) / (sr * sr)
        stain = np.exp(-dist2 * 1.8) * rng.uniform(0.28, 0.65)
        dust_mask = np.clip(dust_mask + stain, 0.0, 1.0)

    dust_col = np.array([78.0, 72.0, 62.0], dtype=np.float32)
    blend = np.clip((dust_mask - 0.35) * 0.92, 0.0, 0.72)[:, :, None]
    arr = arr * (1.0 - blend) + dust_col * blend
    weave = rng.normal(0.0, 6.5, (N, N, 1))
    arr = np.clip(arr + weave, 12, 210).astype(np.uint8)
    Image.fromarray(arr).save(TEX_DIR / "T_MagicRuin_TornRug_Color.png")
    print("Saved T_MagicRuin_TornRug_Color.png")


def generate_ruin_star_chart():
    """1024x1024 aged parchment arcane celestial chart for ruined wall frames & desk."""
    N = 1024
    img = Image.new("RGB", (N, N), (176, 154, 118))
    d = ImageDraw.Draw(img)
    ink = (54, 40, 28)
    ink_faint = (102, 82, 58)
    gold_ink = (152, 114, 48)
    navy_faint = (56, 68, 92)

    cx, cy = N // 2, N // 2
    # Double cartography border
    d.rectangle((28, 28, N - 28, N - 28), outline=ink, width=8)
    d.rectangle((48, 48, N - 48, N - 48), outline=gold_ink, width=4)

    # Concentric celestial hemispheres & zodiac grid
    for rad, lw, col in ((380, 5, ink), (340, 3, gold_ink), (250, 3, navy_faint), (150, 3, ink_faint), (64, 4, gold_ink)):
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=col, width=lw)

    for i in range(12):
        a = math.radians(i * 30)
        d.line([(cx + int(64 * math.cos(a)), cy + int(64 * math.sin(a))),
                (cx + int(380 * math.cos(a)), cy + int(380 * math.sin(a)))], fill=ink_faint, width=2)

    # Off-center ecliptic orbit & constellation lines
    d.ellipse((cx - 260, cy - 210, cx + 310, cy + 290), outline=gold_ink, width=4)
    rng = np.random.default_rng(1337)
    stars = [(cx + int(rng.uniform(-310, 310)), cy + int(rng.uniform(-310, 310))) for _ in range(36)]
    for i in range(0, len(stars) - 1, 3):
        d.line([stars[i], stars[i + 1], stars[i + 2]], fill=navy_faint, width=2)
    for sx, sy in stars:
        r = int(rng.integers(3, 8))
        d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=ink, outline=gold_ink)

    # Corner celestial compass medallions
    for kx, ky in ((120, 120), (N - 120, 120), (120, N - 120), (N - 120, N - 120)):
        d.ellipse((kx - 46, ky - 46, kx + 46, ky + 46), outline=ink, width=3)
        d.line([(kx - 40, ky), (kx + 40, ky)], fill=gold_ink, width=3)
        d.line([(kx, ky - 40), (kx, ky + 40)], fill=gold_ink, width=3)

    # Heavy aging vignette, water-ring stains, and diagonal tear crease!
    arr = np.asarray(img, dtype=np.float32)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32) / N
    edge_d = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2) * 1.45
    vig = np.clip(1.0 - np.maximum(0.0, edge_d - 0.45) * 0.85, 0.38, 1.0)
    arr *= vig[:, :, None]
    for _ in range(12):
        sx, sy = rng.uniform(0.1, 0.9), rng.uniform(0.1, 0.9)
        sr = rng.uniform(0.08, 0.24)
        dist = np.sqrt((xx - sx) ** 2 + (yy - sy) ** 2)
        blotch = np.exp(-((dist / sr) ** 2) * 2.2) * rng.uniform(0.18, 0.42)
        arr = arr * (1.0 - blotch[:, :, None]) + np.array([72.0, 56.0, 38.0]) * blotch[:, :, None]
    noise = rng.normal(0.0, 5.0, (N, N, 1))
    arr = np.clip(arr + noise, 18, 225).astype(np.uint8)
    Image.fromarray(arr).save(TEX_DIR / "T_MagicRuin_StarChart_Color.png")
    print("Saved T_MagicRuin_StarChart_Color.png")


if __name__ == "__main__":
    generate_books_atlas()
    generate_trade_sign()
    generate_herringbone_walnut()
    generate_celestial_carpet()
    generate_velvet_crimson_pbr()
    generate_ornate_runner_and_sapphire_carpets()
    generate_desk_blotter_leather_pbr()
    generate_ruin_torn_rug()
    generate_ruin_star_chart()
