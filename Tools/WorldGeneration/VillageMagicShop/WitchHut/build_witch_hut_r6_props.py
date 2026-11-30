"""Blender 5.1 AAA metric builder for WitchHut-R6 Fine-Craft Normandy Apothecary Props & Hearth Suite.

Replaces ALL high-contrast / cartoon / unweathered clutter on the Witch Hut shelf, study desk,
window sills, hearth, and outdoor specimen/prep tables with museum-grade 3-LOD watertight (open=0)
Normandy alchemist props matching VillageGunshop-R4, VillageMagicShop-R6, and OldChapel realism:

  1. SM_WH_OpenHerbarium_R6      : Leather-bound open botanical folio with curved planar-UV aged parchment
                                   spread (T_WH_HerbariumPage_Color), stitched spine, brass corners,
                                   moss-green bookmark ribbon + turned brass inkwell & quill.
  2. SM_WH_GrimoireRow_R6        : 5 varied worn leather grimoires (3 upright + 2 leaning, raised spine ribs,
                                   tarnished brass corners, darkened foxed vellum page edges).
  3. SM_WH_GrimoireStack_R6      : 3 stacked aged journals at organic angles with brass clasp & foxed pages.
  4. SM_WH_MineralBox_R6         : Dovetailed oak specimen tray cradling raw smoky-quartz, raw forest-jade &
                                   dull dark-pyrite mineral clusters (ZERO neon cyan/magenta glow!).
  5. SM_WH_HerbTray_R6           : Dark-oak botanical sorting tray with dried sage bundles, dark roots &
                                   twine-tied parchment reagent sachets.
  6. SM_WH_MortarScale_R6        : Turned weathered granite mortar & pestle with crushed dried herbs +
                                   tarnished-brass apothecary balance scale with chains, pans & brass weights.
  7. SM_WH_ApothecaryFlaskSetA_R6: Trio of smoked olive/dark-amber blown-glass apothecary flasks with corks,
                                   hemp twine neck-wraps, dark wax seals & aged tea-stained labels.
  8. SM_WH_ApothecaryFlaskSetB_R6: Pair of charcoal-slate/amber tincture bottles + stoneware oil cruet.
  9. SM_WH_StonewareJug_R6       : Hand-thrown Normandy ash-umber stoneware pitcher with pinched spout & twine.
 10. SM_WH_PewterBowlSet_R6      : Hammered tarnished-pewter dish + turned walnut bowl with dried forest boletes.
 11. SM_WH_WindowHerbPot_R6      : Moss-rimmed weathered dark earthenware pot with dark soil & sage sprigs.
 12. SM_WH_Candlestick_R6        : Forged-iron/brass chamberstick saucer, ring handle, dripped beeswax & wick.
 13. SM_WH_HearthGrate_R6        : Forged-iron hearth andirons/grate + crossed charred oak logs & ash mound.
 14. SM_WH_FirewoodRack_R6       : Dark-oak hearth firewood cradle holding 8 split dark-bark seasoned oak logs.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
sys.path.insert(0, str(PROPS_LIB))
import props_geom as pg

pg.UV_SCALES_M.update({
    "HerbariumPage": 0.42,
    "LeatherUmber": 0.45,
    "LeatherOlive": 0.45,
    "LeatherOxblood": 0.45,
    "LeatherSlate": 0.45,
    "AgedParchment": 0.38,
    "Stoneware": 0.36,
    "DarkTerracotta": 0.34,
    "Pewter": 0.38,
    "SmokedOliveGlass": 0.32,
    "DarkAmberGlass": 0.32,
    "SlateGlass": 0.32,
    "MineralQuartz": 0.25,
    "MineralJade": 0.25,
    "MineralPyrite": 0.25,
    "DriedHerb": 0.28,
    "Beeswax": 0.28,
    "DarkWax": 0.25,
    "Cork": 0.22,
    "CharredWood": 0.55,
    "SootStone": 0.55,
    "DarkBark": 0.65,
    "SplitHeartwood": 0.50,
    "HumusSoil": 0.40,
    "AntiqueBronze": 0.40,
})
pg.PREVIEW_COLORS.update({
    "HerbariumPage": (0.48, 0.40, 0.29),
    "LeatherUmber": (0.20, 0.14, 0.10),
    "LeatherOlive": (0.16, 0.19, 0.14),
    "LeatherOxblood": (0.24, 0.12, 0.11),
    "LeatherSlate": (0.16, 0.18, 0.20),
    "AgedParchment": (0.44, 0.37, 0.27),
    "Stoneware": (0.28, 0.24, 0.19),
    "DarkTerracotta": (0.31, 0.19, 0.13),
    "Pewter": (0.24, 0.24, 0.25),
    "SmokedOliveGlass": (0.14, 0.19, 0.13),
    "DarkAmberGlass": (0.24, 0.14, 0.07),
    "SlateGlass": (0.13, 0.16, 0.19),
    "MineralQuartz": (0.26, 0.27, 0.26),
    "MineralJade": (0.15, 0.25, 0.20),
    "MineralPyrite": (0.22, 0.20, 0.15),
    "DriedHerb": (0.17, 0.22, 0.13),
    "Beeswax": (0.46, 0.38, 0.24),
    "DarkWax": (0.26, 0.10, 0.08),
    "Cork": (0.30, 0.23, 0.15),
    "CharredWood": (0.06, 0.05, 0.045),
    "SootStone": (0.12, 0.11, 0.10),
    "DarkBark": (0.13, 0.10, 0.075),
    "SplitHeartwood": (0.28, 0.21, 0.14),
    "HumusSoil": (0.10, 0.08, 0.06),
    "DarkWood": (0.14, 0.10, 0.07),
    "OiledOak": (0.20, 0.14, 0.09),
    "ScaleIron": (0.09, 0.09, 0.10),
    "AntiqueBronze": (0.26, 0.20, 0.12),
    "Rope": (0.32, 0.26, 0.18),
    "Stone": (0.24, 0.23, 0.21),
})

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR6")
OUT_DIR = SRC_ROOT / "PropFBX"
OUT_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpostR6")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_curved_open_pages(b: pg.AssetBuilder, name: str, w_half=17.5, d_half=12.5, z_base=1.2, h_thick=2.6, mat_top="HerbariumPage", mat_edge="AgedParchment"):
    """Build a watertight curved open book page-block with exact planar [0..1] UVs on the top spread!"""
    nx = 18
    ny = 6
    bm = bmesh.new()
    top_grid = []
    bot_grid = []
    for iy in range(ny + 1):
        v = iy / ny
        y = (-d_half + 2.0 * d_half * v) * 0.01
        t_row, b_row = [], []
        for ix in range(nx + 1):
            u = ix / nx
            x_cm = -w_half + 2.0 * w_half * u
            ax = abs(x_cm) / w_half  # 0 at spine, 1 at outer fore-edge
            # Natural arched page curve: dips into spine gutter, arches cleanly, gently droops at outer edge
            arch = math.sin(ax * math.pi) * 1.45 + (1.0 - math.exp(-ax * 5.0)) * 0.55
            z_top = (z_base + h_thick + arch) * 0.01
            z_bot = (z_base + 0.15 * arch) * 0.01
            t_row.append(bm.verts.new((x_cm * 0.01, y, z_top)))
            b_row.append(bm.verts.new((x_cm * 0.01, y, z_bot)))
        top_grid.append(t_row)
        bot_grid.append(b_row)

    bm.verts.ensure_lookup_table()
    mat_top_idx = 0
    mat_edge_idx = 1

    # Top spread faces (material 0 = HerbariumPage)
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((top_grid[iy][ix], top_grid[iy][ix + 1], top_grid[iy + 1][ix + 1], top_grid[iy + 1][ix]))
            f.material_index = mat_top_idx
            f.smooth = True
    # Bottom faces (material 1 = AgedParchment)
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((bot_grid[iy][ix], bot_grid[iy + 1][ix], bot_grid[iy + 1][ix + 1], bot_grid[iy][ix + 1]))
            f.material_index = mat_edge_idx
    # Perimeter skirt faces (watertight!)
    for ix in range(nx):
        f1 = bm.faces.new((bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix]))
        f1.material_index = mat_edge_idx
        f2 = bm.faces.new((top_grid[ny][ix], top_grid[ny][ix + 1], bot_grid[ny][ix + 1], bot_grid[ny][ix]))
        f2.material_index = mat_edge_idx
    for iy in range(ny):
        f3 = bm.faces.new((bot_grid[iy][0], top_grid[iy][0], top_grid[iy + 1][0], bot_grid[iy + 1][0]))
        f3.material_index = mat_edge_idx
        f4 = bm.faces.new((top_grid[iy][nx], bot_grid[iy][nx], bot_grid[iy + 1][nx], top_grid[iy + 1][nx]))
        f4.material_index = mat_edge_idx

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new("UV0")
    for f in bm.faces:
        for lp in f.loops:
            co = lp.vert.co
            u_val = max(0.0, min(1.0, (co.x / (w_half * 0.01)) * 0.5 + 0.5))
            v_val = max(0.0, min(1.0, 1.0 - ((co.y / (d_half * 0.01)) * 0.5 + 0.5)))
            lp[uv_layer].uv = (u_val, v_val)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(b.mats[mat_top])
    obj.data.materials.append(b.mats[mat_edge])
    # Register into AssetBuilder so it gets vertex colors & joined seamlessly!
    b.parts.append(obj)


def build_open_herbarium_r6() -> dict:
    """1. SM_WH_OpenHerbarium_R6: Curved leather-bound open botanical folio + brass inkwell & quill."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_OpenHerbarium_R6", seed=6101, ground_mud_cm=4.0)
    # Leather boards & spine cradle (X in [-18.8..+18.8], Y in [-13.6..+13.6])
    b.block("BoardLeft",  (-9.6, 0.0, 0.55), (18.4, 27.2, 1.1), mat="LeatherUmber", rot_deg=(0.0, -2.5, 0.0), bevel_cm=0.22, segments=2)
    b.block("BoardRight", ( 9.6, 0.0, 0.55), (18.4, 27.2, 1.1), mat="LeatherUmber", rot_deg=(0.0,  2.5, 0.0), bevel_cm=0.22, segments=2)
    b.block("SpineBase",  ( 0.0, 0.0, 0.45), ( 3.4, 27.4, 0.9), mat="LeatherUmber", bevel_cm=0.20, segments=2)
    # 4 Tarnished brass corner mounts on covers
    for sx in (-18.4, 18.4):
        for sy in (-13.2, 13.2):
            b.block(f"Corner_{sx:.0f}_{sy:.0f}", (sx, sy, 0.65), (2.2, 2.2, 1.25), mat="AntiqueBronze", bevel_cm=0.14, segments=1)
    # Curved watertight open parchment spread with planar botanical UV!
    add_curved_open_pages(b, "OpenSpread", w_half=17.4, d_half=12.4, z_base=0.95, h_thick=2.35, mat_top="HerbariumPage", mat_edge="AgedParchment")
    # Dark moss-green ribbon bookmark draped across right page edge
    b.tube("BookmarkRibbon", [(0.0, -12.6, 2.2), (1.8, -4.0, 3.6), (5.5, 6.0, 4.4), (9.0, 14.2, 3.3), (11.2, 16.5, 0.5)],
           radius_cm=[0.55, 0.55, 0.52, 0.52, 0.45], mat="DriedHerb", sides=6)
    # Turned antique brass inkwell & quill tucked neatly at upper-right corner
    b.lathe("InkwellBody", (21.5, -7.5, 0.0),
            [(0.0, 3.1), (0.8, 3.3), (2.4, 2.9), (4.6, 2.6), (5.6, 1.7), (6.5, 1.9), (6.9, 1.3), (6.2, 1.0)],
            mat="AntiqueBronze", axis="Z", sides=14)
    b.tube("QuillShaft", [(21.5, -7.5, 5.2), (23.2, -5.5, 11.0), (26.0, -2.5, 17.5), (28.8, 0.0, 22.0)],
           radius_cm=[0.24, 0.30, 0.48, 0.14], mat="AgedParchment", sides=8)
    b.block("QuillVane", (26.2, -2.2, 17.2), (1.8, 0.25, 9.5), mat="AgedParchment", rot_deg=(18.0, 24.0, -35.0), bevel_cm=0.06, segments=1)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def _add_single_book(b: pg.AssetBuilder, prefix: str, pos, size_xyz, rot_deg, cover_mat: str, has_clasp=True):
    """Add one detailed leather-bound grimoire (cover boards, rounded spine with 5 raised cords, recessed aged pages)."""
    tx, ty, tz = size_xyz  # thickness (X), depth (Y), height (Z)
    cx, cy, cz = pos
    rot_m = Euler([math.radians(a) for a in rot_deg], 'XYZ').to_matrix().to_4x4()
    ctr = Vector((cx, cy, cz))

    def put_block(sub, lpos, lsz, mat, bev=0.16):
        wpos = ctr + (rot_m @ Vector(lpos))
        b.block(f"{prefix}_{sub}", (wpos.x, wpos.y, wpos.z), lsz, mat=mat, rot_deg=rot_deg, bevel_cm=bev, segments=1)

    # Recessed darkened vellum page block
    put_block("Pages", (0.0, 0.5, 0.0), (tx - 0.9, ty - 1.2, tz - 1.2), "AgedParchment", bev=0.08)
    # Front & back leather boards
    put_block("BoardL", (-0.5 * tx + 0.32, 0.0, 0.0), (0.64, ty, tz), cover_mat, bev=0.14)
    put_block("BoardR", ( 0.5 * tx - 0.32, 0.0, 0.0), (0.64, ty, tz), cover_mat, bev=0.14)
    # Spine backstrip + 5 raised leather binding ribs
    put_block("Spine", (0.0, -0.5 * ty + 0.45, 0.0), (tx + 0.12, 1.0, tz), cover_mat, bev=0.22)
    for ri in range(5):
        rz = -0.38 * tz + (0.76 * tz) * (ri / 4.0)
        put_block(f"Rib{ri}", (0.0, -0.5 * ty + 0.1, rz), (tx + 0.35, 0.65, 0.55), cover_mat, bev=0.10)
    # Tarnished brass corner bosses & optional fore-edge clasp
    for sx in (-0.5 * tx + 0.25, 0.5 * tx - 0.25):
        for sz in (-0.5 * tz + 1.0, 0.5 * tz - 1.0):
            put_block(f"Br_{sx:.1f}_{sz:.1f}", (sx, 0.5 * ty - 1.0, sz), (0.85, 2.0, 2.0), "AntiqueBronze", bev=0.08)
    if has_clasp:
        put_block("Clasp", (0.0, 0.5 * ty - 0.1, 0.0), (tx + 0.3, 0.7, 2.2), "AntiqueBronze", bev=0.08)


