"""Blender 5.1 3A Storytelling Hero Props Builder & Cycles QA Renderer for Hunting Lodge (`HunterLodge-R1`).

Produces 12 watertight, 3-LOD FBX meshes with exact KBoxElem colliders and calibrated 3-channel
vertex weathering ('Col') + renders multi-angle Cycles visual QA contact sheets for ALL 22 assets:
  11. SM_HL_HideTanningFrame_A    (Upright oak hide-stretching frame + thick 3D stretched stag hide + 16 hemp cords)
  12. SM_HL_HideTanningFrame_B    (Angled A-frame pelt drying rack + 2 draped thick pelts + cross-pegs)
  13. SM_HL_HideTanningFrame_Wild (Beast-toppled shattered tanning frame grounded cleanly w/ torn hide)
  14. SM_HL_FleshingBeam          (Slanted peeled-oak scraping beam on mortised A-legs + steel drawknife)
  15. SM_HL_GameHangingGallows    (Heavy timber A-frame dressing gallows + braided hoist rope + pulley + catch trough)
  16. SM_HL_CampfireRing          (18 sculpted soot/moss fieldstones + ash/charcoal mound + iron roasting tripod & spit)
  17. SM_HL_CampfireRing_Wild     (Extinguished scattered cold stone ring + knocked-over iron spit)
  18. SM_HL_ArcheryTarget         (Woven straw-coil target butt on 3-leg oak easel + 4 feathered arrows embedded)
  19. SM_HL_TrophyAntlerMount     (Interior mantel walnut shield + deer skull + 10-point symmetrical stag antlers)
  20. SM_HL_WeaponBowRack         (Interior carved oak rack w/ 2 recurve bows, quiver w/ arrows, boar spear & knife)
  21. SM_HL_HunterMapTable        (165x86x78cm rugged oak hunting map table w/ parchment map, compass & dagger)
  22. SM_HL_LogBench              (190x42x46cm split peeled-oak campfire log bench on notched cross-feet)

Source output: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R1_20261207/PropsFBX/
QA renders   : F:/FPSGAMEData/ArtReviews/HunterLodge/R1_20261207/
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
for p in (TOOLS_HL, PROPS_LIB):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import props_geom as pg
from build_hunter_lodge_arch_r1 import add_stag_antler_emblem
from hunter_lodge_weathering import finish_with_rich_weathering

pg.UV_SCALES_M.update({
    "Footing": 1.25, "Flagstone": 1.35, "Bark": 0.85, "Slate": 0.95,
    "Glass": 0.90, "SootStone": 1.15, "CharredWood": 0.85, "AntiqueBronze": 0.55,
    "Bone": 0.42, "PeltDark": 0.65, "PeltRusset": 0.65, "Straw": 0.72, "Parchment": 0.50,
    "EmberBed": 0.65,
})
pg.PREVIEW_COLORS.update({
    "Footing": (0.21, 0.20, 0.18), "Flagstone": (0.25, 0.24, 0.22), "Stone": (0.28, 0.26, 0.23),
    "Lime": (0.44, 0.39, 0.32), "DarkWood": (0.14, 0.10, 0.065), "Oak": (0.24, 0.17, 0.105),
    "OiledOak": (0.20, 0.135, 0.08), "ScaleIron": (0.09, 0.095, 0.10), "Bark": (0.14, 0.105, 0.07),
    "Slate": (0.15, 0.16, 0.175), "Glass": (0.10, 0.13, 0.16), "SootStone": (0.10, 0.095, 0.09),
    "CharredWood": (0.055, 0.048, 0.042), "AntiqueBronze": (0.26, 0.20, 0.12),
    "Bone": (0.58, 0.52, 0.41), "PeltDark": (0.17, 0.115, 0.075), "PeltRusset": (0.33, 0.175, 0.09),
    "Straw": (0.54, 0.43, 0.21), "Parchment": (0.62, 0.53, 0.38),
    "EmberBed": (0.85, 0.28, 0.06),
})

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R1_20261207")
OUT_DIR = SRC_ROOT / "PropsFBX"
ARCH_DIR = SRC_ROOT / "ArchFBX"
REV_DIR = Path("F:/FPSGAMEData/ArtReviews/HunterLodge/R1_20261207")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


# =============================================================================
# 11. UPRIGHT LACED HIDE-STRETCHING TANNING FRAME (A)
# =============================================================================
def build_tanning_frame_a() -> dict:
    """SM_HL_HideTanningFrame_A: 185x175cm upright timber hide frame with sculpted stretched hide & 16 hemp cords."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_HideTanningFrame_A", seed=202612082, ground_mud_cm=45.0)

    # Angled A-base support legs + upright timber frame (tilted back 10 deg for rustic silhouette)
    w_in = 148.0
    z_bot, z_top = 34.0, 174.0
    for sy in (-1.0, 1.0):
        y = sy * (w_in * 0.5 + 6.0)
        # Main slanted upright rail (-15..+184 cm)
        b.beam(f"FrameUpright_{sy:+.0f}", (-18.0, y, -12.0), (14.0, y, 186.0), 10.5, 10.5, mat="DarkWood", wear=0.3)
        # Rear A-prop strut anchored cleanly to ground
        b.beam(f"RearLeg_{sy:+.0f}", (58.0, y, -10.0), (8.0, y, 148.0), 9.0, 9.0, mat="Oak", wear=0.3)
        # Ground cross-sleeper foot
        b.block(f"FootSkid_{sy:+.0f}", (20.0, y, 3.0), (96.0, 13.0, 9.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        b.rope_braid(f"JointLash_{sy:+.0f}", [
            (2.0, y - 7.5, 144.0), (14.0, y, 150.0), (2.0, y + 7.5, 144.0), (-2.0, y, 139.0)
        ], radius_cm=1.1, mat="Rope", cyclic=True, pitch_cm=5.0)

    # Top & bottom crossbars
    b.beam("FrameBarTop", (11.0, -(w_in * 0.5 + 18.0), z_top), (11.0, (w_in * 0.5 + 18.0), z_top), 9.5, 9.5, mat="Oak", wear=0.3)
    b.beam("FrameBarBot", (-11.0, -(w_in * 0.5 + 18.0), z_bot), (-11.0, (w_in * 0.5 + 18.0), z_bot), 9.5, 9.5, mat="Oak", wear=0.3)

    # Sculpted thick 3D stretched stag/deer hide (high-res 29x29 smooth organic 4-limb silhouette using thick_grid!)
    nu, nv = 29, 29
    grid = []
    for i in range(nu):
        u = (i / (nu - 1)) * 2.0 - 1.0  # -1..+1 along Y
        row = []
        for j in range(nv):
            v = (j / (nv - 1)) * 2.0 - 1.0  # -1..+1 along Z
            # Authentic stag hide silhouette: pronounced 4 corner limb tabs, narrow curved flank waist, neck lobe at top!
            limb_flare = 0.24 * (u * u) * (v * v) - 0.14 * (1.0 - v * v) * (u * u)
            neck_lobe = 0.14 * max(0.0, v - 0.55) * math.exp(-u * u * 5.0)
            scallop = 0.03 * math.sin(u * 9.0) * (v * v) + 0.025 * math.cos(v * 8.0) * (u * u)
            yy = (u * 55.0) * (1.0 + limb_flare + scallop)
            zz = 0.5 * (z_bot + z_top) + (v * 51.0) * (1.0 + 0.15 * u * u + neck_lobe)
            t_z = (zz - z_bot) / (z_top - z_bot)
            x_plane = -11.0 + 22.0 * t_z
            sag = 2.6 * (1.0 - u * u) * (1.0 - v * v) + 1.1 * math.sin(u * 5.0 + v * 3.5) + 0.5 * math.cos(u * 8.5 - v * 6.0)
            row.append((x_plane + sag, yy, zz))
        grid.append(row)
    b.thick_grid("StretchedHide", grid, thick_cm=1.8, mat="PeltRusset", rim_mat="LeatherDark")

    # 16 tensioned hemp lacing cords pulling hide edges taut to perimeter timber frame!
    for ci in range(4):
        frac = -0.78 + ci * (1.56 / 3.0)
        # Left & right vertical laces
        for sy in (-1.0, 1.0):
            zm = 0.5 * (z_bot + z_top) + frac * 50.0
            tz = (zm - z_bot) / (z_top - z_bot)
            xm = -11.0 + 22.0 * tz
            b.rope_braid(f"LaceSide_{sy:+.0f}_{ci}", [
                (xm + 1.0, sy * 54.0, zm), (xm, sy * (w_in * 0.5 + 5.0), zm + 3.0)
            ], radius_cm=0.75, mat="Rope", pitch_cm=4.5)
        # Top & bottom horizontal laces
        ym = frac * 54.0
        b.rope_braid(f"LaceTop_{ci}", [(11.0, ym, z_top - 16.0), (11.0, ym * 1.08, z_top)], radius_cm=0.75, mat="Rope", pitch_cm=4.5)
        b.rope_braid(f"LaceBot_{ci}", [(-11.0, ym, z_bot + 16.0), (-11.0, ym * 1.08, z_bot)], radius_cm=0.75, mat="Rope", pitch_cm=4.5)

    b.add_collider((16.0, 0.0, 92.0), (88.0, 180.0, 184.0))
    return finish_with_rich_weathering(
        b, OUT_DIR, lod_ratios=(1.0, 0.52, 0.25), ground_mud_cm=54.0, ao_radius_m=0.38,
        stain_zones=[((0.0, 0.0, 104.0), (14.0, 48.0, 46.0), 0.42)],  # Cured hide tannin & lashing darkening
    )


# =============================================================================
# 12. ANGLED A-FRAME PELT DRYING RACK (B)
# =============================================================================
def build_tanning_frame_b() -> dict:
    """SM_HL_HideTanningFrame_B: 210x135cm A-frame wooden rack with 2 draped wolf/boar pelts."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_HideTanningFrame_B", seed=202612083, ground_mud_cm=40.0)

    # Twin A-frame ends at Y = ±96 cm (stagger front/back legs by ±0.6 cm + narrower 6.0cm crossbar -> ZERO Z-fight!)
    for sy in (-96.0, 96.0):
        b.beam(f"ALegF_{sy:+.0f}", (-48.0, sy - 0.6, -8.0), (6.0, sy - 0.6, 144.0), 9.0, 9.0, mat="DarkWood", wear=0.3)
        b.beam(f"ALegB_{sy:+.0f}", (48.0, sy + 0.6, -8.0), (-6.0, sy + 0.6, 144.0), 9.0, 9.0, mat="DarkWood", wear=0.3)
        b.beam(f"ACross_{sy:+.0f}", (-36.0, sy, 38.0), (36.0, sy, 38.0), 6.0, 6.8, mat="Oak")
        b.rope_braid(f"ATopTie_{sy:+.0f}", [
            (-8.0, sy - 6.0, 128.0), (8.0, sy, 134.0), (8.0, sy + 6.0, 126.0), (-8.0, sy, 122.0)
        ], radius_cm=1.1, mat="Rope", cyclic=True, pitch_cm=5.0)
    b.beam("RidgePole", (0.0, -118.0, 128.0), (0.0, 118.0, 128.0), 10.0, 10.0, mat="Oak", wear=0.35)
    b.beam("LowPole", (0.0, -104.0, 40.0), (0.0, 104.0, 40.0), 8.0, 8.0, mat="DarkWood", wear=0.3)

    # 2 high-resolution sculpted organic animal pelts hanging over the ridge pole (ZERO stiff rectangular boards!)
    # Sculpted 29x33 grids with natural scalloped shoulder/flank/hind-leg contours, soft gravity pleats & wooden drying pegs!
    for pi, (y_ctr, half_y, mat_p, drop_cm, phase) in enumerate((
        (-45.0, 39.0, "PeltDark", 72.0, 0.4),
        (43.0, 37.0, "PeltRusset", 66.0, 2.3),
    )):
        nu, nv = 29, 33
        grid = []
        for i in range(nu):
            u = (i / (nu - 1)) * 2.0 - 1.0  # along Y (-1..+1)
            row = []
            for j in range(nv):
                s = (j / (nv - 1)) * 2.0 - 1.0  # -1 = front hem .. 0 = over pole .. +1 = back hem
                abs_s = abs(s)
                # Natural animal pelt width silhouette: narrows gently across waist, flares at fore/hind leg tabs near ends!
                leg_flare = 0.22 * math.exp(-((abs_s - 0.84) / 0.24) ** 2) - 0.14 * math.exp(-((abs_s - 0.42) / 0.26) ** 2)
                edge_wave = 0.045 * math.sin(s * 7.5 + phase) * (u * u)
                yy = y_ctr + u * half_y * (0.86 + leg_flare + edge_wave)
                # Organic irregular bottom hem: hind-leg tabs dip lower on outer edges + tail/neck lobe at center!
                hem_profile = 0.88 + 0.18 * (u * u) + 0.08 * math.exp(-u * u * 10.0) + 0.04 * math.sin(u * 6.5 + phase)
                if abs_s < 0.20:
                    ang = (s / 0.20) * (math.pi * 0.5)
                    r_p = 7.4 + 0.45 * math.sin(u * 5.0 + phase)
                    xx = r_p * math.sin(ang)
                    zz = 128.0 + r_p * math.cos(ang)
                else:
                    sgn = 1.0 if s > 0 else -1.0
                    t_d = (abs_s - 0.20) / 0.80
                    # Multi-frequency soft fabric/leather pleats deepening toward the hanging hem!
                    pleat = (
                        3.8 * math.sin(u * 4.2 + phase) * (t_d ** 1.25)
                        + 1.6 * math.cos(u * 9.5 - phase * 0.7) * (t_d ** 1.5)
                        + 1.2 * math.sin(t_d * 5.0 + u * 3.0) * t_d
                    )
                    curl = sgn * 3.2 * max(0.0, t_d - 0.78) / 0.22 * (0.6 + 0.4 * u * u)
                    xx = sgn * (7.4 + t_d * 11.2) + pleat + curl
                    zz = 128.0 - t_d * drop_cm * hem_profile
                row.append((xx, yy, zz))
            grid.append(row)
        b.thick_grid(f"DrapedPelt_{pi}", grid, thick_cm=1.7, mat=mat_p, rim_mat="LeatherDark")
        # Pair of forged iron/oak drying pinch-pegs clamping pelt shoulders onto the ridge pole
        for peg_u in (-0.62, 0.62):
            py_p = y_ctr + peg_u * half_y * 0.82
            b.block(f"PeltPin_{pi}_{peg_u:+.2f}", (0.0, py_p, 137.0), (5.5, 2.8, 8.5), mat="DarkWood", bevel_cm=0.35, segments=1)
    # Drawbore oak tenon pegs on A-frame crossbars (embedded cleanly -> ZERO Z-fight!)
    for sy in (-96.0, 96.0):
        for sx_p in (-34.0, 34.0):
            b.bolt((sx_p, sy + (4.2 if sy > 0 else -5.8), 38.0), axis="Y", radius_cm=1.1, height_cm=1.6, mat="OiledOak")

    b.add_collider((0.0, 0.0, 70.0), (102.0, 224.0, 142.0))
    return finish_with_rich_weathering(
        b, OUT_DIR, lod_ratios=(1.0, 0.52, 0.25), ground_mud_cm=50.0, ao_radius_m=0.38,
        stain_zones=[((0.0, 0.0, 70.0), (24.0, 92.0, 32.0), 0.36)],
    )


# =============================================================================
# 13. TOPPLED WILD TANNING FRAME (GROUNDED DEBRIS)
# =============================================================================
def build_tanning_frame_wild() -> dict:
    """SM_HL_HideTanningFrame_Wild: Beast-clawed shattered tanning frame lying solidly on ground (Z_min=0)."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_HideTanningFrame_Wild", seed=202612084, ground_mud_cm=55.0)
    b.beam("BrokenFrameA", (-80.0, -70.0, 6.0), (84.0, -48.0, 14.0), 10.0, 10.0, mat="DarkWood")
    b.beam("BrokenFrameB", (-74.0, 66.0, 6.0), (76.0, 42.0, 22.0), 10.0, 10.0, mat="DarkWood")
    b.beam("BrokenCrossA", (-58.0, -76.0, 14.0), (-52.0, 74.0, 14.0), 9.0, 9.0, mat="Oak")
    b.beam("BrokenCrossB", (48.0, -56.0, 20.0), (62.0, 56.0, 8.0), 9.0, 9.0, mat="Oak")
    # Crumpled torn hide draped over broken timbers (strictly grounded >= 1.5 cm!)
    nu, nv = 10, 10
    grid = []
    for i in range(nu):
        u = (i / (nu - 1)) * 2.0 - 1.0
        row = []
        for j in range(nv):
            v = (j / (nv - 1)) * 2.0 - 1.0
            xx = u * 54.0 + 4.0 * math.sin(v * 3.0)
            yy = v * 46.0
            zz = 4.5 + 10.5 * math.exp(-((u - 0.1) ** 2 + (v + 0.15) ** 2) * 2.2) + 2.2 * math.sin(u * 5.0) * math.cos(v * 4.0)
            row.append((xx, yy, max(2.0, zz)))
        grid.append(row)
    b.thick_grid("TornHideWild", grid, thick_cm=2.0, mat="PeltDark", rim_mat="LeatherDark")
    b.add_collider((0.0, 0.0, 16.0), (170.0, 150.0, 32.0))
    return finish_with_rich_weathering(b, OUT_DIR, lod_ratios=(1.0, 0.50), ground_mud_cm=58.0, ao_radius_m=0.36)


# =============================================================================
# 14. FLESHING / HIDE-SCRAPING BEAM + DRAWKNIFE
# =============================================================================
def build_fleshing_beam() -> dict:
    """SM_HL_FleshingBeam: 3A sculpted debarked oak hide-scraping beam on mortised A-legs + curved steel fleshing drawknife."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_FleshingBeam", seed=202612085, ground_mud_cm=42.0)
    # Main slanted smooth-barked half-round scraping log (smooth 28-seg contour, slight organic taper!)
    b.tube("FleshingLog", [(-78.0, 0.0, 4.0), (-36.0, 0.0, 27.5), (4.0, 0.0, 51.5), (44.0, 0.0, 75.5), (74.0, 0.0, 94.0)],
           radius_cm=[12.2, 11.6, 11.2, 10.8, 10.2], mat="OiledOak", sides=28)
    # Forged iron collar ring & mortised wooden saddle cradle under upper work end
    b.block("SaddleCollar", (50.0, 0.0, 77.0), (16.0, 26.0, 14.0), mat="DarkWood", rot_deg=(0.0, -31.0, 0.0), bevel_cm=0.6, segments=2)
    b.block("SaddleIronStrap", (50.0, 0.0, 79.0), (5.0, 27.6, 15.6), mat="ScaleIron", rot_deg=(0.0, -31.0, 0.0), bevel_cm=0.18, segments=1)
    # Twin mortised support legs + drawbore pegs + lower stretcher under high end
    for sy in (-1.0, 1.0):
        b.beam(f"BeamLeg_{sy:+.0f}", (50.0, sy * 34.0, -6.0), (50.0, sy * 8.0, 80.0), 8.5, 8.5, mat="DarkWood")
        b.bolt((50.0, sy * 16.0, 68.0), axis="X", radius_cm=1.0, height_cm=1.2, mat="OiledOak")
    b.beam("BeamCross", (50.0, -28.0, 28.0), (50.0, 28.0, 28.0), 7.0, 7.0, mat="Oak")
    # Sculpted curved twin-handled forged-steel fleshing drawknife resting cleanly atop beam @ X=+30, Z=79
    b.tube("KnifeBladeCurve", [
        (33.5, -18.0, 81.2), (34.8, -9.0, 81.6), (35.2, 0.0, 81.8), (34.8, 9.0, 81.6), (33.5, 18.0, 81.2)
    ], radius_cm=[1.2, 1.6, 1.8, 1.6, 1.2], mat="Steel", sides=10)
    for sy in (-1.0, 1.0):
        b.tube(f"KnifeTang_{sy:+.0f}", [(33.5, sy * 18.0, 81.2), (30.0, sy * 21.0, 82.2), (25.5, sy * 22.0, 83.0)],
               radius_cm=[1.0, 0.9, 1.2], mat="ScaleIron", sides=10)
        b.lathe(f"KnifeFerrule_{sy:+.0f}", (24.5, sy * 22.0, 83.2), [(-1.4, 1.35), (1.4, 1.55)],
                mat="AntiqueBronze", axis="X", sides=14)
        b.tube(f"KnifeHandle_{sy:+.0f}", [(23.5, sy * 22.0, 83.2), (18.0, sy * 22.8, 83.8), (12.5, sy * 23.0, 84.0)],
               radius_cm=[1.5, 2.0, 1.55], mat="DarkWood", sides=14)
    b.add_collider((0.0, 0.0, 48.0), (162.0, 76.0, 96.0))
    return finish_with_rich_weathering(
        b, OUT_DIR, lod_ratios=(1.0, 0.50), ground_mud_cm=48.0, ao_radius_m=0.36,
        stain_zones=[((12.0, 0.0, 62.0), (54.0, 16.0, 26.0), 0.72)],   # Dark grease/tannin hide-scraping patina along beam crown!
        wear_zones=[((26.0, 0.0, 74.0), (42.0, 16.0, 22.0), 0.85)],    # Smooth scraped wood sheen under drawknife!
    )


# =============================================================================
# 15. HEAVY TIMBER GAME-HANGING GALLOWS & HOIST
# =============================================================================
def build_game_hanging_gallows() -> dict:
    """SM_HL_GameHangingGallows: 245cm tall A-frame timber dressing hoist + braided rope + gambrel hooks + oak trough."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_GameHangingGallows", seed=202612086, ground_mud_cm=55.0)
    # Twin heavy tripod/A-legs at Y = ±112 cm (stagger F/B legs by ±0.6 cm -> ZERO apex Z-fight!)
    for sy in (-112.0, 112.0):
        b.block(f"GalFootF_{sy:+.0f}", (-54.0, sy, -10.0), (26.0, 26.0, 44.0), mat="Footing", bevel_cm=1.5, segments=1)
        b.block(f"GalFootB_{sy:+.0f}", (54.0, sy, -10.0), (26.0, 26.0, 44.0), mat="Footing", bevel_cm=1.5, segments=1)
        b.beam(f"GalLegF_{sy:+.0f}", (-54.0, sy - 0.6, 0.0), (0.0, sy - 0.6, 250.0), 13.0, 13.0, mat="DarkWood", wear=0.35)
        b.beam(f"GalLegB_{sy:+.0f}", (54.0, sy + 0.6, 0.0), (0.0, sy + 0.6, 250.0), 13.0, 13.0, mat="DarkWood", wear=0.35)
        b.beam(f"GalTie_{sy:+.0f}", (-40.0, sy, 74.0), (40.0, sy, 74.0), 9.0, 9.0, mat="Oak")
    # Heavy horizontal hoist ridge beam (Y in [-136..+136], Z = 236 cm)
    b.beam("GalRidgeBeam", (0.0, -138.0, 236.0), (0.0, 138.0, 236.0), 15.0, 16.0, mat="DarkWood", wear=0.3)
    # Iron pulley wheel & braided hoist rope descending to forged gambrel spreader bar (Z = 152 cm)
    b.block("PulleyStrap", (0.0, 0.0, 224.0), (18.0, 8.0, 28.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
    b.lathe("PulleyWheel", (0.0, 0.0, 214.0), [(-3.0, 11.0), (-1.5, 9.0), (1.5, 9.0), (3.0, 11.0)], mat="ScaleIron", axis="Y", sides=14)
    b.rope_braid("HoistRopeMain", [(0.0, 0.0, 214.0), (0.0, 0.0, 158.0)], radius_cm=1.4, mat="Rope", pitch_cm=6.5)
    b.rope_braid("HoistRopeTie", [(0.0, 0.0, 218.0), (0.0, 108.0, 226.0), (22.0, 112.0, 130.0), (36.0, 112.0, 74.0)],
                 radius_cm=1.3, mat="Rope", pitch_cm=6.5)
    # Curved forged gambrel spreader bar + twin hanging steel hooks (Z = 148 cm) + hanging cured deer pelt bundle!
    b.beam("GambrelBar", (0.0, -46.0, 150.0), (0.0, 46.0, 150.0), 5.5, 5.5, mat="Oak")
    b.ring_torus("GambrelRing", (0.0, 0.0, 156.0), 4.5, 1.0, mat="ScaleIron", axis="X")
    for hy in (-38.0, 38.0):
        b.tube(f"GambrelHook_{hy:+.0f}", [(0.0, hy, 150.0), (0.0, hy, 134.0), (5.0, hy, 128.0), (9.0, hy, 133.0)],
               radius_cm=1.0, mat="Steel", sides=8)
    # Draped freshly-skinned deer pelt hanging organically from the twin gambrel hooks above the catch-trough!
    nu_p, nv_p = 7, 9
    pelt_grid = []
    for i in range(nu_p):
        u = (i / (nu_p - 1)) * 2.0 - 1.0
        row = []
        for j in range(nv_p):
            v = j / (nv_p - 1)  # 0=top at hooks (Z=132), 1=bottom hem (Z=62)
            w_half = 36.0 * (0.94 - 0.16 * math.sin(v * math.pi) + 0.10 * v)
            yy = u * w_half
            zz = 132.0 - v * 68.0 - 4.5 * (1.0 - u * u) * (1.0 - v)
            xx = 4.0 + 5.5 * math.cos(u * 2.2) * math.sin(v * math.pi) + 2.2 * math.sin(v * 6.0)
            row.append((xx, yy, zz))
        pelt_grid.append(row)
    b.thick_grid("HangingGamePelt", pelt_grid, thick_cm=2.2, mat="PeltRusset")
    # Leather lashing thongs looping top corners of pelt onto hooks
    for hy in (-36.0, 36.0):
        b.rope_braid(f"PeltHookLoop_{hy:+.0f}", [(2.0, hy, 134.0), (4.5, hy, 128.0)], radius_cm=0.9, mat="Rope", pitch_cm=4.0)
    # Grounded wooden dressing catch-trough w/ forged iron hoop bands beneath hoist!
    b.block("TroughBase", (0.0, 0.0, 6.2), (66.0, 136.0, 12.4), mat="DarkWood", bevel_cm=0.4, segments=1)
    for sx in (-28.0, 28.0):
        b.block(f"TroughSideX_{sx:+.0f}", (sx, 0.0, 22.0), (6.0, 131.0, 24.0), mat="Oak", bevel_cm=0.35, segments=1)
    for sy in (-62.5, 62.5):
        b.block(f"TroughSideY_{sy:+.0f}", (0.0, sy, 22.0), (50.0, 6.0, 24.0), mat="Oak", bevel_cm=0.35, segments=1)
    for hz_t in (15.0, 29.0):
        b.block(f"TroughIronBand_{hz_t:.0f}", (0.0, 0.0, hz_t), (63.5, 132.5, 2.8), mat="ScaleIron", bevel_cm=0.1, segments=1)

    b.add_collider((0.0, -112.0, 125.0), (118.0, 32.0, 250.0))
    b.add_collider((0.0, 112.0, 125.0), (118.0, 32.0, 250.0))
    b.add_collider((0.0, 0.0, 18.0), (68.0, 138.0, 36.0))
    return finish_with_rich_weathering(
        b, OUT_DIR, lod_ratios=(1.0, 0.52, 0.25), ground_mud_cm=60.0, ao_radius_m=0.45,
        stain_zones=[((0.0, 0.0, 16.0), (34.0, 68.0, 18.0), 0.80)],  # Dark damp dressing grime inside oak catch-trough!
    )


# =============================================================================
# 16 & 17. CENTRAL HUNTER'S CAMPFIRE RING & ROASTING SPIT (RESTORED & WILD)
# =============================================================================
def build_campfire_ring(wild: bool = False) -> dict:
    """SM_HL_CampfireRing / _Wild: 18 sculpted soot/moss fieldstones (R=142cm) + ash/charcoal mound + iron roasting spit."""
    name = "SM_HL_CampfireRing_Wild" if wild else "SM_HL_CampfireRing"
    clear_scene()
    b = pg.AssetBuilder(name, seed=202612087 if not wild else 202612088, ground_mud_cm=32.0)

    # 20 organically varied mossy river-fieldstone boulders forming natural stone ring (ZERO blocky checkerboard, ZERO Z-fight!)
    n_st = 20
    for i in range(n_st):
        ang = (i / n_st) * math.tau + 0.06 * math.sin(i * 2.3)
        rad = 114.0 + (22.0 if (wild and i in (3, 4, 12)) else 0.0) + 7.5 * math.cos(i * 3.1)
        sx = 31.0 + 7.0 * math.sin(i * 1.9)
        sy = 37.0 + 8.0 * math.cos(i * 2.7)
        sz = 28.0 + 9.0 * (0.5 + 0.5 * math.sin(i * 3.7))
        cx, cy = rad * math.cos(ang), rad * math.sin(ang)
        # Cohesive natural fieldstone tones (no alternating dark/bright stripes!) + staggered Z height eliminates coplanar hits
        mat_s = "SootStone" if (i in (2, 7, 13, 18)) else "Stone"
        z_ctr = sz * 0.28 - 4.5 + (i % 3) * 0.9
        b.block(f"HearthStone_{i}", (cx, cy, z_ctr), (sx, sy, sz), mat=mat_s,
                rot_deg=(6.0 * math.sin(i * 2.1), 5.0 * math.cos(i * 1.7), math.degrees(ang) + 12.0 * math.sin(i * 4.0)),
                bevel_cm=6.8, segments=2)

    # Sculpted ash & charcoal mound bed inside stone ring (Z = -4..+14 cm) + recessed glowing ember crown (Restored only!)
    b.lathe("AshMound", (0.0, 0.0, -4.0), [
        (0.0, 108.0), (7.0, 92.0), (13.0, 62.0), (16.5, 28.0), (18.0, 0.0)
    ], mat="CharredWood", axis="Z", sides=18)
    if not wild:
        b.lathe("CampEmberBed", (0.0, 0.0, 12.0), [
            (0.0, 56.0), (3.5, 48.0), (6.5, 26.0), (7.8, 0.0)
        ], mat="EmberBed", axis="Z", sides=16)

    # Crossed charred firewood billets stacked cleanly inside pit
    for li, (ang_d, tilt) in enumerate(((12, 16), (78, 19), (144, 15), (218, 18), (292, 14))):
        ra = math.radians(ang_d)
        r0, r1 = 18.0, 84.0
        z0 = 14.0 if wild else 26.0
        z1 = 4.0 if wild else 8.0
        b.tube(f"FireLog_{li}", [
            (r0 * math.cos(ra), r0 * math.sin(ra), z0),
            (r1 * math.cos(ra), r1 * math.sin(ra), z1),
        ], radius_cm=[6.5, 7.2], mat="CharredWood" if li % 2 == 0 else "Bark", sides=8)

    if not wild:
        # Forged iron roasting spit bipod supports (stagger F/B Y by ±0.5cm -> ZERO ScaleIron Z-fight!)
        for sy in (-104.0, 104.0):
            b.beam(f"SpitForkL_{sy:+.0f}", (-24.0, sy - 0.5, -10.0), (0.0, sy - 0.5, 96.0), 3.6, 3.6, mat="ScaleIron")
            b.beam(f"SpitForkR_{sy:+.0f}", (24.0, sy + 0.5, -10.0), (0.0, sy + 0.5, 96.0), 3.6, 3.6, mat="ScaleIron")
            b.ring_torus(f"SpitCradle_{sy:+.0f}", (0.0, sy, 82.0), 4.2, 1.0, mat="ScaleIron", axis="Y")
        # Horizontal spit rod + hand crank + twin iron holding tines
        b.tube("SpitRod", [(0.0, -124.0, 82.0), (0.0, 134.0, 82.0)], radius_cm=1.6, mat="Steel", sides=8)
        b.tube("SpitCrank", [(0.0, 134.0, 82.0), (0.0, 134.0, 98.0), (0.0, 150.0, 98.0)], radius_cm=1.4, mat="ScaleIron", sides=8)
        for ty in (-26.0, 26.0):
            b.beam(f"SpitTineA_{ty:+.0f}", (0.0, ty, 82.0), (10.0, ty - math.copysign(12.0, ty), 88.0), 1.4, 1.4, mat="Steel")
            b.beam(f"SpitTineB_{ty:+.0f}", (0.0, ty, 82.0), (-10.0, ty - math.copysign(12.0, ty), 76.0), 1.4, 1.4, mat="Steel")
    else:
        # Wild: knocked-over spit rod & tripod leg lying solidly on the ash/ground
        b.tube("SpitRod_Wild", [(-42.0, -88.0, 6.0), (74.0, 94.0, 16.0)], radius_cm=1.6, mat="ScaleIron", sides=8)
        b.beam("SpitFork_Wild", (45.0, 82.0, 6.0), (125.0, 64.0, 12.0), 3.6, 3.6, mat="ScaleIron")

    b.add_collider((0.0, 0.0, 22.0), (246.0, 246.0, 44.0))
    return finish_with_rich_weathering(
        b, OUT_DIR, lod_ratios=(1.0, 0.52, 0.25), ground_mud_cm=38.0, ao_radius_m=0.40,
        soot_zones=[((0.0, 0.0, 18.0), 135.0, 0.85)],
    )


# =============================================================================
# 18. 3A WOVEN STRAW ARCHERY TARGET BUTT ON PEGGED OAK EASEL (OFFICIAL ARROWS IN UE!)
# =============================================================================
def build_archery_target() -> dict:
    """SM_HL_ArcheryTarget: 3A smooth 64-seg coiled straw target butt on pegged oak easel (ZERO crude Blender arrows!).

    Official high-detail `/Game/Weapons/DarkBow20260925/ArmsV2/SM_Bow_WoodArrow` instances are embedded
    directly into the tilted bullseye plane (`tc = (-4, 0, 122)`, normal `(-cos11°, 0, +sin11°)`) in UE!
    """
    clear_scene()
    b = pg.AssetBuilder("SM_HL_ArcheryTarget", seed=202612089, ground_mud_cm=38.0)

    # Sturdy chamfered & pegged 3-legged oak easel stand (target faces -X!)
    b.beam("EaselLegL", (-24.0, -48.0, -8.0), (10.0, -8.0, 188.0), 8.5, 8.5, mat="DarkWood", wear=0.3)
    b.beam("EaselLegR", (-24.0, 48.0, -8.0), (10.0, 8.0, 188.0), 8.5, 8.5, mat="DarkWood", wear=0.3)
    b.beam("EaselLegBack", (74.0, 0.0, -8.0), (12.0, 0.0, 180.0), 8.5, 8.5, mat="DarkWood", wear=0.3)
    # Notched oak support ledge + mortised crossbeam + wooden dowel pegs + forged iron hinge pin & brackets
    b.block("EaselLedge", (-15.0, 0.0, 68.0), (11.0, 108.0, 9.5), mat="Oak", bevel_cm=0.45, segments=2)
    b.block("EaselLedgeLip", (-21.0, 0.0, 71.5), (3.5, 104.0, 4.5), mat="DarkWood", bevel_cm=0.25, segments=1)
    b.block("EaselCross", (2.0, 0.0, 132.0), (8.0, 72.0, 8.0), mat="Oak", bevel_cm=0.35, segments=2)
    for sy_p in (-36.0, 36.0):
        b.bolt((-23.6, sy_p, 68.0), axis="X", radius_cm=1.2, height_cm=1.6, mat="DarkWood")
    b.bolt((10.5, 0.0, 180.0), axis="Y", radius_cm=2.2, height_cm=18.0, mat="ScaleIron")
    b.block("EaselTopCollar", (10.5, 0.0, 180.0), (13.0, 22.0, 11.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
    # Braided hemp limiter rope tethering back easel leg to front cross-ledger (prevents splay!)
    b.rope_braid("EaselBackTether", [
        (-10.0, 0.0, 68.0), (24.0, 0.0, 62.0), (54.0, 0.0, 56.0)
    ], radius_cm=1.1, mat="Rope", pitch_cm=5.0)
    # Ground anchor stone blocks lightly seating front feet
    for sy_f in (-48.0, 48.0):
        b.block(f"EaselFootPeg_{sy_f:+.0f}", (-24.0, sy_f, -2.0), (15.0, 14.0, 14.0), mat="DarkWood", bevel_cm=0.4, segments=1)

    # Smooth 64-segment circular woven straw-coil target butt (R = 54.5 cm, thickness = 26 cm, tilted back 11 deg!)
    tc = (-4.0, 0.0, 122.0)
    ang_r = math.radians(11.0)
    ca, sa = math.cos(ang_r), math.sin(ang_r)
    b.lathe("StrawDrum", tc, [
        (-13.0, 0.0), (-13.0, 49.0), (-11.2, 52.8), (-7.0, 54.6),
        (0.0, 55.0), (7.0, 54.6), (11.2, 52.8), (13.0, 49.0), (13.0, 0.0)
    ], mat="Straw", axis="X", rot_deg=(0.0, -11.0, 0.0), sides=64, cap_mat="Straw")

    # 8 concentric sculpted braided straw-coil relief rings around outer rim & back (64-seg smooth — ZERO faceting!)
    # Offset proud by 13.7 cm (clear of StrawDrum flat end-cap at ±13.0 cm -> ZERO Straw vs Straw Z-fighting!)
    for ci_s, rad_s in enumerate((50.5, 46.2, 41.8, 37.0, 32.0, 26.5, 21.0, 15.0)):
        if rad_s >= 44.5:
            fx = tc[0] - 13.8 * ca
            fz = tc[2] + 13.8 * sa
            b.ring_torus(f"StrawCoilF_{ci_s}", (fx, tc[1], fz), rad_s, 1.35, mat="Straw",
                         axis="X", rot_deg=(0.0, -11.0, 0.0), major_segs=64, minor_segs=10)
        bx = tc[0] + 13.8 * ca
        bz = tc[2] - 13.8 * sa
        b.ring_torus(f"StrawCoilB_{ci_s}", (bx, tc[1], bz), rad_s, 1.45, mat="Straw",
                     axis="X", rot_deg=(0.0, -11.0, 0.0), major_segs=64, minor_segs=10)

    # Heavy stitched dark-leather perimeter binding belt + forged iron buckle & brass perimeter rivets (64-seg!)
    b.lathe("TargetBelt", tc, [
        (-7.5, 54.8), (-6.8, 55.6), (6.8, 55.6), (7.5, 54.8)
    ], mat="LeatherDark", axis="X", rot_deg=(0.0, -11.0, 0.0), sides=64)
    # 4 radial hemp compression cords wrapping over perimeter belt
    for bi_c, ang_c in enumerate((0.0, 45.0, 90.0, 135.0)):
        rc = math.radians(ang_c)
        dy_c, dz_c = math.cos(rc) * 55.8, math.sin(rc) * 55.8
        p0 = (tc[0] - 10.0 * ca - dz_c * sa, tc[1] + dy_c, tc[2] + 10.0 * sa + dz_c * ca)
        p1 = (tc[0] + 10.0 * ca - dz_c * sa, tc[1] + dy_c, tc[2] - 10.0 * sa + dz_c * ca)
        b.rope_braid(f"BeltLash_{bi_c}", [p0, p1], radius_cm=0.75, mat="Rope", pitch_cm=4.5)
    # Forged iron top suspension ring + belt buckle proudly clasping perimeter leather strap (ZERO coplanar side edge!)
    b.block("BeltBuckle", (tc[0] - 56.6 * sa, tc[1], tc[2] + 56.6 * ca), (16.4, 9.5, 3.2),
            mat="ScaleIron", rot_deg=(0.0, -11.0, 0.0), bevel_cm=0.25, segments=1)

    # Flush stretched burlap target face & TRUE HOLLOW ANNULAR 64-seg scoring rings (ZERO overlapping faces!)
    # Placed at dist=14.1 cm (0.8cm clear of StrawDrum end-cap @ 13.0cm -> ZERO Straw/Ring Z-fighting!)
    cx_r = tc[0] - 14.1 * ca
    cz_r = tc[2] + 14.1 * sa
    ring_bands = (
        (33.2, 42.5, "Parchment"),
        (23.7, 33.0, "LeatherDark"),
        (14.2, 23.5, "Parchment"),
        (6.2,  14.0, "PeltRusset"),
        (0.0,   6.0, "Bone"),
    )
    n_seg = 64
    half_thk = 0.45
    for ri, (r_in, r_out, mat_r) in enumerate(ring_bands):
        if r_in <= 0.01:
            b.lathe(f"AimRing_{ri}", (cx_r, tc[1], cz_r),
                    [(-half_thk, 0.0), (-half_thk, r_out), (half_thk, r_out), (half_thk, 0.0)],
                    mat=mat_r, axis="X", rot_deg=(0.0, -11.0, 0.0), sides=n_seg, cap_mat=mat_r)
        else:
            # Explicit watertight hollow annular cylinder mesh tilted -11 deg around Y (ZERO overlapping discs!)
            v_ring = []
            for si in range(n_seg):
                ang = (si / n_seg) * math.tau
                cy_u, cz_u = math.cos(ang), math.sin(ang)
                for lx_r, rad_v in ((-half_thk, r_in), (-half_thk, r_out), (half_thk, r_out), (half_thk, r_in)):
                    ly_r, lz_r = cy_u * rad_v, cz_u * rad_v
                    # Rotate around Y by -11 deg: x' = x*ca - z*sa, z' = x*sa + z*ca
                    wx = cx_r + lx_r * ca - lz_r * sa
                    wy = tc[1] + ly_r
                    wz = cz_r + lx_r * sa + lz_r * ca
                    v_ring.append((wx, wy, wz))
            f_ring = []
            for si in range(n_seg):
                a = si * 4
                c = ((si + 1) % n_seg) * 4
                f_ring.extend([
                    (a + 0, a + 1, c + 1, c + 0),  # front (-X) annular face
                    (a + 1, a + 2, c + 2, c + 1),  # outer cylindrical rim
                    (a + 2, a + 3, c + 3, c + 2),  # back (+X) annular face
                    (a + 3, a + 0, c + 0, c + 3),  # inner cylindrical bore
                ])
            ro = b._new_mesh_obj(f"AimRing_{ri}", v_ring, f_ring, mat_r)
            b._bake_smooth(ro, 35.0)
            b._uv_box(ro, long_axis=1)
    # 8 brass upholstery tacks pinning the burlap target face cleanly to the straw boss (embedded cleanly -> 0 Z-fight!)
    for ti_t in range(8):
        ang_t = (ti_t / 8.0) * math.tau
        ty_t = 39.2 * math.cos(ang_t)
        tz_t = 39.2 * math.sin(ang_t)
        tx_p = tc[0] - 15.1 * ca - tz_t * sa
        tz_p = tc[2] + 15.1 * sa + tz_t * ca
        b.bolt((tx_p, tc[1] + ty_t, tz_p), axis="X", radius_cm=0.85, height_cm=1.5, mat="AntiqueBronze")

    b.add_collider((16.0, 0.0, 92.0), (110.0, 116.0, 188.0))
    return finish_with_rich_weathering(
        b, OUT_DIR, lod_ratios=(1.0, 0.55, 0.28), ground_mud_cm=46.0, ao_radius_m=0.38,
        stain_zones=[((-18.0, 0.0, 122.0), (12.0, 26.0, 26.0), 0.55)],  # Worn arrow-pocked center bullseye patina!
    )


# =============================================================================
# 19. INTERIOR MANTEL TROPHY STAG ANTLER MOUNT
# =============================================================================
def build_trophy_antler_mount() -> dict:
    """SM_HL_TrophyAntlerMount: Wall-mounted beveled walnut shield + sculpted deer skull + 10-point antlers."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_TrophyAntlerMount", seed=202612090, ground_mud_cm=0.0, is_wall_mounted=True)
    add_stag_antler_emblem(b, "InteriorTrophy", (0.0, 0.0, 0.0), facing_x=-1.0, scale=1.12, broken=False)
    b.add_collider((-12.0, 0.0, 18.0), (36.0, 120.0, 92.0))
    return finish_with_rich_weathering(b, OUT_DIR, lod_ratios=(1.0, 0.55, 0.28), ground_mud_cm=0.0, is_wall_mounted=True, ao_radius_m=0.32)


# =============================================================================
# 20. INTERIOR HUNTING WEAPON & BOW RACK (MOUNTS OFFICIAL LONGBOWS & ARROWS IN UE!)
# =============================================================================
def build_weapon_bow_rack() -> dict:
    """SM_HL_WeaponBowRack: 3A carved oak stand + stitched leather quiver + boar spear (official bows & arrows mounted in UE!)."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_WeaponBowRack", seed=202612091, ground_mud_cm=0.0)

    # Sturdy stepped dark-oak plinth base + twin chamfered pillars + iron-strapped rails + drawbore pegs
    b.block("RackBase", (0.0, 0.0, 5.0), (42.0, 144.0, 10.0), mat="DarkWood", bevel_cm=0.5, segments=2)
    b.block("RackBaseTrim", (0.0, 0.0, 10.6), (34.0, 136.0, 2.4), mat="OiledOak", bevel_cm=0.25, segments=1)
    for sy in (-62.0, 62.0):
        b.block(f"RackPost_{sy:+.0f}", (8.0, sy, 94.0), (10.5, 10.5, 178.0), mat="DarkWood", bevel_cm=0.45, segments=2)
        b.block(f"RackPostCap_{sy:+.0f}", (8.0, sy, 184.5), (13.5, 13.5, 4.5), mat="OiledOak", bevel_cm=0.5, segments=1)
        b.block(f"RackFootBrace_{sy:+.0f}", (-6.0, sy, 18.0), (26.0, 9.0, 18.0), mat="DarkWood", bevel_cm=0.35, segments=2)
        b.block(f"RackIronFoot_{sy:+.0f}", (8.0, sy, 18.0), (12.2, 12.2, 4.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
    b.block("RackTopRail", (8.0, 0.0, 174.0), (11.5, 148.0, 10.5), mat="DarkWood", bevel_cm=0.45, segments=2)
    b.block("RackMidRail", (8.0, 0.0, 118.0), (9.5, 130.0, 9.0), mat="Oak", bevel_cm=0.3, segments=1)
    b.block("RackLowRail", (8.0, 0.0, 54.0), (9.5, 130.0, 9.0), mat="Oak", bevel_cm=0.3, segments=1)
    # Forged-iron curved bow cradle pegs (at Z=148 & Z=118 -> official SM_DarkBow_WoodLongbow rests directly on these!)
    for bz in (148.0, 118.0):
        for py in (-30.0, 30.0):
            b.tube(f"BowHook_{bz:.0f}_{py:+.0f}", [
                (6.0, py, bz - 2.0), (-5.0, py, bz - 2.5), (-9.0, py, bz + 2.5)
            ], radius_cm=[1.3, 1.2, 1.0], mat="ScaleIron", sides=10)
            b.bolt((13.8, py, bz - 2.0), axis="X", radius_cm=1.1, height_cm=0.9, mat="AntiqueBronze")

    # Crafted winged boar-hunting spear leaning upright on right side (Y = +44 cm, Z = 10..192 cm)
    b.tube("BoarSpearShaft", [(-8.0, 44.0, 10.0), (-1.0, 44.0, 162.0)], radius_cm=[2.0, 1.85], mat="OiledOak", sides=16)
    b.lathe("BoarSpearSocket", (-1.0, 44.0, 156.0), [(0.0, 2.3), (8.0, 2.2), (10.0, 2.6)], mat="ScaleIron", axis="Z", sides=14)
    b.lathe("BoarSpearHead", (-1.0, 44.0, 164.0), [
        (0.0, 2.2), (5.0, 2.4), (13.0, 5.2), (24.0, 2.6), (34.0, 0.0)
    ], mat="Steel", axis="Z", sides=12)
    b.tube("BoarSpearWings", [(-1.0, 35.0, 166.0), (-1.0, 44.0, 168.0), (-1.0, 53.0, 166.0)], radius_cm=[1.1, 1.4, 1.1], mat="ScaleIron", sides=10)

    # Hand-stitched cylindrical leather floor quiver on left rack deck (Y = -36 cm -> official SM_Bow_WoodArrow sit inside!)
    b.lathe("QuiverBody", (-4.0, -36.0, 11.5), [
        (0.0, 0.0), (0.0, 8.2), (12.0, 8.6), (48.0, 9.4), (56.0, 10.2), (58.0, 10.4), (58.0, 8.8), (50.0, 8.2), (6.0, 7.6), (6.0, 0.0)
    ], mat="LeatherMain", axis="Z", sides=28)
    for qz_b in (22.0, 44.0, 65.0):
        b.lathe(f"QuiverStrap_{qz_b:.0f}", (-4.0, -36.0, qz_b), [(-1.8, 9.8 if qz_b < 50 else 10.7), (1.8, 9.8 if qz_b < 50 else 10.7)],
                mat="LeatherDark", axis="Z", sides=28)
        b.block(f"QuiverBuckle_{qz_b:.0f}", (-14.7, -36.0, qz_b), (1.6, 3.6, 2.8), mat="AntiqueBronze", bevel_cm=0.18, segments=1)

    b.add_collider((0.0, 0.0, 92.0), (46.0, 148.0, 188.0))
    return finish_with_rich_weathering(
        b, OUT_DIR, lod_ratios=(1.0, 0.55, 0.28), ground_mud_cm=0.0, ao_radius_m=0.34,
        wear_zones=[((0.0, 0.0, 132.0), (18.0, 52.0, 26.0), 0.72)],  # Hand-rubbed bow cradle wear!
    )


# =============================================================================
# 21. INTERIOR RUGGED OAK HUNTING MAP TABLE
# =============================================================================
def build_hunter_map_table() -> dict:
    """SM_HL_HunterMapTable: 164x86x78cm heavy plank hunting map table (flat top Z=78cm) w/ unrolled map & dagger."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_HunterMapTable", seed=202612092, ground_mud_cm=0.0)

    # 4 heavy oak slab planks forming table top (Z_top = 78.0 cm!)
    for pi in range(4):
        px = -32.0 + pi * 21.3
        b.plank(f"TblPlank_{pi}", (px, 0.0, 75.5), (20.6, 164.0, 5.0), mat="OiledOak", wear=0.08)
    # Apron frame + forged iron corner brackets + 4 stout chamfered trestle legs + staggered stretcher (ZERO Z-fight!)
    b.block("TblApron", (0.0, 0.0, 68.0), (74.0, 148.0, 11.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    for sx in (-34.0, 34.0):
        for sy in (-70.0, 70.0):
            b.block(f"TblLeg_{sx:+.0f}_{sy:+.0f}", (sx, sy, 36.5), (10.5, 10.5, 73.0), mat="DarkWood", bevel_cm=0.5, segments=2)
            b.block(f"TblCornerIron_{sx:+.0f}_{sy:+.0f}", (sx, sy, 68.0), (12.2, 12.2, 9.0), mat="ScaleIron", bevel_cm=0.15, segments=1)
    for sy in (-70.0, 70.0):
        b.block(f"TblFoot_{sy:+.0f}", (0.0, sy, 12.5), (56.0, 9.0, 7.6), mat="DarkWood", bevel_cm=0.35, segments=1)
    b.block("TblStretcher", (0.0, 0.0, 16.5), (8.6, 130.0, 6.8), mat="DarkWood", bevel_cm=0.35, segments=1)
    # Leather-bound hunting journal + brass clasp resting opposite parchment map (Z_base=78.1, clasp strictly clear!)
    b.block("FieldJournalCover", (12.0, 56.0, 80.2), (24.0, 18.0, 3.8), mat="LeatherDark", rot_deg=(0.0, 0.0, -14.0), bevel_cm=0.45, segments=1)
    b.block("FieldJournalPages", (12.0, 56.0, 80.2), (22.6, 17.0, 2.8), mat="Parchment", rot_deg=(0.0, 0.0, -14.0), bevel_cm=0.1, segments=1)
    b.block("FieldJournalClasp", (23.6, 53.0, 80.2), (2.2, 5.0, 4.6), mat="AntiqueBronze", rot_deg=(0.0, 0.0, -14.0), bevel_cm=0.1, segments=1)

    # Unrolled parchment hunting territory map lifted cleanly +1.1 cm above Z=78.0 tabletop (ZERO Z-fighting!)
    nu, nv = 9, 11
    grid = []
    for i in range(nu):
        u = (i / (nu - 1)) * 2.0 - 1.0
        row = []
        for j in range(nv):
            v = (j / (nv - 1)) * 2.0 - 1.0
            xx = -4.0 + u * 28.0
            yy = -14.0 + v * 44.0
            curl = 3.2 * max(0.0, abs(v) - 0.80) / 0.20
            wave = 0.35 * math.sin(u * 3.0 + v * 2.0)
            row.append((xx, yy, 79.3 + curl + wave))
        grid.append(row)
    b.thick_grid("ParchmentMap", grid, thick_cm=0.6, mat="Parchment")
    # Rolled scroll edge + brass compass + hunting dagger pinning map corner (strictly non-coplanar!)
    b.lathe("MapRoll", (-4.0, -61.5, 82.0), [(-27.0, 2.9), (27.0, 2.9)], mat="Parchment", axis="X", sides=10)
    b.lathe("CompassRing", (18.0, 22.0, 80.1), [(0.0, 5.2), (1.8, 5.2), (2.2, 4.4)], mat="AntiqueBronze", axis="Z", sides=14)
    # Hunting dagger resting cleanly on map corner
    b.block("DaggerBlade", (-19.0, 18.0, 80.5), (2.4, 15.0, 0.8), mat="Steel", rot_deg=(0.0, 0.0, 28.0), bevel_cm=0.05, segments=1)
    b.block("DaggerGuard", (-23.8, 10.6, 81.2), (7.5, 1.8, 1.8), mat="AntiqueBronze", rot_deg=(0.0, 0.0, 28.0), bevel_cm=0.1, segments=1)
    b.block("DaggerHilt", (-29.5, 4.2, 81.4), (2.6, 10.0, 2.2), mat="LeatherDark", rot_deg=(0.0, 0.0, 28.0), bevel_cm=0.3, segments=1)

    b.add_collider((0.0, 0.0, 39.0), (88.0, 166.0, 78.0))
    return finish_with_rich_weathering(
        b, OUT_DIR, lod_ratios=(1.0, 0.52, 0.25), ground_mud_cm=0.0, ao_radius_m=0.36,
        stain_zones=[((0.0, -10.0, 78.0), (36.0, 62.0, 10.0), 0.45)],  # Aged tea/ink/wax patina across tabletop
        wear_zones=[((0.0, 0.0, 78.0), (42.0, 78.0, 12.0), 0.72)],    # Forearm-rubbed oiled oak table rim
    )


# =============================================================================
# 22. OUTDOOR SPLIT-LOG CAMPFIRE BENCH
# =============================================================================
def build_log_bench() -> dict:
    """SM_HL_LogBench: 188x42x46cm split peeled-oak hunter campfire log bench on notched cross-log feet."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_LogBench", seed=202612093, ground_mud_cm=36.0)
    # Half-split oak seat slab (Z_top = 46.0 cm!)
    b.plank("BenchTop", (0.0, 0.0, 41.0), (38.0, 188.0, 10.0), mat="OiledOak", wear=0.22)
    b.block("BenchBarkUnder", (0.0, 0.0, 33.5), (34.0, 184.0, 7.0), mat="Bark", bevel_cm=2.2, segments=2)
    # Twin notched cross-log legs (-6..+36 cm)
    for sy in (-66.0, 66.0):
        b.tube(f"BenchLeg_{sy:+.0f}", [(-22.0, sy, 14.0), (22.0, sy, 14.0)], radius_cm=15.5, mat="Bark", sides=12)
        b.block(f"BenchFootPad_{sy:+.0f}", (0.0, sy, 2.0), (42.0, 28.0, 14.0), mat="DarkWood", bevel_cm=0.6, segments=1)
    b.add_collider((0.0, 0.0, 23.0), (44.0, 190.0, 46.0))
    return finish_with_rich_weathering(b, OUT_DIR, lod_ratios=(1.0, 0.50), ground_mud_cm=42.0, ao_radius_m=0.35)


# =============================================================================
# 23. INTERIOR STONE HEARTH ANDIRONS, STACKED LOGS & RECESSED EMBER BED
# =============================================================================
def build_hearth_log_bed() -> dict:
    """SM_HL_HearthLogBed: Exact-fit firebox grate (W=96 x D=48 cm, Z=0..34 cm) w/ iron andirons, logs & glowing embers."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_HearthLogBed", seed=202612094, ground_mud_cm=0.0)
    # Sculpted ash & ember mound cleanly inside firebox & between andirons (ZERO coplanar Z=0 faces!)
    b.lathe("HearthAshBase", (0.0, 0.0, 0.6), [
        (0.0, 30.0), (3.5, 27.0), (7.5, 19.0), (9.5, 0.0)
    ], mat="CharredWood", axis="Z", sides=14)
    b.lathe("HearthGlowingCoals", (0.0, 0.0, 4.4), [
        (0.0, 24.0), (3.2, 20.0), (6.2, 11.0), (7.4, 0.0)
    ], mat="EmberBed", axis="Z", sides=14)
    # Twin forged-iron fire-dogs (staggered bar/foot/post widths -> ZERO ScaleIron Z-fight!)
    for sy in (-34.0, 34.0):
        b.block(f"AndironBar_{sy:+.0f}", (0.0, sy, 8.8), (38.0, 3.8, 3.8), mat="ScaleIron", bevel_cm=0.2, segments=1)
        b.block(f"AndironFootF_{sy:+.0f}", (-20.0, sy, 4.0), (6.0, 14.0, 8.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
        b.block(f"AndironFootB_{sy:+.0f}", (20.0, sy, 4.0), (6.0, 10.0, 8.0), mat="ScaleIron", bevel_cm=0.25, segments=1)
        b.block(f"AndironPost_{sy:+.0f}", (-20.0, sy, 18.8), (4.6, 4.6, 21.0), mat="ScaleIron", bevel_cm=0.2, segments=1)
        b.lathe(f"AndironFinial_{sy:+.0f}", (-20.0, sy, 29.5), [
            (0.0, 2.2), (2.5, 4.2), (5.5, 4.0), (8.0, 0.0)
        ], mat="AntiqueBronze", axis="Z", sides=10)
    # 4 crisscrossed seasoned & charred split hearth logs resting on the andirons
    for li, (p0, p1, r0, r1, m_l) in enumerate((
        ((-4.0, -44.0, 14.5), (-6.0, 44.0, 15.0), 6.2, 5.8, "CharredWood"),
        ((10.0, -42.0, 15.0), (8.0, 42.0, 14.2), 6.5, 6.0, "Bark"),
        ((-10.0, -34.0, 23.5), (12.0, 30.0, 24.5), 5.4, 5.0, "CharredWood"),
        ((10.0, -30.0, 24.5), (-8.0, 36.0, 23.0), 5.2, 4.8, "Bark"),
    )):
        b.tube(f"HearthLog_{li}", [p0, p1], radius_cm=[r0, r1], mat=m_l, sides=8)
    b.add_collider((0.0, 0.0, 15.0), (50.0, 96.0, 30.0))
    return finish_with_rich_weathering(b, OUT_DIR, lod_ratios=(1.0, 0.55), ground_mud_cm=0.0, soot_zones=[((0.0, 0.0, 12.0), 60.0, 0.85)])


# =============================================================================
# 24. COHESIVE NORMANDY HUNTING CAMP TIMBER LAMP POST (COURTYARD & TRAIL!)
# =============================================================================
def build_timber_lamp_post() -> dict:
    """SM_HL_TimberLampPost: Deep -60cm stone plinth + dark oak post + forged hanger arm + iron lantern cage."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_TimberLampPost", seed=202612095, ground_mud_cm=58.0)
    # Deeply buried mossy ashlar footing (-60..+42 cm -> ZERO floating even on 12 deg road slopes!)
    b.block("LampFootLo", (0.0, 0.0, -18.0), (44.0, 44.0, 84.0), mat="Footing", bevel_cm=2.2, segments=2)
    b.block("LampFootHi", (0.0, 0.0, 34.0), (36.0, 36.0, 20.0), mat="Stone", bevel_cm=1.4, segments=2)
    b.block("LampFootCap", (0.0, 0.0, 46.0), (40.0, 40.0, 6.0), mat="Flagstone", bevel_cm=0.7, segments=1)
    # Chamfered dark-oak main post (+44..+316 cm) + forged iron bands + pitched rain cap
    b.block("LampPost", (0.0, 0.0, 180.0), (17.0, 17.0, 272.0), mat="DarkWood", bevel_cm=0.6, segments=1)
    for bz in (68.0, 250.0, 304.0):
        b.block(f"LampBand_{bz:.0f}", (0.0, 0.0, bz), (19.2, 19.2, 4.6), mat="ScaleIron", bevel_cm=0.15, segments=1)
    b.block("LampPostCap", (0.0, 0.0, 320.0), (24.0, 24.0, 7.5), mat="DarkWood", bevel_cm=1.0, segments=1)
    # Outward timber bracket arm & diagonal knee brace facing +X (forged hook ring @ X=+62, Z=290 cm for SM_Props_Lantern_02A!)
    b.beam("LampArmTop", (0.0, 0.0, 294.0), (68.0, 0.0, 298.0), 9.0, 10.0, mat="DarkWood")
    b.beam("LampArmBrace", (6.0, 0.0, 244.0), (50.0, 0.0, 294.0), 7.5, 7.5, mat="DarkWood")
    b.block("LampArmCap", (68.0, 0.0, 298.0), (4.5, 11.5, 12.5), mat="ScaleIron", bevel_cm=0.2, segments=1)
    b.ring_torus("LampHookRing", (62.0, 0.0, 290.0), 3.6, 0.9, mat="ScaleIron", axis="Y")
    b.add_collider((0.0, 0.0, 160.0), (44.0, 44.0, 320.0))
    return finish_with_rich_weathering(b, OUT_DIR, lod_ratios=(1.0, 0.52, 0.25), ground_mud_cm=64.0, eave_drip_z_cm=318.0, ao_radius_m=0.40)


# =============================================================================
# 25. WEATHERED OAK CHOPPING BLOCK WITH LODGED FORGED WOOD-AXE
# =============================================================================
def build_chopping_block() -> dict:
    """SM_HL_ChoppingBlock: Seasoned bark-clad oak chopping stump (min.z=-14cm) w/ iron axe lodged in top."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_ChoppingBlock", seed=202612096, ground_mud_cm=38.0)
    # Tapered bark-clad stump body (-14..+66 cm) + lighter sawn heartwood endgrain cap (Z=66..68.5 cm)
    b.lathe("StumpBark", (0.0, 0.0, -14.0), [
        (0.0, 38.0), (14.0, 34.5), (36.0, 29.5), (64.0, 28.0), (79.0, 27.5), (79.0, 0.0)
    ], mat="Bark", axis="Z", sides=14)
    b.lathe("StumpTop", (0.0, 0.0, 64.5), [
        (0.0, 26.2), (2.2, 26.2), (2.2, 0.0)
    ], mat="Endgrain", axis="Z", sides=14)
    # 3 flaring roots anchoring stump into earth
    for ri, ra_d in enumerate((25.0, 148.0, 268.0)):
        ra = math.radians(ra_d)
        b.tube(f"StumpRoot_{ri}", [
            (22.0 * math.cos(ra), 22.0 * math.sin(ra), 18.0),
            (46.0 * math.cos(ra), 46.0 * math.sin(ra), -8.0),
        ], radius_cm=[9.5, 5.5], mat="Bark", sides=7)
    # Forged-iron woodcutter's axe buried cleanly into the top of the chopping block (non-coplanar edge -> 0 Z-fight!)
    b.block("AxeBlade", (2.0, -2.0, 73.5), (17.0, 2.6, 12.0), mat="ScaleIron", rot_deg=(0.0, -18.0, 14.0), bevel_cm=0.25, segments=1)
    b.block("AxeEdge", (4.8, -1.3, 66.8), (15.2, 1.4, 3.6), mat="Steel", rot_deg=(0.0, -18.0, 14.0), bevel_cm=0.1, segments=1)
    b.tube("AxeHandle", [
        (-4.0, -3.5, 76.0), (-26.0, -9.0, 96.0), (-48.0, -14.5, 114.0)
    ], radius_cm=[2.2, 2.0, 2.5], mat="OiledOak", sides=8)
    b.add_collider((0.0, 0.0, 36.0), (76.0, 76.0, 74.0))
    return finish_with_rich_weathering(b, OUT_DIR, lod_ratios=(1.0, 0.55), ground_mud_cm=42.0, ao_radius_m=0.35)


# =============================================================================
# 26. SEASONED BARK-ON SPLIT FIREWOOD STACK IN OAK CRADLE
# =============================================================================
def build_firewood_stack() -> dict:
    """SM_HL_FirewoodStack: Dark-oak log rack (138x52x84 cm, min.z=-8cm) filled with weathered bark-on split oak."""
    clear_scene()
    b = pg.AssetBuilder("SM_HL_FirewoodStack", seed=202612097, ground_mud_cm=34.0)
    # Grounded dark-oak cradle runners & end uprights (staggered widths -> ZERO DarkWood vs DarkWood Z-fight!)
    for sx in (-18.0, 18.0):
        b.block(f"RackSkid_{sx:+.0f}", (sx, 0.0, 1.0), (8.6, 136.0, 16.0), mat="DarkWood", bevel_cm=0.35, segments=1)
    for sy in (-62.0, 62.0):
        for sx in (-18.0, 18.0):
            b.block(f"RackStave_{sx:+.0f}_{sy:+.0f}", (sx, sy, 46.0), (7.0, 7.0, 74.0), mat="DarkWood", bevel_cm=0.3, segments=1)
        b.block(f"RackCross_{sy:+.0f}", (0.0, sy, 14.0), (28.0, 5.8, 7.0), mat="DarkWood", bevel_cm=0.25, segments=1)
    # 4 rows of weathered seasoned split firewood billets (Bark cylinder + Endgrain cut ends!)
    rows_spec = [
        (16.0, [-48, -32, -16, 0, 16, 32, 48]),
        (29.5, [-42, -26, -10, 6, 22, 38]),
        (43.0, [-36, -20, -4, 12, 28]),
        (56.0, [-26, -8, 10, 26]),
    ]
    idx_l = 0
    for rz, ys in rows_spec:
        for yy in ys:
            jit_x = 2.5 * math.sin(idx_l * 2.1)
            r_log = 6.2 + 1.1 * math.cos(idx_l * 1.7)
            b.tube(f"SplitLog_{idx_l}", [(-24.0 + jit_x, yy, rz), (24.0 + jit_x, yy, rz)],
                   radius_cm=[r_log, r_log * 0.96], mat="Bark" if idx_l % 3 != 0 else "Oak", sides=7)
            for ex_end in (-24.4 + jit_x, 24.4 + jit_x):
                b.lathe(f"LogEnd_{idx_l}_{ex_end:+.0f}", (ex_end, yy, rz), [
                    (-0.3, 0.0), (-0.3, r_log * 0.86), (0.3, r_log * 0.86), (0.3, 0.0)
                ], mat="Endgrain", axis="X", sides=7)
            idx_l += 1
    b.add_collider((0.0, 0.0, 38.0), (54.0, 138.0, 76.0))
    return finish_with_rich_weathering(b, OUT_DIR, lod_ratios=(1.0, 0.50), ground_mud_cm=38.0, ao_radius_m=0.35)


# =============================================================================
# CYCLES MULTI-ANGLE VISUAL QA SHEET RENDERER (ALL 22 ASSETS!)
# =============================================================================
def render_qa_tiles(items: list[tuple[str, Path]], tile_w: int = 460, tile_h: int = 380) -> Path:
    REV_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = REV_DIR / "_tmp_cycles"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    for idx, (label, fbx_path) in enumerate(items):
        if not fbx_path.exists():
            raise FileNotFoundError(f"Missing FBX for QA render: {fbx_path}")
        clear_scene()
        bpy.ops.import_scene.fbx(filepath=str(fbx_path))
        objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        if not objs:
            continue

        # Assign clean Cycles Principled BSDF from PREVIEW_COLORS so silhouettes, details & proportions pop!
        for o in objs:
            for mat in o.data.materials:
                if not mat:
                    continue
                mat.use_nodes = True
                nt = mat.node_tree
                bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf:
                    rgb = pg.PREVIEW_COLORS.get(mat.name.split(".")[0], (0.4, 0.36, 0.32))
                    bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
                    bsdf.inputs["Roughness"].default_value = 0.65

        # Compute bounding box
        pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
        vmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        vmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        ctr = 0.5 * (vmin + vmax)
        rad = max(0.35, 0.5 * (vmax - vmin).length)

        # Ground reference disc at Z = 0
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=rad * 1.45, depth=0.04, location=(ctr.x, ctr.y, -0.02))
        gnd = bpy.context.active_object
        gmat = bpy.data.materials.new("GroundRef")
        gmat.use_nodes = True
        gmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.14, 0.16, 0.14, 1.0)
        gmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.92
        gnd.data.materials.append(gmat)

        # 3/4 Hero Camera pointing from front-south-west (-X, +Y in Blender -> front-right of asset)
        cam_data = bpy.data.cameras.new("Cam")
        cam_data.lens = 42.0
        cam_obj = bpy.data.objects.new("Cam", cam_data)
        bpy.context.collection.objects.link(cam_obj)
        dist = rad * 2.55
        cam_pos = ctr + Vector((-dist * 0.72, dist * 0.58, dist * 0.38))
        cam_obj.location = cam_pos
        direction = ctr - cam_pos
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.camera = cam_obj

        # Studio 3-point lighting
        world = bpy.data.worlds.new("QAWorld")
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs[0].default_value = (0.12, 0.14, 0.17, 1.0)
        world.node_tree.nodes["Background"].inputs[1].default_value = 0.85
        bpy.context.scene.world = world

        sun_d = bpy.data.lights.new("Sun", "SUN")
        sun_d.energy = 3.2
        sun_o = bpy.data.objects.new("Sun", sun_d)
        sun_o.rotation_euler = (math.radians(48), math.radians(15), math.radians(-135))
        bpy.context.collection.objects.link(sun_o)

        fill_d = bpy.data.lights.new("Fill", "SUN")
        fill_d.energy = 1.1
        fill_o = bpy.data.objects.new("Fill", fill_d)
        fill_o.rotation_euler = (math.radians(65), 0.0, math.radians(45))
        bpy.context.collection.objects.link(fill_o)

        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = 16
        sc.cycles.use_denoising = False
        sc.render.resolution_x = tile_w
        sc.render.resolution_y = tile_h
        sc.render.image_settings.file_format = "PNG"
        tile_fp = tmp_dir / f"{label}.png"
        sc.render.filepath = str(tile_fp)
        bpy.ops.render.render(write_still=True)
        print(f"[QA-TILE] {idx + 1:02d}/{len(items):02d} {label}", flush=True)
    return tmp_dir


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    builders = [
        build_tanning_frame_a,
        build_tanning_frame_b,
        build_tanning_frame_wild,
        build_fleshing_beam,
        build_game_hanging_gallows,
        lambda: build_campfire_ring(wild=False),
        lambda: build_campfire_ring(wild=True),
        build_archery_target,
        build_trophy_antler_mount,
        build_weapon_bow_rack,
        build_hunter_map_table,
        build_log_bench,
        build_hearth_log_bed,
        build_timber_lamp_post,
        build_chopping_block,
        build_firewood_stack,
    ]
    manifest = {}
    for fn in builders:
        info = fn()
        manifest[info["name"]] = info
        print(
            f"[HL-PROP-FBX] {info['name']:28s} | tris={info['lods'][0]['triangles']:6d} | "
            f"open={info['open_edges']} | slots={len(info['materials']):2d} | colliders={len(info['colliders'])}",
            flush=True,
        )
    out_json = SRC_ROOT / "props_manifest_r1.json"
    out_json.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Render Cycles QA Tiles only when --render-tiles is requested (skip during fast UE-D3D12 rebuilds)
    if "--render-tiles" in sys.argv:
        arch_mf = json.loads((SRC_ROOT / "arch_manifest_r1.json").read_text(encoding="utf-8"))
        arch_items = [(k, ARCH_DIR / f"{k}.fbx") for k in arch_mf.keys()]
        prop_items = [(k, OUT_DIR / f"{k}.fbx") for k in manifest.keys()]
        render_qa_tiles(arch_items + prop_items, tile_w=460, tile_h=380)
    print(f"HUNTER_LODGE_PROPS_AND_TILES_R1_OK -> {out_json}", flush=True)


if __name__ == "__main__":
    main()
