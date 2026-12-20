"""Blender 5.1 Museum-Grade Scene, Fishing Rod (1x4 Equipment), Landing Net, Fireplace Masonry
& M4 Hook/Hemp-Rope Refinement Pipeline (`FishingCabin-R69`):

  1. Fireplace Masonry Fix (`SM_FC_FishingCabin` & `_Wild`, selective Set 1 `Set02_Cabin_ChimneyAndHearth` re-bake):
     - Full-depth interlocking dressed ashlar cheek piers (0 exposed dark MortarCore sides/slits)
     - 7-piece radial wedge-cut trapezoidal voussoir segmental arch + proud sculpted keystone + angled springers
       sitting flush beneath the oak mantel beam over warm limestone spandrel backing!
  2. Standalone 3A Split-Bamboo Fishing Rod (`SM_FC_BambooFishingRod` — 1x4 Equipment Asset + 3 LODs + 4K PBR + 256x1024 RGBA Icon!):
     - 3-piece tapered hexagonal flamed split-cane bamboo blank w/ bamboo nodes
     - Contoured natural cork swell-grip, dark walnut reel seat, twin knurled brass hood rings & engraved butt cap
     - Museum-grade spoked antique-brass centerpin reel (curved foot, 4-pillar ventilated cage, 6-spoke perforated drum,
       twin ivory crank knobs, rear drag clicker, wound dark braided linen line)
     - 2 knurled brass section ferrules + scarlet/gold silk whippings + 8 twin-footed arched steel/agate line guides!
  3. Upgraded Indoor Rod Rack & Real 3D Open-Mesh Knotted Landing Net (`SM_FC_Int_RodAndGearRack` & `_Wild`):
     - Replaces solid opaque cone ("hat") net with true 28-strand 3D open-mesh knotted braided hemp net bag
       draping naturally downward under gravity from a steam-bent walnut teardrop hoop + laminated throat yoke!
     - Upgrades all 3 rack rods to exact museum-grade split-bamboo rods; dedicated 4K atlas `IntSet05_RodRackAndNet[_Wild]`!
  4. Upgraded M4 Fish Drying Rack (`SM_FC_FishDryingRack`, `ExtSet01_FishDryingRack` 4K) & `SM_FC_DriedHangingFish`:
     - Replaces thin wire hooks with 3-part forged blacksmith hardware (riveted pole saddle-clamp band + forged swivel ring
       + heavy tapered forged-iron S-hook w/ curled scroll tip) + organic 3-loop draped spare hemp coil on Hook #8!
     - Rebuilds dried fish tail hitch with sculpted 3-strand twisted braided rope (4-turn clove-hitch + tucked fisherman's knot
       + smooth hanging eye loop pivoting at exact (0,0,0) = S-hook cradle for real-time C++ wind/rain/player physics!)
       using approved weathered `T_StableRope_*` hemp fiber material (`MI_FC_HempRope_Weathered`)!
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

R69_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R69_SceneRodHookPolish_20261218")
R69_BLEND = R69_ROOT / "Blender"
R69_FBX = R69_ROOT / "FBX"
R69_ROD = R69_ROOT / "FishingRod"
R69_TEX4K = R69_ROOT / "Textures4K"
R69_REV = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R69_SceneRodHookPolish_20261218")
R69_TILES = R69_REV / "Tiles"
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")
PROD_ICON_DST = Path("D:/FPS3D/FPSGAME/Content/ColdSteelData/ProductionTools/fishing_rod.png")

R5_FISH_BLEND = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R5_M4Fish_RigAnim_20261218/Blender/SK_FC_RiverTrout_RigAnim_Master.blend")
R2_TEX4K = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R2_4KPBR_20261217/Textures4K")

R69_SETS = [
    "FishingRod_Bamboo",
    "IntSet05_RodRackAndNet",
    "Wild_IntSet05_RodRackAndNet",
    "ExtSet01_FishDryingRack",
    "Set02_Cabin_ChimneyAndHearth",
    "Wild_Set02_Cabin_ChimneyAndHearth",
]

if __name__ == "__main__" and "--postprocess" in sys.argv:
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    for sname in R69_SETS:
        sdir = R69_TEX4K / sname
        n_gl = np.array(Image.open(sdir / f"T_FC_{sname}_N_GL.png").convert("RGB"), dtype=np.uint8)
        n_dx = n_gl.copy()
        n_dx[:, :, 1] = 255 - n_dx[:, :, 1]
        Image.fromarray(n_dx, mode="RGB").save(sdir / f"T_FC_{sname}_N_DX.png", compress_level=6)
        ao = np.array(Image.open(sdir / f"T_FC_{sname}_AO.png").convert("L"), dtype=np.uint8)
        r = np.array(Image.open(sdir / f"T_FC_{sname}_R.png").convert("L"), dtype=np.uint8)
        m = np.array(Image.open(sdir / f"T_FC_{sname}_M.png").convert("L"), dtype=np.uint8)
        Image.fromarray(np.stack([ao, r, m], axis=-1), mode="RGB").save(sdir / f"T_FC_{sname}_ORM.png", compress_level=6)
        print(f"[R69-POST] Derived 4K N_DX + ORM for {sname}", flush=True)

    # Trim & frame 1x4 transparent backpack icon (256x1024 exact 1:4 ratio, clean alpha cutout!)
    raw_icon = R69_TILES / "FishingRod_1x4_RawIcon.png"
    if raw_icon.is_file():
        im = Image.open(raw_icon).convert("RGBA")
        arr = np.asarray(im)
        ys, xs = np.where(arr[:, :, 3] > 14)
        if len(xs) > 0:
            x0, x1 = max(0, int(xs.min()) - 6), min(im.width, int(xs.max()) + 7)
            y0, y1 = max(0, int(ys.min()) - 6), min(im.height, int(ys.max()) + 7)
            crop = im.crop((x0, y0, x1, y1))
            cw, ch = crop.size
            target_w, target_h = 256, 1024
            pad_x, pad_y = 18, 22
            scale = min((target_w - 2 * pad_x) / max(cw, 1), (target_h - 2 * pad_y) / max(ch, 1))
            nw, nh = max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))
            resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)
            canvas = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            canvas.paste(resized, ((target_w - nw) // 2, (target_h - nh) // 2), resized)
            out_icon_f = R69_ROD / "fishing_rod_1x4.png"
            canvas.save(out_icon_f, optimize=True)
            PROD_ICON_DST.parent.mkdir(parents=True, exist_ok=True)
            canvas.save(PROD_ICON_DST, optimize=True)
            canvas.save(ART_DIR / "FishingRod_1x4_Icon.png", optimize=True)
            print(f"[R69-ICON] Saved crisp 256x1024 RGBA 1x4 icon -> {PROD_ICON_DST} (fill {nw}x{nh})", flush=True)

    # Composite Panel 3 preview (Hero Rod Macro + 1x4 Transparent Icon on dark inventory-grid swatch!)
    p3_base = Image.open(R69_TILES / "03_Hero_BambooRod_Macro.png").convert("RGB").resize((1280, 820), Image.Resampling.LANCZOS)
    if PROD_ICON_DST.is_file():
        ic = Image.open(PROD_ICON_DST).convert("RGBA")
        # Draw subtle 1x4 slot preview card on right edge of Panel 3!
        card_w, card_h = 190, 740
        card = Image.new("RGBA", (card_w, card_h), (18, 22, 28, 232))
        cd = ImageDraw.Draw(card)
        for gy in range(4):
            y_a = 8 + gy * 181
            cd.rectangle([10, y_a, card_w - 10, y_a + 175], outline=(68, 78, 92, 180), width=2)
        ic_s = ic.resize((176, 704), Image.Resampling.LANCZOS)
        card.alpha_composite(ic_s, (7, 18))
        p3_rgba = p3_base.convert("RGBA")
        p3_rgba.alpha_composite(card, (1280 - card_w - 22, 48))
        p3_base = p3_rgba.convert("RGB")
        p3_base.save(R69_TILES / "03_Hero_BambooRod_WithIcon.png")

    tiles = [
        ("1. 壁炉7块真楔形拱石 + 满深交错砌体(零黑缝零黑侧板)", R69_TILES / "01_Fireplace_Arch_Masonry.png"),
        ("2. 抄网真3D垂坠编织网兜(去草帽实体锥) & 精雕鱼竿架", R69_TILES / "02_RodRack_Open3DLandingNet.png"),
        ("3. 独立 1x4 竹制钓竿精模(六棱竹/软木/六辐黄铜轮/8导环) + 图标", R69_TILES / "03_Hero_BambooRod_WithIcon.png"),
        ("4. M4 晒鱼架锻铁卡箍+转环+S钩 & 认可风化麻绳3股双套结特写", R69_TILES / "04_M4_ForgedHooks_WeatheredRope_Macro.png"),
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
    draw.text((pad, 14), "FishingCabin-R69 · 壁炉砌体 / 抄网真3D网 / 1×4竹钓竿 / 晒鱼架锻铁钩与认可麻绳精修 · Cycles AgX", fill=(238, 242, 248), font=font_h)
    for idx, (label, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        rr, cc = divmod(idx, 2)
        x = pad + cc * (tw + pad)
        y = hdr + pad + rr * (th + pad)
        sheet.paste(im, (x, y))
        draw.rectangle([x, y, x + tw, y + 36], fill=(12, 16, 20))
        draw.text((x + 12, y + 6), label, fill=(242, 222, 170), font=font_t)
    out_sheet = R69_REV / "FishingCabin_R69_Polish_Cycles_Sheet.png"
    sheet.save(out_sheet, optimize=True)
    sheet.save(ART_DIR / "FishingCabin_R69_Polish_Cycles_Sheet.png", optimize=True)
    print(f"[R69-SHEET] Saved -> {out_sheet}", flush=True)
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
from build_bake_yard_and_veranda_r6_4kpbr import (
    _add_slate_shingle_slope,
    _to_ue_colliders,
    ue_bounds_cm,
)
from build_fishing_cabin_interior_r3_hero import FL_Z, InteriorBuilder
from build_fishing_cabin_m1m2_r2_hero import build_fishing_cabin_r2
from fc_r2_materials_and_uv import load_image_cached

# ==============================================================================
# APPROVED MATERIAL CALIBRATION (DEEP WEATHERED HEMP ROPE + HONEY FLAMED BAMBOO)
# ==============================================================================
fc_uv.APPROVED_SOURCES["DarkHewnTimber"].update({
    "tint": (0.17, 0.125, 0.088), "rough_scale": 0.72, "normal_str": 1.48, "uv_scale": 0.85,
})
fc_uv.APPROVED_SOURCES["WarmPlanedOak"].update({
    "tint": (0.58, 0.42, 0.28), "rough_scale": 0.64, "normal_str": 1.42, "uv_scale": 0.68,
})
fc_uv.APPROVED_SOURCES["DebarkedOakPiling"].update({
    "tint": (0.21, 0.155, 0.112), "rough_scale": 0.78, "normal_str": 1.40, "uv_scale": 1.05,
    "waterline_algae": False,
})
fc_uv.APPROVED_SOURCES["CarvedHeartwoodOak"].update({
    "tint": (0.52, 0.30, 0.16), "rough_scale": 0.48, "normal_str": 1.32, "uv_scale": 0.50,
})
# Deep rich natural weathered hemp fiber (T_StableRope_BaseColor/NormalDX/ORM — ZERO pale yellow plastic!)
fc_uv.APPROVED_SOURCES["BraidedHempRope"].update({
    "tint": (0.56, 0.49, 0.39), "rough_scale": 1.02, "normal_str": 1.65, "uv_scale": 0.14,
})
fc_uv.APPROVED_SOURCES["ForgedIron"].update({
    "tint": (0.36, 0.38, 0.42), "rough_scale": 0.58, "normal_str": 1.38, "metallic": 0.92,
})
fc_uv.APPROVED_SOURCES["AntiqueBrass"].update({
    "tint": (0.86, 0.68, 0.36), "rough_scale": 0.34, "normal_str": 1.15, "metallic": 0.94,
})
fc_uv.APPROVED_SOURCES["BambooRodShaft"].update({
    "tint": (0.94, 0.72, 0.36), "rough_scale": 0.30, "normal_str": 1.05, "uv_scale": 0.38,
})
fc_uv.APPROVED_SOURCES["NaturalCork"].update({
    "tint": (0.86, 0.71, 0.52), "rough_scale": 0.88, "normal_str": 1.38, "uv_scale": 0.18,
})
fc_uv.APPROVED_SOURCES["PaintedBobberRed"].update({
    "tint": (0.82, 0.18, 0.14), "rough_scale": 0.36, "normal_str": 0.80, "uv_scale": 0.20,
})
fc_uv.APPROVED_SOURCES["ChiseledFlagstone"].update({
    "tint": (0.64, 0.62, 0.58), "rough_scale": 0.92, "normal_str": 1.25, "moss_blend": 0.20,
})
fc_uv.APPROVED_SOURCES["NormandySlate"].update({
    "tint": (0.38, 0.43, 0.50), "rough_scale": 0.82, "normal_str": 1.28, "moss_blend": 0.18,
})

S_SINGLE = 0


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
    mix_ao.inputs["Factor"].default_value = 0.40
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(t_ao.outputs["Color"], mix_ao.inputs["B"])
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.uv_map = "UVMap"; nmap.inputs["Strength"].default_value = 1.22
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
    nt.links.new(t_m.outputs["Color"], bsdf.inputs["Metallic"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _orient_basis(p0: Vector, p1: Vector, fwd_hint: Vector | None = None):
    u = (p1 - p0).normalized()
    if fwd_hint is not None and abs(u.dot(fwd_hint.normalized())) < 0.96:
        side = u.cross(fwd_hint.normalized()).normalized()
        fwd = side.cross(u).normalized()
    else:
        ref = Vector((1.0, 0.0, 0.0)) if abs(u.x) < 0.85 else Vector((0.0, 1.0, 0.0))
        side = ref.cross(u).normalized()
        fwd = u.cross(side).normalized()
    return u, fwd, side


# ==============================================================================
# 1. SHARED MUSEUM-GRADE 3A SPLIT-BAMBOO FISHING ROD GEOMETRY
# ==============================================================================
def add_museum_fishing_rod(
    b: InteriorBuilder,
    butt_cm: tuple[float, float, float],
    tip_cm: tuple[float, float, float],
    set_idx: int = S_SINGLE,
    fwd_hint: Vector | None = None,
    has_bobber: bool = False,
    include_line: bool = True,
    detailed: bool = True,
):
    """
    Museum-grade 3-section Flamed Split-Bamboo River Trout Fishing Rod (228 cm assembled):
      - Engraved antique-brass fighting butt cap & rubber bumper
      - Ergonomic contoured natural cork swell-grip (segmented cork rings)
      - Turned dark walnut reel-seat barrel + twin knurled brass sliding hood rings
      - Spoked antique-brass centerpin reel: forged curved reel foot, 4-pillar ventilated cage frame,
        6-spoke perforated brass spool drum, wound dark braided linen line, twin turned-ivory crank knobs,
        and rear brass click-drag lever
      - Tapered 6-sided flamed split-cane bamboo blank w/ caramelized node collars every ~22 cm
      - 2 knurled brass male/female joining ferrules + scarlet/gold silk thread whippings
      - 8 graduated forged-steel & agate-eye twin-footed line guides + continuous taut braided line!
    """
    p0 = Vector(butt_cm)
    p1 = Vector(tip_cm)
    L = (p1 - p0).length
    u, fwd, side = _orient_basis(p0, p1, fwd_hint)

    def _pt(t: float, off_fwd: float = 0.0, off_side: float = 0.0) -> tuple[float, float, float]:
        q = p0 + u * (t * L) + fwd * off_fwd + side * off_side
        return (q.x, q.y, q.z)

    def _ring_pts(center: Vector, ax1: Vector, ax2: Vector, rad: float, n: int):
        return [
            (center + ax1 * (math.cos(2.0 * math.pi * k / n) * rad) + ax2 * (math.sin(2.0 * math.pi * k / n) * rad))
            for k in range(n)
        ]

    # --- A. Fighting Butt Cap + Turned Walnut Reel Seat + Contoured Natural Cork Swell-Grip ---
    # Rubber bumper + knurled antique brass fighting butt cap
    b.cylinder(_pt(0.000), _pt(0.010), 1.48, 1.62, "ForgedIron", set_idx, segs=14)
    b.cylinder(_pt(0.009), _pt(0.025), 1.72, 1.65, "AntiqueBrass", set_idx, segs=16)
    # Rear cork butt grip swell
    b.cylinder(_pt(0.024), _pt(0.044), 1.60, 1.74, "NaturalCork", set_idx, segs=16)
    b.cylinder(_pt(0.043), _pt(0.062), 1.74, 1.56, "NaturalCork", set_idx, segs=16)
    # Turned dark walnut reel-seat spacer (t=0.061..0.118) + twin knurled brass sliding hood rings!
    b.cylinder(_pt(0.061), _pt(0.119), 1.46, 1.46, "WarmPlanedOak", set_idx, segs=16)
    for t_hood in (0.065, 0.112):
        b.cylinder(_pt(t_hood - 0.006), _pt(t_hood + 0.006), 1.68, 1.68, "AntiqueBrass", set_idx, segs=16)
        if detailed:
            b.cylinder(_pt(t_hood - 0.002), _pt(t_hood + 0.002), 1.78, 1.78, "AntiqueBrass", set_idx, segs=16)
    # Contoured ergonomic natural cork foregrip (5 subtly contoured cork-ring segments!)
    grip_segs = [
        (0.118, 0.132, 1.58, 1.76),
        (0.131, 0.147, 1.76, 1.84),
        (0.146, 0.163, 1.84, 1.72),
        (0.162, 0.178, 1.72, 1.50),
        (0.177, 0.188, 1.50, 1.28),
    ]
    for ta, tb, ra, rb in grip_segs:
        b.cylinder(_pt(ta), _pt(tb), ra, rb, "NaturalCork", set_idx, segs=16)
    # Foregrip brass winding check + scarlet silk trim wrap + hook-keeper eyelet!
    b.cylinder(_pt(0.187), _pt(0.195), 1.32, 1.18, "AntiqueBrass", set_idx, segs=14)
    b.cylinder(_pt(0.194), _pt(0.204), 1.16, 1.13, "PaintedBobberRed", set_idx, segs=12)
    if detailed:
        hk_pts = [_pt(0.197, 1.1, 0.0), _pt(0.201, 2.0, 0.0), _pt(0.208, 1.9, 0.0), _pt(0.210, 1.05, 0.0)]
        b.tube_path(hk_pts, 0.16, "AntiqueBrass", set_idx, segs=6, cyclic=False)

    # --- B. Museum-Grade Spoked Antique-Brass Centerpin Fishing Reel (t=0.089, projecting cleanly along fwd!) ---
    reel_t = 0.089
    reel_c = p0 + u * (reel_t * L) + fwd * 6.4
    # Forged curved brass reel foot seated squarely under both brass hood rings!
    foot_pts = [
        _pt(0.065, 1.50, 0.0),
        _pt(0.078, 1.65, 0.0),
        _pt(0.089, 1.75, 0.0),
        _pt(0.100, 1.65, 0.0),
        _pt(0.112, 1.50, 0.0),
    ]
    b.tube_path(foot_pts, 0.42, "AntiqueBrass", set_idx, segs=8, cyclic=False)
    # Curved S-neck reel stem connecting foot to cage frame
    b.cylinder(_pt(reel_t, 1.65, 0.0), (reel_c.x - fwd.x * 3.8, reel_c.y - fwd.y * 3.8, reel_c.z - fwd.z * 3.8), 0.72, 0.62, "AntiqueBrass", set_idx, segs=10)

    r_spool = 4.6
    w_half = 1.65
    # Backplate (side-) brass disc + brass click-drag check lever!
    bp0 = reel_c - side * (w_half + 0.35)
    bp1 = reel_c - side * (w_half - 0.05)
    b.cylinder((bp0.x, bp0.y, bp0.z), (bp1.x, bp1.y, bp1.z), r_spool + 0.38, r_spool + 0.38, "AntiqueBrass", set_idx, segs=22)
    # Central brass axle spindle & domed arbor cap nut on front & back
    ax0 = reel_c - side * (w_half + 0.85)
    ax1 = reel_c + side * (w_half + 0.85)
    b.cylinder((ax0.x, ax0.y, ax0.z), (ax1.x, ax1.y, ax1.z), 1.05, 1.05, "AntiqueBrass", set_idx, segs=14)
    # Rear brass drag switch knob
    dr0 = reel_c - side * (w_half + 0.35) - u * 2.2
    dr1 = reel_c - side * (w_half + 1.05) - u * 2.2
    b.cylinder((dr0.x, dr0.y, dr0.z), (dr1.x, dr1.y, dr1.z), 0.58, 0.48, "ForgedIron", set_idx, segs=8)

    # Outer front & back machined brass spool rims (rings!)
    for s_sgn in (-1.0, 1.0):
        rim_c = reel_c + side * (s_sgn * (w_half - 0.18))
        rpts = _ring_pts(rim_c, u, fwd, r_spool, 22)
        b.tube_path([(q.x, q.y, q.z) for q in rpts], 0.38, "AntiqueBrass", set_idx, segs=8, cyclic=True)

    # 4 turned brass outer cage spacer pillars connecting backplate to front guard ring!
    for pk in range(4):
        pa = math.radians(38.0 + pk * 90.0)
        off_p = (u * math.cos(pa) + fwd * math.sin(pa)) * (r_spool + 0.18)
        pp0 = reel_c - side * w_half + off_p
        pp1 = reel_c + side * (w_half + 0.18) + off_p
        b.cylinder((pp0.x, pp0.y, pp0.z), (pp1.x, pp1.y, pp1.z), 0.30, 0.30, "AntiqueBrass", set_idx, segs=8)
    # Front outer brass cage ring (proud of spool)
    cage_c = reel_c + side * (w_half + 0.22)
    b.tube_path([(q.x, q.y, q.z) for q in _ring_pts(cage_c, u, fwd, r_spool + 0.20, 22)], 0.28, "AntiqueBrass", set_idx, segs=7, cyclic=True)

    # Wound dark weathered braided linen line core inside the brass spool drum!
    lw0 = reel_c - side * (w_half - 0.42)
    lw1 = reel_c + side * (w_half - 0.42)
    b.cylinder((lw0.x, lw0.y, lw0.z), (lw1.x, lw1.y, lw1.z), r_spool - 0.65, r_spool - 0.65, "BraidedHempRope", set_idx, segs=20)

    # 6 sculpted radial brass spokes on front spool face (iconic vintage centerpin silhouette!)
    sp_c = reel_c + side * (w_half - 0.16)
    for sk in range(6):
        sa = sk * math.pi / 3.0
        dir_s = u * math.cos(sa) + fwd * math.sin(sa)
        s0 = sp_c + dir_s * 0.95
        s1 = sp_c + dir_s * (r_spool - 0.15)
        b.cylinder((s0.x, s0.y, s0.z), (s1.x, s1.y, s1.z), 0.34, 0.26, "AntiqueBrass", set_idx, segs=8)

    # Twin counterbalanced turned ivory/cork crank handles on front spool face!
    for h_sgn in (-1.0, 1.0):
        hc = reel_c + side * (w_half + 0.10) + (u * 0.72 + fwd * 0.69) * (h_sgn * 3.15)
        h_tip = hc + side * 2.25
        b.cylinder((hc.x, hc.y, hc.z), (hc.x + side.x * 0.6, hc.y + side.y * 0.6, hc.z + side.z * 0.6), 0.30, 0.30, "AntiqueBrass", set_idx, segs=8)
        b.cylinder((hc.x + side.x * 0.55, hc.y + side.y * 0.55, hc.z + side.z * 0.55), (h_tip.x, h_tip.y, h_tip.z), 0.48, 0.62, "NaturalCork", set_idx, segs=10)
        b.cylinder((h_tip.x - side.x * 0.15, h_tip.y - side.y * 0.15, h_tip.z - side.z * 0.15), (h_tip.x + side.x * 0.18, h_tip.y + side.y * 0.18, h_tip.z + side.z * 0.18), 0.46, 0.32, "AntiqueBrass", set_idx, segs=10)

    # --- C. 3-Section Tapered HEXAGONAL Split-Cane Flamed Bamboo Blank Segmented at Authentic Bamboo Nodes! ---
    # Splitting at real bamboo internodes keeps every UV island compact (~22 cm) for >60% 4K UV utilization!
    node_ts = [0.194, 0.285, 0.390, 0.522, 0.615, 0.710, 0.802, 0.880, 0.945, 1.000]
    def _rod_r(tn: float) -> float:
        return 1.12 * (1.0 - (tn - 0.194) / 0.806) + 0.22 * ((tn - 0.194) / 0.806)
    for ni in range(len(node_ts) - 1):
        ta, tb = node_ts[ni], node_ts[ni + 1]
        b.cylinder(_pt(ta), _pt(tb + (0.002 if ni < len(node_ts) - 2 else 0.0)), _rod_r(ta), _rod_r(tb), "BambooRodShaft", set_idx, segs=6)
    if detailed:
        for tn in (0.285, 0.390, 0.615, 0.710, 0.880, 0.945):
            r_n = _rod_r(tn)
            b.cylinder(_pt(tn - 0.0025), _pt(tn + 0.0025), r_n + 0.08, r_n + 0.08, "DarkHewnTimber", set_idx, segs=8)

    # 2 Machined Knurled Antique-Brass Joining Ferrules + Scarlet Silk Thread Whippings!
    for tf, rf in ((0.522, 0.88), (0.802, 0.56)):
        b.cylinder(_pt(tf - 0.015), _pt(tf + 0.015), rf, rf, "AntiqueBrass", set_idx, segs=12)
        b.cylinder(_pt(tf - 0.002), _pt(tf + 0.002), rf + 0.09, rf + 0.09, "AntiqueBrass", set_idx, segs=12)
        # Scarlet silk whippings flanking both ferrule sleeves!
        b.cylinder(_pt(tf - 0.023), _pt(tf - 0.014), rf * 0.96, rf * 0.98, "PaintedBobberRed", set_idx, segs=10)
        b.cylinder(_pt(tf + 0.014), _pt(tf + 0.023), rf * 0.98, rf * 0.94, "PaintedBobberRed", set_idx, segs=10)

    # --- D. 8 Graduated Forged-Steel & Agate-Eye Twin-Footed Line Guides + Taut Threaded Braided Line! ---
    guide_specs = [
        (0.295, 1.15, 2.25),  # Large stripping guide (agate inlay)
        (0.415, 0.92, 1.95),
        (0.558, 0.78, 1.65),
        (0.665, 0.68, 1.45),
        (0.765, 0.58, 1.25),
        (0.855, 0.50, 1.08),
        (0.932, 0.44, 0.92),
        (0.996, 0.40, 0.62),  # Tip-top agate ring!
    ]
    line_waypts: list[tuple[float, float, float]] = []
    # Line leaves top of reel drum cleanly
    rl_out = reel_c + u * 2.2 + fwd * (r_spool - 0.5)
    line_waypts.append((rl_out.x, rl_out.y, rl_out.z))

    for gi, (tg, rg, standoff) in enumerate(guide_specs):
        r_shaft = 1.12 * (1.0 - (tg - 0.194) / 0.806) + 0.22 * ((tg - 0.194) / 0.806)
        # Scarlet silk thread whipping mounting guide feet onto bamboo blank
        b.cylinder(_pt(tg - 0.009), _pt(tg + 0.009), r_shaft + 0.14, r_shaft + 0.14, "PaintedBobberRed", set_idx, segs=10)
        g_center = p0 + u * (tg * L) + fwd * (r_shaft + standoff)
        line_waypts.append((g_center.x, g_center.y, g_center.z))

        # Twin arched forged-steel guide legs from whipping collar up to guide eye!
        if gi < len(guide_specs) - 1:
            for leg_sgn in (-1.0, 1.0):
                leg_pts = [
                    _pt(tg + leg_sgn * 0.007, r_shaft + 0.06, 0.0),
                    _pt(tg + leg_sgn * 0.004, r_shaft + standoff * 0.62, leg_sgn * rg * 0.52),
                    (g_center + side * (leg_sgn * rg * 0.85)).to_tuple(),
                ]
                b.tube_path(leg_pts, 0.15, "ForgedIron", set_idx, segs=6, cyclic=False)
        else:
            # Tip-top sleeve cap + curved tip loop
            b.cylinder(_pt(0.986), _pt(1.002), 0.30, 0.26, "AntiqueBrass", set_idx, segs=10)
            b.tube_path([_pt(0.999, 0.0, 0.0), _pt(1.004, standoff * 0.6, 0.0), g_center.to_tuple()], 0.14, "ForgedIron", set_idx, segs=6, cyclic=False)

        # Forged-steel outer eye ring (oriented perpendicular to rod axis u so line passes straight through!)
        eye_pts = _ring_pts(g_center, fwd, side, rg, 12 if detailed else 8)
        b.tube_path([(q.x, q.y, q.z) for q in eye_pts], 0.17 if gi == 0 else 0.13, "ForgedIron", set_idx, segs=6, cyclic=True)
        if gi in (0, len(guide_specs) - 1) and detailed:
            # Warm dark-agate inner ceramic ring on stripping guide & tip-top!
            ag_pts = _ring_pts(g_center, fwd, side, max(0.24, rg - 0.15), 12)
            b.tube_path([(q.x, q.y, q.z) for q in ag_pts], 0.11, "PaintedBobberRed", set_idx, segs=6, cyclic=True)

    # Continuous fine dark braided fishing line threaded cleanly from reel spool through ALL 8 guides!
    if include_line and len(line_waypts) >= 2:
        b.tube_path(line_waypts, 0.10, "BraidedHempRope", set_idx, segs=5, cyclic=False)

    # Optional rigged dangling cork-and-red quill bobber + brass swivel + hook below tip-top (for cabin rack rods!)
    if has_bobber:
        tip_eye = Vector(line_waypts[-1])
        bob_c = Vector((tip_eye.x + fwd.x * 1.2, tip_eye.y + fwd.y * 1.2, tip_eye.z - 27.0))
        b.cylinder(tip_eye.to_tuple(), (bob_c.x, bob_c.y, bob_c.z + 5.0), 0.11, 0.11, "BraidedHempRope", set_idx, segs=5)
        # Sculpted tapered quill float: slender stem + natural cork belly + glossy crimson dome + brass swivel!
        b.cylinder((bob_c.x, bob_c.y, bob_c.z - 6.0), (bob_c.x, bob_c.y, bob_c.z + 5.8), 0.22, 0.22, "DarkHewnTimber", set_idx, segs=8)
        b.lathe_profile((bob_c.x, bob_c.y, bob_c.z - 3.0), [(0.35, 0.0), (1.45, 1.4), (1.95, 3.0), (1.85, 3.3)], "NaturalCork", set_idx, segs=14)
        b.lathe_profile((bob_c.x, bob_c.y, bob_c.z + 0.1), [(1.92, 0.0), (1.98, 1.0), (1.30, 2.5), (0.35, 3.3)], "PaintedBobberRed", set_idx, segs=14)
        b.cylinder((bob_c.x, bob_c.y, bob_c.z - 6.0), (bob_c.x, bob_c.y, bob_c.z - 12.0), 0.10, 0.10, "BraidedHempRope", set_idx, segs=5)
        b.cylinder((bob_c.x, bob_c.y, bob_c.z - 12.0), (bob_c.x, bob_c.y, bob_c.z - 13.6), 0.28, 0.28, "AntiqueBrass", set_idx, segs=8)


def pack_bake_export_single_set(
    ob: bpy.types.Object,
    cols_ue: list[dict],
    out_set_name: str,
    fbx_dir: Path,
    ground_ao: bool = False,
    export_lods: bool = False,
) -> tuple[dict, dict]:
    aud = audit_mesh_object(ob)
    ngons = sum(1 for p in ob.data.polygons if len(p.vertices) > 4)
    print(f"[R69-PRE] {ob.name:30s} | tris={aud['triangles']:6d} | open={aud['open_edges']} | non_man={aud['non_manifold']} | ngons={ngons} | diff={aud['diff_mat_zfight_cm2']}cm2", flush=True)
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
    print(f"[R69-UV]  {out_set_name:32s} | faces={len(me.polygons):5d} | area={total_area_m2:5.2f}m2 | util={uv_area*100:5.1f}% | TD={td:5.2f} px/cm @4K", flush=True)

    g_obj = None
    if ground_ao:
        g_bm = bmesh.new(); bmesh.ops.create_grid(g_bm, x_segments=1, y_segments=1, size=20.0)
        g_me = bpy.data.meshes.new("GroundCatcher"); g_bm.to_mesh(g_me); g_bm.free()
        g_obj = bpy.data.objects.new("GroundCatcher", g_me); g_obj.location = (0.0, 0.0, -0.005)
        bpy.context.collection.objects.link(g_obj)

    old_tex, old_sets = fc_uv.TEX4K_DIR, list(fc_uv.TEXTURE_SETS)
    fc_uv.TEX4K_DIR = R69_TEX4K
    fc_uv.TEXTURE_SETS = [out_set_name]
    try:
        fc_uv.bake_texture_set_4k(ob, 0, res=4096, ao_samples=16, out_set_name=out_set_name)
    finally:
        fc_uv.TEX4K_DIR, fc_uv.TEXTURE_SETS = old_tex, old_sets
    if g_obj:
        bpy.data.objects.remove(g_obj, do_unlink=True)

    mat_name = f"MI_FC_{out_set_name}_4K"
    pure_mat = _make_pure_4k_mat(mat_name, R69_TEX4K / out_set_name, out_set_name)
    bm_out = bmesh.new(); bm_out.from_mesh(me)
    u_out = bm_out.loops.layers.uv["UVMap"]
    for f in bm_out.faces:
        f.material_index = 0
    bmesh.ops.triangulate(bm_out, faces=bm_out.faces[:])
    for uvl in list(bm_out.loops.layers.uv):
        if uvl != u_out:
            bm_out.loops.layers.uv.remove(uvl)
    bm_out.to_mesh(me); bm_out.free()
    me.materials.clear(); me.materials.append(pure_mat)
    me.update()

    fbx_dir.mkdir(parents=True, exist_ok=True)
    fbx_out = fbx_dir / f"{ob.name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False,
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(R69_BLEND / f"{out_set_name}_Pure4KPBR.blend"))

    lods = [{"level": 0, "file": str(fbx_out), "triangles": len(me.polygons)}]
    if export_lods:
        for lvl, ratio in ((1, 0.50), (2, 0.25)):
            dup = ob.copy()
            dup.data = ob.data.copy()
            dup.name = f"{ob.name}_LOD{lvl}"
            bpy.context.collection.objects.link(dup)
            dec = dup.modifiers.new("Dec", "DECIMATE")
            dec.ratio = ratio
            bpy.ops.object.select_all(action="DESELECT")
            dup.select_set(True)
            bpy.context.view_layer.objects.active = dup
            bpy.ops.object.modifier_apply(modifier="Dec")
            lf = fbx_dir / f"{ob.name}_LOD{lvl}.fbx"
            bpy.ops.export_scene.fbx(
                filepath=str(lf), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False,
            )
            lods.append({"level": lvl, "file": str(lf), "triangles": len(dup.data.polygons)})
            bpy.data.objects.remove(dup, do_unlink=True)

    rec = {
        "opaque_fbx": str(fbx_out),
        "opaque_materials": [mat_name],
        "triangles": len(me.polygons),
        "bounds_ue_cm": ue_bounds_cm(me),
        "colliders_ue": cols_ue,
        "uv_set": out_set_name,
        "lods": lods,
    }
    print(f"[R69-FBX] Exported {ob.name:30s} | tris={len(me.polygons):6d} | lods={len(lods)} | mat={mat_name}", flush=True)
    return rec, {"set_name": out_set_name, "uv_utilization_pct": round(uv_area * 100.0, 2), "texel_density_px_per_cm": round(td, 2)}


# ==============================================================================
# 2. STANDALONE 1x4 EQUIPMENT HERO: `SM_FC_BambooFishingRod`
# ==============================================================================
def build_standalone_fishing_rod_r69() -> tuple[bpy.types.Object, list[dict]]:
    """Standalone 1x4 equippable Bamboo Fishing Rod (pivot at cork foregrip center (0,0,0),
    butt at Z=-30 cm, tip at Z=+198 cm, total length 228 cm, reel pointing cleanly along +X!)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    b = InteriorBuilder("SM_FC_BambooFishingRod", seed=202612301)
    add_museum_fishing_rod(
        b,
        butt_cm=(0.0, 0.0, -30.0),
        tip_cm=(0.0, 0.0, 198.0),
        set_idx=S_SINGLE,
        fwd_hint=Vector((1.0, 0.0, 0.0)),
        has_bobber=False,
        include_line=True,
        detailed=True,
    )
    b.add_collider((1.0, 0.0, 84.0), (14.0, 8.0, 230.0))
    return b.finalize_object(ground_mud_cm=0.0, ao_radius_m=0.18), _to_ue_colliders(b.colliders)


