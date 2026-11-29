"""Blender 5.1 procedural 3A Ruined Quarry Camp builder for QuarryCamp-R3.

Upgraded to true 3A ruined craftsmanship (matching Restored R3 architecture!):
  - Organic layered slate-shingle ruined roofs with asymmetric jagged torn shingle teeth & splintered rafters (zero Lego cuts!)
  - Crumbling stepped-quoin chimneys missing upper courses + tumbled chimney stones around base
  - Crooked nailed window boarding planks + half-detached shutters hanging from bent iron strap hinges
  - Ruined Mason Workshop w/ listing pyramidal riveted forge hood, cold broken forge & collapsed east canopy
  - Ruined 2-story Worker Shelter w/ overturned iron hearth cauldron, cold fireplace & breached 2F slate roof
  - Ruined Heavy Derrick w/ shattered 3-piece split fallen limestone block & radiating spall fragments
  - Sculpted jagged limestone rubble mounds (StoneRubblePileA/B) with splintered oak timbers & cracked slate shards!
"""
import json
import math
import sys
from pathlib import Path

import bpy

TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
sys.path.insert(0, str(PROPS_LIB))
sys.path.insert(0, str(TOOLS))

import props_geom as pg
import build_lumber_mill_arch as lm_arch
import build_quarry_camp_arch as q_arch

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryCamp-R1/RuinedFBX")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_quarry_debris(b: pg.AssetBuilder, prefix: str, cx: float, cy: float, z_base: float,
                      count: int = 12, spread: float = 95.0, include_stones: bool = True):
    """100% grounded sculpted limestone chunks, fallen slate shingles & splintered quarry beams (ZERO floating ends!)."""
    rng = b.rng
    for k in range(count):
        ang = rng.uniform(0.0, math.tau)
        r = rng.uniform(8.0, spread)
        px = cx + r * math.cos(ang)
        py = cy + r * math.sin(ang)
        yaw = rng.uniform(0.0, 360.0)
        kind = k % (4 if include_stones else 3)
        if kind == 3:
            sx = rng.uniform(22.0, 48.0)
            sy = rng.uniform(18.0, 38.0)
            sz = rng.uniform(14.0, 26.0)
            rx, ry = rng.uniform(-8.0, 8.0), rng.uniform(-8.0, 8.0)
            drop = 0.5 * (sx * abs(math.sin(math.radians(ry))) + sy * abs(math.sin(math.radians(rx))))
            mat_s = "Footing" if k % 3 == 0 else ("Stone" if k % 2 == 0 else "LimeStone")
            q_arch.add_ashlar_block(
                b, f"{prefix}_St_{k}", (px, py, z_base + sz * 0.5 - drop - 4.5), (sx, sy, sz),
                mat=mat_s, rot_deg=(rx, ry, yaw), bevel_cm=1.1, chip_amp_cm=1.2,
            )
        elif kind == 0:
            sx = rng.uniform(26.0, 50.0)
            sy = rng.uniform(18.0, 34.0)
            sz = rng.uniform(4.2, 6.8)
            rx, ry = rng.uniform(-6.0, 6.0), rng.uniform(-6.0, 6.0)
            drop = 0.5 * (sx * abs(math.sin(math.radians(ry))) + sy * abs(math.sin(math.radians(rx))))
            b.block(f"{prefix}_Sl_{k}", (px, py, z_base + sz * 0.5 - drop - 2.5), (sx, sy, sz),
                    mat="Slate", rot_deg=(rx, ry, yaw), bevel_cm=0.35, segments=1)
        elif kind == 1:
            sx = rng.uniform(54.0, 118.0)
            sy = rng.uniform(10.0, 15.0)
            sz = rng.uniform(8.0, 12.0)
            rx, ry = rng.uniform(-3.5, 3.5), rng.uniform(-4.0, 4.0)
            drop = 0.5 * (sx * abs(math.sin(math.radians(ry))) + sy * abs(math.sin(math.radians(rx))))
            b.block(f"{prefix}_Bm_{k}", (px, py, z_base + sz * 0.5 - drop - 2.5), (sx, sy, sz),
                    mat="DarkWood" if k % 2 == 0 else "Oak", rot_deg=(rx, ry, yaw), bevel_cm=0.25, segments=1)
        else:
            sx = rng.uniform(22.0, 42.0)
            sy = rng.uniform(16.0, 32.0)
            sz = rng.uniform(8.0, 14.0)
            rx, ry = rng.uniform(-7.0, 7.0), rng.uniform(-7.0, 7.0)
            drop = 0.5 * (sx * abs(math.sin(math.radians(ry))) + sy * abs(math.sin(math.radians(rx))))
            b.block(f"{prefix}_Pl_{k}", (px, py, z_base + sz * 0.5 - drop - 3.0), (sx, sy, sz),
                    mat="Lime", rot_deg=(rx, ry, yaw), bevel_cm=0.4, segments=1)


def add_clipped_ruined_gable(
    b: pg.AssetBuilder, label: str, axis: str, pos: float,
    full_u0: float, full_u1: float, keep_u0: float, keep_u1: float,
    z_base: float, z_peak: float, thick: float = 19.6, mat: str = "Lime",
):
    """Partial ruined gable strictly clipped UNDER the true pitched roof plane -> NEVER pokes through slate!"""
    mid = 0.5 * (full_u0 + full_u1)
    half = max(1.0, 0.5 * (full_u1 - full_u0))
    rise = (z_peak - 10.0) - z_base
    if rise <= 12.0 or keep_u1 <= keep_u0 + 20.0:
        return

    def z_roof(u: float) -> float:
        return z_base + rise * max(0.0, 1.0 - abs(u - mid) / half)

    us = [keep_u0]
    if keep_u0 < mid < keep_u1:
        us.append(mid)
    us.append(keep_u1)
    ht = 0.5 * thick
    for si in range(len(us) - 1):
        ua, ub = us[si], us[si + 1]
        za, zb = z_roof(ua), z_roof(ub)
        if max(za, zb) <= z_base + 4.0:
            continue
        if axis == "X":
            pts = [
                (pos - ht, ua, z_base), (pos - ht, ub, z_base), (pos - ht, ub, max(z_base + 2.0, zb)), (pos - ht, ua, max(z_base + 2.0, za)),
                (pos + ht, ua, z_base), (pos + ht, ub, z_base), (pos + ht, ub, max(z_base + 2.0, zb)), (pos + ht, ua, max(z_base + 2.0, za)),
            ]
        else:
            pts = [
                (ua, pos - ht, z_base), (ub, pos - ht, z_base), (ub, pos - ht, max(z_base + 2.0, zb)), (ua, pos - ht, max(z_base + 2.0, za)),
                (ua, pos + ht, z_base), (ub, pos + ht, z_base), (ub, pos + ht, max(z_base + 2.0, zb)), (ua, pos + ht, max(z_base + 2.0, za)),
            ]
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        obj = b._new_mesh_obj(f"{label}_{si}", pts, faces, mat)
        b._bake_smooth(obj, 35.0)
        b._uv_box(obj, long_axis=2)


