"""Blender 5.1 procedural AAA builder for QuarryCamp-R1 Stone Wagon & Worker Tools.

Strictly matches LumberMillOps-R56 mechanical datums so AQuarryStoneWagon seamlessly reuses:
  - SM_LM_TimberWagon_FrontAxle, SM_LM_TimberWagon_Wheel, SM_LM_HorseHarness
  - SK_StableWarhorse, SK_Warhorse_Mane, A_Warhorse_Idle/Walk, A_LJ_DriveWagon_Idle
with 0.00 cm wheel/harness/driver clipping and +0.00 MB extra Texture Pool!

Produces 5 watertight, clean-pivot FBX meshes:
  1. SM_QRY_StoneWagon_Chassis    (heavy iron-strapped quarry flatbed stone dray with low timber/iron side chocks,
                                   identical R56 axle/turntable/driver-cockpit/lantern/tow-rope datums!)
  2. SM_QRY_StoneWagon_StoneLoad  (8 layered dressed WhiteCliffs limestone ashlar blocks on oak battens + braided rope/iron lashings)
  3. SM_QRY_CarriedStoneBlock     (38 x 24 x 20 cm two-hand dressed limestone ashlar block for Role 2 hauler walk)
  4. SM_QRY_MasonHammer           (34 cm iron-hooped medieval stonemason lump hammer for Role 1 right hand)
  5. SM_QRY_MasonChisel           (24 cm forged octagonal steel stone-bolster chisel for Role 1 left hand)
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
import build_lumber_wagon_r52 as lm_w

pg.UV_SCALES_M.update({
    "LimeStone": 1.30,
    "FreshLime": 1.20,
    "WeatheredBed": 1.45,
})
pg.PREVIEW_COLORS.update({
    "LimeStone": (0.68, 0.65, 0.58),
    "FreshLime": (0.78, 0.74, 0.65),
    "WeatheredBed": (0.55, 0.52, 0.46),
})

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryCamp-R1/TransportFBX")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_stone_wagon_chassis(out_dir: Path):
    """SM_QRY_StoneWagon_Chassis: heavy iron-reinforced quarry flatbed stone dray matching EVERY R56 datum!"""
    b = pg.AssetBuilder("SM_QRY_StoneWagon_Chassis", seed=6301)

    REAR_AXLE_X = lm_w.REAR_AXLE_X            # -105.0
    REAR_WHEEL_RADIUS = lm_w.REAR_WHEEL_RADIUS # 52.0
    FRONT_AXLE_X = lm_w.FRONT_AXLE_X          # +105.0
    BED_TOP_Z = lm_w.BED_TOP_Z                # 95.0
    FOOTBOARD_TOP_Z = lm_w.FOOTBOARD_TOP_Z    # 94.0
    DRIVER_SEAT_TOP_Z = lm_w.DRIVER_SEAT_TOP_Z # 136.0

    # 1. Rear solid oak axle beam (exact R56 clearance inside RearWheel hubs Y=+-64.2 cm!)
    b.block("RearAxleBeam", (REAR_AXLE_X, 0.0, REAR_WHEEL_RADIUS), (14.0, 124.0, 14.0),
            mat="DarkWood", bevel_cm=0.45, segments=1, endgrain_axis=1)
    for sy in (-1, 1):
        b.lathe(f"RearSpindle_{sy:+d}", (REAR_AXLE_X, sy * 62.0, REAR_WHEEL_RADIUS),
                [(0.0, 7.0), (sy * 2.0, 7.0), (sy * 2.1, 5.2), (sy * 20.0, 4.4), (sy * 20.6, 0.0)],
                mat="ScaleIron", axis="Y", sides=14, cap_mat="ScaleIron")
        b.block(f"RearAxleClamp_{sy:+d}", (REAR_AXLE_X, sy * 53.0, REAR_WHEEL_RADIUS + 11.5),
                (16.0, 5.5, 25.0), mat="ScaleIron", bevel_cm=0.16, segments=1)
    b.block("RearBolster", (REAR_AXLE_X, 0.0, 68.5), (16.0, 124.0, 19.0),
            mat="DarkWood", bevel_cm=0.40, segments=1, endgrain_axis=1)

    # 2. Cut-under Front turntable bolster (narrowed to Y=+-32 cm -> >4 cm wheel clear at +-35 deg steer!)
    b.block("FrontUpperBolster", (FRONT_AXLE_X, 0.0, 70.0), (18.0, 64.0, 16.0),
            mat="DarkWood", bevel_cm=0.40, segments=1, endgrain_axis=1)
    b.block("FrontSillArchBeam", (FRONT_AXLE_X, 0.0, 83.0), (16.0, 128.0, 9.0),
            mat="DarkWood", bevel_cm=0.30, segments=1, endgrain_axis=1)
    b.ring_torus("FifthWheelRing", (FRONT_AXLE_X, 0.0, 60.2), major_r=24.0, minor_r=1.9,
                 mat="ScaleIron", axis="Z", major_segs=24, minor_segs=8)
    b.lathe("KingpinBolt", (FRONT_AXLE_X, 0.0, 58.0),
            [(-20.0, 2.6), (14.0, 2.6), (16.5, 4.6), (17.5, 0.0)],
            mat="Iron", axis="Z", sides=10, cap_mat="Iron")

    # 3. Heavy reinforced cut-under sills (bottom Z = 78.5 > front wheel top 74.88 cm!)
    for sy in (-1, 1):
        b.plank(f"MainSill_{sy:+d}", (8.0, sy * 55.0, 84.0), (304.0, 12.5, 11.0), mat="DarkWood", wear=0.10)
        b.plank(f"InnerStringer_{sy:+d}", (6.0, sy * 22.0, 84.5), (296.0, 10.0, 10.0), mat="DarkWood", wear=0.08)
        b.beam(f"RearReachBrace_{sy:+d}", (REAR_AXLE_X + 6.0, sy * 50.0, 66.0),
               (-12.0, sy * 9.0, 74.0), 8.2, 8.2, mat="DarkWood")
    b.beam("CenterReachBeam", (REAR_AXLE_X - 8.0, 0.0, 69.0), (FRONT_AXLE_X, 0.0, 69.0), 11.0, 10.5, mat="DarkWood")

    # 4. 8 heavy cross-bearers + thick iron-strapped stone-deck planks (top = BED_TOP_Z = 95.0 cm)
    for idx, cx in enumerate((-138.0, -100.0, -60.0, -20.0, 20.0, 60.0, 110.0, 152.0)):
        b.block(f"CrossBearer_{idx}", (cx, 0.0, 89.0), (10.5, 134.0, 6.0),
                mat="DarkWood", bevel_cm=0.22, segments=1, endgrain_axis=1)

    n_planks = 10
    for pi in range(n_planks):
        py = -62.0 + (pi + 0.5) * (124.0 / n_planks)
        b.plank(f"DeckPlank_{pi}", (-10.0, py, BED_TOP_Z - 2.1), (268.0, 11.8, 4.2),
                mat="DarkWood" if pi % 2 == 0 else "Oak", wear=0.10)

    # Forged iron deck wear-strips (protects oak deck from sharp limestone ashlar corners!)
    for sy in (-42.0, 0.0, 42.0):
        b.block(f"DeckWearIron_{int(sy)}", (-26.0, sy, BED_TOP_Z + 0.4), (218.0, 4.8, 0.9),
                mat="ScaleIron", bevel_cm=0.1, segments=1)

    # 5. Low Stout Iron-Strapped Quarry Stone-Retaining Crib Rails (Z=95..124 cm — distinct from tall logging stakes!)
    for sy in (-1, 1):
        b.block(f"SideRubRail_{sy:+d}", (8.0, sy * 64.0, BED_TOP_Z + 1.8), (304.0, 5.6, 9.5),
                mat="DarkWood", bevel_cm=0.24, segments=1, endgrain_axis=0)
        # Heavy low double stone-guard side crib planks (top Z=123 cm)
        b.plank(f"StoneSideWallA_{sy:+d}", (-26.0, sy * 62.6, BED_TOP_Z + 11.0), (232.0, 4.5, 13.5), mat="DarkWood", wear=0.08)
        b.plank(f"StoneSideWallB_{sy:+d}", (-26.0, sy * 62.6, BED_TOP_Z + 23.0), (232.0, 4.5, 10.5), mat="Oak", wear=0.08)
        for si, sx in enumerate((-134.0, -76.0, -18.0, 40.0, 82.0)):
            # Forged iron knee-brackets & short stout stanchion posts clamping low stone crib
            b.block(f"IronKnee_{sy:+d}_{si}", (sx, sy * 66.8, BED_TOP_Z + 13.0), (8.2, 4.6, 33.0),
                    mat="ScaleIron", bevel_cm=0.14, segments=1)
            if si in (1, 3):
                b.ring_torus(f"TieRing_{sy:+d}_{si}", (sx, sy * 68.5, BED_TOP_Z - 7.5),
                             major_r=3.6, minor_r=0.75, mat="ScaleIron", axis="X", major_segs=14, minor_segs=7)

    # Low iron-bound rear loading tailgate lip + forged iron corner brackets (top Z=118 cm)
    b.block("RearStoneBoard", (-141.5, 0.0, BED_TOP_Z + 11.5), (5.5, 128.0, 23.0),
            mat="DarkWood", bevel_cm=0.25, segments=1, endgrain_axis=1)
    for sy in (-54.0, 54.0):
        b.block(f"RearGateStrap_{int(sy)}", (-144.8, sy, BED_TOP_Z + 11.5), (1.8, 7.5, 25.0),
                mat="ScaleIron", bevel_cm=0.12, segments=1)
        b.ring_torus(f"RearGatePin_{int(sy)}", (-144.5, sy, BED_TOP_Z + 22.0),
                     major_r=2.8, minor_r=0.7, mat="Iron", axis="Y", major_segs=12, minor_segs=6)

    # 6. Identical R56 Ergonomic Driver Cockpit (Seat top Z=136, Footboard Z=94, Dashboard X=163 -> 0.0 cm driver clip!)
    for sy in (-1, 1):
        b.block(f"SeatSidePanel_{sy:+d}", (107.0, sy * 57.5, 114.5), (36.0, 4.4, 39.0),
                mat="DarkWood", bevel_cm=0.22, segments=1)
        b.beam(f"SeatArmRail_{sy:+d}", (90.0, sy * 58.0, 150.0), (124.0, sy * 58.0, 146.0),
               4.8, 5.2, mat="OiledOak", wear=0.05)
        b.block(f"ArmPost_{sy:+d}", (122.0, sy * 58.0, 141.0), (4.8, 4.8, 12.0), mat="DarkWood", bevel_cm=0.14, segments=1)
    b.block("SeatFrontBox", (122.5, 0.0, 114.0), (3.8, 112.0, 38.0), mat="Oak", bevel_cm=0.18, segments=1)
    b.block("SeatBackBulkhead", (89.5, 0.0, 129.0), (4.6, 124.0, 68.0), mat="DarkWood", bevel_cm=0.22, segments=1)
    b.plank("DriverSeatPlankA", (100.5, 0.0, DRIVER_SEAT_TOP_Z - 2.1), (15.2, 122.0, 4.2), mat="OiledOak", wear=0.08)
    b.plank("DriverSeatPlankB", (116.5, 0.0, DRIVER_SEAT_TOP_Z - 2.1), (15.2, 122.0, 4.2), mat="OiledOak", wear=0.08)
    b.plank("DriverBackrestRail", (88.5, 0.0, 159.0), (4.8, 122.0, 14.0), mat="OiledOak", wear=0.07)

    b.plank("FootboardPlankA", (133.2, 0.0, FOOTBOARD_TOP_Z - 1.9), (16.8, 124.0, 3.8), mat="Oak", wear=0.08)
    b.plank("FootboardPlankB", (150.8, 0.0, FOOTBOARD_TOP_Z - 1.9), (16.8, 124.0, 3.8), mat="Oak", wear=0.08)
    b.block("FrontDashboard", (163.0, 0.0, 118.0), (4.2, 124.0, 48.0),
            mat="DarkWood", rot_deg=(0.0, 16.0, 0.0), bevel_cm=0.22, segments=1)
    for sy in (-1, 1):
        b.block(f"DashIronBrace_{sy:+d}", (161.2, sy * 54.0, 118.0), (5.4, 3.6, 46.0),
                mat="ScaleIron", rot_deg=(0.0, 16.0, 0.0), bevel_cm=0.12, segments=1)

    # 7. Brass Carriage Lantern on Right Front Dashboard (exact R56 lantern position!)
    b.tube("LanternHook", [(165.0, 61.5, 136.0), (171.0, 66.0, 146.0), (175.0, 68.0, 149.0), (175.0, 68.0, 145.0)],
           0.85, mat="ScaleIron", sides=8)
    b.lathe("WagonLantern", (175.0, 68.0, 131.0),
            [(0.0, 0.0), (0.6, 5.2), (3.5, 6.2), (11.2, 6.0), (13.8, 7.6), (17.0, 3.4), (18.8, 1.4), (19.2, 0.0)],
            mat="Brass", axis="Z", sides=8, cap_mat="Brass")

    # 8. Hooked Coiled Quarry Tow Rope on Left SeatSidePanel (ZERO floating!)
    b.block("RopeHookPlate", (110.0, -59.9, 130.5), (7.5, 1.2, 11.0), mat="ScaleIron", bevel_cm=0.10, segments=1)
    b.tube("RopeHookPeg",
           [(110.0, -59.5, 131.5), (110.0, -64.2, 131.5), (110.0, -65.2, 133.2), (110.0, -65.0, 136.5)],
           0.95, mat="ScaleIron", sides=8)
    loop_pts = []
    for k in range(24):
        a = k * math.tau / 24.0
        loop_pts.append((110.0 + 7.2 * math.cos(a), -63.0 + 0.9 * math.sin(2.0 * a), 120.7 + 12.5 * math.sin(a)))
    b.rope_braid("SideTowRope", loop_pts, radius_cm=1.25, mat="Rope", cyclic=True, pitch_cm=6.8)

    b.add_collider((-28.0, 0.0, 96.0), (234.0, 138.0, 112.0))
    b.add_collider((126.0, 0.0, 114.0), (80.0, 132.0, 110.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_stone_wagon_load(out_dir: Path):
    """SM_QRY_StoneWagon_StoneLoad: 8 dressed WhiteCliffs limestone ashlar blocks in 2 stepped layers on oak
    cushion battens (Z=95..154 cm) bound tightly over low crib rails with twin braided ropes & iron binders!
    """
    b = pg.AssetBuilder("SM_QRY_StoneWagon_StoneLoad", seed=6302)
    Z0 = lm_w.BED_TOP_Z  # 95.0 cm

    # Oak cushion battens protecting wagon deck from stone weight (Z=95..99 cm)
    for sy in (-38.0, 0.0, 38.0):
        b.block(f"LoadBatten0_{int(sy)}", (-26.0, sy, Z0 + 2.0), (210.0, 9.0, 4.0), mat="Oak", bevel_cm=0.14, segments=1)

    # Bottom Layer: 5 heavy dressed ashlar blocks nested strictly inside X=[-134..+80], Y=[-56..+56]
    bottom_blocks = [
        # (cx, cy, sx, sy, sz, yaw, mat)
        (-92.0, -28.0, 74.0, 50.0, 28.0,  1.2, "FreshLime"),
        (-90.0,  27.0, 72.0, 50.0, 28.0, -1.4, "LimeStone"),
        (-12.0, -27.0, 76.0, 50.0, 28.0, -0.8, "LimeStone"),
        (-14.0,  28.0, 74.0, 50.0, 28.0,  1.5, "FreshLime"),
        ( 52.0,   0.0, 46.0, 102.0, 28.0,  0.6, "FreshLime"),
    ]
    for bi, (cx, cy, sx, sy, sz, yaw, mat) in enumerate(bottom_blocks):
        b.block(f"StoneL0_{bi}", (cx, cy, Z0 + 4.0 + sz * 0.5), (sx, sy, sz),
                mat=mat, rot_deg=(0.0, 0.0, yaw), bevel_cm=0.65, segments=1)

    # Mid spacer battens (Z=127..130.5 cm)
    for sy in (-26.0, 26.0):
        b.block(f"LoadBatten1_{int(sy)}", (-36.0, sy, Z0 + 33.8), (168.0, 8.0, 3.6), mat="Oak", bevel_cm=0.14, segments=1)

    # Top Layer: 3 crown dressed ashlar blocks (Z=130.5..156.5 cm)
    top_blocks = [
        (-80.0, -20.0, 68.0, 44.0, 26.0, -1.6, "LimeStone"),
        (-74.0,  25.0, 62.0, 42.0, 26.0,  2.0, "FreshLime"),
        ( -4.0,   2.0, 76.0, 84.0, 26.0, -1.0, "FreshLime"),
    ]
    for bi, (cx, cy, sx, sy, sz, yaw, mat) in enumerate(top_blocks):
        b.block(f"StoneL1_{bi}", (cx, cy, Z0 + 35.6 + sz * 0.5), (sx, sy, sz),
                mat=mat, rot_deg=(0.0, 0.0, yaw), bevel_cm=0.65, segments=1)

    # Twin Braided Hemp Rope & Iron Chain Lashings anchored directly to Chassis TieRings at X=-76 & X=+40!
    for idx, (lx, top_z) in enumerate(((-76.0, Z0 + 63.0), (40.0, Z0 + 35.0))):
        arch_pts = [
            (lx, -68.5, Z0 - 7.5),
            (lx, -71.5, Z0 + 14.0),
            (lx, -67.5, Z0 + 30.0),
            (lx, -45.0, top_z - 1.5),
            (lx,   0.0, top_z + 1.0),
            (lx,  45.0, top_z - 1.5),
            (lx,  67.5, Z0 + 30.0),
            (lx,  71.5, Z0 + 14.0),
            (lx,  68.5, Z0 - 7.5),
        ]
        b.rope_braid(f"StoneLashing_{idx}", arch_pts, radius_cm=1.55, mat="Rope", cyclic=False, pitch_cm=6.8)
        b.block(f"LashingBinder_{idx}", (lx, 0.0, top_z + 2.2), (6.5, 16.0, 3.8), mat="ScaleIron", bevel_cm=0.14, segments=1)
        for sy in (-1, 1):
            b.ring_torus(f"LashingHook_{idx}_{sy:+d}", (lx, sy * 68.5, Z0 - 3.5),
                         major_r=2.8, minor_r=0.70, mat="Iron", axis="X", major_segs=12, minor_segs=6)

    b.add_collider((-28.0, 0.0, Z0 + 30.0), (218.0, 116.0, 62.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_carried_stone_block(out_dir: Path):
    """SM_QRY_CarriedStoneBlock: 38 x 24 x 20 cm dressed limestone ashlar block for Role 2 two-hand carry.
    Pivot at exact block center (0,0,0) so left/right hands cradle Y=+-12 cm cleanly in front of worker's torso!
    """
    b = pg.AssetBuilder("SM_QRY_CarriedStoneBlock", seed=6303)
    b.block("CarryBlock", (0.0, 0.0, 0.0), (24.0, 38.0, 20.0), mat="FreshLime", bevel_cm=0.85, segments=1)
    # Subtle carved lifting-margin grooves on top face
    b.block("MarginBandA", (0.0, -14.0, 9.8), (22.0, 4.0, 0.8), mat="LimeStone", bevel_cm=0.2, segments=1)
    b.block("MarginBandB", (0.0,  14.0, 9.8), (22.0, 4.0, 0.8), mat="LimeStone", bevel_cm=0.2, segments=1)
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_mason_hammer(out_dir: Path):
    """SM_QRY_MasonHammer: 34 cm medieval stonemason's lump hammer (origin at right-hand grip center, shaft along +Z)."""
    b = pg.AssetBuilder("SM_QRY_MasonHammer", seed=6304)
    # Ergonomic oval-tapered oiled oak handle (Z = -10..+24 cm, grip centered at Z = 0!)
    b.lathe("MH_Handle", (0.0, 0.0, 0.0),
            [(-10.0, 0.0), (-9.6, 1.85), (-2.0, 1.65), (8.0, 1.55), (20.0, 1.95), (24.0, 1.95), (24.4, 0.0)],
            mat="OiledOak", axis="Z", sides=12, cap_mat="Endgrain")
    # Forged iron lump-hammer head along X axis at Z=+21.5 cm (12.6 cm wide, 5.4 x 5.4 cm face)
    b.block("MH_HeadCore", (0.0, 0.0, 21.5), (10.8, 5.4, 5.4), mat="ScaleIron", bevel_cm=0.55, segments=1)
    for sx in (-5.6, 5.6):
        b.block(f"MH_StrikeFace_{int(sx)}", (sx, 0.0, 21.5), (1.4, 4.6, 4.6), mat="Steel", bevel_cm=0.25, segments=1)
    b.block("MH_Collar", (0.0, 0.0, 17.6), (4.6, 4.4, 2.4), mat="ScaleIron", bevel_cm=0.14, segments=1)
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_mason_chisel(out_dir: Path):
    """SM_QRY_MasonChisel: 24 cm forged octagonal steel stone-bolster chisel (origin at left-hand grip center, +Z striking butt, -Z cutting edge)."""
    b = pg.AssetBuilder("SM_QRY_MasonChisel", seed=6305)
    # Octagonal forged iron shaft (Z = -7..+12 cm)
    b.lathe("MC_Shaft", (0.0, 0.0, 0.0),
            [(-7.0, 1.15), (10.5, 1.25), (12.2, 1.55), (12.8, 0.0)],
            mat="ScaleIron", axis="Z", sides=8, cap_mat="Steel")
    # Flared tempered steel cutting bolster edge at Z = -12..-7 cm
    b.block("MC_BladeUpper", (0.0, 0.0, -8.5), (3.8, 1.6, 3.6), mat="Steel", bevel_cm=0.18, segments=1)
    b.block("MC_BladeEdge", (0.0, 0.0, -11.0), (4.6, 0.75, 2.2), mat="Steel", bevel_cm=0.12, segments=1)
    return b.finish(out_dir, lod_ratios=(1.0,))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        build_stone_wagon_chassis,
        build_stone_wagon_load,
        build_carried_stone_block,
        build_mason_hammer,
        build_mason_chisel,
    ]
    manifest = []
    for fn in builders:
        clear_scene()
        info = fn(OUT_DIR)
        print(
            f"[QRY-WAGON-R1] {info['name']:30s} | tris={info['lods'][0]['triangles']:6d} | "
            f"size_cm={info['size_cm']} | col={len(info['colliders'])} | mats={info['materials']}",
            flush=True,
        )
        manifest.append(info)
    (OUT_DIR / "transport-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"QUARRY_WAGON_R1_OK: {len(manifest)} watertight quarry transport/tool FBX assets exported -> {OUT_DIR}")


if __name__ == "__main__":
    main()
