"""Blender 5.1 3A Architectural & Perimeter Kit Builder for Hunting Lodge (`HunterLodge-R1`).

Produces 10 watertight, 3-LOD FBX meshes with exact KBoxElem colliders, zero-Z-fight staggered
Normandy timber/stone thicknesses (20.0 / 22.6 / 23.4 / 24.4 / 26.2 / 27.4 / 28.0 cm), and
calibrated 3-channel vertex weathering ('Col': R=crevice grime, G=ground damp/moss, B=edge wear):
  1. SM_HL_LodgeCabin           (8.8x6.2m Normandy Hunting Lodge + 2.1m covered porch + antler gable)
  2. SM_HL_LodgeCabin_Wild      (Beast-ravaged twin: torn roof breaches, splintered porch, crooked shutters)
  3. SM_HL_SmokehouseShed       (4.2x3.2m stone-firebox smokehouse + open timber butcher lean-to)
  4. SM_HL_SmokehouseShed_Wild  (Ravaged smokehouse with caved rafters & grounded debris)
  5. SM_HL_SupplyCanopy         (3.0x2.3m dispatch pallet canopy for Stage 3 daily meat & leather crates)
  6. SM_HL_GateArch             (4.4m clear span ashlar-pier & timber gateway arch w/ 10-pt stag antlers)
  7. SM_HL_GateArch_Wild        (Breached gateway arch w/ canted cracked lintel & grounded debris)
  8. SM_HL_FencePanel           (260cm mortised rustic peeled-log & split-rail fence, -55cm footing)
  9. SM_HL_FencePost            (Standalone chamfered oak closing post w/ stone footing collar)
 10. SM_HL_FenceBroken          (Self-supporting broken wild fence post + grounded slanted rails)

Source output (F-drive per dual-drive rule):
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R1_20261207/ArchFBX/
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
for _p in (PROPS_LIB, TOOLS_HL):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import props_geom as pg
from hunter_lodge_weathering import finish_with_rich_weathering

pg.UV_SCALES_M.update({
    "Footing": 1.25,
    "Flagstone": 1.35,
    "Bark": 0.85,
    "Slate": 0.95,
    "Glass": 0.90,
    "SootStone": 1.15,
    "CharredWood": 0.85,
    "AntiqueBronze": 0.55,
    "Bone": 0.42,
    "PeltDark": 0.65,
    "PeltRusset": 0.65,
    "Straw": 0.72,
    "Parchment": 0.50,
})
pg.PREVIEW_COLORS.update({
    "Footing": (0.21, 0.20, 0.18),
    "Flagstone": (0.25, 0.24, 0.22),
    "Stone": (0.28, 0.26, 0.23),
    "Lime": (0.44, 0.39, 0.32),
    "DarkWood": (0.14, 0.10, 0.065),
    "Oak": (0.24, 0.17, 0.105),
    "OiledOak": (0.20, 0.135, 0.08),
    "ScaleIron": (0.09, 0.095, 0.10),
    "Bark": (0.14, 0.105, 0.07),
    "Slate": (0.15, 0.16, 0.175),
    "Glass": (0.10, 0.13, 0.16),
    "SootStone": (0.10, 0.095, 0.09),
    "CharredWood": (0.055, 0.048, 0.042),
    "AntiqueBronze": (0.26, 0.20, 0.12),
    "Bone": (0.58, 0.52, 0.41),
    "PeltDark": (0.16, 0.11, 0.075),
    "PeltRusset": (0.31, 0.17, 0.09),
    "Straw": (0.54, 0.43, 0.21),
    "Parchment": (0.62, 0.53, 0.38),
})

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R1_20261207")
OUT_DIR = SRC_ROOT / "ArchFBX"


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_stag_antler_emblem(b: pg.AssetBuilder, prefix: str, center_cm, facing_x=-1.0, scale=1.0, broken=False):
    """Sculpted oak trophy shield + symmetrical branching 10-point stag antlers (watertight tubes!)."""
    cx, cy, cz = center_cm
    nx = 1.0 if facing_x >= 0 else -1.0
    s = float(scale)

    # Heraldic beveled oak shield plaque
    b.block(f"{prefix}_ShieldBack", (cx, cy, cz), (4.8 * s, 38.0 * s, 44.0 * s), mat="DarkWood", bevel_cm=1.0 * s, segments=2)
    b.block(f"{prefix}_ShieldFace", (cx + nx * 2.4 * s, cy, cz), (2.4 * s, 32.0 * s, 38.0 * s), mat="OiledOak", bevel_cm=0.7 * s, segments=1)
    # Brass rim studs (pg.bolt extrudes 0..height along +X -> start at 2.9*s inside ShieldFace [1.2..3.6] -> 0 Z-fight!)
    for sy in (-13.0, 13.0):
        for sz in (-15.0, 15.0):
            b.bolt((cx + nx * (2.9 if nx > 0 else 4.4) * s, cy + sy * s, cz + sz * s), axis="X", radius_cm=1.1 * s, height_cm=1.5 * s, mat="AntiqueBronze")

    # Stylized deer skull cap + nasal bridge projecting forward
    b.lathe(f"{prefix}_SkullCap", (cx + nx * 7.5 * s, cy, cz - 2.0 * s),
            [(-7.0 * s, 3.2 * s), (-2.0 * s, 8.2 * s), (4.5 * s, 7.6 * s), (8.5 * s, 4.2 * s), (10.5 * s, 0.0)],
            mat="Bone", axis="X", rot_deg=(0.0, 0.0, 0.0 if nx > 0 else 180.0), sides=12)
    b.tube(f"{prefix}_Snout", [
        (cx + nx * 8.5 * s, cy, cz - 2.0 * s),
        (cx + nx * 15.0 * s, cy, cz - 7.5 * s),
        (cx + nx * 19.5 * s, cy, cz - 14.5 * s),
    ], radius_cm=[5.6 * s, 4.2 * s, 2.5 * s], mat="Bone", sides=10)

    # Symmetrical branching 5+5=10-point stag antlers!
    for side in (-1.0, 1.0):
        if broken and side > 0:
            # Wild state: right antler snapped cleanly at brow tine
            b.tube(f"{prefix}_AntlerSnapped", [
                (cx + nx * 8.0 * s, cy + side * 4.5 * s, cz + 5.0 * s),
                (cx + nx * 11.0 * s, cy + side * 14.0 * s, cz + 12.5 * s),
            ], radius_cm=[2.6 * s, 1.6 * s], mat="Bone", sides=8)
            continue
        tag = "L" if side < 0 else "R"
        # Main sweeping beam
        beam_pts = [
            (cx + nx * 8.0 * s,  cy + side * 4.2 * s,  cz + 4.8 * s),
            (cx + nx * 10.5 * s, cy + side * 14.5 * s, cz + 12.0 * s),
            (cx + nx * 13.0 * s, cy + side * 28.5 * s, cz + 22.0 * s),
            (cx + nx * 15.5 * s, cy + side * 40.5 * s, cz + 35.0 * s),
            (cx + nx * 14.0 * s, cy + side * 45.5 * s, cz + 49.0 * s),
            (cx + nx * 11.5 * s, cy + side * 42.0 * s, cz + 60.0 * s),
        ]
        b.tube(f"{prefix}_AntlerMain_{tag}", beam_pts,
               radius_cm=[2.7 * s, 2.35 * s, 2.05 * s, 1.75 * s, 1.25 * s, 0.45 * s], mat="Bone", sides=8)
        # Brow tine (forward)
        b.tube(f"{prefix}_BrowTine_{tag}", [
            beam_pts[1],
            (cx + nx * 19.5 * s, cy + side * 15.5 * s, cz + 17.5 * s),
            (cx + nx * 24.5 * s, cy + side * 14.0 * s, cz + 24.5 * s),
        ], radius_cm=[1.6 * s, 1.15 * s, 0.35 * s], mat="Bone", sides=7)
        # Trez tine (mid-upward)
        b.tube(f"{prefix}_TrezTine_{tag}", [
            beam_pts[2],
            (cx + nx * 20.5 * s, cy + side * 31.0 * s, cz + 31.5 * s),
            (cx + nx * 22.5 * s, cy + side * 29.0 * s, cz + 42.0 * s),
        ], radius_cm=[1.5 * s, 1.05 * s, 0.35 * s], mat="Bone", sides=7)
        # Royal outer tine
        b.tube(f"{prefix}_RoyalOut_{tag}", [
            beam_pts[3],
            (cx + nx * 17.0 * s, cy + side * 50.5 * s, cz + 43.5 * s),
            (cx + nx * 15.0 * s, cy + side * 55.0 * s, cz + 53.5 * s),
        ], radius_cm=[1.4 * s, 0.95 * s, 0.35 * s], mat="Bone", sides=7)
        # Crown inner fork
        b.tube(f"{prefix}_CrownIn_{tag}", [
            beam_pts[4],
            (cx + nx * 15.5 * s, cy + side * 36.5 * s, cz + 56.5 * s),
            (cx + nx * 14.5 * s, cy + side * 33.5 * s, cz + 63.5 * s),
        ], radius_cm=[1.15 * s, 0.78 * s, 0.32 * s], mat="Bone", sides=7)


def add_prism_gable_y(b: pg.AssetBuilder, label: str, y_pos: float, x0: float, x1: float,
                      z_base: float, z_peak: float, thick: float = 20.0, mat: str = "Lime"):
    """Watertight triangular half-timbered gable wall in XZ plane (at Y = y_pos), ridge along Y."""
    mid_x = 0.5 * (x0 + x1)
    ht = 0.5 * thick
    z_top = z_peak - 10.0
    pts = [
        (x0, y_pos - ht, z_base), (x1, y_pos - ht, z_base), (mid_x, y_pos - ht, z_top),
        (x0, y_pos + ht, z_base), (x1, y_pos + ht, z_base), (mid_x, y_pos + ht, z_top),
    ]
    faces = [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
    obj = b._new_mesh_obj(label, pts, faces, mat)
    b._bake_smooth(obj, 35.0)
    b._uv_box(obj, long_axis=2)

    # Half-timber gable studs (staggered +3.4 cm thicker than plaster to prevent Z-fighting!)
    half_x = 0.5 * (x1 - x0)
    for idx_s, s in enumerate((-0.56, -0.24, 0.24, 0.56)):
        h_s = (z_top - z_base) * (1.0 - abs(s) * 1.03) - 10.0
        if h_s > 24.0:
            b.block(f"{label}_Stud_{idx_s}", (mid_x + s * half_x, y_pos, z_base + 1.5 + 0.5 * h_s),
                    (11.0, thick + 3.4, h_s), mat="DarkWood", bevel_cm=0.35, segments=1)
    # Horizontal collar tie beam + attic wooden louver vent
    z_col = z_base + (z_top - z_base) * 0.46
    w_col = (x1 - x0) * 0.54
    b.block(f"{label}_Collar", (mid_x, y_pos, z_col), (w_col, thick + 4.4, 13.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    b.block(f"{label}_KingStud", (mid_x, y_pos, 0.5 * (z_col + z_top) - 4.0), (12.0, thick + 3.6, (z_top - z_col) - 8.0),
            mat="DarkWood", bevel_cm=0.35, segments=1)
    # Louvered gable vent frame
    b.block(f"{label}_VentFrame", (mid_x, y_pos, z_base + 54.0), (54.0, thick + 4.8, 52.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    for vi in range(4):
        b.block(f"{label}_VentSlat_{vi}", (mid_x, y_pos, z_base + 37.0 + vi * 11.0),
                (42.0, thick + 5.6, 4.2), mat="Oak", rot_deg=(0.0, 22.0 if y_pos > 0 else -22.0, 0.0), bevel_cm=0.15, segments=1)


def add_shuttered_window(b: pg.AssetBuilder, prefix: str, center_cm, axis: str, wall_t=20.0,
                         w=108.0, h=116.0, wild=False):
    """Deep-recessed Normandy mullioned leaded-glass window + stone sill + forged shutters (0 Z-fight!)."""
    cx, cy, cz = center_cm
    # axis == 'X' means wall normal is +/-X (South/North wall, width along Y)
    # axis == 'Y' means wall normal is +/-Y (West/East wall, width along X)
    ft = wall_t + 2.8    # 22.8 cm frame depth
    st = wall_t + 6.4    # 26.4 cm sill depth
    out_sign = -1.0 if (axis == "X" and cx < 0) or (axis == "Y" and cy < 0) else 1.0

    def place_box(nm, u_off, n_off, z_off, sz_u, sz_n, sz_z, mat, rot_n=0.0, bev=0.3):
        if axis == "X":
            pos = (cx + n_off, cy + u_off, cz + z_off)
            sz = (sz_n, sz_u, sz_z)
            rot = (rot_n, 0.0, 0.0)
        else:
            pos = (cx + u_off, cy + n_off, cz + z_off)
            sz = (sz_u, sz_n, sz_z)
            rot = (0.0, rot_n, 0.0)
        b.block(nm, pos, sz, mat=mat, rot_deg=rot, bevel_cm=bev, segments=1)

    # Top lintel, bottom stone drip-sill (proud +2cm past jambs -> ZERO sill/jamb Z-fight!) + corbels, left/right jambs
    place_box(f"{prefix}_Lintel", 0.0, 0.0, h * 0.5 + 7.0, w + 24.0, wall_t + 4.6, 14.0, "DarkWood", bev=0.45)
    place_box(f"{prefix}_Sill", 0.0, out_sign * 2.5, -h * 0.5 - 5.0, w + 22.0, st, 10.0, "Flagstone", bev=0.55)
    for su in (-1.0, 1.0):
        place_box(f"{prefix}_Jamb_{su:+.0f}", su * (w * 0.5 + 4.5), 0.0, 0.0, 9.0, ft, h + 4.0, "DarkWood", bev=0.35)
        place_box(f"{prefix}_Corbel_{su:+.0f}", su * (w * 0.40), out_sign * (wall_t * 0.5 + 3.0), -h * 0.5 - 14.0,
                  10.0, 10.0, 11.0, "Stone", bev=0.5)

    # Mullion crossbars + leaded glass pane (stepped mortise depths -> ZERO Mullion/Lead/Glass Z-fighting!)
    place_box(f"{prefix}_Glass", 0.0, 0.0, 0.0, w - 8.0, 2.0, h - 8.0, "Glass", bev=0.0)
    place_box(f"{prefix}_MullionV", 0.0, 0.0, 0.0, 5.2, 7.6, h - 2.0, "DarkWood", bev=0.2)
    place_box(f"{prefix}_MullionH", 0.0, 0.0, 6.0, w - 2.0, 6.2, 5.2, "DarkWood", bev=0.2)
    for su in (-0.25, 0.25):
        place_box(f"{prefix}_LeadV_{su:+.2f}", su * w, 0.0, 0.0, 1.8, 4.8, h - 3.0, "ScaleIron", bev=0.0)
    for sz in (-0.26, 0.30):
        place_box(f"{prefix}_LeadH_{sz:+.2f}", 0.0, 0.0, sz * h, w - 3.0, 3.4, 1.8, "ScaleIron", bev=0.0)

    # Exterior hinged timber shutters w/ Z-battens & forged iron latches (open flat in Restored; crooked in Wild!)
    sw = w * 0.48
    if not wild:
        for su in (-1.0, 1.0):
            sx_sh = su * (w * 0.5 + sw * 0.5 + 4.5)
            place_box(f"{prefix}_Shutter_{su:+.0f}", sx_sh,
                      out_sign * (wall_t * 0.5 + 3.8), 0.0, sw, 3.6, h - 4.0, "Oak", bev=0.25)
            for hz in (-h * 0.32, h * 0.32):
                place_box(f"{prefix}_SBatten_{su:+.0f}_{hz:.0f}", sx_sh,
                          out_sign * (wall_t * 0.5 + 5.7), hz, sw - 4.0, 1.6, 8.5, "DarkWood", bev=0.15)
                place_box(f"{prefix}_SHinge_{su:+.0f}_{hz:.0f}", su * (w * 0.5 + sw * 0.35 + 3.0),
                          out_sign * (wall_t * 0.5 + 6.9), hz, sw * 0.72, 1.2, 3.4, "ScaleIron", bev=0.1)
            # Forged iron shutter hold-back latch pin
            place_box(f"{prefix}_SLatch_{su:+.0f}", su * (w * 0.5 + sw * 0.88 + 4.5),
                      out_sign * (wall_t * 0.5 + 6.2), 0.0, 3.4, 2.4, 9.5, "ScaleIron", bev=0.1)
    else:
        # Wild state: one shutter ripped off, one sagging, plus 2 rough diagonal barricade planks (0.9cm+ clear of stone sill!)
        place_box(f"{prefix}_ShutterBroken", -(w * 0.5 + sw * 0.44 + 4.0),
                  out_sign * (wall_t * 0.5 + 3.0), -6.0, sw, 3.6, h - 10.0, "DarkWood", rot_n=9.0, bev=0.25)
        place_box(f"{prefix}_BoardA", 0.0, out_sign * (wall_t * 0.5 + 6.4), 18.0, w + 26.0, 3.4, 14.0, "Oak", rot_n=11.0, bev=0.2)
        place_box(f"{prefix}_BoardB", 0.0, out_sign * (wall_t * 0.5 + 10.0), -20.0, w + 22.0, 3.4, 13.0, "DarkWood", rot_n=-14.0, bev=0.2)


# =============================================================================
# 1 & 2. MAIN HUNTING LODGE CABIN (RESTORED & WILD DUAL-STATE)
# =============================================================================
def build_lodge_cabin(wild: bool = False) -> dict:
    """SM_HL_LodgeCabin / _Wild: 8.8m x 6.2m Normandy Timber & Fieldstone Hunting Lodge + 2.1m South Porch.

    Local frame (cm, placed at Yaw=0 so front faces -X South directly toward central campfire & gate):
      - Main body : X in [-310..+310] (620cm), Y in [-440..+440] (880cm)
      - Porch     : X in [-520..-310] (210cm), Y in [-330..+330] (660cm)
      - Stairs    : X in [-615..-520] (95cm),  Y in [-115..+115] (230cm wide, 3 flagstone steps)
      - Doorway   : X = -310, Y in [-72..+72] (144cm wide), Z in [44..272] (228cm clear height)
      - Floor Z   : +44.0 cm (interior oak planks & porch deck); buried stone plinth down to -130.0 cm!
      - Fireplace : North wall X = +310, Y in [-105..+105], hearth opening Z in [44..172], chimney top Z=665 cm!
    """
    name = "SM_HL_LodgeCabin_Wild" if wild else "SM_HL_LodgeCabin"
    clear_scene()
    b = pg.AssetBuilder(name, seed=202612072 if not wild else 202612073, ground_mud_cm=62.0)

    X0, X1 = -310.0, 310.0
    Y0, Y1 = -440.0, 440.0
    FL = 44.0
    EAVE_Z = 296.0
    RIDGE_Z = 570.0
    WALL_T = 20.0
    PX0 = -520.0
    PY0, PY1 = -330.0, 330.0

    # -------------------------------------------------------------------------
    # A. DEEP-BURIED DOUBLE-STEPPED FIELDSTONE PLINTH & FLOOR DECK (-130..+44cm)
    #    100% mutually exclusive volumes -> ZERO coplanar Z-fighting anywhere!
    # -------------------------------------------------------------------------
    # Lower footing skirt (buried -130..+18 cm -> zero air gap on hilltop slopes!)
    b.block("PlinthMain_Lo", (0.0, 0.0, -56.0), (656.0, 916.0, 148.0), mat="Footing", bevel_cm=2.0, segments=2)
    # Upper dressed stone plinth (+18.5..+39.0 cm, strictly beneath oak floorboards -> 0 coplanar Z-fighting!)
    b.block("PlinthMain_Hi", (0.0, 0.0, 28.75), (636.0, 896.0, 20.5), mat="Stone", bevel_cm=1.4, segments=2)
    # 4-sided EXTERIOR stone drip-ledge collar ONLY (mutually exclusive corners & strictly outside porch/chimney!)
    for sy_s, tag_s in ((-392.0, "SW"), (392.0, "SE")):
        b.block(f"WaterTableNS_{tag_s}", (-316.0, sy_s, 38.3), (15.0, 118.0, 5.0), mat="Flagstone", bevel_cm=0.65, segments=1)
    for sy_n, tag_n in ((-279.0, "NW"), (279.0, "NE")):
        b.block(f"WaterTableNS_{tag_n}", (316.0, sy_n, 38.3), (15.0, 344.0, 5.0), mat="Flagstone", bevel_cm=0.65, segments=1)
    for sy_c, tag_c in ((-446.0, "W"), (446.0, "E")):
        b.block(f"WaterTableEW_{tag_c}", (0.0, sy_c, 38.3), (616.0, 15.0, 5.0), mat="Flagstone", bevel_cm=0.65, segments=1)

    # Interior oiled-oak plank flooring (X in [-296.0..+298.0], Z = 40.2..44.0 cm -> strictly clear of DoorThresholdS!)
    n_fl = 24
    pw = (594.0 / n_fl)
    for i in range(n_fl):
        px = -296.0 + (i + 0.5) * pw
        b.plank(f"FloorPlank_{i}", (px, 0.0, FL - 1.9), (pw - 0.55, 856.0, 3.8), mat="OiledOak", wear=0.06)

    # Porch foundation plinth (X in [-524..-330], strictly clear of PlinthMain_Lo @ -328 -> 0 Z-fight!)
    b.block("PlinthPorch_Lo", (-427.0, 0.0, -45.5), (194.0, 676.0, 161.0), mat="Footing", bevel_cm=2.0, segments=2)
    b.block("PorchRimBeamS", (PX0 - 2.0, 0.0, 35.2), (14.0, 672.0, 12.0), mat="DarkWood", bevel_cm=0.45, segments=1)
    for si in (-1, 1):
        # Strictly between PorchRimBeamS (-515) & main plinth (-318) -> ZERO corner beam overlap!
        b.block(f"PorchRimBeamSide_{si}", (-416.5, si * 332.0, 34.4), (195.0, 14.0, 11.4), mat="DarkWood", bevel_cm=0.45, segments=1)
    # Porch timber deck planks (X in [-514..-324], strictly clear of DoorThresholdS [-323.5..-296.5] -> ZERO threshold Z-fight!)
    for i in range(9):
        px = -514.0 + (i + 0.5) * (190.0 / 9.0)
        b.plank(f"PorchDeck_{i}", (px, 0.0, FL - 1.9), (20.4, 656.0, 3.8), mat="Oak", wear=0.09)

    # 3 Zero-Z-Fight Flagstone Porch Stairs descending South (-X) from X=-520 to X=-616, Y in [-115..+115]
    # Riser bases dropped cleanly below stone treads (WitchHut-R5 anti-flicker standard!)
    for si, (sx_lo, sx_hi, sz_top) in enumerate((
        (-552.0, -520.0, 31.0),
        (-584.0, -552.0, 18.0),
        (-616.0, -584.0, 5.5),
    )):
        b.block(f"StairBase_{si}", (0.5 * (sx_lo + sx_hi), 0.0, sz_top - 44.0),
                (sx_hi - sx_lo - 1.5, 224.0, 76.0), mat="Footing", bevel_cm=1.2, segments=1)
        b.block(f"StairTread_{si}", (0.5 * (sx_lo + sx_hi) - 1.2, 0.0, sz_top - 3.2),
                (sx_hi - sx_lo + 2.8, 232.0, 6.4), mat="Flagstone", bevel_cm=0.75, segments=1)
    # Stone stair cheek-walls flanking the stairs
    for sy in (-124.0, 124.0):
        b.block(f"StairCheek_{sy:+.0f}", (-568.0, sy, -8.0), (104.0, 22.0, 96.0), mat="Stone", bevel_cm=1.4, segments=2)
        b.block(f"{name}_CheekCap_{sy:+.0f}", (-568.0, sy, 42.0), (108.0, 26.0, 6.0), mat="Flagstone", bevel_cm=0.65, segments=1)

    # -------------------------------------------------------------------------
    # B. FOUR EXTERIOR WALLS (LOWER STONE DADO + UPPER HALF-TIMBERED LIME PLASTER)
    #    100% MUTUALLY EXCLUSIVE BOUNDARIES -> ZERO DOORWAY, CORNER OR HEARTH Z-FIGHTING!
    #    South/North walls span strictly inside CornerPosts (|Y| <= 425.0) & outside DoorJambs (|Y| >= 91.6)!
    # -------------------------------------------------------------------------
    # South Front Wall (X = -310, clear doorway Y in [-76.8..+76.8] = 153.6x244.2 cm -> +0.7cm clear of Normandy120 leaves!)
    for sy_sign in (-1.0, 1.0):
        tag = "W" if sy_sign < 0 else "E"
        y_in_s, y_out_s = 91.6, 425.5
        yc = sy_sign * 0.5 * (y_in_s + y_out_s)
        seg_w = y_out_s - y_in_s  # 333.9 cm strictly clear of DoorJamb (<=91.2) and CornerPost (>=426.3)!
        # Lower stone dado (Z in [44.6..111.0], strictly below TimberRailS [111.5..124.5]!)
        b.block(f"WallS_Stone_{tag}", (X0, yc, 77.8), (WALL_T + 1.8, seg_w, 66.4), mat="Stone", bevel_cm=0.6, segments=1)
        # Upper plaster wall around window (embed ends cleanly inside DoorJamb & CornerPost -> 5cm+ clear of TimberRail/TopPlate ends!)
        b.block(f"WallS_PlastIn_{tag}", (X0, sy_sign * 132.4, 206.5), (WALL_T, 92.8, 167.0), mat="Lime", bevel_cm=0.2, segments=1)
        b.block(f"WallS_PlastOut_{tag}", (X0, sy_sign * 361.5, 206.5), (WALL_T, 140.8, 167.0), mat="Lime", bevel_cm=0.2, segments=1)
        b.block(f"WallS_PlastUnderW_{tag}", (X0, sy_sign * 235.0, 128.0), (WALL_T, 108.0, 10.0), mat="Lime", bevel_cm=0.1, segments=1)
        b.block(f"WallS_PlastOverW_{tag}", (X0, sy_sign * 235.0, 270.0), (WALL_T, 108.0, 40.0), mat="Lime", bevel_cm=0.1, segments=1)
        # Interior oak wainscoting + vertical board-and-batten ribs (strictly |Y| in [92.2..424.5] -> ZERO jamb clip!)
        b.block(f"WainscotS_{tag}", (X0 + 11.4, yc, 89.2), (3.0, seg_w - 1.2, 87.6), mat="OiledOak", bevel_cm=0.2, segments=1)
        for bi in range(6):
            by_b = sy_sign * (104.0 + bi * 59.5)
            b.block(f"WainscotRibS_{tag}_{bi}", (X0 + 13.6, by_b, 89.2), (1.6, 5.2, 85.0), mat="DarkWood", bevel_cm=0.15, segments=1)
        b.block(f"ChairRailS_{tag}", (X0 + 12.8, yc, 135.8), (5.0, seg_w - 0.8, 4.8), mat="DarkWood", bevel_cm=0.25, segments=1)
        # Half-timber mid-rail & diagonal brace (strictly clear of jamb & corner post!)
        b.block(f"TimberRailS_{tag}", (X0, yc, 118.0), (WALL_T + 4.4, seg_w - 0.4, 13.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.beam(f"BraceS_{tag}", (X0, sy_sign * 340.0, 125.0), (X0, sy_sign * 423.0, 281.0), 10.6, WALL_T + 3.2, mat="DarkWood")
        add_shuttered_window(b, f"WinS_{tag}", (X0, sy_sign * 235.0, 190.0), axis="X", wall_t=WALL_T, w=108.0, h=116.0, wild=wild)

    # South Doorway Heavy Mortised Oak Surround (100% MUTUALLY EXCLUSIVE: Jambs |Y| in [76.8..91.2], Lintel Z in [288.6..304.6]!)
    # Matches approved interactive AColdSteelDoubleDoor + SM_VillageDoorLeaf_Normandy120_L/R (±76.1 cm) with +0.7 cm zero-clip margin!
    b.block("DoorLintelS", (X0, 0.0, 296.6), (WALL_T + 7.6, 186.4, 16.0), mat="DarkWood", bevel_cm=0.48, segments=1)
    for sy_j in (-1.0, 1.0):
        j_y = sy_j * 84.0
        b.block(f"DoorJambS_{sy_j:+.0f}", (X0, j_y, 166.3), (WALL_T + 6.8, 14.4, 244.2), mat="DarkWood", bevel_cm=0.45, segments=1)
        # Forged iron corner tie plates & bronze drawbore bolts on exterior & interior faces (cleanly embedded -> 0 Z-fight!)
        for fx_s in (-1.0, 1.0):
            fx = X0 + fx_s * (WALL_T * 0.5 + 4.2)
            b.block(f"DoorTiePlate_{sy_j:+.0f}_{fx_s:+.0f}", (fx, j_y, 286.0), (1.4, 11.2, 16.0), mat="ScaleIron", bevel_cm=0.14, segments=1)
            bx_tie = (fx - 1.55) if fx_s < 0 else (fx + 0.15)
            b.bolt((bx_tie, j_y, 286.0), axis="X", radius_cm=0.95, height_cm=1.4, mat="AntiqueBronze")
            bx_jmb = (X0 - (WALL_T * 0.5 + 4.4)) if fx_s < 0 else (X0 + (WALL_T * 0.5 + 2.9))
            for pz_d in (84.0, 166.0, 248.0):
                b.bolt((bx_jmb, j_y, pz_d), axis="X", radius_cm=0.95, height_cm=1.5, mat="ScaleIron")
    # Dressed Flagstone Threshold Slab owning X in [-323.5..-296.5], Y in [-76.6..+76.6], Z in [39.6..44.2] EXCLUSIVELY!
    b.block("DoorThresholdS", (X0, 0.0, 41.9), (27.0, 153.2, 4.6), mat="Flagstone", bevel_cm=0.45, segments=1)

    if wild:
        # Wild state: knocked-off cabin door lying flat & splintered on interior oak floorboards (Restored uses live interactive AColdSteelDoubleDoor!)
        b.block("EntryDoor_WildFlat", (X0 + 110.0, -142.0, FL + 3.4), (132.0, 200.0, 6.0), mat="DarkWood",
                rot_deg=(0.0, 0.0, 22.0), bevel_cm=0.4, segments=1)

    # North Back Wall (X = +310): wings strictly |Y| in [104.6..425.5]; center [-104.0..+104.0] owned 100% by 360-deg Solid Stone Chimney Breast!
    for sy_sign in (-1.0, 1.0):
        tag = "W" if sy_sign < 0 else "E"
        y_in_n, y_out_n = 104.6, 425.5
        yc = sy_sign * 0.5 * (y_in_n + y_out_n)
        seg_w = y_out_n - y_in_n  # 320.9 cm
        b.block(f"WallN_Stone_{tag}", (X1, yc, 77.8), (WALL_T + 1.8, seg_w, 66.4), mat="Stone", bevel_cm=0.6, segments=1)
        # Embed plaster ends into ChimCheek (±95.5, clear of ChimSideQuoin @ ±98!) & CornerPost (±432) -> ZERO Z-fight!
        b.block(f"WallN_Plast_{tag}", (X1, sy_sign * 263.75, 206.5), (WALL_T, 336.5, 167.0), mat="Lime", bevel_cm=0.2, segments=1)
        b.block(f"WainscotN_{tag}", (X1 - 11.4, yc, 89.2), (3.0, seg_w - 1.2, 87.6), mat="OiledOak", bevel_cm=0.2, segments=1)
        for bi in range(5):
            by_b = sy_sign * (126.0 + bi * 66.0)
            b.block(f"WainscotRibN_{tag}_{bi}", (X1 - 13.6, by_b, 89.2), (1.6, 5.2, 85.0), mat="DarkWood", bevel_cm=0.15, segments=1)
        b.block(f"ChairRailN_{tag}", (X1 - 12.8, yc, 135.8), (5.0, seg_w - 0.8, 4.8), mat="DarkWood", bevel_cm=0.25, segments=1)
        b.block(f"TimberRailN_{tag}", (X1, yc, 118.0), (WALL_T + 4.4, seg_w - 0.4, 13.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        for sx_u in (205.0, 315.0):
            b.block(f"StudN_{tag}_{sx_u:.0f}", (X1, sy_sign * sx_u, 206.2), (WALL_T + 3.4, 12.0, 162.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.beam(f"BraceN_{tag}", (X1, sy_sign * 315.0, 125.0), (X1, sy_sign * 423.0, 281.0), 10.6, WALL_T + 3.2, mat="DarkWood")

    # -------------------------------------------------------------------------
    # C. 360-DEGREE WATERTIGHT ENCLOSED MASONRY HEARTH SURROUND & FULL-HEIGHT CHIMNEY BREAST
    #    100% encloses the hollow open back & curved sides of Quixel SM_WHQ_medieval_fireplace
    #    (mounted pushed firmly back at CAB_X+276) and rises solidly through rafters to exterior SM_SmithLoft_Chimney_R8!
    #    ZERO hollow side gap, ZERO floating stone edge, ZERO interior chimney poke-through, ZERO Z-fighting!
    # -------------------------------------------------------------------------
    # Left & right solid mortared fieldstone cheek piers (|Y| in [48.5..104.0], X in [242..322], Z in [44.2..224.0])
    for sy_c, tag_c in ((-1.0, "W"), (1.0, "E")):
        b.block(f"ChimCheek_{tag_c}", (282.0, sy_c * 76.25, 134.1), (80.0, 55.5, 179.8), mat="Stone", bevel_cm=1.4, segments=2)
        # Stepped exterior/side stone quoin courses anchoring the chimney surround visually into the North wall!
        for qi in range(5):
            qz = 60.0 + qi * 34.0
            qx = 264.0 if (qi % 2 == 0) else 284.0
            b.block(f"ChimSideQuoin_{tag_c}_{qi}", (qx, sy_c * 102.0, qz), (42.0, 8.0, 22.0), mat="Flagstone" if qi % 2 == 0 else "Stone", bevel_cm=1.1, segments=2)
        # Carved stone corbels supporting the heavy oak mantel shelf
        b.block(f"MantelCorbel_{tag_c}", (234.0, sy_c * 88.0, 214.0), (18.0, 16.0, 20.0), mat="Flagstone", bevel_cm=1.0, segments=2)
    # Solid recessed soot-blackened masonry fireback behind firebox cavity (Y in [-48.0..+48.0], X in [298..324], Z in [44.2..224.0])
    b.block("ChimFireBack", (311.0, 0.0, 134.1), (26.0, 96.0, 179.8), mat="SootStone", bevel_cm=0.6, segments=1)
    # Recessed dark stone hearth lintel hood bridging the cheek piers right above the firebox arch (Z in [178..224])
    b.block("ChimFireHood", (268.0, 0.0, 201.0), (54.0, 96.0, 46.0), mat="Stone", bevel_cm=1.0, segments=2)
    # Heavy chamfered hand-hewn dark-oak mantel beam capping SM_WHQ_medieval_fireplace cleanly (Z in [224.5..238.5]!)
    b.block("ChimMantelBeam", (276.0, 0.0, 231.5), (96.0, 224.0, 14.0), mat="DarkWood", bevel_cm=0.85, segments=2)
    for my_b in (-96.0, -48.0, 48.0, 96.0):
        b.bolt((227.6, my_b, 231.5), axis="X", radius_cm=1.25, height_cm=1.4, mat="ScaleIron")
    # Full-height tapering dressed-fieldstone Chimney Breast rising from mantel ALL THE WAY UP to North roof!
    # Lower breast (Z in [239.0..324.0]): front face X = 242.0 -> HL_TrophyAntlerMount mounts cleanly flush here!
    # Lower chimney breast strictly below North roof underside (Z_roof(322)=301.7 -> Z in [239..298], ZERO exterior roof poke!)
    b.block("ChimBreastLo", (282.0, 0.0, 268.5), (80.0, 192.0, 59.0), mat="Stone", bevel_cm=1.4, segments=2)
    # Watertight sloped attic chimney hood hugging 3.5cm UNDER North roof slope (Z_roof(242)=368.3, Z_roof(320)=303.3 -> 0 roof poke!)
    cb_verts = [
        (242.0, -94.0, 298.5), (320.0, -94.0, 298.5), (320.0,  94.0, 298.5), (242.0,  94.0, 298.5),
        (242.0, -94.0, 364.0), (320.0, -94.0, 300.5), (320.0,  94.0, 300.5), (242.0,  94.0, 364.0),
    ]
    cb_faces = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (2, 3, 7, 6),
        (0, 4, 7, 3), (1, 2, 6, 5),
    ]
    cb_obj = b._new_mesh_obj("ChimBreastAtticSlope", cb_verts, cb_faces, "Stone")
    b._bake_smooth(cb_obj, 30.0)
    b._uv_box(cb_obj, long_axis=2)
    # West & East Side Walls (Y = -440 and Y = +440, strictly X in [-295.5..+295.5] -> ZERO corner Z-fighting!)
    # West wall window at X = -145 (leaves NW wall X in [-80..+295] 100% solid for bed & nightstand!)
    # East wall window at X = 0 (illuminates hunting map table & bow rack!)
    for sy_sign, win_x in ((-1.0, -145.0), (1.0, 0.0)):
        tag = "W" if sy_sign < 0 else "E"
        yw = sy_sign * 440.0
        in_dir = -sy_sign
        x_lo_s, x_hi_s = -295.5, 295.5
        b.block(f"WallSide_Stone_{tag}", (0.0, yw, 77.8), (x_hi_s - x_lo_s, WALL_T + 1.8, 66.4), mat="Stone", bevel_cm=0.6, segments=1)
        # Plaster split strictly around window & embedded inside CornerPosts (Z=123.8..289.2 -> 0.8cm clear of NS Lime!)
        w_lo, w_hi = win_x - 54.0, win_x + 54.0
        b.block(f"WallSide_PlastS_{tag}", (0.5 * (-302.0 + w_lo - 1.6), yw, 206.5), (w_lo - 1.6 + 302.0, WALL_T, 165.4), mat="Lime", bevel_cm=0.2, segments=1)
        b.block(f"WallSide_PlastN_{tag}", (0.5 * (w_hi + 1.6 + 302.0), yw, 206.5), (302.0 - (w_hi + 1.6), WALL_T, 165.4), mat="Lime", bevel_cm=0.2, segments=1)
        b.block(f"WallSide_PlastUnderW_{tag}", (win_x, yw, 128.0), (107.0, WALL_T, 10.0), mat="Lime", bevel_cm=0.1, segments=1)
        b.block(f"WallSide_PlastOverW_{tag}", (win_x, yw, 270.0), (107.0, WALL_T, 40.0), mat="Lime", bevel_cm=0.1, segments=1)
        b.block(f"WainscotSide_{tag}", (0.0, yw + in_dir * 11.4, 89.2), (588.0, 3.0, 87.6), mat="OiledOak", bevel_cm=0.2, segments=1)
        for bi in range(10):
            bx_b = -268.0 + bi * 59.5
            b.block(f"WainscotRibSide_{tag}_{bi}", (bx_b, yw + in_dir * 13.6, 89.2), (5.2, 1.6, 85.0), mat="DarkWood", bevel_cm=0.15, segments=1)
        b.block(f"ChairRailSide_{tag}", (0.0, yw + in_dir * 12.8, 135.8), (589.0, 5.0, 4.8), mat="DarkWood", bevel_cm=0.25, segments=1)
        b.block(f"TimberRailSide_{tag}", (0.0, yw, 118.0), (590.0, WALL_T + 4.4, 13.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        for st_x in (-230.0, 140.0, 230.0):
            if abs(st_x - win_x) > 72.0:
                b.block(f"StudSide_{tag}_{st_x:+.0f}", (st_x, yw, 206.2), (12.0, WALL_T + 3.4, 162.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        add_shuttered_window(b, f"WinSide_{tag}", (win_x, yw, 190.0), axis="Y", wall_t=WALL_T, w=108.0, h=116.0, wild=wild)
        # Triangular East/West Gable Walls (starts cleanly above TopPlate @ Z=304.5 -> ZERO Z-fight!)
        add_prism_gable_y(b, f"Gable_{tag}", yw, X0 + 14.0, X1 - 14.0, EAVE_Z + 8.5, RIDGE_Z, thick=WALL_T, mat="Lime")

    # Mutually Exclusive Perimeter Eaves Top-Plate Beams + Corner Heavy Oak Posts + Interlocking Corner Stone Quoins!
    # South TopPlate split cleanly outside DoorLintelS (|Y| in [93.8..425.5]); North split outside ChimBreast (|Y| in [104.5..425.5])!
    for sy_tp in (-1.0, 1.0):
        b.block(f"TopPlateS_{sy_tp:+.0f}", (X0, sy_tp * 259.65, EAVE_Z), (WALL_T + 5.4, 331.4, 15.4), mat="DarkWood", bevel_cm=0.45, segments=1)
        b.block(f"TopPlateN_{sy_tp:+.0f}", (X1, sy_tp * 265.0, EAVE_Z), (WALL_T + 5.4, 320.6, 15.4), mat="DarkWood", bevel_cm=0.45, segments=1)
    for sy in (Y0, Y1):
        b.block(f"TopPlateEW_{sy:+.0f}", (0.0, sy, EAVE_Z), (591.0, WALL_T + 5.4, 15.4), mat="DarkWood", bevel_cm=0.45, segments=1)
    for sx in (X0, X1):
        for sy in (Y0, Y1):
            b.block(f"CornerPost_{sx:+.0f}_{sy:+.0f}", (sx, sy, 174.5), (27.4, 27.4, 260.0), mat="DarkWood", bevel_cm=0.6, segments=1)
            # Staggered stone corner quoins on lower dado
            for qi in range(4):
                qz = 52.0 + qi * 20.0
                alt = (qi % 2 == 0)
                b.block(f"Quoin_{sx:+.0f}_{sy:+.0f}_{qi}", (sx, sy, qz),
                        (34.0 if alt else 29.0, 29.0 if alt else 34.0, 17.5), mat="Stone", bevel_cm=0.9, segments=1)

    # -------------------------------------------------------------------------
    # D. INTERIOR EXPOSED KING-POST ROOF TRUSSES & STORAGE LOFT DECK
    #    Trusses sit strictly inside TopPlates (X in [-295..+295]) and outside Chimney Breast (|Y| >= 108)!
    # -------------------------------------------------------------------------
    for ti, ty in enumerate((-375.0, -235.0, -108.0, 108.0, 235.0, 375.0)):
        # Tie beam spanning X in [-295..+295] at Z = 290 cm + forged iron king-post stirrup strap & bolts
        b.block(f"TrussTie_{ti}", (0.0, ty, 290.0), (590.0, 15.0, 16.5), mat="DarkWood", bevel_cm=0.45, segments=1)
        b.block(f"TrussKing_{ti}", (0.0, ty, 422.0), (14.5, 14.5, 242.0), mat="DarkWood", bevel_cm=0.4, segments=1)
        b.block(f"TrussIronStirrup_{ti}", (0.0, ty, 296.0), (18.4, 18.4, 24.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
        # Twin angled struts & rafters mortised cleanly against KingPost / RidgeBeam (ZERO apex coplanar overlap!)
        for sx in (-1.0, 1.0):
            b.beam(f"TrussStrut_{ti}_{sx:+.0f}", (sx * 8.0, ty, 350.0), (sx * 165.0, ty, 434.0), 10.5, 10.5, mat="DarkWood")
            b.beam(f"TrussRafter_{ti}_{sx:+.0f}", (sx * 365.0, ty, 258.0), (sx * 9.5, ty, RIDGE_Z - 14.0), 11.5, 13.5, mat="DarkWood")
    # Ridge purlin & side purlins running full Y length (-490..+490)
    b.block("RidgeBeam", (0.0, 0.0, RIDGE_Z - 14.0), (18.0, 990.0, 22.0), mat="DarkWood", bevel_cm=0.5, segments=1)
    for sx in (-165.0, 165.0):
        b.block(f"MidPurlin_{sx:+.0f}", (sx, 0.0, 426.0), (14.0, 980.0, 16.0), mat="DarkWood", bevel_cm=0.4, segments=1)

    # Rear-North elevated storage loft shelf on West & East wings (Z = 288 cm -> full 240+ cm headroom above Wardrobe!)
    for sy_lo, sy_hi, tag in ((-428.0, -140.0, "W"), (140.0, 428.0, "E")):
        b.block(f"LoftDeck_{tag}", (200.0, 0.5 * (sy_lo + sy_hi), 288.0), (200.0, sy_hi - sy_lo, 7.0), mat="Oak", bevel_cm=0.3, segments=1)
        b.block(f"LoftFrontRail_{tag}", (102.0, 0.5 * (sy_lo + sy_hi), 322.0), (8.0, sy_hi - sy_lo, 9.0), mat="DarkWood", bevel_cm=0.25, segments=1)

    # -------------------------------------------------------------------------
    # E. 6-LAYER OVERLAPPING SLATE-SHINGLE MAIN ROOF (STAGGERED WILD BREACHES!)
    # -------------------------------------------------------------------------
    # Roof slope: from ridge (X=0, Z=562) down to eaves (X=±372, Z=252) -> dx=372, dz=-310, slope=39.8 deg
    roof_dx = 372.0
    roof_dz = -310.0
    roof_len = math.hypot(roof_dx, roof_dz)
    roof_ang_deg = math.degrees(math.atan2(-roof_dz, roof_dx))  # 39.81 deg

    for side in (-1.0, 1.0):
        tag = "S" if side < 0 else "N"
        ang_y = side * roof_ang_deg  # rotates around Y axis (UE: +Pitch tilts +X down -> check sign!)
        # Wait: let's build roof courses explicitly via 4-corner slabs using b.beam/direct mesh so angle sign is 100% exact!
        # 9 distinctly stepped overlapping slate-shingle courses (+2.4cm vertical shadow ledge per course!)
        n_courses = 9
        y_lo, y_hi = -496.0, 496.0
        n_y = 5
        dy_seg = (y_hi - y_lo) / n_y
        for yi in range(n_y):
            ya = y_lo + yi * dy_seg + (0.45 if yi > 0 else 0.0)
            yb = y_lo + (yi + 1) * dy_seg - (0.45 if yi < n_y - 1 else 0.0)
            for ci in range(n_courses):
                t0 = ci / n_courses
                t1 = (ci + 1.08) / n_courses
                if wild and side < 0 and ((yi == 1 and ci in (3, 4, 5)) or (yi == 3 and ci in (2, 3, 4, 5))):
                    continue  # Clean stepped beast-torn roof hole!
                if wild and side > 0 and (yi == 2 and ci in (2, 3, 4)):
                    continue
                # Keep North roof courses 100% continuous around vertical SM_SmithLoft_Chimney_R8 (40-deg roof meets vertical stone
                # cleanly with ZERO Z-fighting and ZERO daylight gap into the cabin attic!)
                xa = side * (t0 * roof_dx)
                za = RIDGE_Z + t0 * roof_dz
                xb = side * (t1 * roof_dx)
                zb = RIDGE_Z + t1 * roof_dz
                # Normal pointing outward/upward perpendicular to roof plane
                nx_r = side * (-roof_dz / roof_len)
                nz_r = roof_dx / roof_len
                # Authentic clapboard slate overlap: stagger per-course Y slightly -> ZERO coplanar side-cap Z-fights!
                bay_jit = 0.45 * math.sin(yi * 2.1 + ci * 1.7)
                lift_a = 1.8 + bay_jit * 0.4
                lift_b = 6.2 + bay_jit
                thk_a = 4.0
                thk_b = 4.6
                yc_pad = 0.65 * (ci % 2)
                ya_c, yb_c = ya + yc_pad, yb - yc_pad
                p00 = (xa + nx_r * lift_a, ya_c, za + nz_r * lift_a)
                p10 = (xb + nx_r * lift_b, ya_c, zb + nz_r * lift_b)
                p11 = (xb + nx_r * lift_b, yb_c, zb + nz_r * lift_b)
                p01 = (xa + nx_r * lift_a, yb_c, za + nz_r * lift_a)
                q00 = (xa + nx_r * (lift_a + thk_a), ya_c, za + nz_r * (lift_a + thk_a))
                q10 = (xb + nx_r * (lift_b + thk_b), ya_c, zb + nz_r * (lift_b + thk_b))
                q11 = (xb + nx_r * (lift_b + thk_b), yb_c, zb + nz_r * (lift_b + thk_b))
                q01 = (xa + nx_r * (lift_a + thk_a), yb_c, za + nz_r * (lift_a + thk_a))
                verts = [p00, p10, p11, p01, q00, q10, q11, q01]
                faces = [
                    (0, 3, 2, 1), (4, 5, 6, 7),
                    (0, 1, 5, 4), (2, 3, 7, 6),
                    (0, 4, 7, 3), (1, 2, 6, 5),
                ]
                obj = b._new_mesh_obj(f"RoofCourse_{tag}_{yi}_{ci}", verts, faces, "Slate")
                b._bake_smooth(obj, 30.0)
                b._uv_box(obj, long_axis=1)

        # Exposed rafter tails & wooden eaves gutter trough along outer eave
        ex = side * (roof_dx + 6.0)
        ez = RIDGE_Z + roof_dz - 2.0
        for ri in range(11):
            ry = -465.0 + ri * 93.0
            if side > 0 and abs(ry) < 82.0:
                continue  # Clear of approved SM_SmithLoft_Chimney_R8 passing through North eave!
            b.beam(f"RafterTail_{tag}_{ri}", (side * 280.0, ry, 336.0), (ex, ry, ez), 9.0, 11.0, mat="DarkWood")
        if side > 0:
            # Split North eaves fascia & gutter cleanly around SM_SmithLoft_Chimney_R8 (|Y| >= 78 -> ZERO clip/Z-fight!)
            for sy_e, tag_e in ((-1.0, "W"), (1.0, "E")):
                b.block(f"EavesFascia_{tag}_{tag_e}", (ex, sy_e * 285.0, ez + 2.0), (5.5, 412.0, 15.0), mat="DarkWood", bevel_cm=0.3, segments=1)
                if not wild:
                    b.block(f"Gutter_{tag}_{tag_e}", (ex + side * 6.5, sy_e * 285.0, ez - 2.0), (10.0, 410.0, 8.5), mat="ScaleIron", bevel_cm=0.4, segments=1)
        else:
            b.block(f"EavesFascia_{tag}", (ex, 0.0, ez + 2.0), (5.5, 980.0, 15.0), mat="DarkWood", bevel_cm=0.3, segments=1)
            if not wild:
                b.block(f"Gutter_{tag}", (ex + side * 6.5, 0.0, ez - 2.0), (10.0, 978.0, 8.5), mat="ScaleIron", bevel_cm=0.4, segments=1)

    # Heavy Stepped Stone/Timber Roof Ridge Cap
    b.block("RidgeCapA", (0.0, 0.0, RIDGE_Z + 9.0), (26.0, 1002.0, 12.0), mat="Slate", bevel_cm=1.4, segments=2)
    b.block("RidgeCapB", (0.0, 0.0, RIDGE_Z + 16.0), (14.0, 1006.0, 8.0), mat="DarkWood", bevel_cm=0.6, segments=1)
    # Gable verge bargeboards (stop cleanly at ±11cm from ridge apex under RidgeCap -> ZERO apex Z-fight!)
    for gy in (-494.0, 494.0):
        for side in (-1.0, 1.0):
            b.beam(f"Barge_{gy:+.0f}_{side:+.0f}", (side * 11.0, gy, RIDGE_Z + 3.0),
                   (side * (roof_dx + 10.0), gy, RIDGE_Z + roof_dz - 4.0), 8.0, 19.0, mat="DarkWood")

    # -------------------------------------------------------------------------
    # F. COVERED SOUTH TIMBER PORCH + ANTLER ENTRY GABLE (X in [-520..-310])
    # -------------------------------------------------------------------------
    # 4 heavy chamfered porch posts + carved knee braces + waist balustrade rail (leaving center Y in [-115..+115] open!)
    post_ys = (-318.0, -124.0, 124.0, 318.0)
    for pi, py in enumerate(post_ys):
        if wild and pi == 3:
            # Wild: east corner porch post splintered/tilted slightly
            b.beam("PorchPost_WildBroken", (PX0 + 8.0, py, 42.0), (PX0 - 12.0, py + 16.0, 224.0), 17.5, 17.5, mat="DarkWood")
            continue
        b.block(f"PorchPost_{pi}", (PX0 + 8.0, py, 144.0), (18.0, 18.0, 206.0), mat="DarkWood", bevel_cm=0.75, segments=2)
        b.block(f"PorchPostPlinth_{pi}", (PX0 + 8.0, py, 50.0), (24.0, 24.0, 16.0), mat="Stone", bevel_cm=1.0, segments=2)
        b.block(f"PorchPostCap_{pi}", (PX0 + 8.0, py, 59.0), (26.5, 26.5, 4.0), mat="Flagstone", bevel_cm=0.5, segments=1)
        b.block(f"PorchPostBand_{pi}", (PX0 + 8.0, py, 228.0), (20.4, 20.4, 5.5), mat="ScaleIron", bevel_cm=0.15, segments=1)
        b.block(f"PorchPostBandLo_{pi}", (PX0 + 8.0, py, 74.0), (20.2, 20.2, 4.5), mat="ScaleIron", bevel_cm=0.15, segments=1)
        b.bolt((PX0 - 3.6, py, 228.0), axis="X", radius_cm=1.3, height_cm=1.8, mat="AntiqueBronze")
        # Knee braces along Y
        if pi in (0, 2):
            b.beam(f"PorchBraceY_P_{pi}", (PX0 + 8.0, py + 6.0, 198.0), (PX0 + 8.0, py + 48.0, 244.0), 9.0, 9.0, mat="DarkWood")
        if pi in (1, 3):
            b.beam(f"PorchBraceY_N_{pi}", (PX0 + 8.0, py - 6.0, 198.0), (PX0 + 8.0, py - 48.0, 244.0), 9.0, 9.0, mat="DarkWood")
        # Knee brace back toward cabin
        b.beam(f"PorchBraceX_{pi}", (PX0 + 14.0, py, 198.0), (PX0 + 58.0, py, 244.0), 9.0, 9.0, mat="DarkWood")

    # Porch horizontal header beam & side tie beams
    b.block("PorchHeaderS", (PX0 + 8.0, 0.0, 248.0), (19.0, 668.0, 18.0), mat="DarkWood", bevel_cm=0.5, segments=1)
    for sy in (-318.0, 318.0):
        b.block(f"PorchSideTie_{sy:+.0f}", (0.5 * (PX0 + X0), sy, 248.0), (218.0, 16.0, 16.0), mat="DarkWood", bevel_cm=0.45, segments=1)

    # Porch wooden railings (left & right wings + West/East sides; central 230cm stair entry wide open!)
    for sy_lo, sy_hi, tag in ((-312.0, -130.0, "W"), (130.0, 312.0, "E")):
        if wild and tag == "E":
            # Wild: broken rail leaning down onto porch deck
            b.beam("PorchRail_Wild", (PX0 + 8.0, 134.0, 118.0), (PX0 + 8.0, 290.0, 48.0), 9.0, 7.0, mat="Oak")
            continue
        b.block(f"PorchTopRail_{tag}", (PX0 + 8.0, 0.5 * (sy_lo + sy_hi), 124.0), (10.5, sy_hi - sy_lo, 7.5), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.block(f"PorchBotRail_{tag}", (PX0 + 8.0, 0.5 * (sy_lo + sy_hi), 62.0), (8.5, sy_hi - sy_lo, 6.5), mat="DarkWood", bevel_cm=0.25, segments=1)
        for bi in range(5):
            by = sy_lo + 16.0 + bi * ((sy_hi - sy_lo - 32.0) / 4.0)
            b.block(f"PorchBal_{tag}_{bi}", (PX0 + 8.0, by, 93.0), (5.5, 5.5, 58.0), mat="Oak", bevel_cm=0.2, segments=1)
    for sy in (-318.0, 318.0):
        b.block(f"PorchSideRailTop_{sy:+.0f}", (0.5 * (PX0 + X0), sy, 124.0), (196.0, 10.5, 7.5), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.block(f"PorchSideRailBot_{sy:+.0f}", (0.5 * (PX0 + X0), sy, 62.0), (196.0, 8.5, 6.5), mat="DarkWood", bevel_cm=0.25, segments=1)
        for bi in range(4):
            bx = PX0 + 34.0 + bi * 46.0
            b.block(f"PorchSideBal_{sy:+.0f}_{bi}", (bx, sy, 93.0), (5.5, 5.5, 58.0), mat="Oak", bevel_cm=0.2, segments=1)

    # Sloped Porch Shed Roof (overlapping 3 courses from cabin wall Z=326 down to porch front Z=242)
    p_x_hi, p_z_hi = X0 + 6.0, 326.0
    p_x_lo, p_z_lo = PX0 - 38.0, 242.0
    p_len = math.hypot(p_x_hi - p_x_lo, p_z_hi - p_z_lo)
    pnx = -(p_z_hi - p_z_lo) / p_len
    pnz = (p_x_hi - p_x_lo) / p_len
    for ci in range(3):
        t0, t1 = ci / 3.0, (ci + 1.09) / 3.0
        xa = p_x_hi + (p_x_lo - p_x_hi) * t0
        za = p_z_hi + (p_z_lo - p_z_hi) * t0 + ci * 1.4
        xb = p_x_hi + (p_x_lo - p_x_hi) * t1
        zb = p_z_hi + (p_z_lo - p_z_hi) * t1 + ci * 1.4
        thk = 7.0
        for yi, (ya_raw, yb_raw) in enumerate(((-366.0, -122.5), (-121.5, 121.5), (122.5, 366.0))):
            if wild and yi == 2 and ci in (1, 2):
                continue
            ya = ya_raw + 0.65 * ci
            yb = yb_raw - 0.65 * ci
            verts = [
                (xa, ya, za), (xb, ya, zb), (xb, yb, zb), (xa, yb, za),
                (xa + pnx * thk, ya, za + pnz * thk), (xb + pnx * thk, ya, zb + pnz * thk),
                (xb + pnx * thk, yb, zb + pnz * thk), (xa + pnx * thk, yb, za + pnz * thk),
            ]
            faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
            obj = b._new_mesh_obj(f"PorchRoof_{yi}_{ci}", verts, faces, "Slate")
            b._bake_smooth(obj, 30.0)
            b._uv_box(obj, long_axis=1)
    for ri in range(8):
        ry = -315.0 + ri * 90.0  # Staggered away from main RafterTail_S (±93*k) -> ZERO rafter-to-rafter Z-fight!
        b.beam(f"PorchRafter_{ri}", (p_x_hi, ry, p_z_hi - 8.0), (p_x_lo + 4.0, ry, p_z_lo - 6.0), 8.5, 10.5, mat="DarkWood")

    # Entry Porch Pediment Gable + Sculpted 10-Point Stag Antler Trophy Crest above the steps!
    gx = PX0 - 4.0
    g_pts = [
        (gx - 8.0, -138.0, 250.0), (gx - 8.0, 138.0, 250.0), (gx - 8.0, 0.0, 344.0),
        (gx + 10.0, -138.0, 250.0), (gx + 10.0, 138.0, 250.0), (gx + 10.0, 0.0, 344.0),
    ]
    g_obj = b._new_mesh_obj("PorchGable", g_pts, [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)], "DarkWood")
    b._bake_smooth(g_obj, 35.0)
    b._uv_box(g_obj, long_axis=1)
    for sy in (-1.0, 1.0):
        # Stop verge rafters cleanly at Y = ±4.5 from apex (capped by wooden finial block -> ZERO apex Z-fight!)
        b.beam(f"PorchGableVerge_{sy:+.0f}", (gx - 12.0, sy * 4.5, 347.0), (gx - 12.0, sy * 150.0, 246.0), 10.0, 16.0, mat="Oak")
    b.block("PorchGableFinial", (gx - 12.0, 0.0, 352.0), (12.0, 12.0, 18.0), mat="DarkWood", bevel_cm=0.6, segments=1)
    add_stag_antler_emblem(b, "PorchCrest", (gx - 11.0, 0.0, 286.0), facing_x=-1.0, scale=1.05, broken=wild)

    # Forged iron porch lantern hanger right beside entry door (Z = 236 cm, Y = +108 clear of wider ±81.5 jamb!)
    b.beam("PorchLanternArm", (X0 - 8.0, 108.0, 240.0), (X0 - 46.0, 108.0, 244.0), 3.2, 3.2, mat="ScaleIron")
    b.beam("PorchLanternBrace", (X0 - 8.0, 108.0, 212.0), (X0 - 36.0, 108.0, 241.0), 2.4, 2.4, mat="ScaleIron")
    b.ring_torus("PorchLanternHook", (X0 - 44.0, 108.0, 238.0), 3.2, 0.85, mat="ScaleIron", axis="Y")

    # -------------------------------------------------------------------------
    # G. EXACT WALKABLE KBoxElem SIMPLE COLLIDERS (ZERO DOORWAY BLOCKING!)
    # -------------------------------------------------------------------------
    # Continuous main floor + porch slab (Z in [-40..+44])
    b.add_collider((0.0, 0.0, 2.0), (630.0, 890.0, 84.0))
    b.add_collider((-415.0, 0.0, 2.0), (218.0, 668.0, 82.0))
    # 3 walkable porch steps (MaxStepHeight = 40 cm, each rise = 13 cm!)
    b.add_collider((-536.0, 0.0, 15.5), (34.0, 226.0, 31.0))
    b.add_collider((-568.0, 0.0, 9.0), (34.0, 226.0, 18.0))
    b.add_collider((-600.0, 0.0, 2.8), (34.0, 226.0, 5.6))
    # South wall left & right of 152cm wide clear doorway (Y in [-76..+76] WIDE OPEN for AColdSteelDoubleDoor!)
    b.add_collider((X0, -258.0, 171.0), (26.0, 360.0, 254.0))
    b.add_collider((X0, 258.0, 171.0), (26.0, 360.0, 254.0))
    # North wall continuous collider (exterior chimney & interior fireplace carry their own exact colliders!)
    b.add_collider((X1, 0.0, 171.0), (26.0, 880.0, 254.0))
    # West & East side walls
    b.add_collider((0.0, Y0, 171.0), (620.0, 26.0, 254.0))
    b.add_collider((0.0, Y1, 171.0), (620.0, 26.0, 254.0))
    # Porch railings & corner posts
    b.add_collider((PX0 + 8.0, -222.0, 84.0), (22.0, 196.0, 86.0))
    b.add_collider((PX0 + 8.0, 222.0, 84.0), (22.0, 196.0, 86.0))
    b.add_collider((-415.0, -318.0, 84.0), (206.0, 22.0, 86.0))
    b.add_collider((-415.0, 318.0, 84.0), (206.0, 22.0, 86.0))
    # Roof upper cap collider
    b.add_collider((0.0, 0.0, 430.0), (680.0, 960.0, 260.0))

    return finish_with_rich_weathering(
        b,
        OUT_DIR,
        lod_ratios=(1.0, 0.55, 0.28),
        ground_mud_cm=66.0,
        deck_mud_z_cm=44.0,
        eave_drip_z_cm=278.0,
        ao_radius_m=0.52,
        soot_zones=[
            ((272.0, 0.0, 138.0), 175.0, 0.88),   # Deep woodsmoke soot blending cheek piers & hearth tightly with Quixel fireplace
            ((278.0, 0.0, 262.0), 155.0, 0.62),   # Warm smoked patina across mantel beam & sloped chimney breast
        ],
        wear_zones=[
            ((-565.0, 0.0, 22.0), (75.0, 110.0, 38.0), 0.78),   # Foot-worn center of porch steps
            ((-370.0, 0.0, 44.0), (165.0, 105.0, 20.0), 0.72),  # Worn porch entry & threshold traffic path
            ((-85.0, 0.0, 44.0), (220.0, 145.0, 18.0), 0.55),   # Worn central cabin floorboards toward hearth
            ((-310.0, -84.0, 130.0), (26.0, 22.0, 62.0), 0.65), # Hand-rubbed left door jamb patina
            ((-310.0,  84.0, 130.0), (26.0, 22.0, 62.0), 0.65), # Hand-rubbed right door jamb patina
        ],
    )


# =============================================================================
# 3 & 4. WEST YARD SMOKEHOUSE & OPEN BUTCHER SHED (RESTORED & WILD)
# =============================================================================
def build_smokehouse_shed(wild: bool = False) -> dict:
    """SM_HL_SmokehouseShed / _Wild: 4.2m (Y) x 3.2m (X) game-curing smokehouse + open butcher lean-to.

    Local frame (cm): front awning opens toward +X (when rotated Yaw=+90 in courtyard, faces +Y East toward campfire!).
      - North enclosed smoke chamber: Y in [+50..+210], X in [-150..+20] (160x170 cm stone firebox + timber slats + flue)
      - South open butcher lean-to  : Y in [-210..+50], X in [-150..+150] (260x300 cm sheltered work bay)
      - Built-in heavy split-oak butcher block table @ (X=+10, Y=-80, Z_top=86.0 cm) + overhead meat-hanging crossbeam!
    """
    name = "SM_HL_SmokehouseShed_Wild" if wild else "SM_HL_SmokehouseShed"
    clear_scene()
    b = pg.AssetBuilder(name, seed=202612074 if not wild else 202612075, ground_mud_cm=55.0)

    # Buried stone foundation pad under smoke chamber (-65..+14 cm)
    b.block("SmokeBase", (-65.0, 130.0, -25.0), (196.0, 186.0, 80.0), mat="Footing", bevel_cm=1.8, segments=2)
    # Stone lower firebox walls (Z in [14..102], mutually exclusive X/Y bounds -> ZERO corner Z-fighting!)
    b.block("SmokeWallBack", (-144.0, 130.0, 58.0), (24.0, 174.0, 88.0), mat="Stone", bevel_cm=1.2, segments=2)
    b.block("SmokeWallN", (-65.0, 206.0, 58.0), (133.0, 24.0, 88.0), mat="Stone", bevel_cm=1.2, segments=2)
    b.block("SmokeWallS", (-65.0, 54.0, 58.0), (133.0, 24.0, 88.0), mat="Stone", bevel_cm=1.2, segments=2)
    for sy in (78.0, 182.0):
        b.block(f"SmokeFrontPillar_{sy:.0f}", (14.0, sy, 58.0), (24.0, 47.0, 88.0), mat="Stone", bevel_cm=1.0, segments=1)
    b.block("SmokeFireboxDoor", (16.0, 130.0, 48.0), (6.0, 56.0, 52.0), mat="ScaleIron", bevel_cm=0.35, segments=1)
    for gi in range(4):
        b.block(f"SmokeGrateBar_{gi}", (19.5, 114.0 + gi * 10.6, 52.0), (1.6, 2.2, 28.0), mat="Steel", bevel_cm=0.1, segments=1)
    b.ring_torus("SmokeDoorRing", (20.5, 148.0, 48.0), 3.6, 0.85, mat="AntiqueBronze", axis="X")
    b.block("SmokeFireboxLintel", (14.0, 130.0, 92.0), (30.0, 182.0, 18.0), mat="Flagstone", bevel_cm=0.9, segments=2)

    # Upper timber-slatted curing box (Z in [102..246], planks strictly inset between posts -> ZERO coplanar plank/post hits!)
    for sx in (-144.0, 12.0):
        for sy in (56.0, 204.0):
            b.block(f"SmokePost_{sx:+.0f}_{sy:.0f}", (sx, sy, 174.0), (15.0, 15.0, 146.0), mat="DarkWood", bevel_cm=0.45, segments=1)
    for bi in range(8):
        bz = 110.0 + bi * 17.5
        b.plank(f"SmokeBackPlank_{bi}", (-144.0, 130.0, bz), (4.5, 132.0, 16.5), mat="DarkWood", wear=0.1)
        b.plank(f"SmokeNPlank_{bi}", (-66.0, 204.0, bz), (140.0, 4.5, 16.5), mat="DarkWood", wear=0.1)
        b.plank(f"SmokeSPlank_{bi}", (-66.0, 56.0, bz), (140.0, 4.5, 16.5), mat="DarkWood", wear=0.1)
    # Smokehouse upper curing door (closed w/ iron straps cleanly offset along door normal -> ZERO Oak/ScaleIron Z-fight!)
    door_yaw = -34.0 if wild else 0.0
    door_cx = 14.0 if not wild else 24.0
    door_rad = math.radians(door_yaw)
    dnx, dny = math.cos(door_rad), math.sin(door_rad)
    b.block("SmokeDoor", (door_cx, 130.0, 172.0), (5.0, 114.0, 128.0), mat="Oak", rot_deg=(0.0, 0.0, door_yaw), bevel_cm=0.3, segments=1)
    for hz in (134.0, 210.0):
        b.block(f"SmokeDoorStrap_{hz:.0f}", (door_cx + dnx * 3.5, 130.0 + dny * 3.5, hz), (1.8, 96.0, 4.5),
                mat="ScaleIron", rot_deg=(0.0, 0.0, door_yaw), bevel_cm=0.1, segments=1)

    # Tapered stone/timber smoke vent chimney hood rising above roof (Z = 246..392 cm)
    b.block("SmokeHoodBase", (-66.0, 130.0, 286.0), (118.0, 118.0, 82.0), mat="SootStone", bevel_cm=1.4, segments=2)
    b.block("SmokeFlueShaft", (-66.0, 130.0, 356.0), (68.0, 68.0, 74.0 if not wild else 46.0), mat="Stone", bevel_cm=1.2, segments=2)
    if not wild:
        b.block("SmokeFlueCap", (-66.0, 130.0, 398.0), (84.0, 84.0, 9.0), mat="Flagstone", bevel_cm=0.8, segments=1)

    # Open Butcher Canopy Timber Posts (buried stone plinths -55..+22 cm)
    canopy_posts = [(-144.0, -200.0, 266.0), (132.0, -200.0, 232.0), (132.0, 54.0, 232.0), (132.0, 204.0, 232.0)]
    for pi, (px, py, ph) in enumerate(canopy_posts):
        b.block(f"ShedFoot_{pi}", (px, py, -16.0), (30.0, 30.0, 76.0), mat="Footing", bevel_cm=1.6, segments=2)
        if wild and pi == 1:
            b.beam("ShedPost_Broken", (px, py, 0.0), (px + 14.0, py - 10.0, 174.0), 16.0, 16.0, mat="DarkWood")
            b.beam("ShedPost_FallenTop", (px + 42.0, py + 8.0, 8.0), (px + 18.0, py + 112.0, 8.0), 15.0, 15.0, mat="DarkWood")
            continue
        b.block(f"ShedPost_{pi}", (px, py, ph * 0.5 + 10.0), (16.5, 16.5, ph), mat="DarkWood", bevel_cm=0.6, segments=2)
        b.block(f"ShedPostBand_{pi}", (px, py, ph - 24.0), (19.6, 19.6, 5.2), mat="ScaleIron", bevel_cm=0.15, segments=1)
        if pi >= 1:
            brace_dy = 38.0 if py < 100.0 else -38.0
            b.beam(f"ShedKneeBrace_{pi}", (px, py + math.copysign(4.0, brace_dy), ph - 44.0), (px, py + brace_dy, ph - 2.0), 8.0, 8.0, mat="DarkWood")

    # Rear timber privacy screen along West back (X = -144, Y in [-200..+54], Z >= 16 -> clear of SmokeBase Z=14!)
    for bi in range(6):
        bz = 28.0 + bi * 22.0
        b.plank(f"ButcherBackWall_{bi}", (-144.0, -72.0, bz), (4.5, 250.0, 20.5), mat="Oak", wear=0.10)

    # Sloped Lean-To Shingled Roof spanning Y in [-226..+228], X in [-176..+166] (high back Z=284 -> front Z=226)
    rx0, rz0 = -176.0, 286.0
    rx1, rz1 = 166.0, 224.0
    rlen = math.hypot(rx1 - rx0, rz1 - rz0)
    rnx, rnz = -(rz1 - rz0) / rlen, (rx1 - rx0) / rlen
    b.block("ShedPlateBack", (-144.0, 0.0, 274.0), (15.0, 424.0, 15.0), mat="DarkWood", bevel_cm=0.4, segments=1)
    b.block("ShedPlateFront", (132.0, 0.0, 232.0), (15.0, 404.0, 15.0), mat="DarkWood", bevel_cm=0.4, segments=1)
    for ri in range(7):
        ry = -205.0 + ri * 68.5
        if wild and ri == 1:
            b.beam("ShedRafter_Broken", (rx0 + 20.0, ry, rz0 - 10.0), (40.0, ry - 12.0, 128.0), 9.0, 11.0, mat="DarkWood")
            continue
        b.beam(f"ShedRafter_{ri}", (rx0, ry, rz0 - 6.0), (rx1, ry, rz1 - 6.0), 9.0, 11.0, mat="DarkWood")
    for ci in range(4):
        t0, t1 = ci / 4.0, (ci + 1.09) / 4.0
        xa, za = rx0 + (rx1 - rx0) * t0, rz0 + (rz1 - rz0) * t0 + ci * 1.6
        xb, zb = rx0 + (rx1 - rx0) * t1, rz0 + (rz1 - rz0) * t1 + ci * 1.6
        for yi, (ya_r, yb_r) in enumerate(((-226.0, -76.5), (-75.5, 75.5), (76.5, 228.0))):
            if wild and yi == 0 and ci in (2, 3):
                continue
            ya = ya_r + 0.65 * ci
            yb = yb_r - 0.65 * ci
            thk = 6.5
            verts = [
                (xa, ya, za), (xb, ya, zb), (xb, yb, zb), (xa, yb, za),
                (xa + rnx * thk, ya, za + rnz * thk), (xb + rnx * thk, ya, zb + rnz * thk),
                (xb + rnx * thk, yb, zb + rnz * thk), (xa + rnx * thk, yb, za + rnz * thk),
            ]
            faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
            obj = b._new_mesh_obj(f"ShedRoof_{yi}_{ci}", verts, faces, "Slate")
            b._bake_smooth(obj, 30.0)
            b._uv_box(obj, long_axis=1)

    # Overhead meat-hanging crossbeam + 4 forged iron S-hooks (Z = 212 cm)
    b.block("MeatHangBeam", (-12.0, -74.0, 214.0), (11.0, 248.0, 11.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    for hi, hy in enumerate((-152.0, -102.0, -50.0, 2.0)):
        b.ring_torus(f"MeatHookTop_{hi}", (-12.0, hy, 206.0), 3.2, 0.8, mat="ScaleIron", axis="X")
        b.tube(f"MeatHookStem_{hi}", [(-12.0, hy, 203.0), (-12.0, hy, 186.0), (-8.0, hy, 181.0), (-4.0, hy, 185.0)],
               radius_cm=0.75, mat="Steel", sides=6)

    # Heavy Craft End-Grain Oak Butcher Block Table (X=-12, Y=-82, Z_top = 86.0 cm -> exact prop seating height!)
    # Upgraded in R5: multi-plank joined butcher slab, riveted iron tie bands, mortised pegged legs, cutting board & 3A sculpted forged cleaver!
    if not wild:
        for pi in range(5):
            px_b = -46.4 + pi * 17.2
            b.plank(f"ButcherSlab_{pi}", (px_b, -82.0, 77.0), (16.6, 152.0, 18.0), mat="OiledOak" if pi % 2 == 0 else "Sawn", wear=0.09)
        # Forged iron perimeter tie band + corner rivets + side hanging rail with hooks
        b.block("ButcherIronBand", (-12.0, -82.0, 77.0), (90.8, 154.8, 4.4), mat="ScaleIron", bevel_cm=0.18, segments=1)
        for bx_r in (-50.0, -25.0, 0.0, 25.0):
            b.bolt((bx_r, -4.2, 77.0), axis="Y", radius_cm=0.85, height_cm=0.7, mat="AntiqueBronze")
            b.bolt((bx_r, -159.8, 77.0), axis="Y", radius_cm=0.85, height_cm=0.7, mat="AntiqueBronze")
        for by_r in (-145.0, -110.0, -54.0, -19.0):
            b.bolt((33.8, by_r, 77.0), axis="X", radius_cm=0.85, height_cm=0.7, mat="AntiqueBronze")
        # Thick chamfered end-grain wooden chopping board resting cleanly on butcher slab (Z=86.0..89.2 cm)
        b.block("ChoppingBoard", (8.0, -34.0, 87.6), (40.0, 56.0, 3.2), mat="OiledOak", rot_deg=(0.0, 0.0, 4.0), bevel_cm=0.45, segments=2)
        # Sculpted 3A forged butcher's cleaver resting FLAT on the chopping board (curved forged spine, beveled grind,
        # brass bolster, riveted contoured dark-walnut grip & hanging hole — ZERO blocky DIY primitive!)
        cl_cx, cl_cy, cl_cz = 10.0, -28.0, 89.8
        cl_yaw = math.radians(32.0)
        cc, cs = math.cos(cl_yaw), math.sin(cl_yaw)
        def cl_pt(lx, ly, lz):
            return (cl_cx + lx * cc - ly * cs, cl_cy + lx * cs + ly * cc, cl_cz + lz)
        # Tapered cleaver blade lying flat (Z_thick 0.65cm spine -> 0.16cm razor bevel edge)
        blade_profile = [
            (-10.0, -4.5, 0.55), (10.0, -5.2, 0.58), (11.5, -2.0, 0.48), (11.2, 4.8, 0.22),
            (6.0, 5.8, 0.16), (-9.5, 5.2, 0.18), (-10.8, 2.2, 0.42),
        ]
        cl_verts = []
        for lx, ly, hz in blade_profile:
            cl_verts.append(cl_pt(lx, ly, 0.0))
        for lx, ly, hz in blade_profile:
            cl_verts.append(cl_pt(lx, ly, hz))
        n_bp = len(blade_profile)
        cl_faces = [tuple(range(n_bp - 1, -1, -1)), tuple(range(n_bp, 2 * n_bp))]
        for k_b in range(n_bp):
            kn = (k_b + 1) % n_bp
            cl_faces.append((k_b, kn, n_bp + kn, n_bp + k_b))
        cl_obj = b._new_mesh_obj("ButcherCleaverBlade3A", cl_verts, cl_faces, "Steel")
        b._bake_smooth(cl_obj, 28.0)
        b._uv_box(cl_obj, long_axis=0)
        # Forged brass bolster & contoured riveted dark-walnut handle
        b.block("CleaverBolster", cl_pt(-11.2, -1.6, 0.5), (2.4, 4.4, 1.3), mat="AntiqueBronze", rot_deg=(0.0, 0.0, 32.0), bevel_cm=0.25, segments=2)
        b.tube("CleaverHandle", [cl_pt(-11.8, -1.6, 0.65), cl_pt(-17.5, -1.8, 0.72), cl_pt(-24.2, -1.5, 0.75)],
               radius_cm=[1.25, 1.48, 1.65], mat="DarkWood", sides=14)
        for rx_c in (-14.8, -18.8, -22.2):
            b.bolt(cl_pt(rx_c, -1.7, 2.1), axis="Z", radius_cm=0.45, height_cm=0.35, mat="AntiqueBronze")
        b.ring_torus("CleaverHangHole", cl_pt(8.2, -2.8, 0.62), 0.95, 0.25, mat="ScaleIron", axis="Z", major_segs=14)
        # Stout mortised legs + drawbore pegs + staggered stretcher rails (ZERO stretcher Z-fight!) + slatted lower shelf
        for lx in (-46.0, 22.0):
            for ly in (-144.0, -20.0):
                b.block(f"ButcherLeg_{lx:+.0f}_{ly:+.0f}", (lx, ly, 34.0), (13.0, 13.0, 68.0), mat="DarkWood", bevel_cm=0.5, segments=2)
                b.bolt((lx, ly + (7.2 if ly > -82 else -7.2), 60.0), axis="Y", radius_cm=0.85, height_cm=1.3, mat="OiledOak")
            b.block(f"ButcherStretcherX_{lx:+.0f}", (lx, -82.0, 20.0), (6.5, 111.0, 7.2), mat="DarkWood", bevel_cm=0.3, segments=1)
        for ly in (-144.0, -20.0):
            b.block(f"ButcherStretcherY_{ly:+.0f}", (-12.0, ly, 18.0), (55.0, 6.5, 6.8), mat="DarkWood", bevel_cm=0.3, segments=1)
        for si in range(5):
            b.plank(f"ButcherShelfPlank_{si}", (-40.0 + si * 14.0, -82.0, 25.6), (12.8, 134.0, 3.4), mat="Oak", wear=0.06)
    else:
        # Wild: overturned butcher block resting solidly on ground (Z_min = 0.0 cm!)
        b.block("ButcherTop_Wild", (16.0, -96.0, 44.0), (18.0, 152.0, 88.0), mat="Sawn", rot_deg=(0.0, 0.0, 18.0), bevel_cm=0.65, segments=1)

    b.add_collider((-65.0, 130.0, 140.0), (184.0, 174.0, 280.0))
    b.add_collider((-12.0, -82.0, 43.0), (96.0, 158.0, 86.0))
    b.add_collider((-144.0, -72.0, 120.0), (24.0, 256.0, 240.0))
    return finish_with_rich_weathering(
        b,
        OUT_DIR,
        lod_ratios=(1.0, 0.52, 0.25),
        ground_mud_cm=60.0,
        eave_drip_z_cm=232.0,
        ao_radius_m=0.48,
        soot_zones=[
            ((16.0, 130.0, 92.0), 110.0, 0.85),   # Heavy woodsmoke soot above firebox door
            ((-66.0, 130.0, 260.0), 145.0, 0.72), # Smoke-darkened curing chamber & flue hood
        ],
        stain_zones=[
            ((-6.0, -68.0, 86.0), (48.0, 68.0, 12.0), 0.75),  # Dark butcher oil/blood/knife-score stain on chopping slab!
        ],
        wear_zones=[
            ((-10.0, -82.0, 86.0), (50.0, 75.0, 14.0), 0.72), # Heavy work-rubbed butcher slab & front rail
        ],
    )


# =============================================================================
# 5. SOUTHEAST SUPPLY DISPATCH CANOPY (R6 3A CRAFT OVERHAUL + FLAT DISPATCH BENCH!)
# =============================================================================
def build_supply_canopy() -> dict:
    """SM_HL_SupplyCanopy: 3.0m x 2.3m weathered hunting dispatch station w/ Z-braced aged windbreak,
    forged iron brackets/nails, braided hanging cargo rope, tally board & built-in flat Z=84cm Dispatch Bench!
    """
    clear_scene()
    b = pg.AssetBuilder("SM_HL_SupplyCanopy", seed=202612076, ground_mud_cm=58.0)

    # Raised heavy oak pallet deck (Z_top = 18.0 cm, grounded stone sleepers down to -42 cm)
    for sy in (-125.0, 0.0, 125.0):
        b.block(f"PalletFoot_{sy:+.0f}", (0.0, sy, -15.0), (212.0, 24.0, 56.0), mat="Footing", bevel_cm=1.4, segments=2)
    # Perimeter weathered oak deck curb beams framing the pallet deck cleanly
    for sy_c in (-145.0, 145.0):
        b.block(f"PalletRimY_{sy_c:+.0f}", (0.0, sy_c, 13.5), (212.0, 9.0, 9.0), mat="DarkWood", bevel_cm=0.4, segments=1)
    for i in range(9):
        px = -96.0 + i * 24.0
        b.plank(f"PalletPlank_{i}", (px, 0.0, 15.6), (21.2, 281.0, 4.8), mat="Oak" if i % 3 != 0 else "OiledOak", wear=0.14)
        # Forged iron deck spikes securing every pallet plank to sleepers!
        for sy_n in (-125.0, 0.0, 125.0):
            b.bolt((px, sy_n, 18.1), axis="Z", radius_cm=0.75, height_cm=0.8, mat="ScaleIron")

    # 4 Timber Corner Posts + forged iron base collars & L-brackets + non-overlapping knee braces!
    for px, ph in ((-98.0, 236.0), (98.0, 206.0)):
        for py in (-136.0, 136.0):
            b.block(f"CanPost_{px:+.0f}_{py:+.0f}", (px, py, ph * 0.5 + 14.0), (15.0, 15.0, ph - 8.0), mat="DarkWood", bevel_cm=0.55, segments=2)
            # Forged iron base shoe & upper tie collar (strictly wider than 15cm post -> ZERO Z-fight!)
            b.block(f"CanPostShoe_{px:+.0f}_{py:+.0f}", (px, py, 24.0), (17.6, 17.6, 8.0), mat="ScaleIron", bevel_cm=0.18, segments=1)
            b.block(f"CanPostBand_{px:+.0f}_{py:+.0f}", (px, py, ph - 16.0), (17.6, 17.6, 5.0), mat="ScaleIron", bevel_cm=0.18, segments=1)
            b.bolt((px + (8.2 if px > 0 else -9.8), py, ph - 16.0), axis="X", radius_cm=1.05, height_cm=1.6, mat="AntiqueBronze")
            b.beam(f"CanBrace_{px:+.0f}_{py:+.0f}", (px, py - math.copysign(4.0, py), ph - 38.0),
                   (px, py - math.copysign(46.0, py), ph - 1.0), 8.0, 8.0, mat="DarkWood")
    b.block("CanBeamBack", (-98.0, 0.0, 245.0), (16.8, 296.0, 14.0), mat="DarkWood", bevel_cm=0.45, segments=1)
    b.block("CanBeamFront", (98.0, 0.0, 215.0), (16.8, 296.0, 14.0), mat="DarkWood", bevel_cm=0.45, segments=1)

    # Rear Crafted Weathered Windbreak: lower thick splash-kick board + 5 staggered aged oak boards + vertical Z-cleats + iron nails!
    b.plank("CanKickBoard", (-100.0, 0.0, 25.5), (5.4, 258.0, 14.0), mat="DarkWood", wear=0.18)
    back_specs = [
        (46.0, 21.0, "Oak", 0.16),
        (71.5, 23.0, "OiledOak", 0.14),
        (98.0, 20.0, "Oak", 0.18),
        (123.5, 22.5, "DarkWood", 0.15),
        (149.5, 21.0, "Oak", 0.16),
    ]
    for bi, (bz, bh, bmat, bwear) in enumerate(back_specs):
        b.plank(f"CanBack_{bi}", (-100.0, 0.0, bz), (4.2, 258.0, bh), mat=bmat, wear=bwear)
        for by_n in (-92.0, 0.0, 92.0):
            b.bolt((-99.0, by_n, bz), axis="X", radius_cm=0.72, height_cm=2.2, mat="ScaleIron")
    # Vertical oak stiffening cleats & diagonal cross-brace on interior rear wall (staggered X -> ZERO Z-fight!)
    for by_cl in (-92.0, 0.0, 92.0):
        b.block(f"CanBackCleat_{by_cl:+.0f}", (-95.2, by_cl, 94.0), (4.6, 8.5, 144.0), mat="DarkWood", bevel_cm=0.3, segments=1)
    b.beam("CanBackDiagL", (-92.8, -88.0, 38.0), (-92.8, -4.0, 152.0), 3.6, 7.5, mat="DarkWood", wear=0.14)
    b.beam("CanBackDiagR", (-92.8, 4.0, 152.0), (-92.8, 88.0, 38.0), 3.6, 7.5, mat="DarkWood", wear=0.14)

    # BUILT-IN SOLID FLAT TIMBER SUPPLY DISPATCH BENCH (Left/West interior: X in [-88..-22], Y in [-126..+2], EXACT Z_top = 84.0 cm!)
    # Gives rolled hides (HL_SupLeather_T4/T3) a wide, authentic, 0.0cm flush flat table surface -> ZERO barrel-rim clip!
    for pi_d in range(3):
        dx_d = -77.0 + pi_d * 22.0
        b.plank(f"DispatchTop_{pi_d}", (dx_d, -62.0, 81.8), (21.2, 128.0, 4.4), mat="OiledOak" if pi_d != 1 else "Sawn", wear=0.11)
    b.block("DispatchIronRim", (-55.0, -62.0, 81.8), (66.8, 129.8, 3.0), mat="ScaleIron", bevel_cm=0.14, segments=1)
    for lx_d in (-82.0, -28.0):
        for ly_d in (-118.0, -6.0):
            b.block(f"DispatchLeg_{lx_d:+.0f}_{ly_d:+.0f}", (lx_d, ly_d, 49.0), (9.0, 9.0, 62.0), mat="DarkWood", bevel_cm=0.35, segments=2)
        b.block(f"DispatchRailX_{lx_d:+.0f}", (lx_d, -62.0, 34.0), (5.5, 102.0, 6.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for ly_d in (-118.0, -6.0):
        b.block(f"DispatchRailY_{ly_d:+.0f}", (-55.0, ly_d, 38.0), (44.0, 5.5, 6.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    for si_d in range(3):
        b.plank(f"DispatchShelf_{si_d}", (-73.0 + si_d * 18.0, -62.0, 42.6), (17.0, 114.0, 3.0), mat="Oak", wear=0.08)

    # Storytelling Micro-Craft Details: Mounted wooden cargo tally board + braided hemp rope coil hanging on front-east post!
    b.block("TallyBoard", (-92.0, 54.0, 134.0), (2.8, 42.0, 30.0), mat="DarkWood", rot_deg=(0.0, 0.0, 2.0), bevel_cm=0.35, segments=1)
    b.block("TallyParchment", (-90.1, 54.0, 134.0), (0.8, 34.0, 22.0), mat="Parchment", rot_deg=(0.0, 0.0, 2.0), bevel_cm=0.08, segments=1)
    for ty_p in (40.0, 68.0):
        b.bolt((-89.8, ty_p, 143.0), axis="X", radius_cm=0.65, height_cm=1.0, mat="AntiqueBronze")
    # Hanging braided hemp dispatch rope coil looped over iron peg on front-right post (X=+98, Y=+136)
    b.bolt((98.0, 125.0, 152.0), axis="Y", radius_cm=1.4, height_cm=9.0, mat="ScaleIron")
    for ci_r, off_y in enumerate((-2.8, 0.0, 2.8)):
        b.rope_braid(f"CanopyRopeCoil_{ci_r}", [
            (98.0, 123.5 + off_y, 151.0), (108.0, 123.0 + off_y, 134.0),
            (98.0, 124.0 + off_y, 115.0), (88.0, 123.5 + off_y, 134.0),
        ], radius_cm=1.15, mat="Rope", cyclic=True, pitch_cm=5.0)

    # Sloped 3-course shingle roof (staggered Y per course -> ZERO Slate vs Slate side-cap Z-fight!)
    rx0, rz0 = -124.0, 256.0
    rx1, rz1 = 128.0, 208.0
    rlen = math.hypot(rx1 - rx0, rz1 - rz0)
    rnx, rnz = -(rz1 - rz0) / rlen, (rx1 - rx0) / rlen
    for ri in range(6):
        ry = -142.0 + ri * 56.8
        b.beam(f"CanRafter_{ri}", (rx0, ry, rz0 - 5.0), (rx1, ry, rz1 - 5.0), 8.0, 9.5, mat="DarkWood")
    for ci in range(3):
        t0, t1 = ci / 3.0, (ci + 1.09) / 3.0
        xa, za = rx0 + (rx1 - rx0) * t0, rz0 + (rz1 - rz0) * t0 + ci * 1.5
        xb, zb = rx0 + (rx1 - rx0) * t1, rz0 + (rz1 - rz0) * t1 + ci * 1.5
        ya, yb = -162.0 + ci * 0.45, 162.0 - ci * 0.45
        thk = 6.0
        verts = [
            (xa, ya, za), (xb, ya, zb), (xb, yb, zb), (xa, yb, za),
            (xa + rnx * thk, ya, za + rnz * thk), (xb + rnx * thk, ya, zb + rnz * thk),
            (xb + rnx * thk, yb, zb + rnz * thk), (xa + rnx * thk, yb, za + rnz * thk),
        ]
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
        obj = b._new_mesh_obj(f"CanRoof_{ci}", verts, faces, "Slate")
        b._bake_smooth(obj, 30.0)
        b._uv_box(obj, long_axis=1)
    # Front weathered timber eaves fascia board
    b.block("CanEavesFascia", (129.0, 0.0, 207.0), (4.5, 326.0, 11.0), mat="DarkWood", bevel_cm=0.3, segments=1)

    # Front iron lantern hook
    b.beam("CanLanternArm", (102.0, 0.0, 212.0), (132.0, 0.0, 216.0), 3.0, 3.0, mat="ScaleIron")
    b.ring_torus("CanLanternHook", (130.0, 0.0, 210.0), 3.0, 0.8, mat="ScaleIron", axis="Y")

    b.add_collider((0.0, 0.0, 9.0), (212.0, 296.0, 18.0))
    b.add_collider((-100.0, 0.0, 128.0), (20.0, 290.0, 240.0))
    b.add_collider((-55.0, -62.0, 51.0), (68.0, 130.0, 66.0))
    return finish_with_rich_weathering(
        b,
        OUT_DIR,
        lod_ratios=(1.0, 0.52, 0.25),
        ground_mud_cm=62.0,
        deck_mud_z_cm=18.0,
        eave_drip_z_cm=214.0,
        ao_radius_m=0.46,
        stain_zones=[
            ((-55.0, -62.0, 84.0), (38.0, 64.0, 10.0), 0.52),  # Oiled-hide & grease work patina on Dispatch Bench top
            ((0.0, 24.0, 18.0), (88.0, 115.0, 12.0), 0.45),    # Muddy boot scuffs & crate drag marks on Pallet Deck
        ],
        wear_zones=[
            ((-55.0, -62.0, 84.0), (40.0, 68.0, 12.0), 0.78),  # Rubbed worn timber bench edges
            ((24.0, 0.0, 18.0), (75.0, 110.0, 10.0), 0.65),    # Worn central loading deck planks
        ],
    )


# =============================================================================
# 6 & 7. SOUTH ENTRANCE ANTLER-CROWNED GATEWAY ARCH (RESTORED & WILD)
# =============================================================================
def build_gate_arch(wild: bool = False) -> dict:
    """SM_HL_GateArch / _Wild: 4.40 m clear width ashlar-pier & timber hunting camp gate with 10-point stag antler crest!

    Local frame: passage runs along X (arriving player walks +X through Y in [-220..+220], clear height Z = 320 cm!).
    """
    name = "SM_HL_GateArch_Wild" if wild else "SM_HL_GateArch"
    clear_scene()
    b = pg.AssetBuilder(name, seed=202612077 if not wild else 202612078, ground_mud_cm=60.0)

    PY = 236.0  # Pier centers at Y = ±236 cm -> clear road passage 408 cm!
    for sy_sign in (-1.0, 1.0):
        tag = "L" if sy_sign < 0 else "R"
        py = sy_sign * PY
        # Deep stepped mossy ashlar stone pier (-80..+92 cm)
        b.block(f"GatePierLo_{tag}", (0.0, py, -14.0), (74.0, 74.0, 134.0), mat="Footing", bevel_cm=2.2, segments=2)
        b.block(f"GatePierHi_{tag}", (0.0, py, 68.0), (62.0, 62.0, 42.0), mat="Stone", bevel_cm=1.6, segments=2)
        b.block(f"GatePierCap_{tag}", (0.0, py, 92.0), (70.0, 70.0, 9.0), mat="Flagstone", bevel_cm=1.0, segments=1)
        # Heavy chamfered oak main post rising to Z = 342 cm + stone corner quoins + bronze collar bolts!
        b.block(f"GatePost_{tag}", (0.0, py, 218.0), (26.0, 26.0, 250.0), mat="DarkWood", bevel_cm=0.85, segments=2)
        for qz_g in (28.0, 56.0):
            b.block(f"GatePierCourse_{tag}_{qz_g:.0f}", (0.0, py, qz_g), (66.0, 66.0, 14.0), mat="Stone", bevel_cm=1.4, segments=2)
        for bz in (118.0, 314.0):
            b.block(f"GateIronBand_{tag}_{bz:.0f}", (0.0, py, bz), (28.8, 28.8, 6.2), mat="ScaleIron", bevel_cm=0.2, segments=1)
            b.bolt((-15.0, py, bz), axis="X", radius_cm=1.5, height_cm=1.2, mat="AntiqueBronze")
        # Heavy curved-look knee braces supporting overhead lintel
        if not (wild and sy_sign > 0):
            b.beam(f"GateBrace_{tag}", (0.0, py - sy_sign * 10.0, 262.0),
                   (0.0, py - sy_sign * 74.0, 326.0), 13.0, 13.0, mat="DarkWood")
        # Outward forged iron lantern hanger bracket (front facing -X toward arriving road!)
        if not (wild and sy_sign > 0):
            b.beam(f"GateLampArm_{tag}", (-12.0, py, 294.0), (-58.0, py, 299.0), 3.6, 3.6, mat="ScaleIron")
            b.beam(f"GateLampBrace_{tag}", (-12.0, py, 258.0), (-44.0, py, 294.5), 2.4, 2.4, mat="ScaleIron")
            b.ring_torus(f"GateLampHook_{tag}", (-56.0, py, 292.0), 3.8, 0.95, mat="ScaleIron", axis="Y")

    if not wild:
        # Intact heavy double timber lintel beam + shingled gable hood + grand Stag Antler Crest!
        b.block("GateLintelMain", (0.0, 0.0, 334.0), (28.0, 526.0, 24.0), mat="DarkWood", bevel_cm=0.65, segments=1)
        b.block("GateLintelCap", (0.0, 0.0, 354.0), (34.0, 542.0, 14.0), mat="Oak", bevel_cm=0.5, segments=1)
        # Mini pitched shingle roof hood over lintel (protects beam & frames central stag gable!)
        for sx in (-1.0, 1.0):
            xa, za = 0.0, 428.0
            xb, zb = sx * 70.0, 362.0
            ln = math.hypot(xb - xa, zb - za)
            nx_h, nz_h = sx * (-(zb - za) / ln), abs(xb - xa) / ln
            thk = 7.0
            verts = [
                (xa, -286.0, za), (xb, -286.0, zb), (xb, 286.0, zb), (xa, 286.0, za),
                (xa + nx_h * thk, -286.0, za + nz_h * thk), (xb + nx_h * thk, -286.0, zb + nz_h * thk),
                (xb + nx_h * thk, 286.0, zb + nz_h * thk), (xa + nx_h * thk, 286.0, za + nz_h * thk),
            ]
            faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
            obj = b._new_mesh_obj(f"GateHood_{sx:+.0f}", verts, faces, "Slate")
            b._bake_smooth(obj, 30.0)
            b._uv_box(obj, long_axis=1)
        b.block("GateRidge", (0.0, 0.0, 434.0), (16.0, 578.0, 10.0), mat="DarkWood", bevel_cm=0.5, segments=1)
        # Central Timber Pediment Gable facing -X (matches Lodge Cabin porch gable; zero antler-roof clipping!)
        gg_pts = [
            (-76.0, -126.0, 356.0), (-76.0, 126.0, 356.0), (-76.0, 0.0, 444.0),
            (-58.0, -126.0, 356.0), (-58.0, 126.0, 356.0), (-58.0, 0.0, 444.0),
        ]
        gg_obj = b._new_mesh_obj("GateFrontGable", gg_pts, [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)], "DarkWood")
        b._bake_smooth(gg_obj, 35.0)
        b._uv_box(gg_obj, long_axis=1)
        for sy in (-1.0, 1.0):
            # Stop verges cleanly outside apex finial (Y = ±5.0 -> ZERO apex Oak vs Oak Z-fight!)
            b.beam(f"GateGableVerge_{sy:+.0f}", (-80.0, sy * 5.0, 447.0), (-80.0, sy * 138.0, 352.0), 10.0, 15.0, mat="Oak")
        b.block("GateGableFinial", (-80.0, 0.0, 452.0), (12.0, 12.0, 18.0), mat="DarkWood", bevel_cm=0.6, segments=1)
        # Grand Stag Antler Crest mounted cleanly forward of pediment gable (100% clear of slate hood!)
        add_stag_antler_emblem(b, "GateCrest", (-82.0, 0.0, 384.0), facing_x=-1.0, scale=1.18, broken=False)
    else:
        # Wild state: snapped left lintel stump (28.5cm thick -> non-coplanar w/ 26cm GatePost!) + fallen right lintel half
        b.beam("GateLintelStub_L", (0.0, -242.0, 332.0), (0.0, -78.0, 308.0), 28.5, 22.0, mat="DarkWood")
        b.beam("GateLintelFallen_R", (-18.0, 154.0, 12.0), (36.0, 290.0, 12.0), 24.0, 20.0, mat="DarkWood")
        add_stag_antler_emblem(b, "GateCrest_Wild", (-15.0, -140.0, 320.0), facing_x=-1.0, scale=1.05, broken=True)

    # Clear passage colliders on left & right piers ONLY (middle 408 cm wide road 100% open!)
    b.add_collider((0.0, -PY, 170.0), (74.0, 74.0, 340.0))
    b.add_collider((0.0, PY, 170.0), (74.0, 74.0, 340.0))
    return finish_with_rich_weathering(b, OUT_DIR, lod_ratios=(1.0, 0.52, 0.25), ground_mud_cm=70.0, eave_drip_z_cm=360.0, ao_radius_m=0.50)


# =============================================================================
# 8, 9, 10. HUNTING CAMP RUSTIC PERIMETER FENCE KIT (PANEL, POST, BROKEN WILD)
# =============================================================================
def build_fence_panel(broken: bool = False) -> dict:
    """SM_HL_FencePanel (260cm span, pivot at left post X=0 -> right end X=260cm) / SM_HL_FenceBroken (self-supporting!)."""
    name = "SM_HL_FenceBroken" if broken else "SM_HL_FencePanel"
    clear_scene()
    b = pg.AssetBuilder(name, seed=202612079 if not broken else 202612080, ground_mud_cm=52.0)

    # Left deeply buried stone footing (-55..+19 cm) + chamfered peeled-oak post (Z in [-48..+132 cm] -> 0 Z-fight!)
    b.block("FootStone_L", (0.0, 0.0, -18.0), (32.0, 32.0, 74.0), mat="Footing", bevel_cm=2.0, segments=2)
    b.block("Post_L", (0.0, 0.0, 42.0), (17.5, 17.5, 180.0), mat="DarkWood", bevel_cm=0.55, segments=1)
    b.block("PostCap_L", (0.0, 0.0, 132.0), (21.0, 21.0, 5.0), mat="DarkWood", bevel_cm=0.6, segments=1)
    b.block("PostBand_L", (0.0, 0.0, 114.0), (19.0, 19.0, 4.4), mat="ScaleIron", bevel_cm=0.15, segments=1)

    if not broken:
        # Three mortised rustic peeled-log horizontal rails (X in [0..260], zero overhang!) + middle upright stiffener
        for ri, rz in enumerate((38.0, 76.0, 112.0)):
            b.beam(f"Rail_{ri}", (4.0, 0.0, rz), (258.0, 0.0, rz), 8.2, 9.5, mat="Oak" if ri != 1 else "DarkWood", wear=0.35)
        b.block("MidStiffener", (130.0, 0.0, 62.0), (10.5, 11.5, 128.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.block("MidStoneCurb", (130.0, 0.0, -10.0), (88.0, 26.0, 42.0), mat="Stone", bevel_cm=1.8, segments=2)
        b.add_collider((130.0, 0.0, 64.0), (264.0, 22.0, 132.0))
    else:
        # Self-supporting Wild broken fence: rails snapped cleanly and slanted down into soil Z=-12 cm (ZERO floating!)
        b.beam("RailBroken_Hi", (4.0, 0.0, 110.0), (148.0, 14.0, -12.0), 8.2, 9.2, mat="Oak", wear=0.4)
        b.beam("RailBroken_Lo", (4.0, 0.0, 40.0), (172.0, -10.0, -10.0), 8.2, 9.2, mat="DarkWood", wear=0.4)
        b.block("BrokenCurb", (72.0, 4.0, -12.0), (66.0, 24.0, 38.0), mat="Stone", rot_deg=(4.0, -3.0, 12.0), bevel_cm=1.8, segments=2)
        b.add_collider((40.0, 0.0, 56.0), (100.0, 28.0, 120.0))

    return finish_with_rich_weathering(b, OUT_DIR, lod_ratios=(1.0, 0.50, 0.25), ground_mud_cm=58.0, ao_radius_m=0.40)


def build_fence_post() -> dict:
    """SM_HL_FencePost: Standalone chamfered oak closing post with buried stone footing & iron collar."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_FencePost", seed=202612081, ground_mud_cm=52.0)
    b.block("FootStone", (0.0, 0.0, -18.0), (32.0, 32.0, 74.0), mat="Footing", bevel_cm=2.0, segments=2)
    b.block("PostBody", (0.0, 0.0, 42.0), (17.5, 17.5, 180.0), mat="DarkWood", bevel_cm=0.55, segments=1)
    b.block("PostCap", (0.0, 0.0, 132.0), (21.0, 21.0, 5.0), mat="DarkWood", bevel_cm=0.6, segments=1)
    b.block("PostBand", (0.0, 0.0, 114.0), (19.0, 19.0, 4.4), mat="ScaleIron", bevel_cm=0.15, segments=1)
    b.add_collider((0.0, 0.0, 64.0), (24.0, 24.0, 136.0))
    return finish_with_rich_weathering(b, OUT_DIR, lod_ratios=(1.0, 0.50), ground_mud_cm=58.0, ao_radius_m=0.38)