def add_organic_ruined_roof_x(
    b: pg.AssetBuilder, prefix: str, x0: float, x1: float, y0: float, y1: float,
    z_eave: float, z_ridge: float, eave_overhang: float = 66.0,
    gable_neg: float = 54.0, gable_pos: float = 54.0,
    breach_front=(0.28, 0.76), breach_back=(0.44, 0.80), n_trusses: int = 4, n_courses: int = 6,
):
    """3A Organic layered slate-shingle ruined roof along X: 6 overlapping courses torn at staggered organic
    lengths around the breach (ZERO Lego rectangular stair-cuts!), exposing splintered rafters & purlins!"""
    rise = z_ridge - z_eave
    cy = 0.5 * (y0 + y1)
    span_half = 0.5 * (y1 - y0)
    slope_run = span_half + eave_overhang
    slope_angle = math.degrees(math.atan2(rise, span_half))
    slope_len = math.hypot(slope_run, slope_run * (rise / span_half)) - 1.5
    z_drop = eave_overhang * (rise / span_half)
    sin_a = math.sin(math.radians(slope_angle))
    cos_a = math.cos(math.radians(slope_angle))

    rx0, rx1 = x0 - gable_neg, x1 + gable_pos
    total_len = rx1 - rx0
    course_len = (slope_len / n_courses) + 9.0

    # Asymmetric staggered organic tear offsets per shingle course (in cm) -> jagged authentic broken slate!
    tear_l = [12.0, 44.0, -8.0, 62.0, 28.0, 74.0]
    tear_r = [-48.0, -14.0, -64.0, -26.0, 8.0, -34.0]

    for side, (bu0, bu1) in ((1, breach_front), (-1, breach_back)):
        bx0 = rx0 + total_len * bu0
        bx1 = rx0 + total_len * bu1
        for ci in range(n_courses):
            f_mid = (ci + 0.5) / n_courses
            y_c = cy + side * (f_mid * slope_run + 1.0)
            z_c = z_ridge - f_mid * (rise + z_drop) + 9.2
            lift_n = 1.4 + (0.35 if ci % 2 == 0 else 0.0)
            ya = y_c + side * lift_n * sin_a
            za = z_c + lift_n * cos_a
            # Left surviving shingle course ending jaggedly at bx0 + tear_l[ci]
            lx1 = min(bx1 - 45.0, bx0 + tear_l[ci % len(tear_l)] * (1.0 if side > 0 else 0.75))
            if lx1 - rx0 > 24.0:
                b.block(f"{prefix}_CL_{side}_{ci}", (0.5 * (rx0 + lx1), ya, za), (lx1 - rx0, course_len, 5.2),
                        mat="Slate", rot_deg=(-side * (slope_angle - 1.6), 0.0, 0.0), bevel_cm=0.35, segments=1)
            # Right surviving shingle course starting jaggedly at bx1 + tear_r[ci]
            rx_s = max(lx1 + 35.0, bx1 + tear_r[ci % len(tear_r)] * (1.0 if side > 0 else 0.85))
            if rx1 - rx_s > 24.0:
                b.block(f"{prefix}_CR_{side}_{ci}", (0.5 * (rx_s + rx1), ya, za), (rx1 - rx_s, course_len, 5.2),
                        mat="Slate", rot_deg=(-side * (slope_angle - 1.6), 0.0, 0.0), bevel_cm=0.35, segments=1)

        # Surviving fascia segments on intact wings
        y_eave = cy + side * (span_half + eave_overhang - 2.0)
        if bx0 > rx0 + 30.0:
            b.block(f"{prefix}_FasA_{side}", (0.5 * (rx0 + bx0 + 40.0), y_eave, z_eave - z_drop - 6.0),
                    (bx0 + 40.0 - rx0, 5.0, 16.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        if rx1 > bx1 + 30.0:
            b.block(f"{prefix}_FasB_{side}", (0.5 * (bx1 - 15.0 + rx1), y_eave, z_eave - z_drop - 6.0),
                    (rx1 - (bx1 - 15.0), 5.0, 16.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        # Jagged protruding purlin stubs
        p_y = cy + side * span_half * 0.5
        p_z = z_eave + rise * 0.5 - 14.0
        if bx0 > rx0 + 30.0:
            b.block(f"{prefix}_PurA_{side}", (0.5 * (rx0 + bx0 + 54.0), p_y, p_z),
                    (bx0 + 54.0 - rx0, 12.0, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        if rx1 > bx1 + 30.0:
            b.block(f"{prefix}_PurB_{side}", (0.5 * (bx1 - 46.0 + rx1), p_y, p_z),
                    (rx1 - (bx1 - 46.0), 12.0, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)

    fb0 = rx0 + total_len * breach_front[0]
    fb1 = rx0 + total_len * breach_front[1]
    for rtag, a, c in (("R1", rx0 + 8.0, fb0 + 46.0), ("R2", fb1 - 36.0, rx1 - 8.0)):
        if c - a > 30.0:
            b.block(f"{prefix}_{rtag}_Beam", (0.5 * (a + c), cy, z_ridge - 16.0), (c - a, 14.0, 20.0), mat="DarkWood", bevel_cm=0.25, segments=1)
            b.block(f"{prefix}_{rtag}_Cap", (0.5 * (a + c), cy, z_ridge + 12.0), (c - a, 24.0, 11.0), mat="Slate", bevel_cm=0.45, segments=1)

    xs = [x0 + 68.0 + k * ((x1 - x0 - 136.0) / max(1, n_trusses - 1)) for k in range(n_trusses)]
    for ti, tx in enumerate(xs):
        b.block(f"{prefix}_Tie_{ti}", (tx, cy, z_eave - 12.0), (15.0, (y1 - y0) - 34.0, 18.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        in_breach = (fb0 - 20.0 <= tx <= fb1 + 20.0)
        if not in_breach:
            b.block(f"{prefix}_KP_{ti}", (tx, cy, z_eave + rise * 0.5 - 12.0), (12.0, 11.0, rise - 26.0), mat="DarkWood", bevel_cm=0.2, segments=1)
        else:
            b.block(f"{prefix}_KP_{ti}", (tx, cy, z_eave + 30.0), (12.0, 11.0, 74.0), mat="DarkWood", rot_deg=(3.5, -2.5, 0.0), bevel_cm=0.2, segments=1)
        for s in (-1, 1):
            if in_breach and s == 1:
                b.beam(f"{prefix}_RafBrkA_{ti}",
                       (tx, cy + s * (span_half + eave_overhang * 0.55), z_eave - z_drop * 0.55 - 10.0),
                       (tx, cy + s * (span_half * 0.50), z_eave + rise * 0.42), 11.0, 12.0, mat="DarkWood")
                b.beam(f"{prefix}_RafBrkB_{ti}",
                       (tx, cy + s * (span_half * 0.50), z_eave + rise * 0.42),
                       (tx + 8.0, cy + s * 14.0, z_eave - 6.0), 10.5, 11.5, mat="DarkWood")
            else:
                b.beam(f"{prefix}_Raf_{ti}_{s}",
                       (tx, cy + s * (span_half + eave_overhang * 0.65), z_eave - z_drop * 0.65 - 10.0),
                       (tx, cy + s * 8.0, z_ridge - 14.0), 11.0, 12.0, mat="DarkWood")


def add_organic_ruined_roof_y(
    b: pg.AssetBuilder, prefix: str, x0: float, x1: float, y0: float, y1: float,
    z_eave: float, z_ridge: float, eave_overhang: float = 62.0,
    gable_neg: float = 52.0, gable_pos: float = 56.0,
    breach_west=(0.30, 0.78), breach_east=(0.48, 0.76), n_trusses: int = 4, n_courses: int = 6,
):
    """3A Organic layered slate-shingle ruined roof along Y (for 2-story WorkerShelter_Ruined!)."""
    rise = z_ridge - z_eave
    cx = 0.5 * (x0 + x1)
    span_half = 0.5 * (x1 - x0)
    slope_run = span_half + eave_overhang
    slope_angle = math.degrees(math.atan2(rise, span_half))
    slope_len = math.hypot(slope_run, slope_run * (rise / span_half)) - 1.5
    z_drop = eave_overhang * (rise / span_half)
    sin_a = math.sin(math.radians(slope_angle))
    cos_a = math.cos(math.radians(slope_angle))

    ry0, ry1 = y0 - gable_neg, y1 + gable_pos
    total_len = ry1 - ry0
    course_len = (slope_len / n_courses) + 9.0

    tear_s = [22.0, 56.0, -6.0, 68.0, 32.0, 14.0]
    tear_n = [-52.0, -18.0, -66.0, -28.0, 6.0, -38.0]

    for side, (bu0, bu1) in ((-1, breach_west), (1, breach_east)):
        by0 = ry0 + total_len * bu0
        by1 = ry0 + total_len * bu1
        for ci in range(n_courses):
            f_mid = (ci + 0.5) / n_courses
            x_c = cx + side * (f_mid * slope_run + 1.0)
            z_c = z_ridge - f_mid * (rise + z_drop) + 9.2
            lift_n = 1.4 + (0.35 if ci % 2 == 0 else 0.0)
            xa = x_c + side * lift_n * sin_a
            za = z_c + lift_n * cos_a
            sy1 = min(by1 - 45.0, by0 + tear_s[ci % len(tear_s)] * (1.0 if side < 0 else 0.7))
            if sy1 - ry0 > 24.0:
                b.block(f"{prefix}_CS_{side}_{ci}", (xa, 0.5 * (ry0 + sy1), za), (course_len, sy1 - ry0, 5.2),
                        mat="Slate", rot_deg=(0.0, side * (slope_angle - 1.6), 0.0), bevel_cm=0.35, segments=1)
            ny0 = max(sy1 + 35.0, by1 + tear_n[ci % len(tear_n)] * (1.0 if side < 0 else 0.8))
            if ry1 - ny0 > 24.0:
                b.block(f"{prefix}_CN_{side}_{ci}", (xa, 0.5 * (ny0 + ry1), za), (course_len, ry1 - ny0, 5.2),
                        mat="Slate", rot_deg=(0.0, side * (slope_angle - 1.6), 0.0), bevel_cm=0.35, segments=1)

        x_eave = cx + side * (span_half + eave_overhang - 2.0)
        if by0 > ry0 + 30.0:
            b.block(f"{prefix}_FasS_{side}", (x_eave, 0.5 * (ry0 + by0 + 36.0), z_eave - z_drop - 6.0),
                    (5.0, by0 + 36.0 - ry0, 16.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        if ry1 > by1 + 30.0:
            b.block(f"{prefix}_FasN_{side}", (x_eave, 0.5 * (by1 - 20.0 + ry1), z_eave - z_drop - 6.0),
                    (5.0, ry1 - (by1 - 20.0), 16.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        p_x = cx + side * span_half * 0.5
        p_z = z_eave + rise * 0.5 - 14.0
        if by0 > ry0 + 30.0:
            b.block(f"{prefix}_PurS_{side}", (p_x, 0.5 * (ry0 + by0 + 50.0), p_z),
                    (12.0, by0 + 50.0 - ry0, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        if ry1 > by1 + 30.0:
            b.block(f"{prefix}_PurN_{side}", (p_x, 0.5 * (by1 - 40.0 + ry1), p_z),
                    (12.0, ry1 - (by1 - 40.0), 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)

    wb0 = ry0 + total_len * breach_west[0]
    wb1 = ry0 + total_len * breach_west[1]
    for rtag, a, c in (("R1", ry0 + 8.0, wb0 + 42.0), ("R2", wb1 - 34.0, ry1 - 8.0)):
        if c - a > 30.0:
            b.block(f"{prefix}_{rtag}_Beam", (cx, 0.5 * (a + c), z_ridge - 16.0), (14.0, c - a, 20.0), mat="DarkWood", bevel_cm=0.25, segments=1)
            b.block(f"{prefix}_{rtag}_Cap", (cx, 0.5 * (a + c), z_ridge + 12.0), (24.0, c - a, 11.0), mat="Slate", bevel_cm=0.45, segments=1)

    ys = [y0 + 72.0 + k * ((y1 - y0 - 144.0) / max(1, n_trusses - 1)) for k in range(n_trusses)]
    for ti, ty in enumerate(ys):
        z_col = z_eave + 62.0
        col_w = 2.0 * span_half * (1.0 - 66.0 / max(rise, 1.0)) - 20.0
        in_br = (wb0 - 20.0 <= ty <= wb1 + 20.0)
        b.block(f"{prefix}_Col_{ti}", (cx, ty, z_col), (col_w, 13.0, 15.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        if not in_br:
            b.block(f"{prefix}_KP_{ti}", (cx, ty, 0.5 * (z_col + z_ridge - 18.0)), (11.0, 10.5, z_ridge - z_col - 26.0), mat="DarkWood", bevel_cm=0.2, segments=1)
        for s in (-1, 1):
            if in_br and s == -1:
                b.beam(f"{prefix}_RafBrkA_{ti}",
                       (cx + s * (span_half + eave_overhang * 0.55), ty, z_eave - z_drop * 0.55 - 10.0),
                       (cx + s * (span_half * 0.45), ty, z_eave + rise * 0.44), 11.0, 12.0, mat="DarkWood")
                b.beam(f"{prefix}_RafBrkB_{ti}",
                       (cx + s * (span_half * 0.45), ty, z_eave + rise * 0.44),
                       (cx + s * 10.0, ty + 8.0, z_col + 2.0), 10.5, 11.5, mat="DarkWood")
            else:
                b.beam(f"{prefix}_Raf_{ti}_{s}",
                       (cx + s * (span_half + eave_overhang * 0.65), ty, z_eave - z_drop * 0.65 - 10.0),
                       (cx + s * 8.0, ty, z_ridge - 14.0), 11.0, 12.0, mat="DarkWood")


def build_mason_workshop_ruined(out_dir: Path):
    """3A Ruined Mason Workshop matching R3 Restored: organic torn shingle roof, crumbling stepped-quoin chimney,
    boarded/smashed windows, listing pyramidal forge hood, collapsed east canopy & deeply grounded debris."""
    b = pg.AssetBuilder("SM_QRY_MasonWorkshop_Ruined", seed=6201, ground_mud_cm=86.0)
    hx, hy = 480.0, 330.0
    z_eave, z_ridge = 356.0, 556.0

    b.block("MWR_Found", (0.0, 0.0, -70.0), (938.0, 638.0, 140.0), mat="Footing", bevel_cm=0.6, segments=1)
    b.block("MWR_Floor", (0.0, 0.0, 8.0), (920.0, 620.0, 16.0), mat="Flagstone", bevel_cm=0.25, segments=1)
    b.add_collider((0.0, 0.0, 8.0), (960.0, 660.0, 16.0))
    q_arch.add_corner_buttresses(b, "MWR", hx, hy, z_top=98.0, mat="Footing")

    q_arch.add_aged_stone_step_course(b, "MWR_StepTop", hy + 28.0, 254.0, 56.0, 16.0, -84.0, n_blocks=4, ruined=True)
    q_arch.add_aged_stone_step_course(b, "MWR_StepMid", hy + 74.0, 264.0, 44.0,  0.0, -84.0, n_blocks=4, ruined=True)
    q_arch.add_aged_stone_step_course(b, "MWR_StepBot", hy + 114.0, 274.0, 42.0, -16.0, -84.0, n_blocks=4, ruined=True)
    b.add_collider((0.0, hy + 28.0, 7.5), (254.0, 56.0, 15.0))
    b.add_collider((0.0, hy + 74.0, -7.5), (264.0, 44.0, 15.0))
    b.add_collider((0.0, hy + 114.0, -22.5), (274.0, 42.0, 15.0))

    mwr_w_op = [(120.0, 265.0, 128.0, 294.0)]
    mwr_e_op = [(-110.0, 120.0, 114.0, 310.0)]
    mwr_f_op = [(-385.0, -210.0, 118.0, 278.0), (-120.0, 120.0, 16.0, 276.0), (205.0, 395.0, 118.0, 316.0)]
    mwr_b_op = [(-320.0, -140.0, 122.0, 298.0), (140.0, 335.0, 126.0, 286.0)]

    lm_arch.add_wall_zero_flicker(b, "MWR_West", "X", -hx + 14.0, -hy, hy, 16.0, z_eave,
                                  openings=mwr_w_op, mat_wall="Lime", mat_plinth="Footing", z_plinth=96.0, own_corners=True, out_sign=-1.0)
    lm_arch.add_wall_zero_flicker(b, "MWR_East", "X", hx - 14.0, -hy, hy, 16.0, z_eave,
                                  openings=mwr_e_op, mat_wall="Lime", mat_plinth="Footing", z_plinth=96.0, own_corners=True, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "MWR_Front", "Y", hy - 14.0, -hx + 27.6, hx - 27.6, 16.0, z_eave,
                                  openings=mwr_f_op, mat_wall="Lime", mat_plinth="Footing", z_plinth=96.0, own_corners=False, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "MWR_Back", "Y", -hy + 14.0, -hx + 27.6, hx - 27.6, 16.0, z_eave,
                                  openings=mwr_b_op, mat_wall="Lime", mat_plinth="Footing", z_plinth=96.0, own_corners=False, out_sign=-1.0)

    q_arch.add_leaded_windows_and_hardware(b, "MWR_WF", "Y", hy - 14.0, mwr_f_op, out_sign=1.0, ruined=True)
    q_arch.add_leaded_windows_and_hardware(b, "MWR_WB", "Y", -hy + 14.0, mwr_b_op, out_sign=-1.0, ruined=True)

    b.beam("MWR_BrStud1", (248.0, hy - 14.0, 114.0), (266.0, hy - 10.0, 316.0), 10.5, 10.5, mat="DarkWood")
    b.beam("MWR_BrStud2", (352.0, hy - 14.0, 118.0), (322.0, hy - 20.0, 318.0), 10.0, 10.0, mat="Oak")
    b.beam("MWR_BrStudE", (hx - 14.0, -45.0, 112.0), (hx - 10.0, -18.0, 312.0), 10.0, 10.0, mat="DarkWood")

    lm_arch.add_open_barn_door(b, "MWR_DoorR", (126.0, hy + 6.0, 14.0), 114.0, 256.0, yaw_open_deg=34.0, mat="DarkWood")
    b.block("MWR_FallDoor", (-258.0, hy + 158.0, -23.0), (112.0, 248.0, 7.5), mat="DarkWood", rot_deg=(1.5, -1.5, -18.0), bevel_cm=0.25, segments=1)
    b.block("MWR_FallDoorL1", (-258.0, hy + 158.0, -18.5), (104.0, 14.0, 3.5), mat="Oak", rot_deg=(1.5, -1.5, -18.0), bevel_cm=0.18, segments=1)

    lm_arch.add_prism_gable(b, "MWR_GW", "X", -hx + 14.0, -hy + 14.0, hy - 14.0, z_eave, z_ridge, mat="Lime")
    add_clipped_ruined_gable(b, "MWR_GE", "X", hx - 14.0, -hy + 14.0, hy - 14.0, -hy + 14.0, 90.0, z_eave, z_ridge, mat="Lime")
    add_organic_ruined_roof_x(
        b, "MWR_Roof", -hx, hx, -hy, hy, z_eave, z_ridge,
        eave_overhang=66.0, gable_neg=54.0, gable_pos=54.0,
        breach_front=(0.28, 0.76), breach_back=(0.44, 0.80), n_trusses=4, n_courses=6,
    )
    b.beam("MWR_FallenIntRaf", (245.0, 120.0, 14.0), (464.0, 132.0, 210.0), 11.0, 12.0, mat="DarkWood")

    # Half-collapsed front dressing canopy (layered surviving west courses + collapsed east bay grounded to Z=-40!)
    can_y0, can_y1 = hy + 2.0, hy + 300.0
    can_z0, can_z1 = 294.0, 236.0
    for px in (-312.0, -142.0):
        b.block(f"MWR_CPier_{int(px)}", (px, can_y1 - 18.0, -54.0), (38.0, 38.0, 172.0), mat="Footing", bevel_cm=0.75, segments=1)
        b.block(f"MWR_CPost_{int(px)}", (px, can_y1 - 18.0, 134.0), (17.5, 17.5, 194.0), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.add_collider((px, can_y1 - 18.0, 108.0), (30.0, 30.0, 256.0))
    for px, stub_h in ((142.0, 80.0), (312.0, 62.0)):
        b.block(f"MWR_CPier_{int(px)}", (px, can_y1 - 18.0, -54.0), (38.0, 38.0, 172.0), mat="Footing", bevel_cm=0.75, segments=1)
        b.block(f"MWR_CStub_{int(px)}", (px, can_y1 - 18.0, 30.0 + stub_h * 0.5), (17.5, 17.5, stub_h), mat="DarkWood", rot_deg=(4.0, -5.0, 0.0), bevel_cm=0.3, segments=1)
        b.add_collider((px, can_y1 - 18.0, 48.0), (30.0, 30.0, 120.0))
    b.block("MWR_CHeaderW", (-220.0, can_y1 - 18.0, can_z1 - 4.0), (232.0, 22.0, 20.0), mat="DarkWood", rot_deg=(0.0, 2.5, 0.0), bevel_cm=0.3, segments=1)
    b.block("MWR_CLedger", (0.0, can_y0 + 10.0, can_z0), (656.0, 15.0, 18.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    for rx in (-300, -225, -150, -75):
        b.beam(f"MWR_CRafW_{rx}", (float(rx), can_y0 + 8.0, can_z0 + 4.0), (float(rx), can_y1 + 24.0, can_z1 - 4.0), 9.5, 12.5, mat="DarkWood")
    can_slope = math.degrees(math.atan2(can_z0 - can_z1, can_y1 - can_y0))
    can_len = math.hypot(can_y1 - can_y0 + 50.0, (can_z0 - can_z1) * 1.15)
    for ci, cw_off in enumerate((0.0, 18.0, -14.0, 26.0)):
        fm = (ci + 0.5) / 4.0
        yc = (can_y0 - 4.0) + fm * (can_y1 - can_y0 + 36.0)
        zc = (can_z0 + 12.0) - fm * (can_z0 - can_z1 + 6.0)
        b.block(f"MWR_CSlateW_{ci}", (-196.0 + cw_off * 0.5, yc, zc), (282.0 + cw_off, can_len / 4.0 + 10.0, 5.2),
                mat="Slate", rot_deg=(-(can_slope - 1.5), 2.5, 0.0), bevel_cm=0.35, segments=1)
    b.beam("MWR_FallHdr", (142.0, can_y1 - 18.0, 102.0), (336.0, can_y1 + 14.0, -40.0), 18.0, 18.0, mat="DarkWood")
    b.beam("MWR_FallRaf1", (190.0, can_y0 + 12.0, can_z0), (238.0, can_y1 - 6.0, -40.0), 9.5, 11.5, mat="DarkWood")
    b.beam("MWR_FallRaf2", (278.0, can_y0 + 12.0, can_z0), (314.0, can_y1 - 18.0, -40.0), 9.5, 11.5, mat="DarkWood")
    b.block("MWR_FallSlate", (252.0, can_y1 - 66.0, -14.0), (168.0, 146.0, 8.0), mat="Slate", rot_deg=(-20.0, 8.0, -6.0), bevel_cm=0.4, segments=1)

    # Cold ruined Forge w/ listing smooth tapered frustum hood & Crumbling Stepped Quoin Chimney!
    b.block("MWR_ForgeBase", (-hx + 66.0, 0.0, 52.0), (84.0, 174.0, 72.0), mat="Footing", bevel_cm=0.65, segments=1)
    b.block("MWR_ForgeBack", (-hx + 34.0, 0.0, 148.0), (14.0, 144.0, 108.0), mat="Footing", bevel_cm=0.45, segments=1)
    b.block("MWR_ForgeIronBack", (-hx + 42.5, 0.0, 134.0), (4.5, 132.0, 80.0), mat="ScaleIron", bevel_cm=0.35, segments=1)
    q_arch.add_sculpted_coal_mound(b, "MWR_ColdAsh", (-hx + 66.0, 0.0, 88.5), rx=24.0, ry=52.0, hz=9.5, crater_depth=0.0, mat="WeatheredBed", seed=57)
    q_arch.add_tapered_forge_hood(
        b, "MWR_Hood", -hx + 28.0, 0.0, z_bot=180.0, z_top=292.0,
        dx_bot=76.0, dy_bot=166.0, dx_top=34.0, dy_top=74.0, tilt_deg=(3.0, -4.0, 0.0),
    )
    q_arch.add_3a_stone_chimney(b, "MWR_Chim", -hx, 0.0, z_eave, 558.0, out_sign=-1.0, ruined=True)
    b.add_collider((-hx + 66.0, 0.0, 138.0), (88.0, 180.0, 250.0))

    b.block("MWR_HoistStub", (hx + 24.0, 0.0, 342.0), (96.0, 20.0, 22.0), mat="DarkWood", rot_deg=(0.0, 8.0, 0.0), bevel_cm=0.3, segments=1)
    b.beam("MWR_HoistBr", (hx + 4.0, 0.0, 294.0), (hx + 58.0, 0.0, 332.0), 10.5, 10.5, mat="DarkWood")
    b.rope_braid("MWR_FrayRope", [(hx + 64.0, 0.0, 332.0), (hx + 68.0, 6.0, 248.0), (hx + 62.0, -4.0, 182.0)], radius_cm=1.2, mat="Rope")

    wb_y = -hy + 82.0
    b.block("MWR_BenchTop", (16.0, wb_y, 64.0), (398.0, 88.0, 12.0), mat="DarkWood", rot_deg=(2.5, 8.2, 1.5), bevel_cm=0.4, segments=1)
    b.block("MWR_BenchLegL", (-158.0, wb_y, 48.0), (12.0, 68.0, 68.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("MWR_BenchLegR", (184.0, wb_y + 4.0, 26.0), (12.0, 64.0, 22.0), mat="DarkWood", rot_deg=(6.0, 14.0, 0.0), bevel_cm=0.25, segments=1)
    b.add_collider((16.0, wb_y, 46.0), (402.0, 94.0, 76.0))
    add_quarry_debris(b, "MWR_DebOut", 252.0, can_y1 - 24.0, -26.0, count=14, spread=92.0, include_stones=True)
    add_quarry_debris(b, "MWR_DebIn", 270.0, 90.0, 16.0, count=12, spread=88.0, include_stones=False)
    add_quarry_debris(b, "MWR_DebChim", -hx - 82.0, 14.0, -26.0, count=12, spread=78.0, include_stones=True)
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_worker_shelter_ruined(out_dir: Path):
    """3A Ruined 2-Story Walkable Worker Shelter matching R3 Restored: organic torn shingle roof,
    crumbling stepped-quoin chimney, boarded windows, overturned iron cauldron & walkable 16-step stairs."""
    b = pg.AssetBuilder("SM_QRY_WorkerShelter_Ruined", seed=6202, ground_mud_cm=86.0)
    hx, hy = 350.0, 390.0
    z1_top, z2_flr, z2_eave, z2_ridge = 296.0, 312.0, 524.0, 716.0
    hy2 = hy + 24.0

    b.block("WSR_Found", (0.0, 0.0, -70.0), (676.0, 756.0, 140.0), mat="Footing", bevel_cm=0.6, segments=1)
    b.block("WSR_Floor1F", (0.0, 0.0, 8.0), (660.0, 740.0, 16.0), mat="WoodFloor", bevel_cm=0.25, segments=1)
    b.add_collider((0.0, 0.0, 8.0), (696.0, 776.0, 16.0))
    q_arch.add_corner_buttresses(b, "WSR", hx, hy, z_top=90.0, mat="Footing")

    wsr1_e = [(95.0, 275.0, 102.0, 242.0)]
    wsr1_f = [(-275.0, -145.0, 104.0, 238.0), (-72.0, 72.0, 16.0, 248.0), (145.0, 275.0, 104.0, 242.0)]
    wsr1_b = [(-155.0, -5.0, 132.0, 248.0)]
    lm_arch.add_wall_zero_flicker(b, "WSR1_West", "X", -hx + 14.0, -hy, hy, 16.0, z1_top,
                                  openings=[], mat_wall="Lime", mat_plinth="Footing", z_plinth=88.0, own_corners=True, out_sign=-1.0)
    lm_arch.add_wall_zero_flicker(b, "WSR1_East", "X", hx - 14.0, -hy, hy, 16.0, z1_top,
                                  openings=wsr1_e, mat_wall="Lime", mat_plinth="Footing", z_plinth=88.0, own_corners=True, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "WSR1_Front", "Y", hy - 14.0, -hx + 27.6, hx - 27.6, 16.0, z1_top,
                                  openings=wsr1_f, mat_wall="Lime", mat_plinth="Footing", z_plinth=88.0, own_corners=False, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "WSR1_Back", "Y", -hy + 14.0, -hx + 27.6, hx - 27.6, 16.0, z1_top,
                                  openings=wsr1_b, mat_wall="Lime", mat_plinth="Footing", z_plinth=88.0, own_corners=False, out_sign=-1.0)
    q_arch.add_leaded_windows_and_hardware(b, "WSR1_WF", "Y", hy - 14.0, wsr1_f, out_sign=1.0, ruined=True)

    lm_arch.add_open_barn_door(b, "WSR_MainDoor", (78.0, hy + 6.0, 14.0), 124.0, 224.0, yaw_open_deg=12.0, mat="DarkWood")
    q_arch.add_aged_stone_step_course(b, "WSR_PorchTopA", hy + 29.0, 264.0, 56.0, 16.0, -84.0, n_blocks=4, ruined=True)
    q_arch.add_aged_stone_step_course(b, "WSR_PorchTopB", hy + 86.0, 264.0, 58.0, 16.0, -84.0, n_blocks=4, ruined=True)
    q_arch.add_aged_stone_step_course(b, "WSR_PorchMid",  hy + 128.0, 228.0, 42.0,  0.0, -84.0, n_blocks=4, ruined=True)
    q_arch.add_aged_stone_step_course(b, "WSR_PorchBot",  hy + 166.0, 238.0, 40.0, -16.0, -84.0, n_blocks=4, ruined=True)
    b.add_collider((0.0, hy + 58.0, 7.0), (264.0, 114.0, 14.0))
    b.add_collider((0.0, hy + 128.0, -8.0), (228.0, 42.0, 16.0))
    b.add_collider((0.0, hy + 166.0, -23.0), (238.0, 40.0, 16.0))
    b.block("WSR_PPierW", (-122.0, hy + 104.0, -54.0), (34.0, 34.0, 168.0), mat="Footing", bevel_cm=0.55, segments=1)
    b.block("WSR_PPostW", (-122.0, hy + 104.0, 136.0), (16.5, 16.5, 212.0), mat="DarkWood", bevel_cm=0.28, segments=1)
    b.add_collider((-122.0, hy + 104.0, 108.0), (28.0, 28.0, 250.0))
    b.block("WSR_PPierE", (122.0, hy + 104.0, -54.0), (34.0, 34.0, 168.0), mat="Footing", bevel_cm=0.55, segments=1)
    b.block("WSR_PStubE", (122.0, hy + 104.0, 82.0), (16.5, 16.5, 104.0), mat="DarkWood", rot_deg=(0.0, 4.0, 0.0), bevel_cm=0.28, segments=1)
    b.beam("WSR_PUpE", (124.0, hy + 104.0, 124.0), (114.0, hy + 104.0, 214.0), 15.0, 15.0, mat="DarkWood")
    b.add_collider((122.0, hy + 104.0, 108.0), (28.0, 28.0, 250.0))
    b.block("WSR_PHeader", (-8.0, hy + 104.0, 230.0), (268.0, 19.0, 18.0), mat="DarkWood", rot_deg=(0.0, 8.5, 0.0), bevel_cm=0.28, segments=1)
    b.block("WSR_PRoof", (-8.0, hy + 68.0, 248.0), (288.0, 138.0, 10.0), mat="Slate", rot_deg=(-14.0, 8.5, 0.0), bevel_cm=0.45, segments=1)

    # Cold Ruined Hearth w/ cast-iron fireback, ash bed, smooth overturned iron cauldron & Crumbling Stepped Quoin Chimney!
    hy_f = 42.0
    b.block("WSR_HearthPad", (-hx + 62.0, hy_f, 19.0), (76.0, 196.0, 6.0), mat="Flagstone", bevel_cm=0.35, segments=1)
    b.block("WSR_HearthBack", (-hx + 33.0, hy_f, 86.0), (10.0, 132.0, 132.0), mat="Footing", bevel_cm=0.35, segments=1)
    b.block("WSR_HearthCheekL", (-hx + 52.5, hy_f - 80.0, 86.0), (48.0, 30.0, 132.0), mat="Footing", bevel_cm=0.6, segments=1)
    b.block("WSR_HearthCheekR", (-hx + 52.5, hy_f + 80.0, 86.0), (48.0, 30.0, 132.0), mat="Footing", bevel_cm=0.6, segments=1)
    b.block("WSR_HearthMantel", (-hx + 54.0, hy_f, 158.0), (54.0, 198.0, 16.0), mat="DarkWood", rot_deg=(2.5, 0.0, 0.0), bevel_cm=0.35, segments=1)
    b.block("WSR_HearthHood", (-hx + 48.0, hy_f, 232.0), (34.0, 164.0, 128.0), mat="Footing", bevel_cm=0.7, segments=1)
    q_arch.add_3a_hearth_firebox(b, "WSR_HB", -hx + 28.0, hy_f, z_pad_top=22.0, ruined=True)
    q_arch.add_3a_stone_chimney(b, "WSR_Chim", -hx, hy_f, z2_eave, 710.0, out_sign=-1.0, ruined=True)
    b.add_collider((-hx + 38.0, hy_f, 155.0), (66.0, 196.0, 276.0))

    # Walkable 16-step staircase
    n_steps = 16
    x_st0, x_st1 = -205.0, 215.0
    y_st_c, y_st_w = -302.0, 116.0
    z_st0, z_st1 = 16.0, z2_flr
    dx_s = (x_st1 - x_st0) / n_steps
    dz_s = (z_st1 - z_st0) / n_steps
    for k in range(n_steps):
        sx = x_st0 + (k + 0.5) * dx_s
        sz = z_st0 + (k + 1.0) * dz_s
        b.block(f"WSR_StTr_{k}", (sx, y_st_c, sz - 2.5), (dx_s + 2.5, y_st_w, 5.0), mat="DarkWood", bevel_cm=0.18, segments=1)
        b.block(f"WSR_StRs_{k}", (sx - dx_s * 0.46, y_st_c, sz - dz_s * 0.5 - 2.5), (3.2, y_st_w - 4.0, dz_s - 4.5), mat="DarkWood", bevel_cm=0.10, segments=1)
        b.add_collider((sx, y_st_c, sz - dz_s * 0.5), (dx_s + 4.0, y_st_w, dz_s))
    for sy_s, sy in (("S", y_st_c - y_st_w * 0.5 - 4.0), ("N", y_st_c + y_st_w * 0.5 + 4.0)):
        b.beam(f"WSR_StStr_{sy_s}", (x_st0 - 6.0, sy, z_st0), (x_st1 + 6.0, sy, z_st1 - 8.0), 7.5, 22.0, mat="DarkWood")
    y_rail = y_st_c + y_st_w * 0.5 + 4.5
    b.block("WSR_StNBot", (x_st0 - 4.0, y_rail, z_st0 + 50.0), (11.0, 11.0, 100.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("WSR_StNTop", (x_st1 + 4.0, y_rail, z_st1 + 46.0), (11.0, 11.0, 96.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.beam("WSR_StRail", (x_st0 - 4.0, y_rail, z_st0 + 96.0), (x_st1 + 4.0, y_rail, z_st1 + 92.0), 7.5, 6.5, mat="DarkWood")

    for jy in (-220.0, -120.0, -20.0, 80.0, 180.0, 280.0, 360.0):
        b.block(f"WSR_Joist_{int(jy)}", (0.0, jy, z1_top - 8.0), (642.0, 13.0, 15.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("WSR_F2_Main", (0.0, 76.75, 304.25), (664.0, 617.5, 15.5), mat="WoodFloor", bevel_cm=0.25, segments=1)
    b.add_collider((0.0, 82.0, 304.25), (680.0, 636.0, 16.0))
    b.block("WSR_F2_LandE", (276.0, -302.0, 304.25), (112.0, 140.0, 15.5), mat="WoodFloor", bevel_cm=0.25, segments=1)
    b.add_collider((276.0, -302.0, 304.25), (120.0, 146.0, 16.0))
    b.block("WSR_F2_LandW", (-274.0, -302.0, 304.25), (116.0, 140.0, 15.5), mat="WoodFloor", bevel_cm=0.25, segments=1)
    b.add_collider((-274.0, -302.0, 304.25), (124.0, 146.0, 16.0))
    b.block("WSR_JettyFascia", (0.0, 399.75, 304.0), (704.0, 28.5, 16.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("WSR_RimBack", (0.0, -hy + 14.0, 304.0), (700.0, 25.4, 15.2), mat="DarkWood", bevel_cm=0.18, segments=1)
    b.block("WSR_RimWest", (-hx + 14.0, 10.6, 304.0), (25.4, 748.8, 15.2), mat="DarkWood", bevel_cm=0.18, segments=1)
    b.block("WSR_RimEast", (hx - 14.0, 10.6, 304.0), (25.4, 748.8, 15.2), mat="DarkWood", bevel_cm=0.18, segments=1)
    for cx in (-310, -206, 206, 310):
        b.block(f"WSR_Corbel_{cx}", (float(cx), hy + 10.0, 284.0), (14.0, 28.0, 22.0), mat="DarkWood", bevel_cm=0.25, segments=1)

    b.block("WSR2_RailLong", (-12.0, -234.0, z2_flr + 92.0), (424.0, 8.5, 7.5), mat="DarkWood", bevel_cm=0.22, segments=1)
    b.add_collider((-12.0, -234.0, z2_flr + 48.0), (426.0, 12.0, 96.0))
    for rx in (-210, -126, -42, 84, 168):
        b.block(f"WSR2_BalL_{rx}", (float(rx), -234.0, z2_flr + 46.0), (5.0, 5.0, 88.0), mat="DarkWood", bevel_cm=0.14, segments=1)
    b.block("WSR2_RailEnd", (-224.0, -304.5, z2_flr + 92.0), (8.5, 134.0, 7.5), mat="DarkWood", bevel_cm=0.22, segments=1)
    b.add_collider((-224.0, -304.5, z2_flr + 48.0), (12.0, 136.0, 96.0))

    wsr2_w = [(30.0, 305.0, z2_flr + 74.0, z2_eave - 26.0)]
    wsr2_e = [(110.0, 275.0, z2_flr + 80.0, z2_flr + 194.0)]
    wsr2_f = [(-250.0, -90.0, z2_flr + 74.0, z2_eave - 24.0), (105.0, 245.0, z2_flr + 84.0, z2_flr + 188.0)]
    wsr2_b = [(-90.0, 90.0, z2_flr + 84.0, z2_flr + 188.0)]

    lm_arch.add_wall_zero_flicker(b, "WSR2_West", "X", -hx + 14.0, -hy, hy2, z2_flr, z2_eave,
                                  openings=wsr2_w, mat_wall="Lime", z_plinth=0.0, own_corners=True, out_sign=-1.0)
    lm_arch.add_wall_zero_flicker(b, "WSR2_East", "X", hx - 14.0, -hy, hy2, z2_flr, z2_eave,
                                  openings=wsr2_e, mat_wall="Lime", z_plinth=0.0, own_corners=True, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "WSR2_Front", "Y", hy2 - 14.0, -hx + 27.6, hx - 27.6, z2_flr, z2_eave,
                                  openings=wsr2_f, mat_wall="Lime", z_plinth=0.0, own_corners=False, out_sign=1.0)
    lm_arch.add_wall_zero_flicker(b, "WSR2_Back", "Y", -hy + 14.0, -hx + 27.6, hx - 27.6, z2_flr, z2_eave,
                                  openings=wsr2_b, mat_wall="Lime", z_plinth=0.0, own_corners=False, out_sign=-1.0)
    q_arch.add_leaded_windows_and_hardware(b, "WSR2_WF", "Y", hy2 - 14.0, wsr2_f, out_sign=1.0, ruined=True)

    add_clipped_ruined_gable(b, "WSR_GN", "Y", hy2 - 14.0, -hx + 14.0, hx - 14.0, -90.0, hx - 14.0, z2_eave, z2_ridge, mat="Lime")
    lm_arch.add_prism_gable(b, "WSR_GS", "Y", -hy + 14.0, -hx + 14.0, hx - 14.0, z2_eave, z2_ridge, mat="Lime")
    add_organic_ruined_roof_y(
        b, "WSR_Roof", -hx, hx, -hy, hy2, z2_eave, z2_ridge,
        eave_overhang=62.0, gable_neg=52.0, gable_pos=56.0, n_trusses=4, n_courses=6,
    )

    add_quarry_debris(b, "WSR_Deb2F", -140.0, 140.0, z2_flr, count=14, spread=95.0, include_stones=False)
    add_quarry_debris(b, "WSR_DebOut", 210.0, hy + 88.0, -26.0, count=12, spread=82.0, include_stones=True)
    add_quarry_debris(b, "WSR_DebChim", -hx - 78.0, hy_f, -26.0, count=12, spread=76.0, include_stones=True)
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_heavy_derrick_ruined(out_dir: Path):
    """3A Ruined Heavy Derrick: fractured leaning mast, snapped jib boom grounded cleanly, and a SHATTERED
    3-piece split fallen limestone block + radiating impact spalls crushing the oak skids!"""
    b = pg.AssetBuilder("SM_QRY_HeavyDerrick_Ruined", seed=6203, ground_mud_cm=76.0)
    b.block("DKR_SillMain", (0.0, 0.0, 12.0), (460.0, 28.0, 26.0), mat="DarkWood", bevel_cm=0.45, segments=1)
    b.block("DKR_SillCross", (0.0, 0.0, 14.0), (28.0, 380.0, 26.0), mat="DarkWood", bevel_cm=0.45, segments=1)
    for bi, (bx, by) in enumerate(((198.0, 0.0), (0.0, 178.0), (0.0, -178.0), (-195.0, 0.0))):
        b.block(f"DKR_FootPad_{bi}", (bx, by, -44.0), (96.0, 96.0, 112.0), mat="Footing", bevel_cm=0.9, segments=1)
        if bi != 3:
            q_arch.add_ashlar_block(b, f"DKR_Bal_{bi}", (bx, by, 34.0), (82.0, 72.0, 42.0), mat="Footing", rot_deg=(0.0, 0.0, 11.0 * bi), chip_amp_cm=0.9)

    b.block("DKR_Pivot", (0.0, 0.0, 34.0), (66.0, 66.0, 28.0), mat="ScaleIron", bevel_cm=0.35, segments=1)
    b.beam("DKR_MastStub", (0.0, 0.0, 24.0), (-48.0, 8.0, 428.0), 30.0, 30.0, mat="DarkWood")
    b.beam("DKR_BackRear", (195.0, 0.0, 42.0), (-36.0, 6.0, 382.0), 21.0, 21.0, mat="DarkWood")
    b.beam("DKR_BackL", (0.0, -175.0, 42.0), (-32.0, 0.0, 368.0), 19.0, 19.0, mat="DarkWood")
    b.beam("DKR_BackRBrk", (0.0, 175.0, 36.0), (-124.0, 118.0, -12.0), 19.0, 19.0, mat="DarkWood")

    b.beam("DKR_FallenBoom", (-18.0, 0.0, 102.0), (-432.0, 34.0, -12.0), 24.0, 24.0, mat="DarkWood")
    b.beam("DKR_FallenTopMast", (-48.0, 8.0, 412.0), (-268.0, -96.0, -12.0), 24.0, 24.0, mat="DarkWood")

    b.lathe("DKR_WinchDrum", (42.0, 0.0, 122.0), [(-26.0, 12.0), (26.0, 12.0)], mat="DarkWood", axis="Y", sides=14, cap_mat="ScaleIron")
    b.rope_braid("DKR_SlackRope", [(-46.0, 8.0, 408.0), (-148.0, -18.0, 180.0), (-254.0, 12.0, 2.0), (-360.0, -12.0, 0.0)], radius_cm=1.55, mat="Rope")

    # Shattered 3-piece split fallen limestone block where tackle snapped!
    q_arch.add_ashlar_block(b, "DKR_DropMain", (-384.0, -56.0, 22.0), (86.0, 72.0, 56.0), mat="WeatheredBed", rot_deg=(5.0, -7.0, 16.0), bevel_cm=1.5, chip_amp_cm=1.6)
    q_arch.add_ashlar_block(b, "DKR_DropSplitA", (-326.0, -32.0, 14.0), (48.0, 56.0, 38.0), mat="FreshLime", rot_deg=(-8.0, 11.0, 44.0), bevel_cm=1.3, chip_amp_cm=1.4)
    q_arch.add_ashlar_block(b, "DKR_DropSplitB", (-428.0, -10.0, 10.0), (44.0, 36.0, 28.0), mat="LimeStone", rot_deg=(12.0, -6.0, -32.0), bevel_cm=1.1, chip_amp_cm=1.2)
    b.block("DKR_CrushedSkid", (-380.0, -48.0, -2.0), (148.0, 16.0, 22.0), mat="DarkWood", rot_deg=(0.0, 0.0, 12.0), bevel_cm=0.3, segments=1)
    add_quarry_debris(b, "DKR_Deb", -320.0, -34.0, -6.0, count=18, spread=130.0, include_stones=True)

    b.add_collider((0.0, 0.0, 150.0), (112.0, 112.0, 300.0))
    b.add_collider((-220.0, 16.0, 48.0), (360.0, 80.0, 96.0))
    b.add_collider((-380.0, -48.0, 30.0), (132.0, 86.0, 66.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_camp_gate_arch_ruined(out_dir: Path):
    """Ruined Quarry Camp Gate Arch: quoined Footing piers (-110 cm skirt), sagging header, torn slate hood & crooked signboard."""
    b = pg.AssetBuilder("SM_QRY_CampGateArch_Ruined", seed=6204, ground_mud_cm=76.0)
    gx = 294.0
    b.block("QGAR_PierWB", (-gx, 0.0, -24.0), (78.0, 78.0, 172.0), mat="Footing", bevel_cm=0.9, segments=1)
    b.block("QGAR_PierWT", (-gx, 0.0, 108.0), (66.0, 66.0, 96.0), mat="Footing", bevel_cm=0.8, segments=1)
    for qz in (30.0, 82.0):
        b.block(f"QGAR_QuoinW_{int(qz)}", (-gx, 0.0, qz), (72.0, 72.0, 18.0), mat="Stone", bevel_cm=0.55, segments=1)
    b.block("QGAR_PostW", (-gx - 4.0, 0.0, 280.0), (28.0, 28.0, 252.0), mat="DarkWood", rot_deg=(0.0, -2.0, 0.0), bevel_cm=0.5, segments=1)
    b.beam("QGAR_BraceW", (-gx + 8.0, 0.0, 302.0), (-gx + 88.0, 0.0, 376.0), 14.0, 14.0, mat="DarkWood")
    b.add_collider((-gx, 0.0, 196.0), (68.0, 68.0, 392.0))

    b.block("QGAR_PierEB", (gx, 0.0, -24.0), (78.0, 78.0, 172.0), mat="Footing", bevel_cm=0.9, segments=1)
    b.block("QGAR_PierET", (gx, 0.0, 96.0), (64.0, 64.0, 76.0), mat="Stone", rot_deg=(0.0, 3.0, 0.0), bevel_cm=0.8, segments=1)
    b.block("QGAR_PostE", (gx + 4.0, 0.0, 214.0), (28.0, 28.0, 178.0), mat="DarkWood", rot_deg=(0.0, 3.5, 0.0), bevel_cm=0.5, segments=1)
    b.add_collider((gx, 0.0, 152.0), (68.0, 68.0, 304.0))

    b.block("QGAR_Header", (0.0, 0.0, 349.0), (gx * 2.0 + 72.0, 26.0, 28.0), mat="DarkWood", rot_deg=(0.0, 9.0, 0.0), bevel_cm=0.45, segments=1)
    b.block("QGAR_RoofW", (-142.0, 0.0, 394.0), (344.0, 84.0, 7.0), mat="Slate", rot_deg=(12.0, 9.0, 0.0), bevel_cm=0.35, segments=1)

    b.block("QGAR_ChainW", (-96.0, 0.0, 342.0), (3.5, 3.5, 42.0), mat="ScaleIron", bevel_cm=0.1, segments=1)
    b.push_xform((-18.0, 0.0, 292.0), (3.0, 20.0, -4.0))
    b.block("QGAR_SignBoard", (0.0, 0.0, 0.0), (212.0, 7.5, 46.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    b.block("QGAR_SignTrimT", (0.0, 0.0, 24.0), (220.0, 10.2, 5.5), mat="DarkWood", bevel_cm=0.2, segments=1)
    b.block("QGAR_SignTrimB", (0.0, 0.0, -24.0), (220.0, 10.2, 5.5), mat="DarkWood", bevel_cm=0.2, segments=1)
    b.pop_xform()

    add_quarry_debris(b, "QGAR_DebE", gx + 42.0, 18.0, -8.0, count=12, spread=72.0, include_stones=True)
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_camp_fence_panel_ruined(out_dir: Path):
    """Self-supporting ruined quarry fence bay (240 cm): Normandy stone stub (-90 cm) + leaning post + grounded rails."""
    b = pg.AssetBuilder("SM_QRY_CampFencePanel_Ruined", seed=6205, ground_mud_cm=74.0)
    b.block("QCFR_StoneL", (64.0, 0.0, -26.0), (132.0, 28.0, 126.0), mat="Footing", bevel_cm=0.8, segments=1)
    q_arch.add_ashlar_block(b, "QCFR_StoneR", (176.0, 4.0, -34.0), (88.0, 26.0, 80.0), mat="Stone", rot_deg=(4.0, -6.0, 5.0), bevel_cm=1.0, chip_amp_cm=1.0)
    b.block("QCFR_PostL", (0.0, 0.0, 22.0), (19.0, 19.0, 212.0), mat="DarkWood", rot_deg=(5.0, -3.5, 0.0), bevel_cm=0.55, segments=1)
    b.beam("QCFR_Rail0", (2.0, 0.0, 82.0), (144.0, 10.0, -14.0), 6.0, 13.0, mat="DarkWood")
    b.beam("QCFR_Rail1Stub", (0.0, 0.0, 122.0), (38.0, -2.0, 114.0), 6.0, 13.0, mat="Oak")
    b.block("QCFR_FallRail", (158.0, -14.0, -2.0), (126.0, 12.0, 7.0), mat="DarkWood", rot_deg=(2.0, 0.0, 16.0), bevel_cm=0.25, segments=1)
    b.add_collider((56.0, 0.0, 52.0), (124.0, 30.0, 112.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_cliff_scaffold_ruined(out_dir: Path):
    """Collapsed cliffside scaffold: posts buried -110 cm, lower deck sagging, upper timbers grounded cleanly."""
    b = pg.AssetBuilder("SM_QRY_CliffScaffold_Ruined", seed=6206, ground_mud_cm=72.0)
    for px, h in ((-225.0, 410.0), (-75.0, 310.0), (75.0, 190.0), (225.0, 115.0)):
        for py in (-78.0, 78.0):
            b.block(f"CSR_Post_{int(px)}_{int(py)}", (px, py, -110.0 + (h + 110.0) * 0.5), (15.0, 15.0, h + 110.0),
                    mat="DarkWood", rot_deg=(0.0, 3.0 if px > 0 else -1.5, 0.0), bevel_cm=0.3, segments=1)
    for pi in range(4):
        b.block(f"CSR_Plank_{pi}", (-125.0, -52.0 + pi * 34.0, 182.0), (262.0, 26.0, 5.2),
                mat="DarkWood", rot_deg=(0.0, 4.0, 0.0), bevel_cm=0.18, segments=1)
    b.beam("CSR_FallA", (-75.0, 78.0, 265.0), (196.0, 118.0, -28.0), 13.0, 13.0, mat="DarkWood")
    b.beam("CSR_FallB", (-75.0, -78.0, 240.0), (218.0, -28.0, -28.0), 13.0, 13.0, mat="Oak")
    b.beam("CSR_FallLad", (-20.0, 96.0, 174.0), (124.0, 178.0, -28.0), 9.0, 12.0, mat="DarkWood")
    add_quarry_debris(b, "CSR_Deb", 130.0, 45.0, -10.0, count=12, spread=98.0, include_stones=True)
    b.add_collider((-75.0, 0.0, 120.0), (320.0, 170.0, 240.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_stone_rubble_pile(out_dir: Path, name: str, seed: int, count: int, spread: float):
    """Deeply grounded sculpted quarry limestone & splintered timber collapse rubble mound (buried -18 cm skirt!)."""
    b = pg.AssetBuilder(name, seed=seed, ground_mud_cm=52.0)
    q_arch.add_ashlar_block(
        b, "QRB_Core", (0.0, 0.0, -6.0), (spread * 1.25, spread * 1.00, 24.0),
        mat="Footing", rot_deg=(2.0, -2.0, 16.0), bevel_cm=4.5, chip_amp_cm=2.4,
    )
    add_quarry_debris(b, "QRB", 0.0, 0.0, 0.0, count=count, spread=spread, include_stones=True)
    b.add_collider((0.0, 0.0, 16.0), (spread * 1.1, spread * 0.9, 34.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        build_mason_workshop_ruined,
        build_worker_shelter_ruined,
        build_heavy_derrick_ruined,
        build_camp_gate_arch_ruined,
        build_camp_fence_panel_ruined,
        build_cliff_scaffold_ruined,
        lambda d: build_stone_rubble_pile(d, "SM_QRY_StoneRubblePileA", seed=6207, count=22, spread=115.0),
        lambda d: build_stone_rubble_pile(d, "SM_QRY_StoneRubblePileB", seed=6208, count=18, spread=95.0),
    ]
    manifest = []
    for fn in builders:
        clear_scene()
        info = fn(OUT_DIR)
        print(
            f"[QRY-RUIN-R3] {info['name']:28s} | tris={info['lods'][0]['triangles']:6d} | "
            f"size_cm={info['size_cm']} | col={len(info['colliders'])} | mats={info['materials']}",
            flush=True,
        )
        manifest.append(info)
    (OUT_DIR / "ruined-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"QUARRY_RUINED_R3_OK: {len(manifest)} watertight 3A ruined quarry FBX assets exported -> {OUT_DIR}")


if __name__ == "__main__":
    main()
