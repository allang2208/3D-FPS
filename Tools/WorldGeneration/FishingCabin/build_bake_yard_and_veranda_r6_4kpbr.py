"""Blender 5.1 Museum-Grade Exterior & Veranda 3A Upgrade (`FishingCabin-R6-YardAndVeranda-4KPBR`).

Upgrades ALL Phase 4 exterior props & veranda decorative furniture to match FishingCabin R2/R3 &
VillageAB-R1 (`SM_VDV2_RoadLampPost` / `SM_VDV2_VillageNoticeBoard` / `SM_HL_ChoppingBlock`) 3A standards:
  - Dedicated 4096x4096 Full-PBR Atlas PER Hero Prop (~14-24 px/cm @4K vs 6.3 px/cm previously!):
      1. `ExtSet01_FishDryingRack` (+ Wild)  -> `SM_FC_FishDryingRack[_Wild]`
         * Deep dark-oiled Normandy oak A-frames on mossy stone footing blocks, bolted wrought-iron
           gusset collars w/ individual square rivets, wedged oak trunnels, pitched 3D overlapping
           Normandy-slate rain canopy protecting curing fish from rain, dual dark-bark oak drying poles
           w/ braided hemp lashings, 8 wrought-iron S-hooks (`Socket_M4_FishHook_01..08`, Hooks 1-7 ready
           for `SM_FC_DriedHangingFish` 3D hemp tail-noose loops, Hook 8 empty spare twine loop!),
           iron-strapped oak brine-drip trough w/ copper spout, carved walnut salt scoop & glazed crock!
      2. `ExtSet02_DryingNetFrame` (+ Wild)  -> `SM_FC_DryingNetFrame[_Wild]`
         * Carved mossy fieldstone base plinths + bolted forged-iron post shoe collars, dark-oiled oak
           trestle frame w/ mortised knee braces & trunnels, real 3D draped diamond-mesh braided hemp
           fishing net (100% Opaque Nanite), 12 turned amber/red-oxide cork floats, 10 stone/iron hem
           sinkers & coiled spare net on a forged side hook!
      3. `ExtSet03_FishSignpost` (+ Wild)    -> `SM_FC_Signpost[_Wild]`
         * Carved octagonal mossy limestone plinth + forged-iron base flange w/ 4 bolts (identical 3A
           language to `SM_VDV2_RoadLampPost`!), chamfered dark-oiled oak post w/ 3 riveted iron collar
           bands, double-pitched overlapping 3D Normandy-slate shingle rain canopy, wrought-iron S-scroll
           bracket + twin 3D chains suspending a deeply sculpted multi-tier 3D carved River Trout guild
           plaque (layered dorsal/pectoral/tail fins, carved gill plate, brass eye stud & iron bands) +
           iron-tipped directional fingerboard!
      4. `ExtSet04_VerandaFishingGear`       -> 4 Handcrafted 3A Veranda Props (replacing low-tier Quixel!):
         * `SM_FC_VerandaCatchTub`    (18-stave coopered dark-oak iron-hooped live-fish tub w/ rope handles)
         * `SM_FC_VerandaBaitBucket`  (14-stave oiled walnut bait bucket w/ forged iron bail & oak grip)
         * `SM_FC_VerandaWickerCreel` (sculpted curved coastal wicker angler's creel w/ leather strap & brass buckle)
         * `SM_FC_VerandaMooringRope` (5-tier 3-strand braided hemp mooring coil w/ spliced eye loop)
  - Calibrates ALL exterior woods to deep, rich oiled Normandy oak & chestnut walnut matching
    `SM_FC_FishingCabin` in both sunny & rainy weather (zero pale driftwood clash!).
  - Outputs Cycles AgX 4-panel QA sheet showcasing M4 Rack LOADED with 7 dried salted fish, M7 Net Frame,
    M7 Carved-Fish Signpost, and Hero Double Doors + 3A Veranda Catch Tub w/ fresh river trout!
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

R6_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R6_DoorYardFishUpgrade_20261218")
R6_BLEND_DIR = R6_ROOT / "Blender"
R6_FBX_DIR = R6_ROOT / "FBX"
R6_TEX4K_DIR = R6_ROOT / "Textures4K"
R6_REV_DIR = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R6_DoorYardFishUpgrade_20261218")
R6_TILES_DIR = R6_REV_DIR / "Tiles"
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

ALL_SETS = [
    "ExtSet01_FishDryingRack",
    "Wild_ExtSet01_FishDryingRack",
    "ExtSet02_DryingNetFrame",
    "Wild_ExtSet02_DryingNetFrame",
    "ExtSet03_FishSignpost",
    "Wild_ExtSet03_FishSignpost",
    "ExtSet04_VerandaFishingGear",
]

if __name__ == "__main__" and "--postprocess" in sys.argv:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    for sn in ALL_SETS:
        sdir = R6_TEX4K_DIR / sn
        if not (sdir / f"T_FC_{sn}_N_GL.png").is_file():
            raise FileNotFoundError(f"Missing baked N_GL for {sn}: {sdir}")
        n_gl = np.array(Image.open(sdir / f"T_FC_{sn}_N_GL.png").convert("RGB"), dtype=np.uint8)
        n_dx = n_gl.copy()
        n_dx[:, :, 1] = 255 - n_dx[:, :, 1]
        Image.fromarray(n_dx, mode="RGB").save(sdir / f"T_FC_{sn}_N_DX.png", compress_level=6)

        ao = np.array(Image.open(sdir / f"T_FC_{sn}_AO.png").convert("L"), dtype=np.uint8)
        r = np.array(Image.open(sdir / f"T_FC_{sn}_R.png").convert("L"), dtype=np.uint8)
        m = np.array(Image.open(sdir / f"T_FC_{sn}_M.png").convert("L"), dtype=np.uint8)
        orm = np.stack([ao, r, m], axis=-1)
        Image.fromarray(orm, mode="RGB").save(sdir / f"T_FC_{sn}_ORM.png", compress_level=6)
        print(f"[R6-POST] Derived 4K N_DX + ORM for {sn}", flush=True)

    tiles = [
        ("1. M4 4K Fish Drying Rack (Slate Canopy + 7 Salted Hanging River Trout w/ 3D Hemp Nooses)", R6_TILES_DIR / "01_R6_M4_Rack_LoadedFish.png"),
        ("2. M7 4K Net Drying Frame (Dark Oiled Oak + Stone Plinths + 3D Hemp Net + Cork Floats)", R6_TILES_DIR / "02_R6_M7_NetFrame.png"),
        ("3. M7 4K Carved-Fish Signpost (Octagonal Limestone Plinth + 3D Slate Cap + S-Scroll + Relief Trout)", R6_TILES_DIR / "03_R6_M7_Signpost.png"),
        ("4. Hero Normandy Double Doors (Hewn Oak + Walnut + 2x2 Glass) + 4K Veranda Catch Tub w/ Fresh Trout", R6_TILES_DIR / "04_R6_Doors_And_VerandaGear.png"),
    ]
    tw, th = 1280, 820
    pad, hdr = 16, 60
    sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 2 + pad * 3 + hdr), (16, 20, 24))
    draw = ImageDraw.Draw(sheet)
    try:
        font_h = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 26)
        font_t = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 19)
    except Exception:
        font_h = ImageFont.load_default()
        font_t = ImageFont.load_default()
    draw.text((pad, 14), "FishingCabin R6 3A Upgrade - Dedicated 4K PBR Yard Heroes, Salted/Fresh Trout, Normandy Glass Doors & Veranda Gear", fill=(238, 242, 248), font=font_h)
    for idx, (label, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        rr, cc = divmod(idx, 2)
        x = pad + cc * (tw + pad)
        y = hdr + pad + rr * (th + pad)
        sheet.paste(im, (x, y))
        draw.rectangle([x, y, x + tw, y + 36], fill=(12, 16, 20))
        draw.text((x + 12, y + 6), label, fill=(242, 222, 170), font=font_t)
    out_sheet = R6_REV_DIR / "FishingCabin_R6_Upgrade_Cycles_Sheet.png"
    sheet.save(out_sheet, optimize=True)
    sheet.save(ART_DIR / "FishingCabin_R6_Upgrade_Cycles_Sheet.png", optimize=True)
    print(f"[R6-SHEET] Saved -> {out_sheet}", flush=True)
    sys.exit(0)

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

THIS_DIR = Path(__file__).resolve().parent
PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
for _p in (THIS_DIR, PROPS_LIB, TOOLS_HL):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import fc_r2_materials_and_uv as fc_uv
from bake_audit_render_m1m2_r2_4kpbr import _shoot, audit_mesh_object
from build_fishing_cabin_interior_r3_hero import InteriorBuilder
from fc_r2_materials_and_uv import load_image_cached

# ==============================================================================
# DEEP RICH NORMANDY EXTERIOR WOOD & MATERIAL CALIBRATION (MATCHES CABIN R3!)
# ==============================================================================
fc_uv.APPROVED_SOURCES["DarkHewnTimber"].update({
    "tint": (0.13, 0.092, 0.064), "rough_scale": 0.74, "normal_str": 1.52, "uv_scale": 0.85,
})
fc_uv.APPROVED_SOURCES["WarmPlanedOak"].update({
    "tint": (0.48, 0.34, 0.22), "rough_scale": 0.68, "normal_str": 1.44, "uv_scale": 0.68,
})
fc_uv.APPROVED_SOURCES["DebarkedOakPiling"].update({
    "tint": (0.16, 0.112, 0.078), "rough_scale": 0.76, "normal_str": 1.45, "uv_scale": 1.05,
    "waterline_algae": False,
})
fc_uv.APPROVED_SOURCES["CarvedHeartwoodOak"].update({
    "tint": (0.56, 0.32, 0.17), "rough_scale": 0.50, "normal_str": 1.32, "uv_scale": 0.50,
})
fc_uv.APPROVED_SOURCES["BraidedHempRope"].update({
    "tint": (0.76, 0.66, 0.48), "rough_scale": 0.94, "normal_str": 1.45, "uv_scale": 0.20,
})
fc_uv.APPROVED_SOURCES["ForgedIron"].update({
    "tint": (0.46, 0.48, 0.52), "rough_scale": 0.68, "normal_str": 1.25, "metallic": 0.92,
})
fc_uv.APPROVED_SOURCES["ChiseledFlagstone"].update({
    "tint": (0.64, 0.62, 0.58), "rough_scale": 0.92, "normal_str": 1.25, "moss_blend": 0.22,
})
fc_uv.APPROVED_SOURCES["NormandySlate"].update({
    "tint": (0.38, 0.43, 0.50), "rough_scale": 0.82, "normal_str": 1.28, "moss_blend": 0.20,
})

S_EXT = 0


def ue_bounds_cm(me: bpy.types.Mesh) -> dict:
    if not me.vertices:
        return {"min_cm": [0, 0, 0], "max_cm": [0, 0, 0]}
    xs = [v.co.x * 100.0 for v in me.vertices]
    ys = [-v.co.y * 100.0 for v in me.vertices]
    zs = [v.co.z * 100.0 for v in me.vertices]
    return {
        "min_cm": [round(min(xs), 2), round(min(ys), 2), round(min(zs), 2)],
        "max_cm": [round(max(xs), 2), round(max(ys), 2), round(max(zs), 2)],
    }


def _to_ue_colliders(cols: list[tuple[tuple[float, float, float], tuple[float, float, float]]]) -> list[dict]:
    return [
        {"center": [round(c[0], 2), round(-c[1], 2), round(c[2], 2)],
         "size": [round(s[0], 2), round(s[1], 2), round(s[2], 2)]}
        for c, s in cols
    ]


def _add_oct_limestone_plinth(b: InteriorBuilder, cx: float, cy: float, z0: float, z1: float,
                              r_bot: float, r_top: float, mat: str = "ChiseledFlagstone", seed: int = 1):
    """Carved chamfered octagonal Normandy limestone plinth (matching SM_VDV2_RoadLampPost 3A standard!)."""
    rng = random.Random(seed)
    n = 8
    z_rings = [
        (z0, r_bot * 1.03),
        (z0 + (z1 - z0) * 0.22, r_bot),
        (z0 + (z1 - z0) * 0.78, r_top * 1.04),
        (z0 + (z1 - z0) * 0.92, r_top * 1.01),
        (z1, r_top * 0.88),
    ]
    verts = []
    for rz, rad in z_rings:
        for k in range(n):
            a = (k + 0.5) * 2.0 * math.pi / n
            ch = 1.0 + rng.uniform(-0.02, 0.02)
            verts.append((cx + math.cos(a) * rad * ch, cy + math.sin(a) * rad * ch, rz))
    faces = []
    for j in range(len(z_rings) - 1):
        for k in range(n):
            kn = (k + 1) % n
            faces.append((j * n + k, j * n + kn, (j + 1) * n + kn, (j + 1) * n + k))
    # Cap bottom & top with quad fan (zero ngons!)
    c_bot = len(verts)
    verts.append((cx, cy, z0))
    c_top = len(verts)
    verts.append((cx, cy, z1))
    top_off = (len(z_rings) - 1) * n
    for k in range(n):
        kn = (k + 1) % n
        faces.append((c_bot, kn, k))
        faces.append((c_top, top_off + k, top_off + kn))
    b.prism_verts(verts, faces, mat, S_EXT, long_axis=2)


def _add_slate_shingle_slope(b: InteriorBuilder, x0: float, x1: float, y_ridge: float, y_eave: float,
                             z_ridge: float, z_eave: float, rows: int, cols: int,
                             mat: str = "NormandySlate", seed: int = 77):
    """Overlapping individual hand-split 3D Normandy roof slate shingles along one pitched slope."""
    rng = random.Random(seed)
    dy = y_eave - y_ridge
    dz = z_eave - z_ridge
    slope_len = math.hypot(dy, dz)
    pitch_x = math.degrees(math.atan2(dz, dy))
    span_x = x1 - x0
    tile_w = span_x / cols
    tile_h = (slope_len / rows) * 1.18
    for r in range(rows):
        t = (r + 0.52) / rows
        row_off = 0.5 * tile_w if (r % 2 == 1) else 0.0
        for c in range(cols):
            cx = x0 + (c + 0.5) * tile_w + (row_off if c < cols - 1 else 0.0)
            cx = min(x1 - tile_w * 0.44, max(x0 + tile_w * 0.44, cx))
            cy = y_ridge + dy * t
            cz = z_ridge + dz * t + 1.4 + (rows - 1 - r) * 0.45
            jit_r = pitch_x + rng.uniform(-1.3, 1.3) + (1.8 if dy > 0 else -1.8)
            b.block(
                (cx, cy, cz + rng.uniform(-0.2, 0.25)),
                (tile_w * 0.93, tile_h, 1.45),
                mat, S_EXT,
                rot_deg=(jit_r, rng.uniform(-0.7, 0.7), rng.uniform(-0.9, 0.9)),
                bevel_cm=0.22, long_axis=0, jitter_uv=True,
            )


# ==============================================================================
# 1. UPGRADED M4 FISH DRYING RACK W/ SLATE RAIN CANOPY & 8 S-HOOKS (Restored & Wild)
# ==============================================================================
def build_fish_drying_rack_r6(wild: bool = False) -> tuple[bpy.types.Object, list[dict], list[dict]]:
    name = "SM_FC_FishDryingRack_Wild" if wild else "SM_FC_FishDryingRack"
    b = InteriorBuilder(name, seed=202612191 if not wild else 202612192)

    m_frame = "WildDebrisWood" if wild else "DarkHewnTimber"
    m_plank = "WildDebrisWood" if wild else "WarmPlanedOak"
    m_pole = "WildDebrisWood" if wild else "DebarkedOakPiling"
    m_iron = "RustyIron" if wild else "ForgedIron"
    m_slate = "NormandySlate"
    m_rope = "BraidedHempRope"
    m_copper = "AntiqueBrass"

    hook_anchors_ue: list[dict] = []

    if not wild:
        # --- Left & Right Mortised Dark-Oak A-Frame Trestles (X = -96 cm & +96 cm) ---
        for sx in (-96.0, 96.0):
            # Mossy chiseled stone pad blocks anchoring skids into soil (Z = -8..+5 cm)
            for sy in (-40.0, 40.0):
                b.block((sx, sy, -1.0), (22.0, 22.0, 14.0), "ChiseledFlagstone", S_EXT,
                        rot_deg=(0.0, 0.0, 4.0 if sy > 0 else -5.0), bevel_cm=1.4, segments=2, jitter_uv=True)
            # Heavy ground-skid foot beam resting atop stone pads (Z = 3..16 cm)
            b.block((sx, 0.0, 9.5), (14.5, 102.0, 13.0), m_frame, S_EXT, bevel_cm=1.2, segments=2, jitter_uv=True, long_axis=1)
            for sy in (-50.5, 50.5):
                b.block((sx, sy, 10.5), (13.2, 7.5, 10.2), m_frame, S_EXT,
                        rot_deg=(20.0 if sy > 0 else -20.0, 0.0, 0.0), bevel_cm=0.75, long_axis=1)
                # Iron skid anchor straps bolting timber foot down onto stone pads
                b.block((sx, sy * 0.80, 9.5), (16.4, 3.6, 14.2), m_iron, S_EXT, bevel_cm=0.22)
                for s_side in (-8.4, 8.4):
                    b.cylinder((sx + s_side - 0.8, sy * 0.80, 10.5), (sx + s_side + 0.8, sy * 0.80, 10.5), 1.0, 1.0, m_iron, S_EXT, segs=8)

            # Converging chamfered A-frame rafters rising from (sx, ±40, 12) to apex (sx, 0, 206)
            b.beam((sx, -40.0, 12.0), (sx, -3.2, 204.0), 11.0, 11.0, m_frame, S_EXT, bevel_cm=1.0, segments=2)
            b.beam((sx,  40.0, 12.0), (sx,  3.2, 204.0), 11.0, 11.0, m_frame, S_EXT, bevel_cm=1.0, segments=2)

            # Lower mortised tie beam (Z=45 cm) + protruding wedged walnut trunnel pegs!
            b.block((sx, 0.0, 45.0), (13.0, 78.0, 10.0), m_frame, S_EXT, bevel_cm=0.85, long_axis=1)
            for ty in (-30.0, 30.0):
                b.cylinder((sx - 8.2, ty, 45.0), (sx + 8.2, ty, 45.0), 1.45, 1.45, m_plank, S_EXT, segs=8)
                # Forged-iron T-tie strap & square rivet heads
                for face_x in (-6.9, 6.9):
                    b.block((sx + face_x, ty, 45.0), (1.2, 13.5, 5.2), m_iron, S_EXT, bevel_cm=0.16)
                    b.block((sx + face_x + (0.7 if face_x > 0 else -0.7), ty - 4.2, 45.0), (1.1, 1.8, 1.8), m_iron, S_EXT, bevel_cm=0.12)
                    b.block((sx + face_x + (0.7 if face_x > 0 else -0.7), ty + 4.2, 45.0), (1.1, 1.8, 1.8), m_iron, S_EXT, bevel_cm=0.12)

            # Upper collar beam (Z=154 cm) + oak dowels
            b.block((sx, 0.0, 154.0), (13.2, 34.0, 9.2), m_frame, S_EXT, bevel_cm=0.75, long_axis=1)
            for ty in (-11.0, 11.0):
                b.cylinder((sx - 8.0, ty, 154.0), (sx + 8.0, ty, 154.0), 1.25, 1.25, m_plank, S_EXT, segs=8)

            # Forged-iron bolted apex gusset collar (Z=186..206 cm)
            b.block((sx, 0.0, 202.0), (13.2, 15.5, 11.5), m_iron, S_EXT, bevel_cm=0.45, long_axis=1)
            for face_x in (-6.8, 6.8):
                b.block((sx + face_x, 0.0, 188.0), (1.4, 17.5, 19.0), m_iron, S_EXT, bevel_cm=0.22)
                for by, bz in ((-4.8, 182.0), (4.8, 182.0), (-3.8, 194.0), (3.8, 194.0)):
                    b.block((sx + face_x + (0.8 if face_x > 0 else -0.8), by, bz), (1.3, 2.0, 2.0), m_iron, S_EXT, bevel_cm=0.14)

            # Forged-iron U-cradle for upper drying pole (Z=170 cm) + lower pole outrigger (Z=119 cm, Y_bl=-20)
            b.block((sx, 0.0, 165.0), (14.2, 12.2, 2.4), m_iron, S_EXT, bevel_cm=0.25)
            for cy in (-5.6, 5.6):
                b.block((sx, cy, 170.5), (14.2, 2.1, 10.6), m_iron, S_EXT, bevel_cm=0.20)
            # Lower front outrigger bracket + knee support + iron cradle
            b.block((sx, -20.0, 112.0), (13.0, 20.0, 7.6), m_frame, S_EXT, bevel_cm=0.60, long_axis=1)
            b.beam((sx, -27.0, 109.0), (sx, -16.0, 92.0), 6.2, 6.2, m_frame, S_EXT, bevel_cm=0.45)
            b.block((sx, -20.0, 116.4), (13.8, 10.2, 2.0), m_iron, S_EXT, bevel_cm=0.20)
            for cy in (-24.6, -15.4):
                b.block((sx, cy, 120.2), (13.8, 1.8, 6.8), m_iron, S_EXT, bevel_cm=0.18)

            # Tight 3-turn braided hemp lashings binding poles to A-frame
            for wz in (168.0, 171.6, 175.2):
                b.torus((sx, 0.0, wz), 6.5, 1.0, m_rope, S_EXT, axis="X", major_segs=16, minor_segs=7)

        # --- Longitudinal Stretcher Beam & Corner Wind Braces (100% clear of Brine Trough!) ---
        b.block((0.0, 0.0, 41.0), (206.0, 11.2, 10.2), m_frame, S_EXT, bevel_cm=0.80, long_axis=0)
        for sign_x in (-1.0, 1.0):
            b.beam((sign_x * 96.0, 0.0, 82.0), (sign_x * 75.0, 0.0, 43.0), 7.8, 7.8, m_frame, S_EXT, bevel_cm=0.60)
            b.beam((sign_x * 96.0, 0.0, 140.0), (sign_x * 66.0, 0.0, 169.0), 7.4, 7.4, m_frame, S_EXT, bevel_cm=0.60)

        # --- Pitched Normandy-Slate Mini Rain Canopy atop Apex (Z = 198..232 cm, protects curing trout from rain!) ---
        # Ridge beam + 3 paired mini-rafter trusses + walnut fascia boards + overlapping 3D slate shingles!
        b.block((0.0, 0.0, 224.0), (236.0, 9.5, 10.5), m_frame, S_EXT, bevel_cm=0.75, long_axis=0)
        for rx in (-96.0, 0.0, 96.0):
            b.beam((rx, 0.0, 224.0), (rx, -44.0, 199.0), 7.2, 7.2, m_frame, S_EXT, bevel_cm=0.55)
            b.beam((rx, 0.0, 224.0), (rx,  44.0, 199.0), 7.2, 7.2, m_frame, S_EXT, bevel_cm=0.55)
        # Under-slate plank sarking boards (prevents gaps between shingles from below!)
        b.block((0.0, -23.0, 211.5), (232.0, 50.0, 2.4), m_plank, S_EXT, rot_deg=(29.5, 0.0, 0.0), bevel_cm=0.25, long_axis=0)
        b.block((0.0,  23.0, 211.5), (232.0, 50.0, 2.4), m_plank, S_EXT, rot_deg=(-29.5, 0.0, 0.0), bevel_cm=0.25, long_axis=0)
        # Overlapping individual hand-split Normandy roof slate shingles on BOTH slopes!
        _add_slate_shingle_slope(b, -118.0, 118.0, -1.0, -47.0, 227.5, 200.5, rows=3, cols=11, mat=m_slate, seed=310)
        _add_slate_shingle_slope(b, -118.0, 118.0,  1.0,  47.0, 227.5, 200.5, rows=3, cols=11, mat=m_slate, seed=311)
        # Half-round stoneware/slate ridge cap tiles along canopy spine
        for ri in range(10):
            rx = -106.0 + ri * 23.5
            b.block((rx, 0.0, 230.2), (24.5, 11.5, 5.2), "RidgeSlateTile", S_EXT, bevel_cm=1.1, long_axis=0, jitter_uv=True)

        # --- Dual-Tier Dark Debarked Oak Hanging Poles ---
        b.cylinder((-112.0, 0.0, 170.0), (112.0, 0.0, 170.0), 3.8, 3.5, m_pole, S_EXT, segs=16, rings=5, organic_wobble_cm=0.55)
        b.cylinder((-106.0, -20.0, 120.0), (106.0, -20.0, 120.0), 3.2, 3.0, m_pole, S_EXT, segs=14, rings=4, organic_wobble_cm=0.45)

        # --- 8 Wrought-Iron S-Hooks (5 Upper + 3 Lower; Hooks 1..7 open for DriedHangingFish rope eyes, Hook 8 spare twine!) ---
        def _add_s_hook(hx: float, hy_bl: float, pole_z: float, pole_r: float, idx_num: int, tier_nm: str, add_empty_loop: bool):
            pts_hook = [
                (hx, hy_bl - pole_r - 1.1, pole_z - 1.0),
                (hx, hy_bl - pole_r - 0.6, pole_z + pole_r + 0.6),
                (hx, hy_bl, pole_z + pole_r + 1.5),
                (hx, hy_bl + pole_r + 1.0, pole_z + pole_r * 0.4),
                (hx, hy_bl + pole_r * 0.4, pole_z - pole_r - 1.8),
                (hx, hy_bl - 0.3, pole_z - pole_r - 6.0),
                (hx, hy_bl - 2.0, pole_z - pole_r - 9.8),
                (hx, hy_bl + 0.2, pole_z - pole_r - 11.8),
                (hx, hy_bl + 2.4, pole_z - pole_r - 9.8),
            ]
            b.tube_path(pts_hook, 0.62, m_iron, S_EXT, segs=7, cyclic=False)
            seat_z = pole_z - pole_r - 11.2
            if add_empty_loop:
                pts_twine = [
                    (hx - 0.4, hy_bl + 0.2, seat_z + 0.4),
                    (hx - 2.3, hy_bl + 0.5, seat_z - 5.2),
                    (hx, hy_bl + 0.3, seat_z - 10.6),
                    (hx + 2.3, hy_bl - 0.3, seat_z - 5.2),
                    (hx + 0.4, hy_bl - 0.1, seat_z + 0.4),
                ]
                b.tube_path(pts_twine, 0.44, m_rope, S_EXT, segs=6, cyclic=True)
            hook_anchors_ue.append({
                "socket_name": f"Socket_M4_FishHook_{idx_num:02d}",
                "tier": tier_nm,
                "has_fish": (not add_empty_loop),
                "local_ue_cm": [round(hx, 2), round(-hy_bl, 2), round(seat_z, 2)],
            })

        idx_k = 1
        for ux in (-68.0, -34.0, 0.0, 34.0, 68.0):
            _add_s_hook(ux, 0.0, 170.0, 3.7, idx_k, "upper", add_empty_loop=False)
            idx_k += 1
        for lx in (-46.0, 0.0, 46.0):
            _add_s_hook(lx, -20.0, 120.0, 3.1, idx_k, "lower", add_empty_loop=(idx_k == 8))
            idx_k += 1

        # --- Iron-Strapped Oiled-Walnut Brine-Drip Catch Trough + Copper Drain Spout + Salt Crock + Scoop ---
        # Trough rests on stretcher beam Z=46..58 cm (clear below upper & lower hanging trout!)
        b.block((0.0, -2.0, 47.5), (140.0, 40.0, 3.4), m_plank, S_EXT, bevel_cm=0.40, long_axis=0)
        for ty in (-21.0, 17.0):
            b.block((0.0, ty, 52.5), (140.0, 3.2, 10.2), m_plank, S_EXT,
                    rot_deg=(-14.0 if ty < 0 else 14.0, 0.0, 0.0), bevel_cm=0.35, long_axis=0)
        for tx in (-69.5, 69.5):
            b.block((tx, -2.0, 52.5), (3.4, 41.0, 10.2), m_plank, S_EXT, bevel_cm=0.35, long_axis=1)
        # Forged-iron reinforcement bands + square corner bolts around trough
        for tx in (-68.5, 0.0, 68.5):
            b.block((tx, -2.0, 52.5), (4.4, 43.4, 2.4), m_iron, S_EXT, bevel_cm=0.20, long_axis=1)
        # Copper brine runoff spout on left trough end
        b.cylinder((-69.5, -2.0, 49.5), (-80.5, -2.0, 47.0), 2.1, 1.8, m_copper, S_EXT, segs=10)

        # Turned Glazed Stoneware Curing-Salt Crock w/ Coarse Salt Mound & Carved Walnut Scoop!
        crock_prof = [
            (7.6, 0.0), (9.2, 2.4), (10.8, 9.0), (10.3, 16.5),
            (8.0, 21.0), (8.9, 23.0), (8.4, 24.0), (6.9, 23.5), (6.6, 19.5),
        ]
        b.lathe_profile((52.0, -2.0, 49.2), crock_prof, "GlazedStoneware", S_EXT, segs=20)
        # Iron crock carry bail collar
        b.torus((52.0, -2.0, 69.0), 8.6, 0.65, m_iron, S_EXT, axis="Z", major_segs=18, minor_segs=6)
        # Loose walnut crock lid resting next to crock + wooden salt scoop
        b.cylinder((34.5, 2.5, 49.4), (35.5, 2.5, 51.6), 7.8, 7.4, m_plank, S_EXT, segs=16)
        b.cylinder((35.0, 2.5, 51.4), (35.2, 2.5, 54.4), 1.6, 2.1, m_plank, S_EXT, segs=10)
        b.block((14.0, -5.0, 51.2), (13.0, 6.8, 4.0), m_plank, S_EXT, rot_deg=(0.0, 6.0, 16.0), bevel_cm=0.55, long_axis=0)
        b.cylinder((7.5, -6.6, 51.8), (-6.0, -9.8, 53.2), 1.05, 1.20, m_plank, S_EXT, segs=8)

        b.add_collider((0.0, 0.0, 114.0), (226.0, 102.0, 232.0))
    else:
        # --- Wild Storm-Collapsed Fish Drying Rack ---
        b.block((90.0, 4.0, 2.0), (14.5, 98.0, 13.5), m_frame, S_EXT, rot_deg=(0.0, 0.0, 8.0), bevel_cm=1.0, long_axis=1)
        b.beam((90.0, -34.0, 5.0), (76.0, -2.0, 184.0), 10.4, 10.4, m_frame, S_EXT, bevel_cm=0.8)
        b.beam((90.0,  42.0, 5.0), (76.0,  4.0, 184.0), 10.4, 10.4, m_frame, S_EXT, bevel_cm=0.8)
        b.block((84.0, 3.0, 46.0), (12.0, 72.0, 9.0), m_frame, S_EXT, rot_deg=(0.0, 8.0, 8.0), bevel_cm=0.6, long_axis=1)
        b.block((-78.0, -14.0, 5.0), (14.5, 94.0, 12.5), m_frame, S_EXT, rot_deg=(6.0, 18.0, -22.0), bevel_cm=0.9, long_axis=1)
        b.beam((-90.0, -24.0, 10.0), (-26.0, 26.0, 34.0), 10.0, 10.0, m_frame, S_EXT, bevel_cm=0.7)
        b.beam((-76.0,  28.0, 8.0), (-18.0, 32.0, 30.0), 9.8, 9.8, m_frame, S_EXT, bevel_cm=0.7)
        b.cylinder((-106.0, 14.0, 6.0), (90.0, 2.0, 166.0), 3.7, 3.4, m_pole, S_EXT, segs=14, rings=4, organic_wobble_cm=0.7)
        b.cylinder((-58.0, -34.0, 4.0), (42.0, -18.0, 7.0), 3.1, 2.9, m_pole, S_EXT, segs=12)
        b.block((-4.0, 12.0, 7.0), (140.0, 38.0, 3.4), m_plank, S_EXT, rot_deg=(162.0, 8.0, -11.0), bevel_cm=0.35, long_axis=0)
        # Scattered fallen roof slates around collapsed rack
        for si, (fx, fy, fyaw) in enumerate(((-64.0, -32.0, 18.0), (-22.0, -40.0, -34.0), (32.0, 36.0, 52.0), (66.0, -28.0, -12.0))):
            b.block((fx, fy, 1.8), (22.0, 18.0, 1.5), m_slate, S_EXT, rot_deg=(4.0, -3.0, fyaw), bevel_cm=0.22)
        b.add_collider((0.0, 4.0, 60.0), (206.0, 92.0, 124.0))

    obj = b.finalize_object(ground_mud_cm=24.0, ao_radius_m=0.45)
    return obj, _to_ue_colliders(b.colliders), hook_anchors_ue


# ==============================================================================
# 2. UPGRADED M7 NET DRYING FRAME (Stone Plinths + Dark Oak + 3D Hemp Net!)
# ==============================================================================
def build_drying_net_frame_r6(wild: bool = False) -> tuple[bpy.types.Object, list[dict]]:
    name = "SM_FC_DryingNetFrame_Wild" if wild else "SM_FC_DryingNetFrame"
    b = InteriorBuilder(name, seed=202612193 if not wild else 202612194)

    m_post = "WildDebrisWood" if wild else "DebarkedOakPiling"
    m_frame = "WildDebrisWood" if wild else "DarkHewnTimber"
    m_plank = "WildDebrisWood" if wild else "WarmPlanedOak"
    m_iron = "RustyIron" if wild else "ForgedIron"
    m_rope = "BraidedHempRope"

    if not wild:
        for sx in (-120.0, 120.0):
            # Carved octagonal limestone base pier anchoring each upright post (matches VillageAB-R1 3A!)
            _add_oct_limestone_plinth(b, sx, 0.0, -12.0, 24.0, 20.0, 15.5, mat="ChiseledFlagstone", seed=201 + int(sx))
            # Cross-footed timber ground skids + forged-iron post shoe collar w/ 4 corner bolts!
            b.block((sx, 0.0, 2.0), (16.5, 92.0, 14.0), m_frame, S_EXT, bevel_cm=1.1, segments=2, long_axis=1)
            b.block((sx, 0.0, 25.0), (20.0, 20.0, 4.6), m_iron, S_EXT, bevel_cm=0.40)
            for bx in (-9.6, 9.6):
                for by in (-9.6, 9.6):
                    b.block((sx + bx, by, 25.0), (2.4, 2.4, 2.6), m_iron, S_EXT, bevel_cm=0.25)

            # Dressed counterweight river rocks pinning skids against lake gales
            for sy in (-35.0, 35.0):
                b.block((sx + (6.0 if sx > 0 else -6.0), sy, 13.0), (19.0, 21.0, 15.0), "MossyShoreStone", S_EXT,
                        rot_deg=(4.0, -2.5, 14.0 if sy > 0 else -18.0), bevel_cm=2.5, segments=2, jitter_uv=True)

            # Heavy chamfered dark-oiled Normandy oak upright post (Z = 22..220 cm) w/ forged iron bands!
            b.block((sx, 0.0, 121.0), (14.2, 14.2, 198.0), m_frame, S_EXT, bevel_cm=1.35, segments=2, long_axis=2)
            # Carved beveled dark-slate finial cap atop each upright post!
            b.block((sx, 0.0, 222.0), (19.5, 19.5, 3.6), "NormandySlate", S_EXT, bevel_cm=0.55)
            b.block((sx, 0.0, 225.2), (14.5, 14.5, 3.4), "NormandySlate", S_EXT, bevel_cm=0.55)
            for bz in (44.0, 136.0, 196.0):
                b.block((sx, 0.0, bz), (16.0, 16.0, 3.4), m_iron, S_EXT, bevel_cm=0.25)
                for s_face in (-8.2, 8.2):
                    b.block((sx + s_face, 0.0, bz), (1.2, 2.4, 2.0), m_iron, S_EXT, bevel_cm=0.14)

            # Front/back diagonal foot braces & upper corner knee braces w/ walnut trunnels
            for sy in (-38.0, 38.0):
                b.beam((sx, sy, 8.0), (sx, 0.0, 64.0), 7.8, 7.8, m_frame, S_EXT, bevel_cm=0.65)
            inward = -1.0 if sx > 0 else 1.0
            b.beam((sx, 0.0, 156.0), (sx + inward * 46.0, 0.0, 204.0), 8.0, 8.0, m_frame, S_EXT, bevel_cm=0.65)
            b.cylinder((sx + inward * 24.0, -7.8, 180.0), (sx + inward * 24.0, 7.8, 180.0), 1.35, 1.35, m_plank, S_EXT, segs=8)

            # Heavy 3-turn braided hemp lashings binding horizontal net boom
            for k in range(3):
                b.torus((sx + inward * (2.6 * k - 2.6), 0.0, 205.0), 7.4, 1.05, m_rope, S_EXT, axis="X", major_segs=16, minor_segs=6)

        # --- Lower Timber Tie Rail (Z=38 cm) & Upper Dark Debarked-Oak Net Boom (Z=206 cm) ---
        b.block((0.0, 0.0, 38.0), (246.0, 10.5, 10.0), m_frame, S_EXT, bevel_cm=0.80, long_axis=0)
        b.cylinder((-138.0, 0.0, 206.0), (138.0, 0.0, 206.0), 4.6, 4.0, m_post, S_EXT, segs=16, rings=5, organic_wobble_cm=0.65)

        # Forged-iron hook peg + coiled spare mooring rope hanging on right post
        b.cylinder((126.0, 0.0, 136.0), (141.0, -4.0, 140.0), 1.8, 1.4, m_iron, S_EXT, segs=10)
        for ci in range(4):
            b.torus((133.5 + ci * 1.5, -2.5, 120.0), 15.0, 1.45, m_rope, S_EXT, axis="X", major_segs=20, minor_segs=7)

        # --- REAL 3D DRAPED DIAMOND-MESH BRAIDED HEMP FISHING NET (100% Opaque Nanite!) ---
        net_x0, net_x1 = -104.0, 104.0
        n_cols, n_rows = 14, 8

        def _net_pt(u: float, v: float, side: float) -> tuple[float, float, float]:
            gather = 1.0 - 0.06 * math.sin(v * math.pi)
            x = (net_x0 + u * (net_x1 - net_x0)) * gather
            scallop = 11.5 * abs(math.sin(u * 3.0 * math.pi))
            z_top = 210.0 - 2.6 * math.sin(u * math.pi)
            z_bot = 54.0 + scallop
            z = z_top - v * (z_top - z_bot)
            y_wrap = 5.4 + 13.0 * math.sin(v * math.pi * 0.85) + 3.2 * math.sin(u * 2.0 * math.pi + side)
            return (x, side * y_wrap, z)

        du, dv = 1.0 / n_cols, 1.0 / n_rows
        for side in (-1.0, 1.0):
            for d_idx in range(-n_rows + 1, n_cols):
                pts_a = [_net_pt(max(0.0, min(1.0, (d_idx + st) * du)), st * dv, side)
                         for st in range(n_rows + 1) if -0.001 <= (d_idx + st) * du <= 1.001]
                if len(pts_a) >= 2:
                    b.tube_path(pts_a, 0.58, m_rope, S_EXT, segs=5, cyclic=False)
            for s_idx in range(1, n_cols + n_rows):
                pts_b = [_net_pt(max(0.0, min(1.0, (s_idx - st) * du)), st * dv, side)
                         for st in range(n_rows + 1) if -0.001 <= (s_idx - st) * du <= 1.001]
                if len(pts_b) >= 2:
                    b.tube_path(pts_b, 0.58, m_rope, S_EXT, segs=5, cyclic=False)
            b.tube_path([_net_pt(i / 24.0, 0.0, side) for i in range(25)], 1.22, m_rope, S_EXT, segs=6, cyclic=False)
            b.tube_path([_net_pt(i / 24.0, 1.0, side) for i in range(25)], 1.32, m_rope, S_EXT, segs=6, cyclic=False)
            b.tube_path([_net_pt(0.0, j / 12.0, side) for j in range(13)], 1.10, m_rope, S_EXT, segs=6, cyclic=False)
            b.tube_path([_net_pt(1.0, j / 12.0, side) for j in range(13)], 1.10, m_rope, S_EXT, segs=6, cyclic=False)

        for i in range(n_cols + 1):
            u = i / n_cols
            p_neg, p_pos = _net_pt(u, 0.0, -1.0), _net_pt(u, 0.0, 1.0)
            p_mid = (0.5 * (p_neg[0] + p_pos[0]), 0.0, max(p_neg[2], p_pos[2]) + 1.9)
            b.tube_path([p_neg, p_mid, p_pos], 0.68, m_rope, S_EXT, segs=5, cyclic=False)

        # 12 Turned Coastal Cork Floats (alternating varnished amber cork & vintage red-oxide coastal floats!)
        cork_prof = [(2.2, -3.8), (3.9, -2.2), (4.3, 0.0), (3.9, 2.2), (2.2, 3.8)]
        for ci in range(6):
            u = 0.07 + ci * 0.172
            for side in (-1.0, 1.0):
                px, py, pz = _net_pt(u, 0.04, side)
                c_mat = "NaturalCork" if (ci % 2 == 0) else "PaintedBobberRed"
                b.lathe_profile((px, py + side * 1.5, pz - 2.2), cork_prof, c_mat, S_EXT, segs=12, rot_deg=(0.0, 90.0, 0.0))

        # 10 River-Stone & Iron Net Sinkers Weighting the Scalloped Bottom Hem
        for si in range(5):
            u = 0.10 + si * 0.20
            for side in (-1.0, 1.0):
                px, py, pz = _net_pt(u, 1.0, side)
                b.lathe_profile(
                    (px, py, pz - 3.2),
                    [(1.1, 0.0), (2.4, 1.9), (2.8, 4.0), (1.9, 5.8), (0.9, 6.8)],
                    m_iron if (si % 2 == 0) else "FieldstoneRubble", S_EXT, segs=10,
                )

        b.add_collider((0.0, 0.0, 114.0), (262.0, 66.0, 228.0))
    else:
        # --- Wild Broken / Sagging Net Drying Frame ---
        _add_oct_limestone_plinth(b, -114.0, 0.0, -10.0, 20.0, 19.0, 15.0, mat="ChiseledFlagstone", seed=299)
        b.block((-114.0, 0.0, 2.0), (16.0, 86.0, 13.0), m_frame, S_EXT, rot_deg=(0.0, 0.0, -6.0), bevel_cm=0.9, long_axis=1)
        b.beam((-114.0, 0.0, 14.0), (-102.0, 8.0, 208.0), 13.5, 13.5, m_frame, S_EXT, bevel_cm=1.1)
        b.block((114.0, -6.0, 2.0), (16.0, 84.0, 13.0), m_frame, S_EXT, rot_deg=(0.0, 0.0, 14.0), bevel_cm=0.9, long_axis=1)
        b.beam((114.0, -6.0, 2.0), (88.0, -24.0, 120.0), 13.0, 13.0, m_frame, S_EXT, bevel_cm=1.0)
        b.cylinder((-118.0, 8.0, 200.0), (108.0, -24.0, 108.0), 4.4, 3.8, m_post, S_EXT, segs=14, rings=4)
        for k in range(7):
            u = k / 6.0
            x0, z0, y0 = -98.0 + u * 172.0, 192.0 - u * 74.0, 6.0 - u * 26.0
            b.tube_path([(x0, y0, z0), (x0 + 6.0, y0 + 16.0, z0 * 0.55), (x0 + 14.0, y0 + 28.0, max(5.0, z0 * 0.14))], 0.66, m_rope, S_EXT, segs=5)
        for r_idx in range(4):
            v = (r_idx + 1) / 4.0
            pts = [(-98.0 + (k / 6.0) * 172.0 + v * 14.0, (6.0 - (k / 6.0) * 26.0) + v * 28.0, max(4.0, (192.0 - (k / 6.0) * 74.0) * (1.0 - 0.85 * v) + 4.0)) for k in range(7)]
            b.tube_path(pts, 0.62, m_rope, S_EXT, segs=5)
        for fx, fy in ((-42.0, 26.0), (18.0, 18.0), (54.0, -8.0)):
            b.lathe_profile((fx, fy, 4.0), [(2.0, -3.0), (3.8, 0.0), (2.0, 3.0)], "NaturalCork", S_EXT, segs=10, rot_deg=(0.0, 78.0, fx))
        b.add_collider((0.0, 0.0, 74.0), (240.0, 68.0, 150.0))

    obj = b.finalize_object(ground_mud_cm=24.0, ao_radius_m=0.45)
    return obj, _to_ue_colliders(b.colliders)


# ==============================================================================
# 3. UPGRADED M7 ENTRANCE CARVED-FISH SIGNPOST (`SM_VDV2_RoadLampPost` 3A Craft!)
# ==============================================================================
def _add_sculpted_trout_guild_plaque(b: InteriorBuilder, cx: float, cy: float, cz: float,
                                     m_fish: str, m_trim: str, m_brass: str, m_iron: str,
                                     rot_deg=(0.0, 0.0, 0.0)):
    """High-relief double-sided 3D carved wooden River Trout guild plaque with layered fins,
    carved gill plate, inlaid brass eye ring & riveted forged-iron hanger straps!"""
    rot_m = Euler([math.radians(a) for a in rot_deg], "XYZ").to_matrix()

    def _p(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        v = rot_m @ Vector((lx, ly, lz))
        return (cx + v.x, cy + v.y, cz + v.z)

    # Smooth 16-station hydrofoil carved fish body profile (head +X, forked tail -X, rich sculpted thickness!)
    profile = [
        (-36.0,  0.0, 14.5, 0.85),  # Forked upper/lower tail tip span
        (-30.0,  0.0,  8.5, 1.15),  # Tail lobe flare
        (-24.0,  0.0,  4.4, 1.45),  # Narrow caudal wrist
        (-16.0,  0.0,  9.2, 2.25),  # Rear flank
        ( -6.0,  0.8, 13.8, 3.05),  # Mid body crest
        (  6.0,  1.0, 15.2, 3.40),  # Broad chest
        ( 16.0,  0.6, 13.2, 3.10),  # Gill region
        ( 24.0,  0.2,  9.4, 2.40),  # Snout taper
        ( 31.0, -0.2,  4.2, 1.35),  # Jaw tip
    ]
    # Build smooth faceted double-sided relief body using quad rings (0 ngons, watertight!)
    verts: list[tuple[float, float, float]] = []
    ring_n = 8
    # Closed rear tail-fork & front snout apex
    for sx, cz_off, hz, ty in profile:
        for k in range(ring_n):
            a = 2.0 * math.pi * k / ring_n
            ly = math.cos(a) * ty
            lz = cz_off + math.sin(a) * hz
            verts.append(_p(sx, ly, lz))
    n_st = len(profile)
    faces = []
    for i in range(n_st - 1):
        for k in range(ring_n):
            kn = (k + 1) % ring_n
            faces.append((i * ring_n + k, i * ring_n + kn, (i + 1) * ring_n + kn, (i + 1) * ring_n + k))
    c_tail = len(verts)
    verts.append(_p(-31.5, 0.0, 0.0))  # Recessed tail fork V-notch!
    c_nose = len(verts)
    verts.append(_p(33.5, 0.0, -0.4))  # Rounded trout snout!
    last_off = (n_st - 1) * ring_n
    for k in range(ring_n):
        kn = (k + 1) % ring_n
        faces.append((c_tail, kn, k))
        faces.append((c_nose, last_off + k, last_off + kn))
    b.prism_verts(verts, faces, m_fish, S_EXT, long_axis=0)

    # Raised relief carved walnut dorsal fin, adipose fin, pectoral & ventral fins (contrasting grain!)
    b.block(_p( 2.0, 0.0, 17.5), (19.0, 2.2, 7.0), m_trim, S_EXT, rot_deg=(rot_deg[0], rot_deg[1] - 13.0, rot_deg[2]), bevel_cm=0.55, long_axis=0)
    b.block(_p(-14.5, 0.0, 11.4), (7.5, 1.8, 4.2), m_trim, S_EXT, rot_deg=(rot_deg[0], rot_deg[1] - 18.0, rot_deg[2]), bevel_cm=0.40, long_axis=0)
    b.block(_p(-10.0, 0.0, -14.2), (12.0, 2.0, 5.4), m_trim, S_EXT, rot_deg=(rot_deg[0], rot_deg[1] + 16.0, rot_deg[2]), bevel_cm=0.45, long_axis=0)
    for side_y in (-1.0, 1.0):
        # Swept carved pectoral fin relief on both faces
        b.block(_p(10.0, side_y * 3.1, -6.5), (13.0, 1.6, 5.2), m_trim, S_EXT,
                rot_deg=(rot_deg[0], rot_deg[1] + 20.0, rot_deg[2]), bevel_cm=0.38, long_axis=0)
        # Raised curved gill-cover crescent plate (in warm walnut trim)
        b.block(_p(16.5, side_y * 3.15, 0.5), (2.4, 1.1, 14.5), m_trim, S_EXT,
                rot_deg=(rot_deg[0], rot_deg[1] - 10.0, rot_deg[2]), bevel_cm=0.32, long_axis=2)
        # Inlaid brass outer eye ring + dark iron pupil stud on BOTH faces!
        b.cylinder(_p(23.5, side_y * 2.2, 3.2), _p(23.5, side_y * 3.5, 3.2), 2.2, 2.0, m_brass, S_EXT, segs=12)
        b.cylinder(_p(23.5, side_y * 3.3, 3.2), _p(23.5, side_y * 4.0, 3.2), 1.05, 0.95, m_iron, S_EXT, segs=10)

    # Twin forged-iron vertical hanger bands gripping plaque with rivets + top chain lugs!
    for hx in (-10.0, 12.0):
        b.block(_p(hx, 0.0, 6.0), (4.0, 7.6, 22.0), m_iron, S_EXT, rot_deg=rot_deg, bevel_cm=0.25)
        b.torus(_p(hx, 0.0, 18.2), 2.4, 0.62, m_iron, S_EXT, axis="Y", major_segs=14, minor_segs=6)
        for side_y in (-3.9, 3.9):
            b.block(_p(hx, side_y, 2.0), (1.8, 1.1, 1.8), m_brass, S_EXT, rot_deg=rot_deg, bevel_cm=0.14)
            b.block(_p(hx, side_y, 10.5), (1.8, 1.1, 1.8), m_brass, S_EXT, rot_deg=rot_deg, bevel_cm=0.14)


def build_signpost_r6(wild: bool = False) -> tuple[bpy.types.Object, list[dict]]:
    name = "SM_FC_Signpost_Wild" if wild else "SM_FC_Signpost"
    b = InteriorBuilder(name, seed=202612195 if not wild else 202612196)

    m_post = "WildDebrisWood" if wild else "DarkHewnTimber"
    m_trim = "WildDebrisWood" if wild else "WarmPlanedOak"
    m_fish = "WildDebrisWood" if wild else "CarvedHeartwoodOak"
    m_iron = "RustyIron" if wild else "ForgedIron"
    m_brass = "RustyIron" if wild else "AntiqueBrass"
    m_slate = "NormandySlate"

    if not wild:
        # 1. Carved Octagonal Mossy Limestone Plinth Base (Z = -18..+42 cm, matches SM_VDV2_RoadLampPost!)
        _add_oct_limestone_plinth(b, 0.0, 0.0, -18.0, 42.0, 21.0, 15.8, mat="ChiseledFlagstone", seed=301)
        # Forged-iron collar flange + 4 corner anchor bolts anchoring upright timber into plinth
        b.block((0.0, 0.0, 43.5), (22.5, 22.5, 4.4), m_iron, S_EXT, bevel_cm=0.45)
        for sx in (-10.8, 10.8):
            for sy in (-10.8, 10.8):
                b.block((sx, sy, 43.8), (2.6, 2.6, 2.6), m_iron, S_EXT, bevel_cm=0.25)

        # 2. Heavy Hand-Hewn Chamfered Dark-Oiled Oak Upright Post (Z = 38..252 cm, 17.5 x 17.5 cm!)
        b.block((0.0, 0.0, 145.0), (17.5, 17.5, 214.0), m_post, S_EXT, bevel_cm=1.55, segments=2, long_axis=2)
        # 3 Decorative Forged-Iron Collar Bands w/ Square Rivet Heads
        for bz in (96.0, 168.0, 222.0):
            b.block((0.0, 0.0, bz), (19.6, 19.6, 3.8), m_iron, S_EXT, bevel_cm=0.28)
            for s_face in (-9.9, 9.9):
                b.block((s_face, 0.0, bz), (1.4, 2.4, 2.2), m_iron, S_EXT, bevel_cm=0.14)
                b.block((0.0, s_face, bz), (2.4, 1.4, 2.2), m_iron, S_EXT, bevel_cm=0.14)

        # 3. Double-Pitched Overlapping 3D Normandy-Slate Gable Rain Canopy (matching Cabin roof!)
        b.block((0.0, 0.0, 250.0), (30.0, 28.0, 6.2), m_post, S_EXT, bevel_cm=0.65, long_axis=0)
        b.block((0.0, -14.0, 260.0), (54.0, 32.0, 2.6), m_trim, S_EXT, rot_deg=(30.0, 0.0, 0.0), bevel_cm=0.28, long_axis=0)
        b.block((0.0,  14.0, 260.0), (54.0, 32.0, 2.6), m_trim, S_EXT, rot_deg=(-30.0, 0.0, 0.0), bevel_cm=0.28, long_axis=0)
        _add_slate_shingle_slope(b, -28.0, 28.0, -1.0, -30.0, 270.0, 253.0, rows=2, cols=4, mat=m_slate, seed=401)
        _add_slate_shingle_slope(b, -28.0, 28.0,  1.0,  30.0, 270.0, 253.0, rows=2, cols=4, mat=m_slate, seed=402)
        b.block((0.0, 0.0, 272.2), (58.0, 10.5, 5.2), "RidgeSlateTile", S_EXT, bevel_cm=1.0, long_axis=0)
        b.cylinder((0.0, 0.0, 274.5), (0.0, 0.0, 282.5), 2.4, 0.6, m_iron, S_EXT, segs=8)

        # 4. Mortised Horizontal Sign Cantilever Crossarm (X = -22..+96 cm, Z = 222 cm) + Turned Finial + Iron L-Gussets
        b.block((37.0, 0.0, 222.0), (118.0, 12.2, 13.0), m_post, S_EXT, bevel_cm=1.1, segments=2, long_axis=0)
        b.lathe_profile((96.0, 0.0, 222.0), [(4.8, 0.0), (6.0, 2.5), (4.5, 6.2), (2.2, 9.0), (0.5, 10.6)], m_trim, S_EXT, segs=12, rot_deg=(0.0, 90.0, 0.0))
        b.block((-22.5, 0.0, 222.0), (4.6, 10.6, 11.4), m_trim, S_EXT, bevel_cm=0.75)
        for sy in (-9.6, 9.6):
            b.block((0.0, sy, 222.0), (28.0, 1.5, 5.4), m_iron, S_EXT, bevel_cm=0.20)
            b.block((0.0, sy, 210.0), (5.4, 1.5, 26.0), m_iron, S_EXT, bevel_cm=0.20)
        # Mortised Oak Knee Brace + Wrought-Iron S-Scroll Under-Bracket (exact SM_VDV2_RoadLampPost motif!)
        b.beam((4.0, 0.0, 166.0), (56.0, 0.0, 218.0), 8.6, 8.6, m_post, S_EXT, bevel_cm=0.70)
        b.cylinder((30.0, -7.2, 192.0), (30.0, 7.2, 192.0), 1.3, 1.3, m_trim, S_EXT, segs=8)
        scroll_pts = [(10.0 + (k / 21.0) * 74.0, 0.0, 184.0 + (k / 21.0) * 33.0 + 5.8 * math.sin((k / 21.0) * 2.0 * math.pi)) for k in range(22)]
        b.tube_path(scroll_pts, 1.05, m_iron, S_EXT, segs=8, cyclic=False)

        # 5. Twin Forged-Iron Hanging Chains + Sculpted High-Relief 3D Carved River Trout Guild Plaque!
        for hx in (42.0, 64.0):
            b.block((hx, 0.0, 222.0), (4.2, 14.0, 14.6), m_iron, S_EXT, bevel_cm=0.25)
            for li, lz in enumerate((212.0, 206.5, 201.0, 195.5)):
                b.torus((hx, 0.0, lz), 2.4, 0.62, m_iron, S_EXT, axis="Y" if (li % 2 == 0) else "X", major_segs=12, minor_segs=6)
        _add_sculpted_trout_guild_plaque(b, 52.0, 0.0, 175.0, m_fish, m_trim, m_brass, m_iron, rot_deg=(0.0, 0.0, 0.0))

        # 6. Lower Mortised Directional Fingerboard Pointing toward Cabin & Pier (Z=122 cm) w/ Forged Iron Collar
        b.block((26.0, -10.2, 122.0), (62.0, 3.0, 13.6), m_trim, S_EXT, bevel_cm=0.45, long_axis=0)
        arrow_v = [
            (56.5, -11.7, 128.8), (68.5, -11.4, 122.0), (56.5, -11.7, 115.2),
            (56.5,  -8.7, 128.8), (68.5,  -9.0, 122.0), (56.5,  -8.7, 115.2),
        ]
        b.prism_verts(arrow_v, [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], m_trim, S_EXT, long_axis=0)
        b.block((0.0, -10.4, 122.0), (14.0, 3.6, 14.8), m_iron, S_EXT, bevel_cm=0.22)
        for nz in (118.0, 126.0):
            b.block((0.0, -12.3, nz), (2.0, 1.0, 2.0), m_brass, S_EXT, bevel_cm=0.14)

        b.add_collider((24.0, 0.0, 136.0), (112.0, 48.0, 280.0))
    else:
        _add_oct_limestone_plinth(b, 0.0, 0.0, -14.0, 34.0, 20.0, 15.0, mat="ChiseledFlagstone", seed=399)
        b.beam((0.0, 0.0, 24.0), (-34.0, 14.0, 224.0), 16.0, 16.0, m_post, S_EXT, bevel_cm=1.1)
        b.beam((-28.0, 12.0, 196.0), (52.0, 6.0, 178.0), 10.6, 10.6, m_post, S_EXT, bevel_cm=0.8)
        b.beam((-20.0, 10.0, 150.0), (18.0, 8.0, 188.0), 7.2, 7.2, m_post, S_EXT, bevel_cm=0.55)
        b.torus((18.0, 8.0, 178.0), 2.4, 0.60, m_iron, S_EXT, axis="Y", major_segs=12, minor_segs=6)
        b.torus((18.0, 8.0, 172.5), 2.4, 0.60, m_iron, S_EXT, axis="X", major_segs=12, minor_segs=6)
        _add_sculpted_trout_guild_plaque(b, 28.0, 8.0, 142.0, m_fish, m_trim, m_brass, m_iron, rot_deg=(4.0, 30.0, -8.0))
        b.add_collider((6.0, 8.0, 108.0), (92.0, 46.0, 218.0))

    obj = b.finalize_object(ground_mud_cm=26.0, ao_radius_m=0.45)
    return obj, _to_ue_colliders(b.colliders)


# ==============================================================================
# 4. HANDCRAFTED 3A COVERED VERANDA FISHING GEAR (Replaces Low-Tier Quixel Props!)
# ==============================================================================
def build_veranda_catch_tub_r6() -> tuple[bpy.types.Object, list[dict]]:
    """Coopered 18-stave dark-oak wide live-fish catch tub (Ø68 x H44 cm) w/ riveted forged-iron hoops & rope handles."""
    b = InteriorBuilder("SM_FC_VerandaCatchTub", seed=202612201)
    n_staves = 18
    r_bot, r_top, h = 29.0, 33.5, 44.0
    for i in range(n_staves):
        a = 2.0 * math.pi * i / n_staves
        r_mid = 0.5 * (r_bot + r_top)
        tilt = math.degrees(math.atan2(r_top - r_bot, h))
        stave_w = 2.0 * math.pi * r_mid / n_staves - 0.18
        mx, my = math.cos(a) * r_mid, math.sin(a) * r_mid
        mat_s = "DarkHewnTimber" if (i % 3 == 0) else "WarmPlanedOak"
        b.block((mx, my, h * 0.5), (3.0, stave_w, h), mat_s, S_EXT,
                rot_deg=(0.0, -tilt, math.degrees(a)), bevel_cm=0.35, long_axis=2, jitter_uv=True)
    # Recessed coopered oak bottom deck (Z = 6..9 cm) & damp brine/ice catch bed (Z = 10..24 cm for fresh trout!)
    b.cylinder((0.0, 0.0, 4.0), (0.0, 0.0, 8.5), r_bot - 1.2, r_bot - 1.2, "DarkHewnTimber", S_EXT, segs=18)
    b.cylinder((0.0, 0.0, 8.5), (0.0, 0.0, 22.0), r_bot - 0.8, r_bot + 1.0, "MossyShoreStone", S_EXT, segs=18)
    # Twin heavy forged-iron cooperage hoops + rivets
    for hz, hr in ((11.0, 30.4), (35.5, 33.4)):
        b.torus((0.0, 0.0, hz), hr, 1.35, "ForgedIron", S_EXT, axis="Z", major_segs=28, minor_segs=6)
        for rk in range(6):
            ra = 2.0 * math.pi * rk / 6.0
            b.block((math.cos(ra) * (hr + 1.2), math.sin(ra) * (hr + 1.2), hz), (1.4, 1.4, 1.6), "ForgedIron", S_EXT, bevel_cm=0.14)
    # Forged-iron side ear brackets + braided hemp lift handles (at ±X)
    for sx in (-1.0, 1.0):
        b.block((sx * 34.4, 0.0, 36.0), (2.2, 6.5, 8.5), "ForgedIron", S_EXT, bevel_cm=0.22)
        b.torus((sx * 36.6, 0.0, 35.0), 4.8, 1.05, "BraidedHempRope", S_EXT, axis="X", major_segs=14, minor_segs=6)
    b.add_collider((0.0, 0.0, 22.0), (70.0, 70.0, 44.0))
    return b.finalize_object(ground_mud_cm=0.0, ao_radius_m=0.35), _to_ue_colliders(b.colliders)


def build_veranda_bait_bucket_r6() -> tuple[bpy.types.Object, list[dict]]:
    """Coopered 14-stave oiled-walnut bait bucket (Ø34 x H35 cm) w/ iron hoops & arched forged bail handle."""
    b = InteriorBuilder("SM_FC_VerandaBaitBucket", seed=202612202)
    n_staves = 14
    r_bot, r_top, h = 13.8, 16.8, 35.0
    for i in range(n_staves):
        a = 2.0 * math.pi * i / n_staves
        r_mid = 0.5 * (r_bot + r_top)
        tilt = math.degrees(math.atan2(r_top - r_bot, h))
        sw = 2.0 * math.pi * r_mid / n_staves - 0.14
        b.block((math.cos(a) * r_mid, math.sin(a) * r_mid, h * 0.5), (2.2, sw, h),
                "WarmPlanedOak" if (i % 2 == 0) else "DarkHewnTimber", S_EXT,
                rot_deg=(0.0, -tilt, math.degrees(a)), bevel_cm=0.26, long_axis=2, jitter_uv=True)
    b.cylinder((0.0, 0.0, 2.5), (0.0, 0.0, 6.5), r_bot - 0.8, r_bot - 0.8, "DarkHewnTimber", S_EXT, segs=14)
    for hz, hr in ((8.5, 14.8), (28.5, 16.9)):
        b.torus((0.0, 0.0, hz), hr, 1.05, "ForgedIron", S_EXT, axis="Z", major_segs=22, minor_segs=6)
    # Forged-iron rim ears + arched swinging bail resting slightly forward + turned oak hand grip
    for sx in (-1.0, 1.0):
        b.block((sx * 17.2, 0.0, 35.5), (2.0, 3.8, 6.5), "ForgedIron", S_EXT, bevel_cm=0.18)
    bail_pts = [(17.4 * math.cos(math.pi * k / 16.0), 4.0 * math.sin(math.pi * k / 16.0), 36.0 + 16.5 * math.sin(math.pi * k / 16.0)) for k in range(17)]
    b.tube_path(bail_pts, 0.65, "ForgedIron", S_EXT, segs=7, cyclic=False)
    b.cylinder((-5.0, 4.0, 52.5), (5.0, 4.0, 52.5), 1.45, 1.45, "WarmPlanedOak", S_EXT, segs=10)
    b.add_collider((0.0, 0.0, 18.0), (35.0, 35.0, 36.0))
    return b.finalize_object(ground_mud_cm=0.0, ao_radius_m=0.30), _to_ue_colliders(b.colliders)


def build_veranda_wicker_creel_r6() -> tuple[bpy.types.Object, list[dict]]:
    """Sculpted Normandy angler's woven willow wicker fishing creel (44 x 24 x 30 cm) w/ leather strap & brass buckle."""
    b = InteriorBuilder("SM_FC_VerandaWickerCreel", seed=202612203)
    # Curved elliptical creel body built from woven horizontal willow ribs & vertical warp ribs
    n_seg = 20
    rx_b, ry_b, rx_t, ry_t, h = 21.0, 11.5, 18.5, 10.0, 28.0
    # Solid inner wicker core shell (watertight!)
    verts = []
    for rz, rx, ry in ((0.0, rx_b, ry_b), (7.0, rx_b * 1.03, ry_b * 1.03), (18.0, rx_t * 1.02, ry_t * 1.02), (h, rx_t, ry_t)):
        for k in range(n_seg):
            a = 2.0 * math.pi * k / n_seg
            verts.append((math.cos(a) * rx, math.sin(a) * ry, rz))
    faces = []
    for j in range(3):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            faces.append((j * n_seg + k, j * n_seg + kn, (j + 1) * n_seg + kn, (j + 1) * n_seg + k))
    c0, c1 = len(verts), len(verts) + 1
    verts.extend([(0.0, 0.0, 0.0), (0.0, 0.0, h)])
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        faces.append((c0, kn, k))
        faces.append((c1, 3 * n_seg + k, 3 * n_seg + kn))
    b.prism_verts(verts, faces, "BraidedHempRope", S_EXT, long_axis=0)
    # Raised woven horizontal willow torus hoops for unmistakable macro basket silhouette
    for rz in (2.5, 7.5, 12.5, 17.5, 22.5, 27.5):
        t = rz / h
        rx = rx_b * (1.0 - t) + rx_t * t + 0.35
        ry = ry_b * (1.0 - t) + ry_t * t + 0.35
        pts = [(math.cos(2.0 * math.pi * k / 24.0) * rx, math.sin(2.0 * math.pi * k / 24.0) * ry, rz) for k in range(24)]
        b.tube_path(pts, 0.92, "BraidedHempRope", S_EXT, segs=6, cyclic=True)
    # Hinged dark-walnut & wicker lid (lifted +0.3cm clear of wicker top cap -> 0.0 cm2 Z-fight!)
    b.block((0.0, 0.0, h + 1.7), (37.5, 20.5, 2.8), "WarmPlanedOak", S_EXT, bevel_cm=0.75, long_axis=0)
    b.block((0.0, 0.0, h + 3.25), (12.0, 5.2, 0.8), "DarkHewnTimber", S_EXT, bevel_cm=0.25)
    for lx in (-9.5, 9.5):
        b.block((lx, 0.0, h + 1.9), (3.2, 22.2, 3.4), "DarkHewnTimber", S_EXT, bevel_cm=0.28)
        b.block((lx, -10.8, h - 3.3), (3.2, 1.4, 9.5), "DarkHewnTimber", S_EXT, bevel_cm=0.20)
        b.block((lx, -11.6, h - 5.3), (4.0, 1.1, 3.8), "AntiqueBrass", S_EXT, bevel_cm=0.16)
    # Arched draped leather shoulder strap resting over side
    strap_pts = [(-21.5, 0.0, 22.0), (-26.5, -5.0, 12.0), (-23.0, -12.0, 2.2), (0.0, -16.5, 1.8), (22.0, -11.0, 2.2), (25.5, -4.0, 13.0), (21.5, 0.0, 22.0)]
    b.tube_path(strap_pts, 1.15, "DarkHewnTimber", S_EXT, segs=6, cyclic=False)
    b.add_collider((0.0, 0.0, 15.0), (46.0, 26.0, 31.0))
    return b.finalize_object(ground_mud_cm=0.0, ao_radius_m=0.28), _to_ue_colliders(b.colliders)


