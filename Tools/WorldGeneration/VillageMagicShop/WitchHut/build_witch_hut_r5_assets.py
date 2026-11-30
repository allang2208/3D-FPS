"""Blender 5.1 AAA metric builder for WitchHut-R5 (City-Shop / OldChapel / VillageWarehouse / PropsR43 Standard).

Rebuilds ALL Witch Hut architectural & hero outdoor assets to match VillageGunshop R4, VillageMagicShop R6,
VillageWarehouse R2, OldChapel / VillageWallRoots, and LumberMill-R49 craftsmanship:
  1. SM_WitchHut_Cottage_R5      : Expanded 8.20m x 6.60m Normandy cottage (2.1x area, Z_floor=+44cm),
                                   OldChapel double-stepped ashlar plinth + quoins, 88cm interior oak
                                   wainscoting, 5 king-post roof trusses + interior timber ceiling sheathing +
                                   rear storage loft deck, 6 deep-recessed mullioned shuttered windows,
                                   stepped ashlar chimney + twin flue pots, 6.40m x 1.85m porch + 3 zero-Z-fight
                                   flagstone stairs + refined timber-framed porch roof & entry gable.
  2. SM_WitchHut_CauldronRig_R5  : 18 irregular hand-laid soot-blackened & mossy fieldstones, sculpted charred
                                   ash/charcoal mound + charred firewood billets, forged iron hearth trivet
                                   supporting cauldron feet with 0.0cm air gap, square-forged wrought-iron tripod
                                   with stone footings & riveted apex clevis, physically interlocking ratchet
                                   trammel + chain + S-hook + bail arch into cauldron ears, side ladle rack.
  3. SM_WitchHut_CauldronLiquid_R5: Domed brew meniscus fitted precisely to cauldron mouth.
  4. SM_WitchHut_CageBase_R5     : Low-profile grounded 24cm stepped octagonal Normandy ashlar dais with 16
                                   radiating beveled flagstone slabs, tarnished-bronze inlaid ritual ring, 2 wide
                                   approach steps at +18 deg, and 6 course-hewn ashlar runestone monoliths with
                                   riveted bronze collars, carved slate/verdigris rune tablets, and stone lantern
                                   capitals cradling smoky dark-quartz shards.
  5. SM_WitchHut_CageBarrier_R5  : Forged Gothic iron arch ribs bolted cleanly into obelisk capital shoes,
                                   riveted lock-bands + medieval padlock clasp, floor-socketed iron pickets,
                                   and subtle smoky arcane veil (WitchHut.CageLocked quest preserved!).
  6. SM_WitchHut_FencePanel_R5   : 260cm weathered Normandy mortised timber-and-stone compound fence (-40cm footing).
  7. SM_WitchHut_FenceBroken_R5  : Weathered woodland fence variation with canted rail & mossy stone curb.
  8. SM_WitchHut_FencePost_R5    : Standalone oak closing post with stone footing collar & capped top.
  9. SM_WitchHut_GatePost_R5     : Clearing-entrance masonry pier + oak timber gatepost with iron lantern arm.
 10. SM_WitchHut_Totem_R5        : Gnarled oak totem with 3-strand braided hemp rope lashings & riveted hook.
 11. SM_WitchHut_Shelf_R5        : Tall carved Normandy apothecary dispensary cabinet (164x44x208 cm) with
                                   lower iron-strapped cupboard doors, 4 oiled-oak shelves & molded crown.

All 11 meshes export watertight (open_edges=0), 3-LOD FBXs, exact KBoxElem simple colliders, and calibrated
3D vertex weathering 'Col' (R=AO/soot crevice, G=ground dampness/moss, B=edge-wear variation).
"""
from __future__ import annotations

import json
import math
import random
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
    "CharredWood": 0.85,
    "SootStone": 1.15,
    "Slate": 0.95,
})
pg.PREVIEW_COLORS.update({
    "Footing": (0.20, 0.19, 0.17),
    "Flagstone": (0.24, 0.23, 0.21),
    "Stone": (0.26, 0.24, 0.21),
    "Lime": (0.42, 0.37, 0.30),
    "DarkWood": (0.14, 0.10, 0.07),
    "Oak": (0.24, 0.17, 0.11),
    "OiledOak": (0.20, 0.14, 0.08),
    "ScaleIron": (0.09, 0.09, 0.10),
    "Bark": (0.14, 0.10, 0.07),
    "MossyThatch": (0.15, 0.17, 0.11),
    "RuneCopper": (0.32, 0.27, 0.18),
    "AntiqueBronze": (0.24, 0.19, 0.13),
    "Crystal": (0.12, 0.26, 0.25),
    "Glass": (0.10, 0.13, 0.15),
    "PoisonBrew": (0.12, 0.44, 0.18),
    "ArcaneBarrier": (0.10, 0.38, 0.32),
    "CharredWood": (0.05, 0.045, 0.04),
    "SootStone": (0.10, 0.095, 0.09),
    "Slate": (0.14, 0.15, 0.16),
})

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutR5")
OUT_DIR = SRC_ROOT / "ArchFBX"


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_rivets_line(b: pg.AssetBuilder, prefix: str, p0, p1, n: int, axis: str, r=0.85, h=0.75, mat="ScaleIron"):
    for i in range(n):
        t = (i + 0.5) / max(1, n)
        pos = (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, p0[2] + (p1[2] - p0[2]) * t)
        b.bolt(pos, axis=axis, radius_cm=r, height_cm=h, mat=mat)


