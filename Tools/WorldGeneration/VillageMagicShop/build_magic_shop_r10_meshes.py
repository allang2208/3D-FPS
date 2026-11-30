"""Blender 5.1 R10 Fine-Craft Architecture & Furniture Polish Pass for HillsVillageMagicShop.

Upgrades 15 key Magic Shop meshes to WitchHut-R6 / Gunshop-R4 Normandy realism while strictly
preserving every placement footprint, NPC station clearance, stair geometry, and window reveal:
  1. SM_MagicShop_Floors: Removes clunky fake brass rectangle frames around 1F/2F carpets (woven rugs
     sit naturally flush on walnut parquet!), slims & recesses floor inlay trim.
  2. SM_MagicShop_Balcony: Upgrades exterior corbels with dark oak carved brackets + forged ScaleIron
     L-straps/rivets & rim tie-plates (zero pale Endgrain caps, zero underside white artifacts!).
  3. SM_MagicShop_ExecDesk: Replaces stark white Linen scrolls/quill with weathered AgedParchment +
     crimson wax-seal ribbons, fluted antique-bronze desk lamp with gooseneck harp, keyhole escutcheons,
     twin bail drawer pulls, and corner brass plinth brackets.
  4. SM_MagicShop_Counter: Adds 3-chain apothecary balance scale suspension, graduated brass weights,
     AgedParchment quill, forged-iron/bronze corner plates, and recessed velvet vitrine dividers.
  5. SM_MagicShop_ArchmageChair / GuestChair / Chaise: Soft sculpted 3-segment beveled crowned cushions,
     turned walnut H-stretchers, carved back crest moldings, and refined small tarnished bronze studs.
  6. SM_MagicShop_Bookcase: Recessed side moldings, forged corner brackets & subtle label frames.
  7. SM_MagicShop_StaffRack: Replaces overly bright brass rear plaques (R6 Shot 05) with dark forged
     ScaleIron arched plates + subtle bronze pins, richer carved cornice & side moldings.
  8. SM_MagicShop_OctagonStand: Stepped carved plinth moldings, corner iron straps, scroll cradle braces.
  9. SM_MagicShop_Credenza: Recessed beveled door panels, butterfly hinges, escutcheon keyplates.
 10. SM_MagicShop_Lectern: Tripod scroll feet, side brass candle-holder arms, ornate book-stop lip.
 11. SM_MagicShop_RoundTable: Scrolled tripod claw feet, recessed apron molding, chamfered pie-crust rim.
 12. SM_MagicShop_Chandelier: Forged ScaleIron suspension chain + hammered antique-bronze scroll S-arms,
     flared drip cups, and faceted honey-amber crystal lanterns.
 13. SM_MagicShop_WallDecor: Multi-stepped museum frames with corner clasps on all 4 Star Charts,
     telescope focus dial & tripod spreader chains, rolling ladder bronze foot-shoes.

Runs full-assembly 3D zero-float connectivity check (floating=0) + 6-station NPC collision check (overlaps=0)
and updates model-manifest.json cleanly!
"""
from __future__ import annotations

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
import author_magic_shop_repaired_r4 as r4  # noqa: E402
from author_magic_shop_assets import (  # noqa: E402
    W_OUT, W_IN, Y_FRONT, Y_IN0, Y_BACK, Y_IN1, Z_1F, Z_2F, SLAB_T,
    BOOKCASE_SHELF_TOPS, STAFF_RACK_PAD_Z, STAFF_RACK_SLOT_XS,
    OCTAGON_STAND_PAD_Z, OCTAGON_STAND_RADIUS,
    clear_scene, add_box, add_poly_sphere,
)
from author_magic_shop_repaired_r4 import (  # noqa: E402
    add_planar_uv_quad_box, verify_repaired_assembly,
)

# Register new AgedParchment slot in props_geom scales & preview colors
props_geom.UV_SCALES_M.update({"AgedParchment": 0.35})
props_geom.PREVIEW_COLORS.update({"AgedParchment": (0.64, 0.56, 0.42)})

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop")
EXCHANGE_DIR = OUT_ROOT / "Exchange"


# ==============================================================================
# 1. FLOORS (Remove clunky shiny brass frames around carpets!)
# ==============================================================================

