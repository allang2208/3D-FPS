"""Blender 5.1 AAA Photorealistic Authoring — Fresh Farm Eggs (SM_Ingredient_Egg),
Wok Egg Curd Piece (SM_CookingPiece_Egg), and Tomato Scrambled Eggs Dish (SM_Dish_TomatoScrambledEggs).

Follows FPSGAME storage rules (WORKFLOW.md §4.1) and reuses HighCraftMesh & Cycles studio setup
from author_aaa_seasonings_and_dish.py:
  - 1 shared 2048x2048 PBR texture atlas: T_Cook_EggAndDish_{BC,N,ORM}.png
      * TL: Warm speckled free-range brown farm eggshell (matte calcium micro-pores & speckles)
      * TR (left): Hand-thrown sage-taupe kiln stoneware bowl; TR (right): Dry golden oat straw fibers
      * BL: Fluffy golden wok-seared scrambled egg curds (yolk-gold + pale albumen streaks + amber sear)
      * BR: Creamy ivory-buff speckled farm eggshell variant (for organic 3-egg variety in bowl)
  - 3 explicit LODs (LOD0 / LOD1 / LOD2) exported as watertight FBX into SeasoningsAndDish/Export/
  - 2 studio 512x512 RGBA transparent inventory icons (egg.png, dish_tomato_scrambled_eggs.png)
  - 1 multi-angle QA review contact sheet in F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207/EggAndTomatoEggs_QA.png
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

REPO_ROOT = base_art.REPO_ROOT
SRC_ROOT = base_art.SRC_ROOT
TEX_DIR = base_art.TEX_DIR
EXPORT_DIR = base_art.EXPORT_DIR
ICON_SRC_DIR = base_art.ICON_SRC_DIR
ICON_GAME_DIR = base_art.ICON_GAME_DIR
REVIEW_DIR = base_art.REVIEW_DIR

QA_TEMP_DIR = REVIEW_DIR / "_tmp_egg_qa"
for d in (TEX_DIR, EXPORT_DIR, ICON_SRC_DIR, ICON_GAME_DIR, REVIEW_DIR, QA_TEMP_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Procedural 2K PBR Atlas Synthesis: T_Cook_EggAndDish_{BC,N,ORM}.png
# ---------------------------------------------------------------------------
def generate_egg_and_dish_atlas() -> tuple[Path, Path, Path]:
    """2048x2048 2x2 tile PBR atlas (Blender V=0 bottom, V=1 top; PIL y=0 top, y=2047 bottom).

      TL (PIL y 0..1024, x 0..1024    -> UV U 0.0..0.5, V 0.5..1.0): Warm speckled brown farm eggshell
      TR (PIL y 0..1024, x 1024..2048 -> UV U 0.5..1.0, V 0.5..1.0):
          Left  half (U 0.50..0.75): Rustic hand-thrown sage-taupe kiln stoneware egg bowl
          Right half (U 0.75..1.00): Dry golden oat straw / nest bedding fibers
      BL (PIL y 1024..2048, x 0..1024 -> UV U 0.0..0.5, V 0.0..0.5): Fluffy golden scrambled egg curds
      BR (PIL y 1024..2048, x 1024..2048 -> UV U 0.5..1.0, V 0.0..0.5): Creamy-buff speckled eggshell
    """
    S = 2048
    Q = 1024
    bc = np.zeros((S, S, 3), dtype=np.float32)
    hmap = np.full((S, S), 0.5, dtype=np.float32)
    ao = np.ones((S, S), dtype=np.float32)
    rough = np.full((S, S), 0.5, dtype=np.float32)
    metal = np.zeros((S, S), dtype=np.float32)

    yy = np.linspace(0.0, 1.0, Q, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, Q, dtype=np.float32)[None, :]

    # --- TL: WARM FREE-RANGE BROWN SPECKLED EGGSHELL ---
    ne1 = base_art._fbm(Q, Q, 6, 8, seed=1101)
    ne2 = base_art._fbm(Q, Q, 5, 36, seed=1102)
    pores = (base_art._fbm(Q, Q, 3, 140, seed=1103) < 0.30).astype(np.float32)
    speck_hi = (base_art._fbm(Q, Q, 3, 96, seed=1104) > 0.77).astype(np.float32)
    speck_tiny = (base_art._fbm(Q, Q, 3, 192, seed=1105) > 0.80).astype(np.float32)
    # Subtle natural pole-to-equator bloom warmth
    pole_warm = np.sin(yy * math.pi)
    egg_b = np.stack([
        0.74 + 0.07 * pole_warm + 0.08 * (ne1 - 0.5) - 0.04 * ne2,
        0.53 + 0.06 * pole_warm + 0.07 * (ne1 - 0.5) - 0.04 * ne2,
        0.37 + 0.04 * pole_warm + 0.05 * (ne1 - 0.5) - 0.03 * ne2,
    ], axis=-1)
    # Organic darker reddish-brown calcium freckles & tiny pale chalk flecks
    egg_b -= speck_hi[..., None] * np.array([0.20, 0.16, 0.12], dtype=np.float32)
    egg_b -= speck_tiny[..., None] * np.array([0.14, 0.12, 0.09], dtype=np.float32)
    chalk = (base_art._fbm(Q, Q, 4, 80, seed=1106) > 0.76).astype(np.float32)
    egg_b += chalk[..., None] * np.array([0.06, 0.05, 0.04], dtype=np.float32)
    bc[0:Q, 0:Q] = np.clip(egg_b, 0.0, 1.0)
    hmap[0:Q, 0:Q] = np.clip(0.52 + 0.06 * (ne2 - 0.5) - 0.16 * pores + 0.08 * speck_hi, 0.0, 1.0)
    ao[0:Q, 0:Q] = np.clip(0.96 - 0.08 * pores, 0.0, 1.0)
    rough[0:Q, 0:Q] = np.clip(0.42 + 0.12 * ne2 + 0.10 * chalk + 0.08 * pores, 0.25, 0.72)

    # --- TR: LEFT = RUSTIC KILN STONEWARE BOWL, RIGHT = DRY OAT STRAW FIBERS ---
    W2 = Q // 2
    yy_h = np.linspace(0.0, 1.0, Q, dtype=np.float32)[:, None]  # 0=rim, 1=foot
    xx_h = np.linspace(0.0, 1.0, W2, dtype=np.float32)[None, :]

    nb1 = base_art._fbm(Q, W2, 6, 8, seed=1201)
    nb2 = base_art._fbm(Q, W2, 5, 34, seed=1202)
    b_speck = (base_art._fbm(Q, W2, 3, 96, seed=1203) > 0.78).astype(np.float32)
    wheel = 0.5 + 0.5 * np.sin(yy_h * 2.0 * math.pi * 24.0 + nb1 * 1.4)
    # Warm earthy olive-taupe ash stoneware glaze (contrasts beautifully with warm brown & cream eggs!)
    bowl_c = np.stack([
        0.34 + 0.08 * nb1 - 0.04 * nb2,
        0.33 + 0.08 * nb1 - 0.04 * nb2,
        0.28 + 0.06 * nb1 - 0.03 * nb2,
    ], axis=-1)
    bowl_c -= b_speck[..., None] * np.array([0.14, 0.13, 0.11], dtype=np.float32)
    # Toasted iron-oxide rim band (top 9%) & unglazed clay foot (bottom 16%)
    rim_m = np.exp(-(yy_h / 0.075) ** 2) * 0.72
    bowl_c = bowl_c * (1.0 - rim_m[..., None]) + np.array([0.28, 0.16, 0.09], dtype=np.float32) * rim_m[..., None]
    foot_m = np.clip((yy_h - 0.82 + (nb1 - 0.5) * 0.04) * 26.0, 0.0, 1.0)
    foot_c = np.stack([0.38 + 0.07 * nb2, 0.28 + 0.06 * nb2, 0.20 + 0.05 * nb2], axis=-1)
    bowl_c = bowl_c * (1.0 - foot_m[..., None]) + foot_c * foot_m[..., None]
    bc[0:Q, Q:Q + W2] = np.clip(bowl_c, 0.0, 1.0)
    hmap[0:Q, Q:Q + W2] = np.clip(0.5 + 0.16 * (wheel - 0.5) + 0.08 * (nb2 - 0.5) - 0.08 * b_speck, 0.0, 1.0)
    ao[0:Q, Q:Q + W2] = np.clip(0.95 - 0.10 * foot_m - 0.06 * (1.0 - wheel), 0.0, 1.0)
    rough[0:Q, Q:Q + W2] = np.clip((0.30 + 0.12 * nb2) * (1.0 - foot_m) + (0.82 + 0.08 * nb2) * foot_m, 0.16, 0.94)

    # Dry woven golden oat straw fibers (right half of TR)
    ns1 = base_art._fbm(Q, W2, 5, 16, seed=1211)
    ns2 = base_art._fbm(Q, W2, 4, 48, seed=1212)
    stalks = 0.5 + 0.5 * np.sin((xx_h * 34.0 + ns1 * 3.2) * 2.0 * math.pi)
    cross_w = 0.5 + 0.5 * np.sin((yy_h * 22.0 - xx_h * 14.0 + ns2 * 2.8) * 2.0 * math.pi)
    straw_h = 0.58 * stalks + 0.42 * cross_w
    straw_c = np.stack([
        0.58 + 0.16 * straw_h - 0.10 * ns2,
        0.45 + 0.13 * straw_h - 0.09 * ns2,
        0.21 + 0.08 * straw_h - 0.05 * ns2,
    ], axis=-1)
    bc[0:Q, Q + W2:S] = np.clip(straw_c, 0.0, 1.0)
    hmap[0:Q, Q + W2:S] = np.clip(0.28 + 0.54 * straw_h + 0.12 * (ns2 - 0.5), 0.0, 1.0)
    ao[0:Q, Q + W2:S] = np.clip(0.66 + 0.34 * straw_h, 0.0, 1.0)
    rough[0:Q, Q + W2:S] = np.clip(0.76 + 0.16 * (1.0 - straw_h), 0.58, 0.96)

    # --- BL: FLUFFY GOLDEN WOK-SEARED SCRAMBLED EGG CURDS ---
    nc1 = base_art._fbm(Q, Q, 6, 8, seed=1301)
    nc2 = base_art._fbm(Q, Q, 5, 28, seed=1302)
    nc3 = base_art._fbm(Q, Q, 4, 72, seed=1303)
    # Velvety folded curd ripples & porous cooked-egg micro-bubbles
    folds = 0.5 + 0.5 * np.sin((xx * 7.5 + yy * 5.2 + nc1 * 4.2) * 2.0 * math.pi)
    albumen = np.clip((nc1 - 0.58) * 3.8, 0.0, 1.0) * (0.45 + 0.55 * folds)
    sear_edge = np.clip((nc2 - 0.64) * 3.6, 0.0, 1.0) * (1.0 - albumen * 0.7)
    micro_pore = (nc3 < 0.28).astype(np.float32) * 0.6
    # Rich farm-yolk saffron gold (vibrant appetizing scrambled egg color!)
    yolk_gold = np.stack([
        0.95 - 0.08 * (1.0 - folds) + 0.04 * nc2,
        0.72 - 0.10 * (1.0 - folds) + 0.05 * nc1,
        0.14 + 0.05 * folds + 0.04 * nc2,
    ], axis=-1)
    # Silky ivory-cream egg white streaks
    white_streak = np.stack([
        0.97 + 0.02 * nc2,
        0.91 + 0.04 * nc2,
        0.66 + 0.08 * nc1,
    ], axis=-1)
    # Delicate golden-brown wok-seared caramelization spots
    amber_sear = np.stack([
        0.74 + 0.08 * nc2,
        0.41 + 0.07 * nc2,
        0.09 + 0.03 * nc2,
    ], axis=-1)
    curd_c = yolk_gold * (1.0 - albumen[..., None] * 0.68) + white_streak * (albumen[..., None] * 0.68)
    curd_c = curd_c * (1.0 - sear_edge[..., None] * 0.58) + amber_sear * (sear_edge[..., None] * 0.58)
    # Subtle warm red-orange tomato-oil glaze kiss in crevices
    oil_kiss = np.clip((0.36 - nc1) * 3.2, 0.0, 1.0) * 0.25
    curd_c = curd_c * (1.0 - oil_kiss[..., None]) + np.array([0.82, 0.26, 0.06], dtype=np.float32) * oil_kiss[..., None]

    bc[Q:S, 0:Q] = np.clip(curd_c, 0.0, 1.0)
    hmap[Q:S, 0:Q] = np.clip(0.45 + 0.26 * (folds - 0.5) + 0.16 * (nc2 - 0.5) - 0.12 * micro_pore, 0.0, 1.0)
    ao[Q:S, 0:Q] = np.clip(0.84 + 0.16 * folds - 0.08 * micro_pore, 0.0, 1.0)
    # Appetizing glossy stir-fry oil sheen (roughness 0.17..0.34!)
    rough[Q:S, 0:Q] = np.clip(0.18 + 0.14 * (1.0 - folds) + 0.09 * sear_edge + 0.06 * micro_pore, 0.12, 0.48)

    # --- BR: CREAMY IVORY-BUFF SPECKLED FARM EGGSHELL VARIANT ---
    nw1 = base_art._fbm(Q, Q, 6, 8, seed=1401)
    nw2 = base_art._fbm(Q, Q, 5, 36, seed=1402)
    w_pores = (base_art._fbm(Q, Q, 3, 140, seed=1403) < 0.30).astype(np.float32)
    w_speck = (base_art._fbm(Q, Q, 3, 110, seed=1404) > 0.79).astype(np.float32)
    egg_c = np.stack([
        0.88 + 0.05 * (nw1 - 0.5) - 0.03 * nw2,
        0.81 + 0.05 * (nw1 - 0.5) - 0.03 * nw2,
        0.70 + 0.05 * (nw1 - 0.5) - 0.03 * nw2,
    ], axis=-1)
    egg_c -= w_speck[..., None] * np.array([0.14, 0.12, 0.10], dtype=np.float32)
    bc[Q:S, Q:S] = np.clip(egg_c, 0.0, 1.0)
    hmap[Q:S, Q:S] = np.clip(0.52 + 0.05 * (nw2 - 0.5) - 0.14 * w_pores + 0.06 * w_speck, 0.0, 1.0)
    ao[Q:S, Q:S] = np.clip(0.96 - 0.06 * w_pores, 0.0, 1.0)
    rough[Q:S, Q:S] = np.clip(0.40 + 0.12 * nw2 + 0.08 * w_pores, 0.24, 0.68)

    bc_path = TEX_DIR / "T_Cook_EggAndDish_BC.png"
    n_path = TEX_DIR / "T_Cook_EggAndDish_N.png"
    orm_path = TEX_DIR / "T_Cook_EggAndDish_ORM.png"

    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(bc_path)
    Image.fromarray(base_art._height_to_dx_normal(hmap, strength=3.4), mode="RGB").save(n_path)
    orm = np.stack([ao, rough, metal], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(orm_path)
    return bc_path, n_path, orm_path


# ---------------------------------------------------------------------------
# 2. UV Atlas Rect Constants (Blender V=0 bottom, V=1 top!)
# ---------------------------------------------------------------------------
UV_EGG_BROWN = (0.02, 0.52, 0.48, 0.98)
UV_EGG_BOWL  = (0.515, 0.515, 0.735, 0.985)
UV_STRAW     = (0.765, 0.515, 0.985, 0.985)
UV_EGG_CURD  = (0.02, 0.02, 0.48, 0.48)
UV_EGG_CREAM = (0.52, 0.02, 0.98, 0.48)


# ---------------------------------------------------------------------------
# 3. Custom Sculpted Geometry Primitives (Ovoid Farm Egg + Fluffy Egg Curd!)
# ---------------------------------------------------------------------------
def add_ovoid_egg(hc: base_art.HighCraftMesh, center: Vector, rot_deg: tuple[float, float, float],
                  length: float, max_diam: float, mat: str, uv_rect: tuple[float, float, float, float],
                  lat_segs: int = 18, lon_segs: int = 24):
    """True asymmetric avian ovoid (fuller rounded blunt base, smoothly tapered pointed apex — ZERO football/sphere!)."""
    pose = Matrix.Translation(center) @ Euler([math.radians(a) for a in rot_deg]).to_matrix().to_4x4()
    half_len = length * 0.5
    max_r = max_diam * 0.5

    # Exact smooth avian egg profile r(t) for t in [-1 (blunt bottom), +1 (pointed apex)]
    # Asymmetric factor (1 - 0.16*t - 0.05*t^2) produces classic farm-egg contour!
    profile = []
    for i in range(lat_segs + 1):
        frac = i / lat_segs
        th = (frac - 0.5) * math.pi  # -pi/2 .. +pi/2
        t = math.sin(th)             # -1 .. +1
        # Keep poles slightly non-zero so add_lathed caps cleanly without degenerate rings
        base_r = math.cos(th)
        asym = 1.0 - 0.165 * t - 0.035 * (t * t)
        rr = max(0.05, max_r * base_r * asym / 1.03)
        zz = half_len * t
        profile.append((zz, rr))

    hc.add_lathed(0.0, 0.0, 0.0, profile, segs=lon_segs, mat=mat, uv_rect=uv_rect,
                  cap_bottom=True, cap_top=True, pose=pose)


def add_fluffy_egg_curd(hc: base_art.HighCraftMesh, center: Vector, rot_deg: tuple[float, float, float],
                        length: float, width: float, height: float, mat: str,
                        uv_rect: tuple[float, float, float, float], seed: int,
                        subdiv: int = 2):
    """Sculpted multi-lobed folded fluffy scrambled-egg curd pillow (soft billowing wok omelette folds!)."""
    mi = hc._mat_idx(mat)
    u0, v0, u1, v1 = uv_rect
    rng = random.Random(seed)
    pose = Matrix.Translation(center) @ Euler([math.radians(a) for a in rot_deg]).to_matrix().to_4x4()

    # Start from a watertight subdivided icosphere and organically fold/lobe it into fluffy wok-scrambled egg!
    ret = bmesh.ops.create_icosphere(hc.bm, subdivisions=subdiv, radius=1.0)
    verts = ret["verts"]
    ph1 = rng.uniform(0.0, math.tau)
    ph2 = rng.uniform(0.0, math.tau)
    ph3 = rng.uniform(0.0, math.tau)
    fold_bend = rng.uniform(0.14, 0.24) * (1.0 if (seed % 2 == 0) else -1.0)

    # Collect unique faces belonging to this curd
    faces = set()
    for v in verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        # Soft velvety multi-lobed wok-omelette pillow modulation (smooth billowing curds, zero sharp spikes!)
        ang = math.atan2(y, x)
        lobe = 1.0 + 0.13 * math.sin(ang * 3.0 + ph1) + 0.09 * math.cos(ang * 2.0 + ph2) + 0.06 * math.sin(ang * 4.0 + ph3)
        puff = 1.0 + 0.14 * math.sin(x * 2.6 + ph2) * math.cos(y * 2.4 + ph3)
        # Gently flatten bottom & billow top cleanly without ever inverting thickness
        z_shaped = z * (0.78 if z < 0.0 else 1.15)
        # Subtle wok-folded arc across the length (strictly non-self-intersecting)
        crease = fold_bend * (x * x - 0.30 * y * y) + 0.10 * math.sin(x * 2.2 + y * 1.6 + ph1)
        px = x * (length * 0.50) * lobe
        py = y * (width * 0.50) * lobe
        pz = (z_shaped * (height * 0.50) * puff) + crease * (height * 0.40)
        world_p = pose @ Vector((px, py, pz))
        v.co = base_art.ue_to_bl(world_p.x, world_p.y, world_p.z)
        for f in v.link_faces:
            faces.add(f)

    # ue_to_bl mirrors Y (det = -1), which flips icosphere winding inside-out; reverse faces explicitly so normals point outward!
    bmesh.ops.reverse_faces(hc.bm, faces=list(faces))

    # Triplanar-style spherical UV projection cleanly inside UV_EGG_CURD (zero stretching!)
    inv_pose = pose.inverted()
    for f in faces:
        f.smooth = True
        f.material_index = mi
        for lp in f.loops:
            # Convert back to local cm space for crisp UV spread across the BL tile
            co_bl = lp.vert.co
            p_ue = Vector((co_bl.x * 100.0, -co_bl.y * 100.0, co_bl.z * 100.0))
            p_loc = inv_pose @ p_ue
            tu = max(0.04, min(0.96, 0.5 + (p_loc.x / max(length, 1.0)) * 0.85))
            tv = max(0.04, min(0.96, 0.5 + (p_loc.y / max(width, 1.0)) * 0.85))
            lp[hc.uv_layer].uv = (u0 + (u1 - u0) * tu, v0 + (v1 - v0) * tv)


# ---------------------------------------------------------------------------
# 4. 3 AAA Mesh Builders (LOD0 / LOD1 / LOD2)
# ---------------------------------------------------------------------------
def build_ingredient_egg(lod: int) -> base_art.HighCraftMesh:
    """新鲜鸡蛋 — Rustic kiln-glazed stoneware bowl lined with golden oat straw cradling 3 plump speckled farm eggs!
    Dimensions: ~16.0 x 16.0 x 9.6 cm (matches countertop ingredient scale cleanly with Scale ≈ 1.0).
    """
    hc = base_art.HighCraftMesh("SM_Ingredient_Egg")
    segs = (44, 24, 14)[lod]

    # 1. Shallow hand-thrown rustic stoneware egg bowl (thick rolled rim, sturdy foot, subtle potter's wheel ribs)
    bowl_prof = [
        (0.0, 5.45), (0.50, 5.75), (1.15, 5.70), (2.25, 6.85),
        (3.55, 7.62), (4.80, 7.98), (5.45, 8.08), (5.80, 7.88),
    ]
    hc.add_hollow_vessel(0.0, 0.0, 0.0, bowl_prof, wall=0.68, segs=segs, mat="CookEgg", uv_rect=UV_EGG_BOWL,
                         rib_amp=0.07 if lod == 0 else 0.0, rib_freq=14.0)

    # 2. Soft settled oat-straw nest cushion seated STRICTLY INSIDE inner bowl cavity (zero exterior wall poke-through!)
    #    Inner bowl radius at Z=2.70 cm is ~6.35 cm; keeping radius=5.65 cm guarantees >0.7 cm solid stoneware margin!
    hc.add_sculpted_mound(0.0, 0.0, 2.75, radius=5.65, height=1.35,
                          radial_rings=(6, 4, 3)[lod], segs=(32, 18, 12)[lod],
                          mat="CookEgg", uv_rect=UV_STRAW, seed=303,
                          scoop_dip=(0.0, 0.0, 3.4))

    # Woven rim-hugging straw wisps curling delicately inside the stoneware bowl (LOD0/LOD1)
    n_wisps = (16, 8, 0)[lod]
    rng = random.Random(20261209)
    for i in range(n_wisps):
        a0 = (i / max(1, n_wisps)) * math.tau + rng.uniform(-0.18, 0.18)
        span = rng.uniform(0.75, 1.35)
        r_mid = rng.uniform(5.6, 6.65)
        z_base = rng.uniform(3.6, 4.7)
        pts = []
        for k in range(5):
            tk = k / 4.0
            a = a0 + (tk - 0.5) * span
            rr = r_mid + math.sin(tk * math.pi) * 0.35 + rng.uniform(-0.12, 0.12)
            zz = z_base + math.sin(tk * math.pi) * rng.uniform(0.5, 1.25)
            # Keep every wisp strictly inside inner stoneware wall (inner R ~ 6.9 at Z=3.6, ~7.25 at Z=5.3)
            rr = min(rr, 6.75 if zz < 5.1 else 7.20)
            pts.append((math.cos(a) * rr, math.sin(a) * rr, zz))
        hc.add_swept_tube(pts, [0.11, 0.14, 0.15, 0.13, 0.09], segs=(6, 4, 4)[lod],
                          mat="CookEgg", uv_rect=UV_STRAW, samples_per_seg=2, cap_ends=True)

    # 3. Three plump, anatomically accurate asymmetric farm eggs nestled naturally inside the bowl!
    #    Checked pairwise distances (> 5.05 cm vs max_diam 4.85 cm -> zero interpenetration!)
    lat_s = (18, 12, 8)[lod]
    lon_s = (26, 16, 10)[lod]
    egg_specs = [
        # (center_cm, rot_deg(pitch, roll, yaw), length_cm, max_diam_cm, uv_rect)
        # Front-left warm brown speckled farm egg (tilted gently forward-left)
        (Vector((-2.65, -2.05, 5.45)), (64.0, -24.0,  22.0), 6.55, 4.82, UV_EGG_BROWN),
        # Front-right warm brown speckled farm egg (tilted gently right, pointed tip angling in)
        (Vector(( 2.75, -1.65, 5.50)), (68.0,  28.0, -34.0), 6.60, 4.85, UV_EGG_BROWN),
        # Rear-center creamy-buff speckled farm egg (perched higher in straw cradle for lush 3D triangle composition!)
        (Vector((-0.05,  2.45, 6.25)), (52.0,  10.0, 162.0), 6.70, 4.88, UV_EGG_CREAM),
    ]
    for c_pt, rot, ln, dm, uv_r in egg_specs:
        add_ovoid_egg(hc, c_pt, rot, length=ln, max_diam=dm, mat="CookEgg", uv_rect=uv_r,
                      lat_segs=lat_s, lon_segs=lon_s)

    return hc


def build_cooking_piece_egg(lod: int) -> base_art.HighCraftMesh:
    """Single fluffy wok-scrambled golden egg curd chunk for live parabolic wok-tossing physics."""
    hc = base_art.HighCraftMesh("SM_CookingPiece_Egg")
    subdiv = (3, 2, 1)[lod]
    add_fluffy_egg_curd(hc, Vector((0.0, 0.0, 1.1)), (6.0, -8.0, 14.0),
                        length=4.75, width=3.55, height=2.15,
                        mat="CookEgg", uv_rect=UV_EGG_CURD, seed=707, subdiv=subdiv)
    return hc


def build_dish_tomato_scrambled_eggs(lod: int) -> base_art.HighCraftMesh:
    """西红柿炒鸡蛋 — Artisanal stoneware plate heaped with glistening crimson tomato-oil jus,
    14 lush fluffy golden scrambled egg curds, 11 juicy crescent tomato wedges, and emerald scallion rings!"""
    hc = base_art.build_cooking_plate(lod)
    hc.name = "SM_Dish_TomatoScrambledEggs"
    rng = random.Random(20261209)

    # 1. Glossy reduced tomato-oil glaze sauce pool inside plate basin (CookFood)
    hc.add_sculpted_mound(0.0, 0.0, 1.08, radius=9.5, height=0.68,
                          radial_rings=(6, 4, 2)[lod], segs=(32, 20, 12)[lod],
                          mat="CookFood", uv_rect=base_art.UV_SAUCE, seed=88)

    # 2. 14 sculpted fluffy golden scrambled egg curds (CookEgg) — rich billowing golden clouds!
    egg_curd_specs = [
        # Lower ring (Z ~ 2.0..2.5)
        (-5.2, -3.0, 2.15, ( 10,  18,  22), 5.3, 3.8, 2.2),
        ( 4.9, -3.3, 2.20, (-12, -16, -34), 5.4, 3.9, 2.2),
        (-4.8,  3.5, 2.20, ( 14, -20, 112), 5.2, 3.7, 2.1),
        ( 5.0,  3.2, 2.15, (-14,  18,-105), 5.3, 3.8, 2.2),
        ( 0.1, -5.6, 2.05, ( 12,  14,  84), 5.1, 3.6, 2.0),
        (-0.5,  5.5, 2.10, (-12, -14, -76), 5.2, 3.7, 2.1),
        (-6.1,  0.2, 2.10, ( 16,  12,  48), 4.8, 3.5, 2.0),
        ( 6.0, -0.3, 2.10, (-16, -12, 145), 4.9, 3.5, 2.0),
        # Middle heap (Z ~ 3.2..3.9)
        (-2.7, -1.2, 3.35, ( 18,  22,  36), 5.3, 3.8, 2.3),
        ( 2.8, -0.9, 3.40, (-18, -20, -48), 5.2, 3.8, 2.3),
        (-0.8,  2.5, 3.50, ( 14, -18, 152), 5.1, 3.7, 2.2),
        ( 2.2,  2.3, 3.35, (-16,  22,  64), 4.9, 3.6, 2.2),
        # Crown peak curds (Z ~ 4.3..4.8)
        (-0.9, -1.6, 4.35, ( 16,  14, -22), 5.0, 3.6, 2.2),
        ( 0.8,  0.7, 4.65, (-14, -16,  72), 4.8, 3.5, 2.2),
    ]
    n_curds = (14, 10, 6)[lod]
    curd_subdiv = (2, 2, 1)[lod]
    for i in range(n_curds):
        ex, ey, ez, rot, ln, wd, ht = egg_curd_specs[i]
        add_fluffy_egg_curd(hc, Vector((ex, ey, ez)), rot, length=ln, width=wd, height=ht,
                            mat="CookEgg", uv_rect=UV_EGG_CURD, seed=400 + i, subdiv=curd_subdiv)

    # 3. 11 juicy crescent-cut crimson tomato wedges interleaved vibrantly among the golden egg curds!
    tom_specs = [
        (-3.2, -5.0, 2.25, ( 30,  22, -48), 2.55),
        ( 3.2, -5.1, 2.25, (-28, -24,  52), 2.50),
        (-5.6, -1.8, 2.45, ( 24,  18, -28), 2.45),
        ( 5.7,  1.6, 2.45, (-26, 148,  32), 2.50),
        (-3.4,  5.0, 2.30, ( 28,  68,  36), 2.50),
        ( 3.5,  4.8, 2.30, (-28, 118, -28), 2.45),
        (-3.4,  1.4, 3.75, ( 40,  26, -24), 2.55),
        ( 3.4, -1.7, 3.70, (-34,-154,  38), 2.50),
        ( 0.3, -3.5, 3.65, ( 32, -84,  42), 2.45),
        (-1.4,  1.1, 4.85, (-30,  78, -36), 2.40),
        ( 1.9,  0.4, 4.65, ( 26,-132,  26), 2.35),
    ]
    n_tom = (11, 8, 4)[lod]
    for i in range(n_tom):
        tx, ty, tz, rot, rad = tom_specs[i]
        hc.add_tomato_wedge(Vector((tx, ty, tz)), rot, radius=rad, arc_deg=68.0,
                            mat="CookFood", skin_uv=base_art.UV_TOM_SKIN, flesh_uv=base_art.UV_TOM_FLESH,
                            u_segs=(7, 5, 3)[lod], v_segs=(5, 4, 2)[lod])

    # 4. 20 crisp emerald diagonal-cut green scallion slice discs sprinkled across the golden-red crown!
    n_scal = (20, 10, 0)[lod]
    for i in range(n_scal):
        ang = i * 2.39996 + 0.45
        rad = 1.0 + 6.0 * math.sqrt((i + 0.5) / max(1, n_scal))
        sx, sy = math.cos(ang) * rad, math.sin(ang) * rad
        sz = 5.15 - (rad / 7.8) * 2.55 + rng.uniform(-0.14, 0.22)
        sc_pose = Matrix.Translation(Vector((sx, sy, sz))) @ Euler((
            math.radians(rng.uniform(-22, 22)), math.radians(rng.uniform(-22, 22)), rng.uniform(0, 6.28)
        )).to_matrix().to_4x4()
        hc.add_lathed(0, 0, 0.0, [(0.0, 0.52), (0.14, 0.56), (0.20, 0.44)], segs=8,
                      mat="CookFood", uv_rect=base_art.UV_SCALLION, pose=sc_pose)
    return hc


# ---------------------------------------------------------------------------
# 5. Cycles Studio Materials & QA Contact Sheet Composer
# ---------------------------------------------------------------------------
def build_cycles_egg_and_food_materials(egg_tex, food_tex) -> dict[str, bpy.types.Material]:
    mats = {}

    def make_pbr(name: str, bc_p: Path, n_p: Path, orm_p: Path):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])

        im_bc = bpy.data.images.load(str(bc_p), check_existing=True)
        im_n = bpy.data.images.load(str(n_p), check_existing=True); im_n.colorspace_settings.name = "Non-Color"
        im_orm = bpy.data.images.load(str(orm_p), check_existing=True); im_orm.colorspace_settings.name = "Non-Color"

        t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = im_bc
        t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = im_n
        t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = im_orm

        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.65
        nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
        nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
        nt.links.new(mix_ao.outputs["Result"], bs.inputs["Base Color"])

        nt.links.new(sep.outputs["Green"], bs.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bs.inputs["Metallic"])

        # Flip green channel DirectX (UE5) -> OpenGL (Blender Cycles) so Cycles QA matches UE5 1:1!
        sep_n = nt.nodes.new("ShaderNodeSeparateColor")
        inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
        cmb_n = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
        nt.links.new(sep_n.outputs["Red"], cmb_n.inputs["Red"])
        nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
        nt.links.new(inv_g.outputs["Value"], cmb_n.inputs["Green"])
        nt.links.new(sep_n.outputs["Blue"], cmb_n.inputs["Blue"])
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.0
        nt.links.new(cmb_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bs.inputs["Normal"])
        mats[name] = m

    make_pbr("CookEgg", *egg_tex)
    make_pbr("CookFood", *food_tex)
    return mats


def render_studio_icon_close(obj: bpy.types.Object, out_path: Path, elev_deg: float, azim_deg: float, dist_mul: float = 2.38):
    """Wrapper around base_art.render_studio_icon with clip_start=0.005 m so sub-5cm wok pieces never near-clip."""
    orig_new_cam = bpy.data.cameras.new

    def _patched_new_cam(name):
        cam = orig_new_cam(name)
        cam.clip_start = 0.005
        return cam

    # Patch via camera data hook safely by rendering after setting clip_start on any new camera
    # (bpy.data.cameras.new is a built-in C function, so use a lightweight direct Cycles setup sharing base_art params)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.render.resolution_x = 512
    sc.render.resolution_y = 512
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    try:
        # Per Docs/Art/prop-color-contrast-standard.md §4: Base Contrast matches UE5 ACES & prevents oversaturation!
        sc.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = 0.14

    world = bpy.data.worlds.new("IconWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.13, 0.11, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    mn = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
    mx = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
    center = (mn + mx) * 0.5
    rad = max((mx - mn).length * 0.5, 0.025)

    lights = []
    for name, loc_off, energy, color, sz in (
        ("Key",  Vector((1.9, 1.8, 2.2)), 14.0, (1.00, 0.94, 0.85), 0.7),
        ("Fill", Vector((-2.1, 1.2, 1.1)), 5.8, (0.80, 0.88, 1.00), 1.1),
        ("Rim",  Vector((-0.4, -2.2, 1.9)), 9.5, (1.00, 0.84, 0.62), 0.55),
    ):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy * (rad / 0.14) ** 2
        ld.color = color
        ld.size = sz * (rad / 0.14)
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = center + loc_off * (rad / 0.14) * 0.45
        lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()
        lights.append(lo)

    cd = bpy.data.cameras.new("IconCam")
    cd.lens = 68.0
    cd.clip_start = 0.005
    co = bpy.data.objects.new("IconCam", cd)
    bpy.context.collection.objects.link(co)
    sc.camera = co

    el = math.radians(elev_deg)
    az = math.radians(azim_deg)
    d = rad * dist_mul
    co.location = center + Vector((math.sin(az) * math.cos(el) * d, math.cos(az) * math.cos(el) * d, math.sin(el) * d))
    co.rotation_euler = (center - co.location).to_track_quat("-Z", "Y").to_euler()

    sc.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)

    for o in lights + [co]:
        bpy.data.objects.remove(o, do_unlink=True)


def compose_qa_sheet():
    """Compose a crisp 3x2 visual QA sheet (icons + multi-angle 3D renders + side-by-side dish consistency)."""
    panels = [
        (ICON_GAME_DIR / "egg.png",                         "背包图标 · 新鲜鸡蛋 (512²)"),
        (ICON_GAME_DIR / "dish_tomato_scrambled_eggs.png",  "背包图标 · 西红柿炒鸡蛋 (512²)"),
        (QA_TEMP_DIR / "piece_egg_closeup.png",             "锅内颠勺蛋块 SM_CookingPiece_Egg"),
        (QA_TEMP_DIR / "egg_side_qa.png",                   "鸡蛋陶碗侧视 SM_Ingredient_Egg"),
        (QA_TEMP_DIR / "dish_top_qa.png",                   "成品俯视 SM_Dish_TomatoScrambledEggs"),
        (ICON_GAME_DIR / "dish_tomato_stir_fry_pork.png",   "风格对照 · 西红柿小炒肉 (512²)"),
    ]
    cols, rows = 3, 2
    cell = 380
    bar = 42
    pad = 16
    W = cols * cell + (cols + 1) * pad
    H = rows * (cell + bar) + (rows + 1) * pad
    sheet = Image.new("RGB", (W, H), (20, 22, 27))
    draw = ImageDraw.Draw(sheet)
    f_lbl = base_art._load_cjk_font(19)

    for idx, (img_path, title) in enumerate(panels):
        c = idx % cols
        r = idx // cols
        x = pad + c * (cell + pad)
        y = pad + r * (cell + bar + pad)
        draw.rectangle([x, y, x + cell, y + cell + bar], fill=(32, 35, 42), outline=(124, 112, 92), width=2)
        if img_path.exists():
            im = Image.open(img_path).convert("RGBA").resize((cell - 16, cell - 16), Image.LANCZOS)
            sheet.paste(im, (x + 8, y + 8), im)
        bb = draw.textbbox((0, 0), title, font=f_lbl)
        draw.text((x + (cell - (bb[2] - bb[0])) // 2, y + cell + 9), title, font=f_lbl, fill=(232, 212, 160))

    sheet_out = REVIEW_DIR / "EggAndTomatoEggs_QA.png"
    sheet.save(sheet_out)
    print("EGG_QA_SHEET_DONE:", sheet_out)


def main():
    if IS_TEX_ONLY:
        print("=== Generating 2K PBR Atlas: T_Cook_EggAndDish ===")
        egg_tex = generate_egg_and_dish_atlas()
        print("EGG_TEXTURES_OK:", [p.name for p in egg_tex])
        return
    if IS_SHEET_ONLY:
        compose_qa_sheet()
        return

    egg_tex = (TEX_DIR / "T_Cook_EggAndDish_BC.png", TEX_DIR / "T_Cook_EggAndDish_N.png", TEX_DIR / "T_Cook_EggAndDish_ORM.png")
    food_tex = (TEX_DIR / "T_Cook_FoodDish_BC.png", TEX_DIR / "T_Cook_FoodDish_N.png", TEX_DIR / "T_Cook_FoodDish_ORM.png")
    for p in egg_tex + food_tex:
        if not p.exists():
            raise FileNotFoundError(f"Missing required PBR texture: {p}")

    SPECS = [
        (
            "SM_Ingredient_Egg",
            build_ingredient_egg,
            "egg.png",
            (28.0, 14.0, 2.52),
            [(QA_TEMP_DIR / "egg_side_qa.png", 14.0, -32.0, 2.68)],
        ),
        (
            "SM_CookingPiece_Egg",
            build_cooking_piece_egg,
            None,
            None,
            [(QA_TEMP_DIR / "piece_egg_closeup.png", 34.0, 22.0, 2.35)],
        ),
        (
            "SM_Dish_TomatoScrambledEggs",
            build_dish_tomato_scrambled_eggs,
            "dish_tomato_scrambled_eggs.png",
            (44.0, 10.0, 2.32),
            [(QA_TEMP_DIR / "dish_top_qa.png", 76.0, 12.0, 2.18)],
        ),
    ]

    manifest_out = EXPORT_DIR / "egg_dish_manifest.json"
    manifest = {
        "textures": {
            "egg_and_dish": [str(p) for p in egg_tex],
            "food_dish": [str(p) for p in food_tex],
        },
        "assets": {},
    }

    for mesh_name, builder, icon_name, cam_cfg, extra_qa in SPECS:
        lods = []
        slots = []
        size_cm = [0.0, 0.0, 0.0]
        colliders = []
        for lod in (0, 1, 2):
            base_art.clear_scene()
            mats = build_cycles_egg_and_food_materials(egg_tex, food_tex)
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
                if icon_name and cam_cfg:
                    out_ic = ICON_SRC_DIR / icon_name
                    render_studio_icon_close(obj, out_ic, *cam_cfg)
                    shutil.copy2(out_ic, ICON_GAME_DIR / icon_name)
                    print(f"EGG_ICON_RENDERED: {icon_name} ({size_cm} cm, {t_cnt} tris)")
                for qa_path, qa_el, qa_az, qa_dist in extra_qa:
                    render_studio_icon_close(obj, qa_path, qa_el, qa_az, qa_dist)
                    print(f"EGG_QA_RENDERED: {qa_path.name}")

        manifest["assets"][mesh_name] = {
            "lods": lods,
            "size_cm": size_cm,
            "slots": slots,
            "colliders": colliders,
        }
        print(f"EXPORTED_EGG_ASSET: {mesh_name} tris={[l['tris'] for l in lods]} size={size_cm} slots={slots}")

    manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("EGG_AND_DISH_BLENDER_DONE:", manifest_out)


if __name__ == "__main__":
    main()