# ==============================================================================
# 3. UPGRADED INDOOR ROD RACK + TRUE 3D OPEN-MESH KNOTTED LANDING NET
# ==============================================================================
def _add_real_3d_open_mesh_landing_net(
    b: InteriorBuilder,
    handle_butt_cm: tuple[float, float, float],
    throat_cm: tuple[float, float, float],
    set_idx: int = S_SINGLE,
    wild: bool = False,
):
    """
    Museum-grade Bent-Walnut Landing Net with TRUE 3D OPEN-MESH KNOTTED BRAIDED NET BAG
    draping naturally DOWNWARD under gravity (ZERO solid opaque cone/hat silhouette!):
      - Turned dark walnut handle + hand-stitched saddle-leather grip + brass butt lanyard ring
      - Forged antique-brass throat ferrule + riveted laminated walnut Y-yoke
      - Steam-bent laminated dark-walnut oval/teardrop hoop tilted slightly for natural lean
      - 28 criss-cross 3D braided weathered-hemp twine strands lashed onto 14 hoop whipping rings,
        draping organically DOWNWARD under gravity into a rounded open-mesh net pouch!
    """
    p0 = Vector(handle_butt_cm)
    p1 = Vector(throat_cm)
    u = (p1 - p0).normalized()

    # Turned walnut handle shaft + brass pommel cap + leather wrist lanyard + stitched leather grip!
    b.cylinder(p0.to_tuple(), p1.to_tuple(), 1.60, 1.38, "CarvedHeartwoodOak", set_idx, segs=14)
    g0 = p0.lerp(p1, 0.03)
    g1 = p0.lerp(p1, 0.25)
    b.cylinder(g0.to_tuple(), g1.to_tuple(), 1.98, 1.90, "SaddleLeather", set_idx, segs=14)
    b.cylinder(p0.to_tuple(), p0.lerp(p1, 0.032).to_tuple(), 1.85, 1.72, "AntiqueBrass", set_idx, segs=12)
    b.torus((p0.x, p0.y, p0.z - 0.8), 1.35, 0.28, "AntiqueBrass", set_idx, axis="X", major_segs=12, minor_segs=6)
    # Forged brass throat ferrule + twin dome rivets binding handle to bent walnut bow
    f0 = p0.lerp(p1, 0.93)
    f1 = p0.lerp(p1, 1.01)
    b.cylinder(f0.to_tuple(), f1.to_tuple(), 1.72, 1.82, "AntiqueBrass", set_idx, segs=14)

    # Steam-bent walnut teardrop hoop rising above throat (tilted gently -18 deg forward so hoop reads naturally!)
    # Hoop lies in YZ plane (facing -X toward room!) with graceful teardrop taper at throat (ang=0 -> bottom throat!)
    hoop_rx_y = 16.5   # half-width along Y (33 cm wide!)
    hoop_rz = 21.5     # half-height along Z (43 cm tall!)
    n_hoop = 28
    hoop_ring: list[Vector] = []
    for k in range(n_hoop):
        ang = 2.0 * math.pi * k / n_hoop  # 0 = bottom throat, pi = top crown
        # Teardrop shaping: slightly narrower near throat, fuller round crown!
        taper = 0.72 + 0.34 * (0.5 * (1.0 - math.cos(ang)))
        hy = p1.y + hoop_rx_y * taper * math.sin(ang)
        hz = p1.z + hoop_rz * (1.0 - math.cos(ang))
        # Subtle forward bow lean (-X toward cabin interior)
        hx = p1.x - 3.2 * (1.0 - math.cos(ang))
        hoop_ring.append(Vector((hx, hy, hz)))
    b.tube_path([q.to_tuple() for q in hoop_ring], radius_cm=1.18, mat="WarmPlanedOak", set_idx=set_idx, segs=10, cyclic=True)

    # Laminated walnut Y-throat reinforcement splice + 2 brass rivets
    for sgn in (-1.0, 1.0):
        b.beam(p1.to_tuple(), (p1.x - 0.8, p1.y + sgn * 5.8, p1.z + 5.5), 2.4, 2.2, "DarkHewnTimber", set_idx, bevel_cm=0.35)

    # TRUE 3D OPEN-MESH KNOTTED NET BAG DRAPING NATURALLY DOWNWARD UNDER GRAVITY!
    # Every vertex (u_ang, v_depth) lies on a soft gravity-draped U-pouch hanging BELOW & BEHIND the hoop!
    # At v=0: exact hoop rim; as v goes 0 -> 1: net hangs downward (-Z by up to 28 cm!) & curves smoothly back (+X by 8 cm),
    # tapering to a closed bottom gather ring at (p1.x + 7.5, p1.y, p1.z - 8.5)!
    n_lat = 7
    def _net_pt(ang_rad: float, v: float) -> Vector:
        taper = 0.72 + 0.34 * (0.5 * (1.0 - math.cos(ang_rad)))
        rim_y = p1.y + hoop_rx_y * taper * math.sin(ang_rad)
        rim_z = p1.z + hoop_rz * (1.0 - math.cos(ang_rad))
        rim_x = p1.x - 3.2 * (1.0 - math.cos(ang_rad))
        # Soft gravity-draped belly: falls downward under gravity!
        shrink = math.cos(v * math.pi * 0.46)
        bag_y = p1.y + (rim_y - p1.y) * shrink
        # Gravity sag pulls the upper rim strands down sharply behind the hoop so it NEVER sticks out like a stiff hat!
        sag_z = -28.0 * (v ** 1.15) - 18.0 * (0.5 * (1.0 - math.cos(ang_rad))) * (v ** 0.75)
        bag_z = rim_z + sag_z
        # Soft pouch billow slightly tucked back (+X toward wall/rack) by 6..10 cm
        bag_x = rim_x + 9.5 * math.sin(v * math.pi * 0.65) + 2.0 * math.cos(ang_rad) * (1.0 - v)
        if wild:
            # Wild: slight torn droop
            bag_z -= 3.5 * v
        return Vector((bag_x, bag_y, bag_z))

    # 12 clockwise + 12 counter-clockwise helical 3D braided hemp twine filaments forming true open diamond mesh!
    n_strands = 12
    for direction in (-1.0, 1.0):
        for si in range(n_strands):
            if wild and direction > 0 and si in (3, 4, 9):
                continue  # Torn open hole in Wild state!
            base_a = 2.0 * math.pi * si / n_strands
            pts_s = []
            for vi in range(n_lat + 1):
                v = vi / n_lat
                ang = base_a + direction * v * (2.0 * math.pi * 0.42)
                pts_s.append(_net_pt(ang, v).to_tuple())
            b.tube_path(pts_s, radius_cm=0.22, mat="BraidedHempRope", set_idx=set_idx, segs=5, cyclic=False)

    # Bottom knotted purse ring + 12 whipped lashing rings around the walnut hoop!
    bot_pts = [_net_pt(2.0 * math.pi * k / 12.0, 0.96).to_tuple() for k in range(12)]
    b.tube_path(bot_pts, radius_cm=0.26, mat="BraidedHempRope", set_idx=set_idx, segs=5, cyclic=True)
    for k in range(12):
        idx_h = int((k / 12.0) * n_hoop) % n_hoop
        hp = hoop_ring[idx_h]
        hp_n = hoop_ring[(idx_h + 1) % n_hoop]
        t_dir = (hp_n - hp).normalized()
        s1 = (hp - Vector((p1.x, p1.y, p1.z + hoop_rz))).normalized()
        s2 = t_dir.cross(s1).normalized()
        s1 = s2.cross(t_dir).normalized()
        l_pts = [(hp + (s1 * math.cos(2.0 * math.pi * j / 8.0) + s2 * math.sin(2.0 * math.pi * j / 8.0)) * 1.32).to_tuple() for j in range(8)]
        b.tube_path(l_pts, radius_cm=0.22, mat="BraidedHempRope", set_idx=set_idx, segs=5, cyclic=True)


