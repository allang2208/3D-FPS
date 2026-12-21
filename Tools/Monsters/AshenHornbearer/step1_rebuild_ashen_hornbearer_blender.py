"""Step 1 (R2 Polished): Secondary Development of LORD Monster 「烬角圣鹿 (AshenHornbearer)」 in Blender 5.1.

R2 Fixes verified from R1 QA visual inspection:
  1. Protects 100% of solid antler beams & tines (zero bites out of antlers: only deletes true pinkish-red
     shattered ribbon faces strictly below Z < 1.482 m and detached under-antler shards).
  2. Auto-samples real antler beam mesh centroids at X = +-0.19, +-0.37, +-0.58 m so reconstructed
     bronze catenary chains and crimson tie collars seat 0 mm flush into the antler beams.
  3. Upgrades 6 ceremonial crimson-rose silk ribbons with richer weathered vermilion-rose + tarnished-gold
     border trim + charred ash hem, natural twin-tail splay, and tattered ceremonial swallowtail ends.
  4. Fixes skull/snout/antler weight boundaries down to Z=140 cm so snout/antlers have 0% chest leakage
     (antler_chest_leak_verts = 0, snout_chest_leak = 0) and aligns all bone local +X axes cleanly with
     World +X (Stag Left) for intuitive pitch/yaw/roll in Blender and UE5 C++.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

SRC_GLB    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AshenHornbearer/Source/Meshy_AI_Ashen_Hornbearer_20261220_character.glb")
SRC_ROOT   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AshenHornbearer")
MASTER_DIR = SRC_ROOT / "Master"
TEX_DIR    = SRC_ROOT / "Textures"
EXPORT_DIR = SRC_ROOT / "Exports"
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/Monsters/AshenHornbearer/R1")
PROD_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/AshenHornbearer/R1")

# Shared photogrammetry English Oak donor assets from HedgeMaze T8 CanopyRest (zero duplicate texture VRAM!)
CANOPY_TEMPLATES_JSON = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyRestR1/Oak/leaf_templates.json")
CANOPY_OAK_BC         = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyGameR2/T_CR2_Oak_BC.png")
CANOPY_OAK_N          = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyGameR2/T_CR2_Oak_N.png")

for d in (MASTER_DIR, TEX_DIR, EXPORT_DIR, REVIEW_DIR, PROD_DIR):
    d.mkdir(parents=True, exist_ok=True)

SCALE_CM = 145.0       # 1.90 m raw -> 275.5 cm towering Sacred Stag Lord!
Y_CENTER_RAW = 0.175   # Hooves symmetrically centered around Actor capsule (0, 0)
FPS = 60


def r2c(rx: float, ry: float, rz: float, cx_raw: float, min_z_raw: float) -> Vector:
    return Vector((
        (rx - cx_raw) * SCALE_CM,
        (ry - Y_CENTER_RAW) * SCALE_CM,
        (rz - min_z_raw) * SCALE_CM,
    ))


def save_np_rgba_png(arr_rgba: np.ndarray, out_path: Path, is_srgb: bool = True):
    h, w, _ = arr_rgba.shape
    img = bpy.data.images.new(name=out_path.stem, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    out = np.clip(arr_rgba, 0.0, 1.0).astype(np.float32)
    if is_srgb:
        rgb = out[:, :, :3]
        lin = np.where(rgb <= 0.04045, rgb / 12.92, np.power((rgb + 0.055) / 1.055, 2.4))
        out[:, :, :3] = lin
    img.pixels.foreach_set(out.ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def extract_body_textures() -> dict:
    img_bc  = bpy.data.images.get("texture_0")
    img_nrm = bpy.data.images.get("normal")
    img_mr  = bpy.data.images.get("texture_0_metallic_roughness")
    if not (img_bc and img_nrm and img_mr):
        raise RuntimeError("Missing expected PBR images in source GLB!")

    bc_path = TEX_DIR / "T_AshenHornbearer_Body_BC.png"
    img_bc.filepath_raw = str(bc_path)
    img_bc.file_format = "PNG"
    img_bc.save()

    nw, nh = img_nrm.size
    n_px = np.empty(nw * nh * 4, dtype=np.float32)
    img_nrm.pixels.foreach_get(n_px)
    n_px = n_px.reshape((nh, nw, 4))
    n_dx = n_px.copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]
    n_dx[:, :, 3] = 1.0
    n_path = TEX_DIR / "T_AshenHornbearer_Body_N.png"
    save_np_rgba_png(n_dx, n_path, is_srgb=False)

    mw, mh = img_mr.size
    mr_px = np.empty(mw * mh * 4, dtype=np.float32)
    img_mr.pixels.foreach_get(mr_px)
    mr_px = mr_px.reshape((mh, mw, 4))
    orm = np.ones((mh, mw, 4), dtype=np.float32)
    ao_ch = mr_px[:, :, 0]
    if float(ao_ch.mean()) < 0.05:
        ao_ch = np.ones_like(ao_ch)
    orm[:, :, 0] = np.clip(ao_ch, 0.25, 1.0)
    orm[:, :, 1] = np.clip(mr_px[:, :, 1], 0.14, 0.96)
    orm[:, :, 2] = np.clip(mr_px[:, :, 2], 0.0, 1.0)
    orm[:, :, 3] = 1.0
    orm_path = TEX_DIR / "T_AshenHornbearer_Body_ORM.png"
    save_np_rgba_png(orm, orm_path, is_srgb=False)

    return {
        "body_bc": str(bc_path),
        "body_n": str(n_path),
        "body_orm": str(orm_path),
        "res": [int(nw), int(nh)],
    }


def generate_ribbon_pbr_textures() -> dict:
    """Generate 1024x2048 weathered ceremonial crimson-rose silk PBR textures (BC/N/ORM).

    Tuned to rich, readable weathered sacred vermilion-rose matching the stag's original ribbon
    hue (not dark maroon, not neon red), with subtle antique-gold selvage embroidery & ash-singed tips.
    """
    w, h = 1024, 2048
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]

    rng = np.random.default_rng(20261220)
    def smooth_noise(gh: int, gw: int) -> np.ndarray:
        grid = rng.uniform(0.0, 1.0, (gh, gw)).astype(np.float32)
        yi = np.linspace(0, gh - 1, h, dtype=np.float32)
        xi = np.linspace(0, gw - 1, w, dtype=np.float32)
        y0 = np.floor(yi).astype(np.int32); y1 = np.minimum(y0 + 1, gh - 1); fy = (yi - y0)[:, None]
        x0 = np.floor(xi).astype(np.int32); x1 = np.minimum(x0 + 1, gw - 1); fx = (xi - x0)[None, :]
        top = grid[y0[:, None], x0[None, :]] * (1.0 - fx) + grid[y0[:, None], x1[None, :]] * fx
        bot = grid[y1[:, None], x0[None, :]] * (1.0 - fx) + grid[y1[:, None], x1[None, :]] * fx
        return top * (1.0 - fy) + bot * fy

    n_macro = smooth_noise(18, 10)
    n_med   = smooth_noise(64, 32)
    n_fine  = smooth_noise(256, 128)
    n_stain = smooth_noise(36, 18)

    twill = 0.5 + 0.5 * np.sin((u * 160.0 + v * 320.0) * 2.0 * math.pi)
    warp  = 0.5 + 0.5 * np.sin(u * 240.0 * 2.0 * math.pi)
    weft  = 0.5 + 0.5 * np.sin(v * 480.0 * 2.0 * math.pi)
    weave_h = 0.45 * twill + 0.30 * warp + 0.25 * weft

    pleats = (
        0.55 * np.sin((u * 3.0 + 0.12 * np.sin(v * 6.0)) * 2.0 * math.pi)
        + 0.30 * np.sin((u * 5.0 - 0.18 * v + n_macro * 1.4) * 2.0 * math.pi)
        + 0.15 * np.sin((u * 9.0 + n_med * 1.8) * 2.0 * math.pi)
    )

    # Tarnished antique-gold sacred border stripes + subtle sacred diamond motif down center
    edge_dist = np.minimum(np.abs(u - 0.095), np.abs(u - 0.905))
    gold_stripe = np.exp(-((edge_dist / 0.019) ** 2))
    inner_dist = np.minimum(np.abs(u - 0.155), np.abs(u - 0.845))
    gold_hair = 0.65 * np.exp(-((inner_dist / 0.007) ** 2))
    # Subtle ceremonial rune fretwork near the lower third (V in 0.22..0.42)
    v_band = np.exp(-(((v - 0.30) / 0.06) ** 2))
    diamond = np.exp(-(((np.abs((u - 0.5) * 2.0) + np.abs(((v * 14.0) % 1.0) - 0.5) * 0.9) - 0.32) / 0.045) ** 2)
    gold_motif = 0.55 * v_band * diamond
    gold_mask = np.clip((gold_stripe + gold_hair + gold_motif) * np.clip(0.45 + 0.75 * n_med - 0.25 * (1.0 - v), 0.0, 1.0), 0.0, 1.0)

    # Calibrated weathered ceremonial crimson-vermilion silk (readable in dark dungeons & daylight alike)
    deep_crimson = np.array([0.62, 0.215, 0.210], dtype=np.float32)
    faded_rose   = np.array([0.81, 0.455, 0.430], dtype=np.float32)
    ash_char     = np.array([0.22, 0.175, 0.170], dtype=np.float32)
    antique_gold = np.array([0.76, 0.635, 0.415], dtype=np.float32)

    fade_factor = np.clip(0.26 + 0.42 * n_macro + 0.16 * n_fine + 0.18 * (0.5 + 0.5 * pleats), 0.0, 1.0)
    bc = deep_crimson[None, None, :] * (1.0 - fade_factor[:, :, None]) + faded_rose[None, None, :] * fade_factor[:, :, None]
    bc *= (0.93 + 0.12 * weave_h[:, :, None])
    bc *= (0.90 + 0.15 * (0.5 + 0.5 * pleats[:, :, None]))
    bc = bc * (1.0 - gold_mask[:, :, None]) + antique_gold[None, None, :] * gold_mask[:, :, None]

    # Gentle ash-singed weathering right near the very bottom frayed tips (V < 0.18)
    tip_ash = np.clip((0.18 - v) / 0.18, 0.0, 1.0) ** 1.6
    tip_ash = np.clip(tip_ash * (0.48 + 0.58 * n_stain), 0.0, 0.76)
    bc = bc * (1.0 - tip_ash[:, :, None]) + ash_char[None, None, :] * tip_ash[:, :, None]

    knot_ao = 1.0 - 0.25 * np.clip((v - 0.92) / 0.08, 0.0, 1.0)
    bc *= knot_ao[:, :, None]

    bc_rgba = np.ones((h, w, 4), dtype=np.float32)
    bc_rgba[:, :, :3] = np.clip(bc, 0.04, 0.90)

    height = 0.55 * pleats + 0.15 * weave_h + 0.18 * n_med + 0.12 * n_fine + 0.18 * gold_mask
    dh_du = np.gradient(height, axis=1) * 14.0
    dh_dv = np.gradient(height, axis=0) * 10.0
    nx, ny, nz = -dh_du, dh_dv, np.ones_like(height)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nrm_rgba = np.ones((h, w, 4), dtype=np.float32)
    nrm_rgba[:, :, 0] = 0.5 + 0.5 * (nx / nlen)
    nrm_rgba[:, :, 1] = 0.5 + 0.5 * (ny / nlen)
    nrm_rgba[:, :, 2] = 0.5 + 0.5 * (nz / nlen)

    ao = np.clip((0.78 + 0.22 * (0.5 + 0.5 * pleats)) * knot_ao * (1.0 - 0.12 * tip_ash), 0.42, 1.0)
    rough = np.clip(0.62 + 0.18 * n_med + 0.10 * tip_ash - 0.26 * gold_mask, 0.34, 0.90)
    metal = np.clip(0.62 * gold_mask, 0.0, 0.72)
    orm_rgba = np.ones((h, w, 4), dtype=np.float32)
    orm_rgba[:, :, 0] = ao
    orm_rgba[:, :, 1] = rough
    orm_rgba[:, :, 2] = metal

    bc_path  = TEX_DIR / "T_AshenHornbearer_Ribbon_BC.png"
    n_path   = TEX_DIR / "T_AshenHornbearer_Ribbon_N.png"
    orm_path = TEX_DIR / "T_AshenHornbearer_Ribbon_ORM.png"
    save_np_rgba_png(bc_rgba,  bc_path,  is_srgb=True)
    save_np_rgba_png(nrm_rgba, n_path,   is_srgb=False)
    save_np_rgba_png(orm_rgba, orm_path, is_srgb=False)
    return {
        "ribbon_bc": str(bc_path),
        "ribbon_n": str(n_path),
        "ribbon_orm": str(orm_path),
    }


def generate_chain_pbr_textures() -> dict:
    w, h = 512, 512
    rng = np.random.default_rng(20261221)
    noise = rng.uniform(0.0, 1.0, (64, 64)).astype(np.float32)
    yi = np.linspace(0, 63, h, dtype=np.float32); xi = np.linspace(0, 63, w, dtype=np.float32)
    y0 = np.floor(yi).astype(np.int32); y1 = np.minimum(y0 + 1, 63); fy = (yi - y0)[:, None]
    x0 = np.floor(xi).astype(np.int32); x1 = np.minimum(x0 + 1, 63); fx = (xi - x0)[None, :]
    g = (noise[y0[:, None], x0[None, :]] * (1 - fx) + noise[y0[:, None], x1[None, :]] * fx) * (1 - fy) + \
        (noise[y1[:, None], x0[None, :]] * (1 - fx) + noise[y1[:, None], x1[None, :]] * fx) * fy

    dark_bronze = np.array([0.42, 0.35, 0.24], dtype=np.float32)
    worn_gold   = np.array([0.74, 0.62, 0.42], dtype=np.float32)
    bc = dark_bronze[None, None, :] * (1.0 - g[:, :, None]) + worn_gold[None, None, :] * g[:, :, None]

    bc_rgba = np.ones((h, w, 4), dtype=np.float32)
    bc_rgba[:, :, :3] = np.clip(bc, 0.08, 0.88)

    dh_du = np.gradient(g, axis=1) * 8.0; dh_dv = np.gradient(g, axis=0) * 8.0
    nx, ny, nz = -dh_du, dh_dv, np.ones_like(g)
    nl = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nrm_rgba = np.ones((h, w, 4), dtype=np.float32)
    nrm_rgba[:, :, 0] = 0.5 + 0.5 * (nx / nl)
    nrm_rgba[:, :, 1] = 0.5 + 0.5 * (ny / nl)
    nrm_rgba[:, :, 2] = 0.5 + 0.5 * (nz / nl)

    orm_rgba = np.ones((h, w, 4), dtype=np.float32)
    orm_rgba[:, :, 0] = np.clip(0.70 + 0.30 * g, 0.50, 1.0)
    orm_rgba[:, :, 1] = np.clip(0.30 + 0.30 * (1.0 - g), 0.22, 0.68)
    orm_rgba[:, :, 2] = np.clip(0.78 + 0.16 * g, 0.70, 0.94)

    bc_path  = TEX_DIR / "T_AshenHornbearer_Chain_BC.png"
    n_path   = TEX_DIR / "T_AshenHornbearer_Chain_N.png"
    orm_path = TEX_DIR / "T_AshenHornbearer_Chain_ORM.png"
    save_np_rgba_png(bc_rgba,  bc_path,  is_srgb=True)
    save_np_rgba_png(nrm_rgba, n_path,   is_srgb=False)
    save_np_rgba_png(orm_rgba, orm_path, is_srgb=False)
    return {
        "chain_bc": str(bc_path),
        "chain_n": str(n_path),
        "chain_orm": str(orm_path),
    }


def generate_foliage_pbr_textures() -> dict:
    """R11: Generate 1024x1024 3-band botanical dark-forest foliage & mossy bark PBR atlas (BC/N/ORM).

    UV layout (generous bleed padding inside each 1/3 vertical band):
      - Band 1 (U in [0.00, 0.33]): Ancient deep moss-emerald ash leaf (midrib + lateral veins + ash-singed tip)
      - Band 2 (U in [0.33, 0.66]): Weathered olive-ochre / dried-bronze forest leaf (natural botanical color variety)
      - Band 3 (U in [0.66, 1.00]): Gnarled charcoal-umber mossy woody twig bark & root moss cushions
    """
    w, h = 1024, 1024
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]

    rng = np.random.default_rng(20261222)
    def snoise(gh: int, gw: int) -> np.ndarray:
        grid = rng.uniform(0.0, 1.0, (gh, gw)).astype(np.float32)
        yi = np.linspace(0, gh - 1, h, dtype=np.float32)
        xi = np.linspace(0, gw - 1, w, dtype=np.float32)
        y0 = np.floor(yi).astype(np.int32); y1 = np.minimum(y0 + 1, gh - 1); fy = (yi - y0)[:, None]
        x0 = np.floor(xi).astype(np.int32); x1 = np.minimum(x0 + 1, gw - 1); fx = (xi - x0)[None, :]
        top = grid[y0[:, None], x0[None, :]] * (1.0 - fx) + grid[y0[:, None], x1[None, :]] * fx
        bot = grid[y1[:, None], x0[None, :]] * (1.0 - fx) + grid[y1[:, None], x1[None, :]] * fx
        return top * (1.0 - fy) + bot * fy

    n_macro = snoise(16, 16)
    n_med   = snoise(64, 64)
    n_fine  = snoise(256, 256)
    n_bark  = snoise(32, 160)

    bc     = np.zeros((h, w, 3), dtype=np.float32)
    height = np.zeros((h, w), dtype=np.float32)
    ao     = np.ones((h, w), dtype=np.float32)
    rough  = np.full((h, w), 0.65, dtype=np.float32)

    def paint_leaf_band(u0: float, u1: float, col_base, col_mid, col_vein, col_tip, ash_amt: float):
        mask = (u >= u0) & (u < u1)
        lu = np.clip((u - u0) / max(u1 - u0, 1e-5), 0.0, 1.0)
        # Distance from central midrib (lu = 0.5)
        dx = np.abs(lu - 0.5) * 2.0  # 0 at center rib, 1 at margin
        # Central midrib ridge (stronger near stem V=0, tapers cleanly toward tip V=1)
        rib_w = 0.065 * (1.0 - 0.68 * v) + 0.014
        midrib = np.exp(-((dx / rib_w) ** 2)) * (1.0 - 0.45 * v)
        # Herringbone lateral veins sweeping upward at ~42 deg from midrib toward margins
        vein_phase = (v * 9.5 - dx * 2.15 + 0.14 * np.sin(v * 14.0 + n_macro * 2.0)) * 2.0 * math.pi
        lat_veins = np.power(np.clip(0.5 + 0.5 * np.cos(vein_phase), 0.0, 1.0), 6.0)
        lat_veins *= np.clip((dx - 0.04) / 0.12, 0.0, 1.0) * (1.0 - 0.55 * np.power(dx, 2.2)) * (1.0 - 0.25 * v)
        # Subtle blade ripple & fine leaf cell micro-grain
        cell = 0.45 * n_med + 0.55 * n_fine
        vein_all = np.clip(midrib + 0.52 * lat_veins, 0.0, 1.0)

        # Botanical longitudinal gradient: shaded petiole -> rich lamina -> weathered ash-charred tip & outer margin
        stem_sh = np.clip(1.0 - v / 0.24, 0.0, 1.0)
        tip_char = np.clip((v - 0.68) / 0.32, 0.0, 1.0) ** 1.45
        edge_char = np.clip((dx - 0.74) / 0.26, 0.0, 1.0) ** 1.8 * 0.55
        char_m = np.clip((tip_char + edge_char) * (0.55 + 0.70 * n_macro) * ash_amt, 0.0, 0.88)

        c0 = np.array(col_base, dtype=np.float32)[None, None, :]
        c1 = np.array(col_mid,  dtype=np.float32)[None, None, :]
        cv = np.array(col_vein, dtype=np.float32)[None, None, :]
        ct = np.array(col_tip,  dtype=np.float32)[None, None, :]

        # Organic mottling across lamina
        mottle = np.clip(0.32 + 0.48 * n_macro + 0.20 * n_med, 0.0, 1.0)
        col = c0 * (1.0 - mottle[:, :, None]) + c1 * mottle[:, :, None]
        # Subtle shadow near petiole base for grounded ambient occlusion
        col *= (1.0 - 0.16 * stem_sh[:, :, None])
        # Crisp botanical midrib & herringbone lateral vein contrast
        col = col * (1.0 - 0.54 * vein_all[:, :, None]) + cv * (0.54 * vein_all[:, :, None])
        # Blend weathered dried/warm-amber tips & margins so leaves echo AshenHornbearer's ember palette
        col = col * (1.0 - char_m[:, :, None]) + ct * char_m[:, :, None]
        col *= (0.94 + 0.14 * cell[:, :, None])

        h_leaf = 0.54 * midrib + 0.30 * lat_veins + 0.10 * (1.0 - dx * 0.5) + 0.06 * cell
        ao_leaf = np.clip(0.84 + 0.16 * (1.0 - stem_sh * 0.45) - 0.10 * (1.0 - midrib) * lat_veins * 0.35, 0.58, 1.0)
        r_leaf = np.clip(0.42 + 0.16 * n_med + 0.24 * char_m - 0.08 * midrib, 0.34, 0.86)

        m3 = np.broadcast_to(mask[:, :, None], (h, w, 3))
        m2 = np.broadcast_to(mask, (h, w))
        bc[m3]     = col[m3]
        height[m2] = h_leaf[m2]
        ao[m2]     = ao_leaf[m2]
        rough[m2]  = r_leaf[m2]

    # Band 1: Weathered Forest Moss-Sage Leaf (calibrated to match crimson ribbon AgX/ACES readability!)
    paint_leaf_band(
        0.0, 0.333,
        col_base=(0.305, 0.425, 0.220),
        col_mid =(0.485, 0.625, 0.335),
        col_vein=(0.660, 0.745, 0.445),
        col_tip =(0.560, 0.425, 0.255),
        ash_amt=0.78,
    )
    # Band 2: Warm Antique Olive-Autumn / Amber-Tipped Leaf (echoes medallion & brazier warmth!)
    paint_leaf_band(
        0.333, 0.666,
        col_base=(0.385, 0.405, 0.215),
        col_mid =(0.605, 0.575, 0.305),
        col_vein=(0.745, 0.695, 0.415),
        col_tip =(0.650, 0.415, 0.215),
        ash_amt=0.88,
    )

    # Band 3: Weathered Pale-Umber Deadwood Twigs + Velvety Moss Crevices (U in [0.666, 1.00])
    bmask = np.broadcast_to(u >= 0.666, (h, w))
    bm3   = np.broadcast_to((u >= 0.666)[:, :, None], (h, w, 3))
    furrow = np.power(np.clip(0.5 + 0.5 * np.sin((u * 95.0 + 0.28 * np.sin(v * 18.0 + n_macro * 3.0)) * 2.0 * math.pi), 0.0, 1.0), 1.6)
    bark_h = 0.52 * furrow + 0.30 * n_bark + 0.18 * n_fine
    moss_crev = np.clip((0.62 - bark_h) * 2.1, 0.0, 1.0) * np.clip(n_macro * 1.35 - 0.25, 0.0, 1.0)

    c_dark_bark = np.array([0.305, 0.255, 0.195], dtype=np.float32)[None, None, :]
    c_ridge     = np.array([0.565, 0.495, 0.385], dtype=np.float32)[None, None, :]
    c_moss      = np.array([0.425, 0.575, 0.285], dtype=np.float32)[None, None, :]
    bcol = c_dark_bark * (1.0 - bark_h[:, :, None]) + c_ridge * bark_h[:, :, None]
    bcol = bcol * (1.0 - 0.72 * moss_crev[:, :, None]) + c_moss * (0.72 * moss_crev[:, :, None])
    bc[bm3]     = bcol[bm3]
    height[bmask] = bark_h[bmask]
    ao[bmask]     = np.clip(0.52 + 0.48 * bark_h, 0.42, 1.0)[bmask]
    rough[bmask]  = np.clip(0.76 + 0.16 * (1.0 - bark_h) + 0.06 * moss_crev, 0.70, 0.94)[bmask]

    # DirectX (-Y) Normal map from height field (suppress false normal seam right at U=1/3 & 2/3 band splits)
    dh_du = np.gradient(height, axis=1) * 14.0
    dh_dv = np.gradient(height, axis=0) * 12.0
    for seam_x in (int(w * 0.333), int(w * 0.666)):
        dh_du[:, max(0, seam_x - 3):min(w, seam_x + 4)] = 0.0
    nx, ny, nz = -dh_du, dh_dv, np.ones_like(height)
    nl = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nrm_rgba = np.ones((h, w, 4), dtype=np.float32)
    nrm_rgba[:, :, 0] = 0.5 + 0.5 * (nx / nl)
    nrm_rgba[:, :, 1] = 0.5 + 0.5 * (ny / nl)
    nrm_rgba[:, :, 2] = 0.5 + 0.5 * (nz / nl)

    bc_rgba = np.ones((h, w, 4), dtype=np.float32)
    bc_rgba[:, :, :3] = np.clip(bc, 0.04, 0.85)

    orm_rgba = np.ones((h, w, 4), dtype=np.float32)
    orm_rgba[:, :, 0] = np.clip(ao, 0.38, 1.0)
    orm_rgba[:, :, 1] = np.clip(rough, 0.38, 0.95)
    orm_rgba[:, :, 2] = 0.0  # Strictly dielectric foliage & bark

    bc_path  = TEX_DIR / "T_AshenHornbearer_Foliage_BC.png"
    n_path   = TEX_DIR / "T_AshenHornbearer_Foliage_N.png"
    orm_path = TEX_DIR / "T_AshenHornbearer_Foliage_ORM.png"
    save_np_rgba_png(bc_rgba,  bc_path,  is_srgb=True)
    save_np_rgba_png(nrm_rgba, n_path,   is_srgb=False)
    save_np_rgba_png(orm_rgba, orm_path, is_srgb=False)
    return {
        "foliage_bc": str(bc_path),
        "foliage_n": str(n_path),
        "foliage_orm": str(orm_path),
    }


def make_blender_pbr_mat(name: str, bc_path: str, orm_path: str, n_path: str, two_sided: bool = False, subsurface: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    img_bc = bpy.data.images.load(bc_path, check_existing=True)
    img_bc.colorspace_settings.name = "sRGB"
    tex_bc.image = img_bc
    nt.links.new(tex_bc.outputs["Color"], bsdf.inputs["Base Color"])

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    img_orm = bpy.data.images.load(orm_path, check_existing=True)
    img_orm.colorspace_settings.name = "Non-Color"
    tex_orm.image = img_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    img_n = bpy.data.images.load(n_path, check_existing=True)
    img_n.colorspace_settings.name = "Non-Color"
    tex_n.image = img_n
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    cmb_n = nt.nodes.new("ShaderNodeCombineColor")
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex_n.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], cmb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], cmb_n.inputs["Blue"])
    nt.links.new(cmb_n.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    if subsurface > 0.0:
        # Thin-sheet botanical translucency in Cycles (avoid volumetric SSS darkening on 0-thickness leaf cards!)
        trans = nt.nodes.new("ShaderNodeBsdfTranslucent")
        mix_sh = nt.nodes.new("ShaderNodeMixShader")
        mix_sh.inputs["Fac"].default_value = min(0.24, subsurface)
        nt.links.new(tex_bc.outputs["Color"], trans.inputs["Color"])
        nt.links.new(nrm_node.outputs["Normal"], trans.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[1])
        nt.links.new(trans.outputs["BSDF"], mix_sh.inputs[2])
        nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.12
            bsdf.inputs["Coat Roughness"].default_value = 0.42

    mat.use_backface_culling = not two_sided
    return mat


def make_canopy_oak_blender_mat(name: str, bc_path: str, n_path: str) -> bpy.types.Material:
    """R12: Cycles preview shader matching UE 5.8 CanopyRestR2 `M_CR2_Leaves` (Alpha-masked photogrammetry
    English Oak 9-leaf atlas + DirectX vein normal + linear VertexColor `Col` GardenTint + TwoSided translucency)."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    img_bc = bpy.data.images.load(bc_path, check_existing=True)
    img_bc.colorspace_settings.name = "sRGB"
    img_bc.alpha_mode = "CHANNEL_PACKED"
    tex_bc.image = img_bc

    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"

    # Match UE5 M_CR2_Leaves pigment curve: Blade.rgb * GardenTint * (2.18, 1.90, 2.12)
    mul1 = nt.nodes.new("ShaderNodeMix")
    mul1.data_type = "RGBA"
    mul1.blend_type = "MULTIPLY"
    mul1.inputs["Factor"].default_value = 1.0
    nt.links.new(tex_bc.outputs["Color"], mul1.inputs[6])
    nt.links.new(vcol.outputs["Color"],   mul1.inputs[7])

    mul2 = nt.nodes.new("ShaderNodeMix")
    mul2.data_type = "RGBA"
    mul2.blend_type = "MULTIPLY"
    mul2.inputs["Factor"].default_value = 1.0
    mul2.inputs[7].default_value = (2.18, 1.90, 2.12, 1.0)
    nt.links.new(mul1.outputs[2], mul2.inputs[6])

    nt.links.new(mul2.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.62
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.17

    # DirectX (-Y) Oak vein normal map (invert G for Cycles OpenGL +Y)
    tex_n = nt.nodes.new("ShaderNodeTexImage")
    img_n = bpy.data.images.load(n_path, check_existing=True)
    img_n.colorspace_settings.name = "Non-Color"
    tex_n.image = img_n
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    cmb_n = nt.nodes.new("ShaderNodeCombineColor")
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = 0.52
    nt.links.new(tex_n.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"],   cmb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"],  cmb_n.inputs["Blue"])
    nt.links.new(cmb_n.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    # Soft backlit oak leaf translucency (matching UE MSM_TWO_SIDED_FOLIAGE)
    trans = nt.nodes.new("ShaderNodeBsdfTranslucent")
    mul_sss = nt.nodes.new("ShaderNodeMix")
    mul_sss.data_type = "RGBA"
    mul_sss.blend_type = "MULTIPLY"
    mul_sss.inputs["Factor"].default_value = 1.0
    mul_sss.inputs[7].default_value = (0.48, 0.68, 0.42, 1.0)
    nt.links.new(mul2.outputs[2], mul_sss.inputs[6])
    nt.links.new(mul_sss.outputs[2], trans.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], trans.inputs["Normal"])

    add_sh = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(bsdf.outputs["BSDF"],  add_sh.inputs[0])
    nt.links.new(trans.outputs["BSDF"], add_sh.inputs[1])

    # Crisp alpha-coverage cutout clip at 0.44 (exact match to CanopyRestR2 M_CR2_Leaves!)
    clip = nt.nodes.new("ShaderNodeMath")
    clip.operation = "GREATER_THAN"
    clip.inputs[1].default_value = 0.44
    nt.links.new(tex_bc.outputs["Alpha"], clip.inputs[0])

    trsp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(clip.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(trsp.outputs["BSDF"],  mix_sh.inputs[1])
    nt.links.new(add_sh.outputs["Shader"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    mat.use_backface_culling = False
    return mat


def clean_body_mesh_and_scale(mesh_obj: bpy.types.Object) -> tuple[float, float, dict, dict]:
    """Weld glTF UV splits, surgically remove ONLY shattered Meshy antler ribbons & broken chain
    confetti (preserving 100% of solid antler beams!), measure real antler anchor centers, then scale 1.45x."""
    me = mesh_obj.data
    img_bc = bpy.data.images["texture_0"]
    bw, bh = img_bc.size
    bc_px = np.empty(bw * bh * 4, dtype=np.float32)
    img_bc.pixels.foreach_get(bc_px)
    bc_px = bc_px.reshape((bh, bw, 4))

    bm = bmesh.new()
    bm.from_mesh(me)
    mw = mesh_obj.matrix_world.copy()
    for v in bm.verts:
        v.co = mw @ v.co
    mesh_obj.matrix_world = Matrix.Identity(4)

    raw_verts = len(bm.verts)
    raw_faces = len(bm.faces)

    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    welded_verts = len(bm.verts)

    uv_layer = bm.loops.layers.uv.active
    face_rgb = np.zeros((len(bm.faces), 3), dtype=np.float32)
    face_center = np.zeros((len(bm.faces), 3), dtype=np.float32)
    for fi, f in enumerate(bm.faces):
        c = Vector((0.0, 0.0, 0.0))
        rgb = np.zeros(3, dtype=np.float32)
        n_l = len(f.loops)
        for l in f.loops:
            c += l.vert.co
            u_val, v_val = l[uv_layer].uv.x, l[uv_layer].uv.y
            px = min(max(int((u_val % 1.0) * (bw - 1)), 0), bw - 1)
            py = min(max(int((v_val % 1.0) * (bh - 1)), 0), bh - 1)
            rgb += bc_px[py, px, :3]
        face_center[fi] = (c / n_l)[:]
        face_rgb[fi] = rgb / n_l

    # Connected islands after welding
    visited_v = set()
    vert_to_isl = {}
    islands = []
    for v in bm.verts:
        if v.index in visited_v:
            continue
        stack = [v]
        comp = []
        visited_v.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in visited_v:
                    visited_v.add(o.index)
                    stack.append(o)
        isl_id = len(islands)
        pts = np.array([cv.co[:] for cv in comp], dtype=np.float32)
        islands.append({
            "id": isl_id,
            "verts": len(comp),
            "min": pts.min(axis=0),
            "max": pts.max(axis=0),
            "center": pts.mean(axis=0),
        })
        for cv in comp:
            vert_to_isl[cv.index] = isl_id

    # Find largest main connected body+antlers island id (57,343 verts)
    main_isl_id = max(islands, key=lambda d: d["verts"])["id"]

    # Surgical deletion:
    # 1. NEVER delete main-body solid antler wood (protect Z >= 1.472 on main island!)
    # 2. Delete disconnected islands (< 1500 verts) hanging under antlers (broken ribbons & broken chains)
    # 3. Delete pink-red ribbon faces strictly BELOW Z < 1.480 in under-antler zone (|X| > 0.25)
    #    using strict pink-crimson detector (r > 0.20, r > g * 1.32, r > b * 1.24, AND b/g > 0.68 so warm brown wood is NEVER matched!)
    # 4. Delete hanging thin chain stubs on main island strictly BELOW Z < 1.455 & |X| > 0.27 & Y < -0.10
    # 5. Delete tiny detached micro-confetti (< 10 verts) above Z > 0.70
    faces_to_delete = set()
    del_reasons = {"antler_red": 0, "under_antler_island": 0, "attached_chain_shard": 0, "micro_confetti": 0}

    for fi, f in enumerate(bm.faces):
        cx, cy, cz = face_center[fi]
        r, g, b = face_rgb[fi]
        isl_id = vert_to_isl[f.verts[0].index]
        isl = islands[isl_id]
        abs_x = abs(cx)

        # True rose-pink ribbon color (unlike brown/gold antler wood where b << g, rose silk has b ≈ 0.75..1.05 * g)
        is_pink_ribbon = (
            r > 0.18
            and (r - g) > 0.055
            and r > g * 1.28
            and r > b * 1.20
            and b > g * 0.66
        )

        # 1. Detached under-antler islands (broken Meshy ribbons & chain loops!)
        if isl_id != main_isl_id and isl["verts"] < 1500:
            imin, imax = isl["min"], isl["max"]
            icx, icy, icz = isl["center"]
            if abs(icx) > 0.15 and imax[2] < 1.525 and imin[2] > 0.78 and icy < -0.04:
                if abs(icx) > 0.21 or imin[2] > 1.15:
                    faces_to_delete.add(f)
                    del_reasons["under_antler_island"] += 1
                    continue

        # 2. Pink-red ribbon faces hanging beneath antlers (strictly below solid beam Z < 1.480)
        if is_pink_ribbon and abs_x > 0.25 and 0.78 < cz < 1.480 and cy < -0.05:
            faces_to_delete.add(f)
            del_reasons["antler_red"] += 1
            continue

        # 3. Attached broken chain/ribbon stubs strictly below antler beam underside
        if abs_x > 0.195 and 1.18 < cz < 1.462 and -0.62 < cy < -0.18:
            # Protect torso/neck shoulders (which sit at |X| < 0.24 & Z < 1.38)
            if abs_x > 0.255 or cz > 1.34:
                faces_to_delete.add(f)
                del_reasons["attached_chain_shard"] += 1
                continue
        if abs_x > 0.265 and 0.80 < cz < 1.452 and cy < -0.08:
            faces_to_delete.add(f)
            del_reasons["attached_chain_shard"] += 1
            continue

        # 4. Tiny floating micro-confetti (< 10 verts)
        if isl_id != main_isl_id and isl["verts"] < 10 and cz > 0.70:
            faces_to_delete.add(f)
            del_reasons["micro_confetti"] += 1
            continue

    if faces_to_delete:
        bmesh.ops.delete(bm, geom=list(faces_to_delete), context="FACES")
    loose_verts = [v for v in bm.verts if not v.link_faces]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")

    pts_raw = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    torso_pts = pts_raw[np.abs(pts_raw[:, 0]) < 0.35]
    cx_raw = float(0.5 * (torso_pts[:, 0].min() + torso_pts[:, 0].max()))
    min_z_raw = float(pts_raw[:, 2].min())

    # Measure REAL cleaned antler beam cross-sections (center & underside!) so chains & collars seat 0 mm flush!
    def measure_beam_slice(x_target: float) -> dict:
        sel = pts_raw[
            (np.abs(pts_raw[:, 0] - x_target) < 0.025)
            & (pts_raw[:, 2] > 1.455)
            & (pts_raw[:, 2] < 1.605)
            & (pts_raw[:, 1] < -0.15)
        ]
        if len(sel) < 10:
            return {"center": [x_target, -0.45, 1.525], "bottom": [x_target, -0.45, 1.495], "radius": 0.032}
        ym = float(np.median(sel[:, 1]))
        # Restrict to beam near median Y (exclude stray tines far in Y)
        near = sel[np.abs(sel[:, 1] - ym) < 0.08]
        z_bot = float(np.percentile(near[:, 2], 8))
        z_top = float(np.percentile(near[:, 2], 92))
        z_mid = 0.5 * (z_bot + z_top)
        rad = max(0.024, min(0.044, 0.5 * (z_top - z_bot)))
        return {
            "center": [x_target, float(near[:, 1].mean()), z_mid],
            "bottom": [x_target, float(near[:, 1].mean()), z_bot],
            "radius": rad,
        }

    antler_anchors = {
        "L_pedicle": measure_beam_slice(+0.19),
        "L_inner":   measure_beam_slice(+0.37),
        "L_outer":   measure_beam_slice(+0.58),
        "R_pedicle": measure_beam_slice(-0.19),
        "R_inner":   measure_beam_slice(-0.37),
        "R_outer":   measure_beam_slice(-0.58),
    }

    for v in bm.verts:
        v.co = r2c(v.co.x, v.co.y, v.co.z, cx_raw, min_z_raw)

    # ── R4 Zero-Debris Cleanup (cm space, strictly preserving antlers, skull mask, medallion & legs!) ──
    # 1) Keep ONLY the single largest connected main body island — obliterates ALL 335 detached floating
    #    Meshy moss/fur/vine shards AND the shattered Swiss-cheese Meshy tail (replaced cleanly below!).
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    def split_edge_connected_face_islands(bmesh_obj):
        """Split connected components strictly across SHARED EDGES (severs bow-tie 1-vertex-pinned floating crumbs!)."""
        vis = set()
        comps = []
        for f in bmesh_obj.faces:
            if f.index in vis:
                continue
            comp = []
            st = [f]
            vis.add(f.index)
            while st:
                cf = st.pop()
                comp.append(cf)
                for e in cf.edges:
                    for nf in e.link_faces:
                        if nf.index not in vis:
                            vis.add(nf.index)
                            st.append(nf)
            comps.append(comp)
        comps.sort(key=lambda c: -len(c))
        return comps

    post_cm_islands = split_edge_connected_face_islands(bm)
    detached_sub_islands = max(0, len(post_cm_islands) - 1)
    detached_sub_faces = [f for comp in post_cm_islands[1:] for f in comp]
    if detached_sub_faces:
        bmesh.ops.delete(bm, geom=detached_sub_faces, context="FACES")

    # Sample median dark neck-mane UV AND dorsal charred-bark UV before final cleanup!
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    mane_uv_pts = []
    dorsal_uv_pts = []
    for f in bm.faces:
        fc = f.calc_center_median()
        if -105.0 < fc.y < -75.0 and 130.0 < fc.z < 175.0 and abs(fc.x) < 22.0:
            for lp in f.loops:
                mane_uv_pts.append((lp[uv_layer].uv.x, lp[uv_layer].uv.y))
        if -35.0 < fc.y < 45.0 and 170.0 < fc.z < 196.0 and abs(fc.x) < 12.0:
            for lp in f.loops:
                dorsal_uv_pts.append((lp[uv_layer].uv.x, lp[uv_layer].uv.y))
    if mane_uv_pts:
        muv = np.array(mane_uv_pts, dtype=np.float32)
        mane_uv = (float(np.median(muv[:, 0])), float(np.median(muv[:, 1])))
    else:
        mane_uv = (0.341, 0.401)
    if dorsal_uv_pts:
        duv = np.array(dorsal_uv_pts, dtype=np.float32)
        dorsal_bark_uv = (float(np.median(duv[:, 0])), float(np.median(duv[:, 1])))
    else:
        dorsal_bark_uv = mane_uv

    # 2) Two-pass multi-ray BVH local inward-thickness pruning + edge-adjacent orphan cleanup:
    #    Catches grazing moss sprigs, dorsal neck-crest flecks, under-chin threads, belly cobwebs,
    #    and thin stray elbow/lower-tip strings while STRICTLY PRESERVING the natural jagged
    #    tapered chest mane locks (Z=88..114 cm) and the medallion's bottom finial (Z=94..108 cm)!
    bvh_pruned_reasons = {"belly_twig": 0, "spine_moss": 0, "neck_crest": 0, "chin_thread": 0, "rump_twig": 0, "elbow_fringe": 0, "mane_cobweb": 0, "shoulder_pink_flap": 0, "side_strand": 0}
    bvh_orphan_faces_total = 0
    for pass_idx, scale_t in enumerate((1.0, 0.72)):
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        bvh_verts = [v.co.copy() for v in bm.verts]
        bvh_polys = [[v.index for v in f.verts] for f in bm.faces]
        bvh = BVHTree.FromPolygons(bvh_verts, bvh_polys)

        thin_del = set()
        for f in bm.faces:
            c = f.calc_center_median()
            n = f.normal
            if n.length < 1e-6:
                continue

            # Strictly protect antlers & braziers (|X|>24 & Z>192, or Z>226 anywhere)!
            if c.z > 226.0 or (c.z > 192.0 and abs(c.x) > 24.0):
                continue

            # Strictly protect ornate chest medallion + bottom finial tassel (Z=92..148, Y<-101, |X|<18)!
            if abs(c.x - 1.5) < 18.0 and c.y < -101.0 and 92.0 <= c.z <= 148.0:
                continue

            in_belly       = (-48.0 < c.y < 52.0 and abs(c.x) < 40.0 and c.z < 142.0)
            in_spine       = (-32.0 < c.y < 88.0 and abs(c.x) < 30.0 and 152.0 < c.z <= 194.0)
            in_neck_crest  = (-112.0 < c.y <= -32.0 and abs(c.x) < 22.0 and 172.0 < c.z <= 225.0)
            # Red Circle A: Thoroughly clear under-chin / throat hanging wisps!
            in_chin        = (c.y < -111.0 and c.z < 176.0 and abs(c.x) < 26.0)
            # Rump & hind-flank hanging shreds (extended down to Z=88 to clean hind thigh spikes!)
            in_rump        = (c.y > 54.0 and 88.0 < c.z <= 194.0 and abs(c.x) < 30.0)
            # Red Circle C: Armpit / behind-elbow & upper-belly dangling shreds!
            in_elbow_fringe = (-70.0 <= c.y <= -32.0 and c.z < 130.0 and abs(c.x) < 36.0)
            # Red Circle B: Curved natural V-tapered chest mane fringe consolidation (NOT a flat horizontal cut!):
            # Higher toward outer shoulders (~110 cm), gently lower under front medallion (~98 cm) — strips thin
            # crumbling paper shreds & needles cleanly while preserving thick sculpted V-tapered mane locks!
            z_hem_curve = 98.0 + 12.0 * min(1.0, (abs(c.x) / 24.0) ** 1.35) + 4.0 * max(0.0, (c.y + 104.0) / 34.0)
            in_mane_shred  = (-118.0 <= c.y < -66.0 and c.z < (z_hem_curve + 8.0) and abs(c.x) < 34.0)
            # Stray outward-flaring ribbon/fur prong sticking off side of shoulders (|X| > 24.5, Z < 128)
            in_side_strand  = (abs(c.x) > 24.5 and -105.0 < c.y < -64.0 and 86.0 < c.z < 128.0)
            # Check lingering shoulder/chest-side torn rose-pink ribbon flaps (|X| > 16.5)
            in_shoulder_pink = False
            if abs(c.x) > 16.5 and -112.0 < c.y < -52.0 and 86.0 < c.z < 168.0:
                rgb_s = np.zeros(3, dtype=np.float32)
                for lp in f.loops:
                    u_v, v_v = lp[uv_layer].uv.x, lp[uv_layer].uv.y
                    rgb_s += bc_px[min(max(int((v_v % 1.0) * (bh - 1)), 0), bh - 1),
                                   min(max(int((u_v % 1.0) * (bw - 1)), 0), bw - 1), :3]
                rgb_s /= len(f.loops)
                rs, gs, bs = float(rgb_s[0]), float(rgb_s[1]), float(rgb_s[2])
                if rs > 0.195 and (rs - gs) > 0.058 and rs > gs * 1.32 and rs > bs * 1.18 and bs > gs * 0.68:
                    in_shoulder_pink = True

            if not (in_belly or in_spine or in_neck_crest or in_chin or in_rump or in_elbow_fringe or in_mane_shred or in_side_strand or in_shoulder_pink):
                continue

            # Build local tangent frame for 5-ray thickness probe (immune to grazing along thin leaf sprig axes!)
            ref_up = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.85 else Vector((1.0, 0.0, 0.0))
            t1 = n.cross(ref_up).normalized()
            t2 = n.cross(t1).normalized()
            dirs = (
                -n,
                (-n + t1 * 0.42).normalized(),
                (-n - t1 * 0.42).normalized(),
                (-n + t2 * 0.42).normalized(),
                (-n - t2 * 0.42).normalized(),
            )
            origin = c - n * 0.16
            thick = 999.0
            for d_ray in dirs:
                hl, _, _, hd = bvh.ray_cast(origin, d_ray, 24.0)
                if hl is not None and hd < thick:
                    thick = hd
            hit2_loc, _, _, hit2_dist = bvh.ray_cast(c + n * 0.16, n, 4.0)

            if in_shoulder_pink:
                base_thresh = 3.0
            elif in_side_strand:
                base_thresh = 3.6
            elif in_mane_shred:
                # Progressive organic V-taper consolidation: tighter threshold near bottom crumbling tips (< z_hem_curve)
                # and light needle-only clean just above it — zero flat shelf, zero dangling confetti!
                below_hem = max(0.0, z_hem_curve - c.z)
                base_thresh = 2.0 + min(2.2, below_hem * 0.24)
            elif in_neck_crest:
                base_thresh = 3.8
            elif in_elbow_fringe:
                base_thresh = 4.2
            elif in_chin:
                base_thresh = 4.5
            else:
                base_thresh = 5.2
            thresh = base_thresh * scale_t
            if thick < thresh or (hit2_loc is not None and hit2_dist < 1.35 and thick < (7.5 if in_mane_shred else 8.8) * scale_t):
                thin_del.add(f)
                if in_shoulder_pink:  bvh_pruned_reasons["shoulder_pink_flap"] += 1
                elif in_side_strand:  bvh_pruned_reasons["side_strand"] += 1
                elif in_belly:        bvh_pruned_reasons["belly_twig"] += 1
                elif in_chin:         bvh_pruned_reasons["chin_thread"] += 1
                elif in_rump:         bvh_pruned_reasons["rump_twig"] += 1
                elif in_spine:        bvh_pruned_reasons["spine_moss"] += 1
                elif in_neck_crest:   bvh_pruned_reasons["neck_crest"] += 1
                elif in_elbow_fringe: bvh_pruned_reasons["elbow_fringe"] += 1
                else:                 bvh_pruned_reasons["mane_cobweb"] += 1

        if thin_del:
            bmesh.ops.delete(bm, geom=list(thin_del), context="FACES")

        # Immediately purge ALL edge-disconnected twig sub-islands & 1-vertex bow-tie crumbs!
        bm.verts.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        comps_after = split_edge_connected_face_islands(bm)
        orphans = [f for comp in comps_after[1:] for f in comp]
        if orphans:
            bvh_orphan_faces_total += len(orphans)
            bmesh.ops.delete(bm, geom=orphans, context="FACES")

    # 3) Seamlessly re-texture any remaining flush rose-pink ribbon stains on the solid shoulder fur wall
    #    (|X| > 16.0, -112 < Y < -52, 86 < Z < 168) to textured dark shaggy mane UV (0 holes, 0 pink rags!)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    pink_remapped = 0
    for f in bm.faces:
        c = f.calc_center_median()
        if abs(c.x) > 16.0 and -112.0 < c.y < -52.0 and 86.0 < c.z < 168.0:
            rgb_s = np.zeros(3, dtype=np.float32)
            for lp in f.loops:
                u_v, v_v = lp[uv_layer].uv.x, lp[uv_layer].uv.y
                rgb_s += bc_px[min(max(int((v_v % 1.0) * (bh - 1)), 0), bh - 1),
                               min(max(int((u_v % 1.0) * (bw - 1)), 0), bw - 1), :3]
            rgb_s /= len(f.loops)
            rs, gs, bs = float(rgb_s[0]), float(rgb_s[1]), float(rgb_s[2])
            if rs > 0.185 and (rs - gs) > 0.052 and rs > gs * 1.28 and rs > bs * 1.15 and bs > gs * 0.65:
                pink_remapped += 1
                for lp in f.loops:
                    vc = lp.vert.co
                    du = ((vc.x * 0.17 + vc.y * 0.11) % 1.0 - 0.5) * 0.028
                    dv = ((vc.z * 0.13) % 1.0 - 0.5) * 0.036
                    lp[uv_layer].uv = (mane_uv[0] + du, mane_uv[1] + dv)
    bvh_pruned_reasons["shoulder_pink_remapped"] = pink_remapped

    # 4) R10 Complete Watertight Hole Closure (ALL open boundary loops -> 0 open edges, exact same-material UV!)
    #    First remove tiny non-manifold internal fin faces blocking clean loop closure, then run unlimited-edge
    #    `holes_fill(sides=0)` + centroid fan-cap fallback for any stubborn pinched loop, triangulate, and
    #    copy exact surrounding vertex UVs so every sealed patch matches the surrounding fur/bark/bone seamlessly!
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    nm_fins_removed = 0
    for _ in range(3):
        nm_edges = [e for e in bm.edges if len(e.link_faces) > 2]
        if not nm_edges:
            break
        fin_del = set()
        for e in nm_edges:
            # Prefer deleting a stray boundary-touching fin face (smallest area) attached to the non-manifold edge
            cands = sorted(e.link_faces, key=lambda f: (0 if any(fe.is_boundary for fe in f.edges) else 1, f.calc_area()))
            if len(cands) > 2:
                fin_del.add(cands[0])
        if not fin_del:
            break
        nm_fins_removed += len(fin_del)
        bmesh.ops.delete(bm, geom=list(fin_del), context="FACES")
        # Purge any tiny orphan fragment created by fin deletion
        comps_nm = split_edge_connected_face_islands(bm)
        orph_nm = [f for comp in comps_nm[1:] for f in comp]
        if orph_nm:
            bmesh.ops.delete(bm, geom=orph_nm, context="FACES")

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    all_capped_faces: list[bmesh.types.BMFace] = []

    def copy_neighbor_uvs(new_faces: list[bmesh.types.BMFace]):
        nf_set = set(new_faces)
        for cf in new_faces:
            cf.smooth = True
            for lp in cf.loops:
                fv = lp.vert
                nb_uvs = []
                for lf in fv.link_faces:
                    if lf not in nf_set:
                        for olp in lf.loops:
                            if olp.vert == fv:
                                nb_uvs.append((olp[uv_layer].uv.x, olp[uv_layer].uv.y))
                if not nb_uvs:
                    # Fallback to face-level neighbor average (for centroid fan vertices)
                    for fv2 in cf.verts:
                        for lf in fv2.link_faces:
                            if lf not in nf_set:
                                for olp in lf.loops:
                                    if olp.vert == fv2:
                                        nb_uvs.append((olp[uv_layer].uv.x, olp[uv_layer].uv.y))
                if nb_uvs:
                    lp[uv_layer].uv = (sum(p[0] for p in nb_uvs) / len(nb_uvs), sum(p[1] for p in nb_uvs) / len(nb_uvs))
                else:
                    lp[uv_layer].uv = mane_uv

    # Pass A: unlimited-edge manifold hole fill (sides=0 fills BOTH small pinholes AND the 104-edge shoulder cavity!)
    for _ in range(3):
        open_edges = [e for e in bm.edges if e.is_boundary]
        if not open_edges:
            break
        cap_res = bmesh.ops.holes_fill(bm, edges=open_edges, sides=0)
        new_fs = cap_res.get("faces", [])
        if not new_fs:
            break
        tri_cap = bmesh.ops.triangulate(bm, faces=new_fs)
        tri_fs = tri_cap.get("faces", new_fs)
        copy_neighbor_uvs(tri_fs)
        all_capped_faces.extend(tri_fs)

    # Pass B: Centroid fan-cap for any residual pinched/non-manifold boundary loop so open edges drop to ~0!
    bm.edges.ensure_lookup_table()
    rem_b_edges = [e for e in bm.edges if e.is_boundary]
    fan_loops_capped = 0
    if rem_b_edges:
        vis_be = set()
        for e0 in rem_b_edges:
            if e0.index in vis_be or not e0.is_boundary:
                continue
            comp_e = []
            st = [e0]
            vis_be.add(e0.index)
            while st:
                ce = st.pop()
                comp_e.append(ce)
                for v in ce.verts:
                    for ne in v.link_edges:
                        if ne.is_boundary and ne.index not in vis_be:
                            vis_be.add(ne.index)
                            st.append(ne)
            if len(comp_e) < 3:
                continue
            loop_vs = list({v for ce in comp_e for v in ce.verts})
            center_co = sum((v.co for v in loop_vs), Vector((0.0, 0.0, 0.0))) / len(loop_vs)
            vc = bm.verts.new(center_co)
            fan_fs = []
            for ce in comp_e:
                v0, v1 = ce.verts[0], ce.verts[1]
                # Match orientation opposite to existing adjacent face so normals point cleanly outward!
                if ce.link_faces:
                    adj_f = ce.link_faces[0]
                    adj_vs = list(adj_f.verts)
                    idx0 = adj_vs.index(v0)
                    next_v = adj_vs[(idx0 + 1) % len(adj_vs)]
                    tri_vs = (v1, v0, vc) if next_v == v1 else (v0, v1, vc)
                else:
                    tri_vs = (v0, v1, vc)
                try:
                    nf = bm.faces.new(tri_vs)
                    fan_fs.append(nf)
                except ValueError:
                    continue
            if fan_fs:
                copy_neighbor_uvs(fan_fs)
                all_capped_faces.extend(fan_fs)
                fan_loops_capped += 1

    capped_faces = [f for f in all_capped_faces if f.is_valid]
    loose_verts2 = [v for v in bm.verts if not v.link_faces]
    if loose_verts2:
        bmesh.ops.delete(bm, geom=loose_verts2, context="VERTS")
    # CRITICAL: NEVER call recalc_face_normals on the entire genus-21 Meshy body (it can flip the torso shell inside-out!).
    # Original Meshy faces ALREADY have outward normals; propagate consistent winding STRICTLY onto newly created cap faces!
    cap_set = set(capped_faces)
    oriented = {f for f in bm.faces if f not in cap_set}
    cap_flips = 0
    for _ in range(12):
        changed = False
        for cf in capped_faces:
            if cf in oriented or not cf.is_valid:
                continue
            agree = 0
            disagree = 0
            c_vs = list(cf.verts)
            nc = len(c_vs)
            for e in cf.edges:
                if len(e.link_faces) != 2:
                    continue
                of = e.link_faces[0] if e.link_faces[1] == cf else e.link_faces[1]
                if of not in oriented or not of.is_valid:
                    continue
                v0, v1 = e.verts[0], e.verts[1]
                # Manifold consistent orientation requires shared edge (v0,v1) to traverse in OPPOSITE order in cf vs of!
                ic = c_vs.index(v0)
                c_dir = 1 if c_vs[(ic + 1) % nc] == v1 else -1
                o_vs = list(of.verts)
                io = o_vs.index(v0)
                o_dir = 1 if o_vs[(io + 1) % len(o_vs)] == v1 else -1
                if c_dir == -o_dir:
                    agree += 1
                else:
                    disagree += 1
            if agree + disagree > 0:
                if disagree > agree:
                    cf.normal_flip()
                    cap_flips += 1
                oriented.add(cf)
                changed = True
        if not changed:
            break

    bm.normal_update()
    # Hard Outward-Normal Audit Gate (protects UE5 single-sided M_AshenHornbearer_Body from backface culling!)
    torso_out = 0
    torso_in = 0
    for f in bm.faces:
        c = f.calc_center_median()
        if -50.0 < c.y < 60.0 and c.z > 135.0:
            d = c - Vector((0.0, c.y, 150.0))
            if d.length > 5.0:
                if f.normal.dot(d) > 0.0:
                    torso_out += 1
                else:
                    torso_in += 1
    torso_out_pct = round(100.0 * torso_out / max(1, torso_out + torso_in), 2)
    assert torso_out_pct >= 88.0, f"CRITICAL: Body torso normals inverted! outward={torso_out_pct}% ({torso_out}/{torso_out+torso_in})"

    remaining_open_edges = sum(1 for e in bm.edges if e.is_boundary)
    bvh_pruned_reasons["nm_fins_removed"] = nm_fins_removed
    bvh_pruned_reasons["fan_loops_capped"] = fan_loops_capped
    bvh_pruned_reasons["cap_flips"] = cap_flips
    bvh_pruned_reasons["torso_outward_pct"] = torso_out_pct
    bvh_pruned_reasons["remaining_open_edges"] = remaining_open_edges

    bm.to_mesh(me)
    bm.free()
    me.update()

    mesh_obj.vertex_groups.clear()
    for m in list(mesh_obj.modifiers):
        mesh_obj.modifiers.remove(m)

    pts_cm = np.array([v.co[:] for v in me.vertices], dtype=np.float64)
    stats = {
        "raw_verts": raw_verts,
        "raw_faces": raw_faces,
        "welded_verts": welded_verts,
        "cleaned_verts": len(me.vertices),
        "cleaned_faces": len(me.polygons),
        "deleted_faces": len(faces_to_delete),
        "del_reasons": del_reasons,
        "detached_sub_islands_removed": detached_sub_islands,
        "detached_sub_faces_removed": len(detached_sub_faces),
        "bvh_pruned_reasons": bvh_pruned_reasons,
        "bvh_orphan_faces_removed": bvh_orphan_faces_total,
        "pinholes_capped": len(capped_faces),
        "mane_uv": [round(mane_uv[0], 4), round(mane_uv[1], 4)],
        "dorsal_bark_uv": [round(dorsal_bark_uv[0], 4), round(dorsal_bark_uv[1], 4)],
        "cx_raw": round(cx_raw, 5),
        "min_z_raw": round(min_z_raw, 5),
        "cm_bb_min": [round(float(x), 2) for x in pts_cm.min(axis=0)],
        "cm_bb_max": [round(float(x), 2) for x in pts_cm.max(axis=0)],
    }
    return cx_raw, min_z_raw, stats, antler_anchors


def build_ribbon_geometry(
    cx_raw: float,
    min_z_raw: float,
    antler_anchors: dict,
    mat_ribbon: bpy.types.Material,
) -> tuple[bpy.types.Object, dict]:
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    vert_meta: list[tuple[str, float]] = []

    def anchor_cm(key: str, field: str) -> Vector:
        c = antler_anchors[key][field]
        return r2c(c[0], c[1], c[2], cx_raw, min_z_raw)

    def add_tie_collar(antler_side: str, center_cm: Vector, beam_dir: Vector, radius_cm: float, width_cm: float):
        bdir = beam_dir.normalized()
        up = Vector((0.0, 0.0, 1.0))
        side = bdir.cross(up).normalized()
        up_ortho = side.cross(bdir).normalized()
        n_ring, n_len = 18, 5
        grid = []
        for j in range(n_len):
            s = (j / (n_len - 1)) - 0.5
            bulge = 1.0 + 0.14 * math.cos(s * math.pi)
            row = []
            for i in range(n_ring):
                ang = (i / n_ring) * 2.0 * math.pi
                knot_bump = 1.0 + 0.26 * max(0.0, -math.sin(ang)) ** 2 * math.cos(s * math.pi)
                r = radius_cm * bulge * knot_bump
                pt = center_cm + bdir * (s * width_cm) + (side * math.cos(ang) + up_ortho * math.sin(ang)) * r
                v = bm.verts.new(pt)
                vert_meta.append((f"antler_{antler_side}", 0.0))
                row.append(v)
            grid.append(row)
        for j in range(n_len - 1):
            for i in range(n_ring):
                ni = (i + 1) % n_ring
                f = bm.faces.new((grid[j][i], grid[j][ni], grid[j + 1][ni], grid[j + 1][i]))
                f.smooth = True
                u0, u1 = i / n_ring, (i + 1) / n_ring
                vv0, vv1 = 0.88 + 0.10 * (j / (n_len - 1)), 0.88 + 0.10 * ((j + 1) / (n_len - 1))
                f.loops[0][uv_lay].uv = (u0, vv0); f.loops[1][uv_lay].uv = (u1, vv0)
                f.loops[2][uv_lay].uv = (u1, vv1); f.loops[3][uv_lay].uv = (u0, vv1)

    def add_silk_ribbon(
        chain_name: str,
        anchor: Vector,
        length_cm: float,
        w_top: float,
        w_mid: float,
        w_tip: float,
        yaw_deg: float,
        drift_xy: tuple[float, float],
        wave_amp: float,
        wave_phase: float,
        swallowtail_notch: float = 0.12,
        thickness_cm: float = 0.34,
        n_len: int = 26,
        n_wid: int = 6,
    ) -> list[Vector]:
        yaw = math.radians(yaw_deg)
        w_axis0 = Vector((math.cos(yaw), math.sin(yaw), 0.0)).normalized()
        n_axis0 = Vector((-math.sin(yaw), math.cos(yaw), 0.0)).normalized()

        def eval_center(t: float) -> Vector:
            z = anchor.z - t * length_cm
            sway_n = wave_amp * (t ** 1.3) * math.sin(t * 2.1 * math.pi + wave_phase)
            sway_w = (wave_amp * 0.45) * (t ** 1.45) * math.cos(t * 1.45 * math.pi + wave_phase * 0.7)
            x = anchor.x + drift_xy[0] * (t ** 1.15) + n_axis0.x * sway_n + w_axis0.x * sway_w
            y = anchor.y + drift_xy[1] * (t ** 1.15) + n_axis0.y * sway_n + w_axis0.y * sway_w
            return Vector((x, y, z))

        def eval_width(t: float) -> float:
            if t < 0.16:
                u_s = t / 0.16
                s = u_s * u_s * (3.0 - 2.0 * u_s)
                return w_top * (1.0 - s) + w_mid * s
            u_s = (t - 0.16) / 0.84
            ripple = 1.0 + 0.065 * math.sin(u_s * 3.5 * math.pi + wave_phase)
            return (w_mid * (1.0 - 0.52 * u_s) + w_tip * (0.52 * u_s)) * ripple

        front_grid, back_grid = [], []
        for j in range(n_len):
            t = j / (n_len - 1)
            c = eval_center(t)
            wid = eval_width(t)
            twist = math.radians(24.0 * (t ** 1.2) * math.sin(t * 1.35 * math.pi + wave_phase))
            w_ax = (w_axis0 * math.cos(twist) + n_axis0 * math.sin(twist)).normalized()
            n_ax = (-w_axis0 * math.sin(twist) + n_axis0 * math.cos(twist)).normalized()

            f_row, b_row = [], []
            for i in range(n_wid):
                u_norm = i / (n_wid - 1)
                s_w = (u_norm - 0.5) * 2.0
                pleat_off = 0.85 * (0.35 + 0.65 * t) * math.sin(s_w * 1.7 * math.pi + t * 2.8 + wave_phase)
                # Double-pointed ceremonial swallowtail + ragged central cleft
                hem_cut = swallowtail_notch * length_cm * (1.0 - abs(s_w) ** 1.3) * (t ** 2.8)
                slant = 0.04 * length_cm * s_w * (t ** 2.2)

                base_pt = c + w_ax * (s_w * wid * 0.5) + n_ax * pleat_off + Vector((0.0, 0.0, hem_cut + slant))
                edge_t = thickness_cm * (0.55 + 0.45 * (1.0 - s_w * s_w))
                vf = bm.verts.new(base_pt + n_ax * (edge_t * 0.5))
                vb = bm.verts.new(base_pt - n_ax * (edge_t * 0.5))
                vert_meta.append((chain_name, t))
                vert_meta.append((chain_name, t))
                f_row.append((vf, u_norm, 1.0 - t))
                b_row.append((vb, u_norm, 1.0 - t))
            front_grid.append(f_row)
            back_grid.append(b_row)

        def add_quad(v0, v1, v2, v3, uv0, uv1, uv2, uv3):
            f = bm.faces.new((v0, v1, v2, v3))
            f.smooth = True
            f.loops[0][uv_lay].uv = uv0; f.loops[1][uv_lay].uv = uv1
            f.loops[2][uv_lay].uv = uv2; f.loops[3][uv_lay].uv = uv3

        for j in range(n_len - 1):
            for i in range(n_wid - 1):
                vf00, u00, v00 = front_grid[j][i]; vf10, u10, v10 = front_grid[j][i + 1]
                vf11, u11, v11 = front_grid[j + 1][i + 1]; vf01, u01, v01 = front_grid[j + 1][i]
                add_quad(vf00, vf01, vf11, vf10, (u00, v00), (u01, v01), (u11, v11), (u10, v10))
                vb00, _, _ = back_grid[j][i]; vb10, _, _ = back_grid[j][i + 1]
                vb11, _, _ = back_grid[j + 1][i + 1]; vb01, _, _ = back_grid[j + 1][i]
                add_quad(vb00, vb10, vb11, vb01, (u00, v00), (u10, v10), (u11, v11), (u01, v01))

        for j in range(n_len - 1):
            vf0, u0, vv0 = front_grid[j][0]; vf1, u1, vv1 = front_grid[j + 1][0]
            add_quad(vf0, back_grid[j][0][0], back_grid[j + 1][0][0], vf1, (u0, vv0), (u0, vv0), (u1, vv1), (u1, vv1))
            vf0, u0, vv0 = front_grid[j][-1]; vf1, u1, vv1 = front_grid[j + 1][-1]
            add_quad(vf0, vf1, back_grid[j + 1][-1][0], back_grid[j][-1][0], (u0, vv0), (u1, vv1), (u1, vv1), (u0, vv0))

        for i in range(n_wid - 1):
            vf0, u0, vv0 = front_grid[0][i]; vf1, u1, vv1 = front_grid[0][i + 1]
            add_quad(vf0, vf1, back_grid[0][i + 1][0], back_grid[0][i][0], (u0, vv0), (u1, vv1), (u1, vv1), (u0, vv0))
            vf0, u0, vv0 = front_grid[-1][i]; vf1, u1, vv1 = front_grid[-1][i + 1]
            add_quad(vf0, back_grid[-1][i][0], back_grid[-1][i + 1][0], vf1, (u0, vv0), (u0, vv0), (u1, vv1), (u1, vv1))

        return [eval_center(k / 5.0) for k in range(6)]

    # Seat collars & ribbons flush onto MEASURED antler beam slices!
    l_out_c = anchor_cm("L_outer", "center"); l_out_b = anchor_cm("L_outer", "bottom") + Vector((0, 0, 1.5))
    l_in_c  = anchor_cm("L_inner", "center"); l_in_b  = anchor_cm("L_inner", "bottom") + Vector((0, 0, 1.5))
    r_out_c = anchor_cm("R_outer", "center"); r_out_b = anchor_cm("R_outer", "bottom") + Vector((0, 0, 1.5))
    r_in_c  = anchor_cm("R_inner", "center"); r_in_b  = anchor_cm("R_inner", "bottom") + Vector((0, 0, 1.5))

    add_tie_collar("l", l_out_c, (l_out_c - l_in_c), radius_cm=max(3.6, antler_anchors["L_outer"]["radius"] * SCALE_CM * 0.84), width_cm=4.4)
    add_tie_collar("l", l_in_c,  (l_out_c - l_in_c), radius_cm=max(3.4, antler_anchors["L_inner"]["radius"] * SCALE_CM * 0.84), width_cm=3.8)
    add_tie_collar("r", r_out_c, (r_out_c - r_in_c), radius_cm=max(3.6, antler_anchors["R_outer"]["radius"] * SCALE_CM * 0.84), width_cm=4.4)
    add_tie_collar("r", r_in_c,  (r_out_c - r_in_c), radius_cm=max(3.4, antler_anchors["R_inner"]["radius"] * SCALE_CM * 0.84), width_cm=3.8)

    ribbon_joints = {}
    # Graceful twin-tail splay on both outer mounts so front view shows lush parted silk ribbons!
    ribbon_joints["ribbon_l_outer_a"] = add_silk_ribbon(
        "ribbon_l_outer_a", l_out_b + Vector((-0.8, -1.0, 0.0)),
        length_cm=96.0, w_top=4.6, w_mid=9.6, w_tip=5.4,
        yaw_deg=12.0, drift_xy=(-3.0, 4.5), wave_amp=5.0, wave_phase=0.30, swallowtail_notch=0.12,
    )
    ribbon_joints["ribbon_l_outer_b"] = add_silk_ribbon(
        "ribbon_l_outer_b", l_out_b + Vector((2.2, 1.4, -0.4)),
        length_cm=76.0, w_top=3.8, w_mid=6.8, w_tip=3.8,
        yaw_deg=38.0, drift_xy=(12.5, 7.5), wave_amp=5.5, wave_phase=1.85, swallowtail_notch=0.10,
    )
    ribbon_joints["ribbon_l_inner"] = add_silk_ribbon(
        "ribbon_l_inner", l_in_b,
        length_cm=60.0, w_top=3.6, w_mid=6.4, w_tip=3.4,
        yaw_deg=-16.0, drift_xy=(2.5, 3.5), wave_amp=3.8, wave_phase=1.10, swallowtail_notch=0.11,
    )
    ribbon_joints["ribbon_r_outer_a"] = add_silk_ribbon(
        "ribbon_r_outer_a", r_out_b + Vector((0.8, -1.0, 0.0)),
        length_cm=98.0, w_top=4.6, w_mid=9.8, w_tip=5.2,
        yaw_deg=-14.0, drift_xy=(3.0, 4.8), wave_amp=5.2, wave_phase=0.95, swallowtail_notch=0.13,
    )
    ribbon_joints["ribbon_r_outer_b"] = add_silk_ribbon(
        "ribbon_r_outer_b", r_out_b + Vector((-2.2, 1.4, -0.4)),
        length_cm=74.0, w_top=3.8, w_mid=6.6, w_tip=3.6,
        yaw_deg=-40.0, drift_xy=(-12.0, 7.2), wave_amp=5.6, wave_phase=2.45, swallowtail_notch=0.10,
    )
    ribbon_joints["ribbon_r_inner"] = add_silk_ribbon(
        "ribbon_r_inner", r_in_b,
        length_cm=58.0, w_top=3.6, w_mid=6.2, w_tip=3.2,
        yaw_deg=18.0, drift_xy=(-2.5, 3.2), wave_amp=3.8, wave_phase=1.75, swallowtail_notch=0.11,
    )

    bm.normal_update()
    me = bpy.data.meshes.new("AshenHornbearer_RedRibbons_Mesh")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_ribbon)
    obj = bpy.data.objects.new("AshenHornbearer_RedRibbons", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj, {"joints": ribbon_joints, "vert_meta": vert_meta}


def build_antler_chains_geometry(
    cx_raw: float,
    min_z_raw: float,
    antler_anchors: dict,
    mat_chain: bpy.types.Material,
) -> tuple[bpy.types.Object, list[str]]:
    """Build clean 3D interlocking oval-link bronze catenary chains plugged directly into real antler centers."""
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    vert_side: list[str] = []

    def add_oval_link(center: Vector, tangent: Vector, normal: Vector, link_len: float, link_rad: float, wire_r: float, side_tag: str):
        t = tangent.normalized()
        n = (normal - t * normal.dot(t)).normalized()
        b = t.cross(n).normalized()
        n_ring, n_tube = 10, 6
        grid = []
        for i in range(n_ring):
            ang = (i / n_ring) * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            c_pt = center + t * (ca * link_len * 0.5) + n * (sa * link_rad)
            dt = (-t * (sa * link_len * 0.5) + n * (ca * link_rad)).normalized()
            dn = dt.cross(b).normalized()
            row = []
            for j in range(n_tube):
                phi = (j / n_tube) * 2.0 * math.pi
                v = bm.verts.new(c_pt + (dn * math.cos(phi) + b * math.sin(phi)) * wire_r)
                vert_side.append(side_tag)
                row.append(v)
            grid.append(row)
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            for j in range(n_tube):
                nj = (j + 1) % n_tube
                f = bm.faces.new((grid[i][j], grid[ni][j], grid[ni][nj], grid[i][nj]))
                f.smooth = True
                for li, lp in enumerate(f.loops):
                    lp[uv_lay].uv = (((i + (li in (1, 2))) / n_ring), ((j + (li in (2, 3))) / n_tube))

    def add_catenary_chain(p0: Vector, p1: Vector, sag_cm: float, side_tag: str, link_pitch: float = 2.6):
        chord = (p1 - p0).length
        n_links = max(7, int(round((chord + sag_cm * 1.15) / link_pitch)))
        for k in range(n_links):
            s = (k + 0.5) / n_links
            s_prev = max(0.0, s - 0.02); s_next = min(1.0, s + 0.02)
            def eval_c(u):
                pt = p0.lerp(p1, u)
                pt.z -= sag_cm * 4.0 * u * (1.0 - u)
                return pt
            pos = eval_c(s)
            tan = (eval_c(s_next) - eval_c(s_prev)).normalized()
            base_n = Vector((0.0, 1.0, 0.0)) if (k % 2 == 0) else Vector((0.0, 0.0, 1.0))
            if abs(tan.dot(base_n)) > 0.92:
                base_n = Vector((1.0, 0.0, 0.0))
            add_oval_link(pos, tan, base_n, link_len=3.2, link_rad=1.05, wire_r=0.40, side_tag=side_tag)

    for prefix, side_tag in (("L", "antler_l"), ("R", "antler_r")):
        # Plug chain endpoints directly into the solid antler beam interior (+1 cm inside beam bottom!)
        p_ped = r2c(*antler_anchors[f"{prefix}_pedicle"]["center"], cx_raw, min_z_raw) + Vector((0, 0, -1.5))
        p_in  = r2c(*antler_anchors[f"{prefix}_inner"]["center"],   cx_raw, min_z_raw) + Vector((0, 0, -1.5))
        p_out = r2c(*antler_anchors[f"{prefix}_outer"]["center"],   cx_raw, min_z_raw) + Vector((0, 0, -1.5))
        add_catenary_chain(p_ped, p_in,  sag_cm=15.0, side_tag=side_tag)
        add_catenary_chain(p_ped + Vector((0, 1.5, -1.0)), p_in + Vector((0, 1.5, -0.5)), sag_cm=25.5, side_tag=side_tag)
        add_catenary_chain(p_in,  p_out, sag_cm=17.5, side_tag=side_tag)

    bm.normal_update()
    me = bpy.data.meshes.new("AshenHornbearer_AntlerChains_Mesh")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_chain)
    obj = bpy.data.objects.new("AshenHornbearer_AntlerChains", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj, vert_side


def build_sculpted_tail_geometry(
    mane_uv: tuple[float, float],
    mat_body: bpy.types.Material,
) -> tuple[bpy.types.Object, list[float]]:
    """Build a solid, lush, 11-lock organic Sacred-Stag dark mane tail rooted deeply inside the rump.
    Replaces Meshy's shattered Swiss-cheese lacy tail with crisp watertight volume sharing M_AshenHornbearer_Body.
    Returns (tail_obj, vert_t_list) where t in [0..1] drives exact analytical pelvis -> tail_01..04 skinning.
    """
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    u_med, v_med = mane_uv
    vert_t: list[float] = []

    def add_tail_lock(root_pt: Vector, length_cm: float, r_root: float, r_mid: float, out_y: float, spread_x: float, phase: float):
        n_len = 16
        n_ring = 8
        rings = []
        for j in range(n_len):
            t = j / float(n_len - 1)
            y = root_pt.y + out_y * math.sin(min(1.0, t * 1.45) * 0.5 * math.pi) + 2.8 * (t ** 1.4) * math.sin(t * 2.2 * math.pi + phase)
            x = root_pt.x + spread_x * (t ** 1.15) + 1.8 * (t ** 1.3) * math.cos(t * 2.0 * math.pi + phase)
            z = root_pt.z - length_cm * (t ** 1.08)
            c = Vector((x, y, z))
            if t < 0.25:
                rad = r_root * (1.0 - t / 0.25) + r_mid * (t / 0.25)
            else:
                u_t = (t - 0.25) / 0.75
                rad = r_mid * ((1.0 - u_t) ** 1.22) + 0.25
            rings.append((c, rad, t))

        v_grid = []
        for j, (c, rad, t) in enumerate(rings):
            c_prev = rings[max(0, j - 1)][0]
            c_next = rings[min(n_len - 1, j + 1)][0]
            tan = (c_next - c_prev).normalized()
            side = Vector((1.0, 0.0, 0.0)) if abs(tan.x) < 0.9 else Vector((0.0, 1.0, 0.0))
            b1 = (side - tan * side.dot(tan)).normalized()
            b2 = tan.cross(b1).normalized()
            row = []
            for i in range(n_ring):
                ang = (i / float(n_ring)) * 2.0 * math.pi
                flute = 1.0 + 0.16 * math.cos(3.0 * ang + phase)
                pt = c + b1 * (math.cos(ang) * rad * flute * 1.14) + b2 * (math.sin(ang) * rad * flute * 0.88)
                row.append(bm.verts.new(pt))
                vert_t.append(t)
            v_grid.append((row, t))

        for j in range(n_len - 1):
            r0, t0 = v_grid[j]
            r1, t1 = v_grid[j + 1]
            for i in range(n_ring):
                ni = (i + 1) % n_ring
                f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
                f.smooth = True
                for li, lp in enumerate(f.loops):
                    u_off = ((i + (li in (1, 2))) / float(n_ring) - 0.5) * 0.035
                    v_off = ((t0 if li in (0, 1) else t1) - 0.5) * 0.055
                    lp[uv_lay].uv = (u_med + u_off, v_med + v_off)

        # Cap both root (watertight inside rump!) and tapered tip cleanly
        v_root_cap = bm.verts.new(rings[0][0] + Vector((0.0, -2.0, 0.0)))
        vert_t.append(0.0)
        rfirst, _ = v_grid[0]
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            f = bm.faces.new((rfirst[ni], rfirst[i], v_root_cap))
            f.smooth = True
            for lp in f.loops:
                lp[uv_lay].uv = (u_med, v_med)

        v_tip = bm.verts.new(rings[-1][0] + Vector((0.0, 0.5, -1.8)))
        vert_t.append(1.0)
        rlast, _ = v_grid[-1]
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            f = bm.faces.new((rlast[i], rlast[ni], v_tip))
            f.smooth = True
            for lp in f.loops:
                lp[uv_lay].uv = (u_med, v_med)

    tail_specs = [
        (Vector(( 0.0, 74.5, 156.5)), 104.0, 5.6, 4.4, 17.5,  0.0, 0.2),
        (Vector((-3.4, 75.0, 155.5)),  95.0, 4.6, 3.6, 16.0, -5.0, 1.3),
        (Vector((+3.4, 75.0, 155.5)),  93.0, 4.6, 3.6, 16.0, +4.8, 2.4),
        (Vector((-1.8, 76.5, 156.2)),  83.0, 3.9, 3.0, 19.5, -2.5, 3.5),
        (Vector((+1.8, 76.5, 156.2)),  81.0, 3.9, 3.0, 19.0, +2.6, 4.6),
        (Vector((-5.4, 76.0, 152.5)),  69.0, 3.5, 2.6, 13.5, -7.2, 5.1),
        (Vector((+5.4, 76.0, 152.5)),  67.0, 3.5, 2.6, 13.5, +7.0, 0.9),
        (Vector(( 0.0, 73.5, 151.5)),  79.0, 4.6, 3.5, 12.0,  0.5, 2.9),
        (Vector((-2.5, 74.5, 150.5)),  58.0, 3.2, 2.4, 10.0, -3.5, 4.0),
        (Vector((+2.5, 74.5, 150.5)),  56.0, 3.2, 2.4, 10.0, +3.4, 1.8),
        (Vector(( 0.0, 77.5, 157.0)),  62.0, 3.6, 2.8, 20.5,  0.2, 5.7),
    ]
    for sp in tail_specs:
        add_tail_lock(*sp)

    bm.normal_update()
    me = bpy.data.meshes.new("AshenHornbearer_SculptedTail_Mesh")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_body)
    obj = bpy.data.objects.new("AshenHornbearer_SculptedTail", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj, vert_t


def assign_tail_weights(tail_obj: bpy.types.Object, vert_t: list[float]):
    """Exact analytical pelvis -> tail_01..04 skin weights (100% pelvis at dock t=0 -> zero rump detachment!)."""
    chain = ["pelvis", "tail_01", "tail_02", "tail_03", "tail_04"]
    vgs = {bn: tail_obj.vertex_groups.new(name=bn) for bn in chain}
    for vi, t in enumerate(vert_t):
        if t <= 0.06:
            vgs["pelvis"].add([vi], 1.0, "REPLACE")
            continue
        s = min(max((t - 0.06) / 0.94, 0.0), 1.0) * 4.0  # 0 (pelvis) .. 4 (tail_04)
        i0 = min(int(math.floor(s)), 3)
        i1 = i0 + 1
        frac = s - i0
        w1 = frac * frac * (3.0 - 2.0 * frac)
        w0 = 1.0 - w1
        if w0 > 1e-4:
            vgs[chain[i0]].add([vi], float(w0), "REPLACE")
        if w1 > 1e-4:
            vgs[chain[i1]].add([vi], float(w1), "REPLACE")


def extract_solid_chest_medallion(
    body_obj: bpy.types.Object,
    mane_uv: tuple[float, float],
    mat_body: bpy.types.Material,
) -> tuple[bpy.types.Object, dict]:
    """R9 Scheme A Surgical Rigid Medallion Extraction:
    1. Identifies the exact Gothic bronze diamond medallion + glowing amber core + bottom finial
       relief on the front of the chest (preserving 100% original carved detail & UV!).
    2. Extracts it into a watertight, solid-backed 3D metal pendant (2.2 cm tapered bronze bezel &
       backplate, shifted -0.8 cm proudly forward) weighted 100.0% rigidly to `chest_medallion_01`
       so the metal & amber relic NEVER stretches, squashes, or tears chest fur while swinging!
    3. Gently recesses the underlying chest fur patch (+2.6 cm inward) and remaps its UVs to
       dark shaggy `mane_uv` so behind the swinging medallion is clean continuous dark fur (0 holes,
       0 double-painted medallion ghosting!).
    """
    me = body_obj.data
    img_bc = bpy.data.images.get("texture_0") or next(im for im in bpy.data.images if "Body_BC" in im.name)
    bw, bh = img_bc.size
    bc_px = np.empty(bw * bh * 4, dtype=np.float32)
    img_bc.pixels.foreach_get(bc_px)
    bc_px = bc_px.reshape((bh, bw, 4))

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    uv_lay = bm.loops.layers.uv.active

    # 1) Seed medallion + bottom finial faces using verified diamond+finial geometry & warm bronze/amber color
    seed_set = set()
    bronze_uv_pts = []
    for f in bm.faces:
        fc = f.calc_center_median()
        in_diamond = (abs(fc.x - 1.5) / 16.6 + abs(fc.z - 123.5) / 21.2) <= 1.05
        in_finial  = (abs(fc.x - 1.5) <= 4.8 and 93.0 <= fc.z <= 108.0)
        if not (in_diamond or in_finial):
            continue
        y_cut = -104.2 if fc.z >= 112.0 else -102.0
        if fc.y >= y_cut:
            continue
        rgb = np.zeros(3, dtype=np.float32)
        for lp in f.loops:
            u_v, v_v = lp[uv_lay].uv.x, lp[uv_lay].uv.y
            rgb += bc_px[min(max(int((v_v % 1.0) * (bh - 1)), 0), bh - 1),
                         min(max(int((u_v % 1.0) * (bw - 1)), 0), bw - 1), :3]
        rgb /= len(f.loops)
        r, g, b = float(rgb[0]), float(rgb[1]), float(rgb[2])
        is_amber  = (r > 0.25 and r > b * 1.60)
        is_bronze = (r > 0.140 and g > 0.092 and r > b * 1.25)
        is_finial_metal = in_finial and (r > 0.125 and g > 0.082 and r > b * 1.18)
        if is_amber or is_bronze or is_finial_metal:
            seed_set.add(f)
            if is_bronze and not is_amber and r < 0.30:
                for lp in f.loops:
                    bronze_uv_pts.append((lp[uv_lay].uv.x, lp[uv_lay].uv.y))

    # Keep the largest connected diamond patch + any finial cluster within 3.5 cm of its bottom
    vis = set()
    med_comps = []
    for f in seed_set:
        if f in vis:
            continue
        comp = []
        st = [f]
        vis.add(f)
        while st:
            cf = st.pop()
            comp.append(cf)
            for e in cf.edges:
                for nf in e.link_faces:
                    if nf in seed_set and nf not in vis:
                        vis.add(nf)
                        st.append(nf)
        med_comps.append(comp)
    med_comps.sort(key=lambda c: -len(c))
    med_faces = set(med_comps[0]) if med_comps else set()
    for comp in med_comps[1:]:
        if len(comp) >= 12:
            c_pts = np.array([f.calc_center_median()[:] for f in comp])
            # Attach finial sub-component right underneath the main diamond
            if abs(float(c_pts[:, 0].mean()) - 1.5) < 5.5 and 92.0 <= float(c_pts[:, 2].mean()) <= 112.0:
                med_faces.update(comp)

    # Close internal lattice holes inside the medallion mask (any non-selected face with >=2 edges touching med_faces)
    for _ in range(3):
        add_inner = set()
        for f in list(med_faces):
            for e in f.edges:
                for nf in e.link_faces:
                    if nf in med_faces:
                        continue
                    fc = nf.calc_center_median()
                    if fc.y < -101.5 and ((abs(fc.x - 1.5) / 17.0 + abs(fc.z - 123.5) / 21.8) <= 1.06 or (abs(fc.x - 1.5) <= 5.0 and 93.0 <= fc.z <= 108.0)):
                        touch = sum(1 for ne in nf.edges if any(af in med_faces for af in ne.link_faces))
                        if touch >= 2:
                            add_inner.add(nf)
        if not add_inner:
            break
        med_faces.update(add_inner)

    # Median dark-bronze UV for the solid beveled rim & backplate of the pendant
    if bronze_uv_pts:
        buv = np.array(bronze_uv_pts, dtype=np.float32)
        bronze_uv = (float(np.median(buv[:, 0])), float(np.median(buv[:, 1])))
    else:
        bronze_uv = mane_uv

    # 2) Build watertight, solid-backed medallion sub-mesh (`medallion_obj`) with exact preserved UVs!
    bm_med = bmesh.new()
    med_uv_lay = bm_med.loops.layers.uv.new("UVMap")
    v_map: dict[int, bmesh.types.BMVert] = {}
    med_src_verts = set()
    for f in med_faces:
        for v in f.verts:
            med_src_verts.add(v)
            if v.index not in v_map:
                # Shift proudly -0.9 cm forward so solid pendant floats crisply over the recessed dark fur!
                v_map[v.index] = bm_med.verts.new(v.co + Vector((0.0, -0.9, 0.0)))
    bm_med.verts.ensure_lookup_table()
    for f in med_faces:
        new_vs = [v_map[v.index] for v in f.verts]
        try:
            nf = bm_med.faces.new(new_vs)
        except ValueError:
            continue
        nf.smooth = True
        for src_lp, dst_lp in zip(f.loops, nf.loops):
            dst_lp[med_uv_lay].uv = src_lp[uv_lay].uv.copy()

    bm_med.verts.ensure_lookup_table()
    bm_med.edges.ensure_lookup_table()
    bm_med.faces.ensure_lookup_table()
    bm_med.normal_update()

    # Solidify cleanly by extruding every open boundary edge loop backward (+2.1 cm in +Y, slight inward bevel)
    # and capping the back so the pendant is 100% solid watertight bronze from ALL angles (Side / Underside / Swing)!
    med_centroid = Vector((1.5, -109.5, 123.5))
    front_pts = [v.co.copy() for v in bm_med.verts]
    if front_pts:
        med_centroid = sum(front_pts, Vector((0.0, 0.0, 0.0))) / len(front_pts)

    open_edges = [e for e in bm_med.edges if e.is_boundary]
    if open_edges:
        ext = bmesh.ops.extrude_edge_only(bm_med, edges=open_edges)
        ext_verts = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
        ext_edges = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMEdge)]
        ext_faces = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMFace)]
        for ev in ext_verts:
            # Taper slightly inward (0.86x in X/Z) & extrude +2.1 cm backward into bronze back-plate
            dx = (ev.co.x - med_centroid.x) * 0.88
            dz = (ev.co.z - med_centroid.z) * 0.90
            ev.co = Vector((med_centroid.x + dx, ev.co.y + 2.1, med_centroid.z + dz))
        for ef in ext_faces:
            ef.smooth = True
            for lp in ef.loops:
                lp[med_uv_lay].uv = bronze_uv
        # Cap the extruded back loop cleanly & triangulate so LOD0 exports 0 n-gons & 100% MikkTSpace tangents!
        back_loops = [e for e in ext_edges if e.is_boundary]
        if back_loops:
            cap_r = bmesh.ops.holes_fill(bm_med, edges=back_loops, sides=256)
            cap_fs = cap_r.get("faces", [])
            if cap_fs:
                tri_r = bmesh.ops.triangulate(bm_med, faces=cap_fs)
                cap_fs = tri_r.get("faces", cap_fs)
            for cf in cap_fs:
                cf.smooth = False
                for lp in cf.loops:
                    lp[med_uv_lay].uv = bronze_uv

    bmesh.ops.recalc_face_normals(bm_med, faces=list(bm_med.faces))
    bm_med.normal_update()
    me_med = bpy.data.meshes.new("AshenHornbearer_SolidMedallion_Mesh")
    bm_med.to_mesh(me_med)
    bm_med.free()
    me_med.materials.append(mat_body)
    med_obj = bpy.data.objects.new("AshenHornbearer_SolidMedallion", me_med)
    bpy.context.scene.collection.objects.link(med_obj)

    # 100.0% PURE RIGID `chest_medallion_01` weight on every medallion vertex!
    vg_med = med_obj.vertex_groups.new(name="chest_medallion_01")
    vg_med.add(list(range(len(me_med.vertices))), 1.0, "REPLACE")

    # 3) On `body_obj`: smoothly recess underlying fur bed +2.8 cm inward (+Y) and remap UVs to dark shaggy mane_uv
    #    so behind the swinging solid medallion sits clean, continuous, shadow-rich dark fur (0 holes, 0 ghosting!)
    rim_verts = set()
    for v in med_src_verts:
        if any(nf not in med_faces for nf in v.link_faces):
            rim_verts.add(v)
    inner_verts = med_src_verts - rim_verts

    for v in inner_verts:
        v.co.y += 2.8
    for v in rim_verts:
        v.co.y += 1.4
    # Smoothly fair recessed interior bed 2 passes so dark fur surface flows cleanly behind the bronze pendant
    for _ in range(2):
        new_pos = {}
        for v in inner_verts:
            nbs = [e.other_vert(v).co for e in v.link_edges]
            if nbs:
                avg = sum(nbs, Vector((0.0, 0.0, 0.0))) / len(nbs)
                new_pos[v] = v.co.lerp(avg, 0.45)
        for v, p_n in new_pos.items():
            v.co = p_n

    # Remap extracted fur-bed patch + 1-ring halo UVs cleanly onto dark textured `mane_uv` (eliminates ghost medallion!)
    remap_faces = set(med_faces)
    for v in rim_verts:
        for nf in v.link_faces:
            fc = nf.calc_center_median()
            if fc.y < -102.0:
                remap_faces.add(nf)
    for f in remap_faces:
        for lp in f.loops:
            vc = lp.vert.co
            du = ((vc.x * 0.19 + vc.y * 0.13) % 1.0 - 0.5) * 0.030
            dv = ((vc.z * 0.15) % 1.0 - 0.5) * 0.040
            lp[uv_lay].uv = (mane_uv[0] + du, mane_uv[1] + dv)

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.update()

    m_pts = np.array([v.co[:] for v in me_med.vertices], dtype=np.float64)
    stats = {
        "medallion_front_faces": len(med_faces),
        "medallion_total_faces": len(me_med.polygons),
        "medallion_verts": len(me_med.vertices),
        "recessed_fur_verts": len(med_src_verts),
        "bbox_min": [round(float(x), 1) for x in m_pts.min(0)] if len(m_pts) else [],
        "bbox_max": [round(float(x), 1) for x in m_pts.max(0)] if len(m_pts) else [],
    }
    return med_obj, stats