def build_veranda_mooring_rope_r6() -> tuple[bpy.types.Object, list[dict]]:
    """Sculpted 5-tier 3-strand braided hemp lakeside mooring rope coil (Ø56 x H20 cm) w/ spliced eye loop."""
    b = InteriorBuilder("SM_FC_VerandaMooringRope", seed=202612204)
    # Spiral multi-layer heavy mooring rope coil
    for layer in range(4):
        z_l = 2.6 + layer * 4.2
        for ring in range(2):
            r_l = 16.5 + ring * 5.2 - layer * 0.65
            n_pt = 28
            pts = [
                (math.cos(2.0 * math.pi * k / n_pt) * r_l + 0.6 * math.sin(k * 1.7 + layer),
                 math.sin(2.0 * math.pi * k / n_pt) * r_l + 0.6 * math.cos(k * 1.3 + ring),
                 z_l + 0.45 * math.sin(k * 2.0 + layer))
                for k in range(n_pt)
            ]
            b.tube_path(pts, 2.35, "BraidedHempRope", S_EXT, segs=8, cyclic=True)
    # Trailing spliced mooring eye-loop draping gracefully across top & down onto deck!
    tail_pts = [(14.0, 4.0, 16.0), (22.0, 10.0, 12.0), (28.0, 16.0, 4.0), (34.0, 20.0, 2.5), (38.0, 14.0, 2.5), (32.0, 7.0, 2.5), (25.0, 11.0, 3.2)]
    b.tube_path(tail_pts, 2.25, "BraidedHempRope", S_EXT, segs=8, cyclic=False)
    b.add_collider((0.0, 0.0, 10.0), (58.0, 58.0, 20.0))
    return b.finalize_object(ground_mud_cm=0.0, ao_radius_m=0.25), _to_ue_colliders(b.colliders)