def build_upgraded_rod_and_gear_rack_r69(wild: bool = False) -> tuple[bpy.types.Object, list[dict]]:
    """Rebuild `SM_FC_Int_RodAndGearRack[_Wild]` on dedicated 4K set `IntSet05_RodRackAndNet[_Wild]`
    with 3 museum-grade bamboo rods + true 3D open-mesh gravity-draped landing net + gear bench/creel/boots!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    name = "SM_FC_Int_RodAndGearRack_Wild" if wild else "SM_FC_Int_RodAndGearRack"
    b = InteriorBuilder(name, seed=202612305 if not wild else 202612306)

    # Part A: Standing Hand-Carved Oak Fishing-Rod Rack in NE corner (X=214, Y=-302)
    rx, ry = 214.0, -302.0
    b.block((rx, ry, FL_Z + 3.2), (46.0, 68.0, 6.4), "DarkHewnTimber", S_SINGLE, bevel_cm=0.65, segments=2, long_axis=1)
    b.block((rx + 4.0, ry, FL_Z + 8.0), (36.0, 60.0, 3.6), "WarmPlanedOak", S_SINGLE, bevel_cm=0.45, segments=1, long_axis=1)
    for sy_u in (-28.0, 28.0):
        b.block((rx + 8.0, ry + sy_u, FL_Z + 66.0), (24.0, 5.6, 120.0), "DarkHewnTimber", S_SINGLE, bevel_cm=0.55, segments=2, long_axis=2)
        b.block((rx + 18.0, ry + sy_u, FL_Z + 22.0), (2.2, 6.6, 22.0), "ForgedIron", S_SINGLE, bevel_cm=0.18, segments=1)
        b.block((rx + 18.0, ry + sy_u, FL_Z + 108.0), (2.2, 6.6, 18.0), "ForgedIron", S_SINGLE, bevel_cm=0.18, segments=1)
    b.block((rx + 12.0, ry, FL_Z + 123.0), (14.0, 64.0, 9.0), "DarkHewnTimber", S_SINGLE, bevel_cm=0.6, segments=2, long_axis=1)
    b.block((rx + 4.0, ry, FL_Z + 92.0), (12.0, 54.0, 5.2), "CarvedHeartwoodOak", S_SINGLE, bevel_cm=0.4, segments=2, long_axis=1)
    for yi_c in (-19.0, -6.0, 7.0, 20.0):
        b.torus((rx + 4.0, ry + yi_c, FL_Z + 10.2), 3.0, 0.55, "AntiqueBrass", S_SINGLE, axis="Z", major_segs=14, minor_segs=6)

    # 3 Museum-Grade Split-Bamboo Fishing Rods (reels facing cleanly out into cabin along -X!)
    rod_specs = [
        ((rx + 4.0, ry - 19.0, FL_Z + 10.0), (rx + 12.0, ry - 21.0, FL_Z + 224.0), True),
        ((rx + 4.0, ry - 6.0,  FL_Z + 10.0), (rx + 10.0, ry - 5.0,  FL_Z + 216.0), True),
        ((rx + 4.0, ry + 7.0,  FL_Z + 10.0), (rx + 14.0, ry + 9.0,  FL_Z + 208.0), False),
    ]
    for ri, (bp, tp, bob) in enumerate(rod_specs):
        if wild and ri == 2:
            add_museum_fishing_rod(b, (rx - 22.0, ry + 26.0, FL_Z + 4.0), (rx + 14.0, ry + 14.0, FL_Z + 146.0),
                                   set_idx=S_SINGLE, fwd_hint=Vector((-1.0, 0.0, 0.0)), has_bobber=False, detailed=True)
        else:
            add_museum_fishing_rod(b, bp, tp, set_idx=S_SINGLE, fwd_hint=Vector((-1.0, 0.0, 0.0)),
                                   has_bobber=(bob and not wild), detailed=True)

    # TRUE 3D OPEN-MESH KNOTTED LANDING NET resting in the 4th rack slot (ry + 20)!
    _add_real_3d_open_mesh_landing_net(
        b,
        handle_butt_cm=(rx + 3.0, ry + 20.0, FL_Z + 10.0),
        throat_cm=(rx + 10.0, ry + 21.0, FL_Z + 132.0),
        set_idx=S_SINGLE,
        wild=wild,
    )

    # Part B: Low Slatted Gear Bench, Woven Willow Creel, Glazed Water Jug & Rubber Boots beneath NE Window
    gx, gy = 218.0, -196.0
    for bi in range(3):
        b.block((gx - 15.0 + bi * 15.0, gy, FL_Z + 42.0), (13.6, 108.0, 4.0), "WarmPlanedOak", S_SINGLE, bevel_cm=0.4, segments=2, jitter_uv=True, long_axis=1)
    for sy_gl in (-44.0, 44.0):
        b.block((gx, gy + sy_gl, FL_Z + 20.0), (42.0, 6.2, 40.0), "DarkHewnTimber", S_SINGLE, bevel_cm=0.5, segments=2, long_axis=2)
    b.block((gx, gy, FL_Z + 16.0), (6.4, 92.0, 7.2), "DarkHewnTimber", S_SINGLE, bevel_cm=0.35, segments=1, long_axis=1)

    # Woven Willow Fisherman's Creel Basket w/ Leather Straps & Brass Buckle
    cr_x, cr_y = gx - 1.0, gy - 16.0
    b.block((cr_x, cr_y, FL_Z + 56.5), (27.0, 41.0, 25.0), "WovenWickerStraw", S_SINGLE, rot_deg=(0.0, 0.0, 6.0 if not wild else -18.0), bevel_cm=1.8, segments=2)
    b.block((cr_x, cr_y, FL_Z + 70.2), (28.5, 42.5, 3.6), "WovenWickerStraw", S_SINGLE, rot_deg=(0.0, 0.0, 6.0 if not wild else -18.0), bevel_cm=0.7, segments=2)
    for sy_st in (-11.0, 11.0):
        b.block((cr_x, cr_y + sy_st, FL_Z + 58.0), (29.2, 3.4, 28.5), "SaddleLeather", S_SINGLE, rot_deg=(0.0, 0.0, 6.0 if not wild else -18.0), bevel_cm=0.22, segments=1)
        b.block((cr_x - 14.8, cr_y + sy_st, FL_Z + 63.0), (1.2, 4.4, 4.4), "AntiqueBrass", S_SINGLE, bevel_cm=0.15)
    # Stoneware Angler's Water Jug
    jx, jy = gx + 1.0, gy + 28.0
    j_rot = (0.0, 86.0, 25.0) if wild else (0.0, 0.0, 0.0)
    j_z = FL_Z + 52.0 if wild else FL_Z + 44.0
    b.lathe_profile((jx, jy, j_z), [(7.2, 0.0), (9.8, 7.0), (9.5, 16.0), (5.0, 23.0), (3.6, 28.0), (4.4, 30.5), (3.4, 30.8)], "GlazedStoneware", S_SINGLE, segs=18, rot_deg=j_rot)
    if not wild:
        b.cylinder((jx, jy, j_z + 29.5), (jx, jy, j_z + 33.0), 2.5, 2.8, "NaturalCork", S_SINGLE, segs=12)
        b.tube_path([(jx - 5.2, jy, j_z + 22.0), (jx - 11.5, jy, j_z + 20.5), (jx - 11.0, jy, j_z + 12.5), (jx - 8.2, jy, j_z + 11.5)], 1.2, "GlazedStoneware", S_SINGLE, segs=8, cyclic=False)
    # Pair of Tall Oiled-Leather Wading Boots tucked under Gear Bench!
    for bi, (bx, by, byaw) in enumerate(((gx - 6.0, gy - 12.0, 14.0), (gx + 4.0, gy + 6.0, -8.0))):
        b.cylinder((bx, by, FL_Z + 5.0), (bx, by, FL_Z + 33.0), 5.6, 6.2, "SaddleLeather", S_SINGLE, segs=14)
        b.block((bx - 6.0, by, FL_Z + 3.6), (17.0, 9.6, 7.2), "SaddleLeather", S_SINGLE, rot_deg=(0.0, 0.0, byaw), bevel_cm=2.2, segments=2)

    b.add_collider((rx + 2.0, ry, FL_Z + 68.0), (48.0, 70.0, 136.0))
    b.add_collider((gx, gy, FL_Z + 34.0), (48.0, 112.0, 68.0))
    return b.finalize_object(ground_mud_cm=0.0, ao_radius_m=0.35), _to_ue_colliders(b.colliders)


# ==============================================================================
# 4. UPGRADED M4 FISH DRYING RACK (3-PART FORGED BLACKSMITH HARDWARE + ORGANIC SPARE ROPE COIL!)
# ==============================================================================
def build_upgraded_m4_fish_drying_rack_r69() -> tuple[bpy.types.Object, list[dict], list[dict]]:
    """Refined 3A M4 Fish Drying Rack (`SM_FC_FishDryingRack`, `ExtSet01_FishDryingRack` 4K):
    - Replaces thin wire hooks w/ 3-part forged blacksmith hanging assemblies:
      (1) Riveted Pole Saddle-Clamp Iron Band + underside eyelet lug
      (2) Forged Iron Swivel Link Ring
      (3) Hand-Forged Tapered Blacksmith S-Hook w/ flared cradle & curled scroll tip!
    - Replaces Hook #8's stiff 4-segment diamond w/ realistic draped 3-loop weathered braided hemp coil!
    - Deep weathered natural hemp lashings using approved T_StableRope_*!
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    b = InteriorBuilder("SM_FC_FishDryingRack", seed=202612311)

    m_frame = "DarkHewnTimber"
    m_plank = "WarmPlanedOak"
    m_pole = "DebarkedOakPiling"
    m_iron = "ForgedIron"
    m_slate = "NormandySlate"
    m_rope = "BraidedHempRope"
    m_copper = "AntiqueBrass"
    hook_anchors_ue: list[dict] = []

    # --- Left & Right Mortised Dark-Oak A-Frame Trestles (X = -96 & +96 cm) ---
    for sx in (-96.0, 96.0):
        for sy in (-40.0, 40.0):
            b.block((sx, sy, -1.0), (22.0, 22.0, 14.0), "ChiseledFlagstone", S_SINGLE,
                    rot_deg=(0.0, 0.0, 4.0 if sy > 0 else -5.0), bevel_cm=1.4, segments=2, jitter_uv=True)
        b.block((sx, 0.0, 9.5), (14.5, 102.0, 13.0), m_frame, S_SINGLE, bevel_cm=1.2, segments=2, jitter_uv=True, long_axis=1)
        for sy in (-50.5, 50.5):
            b.block((sx, sy, 10.5), (13.2, 7.5, 10.2), m_frame, S_SINGLE,
                    rot_deg=(20.0 if sy > 0 else -20.0, 0.0, 0.0), bevel_cm=0.75, long_axis=1)
            b.block((sx, sy * 0.80, 9.5), (16.4, 3.6, 14.2), m_iron, S_SINGLE, bevel_cm=0.22)
            for s_side in (-8.4, 8.4):
                b.cylinder((sx + s_side - 0.8, sy * 0.80, 10.5), (sx + s_side + 0.8, sy * 0.80, 10.5), 1.0, 1.0, m_iron, S_SINGLE, segs=8)

        b.beam((sx, -40.0, 12.0), (sx, -3.2, 204.0), 11.0, 11.0, m_frame, S_SINGLE, bevel_cm=1.0, segments=2)
        b.beam((sx,  40.0, 12.0), (sx,  3.2, 204.0), 11.0, 11.0, m_frame, S_SINGLE, bevel_cm=1.0, segments=2)

        b.block((sx, 0.0, 45.0), (13.0, 78.0, 10.0), m_frame, S_SINGLE, bevel_cm=0.85, long_axis=1)
        for ty in (-30.0, 30.0):
            b.cylinder((sx - 8.2, ty, 45.0), (sx + 8.2, ty, 45.0), 1.45, 1.45, m_plank, S_SINGLE, segs=8)
            for face_x in (-6.9, 6.9):
                b.block((sx + face_x, ty, 45.0), (1.2, 13.5, 5.2), m_iron, S_SINGLE, bevel_cm=0.16)
                b.block((sx + face_x + (0.7 if face_x > 0 else -0.7), ty - 4.2, 45.0), (1.1, 1.8, 1.8), m_iron, S_SINGLE, bevel_cm=0.12)
                b.block((sx + face_x + (0.7 if face_x > 0 else -0.7), ty + 4.2, 45.0), (1.1, 1.8, 1.8), m_iron, S_SINGLE, bevel_cm=0.12)

        b.block((sx, 0.0, 154.0), (13.2, 34.0, 9.2), m_frame, S_SINGLE, bevel_cm=0.75, long_axis=1)
        for ty in (-11.0, 11.0):
            b.cylinder((sx - 8.0, ty, 154.0), (sx + 8.0, ty, 154.0), 1.25, 1.25, m_plank, S_SINGLE, segs=8)

        b.block((sx, 0.0, 202.0), (13.2, 15.5, 11.5), m_iron, S_SINGLE, bevel_cm=0.45, long_axis=1)
        for face_x in (-6.8, 6.8):
            b.block((sx + face_x, 0.0, 188.0), (1.4, 17.5, 19.0), m_iron, S_SINGLE, bevel_cm=0.22)
            for by, bz in ((-4.8, 182.0), (4.8, 182.0), (-3.8, 194.0), (3.8, 194.0)):
                b.block((sx + face_x + (0.8 if face_x > 0 else -0.8), by, bz), (1.3, 2.0, 2.0), m_iron, S_SINGLE, bevel_cm=0.14)

        b.block((sx, 0.0, 165.0), (14.2, 12.2, 2.4), m_iron, S_SINGLE, bevel_cm=0.25)
        for cy in (-5.6, 5.6):
            b.block((sx, cy, 170.5), (14.2, 2.1, 10.6), m_iron, S_SINGLE, bevel_cm=0.20)
        b.block((sx, -20.0, 112.0), (13.0, 20.0, 7.6), m_frame, S_SINGLE, bevel_cm=0.60, long_axis=1)
        b.beam((sx, -27.0, 109.0), (sx, -16.0, 92.0), 6.2, 6.2, m_frame, S_SINGLE, bevel_cm=0.45)
        b.block((sx, -20.0, 116.4), (13.8, 10.2, 2.0), m_iron, S_SINGLE, bevel_cm=0.20)
        for cy in (-24.6, -15.4):
            b.block((sx, cy, 120.2), (13.8, 1.8, 6.8), m_iron, S_SINGLE, bevel_cm=0.18)

        # Heavy cross-lashed weathered braided hemp binding poles into A-frame crutches!
        for wz in (167.2, 170.0, 172.8, 175.6):
            b.torus((sx, 0.0, wz), 6.5, 1.05, m_rope, S_SINGLE, axis="X", major_segs=18, minor_segs=7)

    # --- Longitudinal Stretcher Beam & Corner Wind Braces ---
    b.block((0.0, 0.0, 41.0), (206.0, 11.2, 10.2), m_frame, S_SINGLE, bevel_cm=0.80, long_axis=0)
    for sign_x in (-1.0, 1.0):
        b.beam((sign_x * 96.0, 0.0, 82.0), (sign_x * 75.0, 0.0, 43.0), 7.8, 7.8, m_frame, S_SINGLE, bevel_cm=0.60)
        b.beam((sign_x * 96.0, 0.0, 140.0), (sign_x * 66.0, 0.0, 169.0), 7.4, 7.4, m_frame, S_SINGLE, bevel_cm=0.60)

    # --- Pitched Normandy-Slate Mini Rain Canopy atop Apex ---
    b.block((0.0, 0.0, 224.0), (236.0, 9.5, 10.5), m_frame, S_SINGLE, bevel_cm=0.75, long_axis=0)
    for rx in (-96.0, 0.0, 96.0):
        b.beam((rx, 0.0, 224.0), (rx, -44.0, 199.0), 7.2, 7.2, m_frame, S_SINGLE, bevel_cm=0.55)
        b.beam((rx, 0.0, 224.0), (rx,  44.0, 199.0), 7.2, 7.2, m_frame, S_SINGLE, bevel_cm=0.55)
    b.block((0.0, -23.0, 211.5), (232.0, 50.0, 2.4), m_plank, S_SINGLE, rot_deg=(29.5, 0.0, 0.0), bevel_cm=0.25, long_axis=0)
    b.block((0.0,  23.0, 211.5), (232.0, 50.0, 2.4), m_plank, S_SINGLE, rot_deg=(-29.5, 0.0, 0.0), bevel_cm=0.25, long_axis=0)
    _add_slate_shingle_slope(b, -118.0, 118.0, -1.0, -47.0, 227.5, 200.5, rows=3, cols=11, mat=m_slate, seed=310)
    _add_slate_shingle_slope(b, -118.0, 118.0,  1.0,  47.0, 227.5, 200.5, rows=3, cols=11, mat=m_slate, seed=311)
    for ri in range(10):
        rx = -106.0 + ri * 23.5
        b.block((rx, 0.0, 230.2), (24.5, 11.5, 5.2), "RidgeSlateTile", S_SINGLE, bevel_cm=1.1, long_axis=0, jitter_uv=True)

    # --- Dual-Tier Dark Debarked Oak Hanging Poles ---
    b.cylinder((-112.0, 0.0, 170.0), (112.0, 0.0, 170.0), 3.8, 3.5, m_pole, S_SINGLE, segs=16, rings=5, organic_wobble_cm=0.45)
    b.cylinder((-106.0, -20.0, 120.0), (106.0, -20.0, 120.0), 3.2, 3.0, m_pole, S_SINGLE, segs=14, rings=4, organic_wobble_cm=0.35)

    # --- 8 MUSEUM-GRADE 3-PART FORGED BLACKSMITH HANGING ASSEMBLIES! ---
    # (1) Riveted Iron Pole Saddle-Clamp Band + underside eyelet boss
    # (2) Forged Iron Swivel Link Ring seated through the eyelet
    # (3) Heavy Tapered Hand-Forged Blacksmith S-Hook w/ flared saddle & curled scroll keeper tip!
    def _add_blacksmith_hook_assembly(hx: float, hy_bl: float, pole_z: float, pole_r: float, idx_num: int, tier_nm: str, add_spare_coil: bool):
        # 1) Forged iron pole saddle-clamp band wrapping snugly around oak pole + 2 side bolt lugs & rivets!
        ring_pts = []
        for k in range(18):
            ang = 2.0 * math.pi * k / 18.0
            ring_pts.append((hx, hy_bl + math.cos(ang) * (pole_r + 0.55), pole_z + math.sin(ang) * (pole_r + 0.55)))
        b.tube_path(ring_pts, 0.78, m_iron, S_SINGLE, segs=8, cyclic=True)
        # Clamping bolt boss & dome rivets on top of band + forged underside clevis eye lug
        b.block((hx, hy_bl, pole_z + pole_r + 1.4), (3.0, 3.2, 2.2), m_iron, S_SINGLE, bevel_cm=0.22)
        b.cylinder((hx, hy_bl - 2.1, pole_z + pole_r + 1.4), (hx, hy_bl + 2.1, pole_z + pole_r + 1.4), 0.55, 0.55, m_iron, S_SINGLE, segs=8)
        b.block((hx, hy_bl, pole_z - pole_r - 1.5), (2.4, 2.8, 3.0), m_iron, S_SINGLE, bevel_cm=0.25)

        # 2) Forged iron swivel link ring hanging vertically from underside clevis boss!
        sw_z = pole_z - pole_r - 3.6
        b.torus((hx, hy_bl, sw_z), 1.85, 0.46, m_iron, S_SINGLE, axis="X", major_segs=16, minor_segs=7)

        # 3) Hand-forged heavy S-hook suspended directly inside swivel ring down to generous flared cradle!
        # Upper eye sits tightly inside swivel ring (Z = sw_z - 1.4), lower saddle cradle at Z = seat_z!
        z_top = sw_z - 1.4
        pts_s = [
            (hx - 1.4, hy_bl, z_top + 1.0),
            (hx - 1.6, hy_bl, z_top + 2.2),
            (hx,       hy_bl, z_top + 2.5),
            (hx + 1.4, hy_bl, z_top + 1.4),
            (hx + 0.9, hy_bl, z_top - 0.6),
            (hx,       hy_bl, z_top - 2.8),  # Forged central waist!
            (hx - 1.6, hy_bl, z_top - 5.2),
            (hx - 2.3, hy_bl, z_top - 7.5),
            (hx - 0.5, hy_bl, z_top - 9.2),  # Deep generous load-bearing cradle saddle!
            (hx + 1.8, hy_bl, z_top - 8.4),
            (hx + 2.6, hy_bl, z_top - 6.6),
            (hx + 2.2, hy_bl, z_top - 5.5),  # Curled forged keeper scroll tip!
        ]
        b.tube_path(pts_s, 0.62, m_iron, S_SINGLE, segs=8, cyclic=False)
        # Forged central decorative twist collar bead around waist of S-hook!
        b.block((hx, hy_bl, z_top - 2.8), (2.0, 2.0, 2.2), m_iron, S_SINGLE, rot_deg=(0.0, 0.0, 45.0), bevel_cm=0.25)

        seat_x = hx - 0.35
        seat_z = z_top - 8.55  # Exact inside cradle seat where SM_FC_DriedHangingFish loop eye (0,0,0) rests!
        if add_spare_coil:
            # Hook #8: Organic 3-loop draped coil of weathered braided hemp hanging naturally off the S-hook (ZERO stiff diamond!)
            for li, (r_off, y_off, drop_cm) in enumerate(((0.0, -0.5, 16.5), (0.35, 0.15, 18.2), (-0.3, 0.75, 15.2))):
                c_pts = []
                for k in range(28):
                    ang = 2.0 * math.pi * k / 28.0
                    # Natural gravity teardrop loop: pinches cleanly over S-hook at top, hangs rounded at bottom!
                    t_d = 0.5 * (1.0 - math.cos(ang))  # 0=top at hook seat, 1=bottom belly
                    lz = seat_z + 0.25 - t_d * drop_cm
                    lspan = (3.8 * math.sin(t_d * math.pi) ** 0.85 + 0.55) * (1.0 + 0.12 * li)
                    lx = seat_x + r_off + math.sin(ang) * lspan * 0.85
                    ly = hy_bl + y_off + math.sin(ang * 1.0) * 0.9 + math.cos(t_d * math.pi) * 0.35
                    c_pts.append((lx, ly, lz))
                b.tube_path(c_pts, 0.44, m_rope, S_SINGLE, segs=7, cyclic=True)
            # Small cinched whipping wrap holding the 3 spare loops together just below the hook!
            b.torus((seat_x, hy_bl + 0.1, seat_z - 3.6), 1.45, 0.42, m_rope, S_SINGLE, axis="Z", major_segs=14, minor_segs=6)
        else:
            hook_anchors_ue.append({
                "socket": f"Socket_M4_FishHook_{idx_num:02d}",
                "tier": tier_nm,
                "local_ue_cm": [round(seat_x, 2), round(-hy_bl, 2), round(seat_z, 2)],
            })

    for i_u, hx_u in enumerate((-68.0, -34.0, 0.0, 34.0, 68.0)):
        _add_blacksmith_hook_assembly(hx_u, 0.0, 170.0, 3.7, i_u + 1, "upper", add_spare_coil=False)
    for i_l, hx_l in enumerate((-50.0, 0.0, 50.0)):
        _add_blacksmith_hook_assembly(hx_l, -20.0, 120.0, 3.1, 6 + i_l, "lower", add_spare_coil=(i_l == 2))

    # --- Iron-Hooped Slanted Walnut Brine Drip Trough + Copper Drain Spout + Salt-Glazed Crock & Wooden Scoop ---
    tz = 49.0
    b.block((0.0, -5.0, tz), (168.0, 44.0, 3.6), m_plank, S_SINGLE, rot_deg=(0.0, 2.2, 0.0), bevel_cm=0.35, long_axis=0)
    for side_y, wy in ((-1.0, -25.8), (1.0, 15.8)):
        b.block((0.0, wy, tz + 6.5), (170.0, 3.4, 14.5), m_plank, S_SINGLE, rot_deg=(side_y * -14.0, 2.2, 0.0), bevel_cm=0.35, long_axis=0)
    for end_x in (-83.5, 83.5):
        b.block((end_x, -5.0, tz + 6.5 - (2.8 if end_x > 0 else -2.8)), (3.4, 46.5, 14.5), m_plank, S_SINGLE, bevel_cm=0.35, long_axis=1)
    for bx_s in (-60.0, 0.0, 60.0):
        b.block((bx_s, -5.0, tz - 1.6), (3.2, 46.0, 1.8), m_iron, S_SINGLE, bevel_cm=0.14)
        for sy_s in (-26.8, 16.8):
            b.block((bx_s, sy_s, tz + 6.5), (3.2, 1.6, 14.2), m_iron, S_SINGLE, bevel_cm=0.14)
    b.cylinder((83.0, -5.0, tz + 1.0), (96.0, -5.0, tz - 4.0), 2.1, 1.8, m_copper, S_SINGLE, segs=12)
    b.lathe_profile((58.0, -4.0, tz + 1.8),
                    [(8.5, 0.0), (11.2, 6.0), (11.6, 14.0), (9.8, 20.5), (10.5, 22.8), (8.6, 22.8), (7.8, 18.0)],
                    "GlazedStoneware", S_SINGLE, segs=18)
    b.cylinder((42.0, -9.0, tz + 2.8), (42.0, -9.0, tz + 5.0), 9.4, 9.0, m_plank, S_SINGLE, segs=16)
    b.cylinder((42.0, -9.0, tz + 5.0), (42.0, -9.0, tz + 8.0), 1.6, 2.2, m_plank, S_SINGLE, segs=10)
    b.beam((53.0, -2.0, tz + 21.0), (63.0, -5.0, tz + 30.0), 2.0, 1.4, m_plank, S_SINGLE, bevel_cm=0.25)

    b.add_collider((0.0, 0.0, 118.0), (236.0, 106.0, 236.0))
    return b.finalize_object(ground_mud_cm=30.0, ao_radius_m=0.42), _to_ue_colliders(b.colliders), hook_anchors_ue