def build_grimoire_row_r6() -> dict:
    """2. SM_WH_GrimoireRow_R6: 5 varied worn leather grimoires (3 upright + 2 gently leaning)."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_GrimoireRow_R6", seed=6102, ground_mud_cm=3.0)
    specs = [
        ("B0", (-15.5, 0.0, 12.8), (4.6, 17.8, 25.6), (0.0,  0.0,  2.0), "LeatherUmber",   True),
        ("B1", (-10.4, 0.4, 11.9), (4.0, 16.5, 23.8), (0.0,  0.0, -1.5), "LeatherOlive",   False),
        ("B2", ( -5.6, -0.3, 13.4), (5.0, 18.4, 26.8), (0.0, 0.0,  1.0), "LeatherOxblood", True),
        ("B3", (  0.6, 0.2, 11.4), (4.2, 16.8, 22.8), (0.0, 12.0, -2.0), "LeatherSlate",   False),
        ("B4", (  7.8, 0.0, 10.6), (3.8, 15.8, 21.6), (0.0, 22.0,  3.0), "LeatherUmber",   True),
    ]
    for nm, pos, sz, rot, mat, cl in specs:
        _add_single_book(b, nm, pos, sz, rot, mat, has_clasp=cl)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def build_grimoire_stack_r6() -> dict:
    """3. SM_WH_GrimoireStack_R6: 3 stacked aged journals/tomes at organic angles."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_GrimoireStack_R6", seed=6103, ground_mud_cm=3.0)
    # Lying flat -> rotate Y=90 so thickness X becomes vertical Z!
    _add_single_book(b, "S0", (0.0, 0.0,  2.6), (5.2, 19.0, 26.0), (0.0, 90.0,   4.0), "LeatherUmber",   True)
    _add_single_book(b, "S1", (0.8, -0.5, 7.3), (4.2, 17.2, 23.8), (0.0, 90.0, -13.0), "LeatherOlive",   False)
    _add_single_book(b, "S2", (-0.6, 0.7, 11.3), (3.8, 15.8, 21.5), (0.0, 90.0,  18.0), "LeatherOxblood", True)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def build_mineral_box_r6() -> dict:
    """4. SM_WH_MineralBox_R6: Weathered oak specimen box with raw smoky-quartz, forest-jade & dull pyrite."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_MineralBox_R6", seed=6104, ground_mud_cm=4.0)
    # Dovetailed weathered oak compartment tray (28 x 18 x 5.2 cm)
    b.block("TrayFloor", (0.0, 0.0, 0.7), (28.0, 18.0, 1.4), mat="DarkWood", bevel_cm=0.18, segments=1)
    b.block("WallN", (0.0,  8.4, 2.8), (28.0, 1.2, 4.6), mat="DarkWood", bevel_cm=0.16, segments=1)
    b.block("WallS", (0.0, -8.4, 2.8), (28.0, 1.2, 4.6), mat="DarkWood", bevel_cm=0.16, segments=1)
    b.block("WallW", (-13.4, 0.0, 2.8), (1.2, 16.0, 4.6), mat="DarkWood", bevel_cm=0.16, segments=1)
    b.block("WallE", ( 13.4, 0.0, 2.8), (1.2, 16.0, 4.6), mat="DarkWood", bevel_cm=0.16, segments=1)
    b.block("Div1",  (-4.2, 0.0, 2.4), (0.8, 15.6, 3.6), mat="OiledOak", bevel_cm=0.10, segments=1)
    b.block("Div2",  ( 4.6, 0.0, 2.4), (0.8, 15.6, 3.6), mat="OiledOak", bevel_cm=0.10, segments=1)
    for sx in (-13.8, 13.8):
        for sy in (-8.8, 8.8):
            b.block(f"Bracket_{sx:.0f}_{sy:.0f}", (sx, sy, 2.8), (1.4, 1.4, 4.4), mat="ScaleIron", bevel_cm=0.08, segments=1)
    # Left bay: Raw hexagonal smoky-quartz cluster seated in dark stone matrix
    b.block("MatrixL", (-8.8, 0.0, 2.1), (6.8, 11.2, 2.2), mat="SootStone", rot_deg=(3, -2, 12), bevel_cm=0.8, segments=2)
    for qi, (qx, qy, qr, qh, rx, ry, rz) in enumerate((
        (-8.6,  0.2, 1.45, 7.6,  10, -14, 15),
        (-10.2, -1.8, 1.15, 5.8, -18, -12, 55),
        (-7.2,  2.1, 1.20, 6.2,  14,  20, -25),
        (-9.8,  2.4, 0.95, 4.5, -24,  15, 80),
        (-7.4, -2.3, 1.00, 4.8,  22, -18, 40),
    )):
        b.lathe(f"Quartz_{qi}", (qx, qy, 2.4), [(0.0, qr * 0.85), (qh * 0.68, qr), (qh, 0.0)],
                mat="MineralQuartz", axis="Z", rot_deg=(rx, ry, rz), sides=6)
    # Center bay: Raw muted forest-jade / moss-agate ore chunks (ZERO neon glow!)
    b.block("MatrixC", (0.2, -0.4, 2.0), (6.4, 10.6, 2.0), mat="SootStone", rot_deg=(-2, 4, -8), bevel_cm=0.7, segments=2)
    for ji, (jx, jy, jr, jh, rx, ry) in enumerate((
        (0.2,  0.4, 1.65, 6.8,  12,  10),
        (-1.4, -1.8, 1.25, 5.2, -20, -14),
        (1.8, -1.2, 1.30, 5.6,  18, -16),
        (0.6,  2.6, 1.05, 4.2, -14,  22),
    )):
        b.lathe(f"Jade_{ji}", (jx, jy, 2.2), [(0.0, jr * 0.8), (jh * 0.62, jr), (jh, 0.0)],
                mat="MineralJade", axis="Z", rot_deg=(rx, ry, ji * 40), sides=6)
    # Right bay: Raw dark pyrite cubes + folded aged parchment field tag
    for pi, (px, py, ps, rot) in enumerate((
        (8.6, -2.4, (3.2, 3.0, 3.1), (18, 24, 35)),
        (10.2, 1.8, (2.6, 2.8, 2.5), (-14, 32, -22)),
        (7.4,  2.2, (2.4, 2.2, 2.6), (26, -18, 52)),
    )):
        b.block(f"Pyrite_{pi}", (px, py, 2.8), ps, mat="MineralPyrite", rot_deg=rot, bevel_cm=0.22, segments=1)
    b.block("FieldTag", (9.2, -5.8, 1.7), (5.8, 3.2, 0.28), mat="AgedParchment", rot_deg=(0, 0, -11), bevel_cm=0.05, segments=1)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def build_herb_tray_r6() -> dict:
    """5. SM_WH_HerbTray_R6: Hand-joined dark-oak herbalist sorting tray with dried sage, roots & reagent packets."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_HerbTray_R6", seed=6105, ground_mud_cm=3.0)
    # Hand-joined sorting tray (38 x 24 x 4.4 cm) with recessed compartments
    b.block("TrayBot", (0.0, 0.0, 0.6), (38.0, 24.0, 1.2), mat="DarkWood", bevel_cm=0.16, segments=1)
    b.block("RimN", (0.0,  11.4, 2.2), (38.0, 1.2, 3.6), mat="OiledOak", bevel_cm=0.18, segments=1)
    b.block("RimS", (0.0, -11.4, 2.2), (38.0, 1.2, 3.6), mat="OiledOak", bevel_cm=0.18, segments=1)
    b.block("RimW", (-18.4, 0.0, 2.4), (1.2, 22.0, 4.0), mat="OiledOak", bevel_cm=0.18, segments=1)
    b.block("RimE", ( 18.4, 0.0, 2.4), (1.2, 22.0, 4.0), mat="OiledOak", bevel_cm=0.18, segments=1)
    b.block("DivV", (-2.5, 0.0, 2.0), (0.8, 21.8, 2.8), mat="DarkWood", bevel_cm=0.10, segments=1)
    b.block("DivH", (8.0, 0.0, 2.0), (19.6, 0.8, 2.8), mat="DarkWood", bevel_cm=0.10, segments=1)
    # Left compartment: Tied dried sage & forest-herb bundle (muted olive-grey leaves + hemp twine!)
    rng = random.Random(6105)
    for si in range(7):
        oy = -5.5 + si * 1.8 + rng.uniform(-0.4, 0.4)
        b.tube(f"HerbStem_{si}",
               [(-16.0, oy * 0.7, 1.8), (-11.0, oy * 0.45, 2.6 + (si % 2) * 0.6), (-5.2, oy * 0.85, 2.0)],
               radius_cm=[0.32, 0.40, 0.25], mat="DarkBark", sides=6)
        for lf in range(4):
            lx = -14.8 + lf * 2.8 + rng.uniform(-0.5, 0.5)
            ly = oy + rng.uniform(-1.4, 1.4)
            b.block(f"Leaf_{si}_{lf}", (lx, ly, 2.7 + rng.uniform(0.0, 1.0)), (2.6, 1.1, 0.35),
                    mat="DriedHerb", rot_deg=(rng.uniform(-22, 22), rng.uniform(-18, 18), rng.uniform(-40, 40)), bevel_cm=0.12, segments=1)
    b.ring_torus("BundleTie", (-10.8, 0.0, 2.4), 2.4, 0.38, mat="Rope", axis="X", major_segs=10)
    # Upper-right compartment: Gnarled dried mandrake/forest roots
    for ri, (ry, rz) in enumerate(((-5.8, 2.2), (-3.2, 2.8), (-8.2, 2.0))):
        b.tube(f"Root_{ri}", [(0.5, ry, rz), (5.5, ry + 1.4, rz + 0.8), (11.5, ry - 0.8, rz + 0.3), (15.5, ry + 0.6, rz - 0.2)],
               radius_cm=[0.95, 0.75, 0.50, 0.28], mat="DarkBark", sides=7)
    # Lower-right compartment: 3 folded twine-tied aged parchment apothecary reagent packets + corked phial
    for pi, (px, py, pyaw) in enumerate(((3.2, 5.2, 8.0), (10.6, 5.8, -14.0), (7.2, 6.2, 22.0))):
        pz = 1.9 if pi < 2 else 3.4
        b.block(f"Packet_{pi}", (px, py, pz), (6.2, 4.4, 1.4), mat="AgedParchment", rot_deg=(0, 0, pyaw), bevel_cm=0.35, segments=2)
        b.block(f"PacketTie_{pi}", (px, py, pz), (0.5, 4.55, 1.55), mat="Rope", rot_deg=(0, 0, pyaw), bevel_cm=0.06, segments=1)
    b.lathe("TrayVial", (15.0, 6.2, 1.2),
            [(0.0, 1.6), (0.6, 1.8), (4.8, 1.8), (6.0, 1.0), (7.4, 1.0), (7.8, 1.2)],
            mat="DarkAmberGlass", axis="Z", sides=12)
    b.lathe("TrayVialCork", (15.0, 6.2, 8.8), [(0.0, 0.85), (1.3, 1.0)], mat="Cork", axis="Z", sides=10)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def build_mortar_scale_r6() -> dict:
    """6. SM_WH_MortarScale_R6: Turned weathered granite mortar & pestle + tarnished-brass apothecary scale."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_MortarScale_R6", seed=6106, ground_mud_cm=3.0)
    # Left: Turned weathered granite mortar (-10.5, 0) with concave rim, crushed herb mound & stone pestle
    mx, my = -10.5, 0.5
    b.lathe("MortarBody", (mx, my, 0.0), [
        (0.0, 4.8), (1.4, 5.4), (2.4, 4.8), (5.5, 6.6), (9.8, 7.6), (11.2, 8.2),
        (11.6, 7.2), (10.5, 6.0), (6.5, 4.8), (4.0, 3.2), (3.5, 0.0),
    ], mat="Stone", axis="Z", sides=18)
    b.lathe("CrushedHerbs", (mx, my, 3.6), [(0.0, 3.8), (1.8, 4.2), (2.6, 0.0)], mat="DriedHerb", axis="Z", sides=14)
    b.lathe("Pestle", (mx + 1.4, my - 0.8, 5.2),
            [(0.0, 2.2), (2.5, 2.0), (8.0, 1.25), (14.5, 1.55), (16.5, 1.35), (17.2, 0.0)],
            mat="Stone", axis="Z", rot_deg=(28.0, 18.0, -25.0), sides=12)
    # Right: Tarnished-brass apothecary balance scale (+8.5, 0)
    sx, sy = 8.5, -0.5
    b.lathe("ScaleBase", (sx, sy, 0.0),
            [(0.0, 5.8), (1.4, 5.6), (2.4, 4.2), (4.2, 2.2), (5.2, 1.4), (22.5, 0.9), (24.5, 1.6), (26.2, 0.5)],
            mat="AntiqueBronze", axis="Z", sides=16)
    b.beam("ScaleBeam", (sx - 9.5, sy, 23.6), (sx + 9.5, sy, 23.6), 0.75, 0.95, mat="AntiqueBronze")
    b.block("ScalePointer", (sx, sy, 21.8), (0.4, 0.4, 3.4), mat="ScaleIron", bevel_cm=0.05, segments=1)
    for side_x in (-8.8, 8.8):
        px = sx + side_x
        pan_z = 9.2 if side_x < 0 else 9.8
        b.ring_torus(f"Hook_{side_x:.0f}", (px, sy, 23.0), 0.65, 0.18, mat="AntiqueBronze", axis="Y", major_segs=8)
        for ci in range(3):
            ca = ci * math.tau / 3.0
            b.beam(f"Chain_{side_x:.0f}_{ci}", (px, sy, 22.6),
                   (px + 3.4 * math.cos(ca), sy + 3.4 * math.sin(ca), pan_z + 0.8), 0.18, 0.18, mat="ScaleIron")
        b.lathe(f"Pan_{side_x:.0f}", (px, sy, pan_z),
                [(0.0, 0.0), (0.3, 2.4), (0.9, 3.7), (1.3, 3.9), (1.4, 3.5), (0.7, 2.2), (0.4, 0.0)],
                mat="AntiqueBronze", axis="Z", sides=14)
    # 3 graduated brass calibration weights beside scale base
    for wi, (wx, wy, wr, wh) in enumerate(((1.2, 6.2, 1.25, 2.4), (4.2, 6.8, 1.0, 1.9), (6.6, 6.5, 0.78, 1.5))):
        b.lathe(f"Weight_{wi}", (wx, wy, 0.0),
                [(0.0, wr), (wh * 0.72, wr), (wh * 0.82, wr * 0.55), (wh, wr * 0.62), (wh + 0.3, 0.0)],
                mat="AntiqueBronze", axis="Z", sides=10)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def _add_blown_flask(b: pg.AssetBuilder, prefix: str, pos, r_body: float, h_body: float, r_neck: float, h_neck: float,
                     glass_mat: str, has_label=True, has_wax=True, has_twine=True):
    x, y, z = pos
    prof = [
        (0.0, r_body * 0.76),
        (h_body * 0.15, r_body * 0.96),
        (h_body * 0.55, r_body),
        (h_body * 0.86, r_body * 0.86),
        (h_body, r_neck * 1.15),
        (h_body + h_neck * 0.82, r_neck),
        (h_body + h_neck, r_neck * 1.28),
        (h_body + h_neck + 0.55, r_neck * 1.22),
        (h_body + h_neck + 0.65, r_neck * 0.78),
    ]
    b.lathe(f"{prefix}_Glass", (x, y, z), prof, mat=glass_mat, axis="Z", sides=14)
    top_z = z + h_body + h_neck + 0.2
    b.lathe(f"{prefix}_Cork", (x, y, top_z), [(0.0, r_neck * 0.72), (2.2, r_neck * 0.92), (2.4, 0.0)], mat="Cork", axis="Z", sides=10)
    if has_wax:
        b.lathe(f"{prefix}_WaxCap", (x, y, top_z + 1.2), [(0.0, r_neck * 1.05), (0.9, r_neck * 1.08), (1.4, r_neck * 0.75), (1.5, 0.0)],
                mat="DarkWax", axis="Z", sides=10)
    if has_twine:
        for ti in range(2):
            b.ring_torus(f"{prefix}_Twine{ti}", (x, y, z + h_body + 0.8 + ti * 0.75), r_neck * 1.12, 0.24, mat="Rope", axis="Z", major_segs=12)
    if has_label:
        # Weathered aged parchment curved label patch hugging bottle front
        b.block(f"{prefix}_Label", (x, y + r_body * 0.94, z + h_body * 0.50), (r_body * 1.05, 0.35, h_body * 0.40),
                mat="AgedParchment", bevel_cm=0.06, segments=1)


def build_flask_set_a_r6() -> dict:
    """7. SM_WH_ApothecaryFlaskSetA_R6: Smoked olive & dark-amber blown-glass apothecary trio."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_ApothecaryFlaskSetA_R6", seed=6107, ground_mud_cm=3.0)
    _add_blown_flask(b, "TallAmber",  (-5.8, -1.2, 0.0), 3.6, 13.5, 1.25, 5.8, "DarkAmberGlass",   has_label=True,  has_wax=True,  has_twine=True)
    _add_blown_flask(b, "SquatOlive", ( 2.6,  1.6, 0.0), 4.6,  9.2, 1.40, 4.4, "SmokedOliveGlass", has_label=True,  has_wax=False, has_twine=True)
    _add_blown_flask(b, "PhialSlate", ( 8.8, -2.0, 0.0), 2.5,  8.4, 0.95, 3.8, "SlateGlass",       has_label=False, has_wax=True,  has_twine=False)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def build_flask_set_b_r6() -> dict:
    """8. SM_WH_ApothecaryFlaskSetB_R6: Slate & olive tincture pair + small stoneware oil cruet."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_ApothecaryFlaskSetB_R6", seed=6108, ground_mud_cm=3.0)
    _add_blown_flask(b, "TincOlive", (-4.8,  0.6, 0.0), 3.3, 12.2, 1.15, 5.2, "SmokedOliveGlass", has_label=True,  has_wax=True, has_twine=True)
    _add_blown_flask(b, "TincAmber", ( 2.0, -1.8, 0.0), 2.8,  9.8, 1.05, 4.2, "DarkAmberGlass",   has_label=False, has_wax=True, has_twine=True)
    # Small stoneware oil cruet with loop handle
    cx, cy = 7.4, 1.2
    b.lathe("CruetBody", (cx, cy, 0.0),
            [(0.0, 2.8), (1.8, 3.8), (5.8, 4.1), (9.4, 2.4), (12.2, 1.5), (13.0, 1.85), (13.2, 1.2)],
            mat="Stoneware", axis="Z", sides=14)
    b.lathe("CruetCork", (cx, cy, 13.0), [(0.0, 1.0), (1.8, 1.15), (2.0, 0.0)], mat="Cork", axis="Z", sides=10)
    b.tube("CruetHandle", [(cx + 1.6, cy, 11.4), (cx + 4.8, cy, 10.2), (cx + 5.2, cy, 7.2), (cx + 3.6, cy, 4.8)],
           radius_cm=[0.55, 0.60, 0.60, 0.55], mat="Stoneware", sides=8)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def build_stoneware_jug_r6() -> dict:
    """9. SM_WH_StonewareJug_R6: Hand-thrown Normandy ash-umber stoneware pitcher with handle & hemp tie."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_StonewareJug_R6", seed=6109, ground_mud_cm=4.0)
    b.lathe("JugBody", (0.0, 0.0, 0.0), [
        (0.0, 5.4), (1.2, 5.9), (2.8, 5.6), (7.0, 8.2), (12.5, 8.6), (16.8, 6.8),
        (19.5, 4.4), (22.6, 4.1), (24.8, 4.9), (25.6, 4.5), (24.5, 3.8), (21.5, 3.4),
    ], mat="Stoneware", axis="Z", sides=18)
    # Pinched pouring spout lip at -X
    b.block("PourSpout", (-4.8, 0.0, 24.4), (2.4, 2.2, 2.6), mat="Stoneware", rot_deg=(0, -28, 0), bevel_cm=0.45, segments=2)
    # Thick wheel-pulled strap handle at +X
    b.tube("JugHandle", [(4.0, 0.0, 22.8), (8.6, 0.0, 22.0), (10.4, 0.0, 16.5), (9.8, 0.0, 11.2), (7.4, 0.0, 8.6)],
           radius_cm=[0.95, 1.05, 1.10, 1.05, 0.95], mat="Stoneware", sides=10)
    for ti in range(3):
        b.ring_torus(f"JugTwine_{ti}", (0.0, 0.0, 19.6 + ti * 0.72), 4.55, 0.28, mat="Rope", axis="Z", major_segs=14)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def build_pewter_bowl_set_r6() -> dict:
    """10. SM_WH_PewterBowlSet_R6: Hammered tarnished-pewter dish + turned walnut bowl with dried forest boletes."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_PewterBowlSet_R6", seed=6110, ground_mud_cm=3.0)
    # Shallow hammered pewter apothecary saucer-dish at (-6.0, 0)
    b.lathe("PewterDish", (-5.5, 0.0, 0.0), [
        (0.0, 5.2), (0.6, 6.0), (1.6, 8.4), (2.4, 9.2), (2.8, 8.8), (1.8, 7.6), (0.9, 5.4), (0.7, 0.0),
    ], mat="Pewter", axis="Z", sides=18)
    # Turned dark walnut herb bowl seated partially overlapping/beside at (+6.8, 1.0)
    bx, by = 6.8, 1.0
    b.lathe("WalnutBowl", (bx, by, 0.0), [
        (0.0, 4.2), (1.2, 5.0), (3.8, 7.4), (7.2, 8.2), (7.8, 7.6), (6.8, 6.8), (3.2, 5.6), (1.4, 3.6), (1.2, 0.0),
    ], mat="DarkWood", axis="Z", sides=18)
    # 3 muted brown dried forest boletes & dried sage leaves resting cleanly in dish & bowl
    for mi, (mx, my, mz, mr, mh, rot) in enumerate((
        (-6.2, -1.2, 0.8, 2.3, 3.2, (22, -14, 15)),
        (-3.6,  1.6, 0.9, 1.8, 2.6, (-18, 28, -40)),
        (bx - 1.2, by + 0.5, 1.8, 2.2, 3.4, (14, 16, 30)),
        (bx + 1.8, by - 1.4, 1.9, 1.9, 2.8, (-24, -12, 75)),
    )):
        b.lathe(f"ShroomStem_{mi}", (mx, my, mz), [(0.0, mr * 0.42), (mh * 0.7, mr * 0.34), (mh, mr * 0.28)],
                mat="AgedParchment", axis="Z", rot_deg=rot, sides=8)
        b.lathe(f"ShroomCap_{mi}", (mx, my, mz + mh * 0.72), [(0.0, mr * 0.95), (mr * 0.55, mr), (mr * 0.92, mr * 0.45), (mr * 1.05, 0.0)],
                mat="LeatherUmber", axis="Z", rot_deg=rot, sides=10)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def build_window_herb_pot_r6() -> dict:
    """11. SM_WH_WindowHerbPot_R6: Moss-rimmed weathered dark earthenware pot with humus soil & sage sprigs."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_WindowHerbPot_R6", seed=6111, ground_mud_cm=5.0)
    # Weathered dark earthenware pot (16 cm tall, rolled thick lip, zero bright cartoon orange!)
    b.lathe("PotBody", (0.0, 0.0, 0.0), [
        (0.0, 5.2), (1.0, 5.6), (11.8, 7.6), (12.4, 8.4), (14.8, 8.6), (15.4, 7.8), (14.4, 7.0), (11.5, 6.4),
    ], mat="DarkTerracotta", axis="Z", sides=18)
    b.lathe("SoilMound", (0.0, 0.0, 12.2), [(0.0, 6.8), (1.8, 5.2), (2.6, 0.0)], mat="HumusSoil", axis="Z", sides=14)
    # Multi-stem muted forest sage / rosemary herb bush
    rng = random.Random(6111)
    for si in range(9):
        ang = si * math.tau / 9.0 + rng.uniform(-0.2, 0.2)
        r0 = rng.uniform(0.8, 3.2)
        h_s = rng.uniform(8.5, 13.5)
        r1 = r0 + rng.uniform(2.5, 5.2)
        p0 = (r0 * math.cos(ang), r0 * math.sin(ang), 13.4)
        p1 = ((r0 + r1) * 0.5 * math.cos(ang), (r0 + r1) * 0.5 * math.sin(ang), 13.4 + h_s * 0.55)
        p2 = (r1 * math.cos(ang), r1 * math.sin(ang), 13.4 + h_s)
        b.tube(f"Stem_{si}", [p0, p1, p2], radius_cm=[0.30, 0.24, 0.16], mat="DarkBark", sides=6)
        for li in range(5):
            t = 0.28 + 0.72 * (li / 4.0)
            lx = p0[0] + (p2[0] - p0[0]) * t + rng.uniform(-1.0, 1.0)
            ly = p0[1] + (p2[1] - p0[1]) * t + rng.uniform(-1.0, 1.0)
            lz = p0[2] + (p2[2] - p0[2]) * t
            b.block(f"SageLeaf_{si}_{li}", (lx, ly, lz), (2.4, 1.1, 0.34), mat="DriedHerb",
                    rot_deg=(rng.uniform(-35, 35), rng.uniform(-35, 35), math.degrees(ang) + rng.uniform(-50, 50)),
                    bevel_cm=0.10, segments=1)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def build_candlestick_r6() -> dict:
    """12. SM_WH_Candlestick_R6: Forged-iron/brass chamberstick saucer, ring handle, dripped beeswax & wick."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_Candlestick_R6", seed=6112, ground_mud_cm=3.0)
    # Forged dark-iron saucer + tarnished-brass drip cup
    b.lathe("Saucer", (0.0, 0.0, 0.0), [
        (0.0, 5.2), (0.6, 5.8), (1.5, 6.8), (2.1, 7.0), (2.3, 6.4), (1.3, 5.4), (0.9, 2.6),
        (3.4, 2.8), (4.2, 3.4), (4.6, 3.0), (3.8, 2.2), (1.4, 2.0), (1.2, 0.0),
    ], mat="ScaleIron", axis="Z", sides=18)
    b.ring_torus("FingerRing", (7.4, 0.0, 2.6), 2.1, 0.42, mat="AntiqueBronze", axis="Y", major_segs=14)
    # Tapered honey-ochre beeswax pillar (top at Z = 18.8 cm) with pooled wax & organic drips
    b.lathe("CandleBody", (0.0, 0.0, 2.2), [
        (0.0, 2.1), (3.0, 2.15), (12.0, 2.05), (15.8, 1.92), (16.6, 1.55), (16.1, 0.85), (15.8, 0.0),
    ], mat="Beeswax", axis="Z", sides=16)
    b.lathe("WaxPool", (0.0, 0.0, 1.0), [(0.0, 3.2), (0.55, 2.8), (0.85, 0.0)], mat="Beeswax", axis="Z", sides=14)
    for di, (ang_d, len_d) in enumerate(((25, 7.2), (110, 5.4), (205, 8.8), (295, 4.6), (340, 6.4))):
        ra = math.radians(ang_d)
        r = 1.98
        b.tube(f"Drip_{di}",
               [(r * math.cos(ra), r * math.sin(ra), 18.2),
                ((r + 0.14) * math.cos(ra), (r + 0.14) * math.sin(ra), 18.2 - len_d * 0.55),
                ((r + 0.18) * math.cos(ra), (r + 0.18) * math.sin(ra), 18.2 - len_d)],
               radius_cm=[0.32, 0.36, 0.46], mat="Beeswax", sides=6)
    # Charred curved wick rising to Z = 20.4 cm
    b.tube("Wick", [(0.0, 0.0, 17.8), (0.15, 0.1, 19.2), (0.35, 0.2, 20.4)], radius_cm=[0.18, 0.15, 0.12], mat="CharredWood", sides=6)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def build_hearth_grate_r6() -> dict:
    """13. SM_WH_HearthGrate_R6: Forged-iron fireplace andirons/grate + ash mound + crossed charred oak logs."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_HearthGrate_R6", seed=6113, ground_mud_cm=8.0)
    # Sculpted dark ash & coal mound base
    b.lathe("AshMound", (0.0, 0.0, 0.0), [(0.0, 32.0), (3.5, 26.0), (6.8, 16.0), (8.2, 0.0)], mat="SootStone", axis="Z", sides=16)
    # Twin forged-iron fireplace andirons (X = -24, +24 cm) with front scrolled finials & rear feet
    for sx in (-24.0, 24.0):
        b.block(f"AndironRail_{sx:.0f}", (sx, 0.0, 8.5), (3.4, 38.0, 3.2), mat="ScaleIron", bevel_cm=0.35, segments=1)
        b.block(f"AndironFootB_{sx:.0f}", (sx, -17.0, 4.0), (4.0, 4.0, 8.5), mat="ScaleIron", bevel_cm=0.30, segments=1)
        b.block(f"AndironFootF_{sx:.0f}", (sx,  17.5, 13.5), (4.4, 4.4, 27.5), mat="ScaleIron", bevel_cm=0.35, segments=1)
        b.lathe(f"Finial_{sx:.0f}", (sx, 17.5, 26.8), [(0.0, 2.2), (1.8, 3.8), (4.2, 3.4), (5.8, 1.4), (6.4, 0.0)],
                mat="ScaleIron", axis="Z", sides=10)
    # 4 Cross iron grate bars resting across andirons (Z = 10.5 cm)
    for gy in (-12.0, -4.0, 4.0, 12.0):
        b.block(f"GrateBar_{gy:.0f}", (0.0, gy, 10.6), (56.0, 2.4, 2.2), mat="ScaleIron", bevel_cm=0.22, segments=1)
    # 5 Crossed charred split oak logs arranged as an airy pyramid above the grate (leaves clear center for ember glow!)
    logs = [
        ("Log0", (-22.0, -5.0, 13.5), ( 22.0, -6.5, 14.5), 4.6, "CharredWood"),
        ("Log1", (-20.0,  6.5, 13.8), ( 21.0,  5.0, 14.2), 4.3, "CharredWood"),
        ("Log2", (-16.0, -8.0, 17.5), ( 15.0,  9.5, 23.0), 4.0, "DarkBark"),
        ("Log3", ( 17.0, -7.5, 17.2), (-14.0,  8.5, 24.0), 3.8, "CharredWood"),
        ("Log4", ( -8.0,  9.0, 16.5), (  9.0, -9.0, 22.5), 3.5, "DarkBark"),
    ]
    for nm, p0, p1, rad, mat in logs:
        b.tube(nm, [p0, ((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5, (p0[2] + p1[2]) * 0.5 + 0.8), p1],
               radius_cm=[rad, rad * 0.94, rad * 0.88], mat=mat, sides=8)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.45))