# ==============================================================================
# PER-SET 4K UV PACK, OPTIX BAKE & EXPORT ENGINE
# ==============================================================================
def pack_and_bake_single_or_group(prop_specs: list[tuple[str, bpy.types.Object, list[dict]]],
                                  out_set_name: str, ground_ao: bool = True) -> tuple[dict, dict]:
    """Pack a dedicated 4K atlas for 1 hero prop (or veranda gear trio), OptiX-bake 4K, and export FBXs."""
    for pname, pob, _ in prop_specs:
        aud = audit_mesh_object(pob)
        ngons = sum(1 for p in pob.data.polygons if len(p.vertices) > 4)
        print(
            f"[R6-PRE] {pname:28s} | tris={aud['triangles']:6d} | open={aud['open_edges']} "
            f"| non_man={aud['non_manifold']} | ngons={ngons} | diff={aud['diff_mat_zfight_cm2']}cm2",
            flush=True,
        )
        assert aud["open_edges"] == 0 and aud["non_manifold"] == 0 and ngons == 0, f"Defect in {pname}: {aud} ngons={ngons}"

    # Merge into temp master mesh with per-module X spacing (zero cross-shadowing!)
    master_bm = bmesh.new()
    uv_src = master_bm.loops.layers.uv.new("UV_SourceTile")
    set_l = master_bm.faces.layers.int.new("fc_uv_set")
    mod_l = master_bm.faces.layers.int.new("fc_module_id")
    col_l = master_bm.loops.layers.color.new("Col")

    mat_list: list[bpy.types.Material] = []
    mat_idx_map: dict[str, int] = {}
    offsets_x = [(i - 0.5 * (len(prop_specs) - 1)) * 2.6 for i in range(len(prop_specs))]

    for mid, (mname, ob, _) in enumerate(prop_specs):
        off_x = offsets_x[mid]
        me = ob.data
        local_map = {}
        for i, m in enumerate(me.materials):
            mkey = m.name.split(".")[0] if m else "None"
            if mkey not in mat_idx_map:
                mat_idx_map[mkey] = len(mat_list)
                mat_list.append(m)
            local_map[i] = mat_idx_map[mkey]

        tbm = bmesh.new()
        tbm.from_mesh(me)
        t_uv = tbm.loops.layers.uv.get("UV_SourceTile")
        t_set = tbm.faces.layers.int.get("fc_uv_set")
        t_col = tbm.loops.layers.color.get("Col")
        vmap = {v: master_bm.verts.new(Vector((v.co.x + off_x, v.co.y, v.co.z))) for v in tbm.verts}
        for f in tbm.faces:
            try:
                nf = master_bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            nf.smooth = f.smooth
            nf.material_index = local_map.get(f.material_index, 0)
            nf[set_l] = int(f[t_set]) if t_set else 0
            nf[mod_l] = mid
            for ol, nl in zip(f.loops, nf.loops):
                if t_uv:
                    nl[uv_src].uv = ol[t_uv].uv
                if t_col:
                    nl[col_l] = ol[t_col]
        tbm.free()

    for _, ob, _ in prop_specs:
        bpy.data.objects.remove(ob, do_unlink=True)

    master_me = bpy.data.meshes.new(f"Combined_{out_set_name}")
    for m in mat_list:
        master_me.materials.append(m)
    master_bm.to_mesh(master_me)
    master_bm.free()
    master_me.update()

    master_obj = bpy.data.objects.new(f"Combined_{out_set_name}", master_me)
    bpy.context.collection.objects.link(master_obj)

    # Tight rectilinear CARDINALxCONCAVE 4K UV packing
    bm = bmesh.new()
    bm.from_mesh(master_me)
    u_src = bm.loops.layers.uv["UV_SourceTile"]
    u_pack = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    total_area_m2 = 0.0
    for f in bm.faces:
        total_area_m2 += f.calc_area()
        for l in f.loops:
            l[u_pack].uv = l[u_src].uv.copy()
    bm.to_mesh(master_me)
    bm.free()
    master_me.update()

    master_me.uv_layers.active = master_me.uv_layers["UVMap"]
    master_me.uv_layers["UVMap"].active_render = True
    bpy.ops.object.select_all(action="DESELECT")
    master_obj.select_set(True)
    bpy.context.view_layer.objects.active = master_obj
    bpy.context.scene.tool_settings.use_uv_select_sync = False

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="CARDINAL", scale=True,
                            margin_method="FRACTION", margin=0.0008, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")

    uv_area = 0.0
    bm_m = bmesh.new()
    bm_m.from_mesh(master_me)
    uv_ml = bm_m.loops.layers.uv["UVMap"]
    for f in bm_m.faces:
        uvs = [l[uv_ml].uv for l in f.loops]
        for k in range(1, len(uvs) - 1):
            a, bv, c = uvs[0], uvs[k], uvs[k + 1]
            uv_area += 0.5 * abs((bv.x - a.x) * (c.y - a.y) - (c.x - a.x) * (bv.y - a.y))
    bm_m.free()
    td = math.sqrt((uv_area * 4096.0 * 4096.0) / max(total_area_m2 * 10000.0, 1e-6))
    uv_stat = {
        "set_name": out_set_name,
        "face_count": len(master_me.polygons),
        "surface_area_m2": round(total_area_m2, 2),
        "uv_utilization_pct": round(uv_area * 100.0, 2),
        "texel_density_px_per_cm": round(td, 2),
    }
    print(f"[R6-UV] {out_set_name:32s} | faces={len(master_me.polygons):5d} | area={total_area_m2:5.2f}m2 | util={uv_area*100:5.1f}% | TD={td:5.2f} px/cm @4K", flush=True)

    # Optional ground plane for crisp ground-contact AO on bases/plinths
    g_obj = None
    if ground_ao:
        g_bm = bmesh.new()
        bmesh.ops.create_grid(g_bm, x_segments=1, y_segments=1, size=20.0)
        g_me = bpy.data.meshes.new("GroundCatcher")
        g_bm.to_mesh(g_me)
        g_bm.free()
        g_obj = bpy.data.objects.new("GroundCatcher", g_me)
        g_obj.location = (0.0, 0.0, -0.005)
        bpy.context.collection.objects.link(g_obj)

    old_tex, old_sets = fc_uv.TEX4K_DIR, list(fc_uv.TEXTURE_SETS)
    fc_uv.TEX4K_DIR = R6_TEX4K_DIR
    fc_uv.TEXTURE_SETS = [out_set_name]
    try:
        fc_uv.bake_texture_set_4k(master_obj, 0, res=4096, ao_samples=16, out_set_name=out_set_name)
    finally:
        fc_uv.TEX4K_DIR, fc_uv.TEXTURE_SETS = old_tex, old_sets
    if g_obj:
        bpy.data.objects.remove(g_obj, do_unlink=True)

    # Split back out cleanly & export FBX with pure single-slot 4K PBR material!
    R6_BLEND_DIR.mkdir(parents=True, exist_ok=True)
    R6_FBX_DIR.mkdir(parents=True, exist_ok=True)
    mat_name = f"MI_FC_{out_set_name}_4K"
    pure_mat = _make_pure_4k_mat(mat_name, out_set_name)

    bm_m = bmesh.new()
    bm_m.from_mesh(master_obj.data)
    bm_m.faces.ensure_lookup_table()
    mod_l = bm_m.faces.layers.int["fc_module_id"]
    uv_pack = bm_m.loops.layers.uv["UVMap"]

    exported = {}
    for mid, (mname, _, cols_ue) in enumerate(prop_specs):
        off_x = offsets_x[mid]
        bm_sub = bmesh.new()
        uv_out = bm_sub.loops.layers.uv.new("UVMap")
        vmap = {}
        for f in bm_m.faces:
            if int(f[mod_l]) != mid:
                continue
            fvs = []
            for v in f.verts:
                if v not in vmap:
                    vmap[v] = bm_sub.verts.new(Vector((v.co.x - off_x, v.co.y, v.co.z)))
                fvs.append(vmap[v])
            try:
                nf = bm_sub.faces.new(fvs)
            except ValueError:
                continue
            nf.smooth = f.smooth
            nf.material_index = 0
            for ol, nl in zip(f.loops, nf.loops):
                nl[uv_out].uv = ol[uv_pack].uv.copy()
        bmesh.ops.triangulate(bm_sub, faces=bm_sub.faces[:])
        sub_me = bpy.data.meshes.new(mname)
        sub_me.materials.append(pure_mat)
        bm_sub.to_mesh(sub_me)
        bm_sub.free()
        sub_me.update()

        sub_obj = bpy.data.objects.new(mname, sub_me)
        bpy.context.collection.objects.link(sub_obj)
        fbx_out = R6_FBX_DIR / f"{mname}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        sub_obj.select_set(True)
        bpy.context.view_layer.objects.active = sub_obj
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_out),
            use_selection=True,
            apply_scale_options="FBX_SCALE_UNITS",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_tspace=True,
            add_leaf_bones=False,
        )
        exported[mname] = {
            "opaque_fbx": str(fbx_out),
            "opaque_materials": [mat_name],
            "triangles": len(sub_me.polygons),
            "bounds_ue_cm": ue_bounds_cm(sub_me),
            "colliders_ue": cols_ue,
            "uv_set": out_set_name,
        }
        print(f"[R6-FBX] Exported {mname:28s} | tris={len(sub_me.polygons):6d} | mat={mat_name}", flush=True)

    bm_m.free()
    bpy.data.objects.remove(master_obj, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(R6_BLEND_DIR / f"{out_set_name}_Pure4KPBR.blend"))
    return exported, uv_stat


