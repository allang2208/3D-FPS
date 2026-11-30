"""Blender 5.1 AAA metric builder for WitchHut-R4 (Normandy Low-Contrast Timber-Stone Cottage + Sculpted Runestone Dais).

Follows FPSGAME Gunshop R2 / Magic Shop R5-R6 / PropsR43 craftsmanship standard:
  - Uses VillageStable/PropsR43/props_geom.py (metric UE cm, beveled joinery, helical braided rope,
    automatic 3D vertex weathering 'Col', zero open edges, 3-level LOD FBX export, exact KBoxElem colliders).
  - ZERO coplanar Z-fighting: every masonry plinth, stair riser/tread, floorboard, wall band, and roof
    layer has explicit non-overlapping geometric clearance.
  - Proper full-width Normandy timber-framed Porch Roof + structurally seated closed Entry Gable Pediment
    directly atop the porch beam (9 exposed dark-oak rafters + dark-oak soffit sheathing + king-post &
    diagonal braces + bargeboards — zero floating V-gap and zero pale thatch underside!).
  - Sculpted 8-sided chamfered runestone obelisks with double-stepped plinths, riveted antique-bronze collars,
    recessed rune bezels, 4-prong crystal crowns, and 2 wide stone dais approach steps aligned to the
    Researcher's unobstructed +18 deg courtyard entry axis.

Produces 8 watertight, 3-LOD FBX meshes into:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR2/ArchFBX/
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
sys.path.insert(0, str(PROPS_LIB))
import props_geom as pg

pg.UV_SCALES_M.update({
    "Footing": 1.25,
    "Flagstone": 1.35,
    "Bark": 0.85,
    "MossyThatch": 1.65,
    "RuneCopper": 0.45,
    "AntiqueBronze": 0.55,
    "Crystal": 0.40,
    "Glass": 0.90,
    "PoisonBrew": 0.78,
    "ArcaneBarrier": 1.80,
})
pg.PREVIEW_COLORS.update({
    "Footing": (0.24, 0.23, 0.21),
    "Flagstone": (0.28, 0.27, 0.25),
    "Bark": (0.16, 0.12, 0.08),
    "MossyThatch": (0.18, 0.20, 0.13),
    "RuneCopper": (0.46, 0.34, 0.20),
    "AntiqueBronze": (0.30, 0.24, 0.16),
    "Crystal": (0.24, 0.46, 0.42),
    "Glass": (0.14, 0.17, 0.18),
    "PoisonBrew": (0.12, 0.52, 0.22),
    "ArcaneBarrier": (0.14, 0.58, 0.44),
})

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR2")
OUT_DIR = SRC_ROOT / "ArchFBX"


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_prism_gable(b: pg.AssetBuilder, label: str, x_pos: float, y0: float, y1: float,
                    z_base: float, z_peak: float, thick: float = 22.0, mat: str = "Lime"):
    """Watertight triangular prism gable wall along YZ plane (X = x_pos) with half-timber studs & louvre vent."""
    mid_y = 0.5 * (y0 + y1)
    ht = 0.5 * thick
    z_top = z_peak - 10.0
    pts = [
        (x_pos - ht, y0, z_base), (x_pos - ht, y1, z_base), (x_pos - ht, mid_y, z_top),
        (x_pos + ht, y0, z_base), (x_pos + ht, y1, z_base), (x_pos + ht, mid_y, z_top),
    ]
    faces = [
        (0, 2, 1), (3, 4, 5),
        (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5),
    ]
    obj = b._new_mesh_obj(label, pts, faces, mat)
    b._bake_smooth(obj, 35.0)
    b._uv_box(obj, long_axis=2)

    half_y = 0.5 * (y1 - y0)
    for idx_s, s in enumerate((-0.46, 0.0, 0.46)):
        h_s = (z_top - z_base) * (1.0 - abs(s) * 1.05) - 10.0
        if h_s > 28.0:
            b.block(f"{label}_Stud_{idx_s}", (x_pos, mid_y + s * half_y, z_base + 1.0 + h_s * 0.5),
                    (thick + 3.4, 13.0, h_s), mat="DarkWood", bevel_cm=0.25, segments=1)
    collar_z = z_base + (z_top - z_base) * 0.44
    collar_span = (y1 - y0) * 0.54
    b.block(f"{label}_Collar", (x_pos, mid_y, collar_z), (thick + 3.8, collar_span, 13.0),
            mat="DarkWood", bevel_cm=0.25, segments=1)
    # Small timber attic louvre frame above collar
    out_sign = 1.0 if x_pos > 0.0 else -1.0
    vent_z = collar_z + 44.0
    b.block(f"{label}_VentFrame", (x_pos + out_sign * (ht + 1.4), mid_y, vent_z),
            (4.0, 44.0, 46.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for vi in range(3):
        b.block(f"{label}_VentSlat_{vi}", (x_pos + out_sign * (ht + 2.6), mid_y, vent_z - 12.0 + vi * 12.0),
                (2.4, 34.0, 6.0), mat="Oak", rot_deg=(0.0, -24.0 * out_sign, 0.0), bevel_cm=0.15, segments=1)


def add_shuttered_window(b: pg.AssetBuilder, tag: str, axis: str, wall_pos: float, outward: int,
                         center_along: float, z0: float, z1: float, width: float,
                         shutter_angles=(26.0, -34.0)):
    """Deep-recessed Normandy medieval window with beveled stone sill, oak casing, leaded glass, iron bars & shutters."""
    zc = 0.5 * (z0 + z1)
    h = z1 - z0
    w = width
    if axis == "Y":
        b.block(f"{tag}_Sill", (center_along, wall_pos + outward * 4.5, z0 - 4.2),
                (w + 20.0, 37.0, 9.0), mat="Flagstone", bevel_cm=0.6, segments=1)
        b.block(f"{tag}_IntSill", (center_along, wall_pos - outward * 14.0, z0 - 2.0),
                (w + 16.0, 14.0, 5.5), mat="Oak", bevel_cm=0.3, segments=1)
        b.block(f"{tag}_Head", (center_along, wall_pos, z1 + 5.8),
                (w + 28.0, 30.0, 12.5), mat="DarkWood", bevel_cm=0.35, segments=1)
        for sx in (-1, 1):
            b.block(f"{tag}_Jamb_{sx}", (center_along + sx * (w * 0.5 + 5.0), wall_pos, zc),
                    (11.0, 28.0, h + 4.0), mat="DarkWood", bevel_cm=0.3, segments=1)
            # Small oak corbel brackets under projecting stone sill
            b.block(f"{tag}_SillCorb_{sx}", (center_along + sx * (w * 0.36), wall_pos + outward * 14.5, z0 - 13.5),
                    (8.5, 11.0, 12.0), mat="DarkWood", bevel_cm=0.3, segments=1)
        # Recessed dark leaded glass pane + timber sash crossbars
        b.block(f"{tag}_Glass", (center_along, wall_pos - outward * 2.5, zc),
                (w - 2.0, 1.8, h - 2.0), mat="Glass", bevel_cm=0.0, segments=1)
        b.block(f"{tag}_MullionV", (center_along, wall_pos - outward * 0.5, zc),
                (4.2, 4.5, h - 2.0), mat="DarkWood", bevel_cm=0.15, segments=1)
        b.block(f"{tag}_MullionH", (center_along, wall_pos - outward * 0.5, zc + 4.0),
                (w - 2.0, 4.5, 4.2), mat="DarkWood", bevel_cm=0.15, segments=1)
        # Wrought-iron security bars outside glass
        for mx in (-w * 0.25, w * 0.25):
            b.block(f"{tag}_BarV_{mx:.0f}", (center_along + mx, wall_pos + outward * 4.2, zc),
                    (2.0, 2.0, h - 2.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        for mz in (z0 + h * 0.33, z0 + h * 0.67):
            b.block(f"{tag}_BarH_{mz:.0f}", (center_along, wall_pos + outward * 4.2, mz),
                    (w - 2.0, 2.0, 2.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        # Ajar weathered oak shutters with battens, forged strap hinges & iron rivets
        sh_w = w * 0.48
        for side, ang_deg in ((-1, shutter_angles[0]), (1, shutter_angles[1])):
            hinge_x = center_along + side * (w * 0.5 + 2.0)
            hinge_y = wall_pos + outward * 14.5
            yaw = ang_deg if outward > 0 else (180.0 - ang_deg)
            b.push_xform((hinge_x, hinge_y, zc), (0.0, 0.0, yaw))
            px = side * (sh_w * 0.5)
            for bi in range(3):
                bx = side * ((bi + 0.5) * (sh_w / 3.0))
                b.plank(f"{tag}_Sh_{side}_{bi}", (bx, 0.0, 0.0), (sh_w / 3.0 - 0.6, 3.8, h - 4.0),
                        mat="Oak", wear=0.14)
            for bz in (-h * 0.30, h * 0.30):
                b.block(f"{tag}_ShBatten_{side}_{bz:.0f}", (px, outward * 2.5, bz),
                        (sh_w - 4.0, 2.8, 7.5), mat="DarkWood", bevel_cm=0.2, segments=1)
                b.block(f"{tag}_ShHinge_{side}_{bz:.0f}", (side * (sh_w * 0.34), outward * 4.0, bz),
                        (sh_w * 0.58, 1.3, 3.2), mat="ScaleIron", bevel_cm=0.1, segments=1)
            b.pop_xform()
    else:
        b.block(f"{tag}_Sill", (wall_pos + outward * 4.5, center_along, z0 - 4.2),
                (37.0, w + 20.0, 9.0), mat="Flagstone", bevel_cm=0.6, segments=1)
        b.block(f"{tag}_IntSill", (wall_pos - outward * 14.0, center_along, z0 - 2.0),
                (14.0, w + 16.0, 5.5), mat="Oak", bevel_cm=0.3, segments=1)
        b.block(f"{tag}_Head", (wall_pos, center_along, z1 + 5.8),
                (30.0, w + 28.0, 12.5), mat="DarkWood", bevel_cm=0.35, segments=1)
        for sy in (-1, 1):
            b.block(f"{tag}_Jamb_{sy}", (wall_pos, center_along + sy * (w * 0.5 + 5.0), zc),
                    (28.0, 11.0, h + 4.0), mat="DarkWood", bevel_cm=0.3, segments=1)
            b.block(f"{tag}_SillCorb_{sy}", (wall_pos + outward * 14.5, center_along + sy * (w * 0.36), z0 - 13.5),
                    (11.0, 8.5, 12.0), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.block(f"{tag}_Glass", (wall_pos - outward * 2.5, center_along, zc),
                (1.8, w - 2.0, h - 2.0), mat="Glass", bevel_cm=0.0, segments=1)
        b.block(f"{tag}_MullionV", (wall_pos - outward * 0.5, center_along, zc),
                (4.5, 4.2, h - 2.0), mat="DarkWood", bevel_cm=0.15, segments=1)
        b.block(f"{tag}_MullionH", (wall_pos - outward * 0.5, center_along, zc + 4.0),
                (4.5, w - 2.0, 4.2), mat="DarkWood", bevel_cm=0.15, segments=1)
        for my in (-w * 0.25, w * 0.25):
            b.block(f"{tag}_BarV_{my:.0f}", (wall_pos + outward * 4.2, center_along + my, zc),
                    (2.0, 2.0, h - 2.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        for mz in (z0 + h * 0.33, z0 + h * 0.67):
            b.block(f"{tag}_BarH_{mz:.0f}", (wall_pos + outward * 4.2, center_along, mz),
                    (2.0, w - 2.0, 2.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        sh_w = w * 0.48
        for side, ang_deg in ((-1, shutter_angles[0]), (1, shutter_angles[1])):
            hinge_x = wall_pos + outward * 14.5
            hinge_y = center_along + side * (w * 0.5 + 2.0)
            yaw = ang_deg
            b.push_xform((hinge_x, hinge_y, zc), (0.0, 0.0, yaw))
            py = side * (sh_w * 0.5)
            for bi in range(3):
                by = side * ((bi + 0.5) * (sh_w / 3.0))
                b.plank(f"{tag}_Sh_{side}_{bi}", (0.0, by, 0.0), (3.8, sh_w / 3.0 - 0.6, h - 4.0),
                        mat="Oak", wear=0.14)
            for bz in (-h * 0.30, h * 0.30):
                b.block(f"{tag}_ShBatten_{side}_{bz:.0f}", (outward * 2.5, py, bz),
                        (2.8, sh_w - 4.0, 7.5), mat="DarkWood", bevel_cm=0.2, segments=1)
                b.block(f"{tag}_ShHinge_{side}_{bz:.0f}", (outward * 4.0, side * (sh_w * 0.34), bz),
                        (1.3, sh_w * 0.58, 3.2), mat="ScaleIron", bevel_cm=0.1, segments=1)
            b.pop_xform()


def build_cottage() -> dict:
    """SM_WitchHut_Cottage_R2: Upgraded Normandy timber-stone-thatch Cottage with zero-Z-fight steps & solid porch roof."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_Cottage_R2", seed=20261129, ground_mud_cm=75.0)

    x0, x1 = -260.0, 260.0
    y0, y1 = -260.0, 240.0
    z_fl = 24.0
    z_wain = 114.0
    z_eave = 296.0
    z_ridge = 570.0
    wall_t = 24.0

    # ==================== 1. DEEP SLOPED FIELDSTONE FOUNDATION PLINTH (ZERO COPLANAR OVERLAP!) ====================
    # Core footing stops strictly at Z = +18.0 cm (6.0 cm below interior floor & 4.0 cm below porch deck!)
    b.block("Plinth_Core", (0.0, -10.0, -111.0), (542.0, 522.0, 258.0), mat="Footing", bevel_cm=1.4, segments=1)
    # Perimeter chamfered flagstone water-table trim (top strictly at Z = +20.0 cm, split cleanly clear of front porch!)
    b.block("Plinth_Ledge_Rear", (0.0, y0 - 10.0, 16.0), (558.0, 22.0, 8.0), mat="Flagstone", bevel_cm=0.7, segments=1)
    for sx in (-1, 1):
        b.block(f"Plinth_Ledge_Side_{sx}", (sx * 268.0, -10.0, 16.0), (22.0, 514.0, 8.0), mat="Flagstone", bevel_cm=0.7, segments=1)
    # Projecting Normandy corner quoins (alternating long/short chamfered blocks)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx = sx * 260.0
            cy = y1 if sy > 0 else y0
            for qi in range(5):
                qz = z_fl + 14.0 + qi * 32.0
                qw = 34.0 if (qi % 2 == 0) else 26.0
                qd = 26.0 if (qi % 2 == 0) else 34.0
                b.block(f"Quoin_{sx}_{sy}_{qi}", (cx + sx * 4.5, cy + sy * 4.5, qz),
                        (qw, qd, 26.0), mat="Stone", bevel_cm=0.8, segments=1)

    # Interior oak floor joists (Z = 18.0..20.5) + oiled-oak floorboards (top strictly at Z = +24.0 cm!)
    n_boards = 16
    bw = 496.0 / n_boards
    for i in range(n_boards):
        bx = -248.0 + (i + 0.5) * bw
        b.plank(f"FloorBoard_{i}", (bx, -10.0, z_fl - 1.8), (bw - 0.7, 480.0, 3.6), mat="OiledOak", wear=0.07)
    b.add_collider((0.0, -10.0, 10.0), (532.0, 512.0, 28.0))  # Top strictly at Z = +24.0 cm!

    # ==================== 2. HALF-TIMBERED WALLS WITH DOORWAY & 4 LEADED WINDOWS ====================
    def wall_band(name, cx, cy, sx, sy, za, zb, mat):
        if zb - za > 2.0 and sx > 2.0 and sy > 2.0:
            b.block(name, (cx, cy, 0.5 * (za + zb)), (sx, sy, zb - za), mat=mat, bevel_cm=0.25, segments=1)

    front_segs = [
        (-260.0, -206.0, z_fl, z_wain, "Stone"), (-260.0, -206.0, z_wain, z_eave, "Lime"),
        (-206.0, -118.0, z_fl, 118.0,  "Stone"), (-206.0, -118.0, 212.0,  z_eave, "Lime"),
        (-118.0,  -64.0, z_fl, z_wain, "Stone"), (-118.0,  -64.0, z_wain, z_eave, "Lime"),
        ( -64.0,   64.0, 240.0, z_eave, "Lime"),
        (  64.0,  118.0, z_fl, z_wain, "Stone"), (  64.0,  118.0, z_wain, z_eave, "Lime"),
        ( 118.0,  206.0, z_fl, 118.0,  "Stone"), ( 118.0,  206.0, 212.0,  z_eave, "Lime"),
        ( 206.0,  260.0, z_fl, z_wain, "Stone"), ( 206.0,  260.0, z_wain, z_eave, "Lime"),
    ]
    for i, (xa, xb, za, zb, mat) in enumerate(front_segs):
        wall_band(f"FrontWall_{i}", 0.5 * (xa + xb), y1, xb - xa, wall_t, za, zb, mat)
    b.add_collider((-163.0, y1, 160.0), (194.0, 28.0, 272.0))
    b.add_collider((163.0,  y1, 160.0), (194.0, 28.0, 272.0))
    b.add_collider((0.0,    y1, 270.0), (136.0, 28.0, 56.0))

    # Doorway stone threshold (top at Z = +23.5 cm, cleanly meeting +24.0 interior floor & +22.2 porch!)
    b.block("Door_Threshold", (0.0, y1 + 4.0, 20.5), (144.0, 34.0, 6.0), mat="Flagstone", bevel_cm=0.5, segments=1)
    for sx in (-1, 1):
        b.block(f"Door_Jamb_{sx}", (sx * 68.0, y1, 134.0), (14.5, 30.5, 224.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.beam(f"Door_Brace_{sx}", (sx * 62.0, y1 + 2.0, 206.0), (sx * 32.0, y1 + 2.0, 238.0), 10.0, 12.0, mat="DarkWood")
        b.block(f"Door_IronBracket_{sx}", (sx * 68.0, y1 + 15.5, 244.0), (16.0, 2.0, 16.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
    b.block("Door_Lintel", (0.0, y1, 246.0), (170.0, 32.5, 16.0), mat="DarkWood", bevel_cm=0.4, segments=1)
    add_shuttered_window(b, "Win_FrontL", "Y", y1, +1, -162.0, 118.0, 212.0, 88.0, shutter_angles=(24.0, -18.0))
    add_shuttered_window(b, "Win_FrontR", "Y", y1, +1,  162.0, 118.0, 212.0, 88.0, shutter_angles=(18.0, -32.0))

    # Rear wall
    wall_band("RearWall_Stone", 0.0, y0, 520.0, wall_t, z_fl, z_wain, "Stone")
    wall_band("RearWall_Lime",  0.0, y0, 520.0, wall_t, z_wain, z_eave, "Lime")
    b.add_collider((0.0, y0, 160.0), (524.0, 28.0, 272.0))

    # Side walls + gables
    for sx, sname in ((-1, "West"), (1, "East")):
        wx = sx * 260.0
        side_segs = [
            (y0, -68.0, z_fl, z_wain, "Stone"), (y0, -68.0, z_wain, z_eave, "Lime"),
            (-68.0, 44.0, z_fl, 118.0, "Stone"), (-68.0, 44.0, 212.0, z_eave, "Lime"),
            (44.0, y1, z_fl, z_wain, "Stone"), (44.0, y1, z_wain, z_eave, "Lime"),
        ]
        for i, (ya, yb, za, zb, mat) in enumerate(side_segs):
            wall_band(f"Side_{sname}_{i}", wx, 0.5 * (ya + yb), wall_t, yb - ya, za, zb, mat)
        b.add_collider((wx, -10.0, 160.0), (28.0, 504.0, 272.0))
        add_shuttered_window(b, f"Win_{sname}", "X", wx, sx, -12.0, 118.0, 212.0, 112.0,
                             shutter_angles=(28.0 * sx, -22.0 * sx))
        add_prism_gable(b, f"Gable_{sname}", wx, y0 - 6.0, y1 + 6.0, z_eave, z_ridge, thick=22.0, mat="Lime")

    # Half-timber exterior framing + diagonal braces
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.block(f"CornerPost_{sx}_{sy}", (sx * 260.0, y1 if sy > 0 else y0, 160.0),
                    (29.0, 29.0, 276.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    for py in (y0, y1):
        b.block(f"WallPlate_Y_{py:.0f}", (0.0, py, z_eave - 5.0), (542.0, 29.0, 16.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    b.block(f"MidRail_Y_{y0:.0f}", (0.0, y0, z_wain), (536.0, 28.0, 13.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("MidRail_Front_L", (-168.0, y1, z_wain), (200.0, 28.0, 13.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("MidRail_Front_R", ( 168.0, y1, z_wain), (200.0, 28.0, 13.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for px in (x0, x1):
        b.block(f"WallPlate_X_{px:.0f}", (px, -10.0, z_eave - 5.0), (29.0, 520.0, 16.0), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.block(f"MidRail_X_{px:.0f}", (px, -10.0, z_wain), (28.0, 514.0, 13.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for px in (x0, x1):
        for sy in (-1, 1):
            ye = y1 - 12.0 if sy > 0 else y0 + 12.0
            b.beam(f"SideBrace_{px:.0f}_{sy}", (px, ye, z_wain + 6.0), (px, ye - sy * 88.0, z_eave - 10.0), 11.0, 27.5, mat="DarkWood")
    for rx in (-170.0, -45.0, 80.0, 195.0):
        b.block(f"RearStud_{rx:.0f}", (rx, y0, 0.5 * (z_wain + z_eave)), (13.0, 28.0, z_eave - z_wain - 4.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.beam("RearBrace_L", (-248.0, y0, z_wain + 6.0), (-170.0, y0, z_eave - 10.0), 11.0, 27.5, mat="DarkWood")
    b.beam("RearBrace_R", (248.0, y0, z_wain + 6.0), (195.0, y0, z_eave - 10.0), 11.0, 27.5, mat="DarkWood")

    # ==================== 3. CROOKED FIELDSTONE CHIMNEY STACK + CORBEL BELTS & CHIMNEY POTS ====================
    ch_x, ch_y = -96.0, y0 - 34.0
    b.block("Chimney_Base", (ch_x, ch_y, -35.0), (146.0, 96.0, 410.0), mat="Footing", bevel_cm=1.2, segments=1)
    b.block("Chimney_BeltLo", (ch_x, ch_y - 2.0, 172.0), (154.0, 102.0, 12.0), mat="Flagstone", bevel_cm=0.8, segments=1)
    b.block("Chimney_Mid", (ch_x - 3.0, ch_y - 4.0, 268.0), (118.0, 82.0, 196.0), mat="Stone", rot_deg=(0.0, -1.8, 0.0), bevel_cm=1.0, segments=1)
    b.block("Chimney_BeltHi", (ch_x - 6.0, ch_y - 5.0, 368.0), (124.0, 88.0, 10.0), mat="Flagstone", rot_deg=(0.0, -1.8, 0.0), bevel_cm=0.7, segments=1)
    b.block("Chimney_Upper", (ch_x - 9.0, ch_y - 6.0, 474.0), (88.0, 70.0, 232.0), mat="Stone", rot_deg=(1.2, -2.5, 0.0), bevel_cm=0.9, segments=1)
    b.block("Chimney_Crown", (ch_x - 14.0, ch_y - 6.0, 594.0), (108.0, 88.0, 18.0), mat="Flagstone", rot_deg=(1.2, -2.5, 0.0), bevel_cm=0.7, segments=1)
    # Twin octagonal stone/terracotta flue pots under forged rain hood
    for fl_dx in (-18.0, 18.0):
        b.lathe(f"ChimPot_{fl_dx:.0f}", (ch_x - 14.0 + fl_dx, ch_y - 6.0, 602.0), [
            (0.0, 13.5), (16.0, 11.5), (26.0, 12.8), (30.0, 10.5), (30.0, 0.0)
        ], mat="Footing", sides=8, cap_mat="Footing")
    for sx in (-36.0, 36.0):
        for sy in (-28.0, 28.0):
            b.block(f"ChimCapLeg_{sx:.0f}_{sy:.0f}", (ch_x - 14.0 + sx, ch_y - 6.0 + sy, 624.0),
                    (5.0, 5.0, 42.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
    b.block("ChimCap_Roof", (ch_x - 14.0, ch_y - 6.0, 648.0), (100.0, 82.0, 6.0), mat="ScaleIron", rot_deg=(4.0, -6.0, 0.0), bevel_cm=0.4, segments=1)
    b.add_collider((ch_x, ch_y, 200.0), (146.0, 96.0, 480.0))

    # ==================== 4. SCULPTED SWAYING MOSSY THATCH MAIN ROOF + INTERIOR OAK TRUSSES ====================
    # Main front roof stops cleanly at Y = +290 cm (eave_oh_front = 50 cm) so it integrates seamlessly
    # with the full-width Normandy Porch Roof below without drooping chalky thatch in front of the porch beam!
    roof_x0, roof_x1 = x0 - 66.0, x1 + 66.0
    mid_y = -10.0
    span_half = 250.0
    rise = z_ridge - z_eave

    def roof_z(x_val, dist_from_ridge, slope_run):
        u = (x_val - roof_x0) / (roof_x1 - roof_x0)
        t = dist_from_ridge / slope_run
        sag = -14.0 * math.sin(u * math.pi) * (1.0 - 0.35 * t)
        bell = 16.0 * (t ** 2.4)
        base_z = z_ridge - (dist_from_ridge / span_half) * rise
        return base_z + sag + bell

    nu, nv = 13, 9
    for side, eave_oh in ((-1, 88.0), (1, 52.0)):
        slope_run = span_half + eave_oh
        grid = []
        for i in range(nu):
            xv = roof_x0 + (roof_x1 - roof_x0) * (i / (nu - 1))
            row = []
            for j in range(nv):
                d = 2.0 + (slope_run - 2.0) * (j / (nv - 1))
                yv = mid_y + side * d
                zv = roof_z(xv, d, slope_run) + 16.0
                row.append((xv, yv, zv))
            grid.append(row)
        b.thick_grid(f"ThatchSlope_{side}", grid, thick_cm=24.0, mat="MossyThatch", rim_mat="MossyThatch", uv_scale_cm=165.0)
        b.add_collider((0.0, mid_y + side * (span_half * 0.54), z_eave + rise * 0.48 + 18.0),
                       (roof_x1 - roof_x0, slope_run, 28.0))
        # Dark-oak eaves fascia board under each main roof edge (clean shadow line!)
        ey = mid_y + side * (slope_run - 4.0)
        ez = roof_z(0.0, slope_run - 4.0, slope_run) + 2.0
        b.block(f"MainEaveFascia_{side}", (0.0, ey, ez), (roof_x1 - roof_x0, 5.5, 16.0),
                mat="DarkWood", bevel_cm=0.3, segments=1)

    ridge_pts = [
        (roof_x0 - 8.0 + (roof_x1 - roof_x0 + 16.0) * (k / 14.0), mid_y,
         roof_z(roof_x0 + (roof_x1 - roof_x0) * (k / 14.0), 0.0, span_half + 70.0) + 28.0)
        for k in range(15)
    ]
    b.tube("Thatch_RidgeRoll", ridge_pts, radius_cm=18.0, mat="MossyThatch", sides=10, cyclic=False)

    # Exposed interior oak roof trusses + ridge beam + purlins + crossed gable bargeboards
    b.block("Roof_RidgeBeam", (0.0, mid_y, z_ridge - 14.0), (roof_x1 - roof_x0 - 16.0, 15.0, 22.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    for side in (-1, 1):
        b.block(f"Roof_Purlin_{side}", (0.0, mid_y + side * 135.0, z_eave + rise * 0.46 - 10.0),
                (roof_x1 - roof_x0 - 16.0, 13.0, 15.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    for ti, tx in enumerate((-235.0, -78.0, 78.0, 235.0)):
        b.block(f"Truss_Tie_{ti}", (tx, mid_y, z_eave - 8.0), (16.0, 488.0, 18.0), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.block(f"Truss_KP_{ti}", (tx, mid_y, z_eave + rise * 0.48), (13.0, 13.0, rise - 24.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        for side, eave_oh in ((-1, 88.0), (1, 52.0)):
            sr = span_half + eave_oh
            b.beam(f"Truss_Raf_{ti}_{side}",
                   (tx, mid_y + side * (sr - 12.0), roof_z(tx, sr - 12.0, sr) - 4.0),
                   (tx, mid_y + side * 6.0, z_ridge - 14.0), 11.0, 13.0, mat="DarkWood")
            b.beam(f"Truss_Strut_{ti}_{side}",
                   (tx, mid_y + side * 6.0, z_eave + 8.0),
                   (tx, mid_y + side * 135.0, z_eave + rise * 0.46 - 12.0), 9.5, 11.0, mat="DarkWood")
    for gx in (roof_x0 + 12.0, roof_x1 - 12.0):
        for side, eave_oh in ((-1, 88.0), (1, 52.0)):
            sr = span_half + eave_oh
            b.beam(f"Barge_{gx:.0f}_{side}",
                   (gx, mid_y + side * (sr + 4.0), roof_z(gx, sr, sr) + 4.0),
                   (gx, mid_y - side * 24.0, z_ridge + 32.0), 8.0, 18.0, mat="DarkWood")

    # ==================== 5. ZERO-Z-FIGHT PORCH DECK, MASONRY STAIRS & FULL NORMANDY PORCH ROOF ====================
    py0, py1 = y1 + 12.0, y1 + 156.0  # Y in [252..396]
    # Deep porch masonry apron stops STRICTLY at Z = +16.0 cm (3.5 cm below oak deck planks!)
    b.block("Porch_Plinth", (0.0, 0.5 * (py0 + py1), -102.0), (468.0, py1 - py0, 236.0), mat="Footing", bevel_cm=1.0, segments=1)
    # Front stone plinth water-table cap under porch rim (top Z = 16.5, strictly clear of planks & steps!)
    b.block("Porch_PlinthCap", (0.0, py1 + 2.0, 14.5), (474.0, 10.0, 5.0), mat="Flagstone", bevel_cm=0.5, segments=1)
    # 5 Dark-Oak timber porch joists seated between plinth (Z=16.0) & deck planks (Z=19.5)
    for jx in (-214.0, -108.0, 0.0, 108.0, 214.0):
        b.block(f"PorchJoist_{jx:.0f}", (jx, 0.5 * (py0 + py1), 17.8), (11.0, py1 - py0 - 6.0, 3.6), mat="DarkWood", bevel_cm=0.2, segments=1)
    # 9 weathered oak porch deck planks (Z in [19.6..22.2], crisp 0.7 cm plank shadow seams!)
    for pi in range(9):
        py_c = py0 + 8.0 + pi * ((py1 - py0 - 12.0) / 8.0)
        b.plank(f"PorchDeck_{pi}", (0.0, py_c, 20.9), (464.0, 14.8, 2.6), mat="Oak", wear=0.14)
    # Solid front timber deck edge nosing board
    b.block("PorchDeck_Nos", (0.0, py1 + 1.5, 20.8), (468.0, 6.0, 4.2), mat="DarkWood", bevel_cm=0.35, segments=1)
    b.add_collider((0.0, 0.5 * (py0 + py1), 8.2), (468.0, py1 - py0 + 4.0, 28.0))  # Top strictly at Z = +22.2 cm!

    # --- 4 ZERO-Z-FIGHT STEPPED NORMANDY STONE STAIRS + FLANKING MASONRY CHEEK WALLS ---
    # Non-overlapping Y intervals: [396..430], [430..464], [464..498], [498..536]
    # Base masonry stops STRICTLY 6.4 cm BELOW sz_top; 3 hand-laid Flagstone treads span [sz_top-6.0 .. sz_top]
    # with a +3.0 cm forward bullnose overhang (zero coplanar faces anywhere!).
    stair_slices = [
        (396.0, 430.0,  11.0, 198.0),
        (430.0, 464.0,  -3.5, 204.0),
        (464.0, 498.0, -18.5, 210.0),
        (498.0, 536.0, -34.0, 218.0),
    ]
    for si, (ya, yb, sz_top, sw) in enumerate(stair_slices):
        sy_c = 0.5 * (ya + yb)
        sd = yb - ya
        # Riser/core masonry: strictly inset 0.4 cm below tread bottom & 0.2 cm inside Y slice
        base_top = sz_top - 6.4
        base_bot = -148.0
        base_h = base_top - base_bot
        b.block(f"PorchStep_Base_{si}", (0.0, sy_c, base_bot + base_h * 0.5),
                (sw, sd - 0.4, base_h), mat="Footing", bevel_cm=0.5, segments=1)
        # 3 hand-laid Flagstone tread slabs with 0.8 cm mortar shadow gaps & +2.8 cm forward nosing lip!
        slab_w = (sw + 2.0) / 3.0
        tread_y_c = sy_c + 1.4
        tread_d = sd + 2.8
        for ti in range(3):
            tx = -sw * 0.5 - 1.0 + (ti + 0.5) * slab_w
            b.block(f"PorchStep_Tread_{si}_{ti}", (tx, tread_y_c, sz_top - 3.0),
                    (slab_w - 0.9, tread_d - 0.4, 6.0), mat="Flagstone", bevel_cm=0.65, segments=1)
        b.add_collider((0.0, sy_c + 1.0, sz_top - 15.0), (sw + 4.0, sd + 2.0, 30.0))

    # Flanking stepped Normandy masonry cheek walls along both sides of stairs (X = ±114 cm, zero overlap with steps!)
    for sx in (-1, 1):
        # Upper cheek tier (Y in [398..466], top Z = +26 cm)
        b.block(f"StepCheek_Up_{sx}", (sx * 116.0, 432.0, -61.0), (26.0, 68.0, 174.0), mat="Stone", bevel_cm=0.8, segments=1)
        b.block(f"StepCheekCap_Up_{sx}", (sx * 116.0, 432.0, 29.2), (31.0, 72.0, 6.0), mat="Flagstone", bevel_cm=0.7, segments=1)
        # Lower cheek tier (Y in [466..540], top Z = -2 cm)
        b.block(f"StepCheek_Lo_{sx}", (sx * 120.0, 503.0, -75.0), (26.0, 74.0, 146.0), mat="Stone", bevel_cm=0.8, segments=1)
        b.block(f"StepCheekCap_Lo_{sx}", (sx * 120.0, 503.0, 1.2), (31.0, 78.0, 6.0), mat="Flagstone", bevel_cm=0.7, segments=1)
        b.add_collider((sx * 118.0, 468.0, -10.0), (30.0, 144.0, 84.0))

    # --- 4 HEAVY NORMANDY PORCH COLUMNS + STONE PLINTHS + IRON SHOES + CAPITALS + DIAMOND RAILINGS ---
    post_xs = (-216.0, -86.0, 86.0, 216.0)
    post_y = py1 - 12.0  # Y = 384
    beam_z = 250.0       # Center of main porch header beam (Z in [241..259])
    for px in post_xs:
        # Beveled fieldstone pier plinth (Z in [22.2..40.2]) + forged iron column shoe collar
        b.block(f"PorchPier_{px:.0f}", (px, post_y, 31.2), (25.0, 25.0, 18.0), mat="Stone", bevel_cm=0.8, segments=1)
        b.block(f"PorchPierCap_{px:.0f}", (px, post_y, 41.4), (27.5, 27.5, 2.8), mat="Flagstone", bevel_cm=0.35, segments=1)
        b.block(f"PorchIronShoe_{px:.0f}", (px, post_y, 46.5), (18.8, 18.8, 7.5), mat="ScaleIron", bevel_cm=0.2, segments=1)
        # Heavy chamfered dark-oak column (Z in [43.0..241.0]) + molded timber capital bolster
        b.block(f"PorchPost_{px:.0f}", (px, post_y, 142.0), (16.5, 16.5, 198.0), mat="DarkWood", bevel_cm=0.4, segments=1)
        b.block(f"PorchCap_{px:.0f}", (px, post_y, 237.0), (22.0, 22.0, 8.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.add_collider((px, post_y, 138.0), (22.0, 22.0, 232.0))
        # Full tie-beam from cottage front wall (Y=242) to porch post (Y=384) + diagonal knee braces + iron strap
        b.block(f"PorchTieY_{px:.0f}", (px, 313.0, beam_z), (14.5, 144.0, 16.5), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.beam(f"PorchBraceY_{px:.0f}", (px, post_y - 4.0, 198.0), (px, post_y - 52.0, beam_z - 4.0), 8.8, 9.5, mat="DarkWood")
        b.beam(f"PorchWallBraceY_{px:.0f}", (px, y1 + 10.0, 198.0), (px, y1 + 56.0, beam_z - 4.0), 8.8, 9.5, mat="DarkWood")
        b.block(f"PorchStrap_{px:.0f}", (px, post_y + 9.2, beam_z), (18.0, 2.0, 14.0), mat="ScaleIron", bevel_cm=0.15, segments=1)

    # Full-width porch header beam + entry knee braces + diamond-braced Normandy porch railings
    b.block("Porch_Beam", (0.0, post_y, beam_z), (468.0, 18.0, 18.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    # Wall ledger beam anchored across cottage front wall supporting porch rafters cleanly
    b.block("Porch_WallLedger", (0.0, y1 + 14.0, 308.0), (484.0, 14.0, 16.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    for sx in (-1, 1):
        b.beam(f"PorchBraceX_In_{sx}", (sx * 86.0, post_y, 200.0), (sx * 40.0, post_y, beam_z - 5.0), 9.0, 10.0, mat="DarkWood")
        b.beam(f"PorchBraceX_Out_{sx}", (sx * 216.0, post_y, 204.0), (sx * 176.0, post_y, beam_z - 5.0), 8.5, 9.5, mat="DarkWood")
        # Front porch railings (X in [±95..±207], leaving wide 172 cm center opening!)
        b.block(f"PorchRailTop_F_{sx}", (sx * 151.0, post_y, 106.0), (118.0, 10.5, 7.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.block(f"PorchRailBot_F_{sx}", (sx * 151.0, post_y, 44.0),  (118.0, 7.5, 6.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        for bi in range(4):
            bx = sx * (106.0 + bi * 30.0)
            b.block(f"PorchBal_F_{sx}_{bi}", (bx, post_y, 75.0), (5.5, 5.5, 57.0), mat="Oak", bevel_cm=0.2, segments=1)
        # Subtle diagonal cross brace on front rail panel for richer Normandy silhouette
        b.beam(f"PorchRailDiag_F_{sx}", (sx * 98.0, post_y, 48.0), (sx * 204.0, post_y, 102.0), 4.2, 4.2, mat="DarkWood")
        # Side porch railings (Y in [250..374])
        b.block(f"PorchRailTop_S_{sx}", (sx * 216.0, 0.5 * (y1 + post_y), 106.0), (10.5, post_y - y1 - 12.0, 7.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.block(f"PorchRailBot_S_{sx}", (sx * 216.0, 0.5 * (y1 + post_y), 44.0),  (7.5, post_y - y1 - 12.0, 6.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        for bi in range(4):
            by = y1 + 26.0 + bi * 31.0
            b.block(f"PorchBal_S_{sx}_{bi}", (sx * 216.0, by, 75.0), (5.5, 5.5, 57.0), mat="Oak", bevel_cm=0.2, segments=1)
        b.beam(f"PorchRailDiag_S_{sx}", (sx * 216.0, y1 + 18.0, 48.0), (sx * 216.0, post_y - 14.0, 102.0), 4.2, 4.2, mat="DarkWood")
        b.add_collider((sx * 151.0, post_y, 68.0), (124.0, 14.0, 90.0))
        b.add_collider((sx * 216.0, 0.5 * (y1 + post_y), 68.0), (14.0, post_y - y1, 90.0))

    # --- FULL-WIDTH NORMANDY TIMBER-FRAMED PORCH ROOF (DARK-OAK RAFTERS + PLANK SOFFIT + THATCH) ---
    # Slopes smoothly from Cottage Wall Ledger (Y=242, Z=318) -> across Porch Beam (Y=384, Z=259) -> Eave (Y=426, Z=241.5)!
    pr_y0, pr_y1 = 236.0, 426.0
    pr_z0, pr_z1 = 320.5, 241.5
    pr_x0, pr_x1 = -256.0, 256.0

    def porch_roof_z(yv):
        t = (yv - pr_y0) / (pr_y1 - pr_y0)
        return pr_z0 + (pr_z1 - pr_z0) * t

    # 9 Exposed dark-oak porch rafters resting directly atop Porch_Beam (visible & grounded from below!)
    for rx in (-224.0, -168.0, -112.0, -56.0, 0.0, 56.0, 112.0, 168.0, 224.0):
        b.beam(f"PorchRafter_{rx:.0f}",
               (rx, pr_y0 + 2.0, porch_roof_z(pr_y0 + 2.0) - 5.0),
               (rx, pr_y1 - 2.0, porch_roof_z(pr_y1 - 2.0) - 5.0),
               8.5, 11.5, mat="DarkWood")
    # Dark-oak timber soffit sheathing layer directly on top of rafters (eliminates pale thatch underside!)
    soffit_grid = []
    for i in range(6):
        xv = pr_x0 + (pr_x1 - pr_x0) * (i / 5.0)
        row = []
        for j in range(5):
            yv = pr_y0 + (pr_y1 - pr_y0) * (j / 4.0)
            row.append((xv, yv, porch_roof_z(yv) + 3.0))
        soffit_grid.append(row)
    b.thick_grid("PorchRoof_Soffit", soffit_grid, thick_cm=4.5, mat="DarkWood", rim_mat="DarkWood", uv_scale_cm=140.0)
    # Dark mossy thatch layer cleanly seated atop dark-oak sheathing (recessed behind dark-oak front fascia!)
    pthatch_grid = []
    for i in range(9):
        xv = (pr_x0 - 4.0) + (pr_x1 - pr_x0 + 8.0) * (i / 8.0)
        row = []
        for j in range(6):
            yv = (pr_y0 - 16.0) + (pr_y1 - 1.5 - (pr_y0 - 16.0)) * (j / 5.0)
            t = (yv - pr_y0) / (pr_y1 - pr_y0)
            bell = 4.0 * (max(0.0, t) ** 2.2)
            row.append((xv, yv, porch_roof_z(yv) + 20.0 + bell))
        pthatch_grid.append(row)
    b.thick_grid("PorchRoof_Thatch", pthatch_grid, thick_cm=16.0, mat="MossyThatch", rim_mat="DarkWood", uv_scale_cm=165.0)
    # Tall crisp dark-oak fascia board concealing front thatch cut edge + side rake bargeboards
    b.block("PorchRoof_FrontFascia", (0.0, pr_y1 + 0.5, pr_z1 + 8.5), (pr_x1 - pr_x0 + 10.0, 6.0, 24.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    b.block("PorchRoof_FrontDrip", (0.0, pr_y1 + 2.5, pr_z1 + 20.0), (pr_x1 - pr_x0 + 12.0, 4.5, 4.5), mat="DarkWood", bevel_cm=0.25, segments=1)
    for sx in (-1, 1):
        b.beam(f"PorchRoof_SideBarge_{sx}",
               (sx * (pr_x1 - 1.0), pr_y0, pr_z0 + 12.0),
               (sx * (pr_x1 - 1.0), pr_y1 + 2.0, pr_z1 + 10.0), 6.5, 22.0, mat="DarkWood")

    # --- STRUCTURALLY SEATED NORMANDY ENTRY GABLE PEDIMENT DIRECTLY ON TOP OF PORCH BEAM (ZERO GAP!) ---
    # Spans X in [-106..+106] right over the twin center entry posts (X = ±86), flush on top of Porch_Beam (Z = 259)!
    gb_hw = 104.0
    gb_z0 = beam_z + 9.0   # 259.0 cm -> sits SOLIDLY on top of Porch_Beam!
    gb_z1 = 342.0          # Clean classic ~39 deg Normandy pediment pitch
    gb_y_face = post_y     # Y = 384.0 cm -> directly above Porch_Beam & entry posts!
    gb_y_back = 218.0      # Runs cleanly back into main cottage roof slope!
    gb_y_eave = 428.0      # Crisp 44 cm overhang over front steps!

    # Closed triangular aged-plaster pediment infill flush up into gable soffit (zero sky slit!)
    g_ht = 9.0
    g_pts = [
        (-gb_hw + 2.0, gb_y_face - g_ht, gb_z0 - 2.0), (gb_hw - 2.0, gb_y_face - g_ht, gb_z0 - 2.0), (0.0, gb_y_face - g_ht, gb_z1 + 4.0),
        (-gb_hw + 2.0, gb_y_face + g_ht, gb_z0 - 2.0), (gb_hw - 2.0, gb_y_face + g_ht, gb_z0 - 2.0), (0.0, gb_y_face + g_ht, gb_z1 + 4.0),
    ]
    g_faces = [
        (0, 1, 2), (3, 5, 4),
        (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0),
    ]
    g_obj = b._new_mesh_obj("PorchGable_Pediment", g_pts, g_faces, "Lime")
    b._bake_smooth(g_obj, 35.0)
    b._uv_box(g_obj, long_axis=2)
    # Half-timber pediment framing: base sill tie, center king-post & twin diagonal V-struts!
    b.block("PorchGable_Tie", (0.0, gb_y_face, gb_z0 + 4.5), (gb_hw * 2.0, 20.0, 11.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    b.block("PorchGable_KingPost", (0.0, gb_y_face, 0.5 * (gb_z0 + gb_z1)), (12.0, 20.5, gb_z1 - gb_z0 - 4.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for sx in (-1, 1):
        b.beam(f"PorchGable_Strut_{sx}", (0.0, gb_y_face, gb_z0 + 10.0), (sx * 52.0, gb_y_face, gb_z0 + 42.0), 8.5, 19.5, mat="DarkWood")
    # Dark-oak gable roof soffit sheathing + mossy thatch pitched cap + carved bargeboards + ridge finial!
    for side in (-1, 1):
        s_grid = []
        t_grid = []
        for i in range(6):
            yv = gb_y_back + (gb_y_eave - gb_y_back) * (i / 5.0)
            s_row = []
            t_row = []
            for j in range(5):
                u = j / 4.0
                xv = side * (1.5 + (gb_hw + 14.0) * u)
                zv_base = gb_z1 - (gb_z1 - (gb_z0 - 10.0)) * u
                s_row.append((xv, yv, zv_base + 3.0))
                t_row.append((xv, yv, zv_base + 19.5 + 3.5 * (u ** 2.0)))
            s_grid.append(s_row)
            t_grid.append(t_row)
        b.thick_grid(f"PorchGable_Soffit_{side}", s_grid, thick_cm=4.5, mat="DarkWood", rim_mat="DarkWood", uv_scale_cm=140.0)
        b.thick_grid(f"PorchGable_Thatch_{side}", t_grid, thick_cm=16.0, mat="MossyThatch", rim_mat="DarkWood", uv_scale_cm=165.0)
        b.beam(f"PorchGable_Barge_{side}",
               (side * (gb_hw + 14.0), gb_y_eave - 0.5, gb_z0 - 2.0),
               (-side * 8.0, gb_y_eave - 0.5, gb_z1 + 19.0), 7.5, 19.0, mat="DarkWood")
        b.beam(f"PorchGable_Purlin_{side}",
               (side * (gb_hw * 0.52), gb_y_face, 0.5 * (gb_z0 + gb_z1) - 4.0),
               (side * (gb_hw * 0.52), gb_y_eave - 4.0, 0.5 * (gb_z0 + gb_z1) - 4.0), 8.0, 9.0, mat="DarkWood")
    b.tube("PorchGable_Ridge", [(0.0, gb_y_back - 6.0, gb_z1 + 22.0), (0.0, gb_y_eave + 4.0, gb_z1 + 22.0)],
           radius_cm=12.0, mat="MossyThatch", sides=8)
    # Turned dark-oak gable drop finial & forged iron collar at apex
    b.lathe("PorchGable_Finial", (0.0, gb_y_eave - 2.0, gb_z1 + 6.0), [
        (-16.0, 0.0), (-12.0, 3.8), (-4.0, 2.6), (12.0, 3.5), (26.0, 5.2), (38.0, 2.2), (48.0, 0.0)
    ], mat="DarkWood", sides=8, cap_mat="DarkWood")

    # Forged iron lantern bracket on front-right entry post (holds Quixel Hanging Iron Lamp!)
    b.beam("PorchLanternArm", (86.0, post_y + 4.0, 232.0), (86.0, post_y + 52.0, 240.0), 3.6, 3.6, mat="ScaleIron")
    b.beam("PorchLanternBrace", (86.0, post_y + 4.0, 204.0), (86.0, post_y + 38.0, 237.0), 2.8, 2.8, mat="ScaleIron")
    b.ring_torus("PorchLanternHook", (86.0, post_y + 50.0, 234.0), 4.0, 1.0, mat="ScaleIron", axis="X")

    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.55, 0.28))


def build_cauldron_rig() -> dict:
    """SM_WitchHut_CauldronRig_R2: Forged iron tripod + hearth grate + riveted straps + 16 beveled firepit stones."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_CauldronRig_R2", seed=20261129, ground_mud_cm=55.0)

    # 1. 16 hand-laid beveled mossy stone firepit curb blocks (R = 84 cm, deep skirt!)
    n_stones = 16
    for i in range(n_stones):
        ang = (i + 0.25) * math.tau / n_stones
        r = 83.5 + (i % 2) * 2.5
        sx = r * math.cos(ang)
        sy = r * math.sin(ang)
        top_z = 13.5 + (i % 3) * 2.0
        h_stone = top_z + 82.0
        w_stone = 31.0 + (i % 2) * 4.0
        b.block(f"FireStone_{i}", (sx, sy, top_z - h_stone * 0.5),
                (w_stone, 23.0, h_stone), mat="Stone", rot_deg=(0.0, 0.0, math.degrees(ang) + 90.0),
                bevel_cm=3.2, segments=2)
    b.lathe("Firepit_Floor", (0.0, 0.0, 0.0),
            [(-95.0, 88.0), (2.0, 80.0), (6.5, 68.0), (6.5, 0.0)], mat="Footing", sides=16)
    # Forged iron fire-grate bars inside hearth bed (Z = 8.5 cm)
    for gi in range(-2, 3):
        span = 2.0 * math.sqrt(max(100.0, 58.0 * 58.0 - (gi * 18.0) ** 2))
        b.block(f"FireGrate_{gi}", (0.0, gi * 18.0, 8.5), (span, 2.8, 2.4), mat="ScaleIron", bevel_cm=0.2, segments=1)
    for gx in (-28.0, 28.0):
        b.block(f"FireGrateCross_{gx:.0f}", (gx, 0.0, 7.2), (3.2, 102.0, 2.2), mat="ScaleIron", bevel_cm=0.2, segments=1)

    # 2. Heavy forged wrought-iron 3-leg tripod converging at Z=224 cm
    apex_z = 224.0
    for k in range(3):
        ang = math.radians(30.0 + k * 120.0)
        ca, sa = math.cos(ang), math.sin(ang)
        pts = [
            (ca * 108.0, sa * 108.0, -55.0),
            (ca * 104.0, sa * 104.0, 12.0),
            (ca * 92.0,  sa * 92.0,  78.0),
            (ca * 58.0,  sa * 58.0,  158.0),
            (ca * 16.0,  sa * 16.0,  apex_z - 4.0),
            (ca * 10.0,  sa * 10.0,  apex_z + 18.0),
        ]
        b.tube(f"TripodLeg_{k}", pts, radius_cm=[4.2, 3.8, 3.3, 2.9, 2.5, 1.8], mat="ScaleIron", sides=8)
        b.block(f"TripodFootPad_{k}", (ca * 105.0, sa * 105.0, -14.0), (26.0, 26.0, 54.0),
                mat="Footing", rot_deg=(0.0, 0.0, math.degrees(ang)), bevel_cm=1.0, segments=1)
        b.ring_torus(f"TripodFootCollar_{k}", (ca * 104.0, sa * 104.0, 15.0), 5.2, 1.4, mat="AntiqueBronze", axis="Z")
        b.ring_torus(f"TripodCollar_{k}", (ca * 76.0, sa * 76.0, 118.0), 4.4, 1.3, mat="AntiqueBronze", axis="Z")
    b.ring_torus("TripodApexRing", (0.0, 0.0, apex_z - 4.0), 15.5, 2.6, mat="ScaleIron", axis="Z", major_segs=18)
    b.ring_torus("TripodApexBand", (0.0, 0.0, apex_z + 2.0), 13.0, 1.8, mat="AntiqueBronze", axis="Z", major_segs=18)
    for ci in range(6):
        cz = apex_z - 14.0 - ci * 17.5
        b.ring_torus(f"ChainLink_{ci}", (0.0, 0.0, cz), 6.2, 1.5, mat="ScaleIron",
                     axis="X" if (ci % 2 == 0) else "Y", major_segs=14)
    b.tube("PotHook", [(0.0, 0.0, 118.0), (0.0, 0.0, 98.0), (0.0, 8.0, 92.0), (0.0, 10.0, 102.0)],
           radius_cm=1.9, mat="ScaleIron", sides=8)
    bail_pts = [
        (-49.0, 0.0, 82.0), (-42.0, 0.0, 95.0), (-22.0, 0.0, 103.0), (0.0, 0.0, 105.0),
        (22.0, 0.0, 103.0), (42.0, 0.0, 95.0), (49.0, 0.0, 82.0),
    ]
    b.tube("CauldronBailArch", bail_pts, radius_cm=1.7, mat="ScaleIron", sides=8)

    b.add_collider((0.0, 0.0, 62.0), (168.0, 168.0, 136.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.52, 0.25))


def build_cauldron_liquid() -> dict:
    """SM_WitchHut_CauldronLiquid_R2: Watertight domed brew surface disc (R=39 cm)."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_CauldronLiquid_R2", seed=20261130, ground_mud_cm=0.0)
    b.lathe("PoisonMeniscus", (0.0, 0.0, 0.0), [
        (-5.0, 0.0), (-5.0, 36.0), (-1.0, 39.5), (1.8, 36.5), (3.4, 24.0), (4.2, 10.0), (4.5, 0.0)
    ], mat="PoisonBrew", sides=28, cap_mat="PoisonBrew")
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.55))


def build_cage_base() -> dict:
    """SM_WitchHut_CageBase_R2: Sculpted octagonal dais + 2 stone entry steps + 6 carved octagonal runestone obelisks."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_CageBase_R2", seed=20261131, ground_mud_cm=60.0)

    # 1. Deep-buried stepped octagonal dais (top surface strictly at Z = +19.2 cm; coping & floor slabs cleanly above!)
    b.lathe("Dais_DeepPlinth", (0.0, 0.0, 0.0), [
        (-210.0, 236.0), (0.0, 224.0), (10.5, 218.0), (10.5, 196.0), (19.6, 192.0), (19.6, 0.0)
    ], mat="Footing", sides=8, cap_mat="Flagstone")
    # Carved octagonal coping stones around rim (top strictly at Z = +20.4 cm, zero coplanar overlap with dais core!)
    for k in range(8):
        a0 = (k + 0.5) * math.tau / 8.0
        b.block(f"DaisRim_{k}", (188.0 * math.cos(a0), 188.0 * math.sin(a0), 17.8),
                (22.0, 148.0, 5.2), mat="Flagstone", rot_deg=(0.0, 0.0, math.degrees(a0)),
                bevel_cm=0.8, segments=1)
    # Recessed weathered antique-bronze ritual ring inlaid cleanly on dais floor (muted bronze — NOT bright neon cyan!)
    b.ring_torus("RitualFloorRing", (0.0, 0.0, 20.1), 132.0, 1.8, mat="AntiqueBronze", axis="Z", major_segs=36, minor_segs=8)
    b.ring_torus("RitualInnerRing", (0.0, 0.0, 20.0), 118.0, 0.9, mat="ScaleIron", axis="Z", major_segs=32, minor_segs=6)

    # 2 wide carved stone entry steps on local +X axis (world +18 deg — centered directly in the wide 60 deg gap
    # between Obelisk #5 (-30 deg) & Obelisk #0 (+30 deg) for smooth Researcher & player step-up!)
    b.block("DaisStep_UpBase", (208.0, 0.0, -52.0), (26.0, 118.0, 118.0), mat="Footing", bevel_cm=0.6, segments=1)
    b.block("DaisStep_UpTread", (209.5, 0.0, 10.5), (29.0, 122.0, 5.4), mat="Flagstone", bevel_cm=0.7, segments=1)
    b.block("DaisStep_LoBase", (236.0, 0.0, -61.0), (26.0, 128.0, 118.0), mat="Footing", bevel_cm=0.6, segments=1)
    b.block("DaisStep_LoTread", (237.5, 0.0, 1.5), (29.0, 132.0, 5.4), mat="Flagstone", bevel_cm=0.7, segments=1)
    b.add_collider((218.0, 0.0, 4.0), (60.0, 130.0, 24.0))

    # 2. 6 Sculpted Octagonal Normandy Runestone Obelisks at R = 176 cm (dramatically richer silhouettes!)
    for k in range(6):
        ang = math.radians(30.0 + k * 60.0)
        ox, oy = 176.0 * math.cos(ang), 176.0 * math.sin(ang)
        deg = math.degrees(ang)
        b.push_xform((ox, oy, 20.0), (0.0, 0.0, deg))
        # Double-stepped beveled stone plinth + chamfered drip cap
        b.block(f"ObPlinthLo_{k}", (0.0, 0.0, 6.0), (46.0, 46.0, 12.0), mat="Footing", bevel_cm=1.1, segments=1)
        b.block(f"ObPlinthHi_{k}", (0.0, 0.0, 17.5), (38.0, 38.0, 11.0), mat="Flagstone", bevel_cm=0.9, segments=1)
        # 8-sided chamfered tapered Normandy runestone monolith shaft
        b.lathe(f"ObShaft_{k}", (0.0, 0.0, 23.0), [
            (0.0, 18.8), (18.0, 17.6), (62.0, 15.8), (102.0, 13.8), (114.0, 15.2), (120.0, 12.0), (128.0, 0.0)
        ], mat="Stone", sides=8, rot_deg=(0.0, 0.0, 22.5), cap_mat="Stone")
        # Carved 8-sided overhanging stone capital cornice + flush 8-sided antique-bronze binding collars (zero square corners!)
        b.lathe(f"ObCornice_{k}", (0.0, 0.0, 128.0), [
            (0.0, 14.2), (1.8, 18.8), (6.4, 18.8), (7.6, 15.2), (7.6, 0.0)
        ], mat="Flagstone", sides=8, rot_deg=(0.0, 0.0, 22.5), cap_mat="Flagstone")
        b.lathe(f"ObBandLo_{k}", (0.0, 0.0, 43.0), [
            (0.0, 17.6), (0.6, 18.8), (5.0, 18.8), (5.6, 17.4)
        ], mat="AntiqueBronze", sides=8, rot_deg=(0.0, 0.0, 22.5), cap_mat="AntiqueBronze")
        b.lathe(f"ObBandHi_{k}", (0.0, 0.0, 107.0), [
            (0.0, 14.8), (0.6, 16.0), (4.6, 16.0), (5.2, 14.6)
        ], mat="AntiqueBronze", sides=8, rot_deg=(0.0, 0.0, 22.5), cap_mat="AntiqueBronze")
        # 8 forged iron rivet studs seated cleanly on the octagonal bronze collar flats
        for ri in range(8):
            ra = ri * math.tau / 8.0
            b.block(f"ObRivetLo_{k}_{ri}", (17.5 * math.cos(ra), 17.5 * math.sin(ra), 45.8), (1.8, 1.8, 1.8), mat="ScaleIron", rot_deg=(0.0, 0.0, math.degrees(ra)), bevel_cm=0.2, segments=1)
            b.block(f"ObRivetHi_{k}_{ri}", (14.8 * math.cos(ra), 14.8 * math.sin(ra), 109.6), (1.6, 1.6, 1.6), mat="ScaleIron", rot_deg=(0.0, 0.0, math.degrees(ra)), bevel_cm=0.2, segments=1)
        # Deeply framed forged-iron rune bezel + sculpted bronze/copper rune sigil bars on inner & outer faces
        for sx in (-1, 1):
            b.block(f"ObRuneFrame_{k}_{sx}", (sx * 14.0, 0.0, 78.0), (2.8, 12.0, 46.0), mat="ScaleIron", bevel_cm=0.35, segments=1)
            b.block(f"ObRuneBack_{k}_{sx}", (sx * 14.8, 0.0, 78.0), (1.6, 8.2, 39.0), mat="Footing", bevel_cm=0.15, segments=1)
            # Sculpted arcane rune glyph inset (vertical spine + twin chevrons in warm muted RuneCopper)
            b.block(f"ObRuneSpine_{k}_{sx}", (sx * 15.5, 0.0, 78.0), (1.4, 2.2, 33.0), mat="RuneCopper", bevel_cm=0.15, segments=1)
            b.beam(f"ObRuneArmA_{k}_{sx}", (sx * 15.6, -3.2, 86.0), (sx * 15.6, 3.2, 92.0), 1.4, 1.8, mat="RuneCopper")
            b.beam(f"ObRuneArmB_{k}_{sx}", (sx * 15.6, -3.2, 70.0), (sx * 15.6, 3.2, 64.0), 1.4, 1.8, mat="RuneCopper")
        # Faceted smoky crystal spire cradled in 4 forged wrought-iron crown prongs atop stone capital
        b.lathe(f"ObCrystal_{k}", (0.0, 0.0, 134.0), [
            (0.0, 4.2), (8.0, 7.6), (22.0, 6.2), (34.0, 0.0)
        ], mat="Crystal", sides=6, cap_mat="Crystal")
        b.ring_torus(f"ObCrownBase_{k}", (0.0, 0.0, 136.0), 8.2, 1.4, mat="AntiqueBronze", axis="Z", major_segs=12)
        for pi in range(4):
            pa = pi * math.tau / 4.0 + math.radians(45.0)
            b.beam(f"ObProng_{k}_{pi}",
                   (9.6 * math.cos(pa), 9.6 * math.sin(pa), 133.0),
                   (6.8 * math.cos(pa), 6.8 * math.sin(pa), 152.0), 1.7, 1.7, mat="ScaleIron")
        b.pop_xform()
        b.add_collider((ox, oy, 96.0), (38.0, 38.0, 156.0), yaw_deg=deg)

    # Walkable dais floor collider (top strictly at Z = +20.0 cm!)
    b.add_collider((0.0, 0.0, 6.0), (382.0, 382.0, 28.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.55, 0.28))


def build_cage_barrier() -> dict:
    """SM_WitchHut_CageBarrier_R2: Dynamic WitchHut.CageLocked forged Gothic iron cage + Fresnel arcane veil."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_CageBarrier_R2", seed=20261132, ground_mud_cm=0.0)

    for k in range(6):
        ang = math.radians(30.0 + k * 60.0)
        ca, sa = math.cos(ang), math.sin(ang)
        rib_pts = [
            (ca * 176.0, sa * 176.0, 158.0),
            (ca * 172.0, sa * 172.0, 210.0),
            (ca * 144.0, sa * 144.0, 260.0),
            (ca * 92.0,  sa * 92.0,  300.0),
            (ca * 30.0,  sa * 30.0,  324.0),
        ]
        b.tube(f"GothicRib_{k}", rib_pts, radius_cm=[3.2, 2.8, 2.6, 2.4, 2.2], mat="ScaleIron", sides=8)
        for sub in (1, 2):
            a_p = ang + math.radians(sub * 20.0)
            px, py = 175.0 * math.cos(a_p), 175.0 * math.sin(a_p)
            b.tube(f"Picket_{k}_{sub}", [
                (px, py, 20.0), (px, py, 156.0), (px * 0.94, py * 0.94, 212.0), (px * 0.72, py * 0.72, 272.0)
            ], radius_cm=1.7, mat="ScaleIron", sides=6)

    b.ring_torus("CageRing_Lo", (0.0, 0.0, 96.0),  175.0, 2.4, mat="ScaleIron", axis="Z", major_segs=36, minor_segs=8)
    b.ring_torus("CageRing_Hi", (0.0, 0.0, 198.0), 170.0, 2.4, mat="ScaleIron", axis="Z", major_segs=36, minor_segs=8)
    b.ring_torus("CageRing_Crown", (0.0, 0.0, 324.0), 30.0, 3.0, mat="AntiqueBronze", axis="Z", major_segs=18, minor_segs=8)
    b.lathe("CageApexFinial", (0.0, 0.0, 308.0), [
        (0.0, 0.0), (14.0, 12.0), (24.0, 8.0), (42.0, 4.5), (68.0, 0.0)
    ], mat="ScaleIron", sides=8, cap_mat="ScaleIron")

    b.lathe("ArcaneVeil", (0.0, 0.0, 22.0), [
        (0.0, 169.0), (165.0, 169.0), (218.0, 146.0), (264.0, 98.0), (294.0, 32.0), (298.0, 0.0),
        (295.0, 0.0), (291.0, 31.0), (261.0, 96.0), (216.0, 144.0), (165.0, 167.0), (0.0, 167.0), (0.0, 169.0)
    ], mat="ArcaneBarrier", sides=24, cap_mat="ArcaneBarrier")

    for k in range(6):
        ang = math.radians(k * 60.0)
        b.add_collider((174.0 * math.cos(ang), 174.0 * math.sin(ang), 148.0), (22.0, 184.0, 240.0), yaw_deg=math.degrees(ang))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.55, 0.28))


def build_witch_totem() -> dict:
    """SM_WitchHut_Totem_R2: Gnarled bark woodland totem post + braided hemp rope lashings + forged lantern arm."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_Totem_R2", seed=20261133, ground_mud_cm=65.0)

    trunk = [
        (0.0, 0.0, -110.0), (2.0, -2.0, 0.0), (-4.0, 3.0, 68.0),
        (5.0, -2.0, 138.0), (-3.0, 4.0, 198.0), (2.0, 6.0, 246.0),
    ]
    b.tube("TotemTrunk", trunk, radius_cm=[11.5, 10.2, 8.8, 7.6, 6.8, 5.2], mat="DarkWood", sides=10)
    cross_pts = [(-66.0, 2.0, 178.0), (-22.0, 4.0, 186.0), (18.0, 5.0, 192.0), (62.0, 8.0, 200.0)]
    b.tube("TotemCrossBranch", cross_pts, radius_cm=[3.2, 4.4, 4.2, 2.8], mat="DarkWood", sides=8)
    for rz in (180.0, 186.0, 192.0):
        ring_pts = [(8.5 * math.cos(a), 4.0 + 8.5 * math.sin(a), rz) for a in (k * math.tau / 12.0 for k in range(12))]
        b.rope_braid(f"TotemRope_{rz:.0f}", ring_pts, radius_cm=1.35, mat="Rope", cyclic=True, pitch_cm=6.5)
    b.rope_braid("TotemRopeDiagA", [(-12.0, -4.0, 174.0), (0.0, 12.0, 188.0), (12.0, -4.0, 202.0), (0.0, -6.0, 186.0)],
                 radius_cm=1.25, mat="Rope", cyclic=True, pitch_cm=6.5)
    b.ring_torus("TotemCrownCollar", (1.0, 5.5, 232.0), 6.5, 1.3, mat="ScaleIron", axis="Z", major_segs=12)

    b.beam("TotemIronArm", (0.0, 5.0, 218.0), (52.0, 5.0, 226.0), 3.4, 3.4, mat="ScaleIron")
    b.beam("TotemIronBrace", (2.0, 5.0, 188.0), (36.0, 5.0, 223.0), 2.5, 2.5, mat="ScaleIron")
    b.ring_torus("TotemIronHook", (50.0, 5.0, 220.0), 3.8, 0.9, mat="ScaleIron", axis="Y")

    b.add_collider((0.0, 0.0, 110.0), (24.0, 24.0, 240.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.50, 0.25))


def build_apothecary_shelf() -> dict:
    """SM_WitchHut_Shelf_R2: Upgraded carved medieval oak apothecary dispensary rack with corbels & iron hardware."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_Shelf_R2", seed=20261134, ground_mud_cm=0.0)
    w, d, h = 152.0, 42.0, 198.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.block(f"Post_{sx}_{sy}", (sx * (w * 0.5 - 4.0), sy * (d * 0.5 - 4.0), h * 0.5),
                    (7.8, 7.8, h), mat="DarkWood", bevel_cm=0.35, segments=1)
        for rz in (14.0, 64.0, 116.0, 166.0, 192.0):
            b.block(f"SideRail_{sx}_{rz:.0f}", (sx * (w * 0.5 - 4.0), 0.0, rz),
                    (5.5, d - 6.0, 5.0), mat="DarkWood", bevel_cm=0.2, segments=1)
        # Carved top corbel knee under cornice
        b.beam(f"Corbel_{sx}", (sx * (w * 0.5 - 4.0), d * 0.5 - 2.0, 174.0),
               (sx * (w * 0.5 - 4.0), d * 0.5 + 5.0, 196.0), 6.0, 6.5, mat="DarkWood")
    for bi in range(8):
        bx = -w * 0.5 + 8.0 + (bi + 0.5) * ((w - 16.0) / 8.0)
        b.plank(f"BackBoard_{bi}", (bx, -d * 0.5 + 3.0, h * 0.5 + 4.0),
                ((w - 18.0) / 8.0 - 0.6, 2.6, h - 14.0), mat="DarkWood", wear=0.07)
    for si, z_top in enumerate((16.0, 66.0, 118.0, 168.0)):
        for pi in range(2):
            py = -9.5 + pi * 19.0
            b.plank(f"Shelf_{si}_{pi}", (0.0, py, z_top - 2.0), (w - 8.0, 18.4, 4.0), mat="OiledOak", wear=0.08)
        b.block(f"ShelfTrim_{si}", (0.0, d * 0.5 - 2.0, z_top - 2.5), (w - 4.0, 3.4, 5.8), mat="DarkWood", bevel_cm=0.25, segments=1)
    # Molded cornice crown + valance + forged iron corner L-brackets
    b.block("CrownTop", (0.0, 2.0, h + 2.0), (w + 12.0, d + 8.0, 6.5), mat="DarkWood", bevel_cm=0.5, segments=1)
    b.block("Valance", (0.0, d * 0.5 - 1.0, h - 4.5), (w - 6.0, 3.0, 9.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for sx in (-1, 1):
        b.block(f"IronStrapV_{sx}", (sx * (w * 0.5 - 1.0), d * 0.5 - 1.0, 188.0), (3.2, 5.2, 18.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        b.block(f"IronStrapH_{sx}", (sx * (w * 0.5 - 9.0), d * 0.5 - 0.5, 195.0), (16.0, 4.2, 3.2), mat="AntiqueBronze", bevel_cm=0.15, segments=1)
    b.add_collider((0.0, 0.0, h * 0.5), (w + 4.0, d + 4.0, h + 4.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.55, 0.28))


def build_flagstone_pad() -> dict:
    """SM_WitchHut_FlagstonePad_R2: Weathered mossy courtyard stepping cluster (courtyard use only, zero road use)."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_FlagstonePad_R2", seed=20261135, ground_mud_cm=35.0)
    stones = [
        (  0.0,   0.0, 68.0, 54.0,  6.0, 5.0),
        (-52.0,  26.0, 48.0, 42.0, -12.0, 4.2),
        ( 54.0,  18.0, 46.0, 44.0,  18.0, 4.6),
        (-36.0, -38.0, 52.0, 38.0,  22.0, 4.0),
        ( 40.0, -34.0, 48.0, 40.0, -16.0, 4.4),
    ]
    for i, (sx, sy, sw, sd, yaw, ztop) in enumerate(stones):
        b.block(f"Slab_{i}", (sx, sy, ztop - 15.0), (sw, sd, 30.0),
                mat="Flagstone" if (i % 2 == 0) else "Footing",
                rot_deg=(0.0, 0.0, yaw), bevel_cm=2.2, segments=1)
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.50))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        build_cottage,
        build_cauldron_rig,
        build_cauldron_liquid,
        build_cage_base,
        build_cage_barrier,
        build_witch_totem,
        build_apothecary_shelf,
        build_flagstone_pad,
    ]
    manifest = {}
    for fn in builders:
        info = fn()
        manifest[info["name"]] = info
        print(
            f"[WITCH-R4-FBX] {info['name']:28s} | tris={info['lods'][0]['triangles']:6d} | "
            f"open={info['open_edges']} | slots={info['materials']} | colliders={len(info['colliders'])}",
            flush=True,
        )
    out_json = SRC_ROOT / "arch_manifest_r2.json"
    out_json.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"WITCH_HUT_R4_ARCH_COMPLETE -> {out_json}")


if __name__ == "__main__":
    main()