def build_internal_body_seal_core(
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    mane_uv: tuple[float, float],
    mat_body: bpy.types.Material,
) -> tuple[bpy.types.Object, dict]:
    """R10 Zero-Silhouette Internal Watertight Body Core (Seals ALL 21 Topological Through-Holes!):
    - Sweeps a smooth closed anatomical tube strictly 2.8..3.8 cm INSIDE the stag's real outer torso,
      ribcage, chest mane, neck, and recessed jaw palate, verified by radial BVH ray-casting against
      `body_obj` so ZERO vertices ever poke outside the silhouette ("不要添加多余的地方"!).
    - Every vertex copies the EXACT UV (same `M_AshenHornbearer_Body` material) AND exact skinning
      weights of the nearest outer body vertex so it deforms 100% lock-step during every animation
      and eliminates every see-through Swiss-cheese pinhole in the neck, ribs, chest, and belly!
    """
    me_body = body_obj.data
    b_verts = [v.co.copy() for v in me_body.vertices]
    b_polys = [[vi for vi in p.vertices] for p in me_body.polygons]
    bvh = BVHTree.FromPolygons(b_verts, b_polys)

    # Precompute per-vertex UV and normalized skinning weights on `body_obj` for instant nearest-vertex transfer!
    body_pts = np.array([v.co[:] for v in me_body.vertices], dtype=np.float64)
    body_uvs = np.tile(np.array(mane_uv, dtype=np.float32), (len(me_body.vertices), 1))
    uv_data = me_body.uv_layers.active.data
    seen_v = np.zeros(len(me_body.vertices), dtype=bool)
    for p in me_body.polygons:
        for li in p.loop_indices:
            vi = me_body.loops[li].vertex_index
            if not seen_v[vi]:
                body_uvs[vi] = (uv_data[li].uv.x, uv_data[li].uv.y)
                seen_v[vi] = True

    vg_names = [vg.name for vg in body_obj.vertex_groups]

    def sample_shrink_tube(centerline: list[Vector], n_ring: int = 24, inset_cm: float = 3.2, min_r: float = 2.0, max_r: float = 28.0) -> tuple[list[list[Vector]], Vector, Vector]:
        n_len = len(centerline)
        # Measure radial outer distance at every (j, i) using inward-safe BVH raycast from centerline!
        radii = np.zeros((n_len, n_ring), dtype=np.float64)
        frames = []
        for j in range(n_len):
            c = centerline[j]
            if j == 0:
                tan = (centerline[1] - centerline[0]).normalized()
            elif j == n_len - 1:
                tan = (centerline[-1] - centerline[-2]).normalized()
            else:
                tan = (centerline[j + 1] - centerline[j - 1]).normalized()
            ref_x = Vector((1.0, 0.0, 0.0))
            b1 = (ref_x - tan * ref_x.dot(tan)).normalized()
            b2 = tan.cross(b1).normalized()
            frames.append((c, tan, b1, b2))
            for i in range(n_ring):
                ang = (i / float(n_ring)) * 2.0 * math.pi
                d_ray = (b1 * math.cos(ang) + b2 * math.sin(ang)).normalized()
                # Cast ray outward from centerline to outer skin; use minimum distance over a tight 3-ray bundle
                # so even if one ray passes right through a tiny pinhole, neighbors still hit the true outer wall!
                best_d = max_r + inset_cm
                for d_ang in (-0.14, 0.0, +0.14):
                    dd = (b1 * math.cos(ang + d_ang) + b2 * math.sin(ang + d_ang)).normalized()
                    hl, _, _, hd = bvh.ray_cast(c, dd, max_r + inset_cm + 6.0)
                    if hl is not None and hd > 1.5 and hd < best_d:
                        best_d = hd
                # End-cap taper cleanly inside pelvis/head
                end_taper = min(1.0, min(j, n_len - 1 - j) / 2.0)
                r_safe = max(min_r, min(max_r, best_d - inset_cm)) * (0.45 + 0.55 * end_taper)
                radii[j, i] = r_safe

        # Smooth radii along both ring and axis using min-biased smoothing so core stays STRICTLY inside skin!
        for _ in range(2):
            r_sm = radii.copy()
            for j in range(n_len):
                for i in range(n_ring):
                    im, ip = (i - 1) % n_ring, (i + 1) % n_ring
                    nb = [radii[j, im], radii[j, i], radii[j, ip]]
                    if j > 0: nb.append(radii[j - 1, i])
                    if j < n_len - 1: nb.append(radii[j + 1, i])
                    # Never expand past local measured safe radius!
                    r_sm[j, i] = min(radii[j, i], sum(nb) / len(nb))
            radii = r_sm

        rings_pts = []
        for j, (c, tan, b1, b2) in enumerate(frames):
            row = []
            for i in range(n_ring):
                ang = (i / float(n_ring)) * 2.0 * math.pi
                pt = c + (b1 * math.cos(ang) + b2 * math.sin(ang)) * float(radii[j, i])
                # Final safety check: pull inward if closer than 2.0 cm to any outer polygon
                nl, _, _, nd = bvh.find_nearest(pt)
                if nl is not None and nd < 2.0:
                    pt = c + (pt - c) * max(0.35, 1.0 - (2.2 - nd) / max((pt - c).length, 2.5))
                row.append(pt)
            rings_pts.append(row)
        return rings_pts, centerline[0], centerline[-1]

    # Build centerline strictly inside torso + neck + lower chest brisket + upper head palate
    spine_bones = ["pelvis", "spine_01", "spine_02", "spine_03", "chest", "neck_01", "neck_02", "head"]
    ctrl_pts = []
    for bn in spine_bones:
        b = arm_obj.data.bones[bn]
        p_h = b.head_local.copy()
        # Drop centerline slightly into true volumetric center of ribcage/neck (skeleton sits near dorsal spine!)
        if bn in ("pelvis", "spine_01", "spine_02", "spine_03"):
            p_h.z -= 16.0
        elif bn == "chest":
            p_h.z -= 22.0
        elif bn == "neck_01":
            p_h.z -= 16.0
        elif bn == "neck_02":
            p_h.z -= 10.0
        elif bn == "head":
            p_h.z -= 6.0
            p_h.y -= 6.0
        ctrl_pts.append(p_h)
    # Add pelvis rear start & snout/palate tip inside skull
    p_rear = ctrl_pts[0] + Vector((0.0, +16.0, -2.0))
    p_snout = arm_obj.data.bones["snout"].head_local.copy() + Vector((0.0, +4.0, -10.0))
    ctrl_pts = [p_rear] + ctrl_pts + [p_snout]

    # Densify torso+neck centerline (32 smooth slices)
    dense_torso = []
    for k in range(len(ctrl_pts) - 1):
        sub_n = 4
        for s in range(sub_n):
            dense_torso.append(ctrl_pts[k].lerp(ctrl_pts[k + 1], s / float(sub_n)))
    dense_torso.append(ctrl_pts[-1])

    # Second vertical seal core strictly inside the shaggy front chest mane / lower neck (`Z = 166 -> 112 cm`, `Y ≈ -94`)
    chest_mane_line = [
        Vector((0.0, -96.0, 166.0)),
        Vector((0.0, -95.0, 152.0)),
        Vector((0.0, -94.0, 138.0)),
        Vector((0.0, -93.0, 124.0)),
        Vector((0.0, -92.0, 112.0)),
    ]

    bm_core = bmesh.new()
    core_uv_lay = bm_core.loops.layers.uv.new("UVMap")

    def add_sealed_tube(cl_pts: list[Vector], n_ring: int, inset_cm: float, max_r: float):
        rings, p_start, p_end = sample_shrink_tube(cl_pts, n_ring=n_ring, inset_cm=inset_cm, min_r=1.8, max_r=max_r)
        v_rows = [[bm_core.verts.new(pt) for pt in row] for row in rings]
        for j in range(len(v_rows) - 1):
            r0, r1 = v_rows[j], v_rows[j + 1]
            for i in range(n_ring):
                ni = (i + 1) % n_ring
                f1 = bm_core.faces.new((r0[i], r0[ni], r1[ni]))
                f2 = bm_core.faces.new((r0[i], r1[ni], r1[i]))
                f1.smooth = True; f2.smooth = True
        v_s = bm_core.verts.new(p_start)
        v_e = bm_core.verts.new(p_end)
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            bm_core.faces.new((v_rows[0][ni], v_rows[0][i], v_s)).smooth = True
            bm_core.faces.new((v_rows[-1][i], v_rows[-1][ni], v_e)).smooth = True

    add_sealed_tube(dense_torso, n_ring=22, inset_cm=3.2, max_r=26.0)
    add_sealed_tube(chest_mane_line, n_ring=16, inset_cm=3.4, max_r=15.0)

    bmesh.ops.recalc_face_normals(bm_core, faces=list(bm_core.faces))
    bm_core.verts.ensure_lookup_table()
    bm_core.faces.ensure_lookup_table()

    # Map every inner core vertex to its exact nearest outer body vertex -> copy UV + skinning weights!
    core_pts = np.array([v.co[:] for v in bm_core.verts], dtype=np.float64)
    nearest_body_vi = np.empty(len(core_pts), dtype=np.int32)
    for ci in range(len(core_pts)):
        d2 = np.sum((body_pts - core_pts[ci][None, :]) ** 2, axis=1)
        nearest_body_vi[ci] = int(np.argmin(d2))

    for f in bm_core.faces:
        for lp in f.loops:
            bvi = int(nearest_body_vi[lp.vert.index])
            lp[core_uv_lay].uv = (float(body_uvs[bvi, 0]), float(body_uvs[bvi, 1]))

    me_core = bpy.data.meshes.new("AshenHornbearer_InnerSealCore_Mesh")
    bm_core.to_mesh(me_core)
    bm_core.free()
    me_core.materials.append(mat_body)
    core_obj = bpy.data.objects.new("AshenHornbearer_InnerSealCore", me_core)
    bpy.context.scene.collection.objects.link(core_obj)

    # Copy exact normalized skinning weights from nearest outer body vertex so inner seal rides 100% lock-step!
    core_vgs = {}
    def get_cvg(name: str):
        if name not in core_vgs:
            core_vgs[name] = core_obj.vertex_groups.new(name=name)
        return core_vgs[name]

    for ci, bvi in enumerate(nearest_body_vi):
        src_v = me_body.vertices[int(bvi)]
        pairs = [(vg_names[g.group], g.weight) for g in src_v.groups if g.weight > 1e-4 and vg_names[g.group] != "chest_medallion_01"]
        if not pairs:
            get_cvg("chest").add([ci], 1.0, "REPLACE")
            continue
        s = sum(w for _, w in pairs)
        for nm, w in pairs:
            get_cvg(nm).add([ci], float(w / s), "REPLACE")

    return core_obj, {"core_verts": len(me_core.vertices), "core_tris": len(me_core.polygons)}


