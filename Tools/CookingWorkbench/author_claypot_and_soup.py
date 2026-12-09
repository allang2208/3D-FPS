"""Blender 5.1 AAA Photorealistic Authoring — Traditional Clay Casserole Pot (砂锅),
Vented Clay Lid (砂锅盖), Upgraded Stew Veggie Chunk, and 2K Heightmap Vegetable Meat Soup (蔬菜肉汤).

Strictly enforces FPSGAME Prop Color & Contrast Standard (Docs/Art/prop-color-contrast-standard.md):
  - Physical linear-light albedo calibration (calibrate_fpsgame_pbr_albedo: LinLuma_P50 0.08..0.28, P98_V <= 0.84)
  - Wide roughness contrast (glossy iron-brown kiln glaze R=0.22..0.34 vs raw sandy fire-clay R=0.80..0.92, dR >= 0.50)
  - AgX - Base Contrast studio renders (zero oversaturation mismatch between 512px inventory icon & UE 5.8 scene)
  - 3 explicit watertight LODs per mesh exported to F:/FPSGAMEData/ArtProduction/SourceAssets/.../Export/
  - Multi-angle QA review contact sheet saved to F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207/ClayPotAndSoup_QA.png
"""
from __future__ import annotations

import json
import math
import random
import shutil
import sys
from pathlib import Path

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

IS_TEX_ONLY = ("--gen-textures" in sys.argv)
IS_SHEET_ONLY = ("--compose-sheet" in sys.argv)

if IS_TEX_ONLY or IS_SHEET_ONLY:
    from PIL import Image, ImageDraw
else:
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Vector

import author_aaa_seasonings_and_dish as base_art
import author_egg_and_tomato_eggs as egg_art
import author_heightmap_dishes as hm_art

REPO_ROOT = base_art.REPO_ROOT
SRC_ROOT = base_art.SRC_ROOT
TEX_DIR = SRC_ROOT / "ClayPotAndSoup"
EXPORT_DIR = base_art.EXPORT_DIR
ICON_SRC_DIR = base_art.ICON_SRC_DIR
ICON_GAME_DIR = base_art.ICON_GAME_DIR
REVIEW_DIR = base_art.REVIEW_DIR
QA_TMP = REVIEW_DIR / "_tmp_claypot_qa"

for d in (TEX_DIR, EXPORT_DIR, ICON_SRC_DIR, ICON_GAME_DIR, REVIEW_DIR, QA_TMP):
    d.mkdir(parents=True, exist_ok=True)

SOUP_BASIN_R_CM = 10.20  # Deep stoneware soup bowl inner broth radius