def build_firewood_rack_r6() -> dict:
    """14. SM_WH_FirewoodRack_R6: Dark weathered oak floor cradle holding 8 split dark-bark oak hearth logs."""
    clear_scene()
    b = pg.AssetBuilder("SM_WH_FirewoodRack_R6", seed=6114, ground_mud_cm=12.0)
    # Heavy dark-oak timber cradle bearers & mortised side standards (112 x 44 x 50 cm)
    for sx in (-46.0, 46.0):
        b.block(f"Skid_{sx:.0f}", (sx, 0.0, 3.0), (8.0, 44.0, 6.0), mat="DarkWood", bevel_cm=0.45, segments=1)
        b.block(f"PostF_{sx:.0f}", (sx,  18.5, 25.0), (6.5, 6.5, 44.0), mat="DarkWood", bevel_cm=0.40, segments=1)
        b.block(f"PostB_{sx:.0f}", (sx, -18.5, 25.0), (6.5, 6.5, 44.0), mat="DarkWood", bevel_cm=0.40, segments=1)
    b.block("BraceF", (0.0,  18.5, 10.5), (96.0, 4.5, 5.5), mat="DarkWood", bevel_cm=0.30, segments=1)
    b.block("BraceB", (0.0, -18.5, 10.5), (96.0, 4.5, 5.5), mat="DarkWood", bevel_cm=0.30, segments=1)
    # 8 stacked seasoned dark-bark oak logs (3 bottom, 3 middle, 2 top) with weathered split heartwood end-caps!
    rng = random.Random(6114)
    rows = [
        (-11.5, 13.0, 6.2), (0.0, 12.6, 6.0), (11.5, 13.2, 5.8),
        (-9.5,  23.8, 5.8), (1.2, 23.4, 5.9), (11.2, 24.0, 5.5),
        (-5.2,  33.6, 5.4), (5.8, 33.4, 5.6),
    ]
    for li, (ly, lz, lr) in enumerate(rows):
        hl = 53.0 + rng.uniform(-3.0, 3.0)
        dy = rng.uniform(-1.0, 1.0)
        dz = rng.uniform(-0.8, 0.8)
        b.lathe(f"OakLog_{li}", (rng.uniform(-2.0, 2.0), ly + dy, lz + dz),
                [(-hl, lr * 0.96), (-hl * 0.3, lr * 1.03), (hl * 0.3, lr * 0.98), (hl, lr * 0.94)],
                mat="DarkBark", axis="X", rot_deg=(rng.uniform(-12, 12), rng.uniform(-1.5, 1.5), rng.uniform(-2.0, 2.0)),
                sides=9, cap_mat="SplitHeartwood")
    b.add_collider((0.0, 0.0, 23.0), (112.0, 44.0, 46.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.48, 0.25))


