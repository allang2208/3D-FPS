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
    """SM_QRY_StoneWagon_Chassis: zero Z-fighting layered quarry/iron-mine flatbed stone dray matching EVERY R56 datum,
    plus identical extended rear passenger tailboard bench & footrest (X=[-212..-142], Z_seat=97.0, Z_footrest=48.5)!"""
    b = pg.AssetBuilder("SM_QRY_StoneWagon_Chassis", seed=6301)

    REAR_AXLE_X = lm_w.REAR_AXLE_X             # -105.0
    REAR_WHEEL_RADIUS = lm_w.REAR_WHEEL_RADIUS # 52.0
    FRONT_AXLE_X = lm_w.FRONT_AXLE_X           # +105.0
    BED_TOP_Z = lm_w.BED_TOP_Z                 # 95.0
    FOOTBOARD_TOP_Z = lm_w.FOOTBOARD_TOP_Z     # 94.0
    DRIVER_SEAT_TOP_Z = lm_w.DRIVER_SEAT_TOP_Z # 136.0

    # 1. Rear solid oak axle beam (Z=[45.5..58.5]) & RearBolster (Z=[58.6..78.4]) inside RearWheel hubs (Y=+-64.2 cm!)
    b.block("RearAxleBeam", (REAR_AXLE_X, 0.0, REAR_WHEEL_RADIUS), (13.0, 124.0, 13.0),
            mat="DarkWood", bevel_cm=0.45, segments=1, endgrain_axis=1)
    for sy in (-1, 1):
        b.lathe(f"RearSpindle_{sy:+d}", (REAR_AXLE_X, sy * 62.0, REAR_WHEEL_RADIUS),
                [(0.0, 7.0), (sy * 2.0, 7.0), (sy * 2.1, 5.2), (sy * 20.0, 4.4), (sy * 20.6, 0.0)],
                mat="ScaleIron", axis="Y", sides=14, cap_mat="ScaleIron")
        b.block(f"RearAxleClamp_{sy:+d}", (REAR_AXLE_X, sy * 53.0, 62.0),
                (16.6, 5.5, 33.4), mat="ScaleIron", bevel_cm=0.16, segments=1)
    b.block("RearBolster", (REAR_AXLE_X, 0.0, 68.5), (15.4, 124.0, 19.8),
            mat="DarkWood", bevel_cm=0.40, segments=1, endgrain_axis=1)

    # 2. Cut-under Front turntable bolster (narrowed to Y=+-32 cm -> >4 cm wheel clear at +-35 deg steer!)
    b.block("FrontUpperBolster", (FRONT_AXLE_X, 0.0, 70.3), (18.0, 64.0, 16.2),
            mat="DarkWood", bevel_cm=0.40, segments=1, endgrain_axis=1)
    b.ring_torus("FifthWheelRing", (FRONT_AXLE_X, 0.0, 60.4), major_r=24.0, minor_r=1.7,
                 mat="ScaleIron", axis="Z", major_segs=24, minor_segs=8)
    b.lathe("KingpinBolt", (FRONT_AXLE_X, 0.0, 58.0),
            [(-20.0, 2.6), (14.0, 2.6), (16.5, 4.6), (17.5, 0.0)],
            mat="Iron", axis="Z", sides=10, cap_mat="Iron")

    # 3. Extended reinforced cut-under sills (Z=[78.5..86.2] -> +3.62 cm above front wheel 74.88, ZERO CrossBearer overlap!)
    for sy in (-1, 1):
        b.plank(f"MainSill_{sy:+d}", (-14.0, sy * 55.0, 82.35), (348.0, 12.5, 7.7), mat="DarkWood", wear=0.10)
        b.plank(f"InnerStringer_{sy:+d}", (-14.0, sy * 22.0, 82.35), (344.0, 10.0, 7.7), mat="DarkWood", wear=0.08)
        b.beam(f"RearReachBrace_{sy:+d}", (REAR_AXLE_X + 7.7, sy * 50.0, 68.5),
               (-12.0, sy * 5.5, 68.5), 8.2, 8.2, mat="DarkWood")
    b.beam("CenterReachBeam", (REAR_AXLE_X + 7.7, 0.0, 68.5), (FRONT_AXLE_X - 9.0, 0.0, 68.5), 10.5, 10.0, mat="DarkWood")

    # 4. 9 heavy cross-bearers (Z=[86.3..90.7]) + 10 extended deck planks (X=[-188..+124], Y=[-60.6..+60.6], Z=[90.8..95.0])
    for idx, cx in enumerate((-184.0, -144.0, -105.0, -56.0, -6.0, 44.0, 88.0, 126.0, 154.0)):
        b.block(f"CrossBearer_{idx}", (cx, 0.0, 88.5), (10.0, 126.0, 4.4),
                mat="DarkWood", bevel_cm=0.20, segments=1, endgrain_axis=1)

    n_planks = 10
    for pi in range(n_planks):
        py = -60.6 + (pi + 0.5) * (121.2 / n_planks)
        b.plank(f"DeckPlank_{pi}", (-32.0, py, BED_TOP_Z - 2.1), (312.0, 11.55, 4.2),
                mat="DarkWood" if pi % 2 == 0 else "Oak", wear=0.10)

    # Forged iron deck wear-strips cleanly ON TOP of DeckPlank (Z=[95.05..95.85]) inside cargo zone (X=[-138..+80])!
    for sy in (-42.0, 0.0, 42.0):
        b.block(f"DeckWearIron_{int(sy)}", (-29.0, sy, BED_TOP_Z + 0.45), (218.0, 4.8, 0.8),
                mat="ScaleIron", bevel_cm=0.1, segments=1)

    # 5. Perimeter rub-rails (Y=+-61.2..66.4, Z=[90.8..98.0]) + Low Stout Quarry Stone-Retaining Crib Rails (Z>=98.2!)
    for sy in (-1, 1):
        b.block(f"SideRubRail_{sy:+d}", (-14.0, sy * 63.8, 94.4), (348.0, 5.2, 7.2),
                mat="DarkWood", bevel_cm=0.24, segments=1, endgrain_axis=0)
        # Double stone-guard side crib planks strictly ON TOP of SideRubRail & Cargo Zone (X=[-142..+86], ZERO overlap!)
        b.plank(f"StoneSideWallA_{sy:+d}", (-28.0, sy * 63.3, BED_TOP_Z + 10.0), (228.0, 4.2, 13.5), mat="DarkWood", wear=0.08)
        b.plank(f"StoneSideWallB_{sy:+d}", (-28.0, sy * 63.3, BED_TOP_Z + 22.35), (228.0, 4.2, 10.5), mat="Oak", wear=0.08)
        for si, sx in enumerate((-134.0, -76.0, -18.0, 40.0, 82.0)):
            # Forged iron knee-brackets strictly outside SideRubRail (66.4) & StoneSideWall (65.4) -> ZERO Z-fighting!
            b.block(f"IronKnee_{sy:+d}_{si}", (sx, sy * 68.5, BED_TOP_Z + 12.0), (8.2, 4.0, 32.0),
                    mat="ScaleIron", bevel_cm=0.14, segments=1)
        # Tie-down iron rings placed cleanly BETWEEN IronKnees (X = -47, +11) so stone lashings NEVER clip knees!
        for ti, tx in enumerate((-47.0, 11.0)):
            b.ring_torus(f"TieRing_{sy:+d}_{ti}", (tx, sy * 67.6, BED_TOP_Z - 7.5),
                         major_r=3.6, minor_r=0.75, mat="ScaleIron", axis="X", major_segs=14, minor_segs=7)

    # Shared Dedicated Rear Passenger Tailboard Bench, Cargo Divider Backrest & Suspended Rear Footrest (X=[-212..-142])
    lm_w.add_rear_passenger_bench(b, BED_TOP_Z)

    # 6. Zero-Overlap Ergonomic Driver Cockpit (EXACT R56 datums: Seat Z=136, Footboard Z=94, Dashboard X=163!)
    for sy in (-1, 1):
        b.block(f"SeatSidePanel_{sy:+d}", (106.2, sy * 57.5, 113.4), (28.4, 4.4, 36.6),
                mat="DarkWood", bevel_cm=0.22, segments=1)
        b.beam(f"SeatArmRail_{sy:+d}", (90.0, sy * 57.8, 150.0), (124.0, sy * 57.8, 146.0),
               4.8, 5.2, mat="OiledOak", wear=0.05)
        b.block(f"ArmPost_{sy:+d}", (121.0, sy * 57.8, 140.85), (4.6, 4.6, 9.5), mat="DarkWood", bevel_cm=0.14, segments=1)
    b.block("SeatFrontBox", (122.5, 0.0, 113.4), (3.8, 110.0, 36.6), mat="Oak", bevel_cm=0.18, segments=1)
    b.block("SeatBackBulkhead", (89.5, 0.0, 123.45), (4.6, 121.6, 56.7), mat="DarkWood", bevel_cm=0.22, segments=1)
    b.plank("DriverSeatPlankA", (100.0, 0.0, DRIVER_SEAT_TOP_Z - 2.1), (15.4, 121.6, 4.2), mat="OiledOak", wear=0.08)
    b.plank("DriverSeatPlankB", (116.0, 0.0, DRIVER_SEAT_TOP_Z - 2.1), (15.4, 121.6, 4.2), mat="OiledOak", wear=0.08)
    b.plank("DriverBackrestRail", (89.5, 0.0, 159.0), (4.8, 121.6, 14.0), mat="OiledOak", wear=0.07)

    b.plank("FootboardPlankA", (133.2, 0.0, FOOTBOARD_TOP_Z - 1.9), (16.8, 121.2, 3.8), mat="Oak", wear=0.08)
    b.plank("FootboardPlankB", (150.8, 0.0, FOOTBOARD_TOP_Z - 1.9), (16.8, 121.2, 3.8), mat="Oak", wear=0.08)
    b.block("FrontDashboard", (163.0, 0.0, 118.0), (4.2, 121.6, 48.0),
            mat="DarkWood", rot_deg=(0.0, 16.0, 0.0), bevel_cm=0.22, segments=1)
    for sy in (-1, 1):
        b.block(f"DashIronBrace_{sy:+d}", (165.8, sy * 54.0, 117.2), (1.4, 3.8, 46.0),
                mat="ScaleIron", rot_deg=(0.0, 16.0, 0.0), bevel_cm=0.12, segments=1)

    # 7. Brass Carriage Lantern on Right Front Dashboard (exact R56 lantern position!)
    b.tube("LanternHook", [(165.0, 61.5, 136.0), (171.0, 66.0, 146.0), (175.0, 68.0, 149.0), (175.0, 68.0, 145.0)],
           0.85, mat="ScaleIron", sides=8)
    b.lathe("WagonLantern", (175.0, 68.0, 131.0),
            [(0.0, 0.0), (0.6, 5.2), (3.5, 6.2), (11.2, 6.0), (13.8, 7.6), (17.0, 3.4), (18.8, 1.4), (19.2, 0.0)],
            mat="Brass", axis="Z", sides=8, cap_mat="Brass")

    # 8. Hooked Coiled Quarry Tow Rope on Left SeatSidePanel (ZERO floating!)
    b.block("RopeHookPlate", (108.0, -60.3, 124.5), (7.5, 1.2, 11.0), mat="ScaleIron", bevel_cm=0.10, segments=1)
    b.tube("RopeHookPeg",
           [(108.0, -60.0, 125.5), (108.0, -64.4, 125.5), (108.0, -65.4, 127.2), (108.0, -65.2, 130.5)],
           0.95, mat="ScaleIron", sides=8)
    loop_pts = []
    for k in range(24):
        a = k * math.tau / 24.0
        loop_pts.append((108.0 + 7.2 * math.cos(a), -63.2 + 0.9 * math.sin(2.0 * a), 114.7 + 12.5 * math.sin(a)))
    b.rope_braid("SideTowRope", loop_pts, radius_cm=1.25, mat="Rope", cyclic=True, pitch_cm=6.8)

    b.add_collider((-28.0, 0.0, 96.0), (232.0, 138.0, 112.0))
    b.add_collider((126.0, 0.0, 114.0), (80.0, 132.0, 110.0))
    return b.finish(out_dir, lod_ratios=(1.0,))


