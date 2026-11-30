"""Blender 5.1 R4 Comprehensive Repaired Magic Shop Authoring & Zero-Float/Clip Verifier.

Upgrades ALL 20 Repaired meshes + adds SM_MagicShop_WallDecor (framed celestial charts,
rolling library ladder, 2F brass observatory telescope), strictly preserving R3 Ruined meshes
and 10 custom magic books in model-manifest.json.

Fixes & upgrades in R4:
  1. SM_MagicShop_Shell: Split gable king/braces around circular attic rose medallion (0 clip);
     align corner stone quoins to 1F/2F bands (0 Z-fight with horizontal timber belt);
     shift interior pilasters to avoid clipping StaffRacks & 2F Credenza.
  2. SM_MagicShop_Floors: Add dark-walnut ceiling sheathing & brass coffer trim beneath 2F slab
     (fixes upside-down herringbone on 1F ceiling!); exact 0..1 planar UVs on ornate 1F Entry Runner,
     Apprentice Clerk Mat behind counter, 2F Sapphire Persian Carpet, and 2F Celestial Astrolabe Carpet;
     narrow 1F Runner (Y=96..536) for 100% double-door swing clearance.
  3. SM_MagicShop_Roof: Align exposed oak scissor truss ties to Y=(255, 480, 680, 820) so BOTH
     2F Chandeliers bolt flush into solid truss tie beams (0 floating!).
  4. SM_MagicShop_Stair: Extend all 18 brass balusters to exact sloped handrail core (fixes 2.8 cm gap!).
  5. SM_MagicShop_DoorLeaf_L/R: Lift bottom rail to Z=1.2 cm for rug/threshold sweep clearance.
  6. SM_MagicShop_Joinery: Align exterior stone trim/sills to RuinStoneGray (matching Shell quoins).
  7. Luxury Furniture Precision:
     - Counter lowered to ergonomic 96 cm height + multi-shard crystal clusters + clerk balance scale/ledger.
     - StaffRack raised to 218 cm interior clearance (clears tallest elemental crowns + tail charms!).
     - ExecDesk: planar-UV gold-tooled green leather blotter + antique brass desk lamp + inkstand/scrolls.
     - ArchmageChair / GuestChair / Chaise: brass upholstery nailheads, curved crests, brass ferrules.
     - Astrolabe: degree tick studs, 4 compass cardinal finials, ringed outer brass planet.
     - Bookcase: cove corbel brackets, brass shelf nameplate plaques.
  8. NEW SM_MagicShop_WallDecor: 4 gilded framed celestial charts, 1F rolling library ladder,
     2F brass observatory telescope on walnut tripod aimed out E2N window.
  9. Automated FULL-ASSEMBLY 3D connectivity graph verifier (floating=0 across all 20 repaired meshes
     at exact UE placement!) + NPC station & corridor clearance checker + 6-view EEVEE inspection renders!
"""
import json
import math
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
    W_OUT, W_IN, Y_FRONT, Y_IN0, Y_BACK, Y_IN1, Z_1F, Z_2F, SLAB_T, Z_EAVE, Z_RIDGE,
    BOOKCASE_SHELF_TOPS, STAFF_RACK_PAD_Z, STAFF_RACK_SLOT_XS,
    OCTAGON_STAND_PAD_Z, OCTAGON_STAND_RADIUS, INTERACTIVE_WINDOWS,
    clear_scene, add_box, add_wall_with_openings, add_gable_prism, add_sloped_slab,
    add_cylinder_disc_planar_uv, add_poly_sphere, setup_render, aim_camera,
)

EXTRA_UV_R4 = {
    "HerringboneWalnut": 2.10,
    "RuinStoneWall": 1.45,
    "RuinStoneGray": 1.35,
    "RuinStonePieces": 1.30,
    "RuinMortar": 1.35,
    "ChapelLimewash": 1.40,
    "CarpetRunner": 2.40,
    "CarpetSapphire": 3.20,
    "RuinStarChart": 1.10,
}
EXTRA_PREV_R4 = {
    "RuinStoneWall": (0.48, 0.43, 0.36),
    "RuinStoneGray": (0.40, 0.39, 0.37),
    "RuinStonePieces": (0.45, 0.40, 0.34),
    "RuinMortar": (0.58, 0.54, 0.46),
    "ChapelLimewash": (0.72, 0.68, 0.60),
    "CarpetRunner": (0.42, 0.10, 0.13),
    "CarpetSapphire": (0.10, 0.16, 0.32),
    "RuinStarChart": (0.68, 0.59, 0.45),
}
props_geom.UV_SCALES_M.update(EXTRA_UV_R4)
props_geom.PREVIEW_COLORS.update(EXTRA_PREV_R4)

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop")
EXCHANGE_DIR = OUT_ROOT / "Exchange"
REVIEW_R4 = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageMagicShop\R4")
UI_ICON_PATH = PROJECT / "Content/UI/VillageConstruction/magic_shop.png"
REVIEW_R4.mkdir(parents=True, exist_ok=True)


def add_planar_uv_quad_box(b: AssetBuilder, label, center, size, mat, rot_deg=(0.0, 0.0, 0.0)):
    """Flat box with exact 0..1 planar UVs on its largest face (rug, blotter, framed star chart)."""
    obj = b.block(label, center, size, mat=mat, rot_deg=rot_deg, bevel_cm=min(0.18, min(size) * 0.2), segments=1)
    data = obj.data
    uv_layer = data.uv_layers.active or data.uv_layers.new(name="UV0")
    xs = [v.co.x for v in data.vertices]
    ys = [v.co.y for v in data.vertices]
    zs = [v.co.z for v in data.vertices]
    dx, dy, dz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
    x0, y0, z0 = min(xs), min(ys), min(zs)
    for poly in data.polygons:
        for li in poly.loop_indices:
            co = data.vertices[data.loops[li].vertex_index].co
            if dz <= dx and dz <= dy:  # horizontal rug / blotter
                u = (co.x - x0) / max(dx, 1e-5)
                v = (co.y - y0) / max(dy, 1e-5)
            elif dy <= dx and dy <= dz:  # wall facing Y
                u = (co.x - x0) / max(dx, 1e-5)
                v = (co.z - z0) / max(dz, 1e-5)
            else:  # wall facing X
                u = (co.y - y0) / max(dy, 1e-5)
                v = (co.z - z0) / max(dz, 1e-5)
            uv_layer.data[li].uv = (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))
    return obj


# ==============================================================================
# 1. REPAIRED ARCHITECTURE (R4 ZERO-CLIP / ZERO-FLOAT UPGRADE)
# ==============================================================================