def build_dorsal_foliage_geometry(
    body_obj: bpy.types.Object,
    arm_obj: bpy.types.Object,
    dorsal_bark_uv: tuple[float, float],
    mat_body: bpy.types.Material,
    mat_foliage: bpy.types.Material,
) -> tuple[bpy.types.Object, dict]:
    """R12: Reuse Codex's Photogrammetry English Oak Sprigs (HedgeMaze T8 CanopyRest `leaf_templates.json`
    + `/Game/Dungeons/HedgeMaze/CanopyRestR2/T_CR2_Oak_{BC,N}`) seamlessly rooted into the stag's own dark bark!

    Seamless Hide-to-Canopy Integration (`衔接`):
      1. Creeping gnarled woody parent branches AND every scanned sprig's MST micro-twigs use `M_AshenHornbearer_Body`
         mapped onto the stag's own `dorsal_bark_uv` (roots buried -2.4 cm inside the sealed dorsal hide -> ZERO gap,
         100% seamless charred ancient-wood shoot eruption right out of the stag's spine!).
      2. Real scanned 3D midrib-folded English Oak leaves (`4` tris / `6` verts per leaf from `Sub_Branches_G/I/J/K`)
         use `M_AshenHornbearer_Foliage` (directly sharing `/Game/Dungeons/HedgeMaze/CanopyRestR2/T_CR2_Oak_BC` & `N` ->
         +0.00 MB extra texture VRAM!), with exact UV remap `v_game = 0.5 + 0.5 * v_r1`.
      3. Pure linear `FLOAT_COLOR` VertexColor `Col` packs Codex's per-leaf `GardenTint` in RGB + exact leaf-tip wind
         weight (`0.04` petiole -> `1.00` tip) in Alpha for 0-bone UE5 breeze WPO with +0 extra UV channels!
      4. Spine-only normalized skinning (`pelvis..neck_02`): parent creeping branches bend 1:1 with the spine, while
         each scanned sprig keeps rigid socket weights (ZERO oak leaf warping/detachment across all 13 animations!).
      5. Face attributes `is_foliage_part=1` & `foliage_lod_tier` (0/1/2) drive clean whole-sprig LOD1/LOD2 thinning!
    """
    if not CANOPY_TEMPLATES_JSON.exists():
        raise FileNotFoundError(f"Missing Codex CanopyRest leaf_templates.json: {CANOPY_TEMPLATES_JSON}")
    tpl_data = json.loads(CANOPY_TEMPLATES_JSON.read_text(encoding="utf-8"))
    templates = tpl_data["templates"]

    me_body = body_obj.data
    b_verts = [v.co.copy() for v in me_body.vertices]
    b_polys = [list(p.vertices) for p in me_body.polygons]
    bvh = BVHTree.FromPolygons(b_verts, b_polys)

    body_pts = np.array([v.co[:] for v in me_body.vertices], dtype=np.float64)
    vg_names = [vg.name for vg in body_obj.vertex_groups]
    SPINE_SET = {"pelvis", "spine_01", "spine_02", "spine_03", "chest", "neck_01", "neck_02"}
    spine_centers = {}
    for bn in SPINE_SET:
        b = arm_obj.data.bones[bn]
        spine_centers[bn] = 0.5 * (b.head_local + b.tail_local)

    def probe_dorsal(x: float, y: float) -> tuple[Vector, Vector] | None:
        if y < -92.0 or (y < -80.0 and abs(x) > 10.0):
            return None
        loc, nrm, _, _ = bvh.ray_cast(Vector((x, y, 232.0)), Vector((0.0, 0.0, -1.0)), 115.0)
        if loc is None or loc.z < 138.0:
            return None
        eps = 2.4
        pxp, _, _, _ = bvh.ray_cast(Vector((x + eps, y, 232.0)), Vector((0.0, 0.0, -1.0)), 115.0)
        pxm, _, _, _ = bvh.ray_cast(Vector((x - eps, y, 232.0)), Vector((0.0, 0.0, -1.0)), 115.0)
        pyp, _, _, _ = bvh.ray_cast(Vector((x, y + eps, 232.0)), Vector((0.0, 0.0, -1.0)), 115.0)
        pym, _, _, _ = bvh.ray_cast(Vector((x, y - eps, 232.0)), Vector((0.0, 0.0, -1.0)), 115.0)
        vx = ((pxp if pxp and pxp.z > 130.0 else loc) - (pxm if pxm and pxm.z > 130.0 else loc))
        vy = ((pyp if pyp and pyp.z > 130.0 else loc) - (pym if pym and pym.z > 130.0 else loc))
        sm_nrm = vx.cross(vy)
        if sm_nrm.length > 1e-4:
            sm_nrm.normalize()
            if sm_nrm.z < 0.0:
                sm_nrm = -sm_nrm
        else:
            sm_nrm = nrm.normalized() if nrm.z > 0.0 else Vector((0.0, 0.0, 1.0))
        sm_nrm = (sm_nrm * 0.80 + Vector((0.0, 0.0, 0.20))).normalized()
        return loc.copy(), sm_nrm

    def sample_spine_weights(pt: Vector) -> dict[str, float]:
        d2 = np.sum((body_pts - np.array(pt[:])[None, :]) ** 2, axis=1)
        bvi = int(np.argmin(d2))
        src_v = me_body.vertices[bvi]
        pairs = [(vg_names[g.group], float(g.weight)) for g in src_v.groups if g.weight > 1e-4 and vg_names[g.group] in SPINE_SET]
        if not pairs:
            best_bn = min(SPINE_SET, key=lambda bn: (spine_centers[bn] - pt).length)
            return {best_bn: 1.0}
        s = sum(w for _, w in pairs)
        return {nm: w / s for nm, w in pairs}

    # Exact Codex `CanopyRest/grow.py` dry A53/T5 oak leaf tint function (linear RGB, calibrated for dark-hide readability!)
    def oak_tint(light_s: float, hue_h: float, wind_a: float) -> tuple[float, float, float, float]:
        f = 0.65 * (0.68 + 0.78 * light_s)
        r = min(1.0, max(0.08, f * (0.72 + 0.56 * hue_h)))
        g = min(1.0, max(0.08, f * (0.88 + 0.26 * hue_h)))
        b = min(1.0, max(0.08, f * (0.98 - 0.22 * hue_h)))
        return (r, g, b, min(1.0, max(0.0, wind_a)))

    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.float_color.new("Col")
    tier_lay = bm.faces.layers.int.new("foliage_lod_tier")
    part_lay = bm.faces.layers.int.new("is_foliage_part")

    vert_weights: list[dict[str, float]] = []
    rng = np.random.default_rng(20261224)
    Z_UP = Vector((0.0, 0.0, 1.0))
    counts = {"parent_branches": 0, "oak_sprigs": 0, "oak_leaves": 0, "micro_twigs": 0, "leaves_t0": 0, "leaves_t1": 0, "leaves_t2": 0}

    def add_vert(co: Vector, w_dict: dict[str, float]):
        v = bm.verts.new(co)
        vert_weights.append(w_dict)
        return v

    def bark_uv_jitter(pt: Vector) -> tuple[float, float]:
        du = ((pt.x * 0.017 + pt.y * 0.013) % 1.0 - 0.5) * 0.022
        dv = ((pt.z * 0.019 + pt.y * 0.009) % 1.0 - 0.5) * 0.022
        return (min(0.98, max(0.02, dorsal_bark_uv[0] + du)), min(0.98, max(0.02, dorsal_bark_uv[1] + dv)))

    def set_face(f, mat_idx: int, uvs: list[tuple[float, float]], cols: list[tuple[float, float, float, float]], tier: int, smooth: bool = True):
        f.material_index = mat_idx
        f.smooth = smooth
        f[tier_lay] = int(tier)
        f[part_lay] = 1
        for lp, uv_val, col_val in zip(f.loops, uvs, cols):
            lp[uv_lay].uv = uv_val
            lp[col_lay] = col_val

    def emit_bark_ribbon(a: Vector, c: Vector, half_w: float, w_dict: dict[str, float], tier: int):
        """Fine MST woody twiglet connecting oak leaf petioles seamlessly to the parent branch (material 0 = stag bark!)."""
        axis = c - a
        if axis.length < 0.25:
            return
        perp = axis.cross(Vector((0.19, 0.75, 0.50)))
        if perp.length < 1e-4:
            perp = axis.cross(Vector((1.0, 0.0, 0.0)))
        perp = perp.normalized() * half_w
        # Crossed 2-plane fine bark twiglet so it reads solid from top AND side!
        perp2 = axis.cross(perp).normalized() * half_w
        c_zero = (0.5, 0.5, 0.5, 0.0)
        for pv in (perp, perp2):
            v0 = add_vert(a - pv, w_dict)
            v1 = add_vert(a + pv, w_dict)
            v2 = add_vert(c + pv * 0.65, w_dict)
            v3 = add_vert(c - pv * 0.65, w_dict)
            u0 = bark_uv_jitter(a); u1 = bark_uv_jitter(c)
            for vs_t in ((v0, v1, v2), (v0, v2, v3)):
                try:
                    f = bm.faces.new(vs_t)
                    set_face(f, 0, [u0, u0, u1], [c_zero, c_zero, c_zero], tier, True)
                except ValueError:
                    pass
        counts["micro_twigs"] += 1

    def add_oak_sprig(
        base: Vector,
        growth_dir: Vector,
        surf_nrm: Vector,
        scale_cm: float,
        tpl_idx: int,
        light_base: float,
        hue_base: float,
        w_dict: dict[str, float],
        sprig_tier: int,
        target_leaf_cm: float = 8.4,
    ):
        """Stamp one real photogrammetry English Oak sprig (from Codex `leaf_templates.json`):
        - Base anchor `pts[0]` seats 0.00 mm flush into the parent creeping branch!
        - Fine MST bark micro-twigs connect every leaf petiole visibly to the branch (`M_AshenHornbearer_Body`).
        - Every leaf uses exact 4-tri midrib-folded geometry mapped to `T_CR2_Oak_BC` (`v_game = 0.5 + 0.5 * v_r1`).
        - Gentle BVH dorsal-clearance lift prevents underside leaves from sinking inside the stag's hide!
        """
        m = templates[tpl_idx % len(templates)]
        gdir = growth_dir.normalized()
        spin_rad = float(rng.uniform(-math.pi, math.pi))
        rot = Z_UP.rotation_difference(gdir) @ Matrix.Rotation(spin_rad, 3, "Z").to_quaternion()

        # Compress the bare lower stalk of scanned tree sprigs so oak leaf rosettes bloom snugly right off
        # the stag's creeping bark branch (seamless branch-to-leaf transition, ZERO thin bare wire stems!)
        anchors_m = m["anchors"]
        non_zero_z = [a[2] for a in anchors_m[1:] if a[2] > 0.01]
        stalk_trim_m = min(non_zero_z) * 0.58 if non_zero_z else 0.0

        def at(pos_m):
            px, py, pz = float(pos_m[0]), float(pos_m[1]), float(pos_m[2])
            if pz > 1e-4:
                pz = max(0.015, pz - stalk_trim_m)
            p = base + (rot @ Vector((px, py, pz))) * scale_cm
            # Ensure no scanned leaf/micro-twig pokes down inside the sealed dorsal hide!
            hit_p, _, _, _ = bvh.ray_cast(Vector((p.x, p.y, 232.0)), Vector((0.0, 0.0, -1.0)), 115.0)
            if hit_p is not None and hit_p.z > 135.0 and p.z < hit_p.z + 0.50:
                p = Vector((p.x, p.y, hit_p.z + 0.50 + (p.z - (hit_p.z + 0.50)) * 0.12))
            return p

        pts = [at(a) for a in anchors_m]
        # 1) Tapered dark-bark MST micro-twigs linking base -> all leaf petioles (0 floating leaves!)
        for i_e, j_e in m["edges"]:
            hw = 0.30 if (i_e == 0 or j_e == 0) else 0.20
            emit_bark_ribbon(pts[i_e], pts[j_e], half_w=hw, w_dict=w_dict, tier=sprig_tier)

        # 2) Real scanned 4-tri folded English Oak leaves!
        for j_l, (pp, uv6, label, anchor_i) in enumerate(m["leaves"]):
            q = [at(c) for c in pp]
            # Snap petiole pivot q[4] flush onto its micro-twig anchor!
            move = pts[anchor_i] - q[4]
            for idx_k in range(3, 6):
                q[idx_k] = q[idx_k] + move

            # Proportioned oak-leaf blade clamping (5.0..9.8 cm on a 275 cm Lord Stag -> razor-crisp silhouettes!)
            blade_len = (q[4] - q[1]).length
            if blade_len < 1e-3:
                continue
            clamp_len = min(max(blade_len, 4.8), target_leaf_cm)
            ratio_l = clamp_len / blade_len
            pivot = q[4].copy()
            q = [pivot + (pt - pivot) * ratio_l for pt in q]

            # Per-leaf Codex GardenTint (linear RGB) + exact petiole->tip wind weights [1,1,1, 0.04,0.04,0.04] in Alpha!
            l_val = min(0.98, max(0.14, light_base + float(rng.uniform(-0.18, 0.18))))
            h_val = min(0.98, max(0.04, 0.68 * hue_base + 0.32 * float(rng.random())))
            c_tip  = oak_tint(l_val, h_val, 1.00)
            c_stem = oak_tint(l_val, h_val, 0.04)

            # Exact CanopyGameR2 T_CR2_Oak_BC UV mapping (top half V in [0.5, 1.0]!)
            uv_g = [(float(u_v), 0.5 + 0.5 * float(v_v)) for (u_v, v_v) in uv6]
            q_vs = [add_vert(pt, w_dict) for pt in q]
            q_cs = [c_tip, c_tip, c_tip, c_stem, c_stem, c_stem]

            # Leaf LOD sub-tier: keep hero sprigs & larger leaves intact through LOD1 & LOD2!
            if sprig_tier == 0:
                l_tier = 0 if (j_l % 3 != 2) else 1
            elif sprig_tier == 1:
                l_tier = 1 if (j_l % 2 == 0) else 2
            else:
                l_tier = 2

            # Exact 4-triangle real midrib-folded oak leaf from Codex `CanopyRest/grow.py`!
            for a_i, b_i, c_i in ((0, 3, 4), (0, 4, 1), (1, 4, 5), (1, 5, 2)):
                try:
                    f = bm.faces.new((q_vs[a_i], q_vs[b_i], q_vs[c_i]))
                    set_face(f, 1, [uv_g[a_i], uv_g[b_i], uv_g[c_i]], [q_cs[a_i], q_cs[b_i], q_cs[c_i]], l_tier, True)
                except ValueError:
                    continue
            counts["oak_leaves"] += 1
            counts[f"leaves_t{l_tier}"] += 1

        counts["oak_sprigs"] += 1

    def add_rooted_branch_with_sprigs(
        x0: float, y0: float,
        x1: float, y1: float,
        r_root: float,
        loft_cm: float,
        sprig_specs: list[tuple[float, float, float, float, int]],
        branch_tier: int = 0,
    ):
        """Gnarled charred-wood creeping branch erupting directly from -2.4 cm inside the stag's bark hide
        (`M_AshenHornbearer_Body` + `dorsal_bark_uv` for 100% seamless transition), carrying real English Oak sprigs!"""
        n_pts = 7
        curve_pts = []
        curve_nrms = []
        curve_ws = []
        wobble_amp = float(rng.uniform(0.8, 1.8)) * (1.0 if rng.random() > 0.5 else -1.0)
        wobble_ph  = float(rng.uniform(0.0, 2.0 * math.pi))

        for k in range(n_pts):
            t = k / float(n_pts - 1)
            px = x0 + (x1 - x0) * t + math.sin(t * math.pi * 1.3 + wobble_ph) * wobble_amp * math.sin(t * math.pi)
            py = y0 + (y1 - y0) * t
            hit = probe_dorsal(px, py)
            if hit is None:
                if curve_pts:
                    break
                return
            loc, nrm = hit
            if k == 0:
                p = loc - nrm * 2.4  # Deep root flare buried -2.4 cm inside dorsal hide!
            elif k == 1:
                p = loc + nrm * (0.28 * loft_cm)
            else:
                lift = loft_cm * (0.72 + 0.32 * math.sin(t * math.pi)) + (max(0.0, (t - 0.68) / 0.32) ** 1.5) * 1.4
                p = loc + nrm * lift
            curve_pts.append(p)
            curve_nrms.append(nrm)
            curve_ws.append(sample_spine_weights(loc))

        if len(curve_pts) < 4:
            return

        # Extrude tapered 5-sided gnarled woody branch matching stag bark (`M_AshenHornbearer_Body`!)
        n_sides = 5
        m_pts = len(curve_pts)
        rings = []
        for k in range(m_pts):
            t = k / float(m_pts - 1)
            p = curve_pts[k]
            nrm = curve_nrms[k]
            tan = (curve_pts[min(k + 1, m_pts - 1)] - curve_pts[max(k - 1, 0)]).normalized()
            b1 = tan.cross(nrm)
            if b1.length < 1e-4:
                b1 = tan.cross(Vector((1.0, 0.0, 0.0)))
            b1.normalize()
            b2 = tan.cross(b1).normalized()
            # Natural root flare at eruption point -> fine woody tip
            rad = r_root * (1.28 if k == 0 else (1.0 - 0.78 * (t ** 0.85)))
            rvs = []
            for s in range(n_sides):
                ang = (s / float(n_sides)) * 2.0 * math.pi + k * 0.30
                rj = rad * (0.85 + 0.25 * math.sin(ang * 2.0 + k * 1.2))
                rvs.append(add_vert(p + (b1 * math.cos(ang) + b2 * math.sin(ang)) * rj, curve_ws[k]))
            rings.append((rvs, p))

        c_bark = (0.5, 0.5, 0.5, 0.0)
        for k in range(m_pts - 1):
            r0, p0 = rings[k]; r1, p1 = rings[k + 1]
            u0 = bark_uv_jitter(p0); u1 = bark_uv_jitter(p1)
            for s in range(n_sides):
                ns = (s + 1) % n_sides
                f1 = bm.faces.new((r0[s], r0[ns], r1[ns]))
                set_face(f1, 0, [u0, u0, u1], [c_bark, c_bark, c_bark], branch_tier, True)
                f2 = bm.faces.new((r0[s], r1[ns], r1[s]))
                set_face(f2, 0, [u0, u1, u1], [c_bark, c_bark, c_bark], branch_tier, True)
        tip_tan = (curve_pts[-1] - curve_pts[-2]).normalized()
        v_tip = add_vert(curve_pts[-1] + tip_tan * 0.5, curve_ws[-1])
        ut = bark_uv_jitter(curve_pts[-1])
        for s in range(n_sides):
            ns = (s + 1) % n_sides
            ft = bm.faces.new((rings[-1][0][s], rings[-1][0][ns], v_tip))
            set_face(ft, 0, [ut, ut, ut], [c_bark, c_bark, c_bark], branch_tier, True)
        counts["parent_branches"] += 1

        # Graft real Codex scanned English Oak sprigs along the rooted woody branch!
        for (s_t, splay, elev, sc_cm, s_tier) in sprig_specs:
            fk = min(0.98, max(0.18, s_t)) * (m_pts - 1)
            k0 = min(int(math.floor(fk)), m_pts - 2)
            fr = fk - k0
            anchor = curve_pts[k0].lerp(curve_pts[k0 + 1], fr)
            nrm = curve_nrms[k0].lerp(curve_nrms[k0 + 1], fr).normalized()
            tan = (curve_pts[k0 + 1] - curve_pts[k0]).normalized()
            lat = tan.cross(nrm)
            if lat.length < 1e-4:
                lat = Vector((1.0, 0.0, 0.0))
            lat.normalize()
            gdir = (tan * 0.88 + lat * splay + nrm * elev).normalized()
            w_attach = curve_ws[k0 if fr < 0.5 else (k0 + 1)]
            # Vary light exposure (higher sprigs slightly brighter) & subtle olive/emerald hue!
            light_v = min(0.92, max(0.28, 0.50 + 0.22 * elev + float(rng.uniform(-0.10, 0.14))))
            hue_v   = float(rng.uniform(0.22, 0.78))
            tpl_k   = int(rng.choice([0, 1, 2, 3]))
            add_oak_sprig(anchor, gdir, nrm, sc_cm, tpl_k, light_v, hue_v, w_attach, max(branch_tier, s_tier), target_leaf_cm=8.6)

    # ── Bespoke 4-Cluster Ancient English Oak Dorsal Plan (Option A1: Restrained, Rooted, Seamless!) ──
    # Format: (x0, y0, x1, y1, r_root, loft_cm, [(s_t, splay, elev, scale_cm, sprig_tier), ...], branch_tier)
    branch_plan = [
        # Cluster 1: Upper Neck Crest (Y = -78..-50, |X| <= 8 cm) — tucked cleanly BELOW antler chains!
        (  0.0, -77.0,   1.4, -55.0, 0.82, 1.1, [(0.34, +0.26, 0.22, 46.0, 0), (0.82, -0.22, 0.20, 48.0, 0)], 0),
        ( -4.2, -73.0,  -7.2, -52.0, 0.70, 1.0, [(0.42, -0.44, 0.20, 44.0, 1), (0.88, -0.32, 0.18, 46.0, 2)], 0),
        ( +4.4, -71.0,  +7.4, -50.0, 0.70, 1.0, [(0.42, +0.44, 0.20, 44.0, 1), (0.88, +0.32, 0.18, 46.0, 2)], 0),

        # Cluster 2: Withers & Upper-Back Bridge (Y = -46..-12, |X| <= 11.5 cm)
        (  0.2, -45.0,  -1.8, -16.0, 0.92, 1.4, [(0.28, +0.28, 0.28, 52.0, 0), (0.64, -0.26, 0.26, 54.0, 0), (0.94, +0.18, 0.24, 50.0, 1)], 0),
        ( -5.2, -41.0,  -9.6, -15.0, 0.76, 1.2, [(0.38, -0.48, 0.24, 48.0, 0), (0.84, -0.34, 0.22, 48.0, 2)], 0),
        ( +5.4, -39.0,  +9.8, -13.0, 0.76, 1.2, [(0.38, +0.48, 0.24, 48.0, 0), (0.84, +0.34, 0.22, 48.0, 2)], 0),

        # Cluster 3: Mid-Back Saddle Runners (Y = -12..+18, hugs dipped saddle smoothly without bald disconnect!)
        (  0.0, -11.0,  +1.6, +18.0, 0.88, 1.3, [(0.30, -0.26, 0.26, 52.0, 0), (0.78, +0.28, 0.26, 54.0, 0)], 0),
        ( -4.8,  -8.0,  -8.8, +16.0, 0.72, 1.1, [(0.42, -0.46, 0.22, 48.0, 0), (0.86, -0.34, 0.20, 46.0, 2)], 0),
        ( +5.0,  -6.0,  +9.0, +18.0, 0.72, 1.1, [(0.42, +0.46, 0.22, 48.0, 0), (0.86, +0.34, 0.20, 46.0, 2)], 0),

        # Cluster 4: Iconic Croup & Upper Rump Crown (Y = +20..+67, |X| <= 15.5 cm) — signature ancient oak crest!
        (  0.0, +20.0,  +1.4, +50.0, 0.98, 1.6, [(0.26, -0.22, 0.34, 58.0, 0), (0.62, +0.26, 0.32, 60.0, 0), (0.92, -0.10, 0.28, 56.0, 1)], 0),
        ( -5.0, +22.0, -10.6, +48.0, 0.84, 1.4, [(0.34, -0.44, 0.28, 56.0, 0), (0.80, -0.38, 0.24, 54.0, 1)], 0),
        ( +5.2, +24.0, +10.8, +50.0, 0.84, 1.4, [(0.34, +0.44, 0.28, 56.0, 0), (0.80, +0.38, 0.24, 54.0, 1)], 0),
        (-10.0, +29.0, -15.0, +52.0, 0.70, 1.0, [(0.42, -0.56, 0.22, 48.0, 1), (0.86, -0.42, 0.20, 46.0, 2)], 1),
        (+10.2, +31.0, +15.2, +54.0, 0.70, 1.0, [(0.42, +0.56, 0.22, 48.0, 1), (0.86, +0.42, 0.20, 46.0, 2)], 1),
        ( -3.6, +44.0,  -7.2, +65.0, 0.78, 1.2, [(0.42, -0.34, 0.26, 52.0, 0), (0.86, -0.24, 0.22, 48.0, 2)], 0),
        ( +3.8, +46.0,  +7.4, +66.0, 0.78, 1.2, [(0.42, +0.34, 0.26, 52.0, 0), (0.86, +0.24, 0.22, 48.0, 2)], 0),
    ]
    for spec in branch_plan:
        add_rooted_branch_with_sprigs(*spec)

    bm.normal_update()
    me_fol = bpy.data.meshes.new("AshenHornbearer_DorsalFoliage_Mesh")
    bm.to_mesh(me_fol)
    bm.free()
    # Slot 0 = M_AshenHornbearer_Body (seamless dorsal bark twigs), Slot 1 = M_AshenHornbearer_Foliage (Codex Oak leaves!)
    me_fol.materials.append(mat_body)
    me_fol.materials.append(mat_foliage)
    fol_obj = bpy.data.objects.new("AshenHornbearer_DorsalFoliage", me_fol)
    bpy.context.scene.collection.objects.link(fol_obj)

    f_vgs: dict[str, bpy.types.VertexGroup] = {}
    def get_fvg(name: str):
        if name not in f_vgs:
            f_vgs[name] = fol_obj.vertex_groups.new(name=name)
        return f_vgs[name]

    for vi, w_dict in enumerate(vert_weights):
        for bn, w in w_dict.items():
            if w > 1e-4:
                get_fvg(bn).add([vi], float(w), "REPLACE")

    leaf_tris = sum(1 for p in me_fol.polygons if p.material_index == 1)
    twig_tris = sum(1 for p in me_fol.polygons if p.material_index == 0)
    stats = {
        **counts,
        "donor_source": "HedgeMaze/CanopyRestR1+CanopyGameR2 (Tree_English_Oak 9-leaf photogrammetry)",
        "foliage_verts": len(me_fol.vertices),
        "foliage_tris_total": len(me_fol.polygons),
        "leaf_card_tris": leaf_tris,
        "bark_twig_tris": twig_tris,
    }
    return fol_obj, stats