def render_blender_qa(manifest: list):
    """Render 14 Blender Workbench thumbnails (composed into a contact sheet by system Python)."""
    tmp_dir = REVIEW_DIR / "BlenderThumbs"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    meta = []

    for entry in manifest:
        clear_scene()
        fbx = Path(entry["lods"][0]["file"])
        bpy.ops.import_scene.fbx(filepath=str(fbx))
        objs = [o for o in bpy.context.scene.objects if o.type == "MESH" and not o.name.startswith("UCX_")]
        if not objs:
            continue
        for o in objs:
            for slot in o.material_slots:
                m = slot.material
                if m:
                    base_name = m.name.split(".")[0]
                    col = pg.PREVIEW_COLORS.get(base_name, (0.3, 0.26, 0.22))
                    m.diffuse_color = (col[0], col[1], col[2], 1.0)
                    if m.use_nodes and m.node_tree:
                        bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                        if bsdf:
                            bsdf.inputs["Base Color"].default_value = (col[0], col[1], col[2], 1.0)
        pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        ctr = (mn + mx) * 0.5
        ext = (mx - mn).length
        dist = max(0.28, ext * 1.45)

        cam_data = bpy.data.cameras.new("Cam")
        cam_data.lens = 50.0
        cam = bpy.data.objects.new("Cam", cam_data)
        bpy.context.collection.objects.link(cam)
        bpy.context.scene.camera = cam
        cam.location = ctr + Vector((dist * 0.72, -dist * 0.85, dist * 0.62))
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()

        scene = bpy.context.scene
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.display.shading.light = "STUDIO"
        scene.display.shading.color_type = "MATERIAL"
        scene.display.shading.show_cavity = True
        scene.display.shading.cavity_type = "BOTH"
        scene.world = bpy.data.worlds.new("W")
        scene.world.color = (0.11, 0.115, 0.13)
        scene.render.resolution_x = 480
        scene.render.resolution_y = 360
        out_png = tmp_dir / f"{entry['name']}.png"
        scene.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)
        meta.append({"name": entry["name"], "tris": entry["lods"][0]["triangles"], "open": entry.get("open_edges", 0), "png": str(out_png)})
    (tmp_dir / "thumbs.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"BLENDER_QA_THUMBS_SAVED={len(meta)}")


def main():
    builders = [
        build_open_herbarium_r6,
        build_grimoire_row_r6,
        build_grimoire_stack_r6,
        build_mineral_box_r6,
        build_herb_tray_r6,
        build_mortar_scale_r6,
        build_flask_set_a_r6,
        build_flask_set_b_r6,
        build_stoneware_jug_r6,
        build_pewter_bowl_set_r6,
        build_window_herb_pot_r6,
        build_candlestick_r6,
        build_hearth_grate_r6,
        build_firewood_rack_r6,
    ]
    manifest = []
    for fn in builders:
        res = fn()
        manifest.append(res)
        tris0 = res["lods"][0]["triangles"]
        opn = res.get("open_edges", 0)
        print(f"[R6-PROP] {res['name']:30s} tris={tris0:5d} open={opn} mats={res['materials']}")
        if opn != 0:
            raise RuntimeError(f"Non-watertight mesh {res['name']}: open_edges={opn}")

    # Also rebuild fixed SM_WitchHut_GatePost_R5 (ScaleIron upper strap + forged corner rivets!)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_witch_hut_r5_assets as r5_b
    gp_res = r5_b.build_gate_post_r5()
    print(f"[R5-FIX]  {gp_res['name']:30s} tris={gp_res['lods'][0]['triangles']:5d} open={gp_res.get('open_edges',0)} mats={gp_res['materials']}")

    man_path = SRC_ROOT / "props_manifest_r6.json"
    man_path.write_text(json.dumps({"props": manifest, "gatepost_fix": gp_res}, indent=2), encoding="utf-8")
    render_blender_qa(manifest)
    print("WITCH_HUT_R6_PROPS_BUILD_OK", len(manifest))


if __name__ == "__main__":
    main()
