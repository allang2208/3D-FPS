"""Generate High-Craft 2K PBR Textures for HedgeMaze Entry Camp V3 Upgrade:
  1. T_HM_Camp_MazeMap_{BC,N,ORM}.png        (2048x1536) — Hand-inked HedgeMaze expedition parchment map w/ Camp 00, East Gate, winding corridors, boss sigils, 16-pt compass rose, calligraphy notes, crimson route & fold creases!
  2. T_HM_Camp_OpenJournal_{BC,N,ORM}.png    (2048x1024) — Illuminated 2-page open medieval expedition field journal w/ botanical Ghost Rose sketch, Gothic drop-cap, neat handwritten notes, floorplan diagram, wax stamp & gutter AO!
  3. T_HM_Camp_HeavyCanvas_{BC,N,ORM}.png    (2048x2048) — Seamless orthogonal plain-weave heavy waxed duck-canvas (crisp warp/weft cotton weave + subtle slubbing + organic weather mottling; ZERO diagonal corduroy stripes!)
  4. T_HM_Camp_KilimRug_{BC,N,ORM}.png       (2048x2048) — Richly woven Gothic-Victorian Persian/Kilim expedition carpet (deep oxblood, navy, antique gold geometric medallions, ornate triple border & wool knot normal!)
  5. T_HM_Camp_CompassDial_BC.png            (512x512)   — Crisp 32-point antique brass surveyor's compass dial face!

Saved to: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/EntryCampUpgrade_20261225/TexturesV3/
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/EntryCampUpgrade_20261225/TexturesV3")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def load_font(candidates: list[str], size: int):
    for p in candidates:
        fp = Path(p)
        if fp.exists():
            try:
                return ImageFont.truetype(str(fp), size)
            except Exception:
                pass
    return ImageFont.load_default()


FONT_SERIF  = ["C:/Windows/Fonts/georgiai.ttf", "C:/Windows/Fonts/georgiab.ttf", "C:/Windows/Fonts/timesi.ttf", "C:/Windows/Fonts/palai.ttf"]
FONT_TITLE  = ["C:/Windows/Fonts/georgiab.ttf", "C:/Windows/Fonts/timesbd.ttf", "C:/Windows/Fonts/constanb.ttf"]
FONT_SCRIPT = ["C:/Windows/Fonts/segoesc.ttf", "C:/Windows/Fonts/mvboli.ttf", "C:/Windows/Fonts/georgiai.ttf", "C:/Windows/Fonts/timesi.ttf"]


def fbm_periodic(h: int, w: int, octaves: list[tuple[int, float]], seed: int = 42) -> np.ndarray:
    """Fast tileable periodic multi-octave value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    wsum = 0.0
    for freq, amp in octaves:
        grid = rng.random((freq, freq), dtype=np.float32)
        im = Image.fromarray((grid * 255.0).astype(np.uint8), mode="L")
        # Tile 3x3 then resize center crop for 100% seamless periodic interpolation!
        tiled = Image.new("L", (freq * 3, freq * 3))
        for ty in range(3):
            for tx in range(3):
                tiled.paste(im, (tx * freq, ty * freq))
        big = tiled.resize((w * 3, h * 3), Image.BICUBIC)
        crop = np.asarray(big.crop((w, h, w * 2, h * 2)), dtype=np.float32) / 255.0
        acc += crop * amp
        wsum += amp
    return np.clip(acc / max(1e-6, wsum), 0.0, 1.0)