def build_floors_r10(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_Floors", seed=10402, ground_mud_cm=12.0)

    add_box(b, "Floor1F_Main", -W_IN, W_IN, Y_IN0, Y_IN1, -14.0, 0.0, "HerringboneWalnut", bevel=0.12)
    add_box(b, "Floor1F_Threshold", -91.0, 91.0, -3.5, Y_IN0, -14.0, 0.4, "DarkWood", bevel=0.25)
    add_box(b, "Threshold_BronzeStrip", -84.5, 84.5, -2.4, -0.5, 0.4, 0.54, "ScaleIron", bevel=0.05)
    add_box(b, "EntryStep_Upper", -116.0, 116.0, -44.0, -3.5, -18.0, -2.0, "RuinStoneGray", bevel=0.6)
    add_box(b, "EntryStep_Lower", -134.0, 134.0, -76.0, -44.0, -24.0, -10.0, "RuinStoneGray", bevel=0.6)

    # Subtle slim recessed antique-bronze perimeter parquet fillet (Z=0.02..0.16, 2.8 cm wide 鈥?refined, never tape!)
    add_box(b, "Inlay1F_N", -375.0, 375.0, 58.6, 61.4, 0.02, 0.16, "Brass", bevel=0.06)
    add_box(b, "Inlay1F_S", -375.0, 250.0, 856.6, 859.4, 0.02, 0.16, "Brass", bevel=0.06)
    add_box(b, "Inlay1F_W", -374.4, -371.6, 61.4, 856.6, 0.02, 0.16, "Brass", bevel=0.06)
    add_box(b, "Inlay1F_E",  371.6,  374.4, 61.4, 480.0, 0.02, 0.16, "Brass", bevel=0.06)

    # R10 FIX: Woven carpets lay DIRECTLY on parquet floor with soft beveled wool edges (NO fake brass box frame!)
    add_planar_uv_quad_box(b, "Rug1F_Runner", (0.0, 317.0, 0.44), (154.0, 444.0, 0.80), "CarpetRunner")
    add_planar_uv_quad_box(b, "ClerkMat_Rug", (-55.0, 728.0, 0.40), (118.0, 74.0, 0.72), "CarpetRunner")

    # 2F Floor Slab (Top Aged Herringbone Walnut Z=355..370 + DarkWood 1F Ceiling Z=352..355)
    add_box(b, "Floor2F_North", -W_IN, W_IN, Y_IN0, 496.0, Z_2F - SLAB_T + 3.0, Z_2F, "HerringboneWalnut", bevel=0.12)
    add_box(b, "Floor2F_MidW",  -W_IN, 280.0, 496.0, 764.0, Z_2F - SLAB_T + 3.0, Z_2F, "HerringboneWalnut", bevel=0.12)
    add_box(b, "Floor2F_SW",    -W_IN,  12.0, 764.0, Y_IN1, Z_2F - SLAB_T + 3.0, Z_2F, "HerringboneWalnut", bevel=0.12)
    add_box(b, "Ceil2F_North",  -W_IN, W_IN, Y_IN0, 496.0, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.0, "DarkWood", bevel=0.12)
    add_box(b, "Ceil2F_MidW",   -W_IN, 280.0, 496.0, 764.0, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.0, "DarkWood", bevel=0.12)
    add_box(b, "Ceil2F_SW",     -W_IN,  12.0, 764.0, Y_IN1, Z_2F - SLAB_T, Z_2F - SLAB_T + 3.0, "DarkWood", bevel=0.12)

    # 1F Exposed Coffered Walnut Ceiling Beams + subtle forged-iron/bronze tie brackets
    for by in (165, 330, 496):
        add_box(b, f"CeilBeam_X_{by}", -W_IN, W_IN, by - 9, by + 9, 336, 352, "DarkWood", bevel=0.3)
        add_box(b, f"CeilTrim_X_{by}", -W_IN, W_IN, by - 9.6, by + 9.6, 349.8, 352.0, "Brass", bevel=0.10)
    add_box(b, "CeilBeam_X_764", -W_IN, 280, 755, 773, 336, 352, "DarkWood", bevel=0.3)
    for bx in (-150, 140):
        add_box(b, f"CeilBeam_Y_{bx}", bx - 8, bx + 8, Y_IN0, 764, 340, 352, "DarkWood", bevel=0.3)
        for by in (165, 330, 496):
            add_box(b, f"CeilStrap_{bx}_{by}", bx - 9.5, bx + 9.5, by - 10.5, by + 10.5, 335.4, 341.0, "ScaleIron", bevel=0.15)

    # 2F Woven Sapphire Tapestry Carpet laying naturally flush on walnut floor (NO bright brass frame!)
    add_planar_uv_quad_box(b, "Rug2F_Sapphire", (0.0, 350.0, Z_2F + 0.44), (404.0, 482.0, 0.80), "CarpetSapphire")

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


# ==============================================================================
# 2. BALCONY (Dark-Oak Carved Corbels + Forged ScaleIron Straps & Rivets!)
# ==============================================================================

def build_balcony_r10(out_dir: Path):
    """R10 Upgraded 2F L-Balcony: dark-walnut structural corbels + forged ScaleIron brackets & tie plates
    (replaces pale Endgrain caps & flat brass underside trims; 100% preserves R8 footprint & clearances!)."""
    b = AssetBuilder("SM_MagicShop_Balcony", seed=10808, ground_mud_cm=0.0, is_wall_mounted=True)
    x_out, x_wall, x_ne = -564.0, -W_OUT, -144.0
    y_out, y_wall, y_sw = -124.0, Y_FRONT, Y_BACK
    z_top, z_plank0, z_sub0 = Z_2F, 366.2, 355.0

    # Structural dark-oak sub-deck
    add_box(b, "SubDeck_N", x_out + 6.0, x_ne - 4.0, y_out + 6.0, y_wall, z_sub0, z_plank0, "DarkWood", bevel=0.30)
    add_box(b, "SubDeck_W", x_out + 6.0, x_wall, y_wall, y_sw - 4.0, z_sub0, z_plank0, "DarkWood", bevel=0.30)

    # Individual weathered oak deck planks
    py0, py1 = y_out + 6.0, y_wall
    pw_n = (py1 - py0) / 7
    for i in range(7):
        add_box(b, f"DeckPlankN_{i}", x_out + 6.0, x_ne - 4.0, py0 + i * pw_n + 0.25, py0 + (i + 1) * pw_n - 0.25, z_plank0, z_top, "OiledOak", bevel=0.22)
    px0, px1 = x_out + 6.0, x_wall
    pw_w = (px1 - px0) / 7
    for i in range(7):
        add_box(b, f"DeckPlankW_{i}", px0 + i * pw_w + 0.25, px0 + (i + 1) * pw_w - 0.25, y_wall + 0.25, y_sw - 4.0, z_plank0, z_top, "OiledOak", bevel=0.22)

    # Heavy Normandy timber outer rim fascia beams + forged ScaleIron weather drip-strap & corner plates!
    add_box(b, "Rim_N",    x_out - 2.0, x_ne + 2.0, y_out - 2.0, y_out + 6.0, 351.0, 372.5, "DarkWood", bevel=0.40)
    add_box(b, "Rim_NE",   x_ne - 4.0,  x_ne + 2.0, y_out + 6.0, y_wall,      351.0, 372.5, "DarkWood", bevel=0.40)
    add_box(b, "Rim_W",    x_out - 2.0, x_out + 6.0, y_out + 6.0, y_sw + 2.0, 351.0, 372.5, "DarkWood", bevel=0.40)
    add_box(b, "Rim_SW",   x_out + 6.0, x_wall,      y_sw - 4.0,  y_sw + 2.0, 351.0, 372.5, "DarkWood", bevel=0.40)
    add_box(b, "Ledger_N", x_wall, x_ne + 2.0, -5.5, 0.0, 351.0, 366.2, "DarkWood", bevel=0.25)
    add_box(b, "Ledger_W", x_wall - 5.5, x_wall, 0.0, y_sw + 2.0, 351.0, 366.2, "DarkWood", bevel=0.25)

    # Forged-iron fascia band + riveted tie straps (replaces bright pale RimBrass!)
    add_box(b, "RimIron_N",  x_out - 2.6, x_ne + 2.6, y_out - 2.6, y_out - 1.6, 360.5, 364.5, "ScaleIron", bevel=0.10)
    add_box(b, "RimIron_W",  x_out - 2.6, x_out - 1.6, y_out - 1.6, y_sw + 2.6, 360.5, 364.5, "ScaleIron", bevel=0.10)
    add_box(b, "RimIron_NE", x_ne + 1.6, x_ne + 2.6, y_out - 1.6, y_wall,      360.5, 364.5, "ScaleIron", bevel=0.10)
    add_box(b, "RimIron_SW", x_out - 1.6, x_wall,     y_sw + 1.6, y_sw + 2.6,  360.5, 364.5, "ScaleIron", bevel=0.10)
    # Corner forged-iron reinforcement L-plates at NW, NE, SW rim corners
    for tag_c, cx0, cx1, cy0, cy1 in (
        ("NW_N", x_out - 2.8, x_out + 18.0, y_out - 2.8, y_out - 1.4),
        ("NW_W", x_out - 2.8, x_out - 1.4,  y_out - 2.8, y_out + 18.0),
        ("SW_W", x_out - 2.8, x_out - 1.4,  y_sw - 18.0, y_sw + 2.8),
        ("NE_N", x_ne - 18.0, x_ne + 2.8,   y_out - 2.8, y_out - 1.4),
    ):
        add_box(b, f"CornerPlate_{tag_c}", cx0, cx1, cy0, cy1, 352.0, 371.5, "ScaleIron", bevel=0.10)

    # Cantilevered Dark-Walnut Corbels + Stepped Joist Tail + Forged ScaleIron Straps & Scrolls (ZERO Endgrain!)
    for idx_n, bx in enumerate((-156.0, -374.0, -432.0)):
        add_box(b, f"CorbN_Cleat_{idx_n}", bx - 6.0, bx + 6.0, -11.5, 0.0, 294.0, 355.0, "DarkWood", bevel=0.30)
        add_box(b, f"CorbN_Joist_{idx_n}", bx - 6.0, bx + 6.0, y_out + 2.0, 0.0, 343.0, 355.0, "DarkWood", bevel=0.30)
        add_box(b, f"CorbN_Strap_{idx_n}", bx - 6.8, bx + 6.8, -12.4, -0.5, 341.5, 346.0, "ScaleIron", bevel=0.10)
        b.beam(f"CorbN_Brace_{idx_n}", (bx, -8.0, 300.0), (bx, -74.0, 347.0), 10.5, 10.5, mat="DarkWood", endgrain=False, wear=0.02)
        b.ring_torus(f"CorbN_Scroll_{idx_n}", (bx, -28.0, 333.0), 10.5, 1.8, mat="ScaleIron", axis="X", major_segs=16, minor_segs=8)

    for idx_w, by in enumerate((14.0, 156.0, 300.0, 444.0, 582.0, 770.0, 906.0)):
        add_box(b, f"CorbW_Cleat_{idx_w}", x_wall - 11.5, x_wall, by - 6.0, by + 6.0, 294.0, 355.0, "DarkWood", bevel=0.30)
        add_box(b, f"CorbW_Joist_{idx_w}", x_out + 2.0, x_wall, by - 6.0, by + 6.0, 343.0, 355.0, "DarkWood", bevel=0.30)
        add_box(b, f"CorbW_Strap_{idx_w}", x_wall - 12.4, x_wall - 0.5, by - 6.8, by + 6.8, 341.5, 346.0, "ScaleIron", bevel=0.10)
        b.beam(f"CorbW_Brace_{idx_w}", (x_wall - 8.0, by, 300.0), (x_wall - 74.0, by, 347.0), 10.5, 10.5, mat="DarkWood", endgrain=False, wear=0.02)
        b.ring_torus(f"CorbW_Scroll_{idx_w}", (x_wall - 28.0, by, 333.0), 10.5, 1.8, mat="ScaleIron", axis="Y", major_segs=16, minor_segs=8)

    b.beam("CorbNW_HipJoist", (x_wall - 2.0, -2.0, 349.0), (x_out + 8.0, y_out + 8.0, 349.0), 13.0, 12.0, mat="DarkWood", endgrain=False, wear=0.02)
    b.beam("CorbNW_HipBrace", (x_wall - 6.0, -6.0, 298.0), (x_wall - 70.0, -70.0, 346.0), 11.5, 11.5, mat="DarkWood", endgrain=False, wear=0.02)

    # Normandy Dark-Oak & Forged-Iron/Bronze Balustrade (Z = 370..473 cm)
    def add_balc_newel(label, nx, ny, hero_corner=False):
        h_post = 103.0
        add_box(b, f"{label}_Post", nx - 6.0, nx + 6.0, ny - 6.0, ny + 6.0, z_top, z_top + h_post, "DarkWood", bevel=0.45)
        add_box(b, f"{label}_Base", nx - 7.2, nx + 7.2, ny - 7.2, ny + 7.2, z_top, z_top + 10.5, "DarkWood", bevel=0.30)
        add_box(b, f"{label}_Shoe", nx - 7.5, nx + 7.5, ny - 7.5, ny + 7.5, z_top, z_top + 3.2, "ScaleIron", bevel=0.12)
        add_box(b, f"{label}_Collar", nx - 7.0, nx + 7.0, ny - 7.0, ny + 7.0, z_top + h_post - 2.5, z_top + h_post + 0.8, "Brass", bevel=0.18)
        add_box(b, f"{label}_Cap1", nx - 7.6, nx + 7.6, ny - 7.6, ny + 7.6, z_top + h_post + 0.8, z_top + h_post + 4.8, "DarkWood", bevel=0.38)
        add_box(b, f"{label}_Cap2", nx - 5.2, nx + 5.2, ny - 5.2, ny + 5.2, z_top + h_post + 4.8, z_top + h_post + 8.2, "OiledOak", bevel=0.42)
        if hero_corner:
            b.lathe(f"{label}_Finial", (nx, ny, z_top + h_post + 8.2),
                    [(0, 3.2), (3.0, 2.0), (6.5, 3.6), (11.0, 1.5), (14.5, 0.0)], mat="Brass", axis="Z", sides=12)

    post_chain = [
        ("NWall", (-146.0, -6.0), False), ("NE", (-146.0, -118.0), True),
        ("NMid", (-352.0, -118.0), False), ("NW", (-558.0, -118.0), True),
        ("W1", (-558.0, 130.0), False), ("W2", (-558.0, 350.0), False),
        ("W3", (-558.0, 570.0), False), ("W4", (-558.0, 760.0), False),
        ("SW", (-558.0, 916.0), True), ("SWall", (-446.0, 916.0), False),
    ]
    for pname, (px, py), is_corner in post_chain:
        add_balc_newel(f"Newel_{pname}", px, py, hero_corner=is_corner)

    for idx_s in range(len(post_chain) - 1):
        n0, (x0, y0), _ = post_chain[idx_s]
        n1, (x1, y1), _ = post_chain[idx_s + 1]
        v0, v1 = Vector((x0, y0, 0.0)), Vector((x1, y1, 0.0))
        seg_len = (v1 - v0).length
        b.beam(f"RailCurb_{n0}_{n1}", (x0, y0, z_top + 7.5), (x1, y1, z_top + 7.5), 7.5, 7.0, mat="DarkWood", endgrain=False, wear=0.01)
        b.beam(f"RailTop_{n0}_{n1}",  (x0, y0, z_top + 99.5), (x1, y1, z_top + 99.5), 9.6, 6.8, mat="OiledOak", endgrain=False, wear=0.01)
        b.beam(f"RailBarHi_{n0}_{n1}", (x0, y0, z_top + 86.0), (x1, y1, z_top + 86.0), 2.4, 2.2, mat="ScaleIron", endgrain=False, wear=0.0)
        b.beam(f"RailBarLo_{n0}_{n1}", (x0, y0, z_top + 20.0), (x1, y1, z_top + 20.0), 2.4, 2.2, mat="ScaleIron", endgrain=False, wear=0.0)
        n_sp = max(2, int(round(seg_len / 18.0)))
        for k in range(1, n_sp):
            p = v0.lerp(v1, k / n_sp)
            b.beam(f"Bal_{n0}_{n1}_{k}", (p.x, p.y, z_top + 10.0), (p.x, p.y, z_top + 97.0), 2.3, 2.3, mat="ScaleIron", endgrain=False, wear=0.0)
            if k % 2 == 0:
                b.lathe(f"BalCollar_{n0}_{n1}_{k}", (p.x, p.y, z_top + 52.0), [(0, 2.1), (2.2, 2.5), (4.4, 2.1)], mat="Brass", axis="Z", sides=8)

    return b.finish(out_dir, lod_ratios=(1.0, 0.55, 0.25))


# ==============================================================================
# 3. FINE-CRAFT FURNITURE UPGRADES (R10)
# ==============================================================================

def build_bookcase_r10(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_Bookcase", seed=10421, ground_mud_cm=12.0)
    hw, hd = 92.5, 27.0
    add_box(b, "Plinth", -hw - 2, hw + 2, -hd - 2, hd, 0.0, 14.0, "DarkWood", bevel=0.45)
    add_box(b, "PlinthMold", -hw - 2.5, hw + 2.5, -hd - 2.5, hd, 11.5, 14.0, "DarkWood", bevel=0.25)
    add_box(b, "PlinthBrass", -hw - 2.3, hw + 2.3, -hd - 2.3, -hd - 1.0, 12.2, 13.6, "Brass", bevel=0.10)
    for sx in (-1, 1):
        x0, x1 = (sx * hw - 7.0, sx * hw) if sx > 0 else (sx * hw, sx * hw + 7.0)
        add_box(b, f"Side_{sx}", x0, x1, -hd, hd, 14.0, 268.0, "DarkWood", bevel=0.35)
        px = sx * (hw - 3.5)
        # Fluted vertical walnut pilaster trim + recessed dark bronze bead + forged corner brackets
        add_box(b, f"PilTrim_{sx}", px - 2.2, px + 2.2, -hd - 1.2, -hd + 0.3, 18.0, 262.0, "DarkWood", bevel=0.20)
        add_box(b, f"PilBrass_{sx}", px - 0.8, px + 0.8, -hd - 1.5, -hd - 0.5, 22.0, 256.0, "Brass", bevel=0.08)
        add_box(b, f"Corbel_{sx}", px - 3.4, px + 3.4, -hd - 3.8, -hd + 0.5, 253.0, 266.0, "DarkWood", bevel=0.35)
        add_box(b, f"CorbelGild_{sx}", px - 2.2, px + 2.2, -hd - 4.2, -hd - 3.0, 256.0, 263.5, "Brass", bevel=0.10)
        # Side outer recessed decorative molding panels
        side_out_x0 = (hw - 0.5) if sx > 0 else (-hw - 0.6)
        side_out_x1 = (hw + 0.6) if sx > 0 else (-hw + 0.5)
        add_box(b, f"SidePanel_{sx}", side_out_x0, side_out_x1, -hd + 6.0, hd - 6.0, 28.0, 252.0, "OiledOak", bevel=0.20)
    add_box(b, "CenterDivider", -2.2, 2.2, -hd + 3.0, hd - 4.0, 14.0, 266.0, "DarkWood", bevel=0.25)
    add_box(b, "CenterBrass", -0.8, 0.8, -hd + 2.3, -hd + 3.4, 20.0, 260.0, "Brass", bevel=0.08)
    add_box(b, "BackPanel", -hw + 5, hw - 5, hd - 5.0, hd, 14.0, 268.0, "OiledOak", bevel=0.2)
    for i, z_top in enumerate(BOOKCASE_SHELF_TOPS):
        if i == 0:
            add_box(b, "Shelf_0", -hw + 6.5, hw - 6.5, -hd + 1.0, hd - 4.5, 10.5, z_top, "OiledOak", bevel=0.2)
        else:
            add_box(b, f"Shelf_{i}", -hw + 6.5, hw - 6.5, -hd + 1.5, hd - 4.5, z_top - 3.2, z_top, "OiledOak", bevel=0.25)
            add_box(b, f"ShelfLip_{i}", -hw + 7.0, hw - 7.0, -hd + 0.9, -hd + 1.9, z_top - 2.3, z_top - 0.7, "DarkWood", bevel=0.10)
            for lx in (-44.0, 44.0):
                add_box(b, f"TagFrame_{i}_{int(lx)}", lx - 6.2, lx + 6.2, -hd + 0.4, -hd + 1.2, z_top - 2.7, z_top - 0.4, "Brass", bevel=0.08)
                add_box(b, f"TagCard_{i}_{int(lx)}", lx - 4.8, lx + 4.8, -hd + 0.2, -hd + 0.8, z_top - 2.2, z_top - 0.9, "AgedParchment", bevel=0.04)
    add_box(b, "TopDeck", -hw - 3, hw + 3, -hd - 4.2, hd + 1, 266.0, 275.0, "DarkWood", bevel=0.45)
    add_box(b, "CorniceTrim", -hw - 3.8, hw + 3.8, -hd - 5.0, hd + 1, 272.5, 276.2, "DarkWood", bevel=0.30)
    add_box(b, "CorniceBrass", -hw - 3.6, hw + 3.6, -hd - 5.2, -hd - 4.0, 273.5, 275.2, "Brass", bevel=0.10)
    add_box(b, "Pediment", -58.0, 58.0, -hd - 2.5, hd - 6.0, 275.0, 286.0, "DarkWood", bevel=0.5)
    b.ring_torus("PedimentRing", (0, -hd - 2.8, 280.5), 6.2, 1.1, mat="Brass", axis="Y", major_segs=18, minor_segs=8)
    b.add_collider((0.0, 0.0, 143.0), (186.0, 56.0, 286.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.24))


def build_staff_rack_r10(out_dir: Path):
    """R10 UPGRADE: Replaces bright reflective yellow SlotPlaque rectangles (R6 Shot 05) with dark forged
    ScaleIron escutcheon plates + subtle bronze pins, keeping exact 218 cm headroom & slot coordinates!"""
    b = AssetBuilder("SM_MagicShop_StaffRack", seed=10422, ground_mud_cm=12.0)
    hw, hd, h_in = 85.0, 28.0, 218.0
    add_box(b, "BasePlinth", -hw - 2, hw + 2, -hd - 2, hd, 0.0, 12.5, "DarkWood", bevel=0.45)
    add_box(b, "BaseBrassTrim", -hw - 2.4, hw + 2.4, -hd - 2.4, hd, 10.6, 12.6, "Brass", bevel=0.12)
    add_box(b, "VelvetPad", -hw + 7, hw - 7, -hd + 5, hd - 8, 12.5, STAFF_RACK_PAD_Z, "VelvetCrimson", bevel=0.25)
    for sx in (-1, 1):
        cx = sx * (hw - 5.0)
        add_box(b, f"Col_{sx}", cx - 5.0, cx + 5.0, -hd + 6, hd, 12.5, h_in, "DarkWood", bevel=0.4)
        add_box(b, f"ColBase_{sx}", cx - 6.2, cx + 6.2, -hd + 4.8, hd + 0.5, 12.5, 24.0, "DarkWood", bevel=0.25)
        add_box(b, f"ColFootIron_{sx}", cx - 6.5, cx + 6.5, -hd + 4.5, hd + 0.6, 12.5, 16.0, "ScaleIron", bevel=0.12)
        add_box(b, f"ColCap_{sx}", cx - 6.2, cx + 6.2, -hd + 4.8, hd + 0.5, h_in - 7.0, h_in, "Brass", bevel=0.2)
    add_box(b, "BackFrame", -hw + 5, hw - 5, 21.0, 26.5, 12.5, h_in, "DarkWood", bevel=0.25)
    add_box(b, "BackVelvet", -hw + 11, hw - 11, 18.0, 21.5, 14.0, h_in - 4.0, "VelvetCrimson", bevel=0.18)
    # Recessed walnut divider battens between staff slots
    for bx in (-50.0, -25.0, 0.0, 25.0, 50.0):
        add_box(b, f"BackBatten_{int(bx)}", bx - 1.1, bx + 1.1, 17.5, 19.2, 16.0, h_in - 8.0, "DarkWood", bevel=0.10)
    add_box(b, "TopBeam", -hw - 3, hw + 3, -hd + 2, hd + 1, h_in, h_in + 10.0, "DarkWood", bevel=0.45)
    add_box(b, "TopBrass", -hw - 3.2, hw + 3.2, -hd + 1.8, -hd + 3.0, h_in + 8.6, h_in + 10.2, "Brass", bevel=0.10)
    add_box(b, "TopCrest", -46.0, 46.0, -hd + 6, hd - 4, h_in + 10.0, h_in + 16.5, "DarkWood", bevel=0.4)
    b.ring_torus("CrestEmblem", (0, -hd + 5.5, h_in + 13.2), 4.8, 1.0, mat="Brass", axis="Y", major_segs=18, minor_segs=8)
    add_box(b, "CradleBar", -hw + 8, hw - 8, 8.0, 18.5, 137.0, 144.0, "DarkWood", bevel=0.3)
    add_box(b, "CradleIron", -hw + 8, hw - 8, 7.3, 8.5, 139.2, 141.6, "ScaleIron", bevel=0.10)
    for i, sx in enumerate(STAFF_RACK_SLOT_XS):
        b.ring_torus(f"ToeRing_{i}", (sx, 0.0, STAFF_RACK_PAD_Z + 1.2), 5.0, 1.0, mat="Brass", axis="Z", major_segs=16, minor_segs=8)
        # R10 FIX: Dark forged ScaleIron slot nameplate with subtle aged parchment label (ZERO bright yellow rectangle glare!)
        add_box(b, f"SlotPlaque_{i}", sx - 3.6, sx + 3.6, 17.4, 18.4, h_in - 14.5, h_in - 10.5, "ScaleIron", bevel=0.08)
        b.rivet((sx - 2.6, 17.2, h_in - 12.5), axis="Y", radius_cm=0.45, height_cm=0.35, mat="Brass")
        b.rivet((sx + 2.6, 17.2, h_in - 12.5), axis="Y", radius_cm=0.45, height_cm=0.35, mat="Brass")
        for side_arm in (-1, 1):
            ax = sx + side_arm * 4.6
            add_box(b, f"CradleArm_{i}_{side_arm}", ax - 0.9, ax + 0.9, -4.5, 8.5, 139.2, 141.8, "Brass", bevel=0.15)
    b.add_collider((0.0, 0.0, (h_in + 16.0) * 0.5), (172.0, 56.0, h_in + 16.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.24))


def build_octagon_stand_r10(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_OctagonStand", seed=10203, ground_mud_cm=12.0)
    b.lathe("PlinthBase", (0, 0, 0), [(0, 58), (6, 57), (8, 54), (11, 51), (19, 49.5), (20.5, 49.0)], mat="DarkWood", axis="Z", sides=8)
    b.lathe("PlinthIronShoe", (0, 0, 0), [(0, 58.6), (3.5, 58.2)], mat="ScaleIron", axis="Z", sides=8)
    b.lathe("PlinthTrim", (0, 0, 18.6), [(0, 50.4), (1.8, 50.4)], mat="Brass", axis="Z", sides=8)
    b.lathe("VelvetTop", (0, 0, 20.0), [(0, 47.0), (2.0, 46.5)], mat="VelvetCrimson", axis="Z", sides=8, cap_mat="VelvetCrimson")

    b.lathe("CenterCol", (0, 0, 22.0), [
        (0, 16.5), (7, 13.0), (14, 14.5), (22, 9.8), (65, 9.0), (120, 8.6),
        (132, 12.8), (144, 8.2), (168, 11.2), (174, 6.2),
    ], mat="DarkWood", axis="Z", sides=16)
    b.lathe("ColRingLow", (0, 0, 46.0), [(0, 10.8), (4, 10.8)], mat="Brass", axis="Z", sides=16)
    b.lathe("ColRingMid", (0, 0, 146.0), [(0, 13.8), (6, 13.8)], mat="Brass", axis="Z", sides=16)
    b.lathe("ColCapCup", (0, 0, 193.0), [(0, 6.4), (3.5, 9.2), (5.5, 7.6)], mat="Brass", axis="Z", sides=14)
    add_poly_sphere(b, "TopOrb", (0, 0, 202.0), 8.2, "CrystalGlow", rings=12, segs=18)
    b.ring_torus("TopHalo", (0, 0, 202.0), 13.5, 1.2, mat="Brass", axis="Y", rot_deg=(20, 0, 0), major_segs=22, minor_segs=8)

    for k in range(4):
        ang = math.radians(45 + k * 90)
        ca, sa = math.cos(ang), math.sin(ang)
        sx, sy = OCTAGON_STAND_RADIUS * ca, OCTAGON_STAND_RADIUS * sa
        b.ring_torus(f"OctToe_{k}", (sx, sy, OCTAGON_STAND_PAD_Z + 1.2), 5.0, 1.0, mat="Brass", axis="Z", major_segs=16, minor_segs=8)
        b.beam(f"OctArm_{k}", (11 * ca, 11 * sa, 150.0), (26.5 * ca, 26.5 * sa, 150.0), 2.8, 2.8, mat="Brass", endgrain=False, wear=0.0)
        b.beam(f"OctBrace_{k}", (10 * ca, 10 * sa, 134.0), (23 * ca, 23 * sa, 150.0), 1.6, 1.6, mat="ScaleIron", endgrain=False, wear=0.0)
        tx, ty = -sa, ca
        for s_f in (-1, 1):
            p0 = (26 * ca + s_f * 4.5 * tx, 26 * sa + s_f * 4.5 * ty, 150.0)
            p1 = (35.5 * ca + s_f * 4.5 * tx, 35.5 * sa + s_f * 4.5 * ty, 150.0)
            b.beam(f"OctFork_{k}_{s_f}", p0, p1, 1.6, 2.2, mat="Brass", endgrain=False, wear=0.0)

    b.add_collider((0.0, 0.0, 105.0), (112.0, 112.0, 210.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_counter_r10(out_dir: Path):
    """R10 UPGRADE: 3-chain suspension apothecary balance scale + graduated brass weights + AgedParchment quill +
    recessed velvet vitrine dividers & forged-iron base corner guards (exact 96 cm height preserved!)."""
    b = AssetBuilder("SM_MagicShop_Counter", seed=10424, ground_mud_cm=12.0)
    hw, hd, h_top = 124.0, 40.0, 96.0
    add_box(b, "Base", -hw - 2, hw + 2, -hd - 2, hd + 2, 0.0, 10.0, "DarkWood", bevel=0.4)
    add_box(b, "BaseIron", -hw - 2.4, hw + 2.4, -hd - 2.4, hd + 2.4, 0.0, 3.0, "ScaleIron", bevel=0.10)
    add_box(b, "BaseBrass", -hw - 2.3, hw + 2.3, -hd - 2.3, hd + 2.3, 8.4, 10.1, "Brass", bevel=0.10)
    add_box(b, "FrontWall", -hw, hw, -hd, -hd + 10, 10.0, h_top - 6.0, "DarkWood", bevel=0.35)
    add_box(b, "SideL", -hw, -hw + 12, -hd, hd, 10.0, h_top - 6.0, "DarkWood", bevel=0.35)
    add_box(b, "SideR", hw - 12, hw, -hd, hd, 10.0, h_top - 6.0, "DarkWood", bevel=0.35)
    add_box(b, "ClerkShelfLow", -hw + 10, hw - 10, -hd + 8, hd - 4, 10.0, 14.0, "OiledOak", bevel=0.2)
    add_box(b, "ClerkShelfMid", -hw + 10, hw - 10, -hd + 8, hd - 4, 42.0, 45.5, "OiledOak", bevel=0.2)
    add_box(b, "WingL", -hw, -74, -hd, hd, 68.0, h_top - 6.0, "DarkWood", bevel=0.3)
    add_box(b, "WingR", 74, hw, -hd, hd, 68.0, h_top - 6.0, "DarkWood", bevel=0.3)
    add_box(b, "VitrineBase", -74, 74, -hd + 8, hd, 66.0, 71.5, "DarkWood", bevel=0.2)
    add_box(b, "VitrineVelvet", -72, 72, -hd + 10, hd - 6, 71.5, 73.5, "VelvetCrimson", bevel=0.15)
    # Recessed walnut & brass specimen tray dividers inside vitrine!
    for vx in (-24.0, 24.0):
        add_box(b, f"VitDiv_{int(vx)}", vx - 1.0, vx + 1.0, -hd + 11, hd - 7, 73.2, 76.0, "DarkWood", bevel=0.12)
        add_box(b, f"VitDivB_{int(vx)}", vx - 0.6, vx + 0.6, -hd + 11, hd - 7, 75.8, 76.5, "Brass", bevel=0.06)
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
        add_box(b, f"FrontOuter_{gx}", gx - 31, gx + 31, -hd - 1.8, -hd + 0.2, 19.0, h_top - 17.0, "DarkWood", bevel=0.25)
        add_box(b, f"FrontFrame_{gx}", gx - 26, gx + 26, -hd - 1.2, -hd + 0.2, 24.0, h_top - 22.0, "OiledOak", bevel=0.25)
        b.ring_torus(f"FrontCrest_{gx}", (gx, -hd - 1.8, (24.0 + h_top - 22.0) * 0.5), 10.5, 1.2, mat="Brass", axis="Y", major_segs=18, minor_segs=8)

    # 3 multi-shard faceted crystal clusters inside vitrine
    for cx, h_c, r_c in ((-46, 15, 5.2), (0, 17, 6.2), (46, 14, 4.8)):
        b.lathe(f"CryBase_{cx}", (cx, -6, 73.5), [(0, r_c + 3.2), (2.2, r_c + 2.0)], mat="Brass", axis="Z", sides=8)
        b.lathe(f"CryMain_{cx}", (cx, -6, 75.7), [(0, r_c * 0.62), (h_c * 0.45, r_c), (h_c, 0.0)], mat="CrystalGlow", axis="Z", sides=6)
        b.lathe(f"CrySubA_{cx}", (cx - r_c * 0.55, -8.5, 75.7), [(0, r_c * 0.35), (h_c * 0.32, r_c * 0.48), (h_c * 0.65, 0.0)],
                mat="CrystalGlow", axis="Z", rot_deg=(12, -16, 0), sides=6)
        b.lathe(f"CrySubB_{cx}", (cx + r_c * 0.52, -4.0, 75.7), [(0, r_c * 0.32), (h_c * 0.28, r_c * 0.42), (h_c * 0.56, 0.0)],
                mat="CrystalGlow", axis="Z", rot_deg=(-10, 15, 0), sides=6)

    # Refined apothecary balance scale with 3-cord suspension chains & graduated brass weights on Right Wing (Z=96.0)!
    b.lathe("ClerkScaleBase", (98, -6, h_top), [(0, 7.8), (1.8, 6.8), (3.4, 4.4), (16.0, 2.2), (22.5, 1.5), (25.0, 0.0)], mat="Brass", axis="Z", sides=14)
    b.beam("ClerkScaleBeam", (82, -6, h_top + 21.5), (114, -6, h_top + 21.5), 1.4, 1.4, mat="Brass", endgrain=False, wear=0.0)
    for sx_p, tag_p in ((82.0, "L"), (114.0, "R")):
        b.lathe(f"ClerkScalePan{tag_p}", (sx_p, -6, h_top + 8.0), [(0, 5.2), (1.2, 6.8), (2.2, 7.0)], mat="Brass", axis="Z", sides=14)
        for k in range(3):
            a = math.radians(k * 120)
            b.beam(f"ClerkChain{tag_p}_{k}", (sx_p, -6, h_top + 21.5),
                   (sx_p + 6.2 * math.cos(a), -6 + 6.2 * math.sin(a), h_top + 9.6), 0.45, 0.45, mat="ScaleIron", endgrain=False, wear=0.0)
    # 3 graduated brass counterweights in wooden block beside scale
    add_box(b, "WeightTray", 86, 108, -22, -14, h_top, h_top + 2.4, "DarkWood", bevel=0.18)
    for wi, (wx, wr, wh) in enumerate(((91, 2.0, 4.6), (97, 1.6, 3.8), (103, 1.2, 3.0))):
        b.lathe(f"BrassWt_{wi}", (wx, -18, h_top + 2.4), [(0, wr), (wh * 0.72, wr * 0.85), (wh, wr * 0.45)], mat="Brass", axis="Z", sides=10)
    b.lathe("ClerkInkwell", (92, 18, h_top), [(0, 4.4), (1.5, 4.8), (5.2, 3.6), (7.4, 2.0)], mat="ScaleIron", axis="Z", sides=12)
    b.beam("ClerkQuill", (92, 18, h_top + 4.5), (102, 24, h_top + 22.0), 0.85, 0.85, mat="AgedParchment", endgrain=False, wear=0.0)

    b.add_collider((0.0, 0.0, h_top * 0.5), (252.0, 84.0, h_top))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_exec_desk_r10(out_dir: Path):
    """R10 UPGRADE: AgedParchment scrolls with crimson wax ribbon bands (zero bright white Linen!),
    fluted bronze desk lamp with harp & rim, keyhole escutcheons, twin bail drawer pulls & corner plinth guards!"""
    b = AssetBuilder("SM_MagicShop_ExecDesk", seed=10427, ground_mud_cm=10.0)
    hw, hd = 110.0, 52.0
    for side, (x0, x1) in (("L", (-106, -44)), ("R", (44, 106))):
        add_box(b, f"PedBase_{side}", x0 - 2.2, x1 + 2.2, -hd + 1.8, hd - 1.8, 0.0, 8.2, "DarkWood", bevel=0.45)
        add_box(b, f"PedIron_{side}", x0 - 2.5, x1 + 2.5, -hd + 1.5, hd - 1.5, 0.0, 2.4, "ScaleIron", bevel=0.10)
        add_box(b, f"PedBaseB_{side}", x0 - 2.4, x1 + 2.4, -hd + 1.7, hd - 1.7, 6.6, 8.2, "Brass", bevel=0.10)
        add_box(b, f"PedBody_{side}", x0, x1, -hd + 4, hd - 4, 8.2, 72.0, "DarkWood", bevel=0.35)
        # Drawer fronts (+Y chair side) with recessed molded frames, keyhole escutcheons & twin bail handles!
        cx_p = 0.5 * (x0 + x1)
        for di, (z0, z1) in enumerate(((12, 30), (32, 50), (52, 68))):
            cz_d = 0.5 * (z0 + z1)
            add_box(b, f"Drawer_{side}_{di}", x0 + 5, x1 - 5, hd - 4.5, hd - 2.4, z0, z1, "OiledOak", bevel=0.25)
            add_box(b, f"Esc_{side}_{di}", cx_p - 2.2, cx_p + 2.2, hd - 2.6, hd - 1.8, cz_d - 2.4, cz_d + 2.4, "Brass", bevel=0.06)
            for hx in (cx_p - 14.0, cx_p + 14.0):
                b.lathe(f"BackP_{side}_{di}_{int(hx)}", (hx, hd - 2.0, cz_d), [(0, 2.2), (0.8, 1.8)], mat="Brass", axis="Y", sides=10)
                b.ring_torus(f"Pull_{side}_{di}_{int(hx)}", (hx, hd - 1.1, cz_d - 1.4), 2.2, 0.5, mat="Brass", axis="Y", major_segs=14, minor_segs=6)
        # Molded double-bevel visitor panels (-Y front!)
        add_box(b, f"VisFrame_{side}", x0 + 5, x1 - 5, -hd + 2.2, -hd + 4.5, 13, 67, "DarkWood", bevel=0.25)
        add_box(b, f"VisPanel_{side}", x0 + 9, x1 - 9, -hd + 2.7, -hd + 4.5, 17, 63, "OiledOak", bevel=0.22)
    add_box(b, "Modesty", -44, 44, -hd + 4, -hd + 10, 12.0, 72.0, "DarkWood", bevel=0.3)
    add_box(b, "ModestyPanel", -36, 36, -hd + 2.5, -hd + 4.5, 18.0, 66.0, "OiledOak", bevel=0.25)
    b.ring_torus("ModestyCrest", (0, -hd + 2.0, 42.0), 11.5, 1.2, mat="Brass", axis="Y", major_segs=18, minor_segs=8)
    add_box(b, "CenterDrawer", -44, 44, -hd + 10, hd - 4, 58.0, 72.0, "DarkWood", bevel=0.25)
    add_box(b, "CenterEsc", -2.4, 2.4, hd - 4.4, hd - 3.2, 62.6, 67.4, "Brass", bevel=0.06)
    b.beam("CenterHandle", (-8, hd - 2.6, 65.0), (8, hd - 2.6, 65.0), 1.4, 1.4, mat="Brass", endgrain=False, wear=0.0)

    add_box(b, "DeskTop", -hw, hw, -hd, hd, 72.0, 77.6, "DarkWood", bevel=0.55)
    add_box(b, "DeskBrassEdge", -hw - 0.5, hw + 0.5, -hd - 0.5, hd + 0.5, 73.9, 75.4, "Brass", bevel=0.12)
    add_planar_uv_quad_box(b, "LeatherBlotter", (0.0, 0.0, 77.7), (196.0, 84.0, 0.65), "LeatherGreen")

    # Refined Antique-Bronze Arcane Desk Lamp (fluted weighted base + stepped stem + warm crystal + ribbed shade!)
    b.lathe("DeskLampBase", (-86, -28, 78.0), [
        (0, 10.2), (1.8, 9.6), (3.8, 7.6), (6.5, 4.4), (14, 2.8), (18, 3.8), (26, 2.2), (30, 5.4), (32, 4.8)
    ], mat="Brass", axis="Z", sides=16)
    b.lathe("DeskLampCrystal", (-86, -28, 109.5), [(0, 4.4), (7.5, 5.8), (13.5, 0.0)], mat="CrystalGlow", axis="Z", sides=8)
    b.lathe("DeskLampShade", (-86, -28, 113.5), [(0, 15.2), (2.0, 14.6), (9.0, 9.8), (12.8, 3.8), (15.0, 1.8), (16.2, 0.0)], mat="Brass", axis="Z", sides=18)
    b.ring_torus("DeskLampRim", (-86, -28, 114.2), 15.0, 0.7, mat="ScaleIron", axis="Z", major_segs=20, minor_segs=6)
    # Forged-iron & bronze inkstand tray + inkwell + AgedParchment quill + brass wax seal!
    add_box(b, "InkTray", 58, 88, 14, 30, 78.0, 79.4, "DarkWood", bevel=0.22)
    b.lathe("DeskInkwell", (80, 22, 79.4), [(0, 4.4), (1.6, 4.6), (5.0, 3.5), (7.2, 2.0)], mat="ScaleIron", axis="Z", sides=12)
    b.beam("DeskQuill", (80, 22, 83.2), (92, 28, 101.0), 0.9, 0.9, mat="AgedParchment", endgrain=False, wear=0.0)
    b.lathe("DeskWaxSeal", (64, 24, 79.4), [(0, 2.8), (2.2, 1.5), (8.2, 2.4), (9.8, 0.0)], mat="Brass", axis="Z", sides=10)
    # R10 FIX: Rolled AgedParchment scrolls tied with muted crimson-velvet wax ribbons (ZERO blinding cream Linen!)
    for si, (sx, sy, sz, rotz) in enumerate(((82, -26, 80.4, 14), (86, -18, 80.4, -10), (84, -22, 84.2, 4))):
        b.lathe(f"DeskScroll_{si}", (sx, sy, sz), [(-15, 2.4), (15, 2.4)], mat="AgedParchment", axis="X", rot_deg=(0, 0, rotz), sides=12, cap_mat="AgedParchment")
        b.lathe(f"DeskScrollRib_{si}", (sx, sy, sz), [(-1.6, 2.68), (1.6, 2.68)], mat="VelvetCrimson", axis="X", rot_deg=(0, 0, rotz), sides=12)
        b.lathe(f"DeskScrollCapA_{si}", (sx, sy, sz), [(-15.6, 1.4), (-14.4, 1.8)], mat="DarkWood", axis="X", rot_deg=(0, 0, rotz), sides=10)
        b.lathe(f"DeskScrollCapB_{si}", (sx, sy, sz), [(14.4, 1.8), (15.6, 1.4)], mat="DarkWood", axis="X", rot_deg=(0, 0, rotz), sides=10)

    b.add_collider((0.0, 0.0, 39.0), (220.0, 104.0, 78.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.24))


def build_archmage_chair_r10(out_dir: Path):
    """R10 UPGRADE: Soft 3-seg sculpted crowned velvet cushions, turned H-stretchers, carved wing scrolls & subtle small studs!"""
    b = AssetBuilder("SM_MagicShop_ArchmageChair", seed=10428, ground_mud_cm=8.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = sx * 31.0, sy * 29.0
            b.lathe(f"Leg_{sx}_{sy}", (lx, ly, 0.0), [(0, 2.2), (4, 3.0), (14, 2.5), (26, 4.0), (36, 3.2), (43, 4.2)], mat="DarkWood", axis="Z", sides=12)
            b.lathe(f"Foot_{sx}_{sy}", (lx, ly, 0.0), [(0, 2.5), (4.6, 3.2)], mat="Brass", axis="Z", sides=12)
    # Turned walnut H-stretcher bracing all 4 legs!
    for sx in (-1, 1):
        b.beam(f"StrSide_{sx}", (sx * 31.0, -29.0, 14.0), (sx * 31.0, 29.0, 14.0), 2.6, 2.6, mat="DarkWood", endgrain=False, wear=0.0)
    b.beam("StrCross", (-31.0, 0.0, 14.0), (31.0, 0.0, 14.0), 2.8, 2.8, mat="DarkWood", endgrain=False, wear=0.0)
    add_box(b, "SeatFrame", -35, 35, -33, 33, 39.0, 45.0, "DarkWood", bevel=0.55)
    # Soft crowned multi-segment beveled seat cushion + rolled front edge piping!
    b.block("SeatCushion", (0.0, -1.0, 48.6), (64.0, 60.0, 9.2), mat="VelvetCrimson", bevel_cm=3.2, segments=3)
    b.block("SeatCrown", (0.0, -1.0, 52.6), (56.0, 52.0, 2.4), mat="VelvetCrimson", bevel_cm=1.1, segments=2)
    for sx in (-1, 1):
        add_box(b, f"ArmPost_{sx}", sx * 33 - 3, sx * 33 + 3, -28, -22, 44.0, 67.0, "DarkWood", bevel=0.4)
        add_box(b, f"ArmRail_{sx}", sx * 33 - 4, sx * 33 + 4, -30, 31, 65.0, 70.5, "DarkWood", bevel=0.6)
        b.block(f"ArmPad_{sx}", (sx * 33.0, -1.0, 71.8), (7.4, 46.0, 3.8), mat="VelvetCrimson", bevel_cm=1.4, segments=3)
        add_box(b, f"BackPost_{sx}", sx * 33 - 4, sx * 33 + 4, 26.0, 35.0, 44.0, 128.0, "DarkWood", bevel=0.45)
        b.block(f"Wing_{sx}", (sx * 33.0, 21.0, 96.0), (7.2, 14.5, 52.0), mat="VelvetCrimson", bevel_cm=2.2, segments=3)
        for sz in (76, 86, 96, 106, 116):
            b.rivet((sx * 33.0, 13.8, sz), axis="Y", radius_cm=0.75, height_cm=0.6, mat="Brass")
    add_box(b, "BackPanelWood", -34, 34, 31.0, 36.0, 46.0, 126.0, "DarkWood", bevel=0.45)
    b.block("BackCushion", (0.0, 27.5, 87.0), (60.0, 9.8, 74.0), mat="VelvetCrimson", bevel_cm=3.0, segments=3)
    b.block("BackCrown", (0.0, 24.5, 87.0), (50.0, 4.2, 64.0), mat="VelvetCrimson", bevel_cm=1.6, segments=2)
    # Subtle small dark tarnished-bronze tuft studs (no giant polka dots!)
    for bx, bz in ((-13, 72), (13, 72), (0, 88), (-13, 104), (13, 104)):
        b.rivet((bx, 22.3, bz), axis="Y", radius_cm=0.85, height_cm=0.55, mat="Brass")
    add_box(b, "BackCrest", -36, 36, 27.0, 36.5, 124.0, 132.0, "DarkWood", bevel=0.65)
    add_box(b, "BackCrestArch", -22, 22, 27.5, 36.0, 131.0, 137.0, "DarkWood", bevel=0.55)
    b.ring_torus("ChairFinial", (0, 31.5, 139.0), 5.6, 1.1, mat="Brass", axis="Y", major_segs=18, minor_segs=8)
    b.add_collider((0.0, 0.0, 68.0), (78.0, 74.0, 142.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_guest_chair_r10(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_GuestChair", seed=10429, ground_mud_cm=8.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = sx * 26.0, sy * 24.0
            b.lathe(f"Leg_{sx}_{sy}", (lx, ly, 0.0), [(0, 2.0), (14, 2.4), (32, 3.4), (42, 3.8)], mat="DarkWood", axis="Z", sides=12)
            b.lathe(f"Foot_{sx}_{sy}", (lx, ly, 0.0), [(0, 2.3), (4.2, 2.9)], mat="Brass", axis="Z", sides=12)
    for sx in (-1, 1):
        b.beam(f"StrSide_{sx}", (sx * 26.0, -24.0, 13.0), (sx * 26.0, 24.0, 13.0), 2.2, 2.2, mat="DarkWood", endgrain=False, wear=0.0)
    b.beam("StrCross", (-26.0, 0.0, 13.0), (26.0, 0.0, 13.0), 2.4, 2.4, mat="DarkWood", endgrain=False, wear=0.0)
    add_box(b, "SeatFrame", -29, 29, -27, 27, 38.0, 44.0, "DarkWood", bevel=0.5)
    b.block("SeatCush", (0.0, -0.5, 46.8), (52.0, 49.0, 7.6), mat="VelvetCrimson", bevel_cm=2.6, segments=3)
    for sx in (-1, 1):
        add_box(b, f"ArmP_{sx}", sx * 28 - 2.5, sx * 28 + 2.5, -22, -17, 43.0, 64.0, "DarkWood", bevel=0.35)
        add_box(b, f"ArmR_{sx}", sx * 28 - 3.2, sx * 28 + 3.2, -24, 26, 62.0, 66.5, "DarkWood", bevel=0.45)
        add_box(b, f"BackP_{sx}", sx * 28 - 3, sx * 28 + 3, 21.0, 28.0, 43.0, 96.0, "DarkWood", bevel=0.4)
    add_box(b, "BackRailTop", -29, 29, 21.0, 28.5, 91.0, 98.0, "DarkWood", bevel=0.6)
    b.block("BackCush", (0.0, 22.0, 70.5), (48.0, 8.2, 41.0), mat="VelvetCrimson", bevel_cm=2.5, segments=3)
    for bx in (-12, 0, 12):
        b.rivet((bx, 17.8, 72.0), axis="Y", radius_cm=0.75, height_cm=0.55, mat="Brass")
    b.add_collider((0.0, 0.0, 49.0), (66.0, 62.0, 98.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_chaise_r10(out_dir: Path):
    b = AssetBuilder("SM_MagicShop_Chaise", seed=10210, ground_mud_cm=8.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.lathe(f"Leg_{sx}_{sy}", (sx * 62.0, sy * 27.0, 0.0), [(0, 2.2), (10, 3.0), (24, 4.2), (34, 4.5)], mat="DarkWood", axis="Z", sides=12)
            b.lathe(f"Foot_{sx}_{sy}", (sx * 62.0, sy * 27.0, 0.0), [(0, 2.4), (4.4, 3.0)], mat="Brass", axis="Z", sides=12)
    b.beam("StrFront", (-62.0, -27.0, 12.0), (62.0, -27.0, 12.0), 2.4, 2.4, mat="DarkWood", endgrain=False, wear=0.0)
    b.beam("StrBack",  (-62.0,  27.0, 12.0), (62.0,  27.0, 12.0), 2.4, 2.4, mat="DarkWood", endgrain=False, wear=0.0)
    add_box(b, "BaseFrame", -68, 68, -32, 32, 32.0, 40.0, "DarkWood", bevel=0.5)
    # Soft 3-seg sculpted seat cushion (2 paired buttoned cushions for parlor realism!)
    for cx in (-31.5, 31.5):
        b.block(f"SeatCush_{int(cx)}", (cx, 0.0, 44.8), (62.0, 60.0, 11.4), mat="VelvetCrimson", bevel_cm=3.4, segments=3)
    for sx in (-1, 1):
        b.lathe(f"RollArm_{sx}", (sx * 61.0, 0.0, 58.0), [(-30, 9.6), (30, 9.6)], mat="VelvetCrimson", axis="Y", sides=16)
        b.lathe(f"RollCap_{sx}", (sx * 61.0, -30.2, 58.0), [(0, 4.2), (1.0, 3.8)], mat="Brass", axis="Y", sides=12)
        add_box(b, f"ArmEnd_{sx}", sx * 66 - 3, sx * 66 + 3, -31, 31, 38.0, 62.0, "DarkWood", bevel=0.45)
    b.block("BackRest", (0.0, 26.8, 61.0), (128.0, 9.2, 26.0), mat="VelvetCrimson", bevel_cm=2.8, segments=3)
    add_box(b, "BackTopWood", -66, 66, 26.0, 32.5, 71.0, 75.5, "DarkWood", bevel=0.5)
    for bx in (-40, -14, 14, 40):
        b.rivet((bx, 22.1, 61.0), axis="Y", radius_cm=0.75, height_cm=0.55, mat="Brass")
    b.add_collider((0.0, 0.0, 37.5), (142.0, 68.0, 75.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_round_table_r10(out_dir: Path):
    """Carved tripod pedestal walnut parlor round table (exact top Z = 66.0 cm preserved!)."""
    b = AssetBuilder("SM_MagicShop_RoundTable", seed=10211, ground_mud_cm=8.0)
    b.lathe("Pedestal", (0, 0, 8.0), [
        (0, 12.5), (8, 7.5), (26, 10.8), (44, 6.8), (53, 15.5)
    ], mat="DarkWood", axis="Z", sides=16)
    b.lathe("PedRing", (0, 0, 32.0), [(0, 11.4), (3.0, 11.4)], mat="Brass", axis="Z", sides=16)
    # 3 carved tripod claw feet grounding firmly at Z = 0.0!
    for k in range(3):
        a = math.radians(k * 120 + 30)
        ca, sa = math.cos(a), math.sin(a)
        pts = [(6 * ca, 6 * sa, 16.0), (16 * ca, 16 * sa, 9.5), (27 * ca, 27 * sa, 3.8), (31 * ca, 31 * sa, 2.5)]
        b.sweep_section(f"FootLeg_{k}", pts, [(-2.4, -2.2), (2.4, -2.2), (2.4, 2.2), (-2.4, 2.2)], mat="DarkWood")
        b.lathe(f"FootShoe_{k}", (31 * ca, 31 * sa, 0.0), [(0, 3.0), (3.2, 2.6)], mat="Brass", axis="Z", sides=10)
    b.lathe("TableApron", (0, 0, 58.0), [(0, 32.5), (3.2, 34.5)], mat="DarkWood", axis="Z", sides=24)
    b.lathe("TableTop", (0, 0, 61.0), [(0, 36.5), (1.8, 38.2), (5.0, 38.0)], mat="OiledOak", axis="Z", sides=28, cap_mat="OiledOak")
    b.ring_torus("BrassRim", (0, 0, 63.6), 38.3, 0.85, mat="Brass", axis="Z", major_segs=28, minor_segs=8)
    b.add_collider((0.0, 0.0, 33.0), (78.0, 78.0, 66.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_lectern_r10(out_dir: Path):
    """Carved walnut & bronze reading lectern (preserves exact DeskVelvet slope & Z=108.1 for OpenBook!)."""
    b = AssetBuilder("SM_MagicShop_Lectern", seed=10205, ground_mud_cm=10.0)
    b.lathe("Base", (0, 0, 0), [(0, 26), (4, 25), (9, 17.5), (14, 14)], mat="DarkWood", axis="Z", sides=8)
    b.lathe("BaseBrass", (0, 0, 4.5), [(0, 24.8), (1.8, 23.6)], mat="Brass", axis="Z", sides=8)
    for k in range(4):
        a = math.radians(k * 90 + 45)
        b.beam(f"BaseButtress_{k}", (10 * math.cos(a), 10 * math.sin(a), 24.0),
               (23 * math.cos(a), 23 * math.sin(a), 5.0), 3.6, 3.6, mat="DarkWood", endgrain=False, wear=0.0)
    b.lathe("Pedestal", (0, 0, 14), [(0, 10.5), (10, 7.2), (46, 6.2), (62, 9.8), (76, 6.8), (86, 11.8)], mat="DarkWood", axis="Z", sides=14)
    b.lathe("PedBrass", (0, 0, 74), [(0, 10.6), (4.5, 10.6)], mat="Brass", axis="Z", sides=14)
    b.block("DeskBoard", (0, 0, 106.0), (66.0, 48.0, 3.6), mat="OiledOak", rot_deg=(20, 0, 0), bevel_cm=0.45)
    b.block("DeskVelvet", (0, 0, 107.6), (58.0, 40.0, 1.0), mat="VelvetCrimson", rot_deg=(20, 0, 0), bevel_cm=0.15)
    b.block("BookStop", (0, -21.0, 100.5), (62.0, 2.8, 4.2), mat="Brass", rot_deg=(20, 0, 0), bevel_cm=0.2)
    # Side brass book-rest corner brackets
    for sx in (-1, 1):
        b.block(f"SideBracket_{sx}", (sx * 31.5, 0.0, 105.0), (2.2, 46.0, 1.6), mat="Brass", rot_deg=(20, 0, 0), bevel_cm=0.10)
    b.add_collider((0.0, 0.0, 58.0), (66.0, 52.0, 116.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_credenza_r10(out_dir: Path):
    """Ornate walnut & bronze 3-bay sideboard cabinet (exact top Z = 92.0 cm preserved!)."""
    b = AssetBuilder("SM_MagicShop_Credenza", seed=10206, ground_mud_cm=10.0)
    hw, hd = 84.0, 26.0
    add_box(b, "Plinth", -hw - 1.5, hw + 1.5, -hd - 1.5, hd, 0.0, 9.0, "DarkWood", bevel=0.35)
    add_box(b, "PlinthIron", -hw - 1.8, hw + 1.8, -hd - 1.8, hd, 0.0, 2.4, "ScaleIron", bevel=0.10)
    add_box(b, "Body", -hw, hw, -hd, hd, 9.0, 86.0, "DarkWood", bevel=0.35)
    add_box(b, "TopSlab", -hw - 3, hw + 3, -hd - 3, hd + 1, 86.0, 92.0, "OiledOak", bevel=0.45)
    add_box(b, "TopBrass", -hw - 3.3, hw + 3.3, -hd - 3.3, -hd - 2.2, 85.4, 87.0, "Brass", bevel=0.10)
    for dx in (-52, 0, 52):
        add_box(b, f"DoorFrame_{dx}", dx - 22.5, dx + 22.5, -hd - 1.6, -hd + 0.4, 14.0, 80.0, "DarkWood", bevel=0.25)
        add_box(b, f"DoorPanel_{dx}", dx - 18.0, dx + 18.0, -hd - 2.0, -hd - 0.6, 18.5, 75.5, "OiledOak", bevel=0.25)
        add_box(b, f"DoorEsc_{dx}", dx - 2.0, dx + 2.0, -hd - 2.5, -hd - 1.6, 44.5, 51.5, "Brass", bevel=0.06)
        b.ring_torus(f"Pull_{dx}", (dx, -hd - 3.0, 47.0), 3.0, 0.6, mat="Brass", axis="Y", major_segs=14, minor_segs=6)
        # Forged-iron side butterfly hinges
        for hz in (24.0, 70.0):
            add_box(b, f"Hinge_{dx}_{int(hz)}", dx - 22.8, dx - 17.5, -hd - 2.2, -hd - 1.2, hz - 1.4, hz + 1.4, "ScaleIron", bevel=0.06)
    b.add_collider((0.0, 0.0, 46.0), (172.0, 56.0, 92.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_chandelier_r10(out_dir: Path):
    """R10 UPGRADE: Forged ScaleIron suspension chain + hammered antique-bronze scroll S-arms,
    flared wax drip cups & faceted warm honey-amber crystal lanterns (pivot Z=0 at ceiling!)."""
    b = AssetBuilder("SM_MagicShop_Chandelier", seed=10213, ground_mud_cm=0.0, is_wall_mounted=True)
    b.lathe("CeilingRose", (0, 0, 0), [(-7, 6), (-3, 12), (0, 14.5)], mat="ScaleIron", axis="Z", sides=14)
    b.beam("CenterRod", (0, 0, -4), (0, 0, -78), 2.8, 2.8, mat="ScaleIron", endgrain=False, wear=0.0)
    # Chain link torus beads down central shaft for authentic wrought-iron silhouette!
    for cz in (-14, -22, -30, -38, -50, -58):
        b.ring_torus(f"Chain_{abs(cz)}", (0, 0, cz), 3.4, 0.9, mat="ScaleIron", axis="X" if (abs(cz) // 8) % 2 else "Y", major_segs=12, minor_segs=6)
    b.lathe("BottomCup", (0, 0, -79), [(0, 5.2), (3.5, 3.0)], mat="Brass", axis="Z", sides=12)
    add_poly_sphere(b, "BottomDrop", (0, 0, -84), 5.6, "CrystalGlow", rings=10, segs=14)

    # Lower hammered iron-and-bronze band (R=54, Z=-68) + Upper crown ring (R=30, Z=-42)
    b.ring_torus("RingLow", (0, 0, -68), 54.0, 2.5, mat="ScaleIron", axis="Z", major_segs=32, minor_segs=8)
    b.ring_torus("RingLowTrim", (0, 0, -66.5), 54.4, 1.0, mat="Brass", axis="Z", major_segs=32, minor_segs=6)
    b.ring_torus("RingHigh", (0, 0, -42), 30.0, 2.0, mat="ScaleIron", axis="Z", major_segs=26, minor_segs=8)

    for k in range(8):
        a = k * math.tau / 8.0
        ca, sa = math.cos(a), math.sin(a)
        lx, ly = 54.0 * ca, 54.0 * sa
        b.lathe(f"CupLow_{k}", (lx, ly, -67), [(0, 6.2), (1.5, 6.6), (3.5, 4.0)], mat="Brass", axis="Z", sides=12)
        b.lathe(f"CryLow_{k}", (lx, ly, -63.5), [(0, 3.1), (7.5, 3.9), (13.2, 0.0)], mat="CrystalGlow", axis="Z", sides=6)
        if k % 2 == 0:
            # Curved scroll arm from hub to lower ring
            pts = [(2 * ca, 2 * sa, -72), (24 * ca, 24 * sa, -76), (42 * ca, 42 * sa, -70), (lx, ly, -68)]
            b.sweep_section(f"ScrollLow_{k}", pts, [(-1.0, -1.3), (1.0, -1.3), (1.0, 1.3), (-1.0, 1.3)], mat="Brass")
            b.beam(f"Susp_{k}", (0, 0, -24), (lx, ly, -67), 1.4, 1.4, mat="ScaleIron", endgrain=False, wear=0.0)
            ux, uy = 30.0 * ca, 30.0 * sa
            b.beam(f"StrutHi_{k}", (0, 0, -42), (ux, uy, -42), 1.6, 1.6, mat="Brass", endgrain=False, wear=0.0)
            b.lathe(f"CupHi_{k}", (ux, uy, -41), [(0, 4.8), (2.6, 3.2)], mat="Brass", axis="Z", sides=10)
            b.lathe(f"CryHi_{k}", (ux, uy, -38.5), [(0, 2.6), (6.5, 3.3), (11.2, 0.0)], mat="CrystalGlow", axis="Z", sides=6)

    b.add_collider((0.0, 0.0, -52.0), (112.0, 112.0, 74.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def build_wall_decor_r10(out_dir: Path):
    """R10 UPGRADE: Museum corner-clasp frames on all 4 24-Rune Star Charts, refined brass telescope focus
    knob & tripod spreader ring, and bronze foot-shoes on rolling library ladder."""
    b = AssetBuilder("SM_MagicShop_WallDecor", seed=10440, ground_mud_cm=0.0, is_wall_mounted=True)

    def add_gilded_chart(tag, loc, rot_deg, w=94.0, h=114.0):
        b.push_xform(loc_cm=loc, rot_deg=rot_deg)
        hw, hh = w * 0.5, h * 0.5
        add_box(b, f"{tag}_Top", -hw, hw, -4.8, 0.0, hh - 6.8, hh, "DarkWood", bevel=0.38)
        add_box(b, f"{tag}_Bot", -hw, hw, -4.8, 0.0, -hh, -hh + 6.8, "DarkWood", bevel=0.38)
        add_box(b, f"{tag}_L", -hw, -hw + 6.8, -4.8, 0.0, -hh + 6.8, hh - 6.8, "DarkWood", bevel=0.38)
        add_box(b, f"{tag}_R", hw - 6.8, hw, -4.8, 0.0, -hh + 6.8, hh - 6.8, "DarkWood", bevel=0.38)
        add_box(b, f"{tag}_GildT", -hw + 6.2, hw - 6.2, -3.4, -1.0, hh - 8.2, hh - 6.5, "Brass", bevel=0.10)
        add_box(b, f"{tag}_GildB", -hw + 6.2, hw - 6.2, -3.4, -1.0, -hh + 6.5, -hh + 8.2, "Brass", bevel=0.10)
        # Corner antique-bronze clasp plates
        for sx in (-1, 1):
            for sz in (-1, 1):
                cx_k = sx * (hw - 3.6)
                cz_k = sz * (hh - 3.6)
                add_box(b, f"{tag}_Clasp_{sx}_{sz}", cx_k - 3.8, cx_k + 3.8, -5.2, -4.4, cz_k - 3.8, cz_k + 3.8, "Brass", bevel=0.08)
        add_planar_uv_quad_box(b, f"{tag}_Chart", (0.0, -1.6, 0.0), (w - 13.4, 1.4, h - 13.4), "RuinStarChart")
        b.pop_xform()

    add_gilded_chart("Chart_1F_StairE", (415.8, 645.0, 268.0), (0.0, 0.0, -90.0), w=92.0, h=110.0)
    add_gilded_chart("Chart_2F_SouthL", (-348.0, 895.8, 550.0), (0.0, 0.0, 0.0), w=84.0, h=106.0)
    add_gilded_chart("Chart_2F_SouthR", (-52.0, 895.8, 550.0), (0.0, 0.0, 0.0), w=96.0, h=116.0)
    add_gilded_chart("Chart_2F_East",   (415.8, 428.0, 550.0), (0.0, 0.0, -90.0), w=84.0, h=104.0)

    # 1F Rolling Walnut Library Ladder with forged-iron shoes & brass under-rung tie rods
    for ly in (202.0, 242.0):
        b.beam(f"LibLadRail_{int(ly)}", (-316.0, ly, 0.0), (-351.0, ly, 272.0), 4.2, 6.8, mat="DarkWood", endgrain=False, wear=0.0)
        add_box(b, f"LibLadShoe_{int(ly)}", -319.5, -312.5, ly - 2.6, ly + 2.6, 0.0, 6.0, "ScaleIron", bevel=0.14)
        b.ring_torus(f"LibLadHook_{int(ly)}", (-351.0, ly, 272.5), 3.6, 0.9, mat="Brass", axis="Y", major_segs=14, minor_segs=6)
    for k in range(1, 9):
        t = k / 9.0
        lx = -316.0 + t * (-351.0 - (-316.0))
        lz = t * 272.0
        b.beam(f"LibLadRung_{k}", (lx, 202.0, lz), (lx, 242.0, lz), 3.6, 2.8, mat="OiledOak", endgrain=False, wear=0.0)
        b.beam(f"LibLadRod_{k}", (lx + 1.8, 202.0, lz - 2.2), (lx + 1.8, 242.0, lz - 2.2), 0.9, 0.9, mat="Brass", endgrain=False, wear=0.0)

    # 2F Hero Accent: Brass Observatory Spyglass Telescope with tripod spreader ring & focus dial!
    tx, ty, tz = 362.0, 294.0, Z_2F
    for k in range(3):
        a = math.radians(k * 120 + 25)
        fx, fy = tx + 30.0 * math.cos(a), ty + 30.0 * math.sin(a)
        mx, my = tx + 18.0 * math.cos(a), ty + 18.0 * math.sin(a)
        b.beam(f"TeleLeg_{k}", (fx, fy, tz), (tx + 5.0 * math.cos(a), ty + 5.0 * math.sin(a), tz + 114.0), 3.4, 3.4, mat="DarkWood", endgrain=False, wear=0.0)
        b.beam(f"TeleSpread_{k}", (tx, ty, tz + 48.0), (mx, my, tz + 54.0), 1.3, 1.3, mat="Brass", endgrain=False, wear=0.0)
        b.lathe(f"TeleFoot_{k}", (fx, fy, tz), [(0, 2.4), (5.5, 2.2)], mat="Brass", axis="Z", sides=8)
    b.lathe("TeleSpreadHub", (tx, ty, tz + 46.5), [(0, 4.2), (3.2, 4.2)], mat="Brass", axis="Z", sides=10)
    b.lathe("TeleHub", (tx, ty, tz + 110.0), [(0, 7.5), (8, 7.5), (14, 4.5), (22, 4.5)], mat="Brass", axis="Z", sides=14)
    b.push_xform(loc_cm=(tx, ty, tz + 132.0), rot_deg=(0.0, -14.0, 0.0))
    b.lathe("TeleTube", (0, 0, 0), [(-36, 2.0), (-26, 2.6), (-24, 4.2), (24, 5.8), (44, 7.2), (48, 7.8)], mat="Brass", axis="X", sides=20)
    for rx_ring, rr_ring in ((-24.0, 4.4), (0.0, 5.1), (24.0, 6.0), (44.0, 7.4)):
        b.ring_torus(f"TeleBand_{int(rx_ring)}", (rx_ring, 0, 0), rr_ring, 0.55, mat="ScaleIron", axis="X", major_segs=18, minor_segs=6)
    b.lathe("TeleFocusKnob", (-20, 4.8, -1.5), [(0, 1.6), (2.2, 2.4)], mat="Brass", axis="Y", sides=12)
    b.lathe("TeleLens", (46, 0, 0), [(0, 6.8), (1.5, 6.8)], mat="ChapelGlass", axis="X", sides=16, cap_mat="ChapelGlass")
    b.lathe("TeleFind", (6, 0, 10.5), [(-12, 1.4), (16, 2.0)], mat="Brass", axis="X", sides=12)
    b.beam("TeleFindM1", (-4, 0, 5.0), (-4, 0, 10.5), 1.4, 1.4, mat="Brass", endgrain=False, wear=0.0)
    b.beam("TeleFindM2", (14, 0, 5.5), (14, 0, 10.5), 1.4, 1.4, mat="Brass", endgrain=False, wear=0.0)
    b.pop_xform()

    b.add_collider((tx, ty, tz + 68.0), (66.0, 66.0, 136.0))
    return b.finish(out_dir, lod_ratios=(1.0, 0.50, 0.25))


def main():
    mpath = OUT_ROOT / "model-manifest.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8"))

    targets = [
        ("Architecture", True,  build_floors_r10),
        ("Architecture", True,  build_balcony_r10),
        ("Architecture", False, build_wall_decor_r10),
        ("Fixtures",     False, build_bookcase_r10),
        ("Fixtures",     False, build_staff_rack_r10),
        ("Fixtures",     False, build_octagon_stand_r10),
        ("Fixtures",     False, build_counter_r10),
        ("Fixtures",     False, build_exec_desk_r10),
        ("Fixtures",     False, build_archmage_chair_r10),
        ("Fixtures",     False, build_guest_chair_r10),
        ("Fixtures",     False, build_chaise_r10),
        ("Fixtures",     False, build_round_table_r10),
        ("Fixtures",     False, build_lectern_r10),
        ("Fixtures",     False, build_credenza_r10),
        ("Fixtures",     False, build_chandelier_r10),
    ]

    rebuilt = {}
    for subdir, complex_col, fn in targets:
        clear_scene()
        out_sub = EXCHANGE_DIR / subdir
        info = fn(out_sub)
        info["dest_subdir"] = subdir
        info["complex_collision"] = complex_col
        if info["open_edges"] > 0:
            raise RuntimeError(f"Open edges on {info['name']}: {info['open_edges']}")
        if subdir == "Fixtures" and info["name"] != "SM_MagicShop_Chandelier" and abs(info["bounds_min_cm"][2]) > 0.25:
            raise RuntimeError(f"Zero-float violation on {info['name']}: Z_min={info['bounds_min_cm'][2]}")
        rebuilt[info["name"]] = info
        print(f"R10 OK {info['name']:30s} size={info['size_cm']} zmin={info['bounds_min_cm'][2]:+6.2f} "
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
    print("R10 FULL-ASSEMBLY ZERO-FLOAT & 6-STATION NPC CHECK: ALL PASS!")


if __name__ == "__main__":
    main()