# ==============================================================================
# 5. UPGRADED `SM_FC_DriedHangingFish` (SCULPTED 3-STRAND BRAIDED HEMP CLOVE-HITCH + EXACT HOOK PIVOT!)
# ==============================================================================
def _add_twisted_3strand_rope(bm: bmesh.types.BMesh, pts: list[Vector], radius_m: float, mat_idx: int,
                             segs: int = 10, cyclic: bool = False, twist_turns_per_m: float = 34.0):
    """Real sculpted 3-strand helical twisted hemp rope tube with high-frequency longitudinal UVs
    so T_StableRope_{BaseColor,NormalDX,ORM} fibers align cleanly along every braided strand!"""
    uv_lay = bm.loops.layers.uv.verify()
    n = len(pts)
    if n < 2:
        return
    rings = []
    arc_s = [0.0]
    for i in range(1, n):
        arc_s.append(arc_s[-1] + (pts[i] - pts[i - 1]).length)
    prev_n = None
    for i, p in enumerate(pts):
        if cyclic:
            t = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
        elif i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_n is None:
            ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.85 else Vector((1.0, 0.0, 0.0))
            nrm = ref.cross(t).normalized()
        else:
            nrm = (prev_n - t * prev_n.dot(t))
            nrm = nrm.normalized() if nrm.length > 1e-6 else Vector((1.0, 0.0, 0.0)).cross(t).normalized()
        prev_n = nrm
        bnrm = t.cross(nrm).normalized()
        s_dist = arc_s[i]
        twist_phase = s_dist * twist_turns_per_m * 2.0 * math.pi
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            # True 3-strand helical lobe profile (gives crisp silhouette & micro-shadow even up close!)
            lobe = 1.0 + 0.19 * math.cos(3.0 * a + twist_phase)
            r_loc = radius_m * lobe
            v = bm.verts.new(p + (nrm * math.cos(a) + bnrm * math.sin(a)) * r_loc)
            ring.append(v)
        rings.append(ring)

    cnt = n if cyclic else (n - 1)
    for i in range(cnt):
        r0 = rings[i]
        r1 = rings[(i + 1) % n]
        v0 = arc_s[i] * 26.0
        v1 = (arc_s[i] + (pts[(i + 1) % n] - pts[i]).length) * 26.0
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            f.smooth = True
            u0 = s / segs
            u1 = (s + 1) / segs
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_lay].uv = uv
    if not cyclic:
        f_a = bm.faces.new(rings[0][::-1]); f_a.material_index = mat_idx
        f_b = bm.faces.new(rings[-1]); f_b.material_index = mat_idx