def build_repaired_shell_r4(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_Shell", seed=9401, ground_mud_cm=38.0)

    # R6 FIX: Buried stone footing stops strictly at Z = -14.2 (under Floor1F_Main/Threshold Z=-14..0 -> ZERO Z-fighting!)
    add_box(b, "Footing_N", -W_OUT - 8, W_OUT + 8, -8, Y_IN0 + 4, -95, -14.2, "ChapelFooting", bevel=0.5)
    add_box(b, "Footing_S", -W_OUT - 8, W_OUT + 8, Y_IN1 - 4, Y_BACK + 8, -95, -14.2, "ChapelFooting", bevel=0.5)
    add_box(b, "Footing_W", -W_OUT - 8, -W_IN + 4, Y_IN0, Y_IN1, -95, -14.2, "ChapelFooting", bevel=0.5)
    add_box(b, "Footing_E",  W_IN - 4,  W_OUT + 8, Y_IN0, Y_IN1, -95, -14.2, "ChapelFooting", bevel=0.5)

    # R6 FIX: Lower exterior Normandy stone dado strictly exterior (zero bleed into Wall) & stops cleanly at Z=72 below BaySillExt/DadoCap!
    # Cutout (-103, 103) completely clears DoorTrim (-103..-91, 91..103) & Threshold!
    add_wall_with_openings(b, "Dado_N", "Y", -3.4, 0.0, -W_OUT - 3.4, W_OUT + 3.4, -14.0, 72.0, [(-103, 103, -15, 80)], "RuinStoneWall")
    add_box(b, "Dado_S", -W_OUT - 3.4, W_OUT + 3.4, Y_BACK, Y_BACK + 3.4, -14.0, 72.0, "RuinStoneWall")
    add_box(b, "Dado_W", -W_OUT - 3.4, -W_OUT, 0.0, Y_BACK, -14.0, 72.0, "RuinStoneWall")
    add_box(b, "Dado_E",  W_OUT,  W_OUT + 3.4, 0.0, Y_BACK, -14.0, 72.0, "RuinStoneWall")
    # Dressed cut-stone drip cap (Z = 72..77) cleanly split around DoorTrim & BOTH Storefront BaySillExt (-366..-164, 164..366) -> ZERO Z-fight!
    add_wall_with_openings(
        b, "DadoCap_N", "Y", -4.8, 0.0, -W_OUT - 4.8, W_OUT + 4.8, 72.0, 77.0,
        [(-103, 103, 70, 80), (-366, -164, 70, 80), (164, 366, 70, 80)],
        "RuinStoneGray", bevel=0.4,
    )
    add_box(b, "DadoCap_S", -W_OUT - 4.8, W_OUT + 4.8, Y_BACK, Y_BACK + 4.8, 72.0, 77.0, "RuinStoneGray", bevel=0.4)
    add_box(b, "DadoCap_W", -W_OUT - 4.8, -W_OUT, 0.0, Y_BACK, 72.0, 77.0, "RuinStoneGray", bevel=0.4)
    add_box(b, "DadoCap_E",  W_OUT,  W_OUT + 4.8, 0.0, Y_BACK, 72.0, 77.0, "RuinStoneGray", bevel=0.4)

    # R6 FIX (VillageBakery convention): Rough masonry openings surround the OUTSIDE of ALL jambs/sills/heads!
    # Plaster soffit NEVER shares a plane with oak jambs or stone sills -> ZERO window/doorway Z-fighting!
    north_openings = [
        (-91, 91, 0, 306),              # Doorway (-91..91, Z=0..256) + Transom (Z=256..306)
        (-366, -164, 72, 294),          # BayW rough cutout surrounding BayJamb/BaySillExt/BayHead
        (164, 366, 72, 294),            # BayE rough cutout surrounding BayJamb/BaySillExt/BayHead
        (-316, -156, 441, 619),         # N2W interactive window rough cutout (u0-6..u1+6, zs-7..zh+9)
        (156, 316, 441, 619),           # N2E interactive window rough cutout
        (-62, 62, 468, 630),            # N2C fixed window rough cutout
    ]
    west_openings = [
        (594, 754, 88, 266),            # W1S interactive window rough cutout
        (324, 484, 370, 622),           # R8: W2M converted to full-height 2F French Balcony Double Doorway!
    ]
    east_openings = [
        (214, 374, 441, 619),           # E2N interactive window rough cutout
    ]
    south_openings = [
        (299, 401, 203, 347),           # S1L fixed stair window rough cutout
        (-281, -121, 441, 619),         # S2W interactive window rough cutout
    ]

    add_wall_with_openings(b, "Wall_N", "Y", Y_FRONT, Y_IN0, -W_OUT, W_OUT, 0, Z_EAVE, north_openings, "ChapelLimewash")
    add_wall_with_openings(b, "Wall_S", "Y", Y_IN1, Y_BACK, -W_OUT, W_OUT, 0, Z_EAVE, south_openings, "ChapelLimewash")
    add_wall_with_openings(b, "Wall_W", "X", -W_OUT, -W_IN, Y_IN0, Y_IN1, 0, Z_EAVE, west_openings, "ChapelLimewash")
    add_wall_with_openings(b, "Wall_E", "X",  W_IN,  W_OUT, Y_IN0, Y_IN1, 0, Z_EAVE, east_openings, "ChapelLimewash")

    add_gable_prism(b, "Gable_N", Y_FRONT, Y_IN0, W_OUT, Z_EAVE, Z_RIDGE, "ChapelLimewash")
    add_gable_prism(b, "Gable_S", Y_IN1, Y_BACK, W_OUT, Z_EAVE, Z_RIDGE, "ChapelLimewash")

    # R4 FIX: Corner cut-stone quoins strictly split into 1F (82..350) and 2F (382..668) — ZERO Z-fight with Belt_354/672!
    quoin_bands = [(82, 118), (128, 164), (174, 210), (220, 256), (266, 302), (312, 348),
                   (382, 418), (428, 464), (474, 510), (520, 556), (566, 602), (612, 648)]
    for cx_s in (-1, 1):
        for cy_s, yq in ((-1, Y_FRONT), (1, Y_BACK)):
            for i, (qz0, qz1) in enumerate(quoin_bands):
                wx = 34 if i % 2 == 0 else 22
                wy = 22 if i % 2 == 0 else 34
                x0 = (-W_OUT - 3.5) if cx_s < 0 else (W_OUT - wx + 3.5)
                x1 = (-W_OUT + wx - 3.5) if cx_s < 0 else (W_OUT + 3.5)
                y0 = (yq - 3.5) if cy_s < 0 else (yq - wy + 3.5)
                y1 = (yq + wy - 3.5) if cy_s < 0 else (yq + 3.5)
                add_box(b, f"Quoin_{cx_s}_{cy_s}_{i}", x0, x1, y0, y1, qz0, qz1, "RuinStoneGray", bevel=0.5)

    # Exterior half-timber string courses & posts (R8: trim Belt_N_354 & omit Belt_W_354 where 2F L-balcony deck meets wall -> ZERO Z-fighting!)
    add_box(b, "Belt_N_354", -144.0, W_OUT + 5.5, -5.5, 0.0, 354, 378, "ChapelTimber")
    add_box(b, "Belt_S_354", -W_OUT - 5.5, W_OUT + 5.5, Y_BACK, Y_BACK + 5.5, 354, 378, "ChapelTimber")
    add_box(b, "Belt_E_354",  W_OUT, W_OUT + 5.5, 0.0, Y_BACK, 354, 378, "ChapelTimber")
    for z_belt, h_belt, proj in ((672, 16, 6.0),):
        add_box(b, f"Belt_N_{z_belt}", -W_OUT - proj, W_OUT + proj, -proj, 0.0, z_belt, z_belt + h_belt, "ChapelTimber")
        add_box(b, f"Belt_S_{z_belt}", -W_OUT - proj, W_OUT + proj, Y_BACK, Y_BACK + proj, z_belt, z_belt + h_belt, "ChapelTimber")
        add_box(b, f"Belt_W_{z_belt}", -W_OUT - proj, -W_OUT, 0.0, Y_BACK, z_belt, z_belt + h_belt, "ChapelTimber")
        add_box(b, f"Belt_E_{z_belt}",  W_OUT, W_OUT + proj, 0.0, Y_BACK, z_belt, z_belt + h_belt, "ChapelTimber")

    for tx in (-385, -135, 135, 385):
        add_box(b, f"ExtPostN_1F_{tx}", tx - 8, tx + 8, -4.5, 0.0, 77, 354, "ChapelTimber")
        z2_bot = 370 if tx == -385 else 378  # Lands solidly on 2F NW balcony deck at Z=370!
        add_box(b, f"ExtPostN_2F_{tx}", tx - 8, tx + 8, -4.5, 0.0, z2_bot, 672, "ChapelTimber")

    # R4 FIX: Gable king post & braces cleanly frame the circular attic rose medallion (center Z=825, R=44) — ZERO beam clip!
    for gy, tag_g in ((-3.5, "N"), (Y_BACK + 3.5, "S")):
        b.beam(f"GableKingBot_{tag_g}", (0, gy, 685), (0, gy, 779), 14, 10, mat="ChapelTimber", wear=0.02)
        b.beam(f"GableKingTop_{tag_g}", (0, gy, 871), (0, gy, 985), 14, 10, mat="ChapelTimber", wear=0.02)
        b.beam(f"GableTie_{tag_g}", (-340, gy, 745), (340, gy, 745), 12, 10, mat="ChapelTimber", wear=0.02)
        for sx in (-1, 1):
            b.beam(f"GableStrut_{tag_g}_{sx}", (sx * 165, gy, 685), (sx * 165, gy, 872), 12, 10, mat="ChapelTimber", wear=0.02)
            b.beam(f"GableBrace_{tag_g}_{sx}", (sx * 54, gy, 745), (sx * 165, gy, 868), 10, 9, mat="ChapelTimber", wear=0.02)

    # R6 FIX: Non-overlapping Wainscoting (Skirt 0..14, Panel 14..h-3, Chair h-3..h+2) + clean BayBox & W1S cutouts!
    def add_wainscot(tag, axis, face_in, inward_sign, u0, u1, z_floor, h_dado, ops):
        f_lo = face_in if inward_sign > 0 else face_in - 3.0
        f_hi = face_in + 3.0 if inward_sign > 0 else face_in
        r_lo = face_in if inward_sign > 0 else face_in - 4.4
        r_hi = face_in + 4.4 if inward_sign > 0 else face_in
        add_wall_with_openings(b, f"Skirt_{tag}", axis, r_lo, r_hi, u0, u1, z_floor, z_floor + 14.0, ops, "DarkWood", bevel=0.3)
        add_wall_with_openings(b, f"Wain_{tag}", axis, f_lo, f_hi, u0, u1, z_floor + 14.0, z_floor + h_dado - 3.0, ops, "DarkWood", bevel=0.25)
        add_wall_with_openings(b, f"Chair_{tag}", axis, r_lo, r_hi, u0, u1, z_floor + h_dado - 3.0, z_floor + h_dado + 2.0, ops, "Brass", bevel=0.2)

    add_wainscot("N1", "Y", Y_IN0, +1, -W_IN, W_IN, Z_1F, 76, [(-92, 92, 0, 260), (-365, -165, 0, 82), (165, 365, 0, 82)])
    add_wainscot("S1", "Y", Y_IN1, -1, -W_IN, W_IN, Z_1F, 118, [])
    add_wainscot("W1", "X", -W_IN, +1, Y_IN0, Y_IN1, Z_1F, 118, [(590, 758, 86, 268)])
    add_wainscot("E1", "X",  W_IN, -1, Y_IN0, Y_IN1, Z_1F, 118, [])
    add_wainscot("N2", "Y", Y_IN0, +1, -W_IN, W_IN, Z_2F, 74, [])
    add_wainscot("S2", "Y", Y_IN1, -1, -W_IN, W_IN, Z_2F, 74, [])
    add_wainscot("W2", "X", -W_IN, +1, Y_IN0, Y_IN1, Z_2F, 74, [(322, 486, 370, 452)])
    add_wainscot("E2", "X",  W_IN, -1, Y_IN0, Y_IN1, Z_2F, 74, [])

    # R4 FIX: Exact pilaster spacing clear of ALL Bookcases, StaffRacks, 2F Credenza, and Windows!
    for py in (292, 540, 820):
        add_box(b, f"PilW1_{py}", -W_IN, -W_IN + 8, py - 8, py + 8, 0, 344, "DarkWood")
        add_box(b, f"CapW1_{py}", -W_IN, -W_IN + 11, py - 11, py + 11, 340, 352, "Brass")
        add_box(b, f"PilW2_{py}", -W_IN, -W_IN + 8, py - 8, py + 8, 370, 676, "DarkWood")
        add_box(b, f"CapW2_{py}", -W_IN, -W_IN + 11, py - 11, py + 11, 672, 684, "Brass")
    for py in (92, 336):
        add_box(b, f"PilE1_{py}", W_IN - 8, W_IN, py - 8, py + 8, 0, 344, "DarkWood")
        add_box(b, f"CapE1_{py}", W_IN - 10, W_IN, py - 10, py + 10, 340, 350, "DarkWood")
    for py in (490, 680):
        add_box(b, f"PilE2_{py}", W_IN - 8, W_IN, py - 8, py + 8, 370, 676, "DarkWood")
        add_box(b, f"CapE2_{py}", W_IN - 11, W_IN, py - 11, py + 11, 672, 684, "Brass")

    for z_cr in (344, 676):
        add_box(b, f"CrownN_{z_cr}", -W_IN, W_IN, Y_IN0, Y_IN0 + 9, z_cr, z_cr + 8, "DarkWood")
        add_box(b, f"CrownS_{z_cr}", -W_IN, W_IN, Y_IN1 - 9, Y_IN1, z_cr, z_cr + 8, "DarkWood")
        add_box(b, f"CrownW_{z_cr}", -W_IN, -W_IN + 9, Y_IN0, Y_IN1, z_cr, z_cr + 8, "DarkWood")
        add_box(b, f"CrownE_{z_cr}",  W_IN - 9, W_IN, Y_IN0, Y_IN1, z_cr, z_cr + 8, "DarkWood")

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_repaired_floors_r4(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_Floors", seed=9402, ground_mud_cm=12.0)

    # R6 FIX: Zero coplanar overlaps between 1F Floor, Threshold, Steps, Footings, Inlays & Rugs!
    # 1F Aged Herringbone Walnut Floor Slab (strictly inside interior walls [-W_IN, W_IN] x [Y_IN0, Y_IN1], Z = -14..0)
    add_box(b, "Floor1F_Main", -W_IN, W_IN, Y_IN0, Y_IN1, -14.0, 0.0, "HerringboneWalnut", bevel=0.12)
    # Crisp raised chamfered dark-oak doorway threshold (Y = -3.5..Y_IN0 exact butt joint, proud +0.4 cm, clears DoorLeaf Z=1.2!)
    add_box(b, "Floor1F_Threshold", -91.0, 91.0, -3.5, Y_IN0, -14.0, 0.4, "DarkWood", bevel=0.25)
    # Subtle antique-bronze threshold wear plate along outer lip (strictly on top Z=0.4..0.56, zero overlap!)
    add_box(b, "Threshold_BronzeStrip", -84.5, 84.5, -2.6, -0.4, 0.4, 0.56, "Brass", bevel=0.06)
    # Dressed cut-stone entry steps cleanly butt-jointed outside threshold (Y = -3.5) and clear of Dado_N / DoorTrim!
    add_box(b, "EntryStep_Upper", -116.0, 116.0, -44.0, -3.5, -18.0, -2.0, "RuinStoneGray", bevel=0.6)
    add_box(b, "EntryStep_Lower", -134.0, 134.0, -76.0, -44.0, -24.0, -10.0, "RuinStoneGray", bevel=0.6)

    # 1F Perimeter Brass Inlay Trim (non-overlapping mitered ends, raised Z = 0.03..0.32 -> ZERO Z-fight on Z=0!)
    add_box(b, "Inlay1F_N", -375.0, 375.0, 58.0, 63.0, 0.03, 0.32, "Brass", bevel=0.10)
    add_box(b, "Inlay1F_S", -375.0, 250.0, 855.0, 860.0, 0.03, 0.32, "Brass", bevel=0.10)
    add_box(b, "Inlay1F_W", -375.0, -370.0, 63.0, 855.0, 0.03, 0.32, "Brass", bevel=0.10)
    add_box(b, "Inlay1F_E",  370.0,  375.0, 63.0, 480.0, 0.03, 0.32, "Brass", bevel=0.10)

    # R6 FIX: Rug borders strictly beneath rug bodies (Z=0.04..0.40 vs 0.40..1.04) -> ZERO coplanar floor/border Z-fighting!
    add_box(b, "Rug1F_Border", -78.0, 78.0, 94.0, 540.0, 0.04, 0.40, "Brass", bevel=0.14)
    add_planar_uv_quad_box(b, "Rug1F_Runner", (0.0, 317.0, 0.72), (148.0, 438.0, 0.64), "CarpetRunner")

    # Apprentice Clerk Woven Floor Mat behind counter at (-55, 728, 0)
    add_box(b, "ClerkMat_Border", -115.0, 5.0, 690.0, 766.0, 0.04, 0.36, "Brass", bevel=0.12)
    add_planar_uv_quad_box(b, "ClerkMat_Rug", (-55.0, 728.0, 0.66), (112.0, 68.0, 0.60), "CarpetRunner")

    # 2F Slab cleanly split: Top Aged Herringbone Walnut (Z=355.0..370.0) + Dark-Walnut 1F Ceiling (Z=352.0..355.0), zero overlap!
    add_box(b, "Floor2F_North", -W_IN, W_IN, Y_IN0, 496.0, Z_2F - SLAB_T + 3.0, Z_2F, "HerringboneWalnut", bevel=0.12)
    add_box(b, "Floor2F_MidW",  -W_IN, 280.0, 496.0, 764.0, Z_2F - SLAB_T + 3.0, Z_2F, "HerringboneWalnut", bevel=0.12)
    add_box(b, "Floor2F_SW",    -W_IN,  12.0, 764.0, Y_IN1, Z_2F - SLAB_T + 3.0, Z_2F, "HerringboneWalnut", bevel=0.12)
    add_box(b, "Ceil2F_North",  -W_IN, W_IN, Y_IN0, 496.0, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.0, "DarkWood", bevel=0.12)
    add_box(b, "Ceil2F_MidW",   -W_IN, 280.0, 496.0, 764.0, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.0, "DarkWood", bevel=0.12)
    add_box(b, "Ceil2F_SW",     -W_IN,  12.0, 764.0, Y_IN1, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.0, "DarkWood", bevel=0.12)

    # 1F Exposed Coffered Walnut Ceiling Beams (Z = 336..352) + Gilded Brass Coffer Bead Trim!
    for by in (165, 330, 496):
        add_box(b, f"CeilBeam_X_{by}", -W_IN, W_IN, by - 9, by + 9, 336, 352, "DarkWood", bevel=0.3)
        add_box(b, f"CeilTrim_X_{by}", -W_IN, W_IN, by - 9.8, by + 9.8, 349.5, 352.0, "Brass", bevel=0.12)
    add_box(b, "CeilBeam_X_764", -W_IN, 280, 755, 773, 336, 352, "DarkWood", bevel=0.3)
    for bx in (-150, 140):
        add_box(b, f"CeilBeam_Y_{bx}", bx - 8, bx + 8, Y_IN0, 764, 340, 352, "DarkWood", bevel=0.3)

    # R7 2F Executive Office & Reception Salon Sapphire Carpet (Astrolabe + Rug2F_Celestial removed; centered on North-South grand axis!)
    add_box(b, "Rug2F_Border", -205.0, 205.0, 106.0, 594.0, Z_2F + 0.04, Z_2F + 0.40, "Brass", bevel=0.14)
    add_planar_uv_quad_box(b, "Rug2F_Sapphire", (0.0, 350.0, Z_2F + 0.72), (396.0, 474.0, 0.64), "CarpetSapphire")

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_repaired_roof_r4(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_Roof", seed=9403, ground_mud_cm=0.0, is_wall_mounted=True)
    slope = (Z_RIDGE - Z_EAVE) / W_OUT
    x_tip = 478.0
    z_tip = Z_RIDGE - x_tip * slope
    y_ro0, y_ro1 = -38.0, Y_BACK + 38.0

    add_sloped_slab(b, "Slate_W", (-x_tip, z_tip + 6), (0.0, Z_RIDGE + 6), y_ro0, y_ro1, 14.0, "Slate")
    add_sloped_slab(b, "Slate_E", (0.0, Z_RIDGE + 6), (x_tip, z_tip + 6), y_ro0, y_ro1, 14.0, "Slate")
    add_sloped_slab(b, "Soffit_W", (-x_tip + 10, z_tip), (0.0, Z_RIDGE), y_ro0 + 6, y_ro1 - 6, 6.0, "DarkWood")
    add_sloped_slab(b, "Soffit_E", (0.0, Z_RIDGE), (x_tip - 10, z_tip), y_ro0 + 6, y_ro1 - 6, 6.0, "DarkWood")

    add_box(b, "RidgeCap", -10, 10, y_ro0, y_ro1, Z_RIDGE + 14, Z_RIDGE + 28, "Brass", bevel=0.5)
    for ry in range(0, 921, 56):
        add_box(b, f"Crest_{ry}", -2.5, 2.5, ry - 4, ry + 4, Z_RIDGE + 28, Z_RIDGE + 44, "Brass", bevel=0.25)
    for fy, tag_f in ((y_ro0 + 14, "N"), (y_ro1 - 14, "S")):
        b.lathe(f"Finial_{tag_f}", (0, fy, Z_RIDGE + 24), [
            (0, 9), (8, 5), (18, 10), (28, 4), (48, 3.2), (56, 7), (66, 2), (82, 0.0)
        ], mat="Brass", axis="Z", sides=12)

    for by, tag_b in ((y_ro0 + 6, "N"), (y_ro1 - 6, "S")):
        b.beam(f"BargeW_{tag_b}", (-x_tip - 4, by, z_tip + 2), (0, by, Z_RIDGE + 10), 12, 22, mat="ChapelTimber", wear=0.02)
        b.beam(f"BargeE_{tag_b}", (x_tip + 4, by, z_tip + 2), (0, by, Z_RIDGE + 10), 12, 22, mat="ChapelTimber", wear=0.02)

    # R4 FIX: TrussTie Y = (255, 480, 680, 820) — BOTH 2F Chandeliers at Y=255 & Y=480 bolt 100% into solid oak tie beams!
    b.beam("RidgePurlin", (0, Y_IN0, Z_RIDGE - 18), (0, Y_IN1, Z_RIDGE - 18), 16, 22, mat="DarkWood", wear=0.02)
    for sx in (-1, 1):
        b.beam(f"MidPurlin_{sx}", (sx * 220, Y_IN0, 828), (sx * 220, Y_IN1, 828), 14, 18, mat="DarkWood", wear=0.02)
    for ty in (255, 480, 680, 820):
        b.beam(f"TrussTie_{ty}", (-W_IN, ty, 700), (W_IN, ty, 700), 14, 18, mat="DarkWood", wear=0.02)
        b.beam(f"TrussKing_{ty}", (0, ty, 700), (0, ty, Z_RIDGE - 18), 14, 14, mat="DarkWood", wear=0.02)
        for sx in (-1, 1):
            b.beam(f"TrussRaf_{ty}_{sx}", (sx * W_IN, ty, 686), (0, ty, Z_RIDGE - 10), 14, 18, mat="DarkWood", wear=0.02)
            b.beam(f"TrussStrut_{ty}_{sx}", (0, ty, 755), (sx * 190, ty, 845), 11, 12, mat="DarkWood", wear=0.02)
            add_box(b, f"TrussCollar_{ty}_{sx}", -12, 12, ty - 9, ty + 9, 694, 718, "Brass", bevel=0.2)

    # North Arched Entrance Portico Canopy (corbel supported)
    add_sloped_slab(b, "Portico_W", (-136, 316), (0, 378), -84, 4, 10.0, "Slate")
    add_sloped_slab(b, "Portico_E", (0, 378), (136, 316), -84, 4, 10.0, "Slate")
    add_gable_prism(b, "Portico_Gable", -80, -72, 126, 314, 374, "ChapelTimber")
    add_box(b, "Portico_Ridge", -6, 6, -86, 4, 382, 392, "Brass", bevel=0.3)
    for sx in (-1, 1):
        add_box(b, f"CorbelPost_{sx}", sx * 118 - 8, sx * 118 + 8, -14, 2, 232, 318, "ChapelTimber")
        add_box(b, f"CorbelArm_{sx}", sx * 118 - 8, sx * 118 + 8, -76, 2, 304, 318, "ChapelTimber")
        b.beam(f"CorbelBrace_{sx}", (sx * 118, -10, 240), (sx * 118, -68, 308), 11, 11, mat="ChapelTimber", wear=0.02)
        b.ring_torus(f"CorbelScroll_{sx}", (sx * 118, -32, 282), 14.0, 2.2, mat="Brass", axis="X", major_segs=18, minor_segs=8)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_repaired_stair_r4(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_Stair", seed=9404, ground_mud_cm=15.0)
    f1_y0, t1, rise = 505.0, 26.5, 18.5
    for i in range(10):
        z_top = (i + 1) * rise
        ya = f1_y0 + i * t1
        yb = ya + t1
        add_box(b, f"F1_Body_{i}", 286.0, 414.0, ya, yb, 0.0, z_top - 3.6, "DarkWood", bevel=0.15)
        add_box(b, f"F1_Tread_{i}", 284.0, 415.0, ya - 2.5, yb + 0.5, z_top - 3.6, z_top, "OiledOak", bevel=0.35)
        add_box(b, f"F1_Runner_{i}", 314.0, 386.0, ya - 1.5, yb + 0.2, z_top - 0.1, z_top + 0.6, "VelvetCrimson", bevel=0.12)
        b.beam(f"F1_Rod_{i}", (310.0, yb - 0.6, z_top + 0.6), (390.0, yb - 0.6, z_top + 0.6), 1.4, 1.4, mat="Brass", wear=0.0)

    add_box(b, "Landing_Body", 286.0, 414.0, 770.0, 894.0, 0.0, 181.4, "DarkWood", bevel=0.2)
    add_box(b, "Landing_Top", 284.0, 415.0, 768.0, 895.0, 181.4, 185.0, "OiledOak", bevel=0.35)
    add_box(b, "Landing_Rug", 310.0, 390.0, 792.0, 872.0, 185.0, 185.6, "VelvetCrimson", bevel=0.15)

    for py, ph in ((615, 72), (710, 118), (825, 146)):
        add_box(b, f"UnderCabFrame_{py}", 283.5, 286.2, py - 34, py + 34, 14, ph, "OiledOak", bevel=0.25)
        b.rivet((283.0, py - 22, 14 + (ph - 14) * 0.5), axis="X", radius_cm=1.8, height_cm=1.6, mat="Brass")

    f2_x0, t2 = 286.0, 27.0
    for i in range(10):
        z_top = 185.0 + (i + 1) * rise
        xa = f2_x0 - (i + 1) * t2
        xb = f2_x0 - i * t2
        z_under = max(165.0, z_top - 32.0)
        add_box(b, f"F2_Body_{i}", xa, xb, 770.0, 894.0, z_under, z_top - 3.6, "DarkWood", bevel=0.15)
        add_box(b, f"F2_Tread_{i}", xa - 0.5, xb + 2.5, 768.0, 895.0, z_top - 3.6, z_top, "OiledOak", bevel=0.35)
        add_box(b, f"F2_Runner_{i}", xa - 0.2, xb + 1.5, 796.0, 868.0, z_top - 0.1, z_top + 0.6, "VelvetCrimson", bevel=0.12)
        b.beam(f"F2_Rod_{i}", (xa + 0.6, 792.0, z_top + 0.6), (xa + 0.6, 872.0, z_top + 0.6), 1.4, 1.4, mat="Brass", wear=0.0)

    add_box(b, "StairSupportCol", 14, 30, 766, 782, 0.0, 352.0, "DarkWood", bevel=0.4)
    add_box(b, "StairSupportCap", 11, 33, 763, 785, 344.0, 354.0, "Brass", bevel=0.25)
    add_box(b, "StairSupportBase", 11, 33, 763, 785, 0.0, 14.0, "DarkWood", bevel=0.3)

    def add_newel(label, x, y, z_base, h=102.0):
        # R5 Grounded Normandy stair newel: stepped dark-walnut cap + slim antique bronze collar (no gaudy gold orbs!)
        add_box(b, f"{label}_Post", x - 5.5, x + 5.5, y - 5.5, y + 5.5, z_base, z_base + h, "DarkWood", bevel=0.45)
        add_box(b, f"{label}_Collar", x - 6.6, x + 6.6, y - 6.6, y + 6.6, z_base + h - 3.0, z_base + h + 0.5, "Brass", bevel=0.2)
        add_box(b, f"{label}_CapBase", x - 7.0, x + 7.0, y - 7.0, y + 7.0, z_base + h + 0.5, z_base + h + 4.5, "DarkWood", bevel=0.4)
        add_box(b, f"{label}_CapTop", x - 4.8, x + 4.8, y - 4.8, y + 4.8, z_base + h + 4.5, z_base + h + 8.0, "OiledOak", bevel=0.5)

    add_newel("Newel_F1Bot", 286, 505, 0.0, 102.0)
    add_newel("Newel_Land", 286, 770, 185.0, 100.0)
    add_newel("Newel_F2Top", 16, 770, 370.0, 96.0)

    # R4 FIX: Exact interpolated handrail height so EVERY brass baluster anchors solidly into tread & handrail (ZERO air gap!)
    b.beam("Handrail_F1", (286, 505, 96), (286, 770, 279), 7.5, 6.0, mat="OiledOak", wear=0.01)
    for i in range(1, 10):
        by = 505.0 + i * t1
        bz = i * rise
        hr_z = 96.0 + (i / 10.0) * (279.0 - 96.0)
        b.beam(f"BalF1_{i}", (286, by, bz - 1.5), (286, by, hr_z), 2.4, 2.4, mat="Brass", wear=0.0)

    b.beam("Handrail_F2", (286, 770, 279), (16, 770, 464), 7.5, 6.0, mat="OiledOak", wear=0.01)
    for i in range(1, 10):
        bx = 286.0 - i * t2
        bz = 185.0 + i * rise
        hr_z = 279.0 + (i / 10.0) * (464.0 - 279.0)
        b.beam(f"BalF2_{i}", (bx, 770, bz - 1.5), (bx, 770, hr_z), 2.4, 2.4, mat="Brass", wear=0.0)

    add_newel("Newel_2F_NW", 280, 496, Z_2F, 96.0)
    add_newel("Newel_2F_NE", 410, 496, Z_2F, 96.0)
    add_newel("Newel_2F_Mid", 280, 764, Z_2F, 96.0)

    def add_balustrade_seg(tag, p0, p1):
        v0, v1 = Vector(p0), Vector(p1)
        b.beam(f"{tag}_Curb", (v0.x, v0.y, Z_2F + 4), (v1.x, v1.y, Z_2F + 4), 8.0, 8.0, mat="DarkWood", wear=0.0)
        b.beam(f"{tag}_Rail", (v0.x, v0.y, Z_2F + 93), (v1.x, v1.y, Z_2F + 93), 8.5, 6.5, mat="OiledOak", wear=0.0)
        dist = (v1 - v0).length
        n_sp = max(2, int(dist / 18.0))
        for k in range(1, n_sp):
            p = v0.lerp(v1, k / n_sp)
            b.beam(f"{tag}_Sp_{k}", (p.x, p.y, Z_2F + 6), (p.x, p.y, Z_2F + 92), 2.3, 2.3, mat="Brass", wear=0.0)

    add_balustrade_seg("Bal2F_N", (280, 496, 0), (410, 496, 0))
    add_balustrade_seg("Bal2F_W", (280, 496, 0), (280, 764, 0))
    add_balustrade_seg("Bal2F_S", (16, 764, 0), (280, 764, 0))

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


def build_repaired_joinery_r4(out_dir: Path):
    """R6 ZERO-OVERLAP Joinery: Every jamb/sill/head fits strictly inside Shell rough cutouts,
    every glass pane sits cleanly between non-overlapping mullions, DoorJamb leaves exact 170 cm clear
    for 84.5 x 2 = 169 cm double doors (0.5 cm hinge gap!), and all 6 interactive windows have exact
    148 x 162 cm unobstructed casement reveals!
    """
    b = AssetBuilder("SM_MagicShop_Joinery", seed=9405, ground_mud_cm=20.0)

    def add_subdivided_glazing(tag, x_stops, z_stops, y_lo, y_hi, bar_mat, bar_half_t=1.6, bar_y_pad=2.4):
        """Build 100% non-overlapping vertical bars, segmented horizontal bars, and individual glass panes."""
        # Vertical interior mullions (full height between z_stops[0] and z_stops[-1])
        for vi, vx in enumerate(x_stops[1:-1]):
            add_box(b, f"{tag}_MulV_{vi}", vx - bar_half_t, vx + bar_half_t,
                    y_lo - bar_y_pad, y_hi + bar_y_pad, z_stops[0], z_stops[-1], bar_mat, bevel=0.10)
        # Segmented horizontal bars strictly between vertical mullions (ZERO bar-vs-bar intersection!)
        for hi, hz in enumerate(z_stops[1:-1]):
            for si in range(len(x_stops) - 1):
                xa = x_stops[si] + (bar_half_t if si > 0 else 0.0)
                xb = x_stops[si + 1] - (bar_half_t if si + 1 < len(x_stops) - 1 else 0.0)
                add_box(b, f"{tag}_MulH_{hi}_{si}", xa, xb,
                        y_lo - bar_y_pad, y_hi + bar_y_pad, hz - bar_half_t, hz + bar_half_t, bar_mat, bevel=0.10)
        # Individual glass panes strictly inside each cell (ZERO bar-vs-glass intersection!)
        for zi in range(len(z_stops) - 1):
            za = z_stops[zi] + (bar_half_t if zi > 0 else 0.0)
            zb = z_stops[zi + 1] - (bar_half_t if zi + 1 < len(z_stops) - 1 else 0.0)
            for si in range(len(x_stops) - 1):
                xa = x_stops[si] + (bar_half_t if si > 0 else 0.0)
                xb = x_stops[si + 1] - (bar_half_t if si + 1 < len(x_stops) - 1 else 0.0)
                add_box(b, f"{tag}_Pane_{zi}_{si}", xa, xb, y_lo, y_hi, za, zb, "ChapelGlass", bevel=0.04)

    # --- North Double Entrance Frame (rough cutout -91..91, Z=0..306; exact 170 cm inner opening for 84.5*2 doors!) ---
    add_box(b, "DoorJamb_L", -91.0, -85.0, -2.5, Y_IN0 + 2.5, 0.4, 248.0, "DarkWood", bevel=0.30)
    add_box(b, "DoorJamb_R",  85.0,  91.0, -2.5, Y_IN0 + 2.5, 0.4, 248.0, "DarkWood", bevel=0.30)
    add_box(b, "DoorTrim_L", -103.0, -91.0, -5.5, 0.0, 0.0, 306.0, "RuinStoneGray", bevel=0.45)
    add_box(b, "DoorTrim_R",   91.0, 103.0, -5.5, 0.0, 0.0, 306.0, "RuinStoneGray", bevel=0.45)
    add_box(b, "DoorLintel", -91.0, 91.0, -3.5, Y_IN0 + 3.5, 248.0, 256.0, "DarkWood", bevel=0.35)
    add_box(b, "DoorTransJamb_L", -91.0, -85.0, -2.5, Y_IN0 + 2.5, 256.0, 306.0, "DarkWood", bevel=0.25)
    add_box(b, "DoorTransJamb_R",  85.0,  91.0, -2.5, Y_IN0 + 2.5, 256.0, 306.0, "DarkWood", bevel=0.25)
    add_box(b, "DoorHeader", -105.0, 105.0, -6.5, 0.0, 306.0, 318.0, "RuinStoneGray", bevel=0.45)
    add_subdivided_glazing("DoorTransom", [-85.0, -42.5, 0.0, 42.5, 85.0], [256.0, 281.0, 306.0], 11.2, 13.0, "Brass", bar_half_t=1.8, bar_y_pad=2.2)

    # --- 1F Storefront Display Bays (rough cutouts ±366..±164, Z=72..294; exact flush width -> ZERO wall/sill ear clip!) ---
    for side, (x0, x1) in (("W", (-360.0, -170.0)), ("E", (170.0, 360.0))):
        add_box(b, f"BaySillExt_{side}", x0 - 6.0, x1 + 6.0, -9.5, Y_IN0, 72.0, 80.0, "RuinStoneGray", bevel=0.45)
        add_box(b, f"BayHead_{side}", x0 - 6.0, x1 + 6.0, -6.0, Y_IN0 + 3.5, 285.0, 294.0, "DarkWood", bevel=0.35)
        add_box(b, f"BayJambL_{side}", x0 - 6.0, x0, -3.5, Y_IN0 + 2.5, 80.0, 285.0, "DarkWood", bevel=0.30)
        add_box(b, f"BayJambR_{side}", x1, x1 + 6.0, -3.5, Y_IN0 + 2.5, 80.0, 285.0, "DarkWood", bevel=0.30)
        add_box(b, f"BayBox_{side}", x0 - 4.0, x1 + 4.0, Y_IN0, 62.0, 0.0, 76.0, "DarkWood", bevel=0.35)
        add_box(b, f"BayPad_{side}", x0, x1, Y_IN0 + 1.5, 60.0, 76.0, 78.5, "VelvetCrimson", bevel=0.20)
        # Main wood transom bar cleanly divides lower display panes (80..224) & upper panes (231..285)
        add_box(b, f"BayTransomBar_{side}", x0, x1, 6.5, 17.5, 224.0, 231.0, "DarkWood", bevel=0.25)
        xm1 = x0 + (x1 - x0) / 3.0
        xm2 = x0 + (x1 - x0) * 2.0 / 3.0
        add_subdivided_glazing(f"BayLow_{side}", [x0, xm1, xm2, x1], [80.0, 152.0, 224.0], 11.2, 13.0, "DarkWood", bar_half_t=2.0, bar_y_pad=2.5)
        add_subdivided_glazing(f"BayTop_{side}", [x0, xm1, xm2, x1], [231.0, 285.0], 11.2, 13.0, "DarkWood", bar_half_t=2.0, bar_y_pad=2.5)

    # --- 2F North Center Fixed Window N2C (rough cutout -62..62, Z=468..630) ---
    add_box(b, "N2C_Sill", -62.0, 62.0, -8.5, Y_IN0 + 3.5, 468.0, 476.0, "RuinStoneGray", bevel=0.35)
    add_box(b, "N2C_Head", -62.0, 62.0, -6.0, Y_IN0 + 3.5, 620.0, 630.0, "DarkWood", bevel=0.35)
    add_box(b, "N2C_JambL", -62.0, -56.0, -3.5, Y_IN0 + 2.5, 476.0, 620.0, "DarkWood", bevel=0.25)
    add_box(b, "N2C_JambR",  56.0,  62.0, -3.5, Y_IN0 + 2.5, 476.0, 620.0, "DarkWood", bevel=0.25)
    add_subdivided_glazing("N2C", [-56.0, 0.0, 56.0], [476.0, 548.0, 620.0], 11.2, 13.0, "Brass", bar_half_t=1.8, bar_y_pad=2.2)

    # --- 1F South Staircase Landing Fixed Window S1L (rough cutout 299..401, Z=203..347) ---
    add_box(b, "S1L_Sill", 299.0, 401.0, Y_IN1 - 3.5, Y_BACK + 8.0, 203.0, 211.0, "RuinStoneGray", bevel=0.35)
    add_box(b, "S1L_Head", 299.0, 401.0, Y_IN1 - 3.5, Y_BACK + 5.5, 338.0, 347.0, "DarkWood", bevel=0.35)
    add_box(b, "S1L_JambL", 299.0, 305.0, Y_IN1 - 2.5, Y_BACK + 3.5, 211.0, 338.0, "DarkWood", bevel=0.25)
    add_box(b, "S1L_JambR", 395.0, 401.0, Y_IN1 - 2.5, Y_BACK + 3.5, 211.0, 338.0, "DarkWood", bevel=0.25)
    add_subdivided_glazing("S1L", [305.0, 350.0, 395.0], [211.0, 274.5, 338.0], Y_IN1 + 11.2, Y_IN1 + 13.0, "Brass", bar_half_t=1.8, bar_y_pad=2.2)

    # --- All 6 Interactive AColdSteelWindow Surrounds (exact 148 x 162 cm unobstructed aperture, exact u0-6..u1+6 flush in rough cutout!) ---
    for name, wall, cu, zs, zh, w in INTERACTIVE_WINDOWS:
        u0, u1 = cu - w * 0.5, cu + w * 0.5
        if wall in ("N", "S"):
            sill_y0, sill_y1 = (-10.5, Y_IN0 + 3.5) if wall == "N" else (Y_IN1 - 3.5, Y_BACK + 10.5)
            head_y0, head_y1 = (-6.5, Y_IN0 + 3.5) if wall == "N" else (Y_IN1 - 3.5, Y_BACK + 6.5)
            jamb_y0, jamb_y1 = (-5.5, Y_IN0 + 2.5) if wall == "N" else (Y_IN1 - 2.5, Y_BACK + 5.5)
            add_box(b, f"WinSill_{name}", u0 - 6.0, u1 + 6.0, sill_y0, sill_y1, zs - 7.0, zs, "RuinStoneGray", bevel=0.35)
            add_box(b, f"WinHead_{name}", u0 - 6.0, u1 + 6.0, head_y0, head_y1, zh, zh + 9.0, "DarkWood", bevel=0.35)
            add_box(b, f"WinJL_{name}", u0 - 6.0, u0, jamb_y0, jamb_y1, zs, zh, "DarkWood", bevel=0.25)
            add_box(b, f"WinJR_{name}", u1, u1 + 6.0, jamb_y0, jamb_y1, zs, zh, "DarkWood", bevel=0.25)
        else:
            sill_x0, sill_x1 = (-W_OUT - 10.5, -W_IN + 3.5) if wall == "W" else (W_IN - 3.5, W_OUT + 10.5)
            head_x0, head_x1 = (-W_OUT - 6.5, -W_IN + 3.5) if wall == "W" else (W_IN - 3.5, W_OUT + 6.5)
            jamb_x0, jamb_x1 = (-W_OUT - 5.5, -W_IN + 2.5) if wall == "W" else (W_IN - 2.5, W_OUT + 5.5)
            add_box(b, f"WinSill_{name}", sill_x0, sill_x1, u0 - 6.0, u1 + 6.0, zs - 7.0, zs, "RuinStoneGray", bevel=0.35)
            add_box(b, f"WinHead_{name}", head_x0, head_x1, u0 - 6.0, u1 + 6.0, zh, zh + 9.0, "DarkWood", bevel=0.35)
            add_box(b, f"WinJL_{name}", jamb_x0, jamb_x1, u0 - 6.0, u0, zs, zh, "DarkWood", bevel=0.25)
            add_box(b, f"WinJR_{name}", jamb_x0, jamb_x1, u1, u1 + 6.0, zs, zh, "DarkWood", bevel=0.25)

    # --- R8: 2F West French Balcony Double Doorway Frame (rough cutout Y=324..484, Z=370..622; exact 144 x 243.6 cm reveal!) ---
    add_box(b, "BalcDoor_Thresh", -W_OUT - 3.5, -W_IN + 1.5, 324.0, 484.0, 369.6, 370.4, "DarkWood", bevel=0.22)
    add_box(b, "BalcDoor_BronzeLip", -W_OUT - 2.8, -W_OUT - 0.5, 332.0, 476.0, 370.4, 370.58, "Brass", bevel=0.05)
    add_box(b, "BalcDoor_JambN", -W_OUT - 2.5, -W_IN + 2.5, 324.0, 332.0, 370.4, 614.0, "DarkWood", bevel=0.28)
    add_box(b, "BalcDoor_JambS", -W_OUT - 2.5, -W_IN + 2.5, 476.0, 484.0, 370.4, 614.0, "DarkWood", bevel=0.28)
    add_box(b, "BalcDoor_Lintel", -W_OUT - 3.5, -W_IN + 3.5, 324.0, 484.0, 614.0, 622.0, "DarkWood", bevel=0.30)
    add_box(b, "BalcDoor_TrimN", -W_OUT - 5.5, -W_OUT, 314.0, 324.0, 370.0, 622.0, "RuinStoneGray", bevel=0.40)
    add_box(b, "BalcDoor_TrimS", -W_OUT - 5.5, -W_OUT, 484.0, 494.0, 370.0, 622.0, "RuinStoneGray", bevel=0.40)
    add_box(b, "BalcDoor_Header", -W_OUT - 6.5, -W_OUT, 312.0, 496.0, 622.0, 634.0, "RuinStoneGray", bevel=0.45)

    # Gilded brass celestial rose medallions cleanly mounted proud of gable face (zero gable/spoke Z-fighting!)
    for ry, tag_r in ((-4.8, "N"), (Y_BACK + 4.8, "S")):
        b.ring_torus(f"RoseRing_{tag_r}", (0, ry, 825), 44.0, 4.2, mat="Brass", axis="Y", major_segs=28, minor_segs=10)
        b.ring_torus(f"RoseInner_{tag_r}", (0, ry, 825), 21.0, 1.9, mat="Brass", axis="Y", major_segs=24, minor_segs=8)
        b.lathe(f"RoseGlass_{tag_r}", (0, ry, 825), [(-0.8, 40.5), (0.8, 40.5)], mat="ChapelGlass", axis="Y", sides=24, cap_mat="ChapelGlass")
        for ang in (0, 45, 90, 135, 180, 225, 270, 315):
            r = math.radians(ang)
            b.beam(f"RoseSpoke_{tag_r}_{ang}", (22.8 * math.cos(r), ry + (-1.4 if tag_r == "N" else 1.4), 825 + 22.8 * math.sin(r)),
                   (39.8 * math.cos(r), ry + (-1.4 if tag_r == "N" else 1.4), 825 + 39.8 * math.sin(r)), 2.0, 2.0, mat="Brass", wear=0.0)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


def build_door_leaf_r4(out_dir: Path, side: str):
    """Bottom raised +1.2 cm above threshold for zero floor/rug scraping when swinging 90 deg inward."""
    assert side in ("L", "R")
    sgn = 1.0 if side == "L" else -1.0
    w, h, t, z0_clr = 84.5, 248.0, 5.8, 1.2
    b = AssetBuilder(f"SM_MagicShop_DoorLeaf_{side}", seed=9410 + (0 if side == "L" else 1), ground_mud_cm=32.0)

    def ybox(lbl, y_a, y_b, x0, x1, z0, z1, mat, bev=0.25):
        lo, hi = sorted((sgn * y_a, sgn * y_b))
        return add_box(b, lbl, x0, x1, lo, hi, z0, z1, mat, bevel=bev)

    ybox("StileHinge", 0.0, 14.0, -t * 0.5, t * 0.5, z0_clr, h, "DarkWood")
    ybox("StileMeet", w - 14.0, w, -t * 0.5, t * 0.5, z0_clr, h, "DarkWood")
    ybox("RailBot", 14.0, w - 14.0, -t * 0.5, t * 0.5, z0_clr, 28.0, "DarkWood")
    ybox("RailMid", 14.0, w - 14.0, -t * 0.5, t * 0.5, 132.0, 154.0, "DarkWood")
    ybox("RailTop", 14.0, w - 14.0, -t * 0.5, t * 0.5, 220.0, h, "DarkWood")
    ybox("LowPanel", 14.0, w - 14.0, -1.6, 1.6, 28.0, 132.0, "OiledOak", bev=0.2)
    for fx in (-2.0, 2.0):
        ybox(f"TrimTop_{int(fx)}", 20.0, w - 20.0, fx - 0.5, fx + 0.5, 122.0, 125.0, "Brass", bev=0.1)
        ybox(f"TrimBot_{int(fx)}", 20.0, w - 20.0, fx - 0.5, fx + 0.5, 35.0, 38.0, "Brass", bev=0.1)
        ybox(f"TrimL_{int(fx)}", 20.0, 23.0, fx - 0.5, fx + 0.5, 35.0, 125.0, "Brass", bev=0.1)
        ybox(f"TrimR_{int(fx)}", w - 23.0, w - 20.0, fx - 0.5, fx + 0.5, 35.0, 125.0, "Brass", bev=0.1)
    ybox("Glass", 14.0, w - 14.0, -0.9, 0.9, 154.0, 220.0, "ChapelGlass", bev=0.05)
    ybox("GlassMulV", w * 0.5 - 1.2, w * 0.5 + 1.2, -1.6, 1.6, 154.0, 220.0, "Brass", bev=0.1)
    ybox("GlassMulH", 14.0, w - 14.0, -1.6, 1.6, 185.5, 188.5, "Brass", bev=0.1)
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


def build_balcony_door_leaf_r8(out_dir: Path, side: str):
    """R8 2F French Balcony Double Door Leaf (71.5 x 242.0 x 5.4 cm, Z_min=1.2 cm clearance):
    tall Normandy dark-walnut & antique-bronze leaded-glass upper sash + solid oak lower panel.
    Fits 144.0 cm clear reveal in Wall_W (W2M) with 0.5 cm hinge/meet clearance.
    """
    assert side in ("L", "R")
    sgn = 1.0 if side == "L" else -1.0
    w, h, t, z0_clr = 71.5, 242.0, 5.4, 1.2
    b = AssetBuilder(f"SM_MagicShop_BalconyDoorLeaf_{side}", seed=9810 + (0 if side == "L" else 1), ground_mud_cm=0.0)

    def ybox(lbl, y_a, y_b, x0, x1, z0, z1, mat, bev=0.22):
        lo, hi = sorted((sgn * y_a, sgn * y_b))
        return add_box(b, lbl, x0, x1, lo, hi, z0, z1, mat, bevel=bev)

    # Outer frame stiles & rails
    ybox("StileHinge", 0.0, 11.0, -t * 0.5, t * 0.5, z0_clr, h, "DarkWood")
    ybox("StileMeet", w - 11.0, w, -t * 0.5, t * 0.5, z0_clr, h, "DarkWood")
    ybox("RailBot", 11.0, w - 11.0, -t * 0.5, t * 0.5, z0_clr, 24.0, "DarkWood")
    ybox("RailMid", 11.0, w - 11.0, -t * 0.5, t * 0.5, 84.0, 96.0, "DarkWood")
    ybox("RailTop", 11.0, w - 11.0, -t * 0.5, t * 0.5, 224.0, h, "DarkWood")
    # Solid lower oak panel + subtle bronze trim molding
    ybox("LowPanel", 11.0, w - 11.0, -1.5, 1.5, 24.0, 84.0, "OiledOak", bev=0.18)
    for fx in (-1.9, 1.9):
        ybox(f"LowTrimT_{int(fx*10)}", 15.0, w - 15.0, fx - 0.45, fx + 0.45, 76.0, 78.5, "Brass", bev=0.08)
        ybox(f"LowTrimB_{int(fx*10)}", 15.0, w - 15.0, fx - 0.45, fx + 0.45, 29.5, 32.0, "Brass", bev=0.08)
    # Subdivided leaded-glass upper French window (2 cols x 3 rows, ZERO bar-vs-glass overlap!)
    y_stops = [11.0, 0.5 * w, w - 11.0]
    z_stops = [96.0, 138.6, 181.3, 224.0]
    bt = 1.4
    # Center vertical muntin
    ybox("GlassMulV", y_stops[1] - bt, y_stops[1] + bt, -1.8, 1.8, z_stops[0], z_stops[-1], "Brass", bev=0.08)
    # Horizontal muntins segmented between vertical muntin
    for hi, hz in enumerate(z_stops[1:-1]):
        for si in range(2):
            ya = y_stops[si] + (bt if si > 0 else 0.0)
            yb = y_stops[si + 1] - (bt if si == 0 else 0.0)
            ybox(f"GlassMulH_{hi}_{si}", ya, yb, -1.8, 1.8, hz - bt, hz + bt, "Brass", bev=0.08)
    # Individual panes inside every cell
    for zi in range(3):
        za = z_stops[zi] + (bt if zi > 0 else 0.0)
        zb = z_stops[zi + 1] - (bt if zi < 2 else 0.0)
        for si in range(2):
            ya = y_stops[si] + (bt if si > 0 else 0.0)
            yb = y_stops[si + 1] - (bt if si == 0 else 0.0)
            ybox(f"GlassPane_{zi}_{si}", ya, yb, -0.8, 0.8, za, zb, "ChapelGlass", bev=0.04)
    # Antique-bronze strap hinges & door handles on both faces
    for hz in (28.0, 90.0, 232.0):
        ybox(f"StrapF_{int(hz)}", 0.5, 34.0, -t * 0.5 - 0.8, -t * 0.5 + 0.2, hz - 2.4, hz + 2.4, "Brass", bev=0.12)
        ybox(f"StrapB_{int(hz)}", 0.5, 34.0,  t * 0.5 - 0.2,  t * 0.5 + 0.8, hz - 2.4, hz + 2.4, "Brass", bev=0.12)
    for fx in (-1.0, 1.0):
        b.lathe(f"Esc_{int(fx)}", (fx * (t * 0.5 + 0.5), sgn * (w - 8.5), 104.0),
                [(-0.5, 4.4), (0.8, 3.6), (1.2, 2.0)], mat="Brass", axis="X", sides=14)
        b.ring_torus(f"Pull_{int(fx)}", (fx * (t * 0.5 + 2.8), sgn * (w - 8.5), 99.0),
                     4.2, 0.8, mat="Brass", axis="X", major_segs=18, minor_segs=8)

    b.add_collider((0.0, sgn * w * 0.5, h * 0.5), (t + 2.0, w, h))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_balcony_r8(out_dir: Path):
    """R8 2F Wrap-Around L-Shaped Normandy Oak & Antique-Bronze Balcony (Z_deck = 370.0 cm):
      - North Wing: X in [-564, -144], Y in [-124, 0] (stops 8 cm clear of portico X=-136, sits beneath N2W!)
      - West Wing:  X in [-564, -440], Y in [0, 920]  (full length to SW corner, accessible via W2M French doors!)
      - Corbel brackets strictly in Z=[294..356] (100% clear of 1F BayW Z=294, W1S Z=266 & West exterior lantern!)
      - Balustrade Z=[370..473] (H=103 cm waist/lower-chest rail -> safe walk + unobstructed Archmage spellcasting!)
    """
    b = AssetBuilder("SM_MagicShop_Balcony", seed=9808, ground_mud_cm=0.0, is_wall_mounted=True)
    x_out = -564.0
    x_wall = -W_OUT      # -440.0
    x_ne = -144.0        # 8 cm clear of entrance portico eave at X=-136
    y_out = -124.0
    y_wall = Y_FRONT     # 0.0
    y_sw = Y_BACK        # 920.0
    z_top = Z_2F         # 370.0
    z_plank0 = 366.2
    z_sub0 = 355.0

    # 1. Structural dark-oak sub-deck ledger slab (recessed 4 cm inside outer rim beams -> rich architectural underside!)
    add_box(b, "SubDeck_N", x_out + 6.0, x_ne - 4.0, y_out + 6.0, y_wall, z_sub0, z_plank0, "DarkWood", bevel=0.30)
    add_box(b, "SubDeck_W", x_out + 6.0, x_wall, y_wall, y_sw - 4.0, z_sub0, z_plank0, "DarkWood", bevel=0.30)

    # 2. Individual weathered oak deck planks (Z = 366.2..370.0, 0.5 cm drainage grooves, ZERO coplanar overlap!)
    #    North Wing planks run along X (from x_out+6 to x_ne-4), stepped across Y in [-118, 0]
    n_planks_n = 7
    py0, py1 = y_out + 6.0, y_wall
    pw_n = (py1 - py0) / n_planks_n
    for i in range(n_planks_n):
        ya = py0 + i * pw_n + 0.25
        yb = py0 + (i + 1) * pw_n - 0.25
        add_box(b, f"DeckPlankN_{i}", x_out + 6.0, x_ne - 4.0, ya, yb, z_plank0, z_top, "OiledOak", bevel=0.22)
    #    West Wing planks run along Y (from y_wall=0 to y_sw-4), stepped across X in [-558, -440]
    n_planks_w = 7
    px0, px1 = x_out + 6.0, x_wall
    pw_w = (px1 - px0) / n_planks_w
    for i in range(n_planks_w):
        xa = px0 + i * pw_w + 0.25
        xb = px0 + (i + 1) * pw_w - 0.25
        add_box(b, f"DeckPlankW_{i}", xa, xb, y_wall + 0.25, y_sw - 4.0, z_plank0, z_top, "OiledOak", bevel=0.22)

    # 3. Heavy Normandy timber outer rim fascia beams (Z = 351..372.5) + antique-bronze structural molding strip!
    add_box(b, "Rim_N",    x_out - 2.0, x_ne + 2.0, y_out - 2.0, y_out + 6.0, 351.0, 372.5, "ChapelTimber", bevel=0.40)
    add_box(b, "Rim_NE",   x_ne - 4.0,  x_ne + 2.0, y_out + 6.0, y_wall,      351.0, 372.5, "ChapelTimber", bevel=0.40)
    add_box(b, "Rim_W",    x_out - 2.0, x_out + 6.0, y_out + 6.0, y_sw + 2.0, 351.0, 372.5, "ChapelTimber", bevel=0.40)
    add_box(b, "Rim_SW",   x_out + 6.0, x_wall,      y_sw - 4.0,  y_sw + 2.0, 351.0, 372.5, "ChapelTimber", bevel=0.40)
    # Wall ledger beams flush against Shell (bridges deck cleanly to Wall_N / Wall_W!)
    add_box(b, "Ledger_N", x_wall, x_ne + 2.0, -5.5, 0.0, 351.0, 366.2, "ChapelTimber", bevel=0.25)
    add_box(b, "Ledger_W", x_wall - 5.5, x_wall, 0.0, y_sw + 2.0, 351.0, 366.2, "ChapelTimber", bevel=0.25)
    # Antique-bronze drip fascia strap & corner bolt gussets along outer rim
    add_box(b, "RimBrass_N", x_out - 2.6, x_ne + 2.6, y_out - 2.6, y_out - 1.6, 361.0, 365.0, "Brass", bevel=0.10)
    add_box(b, "RimBrass_W", x_out - 2.6, x_out - 1.6, y_out - 1.6, y_sw + 2.6, 361.0, 365.0, "Brass", bevel=0.10)
    add_box(b, "RimBrass_NE", x_ne + 1.6, x_ne + 2.6, y_out - 1.6, y_wall,      361.0, 365.0, "Brass", bevel=0.10)
    add_box(b, "RimBrass_SW", x_out - 1.6, x_wall,     y_sw + 1.6, y_sw + 2.6,  361.0, 365.0, "Brass", bevel=0.10)

    # 4. Cantilevered Normandy Timber Corbels + 45-deg Knee Braces + Forged Bronze Scrolls (strictly Z=294..355!)
    #    North Wing brackets straddle BayW (X in [-366, -164], Z_top=294) cleanly!
    for idx_n, bx in enumerate((-156.0, -374.0, -432.0)):
        add_box(b, f"CorbN_Cleat_{idx_n}", bx - 6.0, bx + 6.0, -11.0, 0.0, 294.0, 355.0, "ChapelTimber", bevel=0.30)
        add_box(b, f"CorbN_Joist_{idx_n}", bx - 6.0, bx + 6.0, y_out + 2.0, 0.0, 343.0, 355.0, "ChapelTimber", bevel=0.30)
        b.beam(f"CorbN_Brace_{idx_n}", (bx, -8.0, 300.0), (bx, -74.0, 347.0), 10.5, 10.5, mat="ChapelTimber", wear=0.02)
        b.ring_torus(f"CorbN_Scroll_{idx_n}", (bx, -28.0, 333.0), 10.5, 1.8, mat="Brass", axis="X", major_segs=16, minor_segs=8)

    #    West Wing brackets straddle W1S (Y in [594, 754], Z_top=266) & exterior wall lantern (~Z=275) cleanly!
    for idx_w, by in enumerate((14.0, 156.0, 300.0, 444.0, 582.0, 770.0, 906.0)):
        add_box(b, f"CorbW_Cleat_{idx_w}", x_wall - 11.0, x_wall, by - 6.0, by + 6.0, 294.0, 355.0, "ChapelTimber", bevel=0.30)
        add_box(b, f"CorbW_Joist_{idx_w}", x_out + 2.0, x_wall, by - 6.0, by + 6.0, 343.0, 355.0, "ChapelTimber", bevel=0.30)
        b.beam(f"CorbW_Brace_{idx_w}", (x_wall - 8.0, by, 300.0), (x_wall - 74.0, by, 347.0), 10.5, 10.5, mat="ChapelTimber", wear=0.02)
        b.ring_torus(f"CorbW_Scroll_{idx_w}", (x_wall - 28.0, by, 333.0), 10.5, 1.8, mat="Brass", axis="Y", major_segs=16, minor_segs=8)

    #    NW Corner heavy diagonal hip joist & knee brace!
    b.beam("CorbNW_HipJoist", (x_wall - 2.0, -2.0, 349.0), (x_out + 8.0, y_out + 8.0, 349.0), 13.0, 12.0, mat="ChapelTimber", wear=0.02)
    b.beam("CorbNW_HipBrace", (x_wall - 6.0, -6.0, 298.0), (x_wall - 70.0, -70.0, 346.0), 11.5, 11.5, mat="ChapelTimber", wear=0.02)

    # 5. Matching Normandy Dark-Oak & Antique-Bronze Balustrade (Z = 370..473 cm, H = 103 cm!)
    def add_balc_newel(label, nx, ny, hero_corner=False):
        h_post = 103.0
        add_box(b, f"{label}_Post", nx - 6.0, nx + 6.0, ny - 6.0, ny + 6.0, z_top, z_top + h_post, "DarkWood", bevel=0.45)
        add_box(b, f"{label}_Base", nx - 7.0, nx + 7.0, ny - 7.0, ny + 7.0, z_top, z_top + 10.0, "DarkWood", bevel=0.30)
        add_box(b, f"{label}_Collar", nx - 7.0, nx + 7.0, ny - 7.0, ny + 7.0, z_top + h_post - 2.5, z_top + h_post + 0.8, "Brass", bevel=0.18)
        add_box(b, f"{label}_Cap1", nx - 7.6, nx + 7.6, ny - 7.6, ny + 7.6, z_top + h_post + 0.8, z_top + h_post + 4.8, "DarkWood", bevel=0.38)
        add_box(b, f"{label}_Cap2", nx - 5.2, nx + 5.2, ny - 5.2, ny + 5.2, z_top + h_post + 4.8, z_top + h_post + 8.2, "OiledOak", bevel=0.42)
        if hero_corner:
            b.lathe(f"{label}_Finial", (nx, ny, z_top + h_post + 8.2),
                    [(0, 3.2), (3.0, 2.0), (6.5, 3.6), (11.0, 1.5), (14.5, 0.0)], mat="Brass", axis="Z", sides=12)

    # Perimeter newel chain from North wall -> NE -> NW -> West bays -> SW -> South wall return
    post_chain = [
        ("NWall", (-146.0, -6.0), False),
        ("NE",    (-146.0, -118.0), True),
        ("NMid",  (-352.0, -118.0), False),
        ("NW",    (-558.0, -118.0), True),
        ("W1",    (-558.0, 130.0), False),
        ("W2",    (-558.0, 350.0), False),
        ("W3",    (-558.0, 570.0), False),
        ("W4",    (-558.0, 760.0), False),
        ("SW",    (-558.0, 916.0), True),
        ("SWall", (-446.0, 916.0), False),
    ]
    for pname, (px, py), is_corner in post_chain:
        add_balc_newel(f"Newel_{pname}", px, py, hero_corner=is_corner)

    for idx_s in range(len(post_chain) - 1):
        n0, (x0, y0), _ = post_chain[idx_s]
        n1, (x1, y1), _ = post_chain[idx_s + 1]
        v0, v1 = Vector((x0, y0, 0.0)), Vector((x1, y1, 0.0))
        seg_len = (v1 - v0).length
        # Curb (raised 3 cm for water drainage), molded top oak handrail, dual antique-bronze horizontal sub-rails
        b.beam(f"RailCurb_{n0}_{n1}", (x0, y0, z_top + 7.5), (x1, y1, z_top + 7.5), 7.5, 7.0, mat="DarkWood", wear=0.01)
        b.beam(f"RailTop_{n0}_{n1}",  (x0, y0, z_top + 99.5), (x1, y1, z_top + 99.5), 9.6, 6.8, mat="OiledOak", wear=0.01)
        b.beam(f"RailBarHi_{n0}_{n1}", (x0, y0, z_top + 86.0), (x1, y1, z_top + 86.0), 2.4, 2.2, mat="Brass", wear=0.0)
        b.beam(f"RailBarLo_{n0}_{n1}", (x0, y0, z_top + 20.0), (x1, y1, z_top + 20.0), 2.4, 2.2, mat="Brass", wear=0.0)
        # Vertical antique-bronze square balusters every ~18 cm
        n_sp = max(2, int(round(seg_len / 18.0)))
        for k in range(1, n_sp):
            p = v0.lerp(v1, k / n_sp)
            b.beam(f"Bal_{n0}_{n1}_{k}", (p.x, p.y, z_top + 10.0), (p.x, p.y, z_top + 97.0), 2.4, 2.4, mat="Brass", wear=0.0)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


# ==============================================================================
# 2. PRECISION-UPGRADED LUXURY FURNITURE (R4)
# ==============================================================================

def build_bookcase_r4(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_Bookcase", seed=9421, ground_mud_cm=10.0)
    hw, hd = 92.5, 27.0
    add_box(b, "Plinth", -hw - 2, hw + 2, -hd - 2, hd, 0.0, 14.0, "DarkWood", bevel=0.45)
    add_box(b, "PlinthBrass", -hw - 2.3, hw + 2.3, -hd - 2.3, hd, 12.0, 14.0, "Brass", bevel=0.15)
    for sx in (-1, 1):
        x0, x1 = (sx * hw - 7.0, sx * hw) if sx > 0 else (sx * hw, sx * hw + 7.0)
        add_box(b, f"Side_{sx}", x0, x1, -hd, hd, 14.0, 268.0, "DarkWood", bevel=0.35)
        px = sx * (hw - 3.5)
        add_box(b, f"PilBrass_{sx}", px - 1.2, px + 1.2, -hd - 0.8, -hd + 0.5, 20.0, 260.0, "Brass", bevel=0.12)
        # Carved wooden cove corbel brackets beneath top cornice!
        add_box(b, f"Corbel_{sx}", px - 3.2, px + 3.2, -hd - 3.6, -hd + 0.5, 254.0, 266.0, "DarkWood", bevel=0.3)
        add_box(b, f"CorbelGild_{sx}", px - 2.0, px + 2.0, -hd - 4.0, -hd - 2.8, 256.0, 264.0, "Brass", bevel=0.12)
    add_box(b, "CenterDivider", -2.2, 2.2, -hd + 3.0, hd - 4.0, 14.0, 266.0, "DarkWood", bevel=0.25)
    add_box(b, "CenterBrass", -0.9, 0.9, -hd + 2.2, -hd + 3.4, 20.0, 260.0, "Brass", bevel=0.1)
    add_box(b, "BackPanel", -hw + 5, hw - 5, hd - 5.0, hd, 14.0, 268.0, "OiledOak", bevel=0.2)
    for i, z_top in enumerate(BOOKCASE_SHELF_TOPS):
        if i == 0:
            add_box(b, "Shelf_0", -hw + 6.5, hw - 6.5, -hd + 1.0, hd - 4.5, 10.5, z_top, "OiledOak", bevel=0.2)
        else:
            add_box(b, f"Shelf_{i}", -hw + 6.5, hw - 6.5, -hd + 1.5, hd - 4.5, z_top - 3.2, z_top, "OiledOak", bevel=0.25)
            add_box(b, f"ShelfLip_{i}", -hw + 7.0, hw - 7.0, -hd + 0.8, -hd + 2.0, z_top - 2.6, z_top - 0.4, "Brass", bevel=0.12)
            # Brass library catalog label plaques centered in left/right bays!
            for lx in (-44.0, 44.0):
                add_box(b, f"Tag_{i}_{int(lx)}", lx - 6.5, lx + 6.5, -hd + 0.3, -hd + 1.2, z_top - 2.9, z_top - 0.2, "Brass", bevel=0.08)
    add_box(b, "TopDeck", -hw - 3, hw + 3, -hd - 4, hd + 1, 266.0, 275.0, "DarkWood", bevel=0.45)
    add_box(b, "CorniceBrass", -hw - 3.5, hw + 3.5, -hd - 4.5, hd + 1, 273.0, 276.0, "Brass", bevel=0.18)
    add_box(b, "Pediment", -58.0, 58.0, -hd - 2.5, hd - 6.0, 275.0, 286.0, "DarkWood", bevel=0.5)
    b.ring_torus("PedimentRing", (0, -hd - 2.8, 280.5), 6.2, 1.2, mat="Brass", axis="Y", major_segs=18, minor_segs=8)
    b.add_collider((0.0, 0.0, 143.0), (186.0, 56.0, 286.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.24))


def build_staff_rack_r4(out_dir: Path):
    """R4 UPGRADE: Raised interior headroom to 218 cm (total 234 cm) so tallest elemental crowns + tail charms have 20+ cm clearance!"""
    b = AssetBuilder("SM_MagicShop_StaffRack", seed=9422, ground_mud_cm=10.0)
    hw, hd, h_in = 85.0, 28.0, 218.0
    add_box(b, "BasePlinth", -hw - 2, hw + 2, -hd - 2, hd, 0.0, 12.5, "DarkWood", bevel=0.45)
    add_box(b, "BaseBrassTrim", -hw - 2.4, hw + 2.4, -hd - 2.4, hd, 10.5, 12.8, "Brass", bevel=0.15)
    add_box(b, "VelvetPad", -hw + 7, hw - 7, -hd + 5, hd - 8, 12.5, STAFF_RACK_PAD_Z, "VelvetCrimson", bevel=0.25)
    for sx in (-1, 1):
        cx = sx * (hw - 5.0)
        add_box(b, f"Col_{sx}", cx - 5.0, cx + 5.0, -hd + 6, hd, 12.5, h_in, "DarkWood", bevel=0.4)
        add_box(b, f"ColBase_{sx}", cx - 6.2, cx + 6.2, -hd + 4.8, hd + 0.5, 12.5, 24.0, "DarkWood", bevel=0.25)
        add_box(b, f"ColCap_{sx}", cx - 6.2, cx + 6.2, -hd + 4.8, hd + 0.5, h_in - 7.0, h_in, "Brass", bevel=0.2)
    add_box(b, "BackFrame", -hw + 5, hw - 5, 21.0, 26.5, 12.5, h_in, "DarkWood", bevel=0.25)
    add_box(b, "BackVelvet", -hw + 11, hw - 11, 18.0, 21.5, 14.0, h_in - 4.0, "VelvetCrimson", bevel=0.18)
    add_box(b, "TopBeam", -hw - 3, hw + 3, -hd + 2, hd + 1, h_in, h_in + 10.0, "DarkWood", bevel=0.45)
    add_box(b, "TopBrass", -hw - 3.2, hw + 3.2, -hd + 1.8, hd + 1, h_in + 8.8, h_in + 10.6, "Brass", bevel=0.12)
    add_box(b, "TopCrest", -46.0, 46.0, -hd + 6, hd - 4, h_in + 10.0, h_in + 16.5, "DarkWood", bevel=0.4)
    b.ring_torus("CrestEmblem", (0, -hd + 5.5, h_in + 13.2), 4.8, 1.0, mat="Brass", axis="Y", major_segs=18, minor_segs=8)
    add_box(b, "CradleBar", -hw + 8, hw - 8, 8.0, 18.5, 137.0, 144.0, "DarkWood", bevel=0.3)
    add_box(b, "CradleBrass", -hw + 8, hw - 8, 7.3, 8.5, 139.2, 141.6, "Brass", bevel=0.12)
    for i, sx in enumerate(STAFF_RACK_SLOT_XS):
        b.ring_torus(f"ToeRing_{i}", (sx, 0.0, STAFF_RACK_PAD_Z + 1.2), 5.0, 1.0, mat="Brass", axis="Z", major_segs=16, minor_segs=8)
        add_box(b, f"SlotPlaque_{i}", sx - 3.8, sx + 3.8, 17.2, 18.3, h_in - 15.0, h_in - 10.2, "Brass", bevel=0.08)
        for side_arm in (-1, 1):
            ax = sx + side_arm * 4.6
            add_box(b, f"CradleArm_{i}_{side_arm}", ax - 0.9, ax + 0.9, -4.5, 8.5, 139.2, 141.8, "Brass", bevel=0.15)
    b.add_collider((0.0, 0.0, (h_in + 16.0) * 0.5), (172.0, 56.0, h_in + 16.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.24))


def build_counter_r4(out_dir: Path):
    """R4 UPGRADE: Ergonomic 96 cm height (ideal for Apprentice NPC & 1P vitrine view!) + multi-shard crystals + brass scale & scrolls!"""
    b = AssetBuilder("SM_MagicShop_Counter", seed=9424, ground_mud_cm=10.0)
    hw, hd, h_top = 124.0, 40.0, 96.0
    add_box(b, "Base", -hw - 2, hw + 2, -hd - 2, hd + 2, 0.0, 10.0, "DarkWood", bevel=0.4)
    add_box(b, "BaseBrass", -hw - 2.3, hw + 2.3, -hd - 2.3, hd + 2.3, 8.2, 10.2, "Brass", bevel=0.12)
    add_box(b, "FrontWall", -hw, hw, -hd, -hd + 10, 10.0, h_top - 6.0, "DarkWood", bevel=0.35)
    add_box(b, "SideL", -hw, -hw + 12, -hd, hd, 10.0, h_top - 6.0, "DarkWood", bevel=0.35)
    add_box(b, "SideR", hw - 12, hw, -hd, hd, 10.0, h_top - 6.0, "DarkWood", bevel=0.35)
    add_box(b, "ClerkShelfLow", -hw + 10, hw - 10, -hd + 8, hd - 4, 10.0, 14.0, "OiledOak", bevel=0.2)
    add_box(b, "ClerkShelfMid", -hw + 10, hw - 10, -hd + 8, hd - 4, 42.0, 45.5, "OiledOak", bevel=0.2)
    add_box(b, "WingL", -hw, -74, -hd, hd, 68.0, h_top - 6.0, "DarkWood", bevel=0.3)
    add_box(b, "WingR", 74, hw, -hd, hd, 68.0, h_top - 6.0, "DarkWood", bevel=0.3)
    add_box(b, "VitrineBase", -74, 74, -hd + 8, hd, 66.0, 71.5, "DarkWood", bevel=0.2)
    add_box(b, "VitrineVelvet", -72, 72, -hd + 10, hd - 6, 71.5, 73.5, "VelvetCrimson", bevel=0.15)
    add_box(b, "TopWingL", -hw - 3, -72, -hd - 4, hd + 3, h_top - 6.0, h_top, "OiledOak", bevel=0.45)
    add_box(b, "TopWingR", 72, hw + 3, -hd - 4, hd + 3, h_top - 6.0, h_top, "OiledOak", bevel=0.45)
    add_box(b, "TopFrontLip", -72, 72, -hd - 4, -hd + 10, h_top - 6.0, h_top, "OiledOak", bevel=0.35)
    add_box(b, "TopBackLip", -72, 72, hd - 8, hd + 3, h_top - 6.0, h_top, "OiledOak", bevel=0.35)
    add_box(b, "VitrineGlass", -72, 72, -hd + 10, hd - 8, h_top - 3.0, h_top - 0.8, "ChapelGlass", bevel=0.12)
    add_box(b, "VitrineBrassFrame", -74, 74, -hd + 8, -hd + 10.5, h_top - 2.5, h_top + 0.2, "Brass", bevel=0.12)

    for px in (-118, -42, 42, 118):
        add_box(b, f"FrontPil_{px}", px - 4.5, px + 4.5, -hd - 2.0, -hd + 0.5, 10.0, h_top - 7.0, "DarkWood", bevel=0.3)
        add_box(b, f"FrontCap_{px}", px - 5.5, px + 5.5, -hd - 2.6, -hd + 0.5, h_top - 12.0, h_top - 6.5, "Brass", bevel=0.15)
    for gx in (-80, 0, 80):
        add_box(b, f"FrontFrame_{gx}", gx - 30, gx + 30, -hd - 1.4, -hd + 0.2, 20.0, h_top - 18.0, "OiledOak", bevel=0.25)
        b.ring_torus(f"FrontCrest_{gx}", (gx, -hd - 1.8, (20.0 + h_top - 18.0) * 0.5), 11.0, 1.3, mat="Brass", axis="Y", major_segs=18, minor_segs=8)

    # 3 rich multi-shard faceted crystal clusters inside vitrine (seated cleanly on velvet Z=73.5!)
    for cx, h_c, r_c in ((-46, 15, 5.2), (0, 17, 6.2), (46, 14, 4.8)):
        b.lathe(f"CryBase_{cx}", (cx, -6, 73.5), [(0, r_c + 3.2), (2.2, r_c + 2.0)], mat="Brass", axis="Z", sides=8)
        b.lathe(f"CryMain_{cx}", (cx, -6, 75.7), [(0, r_c * 0.62), (h_c * 0.45, r_c), (h_c, 0.0)], mat="CrystalGlow", axis="Z", sides=6)
        b.lathe(f"CrySubA_{cx}", (cx - r_c * 0.55, -8.5, 75.7), [(0, r_c * 0.35), (h_c * 0.32, r_c * 0.48), (h_c * 0.65, 0.0)],
                mat="CrystalGlow", axis="Z", rot_deg=(12, -16, 0), sides=6)
        b.lathe(f"CrySubB_{cx}", (cx + r_c * 0.52, -4.0, 75.7), [(0, r_c * 0.32), (h_c * 0.28, r_c * 0.42), (h_c * 0.56, 0.0)],
                mat="CrystalGlow", axis="Z", rot_deg=(-10, 15, 0), sides=6)

    # Clerk's brass apothecary balance scale (with suspension rods!) & brass inkwell on Right Wing (Z=96.0, off-center so Apprentice sightline is 100% open!)
    b.lathe("ClerkScaleBase", (98, -6, h_top), [(0, 7.5), (2.5, 4.8), (22.0, 1.4)], mat="Brass", axis="Z", sides=12)
    b.beam("ClerkScaleBeam", (82, -6, h_top + 20.5), (114, -6, h_top + 20.5), 1.4, 1.4, mat="Brass", wear=0.0)
    b.beam("ClerkScaleRodL", (82, -6, h_top + 20.5), (82, -6, h_top + 8.8), 0.7, 0.7, mat="Brass", wear=0.0)
    b.beam("ClerkScaleRodR", (114, -6, h_top + 20.5), (114, -6, h_top + 8.8), 0.7, 0.7, mat="Brass", wear=0.0)
    b.lathe("ClerkScalePanL", (82, -6, h_top + 8.0), [(0, 6.2), (1.8, 7.0)], mat="Brass", axis="Z", sides=12)
    b.lathe("ClerkScalePanR", (114, -6, h_top + 8.0), [(0, 6.2), (1.8, 7.0)], mat="Brass", axis="Z", sides=12)
    b.lathe("ClerkInkwell", (92, 18, h_top), [(0, 4.2), (4.5, 3.6), (7.0, 2.0)], mat="Brass", axis="Z", sides=10)
    b.beam("ClerkQuill", (92, 18, h_top + 4.0), (102, 24, h_top + 22.0), 0.8, 0.8, mat="Linen", wear=0.0)

    b.add_collider((0.0, 0.0, h_top * 0.5), (252.0, 84.0, h_top))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_exec_desk_r4(out_dir: Path):
    """R4 UPGRADE: Planar-UV gold-tooled green leather blotter + antique brass desk lamp + inkstand & scrolls!"""
    b = AssetBuilder("SM_MagicShop_ExecDesk", seed=9427, ground_mud_cm=8.0)
    hw, hd = 110.0, 52.0
    for side, (x0, x1) in (("L", (-106, -44)), ("R", (44, 106))):
        add_box(b, f"PedBase_{side}", x0 - 2, x1 + 2, -hd + 2, hd - 2, 0.0, 8.0, "DarkWood", bevel=0.4)
        add_box(b, f"PedBaseB_{side}", x0 - 2.3, x1 + 2.3, -hd + 1.8, hd - 1.8, 6.4, 8.2, "Brass", bevel=0.12)
        add_box(b, f"PedBody_{side}", x0, x1, -hd + 4, hd - 4, 8.0, 72.0, "DarkWood", bevel=0.35)
        for di, (z0, z1) in enumerate(((12, 30), (32, 50), (52, 68))):
            add_box(b, f"Drawer_{side}_{di}", x0 + 5, x1 - 5, hd - 4.5, hd - 2.5, z0, z1, "OiledOak", bevel=0.22)
            b.beam(f"Handle_{side}_{di}", (0.5 * (x0 + x1) - 8, hd - 1.5, 0.5 * (z0 + z1)),
                   (0.5 * (x0 + x1) + 8, hd - 1.5, 0.5 * (z0 + z1)), 1.5, 1.5, mat="Brass", wear=0.0)
        add_box(b, f"VisPanel_{side}", x0 + 6, x1 - 6, -hd + 2.5, -hd + 4.5, 14, 66, "OiledOak", bevel=0.25)
    add_box(b, "Modesty", -44, 44, -hd + 4, -hd + 10, 12.0, 72.0, "DarkWood", bevel=0.3)
    add_box(b, "ModestyPanel", -36, 36, -hd + 2.5, -hd + 4.5, 18.0, 66.0, "OiledOak", bevel=0.25)
    b.ring_torus("ModestyCrest", (0, -hd + 2.0, 42.0), 12.0, 1.3, mat="Brass", axis="Y", major_segs=18, minor_segs=8)
    add_box(b, "CenterDrawer", -44, 44, -hd + 10, hd - 4, 58.0, 72.0, "DarkWood", bevel=0.25)
    b.beam("CenterHandle", (-8, hd - 2.5, 65.0), (8, hd - 2.5, 65.0), 1.5, 1.5, mat="Brass", wear=0.0)

    add_box(b, "DeskTop", -hw, hw, -hd, hd, 72.0, 77.6, "DarkWood", bevel=0.55)
    add_box(b, "DeskBrassEdge", -hw - 0.5, hw + 0.5, -hd - 0.5, hd + 0.5, 73.8, 75.6, "Brass", bevel=0.14)
    # Exact 0..1 planar UV gold-tooled green leather blotter!
    add_planar_uv_quad_box(b, "LeatherBlotter", (0.0, 0.0, 77.7), (196.0, 84.0, 0.65), "LeatherGreen")

    # Antique Brass Arcane Desk Lamp at back-left corner (-84, -28, 78.0) + Inkstand & Wax Seal at (78, 22, 78.0) + Scrolls!
    b.lathe("DeskLampBase", (-86, -28, 78.0), [(0, 9.5), (3, 8.2), (6, 4.5), (26, 2.2), (30, 5.0)], mat="Brass", axis="Z", sides=14)
    b.lathe("DeskLampCrystal", (-86, -28, 108.0), [(0, 4.8), (8, 6.2), (14, 0.0)], mat="CrystalGlow", axis="Z", sides=8)
    b.lathe("DeskLampShade", (-86, -28, 114.0), [(0, 14.5), (8, 10.0), (12, 3.5)], mat="Brass", axis="Z", sides=16)
    b.lathe("DeskInkwell", (80, 22, 78.0), [(0, 4.5), (5, 3.8), (7.5, 2.0)], mat="Brass", axis="Z", sides=10)
    b.beam("DeskQuill", (80, 22, 82.0), (92, 28, 101.0), 0.9, 0.9, mat="Linen", wear=0.0)
    b.lathe("DeskWaxSeal", (64, 24, 78.0), [(0, 2.8), (2.5, 1.5), (8.5, 2.4), (10, 0.0)], mat="Brass", axis="Z", sides=10)
    # Rolled parchment scrolls neatly tied with brass rings at right-front corner (82, -26, 78.0)
    for si, (sx, sy, sz, rotz) in enumerate(((82, -26, 80.4, 14), (86, -18, 80.4, -10), (84, -22, 84.2, 4))):
        b.lathe(f"DeskScroll_{si}", (sx, sy, sz), [(-15, 2.4), (15, 2.4)], mat="Linen", axis="X", rot_deg=(0, 0, rotz), sides=10, cap_mat="Linen")
        b.lathe(f"DeskScrollB_{si}", (sx, sy, sz), [(-1.2, 2.65), (1.2, 2.65)], mat="Brass", axis="X", rot_deg=(0, 0, rotz), sides=10)

    b.add_collider((0.0, 0.0, 39.0), (220.0, 104.0, 78.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.24))


def build_archmage_chair_r4(out_dir: Path):
    """R4 UPGRADE: Brass upholstery nailhead studs, curved wing scroll trims, diamond backrest tufting buttons."""
    b = AssetBuilder("SM_MagicShop_ArchmageChair", seed=9428, ground_mud_cm=6.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = sx * 31.0, sy * 29.0
            b.lathe(f"Leg_{sx}_{sy}", (lx, ly, 0.0), [(0, 2.2), (4, 3.0), (14, 2.5), (26, 4.0), (36, 3.2), (43, 4.2)], mat="DarkWood", axis="Z", sides=10)
            b.lathe(f"Foot_{sx}_{sy}", (lx, ly, 0.0), [(0, 2.6), (5.0, 3.3)], mat="Brass", axis="Z", sides=10)
    add_box(b, "SeatFrame", -35, 35, -33, 33, 39.0, 45.0, "DarkWood", bevel=0.45)
    add_box(b, "SeatCushion", -32, 32, -31, 29, 44.0, 52.5, "VelvetCrimson", bevel=1.8)
    for sx in (-1, 1):
        add_box(b, f"ArmPost_{sx}", sx * 33 - 3, sx * 33 + 3, -28, -22, 44.0, 67.0, "DarkWood", bevel=0.35)
        add_box(b, f"ArmRail_{sx}", sx * 33 - 4, sx * 33 + 4, -30, 31, 65.0, 70.5, "DarkWood", bevel=0.5)
        add_box(b, f"ArmPad_{sx}", sx * 33 - 3.5, sx * 33 + 3.5, -24, 22, 70.0, 73.0, "VelvetCrimson", bevel=0.7)
        add_box(b, f"BackPost_{sx}", sx * 33 - 4, sx * 33 + 4, 26.0, 35.0, 44.0, 128.0, "DarkWood", bevel=0.4)
        add_box(b, f"Wing_{sx}", sx * 33 - 3.5, sx * 33 + 3.5, 14.0, 28.0, 70.0, 122.0, "VelvetCrimson", bevel=0.9)
        # Brass upholstery studs along chair cheek wings!
        for sz in (76, 86, 96, 106, 116):
            b.rivet((sx * 33.0, 13.8, sz), axis="Y", radius_cm=1.1, height_cm=0.9, mat="Brass")
    add_box(b, "BackPanelWood", -34, 34, 31.0, 36.0, 46.0, 126.0, "DarkWood", bevel=0.4)
    add_box(b, "BackCushion", -30, 30, 23.0, 32.0, 50.0, 124.0, "VelvetCrimson", bevel=1.6)
    # Gilded Chesterfield tuft buttons on crimson velvet backrest
    for bx, bz in ((-14, 72), (14, 72), (0, 88), (-14, 104), (14, 104)):
        b.rivet((bx, 22.8, bz), axis="Y", radius_cm=1.4, height_cm=0.9, mat="Brass")
    add_box(b, "BackCrest", -36, 36, 27.0, 36.5, 124.0, 132.0, "DarkWood", bevel=0.6)
    add_box(b, "BackCrestArch", -22, 22, 27.5, 36.0, 131.0, 137.0, "DarkWood", bevel=0.5)
    b.ring_torus("ChairFinial", (0, 31.5, 139.0), 5.8, 1.2, mat="Brass", axis="Y", major_segs=18, minor_segs=8)
    b.add_collider((0.0, 0.0, 68.0), (78.0, 74.0, 142.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_guest_chair_r4(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_GuestChair", seed=9429, ground_mud_cm=6.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = sx * 26.0, sy * 24.0
            b.lathe(f"Leg_{sx}_{sy}", (lx, ly, 0.0), [(0, 2.0), (14, 2.4), (32, 3.4), (42, 3.8)], mat="DarkWood", axis="Z", sides=10)
            b.lathe(f"Foot_{sx}_{sy}", (lx, ly, 0.0), [(0, 2.3), (4.2, 2.9)], mat="Brass", axis="Z", sides=10)
    add_box(b, "SeatFrame", -29, 29, -27, 27, 38.0, 44.0, "DarkWood", bevel=0.4)
    add_box(b, "SeatCush", -26, 26, -25, 24, 43.0, 49.5, "VelvetCrimson", bevel=1.5)
    for sx in (-1, 1):
        add_box(b, f"ArmP_{sx}", sx * 28 - 2.5, sx * 28 + 2.5, -22, -17, 43.0, 64.0, "DarkWood", bevel=0.3)
        add_box(b, f"ArmR_{sx}", sx * 28 - 3.2, sx * 28 + 3.2, -24, 26, 62.0, 66.5, "DarkWood", bevel=0.4)
        add_box(b, f"BackP_{sx}", sx * 28 - 3, sx * 28 + 3, 21.0, 28.0, 43.0, 96.0, "DarkWood", bevel=0.35)
    add_box(b, "BackRailTop", -29, 29, 21.0, 28.5, 91.0, 98.0, "DarkWood", bevel=0.5)
    add_box(b, "BackCush", -24, 24, 18.5, 25.5, 50.0, 91.0, "VelvetCrimson", bevel=1.3)
    for bx in (-12, 0, 12):
        b.rivet((bx, 18.3, 72.0), axis="Y", radius_cm=1.1, height_cm=0.8, mat="Brass")
    b.add_collider((0.0, 0.0, 49.0), (66.0, 62.0, 98.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_astrolabe_r4(out_dir: Path):
    """R4 UPGRADE: 12 Horizon degree studs, 4 brass compass cardinal finials (N/E/S/W), ringed Saturn planet!"""
    b = AssetBuilder("SM_MagicShop_Astrolabe", seed=9432, ground_mud_cm=8.0)
    b.lathe("PlinthStone", (0, 0, 0.0), [(0, 56), (12, 54), (16, 46), (22, 44)], mat="RuinStoneGray", axis="Z", sides=8)
    b.lathe("PlinthWalnut", (0, 0, 22.0), [(0, 43), (44, 39), (48, 44), (54, 44)], mat="DarkWood", axis="Z", sides=8)
    b.lathe("CompassPlaque", (0, 0, 74.0), [(0, 41), (2.5, 40)], mat="Brass", axis="Z", sides=16)
    cz = 148.0
    for k in range(4):
        ang = math.radians(k * 90 + 45)
        ca, sa = math.cos(ang), math.sin(ang)
        pts = [(28 * ca, 28 * sa, 76.0), (46 * ca, 46 * sa, 96.0), (58 * ca, 58 * sa, 122.0), (58 * ca, 58 * sa, cz)]
        b.sweep_section(f"CradleLeg_{k}", pts, [(-2.2, -2.2), (2.2, -2.2), (2.2, 2.2), (-2.2, 2.2)], mat="Brass")
        b.beam(f"CradleStrut_{k}", (14 * ca, 14 * sa, 76.0), (42 * ca, 42 * sa, 108.0), 2.4, 2.4, mat="Brass", wear=0.0)
    b.lathe("SupportPin", (0, 0, 76.0), [(0, 11), (10, 7), (18, 9), (24, 4.5)], mat="Brass", axis="Z", sides=14)
    b.ring_torus("HorizonRing", (0, 0, cz), 58.0, 2.8, mat="Brass", axis="Z", major_segs=36, minor_segs=10)
    # 12 engraved brass zodiac studs + 4 cardinal compass spires around Horizon Ring!
    for i in range(12):
        a = math.radians(i * 30)
        b.rivet((58.0 * math.cos(a), 58.0 * math.sin(a), cz + 2.6), axis="Z", radius_cm=1.5, height_cm=1.2, mat="Brass")
    for i in range(4):
        a = math.radians(i * 90)
        b.lathe(f"Cardinal_{i}", (60.5 * math.cos(a), 60.5 * math.sin(a), cz), [(-2, 1.8), (6, 2.2), (12, 0.0)], mat="Brass", axis="Z", sides=8)
    b.ring_torus("MeridianRing", (0, 0, cz), 53.5, 2.4, mat="Brass", axis="Y", rot_deg=(0, 0, 18), major_segs=34, minor_segs=10)
    b.ring_torus("ColureRing",   (0, 0, cz), 49.0, 2.0, mat="Brass", axis="X", rot_deg=(0, 0, 18), major_segs=32, minor_segs=10)
    b.ring_torus("EclipticBand", (0, 0, cz), 44.5, 3.2, mat="Brass", axis="Z", rot_deg=(23.5, 0, 18), major_segs=34, minor_segs=10)
    b.ring_torus("EquatorRing",  (0, 0, cz), 38.5, 1.8, mat="Steel", axis="Z", rot_deg=(-23.5, 0, 18), major_segs=30, minor_segs=8)
    b.ring_torus("InnerTropic",  (0, 0, cz), 31.0, 1.4, mat="Brass", axis="Y", rot_deg=(23.5, 35, 18), major_segs=26, minor_segs=8)

    tilt_m = Euler((math.radians(23.5), 0.0, math.radians(18.0)), "XYZ").to_matrix()
    p_lo = Vector((0, 0, cz)) + tilt_m @ Vector((0, 0, -64.0))
    p_hi = Vector((0, 0, cz)) + tilt_m @ Vector((0, 0, 74.0))
    b.beam("PolarAxis", tuple(p_lo), tuple(p_hi), 2.4, 2.4, mat="Steel", wear=0.0)
    b.lathe("AxisSpear", tuple(p_hi), [(-6, 4.5), (0, 2.2), (10, 0.0)], mat="Brass", axis="Z", rot_deg=(23.5, 0, 18), sides=10)
    add_poly_sphere(b, "SunCore", (0, 0, cz), 10.5, "CrystalGlow", rings=12, segs=18)
    b.ring_torus("SunRing", (0, 0, cz), 14.5, 1.0, mat="Brass", axis="Z", rot_deg=(23.5, 0, 18), major_segs=22, minor_segs=8)
    for pi, (r_orb, ang_deg, r_pl, mat_pl) in enumerate((
        (21.0, 35, 3.0, "Brass"), (28.0, 150, 4.2, "CrystalGlow"), (35.0, 255, 3.6, "Steel"), (41.0, 320, 4.6, "Brass"),
    )):
        a = math.radians(ang_deg)
        p_pl = Vector((0, 0, cz)) + tilt_m @ Vector((r_orb * math.cos(a), r_orb * math.sin(a), 0.0))
        b.beam(f"OrbitArm_{pi}", (0, 0, cz), tuple(p_pl), 1.0, 1.0, mat="Brass", wear=0.0)
        add_poly_sphere(b, f"Planet_{pi}", tuple(p_pl), r_pl, mat_pl, rings=8, segs=14)
        if pi == 3:  # Saturn ring around outer brass planet!
            b.ring_torus("SaturnRing", tuple(p_pl), 8.2, 0.7, mat="Brass", axis="Z", rot_deg=(26, -12, 18), major_segs=20, minor_segs=6)
    b.add_collider((0.0, 0.0, 110.0), (118.0, 118.0, 220.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.28))


# ==============================================================================
# 3. NEW REPAIRED WALL DECOR, ROLLING LADDER & 2F BRASS TELESCOPE!
# ==============================================================================

def build_wall_decor_r4(out_dir: Path):
    """Luxury interior storytelling accents strictly flush on walls & floors (ZERO clip / ZERO float!):
      - 4 Gilded Framed Celestial Star Charts on open 1F/2F wall bays
      - 1F Rolling Walnut Library Ladder hooked cleanly onto Bookcase W1 rail
      - 2F Brass Observatory Telescope on Carved Walnut Tripod beside East window E2N
    """
    b = AssetBuilder("SM_MagicShop_WallDecor", seed=9440, ground_mud_cm=0.0, is_wall_mounted=True)

    def add_gilded_chart(tag, loc, rot_deg, w=94.0, h=114.0):
        b.push_xform(loc_cm=loc, rot_deg=rot_deg)
        hw, hh = w * 0.5, h * 0.5
        add_box(b, f"{tag}_Top", -hw, hw, -4.5, 0.0, hh - 6.5, hh, "DarkWood", bevel=0.35)
        add_box(b, f"{tag}_Bot", -hw, hw, -4.5, 0.0, -hh, -hh + 6.5, "DarkWood", bevel=0.35)
        add_box(b, f"{tag}_L", -hw, -hw + 6.5, -4.5, 0.0, -hh + 6.5, hh - 6.5, "DarkWood", bevel=0.35)
        add_box(b, f"{tag}_R", hw - 6.5, hw, -4.5, 0.0, -hh + 6.5, hh - 6.5, "DarkWood", bevel=0.35)
        add_box(b, f"{tag}_GildT", -hw + 6, hw - 6, -3.2, -1.0, hh - 8.2, hh - 6.2, "Brass", bevel=0.12)
        add_box(b, f"{tag}_GildB", -hw + 6, hw - 6, -3.2, -1.0, -hh + 6.2, -hh + 8.2, "Brass", bevel=0.12)
        add_planar_uv_quad_box(b, f"{tag}_Chart", (0.0, -1.6, 0.0), (w - 13.0, 1.4, h - 13.0), "RuinStarChart")
        b.pop_xform()

    # 1. 4 Gilded Celestial Star Charts mounted strictly flush against interior wall surfaces (Y_IN1=896, W_IN=416)!
    add_gilded_chart("Chart_1F_StairE", (415.8, 645.0, 268.0), (0.0, 0.0, -90.0), w=92.0, h=110.0)
    add_gilded_chart("Chart_2F_SouthL", (-348.0, 895.8, 550.0), (0.0, 0.0, 0.0), w=84.0, h=106.0)
    add_gilded_chart("Chart_2F_SouthR", (-52.0, 895.8, 550.0), (0.0, 0.0, 0.0), w=96.0, h=116.0)
    add_gilded_chart("Chart_2F_East",   (415.8, 428.0, 550.0), (0.0, 0.0, -90.0), w=84.0, h=104.0)

    # 2. 1F Rolling Walnut Library Ladder hooked cleanly onto Bookcase W1 cornice (-352, 200..244, Z=272) -> floor Z=0.0!
    # Bookcase W1 front face is X = -352.5, cornice rail at X = -352, Z = 272; ladder base at X = -316, Z = 0.0 (100+ cm clear of Lectern!)
    for ly in (202.0, 242.0):
        b.beam(f"LibLadRail_{int(ly)}", (-316.0, ly, 0.0), (-351.0, ly, 272.0), 4.2, 6.8, mat="DarkWood", wear=0.0)
        b.ring_torus(f"LibLadHook_{int(ly)}", (-351.0, ly, 272.5), 3.6, 0.9, mat="Brass", axis="Y", major_segs=14, minor_segs=6)
    for k in range(1, 9):
        t = k / 9.0
        lx = -316.0 + t * (-351.0 - (-316.0))
        lz = t * 272.0
        b.beam(f"LibLadRung_{k}", (lx, 202.0, lz), (lx, 242.0, lz), 3.6, 2.8, mat="OiledOak", wear=0.0)
        b.beam(f"LibLadRod_{k}", (lx + 1.8, 202.0, lz - 2.2), (lx + 1.8, 242.0, lz - 2.2), 0.9, 0.9, mat="Brass", wear=0.0)

    # 3. 2F Hero Accent: Brass Observatory Spyglass Telescope on Carved Walnut Tripod at (362, 294, 370) aimed East out E2N!
    tx, ty, tz = 362.0, 294.0, Z_2F
    for k in range(3):
        a = math.radians(k * 120 + 25)
        fx, fy = tx + 30.0 * math.cos(a), ty + 30.0 * math.sin(a)
        b.beam(f"TeleLeg_{k}", (fx, fy, tz), (tx + 5.0 * math.cos(a), ty + 5.0 * math.sin(a), tz + 114.0), 3.4, 3.4, mat="DarkWood", wear=0.0)
        b.lathe(f"TeleFoot_{k}", (fx, fy, tz), [(0, 2.4), (5.5, 2.2)], mat="Brass", axis="Z", sides=8)
    b.lathe("TeleHub", (tx, ty, tz + 110.0), [(0, 7.5), (8, 7.5), (14, 4.5), (22, 4.5)], mat="Brass", axis="Z", sides=14)
    # Pivoted brass telescope tube aimed slightly upward (+14 deg) out East window E2N (+X)!
    b.push_xform(loc_cm=(tx, ty, tz + 132.0), rot_deg=(0.0, -14.0, 0.0))
    b.lathe("TeleTube", (0, 0, 0), [(-36, 2.0), (-26, 2.6), (-24, 4.2), (24, 5.8), (44, 7.2), (48, 7.8)], mat="Brass", axis="X", sides=18)
    b.lathe("TeleLens", (46, 0, 0), [(0, 6.8), (1.5, 6.8)], mat="ChapelGlass", axis="X", sides=16, cap_mat="ChapelGlass")
    b.lathe("TeleFind", (6, 0, 10.5), [(-12, 1.4), (16, 2.0)], mat="Brass", axis="X", sides=12)
    b.beam("TeleFindM1", (-4, 0, 5.0), (-4, 0, 10.5), 1.4, 1.4, mat="Brass", wear=0.0)
    b.beam("TeleFindM2", (14, 0, 5.5), (14, 0, 10.5), 1.4, 1.4, mat="Brass", wear=0.0)
    b.pop_xform()

    b.add_collider((tx, ty, tz + 68.0), (66.0, 66.0, 136.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


# ==============================================================================
# 4. FULL-ASSEMBLY 3D ZERO-FLOAT & COLLISION VERIFIER + 6-VIEW R4 RENDERS
# ==============================================================================

REPAIRED_PLACEMENTS = [
    ("SM_MagicShop_Shell",      (0, 0, 0), 0.0),
    ("SM_MagicShop_Floors",     (0, 0, 0), 0.0),
    ("SM_MagicShop_Roof",       (0, 0, 0), 0.0),
    ("SM_MagicShop_Stair",      (0, 0, 0), 0.0),
    ("SM_MagicShop_Joinery",    (0, 0, 0), 0.0),
    ("SM_MagicShop_WallDecor",  (0, 0, 0), 0.0),
    ("SM_MagicShop_Balcony",    (0, 0, 0), 0.0),
    # 1F Bookcases, StaffRacks, OctagonStand, Counter, Lectern, Credenza
    ("SM_MagicShop_Bookcase",   (-383.0, 185.0, 0.0), 90.0),
    ("SM_MagicShop_Bookcase",   (-383.0, 415.0, 0.0), 90.0),
    ("SM_MagicShop_Bookcase",   (-295.0, 863.0, 0.0), 0.0),
    ("SM_MagicShop_Bookcase",   (-100.0, 863.0, 0.0), 0.0),
    ("SM_MagicShop_StaffRack",  (383.0, 210.0, 0.0), -90.0),
    ("SM_MagicShop_OctagonStand", (165.0, 285.0, 0.0), 0.0),
    ("SM_MagicShop_Counter",    (-55.0, 625.0, 0.0), 0.0),
    ("SM_MagicShop_Lectern",    (-182.0, 305.0, 0.0), 35.0),
    ("SM_MagicShop_Credenza",   (-384.0, 674.0, 0.0), 90.0),
    # 2F Office (R7: Astrolabe deleted; ExecDesk + ArchmageChair against North wall facing South toward stairs; Reception Salon directly in front!)
    ("SM_MagicShop_Bookcase",   (-383.0, 185.0, 370.0), 90.0),
    ("SM_MagicShop_Bookcase",   (-383.0, 665.0, 370.0), 90.0),
    ("SM_MagicShop_Credenza",   (384.0, 112.0, 370.0), -90.0),
    ("SM_MagicShop_ExecDesk",   (0.0, 200.0, 370.0), 180.0),
    ("SM_MagicShop_ArchmageChair", (0.0, 74.0, 370.0), 180.0),
    ("SM_MagicShop_RoundTable", (0.0, 465.0, 370.0), 0.0),
    ("SM_MagicShop_Chaise",     (-118.0, 465.0, 370.0), 90.0),
    ("SM_MagicShop_GuestChair", (108.0, 418.0, 370.0), -72.0),
    ("SM_MagicShop_GuestChair", (108.0, 512.0, 370.0), -108.0),
    # 4 Chandeliers STRICTLY bolted to 1F coffer ceiling (Z=352) & 2F TrussTie beams (Y=480/255, Z=692)!
    ("SM_MagicShop_Chandelier", (0.0, 248.0, 352.0), 0.0),
    ("SM_MagicShop_Chandelier", (-55.0, 625.0, 352.0), 0.0),
    ("SM_MagicShop_Chandelier", (0.0, 255.0, 692.0), 0.0),
    ("SM_MagicShop_Chandelier", (0.0, 480.0, 692.0), 0.0),
]


def import_placed(by_name, name, loc_cm, yaw_ue_deg):
    fp = by_name[name]["lods"][0]["file"]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=fp)
    added = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    # UE (X, Y, Z) -> Blender (X/100, -Y/100, Z/100); UE +Yaw (CW from +Z) = Blender -Yaw!
    for o in added:
        o.location = Vector((loc_cm[0] / 100.0, -loc_cm[1] / 100.0, loc_cm[2] / 100.0))
        o.rotation_euler = Euler((0.0, 0.0, math.radians(-yaw_ue_deg)), "XYZ")
    return added


def verify_repaired_assembly(by_name):
    clear_scene()
    for name, loc, yaw in REPAIRED_PLACEMENTS:
        import_placed(by_name, name, loc, yaw)
    bpy.context.view_layer.update()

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
    print(f"CONNECTIVITY_CHECK Repaired_FullAssembly: total_islands={m_i} floating={len(floating)}")
    if floating:
        for idx, oname, box in floating[:20]:
            print(f"  FLOATING_ISLAND #{idx} ({oname}): X=[{box[0]},{box[1]}] Y=[{box[2]},{box[3]}] Z=[{box[4]},{box[5]}]")
        raise RuntimeError(f"Repaired_FullAssembly has {len(floating)} floating islands!")

    # Verify NPC station capsules (radius 34 cm, height 175 cm) have ZERO obstacle collision!
    stations = [
        ("1F_Apprentice_Counter", (-55.0, 728.0, 0.0), 34.0, 175.0),
        ("2F_Archmage_Office",    (82.0, 106.0, 370.0), 34.0, 175.0),
        ("2F_Balcony_Doorway",    (-428.0, 404.0, 370.0), 32.0, 175.0),
        ("2F_Balcony_WestMid",    (-502.0, 404.0, 370.0), 34.0, 175.0),
        ("2F_Balcony_NWCorner",   (-502.0, -58.0, 370.0), 34.0, 175.0),
        ("2F_Balcony_NorthWing",  (-260.0, -60.0, 370.0), 34.0, 175.0),
    ]
    for s_name, (sx, sy, sz), s_rad, s_h in stations:
        hits = []
        for oname, x0, x1, y0, y1, z0, z1 in islands:
            if z1 <= sz + 2.0 or z0 >= sz + s_h:  # floor/rug below or ceiling above
                continue
            if x1 >= sx - s_rad and x0 <= sx + s_rad and y1 >= sy - s_rad and y0 <= sy + s_rad:
                hits.append(f"{oname} X=[{x0:.0f},{x1:.0f}] Y=[{y0:.0f},{y1:.0f}] Z=[{z0:.0f},{z1:.0f}]")
        print(f"NPC_STATION_CHECK {s_name} @ ({sx},{sy},{sz}): overlaps={len(hits)}")
        if hits:
            for h in hits[:10]:
                print(f"  OVERLAP: {h}")
            raise RuntimeError(f"NPC station {s_name} obstructed by {len(hits)} islands!")


def apply_r4_preview_mats():
    tex_dir = PROJECT / "SourceAssets/HillsVillageMagicShop/Textures"
    tex_map = {
        "HerringboneWalnut": tex_dir / "T_MagicFloor_Walnut_Color.png",
        "VelvetCrimson": tex_dir / "T_MagicVelvet_Crimson_Color.png",
        "CarpetRunner": tex_dir / "T_MagicCarpet_Runner_Color.png",
        "CarpetSapphire": tex_dir / "T_MagicCarpet_Sapphire_Color.png",
        "CarpetCelestial": tex_dir / "T_MagicCarpet_Celestial_Color.png",
        "LeatherGreen": tex_dir / "T_MagicDeskBlotter_Green_Color.png",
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
            bsdf.inputs["Metallic"].default_value = 0.90
            bsdf.inputs["Roughness"].default_value = 0.26
        elif k == "CrystalGlow":
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.78, 0.34, 1.0)
            bsdf.inputs["Emission Strength"].default_value = 2.6
            bsdf.inputs["Roughness"].default_value = 0.14
        elif k == "ChapelGlass":
            bsdf.inputs["Base Color"].default_value = (0.58, 0.66, 0.72, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.12
            bsdf.inputs["Alpha"].default_value = 0.42
        else:
            bsdf.inputs["Roughness"].default_value = 0.52 if k != "HerringboneWalnut" else 0.36
        if k in tex_map and tex_map[k].exists():
            img = bpy.data.images.load(str(tex_map[k]), check_existing=True)
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = img
            nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def render_r4_reviews(by_name):
    clear_scene()
    for name, loc, yaw in REPAIRED_PLACEMENTS:
        import_placed(by_name, name, loc, yaw)
    import_placed(by_name, "SM_MagicShop_DoorLeaf_L", (-84.5, 12.0, 0.0), 90.0)
    import_placed(by_name, "SM_MagicShop_DoorLeaf_R", (84.5, 12.0, 0.0), 90.0)
    apply_r4_preview_mats()
    cam = setup_render(1280, 800, transparent=False)

    # Warm chandelier interior fill lights
    for lname, lloc, energy in (
        ("L1N", (0.0, -2.5, 2.8), 220.0),
        ("L1S", (-0.55, -6.2, 2.8), 220.0),
        ("L2O", (-1.85, -4.8, 6.2), 260.0),
        ("L2A", (1.6, -2.6, 6.2), 240.0),
    ):
        ld = bpy.data.lights.new(lname, type="POINT")
        ld.energy = energy
        ld.color = (1.0, 0.88, 0.70)
        lo = bpy.data.objects.new(lname, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(lloc)

    # 1. Repaired Exterior (check rose window frame, corner quoins, leaded glass!)
    aim_camera(cam, (-11.2, 13.5, 8.2), (0.0, -4.4, 4.3), lens=36.0)
    bpy.context.scene.render.filepath = str(REVIEW_R4 / "R4_Repaired_Exterior.png")
    bpy.ops.render.render(write_still=True)

    # Refresh 256x256 transparent UI icon
    bpy.context.scene.render.resolution_x = 256
    bpy.context.scene.render.resolution_y = 256
    bpy.context.scene.render.film_transparent = True
    bpy.context.scene.render.image_settings.color_mode = "RGBA"
    aim_camera(cam, (-12.5, 14.5, 9.2), (0.0, -4.5, 4.4), lens=38.0)
    bpy.context.scene.render.filepath = str(UI_ICON_PATH)
    bpy.ops.render.render(write_still=True)
    bpy.context.scene.render.resolution_x = 1280
    bpy.context.scene.render.resolution_y = 800
    bpy.context.scene.render.film_transparent = False
    bpy.context.scene.render.image_settings.color_mode = "RGB"

    # 2. 1F Entry looking in (ornate runner, dark-walnut coffered ceiling, 96 cm vitrine counter, Apprentice station!)
    aim_camera(cam, (0.0, -0.6, 1.75), (-0.4, -5.8, 1.35), lens=24.0)
    bpy.context.scene.render.filepath = str(REVIEW_R4 / "R4_Repaired_1F_EntryCounter.png")
    bpy.ops.render.render(write_still=True)

    # 3. 1F Wide Library + Staff Gallery + Ladder + Stairs
    aim_camera(cam, (-1.8, -5.0, 1.85), (2.2, -2.5, 1.45), lens=24.0)
    bpy.context.scene.render.filepath = str(REVIEW_R4 / "R4_Repaired_1F_StaffGallery.png")
    bpy.ops.render.render(write_still=True)

    # 4. 2F Archmage Executive Office (sapphire carpet, gold-tooled desk, angled throne, Archmage station, star charts!)
    aim_camera(cam, (0.4, -2.2, 5.45), (-1.9, -5.2, 4.65), lens=24.0)
    bpy.context.scene.render.filepath = str(REVIEW_R4 / "R4_Repaired_2F_ArchmageOffice.png")
    bpy.ops.render.render(write_still=True)

    # 5. 2F Astrolabe Observatory + Brass Telescope + Reading Nook
    aim_camera(cam, (-0.8, -6.2, 5.45), (2.4, -2.7, 4.85), lens=26.0)
    bpy.context.scene.render.filepath = str(REVIEW_R4 / "R4_Repaired_2F_AstrolabeTelescope.png")
    bpy.ops.render.render(write_still=True)

    # 6. 2F Looking UP at Chandeliers bolted cleanly to TrussTie_255 & TrussTie_480!
    aim_camera(cam, (0.0, -7.2, 5.1), (-0.2, -3.5, 7.2), lens=24.0)
    bpy.context.scene.render.filepath = str(REVIEW_R4 / "R4_Repaired_2F_ChandeliersRoof.png")
    bpy.ops.render.render(write_still=True)
    print(f"Rendered 6 R4 review shots -> {REVIEW_R4} & refreshed UI icon -> {UI_ICON_PATH}")


def main():
    mpath = OUT_ROOT / "model-manifest.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8"))

    rebuilt = {}
    targets = [
        ("Architecture", True,  build_repaired_shell_r4),
        ("Architecture", True,  build_repaired_floors_r4),
        ("Architecture", True,  build_repaired_roof_r4),
        ("Architecture", True,  build_repaired_stair_r4),
        ("Architecture", False, build_repaired_joinery_r4),
        ("Architecture", True,  build_balcony_r8),
        ("Architecture", False, lambda d: build_door_leaf_r4(d, "L")),
        ("Architecture", False, lambda d: build_door_leaf_r4(d, "R")),
        ("Architecture", False, lambda d: build_balcony_door_leaf_r8(d, "L")),
        ("Architecture", False, lambda d: build_balcony_door_leaf_r8(d, "R")),
        ("Architecture", False, build_wall_decor_r4),
        ("Fixtures",     False, build_bookcase_r4),
        ("Fixtures",     False, build_staff_rack_r4),
        ("Fixtures",     False, build_counter_r4),
        ("Fixtures",     False, build_exec_desk_r4),
        ("Fixtures",     False, build_archmage_chair_r4),
        ("Fixtures",     False, build_guest_chair_r4),
        ("Fixtures",     False, build_astrolabe_r4),
    ]
    for subdir, complex_col, fn in targets:
        clear_scene()
        out_sub = EXCHANGE_DIR / subdir
        info = fn(out_sub)
        info["dest_subdir"] = subdir
        info["complex_collision"] = complex_col
        if subdir == "Fixtures" and abs(info["bounds_min_cm"][2]) > 0.2:
            raise RuntimeError(f"Zero-float violation on {info['name']}: Z_min={info['bounds_min_cm'][2]}")
        rebuilt[info["name"]] = info
        print(f"R4 OK {info['name']:30s} size={info['size_cm']} zmin={info['bounds_min_cm'][2]:+6.2f} "
              f"lods={[l['triangles'] for l in info['lods']]} open={info['open_edges']}")

    new_assets = []
    for row in manifest["assets"]:
        nm = row["name"]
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
    verify_repaired_assembly(by_name)
    render_r4_reviews(by_name)


if __name__ == "__main__":
    main()