# ---------------------------------------------------------------------------
# 1A. 2K PBR Atlas — Traditional Rustic Clay Casserole Pot + Vented Lid + Stew Veg
# ---------------------------------------------------------------------------
def generate_clay_pot_atlas() -> tuple[Path, Path, Path]:
    """2048x2048 2x2 PBR atlas for SM_CookingClayPot, SM_CookingClayPotLid & SM_CookingPiece_Veggie:
      TL (U 0.0..0.5, V 0.5..1.0): Clay Casserole Body (vertical V: top=glossy dark iron-espresso kiln glaze
          w/ hand-thrown wheel ribs & subtle metallic kiln speckles; lower 48%=coarse unglazed sandy fire-clay
          terracotta with natural hearth soot darkening along bottom fire-ring!)
      TR (U 0.5..1.0, V 0.5..1.0): Domed Clay Lid (radial-mapped dark glossy chestnut-espresso kiln glaze w/
          subtle olive-amber kiln ash pooling toward center knob + unglazed sandy clay flange rim!)
      BL (U 0.0..0.5, V 0.0..0.5): Hearty Soup Tureen Ceramic Body (warm speckled oatmeal-ash stoneware w/
          dark hand-brushed iron-brown banded rim & rustic toasted clay foot!)
      BR (U 0.5..1.0, V 0.0..0.5): Braised Stew Root Veg (left: braised terracotta carrot chunk; right: golden stewed potato!)
    """
    S, Q = 2048, 1024
    bc = np.zeros((S, S, 3), dtype=np.float32)
    hmap = np.full((S, S), 0.5, dtype=np.float32)
    ao = np.ones((S, S), dtype=np.float32)
    rough = np.full((S, S), 0.5, dtype=np.float32)
    metal = np.zeros((S, S), dtype=np.float32)

    yy = np.linspace(0.0, 1.0, Q, dtype=np.float32)[:, None]  # 0=top rim, 1=bottom base
    xx = np.linspace(0.0, 1.0, Q, dtype=np.float32)[None, :]

    # --- TL: TRADITIONAL CHINESE / MEDIEVAL CLAY CASSEROLE BODY (SANDY FIRE-CLAY + DARK KILN GLAZE) ---
    n1 = base_art._fbm(Q, Q, 6, 8, seed=5101)
    n2 = base_art._fbm(Q, Q, 5, 36, seed=5102)
    sand = base_art._fbm(Q, Q, 3, 140, seed=5103)
    wheel = 0.5 + 0.5 * np.sin(yy * math.tau * 22.0 + n1 * 1.4)

    # Organic hand-dipped glaze boundary around mid-belly (yy ~ 0.52 with natural kiln wave!)
    glaze_edge = 0.52 + 0.035 * np.sin(xx * math.tau * 5.0 + 0.6) + (n1 - 0.5) * 0.055
    is_glaze = np.clip((glaze_edge - yy) * 28.0, 0.0, 1.0)
    drip_bead = np.exp(-((yy - glaze_edge) / 0.022) ** 2)

    # Upper glossy dark iron-chestnut / espresso stoneware glaze (with subtle warm chestnut sheen on shoulder)
    shld = np.exp(-((yy - 0.24) / 0.18) ** 2)
    glaze_col = np.stack([
        0.18 + 0.11 * shld + 0.06 * n1 - 0.03 * n2,
        0.11 + 0.065 * shld + 0.04 * n1 - 0.02 * n2,
        0.072 + 0.035 * shld + 0.025 * n1,
    ], axis=-1)
    # Subtle warm amber-brown rim & glaze pooling highlight
    rim_warm = np.exp(-(yy / 0.045) ** 2) * 0.55
    glaze_col = glaze_col * (1.0 - rim_warm[..., None]) + np.array([0.34, 0.21, 0.12], dtype=np.float32) * rim_warm[..., None]
    glaze_col *= (1.0 - 0.22 * drip_bead[..., None])

    # Lower unglazed coarse sandy fire-clay (iconic rustic砂锅 bottom!) + hearth fire soot near very base
    soot = np.clip((yy - 0.78 + (n1 - 0.5) * 0.08) * 5.2, 0.0, 1.0)
    speck = (sand > 0.76).astype(np.float32)
    clay_col = np.stack([
        0.44 + 0.08 * n1 - 0.05 * n2 - 0.10 * speck,
        0.31 + 0.06 * n1 - 0.04 * n2 - 0.08 * speck,
        0.22 + 0.04 * n1 - 0.03 * n2 - 0.06 * speck,
    ], axis=-1)
    soot_col = np.stack([0.11 + 0.04 * n2, 0.095 + 0.035 * n2, 0.085 + 0.03 * n2], axis=-1)
    clay_col = clay_col * (1.0 - soot[..., None] * 0.78) + soot_col * (soot[..., None] * 0.78)

    tl_col = clay_col * (1.0 - is_glaze[..., None]) + glaze_col * is_glaze[..., None]
    tl_col, st_tl = hm_art.calibrate_fpsgame_pbr_albedo(tl_col, luma_scale=0.88, lin_sat=0.86, v_cap=0.68, v_floor=0.055)
    tl_ht = (
        (0.54 + 0.12 * (wheel - 0.5) + 0.06 * (n2 - 0.5) + 0.08 * drip_bead) * is_glaze
        + (0.46 + 0.10 * (wheel - 0.5) + 0.22 * (sand - 0.5) - 0.12 * speck) * (1.0 - is_glaze)
    )
    # Huge realistic roughness contrast: glossy kiln glaze (0.24..0.34) vs sandy coarse clay (0.82..0.93)!
    tl_rg = (0.24 + 0.10 * n2) * is_glaze + (0.82 + 0.10 * sand) * (1.0 - is_glaze)
    tl_ao = 0.94 - 0.10 * (1.0 - is_glaze) * (1.0 - sand) - 0.08 * soot
    bc[0:Q, 0:Q] = tl_col
    hmap[0:Q, 0:Q] = np.clip(tl_ht, 0, 1)
    ao[0:Q, 0:Q] = np.clip(tl_ao, 0.5, 1.0)
    rough[0:Q, 0:Q] = np.clip(tl_rg, 0.18, 0.96)

    # --- TR: DOMED CLAY LID (RADIAL KILN GLAZE + SUBTLE ASH RING + SANDY RIM FLANGE) ---
    dx, dy = xx - 0.5, yy - 0.5
    rad = np.sqrt(dx * dx + dy * dy) * 2.0
    nl1 = base_art._fbm(Q, Q, 6, 10, seed=5201)
    nl2 = base_art._fbm(Q, Q, 5, 40, seed=5202)
    l_ring = 0.5 + 0.5 * np.sin(rad * math.tau * 18.0 + nl1 * 1.1)
    l_rim = np.clip((rad - 0.88 + (nl1 - 0.5) * 0.03) * 24.0, 0.0, 1.0)
    ash_band = np.exp(-((rad - 0.48) / 0.16) ** 2) * 0.45

    lid_glaze = np.stack([
        0.20 + 0.12 * ash_band + 0.06 * nl1 - 0.03 * nl2,
        0.12 + 0.08 * ash_band + 0.04 * nl1 - 0.02 * nl2,
        0.075 + 0.045 * ash_band + 0.025 * nl1,
    ], axis=-1)
    lid_clay = np.stack([0.40 + 0.07 * nl2, 0.28 + 0.05 * nl2, 0.19 + 0.04 * nl2], axis=-1)
    tr_col = lid_glaze * (1.0 - l_rim[..., None]) + lid_clay * l_rim[..., None]
    tr_col, st_tr = hm_art.calibrate_fpsgame_pbr_albedo(tr_col, luma_scale=0.90, lin_sat=0.86, v_cap=0.68, v_floor=0.06)
    bc[0:Q, Q:S] = tr_col
    hmap[0:Q, Q:S] = np.clip(0.5 + 0.12 * (l_ring - 0.5) + 0.08 * (nl2 - 0.5), 0, 1)
    ao[0:Q, Q:S] = np.clip(0.95 - 0.08 * l_rim - 0.05 * (1.0 - l_ring), 0.5, 1.0)
    rough[0:Q, Q:S] = np.clip((0.24 + 0.10 * nl2) * (1.0 - l_rim) + 0.84 * l_rim, 0.18, 0.95)

    # --- BL: RUSTIC STONEWARE SOUP TUREEN / SERVING BOWL ---
    nb1 = base_art._fbm(Q, Q, 6, 10, seed=5301)
    nb2 = base_art._fbm(Q, Q, 5, 42, seed=5302)
    b_sp = (base_art._fbm(Q, Q, 3, 96, seed=5303) > 0.78).astype(np.float32)
    b_ring = 0.5 + 0.5 * np.sin(yy * math.tau * 24.0 + nb1 * 1.1)
    b_rim = np.exp(-(yy / 0.08) ** 2) * 0.80
    b_band = np.exp(-((yy - 0.28 + (nb1 - 0.5) * 0.03) / 0.045) ** 2) * 0.65
    b_foot = np.clip((yy - 0.82 + (nb1 - 0.5) * 0.03) * 24.0, 0.0, 1.0)

    bl_col = np.stack([
        0.58 + 0.07 * nb1 - 0.04 * nb2 - 0.18 * b_sp,
        0.54 + 0.07 * nb1 - 0.04 * nb2 - 0.16 * b_sp,
        0.46 + 0.06 * nb1 - 0.04 * nb2 - 0.14 * b_sp,
    ], axis=-1)
    iron_accent = np.array([0.26, 0.14, 0.08], dtype=np.float32)
    bl_col = bl_col * (1.0 - np.clip(b_rim + b_band * 0.75, 0, 1)[..., None]) + iron_accent * np.clip(b_rim + b_band * 0.75, 0, 1)[..., None]
    foot_c = np.stack([0.36 + 0.06 * nb2, 0.26 + 0.05 * nb2, 0.18 + 0.04 * nb2], axis=-1)
    bl_col = bl_col * (1.0 - b_foot[..., None]) + foot_c * b_foot[..., None]
    bl_col, st_bl = hm_art.calibrate_fpsgame_pbr_albedo(bl_col, luma_scale=0.88, lin_sat=0.84, v_cap=0.72, v_floor=0.06)
    bc[Q:S, 0:Q] = bl_col
    hmap[Q:S, 0:Q] = np.clip(0.5 + 0.10 * (b_ring - 0.5) + 0.07 * (nb2 - 0.5) - 0.08 * b_sp, 0, 1)
    ao[Q:S, 0:Q] = np.clip(0.95 - 0.10 * b_foot, 0.5, 1.0)
    rough[Q:S, 0:Q] = np.clip((0.26 + 0.11 * nb2) * (1.0 - b_foot) + 0.84 * b_foot, 0.18, 0.95)

    # --- BR: BRAISED STEW VEGETABLES (LEFT=CARROT CHUNK, RIGHT=GOLDEN STEWED POTATO) ---
    nv1 = base_art._fbm(Q, Q, 5, 14, seed=5401)
    nv2 = base_art._fbm(Q, Q, 4, 48, seed=5402)
    is_pot = (xx >= 0.5).astype(np.float32)
    car_ring = 0.5 + 0.5 * np.sin((yy * 20.0 + nv1 * 2.4) * math.tau)
    car_c = np.stack([
        0.72 + 0.09 * nv1 + 0.05 * car_ring,
        0.31 + 0.08 * nv1 + 0.04 * car_ring,
        0.09 + 0.03 * nv2,
    ], axis=-1)
    pot_c = np.stack([
        0.78 + 0.07 * nv1 - 0.05 * nv2,
        0.65 + 0.07 * nv1 - 0.05 * nv2,
        0.36 + 0.06 * nv1 - 0.04 * nv2,
    ], axis=-1)
    br_col = car_c * (1.0 - is_pot[..., None]) + pot_c * is_pot[..., None]
    br_col, st_br = hm_art.calibrate_fpsgame_pbr_albedo(br_col, luma_scale=0.72, lin_sat=0.88, v_cap=0.76, v_floor=0.07)
    bc[Q:S, Q:S] = br_col
    hmap[Q:S, Q:S] = np.clip(0.5 + 0.16 * (nv2 - 0.5) + 0.10 * (car_ring - 0.5) * (1.0 - is_pot), 0, 1)
    ao[Q:S, Q:S] = np.clip(0.88 + 0.12 * nv1, 0.6, 1.0)
    rough[Q:S, Q:S] = np.clip(0.38 + 0.10 * nv2 + 0.06 * is_pot, 0.30, 0.58)

    bc_p = TEX_DIR / "T_Cook_ClayPot_BC.png"
    n_p = TEX_DIR / "T_Cook_ClayPot_N.png"
    orm_p = TEX_DIR / "T_Cook_ClayPot_ORM.png"
    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(bc_p)
    Image.fromarray(base_art._height_to_dx_normal(hmap, strength=3.8), mode="RGB").save(n_p)
    orm = np.stack([ao, rough, metal], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(orm_p)
    print(f"CLAY_POT_ATLAS_OK: pot={st_tl}, lid={st_tr}, bowl={st_bl}, veg={st_br}")
    return bc_p, n_p, orm_p


# ---------------------------------------------------------------------------
# 1B. 2K Heightmap Synthesis — 蔬菜肉汤 (Vegetable Meat Soup in Stoneware Tureen!)
# ---------------------------------------------------------------------------
def generate_vegetable_meat_soup_heightmap() -> dict[str, Path]:
    """2048x2048 physical relief heightmap for 蔬菜肉汤 (SM_Dish_VegetableMeatSoup):
      - Layer 0: Rich golden-amber slow-simmered savory meat-bone broth sea w/ floating golden fat/oil beads!
      - Layer 1: Chunky braised beef/meat stew cubes (caramelized mahogany-brown seared crust + tender fibers)
      - Layer 2: Softened stewed terracotta carrot rounds & creamy golden-ochre stewed potato chunks
      - Layer 3: Subtle half-submerged ruby stewed tomato & garden herb accents + linear-light FPSGAME calibration!
    """
    S = 2048
    lin = np.linspace(-SOUP_BASIN_R_CM, SOUP_BASIN_R_CM, S, dtype=np.float32)
    X, Y = np.meshgrid(lin, -lin)
    R = np.sqrt(X * X + Y * Y)
    R_norm = R / SOUP_BASIN_R_CM

    wx = (base_art._fbm(S, S, 5, 10, seed=6101) - 0.5) * 2.0
    wy = (base_art._fbm(S, S, 5, 10, seed=6102) - 0.5) * 2.0
    n_med = base_art._fbm(S, S, 5, 22, seed=6103)
    n_fine = base_art._fbm(S, S, 4, 72, seed=6104)
    n_micro = base_art._fbm(S, S, 3, 190, seed=6105)
    meat_ridge = hm_art._ridged_fbm(S, S, 5, 18, seed=6106)
    meat_fine = hm_art._ridged_fbm(S, S, 4, 56, seed=6107)
    oil_drops = hm_art._scatter_oil_droplets(X, Y, seed=6199, count=115)

    # Layer 0: Rich steaming golden-brown savory beef-bone soup broth (gentle meniscus -> zero harsh white glare ring!)
    meniscus = 0.045 * np.clip((R_norm - 0.91) / 0.09, 0.0, 1.0) ** 2.0
    H_broth = 4.78 + 0.05 * np.clip(1.0 - R_norm * 1.05, 0.0, 1.0) + meniscus + 0.03 * (n_med - 0.5) + 0.025 * oil_drops

    # Subtle submerged base so golden savory soup visibly winds BETWEEN individual hand-cut chunks!
    r_warp = np.sqrt((X + 0.15 + wx * 0.9) ** 2 + (Y - 0.10 + wy * 0.9) ** 2)
    mound = 0.42 * np.clip(1.0 - (r_warp / 9.2) ** 2.0, 0.0, 1.0) ** 1.2

    def _add_cut_chunk(H_acc, cx, cy, rx, ry, deg, amp, p_box=2.7, warp_amt=0.45, k_blend=0.08):
        """Hand-cut superellipse stew chunk (distinct faceted knife-cut corners, never round pebbles!)."""
        ang = math.radians(deg)
        dx = (X - cx) + wx * warp_amt
        dy = (Y - cy) + wy * warp_amt
        ca, sa = math.cos(ang), math.sin(ang)
        lx = (dx * ca + dy * sa) / max(rx, 0.1)
        ly = (-dx * sa + dy * ca) / max(ry, 0.1)
        d_box = np.power(np.abs(lx), p_box) + np.power(np.abs(ly), p_box)
        blob = amp * np.power(np.clip(1.0 - d_box, 0.0, 1.0), 0.44)
        return hm_art._soft_max(H_acc, blob, k_blend), blob, ly, d_box

    # Layer 1: 7 Generous Hand-Cut Braised Large-Steak Stew Cubes (bold chunky cuts with soup channels between them!)
    H_meat_local = np.zeros((S, S), dtype=np.float32)
    meat_fat = np.zeros((S, S), dtype=np.float32)
    meat_chunks = [
        # (cx, cy, rx, ry, deg, amp)
        (-1.6,  1.6, 2.55, 1.90,  22, 2.30),
        ( 2.9,  1.4, 2.45, 1.85, -34, 2.18),
        (-0.5, -2.6, 2.65, 1.95,  12, 2.24),
        (-5.2, -1.2, 2.30, 1.70,  48, 1.92),
        ( 4.8, -2.4, 2.35, 1.72, -44, 1.90),
        ( 0.8,  5.3, 2.25, 1.65, -18, 1.86),
        (-4.4,  4.2, 2.15, 1.58,  38, 1.78),
    ]
    for cx, cy, rx, ry, deg, amp in meat_chunks:
        H_next, blob, ly, d_box = _add_cut_chunk(H_meat_local, cx, cy, rx, ry, deg, amp, p_box=2.8, warp_amt=0.42, k_blend=0.07)
        winner = (blob > H_meat_local).astype(np.float32)
        fat_b = np.clip((ly - 0.36 + (n_med - 0.5) * 0.24) * 4.5, 0.0, 1.0) * (d_box < 0.92).astype(np.float32)
        meat_fat = meat_fat * (1.0 - winner) + fat_b * winner
        H_meat_local = H_next
    H_meat = 3.72 + mound * 0.70 + H_meat_local * (0.86 + 0.20 * meat_ridge + 0.08 * (n_fine - 0.5))

    # Layer 2A: 7 Thick Knife-Cut Carrot Wedges/Medallions peeking organically across the soup bowl!
    H_car_local = np.zeros((S, S), dtype=np.float32)
    carrot_chunks = [
        ( 0.8, -0.1, 1.55, 1.32,  18, 2.24),
        (-3.6,  1.5, 1.62, 1.35, -28, 2.10),
        ( 4.4,  0.4, 1.52, 1.28,  42, 1.96),
        (-2.8, -4.6, 1.60, 1.32, -16, 1.94),
        ( 2.2, -4.5, 1.50, 1.25,  34, 1.92),
        (-1.4,  4.8, 1.55, 1.30, -40, 1.90),
        ( 5.6,  3.2, 1.48, 1.24,  24, 1.76),
    ]
    for cx, cy, rx, ry, deg, amp in carrot_chunks:
        H_car_local, _, _, _ = _add_cut_chunk(H_car_local, cx, cy, rx, ry, deg, amp, p_box=2.3, warp_amt=0.34, k_blend=0.07)
    H_car = 3.72 + mound * 0.65 + H_car_local * (0.90 + 0.12 * n_med)

    # Layer 2B: 7 Rustic Golden-Cream Stewed Potato Cubes with broth-soaked edges!
    H_pot_local = np.zeros((S, S), dtype=np.float32)
    potato_chunks = [
        ( 2.3,  3.5, 1.95, 1.52, -22, 2.18),
        (-3.0, -1.6, 2.02, 1.60,  34, 2.22),
        ( 2.6, -1.7, 1.90, 1.50, -46, 2.14),
        (-0.8,  2.8, 1.82, 1.45,  14, 2.12),
        (-5.6,  1.8, 1.80, 1.42, -32, 1.84),
        ( 0.1, -5.6, 1.88, 1.48,  26, 1.88),
        (-5.0, -4.2, 1.75, 1.38,  48, 1.78),
    ]
    for cx, cy, rx, ry, deg, amp in potato_chunks:
        H_pot_local, _, _, _ = _add_cut_chunk(H_pot_local, cx, cy, rx, ry, deg, amp, p_box=2.6, warp_amt=0.40, k_blend=0.08)
    H_pot = 3.72 + mound * 0.65 + H_pot_local * (0.88 + 0.14 * n_med + 0.06 * n_fine)

    # Height-competition fusion across Meat / Carrot / Potato / Golden Savory Broth!
    H_veg = hm_art._soft_max(H_car, H_pot, k=0.09)
    H_solids = hm_art._soft_max(H_meat, H_veg, k=0.10)
    H_total = hm_art._soft_max(H_broth, H_solids, k=0.08)

    w_solid = hm_art._sigmoid(H_solids - H_broth - 0.02, sharpness=11.0)
    w_broth = 1.0 - w_solid
    # Crisp chunk boundaries among Meat / Carrot / Potato where solids emerge!
    e_m = np.exp(np.clip((H_meat - H_solids) * 10.0, -18.0, 0.0))
    e_c = np.exp(np.clip((H_car - H_solids) * 10.0, -18.0, 0.0))
    e_p = np.exp(np.clip((H_pot - H_solids) * 10.0, -18.0, 0.0))
    esum = np.maximum(e_m + e_c + e_p, 1e-6)
    w_meat = (e_m / esum) * w_solid
    w_car = (e_c / esum) * w_solid
    w_pot = (e_p / esum) * w_solid

    # Heightfield Cavity AO
    h_b_mac = hm_art._blur2d(H_total, radius_px=22.0)
    h_b_mic = hm_art._blur2d(H_total, radius_px=5.0)
    cav_mac = np.clip((H_total - h_b_mac) * 0.68 + 0.64, 0.0, 1.0)
    cav_mic = np.clip((H_total - h_b_mic) * 1.50 + 0.70, 0.0, 1.0)
    ao = np.clip(0.48 + 0.30 * cav_mac + 0.24 * cav_mic, 0.44, 1.0)
    ao = ao * (1.0 - w_broth * 0.78) + 0.96 * (w_broth * 0.78)

    # --- Rich Slow-Simmered Tavern Soup Albedo (then calibrated in physical linear light!) ---
    # 1. Golden-amber savory meat-bone broth + warm translucent rim + sparkling circular golden oil beads!
    rim_h = np.clip((R_norm - 0.76) / 0.24, 0.0, 1.0) ** 1.3
    herb_speck = (base_art._fbm(S, S, 3, 150, seed=6111) > 0.85).astype(np.float32) * 0.65
    col_broth = np.stack([
        0.58 + 0.14 * rim_h + 0.18 * oil_drops - 0.18 * herb_speck,
        0.34 + 0.12 * rim_h + 0.15 * oil_drops + 0.06 * herb_speck,
        0.12 + 0.05 * rim_h + 0.05 * oil_drops - 0.04 * herb_speck,
    ], axis=-1)

    # 2. Chunky braised beef stew cubes (rich caramelized mahogany-chestnut + tender golden-ivory connective fat)
    sear = np.clip((meat_fine - 0.60) * 3.0, 0.0, 1.0)
    col_lean = np.stack([
        0.46 + 0.07 * n_med - 0.13 * sear + 0.04 * n_fine,
        0.25 + 0.05 * n_med - 0.08 * sear + 0.03 * n_fine,
        0.15 + 0.03 * n_med - 0.05 * sear,
    ], axis=-1)
    col_fat = np.stack([0.78 - 0.12 * sear, 0.63 - 0.13 * sear, 0.41 - 0.11 * sear], axis=-1)
    col_meat = col_lean * (1.0 - meat_fat[..., None]) + col_fat * meat_fat[..., None]

    # 3. Braised sweet terracotta carrot medallions (rich softened braised orange, slight pale core!)
    car_core = np.clip((n_med - 0.50) * 2.4, 0.0, 1.0) * 0.35
    col_car = np.stack([
        0.78 + 0.08 * car_core + 0.05 * n_fine,
        0.34 + 0.12 * car_core + 0.04 * n_fine,
        0.09 + 0.06 * car_core + 0.02 * n_fine,
    ], axis=-1)

    # 4. Fluffy golden-ochre stewed potato chunks (soaked gently in golden meat broth along edges!)
    pot_margin = np.clip((H_pot - H_broth) / 1.4, 0.0, 1.0)
    pot_soak = np.clip((0.55 - pot_margin) * 2.0, 0.0, 1.0)
    col_pot = np.stack([
        0.86 - 0.14 * pot_soak + 0.04 * n_fine,
        0.74 - 0.22 * pot_soak + 0.04 * n_fine,
        0.42 - 0.18 * pot_soak + 0.04 * n_fine,
    ], axis=-1)

    bc = (col_broth * w_broth[..., None]
          + col_meat * w_meat[..., None]
          + col_car * w_car[..., None]
          + col_pot * w_pot[..., None])
    # Warm savory broth glaze in solid crevices
    crev = np.clip(1.0 - cav_mic, 0.0, 1.0) * w_solid
    bc = bc * (1.0 - 0.24 * crev[..., None]) + np.array([0.38, 0.18, 0.06], dtype=np.float32) * (0.24 * crev[..., None])

    # Apply mandatory FPSGAME Physical Linear-Light Color & Contrast Calibration!
    bc, soup_stats = hm_art.calibrate_fpsgame_pbr_albedo(bc, luma_scale=0.74, lin_sat=0.90, v_cap=0.80, v_floor=0.055)

    # Satin Savory Broth & Braised Chunk Roughness (appetizing soft specular sheen, ZERO harsh studio glare ring!)
    rough = (
        (0.24 + 0.05 * n_fine - 0.07 * oil_drops) * w_broth
        + (0.30 + 0.14 * (1.0 - meat_fat) + 0.08 * sear) * w_meat
        + (0.26 + 0.08 * n_fine) * w_car
        + (0.34 + 0.14 * pot_margin + 0.06 * n_fine) * w_pot
    )
    rough = np.clip(rough, 0.16, 0.62)
    wet_mask = np.clip(
        (0.36 + 0.26 * oil_drops) * w_broth + 0.44 * w_meat + 0.48 * w_car + (0.34 - 0.12 * pot_margin) * w_pot,
        0.14, 0.72,
    )

    # Whiteout Multi-Scale DirectX Normal Map
    h_meso = (H_total - hm_art._blur2d(H_total, radius_px=10.0))
    n_meso = hm_art._height_to_dx_normal_vec(h_meso, strength=6.4)
    micro_h = (
        (0.05 * n_med + 0.05 * oil_drops) * w_broth
        + (0.24 * meat_fine + 0.14 * n_micro) * w_meat
        + (0.18 * n_fine + 0.12 * n_micro) * w_car
        + (0.22 * n_fine + 0.16 * n_micro) * w_pot
    )
    n_mic = hm_art._height_to_dx_normal_vec(micro_h, strength=4.6)
    n_final = hm_art._whiteout_blend_normal(n_meso, n_mic, w2=0.92)

    h_min, h_max = float(H_total.min()), float(H_total.max())
    h_norm = np.clip((H_total - h_min) / max(h_max - h_min, 1e-4), 0.0, 1.0)

    p_bc = TEX_DIR / "T_Dish_VegMeatSoup_BC.png"
    p_n = TEX_DIR / "T_Dish_VegMeatSoup_N.png"
    p_orm = TEX_DIR / "T_Dish_VegMeatSoup_ORM.png"
    p_h = TEX_DIR / "T_Dish_VegMeatSoup_HMask.png"
    p_npy = TEX_DIR / "veg_meat_soup_height_cm.npy"

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_bc)
    Image.fromarray(hm_art._norm_vec_to_u8(n_final), mode="RGB").save(p_n)
    orm = np.stack([ao, rough, np.zeros_like(ao)], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_orm)
    hmask = np.stack([h_norm, wet_mask, w_solid], axis=-1)
    Image.fromarray(np.clip(hmask * 255.0, 0, 255).astype(np.uint8), mode="RGB").resize((1024, 1024), Image.BICUBIC).save(p_h)
    np.save(p_npy, H_total.astype(np.float32))
    print(f"HM_VEG_MEAT_SOUP_OK: H=[{h_min:.2f}..{h_max:.2f}] cm, meat={float(w_meat.mean())*100:.1f}%, car={float(w_car.mean())*100:.1f}%, pot={float(w_pot.mean())*100:.1f}%, broth={float(w_broth.mean())*100:.1f}%, stats={soup_stats}")
    return {"bc": p_bc, "n": p_n, "orm": p_orm, "hmask": p_h, "npy": p_npy}


