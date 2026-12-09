"""Blender 5.1 AAA Photorealistic Authoring — Hero 1P/3P Eating Spoon (SM_EatingSpoon).

Strictly enforces FPSGAME Prop Color & Contrast Standard (Docs/Art/prop-color-contrast-standard.md):
  - Physical linear-light albedo calibration (calibrate_fpsgame_pbr_albedo)
  - AgX - Base Contrast studio renders
  - Single-slot 2K calibrated PBR atlas combining:
      * Hand-carved oiled walnut wood handle (warm fine grain, satin grip patina)
      * Forged antique brass collar ferrule & pommel ring (lathed relief beads)
      * Hand-hammered antique pewter / burnished forged-steel deep soup bowl & S-curved neck
  - Exact UE authoring coordinates (cm):
      * Origin (0, 0, 0) = Right-hand tripod pinch grip point on upper-mid shaft
      * +X = toward scoop bowl tip (spans X = -7.6 .. +10.8 cm, total length 18.4 cm)
      * +Z = UP (concave soup hollow opens upward toward +Z)
      * Scoop center ≈ (+8.2, 0.0, -0.45) cm; mouth contact lip ≈ (+10.2, 0.0, +0.05) cm
  - 3 explicit watertight Non-Nanite LODs (LOD0 / LOD1 / LOD2) + 4-panel QA sheet:
      F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207/EatingSpoon_QA.png
"""
from __future__ import annotations

import json
import math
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
import author_heightmap_dishes as hm_art

SRC_ROOT = base_art.SRC_ROOT
TEX_DIR = SRC_ROOT / "EatingSpoon"
EXPORT_DIR = base_art.EXPORT_DIR
REVIEW_DIR = base_art.REVIEW_DIR
QA_TMP = REVIEW_DIR / "_tmp_eating_spoon_qa"

for d in (TEX_DIR, EXPORT_DIR, REVIEW_DIR, QA_TMP):
    d.mkdir(parents=True, exist_ok=True)

# Atlas UV regions (single material slot M_CookingEatingSpoon_PBR)
UV_WALNUT = (0.02, 0.02, 0.48, 0.98)
UV_PEWTER = (0.52, 0.02, 0.98, 0.66)
UV_BRASS  = (0.52, 0.70, 0.98, 0.98)