def build_stone_wagon_load(out_dir: Path):
    """SM_QRY_StoneWagon_StoneLoad: 8 dressed WhiteCliffs limestone ashlar blocks in 2 zero-overlap stepped layers
    cleanly ON TOP of DeckWearIron (Z_batten=[95.90..99.90], X=[-129..+75]) -> ZERO Z-fighting on Quarry & IronMine
    and +12.7 cm clear of RearCargoDivider (-141.7)!
    """
    b = pg.AssetBuilder("SM_QRY_StoneWagon_StoneLoad", seed=6302)
    Z0 = lm_w.BED_TOP_Z  # 95.0 cm

    # Oak cushion battens strictly ON TOP of DeckWearIron (95.85) -> Z=[95.90..99.90] (ZERO deck/wear-iron flicker!)
    for sy in (-38.0, 0.0, 38.0):
        b.block(f"LoadBatten0_{int(sy)}", (-26.0, sy, Z0 + 2.90), (206.0, 9.0, 4.0), mat="Oak", bevel_cm=0.14, segments=1)

    # Bottom Layer: 5 heavy dressed ashlar blocks strictly inside X=[-129..+75], Y=[-55..+55], Z=[99.95..127.95]
    bottom_blocks = [
        # (cx, cy, sx, sy, sz, yaw, mat)
        (-92.0, -28.0, 74.0, 50.0, 28.0,  0.8, "FreshLime"),
        (-90.0,  27.0, 72.0, 50.0, 28.0, -0.9, "LimeStone"),
        (-12.0, -27.0, 76.0, 50.0, 28.0, -0.6, "LimeStone"),
        (-14.0,  28.0, 74.0, 50.0, 28.0,  0.9, "FreshLime"),
        ( 52.0,   0.0, 46.0, 102.0, 28.0, 0.4, "FreshLime"),
    ]
    for bi, (cx, cy, sx, sy, sz, yaw, mat) in enumerate(bottom_blocks):
        b.block(f"StoneL0_{bi}", (cx, cy, Z0 + 4.95 + sz * 0.5), (sx, sy, sz),
                mat=mat, rot_deg=(0.0, 0.0, yaw), bevel_cm=0.65, segments=1)

    # Mid spacer battens strictly ON TOP of StoneL0 (Z=[128.00..131.60])
    for sy in (-26.0, 26.0):
        b.block(f"LoadBatten1_{int(sy)}", (-36.0, sy, Z0 + 34.80), (166.0, 8.0, 3.6), mat="Oak", bevel_cm=0.14, segments=1)

    # Top Layer: 3 crown dressed ashlar blocks strictly ON TOP of LoadBatten1 (Z=[131.65..157.65])
    top_blocks = [
        (-80.0, -21.0, 68.0, 43.0, 26.0, -1.0, "LimeStone"),
        (-74.0,  25.0, 62.0, 42.0, 26.0,  1.2, "FreshLime"),
        ( -4.0,   2.0, 76.0, 84.0, 26.0, -0.7, "FreshLime"),
    ]
    for bi, (cx, cy, sx, sy, sz, yaw, mat) in enumerate(top_blocks):
        b.block(f"StoneL1_{bi}", (cx, cy, Z0 + 36.65 + sz * 0.5), (sx, sy, sz),
                mat=mat, rot_deg=(0.0, 0.0, yaw), bevel_cm=0.65, segments=1)

    # Twin Braided Hemp Rope Lashings anchored BETWEEN IronKnees at X=-47 & X=+11 (Y=+-67.6 -> ZERO IronKnee clip!)
    for idx, (lx, top_z) in enumerate(((-47.0, Z0 + 64.5), (11.0, Z0 + 64.5))):
        arch_pts = [
            (lx, -67.6, Z0 - 7.5),
            (lx, -70.5, Z0 + 14.0),
            (lx, -68.0, Z0 + 30.0),
            (lx, -45.0, top_z - 1.5),
            (lx,   0.0, top_z + 1.0),
            (lx,  45.0, top_z - 1.5),
            (lx,  68.0, Z0 + 30.0),
            (lx,  70.5, Z0 + 14.0),
            (lx,  67.6, Z0 - 7.5),
        ]
        b.rope_braid(f"StoneLashing_{idx}", arch_pts, radius_cm=1.55, mat="Rope", cyclic=False, pitch_cm=6.8)
        b.block(f"LashingBinder_{idx}", (lx, 0.0, top_z + 2.4), (6.5, 16.0, 3.8), mat="ScaleIron", bevel_cm=0.14, segments=1)
        for sy in (-1, 1):
            b.ring_torus(f"LashingHook_{idx}_{sy:+d}", (lx, sy * 67.6, Z0 - 3.5),
                         major_r=2.8, minor_r=0.70, mat="Iron", axis="X", major_segs=12, minor_segs=6)

    b.add_collider((-28.0, 0.0, Z0 + 31.0), (212.0, 116.0, 62.0))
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