# ---------------------------------------------------------------------------
# 2. UV Constants (Blender V=0 bottom, V=1 top)
# ---------------------------------------------------------------------------
UV_POT_BODY   = (0.015, 0.515, 0.485, 0.985)
UV_POT_LID    = (0.515, 0.515, 0.985, 0.985)
UV_SOUP_BOWL  = (0.015, 0.015, 0.485, 0.485)
UV_VEG_CARROT = (0.515, 0.015, 0.735, 0.485)
UV_VEG_POTATO = (0.765, 0.015, 0.985, 0.485)


# ---------------------------------------------------------------------------
# 3. High-Craft 3-LOD Clay Pot, Vented Lid, Stew Veggie & Heightmap Soup Builders
# ---------------------------------------------------------------------------
def build_clay_pot(lod: int) -> base_art.HighCraftMesh:
    """SM_CookingClayPot — Traditional wide-belly rustic Chinese/medieval clay casserole (砂锅)!
    Outer diameter ~28.5 cm (33.5 cm across twin lug ears), height 14.8 cm, thick rolled lid-seat collar.
    """
    hc = base_art.HighCraftMesh("SM_CookingClayPot")
    segs = (48, 28, 16)[lod]

    # Classic round-bellied earthenware casserole profile (stable wide fire-ring base -> plump belly -> recessed lid gallery!)
    prof = [
        (0.0,  9.2), (0.6,  10.4), (1.8,  12.1), (3.8,  13.45),
        (6.4, 14.15), (9.2, 14.05), (11.6, 13.25), (12.8, 12.60),
        (13.5, 13.10), (14.2, 13.45), (14.7, 13.20),
    ]
    hc.add_hollow_vessel(0.0, 0.0, 0.0, prof, wall=1.05, segs=segs, mat="CookClayPot", uv_rect=UV_POT_BODY,
                         rib_amp=0.07 if lod == 0 else 0.0, rib_freq=18.0)

    # Twin sturdy sculpted stoneware lug ear handles mounted symmetrically on +X and -X upper shoulder!
    for sign in (-1.0, 1.0):
        # Curved arched clay loop ear handle hugging the glazed shoulder cleanly (thick base roots, zero thin wires!)
        pts = [
            (sign * 12.8, -3.4, 10.6),
            (sign * 15.6, -2.5, 11.4),
            (sign * 16.5,  0.0, 11.8),
            (sign * 15.6,  2.5, 11.4),
            (sign * 12.8,  3.4, 10.6),
        ]
        hc.add_swept_tube(pts, [1.25, 1.05, 1.02, 1.05, 1.25], segs=(14, 8, 6)[lod],
                          mat="CookClayPot", uv_rect=(0.05, 0.72, 0.45, 0.96),
                          samples_per_seg=(6, 4, 2)[lod], cap_ends=True)

    # Subtle decorative kiln-groove raised shoulder cordon ring around upper belly
    if lod <= 1:
        c_pts = []
        n_c = (40, 24, 14)[lod]
        for i in range(n_c + 1):
            a = math.tau * i / n_c
            c_pts.append((math.cos(a) * 13.68, math.sin(a) * 13.68, 10.5))
        hc.add_swept_tube(c_pts, 0.22, segs=6, mat="CookClayPot", uv_rect=(0.05, 0.78, 0.45, 0.92),
                          samples_per_seg=1, cap_ends=False)
    return hc