def align_bone_x_to_world_x(eb: bpy.types.EditBone):
    """Ensure local +X axis aligns closely with World +X (Stag Left) for consistent pitch/yaw/roll!"""
    y_ax = (eb.tail - eb.head).normalized()
    # Target X = World +X (1, 0, 0); if bone runs mostly along X (like antlers), target Z = World +Z
    if abs(y_ax.x) < 0.85:
        x_proj = Vector((1.0, 0.0, 0.0)) - y_ax * y_ax.x
        x_ax = x_proj.normalized()
        z_ax = x_ax.cross(y_ax).normalized()
        eb.align_roll(z_ax)
    else:
        eb.align_roll(Vector((0.0, 0.0, 1.0)))


def build_skeleton(
    cx_raw: float,
    min_z_raw: float,
    ribbon_joints: dict,
) -> tuple[bpy.types.Object, dict]:
    def p(rx, ry, rz):
        return r2c(rx, ry, rz, cx_raw, min_z_raw)

    bone_defs: list[tuple[str, str | None, Vector, Vector]] = [
        ("root",      None,       Vector((0.0, 0.0, 0.0)),  Vector((0.0, 0.0, 26.0))),
        ("pelvis",    "root",     p(0.0,  0.52, 1.06),      p(0.0,  0.34, 1.11)),
        ("spine_01",  "pelvis",   p(0.0,  0.34, 1.11),      p(0.0,  0.12, 1.13)),
        ("spine_02",  "spine_01", p(0.0,  0.12, 1.13),      p(0.0, -0.10, 1.17)),
        ("spine_03",  "spine_02", p(0.0, -0.10, 1.17),      p(0.0, -0.28, 1.21)),
        ("chest",     "spine_03", p(0.0, -0.28, 1.21),      p(0.0, -0.46, 1.27)),
        ("neck_01",   "chest",    p(0.0, -0.46, 1.27),      p(0.0, -0.58, 1.33)),
        ("neck_02",   "neck_01",  p(0.0, -0.58, 1.33),      p(0.0, -0.70, 1.41)),
        ("head",      "neck_02",  p(0.0, -0.70, 1.41),      p(0.0, -0.82, 1.38)),
        ("snout",     "head",     p(0.0, -0.82, 1.38),      p(0.0, -0.92, 1.24)),

        # Antlers & Braziers — PROPERLY PARENTED TO HEAD!
        ("antler_l",  "head",     p(+0.12, -0.60, 1.48),    p(+0.62, -0.34, 1.54)),
        ("brazier_l", "antler_l", p(+0.586, -0.347, 1.645), p(+0.586, -0.347, 1.78)),
        ("antler_r",  "head",     p(-0.12, -0.60, 1.48),    p(-0.62, -0.34, 1.54)),
        ("brazier_r", "antler_r", p(-0.571, -0.344, 1.645), p(-0.571, -0.344, 1.78)),

        # Front-Left Leg (5 bones, parent chest)
        ("front_scapula_l", "chest",           p(+0.135, -0.31, 1.16), p(+0.150, -0.30, 0.96)),
        ("front_upper_l",   "front_scapula_l", p(+0.150, -0.30, 0.96), p(+0.152, -0.27, 0.78)),
        ("front_forearm_l", "front_upper_l",   p(+0.152, -0.27, 0.78), p(+0.162, -0.25, 0.48)),
        ("front_cannon_l",  "front_forearm_l", p(+0.162, -0.25, 0.48), p(+0.184, -0.27, 0.16)),
        ("front_hoof_l",    "front_cannon_l",  p(+0.184, -0.27, 0.16), p(+0.212, -0.34, 0.00)),

        # Front-Right Leg (5 bones, parent chest)
        ("front_scapula_r", "chest",           p(-0.125, -0.30, 1.16), p(-0.120, -0.29, 0.96)),
        ("front_upper_r",   "front_scapula_r", p(-0.120, -0.29, 0.96), p(-0.112, -0.26, 0.78)),
        ("front_forearm_r", "front_upper_r",   p(-0.112, -0.26, 0.78), p(-0.102, -0.23, 0.48)),
        ("front_cannon_r",  "front_forearm_r", p(-0.102, -0.23, 0.48), p(-0.097, -0.24, 0.16)),
        ("front_hoof_r",    "front_cannon_r",  p(-0.097, -0.24, 0.16), p(-0.107, -0.33, 0.00)),

        # Hind-Left Leg (5 bones, parent pelvis)
        ("hind_thigh_l",    "pelvis",          p(+0.125, 0.56, 1.04),  p(+0.138, 0.59, 0.80)),
        ("hind_shin_l",     "hind_thigh_l",    p(+0.138, 0.59, 0.80),  p(+0.141, 0.73, 0.50)),
        ("hind_cannon_l",   "hind_shin_l",     p(+0.141, 0.73, 0.50),  p(+0.168, 0.78, 0.16)),
        ("hind_pastern_l",  "hind_cannon_l",   p(+0.168, 0.78, 0.16),  p(+0.188, 0.77, 0.08)),
        ("hind_hoof_l",     "hind_pastern_l",  p(+0.188, 0.77, 0.08),  p(+0.205, 0.73, 0.00)),

        # Hind-Right Leg (5 bones, parent pelvis)
        ("hind_thigh_r",    "pelvis",          p(-0.125, 0.56, 1.04),  p(-0.130, 0.64, 0.80)),
        ("hind_shin_r",     "hind_thigh_r",    p(-0.130, 0.64, 0.80),  p(-0.178, 0.71, 0.50)),
        ("hind_cannon_r",   "hind_shin_r",     p(-0.178, 0.71, 0.50),  p(-0.228, 0.69, 0.16)),
        ("hind_pastern_r",  "hind_cannon_r",   p(-0.228, 0.69, 0.16),  p(-0.241, 0.66, 0.08)),
        ("hind_hoof_r",     "hind_pastern_r",  p(-0.241, 0.66, 0.08),  p(-0.245, 0.62, 0.00)),

        # Tail (4 bones, parent pelvis)
        ("tail_01",         "pelvis",          p(0.0, 0.70, 1.11),     p(0.0, 0.80, 0.94)),
        ("tail_02",         "tail_01",         p(0.0, 0.80, 0.94),     p(0.0, 0.82, 0.73)),
        ("tail_03",         "tail_02",         p(0.0, 0.82, 0.73),     p(0.0, 0.84, 0.52)),
        ("tail_04",         "tail_03",         p(0.0, 0.84, 0.52),     p(0.0, 0.86, 0.30)),

        # Clean Secondary Drapery & Vines (6 bones):
        # R9: Align `chest_medallion_01` pivot DEAD-ON the real top chain clasp (+1.5, -111.5, 144.0 cm) -> amber core (114 cm)
        #     and `chest_medallion_02` down through the bottom finial (94 cm) so BOTH pendulum swing & UE weakpoint hitbox match!
        ("chest_medallion_01", "chest",              Vector((1.5, -111.5, 144.0)), Vector((1.5, -110.5, 114.0))),
        ("chest_medallion_02", "chest_medallion_01", Vector((1.5, -110.5, 114.0)), Vector((1.5, -109.0,  94.0))),
        ("vine_flank_l_01", "spine_01",        p(+0.20, 0.24, 0.96),   p(+0.20, 0.25, 0.68)),
        ("vine_flank_l_02", "vine_flank_l_01", p(+0.20, 0.25, 0.68),   p(+0.20, 0.26, 0.35)),
        ("vine_flank_r_01", "spine_01",        p(-0.22, 0.24, 0.96),   p(-0.22, 0.25, 0.68)),
        ("vine_flank_r_02", "vine_flank_r_01", p(-0.22, 0.25, 0.68),   p(-0.22, 0.26, 0.35)),
    ]

    for chain_name, joints in ribbon_joints.items():
        parent_antler = "antler_l" if "_l_" in chain_name else "antler_r"
        for seg in range(5):
            bname = f"{chain_name}_{seg + 1:02d}"
            par = parent_antler if seg == 0 else f"{chain_name}_{seg:02d}"
            bone_defs.append((bname, par, joints[seg].copy(), joints[seg + 1].copy()))

    arm_data = bpy.data.armatures.new("SK_AshenHornbearer_Armature")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    eb_map = {}
    for bname, parent_name, h_pt, t_pt in bone_defs:
        eb = arm_data.edit_bones.new(bname)
        eb.head = h_pt
        eb.tail = t_pt
        if (eb.tail - eb.head).length < 1.0:
            eb.tail = eb.head + Vector((0.0, 0.0, 5.0))
        align_bone_x_to_world_x(eb)
        if parent_name:
            eb.parent = eb_map[parent_name]
            eb.use_connect = (eb.head - eb_map[parent_name].tail).length < 0.25
        eb_map[bname] = eb

    bpy.ops.object.mode_set(mode="OBJECT")

    bone_rest = {}
    for b in arm_data.bones:
        m = b.matrix_local
        bone_rest[b.name] = {
            "parent": b.parent.name if b.parent else None,
            "head": [round(x, 3) for x in b.head_local],
            "tail": [round(x, 3) for x in b.tail_local],
            "x_axis": [round(x, 3) for x in Vector((m[0][0], m[1][0], m[2][0]))],
            "y_axis": [round(x, 3) for x in Vector((m[0][1], m[1][1], m[2][1]))],
            "z_axis": [round(x, 3) for x in Vector((m[0][2], m[1][2], m[2][2]))],
        }
    return arm_obj, bone_rest


