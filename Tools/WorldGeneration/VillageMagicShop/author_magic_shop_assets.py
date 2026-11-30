"""Blender 5.1 AAA authoring pipeline for HillsVillageMagicShop (Step 1).

Produces 22 watertight 3-LOD meshes (repaired shell/floors/roof/stair/joinery/doors,
13 luxury 1F+2F furniture + hero astrolabe + chandelier, and 2 ruined-state meshes)
with automated 0-clip / 0-float geometric verification, EEVEE preview renders, and
the 256x256 transparent RGBA village construction UI icon (magic_shop.png).

Local coordinate convention (UE cm, converted by props_geom.cm):
  Origin (0, 0, 0) = Center of North street doorway threshold at 1F floor height.
  +Y = inward (South, 0..920 cm); +X = East (-440..+440 cm); +Z = Up.
  1F floor Z = 0.0, 2F floor Z = 370.0, 2F eave Z = 685.0, gable ridge Z = 995.0.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "VillageStable/PropsR43"))

import props_geom  # noqa: E402
from props_geom import AssetBuilder, cm  # noqa: E402

# Register Magic Shop custom materials into props_geom tables
EXTRA_UV = {
    "HerringboneWalnut": 1.40,
    "VelvetCrimson": 0.55,
    "CarpetSapphire": 0.85,
    "CarpetCelestial": 2.64,
    "StainedGlass": 1.10,
    "CrystalGlow": 0.40,
    "Slate": 1.35,
    "ChapelTimber": 1.15,
    "ChapelFooting": 1.20,
    "ChapelGlass": 0.90,
    "LeatherGreen": 0.50,
    "RuinPlaster": 1.25,
    "RuinSlate": 1.35,
}
EXTRA_PREVIEW = {
    "HerringboneWalnut": (0.28, 0.16, 0.09),
    "VelvetCrimson": (0.48, 0.08, 0.11),
    "CarpetSapphire": (0.09, 0.14, 0.30),
    "CarpetCelestial": (0.12, 0.18, 0.38),
    "StainedGlass": (0.24, 0.38, 0.68),
    "CrystalGlow": (0.98, 0.82, 0.38),
    "Slate": (0.17, 0.19, 0.23),
    "ChapelTimber": (0.21, 0.14, 0.09),
    "ChapelFooting": (0.36, 0.35, 0.33),
    "ChapelGlass": (0.55, 0.72, 0.82),
    "LeatherGreen": (0.10, 0.24, 0.15),
    "RuinPlaster": (0.56, 0.53, 0.47),
    "RuinSlate": (0.19, 0.20, 0.22),
}
props_geom.UV_SCALES_M.update(EXTRA_UV)
props_geom.PREVIEW_COLORS.update(EXTRA_PREVIEW)

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop")
EXCHANGE_DIR = OUT_ROOT / "Exchange"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageMagicShop\R1")
UI_ICON_PATH = PROJECT / "Content/UI/VillageConstruction/magic_shop.png"
EXCHANGE_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)
UI_ICON_PATH.parent.mkdir(parents=True, exist_ok=True)

# Exact architectural constants (UE cm)
W_OUT = 440.0
WALL_T = 24.0
W_IN = W_OUT - WALL_T  # 416.0
Y_FRONT = 0.0
Y_IN0 = WALL_T         # 24.0
Y_BACK = 920.0
Y_IN1 = Y_BACK - WALL_T  # 896.0
Z_1F = 0.0
Z_2F = 370.0
SLAB_T = 18.0
Z_EAVE = 685.0
Z_RIDGE = 995.0

# Exact shelf top heights in Bookcase local space (exported to manifest for 0-float book placement!)
BOOKCASE_SHELF_TOPS = [14.0, 56.0, 98.0, 140.0, 182.0, 224.0]
STAFF_RACK_PAD_Z = 14.0
STAFF_RACK_SLOT_XS = [-62.5, -37.5, -12.5, 12.5, 37.5, 62.5]
OCTAGON_STAND_PAD_Z = 22.0
OCTAGON_STAND_RADIUS = 32.0

# Interactive AColdSteelWindow openings (148 x 162 cm exact 1:1 native Bakery casement size)
# R8: W2M converted to full-height walk-out French Balcony Double Doorway onto the 2F L-balcony!
INTERACTIVE_WINDOWS = [
    # (name, wall, center_u, z_sill, z_head, width, side_normal_axis)
    ("N2W", "N", -236.0, 448.0, 610.0, 148.0),
    ("N2E", "N",  236.0, 448.0, 610.0, 148.0),
    ("W1S", "W",  674.0,  95.0, 257.0, 148.0),
    ("E2N", "E",  294.0, 448.0, 610.0, 148.0),
    ("S2W", "S", -201.0, 448.0, 610.0, 148.0),
]


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_box(b: AssetBuilder, label, x0, x1, y0, y1, z0, z1, mat, bevel=0.35):
    if x1 - x0 < 0.2 or y1 - y0 < 0.2 or z1 - z0 < 0.2:
        return None
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
    return b.block(label, (cx, cy, cz), (sx, sy, sz), mat=mat, bevel_cm=min(bevel, min(sx, sy, sz) * 0.18), segments=1)


def add_wall_with_openings(b: AssetBuilder, tag, axis, fixed_lo, fixed_hi, u_min, u_max, z_min, z_max, openings, mat, bevel=0.25):
    """Subdivide a rectangular wall span cleanly around rectangular openings (u0, u1, z0, z1).
    Zero overlap, 100% solid watertight rectangles!
    axis == 'Y': wall lies in X (u) x Z, fixed along Y in [fixed_lo, fixed_hi].
    axis == 'X': wall lies in Y (u) x Z, fixed along X in [fixed_lo, fixed_hi].
    """
    zs = sorted({z_min, z_max} | {z for _, _, z0, z1 in openings for z in (z0, z1) if z_min <= z <= z_max})
    idx = 0
    for za, zb in zip(zs[:-1], zs[1:]):
        if zb - za < 0.5:
            continue
        zm = 0.5 * (za + zb)
        cuts = sorted((max(u_min, u0), min(u_max, u1)) for u0, u1, z0, z1 in openings if z0 < zm < z1 and u1 > u_min and u0 < u_max)
        cur = u_min
        spans = []
        for c0, c1 in cuts:
            if c0 > cur + 0.5:
                spans.append((cur, c0))
            cur = max(cur, c1)
        if u_max > cur + 0.5:
            spans.append((cur, u_max))
        for ua, ub in spans:
            idx += 1
            if axis == "Y":
                add_box(b, f"{tag}_{idx}", ua, ub, fixed_lo, fixed_hi, za, zb, mat, bevel=bevel)
            else:
                add_box(b, f"{tag}_{idx}", fixed_lo, fixed_hi, ua, ub, za, zb, mat, bevel=bevel)


def add_gable_prism(b: AssetBuilder, label, y0, y1, half_w, z_base, z_peak, mat):
    """Watertight triangular gable prism extruded along Y in [y0, y1]."""
    verts = [
        (-half_w, y0, z_base), (half_w, y0, z_base), (0.0, y0, z_peak),
        (-half_w, y1, z_base), (half_w, y1, z_base), (0.0, y1, z_peak),
    ]
    faces = [
        (0, 1, 2), (5, 4, 3),
        (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0),
    ]
    obj = b._new_mesh_obj(label, verts, faces, mat)
    b._bake_smooth(obj, 35.0)
    b._uv_box(obj, long_axis=0)
    return obj


def add_sloped_slab(b: AssetBuilder, label, p_bot, p_top, y0, y1, thick_cm, mat):
    """Watertight sloped roof plane from (x_bot, z_bot) to (x_top, z_top) extruded along Y in [y0, y1]."""
    dx = p_top[0] - p_bot[0]
    dz = p_top[1] - p_bot[1]
    L = math.hypot(dx, dz)
    # Outward normal pointing roughly +Z
    nx, nz = -dz / L, dx / L
    if nz < 0:
        nx, nz = -nx, -nz
    bx0, bz0 = p_bot
    tx0, tz0 = p_top
    bx1, bz1 = bx0 + nx * thick_cm, bz0 + nz * thick_cm
    tx1, tz1 = tx0 + nx * thick_cm, tz0 + nz * thick_cm
    verts = [
        (bx0, y0, bz0), (tx0, y0, tz0), (tx1, y0, tz1), (bx1, y0, bz1),
        (bx0, y1, bz0), (tx0, y1, tz0), (tx1, y1, tz1), (bx1, y1, bz1),
    ]
    faces = [
        (0, 1, 2, 3), (7, 6, 5, 4),
        (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0),
    ]
    obj = b._new_mesh_obj(label, verts, faces, mat)
    b._bake_smooth(obj, 35.0)
    b._uv_box(obj, long_axis=1)
    return obj


def add_cylinder_disc_planar_uv(b: AssetBuilder, label, cx, cy, z0, z1, radius, sides, mat):
    """Watertight cylindrical carpet/medallion with exact 0..1 planar top UVs."""
    verts = []
    for z in (z0, z1):
        for k in range(sides):
            a = k * math.tau / sides
            verts.append((cx + radius * math.cos(a), cy + radius * math.sin(a), z))
    c_bot = len(verts)
    verts.append((cx, cy, z0))
    c_top = len(verts)
    verts.append((cx, cy, z1))
    faces = []
    for k in range(sides):
        k2 = (k + 1) % sides
        faces.append((k, k2, sides + k2, sides + k))
        faces.append((c_bot, k2, k))
        faces.append((c_top, sides + k, sides + k2))
    obj = b._new_mesh_obj(label, verts, faces, mat)
    b._bake_smooth(obj, 45.0)
    data = obj.data
    uv_layer = data.uv_layers.new(name="UV0")
    uv_layer.active_render = True
    data.uv_layers.active = uv_layer
    rad_m = radius / 100.0
    cx_m, cy_m = cx / 100.0, -cy / 100.0
    for poly in data.polygons:
        for li in poly.loop_indices:
            co = data.vertices[data.loops[li].vertex_index].co
            u = 0.5 + (co.x - cx_m) / (2.0 * rad_m)
            v = 0.5 + (co.y - cy_m) / (2.0 * rad_m)
            uv_layer.data[li].uv = (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))
    return obj


def add_poly_sphere(b: AssetBuilder, label, center_cm, radius_cm, mat, rings=10, segs=16):
    """Watertight UV sphere via lathe."""
    prof = []
    for i in range(rings + 1):
        theta = -math.pi * 0.5 + math.pi * (i / rings)
        z = radius_cm * math.sin(theta)
        r = max(0.0, radius_cm * math.cos(theta))
        if i in (0, rings):
            r = 0.0
        prof.append((z, r))
    return b.lathe(label, center_cm, prof, mat=mat, axis="Z", sides=segs, cap_mat=mat)


# ==============================================================================
# 1. REPAIRED ARCHITECTURE
# ==============================================================================

def build_repaired_shell(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_Shell", seed=8101, ground_mud_cm=38.0)

    # Buried perimeter stone footing Z = -95..0 (solid below doorway & walls, zero floating on slope)
    add_box(b, "Footing_N", -W_OUT - 8, W_OUT + 8, -8, Y_IN0 + 4, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "Footing_S", -W_OUT - 8, W_OUT + 8, Y_IN1 - 4, Y_BACK + 8, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "Footing_W", -W_OUT - 8, -W_IN + 4, Y_IN0, Y_IN1, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "Footing_E",  W_IN - 4,  W_OUT + 8, Y_IN0, Y_IN1, -95, 0, "ChapelFooting", bevel=0.5)

    # Exterior lower stone dado skirt Z = 0..76 (respecting front doorway [-85, +85])
    add_wall_with_openings(b, "Dado_N", "Y", -3.0, 2.0, -W_OUT - 3, W_OUT + 3, 0, 76, [(-92, 92, 0, 80)], "Stone")
    add_box(b, "Dado_S", -W_OUT - 3, W_OUT + 3, Y_BACK - 2, Y_BACK + 3, 0, 76, "Stone")
    add_box(b, "Dado_W", -W_OUT - 3, -W_OUT + 2, -2, Y_BACK + 2, 0, 76, "Stone")
    add_box(b, "Dado_E",  W_OUT - 2,  W_OUT + 3, -2, Y_BACK + 2, 0, 76, "Stone")

    # Main 24 cm exterior walls (Limewash exterior/interior, split cleanly around all openings!)
    north_openings = [
        (-85, 85, 0, 250),         # Double doorway
        (-78, 78, 256, 304),       # Arched stained glass transom
        (-360, -170, 78, 285),     # 1F West display window
        (170, 360, 78, 285),       # 1F East display window
        (-310, -162, 448, 610),    # 2F North-West window (148x162)
        (162, 310, 448, 610),      # 2F North-East window (148x162)
        (-56, 56, 475, 622),       # 2F Center arcane lancet
    ]
    west_openings = [
        (600, 748, 95, 257),       # 1F West rear window (148x162)
        (330, 478, 448, 610),      # 2F West window (148x162)
    ]
    east_openings = [
        (220, 368, 448, 610),      # 2F East observatory window (148x162)
    ]
    south_openings = [
        (305, 395, 210, 340),      # 1F Stairwell lancet
        (-275, -127, 448, 610),    # 2F South executive office window (148x162)
    ]

    add_wall_with_openings(b, "Wall_N", "Y", Y_FRONT, Y_IN0, -W_OUT, W_OUT, 0, Z_EAVE, north_openings, "Lime")
    add_wall_with_openings(b, "Wall_S", "Y", Y_IN1, Y_BACK, -W_OUT, W_OUT, 0, Z_EAVE, south_openings, "Lime")
    add_wall_with_openings(b, "Wall_W", "X", -W_OUT, -W_IN, Y_IN0, Y_IN1, 0, Z_EAVE, west_openings, "Lime")
    add_wall_with_openings(b, "Wall_E", "X",  W_IN,  W_OUT, Y_IN0, Y_IN1, 0, Z_EAVE, east_openings, "Lime")

    # Gable walls Z = 685..995
    add_gable_prism(b, "Gable_N", Y_FRONT, Y_IN0, W_OUT, Z_EAVE, Z_RIDGE, "Lime")
    add_gable_prism(b, "Gable_S", Y_IN1, Y_BACK, W_OUT, Z_EAVE, Z_RIDGE, "Lime")

    # Exterior architectural luxury accents: corner stone quoins + dark-oak half-timber belt & cornice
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
                add_box(b, f"Quoin_{cx_s}_{cy_s}_{i}", x0, x1, y0, y1, qz0, qz1, "Stone", bevel=0.5)

    # Exterior sculpted dark-oak string course (2F belt) & eave fascia beams
    for z_belt, h_belt, proj in ((354, 24, 5.5), (672, 16, 6.0)):
        add_box(b, f"Belt_N_{z_belt}", -W_OUT - proj, W_OUT + proj, -proj, 2, z_belt, z_belt + h_belt, "ChapelTimber")
        add_box(b, f"Belt_S_{z_belt}", -W_OUT - proj, W_OUT + proj, Y_BACK - 2, Y_BACK + proj, z_belt, z_belt + h_belt, "ChapelTimber")
        add_box(b, f"Belt_W_{z_belt}", -W_OUT - proj, -W_OUT + 2, -proj, Y_BACK + proj, z_belt, z_belt + h_belt, "ChapelTimber")
        add_box(b, f"Belt_E_{z_belt}",  W_OUT - 2, W_OUT + proj, -proj, Y_BACK + proj, z_belt, z_belt + h_belt, "ChapelTimber")

    # Exterior North half-timber vertical decorative posts (framing storefront & 2F windows cleanly)
    for tx in (-385, -135, 135, 385):
        add_box(b, f"ExtPostN_1F_{tx}", tx - 8, tx + 8, -4.5, 1.5, 76, 354, "ChapelTimber")
        add_box(b, f"ExtPostN_2F_{tx}", tx - 8, tx + 8, -4.5, 1.5, 378, 672, "ChapelTimber")
    # Gable timberking & diagonal braces on North & South facades
    for gy, tag_g in ((-3.5, "N"), (Y_BACK + 3.5, "S")):
        b.beam(f"GableKing_{tag_g}", (0, gy, 685), (0, gy, 985), 14, 10, mat="ChapelTimber", wear=0.02)
        b.beam(f"GableTie_{tag_g}", (-340, gy, 745), (340, gy, 745), 12, 10, mat="ChapelTimber", wear=0.02)
        for sx in (-1, 1):
            b.beam(f"GableStrut_{tag_g}_{sx}", (sx * 165, gy, 685), (sx * 165, gy, 872), 12, 10, mat="ChapelTimber", wear=0.02)
            b.beam(f"GableBrace_{tag_g}_{sx}", (0, gy, 745), (sx * 155, gy, 875), 10, 9, mat="ChapelTimber", wear=0.02)

    # Interior Luxury Carved Dark Walnut Wainscoting + Brass Chair Rail + Crown Molding (1F & 2F)
    # Kept strictly inside [W_IN-3..W_IN] so furniture never collides, and split around openings!
    def add_wainscot(tag, axis, face_in, inward_sign, u0, u1, z_floor, h_dado, ops):
        # Wainscoting sits 3.0 cm proud of interior plaster wall
        f_lo = face_in if inward_sign > 0 else face_in - 3.0
        f_hi = face_in + 3.0 if inward_sign > 0 else face_in
        r_lo = face_in if inward_sign > 0 else face_in - 4.6
        r_hi = face_in + 4.6 if inward_sign > 0 else face_in
        add_wall_with_openings(b, f"Wain_{tag}", axis, f_lo, f_hi, u0, u1, z_floor, z_floor + h_dado, ops, "DarkWood", bevel=0.25)
        # Baseboard skirting (Z_floor..Z_floor+14) & Brass Chair Rail (top of dado)
        add_wall_with_openings(b, f"Skirt_{tag}", axis, r_lo, r_hi, u0, u1, z_floor, z_floor + 14, ops, "DarkWood", bevel=0.3)
        add_wall_with_openings(b, f"Chair_{tag}", axis, r_lo, r_hi, u0, u1, z_floor + h_dado - 3, z_floor + h_dado + 2, ops, "Brass", bevel=0.2)

    # 1F Wainscoting (height 118 cm)
    add_wainscot("N1", "Y", Y_IN0, +1, -W_IN, W_IN, Z_1F, 76, [(-88, 88, 0, 260)])
    add_wainscot("S1", "Y", Y_IN1, -1, -W_IN, W_IN, Z_1F, 118, [])
    add_wainscot("W1", "X", -W_IN, +1, Y_IN0, Y_IN1, Z_1F, 118, [(596, 752, 85, 265)])
    add_wainscot("E1", "X",  W_IN, -1, Y_IN0, Y_IN1, Z_1F, 118, [])
    # 2F Wainscoting (height 98 cm, Z = 370..468)
    add_wainscot("N2", "Y", Y_IN0, +1, -W_IN, W_IN, Z_2F, 74, [])
    add_wainscot("S2", "Y", Y_IN1, -1, -W_IN, W_IN, Z_2F, 74, [])
    add_wainscot("W2", "X", -W_IN, +1, Y_IN0, Y_IN1, Z_2F, 74, [])
    add_wainscot("E2", "X",  W_IN, -1, Y_IN0, Y_IN1, Z_2F, 74, [])

    # Interior Fluted Dark-Walnut Wall Pilasters with Brass Capitals (gives grand library-atelier rhythm!)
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

    # 1F & 2F Crown Moldings
    for z_cr in (344, 676):
        add_box(b, f"CrownN_{z_cr}", -W_IN, W_IN, Y_IN0, Y_IN0 + 9, z_cr, z_cr + 8, "DarkWood")
        add_box(b, f"CrownS_{z_cr}", -W_IN, W_IN, Y_IN1 - 9, Y_IN1, z_cr, z_cr + 8, "DarkWood")
        add_box(b, f"CrownW_{z_cr}", -W_IN, -W_IN + 9, Y_IN0, Y_IN1, z_cr, z_cr + 8, "DarkWood")
        add_box(b, f"CrownE_{z_cr}",  W_IN - 9, W_IN, Y_IN0, Y_IN1, z_cr, z_cr + 8, "DarkWood")

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_repaired_floors(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_Floors", seed=8102, ground_mud_cm=12.0)

    # 1F Herringbone Walnut Floor Slab (top strictly flush at Z = 0.0!)
    add_box(b, "Floor1F_Main", -W_IN - 4, W_IN + 4, Y_IN0 - 4, Y_IN1 + 4, -14.0, 0.0, "HerringboneWalnut", bevel=0.15)
    # Threshold wood saddle across doorway (flush Z = -14..0.0)
    add_box(b, "Floor1F_Threshold", -88, 88, -2, Y_IN0, -14.0, 0.0, "DarkWood", bevel=0.2)
    # Exterior dressed stone entry steps (-68..0, two gentle risers down to village dirt grade)
    add_box(b, "EntryStep_Upper", -124, 124, -44, 0, -18.0, -2.0, "Stone", bevel=0.6)
    add_box(b, "EntryStep_Lower", -142, 142, -74, -42, -22.0, -10.0, "Stone", bevel=0.6)

    # 1F Perimeter Brass Inlay Trim (proud by just 0.35 cm, chamfered)
    add_box(b, "Inlay1F_N", -375, 375, 58, 63, -0.2, 0.35, "Brass", bevel=0.12)
    add_box(b, "Inlay1F_S", -375, 250, 855, 860, -0.2, 0.35, "Brass", bevel=0.12)
    add_box(b, "Inlay1F_W", -375, -370, 58, 860, -0.2, 0.35, "Brass", bevel=0.12)
    add_box(b, "Inlay1F_E",  370,  375, 58, 480, -0.2, 0.35, "Brass", bevel=0.12)

    # 1F Royal Crimson & Gold Entry Runner Rug (X=-84..84, Y=52..540)
    add_box(b, "Rug1F_Border", -86, 86, 50, 542, 0.0, 0.65, "Brass", bevel=0.2)
    add_box(b, "Rug1F_Velvet", -80, 80, 56, 536, 0.1, 0.90, "VelvetCrimson", bevel=0.25)

    # 2F Herringbone Walnut Floor Slab (Z = 352..370, top strictly flush at Z = 370.0!)
    # Exact L-stairwell cutout removed: open region is (X in [280,416], Y in [496,896]) U (X in [12,280], Y in [764,896])
    add_box(b, "Floor2F_North", -W_IN - 4, W_IN + 4, Y_IN0 - 4, 496.0, Z_2F - SLAB_T, Z_2F, "HerringboneWalnut", bevel=0.15)
    add_box(b, "Floor2F_MidW",  -W_IN - 4, 280.0,    496.0,     764.0, Z_2F - SLAB_T, Z_2F, "HerringboneWalnut", bevel=0.15)
    add_box(b, "Floor2F_SW",    -W_IN - 4,  12.0,    764.0, Y_IN1 + 4, Z_2F - SLAB_T, Z_2F, "HerringboneWalnut", bevel=0.15)

    # 1F Exposed Coffered Walnut Ceiling Beams (Z = 336..352)
    for by in (165, 330, 496):
        add_box(b, f"CeilBeam_X_{by}", -W_IN, W_IN, by - 9, by + 9, 336, 352, "DarkWood", bevel=0.3)
    add_box(b, "CeilBeam_X_764", -W_IN, 280, 755, 773, 336, 352, "DarkWood", bevel=0.3)
    for bx in (-150, 140):
        add_box(b, f"CeilBeam_Y_{bx}", bx - 8, bx + 8, Y_IN0, 764, 340, 352, "DarkWood", bevel=0.3)

    # 2F Executive Office Sapphire Carpet (X = -380..-30, Y = 330..670)
    add_box(b, "Rug2F_Border", -382, -28, 328, 672, Z_2F, Z_2F + 0.65, "Brass", bevel=0.2)
    add_box(b, "Rug2F_Sapphire", -375, -35, 335, 665, Z_2F + 0.1, Z_2F + 0.90, "CarpetSapphire", bevel=0.25)

    # 2F Circular Celestial Astrolabe Carpet (center (248, 255), R = 132 cm, custom 0..1 planar UV!)
    add_cylinder_disc_planar_uv(b, "Rug2F_Celestial", 248.0, 255.0, Z_2F, Z_2F + 0.85, 132.0, 28, "CarpetCelestial")

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_repaired_roof(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_Roof", seed=8103, ground_mud_cm=0.0, is_wall_mounted=True)

    # Roof slope: ridge at (0, 995), wall plate at (+-440, 685) -> slope dz/dx = -310/440 = -0.704545
    # Overhang to |X| = 478 -> z_eave_tip = 995 - 478*(310/440) = 658.23
    slope = (Z_RIDGE - Z_EAVE) / W_OUT
    x_tip = 478.0
    z_tip = Z_RIDGE - x_tip * slope
    y_ro0, y_ro1 = -38.0, Y_BACK + 38.0

    # Dual slate roof slopes (thick 14 cm, underside visible as dark wood sheathing via inner lining)
    add_sloped_slab(b, "Slate_W", (-x_tip, z_tip + 6), (0.0, Z_RIDGE + 6), y_ro0, y_ro1, 14.0, "Slate")
    add_sloped_slab(b, "Slate_E", (0.0, Z_RIDGE + 6), (x_tip, z_tip + 6), y_ro0, y_ro1, 14.0, "Slate")
    # Dark wood interior roof ceiling planking just beneath slate
    add_sloped_slab(b, "Soffit_W", (-x_tip + 10, z_tip), (0.0, Z_RIDGE), y_ro0 + 6, y_ro1 - 6, 6.0, "DarkWood")
    add_sloped_slab(b, "Soffit_E", (0.0, Z_RIDGE), (x_tip - 10, z_tip), y_ro0 + 6, y_ro1 - 6, 6.0, "DarkWood")

    # Ornate Gilded Brass Ridge Cap & Finial Spires (signature magic shop silhouette!)
    add_box(b, "RidgeCap", -10, 10, y_ro0, y_ro1, Z_RIDGE + 14, Z_RIDGE + 28, "Brass", bevel=0.5)
    for ry in range(0, 921, 56):
        add_box(b, f"Crest_{ry}", -2.5, 2.5, ry - 4, ry + 4, Z_RIDGE + 28, Z_RIDGE + 44, "Brass", bevel=0.25)
    for fy, tag_f in ((y_ro0 + 14, "N"), (y_ro1 - 14, "S")):
        b.lathe(f"Finial_{tag_f}", (0, fy, Z_RIDGE + 24), [
            (0, 9), (8, 5), (18, 10), (28, 4), (48, 3.2), (56, 7), (66, 2), (82, 0.0)
        ], mat="Brass", axis="Z", sides=12)

    # Carved Bargeboards along North & South gable overhangs
    for by, tag_b in ((y_ro0 + 6, "N"), (y_ro1 - 6, "S")):
        b.beam(f"BargeW_{tag_b}", (-x_tip - 4, by, z_tip + 2), (0, by, Z_RIDGE + 10), 12, 22, mat="ChapelTimber", wear=0.02)
        b.beam(f"BargeE_{tag_b}", (x_tip + 4, by, z_tip + 2), (0, by, Z_RIDGE + 10), 12, 22, mat="ChapelTimber", wear=0.02)

    # Exposed Interior Dark-Oak Scissor Trusses & Ridge Purlin (vaulted 2F luxury study ceiling!)
    b.beam("RidgePurlin", (0, Y_IN0, Z_RIDGE - 18), (0, Y_IN1, Z_RIDGE - 18), 16, 22, mat="DarkWood", wear=0.02)
    for sx in (-1, 1):
        b.beam(f"MidPurlin_{sx}", (sx * 220, Y_IN0, 828), (sx * 220, Y_IN1, 828), 14, 18, mat="DarkWood", wear=0.02)
    for ty in (190, 390, 590, 775):
        b.beam(f"TrussTie_{ty}", (-W_IN, ty, 700), (W_IN, ty, 700), 14, 18, mat="DarkWood", wear=0.02)
        b.beam(f"TrussKing_{ty}", (0, ty, 700), (0, ty, Z_RIDGE - 18), 14, 14, mat="DarkWood", wear=0.02)
        for sx in (-1, 1):
            b.beam(f"TrussRaf_{ty}_{sx}", (sx * W_IN, ty, 686), (0, ty, Z_RIDGE - 10), 14, 18, mat="DarkWood", wear=0.02)
            b.beam(f"TrussStrut_{ty}_{sx}", (0, ty, 755), (sx * 190, ty, 845), 11, 12, mat="DarkWood", wear=0.02)
            # Brass collar bracket at king-post junction
            add_box(b, f"TrussCollar_{ty}_{sx}", -12, 12, ty - 9, ty + 9, 694, 718, "Brass", bevel=0.2)

    # North Arched Entrance Portico Canopy (X=-132..+132, Y=-82..2, Z=304..376, corbel supported - zero blocking posts!)
    add_sloped_slab(b, "Portico_W", (-136, 316), (0, 378), -84, 4, 10.0, "Slate")
    add_sloped_slab(b, "Portico_E", (0, 378), (136, 316), -84, 4, 10.0, "Slate")
    add_gable_prism(b, "Portico_Gable", -80, -72, 126, 314, 374, "ChapelTimber")
    add_box(b, "Portico_Ridge", -6, 6, -86, 4, 382, 392, "Brass", bevel=0.3)
    for sx in (-1, 1):
        # Twin carved walnut & brass scroll corbels flanking doorway at X = +-118
        add_box(b, f"CorbelPost_{sx}", sx * 118 - 8, sx * 118 + 8, -14, 2, 232, 318, "ChapelTimber")
        add_box(b, f"CorbelArm_{sx}", sx * 118 - 8, sx * 118 + 8, -76, 2, 304, 318, "ChapelTimber")
        b.beam(f"CorbelBrace_{sx}", (sx * 118, -10, 240), (sx * 118, -68, 308), 11, 11, mat="ChapelTimber", wear=0.02)
        b.ring_torus(f"CorbelScroll_{sx}", (sx * 118, -32, 282), 14.0, 2.2, mat="Brass", axis="X", major_segs=18, minor_segs=8)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_repaired_stair(out_dir: Path):
    """Grand L-return walnut & brass staircase:
    Flight 1: X=286..414, Y=505..770, 10 steps (26.5 cm tread x 18.5 cm rise -> Z=185)
    Landing:  X=286..414, Y=770..894, Z=185
    Flight 2: X=286..16,  Y=770..894, 10 steps (27.0 cm tread x 18.5 cm rise -> Z=370)
    Includes enclosed under-stair cabinet & full 2F stairwell balustrade!
    """
    b = AssetBuilder("SM_MagicShop_Stair", seed=8104, ground_mud_cm=15.0)

    # Flight 1 (10 steps ascending +Y)
    f1_y0 = 505.0
    t1 = 26.5
    rise = 18.5
    for i in range(10):
        z_top = (i + 1) * rise
        z_bot = i * rise
        ya = f1_y0 + i * t1
        yb = ya + t1
        # Solid riser & base enclosure down to Z=0 (creates clean solid under-stair cabinet!)
        add_box(b, f"F1_Body_{i}", 286.0, 414.0, ya, yb, 0.0, z_top - 3.6, "DarkWood", bevel=0.15)
        # Overhanging bullnose walnut tread
        add_box(b, f"F1_Tread_{i}", 284.0, 415.0, ya - 2.5, yb + 0.5, z_top - 3.6, z_top, "OiledOak", bevel=0.35)
        # Plush crimson stair runner & brass stair rod
        add_box(b, f"F1_Runner_{i}", 314.0, 386.0, ya - 1.5, yb + 0.2, z_top - 0.1, z_top + 0.6, "VelvetCrimson", bevel=0.12)
        b.beam(f"F1_Rod_{i}", (310.0, yb - 0.6, z_top + 0.6), (390.0, yb - 0.6, z_top + 0.6), 1.4, 1.4, mat="Brass", wear=0.0)

    # Corner Landing (X=286..414, Y=770..894, Z=0..185 enclosed below)
    add_box(b, "Landing_Body", 286.0, 414.0, 770.0, 894.0, 0.0, 181.4, "DarkWood", bevel=0.2)
    add_box(b, "Landing_Top", 284.0, 415.0, 768.0, 895.0, 181.4, 185.0, "OiledOak", bevel=0.35)
    add_box(b, "Landing_Rug", 310.0, 390.0, 792.0, 872.0, 185.0, 185.6, "VelvetCrimson", bevel=0.15)

    # Under-stair paneled wainscoting cabinet trim facing -X (X=284..286, Y=555..885)
    for py, ph in ((615, 72), (710, 118), (825, 146)):
        add_box(b, f"UnderCabFrame_{py}", 283.5, 286.2, py - 34, py + 34, 14, ph, "OiledOak", bevel=0.25)
        b.rivet((283.0, py - 22, 14 + (ph - 14) * 0.5), axis="X", radius_cm=1.8, height_cm=1.6, mat="Brass")

    # Flight 2 (10 steps ascending -X from X=286 down to X=16, Y=770..894)
    f2_x0 = 286.0
    t2 = 27.0
    for i in range(10):
        z_top = 185.0 + (i + 1) * rise
        xa = f2_x0 - (i + 1) * t2
        xb = f2_x0 - i * t2
        # Stepped carriage stringer below step (solid 26 cm deep carriage, leaves clean headroom below!)
        z_under = max(165.0, z_top - 32.0)
        add_box(b, f"F2_Body_{i}", xa, xb, 770.0, 894.0, z_under, z_top - 3.6, "DarkWood", bevel=0.15)
        add_box(b, f"F2_Tread_{i}", xa - 0.5, xb + 2.5, 768.0, 895.0, z_top - 3.6, z_top, "OiledOak", bevel=0.35)
        add_box(b, f"F2_Runner_{i}", xa - 0.2, xb + 1.5, 796.0, 868.0, z_top - 0.1, z_top + 0.6, "VelvetCrimson", bevel=0.12)
        b.beam(f"F2_Rod_{i}", (xa + 0.6, 792.0, z_top + 0.6), (xa + 0.6, 872.0, z_top + 0.6), 1.4, 1.4, mat="Brass", wear=0.0)

    # Support column under Flight 2 inner corner (X=22, Y=774, Z=0..352)
    add_box(b, "StairSupportCol", 14, 30, 766, 782, 0.0, 352.0, "DarkWood", bevel=0.4)
    add_box(b, "StairSupportCap", 11, 33, 763, 785, 344.0, 354.0, "Brass", bevel=0.25)
    add_box(b, "StairSupportBase", 11, 33, 763, 785, 0.0, 14.0, "DarkWood", bevel=0.3)

    # Helper: turned walnut newel post with gilded brass orb finial
    def add_newel(label, x, y, z_base, h=102.0):
        add_box(b, f"{label}_Post", x - 5.5, x + 5.5, y - 5.5, y + 5.5, z_base, z_base + h, "DarkWood", bevel=0.45)
        add_box(b, f"{label}_Collar", x - 6.8, x + 6.8, y - 6.8, y + 6.8, z_base + h - 4, z_base + h + 2, "Brass", bevel=0.25)
        add_poly_sphere(b, f"{label}_Orb", (x, y, z_base + h + 7.5), 6.2, "Brass", rings=8, segs=14)

    # Stair handrails & balusters
    add_newel("Newel_F1Bot", 286, 505, 0.0, 102.0)
    add_newel("Newel_Land", 286, 770, 185.0, 100.0)
    add_newel("Newel_F2Top", 16, 770, 370.0, 96.0)

    # Flight 1 sloped handrail & brass balusters
    b.beam("Handrail_F1", (286, 505, 96), (286, 770, 279), 7.5, 6.0, mat="OiledOak", wear=0.01)
    for i in range(1, 10):
        by = 505 + i * t1
        bz = i * rise
        b.beam(f"BalF1_{i}", (286, by, bz), (286, by, bz + 90), 2.4, 2.4, mat="Brass", wear=0.0)

    # Flight 2 sloped handrail & brass balusters
    b.beam("Handrail_F2", (286, 770, 279), (16, 770, 464), 7.5, 6.0, mat="OiledOak", wear=0.01)
    for i in range(1, 10):
        bx = 286 - i * t2
        bz = 185.0 + i * rise
        b.beam(f"BalF2_{i}", (bx, 770, bz), (bx, 770, bz + 90), 2.4, 2.4, mat="Brass", wear=0.0)

    # 2F Stairwell Protective Balustrade around open L-well:
    # Segment A: North edge of stairwell X = 280..414, Y = 496
    # Segment B: West edge of Flight 1 well X = 280, Y = 496..764
    # Segment C: North edge of Flight 2 well X = 16..280, Y = 764 (connects to Newel_F2Top!)
    add_newel("Newel_2F_NW", 280, 496, Z_2F, 96.0)
    add_newel("Newel_2F_NE", 410, 496, Z_2F, 96.0)
    add_newel("Newel_2F_Mid", 280, 764, Z_2F, 96.0)

    def add_balustrade_seg(tag, p0, p1):
        v0, v1 = Vector(p0), Vector(p1)
        # Bottom walnut curb + top walnut rail + brass spindles every 18 cm
        b.beam(f"{tag}_Curb", (v0.x, v0.y, Z_2F + 4), (v1.x, v1.y, Z_2F + 4), 8.0, 8.0, mat="DarkWood", wear=0.0)
        b.beam(f"{tag}_Rail", (v0.x, v0.y, Z_2F + 93), (v1.x, v1.y, Z_2F + 93), 8.5, 6.5, mat="OiledOak", wear=0.0)
        dist = (v1 - v0).length
        n_sp = max(2, int(dist / 18.0))
        for k in range(1, n_sp):
            p = v0.lerp(v1, k / n_sp)
            b.beam(f"{tag}_Sp_{k}", (p.x, p.y, Z_2F + 8), (p.x, p.y, Z_2F + 90), 2.3, 2.3, mat="Brass", wear=0.0)

    add_balustrade_seg("Bal2F_N", (280, 496, 0), (410, 496, 0))
    add_balustrade_seg("Bal2F_W", (280, 496, 0), (280, 764, 0))
    add_balustrade_seg("Bal2F_S", (16, 764, 0), (280, 764, 0))

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_repaired_joinery(out_dir: Path):
    """Carved door architrave, window casings, storefront display bays, and arcane stained glass."""
    b = AssetBuilder("SM_MagicShop_Joinery", seed=8105, ground_mud_cm=20.0)

    # North Main Doorway Carved Stone/Walnut Surround (X=-85..85, Z=0..250) + Stained Glass Fanlight (Z=256..304)
    for sx in (-1, 1):
        add_box(b, f"DoorJamb_{sx}", sx * 85 - 5, sx * 85 + 5, -3, Y_IN0 + 3, 0, 256, "DarkWood", bevel=0.35)
        add_box(b, f"DoorTrim_{sx}", sx * 96 - 6, sx * 96 + 6, -6, 2, 0, 312, "Stone", bevel=0.45)
    add_box(b, "DoorLintel", -102, 102, -5, Y_IN0 + 4, 249, 258, "DarkWood", bevel=0.35)
    add_box(b, "DoorHeader", -106, 106, -7, 4, 304, 316, "Stone", bevel=0.45)
    # Transom stained glass panel + brass sun-ray muntins
    add_box(b, "DoorTransomGlass", -78, 78, 10, 14, 256, 304, "StainedGlass", bevel=0.1)
    for mx in (-38, 0, 38):
        add_box(b, f"DoorTransomBar_{mx}", mx - 2.2, mx + 2.2, 8, 16, 256, 304, "Brass", bevel=0.15)
    add_box(b, "DoorTransomMid", -78, 78, 8, 16, 278, 282, "Brass", bevel=0.15)

    # 1F North Twin Storefront Bay Windows (X in [-360,-170] and [170,360], Z in [78,285])
    for side, (x0, x1) in (("W", (-360, -170)), ("E", (170, 360))):
        xm = 0.5 * (x0 + x1)
        # Outer walnut casing + projecting exterior stone sill + interior velvet display shelf!
        add_box(b, f"BaySillExt_{side}", x0 - 10, x1 + 10, -10, Y_IN0 + 3, 72, 80, "Stone", bevel=0.45)
        add_box(b, f"BayHead_{side}", x0 - 10, x1 + 10, -6, Y_IN0 + 4, 283, 294, "DarkWood", bevel=0.35)
        for ex in (x0, x1):
            add_box(b, f"BayJamb_{side}_{ex}", ex - 5, ex + 5, -4, Y_IN0 + 3, 78, 285, "DarkWood", bevel=0.3)
        # Interior deep walnut & velvet display plinth (Y = 24..64, Z = 0..78)
        add_box(b, f"BayBox_{side}", x0 - 4, x1 + 4, Y_IN0, 62, 0, 76, "DarkWood", bevel=0.35)
        add_box(b, f"BayPad_{side}", x0, x1, Y_IN0 + 2, 60, 76, 78.5, "VelvetCrimson", bevel=0.2)
        # Lower clear leaded glass (Z = 80..226) + Upper stained glass transom (Z = 228..283)
        add_box(b, f"BayGlassLow_{side}", x0 + 4, x1 - 4, 11, 13.5, 80, 226, "ChapelGlass", bevel=0.05)
        add_box(b, f"BayGlassTop_{side}", x0 + 4, x1 - 4, 10.5, 14, 228, 283, "StainedGlass", bevel=0.05)
        add_box(b, f"BayTransomBar_{side}", x0, x1, 6, 18, 224, 231, "DarkWood", bevel=0.25)
        # Mullions (vertical brass-trimmed mullions dividing display window into 3 graceful bays)
        for frac in (0.333, 0.667):
            mx = x0 + (x1 - x0) * frac
            add_box(b, f"BayMul_{side}_{int(mx)}", mx - 2.5, mx + 2.5, 8, 16, 80, 283, "DarkWood", bevel=0.2)
            add_box(b, f"BayMulB_{side}_{int(mx)}", mx - 1.2, mx + 1.2, 6.5, 17.5, 80, 283, "Brass", bevel=0.12)
        add_box(b, f"BayCross_{side}", x0 + 4, x1 - 4, 9, 15, 152, 156, "Brass", bevel=0.12)

    # Fixed Arcane Lancet Windows: 2F North Center & 1F South Stairwell
    # 2F North Center (X=-56..56, Z=475..622)
    add_box(b, "N2C_Sill", -64, 64, -8, Y_IN0 + 4, 468, 476, "Stone", bevel=0.35)
    add_box(b, "N2C_Head", -64, 64, -6, Y_IN0 + 4, 620, 630, "DarkWood", bevel=0.35)
    for ex in (-56, 56):
        add_box(b, f"N2C_Jamb_{ex}", ex - 4, ex + 4, -4, Y_IN0 + 3, 475, 622, "DarkWood", bevel=0.25)
    add_box(b, "N2C_Glass", -52, 52, 10, 14, 476, 620, "StainedGlass", bevel=0.08)
    add_box(b, "N2C_MulV", -2, 2, 8, 16, 476, 620, "Brass", bevel=0.12)
    add_box(b, "N2C_MulH", -52, 52, 8, 16, 546, 550, "Brass", bevel=0.12)

    # 1F South Stairwell Lancet (X=305..395, Z=210..340)
    add_box(b, "S1L_Sill", 298, 402, Y_IN1 - 3, Y_BACK + 7, 203, 211, "Stone", bevel=0.35)
    add_box(b, "S1L_Head", 298, 402, Y_IN1 - 3, Y_BACK + 5, 338, 347, "DarkWood", bevel=0.35)
    for ex in (305, 395):
        add_box(b, f"S1L_Jamb_{ex}", ex - 4, ex + 4, Y_IN1 - 3, Y_BACK + 4, 210, 340, "DarkWood", bevel=0.25)
    add_box(b, "S1L_Glass", 309, 391, Y_IN1 + 10, Y_IN1 + 14, 211, 338, "StainedGlass", bevel=0.08)
    add_box(b, "S1L_MulV", 348, 352, Y_IN1 + 8, Y_IN1 + 16, 211, 338, "Brass", bevel=0.12)

    # Interactive Window Casings (surrounding the 6 148x162 openings without intruding into clear bore!)
    for name, wall, cu, zs, zh, w in INTERACTIVE_WINDOWS:
        u0, u1 = cu - w * 0.5, cu + w * 0.5
        if wall in ("N", "S"):
            y0, y1 = (-6, Y_IN0 + 4) if wall == "N" else (Y_IN1 - 4, Y_BACK + 6)
            add_box(b, f"WinSill_{name}", u0 - 8, u1 + 8, y0 - 4, y1 + 4, zs - 7, zs + 1, "Stone", bevel=0.35)
            add_box(b, f"WinHead_{name}", u0 - 8, u1 + 8, y0, y1, zh - 1, zh + 9, "DarkWood", bevel=0.35)
            add_box(b, f"WinJL_{name}", u0 - 6, u0 + 1, y0 + 2, y1 - 2, zs, zh, "DarkWood", bevel=0.25)
            add_box(b, f"WinJR_{name}", u1 - 1, u1 + 6, y0 + 2, y1 - 2, zs, zh, "DarkWood", bevel=0.25)
        else:
            x0, x1 = (-W_OUT - 6, -W_IN + 4) if wall == "W" else (W_IN - 4, W_OUT + 6)
            add_box(b, f"WinSill_{name}", x0 - 4, x1 + 4, u0 - 8, u1 + 8, zs - 7, zs + 1, "Stone", bevel=0.35)
            add_box(b, f"WinHead_{name}", x0, x1, u0 - 8, u1 + 8, zh - 1, zh + 9, "DarkWood", bevel=0.35)
            add_box(b, f"WinJL_{name}", x0 + 2, x1 - 2, u0 - 6, u0 + 1, zs, zh, "DarkWood", bevel=0.25)
            add_box(b, f"WinJR_{name}", x0 + 2, x1 - 2, u1 - 1, u1 + 6, zs, zh, "DarkWood", bevel=0.25)

    # North & South Attic Circular Stained Glass Rose Medallions (centered X=0, Z=825, R=44)
    for ry, tag_r in ((-3.5, "N"), (Y_BACK + 3.5, "S")):
        b.ring_torus(f"RoseRing_{tag_r}", (0, ry, 825), 44.0, 4.5, mat="Brass", axis="Y", major_segs=24, minor_segs=10)
        b.lathe(f"RoseGlass_{tag_r}", (0, ry, 825), [(-2.0, 41.0), (2.0, 41.0)], mat="StainedGlass", axis="Y", sides=20, cap_mat="StainedGlass")
        for ang in (0, 45, 90, 135):
            r = math.radians(ang)
            b.beam(f"RoseSpoke_{tag_r}_{ang}", (-40 * math.cos(r), ry, 825 - 40 * math.sin(r)),
                   (40 * math.cos(r), ry, 825 + 40 * math.sin(r)), 2.4, 3.2, mat="Brass", wear=0.0)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_door_leaf(out_dir: Path, side: str):
    """Interactive luxury Magic Shop double-door leaf matching AColdSteelDoubleDoor convention:
    Hinge pivot at (0, 0, 0).
    '_L' extends along +Y (0..+84.5 cm), '_R' extends along -Y (-84.5..0 cm), Z in [0, 248], X in [-2.9, +2.9].
    """
    assert side in ("L", "R")
    sgn = 1.0 if side == "L" else -1.0
    w = 84.5
    h = 248.0
    t = 5.8
    b = AssetBuilder(f"SM_MagicShop_DoorLeaf_{side}", seed=8110 + (0 if side == "L" else 1), ground_mud_cm=32.0)

    def ybox(lbl, y_a, y_b, x0, x1, z0, z1, mat, bev=0.25):
        lo, hi = sorted((sgn * y_a, sgn * y_b))
        return add_box(b, lbl, x0, x1, lo, hi, z0, z1, mat, bevel=bev)

    # Outer solid walnut stile & rail frame (leaves glazed peep-window at Z=154..220)
    ybox("StileHinge", 0.0, 14.0, -t * 0.5, t * 0.5, 0.0, h, "DarkWood")
    ybox("StileMeet", w - 14.0, w, -t * 0.5, t * 0.5, 0.0, h, "DarkWood")
    ybox("RailBot", 14.0, w - 14.0, -t * 0.5, t * 0.5, 0.0, 28.0, "DarkWood")
    ybox("RailMid", 14.0, w - 14.0, -t * 0.5, t * 0.5, 132.0, 154.0, "DarkWood")
    ybox("RailTop", 14.0, w - 14.0, -t * 0.5, t * 0.5, 220.0, h, "DarkWood")
    # Recessed lower carved panel
    ybox("LowPanel", 14.0, w - 14.0, -1.6, 1.6, 28.0, 132.0, "OiledOak", bev=0.2)
    # Brass diamond fillet trim on both faces of lower panel
    for fx in (-2.0, 2.0):
        ybox(f"TrimTop_{int(fx)}", 20.0, w - 20.0, fx - 0.5, fx + 0.5, 122.0, 125.0, "Brass", bev=0.1)
        ybox(f"TrimBot_{int(fx)}", 20.0, w - 20.0, fx - 0.5, fx + 0.5, 35.0, 38.0, "Brass", bev=0.1)
        ybox(f"TrimL_{int(fx)}", 20.0, 23.0, fx - 0.5, fx + 0.5, 35.0, 125.0, "Brass", bev=0.1)
        ybox(f"TrimR_{int(fx)}", w - 23.0, w - 20.0, fx - 0.5, fx + 0.5, 35.0, 125.0, "Brass", bev=0.1)

    # Upper leaded arcane glass window + brass filigree bars
    ybox("Glass", 14.0, w - 14.0, -0.9, 0.9, 154.0, 220.0, "StainedGlass", bev=0.05)
    ybox("GlassMulV", w * 0.5 - 1.2, w * 0.5 + 1.2, -1.6, 1.6, 154.0, 220.0, "Brass", bev=0.1)
    ybox("GlassMulH", 14.0, w - 14.0, -1.6, 1.6, 185.5, 188.5, "Brass", bev=0.1)

    # Forged brass strap hinges (3 elevations, both sides) + dual-sided brass ring pull!
    for hz in (32.0, 143.0, 230.0):
        ybox(f"StrapF_{int(hz)}", 0.5, 42.0, -t * 0.5 - 0.9, -t * 0.5 + 0.2, hz - 3.0, hz + 3.0, "Brass", bev=0.15)
        ybox(f"StrapB_{int(hz)}", 0.5, 42.0,  t * 0.5 - 0.2,  t * 0.5 + 0.9, hz - 3.0, hz + 3.0, "Brass", bev=0.15)
    for fx in (-1.0, 1.0):
        b.lathe(f"Escutcheon_{int(fx)}", (fx * (t * 0.5 + 0.5), sgn * (w - 11.0), 108.0),
                [(-0.5, 5.2), (0.8, 4.4), (1.2, 2.2)], mat="Brass", axis="X", sides=14)
        b.ring_torus(f"PullRing_{int(fx)}", (fx * (t * 0.5 + 3.2), sgn * (w - 11.0), 102.0),
                     5.0, 0.9, mat="Brass", axis="X", major_segs=18, minor_segs=8)

    b.add_collider((0.0, sgn * w * 0.5, h * 0.5), (t + 2.0, w, h))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


# ==============================================================================
# 2. LUXURY 1F & 2F FURNITURE + HERO ASTROLABE + CHANDELIER
# ==============================================================================

def build_bookcase(out_dir: Path):
    """Luxury 6-tier arched walnut & brass bookcase (185 x 54 x 286 cm, front facing -Y)."""
    b = AssetBuilder("SM_MagicShop_Bookcase", seed=8201, ground_mud_cm=10.0)
    hw, hd = 92.5, 27.0

    # Carved plinth base Z = 0..14 (exact bottom Z = 0.0!)
    add_box(b, "Plinth", -hw - 2, hw + 2, -hd - 2, hd, 0.0, 14.0, "DarkWood", bevel=0.45)
    add_box(b, "PlinthBrass", -hw - 2.3, hw + 2.3, -hd - 2.3, hd, 12.0, 14.0, "Brass", bevel=0.15)
    # Side walls & fluted front pilasters (X in [-92.5,-85.5] and [+85.5,+92.5])
    for sx in (-1, 1):
        x0, x1 = (sx * hw - 7.0, sx * hw) if sx > 0 else (sx * hw, sx * hw + 7.0)
        add_box(b, f"Side_{sx}", x0, x1, -hd, hd, 14.0, 268.0, "DarkWood", bevel=0.35)
        # Fluted vertical brass inlay strip on front pilaster
        px = sx * (hw - 3.5)
        add_box(b, f"PilBrass_{sx}", px - 1.2, px + 1.2, -hd - 0.8, -hd + 0.5, 20.0, 260.0, "Brass", bevel=0.12)
    # Central divider column (thin 4 cm vertical mullion X=-2..+2 for structural elegance; books split left/right bays!)
    add_box(b, "CenterDivider", -2.2, 2.2, -hd + 3.0, hd - 4.0, 14.0, 266.0, "DarkWood", bevel=0.25)
    add_box(b, "CenterBrass", -0.9, 0.9, -hd + 2.2, -hd + 3.4, 20.0, 260.0, "Brass", bevel=0.1)
    # Solid recessed walnut back panel (Y = +22..+27)
    add_box(b, "BackPanel", -hw + 5, hw - 5, hd - 5.0, hd, 14.0, 268.0, "OiledOak", bevel=0.2)

    # 6 shelves with exact top heights in BOOKCASE_SHELF_TOPS = [14, 56, 98, 140, 182, 224]
    for i, z_top in enumerate(BOOKCASE_SHELF_TOPS):
        if i == 0:
            # Bottom shelf deck flush with plinth top Z = 14.0
            add_box(b, "Shelf_0", -hw + 6.5, hw - 6.5, -hd + 1.0, hd - 4.5, 10.5, z_top, "OiledOak", bevel=0.2)
        else:
            add_box(b, f"Shelf_{i}", -hw + 6.5, hw - 6.5, -hd + 1.5, hd - 4.5, z_top - 3.2, z_top, "OiledOak", bevel=0.25)
            add_box(b, f"ShelfLip_{i}", -hw + 7.0, hw - 7.0, -hd + 0.8, -hd + 2.0, z_top - 2.6, z_top - 0.4, "Brass", bevel=0.12)

    # Molded top cornice & arched pediment crown (Z = 266..286)
    add_box(b, "TopDeck", -hw - 3, hw + 3, -hd - 4, hd + 1, 266.0, 275.0, "DarkWood", bevel=0.45)
    add_box(b, "CorniceBrass", -hw - 3.5, hw + 3.5, -hd - 4.5, hd + 1, 273.0, 276.0, "Brass", bevel=0.18)
    add_box(b, "Pediment", -56.0, 56.0, -hd - 2.5, hd - 6.0, 275.0, 286.0, "DarkWood", bevel=0.5)
    # Central gilded arcane medallion on pediment
    b.ring_torus("PedimentRing", (0, -hd - 2.8, 280.5), 6.2, 1.2, mat="Brass", axis="Y", major_segs=18, minor_segs=8)

    b.add_collider((0.0, 0.0, 143.0), (186.0, 56.0, 286.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.24))


def build_staff_rack(out_dir: Path):
    """Luxury 6-slot vertical walnut, brass & crimson-velvet staff rack (170 x 56 x 216 cm, front facing -Y).
    Exact staff butt pad top Z = 14.0 cm; 6 brass toe-cups & upper notched cradles at STAFF_RACK_SLOT_XS.
    """
    b = AssetBuilder("SM_MagicShop_StaffRack", seed=8202, ground_mud_cm=10.0)
    hw, hd = 85.0, 28.0

    # Stepped carved walnut base plinth (Z = 0..12.5) + plush crimson velvet pad (Z = 12.5..14.0)
    add_box(b, "BasePlinth", -hw - 2, hw + 2, -hd - 2, hd, 0.0, 12.5, "DarkWood", bevel=0.45)
    add_box(b, "BaseBrassTrim", -hw - 2.4, hw + 2.4, -hd - 2.4, hd, 10.5, 12.8, "Brass", bevel=0.15)
    add_box(b, "VelvetPad", -hw + 7, hw - 7, -hd + 5, hd - 8, 12.5, STAFF_RACK_PAD_Z, "VelvetCrimson", bevel=0.25)

    # Fluted end columns (X = +-80) & carved gallery backboard framed in crimson velvet (Y = 18..25)
    for sx in (-1, 1):
        cx = sx * (hw - 5.0)
        add_box(b, f"Col_{sx}", cx - 5.0, cx + 5.0, -hd + 6, hd, 12.5, 200.0, "DarkWood", bevel=0.4)
        add_box(b, f"ColBase_{sx}", cx - 6.5, cx + 6.5, -hd + 4.5, hd + 0.5, 12.5, 26.0, "Brass", bevel=0.2)
        add_box(b, f"ColCap_{sx}", cx - 6.5, cx + 6.5, -hd + 4.5, hd + 0.5, 192.0, 200.0, "Brass", bevel=0.2)
    add_box(b, "BackFrame", -hw + 5, hw - 5, 21.0, 26.5, 12.5, 200.0, "DarkWood", bevel=0.25)
    add_box(b, "BackVelvet", -hw + 11, hw - 11, 18.0, 21.5, 14.0, 196.0, "VelvetCrimson", bevel=0.18)

    # Top arched canopy cornice (Z = 200..216 -> clears 174 cm tall standing staffs by 26 cm!)
    add_box(b, "TopBeam", -hw - 3, hw + 3, -hd + 2, hd + 1, 200.0, 210.0, "DarkWood", bevel=0.45)
    add_box(b, "TopBrass", -hw - 3.4, hw + 3.4, -hd + 1.5, hd + 1, 208.5, 211.0, "Brass", bevel=0.15)
    add_box(b, "TopCrest", -42.0, 42.0, -hd + 6, hd - 4, 210.0, 216.0, "DarkWood", bevel=0.4)
    b.ring_torus("CrestEmblem", (0, -hd + 5.5, 213.0), 4.8, 1.0, mat="Brass", axis="Y", major_segs=16, minor_segs=8)

    # Upper horizontal walnut cradle bar at Z = 138..144, Y = +8..+18 (safely behind staff shafts at Y = 0!)
    add_box(b, "CradleBar", -hw + 8, hw - 8, 8.0, 18.5, 137.0, 144.0, "DarkWood", bevel=0.3)
    add_box(b, "CradleBrass", -hw + 8, hw - 8, 7.2, 8.6, 139.0, 142.0, "Brass", bevel=0.12)

    # 6 brass toe-cups (on velvet pad Z = 14..16.5) & 6 open brass U-cradle prongs flanking each shaft at Y = 0!
    for i, sx in enumerate(STAFF_RACK_SLOT_XS):
        # Brass toe-cup ring (inner radius 4.2 cm -> 3.4 cm staff butt nests inside cleanly!)
        b.ring_torus(f"ToeRing_{i}", (sx, 0.0, STAFF_RACK_PAD_Z + 1.2), 5.0, 1.0, mat="Brass", axis="Z", major_segs=16, minor_segs=8)
        # Upper brass U-cradle arms reaching forward to Y = -4.5 at X = sx +- 4.4 (clear 8.8 cm gap for 6.8 cm shaft!)
        for side_arm in (-1, 1):
            ax = sx + side_arm * 4.6
            add_box(b, f"CradleArm_{i}_{side_arm}", ax - 0.9, ax + 0.9, -4.5, 8.5, 139.2, 141.8, "Brass", bevel=0.15)

    b.add_collider((0.0, 0.0, 108.0), (172.0, 56.0, 216.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.24))


def build_octagon_stand(out_dir: Path):
    """Masterwork 4-slot octagonal staff display carousel (diameter 112 cm, height 210 cm)."""
    b = AssetBuilder("SM_MagicShop_OctagonStand", seed=8203, ground_mud_cm=10.0)

    # Stepped octagonal walnut & brass plinth (Z = 0..22.0 exact top!)
    b.lathe("PlinthBase", (0, 0, 0), [(0, 58), (8, 56), (10, 51), (20, 49), (20.5, 49)], mat="DarkWood", axis="Z", sides=8)
    b.lathe("PlinthTrim", (0, 0, 18.5), [(0, 50.5), (2.2, 50.5)], mat="Brass", axis="Z", sides=8)
    b.lathe("VelvetTop", (0, 0, 20.0), [(0, 47.0), (2.0, 46.5)], mat="VelvetCrimson", axis="Z", sides=8, cap_mat="VelvetCrimson")

    # Central turned walnut & brass column (Z = 22..196) + brass orb finial
    b.lathe("CenterCol", (0, 0, 22.0), [
        (0, 16), (8, 12), (16, 14), (24, 9.5), (120, 8.5), (132, 12.5), (144, 8.0), (168, 11.0), (174, 6.0)
    ], mat="DarkWood", axis="Z", sides=16)
    b.lathe("ColRingLow", (0, 0, 46.0), [(0, 10.8), (4, 10.8)], mat="Brass", axis="Z", sides=16)
    b.lathe("ColRingMid", (0, 0, 146.0), [(0, 13.8), (6, 13.8)], mat="Brass", axis="Z", sides=16)
    add_poly_sphere(b, "TopOrb", (0, 0, 202.0), 8.5, "CrystalGlow", rings=10, segs=16)
    b.ring_torus("TopHalo", (0, 0, 202.0), 13.5, 1.3, mat="Brass", axis="Y", rot_deg=(20, 0, 0), major_segs=20, minor_segs=8)

    # 4 radial brass cradle arms & toe-cups at 45, 135, 225, 315 deg, radius = OCTAGON_STAND_RADIUS (32 cm)
    for k in range(4):
        ang = math.radians(45 + k * 90)
        ca, sa = math.cos(ang), math.sin(ang)
        sx, sy = OCTAGON_STAND_RADIUS * ca, OCTAGON_STAND_RADIUS * sa
        b.ring_torus(f"OctToe_{k}", (sx, sy, OCTAGON_STAND_PAD_Z + 1.2), 5.0, 1.0, mat="Brass", axis="Z", major_segs=16, minor_segs=8)
        # Radial arm from column (r=12) out to r=26 at Z=150, terminating in brass fork flanking shaft!
        b.beam(f"OctArm_{k}", (11 * ca, 11 * sa, 150.0), (26.5 * ca, 26.5 * sa, 150.0), 3.0, 3.0, mat="Brass", wear=0.0)
        tx, ty = -sa, ca  # tangent vector
        for s_f in (-1, 1):
            p0 = (26 * ca + s_f * 4.5 * tx, 26 * sa + s_f * 4.5 * ty, 150.0)
            p1 = (35.5 * ca + s_f * 4.5 * tx, 35.5 * sa + s_f * 4.5 * ty, 150.0)
            b.beam(f"OctFork_{k}_{s_f}", p0, p1, 1.6, 2.2, mat="Brass", wear=0.0)

    b.add_collider((0.0, 0.0, 105.0), (112.0, 112.0, 210.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_counter(out_dir: Path):
    """Luxury 248 x 80 x 104 cm arcane sales counter with recessed illuminated crystal display vitrine."""
    b = AssetBuilder("SM_MagicShop_Counter", seed=8204, ground_mud_cm=10.0)
    hw, hd = 124.0, 40.0

    # Base plinth Z = 0..10
    add_box(b, "Base", -hw - 2, hw + 2, -hd - 2, hd + 2, 0.0, 10.0, "DarkWood", bevel=0.4)
    # Main body Z = 10..76 (solid front & ends, clerk side open shelving recess)
    add_box(b, "FrontWall", -hw, hw, -hd, -hd + 10, 10.0, 96.0, "DarkWood", bevel=0.35)
    add_box(b, "SideL", -hw, -hw + 12, -hd, hd, 10.0, 96.0, "DarkWood", bevel=0.35)
    add_box(b, "SideR", hw - 12, hw, -hd, hd, 10.0, 96.0, "DarkWood", bevel=0.35)
    add_box(b, "ClerkShelfLow", -hw + 10, hw - 10, -hd + 8, hd - 4, 10.0, 14.0, "OiledOak", bevel=0.2)
    add_box(b, "ClerkShelfMid", -hw + 10, hw - 10, -hd + 8, hd - 4, 44.0, 47.5, "OiledOak", bevel=0.2)
    # Upper deck wings (X in [-124,-74] and [+74,+124], Z=76..98) framing central recessed vitrine!
    add_box(b, "WingL", -hw, -74, -hd, hd, 74.0, 98.0, "DarkWood", bevel=0.3)
    add_box(b, "WingR", 74, hw, -hd, hd, 74.0, 98.0, "DarkWood", bevel=0.3)
    # Recessed Vitrine floor (velvet lined at Z=78) & glass top flush with counter top Z=103!
    add_box(b, "VitrineBase", -74, 74, -hd + 8, hd, 72.0, 77.5, "DarkWood", bevel=0.2)
    add_box(b, "VitrineVelvet", -72, 72, -hd + 10, hd - 6, 77.5, 79.5, "VelvetCrimson", bevel=0.15)
    # Top overhanging counter slabs around vitrine + beveled glass vitrine lid!
    add_box(b, "TopWingL", -hw - 3, -72, -hd - 4, hd + 3, 98.0, 104.0, "OiledOak", bevel=0.45)
    add_box(b, "TopWingR", 72, hw + 3, -hd - 4, hd + 3, 98.0, 104.0, "OiledOak", bevel=0.45)
    add_box(b, "TopFrontLip", -72, 72, -hd - 4, -hd + 10, 98.0, 104.0, "OiledOak", bevel=0.35)
    add_box(b, "TopBackLip", -72, 72, hd - 8, hd + 3, 98.0, 104.0, "OiledOak", bevel=0.35)
    add_box(b, "VitrineGlass", -72, 72, -hd + 10, hd - 8, 101.0, 103.2, "ChapelGlass", bevel=0.12)
    add_box(b, "VitrineBrassFrame", -74, 74, -hd + 8, -hd + 10.5, 101.5, 104.2, "Brass", bevel=0.12)

    # Decorative front molded panels & brass corner pilasters
    for px in (-118, -42, 42, 118):
        add_box(b, f"FrontPil_{px}", px - 4.5, px + 4.5, -hd - 2.0, -hd + 0.5, 10.0, 97.0, "DarkWood", bevel=0.3)
        add_box(b, f"FrontCap_{px}", px - 5.5, px + 5.5, -hd - 2.6, -hd + 0.5, 92.0, 97.5, "Brass", bevel=0.15)
    for gx in (-80, 0, 80):
        add_box(b, f"FrontFrame_{gx}", gx - 30, gx + 30, -hd - 1.4, -hd + 0.2, 22.0, 84.0, "OiledOak", bevel=0.25)
        b.ring_torus(f"FrontCrest_{gx}", (gx, -hd - 1.8, 53.0), 11.0, 1.3, mat="Brass", axis="Y", major_segs=18, minor_segs=8)

    # 3 glowing arcane crystal specimens + brass tray inside vitrine (seated cleanly on velvet Z=79.5!)
    for cx, h_c, r_c in ((-44, 15, 5.5), (0, 18, 7.0), (44, 14, 5.2)):
        b.lathe(f"CryBase_{cx}", (cx, -6, 79.5), [(0, r_c + 2.5), (2.2, r_c + 1.5)], mat="Brass", axis="Z", sides=8)
        b.lathe(f"CryGem_{cx}", (cx, -6, 81.7), [(0, r_c * 0.65), (h_c * 0.45, r_c), (h_c, 0.0)], mat="CrystalGlow", axis="Z", sides=6)

    b.add_collider((0.0, 0.0, 52.0), (252.0, 84.0, 104.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_lectern(out_dir: Path):
    """Carved walnut & brass angled grimoire reading lectern (66 x 54 x 116 cm)."""
    b = AssetBuilder("SM_MagicShop_Lectern", seed=8205, ground_mud_cm=8.0)
    b.lathe("Base", (0, 0, 0), [(0, 26), (5, 24), (9, 17), (14, 14)], mat="DarkWood", axis="Z", sides=6)
    b.lathe("Pedestal", (0, 0, 14), [(0, 10), (10, 7), (46, 6.2), (62, 9.5), (76, 6.8), (86, 11.5)], mat="DarkWood", axis="Z", sides=12)
    b.lathe("PedBrass", (0, 0, 74), [(0, 10.6), (4.5, 10.6)], mat="Brass", axis="Z", sides=14)
    # Angled reading desk board (tilted 20 deg toward -Y viewer)
    b.block("DeskBoard", (0, 0, 106.0), (66.0, 48.0, 3.6), mat="OiledOak", rot_deg=(20, 0, 0), bevel_cm=0.4)
    b.block("DeskVelvet", (0, 0, 107.6), (58.0, 40.0, 1.0), mat="VelvetCrimson", rot_deg=(20, 0, 0), bevel_cm=0.15)
    b.block("BookStop", (0, -21.0, 100.5), (62.0, 2.8, 4.2), mat="Brass", rot_deg=(20, 0, 0), bevel_cm=0.2)
    b.add_collider((0.0, 0.0, 58.0), (66.0, 52.0, 116.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_credenza(out_dir: Path):
    """Ornate walnut & brass 3-bay sideboard cabinet (168 x 52 x 92 cm, front facing -Y, top Z = 92.0)."""
    b = AssetBuilder("SM_MagicShop_Credenza", seed=8206, ground_mud_cm=8.0)
    hw, hd = 84.0, 26.0
    add_box(b, "Plinth", -hw - 1.5, hw + 1.5, -hd - 1.5, hd, 0.0, 9.0, "DarkWood", bevel=0.35)
    add_box(b, "Body", -hw, hw, -hd, hd, 9.0, 86.0, "DarkWood", bevel=0.35)
    add_box(b, "TopSlab", -hw - 3, hw + 3, -hd - 3, hd + 1, 86.0, 92.0, "OiledOak", bevel=0.45)
    add_box(b, "TopBrass", -hw - 3.3, hw + 3.3, -hd - 3.3, hd + 1, 85.2, 87.0, "Brass", bevel=0.12)
    for dx in (-52, 0, 52):
        add_box(b, f"Door_{dx}", dx - 22, dx + 22, -hd - 1.6, -hd + 0.4, 14.0, 80.0, "OiledOak", bevel=0.28)
        b.ring_torus(f"Pull_{dx}", (dx, -hd - 2.6, 48.0), 3.4, 0.7, mat="Brass", axis="Y", major_segs=14, minor_segs=6)
    b.add_collider((0.0, 0.0, 46.0), (172.0, 56.0, 92.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_exec_desk(out_dir: Path):
    """2F Archmage double-pedestal luxury executive desk (220 x 104 x 78 cm, top strictly Z = 78.0!).
    Visitor side = -Y, Archmage chair knee-well opens toward +Y!
    """
    b = AssetBuilder("SM_MagicShop_ExecDesk", seed=8207, ground_mud_cm=8.0)
    hw, hd = 110.0, 52.0

    # Left & Right carved drawer pedestals (X in [-106,-44] and [+44,+106], Z=0..72)
    for side, (x0, x1) in (("L", (-106, -44)), ("R", (44, 106))):
        add_box(b, f"PedBase_{side}", x0 - 2, x1 + 2, -hd + 2, hd - 2, 0.0, 8.0, "DarkWood", bevel=0.4)
        add_box(b, f"PedBody_{side}", x0, x1, -hd + 4, hd - 4, 8.0, 72.0, "DarkWood", bevel=0.35)
        # 3 drawer fronts facing +Y (chair side) with brass handles
        for di, (z0, z1) in enumerate(((12, 30), (32, 50), (52, 68))):
            add_box(b, f"Drawer_{side}_{di}", x0 + 5, x1 - 5, hd - 4.5, hd - 2.5, z0, z1, "OiledOak", bevel=0.22)
            b.beam(f"Handle_{side}_{di}", (0.5 * (x0 + x1) - 8, hd - 1.5, 0.5 * (z0 + z1)),
                   (0.5 * (x0 + x1) + 8, hd - 1.5, 0.5 * (z0 + z1)), 1.5, 1.5, mat="Brass", wear=0.0)
        # Decorative molded panel on visitor side (-Y)
        add_box(b, f"VisPanel_{side}", x0 + 6, x1 - 6, -hd + 2.5, -hd + 4.5, 14, 66, "OiledOak", bevel=0.25)

    # Recessed front modesty panel across knee-well (X=-44..44, Y=-hd+4..-hd+10) + center drawer
    add_box(b, "Modesty", -44, 44, -hd + 4, -hd + 10, 12.0, 72.0, "DarkWood", bevel=0.3)
    add_box(b, "ModestyPanel", -36, 36, -hd + 2.5, -hd + 4.5, 18.0, 66.0, "OiledOak", bevel=0.25)
    b.ring_torus("ModestyCrest", (0, -hd + 2.0, 42.0), 12.0, 1.3, mat="Brass", axis="Y", major_segs=18, minor_segs=8)
    add_box(b, "CenterDrawer", -44, 44, -hd + 10, hd - 4, 58.0, 72.0, "DarkWood", bevel=0.25)
    b.beam("CenterHandle", (-8, hd - 2.5, 65.0), (8, hd - 2.5, 65.0), 1.5, 1.5, mat="Brass", wear=0.0)

    # Molded overhanging walnut desk top (Z = 72..78.0) + inlaid green tooled-leather writing blotter!
    add_box(b, "DeskTop", -hw, hw, -hd, hd, 72.0, 77.6, "DarkWood", bevel=0.55)
    add_box(b, "DeskBrassEdge", -hw - 0.5, hw + 0.5, -hd - 0.5, hd + 0.5, 73.8, 75.6, "Brass", bevel=0.14)
    add_box(b, "LeatherBlotter", -hw + 12, hw - 12, -hd + 10, hd - 10, 77.3, 78.0, "LeatherGreen", bevel=0.18)

    b.add_collider((0.0, 0.0, 39.0), (220.0, 104.0, 78.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.24))


def build_archmage_chair(out_dir: Path):
    """High-back luxury tufted crimson-velvet & carved walnut Archmage throne armchair (78 x 76 x 136 cm, facing -Y)."""
    b = AssetBuilder("SM_MagicShop_ArchmageChair", seed=8208, ground_mud_cm=6.0)

    # 4 turned walnut legs with brass ferrule feet (Z = 0..42)
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = sx * 31.0, sy * 29.0
            b.lathe(f"Leg_{sx}_{sy}", (lx, ly, 0.0), [
                (0, 2.2), (4, 3.0), (14, 2.5), (26, 4.0), (36, 3.2), (43, 4.2)
            ], mat="DarkWood", axis="Z", sides=10)
            b.lathe(f"Foot_{sx}_{sy}", (lx, ly, 0.0), [(0, 2.5), (4.5, 3.2)], mat="Brass", axis="Z", sides=10)

    # Seat apron & plush crimson seat cushion (Z = 40..51)
    add_box(b, "SeatFrame", -35, 35, -33, 33, 39.0, 45.0, "DarkWood", bevel=0.45)
    add_box(b, "SeatCushion", -32, 32, -31, 29, 44.0, 52.5, "VelvetCrimson", bevel=1.8)

    # Carved armrests (X = +-34, Z = 45..69) with padded velvet tops
    for sx in (-1, 1):
        add_box(b, f"ArmPost_{sx}", sx * 33 - 3, sx * 33 + 3, -28, -22, 44.0, 67.0, "DarkWood", bevel=0.35)
        add_box(b, f"ArmRail_{sx}", sx * 33 - 4, sx * 33 + 4, -30, 31, 65.0, 70.5, "DarkWood", bevel=0.5)
        add_box(b, f"ArmPad_{sx}", sx * 33 - 3.5, sx * 33 + 3.5, -24, 22, 70.0, 73.0, "VelvetCrimson", bevel=0.7)

    # Tall carved walnut & winged crimson-velvet high back (Y = 25..36, Z = 45..132)
    for sx in (-1, 1):
        add_box(b, f"BackPost_{sx}", sx * 33 - 4, sx * 33 + 4, 26.0, 35.0, 44.0, 128.0, "DarkWood", bevel=0.4)
        # Side cheek wings framing head
        add_box(b, f"Wing_{sx}", sx * 33 - 3.5, sx * 33 + 3.5, 14.0, 28.0, 70.0, 122.0, "VelvetCrimson", bevel=0.9)
    add_box(b, "BackPanelWood", -34, 34, 31.0, 36.0, 46.0, 126.0, "DarkWood", bevel=0.4)
    add_box(b, "BackCushion", -30, 30, 23.0, 32.0, 50.0, 124.0, "VelvetCrimson", bevel=1.6)
    add_box(b, "BackCrest", -36, 36, 27.0, 36.5, 124.0, 132.0, "DarkWood", bevel=0.6)
    b.ring_torus("ChairFinial", (0, 31.5, 133.5), 5.5, 1.2, mat="Brass", axis="Y", major_segs=18, minor_segs=8)

    b.add_collider((0.0, 0.0, 68.0), (78.0, 74.0, 136.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_guest_chair(out_dir: Path):
    """Refined carved walnut & crimson-velvet parlor armchair (66 x 64 x 98 cm, facing -Y)."""
    b = AssetBuilder("SM_MagicShop_GuestChair", seed=8209, ground_mud_cm=6.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.lathe(f"Leg_{sx}_{sy}", (sx * 26.0, sy * 24.0, 0.0), [
                (0, 2.0), (14, 2.4), (32, 3.4), (42, 3.8)
            ], mat="DarkWood", axis="Z", sides=10)
    add_box(b, "SeatFrame", -29, 29, -27, 27, 38.0, 44.0, "DarkWood", bevel=0.4)
    add_box(b, "SeatCush", -26, 26, -25, 24, 43.0, 49.5, "VelvetCrimson", bevel=1.5)
    for sx in (-1, 1):
        add_box(b, f"ArmP_{sx}", sx * 28 - 2.5, sx * 28 + 2.5, -22, -17, 43.0, 64.0, "DarkWood", bevel=0.3)
        add_box(b, f"ArmR_{sx}", sx * 28 - 3.2, sx * 28 + 3.2, -24, 26, 62.0, 66.5, "DarkWood", bevel=0.4)
        add_box(b, f"BackP_{sx}", sx * 28 - 3, sx * 28 + 3, 21.0, 28.0, 43.0, 96.0, "DarkWood", bevel=0.35)
    add_box(b, "BackRailTop", -29, 29, 21.0, 28.5, 91.0, 98.0, "DarkWood", bevel=0.5)
    add_box(b, "BackCush", -24, 24, 18.5, 25.5, 50.0, 91.0, "VelvetCrimson", bevel=1.3)
    b.add_collider((0.0, 0.0, 49.0), (66.0, 62.0, 98.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_chaise(out_dir: Path):
    """Luxury rolled-arm crimson-velvet window reading bench/chaise (142 x 68 x 74 cm)."""
    b = AssetBuilder("SM_MagicShop_Chaise", seed=8210, ground_mud_cm=6.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.lathe(f"Leg_{sx}_{sy}", (sx * 62.0, sy * 27.0, 0.0), [
                (0, 2.2), (10, 3.0), (24, 4.2), (34, 4.5)
            ], mat="DarkWood", axis="Z", sides=10)
    add_box(b, "BaseFrame", -68, 68, -32, 32, 32.0, 40.0, "DarkWood", bevel=0.45)
    add_box(b, "SeatCush", -64, 64, -30, 30, 39.0, 50.0, "VelvetCrimson", bevel=2.0)
    # Rolled bolsters on both ends + low carved backrest along +Y
    for sx in (-1, 1):
        b.lathe(f"RollArm_{sx}", (sx * 62.0, 0.0, 58.0), [(-30, 9.5), (30, 9.5)], mat="VelvetCrimson", axis="Y", sides=14)
        add_box(b, f"ArmEnd_{sx}", sx * 66 - 3, sx * 66 + 3, -31, 31, 38.0, 62.0, "DarkWood", bevel=0.4)
    add_box(b, "BackRest", -64, 64, 23.0, 31.0, 48.0, 74.0, "VelvetCrimson", bevel=1.5)
    add_box(b, "BackTopWood", -66, 66, 26.0, 32.5, 71.0, 75.0, "DarkWood", bevel=0.4)
    b.add_collider((0.0, 0.0, 37.5), (142.0, 68.0, 75.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_round_table(out_dir: Path):
    """Carved pedestal walnut parlor round table (diameter 76 cm, exact top Z = 66.0 cm)."""
    b = AssetBuilder("SM_MagicShop_RoundTable", seed=8211, ground_mud_cm=6.0)
    b.lathe("Pedestal", (0, 0, 0.0), [
        (0, 24), (4, 22), (8, 12), (16, 7.5), (34, 10.5), (52, 6.8), (61, 15.0)
    ], mat="DarkWood", axis="Z", sides=16)
    b.lathe("TableTop", (0, 0, 61.0), [(0, 36.5), (1.5, 38.0), (5.0, 38.0)], mat="OiledOak", axis="Z", sides=24, cap_mat="OiledOak")
    b.ring_torus("BrassRim", (0, 0, 63.5), 38.2, 0.9, mat="Brass", axis="Z", major_segs=24, minor_segs=8)
    b.add_collider((0.0, 0.0, 33.0), (78.0, 78.0, 66.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_astrolabe(out_dir: Path):
    """HERO 2F CENTERPIECE: Grand Brass & Crystal Celestial Armillary Sphere / Astrolabe (122 x 122 x 222 cm)."""
    b = AssetBuilder("SM_MagicShop_Astrolabe", seed=8212, ground_mud_cm=8.0)

    # Stepped octagonal dressed-stone & dark walnut observatory plinth (Z = 0..76)
    b.lathe("PlinthStone", (0, 0, 0.0), [(0, 56), (12, 54), (16, 46), (22, 44)], mat="Stone", axis="Z", sides=8)
    b.lathe("PlinthWalnut", (0, 0, 22.0), [(0, 43), (44, 39), (48, 44), (54, 44)], mat="DarkWood", axis="Z", sides=8)
    b.lathe("CompassPlaque", (0, 0, 74.0), [(0, 41), (2.5, 40)], mat="Brass", axis="Z", sides=16)

    # 4 scrolled forged-brass cradle legs supporting the outer horizontal Horizon Ring (Z = 76..148)
    cz = 148.0
    for k in range(4):
        ang = math.radians(k * 90 + 45)
        ca, sa = math.cos(ang), math.sin(ang)
        pts = [
            (28 * ca, 28 * sa, 76.0),
            (46 * ca, 46 * sa, 96.0),
            (58 * ca, 58 * sa, 122.0),
            (58 * ca, 58 * sa, cz),
        ]
        b.sweep_section(f"CradleLeg_{k}", pts, [(-2.2, -2.2), (2.2, -2.2), (2.2, 2.2), (-2.2, 2.2)], mat="Brass")
        b.beam(f"CradleStrut_{k}", (14 * ca, 14 * sa, 76.0), (42 * ca, 42 * sa, 108.0), 2.4, 2.4, mat="Brass", wear=0.0)

    # Central brass pivot column rising to bottom of meridian ring
    b.lathe("SupportPin", (0, 0, 76.0), [(0, 11), (10, 7), (18, 9), (24, 4.5)], mat="Brass", axis="Z", sides=14)

    # Outer engraved flat Horizon Ring (R = 58 cm at Z = 148)
    b.ring_torus("HorizonRing", (0, 0, cz), 58.0, 2.8, mat="Brass", axis="Z", major_segs=32, minor_segs=10)

    # 4 nested concentric brass armillary rings centered at (0, 0, 148)
    b.ring_torus("MeridianRing", (0, 0, cz), 53.5, 2.4, mat="Brass", axis="Y", rot_deg=(0, 0, 18), major_segs=32, minor_segs=10)
    b.ring_torus("ColureRing",   (0, 0, cz), 49.0, 2.0, mat="Brass", axis="X", rot_deg=(0, 0, 18), major_segs=30, minor_segs=10)
    # Tilted Zodiac Ecliptic wide band (23.5 deg axial tilt!)
    b.ring_torus("EclipticBand", (0, 0, cz), 44.5, 3.2, mat="Brass", axis="Z", rot_deg=(23.5, 0, 18), major_segs=32, minor_segs=10)
    b.ring_torus("EquatorRing",  (0, 0, cz), 38.5, 1.8, mat="Steel", axis="Z", rot_deg=(-23.5, 0, 18), major_segs=28, minor_segs=8)
    b.ring_torus("InnerTropic",  (0, 0, cz), 31.0, 1.4, mat="Brass", axis="Y", rot_deg=(23.5, 35, 18), major_segs=24, minor_segs=8)

    # Tilted celestial polar axis shaft with spearhead & tail finials!
    tilt_m = Euler((math.radians(23.5), 0.0, math.radians(18.0)), "XYZ").to_matrix()
    p_lo = Vector((0, 0, cz)) + tilt_m @ Vector((0, 0, -64.0))
    p_hi = Vector((0, 0, cz)) + tilt_m @ Vector((0, 0, 74.0))
    b.beam("PolarAxis", tuple(p_lo), tuple(p_hi), 2.4, 2.4, mat="Steel", wear=0.0)
    # Top spear finial on polar axis
    b.lathe("AxisSpear", tuple(p_hi), [(-6, 4.5), (0, 2.2), (10, 0.0)], mat="Brass", axis="Z", rot_deg=(23.5, 0, 18), sides=10)

    # Central glowing golden-amber Sun Crystal Core (R = 10.5 cm)
    add_poly_sphere(b, "SunCore", (0, 0, cz), 10.5, "CrystalGlow", rings=10, segs=16)
    b.ring_torus("SunRing", (0, 0, cz), 14.5, 1.0, mat="Brass", axis="Z", rot_deg=(23.5, 0, 18), major_segs=20, minor_segs=8)

    # 4 orbiting brass/crystal planets on delicate arms
    for pi, (r_orb, ang_deg, r_pl, mat_pl) in enumerate((
        (21.0, 35, 3.0, "Brass"),
        (28.0, 150, 4.2, "CrystalGlow"),
        (35.0, 255, 3.6, "Steel"),
        (41.0, 320, 4.6, "Brass"),
    )):
        a = math.radians(ang_deg)
        p_pl = Vector((0, 0, cz)) + tilt_m @ Vector((r_orb * math.cos(a), r_orb * math.sin(a), 0.0))
        b.beam(f"OrbitArm_{pi}", (0, 0, cz), tuple(p_pl), 1.0, 1.0, mat="Brass", wear=0.0)
        add_poly_sphere(b, f"Planet_{pi}", tuple(p_pl), r_pl, mat_pl, rings=8, segs=12)

    b.add_collider((0.0, 0.0, 110.0), (118.0, 118.0, 220.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_chandelier(out_dir: Path):
    """Tiered gilded-brass & glowing crystal ring chandelier (pivot Z=0 at ceiling, hangs to Z=-90 cm)."""
    b = AssetBuilder("SM_MagicShop_Chandelier", seed=8213, ground_mud_cm=0.0, is_wall_mounted=True)

    # Ceiling rosette & heavy suspension chain/rod Z = 0..-78
    b.lathe("CeilingRose", (0, 0, 0), [(-7, 6), (-3, 12), (0, 14)], mat="Brass", axis="Z", sides=14)
    b.beam("CenterRod", (0, 0, -4), (0, 0, -78), 3.2, 3.2, mat="Brass", wear=0.0)
    add_poly_sphere(b, "BottomDrop", (0, 0, -84), 6.2, "CrystalGlow", rings=8, segs=12)

    # Lower large ring (R = 54, Z = -68) + Upper tier ring (R = 30, Z = -42)
    b.ring_torus("RingLow", (0, 0, -68), 54.0, 2.4, mat="Brass", axis="Z", major_segs=28, minor_segs=8)
    b.ring_torus("RingHigh", (0, 0, -42), 30.0, 2.0, mat="Brass", axis="Z", major_segs=24, minor_segs=8)

    # 8 crystal lanterns around lower ring + 4 struts & 4 upper crystals
    for k in range(8):
        a = k * math.tau / 8.0
        ca, sa = math.cos(a), math.sin(a)
        lx, ly = 54.0 * ca, 54.0 * sa
        b.lathe(f"CupLow_{k}", (lx, ly, -67), [(0, 5.5), (3, 4.2)], mat="Brass", axis="Z", sides=10)
        b.lathe(f"CryLow_{k}", (lx, ly, -64), [(0, 3.4), (8, 4.2), (14, 0.0)], mat="CrystalGlow", axis="Z", sides=6)
        if k % 2 == 0:
            b.beam(f"StrutLow_{k}", (0, 0, -68), (lx, ly, -68), 2.0, 2.0, mat="Brass", wear=0.0)
            b.beam(f"Susp_{k}", (0, 0, -24), (lx, ly, -67), 1.6, 1.6, mat="Brass", wear=0.0)
            ux, uy = 30.0 * ca, 30.0 * sa
            b.beam(f"StrutHi_{k}", (0, 0, -42), (ux, uy, -42), 1.8, 1.8, mat="Brass", wear=0.0)
            b.lathe(f"CryHi_{k}", (ux, uy, -40), [(0, 2.8), (7, 3.5), (12, 0.0)], mat="CrystalGlow", axis="Z", sides=6)

    b.add_collider((0.0, 0.0, -52.0), (112.0, 112.0, 74.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


# ==============================================================================
# 3. RUINED STATE ARCHITECTURE & GROUNDED PROPS (0-CLIP / 0-FLOAT VERIFIED!)
# ==============================================================================

def build_ruined_shell(out_dir: Path):
    """Weathered, roof-breached, partially 2F-collapsed Magic Shop ruin on exact 880 x 920 footprint."""
    b = AssetBuilder("SM_MagicShop_RuinedShell", seed=8301, ground_mud_cm=55.0)

    # Same buried stone footing (zero slope gap!)
    add_box(b, "RFoot_N", -W_OUT - 8, W_OUT + 8, -8, Y_IN0 + 4, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "RFoot_S", -W_OUT - 8, W_OUT + 8, Y_IN1 - 4, Y_BACK + 8, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "RFoot_W", -W_OUT - 8, -W_IN + 4, Y_IN0, Y_IN1, -95, 0, "ChapelFooting", bevel=0.5)
    add_box(b, "RFoot_E",  W_IN - 4,  W_OUT + 8, Y_IN0, Y_IN1, -95, 0, "ChapelFooting", bevel=0.5)

    # Stone base dado
    add_wall_with_openings(b, "RDado_N", "Y", -3, 2, -W_OUT - 3, W_OUT + 3, 0, 76, [(-92, 92, 0, 80)], "Stone")
    add_box(b, "RDado_S", -W_OUT - 3, W_OUT + 3, Y_BACK - 2, Y_BACK + 3, 0, 76, "Stone")
    add_box(b, "RDado_W", -W_OUT - 3, -W_OUT + 2, -2, Y_BACK + 2, 0, 76, "Stone")
    add_box(b, "RDado_E",  W_OUT - 2,  W_OUT + 3, -2, Y_BACK + 2, 0, 76, "Stone")

    # Weathered walls with open doorway (no doors blocking!), broken empty window frames
    north_ops = [(-85, 85, 0, 250), (-360, -170, 78, 285), (170, 360, 78, 285),
                 (-310, -162, 448, 610), (162, 310, 448, 610)]
    west_ops = [(600, 748, 95, 257), (330, 478, 448, 610)]
    east_ops = [(220, 368, 448, 610), (130, 355, 585, 685)]  # Crumbling upper east wall notch at roof breach!
    south_ops = [(305, 395, 210, 340), (-275, -127, 448, 610)]

    add_wall_with_openings(b, "RWall_N", "Y", Y_FRONT, Y_IN0, -W_OUT, W_OUT, 0, Z_EAVE, north_ops, "RuinPlaster")
    add_wall_with_openings(b, "RWall_S", "Y", Y_IN1, Y_BACK, -W_OUT, W_OUT, 0, Z_EAVE, south_ops, "RuinPlaster")
    add_wall_with_openings(b, "RWall_W", "X", -W_OUT, -W_IN, Y_IN0, Y_IN1, 0, Z_EAVE, west_ops, "RuinPlaster")
    add_wall_with_openings(b, "RWall_E", "X",  W_IN,  W_OUT, Y_IN0, Y_IN1, 0, Z_EAVE, east_ops, "RuinPlaster")

    # Gables (North gable intact; weathered dark timbers)
    add_gable_prism(b, "RGable_N", Y_FRONT, Y_IN0, W_OUT, Z_EAVE, Z_RIDGE, "RuinPlaster")
    add_gable_prism(b, "RGable_S", Y_IN1, Y_BACK, W_OUT, Z_EAVE, Z_RIDGE, "RuinPlaster")

    # 1F Rough Weathered Floor Slab (strictly flush Z = 0.0!) + Exterior Entry Steps
    add_box(b, "RFloor1F", -W_IN - 4, W_IN + 4, Y_IN0 - 4, Y_IN1 + 4, -14.0, 0.0, "Oak", bevel=0.15)
    add_box(b, "RThresh", -88, 88, -2, Y_IN0, -14.0, 0.0, "DarkWood", bevel=0.2)
    add_box(b, "RStep1", -124, 124, -44, 0, -18.0, -2.0, "Stone", bevel=0.6)
    add_box(b, "RStep2", -142, 142, -74, -42, -22.0, -10.0, "Stone", bevel=0.6)

    # 2F Floor Slab (Z = 352..370) WITH dramatic NE collapse hole (X in [115, 416], Y in [24, 370] MISSING!)
    # Intact West 2F floor (holds damaged office cleanly at Z=370) + Mid-East intact strip + Stair landing!
    add_box(b, "RFloor2F_West", -W_IN - 4, 115.0, Y_IN0 - 4, 764.0, Z_2F - SLAB_T, Z_2F, "Oak", bevel=0.15)
    add_box(b, "RFloor2F_SW",   -W_IN - 4,  12.0, 764.0, Y_IN1 + 4, Z_2F - SLAB_T, Z_2F, "Oak", bevel=0.15)
    add_box(b, "RFloor2F_MidE", 115.0, W_IN + 4, 370.0, 496.0, Z_2F - SLAB_T, Z_2F, "Oak", bevel=0.15)
    add_box(b, "RFloor2F_CtrE", 115.0, 280.0,    496.0, 764.0, Z_2F - SLAB_T, Z_2F, "Oak", bevel=0.15)
    # Snapped protruding floor joists around the NE collapse edge (capped beams, zero floating!)
    for jy, jlen in ((85, 48), (155, 76), (225, 38), (295, 62)):
        b.beam(f"SnappedJoist_{jy}", (110.0, jy, 358.0), (115.0 + jlen, jy, 352.0), 11, 14, mat="ChapelTimber", wear=0.25)

    # Damaged walkable L-return Staircase (same exact step geometry so player can climb up to inspect 2F ruin!)
    for i in range(10):
        zt = (i + 1) * 18.5
        ya = 505.0 + i * 26.5
        add_box(b, f"RF1_S_{i}", 286, 414, ya, ya + 26.5, 0.0, zt, "Oak", bevel=0.25)
    add_box(b, "RLand", 286, 414, 770, 894, 0.0, 185.0, "Oak", bevel=0.25)
    for i in range(10):
        zt = 185.0 + (i + 1) * 18.5
        xa = 286.0 - (i + 1) * 27.0
        add_box(b, f"RF2_S_{i}", xa, xa + 27.0, 770, 894, max(165.0, zt - 30.0), zt, "Oak", bevel=0.25)
    add_box(b, "RStairCol", 14, 30, 766, 782, 0.0, 352.0, "ChapelTimber", bevel=0.3)
    # Damaged wooden stair rail (missing half the balusters)
    b.beam("RHandrail1", (286, 505, 92), (286, 770, 275), 7, 6, mat="ChapelTimber", wear=0.15)
    b.beam("RHandrail2", (286, 770, 275), (16, 770, 460), 7, 6, mat="ChapelTimber", wear=0.15)

    # Breached Slate Roof: West slope fully intact; East slope SPLIT around massive NE breach (Y = 85..420 missing!)
    slope = (Z_RIDGE - Z_EAVE) / W_OUT
    x_tip = 478.0
    z_tip = Z_RIDGE - x_tip * slope
    add_sloped_slab(b, "RSlate_W", (-x_tip, z_tip + 6), (0.0, Z_RIDGE + 6), -36.0, Y_BACK + 36.0, 13.0, "RuinSlate")
    add_sloped_slab(b, "RSlate_E_N", (0.0, Z_RIDGE + 6), (x_tip, z_tip + 6), -36.0, 95.0, 13.0, "RuinSlate")
    add_sloped_slab(b, "RSlate_E_S", (0.0, Z_RIDGE + 6), (x_tip, z_tip + 6), 415.0, Y_BACK + 36.0, 13.0, "RuinSlate")
    # Exposed broken rafters spanning the NE roof breach (anchored solidly to ridge purlin & east wall!)
    b.beam("RRidgePurlin", (0, -30, Z_RIDGE - 14), (0, Y_BACK + 30, Z_RIDGE - 14), 16, 20, mat="ChapelTimber", wear=0.12)
    for ry, frac in ((145, 0.55), (215, 0.36), (285, 0.68), (355, 0.48)):
        rx_end = x_tip * frac
        rz_end = Z_RIDGE - rx_end * slope - 6
        b.beam(f"BrokenRafTop_{ry}", (0, ry, Z_RIDGE - 8), (rx_end, ry, rz_end), 12, 16, mat="ChapelTimber", wear=0.22)
        if frac < 0.60:
            # Matching stub anchored to east wall plate
            rx_st = W_OUT - 95 * (1.0 - frac)
            rz_st = Z_RIDGE - rx_st * slope - 6
            b.beam(f"BrokenRafBot_{ry}", (W_OUT, ry, Z_EAVE - 4), (rx_st, ry, rz_st), 11, 14, mat="ChapelTimber", wear=0.22)

    # Crooked sagging weathered entrance portico (tilted slightly, solidly anchored to North wall)
    add_sloped_slab(b, "RPortico_W", (-130, 308), (0, 366), -76, 4, 9.0, "RuinSlate")
    add_sloped_slab(b, "RPortico_E", (0, 366), (130, 294), -76, 4, 9.0, "RuinSlate")
    for sx in (-1, 1):
        b.beam(f"RCorbel_{sx}", (sx * 116, -6, 240), (sx * 116, -64, 300 if sx < 0 else 290), 11, 11, mat="ChapelTimber", wear=0.15)

    # Weathered wooden boarding / crooked shutters flanking 1F storefront windows (zero doorway intrusion!)
    b.block("BoardW1", (-265, -2.5, 165), (195, 4.0, 22), mat="Sawn", rot_deg=(0, 8, 0), bevel_cm=0.2)
    b.block("BoardW2", (-265, -3.5, 225), (188, 4.0, 20), mat="Sawn", rot_deg=(0, -5, 0), bevel_cm=0.2)
    b.block("BoardE1", (265, -2.5, 145), (192, 4.0, 22), mat="Sawn", rot_deg=(0, -9, 0), bevel_cm=0.2)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_ruined_furnishings(out_dir: Path):
    """Grounded ruined-state props with MATHEMATICALLY VERIFIED 0-clip / 0-float coordinates!
    Every 1F prop sits strictly on Z = 0.0 (rubble bases embedded at Z = -2.0).
    Every 2F prop sits strictly on Z = 370.0 on the intact West 2F slab!
    Central entrance corridor X in [-115, +115], Y in [0, 560] is 100% CLEAR!
    """
    b = AssetBuilder("SM_MagicShop_RuinedFurnishings", seed=8302, ground_mud_cm=42.0)
    rng = random.Random(20261128)

    # 1. NE Roof-Collapse Rubble Pile (center (255, 225), grounded strictly into floor Z = -2.0!)
    def add_rubble_heap(tag, cx, cy, z_floor, radius, n_stones, n_slates, n_beams):
        # Soft stone mound core embedded -2 cm below floor so zero air gap ever shows
        b.lathe(f"{tag}_Core", (cx, cy, z_floor - 2.0), [
            (0.0, radius), (10.0, radius * 0.82), (24.0, radius * 0.48), (34.0, 0.0)
        ], mat="Stone", axis="Z", sides=10)
        for i in range(n_stones):
            a = rng.uniform(0, math.tau)
            r = rng.uniform(0.0, radius * 0.85)
            sz = rng.uniform(14.0, 28.0)
            sx = rng.uniform(18.0, 36.0)
            sy = rng.uniform(16.0, 32.0)
            # Seat stone solidly into mound/floor
            z_c = z_floor + sz * 0.36 + max(0.0, (1.0 - r / radius) * 14.0) - 2.0
            b.block(f"{tag}_St_{i}", (cx + r * math.cos(a), cy + r * math.sin(a), z_c),
                    (sx, sy, sz), mat="Stone", rot_deg=(rng.uniform(-12, 12), rng.uniform(-12, 12), rng.uniform(0, 180)), bevel_cm=1.2)
        for i in range(n_slates):
            a = rng.uniform(0, math.tau)
            r = rng.uniform(radius * 0.3, radius * 1.15)
            # Flat fallen roof slates resting flush on floor (Z = z_floor..z_floor+3.2)
            b.block(f"{tag}_Sl_{i}", (cx + r * math.cos(a), cy + r * math.sin(a), z_floor + 1.4),
                    (rng.uniform(22, 38), rng.uniform(16, 26), 3.2), mat="RuinSlate",
                    rot_deg=(0, 0, rng.uniform(0, 180)), bevel_cm=0.3)
        for i in range(n_beams):
            a = rng.uniform(0, math.tau)
            r0 = rng.uniform(5.0, radius * 0.4)
            p0 = (cx + r0 * math.cos(a), cy + r0 * math.sin(a), z_floor + 24.0)
            p1 = (cx + (radius * 1.15) * math.cos(a + 0.5), cy + (radius * 1.15) * math.sin(a + 0.5), z_floor + 5.5)
            b.beam(f"{tag}_Bm_{i}", p0, p1, 11.0, 13.0, mat="ChapelTimber", wear=0.2)
        b.add_collider((cx, cy, z_floor + 18.0), (radius * 1.7, radius * 1.7, 36.0))

    add_rubble_heap("Rubble_NE", 245.0, 215.0, 0.0, 105.0, 12, 14, 3)
    add_rubble_heap("Rubble_SW", -310.0, 775.0, 0.0, 68.0, 8, 8, 2)

    # 2. Toppled Empty Bookcase lying flat on its side in NW zone (X=-250, Y=295, Z_min strictly 0.0!)
    # Lying face-down/on-back: width 180 along Y, height 275 along X? No: keep X in [-365,-140] (clears W wall -416 by 51cm and corridor -115 by 25cm!)
    # Let bookcase lie on its BACK (length 220 along Y=190..410, width 150 along X=-345..-195, thickness 46 along Z=0..46!)
    # Wait: toppled sideways along Y (bottom at Y=410, top at Y=175, height=235, width=155 -> X=-340..-185, Z=0..48 strictly flat on floor!)
    b.push_xform(loc_cm=(-262.0, 295.0, 0.0), rot_deg=(0.0, 0.0, 12.0))
    # Back panel resting dead flat on Z=0.0..4.0!
    add_box(b, "ToppBC_Back", -78, 78, -115, 115, 0.0, 4.5, "DarkWood", bevel=0.25)
    add_box(b, "ToppBC_SideL", -78, -71, -115, 115, 4.5, 48.0, "DarkWood", bevel=0.3)
    add_box(b, "ToppBC_SideR", 71, 78, -115, 115, 4.5, 48.0, "DarkWood", bevel=0.3)
    for sy in (-112, -55, 5, 65, 112):
        add_box(b, f"ToppBC_Sh_{sy}", -71, 71, sy - 2, sy + 2, 4.5, 45.0, "OiledOak", bevel=0.2)
    b.add_collider((0.0, 0.0, 24.0), (158.0, 232.0, 48.0), yaw_deg=12.0)
    b.pop_xform()

    # 3. Leaning Empty Staff Rack tilted 8 deg against intact South-East interior wall (X=388, Y=420)
    # Wait: compute exact pivot at bottom-back edge (X=414, Y=420, Z=0) leaning slightly against East wall:
    # Even cleaner & 100% zero-clip: upright-tilted 6 deg around its lower-front edge at X=362, Y=415, Z=0 -> top back edge touches X=414 (East wall is 416!)
    tilt_rad = math.radians(6.0)
    # Rotate around Y axis by +6 deg at bottom corner (362, 415, 0):
    # Wait: width in X is depth 36 cm (362..398), height 196 cm -> top-right corner moves +196*sin(6)=+20.5 cm!
    # So pivot at X = 356, top-right at 356 + 36*cos(6) + 196*sin(6) = 356 + 35.8 + 20.5 = 412.3 < 416.0 (ZERO wall clip!)
    # And bottom-right corner shifts down by -36*sin(6) = -3.76 cm -> lift pivot by +3.76 cm so lowest corner is STRICTLY Z = 0.0!
    b.push_xform(loc_cm=(356.0, 415.0, 3.8), rot_deg=(0.0, 6.0, 0.0))
    add_box(b, "LeanRack_Base", 0.0, 36.0, -76.0, 76.0, 0.0, 10.0, "DarkWood", bevel=0.3)
    add_box(b, "LeanRack_Back", 30.0, 36.0, -76.0, 76.0, 10.0, 194.0, "DarkWood", bevel=0.3)
    add_box(b, "LeanRack_ColL", 8.0, 36.0, -76.0, -68.0, 10.0, 194.0, "DarkWood", bevel=0.3)
    add_box(b, "LeanRack_ColR", 8.0, 36.0, 68.0, 76.0, 10.0, 194.0, "DarkWood", bevel=0.3)
    add_box(b, "LeanRack_Top", 4.0, 36.0, -78.0, 78.0, 190.0, 198.0, "DarkWood", bevel=0.3)
    add_box(b, "LeanRack_Bar", 18.0, 30.0, -70.0, 70.0, 134.0, 140.0, "OiledOak", bevel=0.25)
    b.pop_xform()
    b.add_collider((382.0, 415.0, 99.0), (54.0, 156.0, 198.0))

    # 4. Abandoned Cracked Counter at (0, 630, 0) (missing glass vitrine, grounded strictly at Z = 0.0!)
    b.push_xform(loc_cm=(-20.0, 635.0, 0.0), rot_deg=(0.0, 0.0, -4.0))
    add_box(b, "RCnt_Front", -115, 115, -36, -26, 0.0, 94.0, "DarkWood", bevel=0.35)
    add_box(b, "RCnt_SideL", -115, -104, -36, 36, 0.0, 94.0, "DarkWood", bevel=0.35)
    add_box(b, "RCnt_SideR", 104, 115, -36, 36, 0.0, 94.0, "DarkWood", bevel=0.35)
    add_box(b, "RCnt_TopL", -118, -32, -38, 38, 94.0, 100.0, "OiledOak", bevel=0.35)
    add_box(b, "RCnt_TopR", 38, 118, -38, 38, 94.0, 100.0, "OiledOak", bevel=0.35)
    b.add_collider((0.0, 0.0, 50.0), (236.0, 78.0, 100.0), yaw_deg=-4.0)
    b.pop_xform()

    # 5. Fallen Old Signboard lying flat on exterior paving at (168, -42, -3.5) (grounded into ground!)
    b.push_xform(loc_cm=(168.0, -42.0, -3.5), rot_deg=(0.0, 0.0, 24.0))
    add_box(b, "FallenSign", -38, 38, -28, 28, 0.0, 4.2, "Oak", bevel=0.3)
    add_box(b, "FallenSignRim", -40, 40, -30, -27, 0.0, 4.8, "ScaleIron", bevel=0.15)
    add_box(b, "FallenSignRim2", -40, 40, 27, 30, 0.0, 4.8, "ScaleIron", bevel=0.15)
    b.pop_xform()

    # 6. 2F Damaged Executive Office (strictly seated at Z = 370.0 on intact West 2F floor!)
    # Askew Desk at (-225, 495, 370.0), yaw = 14 deg
    b.push_xform(loc_cm=(-225.0, 495.0, Z_2F), rot_deg=(0.0, 0.0, 14.0))
    add_box(b, "RDesk_PedL", -102, -46, -46, 46, 0.0, 72.0, "DarkWood", bevel=0.35)
    add_box(b, "RDesk_PedR", 46, 102, -46, 46, 0.0, 72.0, "DarkWood", bevel=0.35)
    add_box(b, "RDesk_Mod", -46, 46, -46, -40, 14.0, 72.0, "DarkWood", bevel=0.3)
    add_box(b, "RDesk_Top", -108, 108, -50, 50, 72.0, 78.0, "OiledOak", bevel=0.45)
    b.add_collider((0.0, 0.0, 39.0), (218.0, 102.0, 78.0), yaw_deg=14.0)
    b.pop_xform()

    # Knocked-over 2F Armchair lying strictly flat on its side at (-145, 335, 370.0)
    b.push_xform(loc_cm=(-145.0, 335.0, Z_2F), rot_deg=(0.0, 0.0, -35.0))
    # Side frame resting flat on Z = 0..56 (chair turned 90 deg onto its left flank!)
    add_box(b, "RChair_SideBot", -32, 32, -26, 26, 0.0, 5.0, "DarkWood", bevel=0.3)
    add_box(b, "RChair_Seat", -28, 28, -4, 4, 5.0, 56.0, "VelvetCrimson", bevel=0.8)
    add_box(b, "RChair_Back", -28, -20, -4, 52, 5.0, 56.0, "DarkWood", bevel=0.4)
    add_box(b, "RChair_SideTop", -32, 32, -26, 26, 56.0, 61.0, "DarkWood", bevel=0.3)
    b.add_collider((0.0, 10.0, 30.0), (68.0, 82.0, 62.0), yaw_deg=-35.0)
    b.pop_xform()

    # 7. 2F Cracked Empty Astrolabe Stone Plinth on intact Mid-East floor (195, 435, 370.0) + fallen brass ring!
    b.lathe("RAstroPlinth", (195.0, 435.0, Z_2F), [(0, 52), (12, 50), (20, 40), (68, 37), (72, 40)], mat="Stone", axis="Z", sides=8)
    b.ring_torus("RFallenRing1", (135.0, 515.0, Z_2F + 2.4), 44.0, 2.4, mat="Brass", axis="Z", major_segs=26, minor_segs=8)
    b.ring_torus("RFallenRing2", (152.0, 505.0, Z_2F + 6.4), 34.0, 2.0, mat="Brass", axis="Z", rot_deg=(4, -3, 15), major_segs=24, minor_segs=8)
    b.add_collider((195.0, 435.0, Z_2F + 36.0), (104.0, 104.0, 72.0))

    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


# ==============================================================================
# 4. EEVEE PREVIEW RENDERS + 256x256 TRANSPARENT UI ICON
# ==============================================================================

def setup_preview_materials():
    tex_dir = PROJECT / "SourceAssets/HillsVillageMagicShop/Textures"
    for name, rgb in props_geom.PREVIEW_COLORS.items():
        m = bpy.data.materials.get(name)
        if not m:
            continue
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        if name in ("Brass", "Steel", "Iron", "ScaleIron"):
            bsdf.inputs["Metallic"].default_value = 0.92
            bsdf.inputs["Roughness"].default_value = 0.24 if name == "Brass" else 0.38
        elif name == "CrystalGlow":
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.80, 0.34, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 3.5
            bsdf.inputs["Roughness"].default_value = 0.12
        elif name == "StainedGlass":
            bsdf.inputs["Emission Color"].default_value = (0.85, 0.65, 0.32, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 0.85
            bsdf.inputs["Roughness"].default_value = 0.15
        elif name == "ChapelGlass":
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.72, 0.32, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 0.65
            bsdf.inputs["Roughness"].default_value = 0.12
        else:
            bsdf.inputs["Roughness"].default_value = 0.55 if "Walnut" not in name else 0.34

        # Attach real generated textures for preview richness
        tex_map = {
            "HerringboneWalnut": tex_dir / "T_MagicFloor_Walnut_Color.png",
            "CarpetCelestial": tex_dir / "T_MagicCarpet_Celestial_Color.png",
            "StainedGlass": tex_dir / "T_MagicStainedGlass_Color.png",
        }
        if name in tex_map and tex_map[name].exists():
            img = bpy.data.images.load(str(tex_map[name]), check_existing=True)
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = img
            nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def setup_render(width, height, transparent=False):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.34, 0.42, 0.54, 1.0)
        bg.inputs["Strength"].default_value = 0.9

    # Key sun + warm fill
    sun_d = bpy.data.lights.new("Sun", type="SUN")
    sun_d.energy = 3.2
    sun_o = bpy.data.objects.new("Sun", sun_d)
    bpy.context.collection.objects.link(sun_o)
    sun_o.rotation_euler = (math.radians(48), math.radians(15), math.radians(38))

    fill_d = bpy.data.lights.new("Fill", type="AREA")
    fill_d.energy = 350.0
    fill_d.size = 6.0
    fill_o = bpy.data.objects.new("Fill", fill_d)
    bpy.context.collection.objects.link(fill_o)
    fill_o.location = (8.0, 9.0, 7.0)
    fill_o.rotation_euler = (math.radians(55), 0.0, math.radians(135))

    cam_d = bpy.data.cameras.new("Cam")
    cam_o = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o
    return cam_o


def aim_camera(cam, loc, target, lens=38.0):
    cam.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def render_previews_and_icon(manifest_assets):
    by_name = {a["name"]: a for a in manifest_assets}

    def import_fbx(name, loc_m=(0, 0, 0), rot_deg=(0, 0, 0)):
        fp = by_name[name]["lods"][0]["file"]
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=fp)
        added = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        for o in added:
            o.location = Vector(loc_m)
            o.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
        return added

    # 1) Exterior Repaired Preview + 256x256 Transparent UI Icon!
    clear_scene()
    for nm in ("SM_MagicShop_Shell", "SM_MagicShop_Floors", "SM_MagicShop_Roof", "SM_MagicShop_Joinery"):
        import_fbx(nm)
    # Add closed doors in doorway for beauty shot & UI icon
    import_fbx("SM_MagicShop_DoorLeaf_L", loc_m=(-0.845, -0.12, 0.0), rot_deg=(0, 0, -90))
    import_fbx("SM_MagicShop_DoorLeaf_R", loc_m=(0.845, -0.12, 0.0), rot_deg=(0, 0, -90))
    setup_preview_materials()
    cam = setup_render(1280, 800, transparent=False)
    # Remember Blender Y = -Y_ue, so North front (Y_ue=0) faces +Y_b!
    aim_camera(cam, (-11.5, 13.5, 8.2), (0.0, -4.4, 4.2), lens=36.0)
    bpy.context.scene.render.filepath = str(REVIEW_DIR / "Preview_Exterior_Repaired.png")
    bpy.ops.render.render(write_still=True)

    # 256x256 Transparent RGBA Village Construction Tree Icon (matches tavern.png aesthetic!)
    bpy.context.scene.render.resolution_x = 256
    bpy.context.scene.render.resolution_y = 256
    bpy.context.scene.render.film_transparent = True
    bpy.context.scene.render.image_settings.color_mode = "RGBA"
    aim_camera(cam, (-12.5, 14.5, 9.2), (0.0, -4.5, 4.4), lens=38.0)
    bpy.context.scene.render.filepath = str(UI_ICON_PATH)
    bpy.ops.render.render(write_still=True)

    # 2) Exterior Ruined Preview (showing NE roof breach, broken rafters, rubble!)
    clear_scene()
    import_fbx("SM_MagicShop_RuinedShell")
    import_fbx("SM_MagicShop_RuinedFurnishings")
    setup_preview_materials()
    cam = setup_render(1280, 800, transparent=False)
    aim_camera(cam, (11.5, 13.0, 9.5), (0.0, -4.4, 3.8), lens=35.0)
    bpy.context.scene.render.filepath = str(REVIEW_DIR / "Preview_Exterior_Ruined.png")
    bpy.ops.render.render(write_still=True)

    # 3) Hero Furniture Showcase (Astrolabe, Bookcase, StaffRack, ExecDesk+ArchmageChair, Counter, OctagonStand)
    clear_scene()
    import_fbx("SM_MagicShop_Bookcase", loc_m=(-3.3, 0.0, 0.0))
    import_fbx("SM_MagicShop_StaffRack", loc_m=(-1.1, 0.0, 0.0))
    import_fbx("SM_MagicShop_Astrolabe", loc_m=(1.1, 0.0, 0.0))
    import_fbx("SM_MagicShop_OctagonStand", loc_m=(2.8, 0.0, 0.0))
    import_fbx("SM_MagicShop_ExecDesk", loc_m=(-1.8, 2.6, 0.0))
    import_fbx("SM_MagicShop_ArchmageChair", loc_m=(-1.8, 1.5, 0.0))
    import_fbx("SM_MagicShop_Counter", loc_m=(1.5, 2.5, 0.0))
    setup_preview_materials()
    cam = setup_render(1440, 800, transparent=False)
    aim_camera(cam, (0.0, 8.2, 3.4), (0.0, 1.0, 1.15), lens=36.0)
    bpy.context.scene.render.filepath = str(REVIEW_DIR / "Preview_HeroProps.png")
    bpy.ops.render.render(write_still=True)
    print(f"Rendered previews -> {REVIEW_DIR} and UI icon -> {UI_ICON_PATH}")


def main():
    builders = [
        ("Architecture", True,  build_repaired_shell),
        ("Architecture", True,  build_repaired_floors),
        ("Architecture", True,  build_repaired_roof),
        ("Architecture", True,  build_repaired_stair),
        ("Architecture", False, build_repaired_joinery),
        ("Architecture", False, lambda d: build_door_leaf(d, "L")),
        ("Architecture", False, lambda d: build_door_leaf(d, "R")),
        ("Fixtures",     False, build_bookcase),
        ("Fixtures",     False, build_staff_rack),
        ("Fixtures",     False, build_octagon_stand),
        ("Fixtures",     False, build_counter),
        ("Fixtures",     False, build_lectern),
        ("Fixtures",     False, build_credenza),
        ("Fixtures",     False, build_exec_desk),
        ("Fixtures",     False, build_archmage_chair),
        ("Fixtures",     False, build_guest_chair),
        ("Fixtures",     False, build_chaise),
        ("Fixtures",     False, build_round_table),
        ("Fixtures",     False, build_astrolabe),
        ("Fixtures",     False, build_chandelier),
        ("Ruined",       True,  build_ruined_shell),
        ("Ruined",       False, build_ruined_furnishings),
    ]

    results = []
    for subdir, complex_col, fn in builders:
        clear_scene()
        out_sub = EXCHANGE_DIR / subdir
        info = fn(out_sub)
        info["dest_subdir"] = subdir
        info["complex_collision"] = complex_col
        # Automated zero-float check on floor-seated fixtures!
        if subdir == "Fixtures" and info["name"] != "SM_MagicShop_Chandelier":
            zmin = info["bounds_min_cm"][2]
            if abs(zmin) > 0.2:
                raise RuntimeError(f"Zero-float violation on {info['name']}: Z_min={zmin} cm!")
        results.append(info)
        print(f"OK {info['name']:30s} size={info['size_cm']} zmin={info['bounds_min_cm'][2]:+6.2f} "
              f"lods={[l['triangles'] for l in info['lods']]} open={info['open_edges']}")

    # Merge 10 custom books from Exchange/Books/books-manifest.json
    books_manifest_path = EXCHANGE_DIR / "Books/books-manifest.json"
    books_data = json.loads(books_manifest_path.read_text(encoding="utf-8"))

    manifest = {
        "constants": {
            "bookcase_shelf_tops_cm": BOOKCASE_SHELF_TOPS,
            "staff_rack_pad_z_cm": STAFF_RACK_PAD_Z,
            "staff_rack_slot_xs_cm": STAFF_RACK_SLOT_XS,
            "octagon_stand_pad_z_cm": OCTAGON_STAND_PAD_Z,
            "octagon_stand_radius_cm": OCTAGON_STAND_RADIUS,
            "interactive_windows": INTERACTIVE_WINDOWS,
        },
        "assets": results + books_data["assets"],
    }
    mpath = OUT_ROOT / "model-manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote unified manifest ({len(manifest['assets'])} assets) -> {mpath}")

    render_previews_and_icon(results)


if __name__ == "__main__":
    main()