def build_clay_pot_lid(lod: int) -> base_art.HighCraftMesh:
    """SM_CookingClayPotLid — Matching domed kiln-glazed clay lid w/ bottom seating flange,
    ergonomic sculpted ceramic arch/mushroom knob, and recessed steam-vent eyelet!"""
    hc = base_art.HighCraftMesh("SM_CookingClayPotLid")
    segs = (48, 28, 16)[lod]

    # Bottom inner flange (Z=0..0.9, R=11.6) seats cleanly inside SM_CookingClayPot mouth (inner R=12.15 cm!)
    # Upper stepped dome rises gracefully to Z=6.2 cm with thick tactile rim overhang (R=13.0 cm).
    prof = [
        (0.0, 11.45), (0.85, 11.55), (1.05, 12.95), (1.65, 13.05),
        (2.35, 12.45), (3.45, 10.60), (4.65, 7.65), (5.55, 4.30),
        (6.00, 2.20), (6.12, 0.40),
    ]
    hc.add_lathed(0.0, 0.0, 0.0, prof, segs=segs, mat="CookClayPot", uv_rect=UV_POT_LID,
                  cap_bottom=True, cap_top=True, rib_amp=0.05 if lod == 0 else 0.0,
                  rib_freq=14.0, radial_uv=True)

    # Ergonomic rounded mushroom/capstan stoneware lid knob on top center (Z=5.8..9.6 cm)
    knob_prof = [
        (0.0, 1.95), (0.5, 1.55), (1.3, 1.48), (2.1, 2.55),
        (2.8, 2.95), (3.4, 2.55), (3.8, 1.35), (3.95, 0.25),
    ]
    hc.add_lathed(0.0, 0.0, 5.75, knob_prof, segs=(32, 18, 10)[lod], mat="CookClayPot",
                  uv_rect=UV_POT_LID, cap_bottom=True, cap_top=True, radial_uv=True)

    # Raised bronze/stoneware steam-vent grommet ring off-center at (+4.6, -2.4, Z=4.85) so players clearly see the vent!
    if lod <= 1:
        v_pose = Matrix.Translation(Vector((4.6, -2.4, 4.82))) @ Euler((math.radians(-14.0), math.radians(24.0), 0.0)).to_matrix().to_4x4()
        hc.add_hollow_vessel(0.0, 0.0, 0.0, [(0.0, 0.92), (0.35, 0.98), (0.60, 0.85)], wall=0.34,
                             segs=14, mat="CookClayPot", uv_rect=(0.56, 0.56, 0.70, 0.70), pose=v_pose)
    return hc