def build_upgraded_dried_hanging_fish_r69() -> dict:
    """Rebuild `SM_FC_DriedHangingFish` with:
      - Exact pivot (0, 0, 0) = inner center of the hanging loop eye seated snugly inside the forged S-hook cradle
        (so C++ real-time wind/rain/player-wake pendulum physics swings strictly around the S-hook!)
      - Sculpted 3-strand helical twisted braided rope (4-turn clove-hitch around caudal wrist + tucked fisherman's
        cinch knot + loose braided tag ends + smooth rounded teardrop eye loop!)
      - Rope slot bound directly to `MI_FC_HempRope_Weathered` (approved T_StableRope_* weathered natural hemp!)"""
    bpy.ops.wm.open_mainfile(filepath=str(R5_FISH_BLEND))
    src_obj = next(o for o in bpy.data.objects if o.type == "MESH" and ("RiverTrout" in o.name or "Fish" in o.name))
    src_me = src_obj.data.copy()
    xs = [v.co.x for v in src_me.vertices]
    x_min, x_max = min(xs), max(xs)
    length_m = x_max - x_min

    bm_dry = bmesh.new()
    bm_dry.from_mesh(src_me)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    mat_dried = bpy.data.materials.new("MI_FC_RiverTrout_Dried_4K")
    mat_rope = bpy.data.materials.new("MI_FC_HempRope_Weathered")

    # Map horizontal fish (+X nose, -X tail) -> vertical tail-up hanging (-Z nose, +Z tail)!
    # Tail wrist sits at z_wrist = -0.118 m below S-hook pivot (0,0,0)!
    x_wrist = x_min + 0.165 * length_m
    z_wrist = -0.118
    for v in bm_dry.verts:
        ox, oy, oz = v.co.x, v.co.y, v.co.z
        t_body = max(0.0, min(1.0, (ox - x_min) / max(1e-5, length_m)))
        dry_y = oy * (0.82 + 0.12 * math.cos(t_body * math.pi))
        arch_x = 0.011 * math.sin(t_body * math.pi * 1.15)
        arch_y = 0.008 * math.sin(t_body * math.pi * 1.65)
        v.co = Vector((oz + arch_x, dry_y + arch_y, z_wrist - (ox - x_wrist)))
    for f in bm_dry.faces:
        f.material_index = 0
        f.smooth = True

    wrist_pts = [v.co for v in bm_dry.verts if abs(v.co.z - z_wrist) < 0.018]
    wx_c = 0.5 * (min(p.x for p in wrist_pts) + max(p.x for p in wrist_pts))
    wy_c = 0.5 * (min(p.y for p in wrist_pts) + max(p.y for p in wrist_pts))
    rx_w = max(0.013, 0.5 * (max(p.x for p in wrist_pts) - min(p.x for p in wrist_pts)) + 0.0038)
    ry_w = max(0.008, 0.5 * (max(p.y for p in wrist_pts) - min(p.y for p in wrist_pts)) + 0.0038)

    # 1) 4 Tight Sculpted 3-Strand Clove-Hitch Coils Biting Snugly Around Tail Peduncle!
    coil_pts = []
    n_coil = 76
    for i in range(n_coil):
        u = i / (n_coil - 1)
        ang = u * 4.0 * 2.0 * math.pi
        zc = z_wrist - 0.014 + u * 0.028
        # Slight hourglass cinch tighter in middle
        cinch = 1.0 - 0.06 * math.sin(u * math.pi)
        coil_pts.append(Vector((wx_c + math.cos(ang) * rx_w * cinch, wy_c + math.sin(ang) * ry_w * cinch, zc)))
    _add_twisted_3strand_rope(bm_dry, coil_pts, radius_m=0.0036, mat_idx=1, segs=10, cyclic=False)

    # 2) Tucked Fisherman's Cinch Knot + Short Frayed Tag End on Dorsal Edge of Tail Wrist!
    knot_pts = []
    for i in range(22):
        ang = 2.0 * math.pi * i / 22.0
        knot_pts.append(Vector((
            wx_c + rx_w * 0.88 + 0.0062 * math.cos(ang),
            wy_c + 0.0068 * math.sin(ang),
            z_wrist + 0.016 + 0.0052 * math.sin(ang * 2.0),
        )))
    _add_twisted_3strand_rope(bm_dry, knot_pts, radius_m=0.0042, mat_idx=1, segs=10, cyclic=True)
    # Natural tucked tag tail hanging down 3.2 cm from knot
    tag_pts = [
        Vector((wx_c + rx_w * 0.92, wy_c + 0.004, z_wrist + 0.014)),
        Vector((wx_c + rx_w * 1.15, wy_c + 0.010, z_wrist + 0.001)),
        Vector((wx_c + rx_w * 1.24, wy_c + 0.013, z_wrist - 0.014)),
        Vector((wx_c + rx_w * 1.18, wy_c + 0.015, z_wrist - 0.028)),
    ]
    _add_twisted_3strand_rope(bm_dry, tag_pts, radius_m=0.0032, mat_idx=1, segs=8, cyclic=False)

    # 3) Rising Double-Helix Twisted Suspension Stem + Smooth Rounded Hanging Eye Loop Seated at EXACT Pivot (0,0,0)!
    # Notice: loop top arch sits at Z = +0.0045 m so the S-hook cross-section (r=0.62 cm centered at Z=-0.002 m) passes
    # RIGHT THROUGH the open circular eye of the loop — 100% locked mechanical contact at pivot (0,0,0)!
    z_knot_top = z_wrist + 0.018
    z_eye_bot = -0.028
    # Two taut twisted cords rising from the knot up to the eye whipping collar (clearing tail fin cleanly!)
    for sgn in (-1.0, 1.0):
        stem_pts = []
        for k in range(18):
            t = k / 17.0
            twist_a = t * 2.5 * math.pi
            zs = z_knot_top + t * (z_eye_bot - z_knot_top)
            # Gently arcs around the tail fin tip toward central axis (0,0)
            cx = (wx_c + rx_w * 0.45) * (1.0 - t) + 0.009 * math.sin(t * math.pi)
            cy = wy_c * (1.0 - t)
            off_r = 0.0034 * (1.0 - 0.25 * t)
            stem_pts.append(Vector((cx + math.cos(twist_a) * off_r * sgn, cy + math.sin(twist_a) * off_r * sgn, zs)))
        _add_twisted_3strand_rope(bm_dry, stem_pts, radius_m=0.0032, mat_idx=1, segs=8, cyclic=False)

    # Tight 3-turn seizing collar just beneath the S-hook eye (Z = -0.029..-0.020 m)
    seize_pts = []
    for k in range(36):
        u = k / 35.0
        ang = u * 3.0 * 2.0 * math.pi
        seize_pts.append(Vector((math.cos(ang) * 0.0072, math.sin(ang) * 0.0072, -0.029 + u * 0.0095)))
    _add_twisted_3strand_rope(bm_dry, seize_pts, radius_m=0.0024, mat_idx=1, segs=8, cyclic=False)

    # Top open braided eye loop encircling the forged S-hook right around pivot (0, 0, 0)!
    # Loop lies in YZ plane (normal = X) so the S-hook spine (lying in XZ plane!) hooks STRAIGHT THROUGH the eye!
    eye_pts = []
    for k in range(28):
        ang = 2.0 * math.pi * k / 28.0
        # Elliptical teardrop eye: bottom at Z=-0.024 (in seizing collar), top arch at Z=+0.008 (cradled on S-hook!)
        ey = 0.0115 * math.sin(ang)
        ez = -0.008 + 0.016 * math.cos(ang)
        eye_pts.append(Vector((0.0, ey, ez)))
    _add_twisted_3strand_rope(bm_dry, eye_pts, radius_m=0.0035, mat_idx=1, segs=10, cyclic=True)

    bmesh.ops.triangulate(bm_dry, faces=bm_dry.faces[:])
    me_dry = bpy.data.meshes.new("SM_FC_DriedHangingFish")
    bm_dry.to_mesh(me_dry); bm_dry.free()
    me_dry.materials.append(mat_dried)
    me_dry.materials.append(mat_rope)
    obj_dry = bpy.data.objects.new("SM_FC_DriedHangingFish", me_dry)
    bpy.context.collection.objects.link(obj_dry)

    R69_FBX.mkdir(parents=True, exist_ok=True)
    dry_fbx = R69_FBX / "SM_FC_DriedHangingFish.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    obj_dry.select_set(True)
    bpy.context.view_layer.objects.active = obj_dry
    bpy.ops.export_scene.fbx(
        filepath=str(dry_fbx), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False,
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(R69_BLEND / "SM_FC_DriedHangingFish_R69.blend"))
    print(f"[R69-FISH-FBX] Exported SM_FC_DriedHangingFish | tris={len(me_dry.polygons)} | pivot=(0,0,0) locked to S-hook eye!", flush=True)
    return {
        "fbx": str(dry_fbx),
        "triangles": len(me_dry.polygons),
        "materials": ["MI_FC_RiverTrout_Dried_4K", "MI_FC_HempRope_Weathered"],
        "bounds_ue_cm": ue_bounds_cm(me_dry),
    }


