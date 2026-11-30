"""Generate crisp AAA PBR textures for HillsVillageMagicShop Characters:
  1. Female Elf Archmage — Upgraded Ornate Purple Archmage Robe (T_EM_*)
     - T_EM_Fabric_{BC,ORM,N}      (1024x1024 seamless deep royal amethyst velvet + crisp supersampled gothic-astral jacquard damask)
     - T_EM_Skirt_{BC,ORM,N}       (2048x2048 exact BlueMageRobe RobeSkirt UV match: royal amethyst jacquard + midnight-indigo pleat shadows + sweeping tiered antique-gold celestial hem & vertical placket embroidery)
     - T_EM_Embroidery_{BC,ORM,N}  (2048x512 exact RobeEmbroidery/RobeCuffs UV strip: deep velvet + rich antique champagne-gold celestial star-and-crescent filigree bullion embroidery)
     - T_EM_Lining_{BC,ORM,N}      (512x512 deep midnight-indigo silk satin lining)
     - T_EM_Leather_{BC,ORM,N}     (1024x1024 dark aubergine fine-grain saddle leather for corset belt & boots)
     - T_EM_Gold_{BC,ORM,N}        (512x512 tarnished antique champagne gold filigree metal)
     - T_EM_Amethyst_{BC,ORM,N}    (512x512 deep faceted royal violet amethyst crystal)
  2. Male Elf Apprentice — Simple Deep-Plum & Unbleached-Linen Short Robe (T_EA_*)
     - T_EA_Robe_{BC,ORM,N}        (1024x1024 matte weathered deep plum-slate coarse woven wool twill)
     - T_EA_Trim_{BC,ORM,N}        (1024x256 modest antique-gold woven diamond-and-bar border on deep plum wool)
     - T_EA_Linen_{BC,ORM,N}       (recalibrated unbleached oatmeal flax linen from Blacksmith weave)
     - T_EA_Trousers_{BC,ORM,N}    (dark charcoal-umber wool twill)
     - T_EA_Leather_{BC,ORM,N}     (worn chestnut saddle leather for baldric, belt & spell pouches)
     - T_EA_Boot_{BC,ORM,N} / T_EA_Sole_{BC,ORM,N} / T_EA_Brass_{BC,ORM,N} / T_EA_Scroll_{BC,ORM,N} / T_EA_Thread_{BC,ORM,N}
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

PROJECT = Path("D:/FPS3D/FPSGAME")
BLACKSMITH_TEX = PROJECT / "SourceAssets/VillageBlacksmithNPC20261118/BodyOutfit/Textures"
BLUEMAGE_TEX = PROJECT / "SourceAssets/BlueMageRobe20261018/Textures"
ROBE_SOFT_TEX = PROJECT / "SourceAssets/BlueMageRobe20261018/FPSoftSleeves20261020/Textures"
PROD_CHARS = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters")
MAGE_TEX = PROD_CHARS / "Mage/Textures"
APPR_TEX = PROD_CHARS / "Apprentice/Textures"
MAGE_TEX.mkdir(parents=True, exist_ok=True)
APPR_TEX.mkdir(parents=True, exist_ok=True)


def height_to_normal_dx(height_f: np.ndarray, strength: float = 2.8) -> np.ndarray:
    """Convert [0,1] float heightmap to DirectX Normal map (UE green-down)."""
    gy, gx = np.gradient(height_f)
    nx = -gx * strength
    ny = gy * strength
    nz = np.ones_like(height_f)
    mag = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    r = np.clip((nx / mag * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    g = np.clip((ny / mag * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    b = np.clip((nz / mag * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    return np.stack([r, g, b], axis=-1)


def _save_rgb(arr_u8: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr_u8.astype(np.uint8), "RGB").save(path, "PNG")


def _load_rgb_f(path: Path, size: tuple[int, int] | None = None) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if size is not None and im.size != size:
        im = im.resize(size, Image.Resampling.BICUBIC)
    return np.asarray(im, dtype=np.float32) / 255.0


def _recolor_bc(src: Path, dst: Path, target_rgb: tuple[float, float, float], contrast: float = 1.08, desat: float = 0.0) -> None:
    arr = _load_rgb_f(src)
    if desat > 1e-3:
        luma = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2])[:, :, None]
        arr = arr * (1.0 - desat) + luma * desat
    mean = np.maximum(arr.mean(axis=(0, 1)), 1e-4)
    tinted = np.clip(arr * (np.asarray(target_rgb, dtype=np.float32) / mean)[None, None, :], 0.0, 1.0)
    if abs(contrast - 1.0) > 1e-3:
        im = ImageEnhance.Contrast(Image.fromarray((tinted * 255).astype(np.uint8), "RGB")).enhance(contrast)
        tinted = np.asarray(im, dtype=np.float32) / 255.0
    _save_rgb(np.clip(tinted * 255.0, 0, 255), dst)


def _copy_png(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    Image.open(src).convert("RGB").save(dst, "PNG")


def _draw_damask_tile(tile_sz: int = 256) -> np.ndarray:
    """Draw a seamless 2x supersampled crisp gothic-astral silk jacquard damask tile (returns [0,1] float mask)."""
    S = tile_sz * 2
    im = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(im)

    def draw_motif(cx: float, cy: float, sc: float):
        # Outer gothic ogee lattice curves (wrap cleanly across tile borders via 3x3 tiling)
        pts_l, pts_r = [], []
        for k in range(33):
            t = k / 32.0
            ang = t * math.pi
            dx = sc * 0.44 * math.sin(ang) ** 1.35
            dy = (t - 0.5) * sc * 0.96
            pts_l.append((cx - dx, cy + dy))
            pts_r.append((cx + dx, cy + dy))
        lw_main = max(3, int(S * 0.013))
        lw_fine = max(2, int(S * 0.008))
        d.line(pts_l, fill=210, width=lw_main, joint="curve")
        d.line(pts_r, fill=210, width=lw_main, joint="curve")

        # Inner parallel ogee contour
        pts_li, pts_ri = [], []
        for k in range(25):
            t = k / 24.0
            ang = t * math.pi
            dx = sc * 0.34 * math.sin(ang) ** 1.35
            dy = (t - 0.5) * sc * 0.80
            pts_li.append((cx - dx, cy + dy))
            pts_ri.append((cx + dx, cy + dy))
        d.line(pts_li, fill=145, width=lw_fine, joint="curve")
        d.line(pts_ri, fill=145, width=lw_fine, joint="curve")

        # Central 8-point astral fleur-de-lis rosette
        r_maj = sc * 0.21
        r_min = sc * 0.08
        star = []
        for k in range(16):
            a = k * math.pi / 8.0 - math.pi / 2.0
            rr = r_maj if k % 2 == 0 else r_min
            if k % 4 == 2:
                rr = sc * 0.14
            star.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        d.polygon(star, fill=195, outline=245)
        r_core = sc * 0.045
        d.ellipse((cx - r_core, cy - r_core, cx + r_core, cy + r_core), fill=90, outline=230, width=lw_fine)

        # Delicate symmetrical baroque curls flanking the central rosette
        for sx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                curl = []
                for k in range(17):
                    t = k / 16.0
                    a = t * 1.45 * math.pi
                    rr = sc * (0.04 + 0.095 * (1.0 - t * 0.65))
                    px = cx + sx * (sc * 0.17 + rr * math.cos(a))
                    py = cy + sy * (sc * 0.16 + rr * math.sin(a))
                    curl.append((px, py))
                d.line(curl, fill=185, width=lw_fine, joint="curve")

        # Fine vertical diamond petals at apex & base of ogee
        for sy in (-1.0, 1.0):
            py = cy + sy * sc * 0.36
            pet = [(cx, py - sy * sc * 0.09), (cx + sc * 0.055, py), (cx, py + sy * sc * 0.09), (cx - sc * 0.055, py)]
            d.polygon(pet, fill=200)

    # Half-drop brick repeat for true seamless medieval brocade jacquard!
    centers = [
        (0.0, 0.0), (S, 0.0), (0.0, S), (S, S),
        (S * 0.5, S * 0.5),
        (-S * 0.5, S * 0.5), (S * 1.5, S * 0.5),
        (S * 0.5, -S * 0.5), (S * 0.5, S * 1.5),
    ]
    for cx, cy in centers:
        draw_motif(cx, cy, S * 0.50)

    # Downsample 2x with Lanczos for ultra-crisp anti-aliased jacquard threads
    im_ds = im.resize((tile_sz, tile_sz), Image.Resampling.LANCZOS)
    return np.asarray(im_ds, dtype=np.float32) / 255.0


def _amethyst_jacquard_field(H: int, W: int, tile_px: int = 256, seed: int = 2026) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Combine genuine fine wool-velvet weave from BlueMageRobe/SoftTwill with crisp silk-jacquard damask."""
    rng = np.random.default_rng(seed)
    # Load genuine fine twill weave micro-texture and extract pure zero-mean luminance weave detail
    twill_src = ROBE_SOFT_TEX / "T_RobeSoftTwill_BaseColor.png"
    bm_src = BLUEMAGE_TEX / "T_BlueMageFabric_BaseColor.png"
    base_src = bm_src if bm_src.exists() else twill_src
    src_arr = _load_rgb_f(base_src)
    src_luma = 0.299 * src_arr[:, :, 0] + 0.587 * src_arr[:, :, 1] + 0.114 * src_arr[:, :, 2]
    src_detail = (src_luma - float(src_luma.mean())) / max(float(src_luma.std()), 1e-4)

    # Tile real woven cloth micro-detail to (H, W) cleanly
    sh, sw = src_detail.shape
    reps_y = (H + sh - 1) // sh
    reps_x = (W + sw - 1) // sw
    weave = np.tile(src_detail, (reps_y, reps_x))[:H, :W]

    # Tile crisp gothic-astral jacquard damask cleanly
    tile = _draw_damask_tile(tile_px)
    damask = np.tile(tile, ((H + tile_px - 1) // tile_px, (W + tile_px - 1) // tile_px))[:H, :W]

    # Subtle velvet plush grain (no blurry blobs!)
    grain = rng.normal(0.0, 0.018, (H, W)).astype(np.float32)

    # Deep Normandy aristocratic plum-amethyst velvet (grounded low-glare under UE5 ACES, ZERO crushed black or neon!)
    # Velvet pile base: ~(50, 32, 70)  |  Raised silk damask sheen: ~(76, 50, 102)
    r = (50.0 + damask * 26.0 + weave * 5.0 + grain * 18.0) / 255.0
    g = (32.0 + damask * 18.0 + weave * 3.0 + grain * 12.0) / 255.0
    b = (70.0 + damask * 32.0 + weave * 6.0 + grain * 24.0) / 255.0
    col_f = np.clip(np.stack([r, g, b], axis=-1), 0.04, 0.62)
    height_f = np.clip(0.42 + damask * 0.28 + weave * 0.055 + grain * 0.18, 0.0, 1.0)
    return col_f, height_f, damask


def draw_celestial_motif_band(dc, dh, dr, dm, x0: int, y0: int, w: int, h: int, horizontal: bool = True):
    """Draw ornate tarnished antique champagne-gold celestial star, crescent & braided rail embroidery band."""
    gold_dark = (122, 95, 48)
    gold = (178, 146, 84)
    gold_hi = (206, 178, 114)

    def _line(pts, col, lw, h_val=234, r_val=74, m_val=218):
        # Soft dark embroidery shadow backing for 3D stitched depth
        dc.line(pts, fill=gold_dark, width=lw + max(2, lw // 2), joint="curve")
        dc.line(pts, fill=col, width=lw, joint="curve")
        dh.line(pts, fill=h_val, width=lw + 1, joint="curve")
        dr.line(pts, fill=r_val, width=lw)
        dm.line(pts, fill=m_val, width=lw)

    def _ell(box, col, lw, fill=None, h_val=234, r_val=74, m_val=218):
        dc.ellipse(box, fill=fill, outline=gold_dark, width=lw + max(1, lw // 2))
        dc.ellipse(box, fill=fill, outline=col, width=lw)
        dh.ellipse(box, fill=h_val if fill else None, outline=h_val, width=lw + 1)
        dr.ellipse(box, fill=r_val if fill else None, outline=r_val, width=lw)
        dm.ellipse(box, fill=m_val if fill else None, outline=m_val, width=lw)

    if horizontal:
        # Multi-tier antique gold braided rails + bead borders
        for frac, lw, col in (
            (0.075, max(2, h // 64), gold),
            (0.145, max(3, h // 38), gold_hi),
            (0.190, max(1, h // 96), gold_dark),
            (0.810, max(1, h // 96), gold_dark),
            (0.855, max(3, h // 38), gold_hi),
            (0.925, max(2, h // 64), gold),
        ):
            yy = y0 + int(h * frac)
            _line([(x0, yy), (x0 + w, yy)], col, lw)

        step = max(28, int(h * 0.78))
        cy = y0 + h // 2
        rad = int(h * 0.27)
        n_rep = max(1, round(w / step))
        real_step = w / n_rep
        for i in range(n_rep):
            cx = int(x0 + (i + 0.5) * real_step)
            # Interlaced double figure-8 orbital vine connecting stars (homage to BlueMageEmbroidery upgraded to gold!)
            orb_hi, orb_lo = [], []
            for k in range(25):
                t = k / 24.0
                px = x0 + (i + t) * real_step
                wave = math.sin(t * math.tau)
                orb_hi.append((px, cy - rad * 0.72 * wave))
                orb_lo.append((px, cy + rad * 0.72 * wave))
            _line(orb_hi, gold, max(2, h // 85), h_val=215, r_val=84, m_val=200)
            _line(orb_lo, gold, max(2, h // 85), h_val=215, r_val=84, m_val=200)

            # 8-point celestial compass star with layered inner core
            pts_o = []
            for k in range(16):
                a = math.radians(k * 22.5 - 90)
                rr = rad if k % 4 == 0 else (int(rad * 0.76) if k % 2 == 0 else int(rad * 0.28))
                pts_o.append((cx + int(rr * math.cos(a)), cy + int(rr * math.sin(a))))
            dc.polygon(pts_o, fill=(76, 46, 98), outline=gold_hi)
            _line(pts_o + [pts_o[0]], gold_hi, max(2, h // 75))
            r_c = max(3, rad // 4)
            _ell((cx - r_c, cy - r_c, cx + r_c, cy + r_c), gold_hi, max(2, h // 95), fill=gold)

            # Small crescent / diamond accent midway between main stars
            mx = int(x0 + i * real_step)
            dr_m = max(3, int(rad * 0.30))
            dia = [(mx, cy - dr_m), (mx + dr_m * 0.65, cy), (mx, cy + dr_m), (mx - dr_m * 0.65, cy)]
            _line(dia + [dia[0]], gold_hi, max(2, h // 95))

            # Outer pearl bead rows
            for df in (0.036, 0.964):
                dy = y0 + int(h * df)
                for sub in (-0.375, -0.125, 0.125, 0.375):
                    dx = int(cx + sub * real_step)
                    drad = max(2, h // 85)
                    _ell((dx - drad, dy - drad, dx + drad, dy + drad), gold_hi, 1, fill=gold)
    else:
        # Vertical ornate placket embroidery strip
        for frac, lw, col in ((0.12, max(2, w // 22), gold), (0.24, max(1, w // 34), gold_hi),
                              (0.76, max(1, w // 34), gold_hi), (0.88, max(2, w // 22), gold)):
            xx = x0 + int(w * frac)
            _line([(xx, y0), (xx, y0 + h)], col, lw)
        step = max(24, int(w * 1.25))
        cx = x0 + w // 2
        rad = int(w * 0.24)
        for cy in range(y0 + step // 2, y0 + h - step // 4, step):
            pts = []
            for k in range(8):
                a = math.radians(k * 45)
                rr = rad if k % 2 == 0 else int(rad * 0.36)
                pts.append((cx + int(rr * math.cos(a)), cy + int(rr * math.sin(a))))
            _line(pts + [pts[0]], gold_hi, max(1, w // 26))
            _ell((cx - 2, cy - 2, cx + 2, cy + 2), gold_hi, 1, fill=gold)


def build_mage_textures() -> dict:
    """Author all 7 crisp AAA PBR texture sets for the Upgraded Purple Archmage Robe."""
    # 1. T_EM_Fabric (1024x1024 seamless royal amethyst velvet + crisp jacquard damask)
    col_f, h_f, d_hi = _amethyst_jacquard_field(1024, 1024, tile_px=256, seed=9501)
    _save_rgb(col_f * 255.0, MAGE_TEX / "T_EM_Fabric_BC.png")
    ao = np.clip((0.78 + 0.18 * d_hi) * 255, 0, 255).astype(np.uint8)
    rg = np.clip((0.86 - 0.26 * d_hi) * 255, 0, 255).astype(np.uint8)  # Matte velvet pile vs luminous silk damask
    mt = np.clip((d_hi * 0.08) * 255, 0, 255).astype(np.uint8)
    _save_rgb(np.stack([ao, rg, mt], axis=-1), MAGE_TEX / "T_EM_Fabric_ORM.png")
    _save_rgb(height_to_normal_dx(h_f, strength=3.4), MAGE_TEX / "T_EM_Fabric_N.png")

    # 2. T_EM_Embroidery (2048x512 exact RobeEmbroidery & RobeCuffs UV strip)
    W_e, H_e = 2048, 512
    c_ef, h_ef, d_ehi = _amethyst_jacquard_field(H_e, W_e, tile_px=256, seed=9502)
    c_ef = np.clip(c_ef * 0.84, 0.02, 0.70)
    im_c = Image.fromarray((c_ef * 255).astype(np.uint8), "RGB")
    im_h = Image.fromarray((h_ef * 255).astype(np.uint8), "L")
    im_r = Image.fromarray(np.clip((0.85 - 0.18 * d_ehi) * 255, 0, 255).astype(np.uint8), "L")
    im_m = Image.new("L", (W_e, H_e), 8)
    draw_celestial_motif_band(ImageDraw.Draw(im_c), ImageDraw.Draw(im_h), ImageDraw.Draw(im_r), ImageDraw.Draw(im_m),
                              0, 0, W_e, H_e, horizontal=True)
    im_c.save(MAGE_TEX / "T_EM_Embroidery_BC.png")
    ao_e = np.clip((0.80 + (np.asarray(im_h, dtype=np.float32) / 255.0 - 0.45) * 0.30) * 255, 0, 255).astype(np.uint8)
    _save_rgb(np.stack([ao_e, np.asarray(im_r), np.asarray(im_m)], axis=-1), MAGE_TEX / "T_EM_Embroidery_ORM.png")
    _save_rgb(height_to_normal_dx(np.asarray(im_h, dtype=np.float32) / 255.0, strength=4.0), MAGE_TEX / "T_EM_Embroidery_N.png")

    # 3. T_EM_Skirt (2048x2048 exact match to T_BlueMageSkirtDisplay UV layout!)
    N_s = 2048
    c_sf, h_sf, d_shi = _amethyst_jacquard_field(N_s, N_s, tile_px=256, seed=9503)
    # Subtle vertical pleat shadow ONLY at center-front slit (U=0.5); keep back seam (U=0/1) seamless velvet!
    xx_u = np.linspace(0.0, 1.0, N_s, dtype=np.float32)[None, :]
    d_mid = np.abs(xx_u - 0.5)
    pleat_mask = np.clip(1.0 - d_mid / 0.022, 0.0, 1.0) ** 1.6
    indigo = np.array([20.0 / 255.0, 16.0 / 255.0, 40.0 / 255.0], dtype=np.float32)
    c_sf = c_sf * (1.0 - pleat_mask[:, :, None] * 0.72) + indigo[None, None, :] * (pleat_mask[:, :, None] * 0.72)

    sim_c = Image.fromarray((c_sf * 255).astype(np.uint8), "RGB")
    sim_h = Image.fromarray((h_sf * 255).astype(np.uint8), "L")
    sim_r = Image.fromarray(np.clip((0.86 - 0.24 * d_shi) * 255, 0, 255).astype(np.uint8), "L")
    sim_m = Image.new("L", (N_s, N_s), 6)
    sdc, sdh, sdr, sdm = ImageDraw.Draw(sim_c), ImageDraw.Draw(sim_h), ImageDraw.Draw(sim_r), ImageDraw.Draw(sim_m)

    # Grand tiered sweeping celestial gold border along lower hem (Y = 1848..2028) + fine upper hairline rail (Y = 1812)
    # Keep rear center UV seam (U=0.0/1.0) pure uninterrupted plum velvet damask (ZERO pinched rear vertical stripes!)
    draw_celestial_motif_band(sdc, sdh, sdr, sdm, 0, 1852, N_s, 174, horizontal=True)
    for hy in (1814, 1824):
        sdc.line([(0, hy), (N_s, hy)], fill=(196, 164, 96), width=3)
        sdh.line([(0, hy), (N_s, hy)], fill=228, width=4)
        sdr.line([(0, hy), (N_s, hy)], fill=84, width=3)
        sdm.line([(0, hy), (N_s, hy)], fill=200, width=3)

    sim_c.save(MAGE_TEX / "T_EM_Skirt_BC.png")
    ao_s = np.broadcast_to(np.clip((0.84 - 0.28 * pleat_mask) * 255, 0, 255).astype(np.uint8), (N_s, N_s))
    _save_rgb(np.stack([ao_s, np.asarray(sim_r), np.asarray(sim_m)], axis=-1), MAGE_TEX / "T_EM_Skirt_ORM.png")
    _save_rgb(height_to_normal_dx(np.asarray(sim_h, dtype=np.float32) / 255.0, strength=3.6), MAGE_TEX / "T_EM_Skirt_N.png")

    # 4. T_EM_Lining (512x512 deep midnight-indigo silk satin)
    rng = np.random.default_rng(9504)
    yy, xx = np.mgrid[0:512, 0:512].astype(np.float32)
    silk = np.sin(xx * 2.2) * 0.04 + rng.normal(0.0, 0.015, (512, 512))
    lin_c = np.stack([
        np.clip(24 + silk * 35, 10, 65),
        np.clip(18 + silk * 28, 8, 55),
        np.clip(48 + silk * 50, 20, 95),
    ], axis=-1)
    _save_rgb(lin_c, MAGE_TEX / "T_EM_Lining_BC.png")
    _save_rgb(np.stack([np.full((512, 512), 235), np.full((512, 512), 116), np.full((512, 512), 14)], axis=-1), MAGE_TEX / "T_EM_Lining_ORM.png")
    _save_rgb(height_to_normal_dx(np.clip(0.5 + silk, 0, 1), strength=1.5), MAGE_TEX / "T_EM_Lining_N.png")

    # 5. T_EM_Leather (rich dark aubergine-espresso fine-grain leather for corset belt & mage boots)
    _recolor_bc(BLACKSMITH_TEX / "T_Smith_Saddle_BC.png", MAGE_TEX / "T_EM_Leather_BC.png", (0.10, 0.055, 0.115), contrast=1.16, desat=0.35)
    _copy_png(BLACKSMITH_TEX / "T_Smith_Saddle_N.png", MAGE_TEX / "T_EM_Leather_N.png")
    _copy_png(BLACKSMITH_TEX / "T_Smith_Saddle_ORM.png", MAGE_TEX / "T_EM_Leather_ORM.png")

    # 6. T_EM_Gold (tarnished antique champagne gold filigree metal)
    _recolor_bc(BLACKSMITH_TEX / "T_Smith_Brass_BC.png", MAGE_TEX / "T_EM_Gold_BC.png", (0.64, 0.52, 0.29), contrast=1.10, desat=0.10)
    _copy_png(BLACKSMITH_TEX / "T_Smith_Brass_N.png", MAGE_TEX / "T_EM_Gold_N.png")
    _copy_png(BLACKSMITH_TEX / "T_Smith_Brass_ORM.png", MAGE_TEX / "T_EM_Gold_ORM.png")

    # 7. T_EM_Amethyst (deep dark mineral cabochon amethyst — grounded Normandy realism, zero neon lilac plastic!)
    ay, ax = np.mgrid[0:512, 0:512].astype(np.float32) / 512.0
    facet = np.abs(np.sin(ax * 14.0 + ay * 9.0) * np.cos(ax * 8.0 - ay * 13.0))
    am_c = np.stack([
        np.clip(54 + facet * 52, 24, 128),
        np.clip(18 + facet * 24, 8, 62),
        np.clip(90 + facet * 68, 44, 174),
    ], axis=-1)
    _save_rgb(am_c, MAGE_TEX / "T_EM_Amethyst_BC.png")
    _save_rgb(np.stack([np.full((512, 512), 238), np.full((512, 512), 42), np.full((512, 512), 12)], axis=-1), MAGE_TEX / "T_EM_Amethyst_ORM.png")
    _save_rgb(height_to_normal_dx(facet, strength=2.4), MAGE_TEX / "T_EM_Amethyst_N.png")

    print(f"MAGE_TEXTURES_READY -> {MAGE_TEX}")
    return {"dir": str(MAGE_TEX), "sets": ["Fabric", "Embroidery", "Skirt", "Lining", "Leather", "Gold", "Amethyst"]}


def build_apprentice_textures() -> dict:
    """Author matte weathered deep-plum & oatmeal-linen PBR texture sets for the Male Elf Apprentice."""
    # 1. T_EA_Robe (grounded matte Normandy slate-plum wool twill — reads clearly under UE5 ACES!)
    _recolor_bc(BLACKSMITH_TEX / "T_Smith_Twill_BC.png", APPR_TEX / "T_EA_Robe_BC.png", (0.195, 0.158, 0.238), contrast=1.10, desat=0.38)
    _copy_png(BLACKSMITH_TEX / "T_Smith_Twill_N.png", APPR_TEX / "T_EA_Robe_N.png")
    _copy_png(BLACKSMITH_TEX / "T_Smith_Twill_ORM.png", APPR_TEX / "T_EA_Robe_ORM.png")

    # 2. T_EA_Trim (1024x256 modest tarnished antique-gold woven border on deep plum wool)
    W_t, H_t = 1024, 256
    base_robe = Image.open(APPR_TEX / "T_EA_Robe_BC.png").resize((W_t, H_t), Image.Resampling.BILINEAR)
    im_h = Image.new("L", (W_t, H_t), 124)
    im_r = Image.new("L", (W_t, H_t), 220)
    im_m = Image.new("L", (W_t, H_t), 6)
    dc, dh, dr, dm = ImageDraw.Draw(base_robe), ImageDraw.Draw(im_h), ImageDraw.Draw(im_r), ImageDraw.Draw(im_m)
    gold_d = (108, 86, 46)
    gold_m = (162, 134, 78)
    for yf in (0.14, 0.22, 0.78, 0.86):
        yy = int(H_t * yf)
        lw = 6 if yf in (0.14, 0.86) else 3
        dc.line([(0, yy), (W_t, yy)], fill=gold_d, width=lw + 2)
        dc.line([(0, yy), (W_t, yy)], fill=gold_m, width=lw)
        dh.line([(0, yy), (W_t, yy)], fill=215, width=lw + 1)
        dr.line([(0, yy), (W_t, yy)], fill=116, width=lw)
        dm.line([(0, yy), (W_t, yy)], fill=148, width=lw)
    for cx in range(32, W_t, 64):
        cy = H_t // 2
        poly = [(cx, cy - 38), (cx + 22, cy), (cx, cy + 38), (cx - 22, cy)]
        dc.line(poly + [poly[0]], fill=gold_d, width=7)
        dc.line(poly + [poly[0]], fill=gold_m, width=4)
        dh.line(poly + [poly[0]], fill=212, width=5)
        dr.line(poly + [poly[0]], fill=116, width=4)
        dm.line(poly + [poly[0]], fill=148, width=4)
        dc.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=gold_m)
        dh.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=220)
    base_robe.save(APPR_TEX / "T_EA_Trim_BC.png")
    _save_rgb(np.stack([np.full((H_t, W_t), 224), np.asarray(im_r), np.asarray(im_m)], axis=-1), APPR_TEX / "T_EA_Trim_ORM.png")
    _save_rgb(height_to_normal_dx(np.asarray(im_h, dtype=np.float32) / 255.0, strength=2.8), APPR_TEX / "T_EA_Trim_N.png")

    # 3. Apprentice linen, trousers, chestnut leather, boots, brass, scrolls, waxed cord (calibrated low-glare Normandy!)
    recipes = {
        "Linen":    ("T_Smith_Linen",  (0.42, 0.37, 0.30), 1.08, 0.08),
        "Trousers": ("T_Smith_Twill",  (0.21, 0.205, 0.225), 1.06, 0.65),
        "Leather":  ("T_Smith_Saddle", (0.25, 0.155, 0.095), 1.08, 0.10),
        "Boot":     ("T_Smith_Boot",   (0.19, 0.13, 0.10), 1.05, 0.08),
        "Sole":     ("T_Smith_Sole",   (0.10, 0.085, 0.075), 1.02, 0.08),
        "Brass":    ("T_Smith_Brass",  (0.58, 0.47, 0.25), 1.10, 0.08),
        "Scroll":   ("T_Smith_Linen",  (0.49, 0.44, 0.35), 0.96, 0.06),
        "Thread":   ("T_Smith_Thread", (0.36, 0.29, 0.20), 1.04, 0.06),
    }
    for slot, (src_stem, rgb, con, des) in recipes.items():
        _recolor_bc(BLACKSMITH_TEX / f"{src_stem}_BC.png", APPR_TEX / f"T_EA_{slot}_BC.png", rgb, con, des)
        _copy_png(BLACKSMITH_TEX / f"{src_stem}_N.png", APPR_TEX / f"T_EA_{slot}_N.png")
        _copy_png(BLACKSMITH_TEX / f"{src_stem}_ORM.png", APPR_TEX / f"T_EA_{slot}_ORM.png")

    print(f"APPRENTICE_TEXTURES_READY -> {APPR_TEX}")
    return {"dir": str(APPR_TEX), "sets": ["Robe", "Trim"] + list(recipes.keys())}


def slim_oversized_character_textures() -> dict:
    """Downscale 8K MetaHuman skin normals (8192->1024) & 4K head maps (BC<=2048, N/R/M<=1024) for all 3 NPCs!
    Originals are backed up once to <Char>/Textures/Before_8K/ before resizing in place.
    """
    import shutil
    targets = [
        (APPR_TEX, {
            "T_EA_Skin_body_N.png": 1024, "T_EA_Skin_head_N.png": 1024,
            "T_EA_Skin_body_BC.png": 1024, "T_EA_Skin_head_BC.png": 1024,
            "T_EA_Head_BC.png": 2048, "T_EA_Head_N.png": 2048, "T_EA_Head_R.png": 1024, "T_EA_Head_M.png": 1024,
        }),
        (MAGE_TEX, {
            "T_EM_Skin_body_N.png": 1024, "T_EM_Skin_head_N.png": 1024,
            "T_EM_Skin_body_BC.png": 1024, "T_EM_Skin_head_BC.png": 1024,
            "T_EM_Head_BC.png": 2048, "T_EM_Head_N.png": 2048, "T_EM_Head_R.png": 1024, "T_EM_Head_M.png": 1024,
        }),
        (Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/Textures"), {
            "T_FR_Skin_body_N.png": 1024, "T_FR_Skin_head_N.png": 1024,
            "T_FR_Skin_body_BC.png": 1024, "T_FR_Skin_head_BC.png": 1024,
            "T_FR_Head_BC.png": 2048, "T_FR_Head_N.png": 1024, "T_FR_Head_R.png": 1024, "T_FR_Head_M.png": 1024,
        }),
    ]
    resized = {}
    for folder, rules in targets:
        if not folder.is_dir():
            continue
        bdir = folder / "Before_8K"
        for fname, max_dim in rules.items():
            p = folder / fname
            if not p.is_file():
                continue
            with Image.open(p) as im:
                w, h = im.size
                if max(w, h) <= max_dim:
                    continue
                bdir.mkdir(parents=True, exist_ok=True)
                bp = bdir / fname
                if not bp.exists():
                    shutil.copy2(p, bp)
                scale = max_dim / float(max(w, h))
                nw, nh = max(64, int(round(w * scale))), max(64, int(round(h * scale)))
                out_im = im.convert("RGB").resize((nw, nh), Image.Resampling.LANCZOS)
                out_im.save(p, "PNG")
                resized[str(p)] = f"{w}x{h} -> {nw}x{nh}"
    print(f"SLIMMED_OVERSIZED_CHAR_TEXTURES count={len(resized)}")
    return resized


if __name__ == "__main__":
    m = build_mage_textures()
    a = build_apprentice_textures()
    s = slim_oversized_character_textures()
    (PROD_CHARS / "textures_manifest.json").write_text(
        json.dumps({"mage": m, "apprentice": a, "slimmed": s}, indent=2), encoding="utf-8"
    )