def build_upgraded_stew_veggie_piece(lod: int) -> base_art.HighCraftMesh:
    """SM_CookingPiece_Veggie — Hearty hand-cut braised root-vegetable stew chunk (carrot/potato medley)
    bobbing inside the simmering clay pot!"""
    hc = base_art.HighCraftMesh("SM_CookingPiece_Veggie")
    mi = hc._mat_idx("CookClayPot")
    subdiv = (3, 2, 1)[lod]

    # Build an organic rustic diagonal-cut carrot chunk + braised potato corner fused cleanly!
    ret = bmesh.ops.create_icosphere(hc.bm, subdivisions=subdiv, radius=1.0)
    verts = ret["verts"]
    faces = set()
    length, width, height = 4.2, 3.3, 2.55
    for v in verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Slightly faceted rustic knife-cut stew cube/wedge silhouette (softened from boiling!)
        sx = math.copysign(abs(x) ** 0.78, x)
        sy = math.copysign(abs(y) ** 0.78, y)
        sz = math.copysign(abs(z) ** 0.78, z)
        wob = 1.0 + 0.10 * math.sin(x * 4.0 + y * 3.5)
        px = sx * (length * 0.50) * wob
        py = sy * (width * 0.50) * wob
        pz = sz * (height * 0.50) * wob + 1.28
        v.co = base_art.ue_to_bl(px, py, pz)
        for f in v.link_faces:
            faces.add(f)

    bmesh.ops.reverse_faces(hc.bm, faces=list(faces))
    u0, v0, u1, v1 = UV_VEG_CARROT
    for f in faces:
        f.smooth = True
        f.material_index = mi
        for lp in f.loops:
            p = lp.vert.co
            tu = max(0.06, min(0.94, 0.5 + (p.x * 100.0 / length) * 0.80))
            tv = max(0.06, min(0.94, 0.5 + (-p.y * 100.0 / width) * 0.80))
            lp[hc.uv_layer].uv = (u0 + (u1 - u0) * tu, v0 + (v1 - v0) * tv)
    return hc