def add_prism_gable(b: pg.AssetBuilder, label: str, x_pos: float, y0: float, y1: float,
                    z_base: float, z_peak: float, thick: float = 24.0, mat: str = "Lime"):
    """Watertight Normandy half-timbered gable wall along YZ plane (X = x_pos) with studs, collar & attic louvre."""
    mid_y = 0.5 * (y0 + y1)
    ht = 0.5 * thick
    z_top = z_peak - 12.0
    pts = [
        (x_pos - ht, y0, z_base), (x_pos - ht, y1, z_base), (x_pos - ht, mid_y, z_top),
        (x_pos + ht, y0, z_base), (x_pos + ht, y1, z_base), (x_pos + ht, mid_y, z_top),
    ]
    faces = [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
    obj = b._new_mesh_obj(label, pts, faces, mat)
    b._bake_smooth(obj, 35.0)
    b._uv_box(obj, long_axis=2)

    half_y = 0.5 * (y1 - y0)
    for idx_s, s in enumerate((-0.52, -0.22, 0.22, 0.52)):
        h_s = (z_top - z_base) * (1.0 - abs(s) * 1.04) - 10.0
        if h_s > 30.0:
            b.block(f"{label}_Stud_{idx_s}", (x_pos, mid_y + s * half_y, z_base + 1.0 + h_s * 0.5),
                    (thick + 3.6, 13.5, h_s), mat="DarkWood", bevel_cm=0.25, segments=1)
    collar_z = z_base + (z_top - z_base) * 0.42
    collar_span = (y1 - y0) * 0.58
    b.block(f"{label}_Collar", (x_pos, mid_y, collar_z), (thick + 4.0, collar_span, 14.0),
            mat="DarkWood", bevel_cm=0.25, segments=1)
    # Diagonal V-braces under collar for genuine Normandy timber-frame rhythm
    for sy in (-1, 1):
        b.beam(f"{label}_VBrace_{sy}",
               (x_pos, mid_y + sy * (half_y * 0.52), z_base + 12.0),
               (x_pos, mid_y + sy * (half_y * 0.22), collar_z - 6.0),
               thick + 3.2, 11.0, mat="DarkWood")
    out_sign = 1.0 if x_pos > 0.0 else -1.0
    vent_z = collar_z + 52.0
    b.block(f"{label}_VentFrame", (x_pos + out_sign * (ht + 1.6), mid_y, vent_z),
            (4.4, 52.0, 56.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for vi in range(4):
        b.block(f"{label}_VentSlat_{vi}", (x_pos + out_sign * (ht + 2.8), mid_y, vent_z - 16.5 + vi * 11.0),
                (2.4, 42.0, 6.2), mat="Oak", rot_deg=(0.0, -24.0 * out_sign, 0.0), bevel_cm=0.15, segments=1)


def add_shuttered_window(b: pg.AssetBuilder, tag: str, axis: str, wall_pos: float, outward: int,
                         center_along: float, z0: float, z1: float, width: float,
                         shutter_angles=(26.0, -32.0)):
    """Deep-recessed Normandy medieval window with beveled stone sill, corbels, oak casing, leaded glass, iron bars & riveted shutters."""
    zc = 0.5 * (z0 + z1)
    h = z1 - z0
    w = width
    if axis == "Y":
        b.block(f"{tag}_Sill", (center_along, wall_pos + outward * 4.5, z0 - 4.5),
                (w + 22.0, 38.0, 9.5), mat="Flagstone", bevel_cm=0.65, segments=1)
        b.block(f"{tag}_IntSill", (center_along, wall_pos - outward * 14.5, z0 - 2.0),
                (w + 18.0, 15.0, 5.8), mat="OiledOak", bevel_cm=0.3, segments=1)
        b.block(f"{tag}_Head", (center_along, wall_pos, z1 + 6.5),
                (w + 32.0, 31.0, 13.5), mat="DarkWood", bevel_cm=0.35, segments=1)
        for sx in (-1, 1):
            b.block(f"{tag}_Jamb_{sx}", (center_along + sx * (w * 0.5 + 5.5), wall_pos, zc),
                    (11.5, 29.0, h + 4.0), mat="DarkWood", bevel_cm=0.3, segments=1)
            b.block(f"{tag}_SillCorb_{sx}", (center_along + sx * (w * 0.36), wall_pos + outward * 15.0, z0 - 14.5),
                    (9.0, 11.5, 13.0), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.block(f"{tag}_Glass", (center_along, wall_pos - outward * 2.5, zc),
                (w - 2.0, 1.8, h - 2.0), mat="Glass", bevel_cm=0.0, segments=1)
        b.block(f"{tag}_MullionV", (center_along, wall_pos - outward * 0.5, zc),
                (4.4, 4.8, h - 2.0), mat="DarkWood", bevel_cm=0.15, segments=1)
        b.block(f"{tag}_MullionH", (center_along, wall_pos - outward * 0.5, zc + 5.0),
                (w - 2.0, 4.8, 4.4), mat="DarkWood", bevel_cm=0.15, segments=1)
        for mx in (-w * 0.25, w * 0.25):
            b.block(f"{tag}_BarV_{mx:.0f}", (center_along + mx, wall_pos + outward * 4.5, zc),
                    (2.0, 2.0, h - 2.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        for mz in (z0 + h * 0.33, z0 + h * 0.67):
            b.block(f"{tag}_BarH_{mz:.0f}", (center_along, wall_pos + outward * 4.5, mz),
                    (w - 2.0, 2.0, 2.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        sh_w = w * 0.48
        for side, ang_deg in ((-1, shutter_angles[0]), (1, shutter_angles[1])):
            hinge_x = center_along + side * (w * 0.5 + 2.0)
            hinge_y = wall_pos + outward * 15.0
            yaw = ang_deg if outward > 0 else (180.0 - ang_deg)
            b.push_xform((hinge_x, hinge_y, zc), (0.0, 0.0, yaw))
            px = side * (sh_w * 0.5)
            for bi in range(3):
                bx = side * ((bi + 0.5) * (sh_w / 3.0))
                b.plank(f"{tag}_Sh_{side}_{bi}", (bx, 0.0, 0.0), (sh_w / 3.0 - 0.6, 4.0, h - 4.0),
                        mat="DarkWood", wear=0.14)
            for bz in (-h * 0.30, h * 0.30):
                b.block(f"{tag}_ShBatten_{side}_{bz:.0f}", (px, outward * 2.6, bz),
                        (sh_w - 4.0, 2.8, 7.8), mat="Oak", bevel_cm=0.2, segments=1)
                b.block(f"{tag}_ShHinge_{side}_{bz:.0f}", (side * (sh_w * 0.36), outward * 4.2, bz),
                        (sh_w * 0.62, 1.4, 3.4), mat="ScaleIron", bevel_cm=0.1, segments=1)
                add_rivets_line(b, f"{tag}_ShRiv_{side}_{bz:.0f}", (side * 6.0, outward * 5.0, bz),
                                (side * (sh_w * 0.60), outward * 5.0, bz), 3, "Y", r=0.65, h=0.6)
            b.pop_xform()
    else:
        b.block(f"{tag}_Sill", (wall_pos + outward * 4.5, center_along, z0 - 4.5),
                (38.0, w + 22.0, 9.5), mat="Flagstone", bevel_cm=0.65, segments=1)
        b.block(f"{tag}_IntSill", (wall_pos - outward * 14.5, center_along, z0 - 2.0),
                (15.0, w + 18.0, 5.8), mat="OiledOak", bevel_cm=0.3, segments=1)
        b.block(f"{tag}_Head", (wall_pos, center_along, z1 + 6.5),
                (31.0, w + 32.0, 13.5), mat="DarkWood", bevel_cm=0.35, segments=1)
        for sy in (-1, 1):
            b.block(f"{tag}_Jamb_{sy}", (wall_pos, center_along + sy * (w * 0.5 + 5.5), zc),
                    (29.0, 11.5, h + 4.0), mat="DarkWood", bevel_cm=0.3, segments=1)
            b.block(f"{tag}_SillCorb_{sy}", (wall_pos + outward * 15.0, center_along + sy * (w * 0.36), z0 - 14.5),
                    (11.5, 9.0, 13.0), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.block(f"{tag}_Glass", (wall_pos - outward * 2.5, center_along, zc),
                (1.8, w - 2.0, h - 2.0), mat="Glass", bevel_cm=0.0, segments=1)
        b.block(f"{tag}_MullionV", (wall_pos - outward * 0.5, center_along, zc),
                (4.8, 4.4, h - 2.0), mat="DarkWood", bevel_cm=0.15, segments=1)
        b.block(f"{tag}_MullionH", (wall_pos - outward * 0.5, center_along, zc + 5.0),
                (4.8, w - 2.0, 4.4), mat="DarkWood", bevel_cm=0.15, segments=1)
        for my in (-w * 0.25, w * 0.25):
            b.block(f"{tag}_BarV_{my:.0f}", (wall_pos + outward * 4.5, center_along + my, zc),
                    (2.0, 2.0, h - 2.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        for mz in (z0 + h * 0.33, z0 + h * 0.67):
            b.block(f"{tag}_BarH_{mz:.0f}", (wall_pos + outward * 4.5, center_along, mz),
                    (2.0, w - 2.0, 2.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        sh_w = w * 0.48
        for side, ang_deg in ((-1, shutter_angles[0]), (1, shutter_angles[1])):
            hinge_x = wall_pos + outward * 15.0
            hinge_y = center_along + side * (w * 0.5 + 2.0)
            b.push_xform((hinge_x, hinge_y, zc), (0.0, 0.0, ang_deg))
            py = side * (sh_w * 0.5)
            for bi in range(3):
                by = side * ((bi + 0.5) * (sh_w / 3.0))
                b.plank(f"{tag}_Sh_{side}_{bi}", (0.0, by, 0.0), (4.0, sh_w / 3.0 - 0.6, h - 4.0),
                        mat="DarkWood", wear=0.14)
            for bz in (-h * 0.30, h * 0.30):
                b.block(f"{tag}_ShBatten_{side}_{bz:.0f}", (outward * 2.6, py, bz),
                        (2.8, sh_w - 4.0, 7.8), mat="Oak", bevel_cm=0.2, segments=1)
                b.block(f"{tag}_ShHinge_{side}_{bz:.0f}", (outward * 4.2, side * (sh_w * 0.36), bz),
                        (1.4, sh_w * 0.62, 3.4), mat="ScaleIron", bevel_cm=0.1, segments=1)
                add_rivets_line(b, f"{tag}_ShRiv_{side}_{bz:.0f}", (outward * 5.0, side * 6.0, bz),
                                (outward * 5.0, side * (sh_w * 0.60), bz), 3, "X", r=0.65, h=0.6)
            b.pop_xform()


def add_interior_wainscoting(b: pg.AssetBuilder, tag: str, axis: str, face_in: float, inward: int,
                             u0: float, u1: float, z_fl: float, h_dado: float = 88.0,
                             cutouts=()):
    """Gunshop R4 / MagicShop R6 signature Normandy vertical oak plank wainscoting (non-overlapping tiers)."""
    # Split [u0..u1] around cutouts (e.g. doorway or fireplace recess)
    spans = [(u0, u1)]
    for ca, cb in cutouts:
        nxt = []
        for a, c in spans:
            if cb <= a or ca >= c:
                nxt.append((a, c))
            else:
                if ca > a + 8.0:
                    nxt.append((a, ca))
                if cb < c - 8.0:
                    nxt.append((cb, c))
        spans = nxt

    for si, (sa, sb) in enumerate(spans):
        ln = sb - sa
        if ln < 10.0:
            continue
        uc = 0.5 * (sa + sb)
        n_planks = max(2, int(round(ln / 16.5)))
        pw = ln / n_planks
        # Baseboard (0..14), Vertical Planks (14..h-4), Chair Rail (h-4..h+1)
        if axis == "Y":
            b.block(f"Wain_{tag}_{si}_Base", (uc, face_in + inward * 2.2, z_fl + 7.0),
                    (ln, 4.2, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
            b.block(f"Wain_{tag}_{si}_Cap", (uc, face_in + inward * 2.8, z_fl + h_dado - 1.5),
                    (ln + 1.0, 5.4, 5.0), mat="DarkWood", bevel_cm=0.35, segments=1)
            for pi in range(n_planks):
                pu = sa + (pi + 0.5) * pw
                b.plank(f"Wain_{tag}_{si}_P_{pi}", (pu, face_in + inward * 1.4, z_fl + 14.0 + (h_dado - 18.0) * 0.5),
                        (pw - 0.55, 2.6, h_dado - 18.0), mat="Oak", wear=0.06)
        else:
            b.block(f"Wain_{tag}_{si}_Base", (face_in + inward * 2.2, uc, z_fl + 7.0),
                    (4.2, ln, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
            b.block(f"Wain_{tag}_{si}_Cap", (face_in + inward * 2.8, uc, z_fl + h_dado - 1.5),
                    (5.4, ln + 1.0, 5.0), mat="DarkWood", bevel_cm=0.35, segments=1)
            for pi in range(n_planks):
                pu = sa + (pi + 0.5) * pw
                b.plank(f"Wain_{tag}_{si}_P_{pi}", (face_in + inward * 1.4, pu, z_fl + 14.0 + (h_dado - 18.0) * 0.5),
                        (2.6, pw - 0.55, h_dado - 18.0), mat="Oak", wear=0.06)


# =============================================================================
# 1. EXPANDED NORMANDY COTTAGE (8.20m x 6.60m HALL + 6.40m x 1.85m PORCH!)
# =============================================================================
def build_cottage_r5() -> dict:
    """SM_WitchHut_Cottage_R5: Expanded 8.2x6.6m Normandy woodland research cottage (2.1x interior area!)."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_Cottage_R5", seed=202611295, ground_mud_cm=80.0)

    x0, x1 = -410.0, 410.0    # 8.20 m outer width (7.72 m clear interior!)
    y0, y1 = -330.0, 330.0    # 6.60 m outer depth (6.12 m clear interior!)
    wall_t = 24.0
    z_fl = 44.0               # Elevated 44 cm above flat terrace -> ZERO floor grass ever!
    z_wain = 136.0            # Exterior stone dado height
    z_eave = 324.0            # Generous city-shop ceiling height (280 cm interior wall!)
    z_ridge = 646.0           # Stately steep Normandy roof silhouette

    # --- 1. OLDCHAPEL / VILLAGEWALLROOTS DOUBLE-STEPPED ASHLAR FOUNDATION PLINTH ---
    # Deep foundation core buried to Z = -95 cm, stops strictly at Z = +37 cm (7 cm below floorboards!)
    b.block("Plinth_Core", (0.0, 0.0, -29.0), (836.0, 676.0, 132.0), mat="Footing", bevel_cm=1.0, segments=1)
    # Lower stepped OldChapel stone footing skirt (Z in [-24..+18], projects +16 cm outside walls!)
    b.block("Plinth_StepLo_Rear", (0.0, y0 - 15.0, -3.0), (866.0, 26.0, 42.0), mat="Footing", bevel_cm=1.2, segments=1)
    for sx in (-1, 1):
        b.block(f"Plinth_StepLo_Side_{sx}", (sx * (x1 + 15.0), 0.0, -3.0), (26.0, 692.0, 42.0), mat="Footing", bevel_cm=1.2, segments=1)
    # Front lower skirt splits outside porch edges (|X| > 322 cm) so zero coplanar overlap with porch!
    for sx in (-1, 1):
        b.block(f"Plinth_StepLo_FrontWing_{sx}", (sx * 374.0, y1 + 15.0, -3.0), (104.0, 26.0, 42.0), mat="Footing", bevel_cm=1.2, segments=1)
    # Upper chamfered ashlar water-table plinth (Z in [+18..+41], projects +8 cm outside walls!)
    b.block("Plinth_StepHi_Rear", (0.0, y0 - 10.0, 29.5), (848.0, 18.0, 23.0), mat="Flagstone", bevel_cm=0.9, segments=1)
    for sx in (-1, 1):
        b.block(f"Plinth_StepHi_Side_{sx}", (sx * (x1 + 10.0), 0.0, 29.5), (18.0, 676.0, 23.0), mat="Flagstone", bevel_cm=0.9, segments=1)
        b.block(f"Plinth_StepHi_FrontWing_{sx}", (sx * 372.0, y1 + 10.0, 29.5), (100.0, 18.0, 23.0), mat="Flagstone", bevel_cm=0.9, segments=1)
    # Alternating Normandy corner stone quoins on all 4 corners
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx = sx * x1
            cy = sy * y1
            for qi in range(5):
                qz = z_fl + 14.0 + qi * 34.0
                qw = 36.0 if (qi % 2 == 0) else 26.0
                qd = 26.0 if (qi % 2 == 0) else 36.0
                b.block(f"Quoin_{sx}_{sy}_{qi}", (cx + sx * 4.5, cy + sy * 4.5, qz),
                        (qw, qd, 28.0), mat="Stone", bevel_cm=0.85, segments=1)

    # Interior oiled-oak floorboards (top STRICTLY at Z = +44.0 cm!)
    n_boards = 24
    bw = 780.0 / n_boards
    for i in range(n_boards):
        bx = -390.0 + (i + 0.5) * bw
        b.plank(f"FloorBoard_{i}", (bx, 0.0, z_fl - 2.0), (bw - 0.7, 624.0, 4.0), mat="OiledOak", wear=0.07)
    b.add_collider((0.0, 0.0, 22.0), (832.0, 672.0, 44.0))  # Top strictly at Z = +44.0 cm!

    # --- 2. EXTERIOR STONE DADO + HALF-TIMBER LIME WALLS + 6 LEADED SHUTTERED WINDOWS ---
    def wall_band(name, cx, cy, sx, sy, za, zb, mat):
        if zb - za > 2.0 and sx > 2.0 and sy > 2.0:
            b.block(name, (cx, cy, 0.5 * (za + zb)), (sx, sy, zb - za), mat=mat, bevel_cm=0.25, segments=1)

    # Front wall (Y = +330): centered 136 cm doorway [-68..+68], 2 front windows [-292..-188] & [+188..+292]
    front_segs = [
        (-410.0, -292.0, z_fl, z_wain, "Stone"), (-410.0, -292.0, z_wain, z_eave, "Lime"),
        (-292.0, -188.0, z_fl, 140.0,  "Stone"), (-292.0, -188.0, 238.0,  z_eave, "Lime"),
        (-188.0,  -68.0, z_fl, z_wain, "Stone"), (-188.0,  -68.0, z_wain, z_eave, "Lime"),
        ( -68.0,   68.0, 266.0, z_eave, "Lime"),
        (  68.0,  188.0, z_fl, z_wain, "Stone"), (  68.0,  188.0, z_wain, z_eave, "Lime"),
        ( 188.0,  292.0, z_fl, 140.0,  "Stone"), ( 188.0,  292.0, 238.0,  z_eave, "Lime"),
        ( 292.0,  410.0, z_fl, z_wain, "Stone"), ( 292.0,  410.0, z_wain, z_eave, "Lime"),
    ]
    for i, (xa, xb, za, zb, mat) in enumerate(front_segs):
        wall_band(f"FrontWall_{i}", 0.5 * (xa + xb), y1, xb - xa, wall_t, za, zb, mat)
    b.add_collider((-240.0, y1, 184.0), (344.0, 28.0, 280.0))
    b.add_collider(( 240.0, y1, 184.0), (344.0, 28.0, 280.0))
    b.add_collider((   0.0, y1, 295.0), (144.0, 28.0,  58.0))

    # Doorway stone threshold (Z = +43.5) + heavy dark-oak jambs, brackets & lintel
    b.block("Door_Threshold", (0.0, y1 + 4.0, 40.5), (154.0, 36.0, 6.2), mat="Flagstone", bevel_cm=0.55, segments=1)
    for sx in (-1, 1):
        b.block(f"Door_Jamb_{sx}", (sx * 72.0, y1, 155.0), (15.5, 31.0, 228.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.beam(f"Door_Brace_{sx}", (sx * 66.0, y1 + 2.0, 228.0), (sx * 34.0, y1 + 2.0, 264.0), 10.5, 12.5, mat="DarkWood")
        b.block(f"Door_IronPlate_{sx}", (sx * 72.0, y1 + 16.0, 268.0), (18.0, 2.2, 18.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
    b.block("Door_Lintel", (0.0, y1, 272.0), (180.0, 33.0, 17.0), mat="DarkWood", bevel_cm=0.4, segments=1)
    add_shuttered_window(b, "Win_FrontL", "Y", y1, +1, -240.0, 140.0, 238.0, 104.0, shutter_angles=(22.0, -18.0))
    add_shuttered_window(b, "Win_FrontR", "Y", y1, +1,  240.0, 140.0, 238.0, 104.0, shutter_angles=(18.0, -28.0))

    # Rear wall (Y = -330): solid stone + lime (hearth & apothecary dispensary wall!)
    wall_band("RearWall_Stone", 0.0, y0, 820.0, wall_t, z_fl, z_wain, "Stone")
    wall_band("RearWall_Lime",  0.0, y0, 820.0, wall_t, z_wain, z_eave, "Lime")
    b.add_collider((0.0, y0, 184.0), (824.0, 28.0, 280.0))

    # West & East side walls (X = ±410): 2 spacious windows per side at Y = -145 & Y = +135!
    # West sleeping bed sits cleanly in Y in [-18..+190] or south-west alcove; wait — place West windows at
    # Y = -150 (illuminates hearth/lounge) and Y = +190 (illuminates NW dressing corner), leaving solid cozy
    # wainscoted wall segment Y in [-85..+125] right behind the approved Shop Bed headboard!!
    for sx, sname, win_ys in ((-1, "West", (-170.0, 195.0)), (1, "East", (-150.0, 130.0))):
        wx = sx * x1
        w_half = 54.0  # 108 cm wide windows
        ya0, ya1 = win_ys[0] - w_half, win_ys[0] + w_half
        yb0, yb1 = win_ys[1] - w_half, win_ys[1] + w_half
        side_segs = [
            (y0,  ya0, z_fl, z_wain, "Stone"), (y0,  ya0, z_wain, z_eave, "Lime"),
            (ya0, ya1, z_fl, 140.0,  "Stone"), (ya0, ya1, 238.0,  z_eave, "Lime"),
            (ya1, yb0, z_fl, z_wain, "Stone"), (ya1, yb0, z_wain, z_eave, "Lime"),
            (yb0, yb1, z_fl, 140.0,  "Stone"), (yb0, yb1, 238.0,  z_eave, "Lime"),
            (yb1, y1,  z_fl, z_wain, "Stone"), (yb1, y1,  z_wain, z_eave, "Lime"),
        ]
        for i, (ya, yb, za, zb, mat) in enumerate(side_segs):
            wall_band(f"Side_{sname}_{i}", wx, 0.5 * (ya + yb), wall_t, yb - ya, za, zb, mat)
        b.add_collider((wx, 0.0, 184.0), (28.0, 664.0, 280.0))
        for wi, wyc in enumerate(win_ys):
            add_shuttered_window(b, f"Win_{sname}_{wi}", "X", wx, sx, wyc, 140.0, 238.0, 108.0,
                                 shutter_angles=(26.0 * sx, -20.0 * sx))
        add_prism_gable(b, f"Gable_{sname}", wx, y0 - 8.0, y1 + 8.0, z_eave, z_ridge, thick=24.0, mat="Lime")

    # Interior 88 cm Normandy Oak Plank Wainscoting (Gunshop R4 / MagicShop R6 signature craft!)
    add_interior_wainscoting(b, "Front", "Y", y1 - 12.0, -1, -396.0, 396.0, z_fl, 88.0, cutouts=[(-82.0, 82.0)])
    add_interior_wainscoting(b, "Rear",  "Y", y0 + 12.0, +1, -396.0, 396.0, z_fl, 88.0, cutouts=[(-255.0, -55.0)])
    add_interior_wainscoting(b, "West",  "X", x0 + 12.0, +1, -316.0, 316.0, z_fl, 88.0, cutouts=[])
    add_interior_wainscoting(b, "East",  "X", x1 - 12.0, -1, -316.0, 316.0, z_fl, 88.0, cutouts=[])

    # Exterior half-timber framing, corner posts, wall plates, mid-rails, studs & diagonal braces
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.block(f"CornerPost_{sx}_{sy}", (sx * x1, sy * y1, 184.0), (30.0, 30.0, 286.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    for py in (y0, y1):
        b.block(f"WallPlate_Y_{py:.0f}", (0.0, py, z_eave - 5.0), (842.0, 30.0, 17.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    b.block("MidRail_Rear", (0.0, y0, z_wain), (836.0, 29.0, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("MidRail_Front_L", (-244.0, y1, z_wain), (344.0, 29.0, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("MidRail_Front_R", ( 244.0, y1, z_wain), (344.0, 29.0, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for px in (x0, x1):
        b.block(f"WallPlate_X_{px:.0f}", (px, 0.0, z_eave - 5.0), (30.0, 680.0, 17.0), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.block(f"MidRail_X_{px:.0f}", (px, 0.0, z_wain), (29.0, 674.0, 14.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        b.block(f"SideCenterPost_{px:.0f}", (px, 0.0, 0.5 * (z_wain + z_eave)), (28.5, 16.0, z_eave - z_wain - 4.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        for sy in (-1, 1):
            ye = sy * (y1 - 14.0)
            b.beam(f"SideBrace_{px:.0f}_{sy}", (px, ye, z_wain + 6.0), (px, ye - sy * 92.0, z_eave - 10.0), 11.5, 28.0, mat="DarkWood")
    for rx in (-300.0, -155.0, 0.0, 155.0, 300.0):
        b.block(f"RearStud_{rx:.0f}", (rx, y0, 0.5 * (z_wain + z_eave)), (14.0, 29.0, z_eave - z_wain - 4.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.beam("RearBrace_L", (-396.0, y0, z_wain + 6.0), (-300.0, y0, z_eave - 10.0), 11.5, 28.0, mat="DarkWood")
    b.beam("RearBrace_R", ( 396.0, y0, z_wain + 6.0), ( 300.0, y0, z_eave - 10.0), 11.5, 28.0, mat="DarkWood")

    # --- 3. STEPPED NORMANDY ASHLAR CHIMNEY STACK (ALIGNED WITH INTERIOR FIREPLACE X=-155!) ---
    ch_x, ch_y = -155.0, y0 - 38.0
    b.block("Chimney_Base", (ch_x, ch_y, 72.0), (168.0, 106.0, 324.0), mat="Footing", bevel_cm=1.3, segments=1)
    b.block("Chimney_BeltLo", (ch_x, ch_y - 2.0, 236.0), (178.0, 114.0, 13.0), mat="Flagstone", bevel_cm=0.9, segments=1)
    b.block("Chimney_Mid", (ch_x - 2.0, ch_y - 4.0, 344.0), (132.0, 88.0, 208.0), mat="Stone", rot_deg=(0.0, -1.2, 0.0), bevel_cm=1.0, segments=1)
    b.block("Chimney_BeltHi", (ch_x - 4.0, ch_y - 5.0, 452.0), (140.0, 94.0, 11.0), mat="Flagstone", rot_deg=(0.0, -1.2, 0.0), bevel_cm=0.8, segments=1)
    b.block("Chimney_Upper", (ch_x - 7.0, ch_y - 6.0, 566.0), (96.0, 74.0, 224.0), mat="Stone", rot_deg=(0.8, -1.8, 0.0), bevel_cm=0.9, segments=1)
    b.block("Chimney_Crown", (ch_x - 11.0, ch_y - 6.0, 684.0), (118.0, 94.0, 18.0), mat="Flagstone", rot_deg=(0.8, -1.8, 0.0), bevel_cm=0.8, segments=1)
    for fl_dx in (-20.0, 20.0):
        b.lathe(f"ChimPot_{fl_dx:.0f}", (ch_x - 11.0 + fl_dx, ch_y - 6.0, 692.0), [
            (0.0, 14.0), (18.0, 12.0), (28.0, 13.2), (33.0, 10.8), (33.0, 0.0)
        ], mat="SootStone", sides=8, cap_mat="SootStone")
    for sx in (-40.0, 40.0):
        for sy in (-30.0, 30.0):
            b.block(f"ChimCapLeg_{sx:.0f}_{sy:.0f}", (ch_x - 11.0 + sx, ch_y - 6.0 + sy, 716.0),
                    (5.0, 5.0, 46.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
    b.block("ChimCap_Roof", (ch_x - 11.0, ch_y - 6.0, 742.0), (110.0, 88.0, 6.5), mat="ScaleIron", rot_deg=(3.0, -5.0, 0.0), bevel_cm=0.4, segments=1)
    b.add_collider((ch_x, ch_y, 260.0), (170.0, 108.0, 540.0))

    # --- 4. STATELY MOSSY THATCH ROOF + DARK-OAK INTERIOR PLANK CEILING + 5 KING-POST TRUSSES + REAR STORAGE LOFT ---
    roof_x0, roof_x1 = x0 - 68.0, x1 + 68.0
    span_half = 330.0
    rise = z_ridge - z_eave

    def roof_z(x_val, dist_from_ridge, slope_run):
        u = (x_val - roof_x0) / (roof_x1 - roof_x0)
        t = dist_from_ridge / slope_run
        sag = -12.0 * math.sin(u * math.pi) * (1.0 - 0.35 * t)
        bell = 18.0 * (t ** 2.4)
        base_z = z_ridge - (dist_from_ridge / span_half) * rise
        return base_z + sag + bell

    nu, nv = 15, 10
    for side, eave_oh in ((-1, 92.0), (1, 56.0)):
        slope_run = span_half + eave_oh
        th_grid, ce_grid = [], []
        for i in range(nu):
            xv = roof_x0 + (roof_x1 - roof_x0) * (i / (nu - 1))
            th_row, ce_row = [], []
            for j in range(nv):
                d = 2.0 + (slope_run - 2.0) * (j / (nv - 1))
                yv = side * d
                zv = roof_z(xv, d, slope_run)
                ce_row.append((xv, yv, zv + 1.5))
                th_row.append((xv, yv, zv + 22.0))
            ce_grid.append(ce_row)
            th_grid.append(th_row)
        # Interior dark-oak plank ceiling sheathing (warm timber ceiling inside — ZERO bright thatch underside!)
        b.thick_grid(f"RoofCeiling_{side}", ce_grid, thick_cm=4.5, mat="DarkWood", rim_mat="DarkWood", uv_scale_cm=155.0)
        b.thick_grid(f"ThatchSlope_{side}", th_grid, thick_cm=25.0, mat="MossyThatch", rim_mat="MossyThatch", uv_scale_cm=165.0)
        b.add_collider((0.0, side * (span_half * 0.54), z_eave + rise * 0.48 + 18.0),
                       (roof_x1 - roof_x0, slope_run, 30.0))
        ey = side * (slope_run - 4.0)
        ez = roof_z(0.0, slope_run - 4.0, slope_run) + 4.0
        b.block(f"MainEaveFascia_{side}", (0.0, ey, ez), (roof_x1 - roof_x0, 6.0, 18.0),
                mat="DarkWood", bevel_cm=0.35, segments=1)

    ridge_pts = [
        (roof_x0 - 8.0 + (roof_x1 - roof_x0 + 16.0) * (k / 16.0), 0.0,
         roof_z(roof_x0 + (roof_x1 - roof_x0) * (k / 16.0), 0.0, span_half + 74.0) + 33.0)
        for k in range(17)
    ]
    b.tube("Thatch_RidgeRoll", ridge_pts, radius_cm=19.0, mat="MossyThatch", sides=10, cyclic=False)

    # 5 Heavy Exposed Dark-Oak King-Post Trusses + Ridge Beam + Purlins + Rear Overhead Timber Storage Loft
    b.block("Roof_RidgeBeam", (0.0, 0.0, z_ridge - 14.0), (roof_x1 - roof_x0 - 16.0, 16.0, 24.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    for side in (-1, 1):
        b.block(f"Roof_Purlin_{side}", (0.0, side * 175.0, z_eave + rise * 0.46 - 10.0),
                (roof_x1 - roof_x0 - 16.0, 14.0, 16.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    for ti, tx in enumerate((-376.0, -188.0, 0.0, 188.0, 376.0)):
        b.block(f"Truss_Tie_{ti}", (tx, 0.0, z_eave - 9.0), (17.0, 646.0, 19.0), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.block(f"Truss_KP_{ti}", (tx, 0.0, z_eave + rise * 0.48), (14.0, 14.0, rise - 26.0), mat="DarkWood", bevel_cm=0.25, segments=1)
        for side, eave_oh in ((-1, 92.0), (1, 56.0)):
            sr = span_half + eave_oh
            b.beam(f"Truss_Raf_{ti}_{side}",
                   (tx, side * (sr - 14.0), roof_z(tx, sr - 14.0, sr) - 5.0),
                   (tx, side * 6.0, z_ridge - 14.0), 12.0, 14.0, mat="DarkWood")
            b.beam(f"Truss_Strut_{ti}_{side}",
                   (tx, side * 6.0, z_eave + 8.0),
                   (tx, side * 175.0, z_eave + rise * 0.46 - 12.0), 10.0, 12.0, mat="DarkWood")
        # Carved interior wall corbel brackets under each tie beam
        for sy in (-1, 1):
            b.beam(f"Truss_WallCorb_{ti}_{sy}", (tx, sy * 314.0, z_eave - 54.0), (tx, sy * 276.0, z_eave - 14.0),
                   12.0, 14.0, mat="DarkWood")
    # Overhead Rear Attic Storage Loft Deck (X in [+40..+385], Y in [-312..-160], Z=284 cm -> cozy lived-in overhead!)
    b.block("Loft_FrontBeam", (212.0, -162.0, 282.0), (350.0, 16.0, 18.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    for lbi in range(8):
        by = -302.0 + lbi * 18.5
        b.plank(f"Loft_Board_{lbi}", (212.0, by, 293.0), (344.0, 17.5, 3.6), mat="Oak", wear=0.09)
    for gx in (roof_x0 + 12.0, roof_x1 - 12.0):
        for side, eave_oh in ((-1, 92.0), (1, 56.0)):
            sr = span_half + eave_oh
            b.beam(f"Barge_{gx:.0f}_{side}",
                   (gx, side * (sr + 4.0), roof_z(gx, sr, sr) + 6.0),
                   (gx, -side * 24.0, z_ridge + 36.0), 8.5, 20.0, mat="DarkWood")

    # --- 5. SPACIOUS COVERED FRONT PORCH (6.40m x 1.85m), 3 ZERO-Z-FIGHT STAIRS & REFINED PORCH ROOF ---
    py0, py1 = y1 + 12.0, y1 + 196.0  # Y in [342..526]
    pw_tot = 640.0
    # Deep masonry porch apron stops strictly at Z = +35.0 cm (4.5 cm below oak deck planks!)
    b.block("Porch_Plinth", (0.0, 0.5 * (py0 + py1), -25.0), (pw_tot, py1 - py0, 120.0), mat="Footing", bevel_cm=1.0, segments=1)
    b.block("Porch_PlinthCap", (0.0, py1 + 2.5, 33.0), (pw_tot + 8.0, 11.0, 5.5), mat="Flagstone", bevel_cm=0.6, segments=1)
    for jx in (-298.0, -198.0, -98.0, 0.0, 98.0, 198.0, 298.0):
        b.block(f"PorchJoist_{jx:.0f}", (jx, 0.5 * (py0 + py1), 37.0), (11.5, py1 - py0 - 6.0, 4.0), mat="DarkWood", bevel_cm=0.2, segments=1)
    for pi in range(11):
        py_c = py0 + 8.5 + pi * ((py1 - py0 - 15.0) / 10.0)
        b.plank(f"PorchDeck_{pi}", (0.0, py_c, 40.6), (pw_tot - 4.0, 15.6, 2.8), mat="OiledOak", wear=0.14)
    b.block("PorchDeck_Nos", (0.0, py1 + 1.8, 40.5), (pw_tot + 4.0, 6.5, 4.5), mat="DarkWood", bevel_cm=0.35, segments=1)
    b.add_collider((0.0, 0.5 * (py0 + py1), 21.0), (pw_tot + 4.0, py1 - py0 + 4.0, 42.0))  # Top strictly at Z = +42.0 cm!

    # 3 Wide Zero-Z-Fight Flagstone Stairs descending from Z=+42.0 -> flat terrace Z=0.0!
    stair_slices = [
        (526.0, 562.0, 29.5, 212.0),
        (562.0, 598.0, 16.5, 220.0),
        (598.0, 636.0,  3.5, 228.0),
    ]
    for si, (ya, yb, sz_top, sw) in enumerate(stair_slices):
        sy_c = 0.5 * (ya + yb)
        sd = yb - ya
        base_top = sz_top - 6.4
        base_bot = -52.0
        base_h = base_top - base_bot
        b.block(f"PorchStep_Base_{si}", (0.0, sy_c, base_bot + base_h * 0.5),
                (sw, sd - 0.5, base_h), mat="Footing", bevel_cm=0.5, segments=1)
        slab_w = (sw + 2.0) / 3.0
        for ti in range(3):
            tx = -sw * 0.5 - 1.0 + (ti + 0.5) * slab_w
            b.block(f"PorchStep_Tread_{si}_{ti}", (tx, sy_c + 1.5, sz_top - 3.0),
                    (slab_w - 1.0, sd + 2.6, 6.0), mat="Flagstone", bevel_cm=0.7, segments=1)
        b.add_collider((0.0, sy_c + 1.0, sz_top - 15.0), (sw + 4.0, sd + 2.0, 30.0))

    # Flanking stepped Normandy stone cheek walls along stair edges (X = ±124 cm)
    for sx in (-1, 1):
        b.block(f"StepCheek_Up_{sx}", (sx * 124.0, 560.0, -5.0), (26.0, 68.0, 96.0), mat="Stone", bevel_cm=0.85, segments=1)
        b.block(f"StepCheekCap_Up_{sx}", (sx * 124.0, 560.0, 46.2), (31.0, 72.0, 6.0), mat="Flagstone", bevel_cm=0.7, segments=1)
        b.block(f"StepCheek_Lo_{sx}", (sx * 128.0, 616.0, -14.0), (26.0, 46.0, 76.0), mat="Stone", bevel_cm=0.85, segments=1)
        b.block(f"StepCheekCap_Lo_{sx}", (sx * 128.0, 616.0, 27.2), (31.0, 50.0, 6.0), mat="Flagstone", bevel_cm=0.7, segments=1)
        b.add_collider((sx * 126.0, 584.0, 20.0), (30.0, 120.0, 68.0))

    # 6 Heavy Normandy Porch Columns + Stone Plinths + Iron Shoes + Diamond Railings (wide 190 cm entry!)
    post_xs = (-300.0, -196.0, -96.0, 96.0, 196.0, 300.0)
    post_y = py1 - 14.0  # Y = 512
    beam_z = 274.0       # Porch header beam Z in [265..283]
    for px in post_xs:
        b.block(f"PorchPier_{px:.0f}", (px, post_y, 51.0), (26.0, 26.0, 18.0), mat="Stone", bevel_cm=0.8, segments=1)
        b.block(f"PorchPierCap_{px:.0f}", (px, post_y, 61.4), (28.5, 28.5, 2.8), mat="Flagstone", bevel_cm=0.35, segments=1)
        b.block(f"PorchIronShoe_{px:.0f}", (px, post_y, 66.5), (19.5, 19.5, 7.5), mat="ScaleIron", bevel_cm=0.2, segments=1)
        b.block(f"PorchPost_{px:.0f}", (px, post_y, 166.0), (17.0, 17.0, 202.0), mat="DarkWood", bevel_cm=0.4, segments=1)
        b.block(f"PorchCap_{px:.0f}", (px, post_y, 261.0), (23.0, 23.0, 8.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.add_collider((px, post_y, 160.0), (22.0, 22.0, 236.0))
        b.block(f"PorchTieY_{px:.0f}", (px, 0.5 * (y1 + post_y), beam_z), (14.5, post_y - y1, 16.5), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.beam(f"PorchBraceY_{px:.0f}", (px, post_y - 4.0, 222.0), (px, post_y - 54.0, beam_z - 4.0), 9.0, 9.8, mat="DarkWood")
        b.block(f"PorchStrap_{px:.0f}", (px, post_y + 9.4, beam_z), (18.5, 2.2, 14.5), mat="ScaleIron", bevel_cm=0.15, segments=1)

    b.block("Porch_Beam", (0.0, post_y, beam_z), (pw_tot + 8.0, 18.5, 18.5), mat="DarkWood", bevel_cm=0.35, segments=1)
    b.block("Porch_WallLedger", (0.0, y1 + 14.0, 344.0), (pw_tot + 24.0, 14.0, 16.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    for sx in (-1, 1):
        b.beam(f"PorchBraceX_In_{sx}", (sx * 96.0, post_y, 222.0), (sx * 46.0, post_y, beam_z - 5.0), 9.2, 10.2, mat="DarkWood")
        b.beam(f"PorchBraceX_Out_{sx}", (sx * 300.0, post_y, 226.0), (sx * 256.0, post_y, beam_z - 5.0), 8.8, 9.8, mat="DarkWood")
        # Front porch railings (2 bays per side: [96..196] & [196..300])
        for ba, bb in ((104.0, 188.0), (204.0, 292.0)):
            bc = sx * 0.5 * (ba + bb)
            bl = bb - ba
            b.block(f"PorchRailTop_F_{sx}_{ba:.0f}", (bc, post_y, 128.0), (bl + 8.0, 10.5, 7.2), mat="DarkWood", bevel_cm=0.35, segments=1)
            b.block(f"PorchRailBot_F_{sx}_{ba:.0f}", (bc, post_y, 64.0),  (bl + 8.0, 7.8, 6.2), mat="DarkWood", bevel_cm=0.25, segments=1)
            for bi in range(3):
                bx = sx * (ba + 14.0 + bi * ((bl - 28.0) / 2.0))
                b.block(f"PorchBal_F_{sx}_{ba:.0f}_{bi}", (bx, post_y, 96.0), (5.5, 5.5, 58.0), mat="Oak", bevel_cm=0.2, segments=1)
            b.beam(f"PorchDiag_F_{sx}_{ba:.0f}", (sx * ba, post_y, 68.0), (sx * bb, post_y, 124.0), 4.2, 4.2, mat="DarkWood")
        # Side porch railings (Y in [344..500])
        b.block(f"PorchRailTop_S_{sx}", (sx * 300.0, 0.5 * (y1 + post_y), 128.0), (10.5, post_y - y1 - 12.0, 7.2), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.block(f"PorchRailBot_S_{sx}", (sx * 300.0, 0.5 * (y1 + post_y), 64.0),  (7.8, post_y - y1 - 12.0, 6.2), mat="DarkWood", bevel_cm=0.25, segments=1)
        for bi in range(5):
            by = y1 + 26.0 + bi * 34.0
            b.block(f"PorchBal_S_{sx}_{bi}", (sx * 300.0, by, 96.0), (5.5, 5.5, 58.0), mat="Oak", bevel_cm=0.2, segments=1)
        b.beam(f"PorchDiag_S_{sx}", (sx * 300.0, y1 + 18.0, 68.0), (sx * 300.0, post_y - 16.0, 124.0), 4.2, 4.2, mat="DarkWood")
        b.add_collider((sx * 198.0, post_y, 90.0), (206.0, 14.0, 92.0))
        b.add_collider((sx * 300.0, 0.5 * (y1 + post_y), 90.0), (14.0, post_y - y1, 92.0))

    # Full-width Normandy Porch Roof (11 exposed rafters + dark-oak soffit + dark mossy thatch + crisp fascia)
    pr_y0, pr_y1 = 326.0, 554.0
    pr_z0, pr_z1 = 356.0, 266.0
    pr_x0, pr_x1 = -342.0, 342.0

    def porch_roof_z(yv):
        t = (yv - pr_y0) / (pr_y1 - pr_y0)
        return pr_z0 + (pr_z1 - pr_z0) * t

    for rx in (-300.0, -240.0, -180.0, -120.0, -60.0, 0.0, 60.0, 120.0, 180.0, 240.0, 300.0):
        b.beam(f"PorchRafter_{rx:.0f}",
               (rx, pr_y0 + 2.0, porch_roof_z(pr_y0 + 2.0) - 5.0),
               (rx, pr_y1 - 2.0, porch_roof_z(pr_y1 - 2.0) - 5.0),
               8.8, 12.0, mat="DarkWood")
    sof_grid, pth_grid = [], []
    for i in range(9):
        xv = pr_x0 + (pr_x1 - pr_x0) * (i / 8.0)
        s_row, t_row = [], []
        for j in range(6):
            yv = pr_y0 + (pr_y1 - pr_y0) * (j / 5.0)
            t = (yv - pr_y0) / (pr_y1 - pr_y0)
            s_row.append((xv, yv, porch_roof_z(yv) + 3.0))
            t_row.append((xv, yv - 1.5, porch_roof_z(yv) + 20.0 + 3.5 * (max(0.0, t) ** 2.2)))
        sof_grid.append(s_row)
        pth_grid.append(t_row)
    b.thick_grid("PorchRoof_Soffit", sof_grid, thick_cm=4.5, mat="DarkWood", rim_mat="DarkWood", uv_scale_cm=145.0)
    b.thick_grid("PorchRoof_Thatch", pth_grid, thick_cm=16.5, mat="MossyThatch", rim_mat="DarkWood", uv_scale_cm=165.0)
    b.block("PorchRoof_FrontFascia", (0.0, pr_y1 + 0.5, pr_z1 + 9.0), (pr_x1 - pr_x0 + 12.0, 6.2, 24.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    for sx in (-1, 1):
        b.beam(f"PorchRoof_SideBarge_{sx}", (sx * (pr_x1 - 1.0), pr_y0, pr_z0 + 12.0),
               (sx * (pr_x1 - 1.0), pr_y1 + 2.0, pr_z1 + 10.0), 6.8, 22.0, mat="DarkWood")

    # Refined, Proportionate Normandy Half-Timber Entry Gable Pediment (flush on Porch_Beam Z=283!)
    gb_hw = 110.0
    gb_z0 = beam_z + 9.2
    gb_z1 = 368.0
    gb_y_face = post_y
    gb_y_back = 310.0
    gb_y_eave = 556.0
    g_ht = 9.2
    g_pts = [
        (-gb_hw + 2.0, gb_y_face - g_ht, gb_z0 - 2.0), (gb_hw - 2.0, gb_y_face - g_ht, gb_z0 - 2.0), (0.0, gb_y_face - g_ht, gb_z1 + 4.0),
        (-gb_hw + 2.0, gb_y_face + g_ht, gb_z0 - 2.0), (gb_hw - 2.0, gb_y_face + g_ht, gb_z0 - 2.0), (0.0, gb_y_face + g_ht, gb_z1 + 4.0),
    ]
    g_faces = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
    g_obj = b._new_mesh_obj("PorchGable_Pediment", g_pts, g_faces, "Lime")
    b._bake_smooth(g_obj, 35.0)
    b._uv_box(g_obj, long_axis=2)
    b.block("PorchGable_Tie", (0.0, gb_y_face, gb_z0 + 4.5), (gb_hw * 2.0, 20.5, 11.5), mat="DarkWood", bevel_cm=0.3, segments=1)
    b.block("PorchGable_KingPost", (0.0, gb_y_face, 0.5 * (gb_z0 + gb_z1)), (12.5, 21.0, gb_z1 - gb_z0 - 4.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for sx in (-1, 1):
        b.beam(f"PorchGable_Strut_{sx}", (0.0, gb_y_face, gb_z0 + 10.0), (sx * 54.0, gb_y_face, gb_z0 + 44.0), 8.5, 20.0, mat="DarkWood")
    for side in (-1, 1):
        s_grid, t_grid = [], []
        for i in range(6):
            yv = gb_y_back + (gb_y_eave - gb_y_back) * (i / 5.0)
            s_row, t_row = [], []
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
               (-side * 8.0, gb_y_eave - 0.5, gb_z1 + 19.0), 7.5, 19.5, mat="DarkWood")
    b.tube("PorchGable_Ridge", [(0.0, gb_y_back - 6.0, gb_z1 + 22.0), (0.0, gb_y_eave + 4.0, gb_z1 + 22.0)],
           radius_cm=12.0, mat="MossyThatch", sides=8)
    b.lathe("PorchGable_Finial", (0.0, gb_y_eave - 2.0, gb_z1 + 6.0), [
        (-16.0, 0.0), (-12.0, 3.8), (-4.0, 2.6), (12.0, 3.5), (26.0, 5.2), (38.0, 2.2), (48.0, 0.0)
    ], mat="DarkWood", sides=8, cap_mat="DarkWood")

    # Forged iron porch lantern bracket on right entry column (X=+96, Y=512)
    b.beam("PorchLanternArm", (96.0, post_y + 4.0, 254.0), (96.0, post_y + 52.0, 262.0), 3.6, 3.6, mat="ScaleIron")
    b.beam("PorchLanternBrace", (96.0, post_y + 4.0, 224.0), (96.0, post_y + 38.0, 258.0), 2.8, 2.8, mat="ScaleIron")
    b.ring_torus("PorchLanternHook", (96.0, post_y + 50.0, 256.0), 4.0, 1.0, mat="ScaleIron", axis="X")

    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.55, 0.28))


# =============================================================================
# 2. AAA OUTDOOR CAULDRON HEARTH & TRAMMEL TRIPOD (0.0 cm AIR GAP, SOOT PATINA!)
# =============================================================================
def build_cauldron_rig_r5() -> dict:
    """SM_WitchHut_CauldronRig_R5: Irregular soot-blackened stone hearth, charred ember mound,
    grounded iron trivet (Z_top=+19cm -> cauldron feet seat flush at +18cm!), square-forged tripod,
    physically interlocking ratchet trammel & chain + bail arch + side ladle rack."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_CauldronRig_R5", seed=202611296, ground_mud_cm=48.0)
    rng = random.Random(202611296)

    # 1) 18 Hand-varied irregular Normandy fieldstone hearth stones (staggered sizes, subtle tilts, soot inner lining!)
    n_st = 18
    for i in range(n_st):
        ang = (i + rng.uniform(-0.08, 0.08)) * math.tau / n_st
        r = 85.0 + rng.uniform(-3.0, 4.5)
        sx, sy = r * math.cos(ang), r * math.sin(ang)
        top_z = 17.5 + rng.uniform(-2.0, 6.5)
        h_st = top_z + 42.0
        w_st = 28.0 + rng.uniform(-3.5, 6.0)
        d_st = 23.0 + rng.uniform(-2.5, 4.5)
        # Inner stones near fire use SootStone; outer varied mossy fieldstones alternate Stone/Footing
        mat_s = "SootStone" if (i % 3 == 0) else ("Stone" if (i % 2 == 0) else "Footing")
        b.block(f"HearthStone_{i}", (sx, sy, top_z - h_st * 0.5), (w_st, d_st, h_st),
                mat=mat_s, rot_deg=(rng.uniform(-4.5, 4.5), rng.uniform(-4.5, 4.5), math.degrees(ang) + 90.0),
                bevel_cm=3.6, segments=2)
        # Add 6 smaller wedged outer chock stones around base for grounded organic rubble skirt
        if i % 3 == 1:
            r_out = r + 15.0 + rng.uniform(-2.0, 3.5)
            b.block(f"HearthRubble_{i}", (r_out * math.cos(ang + 0.12), r_out * math.sin(ang + 0.12), -3.0),
                    (19.0 + rng.uniform(0, 6), 16.0 + rng.uniform(0, 5), 24.0),
                    mat="Footing", rot_deg=(rng.uniform(-8, 8), rng.uniform(-8, 8), rng.uniform(0, 180)),
                    bevel_cm=3.2, segments=2)

    # 2) Sculpted organic dark-soot ash & charcoal dome inside hearth (Z = +3..+12 cm, NO flat clean concrete!)
    nu_a, nv_a = 13, 13
    ash_grid = []
    for i in range(nu_a):
        u = -1.0 + 2.0 * i / (nu_a - 1)
        row = []
        for j in range(nv_a):
            v = -1.0 + 2.0 * j / (nv_a - 1)
            rr = min(1.0, math.hypot(u, v))
            # Organic ash mound dome highest under fire center, tapering into hearth stones
            h_dome = 11.8 * math.cos(rr * math.pi * 0.46) + 1.8 * math.sin(u * 5.2 + v * 3.7) * (1.0 - 0.5 * rr)
            row.append((u * 77.0, v * 77.0, max(2.5, h_dome)))
        ash_grid.append(row)
    b.thick_grid("HearthAshBed", ash_grid, thick_cm=16.0, mat="SootStone", rim_mat="SootStone", uv_scale_cm=90.0)

    # 6 Crossed charred split firewood logs nestled tightly in the ash bed under the trivet!
    for li, (la, lr, lz, lpitch) in enumerate((
        (12.0, 9.0, 13.5, 6.0), (68.0, 7.0, 15.0, -5.0), (128.0, 10.0, 14.2, 7.0),
        (185.0, 8.0, 15.5, -6.0), (244.0, 11.0, 13.8, 5.0), (305.0, 9.0, 14.8, -4.0),
    )):
        rad = math.radians(la)
        p_a = (math.cos(rad) * (lr - 30.0), math.sin(rad) * (lr - 30.0), lz - math.sin(math.radians(lpitch)) * 22.0)
        p_b = (math.cos(rad) * (lr + 30.0), math.sin(rad) * (lr + 30.0), lz + math.sin(math.radians(lpitch)) * 22.0)
        b.tube(f"CharredLog_{li}", [p_a, (0.5*(p_a[0]+p_b[0]), 0.5*(p_a[1]+p_b[1]), lz + 1.2), p_b],
               radius_cm=[4.8, 5.4, 4.2], mat="CharredWood", sides=7)

    # 3) Heavy Forged-Iron Hearth Trivet Ring (R=42.5cm catches ALL 3 splayed cauldron feet at Z=+18.0 with 0.0 cm gap!)
    b.ring_torus("TrivetOuterRing", (0.0, 0.0, 17.8), 42.5, 2.0, mat="ScaleIron", axis="Z", major_segs=28, minor_segs=8)
    b.ring_torus("TrivetInnerRing", (0.0, 0.0, 17.8), 24.0, 1.6, mat="ScaleIron", axis="Z", major_segs=20, minor_segs=8)
    for k in range(6):
        ka = k * math.tau / 6.0
        b.beam(f"TrivetSpoke_{k}", (0.0, 0.0, 17.6), (43.8 * math.cos(ka), 43.8 * math.sin(ka), 17.6), 2.6, 2.6, mat="ScaleIron")
        if k % 2 == 0:
            # 3 sturdy forged trivet feet anchored firmly into the ash bed & hearth stone floor!
            fx, fy = 41.5 * math.cos(ka), 41.5 * math.sin(ka)
            b.beam(f"TrivetLeg_{k}", (fx, fy, 17.6), (fx * 1.10, fy * 1.10, 2.0), 3.2, 3.2, mat="ScaleIron")

    # 4) Square-Forged Wrought-Iron Tripod + Chamfered Stone Footings + Riveted Apex Clevis (Z = -40..+232 cm)
    apex_z = 226.0
    for k in range(3):
        ang = math.radians(30.0 + k * 120.0)
        ca, sa = math.cos(ang), math.sin(ang)
        # Chamfered fieldstone footing pad embedded deeply (-42..+11 cm)
        b.block(f"TripodPad_{k}", (ca * 108.0, sa * 108.0, -15.5), (30.0, 30.0, 53.0),
                mat="Footing", rot_deg=(0.0, 0.0, math.degrees(ang) + 12.0), bevel_cm=2.0, segments=1)
        b.block(f"TripodShoe_{k}", (ca * 108.0, sa * 108.0, 12.5), (14.0, 14.0, 4.5),
                mat="ScaleIron", rot_deg=(0.0, 0.0, math.degrees(ang)), bevel_cm=0.35, segments=1)
        # Square-forged tapered wrought-iron leg (4-sided square bar, NOT shiny smooth tube!)
        leg_pts = [
            (ca * 108.0, sa * 108.0, 10.0),
            (ca * 98.0,  sa * 98.0,  68.0),
            (ca * 74.0,  sa * 74.0,  136.0),
            (ca * 36.0,  sa * 36.0,  198.0),
            (ca * 13.0,  sa * 13.0,  apex_z),
            (ca * 7.0,   sa * 7.0,   apex_z + 22.0),
        ]
        b.tube(f"TripodLeg_{k}", leg_pts, radius_cm=[3.8, 3.5, 3.2, 2.8, 2.5, 1.5], mat="ScaleIron", sides=4)
        # Forged bronze & iron decorative collars with rivets along each leg
        for cz, cr, rad_l in ((72.0, 96.5, 4.6), (144.0, 70.5, 4.2)):
            b.ring_torus(f"TripodBand_{k}_{cz:.0f}", (ca * cr, sa * cr, cz), rad_l, 1.2, mat="AntiqueBronze", axis="Z", major_segs=10)
        # Forged apex curl scroll finial
        b.ring_torus(f"TripodCurl_{k}", (ca * 10.0, sa * 10.0, apex_z + 21.0), 3.4, 1.0, mat="ScaleIron", axis="X" if k == 0 else "Y", major_segs=10)

    # Heavy riveted apex clevis ring + cross-pin
    b.ring_torus("ApexClevisRing", (0.0, 0.0, apex_z - 2.0), 15.5, 2.8, mat="ScaleIron", axis="Z", major_segs=16, minor_segs=8)
    b.ring_torus("ApexBronzeBand", (0.0, 0.0, apex_z + 4.5), 13.0, 1.8, mat="AntiqueBronze", axis="Z", major_segs=16, minor_segs=6)
    b.beam("ApexCrossPin", (-15.0, 0.0, apex_z - 2.0), (15.0, 0.0, apex_z - 2.0), 3.0, 3.0, mat="ScaleIron")

    # 5) PHYSICALLY INTERLOCKING CHAIN + RATCHET TRAMMEL + S-HOOK + CAULDRON BAIL ARCH (ZERO AIR GAPS!)
    # Chain links from Z = 222 down to Z = 152 (pitch 11.5 cm, link major_r = 7.2 cm -> outer height 17.6 cm -> TRUE INTERLOCK!)
    for ci in range(7):
        cz = 220.0 - ci * 11.5
        b.ring_torus(f"InterlockChain_{ci}", (0.0, 0.0, cz), 7.2, 1.6, mat="ScaleIron",
                     axis="X" if (ci % 2 == 0) else "Y", major_segs=14, minor_segs=6)
    # Forged toothed ratchet trammel bar (Z = 112..154) with sawtooth notches & sliding hook collar
    b.block("TrammelBar", (0.0, 0.0, 132.0), (3.6, 2.2, 46.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
    for ti in range(5):
        b.block(f"TrammelTooth_{ti}", (2.4, 0.0, 118.0 + ti * 7.5), (3.0, 1.8, 3.2), mat="ScaleIron", rot_deg=(0.0, 28.0, 0.0), bevel_cm=0.1, segments=1)
    b.block("TrammelCollar", (0.0, 0.0, 126.0), (7.6, 5.2, 6.0), mat="AntiqueBronze", bevel_cm=0.25, segments=1)
    # Heavy forged S-hook interlocking through trammel bottom eye (Z=110) AND cauldron bail apex (Z=99)!
    b.tube("TrammelSHook", [
        (0.0, -5.0, 115.0), (0.0, 4.0, 113.0), (0.0, 1.0, 106.0),
        (0.0, -4.0, 99.0), (0.0, 2.0, 94.0), (0.0, 6.5, 100.0)
    ], radius_cm=1.75, mat="ScaleIron", sides=8)
    # Riveted forged iron cauldron bail arch connecting directly INTO cauldron_iron_hero lug ears at (±48.5, 0, 69)!
    bail_pts = [
        (-48.5, 0.0, 69.0), (-45.0, 0.0, 81.0), (-30.0, 0.0, 93.0), (0.0, 0.0, 99.0),
        (30.0, 0.0, 93.0), (45.0, 0.0, 81.0), (48.5, 0.0, 69.0),
    ]
    b.tube("CauldronBailArch", bail_pts, radius_cm=1.85, mat="ScaleIron", sides=8)
    for sx in (-1, 1):
        b.ring_torus(f"BailEarLoop_{sx}", (sx * 48.5, 0.0, 69.0), 3.6, 1.2, mat="ScaleIron", axis="Y", major_segs=10)

    # 6) Side Forged Utensil Bracket + Hanging Iron Stew Ladle on Tripod Leg #0 (30 deg)
    la0 = math.radians(30.0)
    bx0, by0 = 86.0 * math.cos(la0), 86.0 * math.sin(la0)
    b.beam("UtensilHookArm", (bx0, by0, 104.0), (bx0 + 18.0 * math.cos(la0 + 1.3), by0 + 18.0 * math.sin(la0 + 1.3), 107.0), 2.0, 2.0, mat="ScaleIron")
    lx_l, ly_l = bx0 + 16.0 * math.cos(la0 + 1.3), by0 + 16.0 * math.sin(la0 + 1.3)
    b.tube("HangingLadleShaft", [(lx_l, ly_l, 106.0), (lx_l, ly_l, 62.0)], radius_cm=1.1, mat="ScaleIron", sides=6)
    b.lathe("HangingLadleBowl", (lx_l, ly_l, 55.0), [(0.0, 0.0), (2.0, 6.2), (6.5, 7.4), (7.5, 6.6), (3.5, 4.8), (2.2, 0.0)], mat="ScaleIron", sides=12)

    b.add_collider((0.0, 0.0, 62.0), (176.0, 176.0, 136.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.52, 0.25))


def build_cauldron_liquid_r5() -> dict:
    """SM_WitchHut_CauldronLiquid_R5: Domed brew meniscus (R=39.5 cm)."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_CauldronLiquid_R5", seed=202611297, ground_mud_cm=0.0)
    b.lathe("BrewMeniscus", (0.0, 0.0, 0.0), [
        (-5.0, 0.0), (-5.0, 36.0), (-1.0, 39.5), (1.8, 36.5), (3.4, 24.0), (4.2, 10.0), (4.5, 0.0)
    ], mat="PoisonBrew", sides=28, cap_mat="PoisonBrew")
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.55))


# =============================================================================
# 3. GROUNDED LOW-PROFILE ASHLAR RUNESTONE DAIS & FORGED GOTHIC CAGE (R5!)
# =============================================================================
def build_cage_base_r5() -> dict:
    """SM_WitchHut_CageBase_R5: Grounded 24cm stepped ashlar octagonal dais, 16 beveled flagstone pavers,
    tarnished-bronze ritual ring, 2 approach steps, and 6 course-hewn ashlar runestone monoliths with
    riveted collars, carved slate/verdigris rune tablets, and stone lantern capitals + smoky quartz shards."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_CageBase_R5", seed=202611298, ground_mud_cm=55.0)
    rng = random.Random(202611298)

    # 1) Grounded 2-tier stepped octagonal Normandy ashlar dais (Z = -42..+24.0 cm — NO giant concrete cliff!)
    b.lathe("Dais_LowerStep", (0.0, 0.0, 0.0), [
        (-45.0, 236.0), (0.0, 234.0), (11.5, 230.0), (12.0, 206.0), (12.0, 0.0)
    ], mat="Footing", sides=8, cap_mat="Footing")
    b.lathe("Dais_UpperCore", (0.0, 0.0, 0.0), [
        (11.0, 208.0), (20.8, 204.0), (20.8, 0.0)
    ], mat="Stone", sides=8, cap_mat="Footing")

    # 16 Radiating hand-laid beveled Normandy flagstone paving slabs (Z_top = +24.0 cm, crisp mortar shadow joints!)
    b.lathe("Dais_CenterFlag", (0.0, 0.0, 20.5), [
        (0.0, 0.0), (0.0, 72.0), (3.5, 70.5), (3.5, 0.0)
    ], mat="Flagstone", sides=8, cap_mat="Flagstone")
    for k in range(16):
        a = (k + 0.5) * math.tau / 16.0
        z_jit = rng.uniform(-0.35, 0.35)
        b.block(f"DaisSlab_{k}", (128.0 * math.cos(a), 128.0 * math.sin(a), 22.0 + z_jit),
                (94.0, 44.0, 3.8), mat="Flagstone" if (k % 2 == 0) else "Stone",
                rot_deg=(0.0, 0.0, math.degrees(a)), bevel_cm=0.75, segments=1)
    # 8 Heavy chamfered octagonal rim coping blocks around dais edge (Z_top = +24.8 cm)
    for k in range(8):
        a = (k + 0.5) * math.tau / 8.0
        b.block(f"DaisCoping_{k}", (192.0 * math.cos(a), 192.0 * math.sin(a), 22.2),
                (26.0, 154.0, 5.2), mat="Flagstone", rot_deg=(0.0, 0.0, math.degrees(a)),
                bevel_cm=0.9, segments=1)
        # Mossy tucked perimeter curb rubble rocks around outer base (skipping +X entry step bay k=0,7)
        if k not in (0, 7):
            ar = a + rng.uniform(-0.18, 0.18)
            b.block(f"DaisSkirtRock_{k}", (234.0 * math.cos(ar), 234.0 * math.sin(ar), 4.0),
                    (32.0 + rng.uniform(0, 12), 24.0 + rng.uniform(0, 8), 24.0),
                    mat="Footing", rot_deg=(rng.uniform(-6, 6), rng.uniform(-6, 6), math.degrees(ar)),
                    bevel_cm=3.2, segments=2)

    # Recessed weathered tarnished-bronze & dark-iron inlaid ritual circle + 12 bronze bolt studs (NO neon glow!)
    b.ring_torus("RitualOuterBronze", (0.0, 0.0, 24.1), 136.0, 2.0, mat="AntiqueBronze", axis="Z", major_segs=36, minor_segs=8)
    b.ring_torus("RitualInnerIron",   (0.0, 0.0, 24.0), 122.0, 1.2, mat="ScaleIron", axis="Z", major_segs=36, minor_segs=6)
    for ri in range(12):
        ra = ri * math.tau / 12.0
        b.bolt((129.0 * math.cos(ra), 129.0 * math.sin(ra), 24.3), axis="Z", radius_cm=1.8, height_cm=0.9, mat="RuneCopper")

    # 2 Broad chamfered Normandy stone entry steps on local +X (aligned with +18 deg courtyard axis!)
    b.block("DaisStep_UpBase", (212.0, 0.0, -14.0), (28.0, 128.0, 48.0), mat="Footing", bevel_cm=0.6, segments=1)
    for ti in range(3):
        b.block(f"DaisStep_UpSlab_{ti}", (213.5, -42.0 + ti * 42.0, 12.8), (31.0, 40.5, 5.4), mat="Flagstone", bevel_cm=0.75, segments=1)
    b.block("DaisStep_LoBase", (242.0, 0.0, -19.0), (28.0, 138.0, 38.0), mat="Footing", bevel_cm=0.6, segments=1)
    for ti in range(3):
        b.block(f"DaisStep_LoSlab_{ti}", (243.5, -45.0 + ti * 45.0, 2.8), (31.0, 43.5, 5.4), mat="Flagstone", bevel_cm=0.75, segments=1)
    b.add_collider((226.0, 0.0, 6.0), (66.0, 138.0, 24.0))

    # 2) 6 Sculpted Course-Hewn Ashlar Runestone Monoliths (R = 178 cm, Z = +24..+196 cm!)
    for k in range(6):
        ang = math.radians(30.0 + k * 60.0)
        ox, oy = 178.0 * math.cos(ang), 178.0 * math.sin(ang)
        deg = math.degrees(ang)
        b.push_xform((ox, oy, 24.0), (0.0, 0.0, deg))
        # Double-stepped ashlar plinth with forged iron anchor cramps bolted into dais
        b.block(f"ObBaseLo_{k}", (0.0, 0.0, 6.5), (48.0, 48.0, 13.0), mat="Footing", bevel_cm=1.3, segments=1)
        b.block(f"ObBaseHi_{k}", (0.0, 0.0, 18.0), (40.0, 40.0, 11.0), mat="Flagstone", bevel_cm=1.0, segments=1)
        for sx in (-1, 1):
            b.block(f"ObCramp_{k}_{sx}", (sx * 24.0, 0.0, 5.5), (8.0, 5.5, 11.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
            b.bolt((sx * 28.0, 0.0, 6.0), axis="X", radius_cm=1.0, height_cm=0.8, mat="ScaleIron")

        # 4 Stacked, subtly staggered & beveled ashlar stone masonry courses (authentic hand-cut medieval stonework!)
        courses = [
            (23.5, 29.0, 34.5, 34.5, "Stone"),
            (53.0, 30.0, 32.0, 32.0, "Footing" if k % 2 == 0 else "Stone"),
            (83.5, 28.0, 29.5, 29.5, "Stone"),
            (112.0, 22.0, 27.5, 27.5, "Flagstone"),
        ]
        for ci, (zc0, ch, cw, cd, cmat) in enumerate(courses):
            yaw_j = rng.uniform(-2.2, 2.2)
            b.block(f"ObCourse_{k}_{ci}", (0.0, 0.0, zc0 + ch * 0.5), (cw, cd, ch - 0.6),
                    mat=cmat, rot_deg=(0.0, 0.0, yaw_j), bevel_cm=1.4, segments=2)

        # Heavy hammered-iron & patinated-bronze collar bands with 8 real rivets locking courses
        for bz, bw, bmat in ((52.5, 34.2, "AntiqueBronze"), (111.5, 29.8, "AntiqueBronze")):
            b.block(f"ObBand_{k}_{bz:.0f}", (0.0, 0.0, bz), (bw, bw, 5.4), mat=bmat, bevel_cm=0.35, segments=1)
            hw = bw * 0.5 + 0.5
            for rx in (-hw * 0.55, hw * 0.55):
                b.bolt((rx, hw, bz), axis="Y", radius_cm=0.95, height_cm=0.8, mat="ScaleIron")
                b.bolt((rx, -hw, bz), axis="Y", radius_cm=0.95, height_cm=0.8, mat="ScaleIron")
                b.bolt((hw, rx, bz), axis="X", radius_cm=0.95, height_cm=0.8, mat="ScaleIron")
                b.bolt((-hw, rx, bz), axis="X", radius_cm=0.95, height_cm=0.8, mat="ScaleIron")

        # Deeply framed dark-slate rune tablets on inner & outer faces with raised aged-verdigris/bronze sigils!
        for sx in (-1, 1):
            b.block(f"ObTabletFrame_{k}_{sx}", (sx * 15.8, 0.0, 82.0), (3.0, 14.5, 48.0), mat="ScaleIron", bevel_cm=0.35, segments=1)
            b.block(f"ObTabletSlate_{k}_{sx}", (sx * 16.8, 0.0, 82.0), (1.8, 10.6, 42.0), mat="Slate", bevel_cm=0.2, segments=1)
            b.block(f"ObRuneSpine_{k}_{sx}", (sx * 17.6, 0.0, 82.0), (1.4, 2.2, 34.0), mat="RuneCopper", bevel_cm=0.15, segments=1)
            b.beam(f"ObRuneTop_{k}_{sx}", (sx * 17.7, -3.5, 91.0), (sx * 17.7, 3.5, 97.0), 1.4, 1.8, mat="RuneCopper")
            b.beam(f"ObRuneMid_{k}_{sx}", (sx * 17.7, -3.5, 81.0), (sx * 17.7, 3.5, 76.0), 1.4, 1.8, mat="RuneCopper")
            b.beam(f"ObRuneBot_{k}_{sx}", (sx * 17.7, 3.5, 72.0), (sx * 17.7, -3.5, 66.0), 1.4, 1.8, mat="RuneCopper")

        # Molded Normandy stone capital cornice + forged iron lantern cage cradling dark smoky crystal shard!
        b.block(f"ObCapLo_{k}", (0.0, 0.0, 137.5), (34.0, 34.0, 7.0), mat="Flagstone", bevel_cm=0.9, segments=1)
        b.block(f"ObCapHi_{k}", (0.0, 0.0, 143.0), (28.0, 28.0, 4.5), mat="Stone", bevel_cm=0.6, segments=1)
        b.ring_torus(f"ObBrazierRim_{k}", (0.0, 0.0, 146.5), 10.5, 1.6, mat="ScaleIron", axis="Z", major_segs=12)
        b.lathe(f"ObQuartzCore_{k}", (0.0, 0.0, 144.0), [
            (0.0, 4.5), (6.0, 7.2), (17.0, 5.8), (26.0, 0.0)
        ], mat="Crystal", sides=6, cap_mat="Crystal")
        # 2 smaller tilted quartz side crystals for organic mineral cluster silhouette (NOT a single pyramid!)
        for qi, (qx, qy, qrot) in enumerate(((-5.2, 3.0, (16.0, -14.0, 35.0)), (4.8, -3.5, (-14.0, 18.0, -40.0)))):
            b.lathe(f"ObQuartzSub_{k}_{qi}", (qx, qy, 144.5), [
                (0.0, 2.6), (6.0, 3.4), (15.0, 0.0)
            ], mat="Crystal", sides=6, rot_deg=qrot, cap_mat="Crystal")
        for pi in range(4):
            pa = pi * math.tau / 4.0 + math.radians(45.0)
            b.beam(f"ObProng_{k}_{pi}", (11.2 * math.cos(pa), 11.2 * math.sin(pa), 144.0),
                   (7.8 * math.cos(pa), 7.8 * math.sin(pa), 165.0), 1.8, 1.8, mat="ScaleIron")
        b.pop_xform()
        b.add_collider((ox, oy, 102.0), (42.0, 42.0, 160.0), yaw_deg=deg)

    # Walkable dais floor collider (top strictly at Z = +24.0 cm!)
    b.add_collider((0.0, 0.0, 10.0), (392.0, 392.0, 28.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.55, 0.28))


def build_cage_barrier_r5() -> dict:
    """SM_WitchHut_CageBarrier_R5: Forged Gothic iron cage bolted onto all 6 obelisk capitals + padlock + smoky veil."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_CageBarrier_R5", seed=202611299, ground_mud_cm=0.0)

    for k in range(6):
        ang = math.radians(30.0 + k * 60.0)
        ca, sa = math.cos(ang), math.sin(ang)
        # Bolted iron shoe collar wrapping the top of each obelisk capital (Z = 166..174 cm — ZERO floating!)
        b.ring_torus(f"RibCapShoe_{k}", (ca * 178.0, sa * 178.0, 168.0), 12.0, 2.2, mat="ScaleIron", axis="Z", major_segs=12)
        rib_pts = [
            (ca * 178.0, sa * 178.0, 168.0),
            (ca * 174.0, sa * 174.0, 218.0),
            (ca * 146.0, sa * 146.0, 268.0),
            (ca * 92.0,  sa * 92.0,  310.0),
            (ca * 30.0,  sa * 30.0,  334.0),
        ]
        b.tube(f"GothicRib_{k}", rib_pts, radius_cm=[3.4, 3.0, 2.7, 2.5, 2.2], mat="ScaleIron", sides=6)
        # Gusset scroll brace at springer
        b.beam(f"RibGusset_{k}", (ca * 176.0, sa * 176.0, 184.0), (ca * 164.0, sa * 164.0, 206.0), 2.2, 2.2, mat="AntiqueBronze")
        for sub in (1, 2):
            a_p = ang + math.radians(sub * 20.0)
            px, py = 177.0 * math.cos(a_p), 177.0 * math.sin(a_p)
            # Forged floor socket plate + square-section iron picket!
            b.block(f"PicketFoot_{k}_{sub}", (px, py, 26.0), (7.5, 7.5, 4.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
            b.tube(f"Picket_{k}_{sub}", [
                (px, py, 24.0), (px, py, 164.0), (px * 0.94, py * 0.94, 220.0), (px * 0.72, py * 0.72, 282.0)
            ], radius_cm=1.75, mat="ScaleIron", sides=4)

    b.ring_torus("CageRing_Lo", (0.0, 0.0, 102.0), 177.0, 2.6, mat="ScaleIron", axis="Z", major_segs=36, minor_segs=8)
    b.ring_torus("CageRing_Hi", (0.0, 0.0, 204.0), 172.0, 2.6, mat="ScaleIron", axis="Z", major_segs=36, minor_segs=8)
    b.ring_torus("CageRing_Crown", (0.0, 0.0, 334.0), 30.0, 3.2, mat="AntiqueBronze", axis="Z", major_segs=18, minor_segs=8)
    b.lathe("CageApexFinial", (0.0, 0.0, 318.0), [
        (0.0, 0.0), (14.0, 12.5), (26.0, 8.5), (44.0, 4.5), (72.0, 0.0)
    ], mat="ScaleIron", sides=8, cap_mat="ScaleIron")
    # Heavy forged iron padlock clasp on +X entry gate bay (Z = 102 cm!)
    b.block("CagePadlockBody", (179.0, 0.0, 96.0), (6.5, 13.0, 16.0), mat="AntiqueBronze", bevel_cm=0.5, segments=1)
    b.ring_torus("CagePadlockShackle", (179.0, 0.0, 106.0), 5.2, 1.3, mat="ScaleIron", axis="X", major_segs=12)

    b.lathe("ArcaneVeil", (0.0, 0.0, 25.0), [
        (0.0, 171.0), (170.0, 171.0), (226.0, 148.0), (274.0, 98.0), (304.0, 32.0), (308.0, 0.0),
        (305.0, 0.0), (301.0, 31.0), (271.0, 96.0), (224.0, 146.0), (170.0, 169.0), (0.0, 169.0), (0.0, 171.0)
    ], mat="ArcaneBarrier", sides=24, cap_mat="ArcaneBarrier")

    for k in range(6):
        ang = math.radians(k * 60.0)
        b.add_collider((176.0 * math.cos(ang), 176.0 * math.sin(ang), 152.0), (22.0, 188.0, 246.0), yaw_deg=math.degrees(ang))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.55, 0.28))


# =============================================================================
# 4. NORMANDY MORTISED TIMBER & STONE COMPOUND FENCES + GATEPOSTS + TOTEM + SHELF
# =============================================================================
def build_fence_panel_r5(broken: bool = False) -> dict:
    """SM_WitchHut_FencePanel_R5 / FenceBroken_R5: 260 cm weathered Normandy timber-and-stone compound fence."""
    name = "SM_WitchHut_FenceBroken_R5" if broken else "SM_WitchHut_FencePanel_R5"
    clear_scene()
    b = pg.AssetBuilder(name, seed=202611301 if not broken else 202611302, ground_mud_cm=50.0)
    rng = random.Random(202611301 if not broken else 202611302)

    span = 260.0
    # Buried stone curb footing along fence base (Z in [-36..+16] -> grounded with mossy stone roots!)
    n_curbs = 6
    cw = span / n_curbs
    for i in range(n_curbs):
        cx = -span * 0.5 + (i + 0.5) * cw
        ch = 50.0 + rng.uniform(-3.0, 5.0)
        b.block(f"FenceStone_{i}", (cx, rng.uniform(-1.5, 1.5), -36.0 + ch * 0.5),
                (cw - 1.2, 22.0 + rng.uniform(-2.0, 3.0), ch),
                mat="Footing" if (i % 2 == 0) else "Stone",
                rot_deg=(rng.uniform(-2.5, 2.5), rng.uniform(-2.5, 2.5), rng.uniform(-3.0, 3.0)),
                bevel_cm=2.2, segments=2)

    # Left chamfered oak post at X = -130 cm (embedded -42..+126 cm) with pitched weather cap & iron strap
    b.block("PostL", (-span * 0.5, 0.0, 42.0), (16.5, 16.5, 168.0), mat="DarkWood", bevel_cm=0.5, segments=1)
    b.block("PostL_Cap", (-span * 0.5, 0.0, 127.5), (19.5, 19.5, 4.5), mat="DarkWood", bevel_cm=0.6, segments=1)
    b.block("PostL_Band", (-span * 0.5, 0.0, 114.0), (17.8, 17.8, 4.2), mat="ScaleIron", bevel_cm=0.15, segments=1)
    # Center intermediate mullion post (X = 0)
    b.block("PostMid", (0.0, 0.0, 36.0), (12.5, 12.5, 152.0), mat="DarkWood", bevel_cm=0.45, segments=1)

    # 3 Horizontal split-oak mortised rails (Z = 40, 78, 112 cm) + oak dowels + diagonal brace
    rail_specs = [
        (40.0, 0.0, 0.0),
        (78.0, 0.0, 0.0),
        (112.0, -5.5 if broken else 0.0, -8.0 if broken else 0.0),
    ]
    for ri, (rz, dpitch, dz_off) in enumerate(rail_specs):
        b.plank(f"Rail_{ri}", (0.0, 0.0, rz + dz_off), (span - 4.0, 6.2, 11.5),
                mat="Oak", rot_deg=(0.0, dpitch, 0.0), wear=0.16)
        b.bolt((-span * 0.5 + 14.0, 4.0, rz + dz_off), axis="Y", radius_cm=1.1, height_cm=1.0, mat="DarkWood")
        b.bolt((0.0, 4.0, rz + dz_off), axis="Y", radius_cm=1.1, height_cm=1.0, mat="DarkWood")
    if not broken:
        b.beam("DiagBraceA", (-span * 0.5 + 8.0, 2.0, 42.0), (-6.0, 2.0, 110.0), 5.5, 8.5, mat="DarkWood")
        b.beam("DiagBraceB", (6.0, -2.0, 110.0), (span * 0.5 - 8.0, -2.0, 42.0), 5.5, 8.5, mat="DarkWood")
    else:
        b.beam("DiagBraceA", (-span * 0.5 + 8.0, 2.0, 42.0), (-6.0, 2.0, 108.0), 5.5, 8.5, mat="DarkWood")

    b.add_collider((0.0, 0.0, 60.0), (span, 24.0, 128.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.52, 0.25))


def build_fence_post_r5() -> dict:
    """SM_WitchHut_FencePost_R5: Standalone chamfered oak end post with stone footing & iron collar."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_FencePost_R5", seed=202611303, ground_mud_cm=45.0)
    b.block("FootStone", (0.0, 0.0, -10.0), (30.0, 30.0, 52.0), mat="Footing", bevel_cm=2.0, segments=2)
    b.block("PostBody", (0.0, 0.0, 45.0), (17.5, 17.5, 174.0), mat="DarkWood", bevel_cm=0.5, segments=1)
    b.block("PostCap", (0.0, 0.0, 134.0), (21.0, 21.0, 5.0), mat="DarkWood", bevel_cm=0.65, segments=1)
    b.block("IronCollar", (0.0, 0.0, 118.0), (19.0, 19.0, 4.6), mat="ScaleIron", bevel_cm=0.15, segments=1)
    b.add_collider((0.0, 0.0, 66.0), (24.0, 24.0, 136.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.50))


def build_gate_post_r5() -> dict:
    """SM_WitchHut_GatePost_R5: Normandy clearing-entrance masonry pier + heavy timber gatepost + forged lantern arm."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_GatePost_R5", seed=202611304, ground_mud_cm=55.0)
    # Deep dry-stone masonry pier base (-45..+72 cm)
    b.block("GatePier_Lo", (0.0, 0.0, -4.0), (56.0, 56.0, 82.0), mat="Footing", bevel_cm=1.8, segments=2)
    b.block("GatePier_Hi", (0.0, 0.0, 54.0), (48.0, 48.0, 34.0), mat="Stone", bevel_cm=1.4, segments=2)
    b.block("GatePier_Cap", (0.0, 0.0, 74.0), (54.0, 54.0, 7.5), mat="Flagstone", bevel_cm=0.9, segments=1)
    # Heavy chamfered dark-oak timber gatepost rising to Z = 226 cm
    b.block("GateTimber", (0.0, 0.0, 148.0), (22.0, 22.0, 152.0), mat="DarkWood", bevel_cm=0.6, segments=1)
    b.block("GateTimberCap", (0.0, 0.0, 227.0), (28.0, 28.0, 7.5), mat="DarkWood", bevel_cm=0.8, segments=1)
    b.block("GateBandLo", (0.0, 0.0, 92.0), (24.0, 24.0, 5.5), mat="ScaleIron", bevel_cm=0.2, segments=1)
    b.block("GateBandHi", (0.0, 0.0, 206.0), (24.0, 24.0, 5.5), mat="ScaleIron", bevel_cm=0.2, segments=1)
    for bz in (92.0, 206.0):
        for sx in (-12.2, 12.2):
            for sy in (-7.0, 7.0):
                b.bolt((sx, sy, bz), axis="X", radius_cm=0.9, height_cm=0.7, mat="ScaleIron")
        for sy in (-12.2, 12.2):
            for sx in (-7.0, 7.0):
                b.bolt((sx, sy, bz), axis="Y", radius_cm=0.9, height_cm=0.7, mat="ScaleIron")
    # Forged iron lantern arm projecting toward +X (inward toward roadway!)
    b.beam("GateLanternArm", (10.0, 0.0, 208.0), (54.0, 0.0, 214.0), 3.6, 3.6, mat="ScaleIron")
    b.beam("GateLanternBrace", (10.0, 0.0, 174.0), (42.0, 0.0, 210.0), 2.8, 2.8, mat="ScaleIron")
    b.ring_torus("GateLanternHook", (52.0, 0.0, 208.0), 4.0, 1.0, mat="ScaleIron", axis="Y")
    b.add_collider((0.0, 0.0, 112.0), (54.0, 54.0, 230.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.52, 0.25))


def build_totem_r5() -> dict:
    """SM_WitchHut_Totem_R5: Gnarled oak woodland totem with mossy root stones, 3-strand braided rope & riveted arm."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_Totem_R5", seed=202611305, ground_mud_cm=60.0)
    # Grounded mossy stone root cairn (-45..+22 cm)
    for ci, (ang_d, r, sz) in enumerate(((15, 16, 26), (110, 18, 24), (215, 15, 28), (305, 17, 22))):
        ra = math.radians(ang_d)
        b.block(f"TotemCairn_{ci}", (r * math.cos(ra), r * math.sin(ra), -8.0), (sz, sz * 0.82, 46.0),
                mat="Footing" if ci % 2 == 0 else "Stone", rot_deg=(4.0, -3.0, ang_d), bevel_cm=3.0, segments=2)
    trunk = [(0.0, 0.0, -50.0), (1.5, -1.5, 10.0), (-3.5, 2.5, 76.0), (4.5, -1.5, 146.0), (-2.5, 3.5, 204.0), (1.5, 5.0, 250.0)]
    b.tube("TotemTrunk", trunk, radius_cm=[11.8, 10.4, 9.0, 7.8, 6.8, 5.0], mat="DarkWood", sides=10)
    b.tube("TotemCross", [(-68.0, 2.0, 182.0), (-22.0, 4.0, 190.0), (18.0, 5.0, 196.0), (64.0, 7.0, 204.0)],
           radius_cm=[3.2, 4.5, 4.3, 2.8], mat="DarkWood", sides=8)
    for rz in (184.0, 190.0, 196.0):
        ring_pts = [(8.8 * math.cos(a), 4.0 + 8.8 * math.sin(a), rz) for a in (k * math.tau / 12.0 for k in range(12))]
        b.rope_braid(f"TotemRope_{rz:.0f}", ring_pts, radius_cm=1.35, mat="Rope", cyclic=True, pitch_cm=6.5)
    b.rope_braid("TotemRopeDiag", [(-12.0, -4.0, 178.0), (0.0, 12.0, 192.0), (12.0, -4.0, 206.0), (0.0, -6.0, 190.0)],
                 radius_cm=1.25, mat="Rope", cyclic=True, pitch_cm=6.5)
    b.ring_torus("TotemIronCollar", (1.0, 4.5, 234.0), 6.5, 1.4, mat="ScaleIron", axis="Z", major_segs=12)
    b.beam("TotemIronArm", (0.0, 5.0, 220.0), (54.0, 5.0, 228.0), 3.4, 3.4, mat="ScaleIron")
    b.beam("TotemIronBrace", (2.0, 5.0, 190.0), (38.0, 5.0, 225.0), 2.5, 2.5, mat="ScaleIron")
    b.ring_torus("TotemIronHook", (52.0, 5.0, 222.0), 3.8, 0.95, mat="ScaleIron", axis="Y")
    b.add_collider((0.0, 0.0, 115.0), (36.0, 36.0, 246.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.50, 0.25))


def build_apothecary_shelf_r5() -> dict:
    """SM_WitchHut_Shelf_R5: Gunshop-R4-grade tall carved Normandy apothecary dispensary cabinet (164x44x208 cm)."""
    clear_scene()
    b = pg.AssetBuilder("SM_WitchHut_Shelf_R5", seed=202611306, ground_mud_cm=0.0)
    w, d, h = 164.0, 44.0, 208.0
    # Base plinth + corner posts + paneled backboards
    b.block("CabPlinth", (0.0, 0.0, 6.0), (w + 2.0, d + 2.0, 12.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.block(f"Post_{sx}_{sy}", (sx * (w * 0.5 - 4.0), sy * (d * 0.5 - 4.0), h * 0.5),
                    (8.0, 8.0, h), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.block(f"SidePanel_{sx}", (sx * (w * 0.5 - 3.0), 0.0, h * 0.5),
                (2.8, d - 10.0, h - 14.0), mat="Oak", bevel_cm=0.15, segments=1)
        b.beam(f"Corbel_{sx}", (sx * (w * 0.5 - 4.0), d * 0.5 - 2.0, 182.0),
               (sx * (w * 0.5 - 4.0), d * 0.5 + 5.5, 204.0), 6.2, 6.8, mat="DarkWood")
    for bi in range(9):
        bx = -w * 0.5 + 8.0 + (bi + 0.5) * ((w - 16.0) / 9.0)
        b.plank(f"BackBoard_{bi}", (bx, -d * 0.5 + 3.0, h * 0.5 + 4.0),
                ((w - 18.0) / 9.0 - 0.55, 2.8, h - 14.0), mat="DarkWood", wear=0.07)
    # Lower enclosed cupboard (Z in [12..66]) with twin plank doors, iron strap hinges & brass ring pulls!
    b.block("LowerDivider", (0.0, 0.0, 39.0), (3.5, d - 8.0, 52.0), mat="DarkWood", bevel_cm=0.15, segments=1)
    for sx in (-1, 1):
        dx = sx * (w * 0.25 - 2.5)
        dw = w * 0.5 - 10.0
        b.plank(f"CupDoor_{sx}", (dx, d * 0.5 - 2.5, 39.0), (dw, 3.2, 50.0), mat="Oak", wear=0.08)
        for hz in (24.0, 54.0):
            b.block(f"CupHinge_{sx}_{hz:.0f}", (sx * (w * 0.5 - 20.0), d * 0.5 - 0.6, hz), (26.0, 1.4, 3.6), mat="ScaleIron", bevel_cm=0.1, segments=1)
        b.ring_torus(f"CupPull_{sx}", (sx * 10.0, d * 0.5 + 0.8, 42.0), 2.6, 0.55, mat="AntiqueBronze", axis="Y", major_segs=12)
    # 4 Oiled-Oak display shelves (Z_top = 66, 108, 148, 184 cm — exact prop seating planes!)
    for si, z_top in enumerate((66.0, 108.0, 148.0, 184.0)):
        for pi in range(2):
            py = -10.0 + pi * 20.0
            b.plank(f"Shelf_{si}_{pi}", (0.0, py, z_top - 2.0), (w - 8.0, 19.2, 4.0), mat="OiledOak", wear=0.08)
        b.block(f"ShelfTrim_{si}", (0.0, d * 0.5 - 1.5, z_top - 2.5), (w - 4.0, 3.6, 5.8), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("CrownTop", (0.0, 2.5, h + 2.0), (w + 14.0, d + 9.0, 7.0), mat="DarkWood", bevel_cm=0.55, segments=1)
    b.block("Valance", (0.0, d * 0.5 - 1.0, h - 5.0), (w - 6.0, 3.2, 10.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for sx in (-1, 1):
        b.block(f"IronStrapV_{sx}", (sx * (w * 0.5 - 1.0), d * 0.5 - 1.0, 196.0), (3.4, 5.4, 20.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        b.block(f"IronStrapH_{sx}", (sx * (w * 0.5 - 10.0), d * 0.5 - 0.5, 204.0), (18.0, 4.4, 3.4), mat="AntiqueBronze", bevel_cm=0.15, segments=1)
    b.add_collider((0.0, 0.0, h * 0.5), (w + 4.0, d + 4.0, h + 4.0))
    return b.finish(OUT_DIR, lod_ratios=(1.0, 0.55, 0.28))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        build_cottage_r5,
        build_cauldron_rig_r5,
        build_cauldron_liquid_r5,
        build_cage_base_r5,
        build_cage_barrier_r5,
        lambda: build_fence_panel_r5(broken=False),
        lambda: build_fence_panel_r5(broken=True),
        build_fence_post_r5,
        build_gate_post_r5,
        build_totem_r5,
        build_apothecary_shelf_r5,
    ]
    manifest = {}
    for fn in builders:
        info = fn()
        manifest[info["name"]] = info
        print(
            f"[WITCH-R5-FBX] {info['name']:30s} | tris={info['lods'][0]['triangles']:6d} | "
            f"open={info['open_edges']} | slots={len(info['materials']):2d} | colliders={len(info['colliders'])}",
            flush=True,
        )
    out_json = SRC_ROOT / "arch_manifest_r5.json"
    out_json.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"WITCH_HUT_R5_ARCH_COMPLETE -> {out_json}")


if __name__ == "__main__":
    main()