# ==============================================================================
# 6. SELECTIVE RE-BAKE OF CABIN FIREPLACE MASONRY (`Set02_Cabin_ChimneyAndHearth` Restored + Wild!)
# ==============================================================================
def rebake_cabin_fireplace_set02_r69() -> dict:
    """Rebuild `SM_FC_FishingCabin` & `SM_FC_FishingCabin_Wild` w/ fixed 7-piece radial wedge-cut voussoir arch
    & full-depth ashlar cheeks, pack with exact R2/R3 margin=0.0006, selectively bake ONLY Set 1 (ChimneyAndHearth),
    and export updated 100% Opaque Nanite FBXs!"""
    out = {}
    jobs = [
        ("SM_FC_FishingCabin", False, {
            0: "Set01_Cabin_PlinthAndSteps", 1: "Set02_Cabin_ChimneyAndHearth",
            2: "Set03_Cabin_RoofSlates_East", 3: "Set04_Cabin_RoofSlates_WestVeranda",
            4: "Set05_Cabin_TimberFraming", 5: "Set06_Cabin_VerandaWood",
            6: "Set07_Cabin_PlasterWalls", 7: "Set08_Cabin_InteriorOakAndLoft",
            8: "Set09_Cabin_HeroDetailsHardware",
        }, "Set02_Cabin_ChimneyAndHearth"),
        ("SM_FC_FishingCabin_Wild", True, {
            0: "Wild_Set01_Cabin_PlinthAndSteps", 1: "Wild_Set02_Cabin_ChimneyAndHearth",
            2: "Wild_Set03_Cabin_RoofSlates_East", 3: "Wild_Set04_Cabin_RoofSlates_WestVeranda",
            4: "Wild_Set05_Cabin_TimberFraming", 5: "Wild_Set06_Cabin_VerandaWood",
            6: "Wild_Set07_Cabin_PlasterWalls", 7: "Wild_Set08_Cabin_InteriorOakAndLoft",
            8: "Wild_Set09_Cabin_HeroDetailsHardware", 12: "Set13_Wild_StormDebris",
        }, "Wild_Set02_Cabin_ChimneyAndHearth"),
    ]
    for nm, is_wild, out_map, chim_set_nm in jobs:
        obj, colls = build_fishing_cabin_r2(wild=is_wild)
        aud = audit_mesh_object(obj)
        print(f"[R69-CABIN] {nm:26s} | tris={aud['triangles']:6d} | open={aud['open_edges']} | non_man={aud['non_manifold']}", flush=True)
        assert aud["open_edges"] == 0 and aud["non_manifold"] == 0

        # Exact R2/R3 margin=0.0006 so Sets 0, 2..12 stay 100.00% bit-identical to existing 4K UE textures!
        fc_uv.generate_rectilinear_uvs_and_pack_sets(obj, margin=0.0006)

        old_tex = fc_uv.TEX4K_DIR
        fc_uv.TEX4K_DIR = R69_TEX4K
        try:
            fc_uv.bake_texture_set_4k(obj, 1, res=4096, ao_samples=16, out_set_name=chim_set_nm)
        finally:
            fc_uv.TEX4K_DIR = old_tex

        # Save Pure 4K preview blend for Fireplace Cycles QA (only Restored needed for Shot 1)
        if not is_wild:
            fc_uv.TEX4K_DIR = R2_TEX4K
            fc_uv.bind_pure_baked_4k_pbr(obj, set_name_override={})
            # Point Set02 slot at our newly baked R69 4K ChimneyAndHearth!
            for idx_m, m in enumerate(obj.data.materials):
                if m and "Set02_Cabin_ChimneyAndHearth" in m.name:
                    obj.data.materials[idx_m] = _make_pure_4k_mat("MI_FC_Set02_Cabin_ChimneyAndHearth_4K", R69_TEX4K / chim_set_nm, chim_set_nm)
            bpy.ops.wm.save_as_mainfile(filepath=str(R69_BLEND / f"{nm}_R69_Pure4K.blend"))

        # Rebuild clean Opaque-only Nanite FBX (keep LanternGlow on Restored, drop AntiqueGlass!)
        obj_fresh, _ = build_fishing_cabin_r2(wild=is_wild)
        fc_uv.generate_rectilinear_uvs_and_pack_sets(obj_fresh, margin=0.0006)
        me = obj_fresh.data
        bm = bmesh.new(); bm.from_mesh(me)
        sl = bm.faces.layers.int["fc_uv_set"]
        u_pack = bm.loops.layers.uv["UVMap"]

        glass_mat_indices = {i for i, m in enumerate(me.materials) if m and "AntiqueGlass" in m.name}
        glow_mat_indices = {i for i, m in enumerate(me.materials) if m and "LanternGlow" in m.name}
        drop_fs = [f for f in bm.faces if f.material_index in glass_mat_indices]
        if drop_fs:
            bmesh.ops.delete(bm, geom=drop_fs, context="FACES")

        used_sets = sorted({int(f[sl]) for f in bm.faces if int(f[sl]) >= 0})
        has_glow = any(f.material_index in glow_mat_indices for f in bm.faces)
        slot_names = [f"MI_FC_{out_map[si]}_4K" for si in used_sets]
        set_to_slot = {si: idx for idx, si in enumerate(used_sets)}
        glow_slot = len(slot_names) if has_glow else -1
        if has_glow:
            slot_names.append("Mat_FC_LanternGlow")

        for f in bm.faces:
            if f.material_index in glow_mat_indices and glow_slot >= 0:
                f.material_index = glow_slot
            else:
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
        fbx_out = R69_FBX / f"{nm}.fbx"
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
            "chimney_set": chim_set_nm,
            "colliders_ue": _to_ue_colliders(colls),
        }
        print(f"[R69-CABIN-FBX] Exported {nm} | tris={len(op_me.polygons)} | slots={len(slot_names)}", flush=True)
    return out