def build_heightmap_vegetable_meat_soup(lod: int, H: np.ndarray) -> base_art.HighCraftMesh:
    """SM_Dish_VegetableMeatSoup — Deep artisan stoneware soup bowl/tureen brimming with
    2K heightmap-sculpted braised beef chunks, carrots, golden potatoes, savory broth & crown herbs!"""
    hc = base_art.HighCraftMesh("SM_Dish_VegetableMeatSoup")
    segs = (48, 28, 16)[lod]

    # 1. Deep hearty tavern stoneware soup bowl (outer Ø 25.0 cm, height 7.4 cm, inner broth level Z ~ 4.7 cm)
    bowl_prof = [
        (0.0,  6.8), (0.55, 7.3), (1.35, 8.9), (2.75, 10.65),
        (4.55, 11.75), (6.15, 12.35), (7.05, 12.60), (7.45, 12.30),
    ]
    hc.add_hollow_vessel(0.0, 0.0, 0.0, bowl_prof, wall=0.72, segs=segs, mat="CookClayPot",
                         uv_rect=UV_SOUP_BOWL, rib_amp=0.05 if lod == 0 else 0.0, rib_freq=16.0)

    # 2. Displaced 2K heightmap soup & chunky meat/veg surface seated watertightly inside the bowl!
    mi = hc._mat_idx("DishVegMeatSoup")
    n_rings = (50, 26, 13)[lod]
    n_segs = (96, 52, 26)[lod]

    def sample_h(x_cm: float, y_cm: float) -> float:
        S = H.shape[0]
        u = (x_cm / (2.0 * SOUP_BASIN_R_CM)) + 0.5
        v = 0.5 - (y_cm / (2.0 * SOUP_BASIN_R_CM))
        fx = max(0.0, min(S - 1.001, u * (S - 1)))
        fy = max(0.0, min(S - 1.001, v * (S - 1)))
        x0, y0 = int(fx), int(fy)
        tx, ty = fx - x0, fy - y0
        return ((float(H[y0, x0]) * (1 - tx) + float(H[y0, x0 + 1]) * tx) * (1 - ty)
                + (float(H[y0 + 1, x0]) * (1 - tx) + float(H[y0 + 1, x0 + 1]) * tx) * ty)

    vc = hc.bm.verts.new(base_art.ue_to_bl(0.0, 0.0, sample_h(0.0, 0.0)))
    rings = []
    for ir in range(1, n_rings + 1):
        tf = ir / n_rings
        rr = SOUP_BASIN_R_CM * (0.94 * (tf ** 0.94) + 0.06 * tf)
        # Inner bowl wall at Z=4.65 cm is ~11.0 cm; tuck outermost ring cleanly into stoneware wall!
        rr_tuck = rr if ir < n_rings else 11.15
        z_tuck = 0.0 if ir < n_rings else -0.35
        ring = []
        for s in range(n_segs):
            a = math.tau * s / n_segs
            px, py = math.cos(a) * rr_tuck, math.sin(a) * rr_tuck
            pz = sample_h(math.cos(a) * rr, math.sin(a) * rr) + z_tuck
            u = 0.5 + (math.cos(a) * rr) / (2.0 * SOUP_BASIN_R_CM)
            v = 0.5 + (math.sin(a) * rr) / (2.0 * SOUP_BASIN_R_CM)
            ring.append((hc.bm.verts.new(base_art.ue_to_bl(px, py, pz)), u, v))
        rings.append(ring)

    r0 = rings[0]
    for s in range(n_segs):
        sn = (s + 1) % n_segs
        try:
            f = hc.bm.faces.new((vc, r0[sn][0], r0[s][0]))
            f.smooth = True
            f.material_index = mi
            for lp, uv in zip(f.loops, [(0.5, 0.5), (r0[sn][1], r0[sn][2]), (r0[s][1], r0[s][2])]):
                lp[hc.uv_layer].uv = uv
        except ValueError:
            pass
    for ir in range(len(rings) - 1):
        rA, rB = rings[ir], rings[ir + 1]
        for s in range(n_segs):
            sn = (s + 1) % n_segs
            try:
                f = hc.bm.faces.new((rA[s][0], rA[sn][0], rB[sn][0], rB[s][0]))
                f.smooth = True
                f.material_index = mi
                for lp, uv in zip(f.loops, [
                    (rA[s][1], rA[s][2]), (rA[sn][1], rA[sn][2]),
                    (rB[sn][1], rB[sn][2]), (rB[s][1], rB[s][2]),
                ]):
                    lp[hc.uv_layer].uv = uv
            except ValueError:
                pass
    vbot = hc.bm.verts.new(base_art.ue_to_bl(0.0, 0.0, 2.2))
    rend = rings[-1]
    for s in range(n_segs):
        sn = (s + 1) % n_segs
        try:
            f = hc.bm.faces.new((vbot, rend[s][0], rend[sn][0]))
            f.material_index = mi
            for lp in f.loops:
                lp[hc.uv_layer].uv = (0.5, 0.5)
        except ValueError:
            pass

    # 3. Delicate flat-lying chopped herb/scallion slivers perched organically across the hearty stew crest!
    n_herbs = (14, 7, 0)[lod]
    rng = random.Random(6209)
    u0, v0, u1, v1 = base_art.UV_SCALLION
    for i in range(n_herbs):
        ang = i * 2.39996 + rng.uniform(-0.35, 0.35)
        rad = 0.35 + 4.2 * (rng.random() ** 0.78)
        sx, sy = math.cos(ang) * rad, math.sin(ang) * rad
        sz = sample_h(sx, sy) + 0.10
        hx = (sample_h(sx + 0.35, sy) - sample_h(sx - 0.35, sy)) / 0.70
        hy = (sample_h(sx, sy + 0.35) - sample_h(sx, sy - 0.35)) / 0.70
        tx = math.degrees(math.atan(hy) * 0.8) + rng.uniform(-10, 10)
        ty = math.degrees(-math.atan(hx) * 0.8) + rng.uniform(-10, 10)
        hc.add_curled_pork_slice(
            Vector((sx, sy, sz)), (tx, ty, rng.uniform(0, 360)),
            length=rng.uniform(0.75, 1.30), width=rng.uniform(0.36, 0.58), thick=0.10, curl=0.14,
            mat="CookFood", uv_rect=(u0, v0, u1, v1), seed=6300 + i, u_segs=4, v_segs=2,
        )
    return hc


