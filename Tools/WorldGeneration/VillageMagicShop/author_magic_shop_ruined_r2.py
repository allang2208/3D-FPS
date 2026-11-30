"""Blender 5.1 R2 Overhaul for HillsVillageMagicShop:
1. Upgrades SM_MagicShop_RuinedShell exterior/interior walls to match all other village shops'
   Normandy triplanar relief stone masonry (MI_Main_StoneWall_00A / MI_Main_StoneWall_00B_Gray /
   MI_StoneWall_Pieces_00A / MI_Main_Mortar_00A) + jagged stepped masonry breach, peeled plaster,
   cracked walnut wainscoting, snapped coffered beams, half-detached front door, crooked shutters,
   damaged herringbone floor & torn rug, and exposed broken vaulted trusses.
2. Upgrades SM_MagicShop_Shell exterior stonework (dado/quoins/plaster) for village cohesion.
3. Replaces crude R1 RuinedFurnishings with richly detailed AAA ruined hero setpieces:
   - SM_MagicShop_RuinedFixtures_1F (standing/toppled bookcases, library ladder, knocked-over lectern,
     ransacked vitrine counter + scale + overturned stool, ajar credenza + candelabrum, leaning staff
     rack, askew octagon stand, fallen gilded chandelier + dangling chain, crooked star-chart wall frames,
     snapped collapse rafters & slates, exterior fallen signboard & broken crate).
   - SM_MagicShop_RuinedFixtures_2F (ransacked executive desk with pulled/dumped drawers + scrolls/lamp,
     knocked-over high-back crimson throne, dusty guest chairs, reading chaise & round table, surviving
     archive bookcases & ajar credenza, half-shattered brass Astrolabe with fallen zodiac ring & cracked
     sun crystal, crooked star-chart frames, and 2F collapse debris).
4. Renders 5 high-res EEVEE exterior + interior + hero prop review shots into ArtReviews/R2/.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "VillageStable/PropsR43"))
sys.path.insert(0, str(HERE))

import props_geom  # noqa: E402
from props_geom import AssetBuilder  # noqa: E402
import author_magic_shop_assets as base  # noqa: E402
from author_magic_shop_assets import (  # noqa: E402
    BOOKCASE_SHELF_TOPS,
    OCTAGON_STAND_PAD_Z,
    OCTAGON_STAND_RADIUS,
    SLAB_T,
    STAFF_RACK_PAD_Z,
    STAFF_RACK_SLOT_XS,
    W_IN,
    W_OUT,
    WALL_T,
    Y_BACK,
    Y_FRONT,
    Y_IN0,
    Y_IN1,
    Z_1F,
    Z_2F,
    Z_EAVE,
    Z_RIDGE,
    add_box,
    add_cylinder_disc_planar_uv,
    add_gable_prism,
    add_poly_sphere,
    add_sloped_slab,
    add_wall_with_openings,
    aim_camera,
    clear_scene,
    setup_render,
)

# Register R2 Village Masonry & Ruined Interior materials
R2_UV = {
    "RuinStoneWall": 2.40,
    "RuinStoneGray": 2.20,
    "RuinStonePieces": 2.00,
    "RuinMortar": 2.20,
    "RuinTornRug": 1.65,
    "RuinStarChart": 0.90,
    "RuinCrystalDim": 0.40,
    "ChapelLimewash": 1.60,
}
R2_PREVIEW = {
    "RuinStoneWall": (0.37, 0.34, 0.29),
    "RuinStoneGray": (0.43, 0.43, 0.42),
    "RuinStonePieces": (0.31, 0.29, 0.25),
    "RuinMortar": (0.52, 0.48, 0.41),
    "RuinTornRug": (0.32, 0.14, 0.14),
    "RuinStarChart": (0.64, 0.55, 0.40),
    "RuinCrystalDim": (0.18, 0.16, 0.14),
    "ChapelLimewash": (0.70, 0.66, 0.58),
}
props_geom.UV_SCALES_M.update(R2_UV)
props_geom.PREVIEW_COLORS.update(R2_PREVIEW)

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop")
EXCHANGE_DIR = OUT_ROOT / "Exchange"
REVIEW_R2 = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageMagicShop\R2")
REVIEW_R2.mkdir(parents=True, exist_ok=True)


def add_planar_uv_quad_box(b: AssetBuilder, label, center_cm, size_cm, mat, rot_deg=(0, 0, 0)):
    """Watertight thin plaque/canvas/rug whose dominant face maps exact [0,1]x[0,1] UV."""
    obj = b.block(label, center_cm, size_cm, mat=mat, rot_deg=rot_deg, bevel_cm=0.15, segments=1)
    data = obj.data
    uv_layer = data.uv_layers.get("UV0") or data.uv_layers.new(name="UV0")
    uv_layer.active_render = True
    data.uv_layers.active = uv_layer
    # Project in local unrotated space via bounding axes of vertices
    xs = [v.co.x for v in data.vertices]
    ys = [v.co.y for v in data.vertices]
    zs = [v.co.z for v in data.vertices]
    spans = [max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)]
    thin_ax = min(range(3), key=lambda i: spans[i])
    axes = [i for i in range(3) if i != thin_ax]
    mins = [min(xs), min(ys), min(zs)]
    for poly in data.polygons:
        for li in poly.loop_indices:
            co = data.vertices[data.loops[li].vertex_index].co
            u = (co[axes[0]] - mins[axes[0]]) / max(1e-5, spans[axes[0]])
            v = (co[axes[1]] - mins[axes[1]]) / max(1e-5, spans[axes[1]])
            uv_layer.data[li].uv = (max(0.01, min(0.99, u)), max(0.01, min(0.99, v)))
    return obj


# ==============================================================================
# 1. UPGRADED REPAIRED SHELL (Village-cohesive stone dado/quoins + ChapelLimewash)
# ==============================================================================

def build_repaired_shell_r2(out_dir: Path):
    """Repaired shell keeping exact R1 dimensions/openings while matching village masonry & plaster."""
    b = AssetBuilder("SM_MagicShop_Shell", seed=8101, ground_mud_cm=38.0)

    # Buried perimeter stone footing Z = -95..0
    add_box(b, "Footing_N", -W_OUT - 8, W_OUT + 8, -8, Y_IN0 + 4, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "Footing_S", -W_OUT - 8, W_OUT + 8, Y_IN1 - 4, Y_BACK + 8, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "Footing_W", -W_OUT - 8, -W_IN + 4, Y_IN0, Y_IN1, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "Footing_E",  W_IN - 4,  W_OUT + 8, Y_IN0, Y_IN1, -95, 0, "ChapelFooting", bevel=0.5)

    # Exterior lower Normandy dressed fieldstone dado Z = 0..76 (cohesive with Bakery/Gunshop!)
    add_wall_with_openings(b, "Dado_N", "Y", -3.2, 2.0, -W_OUT - 3.2, W_OUT + 3.2, 0, 76, [(-92, 92, 0, 80)], "RuinStoneWall")
    add_box(b, "Dado_S", -W_OUT - 3.2, W_OUT + 3.2, Y_BACK - 2, Y_BACK + 3.2, 0, 76, "RuinStoneWall")
    add_box(b, "Dado_W", -W_OUT - 3.2, -W_OUT + 2, -2, Y_BACK + 2, 0, 76, "RuinStoneWall")
    add_box(b, "Dado_E",  W_OUT - 2,  W_OUT + 3.2, -2, Y_BACK + 2, 0, 76, "RuinStoneWall")

    north_openings = [
        (-85, 85, 0, 250), (-78, 78, 256, 304),
        (-360, -170, 78, 285), (170, 360, 78, 285),
        (-310, -162, 448, 610), (162, 310, 448, 610), (-56, 56, 475, 622),
    ]
    west_openings = [(600, 748, 95, 257), (330, 478, 448, 610)]
    east_openings = [(220, 368, 448, 610)]
    south_openings = [(305, 395, 210, 340), (-275, -127, 448, 610)]

    # Main 24 cm exterior walls in warm weathered ChapelLimewash (matches Bakery/Gunshop repaired upper walls!)
    add_wall_with_openings(b, "Wall_N", "Y", Y_FRONT, Y_IN0, -W_OUT, W_OUT, 0, Z_EAVE, north_openings, "ChapelLimewash")
    add_wall_with_openings(b, "Wall_S", "Y", Y_IN1, Y_BACK, -W_OUT, W_OUT, 0, Z_EAVE, south_openings, "ChapelLimewash")
    add_wall_with_openings(b, "Wall_W", "X", -W_OUT, -W_IN, Y_IN0, Y_IN1, 0, Z_EAVE, west_openings, "ChapelLimewash")
    add_wall_with_openings(b, "Wall_E", "X",  W_IN,  W_OUT, Y_IN0, Y_IN1, 0, Z_EAVE, east_openings, "ChapelLimewash")

    add_gable_prism(b, "Gable_N", Y_FRONT, Y_IN0, W_OUT, Z_EAVE, Z_RIDGE, "ChapelLimewash")
    add_gable_prism(b, "Gable_S", Y_IN1, Y_BACK, W_OUT, Z_EAVE, Z_RIDGE, "ChapelLimewash")

    # Corner cut-stone quoins in Normandy gray stone (MI_Main_StoneWall_00B_Gray)
    for cx_s in (-1, 1):
        for cy_s, yq in ((-1, Y_FRONT), (1, Y_BACK)):
            for i in range(13):
                qz0 = 78 + i * 46
                qz1 = min(Z_EAVE - 4, qz0 + 36)
                wx = 34 if i % 2 == 0 else 22
                wy = 22 if i % 2 == 0 else 34
                x0 = (-W_OUT - 3.5) if cx_s < 0 else (W_OUT - wx + 3.5)
                x1 = (-W_OUT + wx - 3.5) if cx_s < 0 else (W_OUT + 3.5)
                y0 = (yq - 3.5) if cy_s < 0 else (yq - wy + 3.5)
                y1 = (yq + wy - 3.5) if cy_s < 0 else (yq + 3.5)
                add_box(b, f"Quoin_{cx_s}_{cy_s}_{i}", x0, x1, y0, y1, qz0, qz1, "RuinStoneGray", bevel=0.5)

    # Half-timber string course, eave fascia, facade posts & gable braces
    for z_belt, h_belt, proj in ((354, 24, 5.5), (672, 16, 6.0)):
        add_box(b, f"Belt_N_{z_belt}", -W_OUT - proj, W_OUT + proj, -proj, 2, z_belt, z_belt + h_belt, "ChapelTimber")
        add_box(b, f"Belt_S_{z_belt}", -W_OUT - proj, W_OUT + proj, Y_BACK - 2, Y_BACK + proj, z_belt, z_belt + h_belt, "ChapelTimber")
        add_box(b, f"Belt_W_{z_belt}", -W_OUT - proj, -W_OUT + 2, -proj, Y_BACK + proj, z_belt, z_belt + h_belt, "ChapelTimber")
        add_box(b, f"Belt_E_{z_belt}",  W_OUT - 2, W_OUT + proj, -proj, Y_BACK + proj, z_belt, z_belt + h_belt, "ChapelTimber")

    for tx in (-385, -135, 135, 385):
        add_box(b, f"ExtPostN_1F_{tx}", tx - 8, tx + 8, -4.5, 1.5, 76, 354, "ChapelTimber")
        add_box(b, f"ExtPostN_2F_{tx}", tx - 8, tx + 8, -4.5, 1.5, 378, 672, "ChapelTimber")
    for gy, tag_g in ((-3.5, "N"), (Y_BACK + 3.5, "S")):
        b.beam(f"GableKing_{tag_g}", (0, gy, 685), (0, gy, 985), 14, 10, mat="ChapelTimber", wear=0.02)
        b.beam(f"GableTie_{tag_g}", (-340, gy, 745), (340, gy, 745), 12, 10, mat="ChapelTimber", wear=0.02)
        for sx in (-1, 1):
            b.beam(f"GableStrut_{tag_g}_{sx}", (sx * 165, gy, 685), (sx * 165, gy, 872), 12, 10, mat="ChapelTimber", wear=0.02)
            b.beam(f"GableBrace_{tag_g}_{sx}", (0, gy, 745), (sx * 155, gy, 875), 10, 9, mat="ChapelTimber", wear=0.02)

    # Interior Luxury Carved Dark Walnut Wainscoting + Brass Chair Rail + Pilasters + Crown Molding
    def add_wainscot(tag, axis, face_in, inward_sign, u0, u1, z_floor, h_dado, ops):
        f_lo = face_in if inward_sign > 0 else face_in - 3.0
        f_hi = face_in + 3.0 if inward_sign > 0 else face_in
        r_lo = face_in if inward_sign > 0 else face_in - 4.6
        r_hi = face_in + 4.6 if inward_sign > 0 else face_in
        add_wall_with_openings(b, f"Wain_{tag}", axis, f_lo, f_hi, u0, u1, z_floor, z_floor + h_dado, ops, "DarkWood", bevel=0.25)
        add_wall_with_openings(b, f"Skirt_{tag}", axis, r_lo, r_hi, u0, u1, z_floor, z_floor + 14, ops, "DarkWood", bevel=0.3)
        add_wall_with_openings(b, f"Chair_{tag}", axis, r_lo, r_hi, u0, u1, z_floor + h_dado - 3, z_floor + h_dado + 2, ops, "Brass", bevel=0.2)

    add_wainscot("N1", "Y", Y_IN0, +1, -W_IN, W_IN, Z_1F, 76, [(-88, 88, 0, 260)])
    add_wainscot("S1", "Y", Y_IN1, -1, -W_IN, W_IN, Z_1F, 118, [])
    add_wainscot("W1", "X", -W_IN, +1, Y_IN0, Y_IN1, Z_1F, 118, [(596, 752, 85, 265)])
    add_wainscot("E1", "X",  W_IN, -1, Y_IN0, Y_IN1, Z_1F, 118, [])
    add_wainscot("N2", "Y", Y_IN0, +1, -W_IN, W_IN, Z_2F, 74, [])
    add_wainscot("S2", "Y", Y_IN1, -1, -W_IN, W_IN, Z_2F, 74, [])
    add_wainscot("W2", "X", -W_IN, +1, Y_IN0, Y_IN1, Z_2F, 74, [])
    add_wainscot("E2", "X",  W_IN, -1, Y_IN0, Y_IN1, Z_2F, 74, [])

    for py in (292, 540, 820):
        add_box(b, f"PilW1_{py}", -W_IN, -W_IN + 8, py - 9, py + 9, 0, 344, "DarkWood")
        add_box(b, f"CapW1_{py}", -W_IN, -W_IN + 11, py - 12, py + 12, 340, 352, "Brass")
        add_box(b, f"PilW2_{py}", -W_IN, -W_IN + 8, py - 9, py + 9, 370, 676, "DarkWood")
        add_box(b, f"CapW2_{py}", -W_IN, -W_IN + 11, py - 12, py + 12, 672, 684, "Brass")
    for py in (278, 480):
        add_box(b, f"PilE1_{py}", W_IN - 8, W_IN, py - 9, py + 9, 0, 344, "DarkWood")
        add_box(b, f"CapE1_{py}", W_IN - 11, W_IN, py - 12, py + 12, 340, 352, "Brass")
    for py in (185, 430, 680):
        add_box(b, f"PilE2_{py}", W_IN - 8, W_IN, py - 9, py + 9, 370, 676, "DarkWood")
        add_box(b, f"CapE2_{py}", W_IN - 11, W_IN, py - 12, py + 12, 672, 684, "Brass")

    for z_cr in (344, 676):
        add_box(b, f"CrownN_{z_cr}", -W_IN, W_IN, Y_IN0, Y_IN0 + 9, z_cr, z_cr + 8, "DarkWood")
        add_box(b, f"CrownS_{z_cr}", -W_IN, W_IN, Y_IN1 - 9, Y_IN1, z_cr, z_cr + 8, "DarkWood")
        add_box(b, f"CrownW_{z_cr}", -W_IN, -W_IN + 9, Y_IN0, Y_IN1, z_cr, z_cr + 8, "DarkWood")
        add_box(b, f"CrownE_{z_cr}",  W_IN - 9, W_IN, Y_IN0, Y_IN1, z_cr, z_cr + 8, "DarkWood")

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


# ==============================================================================
# 2. OVERHAULED RUINED SHELL (100% Normandy Stone Masonry + Layered Ruined Interior!)
# ==============================================================================

def build_ruined_shell_r2(out_dir: Path):
    """AAA Normandy fieldstone ruined shell matching all other village shops + rich ruined interior."""
    b = AssetBuilder("SM_MagicShop_RuinedShell", seed=9301, ground_mud_cm=58.0)
    rng = random.Random(9301)

    # 1. Buried footing & stepped dressed-stone plinth dado
    add_box(b, "RFoot_N", -W_OUT - 8, W_OUT + 8, -8, Y_IN0 + 4, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "RFoot_S", -W_OUT - 8, W_OUT + 8, Y_IN1 - 4, Y_BACK + 8, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "RFoot_W", -W_OUT - 8, -W_IN + 4, Y_IN0, Y_IN1, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "RFoot_E",  W_IN - 4,  W_OUT + 8, Y_IN0, Y_IN1, -95, 0, "ChapelFooting", bevel=0.5)

    add_wall_with_openings(b, "RDado_N", "Y", -3.5, 2.0, -W_OUT - 3.5, W_OUT + 3.5, 0, 76, [(-92, 92, 0, 80)], "RuinStoneGray")
    add_box(b, "RDado_S", -W_OUT - 3.5, W_OUT + 3.5, Y_BACK - 2, Y_BACK + 3.5, 0, 76, "RuinStoneGray")
    add_box(b, "RDado_W", -W_OUT - 3.5, -W_OUT + 2, -2, Y_BACK + 2, 0, 76, "RuinStoneGray")
    add_box(b, "RDado_E",  W_OUT - 2,  W_OUT + 3.5, -2, Y_BACK + 2, 0, 76, "RuinStoneGray")

    # 2. Main 24 cm exterior walls in AUTHENTIC VILLAGE NORMANDY FIELDSTONE (MI_Main_StoneWall_00A)!
    north_ops = [(-85, 85, 0, 250), (-78, 78, 256, 304),
                 (-360, -170, 78, 285), (170, 360, 78, 285),
                 (-310, -162, 448, 610), (162, 310, 448, 610), (-56, 56, 475, 622)]
    west_ops = [(600, 748, 95, 257), (330, 478, 448, 610)]
    east_ops = [(220, 368, 448, 610), (112, 368, 560, 685)]  # Upper breach drops cleanly into E2N opening — zero hanging blocks!
    south_ops = [(305, 395, 210, 340), (-275, -127, 448, 610)]

    add_wall_with_openings(b, "RWall_N", "Y", Y_FRONT, Y_IN0, -W_OUT, W_OUT, 0, Z_EAVE, north_ops, "RuinStoneWall", bevel=0.4)
    add_wall_with_openings(b, "RWall_S", "Y", Y_IN1, Y_BACK, -W_OUT, W_OUT, 0, Z_EAVE, south_ops, "RuinStoneWall", bevel=0.4)
    add_wall_with_openings(b, "RWall_W", "X", -W_OUT, -W_IN, Y_IN0, Y_IN1, 0, Z_EAVE, west_ops, "RuinStoneWall", bevel=0.4)
    add_wall_with_openings(b, "RWall_E", "X",  W_IN,  W_OUT, Y_IN0, Y_IN1, 0, Z_EAVE, east_ops, "RuinStoneWall", bevel=0.4)

    # Jagged stepped broken masonry teeth STRICTLY seated on solid lower wall (NEVER overhanging E2N window Y=220..368!)
    breach_steps = [
        (106, 146, 558, 650), (142, 184, 558, 614), (180, 222, 558, 586),
        (366, 398, 608, 656), (394, 424, 646, 685),
    ]
    for bi, (ya, yb, za, zb) in enumerate(breach_steps):
        add_box(b, f"BreachStone_{bi}", W_IN - 1.5, W_OUT + 1.5, ya, yb, za, zb, "RuinStonePieces", bevel=1.1)

    # Gable walls in weathered fieldstone + dark-oak half-timber framing
    add_gable_prism(b, "RGable_N", Y_FRONT, Y_IN0, W_OUT, Z_EAVE, Z_RIDGE, "RuinStoneWall")
    add_gable_prism(b, "RGable_S", Y_IN1, Y_BACK, W_OUT, Z_EAVE, Z_RIDGE, "RuinStoneWall")

    # Protruding Normandy cut-stone corner quoins (some weathered/chipped/missing near NE breach!)
    for cx_s in (-1, 1):
        for cy_s, yq in ((-1, Y_FRONT), (1, Y_BACK)):
            for i in range(13):
                if cx_s > 0 and cy_s < 0 and i >= 11:
                    continue  # Crumbled top NE corner quoins
                qz0 = 78 + i * 46
                qz1 = min(Z_EAVE - 4, qz0 + 36)
                wx = 34 if i % 2 == 0 else 22
                wy = 22 if i % 2 == 0 else 34
                x0 = (-W_OUT - 3.8) if cx_s < 0 else (W_OUT - wx + 3.8)
                x1 = (-W_OUT + wx - 3.8) if cx_s < 0 else (W_OUT + 3.8)
                y0 = (yq - 3.8) if cy_s < 0 else (yq - wy + 3.8)
                y1 = (yq + wy - 3.8) if cy_s < 0 else (yq + 3.8)
                add_box(b, f"RQuoin_{cx_s}_{cy_s}_{i}", x0, x1, y0, y1, qz0, qz1, "RuinStoneGray", bevel=0.7)

    # Exterior weathered timber string course, gable trusses & vertical corner/bay timbers
    for z_belt, h_belt, proj in ((354, 22, 5.0), (672, 15, 5.5)):
        add_box(b, f"RBelt_N_{z_belt}", -W_OUT - proj, W_OUT + proj, -proj, 2, z_belt, z_belt + h_belt, "ChapelTimber")
        add_box(b, f"RBelt_S_{z_belt}", -W_OUT - proj, W_OUT + proj, Y_BACK - 2, Y_BACK + proj, z_belt, z_belt + h_belt, "ChapelTimber")
        add_box(b, f"RBelt_W_{z_belt}", -W_OUT - proj, -W_OUT + 2, -proj, Y_BACK + proj, z_belt, z_belt + h_belt, "ChapelTimber")
        if z_belt < 600:
            add_box(b, f"RBelt_E_{z_belt}", W_OUT - 2, W_OUT + proj, -proj, Y_BACK + proj, z_belt, z_belt + h_belt, "ChapelTimber")
        else:
            add_box(b, "RBelt_E_HiN", W_OUT - 2, W_OUT + proj, -proj, 125, z_belt, z_belt + h_belt, "ChapelTimber")
            add_box(b, "RBelt_E_HiS", W_OUT - 2, W_OUT + proj, 380, Y_BACK + proj, z_belt, z_belt + h_belt, "ChapelTimber")

    for tx in (-385, -135, 135, 385):
        add_box(b, f"RExtPost1_{tx}", tx - 8, tx + 8, -4.2, 1.5, 76, 354, "ChapelTimber")
        add_box(b, f"RExtPost2_{tx}", tx - 8, tx + 8, -4.2, 1.5, 376, 672, "ChapelTimber")
    for gy, tag_g in ((-3.5, "N"), (Y_BACK + 3.5, "S")):
        b.beam(f"RGableKing_{tag_g}", (0, gy, 685), (0, gy, 985), 14, 10, mat="ChapelTimber", wear=0.14)
        b.beam(f"RGableTie_{tag_g}", (-340, gy, 745), (340, gy, 745), 12, 10, mat="ChapelTimber", wear=0.14)
        for sx in (-1, 1):
            b.beam(f"RGableStrut_{tag_g}_{sx}", (sx * 165, gy, 685), (sx * 165, gy, 872), 12, 10, mat="ChapelTimber", wear=0.14)
            b.beam(f"RGableBrace_{tag_g}_{sx}", (0, gy, 745), (sx * 155, gy, 875), 10, 9, mat="ChapelTimber", wear=0.14)

    # 3. Cut-Stone Doorway Architrave, Window Sills/Lintels & Broken Storefront Mullions + Stained Glass Shards!
    for sx in (-1, 1):
        add_box(b, f"RDoorJamb_{sx}", sx * 85 - 5, sx * 85 + 5, -3, Y_IN0 + 3, 0, 256, "ChapelTimber", bevel=0.35)
        add_box(b, f"RDoorStone_{sx}", sx * 96 - 6, sx * 96 + 6, -6.5, 2, 0, 312, "RuinStoneGray", bevel=0.55)
    add_box(b, "RDoorLintel", -102, 102, -5.5, Y_IN0 + 4, 249, 258, "ChapelTimber", bevel=0.35)
    add_box(b, "RDoorHeader", -106, 106, -7.5, 4, 304, 316, "RuinStoneGray", bevel=0.55)
    # Clean broken wooden transom mullions only (zero mosaic glass decoration!)
    add_box(b, "RDoorMull", -38, -34, 8, 16, 256, 304, "ChapelTimber", bevel=0.15)
    add_box(b, "RDoorMull2", 34, 38, 8, 16, 256, 304, "ChapelTimber", bevel=0.15)

    # Half-detached carved walnut front door leaf swung 108 deg inward against West inner doorway wall (100% clear entry!)
    b.push_xform(loc_cm=(-83.0, 26.0, 0.0), rot_deg=(0.0, 2.5, -18.0))
    add_box(b, "RBrokenDoorLeaf", -3.0, 3.0, 0.0, 82.0, 0.0, 244.0, "DarkWood", bevel=0.35)
    add_box(b, "RBrokenDoorPanel", -3.6, 3.6, 12.0, 70.0, 28.0, 126.0, "OiledOak", bevel=0.2)
    add_box(b, "RBrokenDoorStrap1", -4.0, 4.0, 1.0, 40.0, 34.0, 40.0, "ScaleIron", bevel=0.15)
    add_box(b, "RBrokenDoorStrap2", -4.0, 4.0, 1.0, 40.0, 212.0, 218.0, "ScaleIron", bevel=0.15)
    b.pop_xform()

    # 1F North Storefront Windows (stone sills, broken walnut mullions, stained-glass corner shards, interior velvet sills, diagonal boards)
    for side, (x0, x1) in (("W", (-360, -170)), ("E", (170, 360))):
        add_box(b, f"RBaySill_{side}", x0 - 10, x1 + 10, -10, Y_IN0 + 3, 72, 80, "RuinStoneGray", bevel=0.5)
        add_box(b, f"RBayHead_{side}", x0 - 10, x1 + 10, -6, Y_IN0 + 4, 283, 294, "ChapelTimber", bevel=0.35)
        for ex in (x0, x1):
            add_box(b, f"RBayJamb_{side}_{ex}", ex - 5, ex + 5, -4, Y_IN0 + 3, 78, 285, "ChapelTimber", bevel=0.3)
        # Interior dusty velvet window display ledge (Y = 24..60, Z = 0..78)
        add_box(b, f"RBayBox_{side}", x0 - 4, x1 + 4, Y_IN0, 60, 0, 76, "DarkWood", bevel=0.35)
        add_box(b, f"RBayPad_{side}", x0, x1, Y_IN0 + 2, 58, 76, 78.2, "RuinTornRug", bevel=0.2)
        add_box(b, f"RBayTransom_{side}", x0, x1, 7, 17, 224, 231, "DarkWood", bevel=0.25)
        # Surviving dark-oak mullions (empty broken window openings — zero colorful mosaic!)
        mx = x0 + (x1 - x0) * (0.333 if side == "W" else 0.667)
        add_box(b, f"RBayMul_{side}", mx - 2.5, mx + 2.5, 8, 16, 80, 283, "DarkWood", bevel=0.2)
    # Diagonal weathered planks nailed across storefront bays (full jamb-to-jamb span + iron nail heads)
    b.block("BoardW1", (-265, -2.5, 152), (204, 4.2, 22), mat="Sawn", rot_deg=(0, 7, 0), bevel_cm=0.2)
    b.block("BoardW2", (-265, -3.5, 208), (202, 4.2, 20), mat="Sawn", rot_deg=(0, -6, 0), bevel_cm=0.2)
    b.block("BoardE1", (265, -2.5, 138), (204, 4.2, 22), mat="Sawn", rot_deg=(0, -9, 0), bevel_cm=0.2)
    for bi, (nx, nz) in enumerate((
        (-360, 141), (-170, 163), (-359, 218), (-171, 198), (170, 153), (360, 123),
    )):
        add_box(b, f"BoardNail_{bi}", nx - 1.4, nx + 1.4, -6.2, -4.0, nz - 1.4, nz + 1.4, "ScaleIron", bevel=0.1)

    # Stone window sills, timber lintels & crooked hanging wooden shutters (strictly clear of posts & quoins!)
    for name, wall, cu, zs, zh, w in base.INTERACTIVE_WINDOWS:
        u0, u1 = cu - w * 0.5, cu + w * 0.5
        if wall in ("N", "S"):
            y0, y1 = (-7, Y_IN0 + 4) if wall == "N" else (Y_IN1 - 4, Y_BACK + 7)
            add_box(b, f"RWinSill_{name}", u0 - 8, u1 + 8, y0 - 4, y1 + 4, zs - 8, zs + 1, "RuinStoneGray", bevel=0.45)
            add_box(b, f"RWinHead_{name}", u0 - 8, u1 + 8, y0, y1, zh - 1, zh + 10, "ChapelTimber", bevel=0.35)
            add_box(b, f"RWinJL_{name}", u0 - 5, u0 + 1, y0 + 2, y1 - 2, zs, zh, "ChapelTimber", bevel=0.25)
            add_box(b, f"RWinJR_{name}", u1 - 1, u1 + 5, y0 + 2, y1 - 2, zs, zh, "ChapelTimber", bevel=0.25)
            if wall == "N":
                # Crooked hanging exterior wooden shutter seated cleanly outside wall & clear of timber posts/quoins!
                sh_x = u0 - 30 if name == "N2W" else u1 + 30
                tilt = 5.0 if name == "N2W" else -5.5
                b.block(f"RShutter_{name}", (sh_x, -8.6, 0.5 * (zs + zh) - 2), (54, 4.2, 148),
                        mat="ChapelTimber", rot_deg=(0, tilt, 6 if name == "N2W" else -6), bevel_cm=0.25)
                # Iron hinge strap(s) connecting shutter solidly to window jamb
                hx = u0 - 2 if name == "N2W" else u1 + 2
                add_box(b, f"RShutHingeT_{name}", min(hx, sh_x), max(hx, sh_x), -9.0, -3.5, zh - 26, zh - 20, "ScaleIron", bevel=0.12)
                if name == "N2W":
                    add_box(b, f"RShutHingeB_{name}", min(hx, sh_x), max(hx, sh_x), -9.0, -3.5, zs + 22, zs + 28, "ScaleIron", bevel=0.12)
        else:
            x0, x1 = (-W_OUT - 7, -W_IN + 4) if wall == "W" else (W_IN - 4, W_OUT + 7)
            add_box(b, f"RWinSill_{name}", x0 - 4, x1 + 4, u0 - 8, u1 + 8, zs - 8, zs + 1, "RuinStoneGray", bevel=0.45)
            if name == "E2N":
                # East 2F window sits directly below NE roof collapse: top lintel smashed away, north jamb snapped at Z=560!
                add_box(b, f"RWinJL_{name}", x0 + 2, x1 - 2, u0 - 5, u0 + 1, zs, 560, "ChapelTimber", bevel=0.25)
                add_box(b, f"RWinJR_{name}", x0 + 2, x1 - 2, u1 - 1, u1 + 5, zs, zh, "ChapelTimber", bevel=0.25)
            else:
                add_box(b, f"RWinHead_{name}", x0, x1, u0 - 8, u1 + 8, zh - 1, zh + 10, "ChapelTimber", bevel=0.35)
                add_box(b, f"RWinJL_{name}", x0 + 2, x1 - 2, u0 - 5, u0 + 1, zs, zh, "ChapelTimber", bevel=0.25)
                add_box(b, f"RWinJR_{name}", x0 + 2, x1 - 2, u1 - 1, u1 + 5, zs, zh, "ChapelTimber", bevel=0.25)
            if name == "W1S":
                b.block("RShutter_W1S", (-W_OUT - 8.6, u0 - 30, 0.5 * (zs + zh) - 2), (4.2, 54, 146),
                        mat="ChapelTimber", rot_deg=(5.0, 0, -6), bevel_cm=0.25)
                add_box(b, "RShutHinge_W1S", -W_OUT - 9.0, -W_OUT - 3.5, u0 - 30, u0 - 2, zh - 26, zh - 20, "ScaleIron", bevel=0.12)

    # 2F North Center Lancet & 1F South Stairwell Lancet surrounds (clean weathered mullions, ZERO mosaic glass!)
    add_box(b, "RN2C_Sill", -64, 64, -8, Y_IN0 + 4, 468, 476, "RuinStoneGray", bevel=0.4)
    add_box(b, "RN2C_Head", -64, 64, -6, Y_IN0 + 4, 620, 630, "ChapelTimber", bevel=0.35)
    add_box(b, "RN2C_MulV", -2.2, 2.2, 8, 16, 476, 620, "ChapelTimber", bevel=0.15)
    add_box(b, "RN2C_MulH", -56, 56, 8, 16, 546, 550, "ChapelTimber", bevel=0.15)
    add_box(b, "RS1L_Sill", 298, 402, Y_IN1 - 3, Y_BACK + 7, 203, 211, "RuinStoneGray", bevel=0.4)
    add_box(b, "RS1L_Head", 298, 402, Y_IN1 - 3, Y_BACK + 5, 338, 347, "ChapelTimber", bevel=0.35)
    add_box(b, "RS1L_MulV", 348, 352, Y_IN1 + 8, Y_IN1 + 16, 211, 338, "ChapelTimber", bevel=0.15)

    # 4. INTERIOR LAYERED RUINED LUXURY: Peeled Lime-Mortar Patches + Cracked Walnut Wainscoting + Pilasters!
    # Weathered mortar plaster panels inset 1.8 cm on interior walls, intentionally leaving bare Normandy stone patches!
    add_box(b, "RMortar_W1a", -W_IN, -W_IN + 1.8, 45, 585, 118, 344, "RuinMortar", bevel=0.15)
    add_box(b, "RMortar_W1b", -W_IN, -W_IN + 1.8, 760, 885, 118, 330, "RuinMortar", bevel=0.15)
    add_box(b, "RMortar_S1", -395, 275, Y_IN1 - 1.8, Y_IN1, 118, 342, "RuinMortar", bevel=0.15)
    add_box(b, "RMortar_E1", W_IN - 1.8, W_IN, 335, 875, 118, 335, "RuinMortar", bevel=0.15)  # NE stays raw damp stone!
    add_box(b, "RMortar_W2", -W_IN, -W_IN + 1.8, 38, 320, 466, 668, "RuinMortar", bevel=0.15)
    add_box(b, "RMortar_W2b", -W_IN, -W_IN + 1.8, 492, 878, 466, 665, "RuinMortar", bevel=0.15)
    add_box(b, "RMortar_S2", -398, -285, Y_IN1 - 1.8, Y_IN1, 466, 668, "RuinMortar", bevel=0.15)
    add_box(b, "RMortar_S2b", -115, 290, Y_IN1 - 1.8, Y_IN1, 466, 668, "RuinMortar", bevel=0.15)

    # Damaged Dark Walnut Wainscoting + tarnished brass chair rails on intact interior walls
    def add_ruin_wain(tag, axis, face_in, inward_sign, u0, u1, z_floor, h_dado, ops):
        f_lo = face_in if inward_sign > 0 else face_in - 3.0
        f_hi = face_in + 3.0 if inward_sign > 0 else face_in
        r_lo = face_in if inward_sign > 0 else face_in - 4.4
        r_hi = face_in + 4.4 if inward_sign > 0 else face_in
        add_wall_with_openings(b, f"RWain_{tag}", axis, f_lo, f_hi, u0, u1, z_floor, z_floor + h_dado, ops, "DarkWood", bevel=0.25)
        add_wall_with_openings(b, f"RSkirt_{tag}", axis, r_lo, r_hi, u0, u1, z_floor, z_floor + 14, ops, "DarkWood", bevel=0.3)
        add_wall_with_openings(b, f"RChair_{tag}", axis, r_lo, r_hi, u0, u1, z_floor + h_dado - 3, z_floor + h_dado + 1.8, ops, "Brass", bevel=0.15)

    add_ruin_wain("W1", "X", -W_IN, +1, Y_IN0, Y_IN1, Z_1F, 118, [(596, 752, 85, 265)])
    add_ruin_wain("S1", "Y", Y_IN1, -1, -W_IN, W_IN, Z_1F, 118, [])
    add_ruin_wain("E1", "X",  W_IN, -1, 315, Y_IN1, Z_1F, 118, [])  # NE wainscot smashed away by rubble!
    add_ruin_wain("W2", "X", -W_IN, +1, Y_IN0, Y_IN1, Z_2F, 74, [])
    add_ruin_wain("S2", "Y", Y_IN1, -1, -W_IN, 285, Z_2F, 74, [])
    add_ruin_wain("N2", "Y", Y_IN0, +1, -W_IN, 95, Z_2F, 74, [])

    # Interior walnut pilasters & 1F coffered ceiling beams (snapped at NE collapse!)
    for py in (292, 540, 820):
        add_box(b, f"RPilW1_{py}", -W_IN, -W_IN + 8, py - 9, py + 9, 0, 344, "DarkWood")
        add_box(b, f"RPilW2_{py}", -W_IN, -W_IN + 8, py - 9, py + 9, 370, 676, "DarkWood")
    add_box(b, "RPilE1_480", W_IN - 8, W_IN, 471, 489, 0, 344, "DarkWood")
    add_box(b, "RCeilBeam_X_496", -W_IN, W_IN, 487, 505, 336, 352, "DarkWood", bevel=0.3)
    add_box(b, "RCeilBeam_X_764", -W_IN, 280, 755, 773, 336, 352, "DarkWood", bevel=0.3)
    add_box(b, "RCeilBeam_X_330W", -W_IN, 140, 321, 339, 336, 352, "DarkWood", bevel=0.3)
    add_box(b, "RCeilBeam_X_165W", -W_IN, 125, 156, 174, 336, 352, "DarkWood", bevel=0.3)
    add_box(b, "RCeilBeam_Y_W", -158, -142, Y_IN0, 764, 340, 352, "DarkWood", bevel=0.3)
    # Drooping snapped ceiling beam overhanging NE collapse
    b.beam("RCeilSnap1", (120, 165, 344), (205, 168, 312), 16, 16, mat="DarkWood", wear=0.22)
    b.beam("RCeilSnap2", (135, 330, 344), (230, 324, 318), 16, 16, mat="DarkWood", wear=0.22)

    # 5. 1F & 2F DAMAGED HERRINGBONE FLOORS + FADED TORN RUGS + EXTERIOR STEPS
    add_box(b, "RFloor1F_West", -W_IN - 4, 155.0, Y_IN0 - 4, Y_IN1 + 4, -14.0, 0.0, "HerringboneWalnut", bevel=0.15)
    add_box(b, "RFloor1F_SE",   155.0, W_IN + 4, 385.0, Y_IN1 + 4, -14.0, 0.0, "HerringboneWalnut", bevel=0.15)
    add_box(b, "RFloor1F_NE",   155.0, W_IN + 4, Y_IN0 - 4, 385.0, -14.0, 0.0, "Oak", bevel=0.15)  # Exposed weathered subfloor under collapse!
    add_box(b, "RThresh", -88, 88, -2, Y_IN0, -14.0, 0.0, "DarkWood", bevel=0.2)
    add_box(b, "RStep1", -124, 124, -44, 0, -18.0, -2.0, "RuinStoneGray", bevel=0.6)
    add_box(b, "RStep2", -142, 142, -74, -42, -22.0, -10.0, "RuinStoneGray", bevel=0.6)
    # Dusty stained torn crimson runner rug on 1F center aisle (exact planar UV!)
    add_planar_uv_quad_box(b, "RRug1F_Torn", (0.0, 295.0, 0.42), (156.0, 468.0, 0.84), "RuinTornRug")

    # 2F Floor Slab (Z = 352..370) with NE collapse opening + weathered herringbone walnut top & dark-oak ceiling underside!
    add_box(b, "RFloor2F_West", -W_IN - 4, 115.0, Y_IN0 - 4, 764.0, Z_2F - SLAB_T + 3.0, Z_2F, "HerringboneWalnut", bevel=0.15)
    add_box(b, "RFloor2F_SW",   -W_IN - 4,  12.0, 764.0, Y_IN1 + 4, Z_2F - SLAB_T + 3.0, Z_2F, "HerringboneWalnut", bevel=0.15)
    add_box(b, "RFloor2F_MidE", 115.0, W_IN + 4, 370.0, 496.0, Z_2F - SLAB_T + 3.0, Z_2F, "Oak", bevel=0.15)
    add_box(b, "RFloor2F_CtrE", 115.0, 280.0,    496.0, 764.0, Z_2F - SLAB_T + 3.0, Z_2F, "HerringboneWalnut", bevel=0.15)
    # Dark-wood ceiling sheathing beneath 2F slab (Z = 352..355) so 1F ceiling shows weathered dark timber, not floor parquet!
    add_box(b, "RCeil2F_West", -W_IN - 4, 115.0, Y_IN0 - 4, 764.0, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.2, "DarkWood", bevel=0.15)
    add_box(b, "RCeil2F_SW",   -W_IN - 4,  12.0, 764.0, Y_IN1 + 4, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.2, "DarkWood", bevel=0.15)
    add_box(b, "RCeil2F_MidE", 115.0, W_IN + 4, 370.0, 496.0, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.2, "DarkWood", bevel=0.15)
    add_box(b, "RCeil2F_CtrE", 115.0, 280.0,    496.0, 764.0, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.2, "DarkWood", bevel=0.15)
    # 2F dusty faded sapphire office carpet
    add_box(b, "RRug2F_Sapphire", -375, -35, 335, 665, Z_2F, Z_2F + 0.80, "CarpetSapphire", bevel=0.2)
    # Snapped protruding floor joists edging the NE collapse
    for jy, jlen, drop in ((65, 52, 5), (125, 86, 12), (185, 44, 4), (245, 78, 10), (305, 58, 7), (355, 42, 3)):
        b.beam(f"SnappedJoist_{jy}", (108.0, jy, 359.0), (115.0 + jlen, jy, 359.0 - drop), 11, 14, mat="ChapelTimber", wear=0.25)

    # 6. RICH DAMAGED WALKABLE L-STAIRCASE (under-stair paneled cabinet with ajar door, turned newels, worn runner!)
    for i in range(10):
        zt = (i + 1) * 18.5
        ya = 505.0 + i * 26.5
        add_box(b, f"RF1_Body_{i}", 286, 414, ya, ya + 26.5, 0.0, zt - 3.6, "DarkWood", bevel=0.15)
        add_box(b, f"RF1_Tread_{i}", 284, 415, ya - 2.5, ya + 27.0, zt - 3.6, zt, "OiledOak", bevel=0.3)
        if i % 4 != 2:
            add_box(b, f"RF1_Run_{i}", 316, 384, ya - 1.2, ya + 26.5, zt - 0.1, zt + 0.55, "RuinTornRug", bevel=0.1)
    add_box(b, "RLandBody", 286, 414, 770, 894, 0.0, 181.4, "DarkWood", bevel=0.2)
    add_box(b, "RLandTop", 284, 415, 768, 895, 181.4, 185.0, "OiledOak", bevel=0.35)
    # Under-stair paneled wainscoting with one crooked ajar cupboard door!
    add_box(b, "RUnderCab1", 283.5, 286.2, 585, 650, 14, 74, "OiledOak", bevel=0.25)
    b.block("RUnderCabOpen", (272.0, 705.0, 64.0), (2.8, 62.0, 102.0), mat="OiledOak", rot_deg=(0, 0, 26), bevel_cm=0.2)
    add_box(b, "RUnderCab3", 283.5, 286.2, 792, 862, 14, 146, "OiledOak", bevel=0.25)
    for i in range(10):
        zt = 185.0 + (i + 1) * 18.5
        xa = 286.0 - (i + 1) * 27.0
        add_box(b, f"RF2_Body_{i}", xa, xa + 27.0, 770, 894, max(165.0, zt - 32.0), zt - 3.6, "DarkWood", bevel=0.15)
        add_box(b, f"RF2_Tread_{i}", xa - 0.5, xa + 29.5, 768, 895, zt - 3.6, zt, "OiledOak", bevel=0.3)
        if i % 3 != 1:
            add_box(b, f"RF2_Run_{i}", xa, xa + 28.0, 796, 868, zt - 0.1, zt + 0.55, "RuinTornRug", bevel=0.1)
    add_box(b, "RStairCol", 14, 30, 766, 782, 0.0, 352.0, "DarkWood", bevel=0.35)

    # Turned walnut newels & damaged handrails/2F balustrade (partial missing brass spindles!)
    def add_rnewel(lbl, x, y, zb, h=96.0, intact=True):
        add_box(b, f"{lbl}_P", x - 5.5, x + 5.5, y - 5.5, y + 5.5, zb, zb + h, "DarkWood", bevel=0.4)
        if intact:
            add_poly_sphere(b, f"{lbl}_O", (x, y, zb + h + 6.5), 5.8, "Brass", rings=8, segs=12)

    add_rnewel("RN_Bot", 286, 505, 0.0, 100.0, intact=True)
    add_rnewel("RN_Land", 286, 770, 185.0, 62.0, intact=False)  # Snapped midway!
    add_rnewel("RN_Top", 16, 770, Z_2F, 94.0, intact=True)
    add_rnewel("RN_2NW", 280, 496, Z_2F, 94.0, intact=True)
    add_rnewel("RN_2Mid", 280, 764, Z_2F, 58.0, intact=False)
    b.beam("RHand1", (286, 505, 94), (286, 770, 275), 7.2, 6.0, mat="OiledOak", wear=0.12)
    b.beam("RHand2", (286, 770, 275), (16, 770, 462), 7.2, 6.0, mat="OiledOak", wear=0.12)
    for i in (1, 2, 4, 6, 8):
        b.beam(f"RBal1_{i}", (286, 505 + i * 26.5, i * 18.5), (286, 505 + i * 26.5, i * 18.5 + 88), 2.3, 2.3, mat="Brass", wear=0.05)
    for i in (1, 3, 5, 6, 8, 9):
        b.beam(f"RBal2_{i}", (286 - i * 27.0, 770, 185 + i * 18.5), (286 - i * 27.0, 770, 185 + i * 18.5 + 88), 2.3, 2.3, mat="Brass", wear=0.05)
    # 2F protective stairwell curb + partially broken railing
    b.beam("R2FCurbN", (280, 496, Z_2F + 4), (410, 496, Z_2F + 4), 8, 8, mat="DarkWood", wear=0.05)
    b.beam("R2FCurbW", (280, 496, Z_2F + 4), (280, 764, Z_2F + 4), 8, 8, mat="DarkWood", wear=0.05)
    b.beam("R2FCurbS", (16, 764, Z_2F + 4), (280, 764, Z_2F + 4), 8, 8, mat="DarkWood", wear=0.05)
    b.beam("R2FRailW", (280, 496, Z_2F + 91), (280, 695, Z_2F + 82), 8, 6, mat="OiledOak", wear=0.14)
    b.beam("R2FRailS", (16, 764, Z_2F + 91), (235, 764, Z_2F + 88), 8, 6, mat="OiledOak", wear=0.14)
    for y_sp in (530, 565, 620, 665):
        b.beam(f"R2FSpW_{y_sp}", (280, y_sp, Z_2F + 8), (280, y_sp, Z_2F + 86), 2.2, 2.2, mat="Brass", wear=0.05)
    for x_sp in (52, 88, 124, 178, 214):
        b.beam(f"R2FSpS_{x_sp}", (x_sp, 764, Z_2F + 8), (x_sp, 764, Z_2F + 88), 2.2, 2.2, mat="Brass", wear=0.05)

    # 7. BREACHED WEATHERED SLATE ROOF + EXPOSED VAULTED SCISSOR TRUSSES + BROKEN BARGEBOARDS
    slope = (Z_RIDGE - Z_EAVE) / W_OUT
    x_tip = 478.0
    z_tip = Z_RIDGE - x_tip * slope
    add_sloped_slab(b, "RSlate_W", (-x_tip, z_tip + 6), (0.0, Z_RIDGE + 6), -36.0, Y_BACK + 36.0, 13.0, "RuinSlate")
    add_sloped_slab(b, "RSlate_E_N", (0.0, Z_RIDGE + 6), (x_tip, z_tip + 6), -36.0, 102.0, 13.0, "RuinSlate")
    add_sloped_slab(b, "RSlate_E_S", (0.0, Z_RIDGE + 6), (x_tip, z_tip + 6), 410.0, Y_BACK + 36.0, 13.0, "RuinSlate")
    # Stepped ragged slate edge strips bordering the NE breach
    add_sloped_slab(b, "RSlate_TearN", (0.0, Z_RIDGE + 6), (175.0, Z_RIDGE - 175.0 * slope + 6), 102.0, 152.0, 12.0, "RuinSlate")
    add_sloped_slab(b, "RSlate_TearS", (0.0, Z_RIDGE + 6), (225.0, Z_RIDGE - 225.0 * slope + 6), 362.0, 410.0, 12.0, "RuinSlate")

    # Broken dark-oak bargeboards + weathered brass ridge cap (broken over breach)
    for by, tag_b in ((-32.0, "N"), (Y_BACK + 32.0, "S")):
        b.beam(f"RBargeW_{tag_b}", (-x_tip - 4, by, z_tip + 2), (0, by, Z_RIDGE + 10), 12, 22, mat="ChapelTimber", wear=0.12)
        b.beam(f"RBargeE_{tag_b}", (x_tip + 4, by, z_tip + 2), (0, by, Z_RIDGE + 10), 12, 22, mat="ChapelTimber", wear=0.12)
    add_box(b, "RRidgeCapN", -9, 9, -36, 145, Z_RIDGE + 13, Z_RIDGE + 25, "Brass", bevel=0.4)
    add_box(b, "RRidgeCapS", -9, 9, 365, Y_BACK + 36, Z_RIDGE + 13, Z_RIDGE + 25, "Brass", bevel=0.4)

    # Exposed interior vaulted oak trusses & broken rafters spanning the NE roof collapse
    b.beam("RRidgePurlin", (0, -28, Z_RIDGE - 16), (0, Y_BACK + 28, Z_RIDGE - 16), 16, 20, mat="ChapelTimber", wear=0.14)
    b.beam("RMidPurlinW", (-220, Y_IN0, 828), (-220, Y_IN1, 828), 14, 18, mat="ChapelTimber", wear=0.12)
    b.beam("RMidPurlinE_S", (220, 400, 828), (220, Y_IN1, 828), 14, 18, mat="ChapelTimber", wear=0.15)
    for ty in (585, 770):
        b.beam(f"RTrussTie_{ty}", (-W_IN, ty, 700), (W_IN, ty, 700), 14, 18, mat="DarkWood", wear=0.10)
        b.beam(f"RTrussKing_{ty}", (0, ty, 700), (0, ty, Z_RIDGE - 16), 14, 14, mat="DarkWood", wear=0.10)
        for sx in (-1, 1):
            b.beam(f"RTrussRaf_{ty}_{sx}", (sx * W_IN, ty, 686), (0, ty, Z_RIDGE - 10), 14, 18, mat="DarkWood", wear=0.10)
    # Snapped trusses at Y=195 & Y=385 (intact West half anchored solidly into West wall + Ridge King Post!)
    for ty in (195, 385):
        b.beam(f"RTrussTieW_{ty}", (-W_OUT + 10, ty, 700), (68, ty, 694), 14, 18, mat="DarkWood", wear=0.16)
        b.beam(f"RTrussRafW_{ty}", (-W_OUT + 8, ty, 686), (2, ty, Z_RIDGE - 10), 14, 18, mat="DarkWood", wear=0.12)
        b.beam(f"RTrussKing_{ty}", (0, ty, 692), (0, ty, Z_RIDGE - 12), 14, 14, mat="DarkWood", wear=0.12)
    # Broken top rafters STRICTLY embedded into Ridge Purlin (X=-6) — ZERO floating East-eave stubs over breach!
    for ry, frac in ((145, 0.50), (210, 0.34), (275, 0.62), (340, 0.44)):
        rx_end = x_tip * frac
        rz_end = Z_RIDGE - rx_end * slope - 8
        b.beam(f"RBrokenRafTop_{ry}", (-6, ry, Z_RIDGE - 6), (rx_end, ry, rz_end), 12, 16, mat="ChapelTimber", wear=0.20)

    # Crooked sagging weathered entrance portico (exposed broken rafter on East end!)
    add_sloped_slab(b, "RPortico_W", (-134, 312), (0, 372), -80, 4, 9.5, "RuinSlate")
    add_sloped_slab(b, "RPortico_E", (0, 372), (110, 310), -52, 4, 9.5, "RuinSlate")
    b.beam("RPorticoExpRaf1", (0, -70, 366), (126, -70, 294), 9, 11, mat="ChapelTimber", wear=0.15)
    b.beam("RPorticoExpRaf2", (0, -35, 368), (128, -35, 296), 9, 11, mat="ChapelTimber", wear=0.15)
    for sx in (-1, 1):
        add_box(b, f"RCorbelPost_{sx}", sx * 118 - 8, sx * 118 + 8, -14, 2, 232, 312 if sx < 0 else 298, "ChapelTimber")
        b.beam(f"RCorbelBrace_{sx}", (sx * 118, -8, 240), (sx * 118, -68, 304 if sx < 0 else 292), 11, 11, mat="ChapelTimber", wear=0.15)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


# ==============================================================================
# 3. HELPER COMPONENTS FOR DETAILED RUINED FURNITURE
# ==============================================================================

def add_detailed_ruined_bookcase(b: AssetBuilder, tag, loc, yaw, damaged_shelves=True):
    """High-detail carved 6-tier walnut & brass bookcase with realistic weathering/sagging."""
    b.push_xform(loc_cm=loc, rot_deg=(0.0, 0.0, yaw))
    hw, hd = 92.5, 27.0
    add_box(b, f"{tag}_Plinth", -hw - 2, hw + 2, -hd - 2, hd, 0.0, 14.0, "DarkWood", bevel=0.4)
    add_box(b, f"{tag}_PlinthB", -hw - 2.2, hw + 2.2, -hd - 2.2, hd, 12.0, 14.0, "Brass", bevel=0.15)
    for sx in (-1, 1):
        x0, x1 = (sx * hw - 7.0, sx * hw) if sx > 0 else (sx * hw, sx * hw + 7.0)
        add_box(b, f"{tag}_Side_{sx}", x0, x1, -hd, hd, 14.0, 268.0, "DarkWood", bevel=0.35)
    add_box(b, f"{tag}_MidDiv", -2.2, 2.2, -hd + 3.0, hd - 4.0, 14.0, 266.0, "DarkWood", bevel=0.25)
    add_box(b, f"{tag}_Back", -hw + 5, hw - 5, hd - 5.0, hd, 14.0, 268.0, "OiledOak", bevel=0.2)
    for i, z_top in enumerate(BOOKCASE_SHELF_TOPS):
        if i == 0:
            add_box(b, f"{tag}_Sh0", -hw + 6.5, hw - 6.5, -hd + 1.0, hd - 4.5, 10.5, z_top, "OiledOak", bevel=0.2)
        elif damaged_shelves and i == 4:
            # Cracked right-bay shelf sagging 7 deg!
            add_box(b, f"{tag}_Sh4L", -hw + 6.5, -2.2, -hd + 1.5, hd - 4.5, z_top - 3.2, z_top, "OiledOak", bevel=0.2)
            b.block(f"{tag}_Sh4R", (44.0, -2.0, z_top - 6.0), (80.0, 44.0, 3.2), mat="OiledOak", rot_deg=(0, 8.5, 0), bevel_cm=0.2)
        else:
            add_box(b, f"{tag}_Sh_{i}", -hw + 6.5, hw - 6.5, -hd + 1.5, hd - 4.5, z_top - 3.2, z_top, "OiledOak", bevel=0.22)
            if i != 2:
                add_box(b, f"{tag}_Lip_{i}", -hw + 7.0, hw - 7.0, -hd + 0.8, -hd + 2.0, z_top - 2.6, z_top - 0.5, "Brass", bevel=0.12)
    add_box(b, f"{tag}_Top", -hw - 3, hw + 3, -hd - 4, hd + 1, 266.0, 275.0, "DarkWood", bevel=0.45)
    b.add_collider((0.0, 0.0, 138.0), (188.0, 58.0, 276.0), yaw_deg=yaw)
    b.pop_xform()


def add_wall_chart_frame(b: AssetBuilder, tag, loc, rot_deg, w=96.0, h=118.0):
    """Crooked gilded dark-walnut framed arcane star chart mounted flush on wall or leaning."""
    b.push_xform(loc_cm=loc, rot_deg=rot_deg)
    hw, hh = w * 0.5, h * 0.5
    # Frame bars around recessed star chart parchment (front faces -Y local!)
    add_box(b, f"{tag}_Top", -hw, hw, -4.5, 0.0, hh - 6.5, hh, "DarkWood", bevel=0.35)
    add_box(b, f"{tag}_Bot", -hw, hw, -4.5, 0.0, -hh, -hh + 6.5, "DarkWood", bevel=0.35)
    add_box(b, f"{tag}_L", -hw, -hw + 6.5, -4.5, 0.0, -hh + 6.5, hh - 6.5, "DarkWood", bevel=0.35)
    add_box(b, f"{tag}_R", hw - 6.5, hw, -4.5, 0.0, -hh + 6.5, hh - 6.5, "DarkWood", bevel=0.35)
    # Inner gilded fillet + planar-UV arcane star chart parchment!
    add_box(b, f"{tag}_GildT", -hw + 6, hw - 6, -3.2, -1.0, hh - 8.2, hh - 6.2, "Brass", bevel=0.12)
    add_box(b, f"{tag}_GildB", -hw + 6, hw - 6, -3.2, -1.0, -hh + 6.2, -hh + 8.2, "Brass", bevel=0.12)
    add_planar_uv_quad_box(b, f"{tag}_Chart", (0.0, -1.6, 0.0), (w - 13.0, 1.4, h - 13.0), "RuinStarChart")
    b.pop_xform()


def add_scroll_cluster(b: AssetBuilder, tag, loc, yaw=0.0):
    """Trio of rolled parchment scroll tubes tied with brass bands seated cleanly on Z = loc[2]."""
    b.push_xform(loc_cm=loc, rot_deg=(0.0, 0.0, yaw))
    for i, (sx, sy, sz, rotz, length) in enumerate((
        (0.0, 0.0, 2.4, 12.0, 32.0),
        (5.2, 2.0, 2.4, -18.0, 28.0),
        (2.4, -1.2, 6.2, 4.0, 30.0),
    )):
        b.lathe(f"{tag}_Sc_{i}", (sx, sy, sz), [(-length * 0.5, 2.4), (length * 0.5, 2.4)],
                mat="Linen", axis="X", rot_deg=(0, 0, rotz), sides=10, cap_mat="Linen")
        b.lathe(f"{tag}_Bd_{i}", (sx, sy, sz), [(-1.2, 2.65), (1.2, 2.65)],
                mat="Brass", axis="X", rot_deg=(0, 0, rotz), sides=10)
    b.pop_xform()


# ==============================================================================
# 4. AAA RUINED FIXTURES 1F (All strictly grounded on Z=0.0, 0-clip / 0-float!)
# ==============================================================================

def build_ruined_fixtures_1f(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_RuinedFixtures_1F", seed=9302, ground_mud_cm=32.0)
    rng = random.Random(9302)

    # 1. Standing Damaged Bookcase W1 (-384, 185, 0), yaw=+90
    add_detailed_ruined_bookcase(b, "BC_W1", (-384.0, 185.0, 0.0), 90.0, damaged_shelves=True)

    # 2. Shattered Toppled Bookcase W2 (-262, 375, 0), yaw=16 — high detail fallen cabinet + splintered boards!
    b.push_xform(loc_cm=(-262.0, 375.0, 0.0), rot_deg=(0.0, 0.0, 16.0))
    add_box(b, "TBC_Back", -86, 86, -128, 128, 0.0, 4.8, "OiledOak", bevel=0.25)
    add_box(b, "TBC_SideL", -92, -85, -130, 130, 0.0, 52.0, "DarkWood", bevel=0.35)
    add_box(b, "TBC_SideR", 85, 92, -130, 130, 0.0, 52.0, "DarkWood", bevel=0.35)
    add_box(b, "TBC_TopCr", -94, 94, -136, -126, 0.0, 54.0, "DarkWood", bevel=0.4)
    add_box(b, "TBC_Base", -94, 94, 120, 132, 0.0, 54.0, "DarkWood", bevel=0.4)
    add_box(b, "TBC_Div", -2.2, 2.2, -126, 120, 4.8, 48.0, "DarkWood", bevel=0.2)
    for sy in (-82, -26, 30, 84):
        add_box(b, f"TBC_Sh_{sy}", -85, 85, sy - 1.8, sy + 1.8, 4.8, 48.0, "OiledOak", bevel=0.2)
        add_box(b, f"TBC_Br_{sy}", -84, 84, sy - 2.2, sy - 1.2, 46.5, 49.0, "Brass", bevel=0.1)
    # Loose splintered shelf plank & brass molding resting flat beside toppled bookcase!
    b.block("TBC_LoosePlank", (118.0, -45.0, 1.6), (82.0, 32.0, 3.2), mat="OiledOak", rot_deg=(0, 0, -34), bevel_cm=0.2)
    b.add_collider((0.0, 0.0, 27.0), (190.0, 268.0, 54.0), yaw_deg=16.0)
    b.pop_xform()

    # 3. Surviving South-West Bookcase S1 (-295, 864, 0) + Leaning Wooden Library Ladder!
    add_detailed_ruined_bookcase(b, "BC_S1", (-295.0, 864.0, 0.0), 0.0, damaged_shelves=False)
    # Wooden library ladder leaning from Y=785, Z=0 up to Bookcase S1 rail at Y=836, Z=236!
    for sx in (-268.0, -226.0):
        b.beam(f"LadderRail_{int(sx)}", (sx, 785.0, 0.0), (sx, 836.0, 236.0), 4.5, 7.5, mat="OiledOak", wear=0.08)
    for k in range(1, 8):
        t = k / 8.0
        ly = 785.0 + t * 51.0
        lz = t * 236.0
        b.beam(f"LadderRung_{k}", (-268.0, ly, lz), (-226.0, ly, lz), 3.6, 3.0, mat="OiledOak", wear=0.05)
    b.add_collider((-247.0, 810.0, 118.0), (52.0, 58.0, 236.0))

    # 4. Knocked-Over Carved Reading Lectern lying flush on Z=0.0 (hex flat radius = 25*cos30 = 21.65 cm!), 18 cm clear of Bookcase W2!
    b.push_xform(loc_cm=(-165.0, 563.0, 21.65), rot_deg=(88.0, 0.0, -78.0))
    b.lathe("RLectBase", (0, 0, 0), [(0, 25), (5, 23), (12, 14)], mat="DarkWood", axis="Z", sides=6)
    b.lathe("RLectPed", (0, 0, 12), [(0, 9.5), (42, 6.2), (62, 9.2), (82, 10.5)], mat="DarkWood", axis="Z", sides=10)
    b.lathe("RLectRing", (0, 0, 62), [(0, 10.4), (4.5, 10.4)], mat="Brass", axis="Z", sides=12)
    b.block("RLectDesk", (0, 0, 96.0), (62.0, 44.0, 3.6), mat="OiledOak", rot_deg=(15, 0, 0), bevel_cm=0.35)
    b.block("RLectStop", (0, -19.0, 92.0), (58.0, 2.6, 3.8), mat="Brass", rot_deg=(15, 0, 0), bevel_cm=0.15)
    b.pop_xform()
    b.add_collider((-210.0, 563.0, 24.0), (108.0, 72.0, 48.0), yaw_deg=-78.0)

    # 5. Ransacked Carved Sales Counter (-55, 635, 0), yaw=-3 + Shattered Vitrine + Balance Scale + Overturned Stool!
    b.push_xform(loc_cm=(-55.0, 635.0, 0.0), rot_deg=(0.0, 0.0, -3.0))
    hw, hd = 124.0, 40.0
    add_box(b, "RCnt_Base", -hw - 2, hw + 2, -hd - 2, hd + 2, 0.0, 10.0, "DarkWood", bevel=0.4)
    add_box(b, "RCnt_Front", -hw, hw, -hd, -hd + 10, 10.0, 96.0, "DarkWood", bevel=0.35)
    add_box(b, "RCnt_SideL", -hw, -hw + 12, -hd, hd, 10.0, 96.0, "DarkWood", bevel=0.35)
    add_box(b, "RCnt_SideR", hw - 12, hw, -hd, hd, 10.0, 96.0, "DarkWood", bevel=0.35)
    add_box(b, "RCnt_ShLow", -hw + 10, hw - 10, -hd + 8, hd - 4, 10.0, 14.0, "OiledOak", bevel=0.2)
    add_box(b, "RCnt_ShMid", -hw + 10, hw - 10, -hd + 8, hd - 4, 44.0, 47.5, "OiledOak", bevel=0.2)
    add_box(b, "RCnt_WingL", -hw, -74, -hd, hd, 74.0, 98.0, "DarkWood", bevel=0.3)
    add_box(b, "RCnt_WingR", 74, hw, -hd, hd, 74.0, 98.0, "DarkWood", bevel=0.3)
    add_box(b, "RCnt_VitBase", -74, 74, -hd + 8, hd, 72.0, 77.5, "DarkWood", bevel=0.2)
    add_box(b, "RCnt_VitPad", -72, 72, -hd + 10, hd - 6, 77.5, 79.5, "RuinTornRug", bevel=0.15)
    add_box(b, "RCnt_TopL", -hw - 3, -72, -hd - 4, hd + 3, 98.0, 104.0, "OiledOak", bevel=0.4)
    add_box(b, "RCnt_TopR", 72, hw + 3, -hd - 4, hd + 3, 98.0, 104.0, "OiledOak", bevel=0.4)
    add_box(b, "RCnt_TopF", -72, 72, -hd - 4, -hd + 10, 98.0, 104.0, "OiledOak", bevel=0.3)
    add_box(b, "RCnt_TopB", -72, 72, hd - 8, hd + 3, 98.0, 104.0, "OiledOak", bevel=0.3)
    # Front decorative pilasters & medallions (matching repaired counter identity!)
    for px in (-118, -42, 42, 118):
        add_box(b, f"RCntPil_{px}", px - 4.5, px + 4.5, -hd - 2.0, -hd + 0.5, 10.0, 97.0, "DarkWood", bevel=0.3)
        add_box(b, f"RCntCap_{px}", px - 5.5, px + 5.5, -hd - 2.5, -hd + 0.5, 92.0, 97.5, "Brass", bevel=0.15)
    for gx in (-80, 0, 80):
        add_box(b, f"RCntPan_{gx}", gx - 30, gx + 30, -hd - 1.4, -hd + 0.2, 22.0, 84.0, "OiledOak", bevel=0.25)
        if gx != 0:
            b.ring_torus(f"RCntRing_{gx}", (gx, -hd - 1.8, 53.0), 11.0, 1.3, mat="Brass", axis="Y", major_segs=16, minor_segs=8)
    # Inside broken vitrine: 1 surviving unlit cracked smoky quartz crystal + tilted brass apothecary scale (with suspension rods!)
    b.lathe("RVitCryBase", (-36, -6, 79.5), [(0, 7.5), (2.2, 6.5)], mat="Brass", axis="Z", sides=8)
    b.lathe("RVitCryGem", (-36, -6, 81.7), [(0, 4.0), (7.0, 5.5), (14.5, 0.0)], mat="RuinCrystalDim", axis="Z", sides=6)
    b.lathe("RScaleBase", (26, -4, 79.5), [(0, 7.0), (2.5, 4.5), (19.0, 1.4)], mat="Brass", axis="Z", sides=10)
    b.beam("RScaleBeam", (10, -4, 95.0), (42, -4, 101.0), 1.4, 1.4, mat="Brass", wear=0.02)
    b.beam("RScaleRodL", (10, -4, 95.0), (10, -4, 83.8), 0.7, 0.7, mat="Brass", wear=0.0)
    b.beam("RScaleRodR", (42, -4, 101.0), (42, -4, 89.8), 0.7, 0.7, mat="Brass", wear=0.0)
    b.lathe("RScalePanL", (10, -4, 83.0), [(0, 6.5), (1.8, 7.2)], mat="Brass", axis="Z", sides=12)
    b.lathe("RScalePanR", (42, -4, 89.0), [(0, 6.5), (1.8, 7.2)], mat="Brass", axis="Z", sides=12)
    # Rolled scroll cluster on right counter wing (Z = 104.0!)
    add_scroll_cluster(b, "RCntScroll", (96.0, -4.0, 104.0), yaw=24.0)
    b.add_collider((0.0, 0.0, 52.0), (252.0, 84.0, 104.0), yaw_deg=-3.0)
    b.pop_xform()

    # Overturned wooden clerk stool behind counter (-45, 742, 0), lying strictly on its side!
    b.push_xform(loc_cm=(-45.0, 742.0, 21.0), rot_deg=(0.0, 90.0, 38.0))
    b.lathe("RStoolTop", (0, 0, 52.0), [(0, 20.5), (4.5, 20.5)], mat="OiledOak", axis="Z", sides=16)
    for k in range(4):
        a = math.radians(45 + k * 90)
        b.beam(f"RStoolLeg_{k}", (15 * math.cos(a), 15 * math.sin(a), 0.0),
               (11 * math.cos(a), 11 * math.sin(a), 52.0), 3.4, 3.4, mat="DarkWood", wear=0.05)
    b.pop_xform()

    # 6. 1F Rear Ornate Credenza (-382, 674, 0), yaw=+90 — center door hanging ajar 38 deg + tipped candelabrum!
    b.push_xform(loc_cm=(-382.0, 674.0, 0.0), rot_deg=(0.0, 0.0, 90.0))
    chw, chd = 84.0, 26.0
    add_box(b, "RCred_Pl", -chw - 1.5, chw + 1.5, -chd - 1.5, chd, 0.0, 9.0, "DarkWood", bevel=0.35)
    add_box(b, "RCred_Back", -chw, chw, 16.0, chd, 9.0, 86.0, "DarkWood", bevel=0.3)
    add_box(b, "RCred_SideL", -chw, -24, -chd, 16.0, 9.0, 86.0, "DarkWood", bevel=0.3)
    add_box(b, "RCred_SideR", 24, chw, -chd, 16.0, 9.0, 86.0, "DarkWood", bevel=0.3)
    add_box(b, "RCred_ShelfIn", -24, 24, -chd + 4, 16.0, 44.0, 47.0, "OiledOak", bevel=0.2)
    add_box(b, "RCred_Top", -chw - 3, chw + 3, -chd - 3, chd + 1, 86.0, 92.0, "OiledOak", bevel=0.45)
    for dx in (-52, 52):
        add_box(b, f"RCred_Door_{dx}", dx - 22, dx + 22, -chd - 1.6, -chd + 0.4, 14.0, 80.0, "OiledOak", bevel=0.25)
        b.ring_torus(f"RCred_Pull_{dx}", (dx, -chd - 2.6, 48.0), 3.4, 0.7, mat="Brass", axis="Y", major_segs=14, minor_segs=6)
    # Center door swung ajar 42 deg around left hinge (-22, -chd)
    b.push_xform(loc_cm=(-22.0, -chd, 14.0), rot_deg=(0.0, 0.0, 42.0))
    add_box(b, "RCred_DoorAjar", 0.0, 44.0, -1.6, 0.6, 0.0, 66.0, "OiledOak", bevel=0.25)
    b.ring_torus("RCred_PullAjar", (34.0, -2.6, 34.0), 3.4, 0.7, mat="Brass", axis="Y", major_segs=14, minor_segs=6)
    b.pop_xform()
    # Tipped tarnished brass candelabrum & scroll tubes resting flat on credenza top Z = 92.0!
    b.lathe("RCandela", (-44.0, -4.0, 97.5), [(0, 8.5), (3, 4.0), (26, 2.0), (32, 5.5)], mat="Brass", axis="X", rot_deg=(0, 0, 22), sides=12)
    add_scroll_cluster(b, "RCredScroll", (36.0, -2.0, 92.0), yaw=-18.0)
    b.add_collider((0.0, 0.0, 46.0), (172.0, 56.0, 92.0), yaw_deg=90.0)
    b.pop_xform()

    # 7. Leaning Velvet-Backed Damaged Staff Rack against East Wall (X=356..412, Y=405, strictly <416!)
    b.push_xform(loc_cm=(356.0, 405.0, 3.8), rot_deg=(0.0, 6.0, 0.0))
    add_box(b, "LRack_Base", 0.0, 38.0, -84.0, 84.0, 0.0, 12.5, "DarkWood", bevel=0.35)
    add_box(b, "LRack_Pad", 4.0, 34.0, -78.0, 78.0, 12.5, 14.0, "RuinTornRug", bevel=0.2)
    add_box(b, "LRack_Back", 32.0, 38.0, -84.0, 84.0, 12.5, 200.0, "DarkWood", bevel=0.3)
    add_box(b, "LRack_Velv", 29.0, 32.5, -76.0, 76.0, 14.0, 195.0, "VelvetCrimson", bevel=0.15)
    add_box(b, "LRack_ColL", 6.0, 38.0, -84.0, -76.0, 12.5, 200.0, "DarkWood", bevel=0.35)
    add_box(b, "LRack_ColR", 6.0, 38.0, 76.0, 84.0, 12.5, 200.0, "DarkWood", bevel=0.35)
    add_box(b, "LRack_Top", 2.0, 39.0, -86.0, 86.0, 198.0, 208.0, "DarkWood", bevel=0.4)
    add_box(b, "LRack_Bar", 18.0, 31.0, -76.0, 76.0, 136.0, 143.0, "DarkWood", bevel=0.25)
    for si, sy in enumerate(STAFF_RACK_SLOT_XS):
        if si != 2:
            b.ring_torus(f"LRack_Toe_{si}", (18.0, sy, 15.2), 4.8, 0.9, mat="Brass", axis="Z", major_segs=14, minor_segs=6)
    b.pop_xform()
    b.add_collider((382.0, 405.0, 104.0), (56.0, 172.0, 208.0))

    # 8. Askew Cracked Octagonal Staff Stand (188, 415, 0) + Snapped Finial Orb on Floor!
    b.push_xform(loc_cm=(188.0, 415.0, 0.0), rot_deg=(0.0, 0.0, 22.0))
    b.lathe("ROct_Base", (0, 0, 0), [(0, 56), (10, 52), (20, 48)], mat="DarkWood", axis="Z", sides=8)
    b.lathe("ROct_Pad", (0, 0, 20), [(0, 46), (2, 45.5)], mat="RuinTornRug", axis="Z", sides=8)
    b.lathe("ROct_Col", (0, 0, 22), [(0, 15), (14, 11), (120, 8.5), (150, 9.5)], mat="DarkWood", axis="Z", sides=14)
    b.lathe("ROct_Band", (0, 0, 142), [(0, 13), (5.5, 13)], mat="Brass", axis="Z", sides=14)
    for k in (0, 1, 3):  # One radial arm broken off!
        a = math.radians(45 + k * 90)
        b.beam(f"ROct_Arm_{k}", (10 * math.cos(a), 10 * math.sin(a), 145), (30 * math.cos(a), 30 * math.sin(a), 145), 2.8, 2.8, mat="Brass", wear=0.04)
    b.add_collider((0.0, 0.0, 86.0), (112.0, 112.0, 172.0), yaw_deg=22.0)
    b.pop_xform()
    # Detached crystal finial orb & bent brass halo resting strictly on Z=0.0 at (140, 460, 0)
    add_poly_sphere(b, "ROct_FallenOrb", (140.0, 460.0, 8.2), 8.2, "RuinCrystalDim", rings=8, segs=14)
    b.ring_torus("ROct_FallenHalo", (134.0, 468.0, 1.4), 13.5, 1.3, mat="Brass", axis="Z", major_segs=18, minor_segs=8)

    # 9. SHOWSTOPPER 1F: FALLEN GILDED BRASS CHANDELIER (132, 245, 0) + DANGLING CHAIN BOLTED TO SOLID 2F SLAB EDGE!
    b.push_xform(loc_cm=(132.0, 245.0, 5.2), rot_deg=(5.0, -4.0, 32.0))
    b.ring_torus("RFallCh_RingL", (0, 0, 2.4), 52.0, 2.4, mat="Brass", axis="Z", major_segs=26, minor_segs=8)
    b.ring_torus("RFallCh_RingH", (6, -4, 24.0), 29.0, 2.0, mat="Brass", axis="Z", rot_deg=(8, -5, 0), major_segs=22, minor_segs=8)
    b.beam("RFallCh_Rod", (0, 0, 2.0), (8, -6, 48.0), 3.0, 3.0, mat="Brass", wear=0.08)
    for k in range(4):
        a = k * math.tau / 4.0
        b.beam(f"RFallCh_St_{k}", (0, 0, 3.0), (52 * math.cos(a), 52 * math.sin(a), 3.0), 2.0, 2.0, mat="Brass", wear=0.05)
    for k in (0, 2, 5):
        a = k * math.tau / 8.0
        b.lathe(f"RFallCh_Cup_{k}", (52 * math.cos(a), 52 * math.sin(a), 4.0), [(0, 5.2), (3, 4.0)], mat="Brass", axis="Z", sides=10)
        b.lathe(f"RFallCh_Cry_{k}", (52 * math.cos(a), 52 * math.sin(a), 7.0), [(0, 3.2), (7, 4.0), (13, 0.0)], mat="RuinCrystalDim", axis="Z", sides=6)
    b.pop_xform()
    # 3 detached unlit cracked quartz crystal drops scattered flat on floor around chandelier
    for di, (dx, dy, yaw_d) in enumerate(((105, 298, 40), (168, 286, -55), (156, 205, 115))):
        b.lathe(f"RFallCry_{di}", (dx, dy, 3.4), [(0, 3.2), (7, 3.8), (13, 0.0)], mat="RuinCrystalDim", axis="X", rot_deg=(0, 0, yaw_d), sides=6)
    # Dangling broken brass chain bolted STRICTLY to intact 2F ceiling slab underside (X=88 < 115 — ZERO floating!)
    b.lathe("RChCeilRose", (88, 245, 352.5), [(-6, 6), (-2, 12), (0, 14)], mat="Brass", axis="Z", sides=12)
    b.beam("RChDangle", (88, 245, 348), (104, 245, 276), 2.4, 2.4, mat="Brass", wear=0.12)
    b.add_collider((132.0, 245.0, 24.0), (112.0, 112.0, 48.0))

    # 10. HANGING CROOKED ARCANE STAR-CHART WALL FRAMES (seated flush against interior wall mortar, ZERO gap/clip!)
    # West wall bay between pilasters Y=292 and Y=540 -> centered at Y=416 (right above toppled Bookcase W2!)
    add_wall_chart_frame(b, "Frame_W1", (-414.5, 416.0, 212.0), (0.0, 9.0, 90.0), w=96.0, h=116.0)
    # South wall interior mortar face = 894.2; front faces -Y (yaw=0)!
    add_wall_chart_frame(b, "Frame_S1", (-102.0, 894.5, 196.0), (0.0, -11.0, 0.0), w=104.0, h=124.0)
    # Fallen frame leaning neatly against Bookcase S1 right edge at (-182, 840, 50), bottom strictly touching Z=0.0!
    add_wall_chart_frame(b, "Frame_Lean", (-182.0, 840.0, 50.0), (-12.0, 0.0, 18.0), w=86.0, h=102.0)

    # 11. NE Roof-Collapse Pinned Broken Rafters — EVERY beam physically anchored at BOTH ends (wall/2F/crossed beam -> 1F floor)!
    collapse_beams = [
        ((112, 155, 354), (225, 195, 6.0)),   # Leans from intact 2F slab edge (X=112, Z=354) down to 1F floor!
        ((415, 168, 225), (262, 212, 6.0)),   # Leans from solid East interior wall (X=415) down to 1F floor!
        ((276, 206, 26),  (362, 118, 6.0)),   # Crosses directly over CollapseBeam_1 & rubble down to 1F floor!
        ((222, 194, 18),  (198, 288, 6.0)),   # Crosses directly over CollapseBeam_0 & rubble down to 1F floor!
    ]
    for bi, (p0, p1) in enumerate(collapse_beams):
        b.beam(f"CollapseBeam_{bi}", p0, p1, 12.0, 14.0, mat="ChapelTimber", wear=0.25)
    for si in range(22):
        a = rng.uniform(0, math.tau)
        r = rng.uniform(35.0, 155.0)
        sx = min(398.0, max(125.0, 260.0 + r * math.cos(a)))
        sy = min(345.0, max(42.0, 195.0 + r * math.sin(a)))
        b.block(f"RSlateFloor_{si}", (sx, sy, 1.5), (rng.uniform(22, 36), rng.uniform(16, 24), 3.0),
                mat="RuinSlate", rot_deg=(0, 0, rng.uniform(0, 180)), bevel_cm=0.25)

    # 12. Exterior Grounded Ruin Dressing (Fallen Signboard + Shattered Crate Planks + Fallen Roof Slates)
    b.push_xform(loc_cm=(168.0, -48.0, -3.2), rot_deg=(0.0, 0.0, 24.0))
    add_box(b, "FallenSign", -38, 38, -28, 28, 0.0, 4.2, "Oak", bevel=0.3)
    add_box(b, "FallenSignRim1", -40, 40, -30, -27, 0.0, 4.8, "ScaleIron", bevel=0.15)
    add_box(b, "FallenSignRim2", -40, 40, 27, 30, 0.0, 4.8, "ScaleIron", bevel=0.15)
    b.pop_xform()
    for ei, (ex, ey, eyaw) in enumerate(((-195, -42, 18), (-228, -56, -34), (242, -38, 52), (288, -52, -16))):
        b.block(f"ExtSlate_{ei}", (ex, ey, -2.5), (30, 22, 3.2), mat="RuinSlate", rot_deg=(0, 0, eyaw), bevel_cm=0.25)

    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


# ==============================================================================
# 5. AAA RUINED FIXTURES 2F (All strictly grounded on Z = 370.0 intact 2F floor!)
# ==============================================================================

def build_ruined_fixtures_2f(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_RuinedFixtures_2F", seed=9303, ground_mud_cm=0.0, is_wall_mounted=True)
    rng = random.Random(9303)

    # 1. Surviving 2F West Archive Bookcases (W_N & W_S, populated in UE with ~65 dusty books!)
    add_detailed_ruined_bookcase(b, "BC2_WN", (-384.0, 185.0, Z_2F), 90.0, damaged_shelves=True)
    add_detailed_ruined_bookcase(b, "BC2_WS", (-384.0, 650.0, Z_2F), 90.0, damaged_shelves=False)

    # 2. Ransacked Executive Desk (-215, 505, 370.0), yaw=11 — pulled drawers + dumped floor drawer + scrolls/lamp!
    b.push_xform(loc_cm=(-215.0, 505.0, Z_2F), rot_deg=(0.0, 0.0, 11.0))
    hw, hd = 110.0, 52.0
    for side, (x0, x1) in (("L", (-106, -44)), ("R", (44, 106))):
        add_box(b, f"RD_Base_{side}", x0 - 2, x1 + 2, -hd + 2, hd - 2, 0.0, 8.0, "DarkWood", bevel=0.4)
        add_box(b, f"RD_Body_{side}", x0, x1, -hd + 4, hd - 4, 8.0, 72.0, "DarkWood", bevel=0.35)
        add_box(b, f"RD_Vis_{side}", x0 + 6, x1 - 6, -hd + 2.5, -hd + 4.5, 14, 66, "OiledOak", bevel=0.25)
    # Pulled-out drawers on Chair side (+Y) — dramatic ransacked look!
    add_box(b, "RD_PullDr1", -101, -49, hd - 4, hd + 22, 52, 68, "OiledOak", bevel=0.22)
    b.beam("RD_PullH1", (-83, hd + 23, 60), (-67, hd + 23, 60), 1.5, 1.5, mat="Brass", wear=0.0)
    add_box(b, "RD_PullDr2", 49, 101, hd - 4, hd + 14, 32, 49, "OiledOak", bevel=0.22)
    b.beam("RD_PullH2", (67, hd + 15, 40.5), (83, hd + 15, 40.5), 1.5, 1.5, mat="Brass", wear=0.0)
    add_box(b, "RD_Mod", -44, 44, -hd + 4, -hd + 10, 12.0, 72.0, "DarkWood", bevel=0.3)
    b.ring_torus("RD_Crest", (0, -hd + 2.2, 42.0), 12.0, 1.3, mat="Brass", axis="Y", major_segs=16, minor_segs=8)
    add_box(b, "RD_Top", -hw, hw, -hd, hd, 72.0, 77.6, "DarkWood", bevel=0.55)
    add_box(b, "RD_Blot", -hw + 12, hw - 12, -hd + 10, hd - 10, 77.3, 78.0, "LeatherGreen", bevel=0.18)
    # Desk top storytelling: tipped brass oil lamp, brass inkwell, rolled star-chart scrolls (Z = 78.0!)
    b.lathe("RD_TipLamp", (-72, -14, 84.5), [(0, 6.5), (4, 3.0), (18, 4.5), (26, 2.2)], mat="Brass", axis="X", rot_deg=(0, 0, -28), sides=12)
    b.lathe("RD_Inkwell", (58, -18, 78.0), [(0, 4.2), (5, 3.6), (7.5, 2.2)], mat="Brass", axis="Z", sides=10)
    add_scroll_cluster(b, "RD_Scrolls", (68.0, 14.0, 78.0), yaw=-35.0)
    b.add_collider((0.0, 0.0, 39.0), (220.0, 104.0, 78.0), yaw_deg=11.0)
    b.pop_xform()

    # Dumped Wooden Drawer lying upside-down on 2F floor cleanly clear of rotated Executive Desk!
    b.push_xform(loc_cm=(-62.0, 488.0, Z_2F), rot_deg=(0.0, 0.0, -34.0))
    add_box(b, "DumpDr_Base", -26, 26, -24, 24, 14.0, 16.5, "OiledOak", bevel=0.2)
    add_box(b, "DumpDr_F", -26, 26, -24, -21, 0.0, 14.0, "OiledOak", bevel=0.2)
    add_box(b, "DumpDr_B", -26, 26, 21, 24, 0.0, 14.0, "OiledOak", bevel=0.2)
    add_box(b, "DumpDr_L", -26, -23, -21, 21, 0.0, 14.0, "OiledOak", bevel=0.2)
    add_box(b, "DumpDr_R", 23, 26, -21, 21, 0.0, 14.0, "OiledOak", bevel=0.2)
    b.pop_xform()
    add_scroll_cluster(b, "DumpScrolls", (-40.0, 442.0, Z_2F), yaw=48.0)

    # 3. Knocked-Over High-Back Crimson Archmage Throne Chair lying flush on Z=370.0 (-165, 618, 370.0)!
    b.push_xform(loc_cm=(-165.0, 618.0, Z_2F + 35.2), rot_deg=(0.0, 90.0, -32.0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.lathe(f"RThLeg_{sx}_{sy}", (sx * 31.0, sy * 29.0, 0.0),
                    [(0, 2.2), (14, 2.5), (30, 3.8), (42, 4.2)], mat="DarkWood", axis="Z", sides=8)
    add_box(b, "RTh_SeatF", -35, 35, -33, 33, 39.0, 45.0, "DarkWood", bevel=0.4)
    add_box(b, "RTh_SeatC", -32, 32, -31, 29, 44.0, 52.0, "VelvetCrimson", bevel=1.5)
    for sx in (-1, 1):
        add_box(b, f"RTh_ArmP_{sx}", sx * 33 - 3, sx * 33 + 3, -28, -22, 44.0, 67.0, "DarkWood", bevel=0.35)
        add_box(b, f"RTh_ArmR_{sx}", sx * 33 - 4, sx * 33 + 4, -30, 31, 65.0, 70.5, "DarkWood", bevel=0.45)
        add_box(b, f"RTh_BackP_{sx}", sx * 33 - 4, sx * 33 + 4, 26.0, 35.0, 44.0, 128.0, "DarkWood", bevel=0.4)
    add_box(b, "RTh_BackW", -34, 34, 31.0, 36.0, 46.0, 126.0, "DarkWood", bevel=0.4)
    add_box(b, "RTh_BackC", -30, 30, 23.0, 32.0, 50.0, 124.0, "VelvetCrimson", bevel=1.4)
    add_box(b, "RTh_Crest", -36, 36, 27.0, 36.5, 124.0, 132.0, "DarkWood", bevel=0.5)
    b.ring_torus("RTh_Fin", (0, 31.5, 133.5), 5.5, 1.2, mat="Brass", axis="Y", major_segs=16, minor_segs=8)
    b.pop_xform()
    b.add_collider((-195.0, 618.0, Z_2F + 36.0), (136.0, 78.0, 74.0), yaw_deg=-32.0)

    # 4. Two Dusty Velvet Guest Chairs pushed askew in front of desk
    for gi, (gx, gy, gyaw) in enumerate(((-272.0, 388.0, 146.0), (-145.0, 378.0, -134.0))):
        b.push_xform(loc_cm=(gx, gy, Z_2F), rot_deg=(0.0, 0.0, gyaw))
        for sx in (-1, 1):
            for sy in (-1, 1):
                b.lathe(f"RGChL_{gi}_{sx}_{sy}", (sx * 26.0, sy * 24.0, 0.0), [(0, 2.0), (24, 3.2), (42, 3.8)], mat="DarkWood", axis="Z", sides=8)
        add_box(b, f"RGChSF_{gi}", -29, 29, -27, 27, 38.0, 44.0, "DarkWood", bevel=0.35)
        add_box(b, f"RGChSC_{gi}", -26, 26, -25, 24, 43.0, 49.0, "VelvetCrimson", bevel=1.4)
        for sx in (-1, 1):
            add_box(b, f"RGChBP_{gi}_{sx}", sx * 28 - 3, sx * 28 + 3, 21.0, 28.0, 43.0, 96.0, "DarkWood", bevel=0.35)
        add_box(b, f"RGChBT_{gi}", -29, 29, 21.0, 28.5, 91.0, 98.0, "DarkWood", bevel=0.45)
        add_box(b, f"RGChBC_{gi}", -24, 24, 18.5, 25.5, 50.0, 91.0, "VelvetCrimson", bevel=1.2)
        b.add_collider((0.0, 0.0, 49.0), (66.0, 62.0, 98.0), yaw_deg=gyaw)
        b.pop_xform()

    # 5. Dusty Crimson Reading Chaise (-236, 68, 370) + Parlor Round Table (-118, 175, 370) + Fallen Slat!
    b.push_xform(loc_cm=(-236.0, 68.0, Z_2F), rot_deg=(0.0, 0.0, 180.0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.lathe(f"RChsL_{sx}_{sy}", (sx * 62.0, sy * 27.0, 0.0), [(0, 2.2), (18, 3.8), (34, 4.4)], mat="DarkWood", axis="Z", sides=8)
    add_box(b, "RChsBase", -68, 68, -32, 32, 32.0, 40.0, "DarkWood", bevel=0.4)
    add_box(b, "RChsSeat", -64, 64, -30, 30, 39.0, 50.0, "RuinTornRug", bevel=1.6)
    for sx in (-1, 1):
        b.lathe(f"RChsArm_{sx}", (sx * 62.0, 0.0, 58.0), [(-30, 9.2), (30, 9.2)], mat="VelvetCrimson", axis="Y", sides=12)
    add_box(b, "RChsBack", -64, 64, 23.0, 31.0, 48.0, 74.0, "VelvetCrimson", bevel=1.4)
    # Fallen wooden window slat resting on chaise seat
    b.block("RChsDebris", (18.0, -4.0, 52.0), (88.0, 16.0, 3.2), mat="Sawn", rot_deg=(0, 0, 16), bevel_cm=0.2)
    b.add_collider((0.0, 0.0, 37.0), (142.0, 68.0, 74.0))
    b.pop_xform()

    b.push_xform(loc_cm=(-118.0, 175.0, Z_2F), rot_deg=(0.0, 0.0, 0.0))
    b.lathe("RRT_Ped", (0, 0, 0), [(0, 24), (8, 12), (34, 10.5), (61, 15)], mat="DarkWood", axis="Z", sides=14)
    b.lathe("RRT_Top", (0, 0, 61.0), [(0, 36.5), (5.0, 38.0)], mat="OiledOak", axis="Z", sides=20)
    b.ring_torus("RRT_Rim", (0, 0, 63.5), 38.2, 0.9, mat="Brass", axis="Z", major_segs=20, minor_segs=8)
    add_scroll_cluster(b, "RRT_Sc", (-12.0, 4.0, 66.0), yaw=32.0)
    b.add_collider((0.0, 0.0, 33.0), (78.0, 78.0, 66.0))
    b.pop_xform()

    # 6. 2F Damaged Archive Credenza flush against East wall (386, 435, 370.0), yaw=-90 (>110 cm clear of Astrolabe!)
    b.push_xform(loc_cm=(386.0, 435.0, Z_2F), rot_deg=(0.0, 0.0, -90.0))
    add_box(b, "RC2_Pl", -58, 58, -26, 26, 0.0, 9.0, "DarkWood", bevel=0.35)
    add_box(b, "RC2_Body", -56, 56, -24, 24, 9.0, 86.0, "DarkWood", bevel=0.35)
    add_box(b, "RC2_Top", -60, 60, -28, 26, 86.0, 92.0, "OiledOak", bevel=0.4)
    add_box(b, "RC2_DoorL", -50, -4, -26, -23.5, 14.0, 80.0, "OiledOak", bevel=0.25)
    b.push_xform(loc_cm=(4.0, -24.5, 14.0), rot_deg=(0.0, 0.0, -34.0))
    add_box(b, "RC2_DoorRAjar", 0.0, 46.0, -1.6, 0.6, 0.0, 66.0, "OiledOak", bevel=0.25)
    b.pop_xform()
    b.add_collider((0.0, 0.0, 46.0), (120.0, 56.0, 92.0), yaw_deg=-90.0)
    b.pop_xform()

    # 7. SHOWSTOPPER 2F: HALF-SHATTERED GRAND BRASS ASTROLABE at (192, 435, 370.0)!
    # Intact stepped stone/walnut plinth + 2 bent surviving cradle legs + canted brass meridian ring!
    ax, ay = 192.0, 435.0
    b.lathe("RAst_Stone", (ax, ay, Z_2F), [(0, 54), (12, 52), (22, 43)], mat="RuinStoneGray", axis="Z", sides=8)
    b.lathe("RAst_Wood", (ax, ay, Z_2F + 22), [(0, 42), (44, 38), (54, 43)], mat="DarkWood", axis="Z", sides=8)
    b.lathe("RAst_Plaque", (ax, ay, Z_2F + 74), [(0, 40), (2.5, 39)], mat="Brass", axis="Z", sides=14)
    # 1 intact cradle leg (k=1) hugging ring tightly + 1 snapped stub bracket (k=2)
    for k in (1, 2):
        ang = math.radians(k * 90 + 45)
        ca, sa = math.cos(ang), math.sin(ang)
        if k == 1:
            pts = [(ax + 24 * ca, ay + 24 * sa, Z_2F + 75), (ax + 40 * ca, ay + 40 * sa, Z_2F + 95),
                   (ax + 46 * ca, ay + 46 * sa, Z_2F + 114)]
        else:
            pts = [(ax + 24 * ca, ay + 24 * sa, Z_2F + 75), (ax + 34 * ca, ay + 34 * sa, Z_2F + 88)]
        b.sweep_section(f"RAst_Leg_{k}", pts, [(-2.1, -2.1), (2.1, -2.1), (2.1, 2.1), (-2.1, 2.1)], mat="Brass")
    # Canted surviving meridian ring resting cleanly on plinth plaque & hugged by cradle leg!
    b.ring_torus("RAst_BentRing", (ax - 3, ay + 2, Z_2F + 128), 52.0, 2.4, mat="Brass", axis="Y", rot_deg=(14, -10, 24), major_segs=28, minor_segs=10)
    b.add_collider((ax, ay, Z_2F + 90.0), (112.0, 112.0, 180.0))

    # Detached fallen armillary rings, polar axis spear & dimly glowing cracked Sun Core strictly on Z = 370.0!
    b.ring_torus("RAst_FallZodiac", (125.0, 505.0, Z_2F + 3.0), 45.0, 3.0, mat="Brass", axis="Z", major_segs=28, minor_segs=10)
    b.ring_torus("RAst_FallEq", (148.0, 520.0, Z_2F + 7.2), 37.0, 1.9, mat="Steel", axis="Z", rot_deg=(4, -3, 18), major_segs=24, minor_segs=8)
    b.beam("RAst_FallSpear", (95.0, 462.0, Z_2F + 2.0), (178.0, 545.0, Z_2F + 2.0), 2.4, 2.4, mat="Steel", wear=0.05)
    add_poly_sphere(b, "RAst_FallSun", (112.0, 472.0, Z_2F + 10.2), 10.2, "RuinCrystalDim", rings=10, segs=16)

    # 8. 2F Crooked Arcane Star-Chart Wall Frames (seated flush against mortar) + 2F Collapse-Edge Fallen Slates & Timbers!
    add_wall_chart_frame(b, "Frame2_W", (-414.5, 520.0, Z_2F + 188.0), (0.0, -8.0, 90.0), w=98.0, h=118.0)
    add_wall_chart_frame(b, "Frame2_S", (-42.0, 894.5, Z_2F + 185.0), (0.0, 12.0, 0.0), w=96.0, h=116.0)
    # Scattered roof slates & broken rafter stub strictly on intact West/Mid-East 2F floor (zero float over NE hole!)
    for si, (sx, sy) in enumerate(((75, 110), (92, 165), (62, 228), (85, 295), (145, 395), (245, 412), (285, 392), (55, 340))):
        b.block(f"R2FSlate_{si}", (sx, sy, Z_2F + 1.5), (rng.uniform(22, 34), rng.uniform(16, 24), 3.0),
                mat="RuinSlate", rot_deg=(0, 0, rng.uniform(0, 180)), bevel_cm=0.25)
    b.beam("R2FBrokenBeam", (35.0, 265.0, Z_2F + 6.0), (108.0, 192.0, Z_2F + 6.0), 12.0, 13.0, mat="ChapelTimber", wear=0.22)

    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


# ==============================================================================
# 6. RENDER 5 HIGH-RES R2 REVIEW SHOTS (EXTERIOR + 1F INTERIOR + 2F OFFICE!)
# ==============================================================================

def apply_r2_preview_mats():
    tex_dir = PROJECT / "SourceAssets/HillsVillageMagicShop/Textures"
    tex_map = {
        "HerringboneWalnut": tex_dir / "T_MagicFloor_Walnut_Color.png",
        "CarpetCelestial": tex_dir / "T_MagicCarpet_Celestial_Color.png",
        "StainedGlass": tex_dir / "T_MagicStainedGlass_Color.png",
        "RuinTornRug": tex_dir / "T_MagicRuin_TornRug_Color.png",
        "RuinStarChart": tex_dir / "T_MagicRuin_StarChart_Color.png",
    }
    for m in bpy.data.materials:
        k = m.name.split(".")[0]
        rgb = props_geom.PREVIEW_COLORS.get(k)
        if not rgb:
            continue
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        if k in ("Brass", "Steel", "Iron", "ScaleIron"):
            bsdf.inputs["Metallic"].default_value = 0.88
            bsdf.inputs["Roughness"].default_value = 0.28
        elif k == "RuinCrystalDim":
            bsdf.inputs["Roughness"].default_value = 0.52
        elif k in ("RuinStoneWall", "RuinStoneGray", "RuinStonePieces"):
            # Procedural multi-stone masonry noise preview so we see stone texture richness!
            ntex = nt.nodes.new("ShaderNodeTexVoronoi")
            ntex.inputs["Scale"].default_value = 7.5
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.inputs["Factor"].default_value = 0.35
            mix.inputs["A"].default_value = (*rgb, 1.0)
            mix.inputs["B"].default_value = (rgb[0] * 0.55, rgb[1] * 0.52, rgb[2] * 0.48, 1.0)
            nt.links.new(ntex.outputs["Distance"], mix.inputs["Factor"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
            bsdf.inputs["Roughness"].default_value = 0.88
        else:
            bsdf.inputs["Roughness"].default_value = 0.62
        if k in tex_map and tex_map[k].exists():
            img = bpy.data.images.load(str(tex_map[k]), check_existing=True)
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = img
            nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def render_r2_reviews(by_name):
    def imp(name):
        bpy.ops.import_scene.fbx(filepath=by_name[name]["lods"][0]["file"])

    clear_scene()
    imp("SM_MagicShop_RuinedShell")
    imp("SM_MagicShop_RuinedFixtures_1F")
    imp("SM_MagicShop_RuinedFixtures_2F")
    apply_r2_preview_mats()
    cam = setup_render(1280, 800, transparent=False)

    # Interior fill lights so we can clearly judge 1F & 2F interior composition
    for name, loc, energy in (
        ("Int1F_A", (0.0, -3.2, 2.8), 180.0),
        ("Int1F_B", (-1.8, -6.2, 2.6), 160.0),
        ("Int2F_A", (-1.5, -4.5, 6.2), 220.0),
        ("Int2F_B", (2.0, -4.2, 6.2), 180.0),
    ):
        ld = bpy.data.lights.new(name, type="POINT")
        ld.energy = energy
        ld.color = (1.0, 0.90, 0.78)
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)

    # 1. Ruined Exterior (NE breach + Normandy masonry + quoins + crooked shutters!)
    aim_camera(cam, (11.2, 13.0, 9.2), (0.0, -4.4, 3.8), lens=35.0)
    bpy.context.scene.render.filepath = str(REVIEW_R2 / "R2_Ruined_Exterior_NE.png")
    bpy.ops.render.render(write_still=True)

    # 2. Ruined 1F Interior (from doorway looking in: torn rug, toppled bookcase, fallen chandelier, counter, stair!)
    aim_camera(cam, (0.0, -0.5, 1.75), (-0.4, -5.2, 1.35), lens=24.0)
    bpy.context.scene.render.filepath = str(REVIEW_R2 / "R2_Ruined_1F_EntryView.png")
    bpy.ops.render.render(write_still=True)

    # 3. Ruined 1F Interior (from SE looking NW toward fallen chandelier, bookcases, ladder, counter, star charts!)
    aim_camera(cam, (2.4, -5.0, 2.0), (-2.2, -3.6, 1.2), lens=24.0)
    bpy.context.scene.render.filepath = str(REVIEW_R2 / "R2_Ruined_1F_WestView.png")
    bpy.ops.render.render(write_still=True)

    # 4. Ruined 2F Interior (from stair top looking toward ransacked desk, knocked-over throne, shattered astrolabe!)
    aim_camera(cam, (0.2, -7.2, 5.45), (-0.4, -3.8, 4.75), lens=24.0)
    bpy.context.scene.render.filepath = str(REVIEW_R2 / "R2_Ruined_2F_OfficeAstrolabe.png")
    bpy.ops.render.render(write_still=True)

    # 5. Ruined 2F Looking UP at NE Roof Breach (verify ZERO floating rafters!)
    aim_camera(cam, (1.2, -3.5, 4.8), (2.8, -2.0, 8.6), lens=24.0)
    bpy.context.scene.render.filepath = str(REVIEW_R2 / "R2_Ruined_2F_RoofBreachUp.png")
    bpy.ops.render.render(write_still=True)

    # 6. Ruined 2F Close-up on Shattered Astrolabe & NE collapse hole
    aim_camera(cam, (-0.2, -5.6, 5.4), (2.0, -4.1, 4.55), lens=28.0)
    bpy.context.scene.render.filepath = str(REVIEW_R2 / "R2_Ruined_2F_AstrolabeClose.png")
    bpy.ops.render.render(write_still=True)
    print(f"Rendered 6 R3 review shots -> {REVIEW_R2}")


def verify_zero_floating_islands(fbx_paths, name: str):
    """Import exported FBX(es) together and verify EVERY mesh island connects structurally to grounded building (Z <= 12 cm)."""
    clear_scene()
    if isinstance(fbx_paths, Path):
        fbx_paths = [fbx_paths]
    for fp in fbx_paths:
        bpy.ops.import_scene.fbx(filepath=str(fp))
    islands = []
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        me = obj.data
        n_v = len(me.vertices)
        adj = [[] for _ in range(n_v)]
        for e in me.edges:
            a, b_v = e.vertices[0], e.vertices[1]
            adj[a].append(b_v)
            adj[b_v].append(a)
        vis = [False] * n_v
        mw = obj.matrix_world
        for i in range(n_v):
            if vis[i]:
                continue
            stack = [i]
            vis[i] = True
            pts = []
            while stack:
                u = stack.pop()
                pts.append(mw @ me.vertices[u].co)
                for nb in adj[u]:
                    if not vis[nb]:
                        vis[nb] = True
                        stack.append(nb)
            xs = [p.x * 100.0 for p in pts]
            ys = [-p.y * 100.0 for p in pts]
            zs = [p.z * 100.0 for p in pts]
            islands.append((obj.name, min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)))

    # Build AABB-overlap connectivity graph (3.0 cm tolerance) starting from grounded islands (z_min <= 12 cm)
    pad = 3.0
    m_i = len(islands)
    connected = [isl[5] <= 12.0 for isl in islands]
    changed = True
    while changed:
        changed = False
        for i in range(m_i):
            if connected[i]:
                continue
            a = islands[i]
            for j in range(m_i):
                if not connected[j]:
                    continue
                b_b = islands[j]
                if (a[1] <= b_b[2] + pad and a[2] >= b_b[1] - pad and
                    a[3] <= b_b[4] + pad and a[4] >= b_b[3] - pad and
                    a[5] <= b_b[6] + pad and a[6] >= b_b[5] - pad):
                    connected[i] = True
                    changed = True
                    break
    floating = [(idx, islands[idx][0], [round(v, 1) for v in islands[idx][1:]]) for idx in range(m_i) if not connected[idx]]
    print(f"CONNECTIVITY_CHECK {name}: total_islands={m_i} floating={len(floating)}")
    if floating:
        for idx, oname, box in floating[:15]:
            print(f"  FLOATING_ISLAND #{idx} ({oname}): X=[{box[0]},{box[1]}] Y=[{box[2]},{box[3]}] Z=[{box[4]},{box[5]}]")
        raise RuntimeError(f"{name} has {len(floating)} floating disconnected islands!")


def main():
    mpath = OUT_ROOT / "model-manifest.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8"))

    rebuilt = {}
    targets = [
        ("Architecture", True,  build_repaired_shell_r2),
        ("Ruined",       True,  build_ruined_shell_r2),
        ("Ruined",       False, build_ruined_fixtures_1f),
        ("Ruined",       False, build_ruined_fixtures_2f),
    ]
    for subdir, complex_col, fn in targets:
        clear_scene()
        out_sub = EXCHANGE_DIR / subdir
        info = fn(out_sub)
        info["dest_subdir"] = subdir
        info["complex_collision"] = complex_col
        rebuilt[info["name"]] = info
        print(f"R2 OK {info['name']:32s} size={info['size_cm']} zmin={info['bounds_min_cm'][2]:+6.2f} "
              f"lods={[l['triangles'] for l in info['lods']]} open={info['open_edges']} mats={info['materials']}")

    # Replace SM_MagicShop_Shell & SM_MagicShop_RuinedShell, retire old SM_MagicShop_RuinedFurnishings, add 1F/2F fixtures
    new_assets = []
    for row in manifest["assets"]:
        nm = row["name"]
        if nm in ("SM_MagicShop_RuinedFurnishings", "SM_MagicShop_RuinedFixtures_1F", "SM_MagicShop_RuinedFixtures_2F"):
            continue
        if nm in rebuilt:
            new_assets.append(rebuilt.pop(nm))
        else:
            new_assets.append(row)
    for remaining in rebuilt.values():
        new_assets.append(remaining)

    manifest["assets"] = new_assets
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Updated manifest ({len(new_assets)} assets) -> {mpath}")

    by_name = {a["name"]: a for a in new_assets}
    verify_zero_floating_islands(
        [
            Path(by_name["SM_MagicShop_RuinedShell"]["lods"][0]["file"]),
            Path(by_name["SM_MagicShop_RuinedFixtures_1F"]["lods"][0]["file"]),
            Path(by_name["SM_MagicShop_RuinedFixtures_2F"]["lods"][0]["file"]),
        ],
        "Ruined_FullAssembly",
    )
    render_r2_reviews(by_name)


if __name__ == "__main__":
    main()