def _make_pure_4k_mat(mat_name: str, set_name: str) -> bpy.types.Material:
    if mat_name in bpy.data.materials:
        return bpy.data.materials[mat_name]
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    sdir = R6_TEX4K_DIR / set_name
    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = load_image_cached(sdir / f"T_FC_{set_name}_BC.png", "sRGB")
    t_ao = nt.nodes.new("ShaderNodeTexImage"); t_ao.image = load_image_cached(sdir / f"T_FC_{set_name}_AO.png", "Non-Color")
    t_r  = nt.nodes.new("ShaderNodeTexImage"); t_r.image  = load_image_cached(sdir / f"T_FC_{set_name}_R.png",  "Non-Color")
    t_m  = nt.nodes.new("ShaderNodeTexImage"); t_m.image  = load_image_cached(sdir / f"T_FC_{set_name}_M.png",  "Non-Color")
    t_n  = nt.nodes.new("ShaderNodeTexImage"); t_n.image  = load_image_cached(sdir / f"T_FC_{set_name}_N_GL.png", "Non-Color")
    for tn in (t_bc, t_ao, t_r, t_m, t_n):
        nt.links.new(uv.outputs["UV"], tn.inputs["Vector"])
    mix_ao = nt.nodes.new("ShaderNodeMix"); mix_ao.data_type = "RGBA"; mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.42
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(t_ao.outputs["Color"], mix_ao.inputs["B"])
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.uv_map = "UVMap"; nmap.inputs["Strength"].default_value = 1.15
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_m.outputs["Color"], bsdf.inputs["Metallic"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _make_fish_pbr_mat(mat_name: str, bc_path: Path, n_gl_path: Path, orm_path: Path) -> bpy.types.Material:
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = load_image_cached(bc_path, "sRGB")
    t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = load_image_cached(orm_path, "Non-Color")
    t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = load_image_cached(n_gl_path, "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    mix_ao = nt.nodes.new("ShaderNodeMix"); mix_ao.data_type = "RGBA"; mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.35
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.1
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def render_r6_cycles_qa(hooks_ue: list[dict]):
    """Render 4-Panel Forest-Lighted Cycles AgX QA Showcase (including Loaded M4 Rack w/ 7 Dried Fish + Doors + Veranda Gear!)."""
    R6_TILES_DIR.mkdir(parents=True, exist_ok=True)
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

    # Warm Normandy forest-edge lighting & rich mossy forest earth ground (NO bleached white void!)
    world = bpy.data.worlds.new("R6ForestStage")
    sc.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs["Strength"].default_value = 0.55
    wsky = wnt.nodes.new("ShaderNodeTexSky")
    wsky.sky_type = "MULTIPLE_SCATTERING"
    wsky.sun_elevation = math.radians(24.0)
    wsky.sun_rotation = math.radians(135.0)
    wsky.air_density = 1.4
    wnt.links.new(wsky.outputs["Color"], wbg.inputs["Color"])
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # Damp dark forest earth ground plane
    g_bm = bmesh.new()
    bmesh.ops.create_grid(g_bm, x_segments=1, y_segments=1, size=45.0)
    g_me = bpy.data.meshes.new("ForestGround")
    g_bm.to_mesh(g_me)
    g_bm.free()
    g_mat = bpy.data.materials.new("DarkWetSoil")
    g_mat.use_nodes = True
    g_bsdf = g_mat.node_tree.nodes["Principled BSDF"]
    g_bsdf.inputs["Base Color"].default_value = (0.075, 0.068, 0.052, 1.0)
    g_bsdf.inputs["Roughness"].default_value = 0.58
    g_me.materials.append(g_mat)
    g_obj = bpy.data.objects.new("ForestGround", g_me)
    bpy.context.collection.objects.link(g_obj)

    def _append_obj(blend_p: Path, obj_name: str, loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), scale=(1.0, 1.0, 1.0)):
        with bpy.data.libraries.load(str(blend_p), link=False) as (df, dt):
            dt.objects = [obj_name]
        ob = dt.objects[0]
        bpy.context.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = [math.radians(a) for a in rot]
        ob.scale = scale
        return ob

    # Place hero trio cleanly spaced on ground
    _append_obj(R6_BLEND_DIR / "ExtSet01_FishDryingRack_Pure4KPBR.blend", "SM_FC_FishDryingRack", (0.0, 0.0, 0.0))
    _append_obj(R6_BLEND_DIR / "ExtSet02_DryingNetFrame_Pure4KPBR.blend", "SM_FC_DryingNetFrame", (4.8, 0.0, 0.0))
    _append_obj(R6_BLEND_DIR / "ExtSet03_FishSignpost_Pure4KPBR.blend", "SM_FC_Signpost", (9.6, 0.0, 0.0))

    # Hang 7 Dehydrated Salted River Trout on M4 Rack Hooks 1..7 with real 4K Dried PBR!
    fish_blend = R6_ROOT / "FishProps" / "FC_FishStaticProps_R6.blend"
    mat_dried = _make_fish_pbr_mat(
        "RenderDriedFish",
        R6_ROOT / "FishProps/Textures4K/T_FC_RiverTrout_Dried_BC.png",
        R6_ROOT / "FishProps/Textures4K/T_FC_RiverTrout_Dried_N_GL.png",
        R6_ROOT / "FishProps/Textures4K/T_FC_RiverTrout_Dried_ORM.png",
    )
    mat_rope = bpy.data.materials.new("RenderRope")
    mat_rope.use_nodes = True
    mat_rope.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.34, 0.28, 0.19, 1.0)
    mat_rope.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.90

    fish_scales = [0.96, 1.04, 0.88, 1.00, 0.92, 0.84, 0.82]
    fish_yaws   = [14.0, -22.0, 8.0, -16.0, 26.0, -12.0, 18.0]
    for idx_f, hk in enumerate(hooks_ue):
        if not hk.get("has_fish", False):
            continue
        hx_ue, hy_ue, hz_ue = hk["local_ue_cm"]
        f_ob = _append_obj(fish_blend, "SM_FC_DriedHangingFish",
                           loc=(hx_ue * 0.01, -hy_ue * 0.01, hz_ue * 0.01),
                           rot=(0.0, 0.0, fish_yaws[idx_f]),
                           scale=(fish_scales[idx_f],) * 3)
        f_ob.data.materials[0] = mat_dried
        if len(f_ob.data.materials) > 1:
            f_ob.data.materials[1] = mat_rope

    # Place Hero Normandy Double Doors + Veranda 3A Fishing Gear + Fresh Trout at X = 15.0 m!
    door_blend = R6_ROOT / "Doors" / "FC_Doors_R6.blend"
    m_d_oak = fc_uv.build_source_pbr_material("DoorRenderOak", "DarkHewnTimber")
    m_d_wal = fc_uv.build_source_pbr_material("DoorRenderWalnut", "WarmPlanedOak")
    m_d_irn = fc_uv.build_source_pbr_material("DoorRenderIron", "ForgedIron")
    m_d_brs = fc_uv.build_source_pbr_material("DoorRenderBrass", "AntiqueBrass")
    m_d_gls = bpy.data.materials.new("RenderGlass")
    m_d_gls.use_nodes = True
    gb = m_d_gls.node_tree.nodes["Principled BSDF"]
    gb.inputs["Base Color"].default_value = (0.58, 0.68, 0.72, 1.0)
    gb.inputs["Roughness"].default_value = 0.12
    gb.inputs["Transmission Weight"].default_value = 0.82
    door_mat_lut = {"HewnOak": m_d_oak, "CabinetWalnut": m_d_wal, "ForgedIron": m_d_irn, "AntiqueBrass": m_d_brs, "WindowGlass": m_d_gls}

    for side, dy in (("L", -0.758), ("R", 0.758)):
        dob = _append_obj(door_blend, f"SM_FC_DoorLeaf_{side}", loc=(15.0, dy, 0.0), rot=(0.0, 0.0, 90.0))
        # Note: in Blender door _L extends along -Y (UE +Y), rotated 90 deg puts door facing -Y nicely!
        dob.location = (15.0 + dy, 0.0, 0.0)
        for i, m in enumerate(dob.data.materials):
            if m and m.name.split(".")[0] in door_mat_lut:
                dob.data.materials[i] = door_mat_lut[m.name.split(".")[0]]

    # Veranda 3A Gear arranged in front-right of Doors (X ~ 16.4 m)
    vb = R6_BLEND_DIR / "ExtSet04_VerandaFishingGear_Pure4KPBR.blend"
    _append_obj(vb, "SM_FC_VerandaCatchTub",    (16.35, -0.55, 0.0), (0.0, 0.0, 18.0))
    _append_obj(vb, "SM_FC_VerandaBaitBucket",  (17.00, -0.45, 0.0), (0.0, 0.0, -24.0))
    _append_obj(vb, "SM_FC_VerandaWickerCreel", (16.95, -0.98, 0.0), (0.0, 0.0, 32.0))
    _append_obj(vb, "SM_FC_VerandaMooringRope", (16.20, -1.25, 0.0), (0.0, 0.0, 12.0))

    # 2 glistening fresh trout nestled inside Catch Tub!
    r5_tex = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R5_M4Fish_RigAnim_20261218/Textures4K")
    mat_fresh = _make_fish_pbr_mat(
        "RenderFreshFish",
        r5_tex / "T_FC_RiverTrout_BC.png",
        r5_tex / "T_FC_RiverTrout_N_GL.png",
        r5_tex / "T_FC_RiverTrout_ORM.png",
    )
    for loc_f, yaw_f in (((16.30, -0.52, 0.225), 25.0), ((16.40, -0.60, 0.235), -145.0)):
        fr = _append_obj(fish_blend, "SM_FC_FreshTrout_Static", loc_f, (0.0, 0.0, yaw_f), (0.92, 0.92, 0.92))
        fr.data.materials[0] = mat_fresh

    # Shoot all 4 hero QA panels!
    _shoot((-1.45, -2.55, 1.48), (0.05, -0.05, 1.18), 38.0, R6_TILES_DIR / "01_R6_M4_Rack_LoadedFish.png")
    _shoot(( 3.35, -2.95, 1.38), (4.80,  0.00, 1.18), 36.0, R6_TILES_DIR / "02_R6_M7_NetFrame.png")
    _shoot(( 8.45, -2.45, 1.75), (9.88,  0.00, 1.56), 40.0, R6_TILES_DIR / "03_R6_M7_Signpost.png")
    _shoot((14.90, -3.55, 1.32), (15.68, -0.25, 1.05), 35.0, R6_TILES_DIR / "04_R6_Doors_And_VerandaGear.png")
    print("[R6-CYCLES] Rendered 4 hero Cycles AgX QA tiles!", flush=True)