# ==============================================================================
# 7. STUDIO TRANSPARENT 1x4 ICON + 4-PANEL CYCLES AgX QA RENDERER
# ==============================================================================
def render_rod_1x4_icon_and_qa(hook_anchors_ue: list[dict]):
    R69_TILES.mkdir(parents=True, exist_ok=True)

    def _setup_cycles(rx: int, ry: int, samples: int, transparent: bool = False):
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type == "OPTIX")
        sc.cycles.device = "GPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
        sc.render.resolution_x = rx
        sc.render.resolution_y = ry
        sc.render.film_transparent = transparent
        sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
        sc.view_settings.view_transform = "AgX"
        try:
            sc.view_settings.look = "AgX - Medium High Contrast"
        except Exception:
            pass
        sc.view_settings.exposure = -0.20

    # --- A. Studio Transparent 1x4 Backpack Icon for `SM_FC_BambooFishingRod` (512x2048 -> trimmed 256x1024 RGBA) ---
    bpy.ops.wm.open_mainfile(filepath=str(R69_BLEND / "FishingRod_Bamboo_Pure4KPBR.blend"))
    _setup_cycles(512, 2048, 72, transparent=True)
    sc = bpy.context.scene
    w = bpy.data.worlds.new("RodStudio"); sc.world = w; w.use_nodes = True
    wnt = w.node_tree; wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = (0.72, 0.70, 0.66, 1.0); wbg.inputs["Strength"].default_value = 0.75
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])
    rod_ob = bpy.data.objects["SM_FC_BambooFishingRod"]
    # Slight graceful tilt & 3/4 turn showing the OPEN 6-SPOKE BRASS REEL FACE + TWIN IVORY CRANK KNOBS!
    rod_ob.rotation_euler = (math.radians(0.0), math.radians(-5.5), math.radians(156.0))
    # Crisp 3-point studio area lights
    for lnm, loc, rot, eng, col, sz in (
        ("Key",  ( 1.2, -1.8, 1.2), (math.radians(72), 0, math.radians(32)), 140.0, (1.0, 0.96, 0.90), 1.6),
        ("Rim",  (-1.0,  1.5, 1.6), (math.radians(65), 0, math.radians(215)), 110.0, (0.88, 0.94, 1.0), 1.4),
        ("Fill", (-1.1, -1.6, 0.2), (math.radians(95), 0, math.radians(-30)),  55.0, (0.95, 0.95, 0.98), 2.0),
    ):
        ld = bpy.data.lights.new(lnm, type="AREA"); ld.energy = eng; ld.color = col; ld.size = sz
        lo = bpy.data.objects.new(lnm, ld); lo.location = loc; lo.rotation_euler = rot
        bpy.context.collection.objects.link(lo)
    # Orthographic front camera framing full 228 cm rod vertically inside 1:4!
    cam_d = bpy.data.cameras.new("IconCam"); cam_d.type = "ORTHO"; cam_d.ortho_scale = 2.45
    cam_o = bpy.data.objects.new("IconCam", cam_d); bpy.context.collection.objects.link(cam_o)
    cam_o.location = (0.04, -2.5, 0.84)
    cam_o.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    sc.camera = cam_o
    sc.render.filepath = str(R69_TILES / "FishingRod_1x4_RawIcon.png")
    bpy.ops.render.render(write_still=True)

    # Also render Panel 3 Hero Macro close-up of reel + cork grip + bamboo ferrules + guides!
    _setup_cycles(1280, 820, 72, transparent=False)
    sc.view_settings.exposure = -0.15
    wbg.inputs["Color"].default_value = (0.055, 0.068, 0.082, 1.0); wbg.inputs["Strength"].default_value = 0.85
    rod_ob.rotation_euler = (0.0, math.radians(62.0), math.radians(-12.0))
    rod_ob.location = (-0.28, 0.0, 0.14)
    _shoot((-0.18, -0.78, 0.22), (0.08, 0.0, 0.14), 52.0, R69_TILES / "03_Hero_BambooRod_Macro.png")

    # --- B. Panel 1: Fireplace Wedge-Cut Voussoir Arch & Full-Depth Cheek Masonry Close-Up! ---
    bpy.ops.wm.open_mainfile(filepath=str(R69_BLEND / "SM_FC_FishingCabin_R69_Pure4K.blend"))
    _setup_cycles(1280, 820, 64, transparent=False)
    sc = bpy.context.scene
    w = bpy.data.worlds.new("FPW"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
    for lnm, loc, eng, col, rad in (
        ("RoomFill", (0.0, -0.8, 2.2), 180.0, (1.0, 0.92, 0.82), 0.75),
        ("HearthWarm", (0.0, -3.0, 0.9), 42.0, (1.0, 0.62, 0.28), 0.35),
    ):
        ld = bpy.data.lights.new(lnm, type="POINT"); ld.energy = eng; ld.color = col; ld.shadow_soft_size = rad
        lo = bpy.data.objects.new(lnm, ld); lo.location = loc; bpy.context.collection.objects.link(lo)
    _shoot((-0.78, -0.85, 1.72), (0.0, -3.05, 1.72), 34.0, R69_TILES / "01_Fireplace_Arch_Masonry.png")

    # --- C. Panel 2: Upgraded Indoor Rod Rack & True 3D Open-Mesh Landing Net! ---
    bpy.ops.wm.open_mainfile(filepath=str(R69_BLEND / "IntSet05_RodRackAndNet_Pure4KPBR.blend"))
    _setup_cycles(1280, 820, 64, transparent=False)
    sc = bpy.context.scene
    w = bpy.data.worlds.new("NetW"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.14, 0.13, 0.11, 1.0)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.65
    for lnm, loc, eng, col, rad in (
        ("Key", (0.7, -2.5, 2.5), 240.0, (1.0, 0.94, 0.86), 0.8),
        ("Rim", (2.6, -4.0, 2.6), 120.0, (0.82, 0.90, 1.0), 0.6),
    ):
        ld = bpy.data.lights.new(lnm, type="POINT"); ld.energy = eng; ld.color = col; ld.shadow_soft_size = rad
        lo = bpy.data.objects.new(lnm, ld); lo.location = loc; bpy.context.collection.objects.link(lo)
    # Aim directly at Landing Net 3D open mesh & bamboo rod reels on rack (X=2.14, Y=-3.02, Z=1.90)!
    _shoot((0.92, -2.18, 1.98), (2.14, -2.86, 1.78), 38.0, R69_TILES / "02_RodRack_Open3DLandingNet.png")

    # --- D. Panel 4: M4 Rack Forged Blacksmith S-Hooks + Weathered Braided Hemp Rope + Hanging Fish Macro! ---
    bpy.ops.wm.open_mainfile(filepath=str(R69_BLEND / "ExtSet01_FishDryingRack_Pure4KPBR.blend"))
    _setup_cycles(1280, 820, 64, transparent=False)
    sc = bpy.context.scene
    w = bpy.data.worlds.new("HookW"); sc.world = w; w.use_nodes = True
    wnt = w.node_tree; wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground"); wbg.inputs["Strength"].default_value = 0.55
    wsky = wnt.nodes.new("ShaderNodeTexSky"); wsky.sky_type = "MULTIPLE_SCATTERING"
    wsky.sun_elevation = math.radians(26.0); wsky.sun_rotation = math.radians(150.0)
    wnt.links.new(wsky.outputs["Color"], wbg.inputs["Color"]); wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    # Append upgraded SM_FC_DriedHangingFish onto hooks 1..5 & 6..7 and bind real dried trout + weathered T_StableRope!
    with bpy.data.libraries.load(str(R69_BLEND / "SM_FC_DriedHangingFish_R69.blend"), link=False) as (df, dt):
        dt.objects = ["SM_FC_DriedHangingFish"]
    f_proto = dt.objects[0]
    m_rope_src = fc_uv.build_source_pbr_material("PrevWeatheredHemp", "BraidedHempRope")
    r6_fish_tex = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R6_DoorYardFishUpgrade_20261218/FishProps/Textures4K")
    if (r6_fish_tex / "T_FC_RiverTrout_Dried_BC.png").is_file():
        m_fish_dry = bpy.data.materials.new("PrevDriedTrout"); m_fish_dry.use_nodes = True
        fnt = m_fish_dry.node_tree; fnt.nodes.clear()
        fo = fnt.nodes.new("ShaderNodeOutputMaterial"); fb = fnt.nodes.new("ShaderNodeBsdfPrincipled")
        tbc = fnt.nodes.new("ShaderNodeTexImage"); tbc.image = load_image_cached(r6_fish_tex / "T_FC_RiverTrout_Dried_BC.png", "sRGB")
        fb.inputs["Roughness"].default_value = 0.62
        fnt.links.new(tbc.outputs["Color"], fb.inputs["Base Color"]); fnt.links.new(fb.outputs["BSDF"], fo.inputs["Surface"])
    else:
        m_fish_dry = fc_uv.build_source_pbr_material("PrevDriedTrout", "CarvedHeartwoodOak")
    f_proto.data.materials[0] = m_fish_dry
    f_proto.data.materials[1] = m_rope_src
    for idx_h, hk in enumerate(hook_anchors_ue):
        hx_cm, hy_ue_cm, hz_cm = hk["local_ue_cm"]
        fob = f_proto.copy()
        bpy.context.collection.objects.link(fob)
        # Convert UE Y back to Blender Y = -hy_ue_cm!
        fob.location = (hx_cm * 0.01, -hy_ue_cm * 0.01, hz_cm * 0.01)
        fob.rotation_euler = (0.0, 0.0, math.radians([14, -22, 8, -16, 24, -12, 18][idx_h % 7]))

    _shoot((-0.15, -1.18, 1.50), (0.04, -0.02, 1.46), 48.0, R69_TILES / "04_M4_ForgedHooks_WeatheredRope_Macro.png")
    print("[R69-CYCLES] Rendered 1x4 Transparent Icon + 4 Hero Cycles AgX QA Tiles!", flush=True)


def main():
    fast_finish = "--fast-finish" in sys.argv
    R69_BLEND.mkdir(parents=True, exist_ok=True)
    R69_FBX.mkdir(parents=True, exist_ok=True)
    R69_ROD.mkdir(parents=True, exist_ok=True)
    R69_TEX4K.mkdir(parents=True, exist_ok=True)
    R69_REV.mkdir(parents=True, exist_ok=True)

    uv_stats = {}

    def _reuse_single(ob_name: str, cols_ue: list[dict], out_set_name: str, fbx_dir: Path, has_lods: bool = False):
        fbx_out = fbx_dir / f"{ob_name}.fbx"
        blend_p = R69_BLEND / f"{out_set_name}_Pure4KPBR.blend"
        bpy.ops.wm.open_mainfile(filepath=str(blend_p))
        me_s = bpy.data.objects[ob_name].data
        lods = [{"level": 0, "file": str(fbx_out), "triangles": len(me_s.polygons)}]
        if has_lods:
            for lvl in (1, 2):
                lods.append({"level": lvl, "file": str(fbx_dir / f"{ob_name}_LOD{lvl}.fbx"), "triangles": 0})
        print(f"[R69-FAST-REUSE] {ob_name:30s} | tris={len(me_s.polygons):6d}", flush=True)
        return {
            "opaque_fbx": str(fbx_out),
            "opaque_materials": [f"MI_FC_{out_set_name}_4K"],
            "triangles": len(me_s.polygons),
            "bounds_ue_cm": ue_bounds_cm(me_s),
            "colliders_ue": cols_ue,
            "uv_set": out_set_name,
            "lods": lods,
        }

    # 1. Standalone 1x4 Hero Split-Bamboo Fishing Rod (`SM_FC_BambooFishingRod`, 3 LODs + 4K PBR!)
    rod_ob, rod_cols = build_standalone_fishing_rod_r69()
    if fast_finish and (R69_ROD / "SM_FC_BambooFishingRod.fbx").is_file() and (R69_BLEND / "FishingRod_Bamboo_Pure4KPBR.blend").is_file():
        rod_rec = _reuse_single("SM_FC_BambooFishingRod", rod_cols, "FishingRod_Bamboo", R69_ROD, has_lods=True)
        uv_stats["FishingRod_Bamboo"] = {"reused": True}
    else:
        rod_rec, uv_stats["FishingRod_Bamboo"] = pack_bake_export_single_set(
            rod_ob, rod_cols, "FishingRod_Bamboo", R69_ROD, ground_ao=False, export_lods=True
        )

    # 2. Upgraded Indoor Rod Rack & True 3D Open-Mesh Landing Net (Restored & Wild, dedicated 4K sets!)
    rack_recs = {}
    for is_wild, sname in ((False, "IntSet05_RodRackAndNet"), (True, "Wild_IntSet05_RodRackAndNet")):
        ob_r, cols_r = build_upgraded_rod_and_gear_rack_r69(wild=is_wild)
        mname = ob_r.name
        if fast_finish and (R69_FBX / f"{mname}.fbx").is_file() and (R69_BLEND / f"{sname}_Pure4KPBR.blend").is_file():
            rack_recs[mname] = _reuse_single(mname, cols_r, sname, R69_FBX, has_lods=False)
            uv_stats[sname] = {"reused": True}
        else:
            rec_r, uv_stats[sname] = pack_bake_export_single_set(ob_r, cols_r, sname, R69_FBX, ground_ao=False)
            rack_recs[mname] = rec_r

    # 3. Upgraded M4 Fish Drying Rack (3-part forged blacksmith hooks & shackles + draped 3-loop spare hemp coil!)
    m4_ob, m4_cols, hook_anchors_ue = build_upgraded_m4_fish_drying_rack_r69()
    if fast_finish and (R69_FBX / "SM_FC_FishDryingRack.fbx").is_file() and (R69_BLEND / "ExtSet01_FishDryingRack_Pure4KPBR.blend").is_file():
        m4_rec = _reuse_single("SM_FC_FishDryingRack", m4_cols, "ExtSet01_FishDryingRack", R69_FBX, has_lods=False)
        uv_stats["ExtSet01_FishDryingRack"] = {"reused": True}
    else:
        m4_rec, uv_stats["ExtSet01_FishDryingRack"] = pack_bake_export_single_set(
            m4_ob, m4_cols, "ExtSet01_FishDryingRack", R69_FBX, ground_ao=True
        )

    # 4. Upgraded `SM_FC_DriedHangingFish` (3-strand twisted clove-hitch + approved weathered hemp + exact S-hook pivot!)
    fish_rec = build_upgraded_dried_hanging_fish_r69()

    # 5. Upgraded Cabin Fireplace Masonry (7-piece radial wedge-cut voussoir arch + full-depth cheeks -> selective Set 1!)
    cabin_recs = rebake_cabin_fireplace_set02_r69()

    # 6. Render Studio Transparent 1x4 Icon + 4-Panel Cycles AgX Showcase!
    render_rod_1x4_icon_and_qa(hook_anchors_ue)

    manifest = {
        "revision": "FishingCabin-R69-SceneRodHookPolish",
        "r69_sets": R69_SETS,
        "uv_stats": uv_stats,
        "fishing_rod": rod_rec,
        "rod_rack_meshes": rack_recs,
        "m4_drying_rack": m4_rec,
        "fish_hook_anchors_ue_cm": hook_anchors_ue,
        "dried_hanging_fish": fish_rec,
        "cabin_fireplace_meshes": cabin_recs,
        "rod_icon_png": str(PROD_ICON_DST),
    }
    mp = R69_ROOT / "r69_polish_manifest.json"
    mp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"R69_POLISH_BLENDER_OK manifest={mp}", flush=True)


if __name__ == "__main__":
    main()