def height_to_normal_dx(height: np.ndarray, strength: float = 3.0) -> Image.Image:
    """Convert 2D float height [0..1] to DirectX-convention UE5 normal map RGB uint8."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = dy  # DirectX green-down convention for UE5!
    nz = np.ones_like(height)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv_l * 0.5 + 0.5), (ny * inv_l * 0.5 + 0.5), (nz * inv_l * 0.5 + 0.5)], axis=-1)
    return Image.fromarray(np.clip(rgb * 255.0, 0, 255).astype(np.uint8), mode="RGB")


def save_orm(ao: np.ndarray, rough: np.ndarray, metal: np.ndarray, path: Path):
    orm = np.stack([np.clip(ao, 0, 1), np.clip(rough, 0, 1), np.clip(metal, 0, 1)], axis=-1)
    Image.fromarray((orm * 255.0).astype(np.uint8), mode="RGB").save(path)


def make_parchment_base(w: int, h: int, seed: int) -> tuple[Image.Image, np.ndarray]:
    """Rich aged calfskin parchment with subtle mottling, foxing spots, fiber tooth & darkened border."""
    n1 = fbm_periodic(h, w, [(4, 0.50), (10, 0.28), (24, 0.14), (64, 0.08)], seed=seed)
    grain = fbm_periodic(h, w, [(96, 0.6), (220, 0.4)], seed=seed + 7)

    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ux = (xx / (w - 1)) * 2.0 - 1.0
    uy = (yy / (h - 1)) * 2.0 - 1.0
    edge = np.maximum(np.abs(ux), np.abs(uy))
    vig = np.clip((edge - 0.72) / 0.28, 0.0, 1.0) ** 1.65

    # Warm antique vellum tone (calibrated to FPSGAME linear color standard — NOT blinding pure white!)
    r = 0.74 - 0.14 * n1 - 0.04 * grain - 0.28 * vig
    g = 0.65 - 0.15 * n1 - 0.04 * grain - 0.27 * vig
    b = 0.48 - 0.15 * n1 - 0.04 * grain - 0.24 * vig

    # Subtle foxing & tea-stain rings
    rng = random.Random(seed + 99)
    for _ in range(18):
        cx = rng.uniform(0.08, 0.92) * w
        cy = rng.uniform(0.08, 0.92) * h
        rad = rng.uniform(18.0, 95.0)
        dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / rad
        stain = np.exp(-dist * dist * 2.2) * rng.uniform(0.05, 0.13)
        r -= stain * 0.65; g -= stain * 0.85; b -= stain * 1.15

    # Faint water-ring coffee stain on map corner
    cx, cy, rad = 0.74 * w, 0.74 * h, min(w, h) * 0.14
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    ring = np.exp(-((dist - rad) / 8.0) ** 2) * 0.14 + np.clip(1.0 - dist / rad, 0, 1) * 0.03
    r -= ring * 0.55; g -= ring * 0.78; b -= ring * 1.05

    rgb = np.stack([np.clip(r, 0.08, 0.86), np.clip(g, 0.06, 0.78), np.clip(b, 0.04, 0.62)], axis=-1)
    im = Image.fromarray((rgb * 255.0).astype(np.uint8), mode="RGB")
    height = np.clip(0.5 + (grain - 0.5) * 0.35 + (n1 - 0.5) * 0.25, 0.0, 1.0)
    return im, height


# ---------------------------------------------------------------------------
# 1. T_HM_Camp_MazeMap_{BC,N,ORM} (2048 x 1536) — Hand-Inked HedgeMaze Cartography!
# ---------------------------------------------------------------------------
def build_maze_map_textures():
    w, h = 2048, 1536
    im, height = make_parchment_base(w, h, seed=3101)
    draw = ImageDraw.Draw(im)

    ink_dark  = (38, 26, 18)
    ink_mid   = (72, 52, 34)
    ink_faint = (118, 94, 66)
    ink_green = (48, 72, 42)
    ink_red   = (142, 30, 24)
    ink_gold  = (146, 112, 46)

    # Ornate cartographic double-line border with latitude/longitude alternating black/cream scale bars!
    m1, m2 = 64, 92
    draw.rectangle([m1, m1, w - m1, h - m1], outline=ink_dark, width=5)
    draw.rectangle([m2, m2, w - m2, h - m2], outline=ink_dark, width=3)
    draw.rectangle([m2 + 8, m2 + 8, w - m2 - 8, h - m2 - 8], outline=ink_mid, width=1)
    step = 80
    for i, x in enumerate(range(m2, w - m2 - step, step)):
        if i % 2 == 0:
            draw.rectangle([x, m1 + 3, x + step, m2 - 3], fill=ink_dark)
            draw.rectangle([x, h - m2 + 3, x + step, h - m1 - 3], fill=ink_dark)
    for i, y in enumerate(range(m2, h - m2 - step, step)):
        if i % 2 == 0:
            draw.rectangle([m1 + 3, y, m2 - 3, y + step], fill=ink_dark)
            draw.rectangle([w - m2 + 3, y, w - m1 - 3, y + step], fill=ink_dark)

    # Subtle rhumb / navigation survey lines radiating across the parchment
    cx_r, cy_r = 1660, 1180
    for deg in range(0, 360, 15):
        rad = math.radians(deg)
        draw.line([(cx_r, cy_r), (cx_r + math.cos(rad) * 2200, cy_r + math.sin(rad) * 2200)], fill=(154, 134, 102), width=1)

    # Cartouche Title Banner (Top Left)
    f_title = load_font(FONT_TITLE, 52)
    f_sub   = load_font(FONT_SERIF, 28)
    f_lbl   = load_font(FONT_SERIF, 24)
    f_note  = load_font(FONT_SCRIPT, 26)
    f_tiny  = load_font(FONT_SERIF, 18)

    draw.rectangle([136, 128, 868, 266], fill=(208, 186, 146), outline=ink_dark, width=3)
    draw.rectangle([144, 136, 860, 258], outline=ink_mid, width=2)
    draw.text((168, 148), "THE HEDGE LABYRINTH", fill=ink_dark, font=f_title)
    draw.text((172, 212), "Expedition Field Survey  —  Sector Camp 00 to Sanctum", fill=ink_mid, font=f_sub)

    # --- ACTUAL HEDGEMAZE DUNGEON CARTOGRAPHY ---
    # 1) Circular Entry Camp 00 on West (center 365, 795, radius 165)
    camp_x, camp_y, camp_r = 365, 795, 158
    # Outer hedge wall hatch ring
    for a_deg in range(0, 360, 5):
        if -18 <= a_deg <= 18 or a_deg >= 342:
            continue  # East Gate opening!
        a = math.radians(a_deg)
        p0 = (camp_x + math.cos(a) * (camp_r - 12), camp_y + math.sin(a) * (camp_r - 12))
        p1 = (camp_x + math.cos(a) * (camp_r + 18), camp_y + math.sin(a) * (camp_r + 18))
        draw.line([p0, p1], fill=ink_green, width=4)
    draw.arc([camp_x - camp_r, camp_y - camp_r, camp_x + camp_r, camp_y + camp_r], 18, 342, fill=ink_dark, width=5)
    draw.arc([camp_x - camp_r - 14, camp_y - camp_r - 14, camp_x + camp_r + 14, camp_y + camp_r + 14], 18, 342, fill=ink_green, width=3)
    # Central Shrine Dais compass star inside Camp 00
    draw.ellipse([camp_x - 36, camp_y - 36, camp_x + 36, camp_y + 36], outline=ink_dark, width=3)
    draw.ellipse([camp_x - 24, camp_y - 24, camp_x + 24, camp_y + 24], outline=ink_mid, width=2)
    for k in range(8):
        ang = k * math.pi / 4.0
        draw.line([(camp_x, camp_y), (camp_x + math.cos(ang) * 34, camp_y + math.sin(ang) * 34)], fill=ink_dark, width=2)
    # Mini Tent symbols & Campfire inside Camp 00
    draw.polygon([(270, 688), (332, 658), (350, 706), (288, 736)], outline=ink_dark, fill=(176, 162, 128))
    draw.polygon([(388, 868), (448, 898), (424, 944), (364, 914)], outline=ink_dark, fill=(182, 158, 124))
    draw.ellipse([282, 836, 304, 858], fill=ink_red, outline=ink_dark, width=2)
    draw.text((284, 972), "CAMP 00 (SAFE HAVEN)", fill=ink_dark, font=f_lbl)

    # 2) East Gate + T1 Entry Courtyard + Multi-Lane Labyrinth Rooms & Corridors!
    rooms = [
        # (x0, y0, x1, y1, name, is_boss, has_danger)
        (580,  720,  730,  870, "T1 GATE COURT", False, False),
        (830,  440, 1020,  600, "CLOISTER BAY", False, False),
        (830,  710, 1000,  880, "CENTRAL CROSS", False, True),
        (830,  980, 1030, 1140, "BROKEN BRIDGE?", False, True),
        (1140, 330, 1340,  510, "THORN BELL", True,  True),
        (1150, 620, 1320,  780, "TEA GAZEBO", False, True),
        (1150, 880, 1330, 1040, "SUNKEN RILL", False, False),
        (1460, 440, 1640,  610, "WHISPER STELE", True,  True),
        (1460, 740, 1630,  900, "HIDDEN CRYPT", False, True),
        (1740, 580, 1910,  770, "ROOT SANCTUM", True,  True),
    ]
    # Draw connecting double-walled hedge corridors!
    corridors = [
        ((520, 795), (580, 795)),
        ((730, 795), (830, 795)),
        ((655, 720), (655, 520), (830, 520)),
        ((655, 870), (655, 1060), (830, 1060)),
        ((925, 600), (925, 710)),
        ((925, 880), (925, 980)),
        ((1020, 520), (1080, 520), (1080, 420), (1140, 420)),
        ((1000, 795), (1080, 795), (1080, 700), (1150, 700)),
        ((1030, 1060), (1095, 1060), (1095, 960), (1150, 960)),
        ((1235, 510), (1235, 620)),
        ((1235, 780), (1235, 880)),
        ((1340, 420), (1400, 420), (1400, 525), (1460, 525)),
        ((1320, 700), (1400, 700), (1400, 820), (1460, 820)),
        ((1330, 960), (1545, 960), (1545, 900)),
        ((1640, 525), (1695, 525), (1695, 675), (1740, 675)),
        ((1630, 820), (1695, 820), (1695, 675)),
    ]
    for path in corridors:
        # Outer dark hedge shading + clear corridor interior
        for i in range(len(path) - 1):
            draw.line([path[i], path[i + 1]], fill=ink_green, width=30)
            draw.line([path[i], path[i + 1]], fill=ink_dark, width=22)
            draw.line([path[i], path[i + 1]], fill=(198, 176, 138), width=14)

    # Draw rooms with thick hedge hatching, architectural ticks & labels
    rng_h = random.Random(3102)
    for x0, y0, x1, y1, name, is_boss, is_danger in rooms:
        # Hedge bush stipple around room walls
        draw.rectangle([x0 - 12, y0 - 12, x1 + 12, y1 + 12], fill=(154, 152, 114), outline=ink_green, width=2)
        draw.rectangle([x0, y0, x1, y1], fill=(204, 182, 144), outline=ink_dark, width=4)
        # Subtle stone tile cross-hatching inside courtyard
        for gx in range(x0 + 24, x1, 28):
            draw.line([(gx, y0 + 4), (gx, y1 - 4)], fill=(180, 158, 122), width=1)
        for gy in range(y0 + 24, y1, 28):
            draw.line([(x0 + 4, gy), (x1 - 4, gy)], fill=(180, 158, 122), width=1)
        # Boss sigil star or courtyard fountain marker
        mx, my = (x0 + x1) // 2, (y0 + y1) // 2
        if is_boss:
            draw.ellipse([mx - 26, my - 26, mx + 26, my + 26], outline=ink_red, width=3)
            for k in range(6):
                a0 = k * math.pi / 3.0
                a1 = (k + 2) * math.pi / 3.0
                draw.line([(mx + 22 * math.cos(a0), my + 22 * math.sin(a0)), (mx + 22 * math.cos(a1), my + 22 * math.sin(a1))], fill=ink_red, width=2)
        else:
            draw.rectangle([mx - 10, my - 10, mx + 10, my + 10], outline=ink_mid, width=2)
        draw.text((x0 + 10, y0 + 8), name, fill=ink_dark, font=f_tiny)
        if is_danger:
            # Hand-drawn sketchy crimson warning circle & X!
            draw.arc([x0 - 20, y0 - 18, x1 + 22, y1 + 20], 10, 345, fill=ink_red, width=3)

    # Dashed crimson expedition scouting route from Camp 00 -> T1 -> Central -> Tea Gazebo -> Sanctum!
    route = [(365, 795), (655, 795), (915, 795), (1080, 795), (1080, 700), (1235, 700), (1400, 700), (1400, 525), (1550, 525), (1695, 525), (1695, 675), (1825, 675)]
    for i in range(len(route) - 1):
        p0, p1 = route[i], route[i + 1]
        dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        steps = max(1, int(dist / 22))
        for s in range(0, steps, 2):
            t0 = s / float(steps); t1 = min(1.0, (s + 1.1) / float(steps))
            draw.line([(p0[0] + (p1[0] - p0[0]) * t0, p0[1] + (p1[1] - p0[1]) * t0),
                       (p0[0] + (p1[0] - p0[0]) * t1, p0[1] + (p1[1] - p0[1]) * t1)], fill=ink_red, width=5)
    # Bold hand-inked crimson "X" at Sanctum
    draw.line([(1790, 640), (1860, 710)], fill=ink_red, width=7)
    draw.line([(1860, 640), (1790, 710)], fill=ink_red, width=7)

    # Ornate 16-Point Inked Compass Rose (Bottom Right at 1660, 1180)
    r_outer, r_mid = 165, 115
    draw.ellipse([cx_r - r_outer, cy_r - r_outer, cx_r + r_outer, cy_r + r_outer], outline=ink_dark, width=4)
    draw.ellipse([cx_r - r_outer + 12, cy_r - r_outer + 12, cx_r + r_outer - 12, cy_r + r_outer - 12], outline=ink_mid, width=2)
    for k in range(16):
        ang = math.radians(k * 22.5)
        r_tip = r_outer - 6 if (k % 4 == 0) else (r_mid if (k % 2 == 0) else 76)
        r_base = 22
        a_l = ang - math.radians(10)
        a_r = ang + math.radians(10)
        tip = (cx_r + math.cos(ang) * r_tip, cy_r + math.sin(ang) * r_tip)
        pl  = (cx_r + math.cos(a_l) * r_base, cy_r + math.sin(a_l) * r_base)
        pr  = (cx_r + math.cos(a_r) * r_base, cy_r + math.sin(a_r) * r_base)
        draw.polygon([(cx_r, cy_r), pl, tip], fill=ink_dark if k % 4 == 0 else ink_mid)
        draw.polygon([(cx_r, cy_r), pr, tip], fill=ink_gold if k % 4 == 0 else (188, 166, 128), outline=ink_dark)
    draw.ellipse([cx_r - 16, cy_r - 16, cx_r + 16, cy_r + 16], fill=ink_red, outline=ink_dark, width=3)
    draw.text((cx_r - 14, cy_r - r_outer - 42), "N", fill=ink_dark, font=f_title)
    draw.text((cx_r + r_outer + 12, cy_r - 22), "E", fill=ink_dark, font=f_sub)
    draw.text((cx_r - 10, cy_r + r_outer + 8), "S", fill=ink_dark, font=f_sub)
    draw.text((cx_r - r_outer - 38, cy_r - 22), "W", fill=ink_dark, font=f_sub)

    # Handwritten Expedition Margin Notes & Legend (Bottom Left + Top Right)
    notes_bl = [
        "Field Notes — 14th Night:",
        "• Hedges shift after midnight; follow iron sconces.",
        "• Abyssal bridge on South lane — DO NOT LEAP!",
        "• Pale Ghost Roses bloom near Whispering Stele.",
        "• Never answer the bell at the Midnight Tea Court.",
    ]
    for idx, line in enumerate(notes_bl):
        col = ink_red if idx in (2, 4) else ink_dark
        draw.text((146, 1142 + idx * 44), line, fill=col, font=f_note)

    # Top-right inked botanical thorn-rose sketch & scale bar
    draw.rectangle([1440, 134, 1900, 310], outline=ink_mid, width=2)
    draw.text((1462, 148), "SURVEY SCALE (PACES)", fill=ink_dark, font=f_lbl)
    draw.line([(1466, 204), (1866, 204)], fill=ink_dark, width=4)
    for si in range(5):
        sx = 1466 + si * 100
        draw.line([(sx, 192), (sx, 216)], fill=ink_dark, width=3)
        draw.text((sx - 8, 222), str(si * 50), fill=ink_mid, font=f_tiny)
    draw.text((1466, 260), "Sealed by Quartermaster's Guild", fill=ink_red, font=f_note)

    # Folded map quadrant crease lines (subtle darkening + real normal-map ridge!)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    crease_h = np.zeros((h, w), dtype=np.float32)
    for fx in (w * 0.33, w * 0.67):
        d = np.abs(xx - fx)
        crease_h += np.exp(-(d / 7.0) ** 2) * 0.45
    for fy in (h * 0.50,):
        d = np.abs(yy - fy)
        crease_h += np.exp(-(d / 7.0) ** 2) * 0.45

    arr = np.asarray(im, dtype=np.float32) / 255.0
    arr *= (1.0 - crease_h[:, :, None] * 0.24)
    Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(OUT_DIR / "T_HM_Camp_MazeMap_BC.png")

    h_tot = np.clip(height + crease_h * 0.40, 0.0, 1.0)
    height_to_normal_dx(h_tot, strength=4.2).save(OUT_DIR / "T_HM_Camp_MazeMap_N.png")
    ao = np.clip(1.0 - crease_h * 0.35, 0.55, 1.0)
    rough = np.clip(0.84 - crease_h * 0.08 + (height - 0.5) * 0.12, 0.72, 0.94)
    save_orm(ao, rough, np.zeros_like(ao), OUT_DIR / "T_HM_Camp_MazeMap_ORM.png")
    print("[TEX_V3] Built T_HM_Camp_MazeMap_{BC,N,ORM} (2048x1536)", flush=True)


# ---------------------------------------------------------------------------
# 2. T_HM_Camp_OpenJournal_{BC,N,ORM} (2048 x 1024) — Illuminated 2-Page Field Journal!
# ---------------------------------------------------------------------------
def build_open_journal_textures():
    w, h = 2048, 1024
    im, height = make_parchment_base(w, h, seed=3202)
    draw = ImageDraw.Draw(im)

    ink_dark = (34, 24, 18)
    ink_mid  = (78, 56, 38)
    ink_red  = (146, 28, 24)
    ink_teal = (36, 86, 78)
    ink_gold = (158, 122, 46)

    f_hdr   = load_font(FONT_TITLE, 36)
    f_drop  = load_font(FONT_TITLE, 92)
    f_body  = load_font(FONT_SCRIPT, 26)
    f_small = load_font(FONT_SERIF, 22)

    # Ruled page borders & faint writing guide lines on BOTH Left & Right pages
    for px0, px1 in ((82, 956), (1092, 1966)):
        draw.rectangle([px0, 68, px1, h - 68], outline=ink_mid, width=3)
        draw.rectangle([px0 + 8, 76, px1 - 8, h - 76], outline=(156, 134, 102), width=1)
        for ly in range(180, h - 100, 44):
            draw.line([(px0 + 26, ly), (px1 - 26, ly)], fill=(178, 158, 126), width=1)

    # === LEFT PAGE: Expedition Ledger & Illuminated Botanical Ghost Rose Notes ===
    draw.text((118, 92), "EXPEDITION JOURNAL — FOLIO XIV", fill=ink_red, font=f_hdr)
    draw.line([(116, 146), (920, 146)], fill=ink_dark, width=3)

    # Illuminated Gothic Drop-Cap "T"
    draw.rectangle([120, 174, 232, 288], fill=(156, 36, 30), outline=ink_gold, width=4)
    draw.rectangle([128, 182, 224, 280], outline=ink_dark, width=2)
    draw.text((146, 182), "T", fill=(236, 214, 156), font=f_drop)

    left_lines = [
        (252, 184, "he labyrinth walls drank the"),
        (252, 228, "rain before dusk. Four stone"),
        (252, 272, "runes still hum behind yew."),
        (122, 330, "Supplies logged at Camp 00:"),
        (134, 374, "  - Lamp oil flasks ........... XII"),
        (134, 418, "  - Iron pitons & rope ........ VIII"),
        (134, 462, "  - Dried rations & salt ...... XIX"),
        (134, 506, "  - Silver bell-charms ........ III"),
    ]
    for x, y, txt in left_lines:
        draw.text((x, y), txt, fill=ink_dark, font=f_body)

    # Inked Botanical Illustration of Ghost Rose (Lower Left Page!)
    bx0, by0, bx1, by1 = 136, 566, 906, 916
    draw.rectangle([bx0, by0, bx1, by1], fill=(208, 188, 152), outline=ink_mid, width=2)
    # Stem & thorns
    stem = [(310, 892), (324, 816), (312, 742), (330, 676), (322, 622)]
    for i in range(len(stem) - 1):
        draw.line([stem[i], stem[i + 1]], fill=ink_dark, width=5)
    for tx, ty, dx in [(318, 848, 18), (318, 780, -20), (322, 712, 18)]:
        draw.polygon([(tx, ty), (tx + dx, ty - 10), (tx, ty - 14)], fill=ink_dark)
    # Leaves
    for lx, ly, ang in [(318, 822, -32), (324, 746, 38), (314, 704, -44)]:
        ar = math.radians(ang)
        tip = (lx + math.cos(ar) * 74, ly + math.sin(ar) * 74)
        p1  = (lx + math.cos(ar - 0.45) * 42, ly + math.sin(ar - 0.45) * 42)
        p2  = (lx + math.cos(ar + 0.45) * 42, ly + math.sin(ar + 0.45) * 42)
        draw.polygon([(lx, ly), p1, tip, p2], fill=(112, 126, 98), outline=ink_dark)
    # Layered Pale Cyan-Inked Ghost Rose Bloom
    rx, ry = 322, 624
    for ring_r, col in [(48, (158, 184, 178)), (34, (194, 212, 206)), (20, (224, 232, 224))]:
        for k in range(6):
            a = k * math.pi / 3.0 + ring_r * 0.05
            px = rx + math.cos(a) * (ring_r * 0.45)
            py = ry + math.sin(a) * (ring_r * 0.45)
            draw.ellipse([px - ring_r * 0.55, py - ring_r * 0.55, px + ring_r * 0.55, py + ring_r * 0.55], fill=col, outline=ink_teal, width=2)
    draw.text((436, 594), "FIG. III — ROSA SPECTRALIS", fill=ink_teal, font=f_small)
    draw.text((436, 636), "Emits cold cyan glow after", fill=ink_dark, font=f_body)
    draw.text((436, 680), "midnight. Cut stem cleanly", fill=ink_dark, font=f_body)
    draw.text((436, 724), "below 2nd thorn; wear", fill=ink_dark, font=f_body)
    draw.text((436, 768), "thick leather gauntlets.", fill=ink_dark, font=f_body)
    draw.text((436, 830), "WARNING: Spurs drain SAN!", fill=ink_red, font=f_body)

    # === RIGHT PAGE: Courtyard Diagram, Lantern Mechanism & Field Warnings ===
    draw.text((1128, 92), "SANCTUM ACCESS & WARNINGS", fill=ink_dark, font=f_hdr)
    draw.line([(1126, 146), (1930, 146)], fill=ink_dark, width=3)

    # Top diagram: Archway & Rune Stele schematic
    dx0, dy0, dx1, dy1 = 1134, 174, 1924, 518
    draw.rectangle([dx0, dy0, dx1, dy1], fill=(206, 186, 150), outline=ink_mid, width=2)
    # Sketched Gothic Rune Tablet
    sx, sy = 1310, 355
    draw.rectangle([sx - 82, sy - 120, sx + 82, sy + 130], outline=ink_dark, width=4)
    draw.arc([sx - 64, sy - 102, sx + 64, sy + 26], 180, 360, fill=ink_dark, width=3)
    draw.ellipse([sx - 38, sy - 76, sx + 38, sy], outline=ink_red, width=3)
    for k in range(8):
        a = k * math.pi / 4.0
        draw.line([(sx, sy - 38), (sx + math.cos(a) * 36, sy - 38 + math.sin(a) * 36)], fill=ink_red, width=2)
    draw.rectangle([sx - 56, sy + 12, sx + 56, sy + 108], outline=ink_mid, width=2)
    # Sketched Compass / Key Geometry on right half of box
    kx, ky = 1690, 344
    for rr in (104, 78, 42):
        draw.ellipse([kx - rr, ky - rr, kx + rr, ky + rr], outline=ink_dark, width=2)
    for k in range(12):
        a = k * math.pi / 6.0
        draw.line([(kx + math.cos(a) * 42, ky + math.sin(a) * 42), (kx + math.cos(a) * 104, ky + math.sin(a) * 104)], fill=ink_mid, width=2)
    draw.polygon([(kx, ky - 96), (kx + 22, ky), (kx, ky + 96), (kx - 22, ky)], outline=ink_red, width=3)
    draw.text((1172, 482), "Fig. IV: Perimeter Rune Seal", fill=ink_mid, font=f_small)
    draw.text((1556, 482), "Fig. V: Shrine Dais Alignment", fill=ink_mid, font=f_small)

    right_lines = [
        (1134, 554, "1. Keep all five perimeter sconces lit."),
        (1134, 598, "2. Do not cross the cracked stone bridge"),
        (1134, 642, "   without a heavy timber repair span."),
        (1134, 686, "3. If porcelain guests turn their heads,"),
        (1134, 730, "   DO NOT ring the brass table bell!"),
        (1134, 796, "— Quartermaster Vane, Watch IV"),
    ]
    for idx, (x, y, txt) in enumerate(right_lines):
        col = ink_red if idx in (3, 4) else ink_dark
        draw.text((x, y), txt, fill=col, font=f_body)

    # Red guild wax seal stamp in bottom right corner
    wx, wy = 1830, 846
    draw.ellipse([wx - 54, wy - 54, wx + 54, wy + 54], fill=(138, 24, 22), outline=(84, 12, 12), width=5)
    draw.ellipse([wx - 38, wy - 38, wx + 38, wy + 38], outline=(196, 94, 76), width=2)
    draw.text((wx - 20, wy - 22), "HM", fill=(224, 180, 140), font=f_small)

    # Strong realistic spine-gutter shadow down the exact center (X = 1024)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d_gut = np.abs(xx - w * 0.5)
    gutter_ao = np.clip(1.0 - np.exp(-(d_gut / 64.0) ** 1.5) * 0.62, 0.35, 1.0)
    arr = (np.asarray(im, dtype=np.float32) / 255.0) * gutter_ao[:, :, None]
    Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(OUT_DIR / "T_HM_Camp_OpenJournal_BC.png")

    h_tot = np.clip(height - np.exp(-(d_gut / 44.0) ** 2) * 0.35, 0.0, 1.0)
    height_to_normal_dx(h_tot, strength=3.6).save(OUT_DIR / "T_HM_Camp_OpenJournal_N.png")
    rough = np.clip(0.84 + (height - 0.5) * 0.14, 0.72, 0.94)
    save_orm(gutter_ao, rough, np.zeros_like(gutter_ao), OUT_DIR / "T_HM_Camp_OpenJournal_ORM.png")
    print("[TEX_V3] Built T_HM_Camp_OpenJournal_{BC,N,ORM} (2048x1024)", flush=True)


# ---------------------------------------------------------------------------
# 3. T_HM_Camp_HeavyCanvas_{BC,N,ORM} (2048 x 2048 Seamless Orthogonal Duck Canvas!)
#    ZERO diagonal corduroy stripes! Authentic plain-weave heavy expedition tent cloth!
# ---------------------------------------------------------------------------
def build_heavy_canvas_textures():
    n = 2048
    # Orthogonal cotton-duck warp & weft plain weave (256 threads across 2048px -> 8px per thread!)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    freq = 256.0 * math.tau / float(n)
    wx = np.sin(xx * freq)
    wy = np.sin(yy * freq)
    # Checkerboard over-under plain weave height!
    checker = np.sin(xx * freq * 0.5) * np.sin(yy * freq * 0.5)
    plain_weave = 0.5 + 0.22 * wx + 0.22 * wy + 0.14 * checker

    # Natural slubbing (occasional thicker warp & weft cotton yarns!)
    rng = np.random.default_rng(3303)
    slub_x = rng.normal(0.0, 0.055, (1, n // 4)).astype(np.float32)
    slub_y = rng.normal(0.0, 0.055, (n // 4, 1)).astype(np.float32)
    slub_x = np.repeat(slub_x, 4, axis=1)
    slub_y = np.repeat(slub_y, 4, axis=0)
    slub = np.clip(slub_x + slub_y, -0.14, 0.14)

    # Organic rain/weather cloth mottling & soft fold creases (100% tileable periodic FBM!)
    mottle = fbm_periodic(n, n, [(4, 0.42), (10, 0.28), (24, 0.18), (64, 0.12)], seed=3304)
    micro  = fbm_periodic(n, n, [(128, 0.65), (256, 0.35)], seed=3305)

    # Neutral mid-grey calibrated albedo (designed to multiply cleanly with Workshop Olive & Quartermaster Umber tints!)
    lum = np.clip(0.68 + (plain_weave - 0.5) * 0.16 + slub * 0.55 + (mottle - 0.5) * 0.24 + (micro - 0.5) * 0.08, 0.30, 0.94)
    # Subtle warm/cool natural fiber variation
    bc = np.stack([lum * 1.02, lum * 1.00, lum * 0.94], axis=-1)
    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(OUT_DIR / "T_HM_Camp_HeavyCanvas_BC.png")

    h_map = np.clip(plain_weave * 0.52 + mottle * 0.32 + micro * 0.16 + slub * 0.40, 0.0, 1.0)
    height_to_normal_dx(h_map, strength=5.0).save(OUT_DIR / "T_HM_Camp_HeavyCanvas_N.png")

    ao = np.clip(0.76 + (plain_weave - 0.5) * 0.32 + (mottle - 0.5) * 0.16, 0.48, 1.0)
    rough = np.clip(0.86 + (0.5 - mottle) * 0.12 + (0.5 - plain_weave) * 0.08, 0.76, 0.96)
    save_orm(ao, rough, np.zeros_like(ao), OUT_DIR / "T_HM_Camp_HeavyCanvas_ORM.png")
    print("[TEX_V3] Built T_HM_Camp_HeavyCanvas_{BC,N,ORM} (2048x2048 Seamless Orthogonal Duck Canvas)", flush=True)


# ---------------------------------------------------------------------------
# 4. T_HM_Camp_KilimRug_{BC,N,ORM} (2048 x 2048) — Authentic Woven Gothic-Victorian Kilim Carpet!
# ---------------------------------------------------------------------------
def build_kilim_rug_textures():
    n = 2048
    im = Image.new("RGB", (n, n), (96, 28, 24))
    draw = ImageDraw.Draw(im)

    c_crimson = (104, 26, 22)
    c_wine    = (64, 16, 18)
    c_navy    = (24, 32, 48)
    c_gold    = (166, 128, 66)
    c_ivory   = (194, 174, 138)
    c_olive   = (58, 72, 46)

    # Outer guard borders + rich navy main geometric border + inner gold Greek-key band
    draw.rectangle([0, 0, n - 1, n - 1], fill=c_wine)
    draw.rectangle([42, 42, n - 43, n - 43], fill=c_gold)
    draw.rectangle([58, 58, n - 59, n - 59], fill=c_navy)
    draw.rectangle([232, 232, n - 233, n - 233], fill=c_gold)
    draw.rectangle([252, 252, n - 253, n - 253], fill=c_ivory)
    draw.rectangle([272, 272, n - 273, n - 273], fill=c_wine)
    draw.rectangle([308, 308, n - 309, n - 309], fill=c_crimson)

    # Repeating symmetric Kilim stepped diamond motifs along all 4 sides of the navy border!
    for pos in np.linspace(145, n - 145, 15):
        pos = int(round(pos))
        for cx, cy in ((pos, 145), (pos, n - 145), (145, pos), (n - 145, pos)):
            draw.polygon([(cx, cy - 58), (cx + 52, cy), (cx, cy + 58), (cx - 52, cy)], fill=c_crimson, outline=c_gold)
            draw.polygon([(cx, cy - 34), (cx + 30, cy), (cx, cy + 34), (cx - 30, cy)], fill=c_ivory)
            draw.polygon([(cx, cy - 16), (cx + 14, cy), (cx, cy + 16), (cx - 14, cy)], fill=c_olive)

    # Corner spandrel stepped triangles inside main crimson field
    for sx, sy in ((308, 308), (n - 308, 308), (308, n - 308), (n - 308, n - 308)):
        dx = 1 if sx < n // 2 else -1
        dy = 1 if sy < n // 2 else -1
        draw.polygon([(sx, sy), (sx + dx * 320, sy), (sx, sy + dy * 320)], fill=c_navy, outline=c_gold)
        draw.polygon([(sx, sy), (sx + dx * 220, sy), (sx, sy + dy * 220)], fill=c_olive, outline=c_ivory)
        draw.polygon([(sx, sy), (sx + dx * 120, sy), (sx, sy + dy * 120)], fill=c_gold)

    # Subtle woven trellis diamond lattice across the crimson center field
    for gy in range(360, n - 360, 110):
        for gx in range(360, n - 360, 110):
            draw.polygon([(gx, gy - 34), (gx + 34, gy), (gx, gy + 34), (gx - 34, gy)], outline=c_wine)
            draw.ellipse([gx - 8, gy - 8, gx + 8, gy + 8], fill=c_gold)

    # Grand Stepped Central Gothic-Kilim Medallion (center 1024, 1024)
    c = n // 2
    for rad_x, rad_y, col in [
        (460, 560, c_gold), (430, 528, c_navy), (350, 435, c_ivory),
        (312, 390, c_wine), (225, 285, c_crimson), (145, 185, c_gold), (82, 105, c_navy),
    ]:
        pts = [
            (c, c - rad_y), (c + rad_x * 0.45, c - rad_y * 0.72), (c + rad_x, c),
            (c + rad_x * 0.45, c + rad_y * 0.72), (c, c + rad_y),
            (c - rad_x * 0.45, c + rad_y * 0.72), (c - rad_x, c), (c - rad_x * 0.45, c - rad_y * 0.72),
        ]
        draw.polygon(pts, fill=col, outline=c_wine)
    # 8-point central star
    for k in range(8):
        a = k * math.pi / 4.0
        draw.line([(c, c), (c + math.cos(a) * 120, c + math.sin(a) * 120)], fill=c_ivory, width=8)

    # Apply woven wool-knot fiber texture + realistic foot-traffic wear patina!
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    knot_x = np.sin(xx * (340.0 * math.tau / n))
    knot_y = np.sin(yy * (220.0 * math.tau / n))
    weave = 0.5 + 0.25 * knot_x + 0.25 * knot_y
    wear = fbm_periodic(n, n, [(5, 0.5), (14, 0.3), (48, 0.2)], seed=3404)

    arr = np.asarray(im, dtype=np.float32) / 255.0
    # Slight dusty aged patina & woven fiber variation
    arr = arr * lerp_arr(0.76, 1.12, wear)[:, :, None] * lerp_arr(0.86, 1.10, weave)[:, :, None]
    arr = arr * 0.90 + 0.03 * (1.0 - wear[:, :, None])  # subtle antique dust in worn spots
    Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(OUT_DIR / "T_HM_Camp_KilimRug_BC.png")

    h_map = np.clip(weave * 0.65 + wear * 0.35, 0.0, 1.0)
    height_to_normal_dx(h_map, strength=4.5).save(OUT_DIR / "T_HM_Camp_KilimRug_N.png")
    ao = np.clip(0.72 + weave * 0.28, 0.45, 1.0)
    rough = np.clip(0.88 + (0.5 - wear) * 0.10, 0.80, 0.96)
    save_orm(ao, rough, np.zeros_like(ao), OUT_DIR / "T_HM_Camp_KilimRug_ORM.png")
    print("[TEX_V3] Built T_HM_Camp_KilimRug_{BC,N,ORM} (2048x2048 Authentic Woven Kilim Carpet)", flush=True)


def lerp_arr(a: float, b: float, t: np.ndarray) -> np.ndarray:
    return a + (b - a) * t


# ---------------------------------------------------------------------------
# 5. T_HM_Camp_CompassDial_BC (512 x 512) — Crisp 32-Point Antique Brass Compass Face!
# ---------------------------------------------------------------------------
def build_compass_dial_texture():
    n = 512
    im, _ = make_parchment_base(n, n, seed=3505)
    draw = ImageDraw.Draw(im)
    c = n // 2
    ink = (28, 22, 18)
    red = (156, 26, 22)
    gold = (158, 122, 48)
    f_card = load_font(FONT_TITLE, 40)
    f_sub  = load_font(FONT_SERIF, 22)

    draw.ellipse([16, 16, n - 16, n - 16], outline=ink, width=6)
    draw.ellipse([36, 36, n - 36, n - 36], outline=ink, width=3)
    draw.ellipse([92, 92, n - 92, n - 92], outline=gold, width=2)
    for deg in range(0, 360, 5):
        a = math.radians(deg)
        r0 = 220 if deg % 30 == 0 else (228 if deg % 10 == 0 else 234)
        w_l = 3 if deg % 30 == 0 else 1
        draw.line([(c + math.cos(a) * r0, c + math.sin(a) * r0), (c + math.cos(a) * 240, c + math.sin(a) * 240)], fill=ink, width=w_l)
    for k in range(8):
        a = math.radians(k * 45)
        r_tip = 158 if k % 2 == 0 else 112
        tip = (c + math.cos(a) * r_tip, c + math.sin(a) * r_tip)
        pl = (c + math.cos(a - 0.25) * 26, c + math.sin(a - 0.25) * 26)
        pr = (c + math.cos(a + 0.25) * 26, c + math.sin(a + 0.25) * 26)
        draw.polygon([(c, c), pl, tip], fill=red if k == 6 else ink)
        draw.polygon([(c, c), pr, tip], fill=gold, outline=ink)
    draw.text((c - 15, 42), "N", fill=red, font=f_card)
    draw.text((c - 12, n - 86), "S", fill=ink, font=f_card)
    draw.text((n - 78, c - 22), "E", fill=ink, font=f_card)
    draw.text((42, c - 22), "W", fill=ink, font=f_card)
    for lbl, x, y in [("NE", 362, 108), ("SE", 362, 376), ("SW", 112, 376), ("NW", 108, 108)]:
        draw.text((x, y), lbl, fill=ink, font=f_sub)
    im.save(OUT_DIR / "T_HM_Camp_CompassDial_BC.png")
    print("[TEX_V3] Built T_HM_Camp_CompassDial_BC (512x512)", flush=True)


def main():
    build_maze_map_textures()
    build_open_journal_textures()
    build_heavy_canvas_textures()
    build_kilim_rug_textures()
    build_compass_dial_texture()
    print("ENTRY_CAMP_V3_TEXTURES_OK", str(OUT_DIR), flush=True)


if __name__ == "__main__":
    main()
