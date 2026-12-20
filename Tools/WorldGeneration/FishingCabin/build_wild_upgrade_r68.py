"""Blender 5.1 Museum-Grade `_Wild` (Storm-Damaged) Full Model & Material Sync Upgrade (`FishingCabin-R68`).

Upgrades EVERY `_Wild` asset of the Fishing Cabin compound to match the exact 3A craft & deep dark-oiled
Normandy material harmony of our approved R67 Restored compound:
  1. Storm-Damaged Normandy Double Doors (`SM_FC_DoorLeaf_Wild_L` / `SM_FC_DoorLeaf_Wild_R`):
     - Exact `SM_FC_DoorLeaf` architecture (dark hewn oak stiles/rails, 3-board raised walnut lower panel,
       3 bilateral spear-tip rusted iron straps, iron kick plate, brass escutcheon & drop-ring pull)
       WITH jagged shattered glass shards & snapped upper muntins (+0 MB VRAM reusing TailorShop materials, 3 LODs!).
  2. Upgraded 3A Yard Hero Ruins (Dedicated 4096x4096 Full-PBR Atlas per prop!):
     - `SM_FC_FishDryingRack_Wild` (`Wild_ExtSet01_FishDryingRack` 4K): stone pad blocks, tilted & collapsed
       dark-oiled oak A-frames w/ riveted rusted iron gussets & trunnels, half-smashed 3D slate-shingle rain
       canopy + 14 fallen slates, broken poles w/ rusted S-hooks & frayed hemp cord, overturned iron-strapped
       walnut brine trough w/ bent copper spout & shattered stoneware salt crock shards!
     - `SM_FC_DryingNetFrame_Wild` (`Wild_ExtSet02_DryingNetFrame` 4K): BOTH carved octagonal limestone plinths
       + rusted iron base shoe collars & bolts, tilted dark-oak left post w/ slate finial + snapped right post
       w/ fallen slate finial, rusted iron bands, dense tattered 3D diamond braided-hemp fishing net sagging
       into the mud, scattered amber/red-oxide cork floats & stone hem sinkers!
     - `SM_FC_Signpost_Wild` (`Wild_ExtSet03_FishSignpost` 4K): carved octagonal mossy limestone plinth + rusted
       iron flange collar & 4 bolts, leaning chamfered dark oak post w/ 3 rusted iron collars, half-smashed
       overlapping 3D slate gable rain-cap + fallen roof slates, bent S-scroll forged-iron bracket, snapped
       chains holding crooked high-relief 3D carved wooden trout plaque & fallen splintered arrow board!
  3. NEW 3A Covered Veranda Storm Ruins (`SM_FC_Wild_VerandaDebris` — `Wild_ExtSet04_VerandaDebris` 4K):
     - Toppled stave-busted dark-oak Catch Tub w/ bent rusted iron hoop & spilled planks, overturned Bait Bucket,
       crushed Wicker Creel w/ snapped lid, soggy tangled Mooring Rope & fallen roof slates!
  4. Selective Re-Bake of `SM_FC_FishingCabin_Wild` (Set 12 `Set13_Wild_StormDebris`) & `SM_FC_LakePier_Wild`
     (Set 12 `Wild_Set13_Pier_StormDebris`) with upgraded 3-board crooked walnut shutters + deep storm-soaked
     `WildDebrisWood` & deep oxidized `RustyIron` (keeping Sets 0..11 100% bit-identical!).
  5. Renders 4-Panel Cycles AgX `_Wild` Showcase QA Sheet!
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

R68_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R68_WildUpgrade_20261218")
R68_BLEND = R68_ROOT / "Blender"
R68_FBX = R68_ROOT / "FBX"
R68_DOORS = R68_ROOT / "Doors"
R68_TEX4K = R68_ROOT / "Textures4K"
R68_REV = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R68_WildUpgrade_20261218")
R68_TILES = R68_REV / "Tiles"
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

R2_TEX4K = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R2_4KPBR_20261217/Textures4K")
R2_BLEND = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R2_4KPBR_20261217/Blender")

WILD_YARD_SETS = [
    "Wild_ExtSet01_FishDryingRack",
    "Wild_ExtSet02_DryingNetFrame",
    "Wild_ExtSet03_FishSignpost",
    "Wild_ExtSet04_VerandaDebris",
]
CABIN_DEBRIS_SETS = [
    "Set13_Wild_StormDebris",
    "Wild_Set13_Pier_StormDebris",
]

if __name__ == "__main__" and "--postprocess" in sys.argv:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    for sdir_root, sname in ([(R68_TEX4K, s) for s in WILD_YARD_SETS] + [(R68_TEX4K, s) for s in CABIN_DEBRIS_SETS]):
        sdir = sdir_root / sname
        n_gl = np.array(Image.open(sdir / f"T_FC_{sname}_N_GL.png").convert("RGB"), dtype=np.uint8)
        n_dx = n_gl.copy()
        n_dx[:, :, 1] = 255 - n_dx[:, :, 1]
        Image.fromarray(n_dx, mode="RGB").save(sdir / f"T_FC_{sname}_N_DX.png", compress_level=6)
        ao = np.array(Image.open(sdir / f"T_FC_{sname}_AO.png").convert("L"), dtype=np.uint8)
        r = np.array(Image.open(sdir / f"T_FC_{sname}_R.png").convert("L"), dtype=np.uint8)
        m = np.array(Image.open(sdir / f"T_FC_{sname}_M.png").convert("L"), dtype=np.uint8)
        Image.fromarray(np.stack([ao, r, m], axis=-1), mode="RGB").save(sdir / f"T_FC_{sname}_ORM.png", compress_level=6)
        print(f"[R68-POST] Derived 4K N_DX + ORM for {sname}", flush=True)

    tiles = [
        ("1. _Wild M4 坍塌晾鱼架 (碎石板雨檐/深色浸水橡木/锈钩/破陶罐)", R68_TILES / "01_Wild_M4_Rack.png"),
        ("2. _Wild M7 破损晒网架 (双八角石墩/断柱/垂地真3D破网/散落浮标)", R68_TILES / "02_Wild_M7_NetFrame.png"),
        ("3. _Wild M7 歪斜雕鱼路牌 (八角石墩/坍塌石板檐/断链/落地路标)", R68_TILES / "03_Wild_M7_Signpost.png"),
        ("4. _Wild 破损诺曼底双门(碎玻璃/断窗棂) & 宽廊翻倒破损渔具", R68_TILES / "04_Wild_Doors_VerandaDebris.png"),
    ]
    tw, th = 1280, 820
    pad, hdr = 16, 60
    sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 2 + pad * 3 + hdr), (16, 20, 24))
    draw = ImageDraw.Draw(sheet)
    try:
        font_h = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 26)
        font_t = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 19)
    except Exception:
        font_h = font_t = ImageFont.load_default()
    draw.text((pad, 14), "FishingCabin-R68 _Wild 损毁态全套 3A 精雕与深色浸水材质同步升级 · Cycles AgX 四板", fill=(238, 242, 248), font=font_h)
    for idx, (label, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        rr, cc = divmod(idx, 2)
        x = pad + cc * (tw + pad)
        y = hdr + pad + rr * (th + pad)
        sheet.paste(im, (x, y))
        draw.rectangle([x, y, x + tw, y + 36], fill=(12, 16, 20))
        draw.text((x + 12, y + 6), label, fill=(242, 222, 170), font=font_t)
    out_sheet = R68_REV / "FishingCabin_R68_WildUpgrade_Cycles_Sheet.png"
    sheet.save(out_sheet, optimize=True)
    sheet.save(ART_DIR / "FishingCabin_R68_WildUpgrade_Cycles_Sheet.png", optimize=True)
    print(f"[R68-SHEET] Saved -> {out_sheet}", flush=True)
    sys.exit(0)

import bmesh
import bpy
from mathutils import Euler, Vector

THIS_DIR = Path(__file__).resolve().parent
PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
for _p in (THIS_DIR, PROPS_LIB, TOOLS_HL):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import fc_r2_materials_and_uv as fc_uv
import props_geom
from props_geom import AssetBuilder
from bake_audit_render_m1m2_r2_4kpbr import _shoot, audit_mesh_object
from build_bake_yard_and_veranda_r6_4kpbr import (
    _add_oct_limestone_plinth,
    _add_sculpted_trout_guild_plaque,
    _add_slate_shingle_slope,
    _to_ue_colliders,
    ue_bounds_cm,
)
from build_fishing_cabin_interior_r3_hero import InteriorBuilder
from build_fishing_cabin_m1m2_r2_hero import build_fishing_cabin_r2, build_lake_pier_r2
from fc_r2_materials_and_uv import load_image_cached

# ==============================================================================
# DEEP STORM-SOAKED NORMANDY `_Wild` MATERIAL CALIBRATION (ZERO PALE DRIFTWOOD!)
# ==============================================================================
fc_uv.APPROVED_SOURCES["WildDebrisWood"].update({
    "tint": (0.19, 0.145, 0.108), "rough_scale": 0.90, "normal_str": 1.48, "moss_blend": 0.45, "uv_scale": 0.95,
})
fc_uv.APPROVED_SOURCES["DarkHewnTimber"].update({
    "tint": (0.12, 0.088, 0.062), "rough_scale": 0.82, "normal_str": 1.52, "moss_blend": 0.36, "uv_scale": 0.85,
})
fc_uv.APPROVED_SOURCES["WarmPlanedOak"].update({
    "tint": (0.36, 0.25, 0.16), "rough_scale": 0.82, "normal_str": 1.44, "moss_blend": 0.28, "uv_scale": 0.68,
})
fc_uv.APPROVED_SOURCES["DebarkedOakPiling"].update({
    "tint": (0.15, 0.108, 0.075), "rough_scale": 0.86, "normal_str": 1.46, "moss_blend": 0.42, "uv_scale": 1.05,
    "waterline_algae": False,
})
fc_uv.APPROVED_SOURCES["CarvedHeartwoodOak"].update({
    "tint": (0.38, 0.22, 0.12), "rough_scale": 0.72, "normal_str": 1.38, "moss_blend": 0.25, "uv_scale": 0.50,
})
fc_uv.APPROVED_SOURCES["RustyIron"].update({
    "tint": (0.46, 0.28, 0.20), "rough_scale": 0.90, "normal_str": 1.38, "metallic": 0.46,
})
fc_uv.APPROVED_SOURCES["ForgedIron"].update({
    "tint": (0.38, 0.34, 0.32), "rough_scale": 0.80, "normal_str": 1.30, "metallic": 0.72,
})
fc_uv.APPROVED_SOURCES["BraidedHempRope"].update({
    "tint": (0.54, 0.48, 0.34), "rough_scale": 0.96, "normal_str": 1.45, "moss_blend": 0.22, "uv_scale": 0.20,
})
fc_uv.APPROVED_SOURCES["ChiseledFlagstone"].update({
    "tint": (0.54, 0.54, 0.48), "rough_scale": 0.94, "normal_str": 1.30, "moss_blend": 0.42,
})
fc_uv.APPROVED_SOURCES["NormandySlate"].update({
    "tint": (0.32, 0.37, 0.42), "rough_scale": 0.86, "normal_str": 1.32, "moss_blend": 0.38,
})
fc_uv.APPROVED_SOURCES["AntiqueBrass"].update({
    "tint": (0.56, 0.48, 0.32), "rough_scale": 0.78, "normal_str": 1.15, "metallic": 0.68,
})

props_geom.UV_SCALES_M.update({
    "HewnOak": 0.95, "CabinetWalnut": 0.90, "ForgedIron": 0.42, "AntiqueBrass": 0.36, "WindowGlass": 0.90,
})
props_geom.PREVIEW_COLORS.update({
    "HewnOak": (0.11, 0.072, 0.046), "CabinetWalnut": (0.20, 0.13, 0.075),
    "ForgedIron": (0.14, 0.09, 0.07), "AntiqueBrass": (0.42, 0.34, 0.16), "WindowGlass": (0.44, 0.52, 0.56),
})

S_EXT = 0


# ==============================================================================
# 1. STORM-DAMAGED NORMANDY DOUBLE DOOR LEAVES (`SM_FC_DoorLeaf_Wild_L/R`)
# ==============================================================================
def build_wild_door_leaf(out_dir: Path, side: str) -> dict:
    """Storm-damaged Normandy door leaf matching SM_FC_DoorLeaf_L/R architecture:
    shattered jagged glass remnants in 2x2 upper sash, snapped muntin, crooked strap hinge, weathered boards!"""
    assert side in ("L", "R")
    sgn = 1.0 if side == "L" else -1.0
    w, h, t, z0_clr = 75.8, 243.0, 5.8, 1.0
    b = AssetBuilder(f"SM_FC_DoorLeaf_Wild_{side}", seed=202612280 + (0 if side == "L" else 1), ground_mud_cm=46.0)

    def ybox(lbl, y_a, y_b, x0, x1, z0, z1, mat, bev=0.25):
        lo, hi = sorted((sgn * y_a, sgn * y_b))
        cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (lo + hi), 0.5 * (z0 + z1)
        return b.block(lbl, (cx, cy, cz), (abs(x1 - x0), abs(hi - lo), abs(z1 - z0)), mat=mat, bevel_cm=bev)

    # Outer stiles & rails (intact structural timber frame so silhouette matches Restored doors 1:1!)
    ybox("StileHinge", 0.0, 12.6, -t * 0.5, t * 0.5, z0_clr, h, "HewnOak", bev=0.32)
    ybox("StileMeet", w - 12.6, w, -t * 0.5, t * 0.5, z0_clr, h - (8.0 if side == "R" else 0.0), "HewnOak", bev=0.32)
    ybox("RailBot", 12.6, w - 12.6, -t * 0.5, t * 0.5, z0_clr, 28.0, "HewnOak", bev=0.30)
    ybox("RailMid", 12.6, w - 12.6, -t * 0.5, t * 0.5, 130.0, 148.0, "HewnOak", bev=0.30)
    ybox("RailTop", 12.6, w - 12.6, -t * 0.5, t * 0.5, 220.0, h, "HewnOak", bev=0.30)

    # Recessed 3-board walnut lower panel (center board knocked slightly ajar / cracked gap on Right leaf!)
    panel_w = (w - 25.2) / 3.0
    for bi in range(3):
        ya = 12.6 + bi * panel_w + 0.30
        yb = 12.6 + (bi + 1) * panel_w - 0.30
        if side == "R" and bi == 1:
            # Partially split middle board (lower 65% intact, jagged gap above!)
            ybox(f"LowBoard_{bi}", ya, yb, -1.65, 1.65, 28.0, 96.0, "CabinetWalnut", bev=0.22)
        else:
            ybox(f"LowBoard_{bi}", ya, yb, -1.65, 1.65, 28.0, 130.0, "CabinetWalnut", bev=0.22)
    for fx in (-1.0, 1.0):
        x_lo, x_hi = (-2.55, -1.65) if fx < 0 else (1.65, 2.55)
        ybox(f"MoldTop_{int(fx)}", 15.6, w - 15.6, x_lo, x_hi, 123.5, 127.0, "HewnOak", bev=0.18)
        ybox(f"MoldBot_{int(fx)}", 15.6, w - 15.6, x_lo, x_hi, 31.0, 34.5, "HewnOak", bev=0.18)
        ybox(f"MoldL_{int(fx)}", 15.6, 19.0, x_lo, x_hi, 34.5, 123.5, "HewnOak", bev=0.18)
        ybox(f"MoldR_{int(fx)}", w - 19.0, w - 15.6, x_lo, x_hi, 34.5, 123.5, "HewnOak", bev=0.18)
        kx_lo, kx_hi = (-t * 0.5 - 0.65, -t * 0.5 + 0.05) if fx < 0 else (t * 0.5 - 0.05, t * 0.5 + 0.65)
        ybox(f"KickPlate_{int(fx)}", 3.0, w - 3.0, kx_lo, kx_hi, z0_clr + 2.2, 16.5, "ForgedIron", bev=0.12)

    # Storm-smashed upper 2x2 leaded-glass sash: snapped muntin stubs + jagged corner glass remnants!
    ym, bt = w * 0.5, 1.45
    if side == "L":
        # Vertical muntin intact lower half, snapped upper half; 1 intact corner pane + 2 small corner shards!
        ybox("GlassMulV_Bot", ym - bt, ym + bt, -1.9, 1.9, 148.0, 196.0, "HewnOak", bev=0.14)
        ybox("GlassMulH_L", 12.6, ym - bt, -1.9, 1.9, 182.5, 185.5, "HewnOak", bev=0.14)
        ybox("GlassMulH_RStub", ym + bt, ym + 11.0, -1.9, 1.9, 182.5, 185.5, "HewnOak", bev=0.14)
        # 1 surviving cracked lower-left pane + 2 corner shards
        ybox("GlassSurvive", 12.6, ym - bt, -0.25, 0.25, 148.0, 182.5, "WindowGlass", bev=0.0)
        ybox("GlassShard1", 12.6, 25.0, -0.25, 0.25, 206.0, 220.0, "WindowGlass", bev=0.0)
        ybox("GlassShard2", w - 24.0, w - 12.6, -0.25, 0.25, 148.0, 162.0, "WindowGlass", bev=0.0)
    else:
        # Right leaf: upper pane smashed completely open, surviving upper-right pane + snapped vertical stub!
        ybox("GlassMulV_Top", ym - bt, ym + bt, -1.9, 1.9, 178.0, 220.0, "HewnOak", bev=0.14)
        ybox("GlassMulH_R", ym + bt, w - 12.6, -1.9, 1.9, 182.5, 185.5, "HewnOak", bev=0.14)
        ybox("GlassSurviveR", ym + bt, w - 12.6, -0.25, 0.25, 185.5, 220.0, "WindowGlass", bev=0.0)
        ybox("GlassShardR", 12.6, 23.0, -0.25, 0.25, 148.0, 164.0, "WindowGlass", bev=0.0)

    # Forged-iron spear-tip strap hinges (top hinge missing/ripped on Left leaf so it hangs askew!)
    strap_len = 46.0
    hinge_zs = (21.0, 139.0) if side == "L" else (21.0, 139.0, 231.0)
    for idx_h, hz in enumerate(hinge_zs):
        b.lathe(f"Knuckle_{idx_h}", (0.0, sgn * 1.4, hz), [(-4.8, 2.0), (4.8, 2.0)], mat="ForgedIron", axis="Z", sides=10)
        for fx in (-1.0, 1.0):
            sx_lo, sx_hi = (-t * 0.5 - 1.05, -t * 0.5 + 0.05) if fx < 0 else (t * 0.5 - 0.05, t * 0.5 + 1.05)
            ybox(f"Strap_{idx_h}_{int(fx)}", 0.8, strap_len, sx_lo, sx_hi, hz - 3.0, hz + 3.0, "ForgedIron", bev=0.18)
            ybox(f"StrapTip_{idx_h}_{int(fx)}", strap_len - 1.0, strap_len + 5.2, sx_lo + 0.1, sx_hi - 0.1, hz - 4.4, hz + 4.4, "ForgedIron", bev=0.35)
            for ry_b in (8.5, 21.0, 34.0, 44.0):
                b.bolt((fx * (t * 0.5 + 1.05), sgn * ry_b, hz), axis="X", radius_cm=0.78, height_cm=0.65, mat="ForgedIron")

    # Handle escutcheon & brass drop-ring pull
    handle_y = sgn * (w - 9.2)
    handle_z = 109.0
    for fx in (-1.0, 1.0):
        bx_lo, bx_hi = (-t * 0.5 - 0.95, -t * 0.5 + 0.05) if fx < 0 else (t * 0.5 - 0.05, t * 0.5 + 0.95)
        ybox(f"HandleBack_{int(fx)}", w - 12.2, w - 6.2, bx_lo, bx_hi, handle_z - 9.5, handle_z + 7.5, "ForgedIron", bev=0.22)
        b.lathe(f"Escutcheon_{int(fx)}", (fx * (t * 0.5 + 0.95), handle_y, handle_z + 1.2),
                [(-0.4, 4.4), (0.9, 3.6), (1.5, 1.9)], mat="AntiqueBrass", axis="X", sides=14)
        b.ring_torus(f"PullRing_{int(fx)}", (fx * (t * 0.5 + 3.2), handle_y, handle_z - 3.8),
                     4.3, 0.82, mat="AntiqueBrass", axis="X", major_segs=18, minor_segs=8)

    b.add_collider((0.0, sgn * w * 0.5, h * 0.5), (t + 2.2, w, h))
    return b.finish(out_dir, lod_ratios=(1.0, 0.52, 0.26))


# ==============================================================================
# 2. 3A UPGRADED `_Wild` YARD HERO TRIO + VERANDA STORM DEBRIS
# ==============================================================================
def build_wild_fish_drying_rack_r68() -> tuple[bpy.types.Object, list[dict]]:
    """3A Storm-Collapsed Fish Drying Rack matching R6 Restored architecture & density (~10k+ tris!)."""
    b = InteriorBuilder("SM_FC_FishDryingRack_Wild", seed=202612291)
    m_frame = "DarkHewnTimber"
    m_rot = "WildDebrisWood"
    m_plank = "WarmPlanedOak"
    m_pole = "DebarkedOakPiling"
    m_iron = "RustyIron"
    m_slate = "NormandySlate"
    m_rope = "BraidedHempRope"

    # 1. All 4 Mossy Chiseled Stone Footing Pads (exact match to Restored!)
    for sx in (-96.0, 96.0):
        for sy in (-40.0, 40.0):
            b.block((sx, sy, -1.0), (22.0, 22.0, 14.0), "ChiseledFlagstone", S_EXT,
                    rot_deg=(0.0, 0.0, 6.0 if sy > 0 else -7.0), bevel_cm=1.4, segments=2, jitter_uv=True)

    # 2. Right A-Frame Trestle (still upright, tilted -11 deg inward, complete w/ riveted iron gussets, trunnels & U-cradle!)
    b.block((92.0, 2.0, 9.5), (14.5, 100.0, 13.0), m_frame, S_EXT, rot_deg=(0.0, 0.0, 6.0), bevel_cm=1.1, segments=2, long_axis=1)
    b.beam((94.0, -38.0, 12.0), (76.0, -2.0, 194.0), 10.8, 10.8, m_frame, S_EXT, bevel_cm=0.95, segments=2)
    b.beam((94.0,  42.0, 12.0), (76.0,  4.0, 194.0), 10.8, 10.8, m_frame, S_EXT, bevel_cm=0.95, segments=2)
    b.block((89.0, 2.0, 46.0), (13.0, 76.0, 9.8), m_frame, S_EXT, rot_deg=(0.0, -8.0, 6.0), bevel_cm=0.80, long_axis=1)
    b.block((80.0, 2.0, 148.0), (13.0, 34.0, 9.0), m_frame, S_EXT, rot_deg=(0.0, -8.0, 6.0), bevel_cm=0.70, long_axis=1)
    # Riveted rusted iron apex gusset & T-straps on right A-frame
    b.block((76.0, 1.0, 192.0), (13.4, 16.0, 12.0), m_iron, S_EXT, rot_deg=(0.0, -9.0, 6.0), bevel_cm=0.40)
    for fx in (-6.8, 6.8):
        b.block((76.0 + fx, 1.0, 180.0), (1.4, 17.0, 18.0), m_iron, S_EXT, rot_deg=(0.0, -9.0, 6.0), bevel_cm=0.22)
    # Lower outrigger bracket + frayed rope lashing
    b.block((83.0, -18.0, 112.0), (13.0, 19.0, 7.4), m_frame, S_EXT, rot_deg=(0.0, -8.0, 6.0), bevel_cm=0.55)
    for wz in (160.0, 164.0):
        b.torus((78.0, 1.0, wz), 6.5, 1.0, m_rope, S_EXT, axis="X", major_segs=14, minor_segs=6)

    # 3. Left A-Frame Trestle (Storm-Collapsed Flat onto Ground & Stone Pads!)
    b.block((-82.0, -8.0, 8.0), (14.5, 98.0, 13.0), m_rot, S_EXT, rot_deg=(5.0, 12.0, -18.0), bevel_cm=1.0, segments=2, long_axis=1)
    b.beam((-90.0, -28.0, 13.0), (-22.0, 22.0, 36.0), 10.6, 10.6, m_rot, S_EXT, bevel_cm=0.85, segments=2)
    b.beam((-76.0,  30.0, 11.0), (-16.0, 34.0, 32.0), 10.4, 10.4, m_rot, S_EXT, bevel_cm=0.85, segments=2)
    b.block((-52.0, 12.0, 22.0), (12.5, 68.0, 9.2), m_rot, S_EXT, rot_deg=(12.0, -68.0, -14.0), bevel_cm=0.70, long_axis=1)
    b.block((-20.0, 26.0, 34.0), (13.0, 15.0, 11.5), m_iron, S_EXT, rot_deg=(10.0, -72.0, -16.0), bevel_cm=0.40)

    # 4. Half-Collapsed 3D Normandy Slate Rain Canopy Hanging Off Right Apex + 14 Fallen Slates in Mud!
    b.beam((-64.0, -12.0, 56.0), (96.0, 2.0, 210.0), 9.5, 10.0, m_rot, S_EXT, bevel_cm=0.70)
    # Surviving right half of sloped slate canopy (tilted dramatically!)
    _add_slate_shingle_slope(b, 14.0, 114.0, 0.0, -44.0, 214.0, 186.0, rows=3, cols=5, mat=m_slate, seed=810)
    _add_slate_shingle_slope(b, 14.0, 114.0, 2.0,  46.0, 214.0, 186.0, rows=3, cols=5, mat=m_slate, seed=811)
    for ri in range(4):
        b.block((26.0 + ri * 24.0, 1.0, 216.0), (24.5, 11.5, 5.2), "RidgeSlateTile", S_EXT, rot_deg=(0.0, -8.0, 6.0), bevel_cm=1.0, long_axis=0)
    # 14 Scattered Broken Normandy Roof Slates across ground & collapsed beams
    rng_s = random.Random(6810)
    for si in range(14):
        fx = rng_s.uniform(-118.0, 96.0)
        fy = rng_s.uniform(-58.0, 56.0)
        b.block((fx, fy, 1.6 + (si % 3) * 0.9), (rng_s.uniform(16.0, 24.0), rng_s.uniform(14.0, 20.0), 1.5),
                m_slate, S_EXT, rot_deg=(rng_s.uniform(-5, 5), rng_s.uniform(-6, 6), rng_s.uniform(-180, 180)),
                bevel_cm=0.22, jitter_uv=True)

    # 5. Slanted Broken Drying Poles w/ 5 Rusted Iron S-Hooks & Dangling Frayed Hemp Loops
    b.cylinder((-108.0, 12.0, 7.0), (92.0, 2.0, 168.0), 3.8, 3.5, m_pole, S_EXT, segs=16, rings=5, organic_wobble_cm=0.65)
    b.cylinder((-62.0, -36.0, 5.0), (46.0, -20.0, 9.0), 3.2, 2.9, m_pole, S_EXT, segs=14, rings=4, organic_wobble_cm=0.55)
    for frac in (0.28, 0.44, 0.60, 0.76, 0.88):
        px = -108.0 + frac * 200.0
        py = 12.0 - frac * 10.0
        pz = 7.0 + frac * 161.0
        b.torus((px, py, pz - 4.8), 3.2, 0.60, m_iron, S_EXT, axis="X", major_segs=12, minor_segs=6)
        b.tube_path([(px, py, pz - 8.0), (px - 2.2, py + 1.2, pz - 15.0), (px + 1.4, py - 0.8, pz - 22.0)], 0.44, m_rope, S_EXT, segs=6)

    # 6. Overturned Iron-Strapped Walnut Brine Trough w/ Bent Copper Spout & Shattered Stoneware Salt Crock!
    b.block((-6.0, -14.0, 10.0), (138.0, 40.0, 3.4), m_plank, S_EXT, rot_deg=(158.0, 7.0, -12.0), bevel_cm=0.38, long_axis=0)
    b.block((-6.0, -32.0, 6.0), (138.0, 3.2, 10.0), m_plank, S_EXT, rot_deg=(78.0, 7.0, -12.0), bevel_cm=0.30, long_axis=0)
    for tx in (-58.0, 46.0):
        b.block((tx, -14.0, 10.5), (4.2, 42.0, 2.4), m_iron, S_EXT, rot_deg=(158.0, 7.0, -12.0), bevel_cm=0.18, long_axis=1)
    b.cylinder((-68.0, -6.0, 8.0), (-79.0, -8.0, 4.5), 2.0, 1.7, "AntiqueBrass", S_EXT, segs=10)
    # Toppled & cracked stoneware salt crock + scattered ceramic shards
    crock_prof = [(7.4, 0.0), (9.0, 2.4), (10.6, 9.0), (10.0, 16.0), (7.8, 20.5), (8.2, 22.5), (6.5, 22.0), (6.2, 18.0)]
    b.lathe_profile((48.0, -36.0, 10.5), crock_prof, "GlazedStoneware", S_EXT, segs=18, rot_deg=(82.0, 12.0, 38.0))
    for kx, ky, kyaw in ((34.0, -44.0, 14.0), (64.0, -42.0, -52.0), (54.0, -24.0, 88.0)):
        b.block((kx, ky, 2.0), (9.5, 7.2, 1.4), "GlazedStoneware", S_EXT, rot_deg=(8.0, -6.0, kyaw), bevel_cm=0.22)

    b.add_collider((0.0, 0.0, 104.0), (226.0, 114.0, 218.0))
    return b.finalize_object(ground_mud_cm=34.0, ao_radius_m=0.45), _to_ue_colliders(b.colliders)


def build_wild_drying_net_frame_r68() -> tuple[bpy.types.Object, list[dict]]:
    """3A Storm-Damaged Net Drying Frame: BOTH octagonal limestone plinths, iron collars, dense torn 3D hemp net!"""
    b = InteriorBuilder("SM_FC_DryingNetFrame_Wild", seed=202612292)
    m_frame = "DarkHewnTimber"
    m_rot = "WildDebrisWood"
    m_pole = "DebarkedOakPiling"
    m_iron = "RustyIron"
    m_rope = "BraidedHempRope"

    # 1. BOTH Carved Octagonal Mossy Limestone Plinths + Rusted Iron Shoe Collars & Counterweight Stones!
    for sx in (-120.0, 120.0):
        _add_oct_limestone_plinth(b, sx, 0.0, -12.0, 24.0, 20.0, 15.5, mat="ChiseledFlagstone", seed=260 + int(sx))
        b.block((sx, 0.0, 2.0), (16.5, 90.0, 14.0), m_frame, S_EXT, rot_deg=(0.0, 0.0, -5.0 if sx < 0 else 10.0), bevel_cm=1.1, segments=2, long_axis=1)
        b.block((sx, 0.0, 25.0), (20.0, 20.0, 4.6), m_iron, S_EXT, bevel_cm=0.40)
        for sy in (-34.0, 34.0):
            b.block((sx + (6.0 if sx > 0 else -6.0), sy, 13.0), (19.0, 21.0, 15.0), "MossyShoreStone", S_EXT,
                    rot_deg=(4.0, -2.5, 14.0 if sy > 0 else -18.0), bevel_cm=2.4, segments=2, jitter_uv=True)

    # 2. Left Dark-Oak Upright Post (tilted 8 deg, complete w/ rusted iron collar bands, slate finial cap & knee braces!)
    b.beam((-120.0, 0.0, 22.0), (-104.0, 10.0, 216.0), 14.2, 14.2, m_frame, S_EXT, bevel_cm=1.25, segments=2)
    b.block((-104.0, 10.0, 218.0), (19.5, 19.5, 3.6), "NormandySlate", S_EXT, rot_deg=(3.0, 5.0, 0.0), bevel_cm=0.55)
    b.block((-104.0, 10.0, 221.0), (14.5, 14.5, 3.4), "NormandySlate", S_EXT, rot_deg=(3.0, 5.0, 0.0), bevel_cm=0.55)
    for frac_z in (0.14, 0.56, 0.86):
        px = -120.0 + frac_z * 16.0
        py = frac_z * 10.0
        pz = 22.0 + frac_z * 194.0
        b.block((px, py, pz), (16.2, 16.2, 3.4), m_iron, S_EXT, rot_deg=(3.0, 5.0, 0.0), bevel_cm=0.24)
    for sy in (-36.0, 36.0):
        b.beam((-120.0, sy, 8.0), (-115.0, 2.0, 64.0), 7.6, 7.6, m_frame, S_EXT, bevel_cm=0.60)
    b.beam((-108.0, 7.0, 156.0), (-64.0, 2.0, 196.0), 7.8, 7.8, m_frame, S_EXT, bevel_cm=0.60)

    # 3. Right Post Snapped Mid-Shaft + Broken Upper Stub & Fallen Slate Finial Cap Lying in Mud!
    b.beam((120.0, 0.0, 22.0), (104.0, -18.0, 122.0), 14.0, 14.0, m_rot, S_EXT, bevel_cm=1.15, segments=2)
    b.block((114.0, -7.0, 58.0), (16.0, 16.0, 3.4), m_iron, S_EXT, rot_deg=(-8.0, -7.0, 0.0), bevel_cm=0.24)
    # Fallen snapped upper timber + broken slate finial cap in foreground mud
    b.beam((94.0, 26.0, 9.0), (168.0, 48.0, 11.0), 13.6, 13.6, m_rot, S_EXT, bevel_cm=1.05, segments=2)
    b.block((172.0, 50.0, 4.5), (19.0, 19.0, 3.6), "NormandySlate", S_EXT, rot_deg=(14.0, -18.0, 34.0), bevel_cm=0.50)

    # 4. Broken Tie Rail + Slanted Net Boom + Roped Lashings
    b.beam((-116.0, 0.0, 38.0), (24.0, -14.0, 16.0), 10.2, 9.8, m_rot, S_EXT, bevel_cm=0.75)
    b.cylinder((-122.0, 10.0, 202.0), (118.0, -20.0, 110.0), 4.6, 4.0, m_pole, S_EXT, segs=16, rings=5, organic_wobble_cm=0.7)
    for k in range(3):
        b.torus((-108.0 + k * 2.8, 9.5, 201.0), 7.4, 1.05, m_rope, S_EXT, axis="X", major_segs=14, minor_segs=6)

    # 5. DENSE TORN & SAGGING 3D DIAMOND BRAIDED HEMP NET (matching Restored 3D density, ripped open on right half!)
    n_cols, n_rows = 13, 8
    du, dv = 1.0 / n_cols, 1.0 / n_rows

    def _torn_pt(u: float, v: float, side: float) -> tuple[float, float, float]:
        x = -102.0 + u * 198.0 + v * 10.0 * math.sin(u * 3.0)
        z_top = 198.0 - u * 84.0 - 4.0 * math.sin(u * math.pi)
        # Left side hangs tattered at Z=28..45, right half drags right down onto mud Z=4..12!
        z_bot = 34.0 * (1.0 - u) + 5.0 * u + 8.0 * abs(math.sin(u * 4.0 * math.pi))
        z = max(4.0, z_top - v * (z_top - z_bot))
        # Sagging crumpled belly drifting toward foreground (-Y_bl -> +Y_ue)
        y_top = 9.0 - u * 27.0
        y = y_top + side * (5.0 + 14.0 * math.sin(v * math.pi * 0.8)) + v * 28.0 * (0.4 + 0.6 * u)
        return (x, y, z)

    for side in (-1.0, 1.0):
        for d_idx in range(-n_rows + 1, n_cols):
            pts = []
            for st in range(n_rows + 1):
                u = (d_idx + st) * du
                v = st * dv
                # Rip a ragged storm tear hole in upper-right quadrant (u in 0.56..0.82, v in 0.25..0.75)
                if 0.56 < u < 0.82 and 0.25 < v < 0.75:
                    if len(pts) >= 2:
                        b.tube_path(pts, 0.56, m_rope, S_EXT, segs=5, cyclic=False)
                    pts = []
                    continue
                if -0.001 <= u <= 1.001:
                    pts.append(_torn_pt(max(0.0, min(1.0, u)), v, side))
            if len(pts) >= 2:
                b.tube_path(pts, 0.56, m_rope, S_EXT, segs=5, cyclic=False)
        for s_idx in range(1, n_cols + n_rows):
            pts = []
            for st in range(n_rows + 1):
                u = (s_idx - st) * du
                v = st * dv
                if 0.56 < u < 0.82 and 0.25 < v < 0.75:
                    if len(pts) >= 2:
                        b.tube_path(pts, 0.56, m_rope, S_EXT, segs=5, cyclic=False)
                    pts = []
                    continue
                if -0.001 <= u <= 1.001:
                    pts.append(_torn_pt(max(0.0, min(1.0, u)), v, side))
            if len(pts) >= 2:
                b.tube_path(pts, 0.56, m_rope, S_EXT, segs=5, cyclic=False)
        b.tube_path([_torn_pt(i / 22.0, 0.0, side) for i in range(23)], 1.18, m_rope, S_EXT, segs=6, cyclic=False)
        b.tube_path([_torn_pt(i / 22.0, 1.0, side) for i in range(23)], 1.25, m_rope, S_EXT, segs=6, cyclic=False)

    # 6. Surviving Cork Floats on Headline + Scattered Fallen Floats & River-Stone Sinkers in Mud!
    cork_prof = [(2.2, -3.8), (3.9, -2.2), (4.3, 0.0), (3.9, 2.2), (2.2, 3.8)]
    for ci, u in enumerate((0.08, 0.24, 0.42, 0.88)):
        px, py, pz = _torn_pt(u, 0.04, 1.0)
        b.lathe_profile((px, py + 1.5, pz - 2.0), cork_prof, "NaturalCork" if ci % 2 == 0 else "PaintedBobberRed", S_EXT, segs=12, rot_deg=(0.0, 90.0, 0.0))
    for fi, (fx, fy, fmat) in enumerate(((-44.0, 32.0, "NaturalCork"), (18.0, 26.0, "PaintedBobberRed"), (62.0, 18.0, "NaturalCork"), (-12.0, -18.0, "PaintedBobberRed"))):
        b.lathe_profile((fx, fy, 4.0), cork_prof, fmat, S_EXT, segs=12, rot_deg=(0.0, 82.0, fi * 48.0))
    for si, u in enumerate((0.12, 0.34, 0.58, 0.84)):
        px, py, pz = _torn_pt(u, 1.0, 1.0)
        b.lathe_profile((px, py, max(3.5, pz - 2.2)), [(1.1, 0.0), (2.4, 1.9), (2.8, 4.0), (1.9, 5.8), (0.9, 6.8)],
                        m_iron if si % 2 == 0 else "FieldstoneRubble", S_EXT, segs=10)

    b.add_collider((0.0, 4.0, 106.0), (264.0, 88.0, 218.0))
    return b.finalize_object(ground_mud_cm=34.0, ao_radius_m=0.45), _to_ue_colliders(b.colliders)


def build_wild_signpost_r68() -> tuple[bpy.types.Object, list[dict]]:
    """3A Storm-Damaged Carved-Fish Signpost: octagonal plinth, iron bands, smashed 3D slate cap, bent S-scroll, crooked trout!"""
    b = InteriorBuilder("SM_FC_Signpost_Wild", seed=202612293)
    m_post = "DarkHewnTimber"
    m_rot = "WildDebrisWood"
    m_trim = "WarmPlanedOak"
    m_fish = "CarvedHeartwoodOak"
    m_iron = "RustyIron"
    m_brass = "AntiqueBrass"
    m_slate = "NormandySlate"

    # 1. Carved Octagonal Mossy Limestone Plinth + Rusted Iron Collar Flange & 4 Bolts
    _add_oct_limestone_plinth(b, 0.0, 0.0, -18.0, 40.0, 21.0, 15.8, mat="ChiseledFlagstone", seed=368)
    b.block((0.0, 0.0, 41.5), (22.5, 22.5, 4.4), m_iron, S_EXT, bevel_cm=0.45)
    for sx in (-10.8, 10.8):
        for sy in (-10.8, 10.8):
            b.block((sx, sy, 41.8), (2.6, 2.6, 2.6), m_iron, S_EXT, bevel_cm=0.25)

    # 2. Leaning Chamfered Dark-Oiled Oak Upright Post + 3 Rusted Iron Collar Bands w/ Rivets!
    b.beam((0.0, 0.0, 36.0), (-32.0, 12.0, 242.0), 17.2, 17.2, m_post, S_EXT, bevel_cm=1.45, segments=2)
    for frac in (0.28, 0.62, 0.86):
        px, py, pz = -32.0 * frac, 12.0 * frac, 36.0 + 206.0 * frac
        b.block((px, py, pz), (19.4, 19.4, 3.8), m_iron, S_EXT, rot_deg=(-3.5, -8.5, 0.0), bevel_cm=0.26)

    # 3. Half-Smashed 3D Normandy Slate Gable Rain-Cap Atop Leaning Post + 6 Fallen Slates at Plinth Base!
    b.block((-32.0, 12.0, 244.0), (28.0, 26.0, 5.8), m_post, S_EXT, rot_deg=(-4.0, -11.0, 0.0), bevel_cm=0.60)
    # One surviving tilted shingle slope + crooked ridge cap
    _add_slate_shingle_slope(b, -56.0, -8.0, 12.0, -16.0, 258.0, 242.0, rows=2, cols=3, mat=m_slate, seed=468)
    b.block((-32.0, 12.0, 260.0), (42.0, 10.5, 5.0), "RidgeSlateTile", S_EXT, rot_deg=(-5.0, -14.0, 4.0), bevel_cm=0.9)
    for si, (fx, fy, fyaw) in enumerate(((-28.0, -24.0, 22.0), (26.0, -18.0, -45.0), (-14.0, 32.0, 72.0), (34.0, 24.0, -12.0), (8.0, -34.0, 104.0), (-38.0, 14.0, -68.0))):
        b.block((fx, fy, 1.8), (18.0, 15.0, 1.5), m_slate, S_EXT, rot_deg=(4.0, -3.0, fyaw), bevel_cm=0.22)

    # 4. Sagging Cantilever Crossarm + Iron L-Gussets + Bent Forged-Iron S-Scroll Bracket!
    b.beam((-44.0, 13.0, 218.0), (62.0, 5.0, 194.0), 11.8, 12.6, m_post, S_EXT, bevel_cm=1.0, segments=2)
    b.beam((-22.0, 10.0, 162.0), (26.0, 8.0, 202.0), 8.2, 8.2, m_post, S_EXT, bevel_cm=0.65)
    scroll_pts = [(-18.0 + (k / 19.0) * 68.0, 9.0 - (k / 19.0) * 4.0, 178.0 + (k / 19.0) * 20.0 + 5.2 * math.sin((k / 19.0) * 2.0 * math.pi)) for k in range(20)]
    b.tube_path(scroll_pts, 1.0, m_iron, S_EXT, segs=8, cyclic=False)

    # 5. Surviving Left Chain + Snapped Right Chain Stub + Crooked High-Relief 3D Carved River Trout Plaque!
    b.block((18.0, 8.0, 204.0), (4.2, 13.6, 14.2), m_iron, S_EXT, rot_deg=(0.0, 12.0, 0.0), bevel_cm=0.24)
    for li, lz in enumerate((194.0, 188.5, 183.0)):
        b.torus((18.0, 8.0, lz), 2.4, 0.62, m_iron, S_EXT, axis="Y" if li % 2 == 0 else "X", major_segs=12, minor_segs=6)
    b.block((40.0, 6.5, 199.0), (4.2, 13.6, 14.2), m_iron, S_EXT, rot_deg=(0.0, 12.0, 0.0), bevel_cm=0.24)
    b.torus((40.0, 6.5, 189.0), 2.4, 0.62, m_iron, S_EXT, axis="Y", major_segs=12, minor_segs=6)
    _add_sculpted_trout_guild_plaque(b, 30.0, 8.0, 152.0, m_fish, m_trim, m_brass, m_iron, rot_deg=(4.0, 32.0, -8.0))

    # 6. Fallen Splintered Directional Fingerboard Arrow Lying at Plinth Foot + Flush Broken Iron Bracket on Post!
    b.block((24.0, -28.0, 3.0), (60.0, 13.2, 3.0), m_trim, S_EXT, rot_deg=(8.0, -4.0, -26.0), bevel_cm=0.45, long_axis=0)
    frac_b = (118.0 - 36.0) / 206.0
    b.block((-32.0 * frac_b, 12.0 * frac_b - 8.6, 118.0), (14.5, 3.2, 14.5), m_iron, S_EXT, rot_deg=(-3.5, -8.5, 0.0), bevel_cm=0.24)

    b.add_collider((8.0, 4.0, 126.0), (110.0, 62.0, 260.0))
    return b.finalize_object(ground_mud_cm=34.0, ao_radius_m=0.45), _to_ue_colliders(b.colliders)


def build_wild_veranda_debris_r68() -> tuple[bpy.types.Object, list[dict]]:
    """3A Storm-Ruined Covered Veranda Debris (placed in Cabin local cm at FL_Z=50 -> local origin at (0,0,0) = FL_Z=50!).
    Strictly outside central corridor Y in [-115..+115]: North Wing (Y_bl=-210..-290) & South Wing (Y_bl=+145..+265)!"""
    b = InteriorBuilder("SM_FC_Wild_VerandaDebris", seed=202612294)
    m_oak = "DarkHewnTimber"
    m_wal = "WarmPlanedOak"
    m_rot = "WildDebrisWood"
    m_iron = "RustyIron"
    m_rope = "BraidedHempRope"
    m_slate = "NormandySlate"

    def _concentric_hoop(orig_cm, rot_d, rad_cm, z_loc_cm, tube_r_cm, segs_maj=22):
        rm_h = Euler([math.radians(a) for a in rot_d], "XYZ").to_matrix()
        ox, oy, oz = orig_cm
        pts_h = []
        for k in range(segs_maj):
            ang = 2.0 * math.pi * k / segs_maj
            v = rm_h @ Vector((math.cos(ang) * rad_cm, math.sin(ang) * rad_cm, z_loc_cm))
            pts_h.append((ox + v.x, oy + v.y, oz + v.z))
        b.tube_path(pts_h, tube_r_cm, m_iron, S_EXT, segs=6, cyclic=True)

    # --- NORTH VERANDA WING (UE X=350..445, Y=+160..+300 => Blender Y=-160..-300) ---
    # 1. Toppled Stave-Busted Catch Tub lying cleanly on its side w/ true radial staves, bottom disc, flush hoop & spilled staves!
    cx, cy, cz = 404.0, -238.0, 30.5
    tub_rot_deg = (88.0, 0.0, 28.0)
    rm_tub = Euler([math.radians(a) for a in tub_rot_deg], "XYZ").to_matrix()
    # Solid oak bottom disc + surviving lower rusted iron hoop (exact concentric -> 100% flush!)
    b.lathe_profile((cx, cy, cz), [(29.8, 0.0), (29.8, 3.4)], m_oak, S_EXT, segs=18, rot_deg=tub_rot_deg)
    _concentric_hoop((cx, cy, cz), tub_rot_deg, 32.0, 8.8, 1.45, segs_maj=24)
    # 13 curved cylindrical oak/walnut staves (5 top staves busted away so open interior is clearly readable!)
    for i in range(13):
        a = math.radians(-110.0 + i * 20.0)  # gap across top arc!
        r_stave = rm_tub @ Euler((0.0, 0.0, a), "XYZ").to_matrix()
        e_stave = r_stave.to_euler("XYZ")
        v_loc = rm_tub @ Vector((math.cos(a) * 30.2, math.sin(a) * 30.2, 21.5))
        b.block(
            (cx + v_loc.x, cy + v_loc.y, cz + v_loc.z),
            (2.8, 10.2, 43.0),
            m_oak if i % 2 == 0 else m_wal,
            S_EXT,
            rot_deg=(math.degrees(e_stave.x), math.degrees(e_stave.y), math.degrees(e_stave.z)),
            bevel_cm=0.30,
            long_axis=2,
        )
    # Bent rusted iron upper cooperage hoop rolled flat onto deck beside busted tub
    b.torus((384.0, -186.0, 2.2), 31.5, 1.35, m_iron, S_EXT, axis="Z", major_segs=26, minor_segs=6)
    # 4 loose broken oak staves scattered nearby
    for lx, ly, lyaw in ((374.0, -198.0, 42.0), (428.0, -172.0, -18.0), (432.0, -214.0, 64.0), (356.0, -252.0, -34.0)):
        b.block((lx, ly, 2.0), (42.0, 10.2, 2.8), m_rot, S_EXT, rot_deg=(3.0, -2.0, lyaw), bevel_cm=0.30, long_axis=0)
    # Soggy tangled mooring rope heap spilled across North Veranda corner
    for layer in range(3):
        r_l = 17.0 - layer * 2.2
        pts = [(356.0 + math.cos(2.0 * math.pi * k / 22.0) * r_l, -158.0 + math.sin(2.0 * math.pi * k / 22.0) * r_l * 1.15, 2.6 + layer * 3.6 + 0.8 * math.sin(k * 2.0)) for k in range(22)]
        b.tube_path(pts, 2.2, m_rope, S_EXT, segs=7, cyclic=True)

    # --- SOUTH VERANDA WING (UE X=340..445, Y=-145..-290 => Blender Y=+145..+290) ---
    # 2. Overturned Wooden Bait Bucket w/ 100% Concentric Flush Rusted Iron Hoops!
    bx, by, bz = 422.0, 174.0, 16.5
    b_rot = (88.0, 0.0, -42.0)
    b.lathe_profile((bx, by, bz), [(13.5, 0.0), (16.5, 34.0), (15.2, 34.5), (12.8, 3.0)], m_wal, S_EXT, segs=16, rot_deg=b_rot)
    for hz_m, rh in ((7.5, 14.4), (25.5, 16.0)):
        _concentric_hoop((bx, by, bz), b_rot, rh, hz_m, 1.0, segs_maj=20)
    # 3. Crushed Tilted Wicker Fishing Creel w/ Snapped Lid Resting Nearby!
    b.block((358.0, 166.0, 12.0), (42.0, 22.0, 24.0), m_rope, S_EXT, rot_deg=(12.0, -18.0, 34.0), bevel_cm=2.2, segments=2)
    b.block((388.0, 206.0, 2.0), (36.0, 19.5, 2.6), m_wal, S_EXT, rot_deg=(4.0, -6.0, -28.0), bevel_cm=0.55)
    # 4. Smashed Crate Planks & 8 Fallen Roof Slates on Both Veranda Wings!
    for px, py, pyaw in ((378.0, 246.0, 16.0), (364.0, 266.0, -32.0), (402.0, 254.0, 58.0), (392.0, 232.0, -8.0)):
        b.block((px, py, 3.0), (68.0, 13.5, 3.2), m_rot, S_EXT, rot_deg=(5.0, -4.0, pyaw), bevel_cm=0.35, long_axis=0)
    for sx, sy, syaw in ((342.0, 222.0, 18.0), (434.0, 236.0, -44.0), (368.0, 146.0, 76.0), (414.0, -148.0, -22.0), (344.0, -274.0, 54.0), (438.0, -258.0, -68.0)):
        b.block((sx, sy, 1.4), (20.0, 16.0, 1.4), m_slate, S_EXT, rot_deg=(2.0, -2.0, syaw), bevel_cm=0.20)

    # Low safe colliders strictly on North/South wing debris (central Y in [-125..+125] 100% open!)
    b.add_collider((400.0, -230.0, 24.0), (88.0, 108.0, 48.0))
    b.add_collider((390.0,  220.0, 20.0), (96.0, 120.0, 40.0))
    return b.finalize_object(ground_mud_cm=0.0, ao_radius_m=0.35), _to_ue_colliders(b.colliders)


def pack_bake_export(ob: bpy.types.Object, cols_ue: list[dict], out_set_name: str, ground_ao: bool = True) -> tuple[dict, dict]:
    aud = audit_mesh_object(ob)
    ngons = sum(1 for p in ob.data.polygons if len(p.vertices) > 4)
    print(f"[R68-PRE] {ob.name:28s} | tris={aud['triangles']:6d} | open={aud['open_edges']} | non_man={aud['non_manifold']} | ngons={ngons} | diff={aud['diff_mat_zfight_cm2']}cm2", flush=True)
    assert aud["open_edges"] == 0 and aud["non_manifold"] == 0 and ngons == 0

    me = ob.data
    bm = bmesh.new(); bm.from_mesh(me)
    u_src = bm.loops.layers.uv["UV_SourceTile"]
    u_pack = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    total_area_m2 = 0.0
    for f in bm.faces:
        total_area_m2 += f.calc_area()
        for l in f.loops:
            l[u_pack].uv = l[u_src].uv.copy()
    bm.to_mesh(me); bm.free(); me.update()

    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.context.scene.tool_settings.use_uv_select_sync = False
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="CARDINAL", scale=True, margin_method="FRACTION", margin=0.0008, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")

    uv_area = 0.0
    bm_m = bmesh.new(); bm_m.from_mesh(me)
    uv_ml = bm_m.loops.layers.uv["UVMap"]
    for f in bm_m.faces:
        uvs = [l[uv_ml].uv for l in f.loops]
        for k in range(1, len(uvs) - 1):
            a, bv, c = uvs[0], uvs[k], uvs[k + 1]
            uv_area += 0.5 * abs((bv.x - a.x) * (c.y - a.y) - (c.x - a.x) * (bv.y - a.y))
    bm_m.free()
    td = math.sqrt((uv_area * 4096.0 * 4096.0) / max(total_area_m2 * 10000.0, 1e-6))
    print(f"[R68-UV] {out_set_name:32s} | faces={len(me.polygons):5d} | area={total_area_m2:5.2f}m2 | util={uv_area*100:5.1f}% | TD={td:5.2f} px/cm @4K", flush=True)

    g_obj = None
    if ground_ao:
        g_bm = bmesh.new(); bmesh.ops.create_grid(g_bm, x_segments=1, y_segments=1, size=20.0)
        g_me = bpy.data.meshes.new("GroundCatcher"); g_bm.to_mesh(g_me); g_bm.free()
        g_obj = bpy.data.objects.new("GroundCatcher", g_me); g_obj.location = (0.0, 0.0, -0.005)
        bpy.context.collection.objects.link(g_obj)

    old_tex, old_sets = fc_uv.TEX4K_DIR, list(fc_uv.TEXTURE_SETS)
    fc_uv.TEX4K_DIR = R68_TEX4K
    fc_uv.TEXTURE_SETS = [out_set_name]
    try:
        fc_uv.bake_texture_set_4k(ob, 0, res=4096, ao_samples=16, out_set_name=out_set_name)
    finally:
        fc_uv.TEX4K_DIR, fc_uv.TEXTURE_SETS = old_tex, old_sets
    if g_obj:
        bpy.data.objects.remove(g_obj, do_unlink=True)

    # Bind pure 4K PBR material, triangulate & export FBX!
    mat_name = f"MI_FC_{out_set_name}_4K"
    pure_mat = _make_pure_4k_mat(mat_name, R68_TEX4K / out_set_name, out_set_name)
    bm_out = bmesh.new(); bm_out.from_mesh(me)
    u_out = bm_out.loops.layers.uv["UVMap"]
    for f in bm_out.faces:
        f.material_index = 0
    bmesh.ops.triangulate(bm_out, faces=bm_out.faces[:])
    # Remove extra UV layers so FBX has single clean UVMap
    for uvl in list(bm_out.loops.layers.uv):
        if uvl != u_out:
            bm_out.loops.layers.uv.remove(uvl)
    bm_out.to_mesh(me); bm_out.free()
    me.materials.clear(); me.materials.append(pure_mat)
    me.update()

    fbx_out = R68_FBX / f"{ob.name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False,
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(R68_BLEND / f"{out_set_name}_Pure4KPBR.blend"))
    rec = {
        "opaque_fbx": str(fbx_out),
        "opaque_materials": [mat_name],
        "triangles": len(me.polygons),
        "bounds_ue_cm": ue_bounds_cm(me),
        "colliders_ue": cols_ue,
        "uv_set": out_set_name,
    }
    print(f"[R68-FBX] Exported {ob.name:28s} | tris={len(me.polygons):6d} | mat={mat_name}", flush=True)
    return rec, {"set_name": out_set_name, "uv_utilization_pct": round(uv_area * 100.0, 2), "texel_density_px_per_cm": round(td, 2)}


def _make_pure_4k_mat(mat_name: str, sdir: Path, set_name: str) -> bpy.types.Material:
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = load_image_cached(sdir / f"T_FC_{set_name}_BC.png", "sRGB")
    t_ao = nt.nodes.new("ShaderNodeTexImage"); t_ao.image = load_image_cached(sdir / f"T_FC_{set_name}_AO.png", "Non-Color")
    t_r  = nt.nodes.new("ShaderNodeTexImage"); t_r.image  = load_image_cached(sdir / f"T_FC_{set_name}_R.png",  "Non-Color")
    t_m  = nt.nodes.new("ShaderNodeTexImage"); t_m.image  = load_image_cached(sdir / f"T_FC_{set_name}_M.png",  "Non-Color")
    t_n  = nt.nodes.new("ShaderNodeTexImage"); t_n.image  = load_image_cached(sdir / f"T_FC_{set_name}_N_GL.png", "Non-Color")
    for tn in (t_bc, t_ao, t_r, t_m, t_n):
        nt.links.new(uv.outputs["UV"], tn.inputs["Vector"])
    mix_ao = nt.nodes.new("ShaderNodeMix"); mix_ao.data_type = "RGBA"; mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.45
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(t_ao.outputs["Color"], mix_ao.inputs["B"])
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.uv_map = "UVMap"; nmap.inputs["Strength"].default_value = 1.18
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_m.outputs["Color"], bsdf.inputs["Metallic"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def rebake_cabin_and_pier_wild_debris_set13() -> dict:
    """Rebuild SM_FC_FishingCabin_Wild & SM_FC_LakePier_Wild, selectively re-bake ONLY Set 12 (StormDebris!)
    with our deep storm-soaked WildDebrisWood & crooked 3-board walnut shutters, and export updated Opaque FBXs!"""
    out = {}
    wild_jobs = [
        ("SM_FC_FishingCabin_Wild", lambda: build_fishing_cabin_r2(wild=True), [0, 1, 2, 3, 4, 5, 6, 7, 8, 12],
         {0: "Wild_Set01_Cabin_PlinthAndSteps", 1: "Wild_Set02_Cabin_ChimneyAndHearth",
          2: "Wild_Set03_Cabin_RoofSlates_East", 3: "Wild_Set04_Cabin_RoofSlates_WestVeranda",
          4: "Wild_Set05_Cabin_TimberFraming", 5: "Wild_Set06_Cabin_VerandaWood",
          6: "Wild_Set07_Cabin_PlasterWalls", 7: "Wild_Set08_Cabin_InteriorOakAndLoft",
          8: "Wild_Set09_Cabin_HeroDetailsHardware", 12: "Set13_Wild_StormDebris"}, "Set13_Wild_StormDebris"),
        ("SM_FC_LakePier_Wild", lambda: build_lake_pier_r2(wild=True), [9, 10, 11, 12],
         {9: "Wild_Set10_Pier_DeckAndStairs", 10: "Wild_Set11_Pier_PilingsAndSubstructure",
          11: "Wild_Set12_Pier_HardwareRopeBeacon", 12: "Wild_Set13_Pier_StormDebris"}, "Wild_Set13_Pier_StormDebris"),
    ]
    for nm, builder_fn, set_indices, out_map, debris_set_nm in wild_jobs:
        obj, colls = builder_fn()
        aud = audit_mesh_object(obj)
        print(f"[R68-CABIN-WILD] {nm:26s} | tris={aud['triangles']:6d} | open={aud['open_edges']} | non_man={aud['non_manifold']}", flush=True)
        assert aud["open_edges"] == 0 and aud["non_manifold"] == 0

        # Pack ALL sets deterministically with EXACT R2/R3 margin=0.0006 so Sets 0..11 UVs stay 100.00% bit-identical!
        fc_uv.generate_rectilinear_uvs_and_pack_sets(obj, margin=0.0006)

        # Selectively bake ONLY Set 12 (StormDebris: crooked 3-board walnut shutters, window barricades, broken pier gallows!)
        old_tex = fc_uv.TEX4K_DIR
        fc_uv.TEX4K_DIR = R68_TEX4K
        try:
            fc_uv.bake_texture_set_4k(obj, 12, res=4096, ao_samples=16, out_set_name=debris_set_nm)
        finally:
            fc_uv.TEX4K_DIR = old_tex

        # Export Opaque-only FBX (dropping AntiqueGlass & LanternGlow which live on separate Glass companion!)
        # Assign exact UE MI slot names directly matching Stage material map
        me = obj.data
        bm = bmesh.new(); bm.from_mesh(me)
        sl = bm.faces.layers.int["fc_uv_set"]
        u_pack = bm.loops.layers.uv["UVMap"]

        # Remove glass/glow faces (si < 0)
        drop_fs = [f for f in bm.faces if int(f[sl]) < 0]
        if drop_fs:
            bmesh.ops.delete(bm, geom=drop_fs, context="FACES")

        used_sets = sorted({int(f[sl]) for f in bm.faces})
        set_to_slot = {si: idx for idx, si in enumerate(used_sets)}
        slot_names = [f"MI_FC_{out_map[si]}_4K" for si in used_sets]
        for f in bm.faces:
            f.material_index = set_to_slot[int(f[sl])]
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        for uvl in list(bm.loops.layers.uv):
            if uvl != u_pack:
                bm.loops.layers.uv.remove(uvl)

        op_me = bpy.data.meshes.new(f"{nm}_Opaque")
        for snm in slot_names:
            op_me.materials.append(bpy.data.materials.get(snm) or bpy.data.materials.new(snm))
        bm.to_mesh(op_me); bm.free(); op_me.update()

        op_obj = bpy.data.objects.new(nm, op_me)
        bpy.context.collection.objects.link(op_obj)
        fbx_out = R68_FBX / f"{nm}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        op_obj.select_set(True)
        bpy.context.view_layer.objects.active = op_obj
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_out), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
            axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False,
        )
        out[nm] = {
            "opaque_fbx": str(fbx_out),
            "opaque_materials": slot_names,
            "triangles": len(op_me.polygons),
            "debris_set": debris_set_nm,
            "colliders_ue": _to_ue_colliders(colls),
        }
        print(f"[R68-CABIN-WILD-FBX] Exported {nm} | tris={len(op_me.polygons)} | slots={len(slot_names)} | debris={debris_set_nm}", flush=True)
    return out


def render_r68_cycles_qa():
    R68_TILES.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == "OPTIX")
    sc.cycles.device = "GPU"
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 820
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = -0.35

    world = bpy.data.worlds.new("R68Stage")
    sc.world = world
    world.use_nodes = True
    wnt = world.node_tree; wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground"); wbg.inputs["Strength"].default_value = 0.50
    wsky = wnt.nodes.new("ShaderNodeTexSky"); wsky.sky_type = "MULTIPLE_SCATTERING"
    wsky.sun_elevation = math.radians(22.0); wsky.sun_rotation = math.radians(135.0); wsky.air_density = 1.6
    wnt.links.new(wsky.outputs["Color"], wbg.inputs["Color"])
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    g_bm = bmesh.new(); bmesh.ops.create_grid(g_bm, x_segments=1, y_segments=1, size=50.0)
    g_me = bpy.data.meshes.new("Ground"); g_bm.to_mesh(g_me); g_bm.free()
    g_mat = bpy.data.materials.new("DarkMud"); g_mat.use_nodes = True
    g_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.065, 0.060, 0.048, 1.0)
    g_mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.55
    g_me.materials.append(g_mat)
    bpy.context.collection.objects.link(bpy.data.objects.new("Ground", g_me))

    def _app(bp: Path, name: str, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0)):
        with bpy.data.libraries.load(str(bp), link=False) as (df, dt):
            dt.objects = [name]
        ob = dt.objects[0]
        bpy.context.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = [math.radians(a) for a in rot]
        return ob

    _app(R68_BLEND / "Wild_ExtSet01_FishDryingRack_Pure4KPBR.blend", "SM_FC_FishDryingRack_Wild", (0.0, 0.0, 0.0))
    _app(R68_BLEND / "Wild_ExtSet02_DryingNetFrame_Pure4KPBR.blend", "SM_FC_DryingNetFrame_Wild", (5.0, 0.0, 0.0))
    _app(R68_BLEND / "Wild_ExtSet03_FishSignpost_Pure4KPBR.blend",   "SM_FC_Signpost_Wild",       (10.0, 0.0, 0.0))

    # Broken Doors + Veranda Debris preview at X = 15.0 m!
    m_d_oak = fc_uv.build_source_pbr_material("WDOak", "DarkHewnTimber")
    m_d_wal = fc_uv.build_source_pbr_material("WDWal", "WarmPlanedOak")
    m_d_irn = fc_uv.build_source_pbr_material("WDIrn", "RustyIron")
    m_d_brs = fc_uv.build_source_pbr_material("WDBrs", "AntiqueBrass")
    m_d_gls = bpy.data.materials.new("WDGlass"); m_d_gls.use_nodes = True
    gb = m_d_gls.node_tree.nodes["Principled BSDF"]
    gb.inputs["Base Color"].default_value = (0.48, 0.56, 0.58, 1.0); gb.inputs["Roughness"].default_value = 0.28; gb.inputs["Transmission Weight"].default_value = 0.72
    dlut = {"HewnOak": m_d_oak, "CabinetWalnut": m_d_wal, "ForgedIron": m_d_irn, "AntiqueBrass": m_d_brs, "WindowGlass": m_d_gls}

    for side, loc_d, rot_d in (("L", (14.24, 0.0, 0.0), (0.0, 8.0, 90.0)), ("R", (15.76, -0.18, 0.0), (-5.0, -4.0, 74.0))):
        dob = _app(R68_DOORS / "FC_Doors_Wild_R68.blend", f"SM_FC_DoorLeaf_Wild_{side}", loc_d, rot_d)
        for i, m in enumerate(dob.data.materials):
            if m and m.name.split(".")[0] in dlut:
                dob.data.materials[i] = dlut[m.name.split(".")[0]]
    # Place VerandaDebris shifted so North wing sits cleanly in front-right of broken doors!
    _app(R68_BLEND / "Wild_ExtSet04_VerandaDebris_Pure4KPBR.blend", "SM_FC_Wild_VerandaDebris", (12.8, 1.6, 0.0))

    _shoot((-1.45, -2.95, 1.45), (0.05, 0.0, 0.92), 38.0, R68_TILES / "01_Wild_M4_Rack.png")
    _shoot(( 3.45, -3.25, 1.38), (5.05, 0.0, 0.98), 36.0, R68_TILES / "02_Wild_M7_NetFrame.png")
    _shoot(( 8.65, -2.55, 1.65), (10.10, 0.0, 1.35), 40.0, R68_TILES / "03_Wild_M7_Signpost.png")
    _shoot((14.65, -3.75, 1.28), (15.45, -0.35, 0.95), 36.0, R68_TILES / "04_Wild_Doors_VerandaDebris.png")
    print("[R68-CYCLES] Rendered 4 hero _Wild Cycles AgX QA tiles!", flush=True)


def main():
    fast_finish = "--fast-finish" in sys.argv
    R68_BLEND.mkdir(parents=True, exist_ok=True)
    R68_FBX.mkdir(parents=True, exist_ok=True)
    R68_DOORS.mkdir(parents=True, exist_ok=True)
    R68_TEX4K.mkdir(parents=True, exist_ok=True)
    R68_REV.mkdir(parents=True, exist_ok=True)

    # 1. Storm-damaged Normandy Double Doors (SM_FC_DoorLeaf_Wild_L/R) — fast (<0.5s)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    wild_doors = [build_wild_door_leaf(R68_DOORS, s) for s in ("L", "R")]
    bpy.ops.wm.save_as_mainfile(filepath=str(R68_DOORS / "FC_Doors_Wild_R68.blend"))

    # 2. 4 Upgraded Dedicated-4K _Wild Yard & Veranda Meshes
    yard_meshes = {}
    uv_stats = {}
    for sname, builder_fn, g_ao in (
        ("Wild_ExtSet01_FishDryingRack", build_wild_fish_drying_rack_r68, True),
        ("Wild_ExtSet02_DryingNetFrame", build_wild_drying_net_frame_r68, True),
        ("Wild_ExtSet03_FishSignpost",   build_wild_signpost_r68, True),
        ("Wild_ExtSet04_VerandaDebris",  build_wild_veranda_debris_r68, False),
    ):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        ob, cols = builder_fn()
        fbx_out = R68_FBX / f"{ob.name}.fbx"
        bc_png = R68_TEX4K / sname / f"T_FC_{sname}_BC.png"
        blend_p = R68_BLEND / f"{sname}_Pure4KPBR.blend"
        if fast_finish and fbx_out.is_file() and bc_png.is_file() and blend_p.is_file():
            mname = ob.name
            bpy.ops.wm.open_mainfile(filepath=str(blend_p))
            me_saved = bpy.data.objects[mname].data
            mat_name = f"MI_FC_{sname}_4K"
            yard_meshes[mname] = {
                "opaque_fbx": str(fbx_out),
                "opaque_materials": [mat_name],
                "triangles": len(me_saved.polygons),
                "bounds_ue_cm": ue_bounds_cm(me_saved),
                "colliders_ue": cols,
                "uv_set": sname,
            }
            uv_stats[sname] = {"set_name": sname, "reused_from_disk": True}
            print(f"[R68-FAST-REUSE] {mname:28s} | tris={len(me_saved.polygons):6d} | BC={bc_png.name}", flush=True)
        else:
            rec, uvs = pack_bake_export(ob, cols, sname, ground_ao=g_ao)
            yard_meshes[ob.name] = rec
            uv_stats[sname] = uvs

    # 3. Re-bake Cabin & Pier Wild Set 12 (skip if --fast-finish and already baked!)
    if fast_finish and (R68_FBX / "SM_FC_FishingCabin_Wild.fbx").is_file() and (R68_FBX / "SM_FC_LakePier_Wild.fbx").is_file() and (R68_ROOT / "r68_wild_upgrade_manifest.json").is_file():
        prev_m = json.loads((R68_ROOT / "r68_wild_upgrade_manifest.json").read_text(encoding="utf-8"))
        cabin_wild = prev_m["cabin_pier_wild_meshes"]
        print("[R68-FAST-REUSE] Reused verified SM_FC_FishingCabin_Wild & SM_FC_LakePier_Wild from prior manifest!", flush=True)
    else:
        cabin_wild = rebake_cabin_and_pier_wild_debris_set13()

    # 4. Render 4-Panel Cycles AgX Showcase
    render_r68_cycles_qa()

    manifest = {
        "revision": "FishingCabin-R68-WildUpgrade",
        "wild_doors": wild_doors,
        "wild_yard_sets": WILD_YARD_SETS,
        "cabin_debris_sets": CABIN_DEBRIS_SETS,
        "uv_stats": uv_stats,
        "yard_meshes": yard_meshes,
        "cabin_pier_wild_meshes": cabin_wild,
    }
    mp = R68_ROOT / "r68_wild_upgrade_manifest.json"
    mp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"R68_WILD_UPGRADE_OK manifest={mp}", flush=True)


if __name__ == "__main__":
    main()
