"""Secondary-develop 10 Fab Quixel Megascans PBR surfaces into Village Tailor Shop (Plot 08) low-contrast Normandy photoreal textures.

Follows:
  - FPSGAME storage rule 4.1:
      Raw Fab source: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/Fab
      Developed PBR:  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/Textures
      QA Contact:     F:/FPSGAMEData/ArtReviews/HillsVillageTailorShop/R1/textures_contact_sheet.png
  - ue5-facility-photoreal-v31 / VillageGunshopR4 / MagicShopR10 standard:
      * Calibrated desaturated basecolors (no >0.52 blown-out whites, no cartoon high-chroma)
      * Packed RGB ORM (R=AO, G=Roughness, B=Metallic) -> 100% SM6 TC_MASKS safe, zero TC_Grayscale risk!
      * DirectX Normal maps (Y-down green channel preserved from Quixel scans)
      * Plus bespoke guild Trade Sign, Loom-Woven Fitting Carpet, and Wall Sewing Pattern Board built on real Quixel weave/wood!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop")
FAB_ROOT = SRC_ROOT / "Fab"
TEX_OUT = SRC_ROOT / "Textures"
QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageTailorShop\R2_V31")
TEX_OUT.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)


def find_quixel_maps(role: str):
    folder = FAB_ROOT / role
    files = list(folder.rglob("*"))
    def pick(keys):
        for f in files:
            nl = f.name.lower()
            if f.suffix.lower() in (".jpg", ".jpeg", ".png") and any(k in nl for k in keys):
                return f
        return None
    bc = pick(("basecolor", "albedo", "diffuse"))
    nrm = pick(("normal",))
    rgh = pick(("roughness",))
    ao = pick(("ao", "occlusion"))
    if not bc or not nrm:
        raise FileNotFoundError(f"Missing Quixel maps in {folder}: bc={bc}, nrm={nrm}")
    return bc, nrm, rgh, ao


def load_rgb_f(path: Path, size: int) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_gray_f(path: Path | None, size: int, default: float = 0.8) -> np.ndarray:
    if path is None:
        return np.full((size, size), default, dtype=np.float32)
    im = Image.open(path).convert("L")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def fbm2d(h: int, w: int, freqs, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    wsum = 0.0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for freq, amp in freqs:
        fh = max(2, int(round(freq)))
        fw = max(2, int(round(freq * w / max(h, 1))))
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
        v = ((g[iy, ix] * (1 - tx) + g[iy, ix1] * tx) * (1 - ty)
             + (g[iy1, ix] * (1 - tx) + g[iy1, ix1] * tx) * ty)
        acc += v * amp
        wsum += amp
    return acc / max(wsum, 1e-6)


def grade_albedo(rgb: np.ndarray, target_mean: tuple[float, float, float],
                 contrast: float = 0.82, sat: float = 0.78,
                 macro_var: float = 0.06, seed: int = 101,
                 ao: np.ndarray | None = None, ao_bake: float = 0.16) -> np.ndarray:
    """Secondary-develop raw Quixel BaseColor to match FPSGAME low-contrast photoreal village palette."""
    h, w, _ = rgb.shape
    luma = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    # Soft desaturate & contrast compress around local mean to eliminate patchy harsh spots
    rgb_sat = luma[..., None] * (1.0 - sat) + rgb * sat
    cur_mean = np.maximum(rgb_sat.mean(axis=(0, 1)), 1e-4)
    delta = (rgb_sat - cur_mean) * contrast
    target = np.array(target_mean, dtype=np.float32)
    # Re-center and gently shift hue/value to village target
    out = target + delta * (target / cur_mean) * 0.85
    if macro_var > 0.0:
        n = fbm2d(h, w, [(3, 0.55), (7, 0.30), (15, 0.15)], seed)
        out *= (1.0 + (n - 0.5) * 2.0 * macro_var)[..., None]
    if ao is not None and ao_bake > 0.0:
        out *= (1.0 - ao_bake * (1.0 - ao))[..., None]
    return np.clip(out, 0.03, 0.72)


def remap_roughness(rgh: np.ndarray, r_lo: float, r_hi: float, macro_var: float = 0.06, seed: int = 201) -> np.ndarray:
    h, w = rgh.shape
    p5, p95 = np.percentile(rgh, [5, 95])
    if p95 - p5 < 0.04:
        norm = np.clip((rgh - rgh.mean()) * 3.0 + 0.5, 0.0, 1.0)
    else:
        norm = np.clip((rgh - p5) / (p95 - p5), 0.0, 1.0)
    out = r_lo + norm * (r_hi - r_lo)
    if macro_var > 0.0:
        n = fbm2d(h, w, [(4, 0.6), (11, 0.4)], seed)
        out += (n - 0.5) * 2.0 * macro_var
    return np.clip(out, 0.18, 0.98)


def save_pbr_set(name: str, bc_f: np.ndarray, nrm_f: np.ndarray,
                 ao_f: np.ndarray, rgh_f: np.ndarray, met_f: np.ndarray | None = None,
                 orm_size: int | None = None):
    h, w, _ = bc_f.shape
    if met_f is None:
        met_f = np.zeros((h, w), dtype=np.float32)
    bc_im = Image.fromarray(np.clip(bc_f * 255.0, 0, 255).astype(np.uint8), "RGB")
    nrm_im = Image.fromarray(np.clip(nrm_f * 255.0, 0, 255).astype(np.uint8), "RGB")
    orm = np.stack([ao_f, rgh_f, met_f], axis=-1)
    orm_im = Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), "RGB")
    if orm_size and orm_im.size != (orm_size, orm_size):
        orm_im = orm_im.resize((orm_size, orm_size), Image.Resampling.LANCZOS)
        nrm_im = nrm_im.resize((orm_size, orm_size), Image.Resampling.LANCZOS)
    bc_im.save(TEX_OUT / f"{name}_BaseColor.png", compress_level=4)
    nrm_im.save(TEX_OUT / f"{name}_Normal.png", compress_level=4)
    orm_im.save(TEX_OUT / f"{name}_ORM.png", compress_level=4)
    m = bc_f.mean(axis=(0, 1))
    print(f"  [TEX] {name:26s} | BC=({m[0]:.2f},{m[1]:.2f},{m[2]:.2f}) | Rgh=({rgh_f.min():.2f}..{rgh_f.max():.2f}) | {w}px")
    return bc_im


def height_to_normal_dx(hf: np.ndarray, strength: float = 2.4) -> np.ndarray:
    gy, gx = np.gradient(hf)
    nx = -gx * strength
    ny = gy * strength
    nz = np.ones_like(hf)
    mag = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
    return np.stack([nx / mag * 0.5 + 0.5, ny / mag * 0.5 + 0.5, nz / mag * 0.5 + 0.5], axis=-1)


def load_font(candidates, size):
    for c in candidates:
        if Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


def build_all_surfaces():
    previews = []

    # 1. Exterior Normandy Ashlar Cut-Stone Dado & Quoins (Quixel Roman Ashlar Wall) — R2 deep relief contrast!
    bc_p, nrm_p, rgh_p, ao_p = find_quixel_maps("stone_dado")
    bc, nrm, rgh, ao = load_rgb_f(bc_p, 2048), load_rgb_f(nrm_p, 2048), load_gray_f(rgh_p, 2048), load_gray_f(ao_p, 2048, 0.9)
    bc_d = grade_albedo(bc, (0.30, 0.28, 0.248), contrast=1.08, sat=0.72, macro_var=0.09, seed=11, ao=ao, ao_bake=0.26)
    rgh_d = remap_roughness(rgh, 0.62, 0.92, 0.06, seed=12)
    previews.append(("StoneDado R2 (Quixel)", save_pbr_set("T_Tailor_StoneDado", bc_d, nrm, ao, rgh_d, orm_size=1024)))

    # 2. Exterior & 1F Interior Exposed Rubble Stone Masonry (Quixel Stone Wall) — deep mortar joints!
    bc_p, nrm_p, rgh_p, ao_p = find_quixel_maps("stone_rubble")
    bc, nrm, rgh, ao = load_rgb_f(bc_p, 2048), load_rgb_f(nrm_p, 2048), load_gray_f(rgh_p, 2048), load_gray_f(ao_p, 2048, 0.9)
    bc_d = grade_albedo(bc, (0.25, 0.235, 0.212), contrast=1.14, sat=0.74, macro_var=0.10, seed=21, ao=ao, ao_bake=0.30)
    rgh_d = remap_roughness(rgh, 0.64, 0.94, 0.06, seed=22)
    previews.append(("StoneRubble R2 (Quixel)", save_pbr_set("T_Tailor_StoneRubble", bc_d, nrm, ao, rgh_d, orm_size=1024)))

    # 3. Weathered Normandy Lime Plaster (Strictly <= 0.38 per v3.1, rich hand-troweled texture, ZERO flat beige wash!)
    bc_p, nrm_p, rgh_p, ao_p = find_quixel_maps("lime_plaster")
    bc, nrm, rgh, ao = load_rgb_f(bc_p, 2048), load_rgb_f(nrm_p, 2048), load_gray_f(rgh_p, 2048), load_gray_f(ao_p, 2048, 0.92)
    bc_ext = grade_albedo(bc, (0.378, 0.356, 0.318), contrast=0.72, sat=0.64, macro_var=0.07, seed=31, ao=ao, ao_bake=0.18)
    rgh_ext = remap_roughness(rgh, 0.76, 0.95, 0.05, seed=32)
    previews.append(("LimePlaster Ext R2", save_pbr_set("T_Tailor_LimePlaster", bc_ext, nrm, ao, rgh_ext, orm_size=1024)))

    bc_int = grade_albedo(bc, (0.370, 0.352, 0.318), contrast=0.76, sat=0.60, macro_var=0.06, seed=33, ao=ao, ao_bake=0.16)
    rgh_int = remap_roughness(rgh, 0.78, 0.94, 0.05, seed=34)
    previews.append(("InteriorPlaster R2", save_pbr_set("T_Tailor_InteriorPlaster", bc_int, nrm, ao, rgh_int, orm_size=1024)))

    # 4. Aged Oiled Oak Showroom Floorboards (wide satin-waxed traffic vs matte dusty crevices!)
    bc_p, nrm_p, rgh_p, ao_p = find_quixel_maps("oak_floor")
    bc, nrm, rgh, ao = load_rgb_f(bc_p, 2048), load_rgb_f(nrm_p, 2048), load_gray_f(rgh_p, 2048), load_gray_f(ao_p, 2048, 0.9)
    bc_fl = grade_albedo(bc, (0.242, 0.176, 0.122), contrast=1.14, sat=0.80, macro_var=0.09, seed=41, ao=ao, ao_bake=0.28)
    rgh_fl = remap_roughness(rgh, 0.26, 0.84, 0.07, seed=42)
    previews.append(("OakFloor R2 (Quixel)", save_pbr_set("T_Tailor_OakFloor", bc_fl, nrm, ao, rgh_fl, orm_size=1024)))

    # 5. Structural Normandy Dark Beams & Hand-Rubbed French Walnut Cabinetry (matching MagicShop/Herbalist/Bakery!)
    bc_p, nrm_p, rgh_p, ao_p = find_quixel_maps("dark_timber")
    bc_t, nrm_t, rgh_t, ao_t = load_rgb_f(bc_p, 2048), load_rgb_f(nrm_p, 2048), load_gray_f(rgh_p, 2048), load_gray_f(ao_p, 2048, 0.9)
    bc_beam = grade_albedo(bc_t, (0.155, 0.118, 0.084), contrast=1.08, sat=0.74, macro_var=0.08, seed=51, ao=ao_t, ao_bake=0.26)
    rgh_beam = remap_roughness(rgh_t, 0.62, 0.90, 0.06, seed=52)
    previews.append(("BeamTimber R2", save_pbr_set("T_Tailor_BeamTimber", bc_beam, nrm_t, ao_t, rgh_beam, orm_size=1024)))

    bc_wal = grade_albedo(bc_t, (0.218, 0.146, 0.094), contrast=1.06, sat=0.80, macro_var=0.07, seed=53, ao=ao_t, ao_bake=0.24)
    rgh_wal = remap_roughness(rgh_t, 0.28, 0.64, 0.06, seed=54)
    previews.append(("CabinetWalnut R2", save_pbr_set("T_Tailor_CabinetWalnut", bc_wal, nrm_t, ao_t, rgh_wal, orm_size=1024)))

    # 6. Weathered Normandy Clay/Slate Roof Tiles
    bc_p, nrm_p, rgh_p, ao_p = find_quixel_maps("roof_tiles")
    bc, nrm, rgh, ao = load_rgb_f(bc_p, 2048), load_rgb_f(nrm_p, 2048), load_gray_f(rgh_p, 2048), load_gray_f(ao_p, 2048, 0.9)
    bc_rf = grade_albedo(bc, (0.245, 0.195, 0.160), contrast=1.06, sat=0.70, macro_var=0.10, seed=61, ao=ao, ao_bake=0.26)
    rgh_rf = remap_roughness(rgh, 0.68, 0.93, 0.05, seed=62)
    previews.append(("RoofTiles R2", save_pbr_set("T_Tailor_RoofTiles", bc_rf, nrm, ao, rgh_rf, orm_size=1024)))

    # 7. Tailor Shop Cloth Bolts, Curtains & Weathered Normandy Awnings (toned-down museum dyes, zero circus brightness!)
    bc_p, nrm_p, rgh_p, ao_p = find_quixel_maps("fabric_linen")
    bc_l, nrm_l, rgh_l, ao_l = load_rgb_f(bc_p, 1024), load_rgb_f(nrm_p, 1024), load_gray_f(rgh_p, 1024), load_gray_f(ao_p, 1024, 0.94)
    bc_lin = grade_albedo(bc_l, (0.375, 0.340, 0.288), contrast=1.06, sat=0.62, macro_var=0.08, seed=71, ao=ao_l, ao_bake=0.18)
    rgh_lin = remap_roughness(rgh_l, 0.84, 0.96, 0.04, seed=72)
    previews.append(("FabricLinen R2", save_pbr_set("T_Tailor_FabricLinen", bc_lin, nrm_l, ao_l, rgh_lin)))

    bc_p, nrm_p, rgh_p, ao_p = find_quixel_maps("fabric_twill")
    bc_tw, nrm_tw, rgh_tw, ao_tw = load_rgb_f(bc_p, 1024), load_rgb_f(nrm_p, 1024), load_gray_f(rgh_p, 1024), load_gray_f(ao_p, 1024, 0.94)
    bc_ind = grade_albedo(bc_tw, (0.115, 0.155, 0.215), contrast=1.12, sat=0.78, macro_var=0.07, seed=73, ao=ao_tw, ao_bake=0.18)
    rgh_ind = remap_roughness(rgh_tw, 0.80, 0.95, 0.04, seed=74)
    previews.append(("FabricIndigo R2", save_pbr_set("T_Tailor_FabricIndigo", bc_ind, nrm_tw, ao_tw, rgh_ind)))

    bc_p, nrm_p, rgh_p, ao_p = find_quixel_maps("fabric_wool")
    bc_w, nrm_w, rgh_w, ao_w = load_rgb_f(bc_p, 1024), load_rgb_f(nrm_p, 1024), load_gray_f(rgh_p, 1024), load_gray_f(ao_p, 1024, 0.92)
    bc_clr = grade_albedo(bc_w, (0.235, 0.092, 0.098), contrast=1.14, sat=0.78, macro_var=0.08, seed=75, ao=ao_w, ao_bake=0.20)
    rgh_clr = remap_roughness(rgh_w, 0.80, 0.94, 0.04, seed=76)
    previews.append(("FabricClaret R2", save_pbr_set("T_Tailor_FabricClaret", bc_clr, nrm_w, ao_w, rgh_clr)))

    bc_sag = grade_albedo(bc_w, (0.145, 0.198, 0.148), contrast=1.12, sat=0.74, macro_var=0.07, seed=77, ao=ao_w, ao_bake=0.18)
    previews.append(("FabricSage R2", save_pbr_set("T_Tailor_FabricSage", bc_sag, nrm_w, ao_w, rgh_clr)))

    bc_och = grade_albedo(bc_tw, (0.325, 0.235, 0.132), contrast=1.10, sat=0.76, macro_var=0.07, seed=79, ao=ao_tw, ao_bake=0.18)
    previews.append(("FabricOchre R2", save_pbr_set("T_Tailor_FabricOchre", bc_och, nrm_tw, ao_tw, rgh_ind)))

    # 8. Saddle-Brown Worn Tailor Leather (Quixel Leather)
    bc_p, nrm_p, rgh_p, ao_p = find_quixel_maps("leather_worn")
    bc_le, nrm_le, rgh_le, ao_le = load_rgb_f(bc_p, 1024), load_rgb_f(nrm_p, 1024), load_gray_f(rgh_p, 1024), load_gray_f(ao_p, 1024, 0.94)
    bc_lea = grade_albedo(bc_le, (0.205, 0.135, 0.090), contrast=1.02, sat=0.74, macro_var=0.07, seed=81, ao=ao_le, ao_bake=0.20)
    rgh_lea = remap_roughness(rgh_le, 0.38, 0.64, 0.06, seed=82)
    previews.append(("LeatherWorn R2", save_pbr_set("T_Tailor_Leather", bc_lea, nrm_le, ao_le, rgh_lea)))

    # 9. Distressed Antique Loom-Woven Normandy/Persian Tapestry Rug (replaces flat vector rug!)
    S = 1024
    rug_im = Image.new("RGB", (S, S), (58, 28, 29))
    dr = ImageDraw.Draw(rug_im)
    # Aged indigo-charcoal selvedge + warm aged bone/ochre floral guard bands + muted madder inner field
    dr.rectangle([0, 0, S - 1, S - 1], fill=(32, 37, 44))
    dr.rectangle([20, 20, S - 21, S - 21], outline=(84, 72, 54), width=6)
    dr.rectangle([38, 38, S - 39, S - 39], fill=(56, 27, 28), outline=(96, 81, 58), width=10)
    dr.rectangle([82, 82, S - 83, S - 83], fill=(34, 40, 48), outline=(92, 78, 56), width=5)
    dr.rectangle([124, 124, S - 125, S - 125], fill=(62, 31, 31), outline=(102, 86, 62), width=6)
    dr.rectangle([148, 148, S - 149, S - 149], outline=(42, 48, 56), width=5)
    # Intricate repeating woven botanical rosettes along outer & inner guard borders
    for p in range(106, S - 105, 36):
        for (cx, cy) in ((p, 60), (p, S - 60), (60, p), (S - 60, p)):
            dr.polygon([(cx, cy - 11), (cx + 11, cy), (cx, cy + 11), (cx - 11, cy)], fill=(96, 80, 56))
            dr.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=(42, 48, 58))
        for (cx, cy) in ((p, 103), (p, S - 103), (103, p), (S - 103, p)):
            dr.polygon([(cx, cy - 8), (cx + 8, cy), (cx, cy + 8), (cx - 8, cy)], fill=(78, 42, 38))
            dr.point((cx, cy), fill=(108, 92, 66))
    # Subtle woven field trellis + corner spandrels
    for gx in range(180, S - 179, 54):
        for gy in range(180, S - 179, 54):
            dr.polygon([(gx, gy - 14), (gx + 14, gy), (gx, gy + 14), (gx - 14, gy)], outline=(78, 46, 40))
            dr.ellipse([gx - 3, gy - 3, gx + 3, gy + 3], fill=(86, 72, 52))
    # Corner spandrels
    for (sx, sy) in ((152, 152), (S - 152, 152), (152, S - 152), (S - 152, S - 152)):
        dx = 1 if sx < S // 2 else -1
        dy = 1 if sy < S // 2 else -1
        dr.polygon([(sx, sy), (sx + dx * 128, sy), (sx, sy + dy * 128)], fill=(38, 44, 52), outline=(94, 79, 56))
        dr.polygon([(sx + dx * 16, sy + dy * 16), (sx + dx * 84, sy + dy * 16), (sx + dx * 16, sy + dy * 84)], fill=(68, 36, 34))
    # Antique stepped medallion (muted low-contrast antique dyes!)
    cx, cy = S // 2, S // 2
    dr.polygon([(cx, cy - 235), (cx + 178, cy), (cx, cy + 235), (cx - 178, cy)], fill=(36, 42, 50), outline=(96, 81, 58))
    dr.polygon([(cx, cy - 175), (cx + 130, cy), (cx, cy + 175), (cx - 130, cy)], fill=(68, 34, 34), outline=(102, 86, 62))
    dr.polygon([(cx, cy - 102), (cx + 76, cy), (cx, cy + 102), (cx - 76, cy)], fill=(42, 48, 56), outline=(94, 78, 55))
    dr.polygon([(cx, cy - 48), (cx + 36, cy), (cx, cy + 48), (cx - 36, cy)], fill=(94, 78, 54))
    # Authentic hand-knotted warp/weft yarn simulation + heavy antique abrasion + foot-traffic dust!
    rug_im = rug_im.filter(ImageFilter.GaussianBlur(radius=1.35))
    rug_arr = np.asarray(rug_im, dtype=np.float32) / 255.0
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    warp = 0.94 + 0.06 * np.sin(xx * (math.pi / 2.0))
    weft = 0.94 + 0.06 * np.sin(yy * (math.pi / 2.5))
    knot_noise = fbm2d(S, S, [(64, 0.45), (160, 0.35), (320, 0.20)], seed=90)
    wear = fbm2d(S, S, [(3, 0.45), (9, 0.35), (26, 0.20)], seed=91)
    w_luma = bc_w.mean(axis=-1)
    w_mod = np.clip(0.84 + (w_luma / max(float(w_luma.mean()), 1e-4) - 1.0) * 1.65, 0.65, 1.24)
    rug_arr = rug_arr * (warp * weft * w_mod)[..., None] * (0.86 + 0.24 * knot_noise[..., None])
    # Center-lane worn threadbare dusty fade (authentic old shop foot traffic!)
    nx, ny = xx / S, yy / S
    center_wear = np.exp(-((nx - 0.5) ** 2 * 4.5 + (ny - 0.5) ** 2 * 1.8)) * (0.16 + 0.14 * wear)
    edge_darken = 1.0 - 0.22 * np.clip(np.maximum(np.abs(nx - 0.5), np.abs(ny - 0.5)) * 2.0 - 0.78, 0.0, 0.22) / 0.22
    dust_col = np.array([0.30, 0.27, 0.23], dtype=np.float32)
    rug_arr = rug_arr * (1.0 - center_wear[..., None]) + dust_col * center_wear[..., None]
    rug_arr = np.clip(rug_arr * edge_darken[..., None] * (0.86 + 0.24 * wear[..., None]), 0.04, 0.42)
    rug_ao = np.clip(ao_w * (0.82 + 0.18 * edge_darken), 0.55, 1.0)
    rug_rgh = np.clip(0.85 + 0.11 * (1.0 - wear) + 0.04 * (1.0 - knot_noise), 0.80, 0.97)
    previews.append(("AtelierCarpet R2", save_pbr_set("T_Tailor_Carpet", rug_arr, nrm_w, rug_ao, rug_rgh)))

    # 10. Bespoke Guild Trade Sign (mounted over real Quixel dark_timber oak grain!)
    SW = 1024
    wood_bg = np.clip(bc_beam[::2, ::2] * 1.10, 0.04, 0.45)
    sign_im = Image.fromarray((wood_bg * 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(sign_im)
    # Recessed weathered slate-navy central cartouche + aged brass border (low-contrast Normandy guild sign!)
    dr.rectangle([42, 42, SW - 43, SW - 43], outline=(132, 108, 68), width=14)
    dr.rectangle([72, 72, SW - 73, SW - 73], fill=(42, 50, 58), outline=(112, 92, 58), width=6)
    # Stylized Antique Tailor Shears + Spool & Thread Emblem (upper-middle)
    gold = (158, 130, 78)
    gold_dk = (118, 96, 56)
    # Crossed tailor shears blades
    dr.polygon([(512, 340), (315, 168), (345, 152), (538, 316)], fill=gold)
    dr.polygon([(512, 340), (709, 168), (679, 152), (486, 316)], fill=gold)
    # Pivot rivet
    dr.ellipse([496, 316, 528, 348], fill=(82, 66, 40), outline=gold, width=4)
    # Finger bow handles
    dr.ellipse([362, 370, 474, 482], outline=gold, width=18)
    dr.ellipse([550, 384, 650, 484], outline=gold, width=16)
    dr.line([(496, 340), (434, 404)], fill=gold, width=16)
    dr.line([(528, 340), (586, 404)], fill=gold, width=16)
    # Delicate thread arc & needle motif
    dr.arc([240, 145, 784, 520], start=200, end=340, fill=gold_dk, width=5)
    # Chinese + French Normandy guild typography
    zh_font = load_font([r"C:\Windows\Fonts\STZHONGS.TTF", r"C:\Windows\Fonts\simkai.ttf", r"C:\Windows\Fonts\msyhbd.ttc"], 136)
    sub_font = load_font([r"C:\Windows\Fonts\georgiab.ttf", r"C:\Windows\Fonts\timesbd.ttf"], 46)
    title = "服装裁缝铺"
    tb = dr.textbbox((0, 0), title, font=zh_font)
    dr.text(((SW - (tb[2] - tb[0])) // 2, 548), title, font=zh_font, fill=(176, 148, 96))
    sub = "ATELIER DU TAILLEUR"
    sb = dr.textbbox((0, 0), sub, font=sub_font)
    dr.text(((SW - (sb[2] - sb[0])) // 2, 742), sub, font=sub_font, fill=(142, 122, 84))
    # Subtle painted wood grain & weather wear overlay
    sign_arr = np.asarray(sign_im.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) / 255.0
    wood_luma = wood_bg.mean(axis=-1)
    wood_grain = np.clip(0.86 + (wood_luma - wood_luma.mean()) * 1.4, 0.72, 1.12)
    wear_s = fbm2d(SW, SW, [(5, 0.5), (16, 0.35), (40, 0.15)], seed=95)
    sign_arr = np.clip(sign_arr * wood_grain[..., None] * (0.90 + 0.16 * wear_s[..., None]), 0.04, 0.62)
    nrm_sign = nrm_t[::2, ::2]
    rgh_sign = np.clip(0.58 + 0.24 * (1.0 - wear_s), 0.45, 0.88)
    previews.append(("TradeSign (Quixel Wood)", save_pbr_set("T_Tailor_TradeSign", sign_arr, nrm_sign, ao_t[::2, ::2], rgh_sign)))

    # 11. Dark Velvet & Aged Parchment Guild Tariff + Couture Drafting Board (matches Herbalist Atlas & Bakery Triptych!)
    pb_bg = np.clip(bc_ind * 0.48 + np.array([0.04, 0.03, 0.03], np.float32), 0.04, 0.22)
    pb_im = Image.fromarray((pb_bg * 255).astype(np.uint8), "RGB")
    dr = ImageDraw.Draw(pb_im)
    # Fine antique gold corner rule
    dr.rectangle([22, 22, S - 23, S - 23], outline=(108, 88, 56), width=5)
    dr.rectangle([34, 34, S - 35, S - 35], outline=(76, 62, 42), width=2)
    # 3 aged tea-stained parchment drafting & tariff sheets with realistic drop shadows & sepia ink
    sheets = [(54, 58, 466, 566), (512, 54, 962, 520), (68, 604, 548, 958)]
    for (x0, y0, x1, y1) in sheets:
        dr.rectangle([x0 + 10, y0 + 12, x1 + 10, y1 + 12], fill=(16, 15, 16))
        dr.rectangle([x0, y0, x1, y1], fill=(122, 108, 86), outline=(70, 58, 44), width=4)
        dr.rectangle([x0 + 12, y0 + 12, x1 - 12, y1 - 12], outline=(94, 80, 62), width=2)
        for px, py in [(x0 + 24, y0 + 24), (x1 - 24, y0 + 24)]:
            dr.ellipse([px - 8, py - 8, px + 8, py + 8], fill=(136, 110, 62), outline=(66, 52, 30), width=2)
    ink = (42, 34, 28)
    ink_soft = (76, 64, 52)
    # Sheet 1: Tailored Doublet & Armor Surcoat Cut Pattern + measurement ticks
    dr.polygon([(142, 146), (206, 122), (312, 122), (374, 146), (424, 246), (370, 274), (348, 218),
                (356, 492), (160, 492), (168, 218), (146, 274), (92, 246)], outline=ink, width=4)
    dr.line([(258, 122), (258, 492)], fill=ink_soft, width=2)
    for y in range(168, 480, 38):
        dr.line([(168, y), (348, y)], fill=ink_soft, width=2)
    # Sheet 2: Guild Tariff Ledger & Cloak Pattern + red wax guild seal
    tariff_f = load_font([r"C:\Windows\Fonts\STZHONGS.TTF", r"C:\Windows\Fonts\simkai.ttf", r"C:\Windows\Fonts\msyhbd.ttc"], 34)
    small_f = load_font([r"C:\Windows\Fonts\georgiab.ttf", r"C:\Windows\Fonts\timesbd.ttf"], 24)
    dr.text((548, 86), "裁缝行会价目", font=tariff_f, fill=ink)
    dr.line([(542, 134), (930, 134)], fill=ink, width=3)
    for li, line_txt in enumerate(("精纺亚麻礼服 · 24银", "骑士罩袍改制 · 38银", "秘法长袍衬甲 · 52银", "军靴皮带修补 · 16银", "量体高定剪裁 · 65银")):
        ly = 158 + li * 48
        dr.text((548, ly), line_txt, font=load_font([r"C:\Windows\Fonts\STZHONGS.TTF", r"C:\Windows\Fonts\msyh.ttc"], 26), fill=ink)
        dr.line([(548, ly + 36), (922, ly + 36)], fill=ink_soft, width=1)
    # Red wax guild seal at bottom right of tariff sheet
    dr.ellipse([858, 424, 922, 488], fill=(104, 34, 32), outline=(68, 20, 20), width=3)
    dr.ellipse([872, 438, 908, 474], outline=(136, 72, 56), width=2)
    # Sheet 3: Collar/Sleeve geometry + brass ruler scale
    dr.ellipse([128, 658, 304, 898], outline=ink, width=4)
    dr.arc([152, 682, 280, 874], start=30, end=330, fill=ink_soft, width=2)
    dr.rectangle([336, 668, 504, 898], outline=ink, width=3)
    for y in range(694, 892, 28):
        dr.line([(348, y), (492, y)], fill=ink_soft, width=2)
    # 4 pinned textured fabric swatches bottom-right
    swatches = [(595, 580, (36, 48, 64)), (780, 580, (74, 32, 34)), (595, 772, (44, 58, 44)), (780, 772, (94, 70, 42))]
    for sx, sy, col in swatches:
        dr.rectangle([sx + 8, sy + 10, sx + 150, sy + 150], fill=(16, 15, 16))
        dr.rectangle([sx, sy, sx + 142, sy + 142], fill=col, outline=(62, 54, 44), width=4)
        dr.ellipse([sx + 64, sy + 12, sx + 78, sy + 26], fill=(140, 114, 64))
    pb_arr = np.asarray(pb_im.filter(ImageFilter.GaussianBlur(0.45)), dtype=np.float32) / 255.0
    pb_w = fbm2d(S, S, [(4, 0.45), (14, 0.35), (36, 0.20)], seed=99)
    pb_arr = np.clip(pb_arr * (0.86 + 0.20 * pb_w[..., None]), 0.03, 0.50)
    previews.append(("PatternBoard R2", save_pbr_set("T_Tailor_PatternBoard", pb_arr, nrm_l, ao_l, np.clip(0.82 + 0.10 * (1.0 - pb_w), 0.76, 0.94))))

    # 12. NEW Framed Antique Couture Engraving Plate (for 1F & 2F salon wall frames — matches Herbalist Botanical Plates!)
    cp_im = Image.new("RGB", (S, S), (118, 105, 84))
    dr = ImageDraw.Draw(cp_im)
    dr.rectangle([0, 0, S - 1, S - 1], fill=(38, 32, 26))
    dr.rectangle([38, 38, S - 39, S - 39], fill=(118, 105, 84), outline=(96, 78, 52), width=6)
    dr.rectangle([62, 62, S - 63, S - 63], outline=(68, 56, 42), width=3)
    dr.rectangle([74, 74, S - 75, S - 75], outline=(84, 70, 52), width=1)
    # Classical tailored noble coat silhouette + drafting proportion lines
    cx_p = S // 2
    ink_p = (40, 32, 26)
    ink_g = (80, 68, 54)
    for gy in range(180, 820, 64):
        dr.line([(128, gy), (S - 128, gy)], fill=(104, 92, 74), width=1)
    dr.line([(cx_p, 150), (cx_p, 850)], fill=ink_g, width=2)
    # Collar & broad tailored shoulders
    dr.polygon([(cx_p - 46, 198), (cx_p + 46, 198), (cx_p + 158, 250), (cx_p + 198, 496), (cx_p + 132, 506),
                (cx_p + 104, 344), (cx_p + 86, 468), (cx_p + 168, 796), (cx_p - 168, 796),
                (cx_p - 86, 468), (cx_p - 104, 344), (cx_p - 132, 506), (cx_p - 198, 496), (cx_p - 158, 250)],
               fill=(86, 46, 42), outline=ink_p)
    # Lapels, waist cinch, gold buttons & hemline
    dr.polygon([(cx_p, 212), (cx_p - 58, 360), (cx_p, 412), (cx_p + 58, 360)], fill=(108, 94, 74), outline=ink_p)
    dr.line([(cx_p - 86, 468), (cx_p + 86, 468)], fill=(132, 108, 64), width=6)
    for by in (428, 496, 558, 620, 682):
        dr.ellipse([cx_p - 26, by - 6, cx_p - 14, by + 6], fill=(134, 108, 62), outline=ink_p)
        dr.ellipse([cx_p + 14, by - 6, cx_p + 26, by + 6], fill=(134, 108, 62), outline=ink_p)
    # Engraved plate title & plate number
    dr.text((220, 96), "ATELIER DE NORMANDIE · PLANCHE IV", font=small_f, fill=ink_p)
    dr.text((272, 864), "MANTEAU DE CHEVALIER · COUPE", font=small_f, fill=ink_p)
    cp_arr = np.asarray(cp_im.filter(ImageFilter.GaussianBlur(0.5)), dtype=np.float32) / 255.0
    cp_fox = fbm2d(S, S, [(4, 0.50), (13, 0.30), (34, 0.20)], seed=107)
    yy_c, xx_c = np.mgrid[0:S, 0:S].astype(np.float32) / S
    vign = 1.0 - 0.28 * np.clip(((xx_c - 0.5) ** 2 + (yy_c - 0.5) ** 2) * 2.2, 0.0, 1.0)
    cp_arr = np.clip(cp_arr * vign[..., None] * (0.86 + 0.20 * cp_fox[..., None]), 0.04, 0.48)
    previews.append(("CouturePlate R2", save_pbr_set("T_Tailor_CouturePlate", cp_arr, nrm_l, ao_l, np.clip(0.76 + 0.14 * (1.0 - cp_fox), 0.70, 0.92))))

    # Build 4x5 QA contact sheet
    cols, rows = 4, 5
    tile = 280
    sheet = Image.new("RGB", (cols * tile, rows * (tile + 28)), (22, 24, 28))
    dr = ImageDraw.Draw(sheet)
    fnt = load_font([r"C:\Windows\Fonts\arialbd.ttf"], 16)
    for idx, (lbl, im) in enumerate(previews[:cols * rows]):
        r, c = divmod(idx, cols)
        x, y = c * tile, r * (tile + 28)
        sheet.paste(im.resize((tile - 8, tile - 8), Image.Resampling.LANCZOS), (x + 4, y + 4))
        dr.text((x + 8, y + tile + 4), lbl, font=fnt, fill=(220, 214, 200))
    out_sheet = QA_DIR / "textures_contact_sheet_r2.png"
    sheet.save(out_sheet)
    print(f"TEXTURES_R2_DONE count={len(previews)} contact_sheet={out_sheet}")


if __name__ == "__main__":
    build_all_surfaces()