def dist_point_to_segment_np(pts: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ab = b - a
    denom = float(np.dot(ab, ab))
    if denom < 1e-8:
        return np.linalg.norm(pts - a[None, :], axis=1)
    t = np.clip(np.sum((pts - a[None, :]) * ab[None, :], axis=1) / denom, 0.0, 1.0)
    proj = a[None, :] + t[:, None] * ab[None, :]
    return np.linalg.norm(pts - proj, axis=1)


def compute_clean_body_weights(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> dict:
    """Zero-leakage anatomical skinning:
      - 0% antler/brazier/skull/snout -> chest/neck leakage
      - 0% opposite-leg cross-bleed
      - Strict Top-4 normalized weights, zero_weight_verts = 0
    """
    me = mesh_obj.data
    n_verts = len(me.vertices)
    pts = np.array([v.co[:] for v in me.vertices], dtype=np.float64)

    bone_names = [b.name for b in arm_obj.data.bones if b.name != "root" and not b.name.startswith("ribbon_") and not b.name.startswith("brazier_")]
    b_idx = {name: i for i, name in enumerate(bone_names)}
    n_bones = len(bone_names)

    segs = {}
    for b in arm_obj.data.bones:
        if b.name in b_idx:
            segs[b.name] = (np.array(b.head_local[:], dtype=np.float64), np.array(b.tail_local[:], dtype=np.float64))

    adj: list[list[int]] = [[] for _ in range(n_verts)]
    for e in me.edges:
        v0, v1 = e.vertices[0], e.vertices[1]
        adj[v0].append(v1); adj[v1].append(v0)

    dists = np.full((n_verts, n_bones), 1e6, dtype=np.float64)
    for bname, bi in b_idx.items():
        a, b = segs[bname]
        dists[:, bi] = dist_point_to_segment_np(pts, a, b)

    SPINE_NECK = ["pelvis", "spine_01", "spine_02", "spine_03", "chest", "neck_01", "neck_02", "head"]
    LEG_FL = ["front_scapula_l", "front_upper_l", "front_forearm_l", "front_cannon_l", "front_hoof_l"]
    LEG_FR = ["front_scapula_r", "front_upper_r", "front_forearm_r", "front_cannon_r", "front_hoof_r"]
    LEG_HL = ["hind_thigh_l", "hind_shin_l", "hind_cannon_l", "hind_pastern_l", "hind_hoof_l"]
    LEG_HR = ["hind_thigh_r", "hind_shin_r", "hind_cannon_r", "hind_pastern_r", "hind_hoof_r"]
    TAIL   = ["pelvis", "tail_01", "tail_02", "tail_03", "tail_04"]
    CHEST_DRAPE = ["chest", "neck_01", "chest_medallion_01", "chest_medallion_02"]
    VINE_L = ["spine_01", "vine_flank_l_01", "vine_flank_l_02"]
    VINE_R = ["spine_01", "vine_flank_r_01", "vine_flank_r_02"]

    def idx_list(names):
        return [b_idx[n] for n in names]

    head_y   = segs["head"][0][1]          # ~ -127 cm
    pelvis_y = segs["pelvis"][0][1]        # ~ +50 cm
    fl_hip_y = segs["front_upper_l"][0][1] # ~ -69 cm

    W = np.zeros((n_verts, n_bones), dtype=np.float64)
    zone_counts = {"antler_l": 0, "antler_r": 0, "skull_rigid": 0, "leg_fl": 0, "leg_fr": 0,
                   "leg_hl": 0, "leg_hr": 0, "tail": 0, "chest_drape": 0, "vine_l": 0, "vine_r": 0, "torso": 0}
    rigid_mask = np.zeros(n_verts, dtype=bool)

    def assign_gaussian(vi: int, group_indices: list[int], sigma: float):
        ds = dists[vi, group_indices]
        dmin = float(ds.min())
        ws = np.exp(-(((ds - dmin) / sigma) ** 2))
        ws[ws < 1e-4] = 0.0
        s = float(ws.sum())
        if s > 0.0:
            W[vi, group_indices] = ws / s
        else:
            W[vi, group_indices[int(np.argmin(ds))]] = 1.0

    def assign_rigid_limb_chain(vi: int, pt: np.ndarray, chain_names: list[str], joint_half_widths: list[float], parent_torso_name: str, torso_blend_hw: float):
        """Anatomical rigid-bone limb skinning (eliminates rubber-hose/banana-arc shaft bending!):
        - Long bone shafts receive 100.0% pure single-bone weight so femur/tibia/humerus/forearm/cannon/hoof
          stay RAZOR-STRAIGHT like real solid bone under any bend angle (60-110 deg)!
        - Only inside a narrow anatomical joint capsule (+/- h_joint cm projected onto the local chain axis
          at each hinge pivot) do the two adjacent bones blend smoothly via cubic Hermite ramp.
        """
        n_seg = len(chain_names)
        # Joint positions J[0..n_seg]: J[k] = head of bone k, J[n_seg] = tail of last bone
        joints = [segs[bn][0] for bn in chain_names] + [segs[chain_names[-1]][1]]
        # Unit bone directions u[0..n_seg-1] pointing down each bone from head -> tail
        u_dirs = []
        seg_lens = []
        for k in range(n_seg):
            v = joints[k + 1] - joints[k]
            L = float(np.linalg.norm(v))
            seg_lens.append(max(L, 1e-4))
            u_dirs.append(v / max(L, 1e-4))

        # Find closest segment along this isolated leg chain
        c_idx = [b_idx[bn] for bn in chain_names]
        ds = dists[vi, c_idx]
        best_k = int(np.argmin(ds))

        # Axial coordinate along best_k segment: s_local in [0, L_k] from head J[best_k] -> tail J[best_k+1]
        s_local = float(np.dot(pt - joints[best_k], u_dirs[best_k]))
        L_k = seg_lens[best_k]

        # Check crisp joint capsule around proximal hinge J[best_k] (blending best_k-1 <-> best_k)
        # and distal hinge J[best_k+1] (blending best_k <-> best_k+1).
        # Compute signed projection along bisector tangent at each hinge so left/right/front/back of the
        # joint capsule transitions cleanly in a single anatomical hinge plane!
        if best_k > 0:
            bis_prox = u_dirs[best_k - 1] + u_dirs[best_k]
            bis_prox /= max(float(np.linalg.norm(bis_prox)), 1e-6)
            s_prox = float(np.dot(pt - joints[best_k], bis_prox))
            hw_prox = joint_half_widths[best_k - 1]
        else:
            s_prox = +1e6
            hw_prox = torso_blend_hw

        if best_k < n_seg - 1:
            bis_dist = u_dirs[best_k] + u_dirs[best_k + 1]
            bis_dist /= max(float(np.linalg.norm(bis_dist)), 1e-6)
            s_dist = float(np.dot(pt - joints[best_k + 1], bis_dist))
            hw_dist = joint_half_widths[best_k]
        else:
            s_dist = -1e6
            hw_dist = 1.0

        # Upper limb attachment to torso (scapula/thigh root near chest/pelvis)
        if best_k == 0 and s_local < torso_blend_hw:
            t = float(np.clip((s_local + torso_blend_hw) / (2.0 * torso_blend_hw), 0.0, 1.0))
            w_limb = t * t * (3.0 - 2.0 * t)
            W[vi, c_idx[0]] = w_limb
            W[vi, b_idx[parent_torso_name]] = 1.0 - w_limb
            return

        # Proximal joint capsule zone (s_prox < hw_prox -> smooth Hermite 0..1 across exact hinge plane, ZERO seam jump!)
        if best_k > 0 and s_prox < hw_prox:
            t = float(np.clip((s_prox + hw_prox) / (2.0 * hw_prox), 0.0, 1.0))
            w_cur = t * t * (3.0 - 2.0 * t)
            W[vi, c_idx[best_k]] = w_cur
            W[vi, c_idx[best_k - 1]] = 1.0 - w_cur
            return

        # Distal joint capsule zone (s_dist > -hw_dist -> smooth Hermite 0..1 across exact hinge plane, ZERO seam jump!)
        if best_k < n_seg - 1 and s_dist > -hw_dist:
            t = float(np.clip((s_dist + hw_dist) / (2.0 * hw_dist), 0.0, 1.0))
            w_nxt = t * t * (3.0 - 2.0 * t)
            W[vi, c_idx[best_k + 1]] = w_nxt
            W[vi, c_idx[best_k]] = 1.0 - w_nxt
            return

        # Rigid bone shaft (or solid hoof capsule below distal joint): 100.0% PURE RIGID BONE!
        W[vi, c_idx[best_k]] = 1.0

    # Anatomical joint capsule half-widths (cm) matching SK_AshenHornbearer's sculpted bony knobs:
    # Front: [Shoulder(scap->upper), Elbow(upper->forearm), Carpus(forearm->cannon), Fetlock(cannon->hoof)]
    FRONT_JOINT_HW = [6.5, 5.0, 3.8, 3.0]
    # Hind:  [Stifle(thigh->shin), Hock(shin->cannon), Fetlock(cannon->pastern), Coronet(pastern->hoof)]
    HIND_JOINT_HW  = [6.2, 4.0, 2.8, 2.0]
    limb_shaft_mask = np.zeros(n_verts, dtype=bool)

    i_sp = idx_list(SPINE_NECK)
    i_fl = idx_list(["chest"] + LEG_FL)
    i_fr = idx_list(["chest"] + LEG_FR)
    i_hl = idx_list(["pelvis"] + LEG_HL)
    i_hr = idx_list(["pelvis"] + LEG_HR)
    i_tl = idx_list(TAIL)
    i_cd = idx_list(CHEST_DRAPE)
    i_vl = idx_list(VINE_L)
    i_vr = idx_list(VINE_R)

    bi_ant_l = b_idx["antler_l"]
    bi_ant_r = b_idx["antler_r"]
    bi_head  = b_idx["head"]
    bi_neck2 = b_idx["neck_02"]

    for vi in range(n_verts):
        x, y, z = pts[vi]

        # 1. ENTIRE ANTLER CROWN & BRAZIERS: back/neck fur NEVER exceeds Z=204 cm & |X|<28 cm!
        if (z > 216.0) or (z > 204.0 and abs(x) > 30.0) or (abs(x) > 40.0 and z > 175.0):
            if x > 8.0:
                W[vi, bi_ant_l] = 1.0
                zone_counts["antler_l"] += 1
            elif x < -8.0:
                W[vi, bi_ant_r] = 1.0
                zone_counts["antler_r"] += 1
            else:
                W[vi, bi_head] = 1.0
                zone_counts["skull_rigid"] += 1
            rigid_mask[vi] = True
            continue

        # 2. ENTIRE SKULL MASK & SNOUT: rigid head only strictly in front of neck-skull boundary (y < head_y - 3 cm)
        if y < (head_y - 3.0) and z > 142.0 and abs(x) < 25.0:
            if y < (head_y - 14.0) or z > 192.0:
                W[vi, bi_head] = 1.0
            else:
                t_hd = float(np.clip(((head_y - 3.0) - y) / 11.0, 0.0, 1.0))
                W[vi, bi_head] = t_hd
                W[vi, bi_neck2] = 1.0 - t_hd
            zone_counts["skull_rigid"] += 1
            rigid_mask[vi] = True
            continue

        # 3. TAIL (strictly behind hind legs Y > pelvis_y + 30 cm, central |X| < 11.0 cm, and strictly closer to tail!)
        if y > (pelvis_y + 30.0) and abs(x) < 11.0 and z < 168.0:
            d_tail = dists[vi, idx_list(["tail_01", "tail_02", "tail_03", "tail_04"])].min()
            d_hind = dists[vi, idx_list(LEG_HL + LEG_HR)].min()
            if d_tail < d_hind - 10.0:
                assign_gaussian(vi, i_tl, sigma=14.0)
                zone_counts["tail"] += 1
                continue

        # 4. FRONT CHEST SHAGGY MANE & BRISKET (R9 Rigid/Soft Separation!):
        #    NEVER bind chest fur to `chest_medallion_01/02` (that caused massive accordion fold/shoulder tearing!).
        #    Entire front shaggy mane & lower brisket ride cleanly with `chest` (100% below Z=142 cm),
        #    smoothly feathering up into `neck_01` between Z=142..164 cm — ZERO leg-pull rip, ZERO chest pouch fold!
        in_front_mane = (y < -79.0 and 74.0 < z < 164.0 and abs(x) < 29.0)
        in_brisket    = (y < -65.0 and 82.0 < z < 156.0 and abs(x) < 13.0)
        if in_front_mane or in_brisket:
            if z <= 142.0:
                W[vi, b_idx["chest"]] = 1.0
            else:
                t_nk = float(np.clip((z - 142.0) / 22.0, 0.0, 1.0))
                w_nk = t_nk * t_nk * (3.0 - 2.0 * t_nk)
                W[vi, b_idx["neck_01"]] = w_nk
                W[vi, b_idx["chest"]] = 1.0 - w_nk
            zone_counts["chest_drape"] += 1
            continue

        # 5. (R4 CleanMesh) Shattered hanging flank moss vines were stripped -> keep solid lower ribcage/flank
        #    bound strictly to spine_01/02/03/chest (NEVER let unused vine_flank_* bones stretch belly skin during sprints!)
        if (-44.0 < y < +38.0) and (110.0 <= z < 146.0):
            assign_gaussian(vi, i_sp, sigma=18.0)
            zone_counts["torso"] += 1
            continue

        # 6. FOUR ISOLATED QUADRUPED LEGS (R6: 100% Rigid Long-Bone Shafts + Crisp Anatomical Joint Hinges!)
        if z < 146.0:
            if y < 0.0:
                chain_nm = LEG_FL if x >= 0.0 else LEG_FR
                assign_rigid_limb_chain(vi, pts[vi], chain_nm, FRONT_JOINT_HW, "chest", torso_blend_hw=10.0)
                if z < 126.0:
                    limb_shaft_mask[vi] = True  # Protect crisp limb shafts & joints from global Laplacian smearing!
                zone_counts["leg_fl" if x >= 0.0 else "leg_fr"] += 1
                continue
            else:
                chain_nm = LEG_HL if x >= 0.0 else LEG_HR
                assign_rigid_limb_chain(vi, pts[vi], chain_nm, HIND_JOINT_HW, "pelvis", torso_blend_hw=11.0)
                if z < 124.0:
                    limb_shaft_mask[vi] = True  # Protect crisp hind shafts, hocks & hooves from smearing!
                zone_counts["leg_hl" if x >= 0.0 else "leg_hr"] += 1
                continue

        # 7. MAIN TORSO & NECK
        cand = list(i_sp)
        if (-95.0 < y < -25.0) and (126.0 <= z <= 176.0):
            cand.append(b_idx["front_scapula_l"] if x >= 0.0 else b_idx["front_scapula_r"])
        elif (18.0 < y < 88.0) and (126.0 <= z <= 168.0):
            cand.append(b_idx["hind_thigh_l"] if x >= 0.0 else b_idx["hind_thigh_r"])
        assign_gaussian(vi, cand, sigma=18.0)
        zone_counts["torso"] += 1

    # Topological island-majority & edge-discontinuity healer!
    # 1) Any small disconnected fur/moss/vine island (< 500 verts) strictly below antlers (max Z < 214 cm)
    #    shares a SINGLE uniform bone weight so a floating moss/fur tuft NEVER stretches between two bones!
    vis_isl = np.zeros(n_verts, dtype=bool)
    unified_islands = 0
    for vi in range(n_verts):
        if vis_isl[vi]:
            continue
        stack = [vi]
        comp = []
        vis_isl[vi] = True
        while stack:
            c = stack.pop()
            comp.append(c)
            for nb in adj[c]:
                if not vis_isl[nb]:
                    vis_isl[nb] = True
                    stack.append(nb)
        if len(comp) < 500 and float(pts[comp, 2].max()) < 214.0:
            mean_w = W[comp].mean(axis=0)
            s_m = float(mean_w.sum())
            if s_m > 1e-6:
                mean_w /= s_m
                W[comp] = mean_w
                unified_islands += 1

    # 2) Any edge connecting two vertices whose weight L1 distance > 1.25 gets smoothed across the seam
    #    (strictly protecting rigid antlers Z > 216 from chest bleed!).
    edges_arr = np.array([(e.vertices[0], e.vertices[1]) for e in me.edges], dtype=np.int32)
    healed_seams = 0
    for _ in range(4):
        diff = np.abs(W[edges_arr[:, 0]] - W[edges_arr[:, 1]]).sum(axis=1)
        bad_edges = np.where(diff > 1.25)[0]
        if len(bad_edges) == 0:
            break
        healed_seams += int(len(bad_edges))
        for ei in bad_edges:
            u, v = int(edges_arr[ei, 0]), int(edges_arr[ei, 1])
            if rigid_mask[u] and not rigid_mask[v]:
                if pts[u, 2] > 216.0:
                    W[v] = 0.5 * W[v] + 0.5 * W[u]
                else:
                    W[u] = 0.4 * W[u] + 0.6 * W[v]
                    rigid_mask[u] = False
            elif rigid_mask[v] and not rigid_mask[u]:
                if pts[v, 2] > 216.0:
                    W[u] = 0.5 * W[u] + 0.5 * W[v]
                else:
                    W[v] = 0.4 * W[v] + 0.6 * W[u]
                    rigid_mask[v] = False
            else:
                avg = 0.5 * (W[u] + W[v])
                W[u] = avg; W[v] = avg

    # 3 passes of boundary-respecting Laplacian smoothing (STRICTLY skips rigid antlers/skull AND rigid limb shafts!)
    for _ in range(3):
        W_new = W.copy()
        for vi in range(n_verts):
            if rigid_mask[vi] or limb_shaft_mask[vi]:
                continue
            nbs = adj[vi]
            if not nbs:
                continue
            valid_nbs = []
            x_i, z_i = pts[vi, 0], pts[vi, 2]
            for nb in nbs:
                if rigid_mask[nb]:
                    continue
                if z_i < 120.0 and (x_i * pts[nb, 0] < -4.0):
                    continue
                valid_nbs.append(nb)
            if valid_nbs:
                W_new[vi] = 0.55 * W[vi] + 0.45 * W[valid_nbs].mean(axis=0)
        W = W_new

    # 1 micro anti-aliasing pass (weight 0.15) ONLY on vertices inside narrow limb joint capsules (max_w < 0.999)
    # so the hinge skin creases stay buttery smooth WITHOUT ever bleeding onto the 100% rigid straight bone shafts!
    W_joint = W.copy()
    for vi in range(n_verts):
        if not limb_shaft_mask[vi]:
            continue
        if float(W[vi].max()) >= 0.995:
            continue
        nbs = adj[vi]
        if nbs:
            valid = [nb for nb in nbs if limb_shaft_mask[nb]]
            if valid:
                W_joint[vi] = 0.85 * W[vi] + 0.15 * W[valid].mean(axis=0)
    W = W_joint

    vgroups = {bname: mesh_obj.vertex_groups.new(name=bname) for bname in bone_names}
    max_inf = 0
    zero_w = 0
    for vi in range(n_verts):
        row = W[vi]
        nz = np.where(row > 1e-4)[0]
        if len(nz) == 0:
            zero_w += 1
            best = int(np.argmin(dists[vi]))
            vgroups[bone_names[best]].add([vi], 1.0, "REPLACE")
            max_inf = max(max_inf, 1)
            continue
        top4 = nz[np.argsort(row[nz])[-4:]] if len(nz) > 4 else nz
        vals = row[top4] / float(row[top4].sum())
        max_inf = max(max_inf, len(top4))
        for bi, val in zip(top4, vals):
            vgroups[bone_names[bi]].add([vi], float(val), "REPLACE")

    # Audit zero leakage on antlers & skull
    antler_verts = np.where(pts[:, 2] > 218.0)[0]
    chest_bi = b_idx["chest"]
    antler_chest_leak = int(np.sum(W[antler_verts, chest_bi] > 1e-3))
    snout_verts = np.where((pts[:, 1] < head_y - 12.0) & (pts[:, 2] > 142.0))[0]
    snout_drape_leak = int(np.sum(W[snout_verts, b_idx["chest_medallion_01"]] > 1e-3))

    return {
        "zone_counts": zone_counts,
        "max_influences": max_inf,
        "zero_weight_verts": zero_w,
        "antler_chest_leak_verts": antler_chest_leak,
        "snout_drape_leak_verts": snout_drape_leak,
    }


def assign_ribbon_weights(ribbon_obj: bpy.types.Object, vert_meta: list[tuple[str, float]]):
    vg_cache: dict[str, bpy.types.VertexGroup] = {}
    def get_vg(name: str):
        if name not in vg_cache:
            vg_cache[name] = ribbon_obj.vertex_groups.new(name=name)
        return vg_cache[name]

    for vi, (tag, t) in enumerate(vert_meta):
        if tag in ("antler_l", "antler_r"):
            get_vg(tag).add([vi], 1.0, "REPLACE")
            continue
        parent_antler = "antler_l" if "_l_" in tag else "antler_r"
        s = t * 5.0
        if s < 0.35:
            w_seg1 = s / 0.35
            w_ant = 1.0 - w_seg1
            if w_ant > 1e-4:
                get_vg(parent_antler).add([vi], float(w_ant), "REPLACE")
            if w_seg1 > 1e-4:
                get_vg(f"{tag}_01").add([vi], float(w_seg1), "REPLACE")
        else:
            seg_f = min(max(s - 0.5, 0.0), 4.0)
            i0 = int(math.floor(seg_f))
            frac = seg_f - i0
            frac_s = frac * frac * (3.0 - 2.0 * frac)
            b0 = f"{tag}_{i0 + 1:02d}"
            b1 = f"{tag}_{min(i0 + 2, 5):02d}"
            if b0 == b1:
                get_vg(b0).add([vi], 1.0, "REPLACE")
            else:
                if 1.0 - frac_s > 1e-4:
                    get_vg(b0).add([vi], float(1.0 - frac_s), "REPLACE")
                if frac_s > 1e-4:
                    get_vg(b1).add([vi], float(frac_s), "REPLACE")


def assign_chain_weights(chain_obj: bpy.types.Object, vert_side: list[str]):
    vg_l = chain_obj.vertex_groups.new(name="antler_l")
    vg_r = chain_obj.vertex_groups.new(name="antler_r")
    l_idx = [i for i, s in enumerate(vert_side) if s == "antler_l"]
    r_idx = [i for i, s in enumerate(vert_side) if s == "antler_r"]
    if l_idx:
        vg_l.add(l_idx, 1.0, "REPLACE")
    if r_idx:
        vg_r.add(r_idx, 1.0, "REPLACE")


def export_fbx_lods(arm_obj: bpy.types.Object, sk_obj: bpy.types.Object) -> list[dict]:
    results = []
    lod_specs = [
        (0, 1.00, EXPORT_DIR / "SK_AshenHornbearer_LOD0.fbx"),
        (1, 0.52, EXPORT_DIR / "SK_AshenHornbearer_LOD1.fbx"),
        (2, 0.26, EXPORT_DIR / "SK_AshenHornbearer_LOD2.fbx"),
    ]
    fol_mat_idx = -1
    for mi, mat in enumerate(sk_obj.data.materials):
        if mat and "Foliage" in mat.name:
            fol_mat_idx = mi
            break

    for lod_idx, ratio, out_fbx in lod_specs:
        if lod_idx == 0:
            target = sk_obj
        else:
            target = sk_obj.copy()
            target.data = sk_obj.data.copy()
            target.name = f"SK_AshenHornbearer_LOD{lod_idx}"
            bpy.context.scene.collection.objects.link(target)

            # Clean whole-sprig LOD thinning on R12 dorsal foliage (NEVER mangle scanned oak leaf cards!)
            if "is_foliage_part" in target.data.attributes and "foliage_lod_tier" in target.data.attributes:
                drop_ge = 2 if lod_idx == 1 else 1
                bm_l = bmesh.new()
                bm_l.from_mesh(target.data)
                p_lay = bm_l.faces.layers.int.get("is_foliage_part")
                t_lay = bm_l.faces.layers.int.get("foliage_lod_tier")
                if p_lay is not None and t_lay is not None:
                    drop_fs = [f for f in bm_l.faces if f[p_lay] == 1 and f[t_lay] >= drop_ge]
                    if drop_fs:
                        bmesh.ops.delete(bm_l, geom=drop_fs, context="FACES")
                        loose = [v for v in bm_l.verts if not v.link_faces]
                        if loose:
                            bmesh.ops.delete(bm_l, geom=loose, context="VERTS")
                bm_l.to_mesh(target.data)
                bm_l.free()
                target.data.update()

            # Protect ALL surviving oak leaf cards & fine bark micro-twigs from Decimate edge-collapse!
            non_fol_vg = None
            if "is_foliage_part" in target.data.attributes:
                fol_vs = set()
                p_attr = target.data.attributes["is_foliage_part"].data
                for pi, p in enumerate(target.data.polygons):
                    if p_attr[pi].value == 1:
                        fol_vs.update(p.vertices)
                non_fol_idx = [vi for vi in range(len(target.data.vertices)) if vi not in fol_vs]
                non_fol_vg = target.vertex_groups.new(name="__decimate_non_foliage")
                if non_fol_idx:
                    non_fol_vg.add(non_fol_idx, 1.0, "REPLACE")

            dec = target.modifiers.new("DecimateLOD", "DECIMATE")
            dec.decimate_type = "COLLAPSE"
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            dec.delimit = {"MATERIAL", "UV"}
            if non_fol_vg is not None:
                dec.vertex_group = non_fol_vg.name
            bpy.context.view_layer.objects.active = target
            bpy.ops.object.modifier_move_to_index(modifier="DecimateLOD", index=0)
            bpy.ops.object.modifier_apply(modifier="DecimateLOD")
            if non_fol_vg is not None and "__decimate_non_foliage" in target.vertex_groups:
                target.vertex_groups.remove(target.vertex_groups["__decimate_non_foliage"])

        tris = sum(len(p.vertices) - 2 for p in target.data.polygons)
        fol_tris = sum(len(p.vertices) - 2 for p in target.data.polygons if p.material_index == fol_mat_idx) if fol_mat_idx >= 0 else 0
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        target.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_tspace=True,
            bake_anim=False,
            add_leaf_bones=False,
            armature_nodetype="NULL",
            colors_type="LINEAR",
        )
        results.append({"lod": lod_idx, "ratio": ratio, "tris": tris, "foliage_tris": fol_tris, "verts": len(target.data.vertices), "fbx": str(out_fbx)})
        print(f"[Export] LOD{lod_idx}: {tris:,} tris (foliage={fol_tris:,}), {len(target.data.vertices):,} verts -> {out_fbx.name}", flush=True)
        if lod_idx > 0:
            me_tmp = target.data
            bpy.data.objects.remove(target, do_unlink=True)
            bpy.data.meshes.remove(me_tmp)
    return results


def render_qa_views(arm_obj: bpy.types.Object, sk_obj: bpy.types.Object):
    """Well-lit Cycles OptiX studio renders of rest pose, macro ribbons/chains, and clean anatomical stress poses."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
    except Exception:
        scene.cycles.device = "CPU"

    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 896
    scene.render.resolution_y = 896
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.20, 0.21, 0.24, 1.0)
    bg.inputs[1].default_value = 1.15

    # In scale_length=0.01, physical distance is cm * 0.01 = meters, but Blender light energy uses 1/(BU^2) if not scaled!
    # Wait: Cycles uses scene units -> at 450 BU with scale_length=0.01, distance=4.5 m, so 3500W studio softbox gives clean bright exposure!
    def add_area(name, loc, target, energy, sz, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = sz
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    center = Vector((0.0, -15.0, 140.0))
    add_area("Key",  (280, -340, 320), center, 4200.0, 200.0, (1.0, 0.96, 0.90))
    add_area("Fill", (-280, -240, 175), center, 1800.0, 240.0, (0.85, 0.92, 1.0))
    add_area("Rim",  (0,    340, 290), center, 2800.0, 180.0, (1.0, 0.92, 0.84))

    bpy.ops.mesh.primitive_plane_add(size=1200.0, location=(0.0, 0.0, 0.0))
    plane = bpy.context.active_object
    pmat = bpy.data.materials.new("QAFloor")
    pmat.use_nodes = True
    pmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.20, 0.21, 0.23, 1.0)
    pmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    plane.data.materials.append(pmat)

    cam_data = bpy.data.cameras.new("QACam")
    cam_data.clip_start = 1.0
    cam_data.clip_end = 10000.0
    cam = bpy.data.objects.new("QACam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def shoot(filename: str, eye, target, lens=52):
        cam.data.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REVIEW_DIR / filename)
        bpy.ops.render.render(write_still=True)

    shoot("QA01_Rebuilt_Front.png",        (0, -470, 155), (0, -20, 140), 52)
    shoot("QA02_Rebuilt_ThreeQuarter.png", (330, -370, 185), (0, -10, 138), 50)
    shoot("QA03_Rebuilt_Side.png",         (470, -10, 145), (0, -10, 138), 52)
    shoot("QA04_Antlers_Ribbons_Macro.png", (0, -315, 200), (0, -75, 190), 55)
    shoot("QA05_LeftRibbon_Closeup.png",   (82, -205, 182), (68, -76, 174), 60)
    shoot("QA08_Cleaned_Back_Tail.png",    (-310, 355, 245), (0, 20, 135), 46)
    shoot("QA09_Dorsal_Foliage_Closeup.png", (195, 135, 275), (0, 5, 172), 54)

    # Rig Stress Test using world-space axis helper so neck lowers gracefully & turns 32 deg!
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"

    def set_world_rot(bname: str, pitch_down_deg: float, yaw_left_deg: float, roll_deg: float = 0.0):
        """Apply intuitive stag rotation: pitch_down > 0 lowers head / swings limb backward, yaw_left > 0 turns left."""
        pb = arm_obj.pose.bones.get(bname)
        if not pb:
            return
        # World rotation: pitch around +X (positive rotates -Y forward downward toward -Z!), yaw around +Z, roll around -Y
        q_w = Euler((math.radians(pitch_down_deg), math.radians(-roll_deg), math.radians(yaw_left_deg)), "XYZ").to_quaternion()
        # Convert world delta rotation into bone rest-local space!
        b_rot = pb.bone.matrix_local.to_quaternion()
        pb.rotation_quaternion = b_rot.inverted() @ q_w @ b_rot

    # Noble stag bow + turn head left + lift front-left hoof + stride hind-right + wind-swept ribbons!
    set_world_rot("spine_02", +4.0,  +4.0)
    set_world_rot("spine_03", +5.0,  +5.0)
    set_world_rot("chest",    +5.0,  +6.0)
    set_world_rot("neck_01",  +14.0, +10.0)
    set_world_rot("neck_02",  +14.0, +12.0)
    set_world_rot("head",     +10.0, +12.0)

    # Front-left noble prance (negative pitch around +X lifts limb forward/up!)
    set_world_rot("front_scapula_l", -14.0, 0.0)
    set_world_rot("front_upper_l",   -28.0, 0.0)
    set_world_rot("front_forearm_l", +58.0, 0.0)
    set_world_rot("front_cannon_l",  +32.0, 0.0)
    set_world_rot("front_hoof_l",    +18.0, 0.0)

    # Hind-right stride forward
    set_world_rot("hind_thigh_r",  -24.0, 0.0)
    set_world_rot("hind_shin_r",   +32.0, 0.0)
    set_world_rot("hind_cannon_r", -18.0, 0.0)

    # Tail & chest medallion & vines natural follow
    set_world_rot("tail_01", +16.0, -14.0)
    set_world_rot("tail_02", +14.0, -10.0)
    set_world_rot("chest_medallion_01", -10.0, +6.0)
    set_world_rot("vine_flank_l_01", +12.0, 0.0, +10.0)

    # Wind blowing backward (+Y) & slightly right across all 6 antler red ribbons!
    for ch in ("ribbon_l_outer_a", "ribbon_l_outer_b", "ribbon_l_inner",
               "ribbon_r_outer_a", "ribbon_r_outer_b", "ribbon_r_inner"):
        phase = 0.7 if "_b" in ch else (1.4 if "inner" in ch else 0.0)
        for seg in range(1, 6):
            # Counter-pitch to stay flowing backward in wind while head bows forward!
            p_deg = -16.0 - 8.0 * math.sin(seg * 0.85 + phase)
            r_deg = 9.0 * math.cos(seg * 0.75 + phase)
            set_world_rot(f"{ch}_{seg:02d}", p_deg, 0.0, r_deg)

    bpy.context.view_layer.update()
    shoot("QA06_RigStress_ThreeQuarter.png", (330, -370, 185), (0, -20, 138), 50)
    shoot("QA07_RigStress_Side.png",         (460, -20, 150), (0, -20, 135), 52)

    for pb in arm_obj.pose.bones:
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")


def main():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = FPS

    bpy.ops.import_scene.gltf(filepath=str(SRC_GLB))
    for bad in ("Icosphere", "SmartRigArmature"):
        if bad in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[bad], do_unlink=True)

    scene.unit_settings.scale_length = 0.01
    body_obj = bpy.data.objects["output_unwrapped"]
    body_obj.name = "SK_AshenHornbearer_Body"

    tex_body    = extract_body_textures()
    tex_ribbon  = generate_ribbon_pbr_textures()
    tex_chain   = generate_chain_pbr_textures()
    if not (CANOPY_OAK_BC.exists() and CANOPY_OAK_N.exists()):
        raise FileNotFoundError(f"Missing Codex CanopyRestR2 oak textures: {CANOPY_OAK_BC} / {CANOPY_OAK_N}")
    tex_foliage = {
        "foliage_donor_bc": str(CANOPY_OAK_BC),
        "foliage_donor_n": str(CANOPY_OAK_N),
        "foliage_ue_bc": "/Game/Dungeons/HedgeMaze/CanopyRestR2/T_CR2_Oak_BC",
        "foliage_ue_n": "/Game/Dungeons/HedgeMaze/CanopyRestR2/T_CR2_Oak_N",
    }

    cx_raw, min_z_raw, clean_stats, antler_anchors = clean_body_mesh_and_scale(body_obj)
    print(f"[Body] Cleaned & scaled: {json.dumps(clean_stats)}", flush=True)

    mat_body    = make_blender_pbr_mat("M_AshenHornbearer_Body",    tex_body["body_bc"],     tex_body["body_orm"],     tex_body["body_n"],     two_sided=False)
    mat_ribbon  = make_blender_pbr_mat("M_AshenHornbearer_Ribbon",  tex_ribbon["ribbon_bc"], tex_ribbon["ribbon_orm"], tex_ribbon["ribbon_n"], two_sided=True)
    mat_chain   = make_blender_pbr_mat("M_AshenHornbearer_Chain",   tex_chain["chain_bc"],   tex_chain["chain_orm"],   tex_chain["chain_n"],   two_sided=False)
    mat_foliage = make_canopy_oak_blender_mat("M_AshenHornbearer_Foliage", str(CANOPY_OAK_BC), str(CANOPY_OAK_N))

    body_obj.data.materials.clear()
    body_obj.data.materials.append(mat_body)

    ribbon_obj, ribbon_info = build_ribbon_geometry(cx_raw, min_z_raw, antler_anchors, mat_ribbon)
    chain_obj, chain_sides  = build_antler_chains_geometry(cx_raw, min_z_raw, antler_anchors, mat_chain)
    tail_obj, tail_vt       = build_sculpted_tail_geometry(tuple(clean_stats["mane_uv"]), mat_body)
    med_obj, med_stats      = extract_solid_chest_medallion(body_obj, tuple(clean_stats["mane_uv"]), mat_body)
    print(f"[Rebuilt] Ribbons={len(ribbon_obj.data.polygons)}f, Chains={len(chain_obj.data.polygons)}f, SolidTail={len(tail_obj.data.polygons)}f, SolidMedallion={json.dumps(med_stats)}", flush=True)

    arm_obj, bone_rest = build_skeleton(cx_raw, min_z_raw, ribbon_info["joints"])
    print(f"[Rig] Built {len(arm_obj.data.bones)} semantic bones", flush=True)

    body_w_stats = compute_clean_body_weights(body_obj, arm_obj)
    core_obj, core_stats = build_internal_body_seal_core(body_obj, arm_obj, tuple(clean_stats["mane_uv"]), mat_body)
    foliage_obj, foliage_stats = build_dorsal_foliage_geometry(body_obj, arm_obj, tuple(clean_stats["dorsal_bark_uv"]), mat_body, mat_foliage)
    assign_tail_weights(tail_obj, tail_vt)
    assign_ribbon_weights(ribbon_obj, ribbon_info["vert_meta"])
    assign_chain_weights(chain_obj, chain_sides)
    print(f"[SealCore] {json.dumps(core_stats)}", flush=True)
    print(f"[DorsalFoliage] {json.dumps(foliage_stats)}", flush=True)
    print(f"[Weights] {json.dumps(body_w_stats)}", flush=True)
    assert body_w_stats["antler_chest_leak_verts"] == 0, "Antler chest leak must be 0!"
    assert body_w_stats["snout_drape_leak_verts"] == 0, "Snout drape leak must be 0!"

    # Ensure deterministic pure-linear FLOAT_COLOR `Col` (0.5, 0.5, 0.5, 0.0 -> zero wind) on non-foliage parts!
    for static_obj in (body_obj, core_obj, med_obj, tail_obj, ribbon_obj, chain_obj):
        me_s = static_obj.data
        if "Col" not in me_s.color_attributes:
            ca = me_s.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
            n_c = len(me_s.loops)
            vals = np.full((n_c, 4), 0.5, dtype=np.float32)
            vals[:, 3] = 0.0
            ca.data.foreach_set("color", vals.ravel())

    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    core_obj.select_set(True)
    med_obj.select_set(True)
    tail_obj.select_set(True)
    ribbon_obj.select_set(True)
    chain_obj.select_set(True)
    foliage_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()

    sk_obj = body_obj
    sk_obj.name = "SK_AshenHornbearer"
    sk_obj.data.name = "SK_AshenHornbearer_Mesh"
    sk_obj.parent = arm_obj
    arm_mod = sk_obj.modifiers.new("Armature", "ARMATURE")
    arm_mod.object = arm_obj

    pts_final = np.array([v.co[:] for v in sk_obj.data.vertices], dtype=np.float64)
    fmin = pts_final.min(axis=0)
    fmax = pts_final.max(axis=0)

    master_blend = MASTER_DIR / "SK_AshenHornbearer_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    print(f"[Saved] Master blend -> {master_blend}", flush=True)

    lods = export_fbx_lods(arm_obj, sk_obj)

    manifest = {
        "monster": "AshenHornbearer",
        "display_name": "烬角圣鹿",
        "rank": "Lord",
        "version": "R12_CanopyOakFoliage",
        "scale_cm": SCALE_CM,
        "master_blend": str(master_blend),
        "textures": {**tex_body, **tex_ribbon, **tex_chain, **tex_foliage},
        "clean_stats": clean_stats,
        "medallion_stats": med_stats,
        "seal_core_stats": core_stats,
        "foliage_stats": foliage_stats,
        "weight_stats": body_w_stats,
        "bone_count": len(arm_obj.data.bones),
        "bone_rest": bone_rest,
        "final_bbox_cm": {"min": [round(float(x), 2) for x in fmin], "max": [round(float(x), 2) for x in fmax]},
        "lods": lods,
        "elapsed_s": round(time.time() - t0, 2),
    }
    (PROD_DIR / "step1_mesh_rig_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    render_qa_views(arm_obj, sk_obj)
    print(f"[DONE] STEP1_R2_ASHEN_HORNBEARER=PASS elapsed={time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