# ---------------------------------------------------------------------------
# 1. 2K Calibrated PBR Atlas — Walnut Handle + Hammered Pewter Bowl + Antique Brass Ferrule
# ---------------------------------------------------------------------------
def generate_eating_spoon_atlas() -> tuple[Path, Path, Path]:
    S = 2048
    H = S // 2
    bc = np.zeros((S, S, 3), dtype=np.float32)
    hmap = np.full((S, S), 0.5, dtype=np.float32)
    ao = np.ones((S, S), dtype=np.float32)
    rough = np.full((S, S), 0.40, dtype=np.float32)
    metal = np.zeros((S, S), dtype=np.float32)

    # ---- Left Half (X 0..1024): Rich oiled dark-walnut medieval tavern handle ----
    n_w1 = base_art._fbm(S, H, 5, 14, seed=8101)
    n_w2 = base_art._fbm(S, H, 4, 48, seed=8102)
    n_w3 = base_art._fbm(S, H, 3, 140, seed=8103)
    xv = np.linspace(0.0, 1.0, H, dtype=np.float32)[None, :]
    yv = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    rings = 0.5 + 0.5 * np.sin((yv * 22.0 + 1.6 * n_w1 + 0.45 * np.sin(xv * math.tau * 2.0)) * math.pi)
    pores = np.clip((n_w3 - 0.56) * 4.2, 0.0, 1.0)
    wear = np.exp(-((xv - 0.55) / 0.28) ** 2)
    walnut_c = np.stack([
        0.34 - 0.10 * rings - 0.05 * pores + 0.045 * wear + 0.025 * (n_w2 - 0.5),
        0.20 - 0.07 * rings - 0.035 * pores + 0.032 * wear + 0.018 * (n_w2 - 0.5),
        0.11 - 0.04 * rings - 0.020 * pores + 0.018 * wear + 0.012 * (n_w2 - 0.5),
    ], axis=-1)
    walnut_c, st_walnut = hm_art.calibrate_fpsgame_pbr_albedo(
        walnut_c, luma_scale=0.72, lin_sat=0.88, v_cap=0.46, v_floor=0.055
    )
    bc[:, :H] = walnut_c
    hmap[:, :H] = np.clip(0.5 + 0.07 * (rings - 0.5) - 0.11 * pores + 0.04 * (n_w2 - 0.5), 0.0, 1.0)
    ao[:, :H] = np.clip(0.94 - 0.20 * pores - 0.08 * rings, 0.62, 1.0)
    rough[:, :H] = np.clip(0.54 - 0.12 * wear + 0.12 * pores + 0.05 * (1.0 - rings), 0.36, 0.74)
    metal[:, :H] = 0.0

    # ---- Right-Bottom Zone (rows 0..1390 in PIL = bottom V 0..0.68 in UV -> actually V=0 is bottom row S-1!) ----
    # Note: In Blender/UE UV, V=0 is image bottom (row S-1), V=1 is image top (row 0)!
    # UV_PEWTER = V [0.02..0.66] => PIL rows [int(0.32*S) .. S]
    # UV_BRASS  = V [0.70..0.98] => PIL rows [0 .. int(0.32*S)]
    split_row = int(0.32 * S)  # row 655: above is brass (V 0.68..1.0), below is pewter (V 0.0..0.68)

    # ---- Right-Top (PIL rows 0..split_row, V 0.68..1.0): Forged Antique Brass Ferrule & Pommel ----
    bh = split_row
    n_b1 = base_art._fbm(bh, H, 5, 16, seed=8201)
    n_b2 = base_art._fbm(bh, H, 4, 64, seed=8202)
    bx = np.linspace(0.0, 1.0, H, dtype=np.float32)[None, :]
    lathe = 0.5 + 0.5 * np.sin(bx * math.pi * 64.0 + n_b1 * 1.1)
    patina_b = np.clip((n_b1 - 0.52) * 3.0, 0.0, 1.0) * 0.45
    brass_c = np.stack([
        0.68 - 0.22 * patina_b + 0.05 * lathe + 0.03 * (n_b2 - 0.5),
        0.52 - 0.19 * patina_b + 0.04 * lathe + 0.025 * (n_b2 - 0.5),
        0.24 - 0.10 * patina_b + 0.025 * lathe + 0.02 * (n_b2 - 0.5),
    ], axis=-1)
    brass_c, st_brass = hm_art.calibrate_fpsgame_pbr_albedo(
        brass_c, luma_scale=0.82, lin_sat=0.90, v_cap=0.76, v_floor=0.08
    )
    bc[:split_row, H:] = brass_c
    hmap[:split_row, H:] = np.clip(0.5 + 0.15 * (lathe - 0.5) + 0.10 * (n_b2 - 0.5) - 0.14 * patina_b, 0.0, 1.0)
    ao[:split_row, H:] = np.clip(0.95 - 0.22 * patina_b, 0.65, 1.0)
    rough[:split_row, H:] = np.clip(0.24 + 0.18 * patina_b + 0.07 * (1.0 - lathe) + 0.05 * n_b2, 0.20, 0.54)
    metal[:split_row, H:] = np.clip(0.93 - 0.15 * patina_b, 0.74, 0.97)

    # ---- Right-Bottom (PIL rows split_row..S, V 0.0..0.68): Burnished Forged Pewter / Aged Tavern Steel ----
    ph = S - split_row
    n_p1 = base_art._fbm(ph, H, 5, 16, seed=8301)
    n_p2 = base_art._fbm(ph, H, 4, 60, seed=8302)
    # Aspect-corrected isotropic subtle planishing dimples (bowl circumference ~10 cm vs length ~6.8 cm)
    gy, gx = np.mgrid[0:ph, 0:H].astype(np.float32)
    cell_x = 58.0
    cell_y = 92.0
    cy0, cx0 = np.floor(gy / cell_y).astype(np.int32), np.floor(gx / cell_x).astype(np.int32)
    min_d2 = np.full((ph, H), 10.0, dtype=np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            ny = cy0 + dy
            nx = cx0 + dx
            h1 = np.sin(ny * 127.1 + nx * 311.7) * 43758.5453
            h2 = np.sin(ny * 269.5 + nx * 183.3) * 43758.5453
            jx = (nx + 0.22 + 0.56 * (h1 - np.floor(h1))) * cell_x
            jy = (ny + 0.22 + 0.56 * (h2 - np.floor(h2))) * cell_y
            d2 = ((gx - jx) / cell_x) ** 2 + ((gy - jy) / cell_y) ** 2
            min_d2 = np.minimum(min_d2, d2)
    dimple = np.clip(1.0 - np.sqrt(min_d2) * 1.4, 0.0, 1.0)
    # Smooth micro-brushed satin luster + subtle aged patina darkening
    px_u = np.linspace(0.0, 1.0, H, dtype=np.float32)[None, :]
    brush = 0.5 + 0.5 * np.sin((px_u * 90.0 + n_p1 * 2.8) * math.pi)
    tarnish = np.clip((n_p1 - 0.50) * 2.6, 0.0, 1.0) * 0.48
    # Aged warm medieval pewter (satin gunmetal-tin, rich contrast against both dark wood & glowing soup)
    pewter_c = np.stack([
        0.46 - 0.14 * tarnish + 0.025 * dimple + 0.015 * (brush - 0.5) + 0.022 * (n_p2 - 0.5),
        0.44 - 0.135 * tarnish + 0.024 * dimple + 0.014 * (brush - 0.5) + 0.020 * (n_p2 - 0.5),
        0.40 - 0.125 * tarnish + 0.022 * dimple + 0.013 * (brush - 0.5) + 0.018 * (n_p2 - 0.5),
    ], axis=-1)
    pewter_c, st_pewter = hm_art.calibrate_fpsgame_pbr_albedo(
        pewter_c, luma_scale=0.80, lin_sat=0.86, v_cap=0.56, v_floor=0.11
    )
    bc[split_row:, H:] = pewter_c
    # Keep bowl surface silky-forged (gentle micro-hammer relief, ZERO wavy distortion on thin rim!)
    hmap[split_row:, H:] = np.clip(
        0.5 - 0.045 * dimple + 0.022 * (brush - 0.5) + 0.035 * (n_p2 - 0.5) - 0.04 * tarnish, 0.0, 1.0
    )
    ao[split_row:, H:] = np.clip(0.95 - 0.18 * tarnish - 0.04 * dimple, 0.66, 1.0)
    rough[split_row:, H:] = np.clip(0.28 + 0.18 * tarnish + 0.05 * (1.0 - dimple) + 0.04 * n_p2, 0.24, 0.54)
    metal[split_row:, H:] = np.clip(0.88 - 0.14 * tarnish, 0.72, 0.94)

    norm_vec = hm_art._height_to_dx_normal_vec(hmap, strength=1.85)
    p_bc = TEX_DIR / "T_Cook_EatingSpoon_BC.png"
    p_n = TEX_DIR / "T_Cook_EatingSpoon_N.png"
    p_orm = TEX_DIR / "T_Cook_EatingSpoon_ORM.png"
    Image.fromarray(np.clip(bc * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_bc)
    Image.fromarray(hm_art._norm_vec_to_u8(norm_vec), mode="RGB").save(p_n)
    orm = np.stack([ao, rough, metal], axis=-1)
    Image.fromarray(np.clip(orm * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(p_orm)
    print(f"EATING_SPOON_ATLAS_OK: walnut={st_walnut}, brass={st_brass}, pewter={st_pewter}")
    return p_bc, p_n, p_orm


# ---------------------------------------------------------------------------
# 2. Parametric Loft Helper for Solid Watertight Multi-Section Utensil Parts
# ---------------------------------------------------------------------------
def _sample_table(table: list[tuple], x: float) -> tuple[float, ...]:
    """C1-smooth Catmull-Rom interpolation across non-uniform stations (zero knot scallops!)."""
    if x <= table[0][0]:
        return table[0][1:]
    if x >= table[-1][0]:
        return table[-1][1:]
    n = len(table)
    ncols = len(table[0]) - 1
    for i in range(n - 1):
        x0, x1 = table[i][0], table[i + 1][0]
        if x0 <= x <= x1:
            dx = max(x1 - x0, 1e-6)
            t = (x - x0) / dx
            t2, t3 = t * t, t * t * t
            h00 = 2 * t3 - 3 * t2 + 1
            h10 = t3 - 2 * t2 + t
            h01 = -2 * t3 + 3 * t2
            h11 = t3 - t2
            out = []
            for k in range(1, ncols + 1):
                y0, y1 = table[i][k], table[i + 1][k]
                if i == 0:
                    m0 = (y1 - y0) / dx
                else:
                    m0 = (y1 - table[i - 1][k]) / max(x1 - table[i - 1][0], 1e-6)
                if i + 2 >= n:
                    m1 = (y1 - y0) / dx
                else:
                    m1 = (table[i + 2][k] - y0) / max(table[i + 2][0] - x0, 1e-6)
                # Monotone clamp so tip & neck never overshoot or invert
                sec = (y1 - y0) / dx
                if m0 * sec <= 0.0:
                    m0 = 0.0
                else:
                    m0 = math.copysign(min(abs(m0), 2.5 * abs(sec)), sec)
                if m1 * sec <= 0.0:
                    m1 = 0.0
                else:
                    m1 = math.copysign(min(abs(m1), 2.5 * abs(sec)), sec)
                out.append(h00 * y0 + h10 * dx * m0 + h01 * y1 + h11 * dx * m1)
            return tuple(out)
    return table[-1][1:]


def _add_lofted_tube(
    hc: base_art.HighCraftMesh,
    rings_ue: list[list[tuple[float, float, float]]],
    uv_rect: tuple[float, float, float, float],
    mat_name: str,
    cap_start: bool = True,
    cap_end: bool = True,
) -> None:
    """Create a watertight smooth-shaded tube from cross-section rings in UE cm coords."""
    mi = hc._mat_idx(mat_name)
    u0, v0, u1, v1 = uv_rect
    n_rows = len(rings_ue)
    n_cols = len(rings_ue[0])
    bm_rings = []
    for r_i, ring in enumerate(rings_ue):
        bm_rings.append([hc.bm.verts.new(base_art.ue_to_bl(x, y, z)) for (x, y, z) in ring])

    for r_i in range(n_rows - 1):
        fu0 = u0 + (u1 - u0) * (r_i / max(n_rows - 1, 1))
        fu1 = u0 + (u1 - u0) * ((r_i + 1) / max(n_rows - 1, 1))
        for c_i in range(n_cols):
            cn = (c_i + 1) % n_cols
            fv0 = v0 + (v1 - v0) * (c_i / n_cols)
            fv1 = v0 + (v1 - v0) * ((c_i + 1) / n_cols)
            v_a = bm_rings[r_i][c_i]
            v_b = bm_rings[r_i + 1][c_i]
            v_c = bm_rings[r_i + 1][cn]
            v_d = bm_rings[r_i][cn]
            try:
                f = hc.bm.faces.new((v_a, v_b, v_c, v_d))
                f.smooth = True
                f.material_index = mi
                uvs = ((fu0, fv0), (fu1, fv0), (fu1, fv1), (fu0, fv1))
                for loop, uv in zip(f.loops, uvs):
                    loop[hc.uv_layer].uv = uv
            except ValueError:
                pass

    if cap_start:
        cx = sum(p[0] for p in rings_ue[0]) / n_cols
        cy = sum(p[1] for p in rings_ue[0]) / n_cols
        cz = sum(p[2] for p in rings_ue[0]) / n_cols
        vc = hc.bm.verts.new(base_art.ue_to_bl(cx, cy, cz))
        for c_i in range(n_cols):
            cn = (c_i + 1) % n_cols
            try:
                f = hc.bm.faces.new((vc, bm_rings[0][cn], bm_rings[0][c_i]))
                f.smooth = True
                f.material_index = mi
                for loop in f.loops:
                    loop[hc.uv_layer].uv = (u0, 0.5 * (v0 + v1))
            except ValueError:
                pass

    if cap_end:
        cx = sum(p[0] for p in rings_ue[-1]) / n_cols
        cy = sum(p[1] for p in rings_ue[-1]) / n_cols
        cz = sum(p[2] for p in rings_ue[-1]) / n_cols
        vc = hc.bm.verts.new(base_art.ue_to_bl(cx, cy, cz))
        for c_i in range(n_cols):
            cn = (c_i + 1) % n_cols
            try:
                f = hc.bm.faces.new((vc, bm_rings[-1][c_i], bm_rings[-1][cn]))
                f.smooth = True
                f.material_index = mi
                for loop in f.loops:
                    loop[hc.uv_layer].uv = (u1, 0.5 * (v0 + v1))
            except ValueError:
                pass


# ---------------------------------------------------------------------------
# 3. Hero Eating Spoon Geometry (3 Watertight LODs)
# ---------------------------------------------------------------------------
def build_eating_spoon(lod: int = 0) -> "bpy.types.Object":
    """SM_EatingSpoon — 18.4 cm crafted medieval tavern soup spoon.
    Origin (0, 0, 0) sits dead-center on the ergonomic grip waist (+X toward scoop, +Z up).
    """
    hc = base_art.HighCraftMesh("SM_EatingSpoon")
    sides_handle = (28, 16, 10)[lod]
    sides_ferrule = (32, 18, 10)[lod]
    sides_bowl = (44, 24, 14)[lod]

    # --- A. Hand-carved oiled walnut handle: X = -7.35 .. +3.10 cm ---
    # Table: (x, half_w_y, half_h_z, center_z, facet_blend)
    # Gentle ergonomic arch: rises softly under the index finger & tapers cleanly into the brass ferrule
    handle_stations = [
        (-7.35, 0.24, 0.16, -0.34, 0.10),
        (-7.18, 0.56, 0.34, -0.32, 0.15),
        (-6.75, 0.80, 0.44, -0.28, 0.25),
        (-5.80, 0.83, 0.45, -0.22, 0.35),
        (-4.40, 0.72, 0.42, -0.14, 0.35),
        (-2.60, 0.59, 0.39, -0.06, 0.30),
        (-0.80, 0.52, 0.37, -0.01, 0.25),
        ( 0.00, 0.51, 0.37,  0.00, 0.22),  # <-- exact grip origin (0,0,0), Ø ~1.02 x 0.74 cm
        ( 1.20, 0.53, 0.37,  0.04, 0.20),
        ( 2.35, 0.58, 0.39,  0.09, 0.12),
        ( 3.10, 0.55, 0.38,  0.12, 0.05),
    ]
    n_h_rows = (28, 15, 9)[lod]
    xs_h = np.linspace(handle_stations[0][0], handle_stations[-1][0], n_h_rows)
    h_rings = []
    for x in xs_h:
        hw, hh, cz, facet = _sample_table(handle_stations, float(x))
        ring = []
        for j in range(sides_handle):
            a = math.tau * j / sides_handle
            c, s = math.cos(a), math.sin(a)
            # Subtle warm hand-carved octagonal softness (still very smooth & organic)
            oct_mod = 1.0 + 0.028 * facet * math.cos(8.0 * a)
            # Slight flattened belly on bottom so spoon feels balanced in fingers
            z_mod = hh * s * (0.94 if s < 0 else 1.04)
            ring.append((float(x), hw * c * oct_mod, cz + z_mod * oct_mod))
        h_rings.append(ring)
    _add_lofted_tube(hc, h_rings, UV_WALNUT, "CookEatingSpoon", cap_start=True, cap_end=True)

    # --- B. Forged Antique Brass Pommel Cap (X = -7.60 .. -6.92 cm) ---
    pommel_stations = [
        (-7.60, 0.12, 0.10, -0.35),
        (-7.52, 0.38, 0.25, -0.34),
        (-7.35, 0.58, 0.37, -0.33),
        (-7.15, 0.68, 0.41, -0.31),
        (-7.00, 0.72, 0.42, -0.30),
        (-6.92, 0.67, 0.39, -0.29),
    ]
    n_p_rows = (10, 6, 4)[lod]
    xs_p = np.linspace(pommel_stations[0][0], pommel_stations[-1][0], n_p_rows)
    p_rings = []
    for x in xs_p:
        hw, hh, cz = _sample_table(pommel_stations, float(x))
        ring = []
        for j in range(sides_ferrule):
            a = math.tau * j / sides_ferrule
            ring.append((float(x), hw * math.cos(a), cz + hh * math.sin(a)))
        p_rings.append(ring)
    _add_lofted_tube(hc, p_rings, UV_BRASS, "CookEatingSpoon", cap_start=True, cap_end=True)

    # --- C. Forged Antique Brass Collar Ferrule with Double Turned Beads (X = +2.78 .. +4.12 cm) ---
    ferrule_stations = [
        (2.78, 0.56, 0.39, 0.11),
        (2.86, 0.65, 0.46, 0.115),  # rear turned bead
        (2.96, 0.60, 0.42, 0.12),
        (3.15, 0.61, 0.43, 0.125),
        (3.45, 0.60, 0.42, 0.13),   # waist band
        (3.75, 0.58, 0.41, 0.13),
        (3.92, 0.62, 0.44, 0.125),  # front turned bead
        (4.04, 0.56, 0.39, 0.12),
        (4.12, 0.46, 0.32, 0.115),
    ]
    n_f_rows = (16, 9, 6)[lod]
    xs_f = np.linspace(ferrule_stations[0][0], ferrule_stations[-1][0], n_f_rows)
    f_rings = []
    for x in xs_f:
        hw, hh, cz = _sample_table(ferrule_stations, float(x))
        ring = []
        for j in range(sides_ferrule):
            a = math.tau * j / sides_ferrule
            ring.append((float(x), hw * math.cos(a), cz + hh * math.sin(a)))
        f_rings.append(ring)
    _add_lofted_tube(hc, f_rings, UV_BRASS, "CookEatingSpoon", cap_start=True, cap_end=True)

    # --- D. Forged Pewter Neck + Deep Ergonomic Concave Soup Bowl (X = +3.95 .. +10.80 cm) ---
    # Continuous solid manifold tube whose upper half smoothly transitions from crowned metal neck
    # into a deep round-lipped concave soup basin!
    # Columns: (x, half_w_y, edge_z, top_center_z, bottom_center_z)
    # Note: where top_center_z < edge_z, the top surface forms a deep concave soup bowl!
    metal_stations = [
        # Forged stem / ergonomic S-crank emerging from brass ferrule
        ( 3.95, 0.44,  0.12,  0.40, -0.18),
        ( 4.35, 0.38,  0.14,  0.39, -0.12),
        ( 4.85, 0.36,  0.16,  0.38, -0.06),
        ( 5.30, 0.42,  0.12,  0.30, -0.12),
        # Shoulder flare into soup bowl
        ( 5.65, 0.68,  0.04,  0.10, -0.26),
        ( 6.05, 1.08, -0.02, -0.32, -0.58),
        ( 6.60, 1.48, -0.04, -0.78, -0.98),
        ( 7.30, 1.72, -0.02, -1.04, -1.24),
        ( 8.05, 1.80,  0.00, -1.12, -1.32),  # widest & deepest soup pocket (Ø 3.60 cm, inner depth 1.12 cm)
        ( 8.80, 1.72,  0.04, -1.00, -1.20),
        ( 9.45, 1.48,  0.08, -0.74, -0.94),
        (10.00, 1.12,  0.12, -0.40, -0.60),
        (10.42, 0.72,  0.15, -0.10, -0.28),
        (10.68, 0.36,  0.16,  0.08, -0.04),
        (10.80, 0.12,  0.16,  0.15,  0.09),  # smooth rounded front tip lip
    ]
    n_m_rows = (42, 22, 13)[lod]
    xs_m = np.linspace(metal_stations[0][0], metal_stations[-1][0], n_m_rows)
    m_rings = []
    for x in xs_m:
        hw, ez, tz, bz = _sample_table(metal_stations, float(x))
        basin = max(0.0, min(1.0, (float(x) - 5.45) / 0.85))
        ring = []
        for j in range(sides_bowl):
            a = math.tau * j / sides_bowl
            c, s = math.cos(a), math.sin(a)
            y = hw * c
            if s >= 0.0:
                if tz >= ez:
                    # Crowned top surface on the neck
                    z = ez + (tz - ez) * (s ** 0.85)
                else:
                    # Silky C1-smooth rolled lip sweeping cleanly into deep concave soup floor!
                    lip = 0.055 * basin
                    z = ez + lip * s * (1.0 - s) * 2.6 - (ez - tz) * (s * s)
            else:
                # Smooth rounded convex belly under the bowl
                ab_s = -s
                z = ez - (ez - bz) * (ab_s ** 0.92)
            ring.append((float(x), y, z))
        m_rings.append(ring)
    _add_lofted_tube(hc, m_rings, UV_PEWTER, "CookEatingSpoon", cap_start=True, cap_end=True)

    return hc


# ---------------------------------------------------------------------------
# 4. Studio Material Setup & AgX - Base Contrast QA Renders
# ---------------------------------------------------------------------------
def _make_blender_pbr_mat(name: str, p_bc: Path, p_n: Path, p_orm: Path) -> "bpy.types.Material":
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = bpy.data.images.load(str(p_bc))
    tex_bc.image.colorspace_settings.name = "sRGB"
    nt.links.new(tex_bc.outputs["Color"], bsdf.inputs["Base Color"])

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = bpy.data.images.load(str(p_orm))
    tex_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = bpy.data.images.load(str(p_n))
    tex_n.image.colorspace_settings.name = "Non-Color"
    inv_g = nt.nodes.new("ShaderNodeSeparateColor")
    comb = nt.nodes.new("ShaderNodeCombineColor")
    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    sub.inputs[0].default_value = 1.0
    nt.links.new(tex_n.outputs["Color"], inv_g.inputs["Color"])
    nt.links.new(inv_g.outputs["Red"], comb.inputs["Red"])
    nt.links.new(inv_g.outputs["Green"], sub.inputs[1])
    nt.links.new(sub.outputs["Value"], comb.inputs["Green"])
    nt.links.new(inv_g.outputs["Blue"], comb.inputs["Blue"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(comb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _setup_studio_scene() -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 960
    scene.render.resolution_y = 720
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.08

    # Soft dark tavern charcoal backdrop & properly exposed 3-point softbox lighting
    world = bpy.data.worlds.new("SpoonQAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.032, 0.028, 0.025, 1.0)
        bg.inputs[1].default_value = 0.35

    # Matte dark tavern slate pedestal plane beneath the spoon
    bpy.ops.mesh.primitive_plane_add(size=1.4, location=(0.0, 0.0, -0.016))
    plane = bpy.context.active_object
    pmat = bpy.data.materials.new("PedestalSlate")
    pmat.use_nodes = True
    bsdf = pmat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.045, 0.041, 0.038, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.82
    plane.data.materials.append(pmat)

    # Calibrated 3-point soft tavern lighting (Docs/Art/prop-color-contrast-standard.md)
    lights = [
        ("Key",  ( 0.24, -0.28, 0.34), (1.00, 0.95, 0.88), 6.2, 0.32),
        ("Fill", (-0.30, -0.18, 0.22), (0.84, 0.90, 0.98), 2.2, 0.42),
        ("Rim",  (-0.08,  0.34, 0.24), (1.00, 0.88, 0.72), 4.2, 0.24),
    ]
    for lname, loc, col, energy, size in lights:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.color = col
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(lname, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = Vector((0.02, 0.0, 0.0)) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _render_view(cam_loc: tuple[float, float, float], target: tuple[float, float, float], lens: float, out_path: Path) -> None:
    cam_data = bpy.data.cameras.new("QACam")
    cam_data.lens = lens
    cam_obj = bpy.data.objects.new("QACam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = cam_loc
    direction = Vector(target) - Vector(cam_loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam_obj
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.cameras.remove(cam_data, do_unlink=True)


def run_blender_build_and_qa() -> None:
    p_bc = TEX_DIR / "T_Cook_EatingSpoon_BC.png"
    p_n = TEX_DIR / "T_Cook_EatingSpoon_N.png"
    p_orm = TEX_DIR / "T_Cook_EatingSpoon_ORM.png"
    if not (p_bc.exists() and p_n.exists() and p_orm.exists()):
        raise FileNotFoundError("Run with --gen-textures first!")

    # 1. Build & export 3 explicit LODs (clean FBX matching UE scale 1 cm, origin preserved!)
    manifest = {"assets": {}}
    lods = []
    size_cm = None
    for lod in (0, 1, 2):
        base_art.clear_scene()
        mat_spoon = _make_blender_pbr_mat("CookEatingSpoon", p_bc, p_n, p_orm)
        obj = build_eating_spoon(lod=lod).finish({"CookEatingSpoon": mat_spoon}, seat_z0=False)
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        fbx_path = EXPORT_DIR / f"SM_EatingSpoon_LOD{lod}.fbx"
        base_art.export_fbx(obj, fbx_path)
        if lod == 0:
            xs = [v.co.x * 100.0 for v in obj.data.vertices]
            ys = [v.co.y * 100.0 for v in obj.data.vertices]
            zs = [v.co.z * 100.0 for v in obj.data.vertices]
            size_cm = [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs) - min(zs), 2)]
        lods.append({"lod": lod, "file": str(fbx_path), "tris": tris})
        print(f"EXPORTED {fbx_path.name}: tris={tris}, size_cm={size_cm}", flush=True)

    manifest["assets"]["SM_EatingSpoon"] = {
        "lods": lods,
        "size_cm": size_cm,
        "slots": ["CookEatingSpoon"],
        "colliders": [
            {"center": [1.6, 0.0, -0.2], "size": [18.6, 3.8, 2.0], "yaw": 0.0},
        ],
    }
    man_path = EXPORT_DIR / "eating_spoon_manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    # Save audit metadata
    (TEX_DIR / "eating_spoon_meta.json").write_text(json.dumps({
        "lods": lods,
        "size_cm": size_cm,
        "grip_origin_cm": [0.0, 0.0, 0.0],
        "scoop_center_cm": [8.2, 0.0, -0.45],
        "mouth_lip_cm": [10.2, 0.0, 0.05],
    }, indent=2), encoding="utf-8")

    # 2. Render 4-panel studio QA views (AgX - Base Contrast)
    base_art.clear_scene()
    _setup_studio_scene()
    mat_spoon = _make_blender_pbr_mat("CookEatingSpoon", p_bc, p_n, p_orm)
    spoon_obj = build_eating_spoon(lod=0).finish({"CookEatingSpoon": mat_spoon}, seat_z0=False)

    # Panel 1: Hero 3/4 Beauty (full 18.4 cm silhouette framed cleanly!)
    _render_view((0.14, -0.26, 0.16), (0.016, 0.0, -0.002), 54.0, QA_TMP / "p1_hero.png")
    # Panel 2: Side S-Curve Profile (full silhouette from pommel to scoop tip)
    _render_view((0.016, -0.32, 0.016), (0.016, 0.0, -0.003), 56.0, QA_TMP / "p2_side.png")
    # Panel 3: Close-up Scoop Bowl + Brass Ferrule Detail
    _render_view((0.088, -0.105, 0.115), (0.072, 0.0, -0.003), 72.0, QA_TMP / "p3_bowl.png")

    # Panel 4: Scale & Pairing Preview with SM_Dish_VegetableMeatSoup at 0.72x held scale!
    soup_fbx = EXPORT_DIR / "SM_Dish_VegetableMeatSoup_LOD0.fbx"
    if soup_fbx.exists():
        bpy.ops.import_scene.fbx(filepath=str(soup_fbx))
        imported = [o for o in bpy.context.selected_objects if o.type == "MESH"]
        clay_dir = SRC_ROOT / "ClayPotAndSoup"
        mat_bowl = _make_blender_pbr_mat(
            "CookClayPot_Preview",
            clay_dir / "T_Cook_ClayPot_BC.png",
            clay_dir / "T_Cook_ClayPot_N.png",
            clay_dir / "T_Cook_ClayPot_ORM.png",
        )
        mat_soup = _make_blender_pbr_mat(
            "DishVegMeatSoup_Preview",
            clay_dir / "T_Dish_VegMeatSoup_BC.png",
            clay_dir / "T_Dish_VegMeatSoup_N.png",
            clay_dir / "T_Dish_VegMeatSoup_ORM.png",
        )
        for o in imported:
            o.scale = (0.72, 0.72, 0.72)
            o.location = (0.0, 0.0, -0.016)
            for idx_m, slot in enumerate(o.material_slots):
                if slot.material and "Soup" in slot.material.name:
                    slot.material = mat_soup
                else:
                    slot.material = mat_bowl if idx_m == 0 else mat_soup
        # Position spoon dipping naturally over/into the soup bowl rim!
        spoon_obj.location = (0.082, -0.025, 0.060)
        spoon_obj.rotation_euler = Euler((math.radians(8.0), math.radians(24.0), math.radians(158.0)), "XYZ")
        _render_view((0.05, -0.35, 0.25), (0.01, 0.0, 0.025), 54.0, QA_TMP / "p4_pair.png")
    else:
        _render_view((-0.14, 0.18, 0.16), (0.01, 0.0, 0.0), 62.0, QA_TMP / "p4_pair.png")

    print("EATING_SPOON_BLENDER_QA_DONE", flush=True)


def compose_qa_sheet() -> None:
    panels = [
        (QA_TMP / "p1_hero.png", "1. Hero 3/4 Beauty (Walnut + Antique Brass + Hammered Pewter)"),
        (QA_TMP / "p2_side.png", "2. Side S-Curve Profile (18.4 cm, Origin=Grip Waist)"),
        (QA_TMP / "p3_bowl.png", "3. Scoop Bowl & Brass Ferrule Close-Up (2K Calibrated PBR)"),
        (QA_TMP / "p4_pair.png", "4. Scale Check w/ 0.72x Hand-Held Vegetable Meat Soup Bowl"),
    ]
    W, H = 960, 720
    pad, hdr = 18, 44
    sheet = Image.new("RGB", (W * 2 + pad * 3, H * 2 + pad * 3 + hdr), (18, 19, 22))
    draw = ImageDraw.Draw(sheet)
    font_h = base_art._load_cjk_font(24)
    font_l = base_art._load_cjk_font(18)
    draw.text((pad, 10), "SM_EatingSpoon — Hero 1P/3P Eating Spoon Visual QA (AgX - Base Contrast)", fill=(235, 226, 206), font=font_h)
    for idx, (path, label) in enumerate(panels):
        col, row = idx % 2, idx // 2
        x0 = pad + col * (W + pad)
        y0 = hdr + pad + row * (H + pad)
        if path.exists():
            im = Image.open(path).convert("RGB").resize((W, H), Image.LANCZOS)
            sheet.paste(im, (x0, y0))
        draw.rectangle((x0, y0, x0 + W, y0 + 30), fill=(14, 15, 18))
        draw.text((x0 + 10, y0 + 5), label, fill=(224, 212, 188), font=font_l)
    out = REVIEW_DIR / "EatingSpoon_QA.png"
    sheet.save(out)
    print(f"EATING_SPOON_SHEET_SAVED: {out}")


if __name__ == "__main__":
    if IS_TEX_ONLY:
        generate_eating_spoon_atlas()
    elif IS_SHEET_ONLY:
        compose_qa_sheet()
    else:
        run_blender_build_and_qa()