# =============================================================================
# 11, 12, 13. ORGANIC WOODLAND ROADSIDE SPLIT-RAIL FENCE KIT (LUMBER MILL BEND!)
#   Three distinct non-repeating rustic sections with deep -65 cm buried posts,
#   hand-hewn irregular rails, mortise overlaps (+16 cm -> ZERO gap!), stone anchors.
# =============================================================================
def build_road_fence_section(variant: str) -> dict:
    """Organic woodland roadside fence kit replacing stiff copy-pasted ufflaitdw rails on Lumber Mill bend."""
    name = f"SM_HL_RoadFence_{variant}"
    clear_scene()
    seed_map = {"SecA": 202612101, "SecB": 202612102, "Term": 202612103}
    b = pg.AssetBuilder(name, seed=seed_map[variant], ground_mud_cm=60.0)

    if variant == "SecA":
        # 265 cm span: sturdy hewn oak post + naturally curved twin split-oak rails + diagonal brace + mossy curb stone
        span = 265.0
        # Deeply buried rustic peeled-oak post (-65..+118 cm) with natural slight hand-hewn lean & weathered bevel crown
        b.tube("PostA", [(0.0, 0.0, -65.0), (0.8, -0.6, 18.0), (1.8, -1.2, 74.0), (2.5, -0.8, 114.0), (2.2, -0.4, 120.0)],
               radius_cm=[10.2, 9.6, 8.9, 8.4, 6.2], mat="Bark", sides=14)
        b.block("PostBandA", (2.0, -1.0, 102.0), (18.6, 18.6, 3.8), mat="ScaleIron", rot_deg=(1.5, 1.0, 12.0), bevel_cm=0.18, segments=1)
        # Mossy fieldstone anchor rocks bracing left post root
        b.block("RootStoneA1", (18.0, 11.0, -6.0), (38.0, 26.0, 32.0), mat="Stone", rot_deg=(4.0, -5.0, 16.0), bevel_cm=3.2, segments=2)
        b.block("RootStoneA2", (-14.0, -10.0, -9.0), (28.0, 22.0, 28.0), mat="Footing", rot_deg=(-3.0, 6.0, -24.0), bevel_cm=2.6, segments=2)
        # Two naturally irregular split-timber rails extending to X = span + 14 cm (mortises cleanly into next post!)
        b.tube("UpperRailA", [
            (-12.0, 3.2, 95.0), (64.0, 4.4, 98.5), (138.0, 2.8, 96.0), (206.0, 4.1, 93.5), (span + 14.0, 3.4, 95.5)
        ], radius_cm=[5.2, 5.6, 5.3, 5.0, 4.8], mat="Oak", sides=12)
        b.tube("LowerRailA", [
            (-10.0, -2.8, 44.0), (72.0, -1.6, 46.5), (144.0, -3.5, 43.0), (212.0, -2.2, 45.0), (span + 14.0, -2.6, 44.0)
        ], radius_cm=[5.5, 5.2, 5.6, 5.1, 4.9], mat="Bark", sides=12)
        # Subtle mid-span rustic sapling stay stake + rope lashing (breaks straight horizontal monotony!)
        b.tube("MidStakeA", [(132.0, -6.0, -45.0), (133.0, -5.5, 55.0), (135.0, -4.5, 102.0)],
               radius_cm=[5.4, 4.8, 4.2], mat="DarkWood", sides=10)
        b.rope_braid("MidLashA", [
            (126.0, -9.0, 95.0), (136.0, 6.0, 99.0), (141.0, -8.0, 93.0), (129.0, 5.0, 91.0)
        ], radius_cm=0.95, mat="Rope", cyclic=True, pitch_cm=4.5)
        b.add_collider((span * 0.5, 0.0, 56.0), (span + 18.0, 22.0, 120.0))

    elif variant == "SecB":
        # 250 cm span — DISTINCT silhouette: taller gnarly turn-post + cross-lapped rustic 3-rail stagger + diagonal knee strut!
        span = 250.0
        b.tube("PostB", [(0.0, 0.0, -68.0), (-1.2, 1.0, 22.0), (-2.4, 1.5, 84.0), (-1.6, 0.8, 128.0), (-1.0, 0.4, 135.0)],
               radius_cm=[11.4, 10.6, 9.8, 9.0, 6.6], mat="Bark", sides=14)
        b.rope_braid("PostLashB", [
            (-11.0, -8.0, 106.0), (11.0, -7.0, 110.0), (11.0, 10.0, 105.0), (-11.0, 9.0, 102.0)
        ], radius_cm=1.15, mat="Rope", cyclic=True, pitch_cm=5.0)
        b.block("RootStoneB", (12.0, -14.0, -8.0), (42.0, 28.0, 34.0), mat="Stone", rot_deg=(-4.0, 3.0, -18.0), bevel_cm=3.4, segments=2)
        # Organic bowed top rail + notched mid-rail + low split kick-rail + diagonal timber wind-strut!
        b.tube("UpperRailB", [
            (-14.0, -3.0, 102.0), (62.0, -1.8, 99.0), (130.0, -3.8, 94.5), (195.0, -2.5, 92.0), (span + 14.0, -2.8, 90.0)
        ], radius_cm=[5.6, 5.2, 5.4, 5.0, 4.7], mat="DarkWood", sides=12)
        b.tube("MidRailB", [
            (-12.0, 3.5, 62.0), (68.0, 4.6, 60.0), (138.0, 2.6, 57.5), (204.0, 3.8, 56.0), (span + 14.0, 3.2, 55.0)
        ], radius_cm=[5.0, 5.3, 4.9, 5.1, 4.6], mat="Oak", sides=12)
        b.tube("KickRailB", [
            (2.0, -3.2, 26.0), (88.0, -2.2, 27.5), (168.0, -3.6, 25.0), (span + 10.0, -2.8, 26.0)
        ], radius_cm=[4.6, 4.4, 4.7, 4.3], mat="Bark", sides=10)
        b.beam("DiagBraceB", (8.0, 2.0, 28.0), (96.0, 2.0, 96.0), 6.2, 6.2, mat="Oak", wear=0.35)
        b.add_collider((span * 0.5, 0.0, 62.0), (span + 18.0, 24.0, 134.0))

    else:
        # Terminal 225 cm graceful taper run: standard left post -> rails sloping organically down to low weathered hitching milestone post!
        span = 225.0
        b.tube("PostStartT", [(0.0, 0.0, -65.0), (0.6, 0.8, 24.0), (1.4, 0.4, 82.0), (1.8, -0.4, 110.0), (1.5, -0.2, 116.0)],
               radius_cm=[10.0, 9.3, 8.6, 8.1, 5.8], mat="Bark", sides=14)
        # Lower sturdy weathered end-post w/ forged iron cap & twin mossy boulders
        b.tube("PostEndT", [(span, 0.0, -65.0), (span + 1.0, -1.0, 22.0), (span + 2.0, -1.4, 68.0), (span + 2.2, -1.0, 82.0)],
               radius_cm=[11.2, 10.4, 9.6, 7.6], mat="DarkWood", sides=14)
        b.block("EndCapIron", (span + 2.0, -1.2, 72.0), (20.4, 20.4, 4.4), mat="ScaleIron", bevel_cm=0.2, segments=1)
        b.block("EndStone1", (span + 20.0, 12.0, -6.0), (44.0, 32.0, 36.0), mat="Stone", rot_deg=(5.0, -4.0, 28.0), bevel_cm=4.0, segments=2)
        b.block("EndStone2", (span - 18.0, -14.0, -10.0), (34.0, 24.0, 30.0), mat="Footing", rot_deg=(-4.0, 5.0, -32.0), bevel_cm=3.2, segments=2)
        # Gracefully tapering split rails tying start post smoothly into low end milestone post!
        b.tube("TaperRailHi", [
            (-12.0, 3.0, 90.0), (74.0, 3.8, 82.5), (154.0, 2.6, 72.0), (span + 6.0, 1.8, 64.0)
        ], radius_cm=[5.2, 5.4, 5.0, 4.7], mat="Oak", sides=12)
        b.tube("TaperRailLo", [
            (-10.0, -2.6, 46.0), (80.0, -2.0, 42.0), (158.0, -3.2, 37.5), (span + 6.0, -2.0, 34.0)
        ], radius_cm=[5.4, 5.1, 4.9, 4.6], mat="Bark", sides=12)
        b.add_collider((span * 0.5, 0.0, 54.0), (span + 32.0, 26.0, 114.0))

    return finish_with_rich_weathering(b, OUT_DIR, lod_ratios=(1.0, 0.52, 0.25), ground_mud_cm=64.0, ao_radius_m=0.40)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        lambda: build_lodge_cabin(wild=False),
        lambda: build_lodge_cabin(wild=True),
        lambda: build_smokehouse_shed(wild=False),
        lambda: build_smokehouse_shed(wild=True),
        build_supply_canopy,
        lambda: build_gate_arch(wild=False),
        lambda: build_gate_arch(wild=True),
        lambda: build_fence_panel(broken=False),
        build_fence_post,
        lambda: build_fence_panel(broken=True),
        lambda: build_road_fence_section("SecA"),
        lambda: build_road_fence_section("SecB"),
        lambda: build_road_fence_section("Term"),
    ]
    manifest = {}
    for fn in builders:
        info = fn()
        manifest[info["name"]] = info
        print(
            f"[HL-ARCH-FBX] {info['name']:28s} | tris={info['lods'][0]['triangles']:6d} | "
            f"open={info['open_edges']} | slots={len(info['materials']):2d} | colliders={len(info['colliders'])}",
            flush=True,
        )
    out_json = SRC_ROOT / "arch_manifest_r1.json"
    out_json.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"HUNTER_LODGE_ARCH_R1_OK -> {out_json}", flush=True)


if __name__ == "__main__":
    main()