def main():
    R6_BLEND_DIR.mkdir(parents=True, exist_ok=True)
    R6_FBX_DIR.mkdir(parents=True, exist_ok=True)
    R6_TEX4K_DIR.mkdir(parents=True, exist_ok=True)
    R6_REV_DIR.mkdir(parents=True, exist_ok=True)

    all_meshes = {}
    uv_stats = {}
    hooks_ue = []

    # --rebake-restored re-bakes ONLY Restored ExtSet01..03 with deeper dark-oiled oak tint (keeps Wild & Set04!)
    fast_finish = "--fast-finish" in sys.argv
    rebake_restored = "--rebake-restored" in sys.argv
    for wild, sname in ((False, "ExtSet01_FishDryingRack"), (True, "Wild_ExtSet01_FishDryingRack")):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        ob, cols, hooks = build_fish_drying_rack_r6(wild=wild)
        if not wild:
            hooks_ue = hooks
        skip_it = (fast_finish or (rebake_restored and wild))
        if skip_it and (R6_FBX_DIR / f"{ob.name}.fbx").is_file() and (R6_TEX4K_DIR / sname / f"T_FC_{sname}_BC.png").is_file():
            all_meshes[ob.name] = {
                "opaque_fbx": str(R6_FBX_DIR / f"{ob.name}.fbx"),
                "opaque_materials": [f"MI_FC_{sname}_4K"],
                "triangles": sum(len(p.vertices) - 2 for p in ob.data.polygons),
                "bounds_ue_cm": ue_bounds_cm(ob.data),
                "colliders_ue": cols,
                "uv_set": sname,
            }
            continue
        ex, uv = pack_and_bake_single_or_group([(ob.name, ob, cols)], sname, ground_ao=True)
        all_meshes.update(ex); uv_stats[sname] = uv

    # 2. Dedicated 4K M7 Drying Net Frame (Restored + Wild)
    for wild, sname in ((False, "ExtSet02_DryingNetFrame"), (True, "Wild_ExtSet02_DryingNetFrame")):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        ob, cols = build_drying_net_frame_r6(wild=wild)
        skip_it = (fast_finish or (rebake_restored and wild))
        if skip_it and (R6_FBX_DIR / f"{ob.name}.fbx").is_file() and (R6_TEX4K_DIR / sname / f"T_FC_{sname}_BC.png").is_file():
            all_meshes[ob.name] = {
                "opaque_fbx": str(R6_FBX_DIR / f"{ob.name}.fbx"),
                "opaque_materials": [f"MI_FC_{sname}_4K"],
                "triangles": sum(len(p.vertices) - 2 for p in ob.data.polygons),
                "bounds_ue_cm": ue_bounds_cm(ob.data),
                "colliders_ue": cols,
                "uv_set": sname,
            }
            continue
        ex, uv = pack_and_bake_single_or_group([(ob.name, ob, cols)], sname, ground_ao=True)
        all_meshes.update(ex); uv_stats[sname] = uv

    # 3. Dedicated 4K M7 Carved-Fish Signpost (Restored + Wild)
    for wild, sname in ((False, "ExtSet03_FishSignpost"), (True, "Wild_ExtSet03_FishSignpost")):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        ob, cols = build_signpost_r6(wild=wild)
        skip_it = (fast_finish or (rebake_restored and wild))
        if skip_it and (R6_FBX_DIR / f"{ob.name}.fbx").is_file() and (R6_TEX4K_DIR / sname / f"T_FC_{sname}_BC.png").is_file():
            all_meshes[ob.name] = {
                "opaque_fbx": str(R6_FBX_DIR / f"{ob.name}.fbx"),
                "opaque_materials": [f"MI_FC_{sname}_4K"],
                "triangles": sum(len(p.vertices) - 2 for p in ob.data.polygons),
                "bounds_ue_cm": ue_bounds_cm(ob.data),
                "colliders_ue": cols,
                "uv_set": sname,
            }
            continue
        ex, uv = pack_and_bake_single_or_group([(ob.name, ob, cols)], sname, ground_ao=True)
        all_meshes.update(ex); uv_stats[sname] = uv

    # 4. Dedicated 4K Veranda Handcrafted Fishing Gear
    bpy.ops.wm.read_factory_settings(use_empty=True)
    v_specs = [
        ("SM_FC_VerandaCatchTub",    *build_veranda_catch_tub_r6()),
        ("SM_FC_VerandaBaitBucket",  *build_veranda_bait_bucket_r6()),
        ("SM_FC_VerandaWickerCreel", *build_veranda_wicker_creel_r6()),
        ("SM_FC_VerandaMooringRope", *build_veranda_mooring_rope_r6()),
    ]
    if (fast_finish or rebake_restored) and all((R6_FBX_DIR / f"{nm}.fbx").is_file() for nm, _, _ in v_specs) and (R6_TEX4K_DIR / "ExtSet04_VerandaFishingGear" / "T_FC_ExtSet04_VerandaFishingGear_BC.png").is_file():
        for nm, ob, cols in v_specs:
            all_meshes[nm] = {
                "opaque_fbx": str(R6_FBX_DIR / f"{nm}.fbx"),
                "opaque_materials": ["MI_FC_ExtSet04_VerandaFishingGear_4K"],
                "triangles": sum(len(p.vertices) - 2 for p in ob.data.polygons),
                "bounds_ue_cm": ue_bounds_cm(ob.data),
                "colliders_ue": cols,
                "uv_set": "ExtSet04_VerandaFishingGear",
            }
    else:
        ex_v, uv_v = pack_and_bake_single_or_group(v_specs, "ExtSet04_VerandaFishingGear", ground_ao=True)
        all_meshes.update(ex_v); uv_stats["ExtSet04_VerandaFishingGear"] = uv_v

    # 5. Render 4-Panel Cycles AgX Showcase!
    render_r6_cycles_qa(hooks_ue)

    manifest = {
        "revision": "FishingCabin-R6-YardAndVeranda-4KPBR",
        "texture_sets": ALL_SETS,
        "uv_stats": uv_stats,
        "fish_hook_anchors_ue_cm": hooks_ue,
        "meshes": all_meshes,
    }
    mpath = R6_ROOT / "r6_yard_veranda_manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"R6_YARD_VERANDA_OK sets={len(ALL_SETS)} meshes={len(all_meshes)} manifest={mpath}", flush=True)


if __name__ == "__main__":
    main()