# ---------------------------------------------------------------------------
# 4. Cycles Studio Materials (AgX - Base Contrast per prop-color-contrast-standard.md!)
# ---------------------------------------------------------------------------
def build_cycles_claypot_materials(pot_tex, soup_maps) -> dict[str, bpy.types.Material]:
    food_tex = (
        base_art.TEX_DIR / "T_Cook_FoodDish_BC.png",
        base_art.TEX_DIR / "T_Cook_FoodDish_N.png",
        base_art.TEX_DIR / "T_Cook_FoodDish_ORM.png",
    )
    mats = egg_art.build_cycles_egg_and_food_materials(pot_tex, food_tex)
    # Rename CookEgg -> CookClayPot cleanly
    mats["CookClayPot"] = mats.pop("CookEgg")

    # Relief soup shader matching M_CookingDishRelief_PBR 1:1
    m = bpy.data.materials.new("DishVegMeatSoup")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])

    im_bc = bpy.data.images.load(str(soup_maps["bc"]), check_existing=True)
    im_n = bpy.data.images.load(str(soup_maps["n"]), check_existing=True); im_n.colorspace_settings.name = "Non-Color"
    im_orm = bpy.data.images.load(str(soup_maps["orm"]), check_existing=True); im_orm.colorspace_settings.name = "Non-Color"
    im_hm = bpy.data.images.load(str(soup_maps["hmask"]), check_existing=True); im_hm.colorspace_settings.name = "Non-Color"

    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = im_bc
    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = im_n
    t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = im_orm
    t_hm = nt.nodes.new("ShaderNodeTexImage"); t_hm.image = im_hm

    sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep_orm.inputs["Color"])
    sep_hm = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_hm.outputs["Color"], sep_hm.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"; mix_ao.blend_type = "MULTIPLY"; mix_ao.inputs["Factor"].default_value = 0.70
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep_orm.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bs.inputs["Base Color"])
    nt.links.new(sep_orm.outputs["Green"], bs.inputs["Roughness"])

    if "Coat Weight" in bs.inputs:
        c_mul = nt.nodes.new("ShaderNodeMath"); c_mul.operation = "MULTIPLY"; c_mul.inputs[1].default_value = 0.45
        nt.links.new(sep_hm.outputs["Green"], c_mul.inputs[0])
        nt.links.new(c_mul.outputs["Value"], bs.inputs["Coat Weight"])
        bs.inputs["Coat Roughness"].default_value = 0.26
        bs.inputs["Coat IOR"].default_value = 1.40

    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
    cmb_n = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], cmb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], cmb_n.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.20
    nt.links.new(cmb_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bs.inputs["Normal"])
    mats["DishVegMeatSoup"] = m
    return mats


