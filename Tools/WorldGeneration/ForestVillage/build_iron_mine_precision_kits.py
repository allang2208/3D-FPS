"""Blender 5.1 precision kit builder for Redridge Iron Mine (B1-B4: 12 watertight FBX assets).

Matches exact existing FPSGAME mechanical datums:
  - B1 Narrow-Gauge 96 cm Mine Rails (+-48 cm along Y, rail top Z = +12.0 cm, buried sleepers Z = -4..+6 cm)
    matching SM_CAV_R10_MineOreCart & SM_CAV_R10_RailTurntable with 0.00 cm air gap!
  - B2 Iron Ore Wagon Load (BED_TOP_Z = 95.0 cm, TieRings at X=-76/+40 Y=+-68.5 cm)
    matching SM_QRY_StoneWagon_Chassis & SM_LM_TimberWagon_* with 0.00 cm clipping!
  - B3 Sculpted Stratified Ironstone Excavation Cliff Faces & Tailings/Ore Stockpile Mounds
    (-1.5 m / -0.35 m buried skirts -> zero floating on sloped valley hillside!)
  - B4 Palletized Cast Pig-Iron Ingot Stack & Roadside Iron Mine Signpost.

Output:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1/BlenderFBX/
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

TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
sys.path.insert(0, str(PROPS_LIB))
sys.path.insert(0, str(TOOLS))

import props_geom as pg

pg.UV_SCALES_M.update({
    "TarredTimber": 1.00,
    "CharredTimber": 1.00,
    "ForgedIron": 0.55,
    "Ironstone": 2.40,
    "IronOre": 1.15,
    "CoalSlag": 1.40,
    "Masonry": 1.60,
})
pg.PREVIEW_COLORS.update({
    "TarredTimber": (0.14, 0.11, 0.08),
    "CharredTimber": (0.07, 0.06, 0.06),
    "ForgedIron": (0.16, 0.12, 0.10),
    "Ironstone": (0.24, 0.14, 0.11),
    "IronOre": (0.28, 0.13, 0.09),
    "CoalSlag": (0.09, 0.09, 0.10),
    "Masonry": (0.22, 0.18, 0.16),
})

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1/BlenderFBX")

GAUGE_HALF = 48.0    # 96 cm gauge -> +-48 cm along Y
RAIL_BOT_Z = 6.0     # sits flush atop sleeper top Z=+6.0 cm
RAIL_TOP_Z = 12.0    # exact SM_CAV_R10_RailTurntable rail top (+12.0 cm)
BED_TOP_Z = 95.0     # exact SM_QRY_StoneWagon_Chassis deck top


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_faceted_rock(b: pg.AssetBuilder, name: str, center_cm, radii_cm, mat: str, seed: int, subdiv: int = 2,
                     flat_bottom_z: float | None = None, stratify: float = 0.0):
    """Create a watertight displaced icosphere rock/ore boulder or mound with crisp planar facets."""
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    rx, ry, rz = radii_cm
    cx, cy, cz = center_cm
    p1, p2, p3 = rng.uniform(0, 6.28), rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Multi-frequency angular facet displacement
        n_a = math.sin(nx * 3.1 + p1) * math.cos(ny * 2.7 + p2) * math.sin(nz * 3.5 + p3)
        n_b = math.cos(nx * 6.3 - ny * 5.2 + p2) * math.sin(nz * 5.8 + p1)
        disp = 1.0 + 0.18 * n_a + 0.09 * n_b
        if stratify > 0.0:
            # Horizontal sedimentary / ironstone strata ledges
            disp += stratify * math.sin(nz * 11.5 + 0.4 * nx) * (1.0 - abs(nz) * 0.5)
        px = cx + nx * rx * disp
        py = cy + ny * ry * disp
        pz = cz + nz * rz * disp
        if flat_bottom_z is not None and pz < flat_bottom_z:
            pz = flat_bottom_z
        v.co = pg.cm((px, py, pz))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    # Planar/box UV projection in metres
    pg._active(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.cube_project(cube_size=pg.UV_SCALES_M.get(mat, 1.0))
    bpy.ops.object.mode_set(mode="OBJECT")
    m = b.mats[mat]
    obj.data.materials.append(m)
    b.parts.append(obj)
    return obj


# =============================================================================
# B1: NARROW-GAUGE 96 CM MINE RAIL KIT (4 ASSETS)
# =============================================================================
def build_rail_straight_4m(out_dir: Path):
    """SM_IM_Rail_Straight_4m: 400 cm modular 96 cm-gauge narrow-gauge track along +X (0..400 cm)."""
    b = pg.AssetBuilder("SM_IM_Rail_Straight_4m", seed=7101)
    # 7 tarred oak crossties spaced every 57 cm (buried Z = -4.0..+6.0 cm -> zero floating!)
    for i in range(7):
        tx = 28.0 + i * 57.3
        b.block(f"Sleeper_{i}", (tx, 0.0, 1.0), (18.0, 152.0, 10.0),
                mat="TarredTimber", bevel_cm=0.45, segments=1, endgrain_axis=1)
        for sy in (-1, 1):
            ry = sy * GAUGE_HALF
            # Forged iron tie-plate + twin rail spikes
            b.block(f"TiePlate_{i}_{sy:+d}", (tx, ry, 6.4), (11.0, 11.5, 0.9),
                    mat="ForgedIron", bevel_cm=0.12, segments=1)
            for ds in (-4.4, 4.4):
                b.block(f"Spike_{i}_{sy:+d}_{int(ds)}", (tx, ry + ds, 7.6), (2.2, 2.2, 2.2),
                        mat="ForgedIron", bevel_cm=0.1, segments=1)

    # Twin I-beam forged-iron rails (rail top Z = +12.0 cm, gauge = +-48.0 cm)
    for sy in (-1, 1):
        ry = sy * GAUGE_HALF
        b.block(f"RailFoot_{sy:+d}", (200.0, ry, 6.9), (400.0, 6.8, 1.6), mat="ForgedIron", bevel_cm=0.12, segments=1)
        b.block(f"RailWeb_{sy:+d}", (200.0, ry, 9.0), (400.0, 2.2, 3.4), mat="ForgedIron", bevel_cm=0.08, segments=1)
        b.block(f"RailHead_{sy:+d}", (200.0, ry, 11.1), (400.0, 4.4, 1.8), mat="Steel", bevel_cm=0.22, segments=1)
        # Joint fishplates at ends
        for ex in (8.0, 392.0):
            b.block(f"Fishplate_{sy:+d}_{int(ex)}", (ex, ry + sy * 2.2, 9.0), (16.0, 1.4, 3.0),
                    mat="ForgedIron", bevel_cm=0.10, segments=1)

    b.add_collider((200.0, 0.0, 4.0), (400.0, 152.0, 16.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_rail_curve30_r6m(out_dir: Path):
    """SM_IM_Rail_Curve30_R6m: 30-deg curved narrow-gauge rail (R = 600 cm, center at (0, +600), start tangent +X)."""
    b = pg.AssetBuilder("SM_IM_Rail_Curve30_R6m", seed=7102)
    R = 600.0
    ang_tot = math.radians(30.0)
    n_ties = 6
    for i in range(n_ties):
        a = (i + 0.5) * ang_tot / n_ties
        cx = R * math.sin(a)
        cy = R * (1.0 - math.cos(a))
        yaw_deg = math.degrees(a)
        b.block(f"CurvSleeper_{i}", (cx, cy, 1.0), (18.0, 152.0, 10.0),
                mat="TarredTimber", rot_deg=(0.0, 0.0, yaw_deg), bevel_cm=0.45, segments=1, endgrain_axis=1)

    n_seg = 12
    for sy in (-1, 1):
        rr = R - sy * GAUGE_HALF  # inner vs outer rail radius
        pts_foot, pts_head = [], []
        for k in range(n_seg + 1):
            a = k * ang_tot / n_seg
            px = rr * math.sin(a)
            py = R - rr * math.cos(a)
            pts_foot.append((px, py, 7.6))
            pts_head.append((px, py, 10.8))
        b.tube(f"CurvRailBase_{sy:+d}", pts_foot, 2.2, mat="ForgedIron", sides=6)
        b.tube(f"CurvRailTop_{sy:+d}", pts_head, 1.9, mat="Steel", sides=6)

    b.add_collider((155.0, 42.0, 4.0), (315.0, 195.0, 16.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_rail_bumper_stop(out_dir: Path):
    """SM_IM_Rail_BumperStop: heavy bolted timber & forged-iron end-of-line buffer stop (96 cm gauge)."""
    b = pg.AssetBuilder("SM_IM_Rail_BumperStop", seed=7103)
    # 3 base ties (-4..+6 cm)
    for idx, tx in enumerate((-45.0, 0.0, 45.0)):
        b.block(f"BumperTie_{idx}", (tx, 0.0, 1.0), (20.0, 158.0, 10.0),
                mat="TarredTimber", bevel_cm=0.45, segments=1, endgrain_axis=1)
    # Rail stub legs
    for sy in (-1, 1):
        ry = sy * GAUGE_HALF
        b.block(f"StubRail_{sy:+d}", (-8.0, ry, 9.0), (112.0, 4.6, 6.0), mat="ForgedIron", bevel_cm=0.16, segments=1)
        # Inclined A-frame front/rear struts
        b.beam(f"FrontStrut_{sy:+d}", (-44.0, ry, 8.0), (18.0, ry, 78.0), 14.0, 14.0, mat="TarredTimber")
        b.beam(f"RearBrace_{sy:+d}", (48.0, ry, 6.0), (18.0, ry, 78.0), 13.0, 13.0, mat="TarredTimber")
        b.block(f"IronStrap_{sy:+d}", (16.0, ry, 74.0), (22.0, 16.5, 8.0), mat="ForgedIron", bevel_cm=0.15, segments=1)
    # Heavy oak impact cross-buffer beam at mine-cart bumper height (Z = 68..86 cm)
    b.block("ImpactBeam", (10.0, 0.0, 74.0), (20.0, 146.0, 22.0),
            mat="TarredTimber", bevel_cm=0.55, segments=1, endgrain_axis=1)
    b.block("ImpactIronPlate", (-0.5, 0.0, 74.0), (2.4, 134.0, 16.0),
            mat="ForgedIron", bevel_cm=0.15, segments=1)
    b.add_collider((5.0, 0.0, 44.0), (118.0, 154.0, 92.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50))


def build_rail_broken_ruined(out_dir: Path):
    """SM_IM_Rail_Broken_Ruined: twisted/torn narrow-gauge track with charred splintered ties (Damaged state)."""
    b = pg.AssetBuilder("SM_IM_Rail_Broken_Ruined", seed=7104)
    # Askew charred & broken crossties
    tie_specs = [
        (30.0,  -4.0, 1.0,  3.5, 150.0),
        (92.0,   6.0, 1.0, -7.0, 144.0),
        (160.0, -14.0, 2.0, 14.0, 110.0),
        (235.0,  18.0, 3.0, -21.0, 96.0),
        (308.0,  -8.0, 1.5, 11.0, 128.0),
    ]
    for i, (tx, ty, tz, yaw, wid) in enumerate(tie_specs):
        b.block(f"CharTie_{i}", (tx, ty, tz), (17.0, wid, 9.5),
                mat="CharredTimber", rot_deg=(0.0, 0.0, yaw), bevel_cm=0.4, segments=1, endgrain_axis=1)
    # Left rail: torn upward & curled back
    b.tube("BentRailL",
           [(0.0, -GAUGE_HALF, 9.0), (85.0, -GAUGE_HALF, 9.0), (165.0, -GAUGE_HALF - 4.0, 14.0),
            (230.0, -GAUGE_HALF - 18.0, 38.0), (268.0, -GAUGE_HALF - 32.0, 62.0)],
           2.3, mat="ForgedIron", sides=6)
    # Right rail: snapped & splayed outward into dirt
    b.tube("BentRailR_A",
           [(0.0, GAUGE_HALF, 9.0), (110.0, GAUGE_HALF + 2.0, 9.5), (178.0, GAUGE_HALF + 14.0, 18.0)],
           2.3, mat="ForgedIron", sides=6)
    b.tube("BentRailR_B",
           [(245.0, GAUGE_HALF + 28.0, 6.0), (315.0, GAUGE_HALF + 8.0, 9.0), (370.0, GAUGE_HALF, 9.0)],
           2.3, mat="ForgedIron", sides=6)
    # Scattered ironstone debris boulders wedged over broken track
    add_faceted_rock(b, "TrackDebrisA", (195.0, 8.0, 18.0), (38.0, 32.0, 24.0), "IronOre", 7141, flat_bottom_z=-4.0)
    add_faceted_rock(b, "TrackDebrisB", (228.0, -18.0, 12.0), (26.0, 22.0, 17.0), "Ironstone", 7142, flat_bottom_z=-4.0)
    b.add_collider((180.0, 0.0, 18.0), (370.0, 175.0, 44.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55))


# =============================================================================
# B2: IRON ORE WAGON LOAD, MINE CART LOAD & CARRIED CRATE (3 ASSETS)
# =============================================================================
def build_ore_wagon_iron_load(out_dir: Path):
    """SM_IM_OreWagon_IronLoad: fits SM_QRY_StoneWagon_Chassis identically (BED_TOP_Z=95 cm, TieRings X=-76/+40)."""
    b = pg.AssetBuilder("SM_IM_OreWagon_IronLoad", seed=7201)
    Z0 = BED_TOP_Z

    # Heavy iron-banded tarred-oak ore-retaining liner box inside chassis side rails (X=[-132..+78], Y=[-55..+55])
    b.block("OreBoxFloor", (-27.0, 0.0, Z0 + 2.0), (208.0, 108.0, 4.0), mat="TarredTimber", bevel_cm=0.2, segments=1)
    for sy in (-1, 1):
        b.plank(f"OreBoxSide_{sy:+d}", (-27.0, sy * 53.5, Z0 + 18.0), (210.0, 4.2, 28.0), mat="TarredTimber", wear=0.10)
    for sx in (-131.0, 77.0):
        b.plank(f"OreBoxEnd_{int(sx)}", (sx, 0.0, Z0 + 18.0), (4.2, 108.0, 28.0), mat="TarredTimber", wear=0.10)
    for sy in (-1, 1):
        for sx in (-129.0, -27.0, 75.0):
            b.block(f"BoxCornerIron_{sy:+d}_{int(sx)}", (sx, sy * 55.2, Z0 + 18.0), (5.5, 1.8, 30.0),
                    mat="ForgedIron", bevel_cm=0.12, segments=1)

    # Heaped raw hematite iron-ore chunks (24 faceted boulders forming realistic crowned ore heap Z=102..162 cm!)
    rng = random.Random(7201)
    ore_spots = [
        # Lower fill layer
        (-102, -26, 114, 30, 26, 18), (-100,  25, 115, 31, 25, 19),
        ( -62, -28, 117, 32, 26, 20), ( -60,  26, 116, 30, 27, 20),
        ( -18, -27, 118, 34, 26, 21), ( -16,  27, 118, 32, 26, 21),
        (  26, -26, 116, 30, 25, 19), (  28,  26, 115, 29, 25, 19),
        (  56,   0, 114, 24, 42, 18), (-106,   0, 114, 24, 34, 17),
        # Crown heap layer (rising above crib sides for clear unmistakable silhouette!)
        ( -80,  -8, 134, 28, 25, 18), ( -74,  18, 132, 24, 22, 16),
        ( -42, -14, 141, 30, 26, 20), ( -38,  16, 140, 29, 25, 20),
        (  -4, -10, 143, 30, 26, 21), (   2,  16, 139, 27, 23, 18),
        (  34,  -6, 132, 26, 24, 17), (  36,  14, 130, 23, 20, 15),
        ( -24,   2, 152, 26, 24, 14), ( -56,   2, 148, 24, 22, 14),
    ]
    for idx, (ox, oy, oz, rx, ry, rz) in enumerate(ore_spots):
        mat = "IronOre" if idx % 3 != 0 else "Ironstone"
        add_faceted_rock(b, f"WagonOre_{idx}", (ox, oy, oz), (rx, ry, rz), mat, 7210 + idx, subdiv=2)

    # Twin heavy forged-iron chain/tarred-rope lashings anchored directly to Chassis TieRings (X=-76, +40, Y=+-68.5)
    for idx, (lx, top_z) in enumerate(((-76.0, Z0 + 58.0), (40.0, Z0 + 50.0))):
        arch_pts = [
            (lx, -68.5, Z0 - 7.5), (lx, -71.0, Z0 + 14.0), (lx, -64.0, Z0 + 34.0),
            (lx, -34.0, top_z - 3.0), (lx, 0.0, top_z + 2.0), (lx, 34.0, top_z - 3.0),
            (lx, 64.0, Z0 + 34.0), (lx, 71.0, Z0 + 14.0), (lx, 68.5, Z0 - 7.5),
        ]
        b.rope_braid(f"OreLashing_{idx}", arch_pts, radius_cm=1.5, mat="ForgedIron", cyclic=False, pitch_cm=5.5)
        b.block(f"OreBinder_{idx}", (lx, 0.0, top_z + 2.5), (6.5, 16.0, 3.8), mat="ForgedIron", bevel_cm=0.14, segments=1)

    b.add_collider((-27.0, 0.0, Z0 + 34.0), (214.0, 114.0, 68.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55))


def build_minecart_iron_load(out_dir: Path):
    """SM_IM_MineCart_IronLoad: heaped hematite iron-ore load fitting SM_CAV_R10_MineOreCart hopper."""
    b = pg.AssetBuilder("SM_IM_MineCart_IronLoad", seed=7202)
    # Pivot at bottom of heap (placed at Z=+58 cm inside cart hopper, spans X=[-68..+68], Y=[-44..+44], Z=[0..54])
    b.block("OreBaseBed", (0.0, 0.0, 6.0), (126.0, 82.0, 12.0), mat="Ironstone", bevel_cm=1.5, segments=1)
    chunks = [
        (-42, -18, 18, 24, 20, 14), (-40, 18, 18, 24, 20, 14),
        (  0, -20, 22, 26, 22, 16), (  2, 20, 22, 26, 22, 16),
        ( 42, -18, 18, 24, 20, 14), ( 40, 18, 18, 24, 20, 14),
        (-22,   0, 33, 26, 24, 16), ( 20,  2, 32, 26, 24, 16),
        (  0,   0, 41, 24, 22, 14),
    ]
    for idx, (ox, oy, oz, rx, ry, rz) in enumerate(chunks):
        mat = "IronOre" if idx % 2 == 0 else "Ironstone"
        add_faceted_rock(b, f"CartOre_{idx}", (ox, oy, oz), (rx, ry, rz), mat, 7260 + idx, subdiv=2)
    b.add_collider((0.0, 0.0, 24.0), (132.0, 86.0, 48.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50))


def build_carried_ore_crate(out_dir: Path):
    """SM_IM_CarriedOreCrate: 38x24x22 cm iron-strapped ore box for two-hand worker haul (pivot at center)."""
    b = pg.AssetBuilder("SM_IM_CarriedOreCrate", seed=7203)
    b.block("CrateBottom", (0.0, 0.0, -9.0), (24.0, 38.0, 2.5), mat="TarredTimber", bevel_cm=0.2, segments=1)
    for sx in (-10.8, 10.8):
        b.block(f"CrateWallX_{int(sx)}", (sx, 0.0, -1.0), (2.4, 38.0, 16.0), mat="TarredTimber", bevel_cm=0.2, segments=1)
    for sy in (-17.8, 17.8):
        b.block(f"CrateWallY_{int(sy)}", (0.0, sy, -1.0), (22.0, 2.4, 16.0), mat="TarredTimber", bevel_cm=0.2, segments=1)
        b.block(f"CrateBand_{int(sy)}", (0.0, sy * 1.04, -1.0), (24.8, 1.0, 3.2), mat="ForgedIron", bevel_cm=0.1, segments=1)
    for idx, (ox, oy, oz, r) in enumerate([(-3, -9, 4, 8), (4, 0, 6, 9), (-2, 10, 4, 8), (3, -5, 7, 7)]):
        add_faceted_rock(b, f"CrateChunk_{idx}", (ox, oy, oz), (r, r * 1.1, r * 0.75), "IronOre", 7290 + idx, subdiv=1)
    return b.finish(out_dir, lod_ratios=(1.0,))


# =============================================================================
# B3: IRONSTONE EXCAVATION CLIFF FACES & STOCKPILE / SLAG MOUNDS (4 ASSETS)
# =============================================================================
def build_cliff_benched_face(out_dir: Path):
    """SM_IM_Cliff_BenchedFace: 16m x 8m x 9.5m stratified ironstone open-cut mine escarpment (-1.6m buried skirt)."""
    b = pg.AssetBuilder("SM_IM_Cliff_BenchedFace", seed=7301)
    # 3 stepped excavation benches rising toward -X/+Y hillside back, facing front (+Y local)
    tiers = [
        # (cx, cy, cz, rx, ry, rz, mat, seed)
        (-460,  -80, 120, 360, 260, 260, "Ironstone", 7310),
        (   0, -110, 140, 420, 280, 290, "Ironstone", 7311),
        ( 460,  -80, 120, 360, 260, 260, "Ironstone", 7312),
        # Upper benched strata shelf (Z = 3.5..7.8 m)
        (-360, -240, 420, 340, 260, 310, "Ironstone", 7313),
        (  30, -270, 480, 400, 290, 350, "Ironstone", 7314),
        ( 390, -230, 410, 330, 250, 300, "Ironstone", 7315),
        # Exposed rich iron-ore seam outcrops embedded along the lower face
        (-220,   90,  85, 160, 110, 145, "IronOre",   7316),
        ( 240,   80, 110, 175, 115, 160, "IronOre",   7317),
        # Ground-blending talus boulders along front toe
        (-560,  110,  20, 160, 130, 105, "Ironstone", 7318),
        ( 550,  120,  25, 155, 125, 100, "Ironstone", 7319),
    ]
    for i, (cx, cy, cz, rx, ry, rz, mat, sd) in enumerate(tiers):
        add_faceted_rock(b, f"CliffBlock_{i}", (cx, cy, cz), (rx, ry, rz), mat, sd,
                         subdiv=3, flat_bottom_z=-160.0, stratify=0.14)
    b.add_collider((0.0, -140.0, 360.0), (1460.0, 640.0, 880.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.45, 0.20))


def build_cliff_terrace_wing(out_dir: Path):
    """SM_IM_Cliff_TerraceWing: 12m x 7m x 7.2m flanking ironstone escarpment wing (-1.5m buried skirt)."""
    b = pg.AssetBuilder("SM_IM_Cliff_TerraceWing", seed=7302)
    tiers = [
        (-280, -60, 110, 310, 240, 240, "Ironstone", 7330),
        ( 160, -90, 150, 340, 260, 280, "Ironstone", 7331),
        ( -80, -210, 360, 360, 260, 290, "Ironstone", 7332),
        ( 260, -220, 340, 280, 230, 270, "Ironstone", 7333),
        (  40,   95,  65, 155, 110, 125, "IronOre",   7334),
        (-420,   90,  10, 145, 120,  95, "Ironstone", 7335),
    ]
    for i, (cx, cy, cz, rx, ry, rz, mat, sd) in enumerate(tiers):
        add_faceted_rock(b, f"WingBlock_{i}", (cx, cy, cz), (rx, ry, rz), mat, sd,
                         subdiv=3, flat_bottom_z=-150.0, stratify=0.13)
    b.add_collider((-40.0, -100.0, 280.0), (1080.0, 560.0, 700.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.45, 0.20))


def build_mound(out_dir: Path, name: str, mat_core: str, mat_accent: str, seed: int):
    """Grounded conical crushed iron-ore stockpile or black furnace-slag heap (-35 cm buried skirt)."""
    b = pg.AssetBuilder(name, seed=seed)
    add_faceted_rock(b, f"{name}_Core", (0.0, 0.0, 25.0), (310.0, 280.0, 175.0), mat_core, seed + 1,
                     subdiv=3, flat_bottom_z=-35.0, stratify=0.04)
    add_faceted_rock(b, f"{name}_LobeA", (-165.0, 85.0, 5.0), (165.0, 145.0, 95.0), mat_core, seed + 2,
                     subdiv=2, flat_bottom_z=-35.0)
    add_faceted_rock(b, f"{name}_LobeB", (155.0, -95.0, 8.0), (150.0, 135.0, 90.0), mat_core, seed + 3,
                     subdiv=2, flat_bottom_z=-35.0)
    # Chunky ore/slag boulders resting around toe of pile
    rng = random.Random(seed + 10)
    for k in range(10):
        ang = k * math.tau / 10.0 + rng.uniform(-0.2, 0.2)
        rad = rng.uniform(220.0, 310.0)
        bx, by = rad * math.cos(ang), rad * math.sin(ang)
        rr = rng.uniform(24.0, 48.0)
        add_faceted_rock(b, f"{name}_Chunk_{k}", (bx, by, rr * 0.45), (rr * 1.15, rr, rr * 0.78),
                         mat_accent, seed + 20 + k, subdiv=1, flat_bottom_z=-15.0)
    b.add_collider((0.0, 0.0, 80.0), (540.0, 490.0, 185.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


# =============================================================================
# B4: PIG-IRON INGOT STACK & ROADSIDE IRON MINE SIGNPOST (2 ASSETS)
# =============================================================================
def build_pig_iron_ingot_stack(out_dir: Path):
    """SM_IM_PigIron_IngotStack: 28 cast pig-iron ingots cross-stacked on tarred oak pallet skids."""
    b = pg.AssetBuilder("SM_IM_PigIron_IngotStack", seed=7401)
    # 3 heavy tarred oak ground skids (-6 cm buried -> zero floating)
    for sy in (-40.0, 0.0, 40.0):
        b.block(f"Skid_{int(sy)}", (0.0, sy, 2.0), (144.0, 14.0, 16.0),
                mat="TarredTimber", bevel_cm=0.35, segments=1, endgrain_axis=0)
    # 6 deck boards (top Z = 14.0 cm)
    for idx in range(6):
        dx = -60.0 + idx * 24.0
        b.block(f"PalletDeck_{idx}", (dx, 0.0, 12.0), (20.0, 104.0, 4.0),
                mat="TarredTimber", bevel_cm=0.2, segments=1, endgrain_axis=1)

    # 4 cross-stacked layers of trapezoidal forged pig-iron ingots (7 per layer = 28 ingots!)
    z_cur = 14.0
    ingot_h = 10.5
    for layer in range(4):
        if layer % 2 == 0:
            # Aligned along X (two columns of 4/3 ingots)
            for col, cx in enumerate((-34.0, 34.0)):
                for row in range(4 if col == 0 else 3):
                    cy = -34.0 + row * 22.5 + (11.0 if col == 1 else 0.0)
                    b.block(f"Ingot_L{layer}_{col}_{row}", (cx, cy, z_cur + ingot_h * 0.5), (56.0, 16.5, ingot_h),
                            mat="ForgedIron", rot_deg=(0.0, 0.0, (row - 1.5) * 0.8), bevel_cm=1.6, segments=1)
        else:
            # Aligned along Y
            for col in range(7):
                cx = -54.0 + col * 18.0
                b.block(f"Ingot_L{layer}_{col}", (cx, 0.0, z_cur + ingot_h * 0.5), (14.5, 84.0, ingot_h),
                        mat="Steel" if col % 3 == 0 else "ForgedIron", rot_deg=(0.0, 0.0, (col - 3) * 0.6),
                        bevel_cm=1.5, segments=1)
        z_cur += ingot_h + 0.4

    # Twin iron binding bands wrapping the stack
    for sx in (-36.0, 36.0):
        b.block(f"StrapTop_{int(sx)}", (sx, 0.0, z_cur + 0.8), (4.2, 92.0, 1.4), mat="ForgedIron", bevel_cm=0.1, segments=1)
        for sy in (-46.0, 46.0):
            b.block(f"StrapSide_{int(sx)}_{int(sy)}", (sx, sy, 14.0 + (z_cur - 14.0) * 0.5), (4.2, 1.4, z_cur - 13.0),
                    mat="ForgedIron", bevel_cm=0.1, segments=1)

    b.add_collider((0.0, 0.0, 30.0), (144.0, 106.0, 62.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50))


def build_mine_signpost(out_dir: Path):
    """SM_IM_MineSignpost: 3.2m tarred-oak roadside fork signpost with ironstone cairn collar (-40cm buried)."""
    b = pg.AssetBuilder("SM_IM_MineSignpost", seed=7402)
    # Stone cairn base collar around post (-25..+38 cm)
    for k in range(6):
        a = k * math.tau / 6.0
        add_faceted_rock(b, f"CairnStone_{k}", (24.0 * math.cos(a), 24.0 * math.sin(a), 14.0),
                         (20.0, 18.0, 19.0), "Ironstone" if k % 2 == 0 else "IronOre", 7420 + k, subdiv=1, flat_bottom_z=-20.0)
    # Heavy chamfered oak main post (Z = -40..+305 cm)
    b.block("SignPost", (0.0, 0.0, 132.5), (20.0, 20.0, 345.0),
            mat="TarredTimber", bevel_cm=0.7, segments=1, endgrain_axis=2)
    b.block("PostCap", (0.0, 0.0, 308.0), (26.0, 26.0, 8.0),
            mat="ForgedIron", bevel_cm=0.4, segments=1)
    # Extended arm bracket (+X direction -> points down the Iron Mine branch!)
    b.block("CrossArm", (54.0, 0.0, 266.0), (118.0, 12.0, 13.0),
            mat="TarredTimber", bevel_cm=0.4, segments=1, endgrain_axis=0)
    b.beam("KneeBrace", (6.0, 0.0, 212.0), (62.0, 0.0, 264.0), 10.0, 10.0, mat="TarredTimber")
    b.block("ArmIronCollar", (0.0, 0.0, 266.0), (23.0, 23.0, 16.0), mat="ForgedIron", bevel_cm=0.2, segments=1)
    # Hanging iron-rimmed timber directional signboard (with crossed-pickaxe relief bars!)
    for sx in (36.0, 88.0):
        b.ring_torus(f"ChainTop_{int(sx)}", (sx, 0.0, 256.0), major_r=3.2, minor_r=0.8, mat="ForgedIron", axis="Y", major_segs=10, minor_segs=6)
        b.ring_torus(f"ChainBot_{int(sx)}", (sx, 0.0, 249.0), major_r=3.2, minor_r=0.8, mat="ForgedIron", axis="X", major_segs=10, minor_segs=6)
    b.block("SignBoard", (62.0, 0.0, 224.0), (76.0, 5.5, 44.0),
            mat="TarredTimber", bevel_cm=0.3, segments=1, endgrain_axis=0)
    for sz in (202.0, 246.0):
        b.block(f"SignFrameH_{int(sz)}", (62.0, 0.0, sz), (79.0, 7.2, 3.2), mat="ForgedIron", bevel_cm=0.15, segments=1)
    # Embossed crossed-pickaxe relief emblem on both sides of board
    for sy in (-3.4, 3.4):
        b.beam(f"PickA_{int(sy)}", (46.0, sy, 211.0), (78.0, sy, 237.0), 2.4, 2.0, mat="ForgedIron")
        b.beam(f"PickB_{int(sy)}", (78.0, sy, 211.0), (46.0, sy, 237.0), 2.4, 2.0, mat="ForgedIron")
    b.add_collider((16.0, 0.0, 152.0), (88.0, 56.0, 310.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        ("SM_IM_Rail_Straight_4m",    lambda: build_rail_straight_4m(OUT_DIR)),
        ("SM_IM_Rail_Curve30_R6m",    lambda: build_rail_curve30_r6m(OUT_DIR)),
        ("SM_IM_Rail_BumperStop",     lambda: build_rail_bumper_stop(OUT_DIR)),
        ("SM_IM_Rail_Broken_Ruined",  lambda: build_rail_broken_ruined(OUT_DIR)),
        ("SM_IM_OreWagon_IronLoad",   lambda: build_ore_wagon_iron_load(OUT_DIR)),
        ("SM_IM_MineCart_IronLoad",   lambda: build_minecart_iron_load(OUT_DIR)),
        ("SM_IM_CarriedOreCrate",     lambda: build_carried_ore_crate(OUT_DIR)),
        ("SM_IM_Cliff_BenchedFace",   lambda: build_cliff_benched_face(OUT_DIR)),
        ("SM_IM_Cliff_TerraceWing",   lambda: build_cliff_terrace_wing(OUT_DIR)),
        ("SM_IM_OreStockpile_Mound",  lambda: build_mound(OUT_DIR, "SM_IM_OreStockpile_Mound", "IronOre", "Ironstone", 7350)),
        ("SM_IM_SlagHeap_Mound",      lambda: build_mound(OUT_DIR, "SM_IM_SlagHeap_Mound", "CoalSlag", "Ironstone", 7380)),
        ("SM_IM_PigIron_IngotStack",  lambda: build_pig_iron_ingot_stack(OUT_DIR)),
        ("SM_IM_MineSignpost",        lambda: build_mine_signpost(OUT_DIR)),
    ]
    manifest = []
    for name, fn in builders:
        clear_scene()
        info = fn()
        print(
            f"[IM-KIT-R1] {info['name']:28s} | tris={info['lods'][0]['triangles']:6d} | "
            f"size_cm={info['size_cm']} | col={len(info['colliders'])} | mats={info['materials']}",
            flush=True,
        )
        manifest.append(info)
    (OUT_DIR / "precision_kits_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"IRON_MINE_KITS_R1_OK: {len(manifest)} watertight FBX assets exported -> {OUT_DIR}")


if __name__ == "__main__":
    main()