def compose_qa_sheet():
    panels = [
        (QA_TMP / "claypot_assembled.png",                  "全新砂锅装配 · 锅体+气孔陶盖 (3/4)"),
        (QA_TMP / "claypot_open.png",                       "砂锅本体 SM_CookingClayPot (开盖)"),
        (QA_TMP / "claypot_lid.png",                        "砂锅盖 SM_CookingClayPotLid (气孔)"),
        (ICON_GAME_DIR / "dish_vegetable_meat_soup.png",    "背包图标 · 蔬菜肉汤 (512² 线性校色)"),
        (QA_TMP / "soup_top.png",                           "蔬菜肉汤高度场浮雕 (俯视特写)"),
        (QA_TMP / "veggie_piece.png",                       "锅内炖菜块 SM_CookingPiece_Veggie"),
    ]
    cols, rows = 3, 2
    cell, bar, pad = 390, 42, 16
    W = cols * cell + (cols + 1) * pad
    H = rows * (cell + bar) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (20, 22, 27))
    draw = ImageDraw.Draw(sheet)
    f_lbl = base_art._load_cjk_font(19)

    for idx, (img_path, title) in enumerate(panels):
        c, r = idx % cols, idx // cols
        x = pad + c * (cell + pad)
        y = pad + r * (cell + bar + pad)
        draw.rectangle([x, y, x + cell, y + cell + bar], fill=(32, 35, 42), outline=(124, 112, 92), width=2)
        if img_path.exists():
            im = Image.open(img_path).convert("RGBA").resize((cell - 16, cell - 16), Image.LANCZOS)
            sheet.paste(im, (x + 8, y + 8), im)
        bb = draw.textbbox((0, 0), title, font=f_lbl)
        draw.text((x + (cell - (bb[2] - bb[0])) // 2, y + cell + 9), title, font=f_lbl, fill=(232, 212, 160))

    sheet_out = REVIEW_DIR / "ClayPotAndSoup_QA.png"
    sheet.save(sheet_out)
    print("CLAYPOT_SOUP_QA_DONE:", sheet_out)


def main():
    if IS_TEX_ONLY:
        print("=== Generating 2K Calibrated PBR Atlases: ClayPot + Vegetable Meat Soup ===")
        generate_clay_pot_atlas()
        generate_vegetable_meat_soup_heightmap()
        return
    if IS_SHEET_ONLY:
        compose_qa_sheet()
        return

    pot_tex = (TEX_DIR / "T_Cook_ClayPot_BC.png", TEX_DIR / "T_Cook_ClayPot_N.png", TEX_DIR / "T_Cook_ClayPot_ORM.png")
    soup_maps = {
        "bc": TEX_DIR / "T_Dish_VegMeatSoup_BC.png",
        "n": TEX_DIR / "T_Dish_VegMeatSoup_N.png",
        "orm": TEX_DIR / "T_Dish_VegMeatSoup_ORM.png",
        "hmask": TEX_DIR / "T_Dish_VegMeatSoup_HMask.png",
        "npy": TEX_DIR / "veg_meat_soup_height_cm.npy",
    }
    H_soup = np.load(soup_maps["npy"])

    # 1. Render assembled clay pot + lid preview for visual QA first!
    base_art.clear_scene()
    mats = build_cycles_claypot_materials(pot_tex, soup_maps)
    pot_obj = build_clay_pot(0).finish(mats, seat_z0=True)
    lid_obj = build_clay_pot_lid(0).finish(mats, seat_z0=True)
    lid_obj.location.z = 0.136  # Seated cleanly at Z=13.6 cm inside pot rim (14.7 cm)!
    # Join copies briefly for clean bounding-box framing in studio render
    bpy.ops.object.select_all(action="DESELECT")
    pot_obj.select_set(True); lid_obj.select_set(True)
    bpy.context.view_layer.objects.active = pot_obj
    bpy.ops.object.join()
    egg_art.render_studio_icon_close(pot_obj, QA_TMP / "claypot_assembled.png", 26.0, 22.0, 2.55)
    print("QA_ASSEMBLED_CLAYPOT_OK")

    SPECS = [
        ("SM_CookingClayPot", build_clay_pot, None, None, [(QA_TMP / "claypot_open.png", 28.0, 20.0, 2.65)]),
        ("SM_CookingClayPotLid", build_clay_pot_lid, None, None, [(QA_TMP / "claypot_lid.png", 34.0, 26.0, 2.45)]),
        ("SM_CookingPiece_Veggie", build_upgraded_stew_veggie_piece, None, None, [(QA_TMP / "veggie_piece.png", 32.0, 22.0, 2.45)]),
        ("SM_Dish_VegetableMeatSoup", lambda lod: build_heightmap_vegetable_meat_soup(lod, H_soup),
         "dish_vegetable_meat_soup.png", (44.0, 12.0, 2.32), [(QA_TMP / "soup_top.png", 76.0, 8.0, 2.12)]),
    ]

    manifest_out = EXPORT_DIR / "claypot_soup_manifest.json"
    manifest = {
        "pot_textures": [str(p) for p in pot_tex],
        "soup_textures": {k: str(v) for k, v in soup_maps.items() if k != "npy"},
        "assets": {},
    }

    for mesh_name, builder, icon_name, cam_cfg, extra_qa in SPECS:
        lods, slots, size_cm, colliders = [], [], [0.0, 0.0, 0.0], []
        for lod in (0, 1, 2):
            base_art.clear_scene()
            mats = build_cycles_claypot_materials(pot_tex, soup_maps)
            hc = builder(lod)
            obj = hc.finish(mats, seat_z0=True)
            t_cnt = sum(len(p.vertices) - 2 for p in obj.data.polygons)
            fbx_out = EXPORT_DIR / f"{mesh_name}_LOD{lod}.fbx"
            base_art.export_fbx(obj, fbx_out)
            lods.append({"file": str(fbx_out), "tris": t_cnt})

            if lod == 0:
                slots = list(hc.mat_slots)
                xs = [v.co.x * 100.0 for v in obj.data.vertices]
                ys = [-v.co.y * 100.0 for v in obj.data.vertices]
                zs = [v.co.z * 100.0 for v in obj.data.vertices]
                min_x, max_x = min(xs), max(xs)
                min_y, max_y = min(ys), max(ys)
                min_z, max_z = min(zs), max(zs)
                size_cm = [round(max_x - min_x, 2), round(max_y - min_y, 2), round(max_z - min_z, 2)]
                colliders = [{
                    "center": [round((min_x + max_x) * 0.5, 2), round((min_y + max_y) * 0.5, 2), round((min_z + max_z) * 0.5, 2)],
                    "size": size_cm,
                    "yaw": 0.0,
                }]
                if icon_name and cam_cfg and ("--legacy-icons" in sys.argv):
                    # Authoritative 640x320 unified top-down 2x1 dish icons are rendered by render_dish_icons_2x1_topdown.py
                    out_ic = ICON_SRC_DIR / icon_name
                    egg_art.render_studio_icon_close(obj, out_ic, *cam_cfg)
                    shutil.copy2(out_ic, ICON_GAME_DIR / icon_name)
                    print(f"CLAYPOT_ICON_OK: {icon_name} ({size_cm} cm, {t_cnt} tris)")
                for qa_path, qa_el, qa_az, qa_dist in extra_qa:
                    egg_art.render_studio_icon_close(obj, qa_path, qa_el, qa_az, qa_dist)
                    print(f"CLAYPOT_QA_OK: {qa_path.name}")

        manifest["assets"][mesh_name] = {
            "lods": lods,
            "size_cm": size_cm,
            "slots": slots,
            "colliders": colliders,
        }
        print(f"EXPORTED_CLAYPOT_ASSET: {mesh_name} tris={[l['tris'] for l in lods]} size={size_cm} slots={slots}")

    manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("CLAYPOT_SOUP_BLENDER_DONE:", manifest_out)


if __name__ == "__main__":
    main()
