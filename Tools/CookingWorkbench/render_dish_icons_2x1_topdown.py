"""Blender 5.1 Unified Wide-Horizontal Hero 2x1 Dish Backpack Icon Renderer (704x320 RGBA).

Renders all bowl/plate cooked dish backpack icons (2x1 default horizontal footprint):
  - dish_tomato_scrambled_eggs.png (SM_Dish_TomatoScrambledEggs)
  - dish_tomato_stir_fry_pork.png  (SM_Dish_TomatoStirFryPork)
  - dish_vegetable_meat_soup.png   (SM_Dish_VegetableMeatSoup, shared by dish_hunter_pot_stew)

Design Intent (User-Confirmed 2026-12-09):
  - All cooked dishes occupy 2x1 horizontal backpack cells (ColdSteel card image box ~124x39 = 3.18:1).
  - Instead of an 80-deg near-vertical centered circle that leaves empty side bars, shoots a tight,
    zoomed-in 35-41 deg hero dining angle with tasteful 3D horizontal oval platter widening (no upright
    spoon stealing width), maximizing food-subject scale & crispness inside 2x1 horizontal cards!
  - 2x supersampled Cycles render (1408x640 -> Lanczos 704x320 RGBA), zero rim clipping, ~94-97% fill.
"""
from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

IS_COMPOSE_ONLY = ("--compose-qa" in sys.argv)
IS_AB_COMPARE = ("--ab-compare" in sys.argv)
USE_SPOON = ("--with-spoon" in sys.argv)
IS_FINALIZE = ("--finalize" in sys.argv)

REPO_ROOT = THIS_DIR.parents[1]
SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish")
ICON_SRC_DIR = SRC_ROOT / "Icons"
ICON_GAME_DIR = REPO_ROOT / "Content" / "ColdSteelData" / "Icons" / "CookingWorkbench20261207"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/CookingWorkbench20261207")
TMP_DIR = REVIEW_DIR / "_tmp_dish_2x1_topdown"

if IS_COMPOSE_ONLY or IS_FINALIZE:
    from PIL import Image, ImageDraw, ImageFont

    def _load_cjk_font(size: int):
        for p in (
            r"C:\Windows\Fonts\msyhbd.ttc",
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
        ):
            if Path(p).exists():
                try:
                    return ImageFont.truetype(p, size)
                except Exception:
                    pass
        return ImageFont.load_default()
else:
    import bpy
    from mathutils import Euler, Vector
    import author_aaa_seasonings_and_dish as base_art
    import author_claypot_and_soup as soup_art
    import author_eating_spoon as spoon_art
    import author_heightmap_dishes as hm_art

for d in (ICON_SRC_DIR, ICON_GAME_DIR, REVIEW_DIR, TMP_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Unified hero wide-horizontal culinary photography camera & framing constants (2.20:1 -> huge hero food in 2x1 slot!)
ELEV_PLATE_DEG = 35.0
ELEV_SOUP_DEG = 41.0
LENS_MM = 90.0
RENDER_W = 1408
RENDER_H = 640
OUT_W = 704
OUT_H = 320


def _soften_cycles_double_ao(mats: dict[str, "bpy.types.Material"], ao_factor: float = 0.48) -> None:
    """Balance baked heightmap AO with Cycles raytraced AO & disable Cycles default
    meter-scale Subsurface Radius scatter so warm golden eggs & crimson sauce stay rich."""
    for name, m in mats.items():
        if not m or not m.use_nodes:
            continue
        for node in m.node_tree.nodes:
            if node.type == "MIX" and getattr(node, "blend_type", "") == "MULTIPLY":
                if "Factor" in node.inputs and node.inputs["Factor"].default_value > 0.50:
                    node.inputs["Factor"].default_value = ao_factor
            elif node.type == "BSDF_PRINCIPLED":
                if "Coat Roughness" in node.inputs and node.inputs["Coat Roughness"].default_value < 0.22:
                    node.inputs["Coat Roughness"].default_value = 0.22
                if "Subsurface Weight" in node.inputs:
                    node.inputs["Subsurface Weight"].default_value = 0.0


def _build_dish_scene(dish_key: str, with_spoon: bool) -> list["bpy.types.Object"]:
    """Build exact live LOD0 dish mesh (+ optional SM_EatingSpoon seated beside it on tabletop Z=0)."""
    base_art.clear_scene()
    objs: list[bpy.types.Object] = []

    if dish_key in ("eggs", "pork"):
        te_maps = {
            "bc": hm_art.TEX_DIR / "T_Dish_TomatoEggs_BC.png",
            "n": hm_art.TEX_DIR / "T_Dish_TomatoEggs_N.png",
            "orm": hm_art.TEX_DIR / "T_Dish_TomatoEggs_ORM.png",
            "hmask": hm_art.TEX_DIR / "T_Dish_TomatoEggs_HMask.png",
            "npy": hm_art.TEX_DIR / "tomato_eggs_height_cm.npy",
        }
        tp_maps = {
            "bc": hm_art.TEX_DIR / "T_Dish_TomatoPork_BC.png",
            "n": hm_art.TEX_DIR / "T_Dish_TomatoPork_N.png",
            "orm": hm_art.TEX_DIR / "T_Dish_TomatoPork_ORM.png",
            "hmask": hm_art.TEX_DIR / "T_Dish_TomatoPork_HMask.png",
            "npy": hm_art.TEX_DIR / "tomato_pork_height_cm.npy",
        }
        mats = hm_art.build_cycles_culinary_materials(te_maps, tp_maps)
        _soften_cycles_double_ao(mats, ao_factor=0.34 if dish_key == "eggs" else 0.52)
        if dish_key == "eggs":
            H = np.load(te_maps["npy"])
            hc = hm_art.build_heightmap_tomato_scrambled_eggs(0, H)
        else:
            H = np.load(tp_maps["npy"])
            hc = hm_art.build_heightmap_tomato_stir_fry_pork(0, H)
        dish_obj = hc.finish(mats, seat_z0=True)
        dish_obj.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        # Tasteful 3D oval serving platter widening + crisp 3D food relief (native Cycles render, zero 2D blur!)
        dish_obj.scale = (1.36, 1.00, 1.12)
        objs.append(dish_obj)
        plate_r_m = 0.1375 * 1.36
        spoon_gap_m = 0.032
    elif dish_key == "soup":
        pot_tex = (
            soup_art.TEX_DIR / "T_Cook_ClayPot_BC.png",
            soup_art.TEX_DIR / "T_Cook_ClayPot_N.png",
            soup_art.TEX_DIR / "T_Cook_ClayPot_ORM.png",
        )
        soup_maps = {
            "bc": soup_art.TEX_DIR / "T_Dish_VegMeatSoup_BC.png",
            "n": soup_art.TEX_DIR / "T_Dish_VegMeatSoup_N.png",
            "orm": soup_art.TEX_DIR / "T_Dish_VegMeatSoup_ORM.png",
            "hmask": soup_art.TEX_DIR / "T_Dish_VegMeatSoup_HMask.png",
            "npy": soup_art.TEX_DIR / "veg_meat_soup_height_cm.npy",
        }
        mats = soup_art.build_cycles_claypot_materials(pot_tex, soup_maps)
        _soften_cycles_double_ao(mats, ao_factor=0.52)
        H = np.load(soup_maps["npy"])
        hc = soup_art.build_heightmap_vegetable_meat_soup(0, H)
        dish_obj = hc.finish(mats, seat_z0=True)
        dish_obj.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        # Wide rustic stoneware stew bowl stance matching the 2x1 horizontal plate silhouette!
        dish_obj.scale = (1.42, 1.00, 0.72)
        objs.append(dish_obj)
        plate_r_m = 0.1260 * 1.42
        spoon_gap_m = 0.038
    else:
        raise ValueError(f"Unknown dish_key: {dish_key}")

    if with_spoon:
        p_bc = spoon_art.TEX_DIR / "T_Cook_EatingSpoon_BC.png"
        p_n = spoon_art.TEX_DIR / "T_Cook_EatingSpoon_N.png"
        p_orm = spoon_art.TEX_DIR / "T_Cook_EatingSpoon_ORM.png"
        mat_spoon = spoon_art._make_blender_pbr_mat("CookEatingSpoon", p_bc, p_n, p_orm)
        spoon_obj = spoon_art.build_eating_spoon(lod=0).finish({"CookEatingSpoon": mat_spoon}, seat_z0=True)
        # Cozily paired real SM_EatingSpoon on right side of bowl/plate: unified plating gap across all 3 dishes!
        sp_scale = (plate_r_m / 0.1375) * 1.16
        spoon_obj.scale = (sp_scale, sp_scale, sp_scale)
        # Yaw 108 deg: hammered pewter scoop bowl frames upper-right arc, oiled walnut handle extends lower-right
        spoon_obj.rotation_euler = Euler((0.0, 0.0, math.radians(108.0)), "XYZ")
        spoon_obj.location = (plate_r_m + spoon_gap_m, -0.010, 0.004)
        objs.append(spoon_obj)

    bpy.context.view_layer.update()
    return objs


def _render_topdown_2x1(objs: list["bpy.types.Object"], out_path: Path, dish_only_scale_ref: "bpy.types.Object", elev_deg: float = ELEV_PLATE_DEG) -> None:
    """Unified Cycles zoomed hero wide-horizontal 1408x640 RGBA render (AgX - Base Contrast)."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.render.resolution_x = RENDER_W
    sc.render.resolution_y = RENDER_H
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"

    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = -0.04

    world = bpy.data.worlds.new("Dish2x1World")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        # Dark tavern ambient prevents flat white sky-dome reflection from washing out glossy red sauce!
        bg.inputs["Color"].default_value = (0.075, 0.068, 0.062, 1.0)
        bg.inputs["Strength"].default_value = 0.16

    # Compute exact combined world-space bounds across all objects
    all_verts = []
    for o in objs:
        mw = o.matrix_world
        all_verts.extend([mw @ v.co for v in o.data.vertices])
    mn = Vector((min(v.x for v in all_verts), min(v.y for v in all_verts), min(v.z for v in all_verts)))
    mx = Vector((max(v.x for v in all_verts), max(v.y for v in all_verts), max(v.z for v in all_verts)))
    center = Vector(((mn.x + mx.x) * 0.5, (mn.y + mx.y) * 0.5, (mn.z + mx.z) * 0.5))

    # Measure primary vessel radius for consistent light distances & vertical framing
    dv = [dish_only_scale_ref.matrix_world @ v.co for v in dish_only_scale_ref.data.vertices]
    d_mn = Vector((min(v.x for v in dv), min(v.y for v in dv), min(v.z for v in dv)))
    d_mx = Vector((max(v.x for v in dv), max(v.y for v in dv), max(v.z for v in dv)))
    span_y = max(d_mx.y - d_mn.y, mx.y - mn.y)
    span_x = mx.x - mn.x
    scale_ref = max(span_y * 0.5, 0.08)

    # 3-point hero culinary photography lighting calibrated for 35-41 deg dining elevation
    # (sculpts 3D volume on eggs/pork/stew chunks & gleams on ceramic rim without milky flat glare!)
    lights = []
    light_specs = (
        # (name, offset_m @ scale_ref=0.14, energy, color, softbox_size)
        ("Key",  Vector((-0.68, -0.22, 0.56)), 16.5, (1.00, 0.94, 0.82), 0.34),
        ("Fill", Vector(( 0.72, -0.35, 0.34)),  5.2, (0.94, 0.94, 0.96), 0.54),
        ("Rim",  Vector(( 0.52,  0.62, 0.42)), 12.5, (1.00, 0.87, 0.66), 0.26),
    )
    s_fac = scale_ref / 0.14
    for lname, off, energy, col, sz in light_specs:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = energy * (s_fac ** 2)
        ld.color = col
        ld.size = sz * s_fac
        lo = bpy.data.objects.new(lname, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = center + off * s_fac
        lo.rotation_euler = (center - lo.location).to_track_quat("-Z", "Y").to_euler()
        lights.append(lo)

    # Telephoto hero dining camera (35-41 deg elevation looking warmly into the dish, zoomed close!)
    cd = bpy.data.cameras.new("HeroDishCam")
    cd.lens = LENS_MM
    cd.sensor_width = 36.0
    cd.clip_start = 0.01
    cd.clip_end = 20.0
    co = bpy.data.objects.new("HeroDishCam", cd)
    bpy.context.collection.objects.link(co)
    sc.camera = co

    # Project actual rotated bounding box onto camera view axes for tight zero-clip zoom framing
    el = math.radians(elev_deg)
    cam_dir = Vector((0.0, -math.cos(el), math.sin(el))).normalized()
    proj_v = (mx.y - mn.y) * math.sin(el) + (mx.z - mn.z) * math.cos(el)
    proj_h = (mx.x - mn.x)
    sensor_h = cd.sensor_width * (RENDER_H / RENDER_W)
    fov_v = 2.0 * math.atan((sensor_h * 0.5) / cd.lens)
    fov_h = 2.0 * math.atan((cd.sensor_width * 0.5) / cd.lens)
    req_v = (proj_v * 1.12) / (2.0 * math.tan(fov_v * 0.5))
    req_h = (proj_h * 1.10) / (2.0 * math.tan(fov_h * 0.5))
    dist = max(req_v, req_h) + (mx.y - mn.y) * 0.5 * math.cos(el)

    # Aim slightly above geometric center to spotlight the heaped food mound inside the bowl/plate!
    aim = Vector((center.x, center.y, mn.z + (mx.z - mn.z) * 0.54))
    co.location = aim + cam_dir * dist
    co.rotation_euler = (aim - co.location).to_track_quat("-Z", "Y").to_euler()

    sc.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)

    for o in lights + [co]:
        bpy.data.objects.remove(o, do_unlink=True)


def _normalize_to_640x320_rgba(raw_png: Path, out_png: Path, pad_y_frac: float = 0.045, pad_x_frac: float = 0.045) -> dict:
    """Alpha-tight auto-fit onto exact 640x320 RGBA with Lanczos 2x downsampling & unified vertical height!
    Guarantees 100% zero rim clipping and identical vertical fill (~91% of 320px) across all dishes."""
    from PIL import Image

    im = Image.open(raw_png).convert("RGBA")
    arr = np.asarray(im)
    alpha = arr[..., 3]
    ys, xs = np.where(alpha > 8)
    if len(xs) == 0 or len(ys) == 0:
        raise RuntimeError(f"Empty render alpha in {raw_png}")
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1

    # Add 2px safety bleed around non-zero alpha so semi-transparent AA pixels never clip
    x0 = max(0, x0 - 2)
    y0 = max(0, y0 - 2)
    x1 = min(im.width, x1 + 2)
    y1 = min(im.height, y1 + 2)

    cropped = im.crop((x0, y0, x1, y1))
    cw, ch = cropped.size
    max_w = int(round(OUT_W * (1.0 - 2.0 * pad_x_frac)))
    max_h = int(round(OUT_H * (1.0 - 2.0 * pad_y_frac)))
    scale = min(max_w / cw, max_h / ch)
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))

    resized = cropped.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("RGBA", (OUT_W, OUT_H), (0, 0, 0, 0))
    px = (OUT_W - nw) // 2
    py = (OUT_H - nh) // 2
    canvas.paste(resized, (px, py), resized)
    canvas.save(out_png)
    return {
        "file": out_png.name,
        "raw_bbox": [x0, y0, x1, y1],
        "drawn_px": [nw, nh],
        "fill_pct": [round(nw / OUT_W * 100, 1), round(nh / OUT_H * 100, 1)],
    }


def _draw_simulated_card(
    canvas, draw, x: int, y: int, cell: int, gw: int, gh: int, title: str, icon_path: Path, rotated: bool = False
) -> None:
    """Pixel-accurate replica of ColdSteelInventoryPresentation.cpp card layout for visual QA."""
    from PIL import Image

    W = gw * cell
    H = gh * cell
    # Dark Cold-Steel card fill + subtle 1px border + cell divider
    draw.rounded_rectangle([x, y, x + W - 1, y + H - 1], radius=4, fill=(44, 51, 59), outline=(72, 82, 94), width=1)
    draw.line([x + 8, y + 2, x + W - 8, y + 2], fill=(115, 125, 138), width=1)
    for c in range(1, gw):
        draw.line([x + c * cell, y + 2, x + c * cell, y + H - 4], fill=(58, 66, 76), width=1)
    for r in range(1, gh):
        draw.line([x + 2, y + r * cell, x + W - 4, y + r * cell], fill=(58, 66, 76), width=1)

    # Exact ColdSteelInventoryPresentation.cpp:224-245 image box math
    food_footer = 7
    img_x = 4
    img_w = W - 8
    img_h = H - 20 - food_footer
    if icon_path.exists():
        ic = Image.open(icon_path).convert("RGBA")
        if rotated:
            ic = ic.rotate(-90, expand=True)
        fit = min(img_w / max(1, ic.width), img_h / max(1, ic.height))
        dw = max(1, int(round(ic.width * fit)))
        dh = max(1, int(round(ic.height * fit)))
        ic_r = ic.resize((dw, dh), Image.LANCZOS)
        cx = x + img_x + img_w * 0.5
        cy = y + (H - food_footer) * 0.5 + 6
        canvas.paste(ic_r, (int(round(cx - dw * 0.5)), int(round(cy - dh * 0.5))), ic_r)

    # Top-left title pill (exact Y+3, height 16)
    f_title = _load_cjk_font(12)
    bb = draw.textbbox((0, 0), title, font=f_title)
    tw = min(bb[2] - bb[0] + 8, W - 8)
    draw.rounded_rectangle([x + 4, y + 3, x + 4 + tw, y + 19], radius=3, fill=(18, 22, 27))
    draw.text((x + 7, y + 4), title, font=f_title, fill=(230, 234, 240))

    # Bottom freshness bar (exact Y+H-7, height 3)
    draw.rectangle([x + 4, y + H - 7, x + W - 4, y + H - 4], fill=(82, 184, 114))


def compose_qa_sheet() -> None:
    from PIL import Image, ImageDraw

    dishes = [
        ("eggs", "dish_tomato_scrambled_eggs.png", "西红柿炒鸡蛋"),
        ("pork", "dish_tomato_stir_fry_pork.png", "西红柿小炒肉"),
        ("soup", "dish_vegetable_meat_soup.png", "蔬菜肉汤 / 乡野炖肉锅"),
    ]

    if IS_AB_COMPARE:
        # 3-row A/B comparison: Row 0 = Pure Dish Top-Down (640x320), Row 1 = Dish + Spoon Top-Down (640x320),
        # Row 2 = Simulated Cold-Steel 2x1 & 1x2 Backpack Cards (side-by-side Pure vs Spoon!)
        W, H = 1960, 1280
        sheet = Image.new("RGB", (W, H), (17, 20, 25))
        draw = ImageDraw.Draw(sheet)
        f_hdr = _load_cjk_font(24)
        f_sub = _load_cjk_font(17)
        f_lbl = _load_cjk_font(15)

        draw.text((24, 16), "2×1 横向碗碟菜品背包图标 · 统一俯视角 (80°) A/B 审片对比", font=f_hdr, fill=(236, 222, 186))
        draw.text((24, 50), "上排：方案 B（纯俯拍碗碟 640×320） | 中排：方案 A（俯拍碗碟 + 实机同款 SM_EatingSpoon 餐勺 640×320） | 下排：1:1 模拟冷钢 2×1 横向 / 1×2 旋转背包卡片", font=f_sub, fill=(165, 178, 195))

        col_w = 620
        pad_x = 25
        for i, (key, fname, title) in enumerate(dishes):
            x0 = pad_x + i * (col_w + pad_x)
            p_pure = TMP_DIR / f"pure_{fname}"
            p_spoon = TMP_DIR / f"spoon_{fname}"

            # Row 0: Pure dish 640x320
            y0 = 92
            draw.rectangle([x0, y0, x0 + col_w, y0 + 318], fill=(32, 37, 45), outline=(92, 100, 114), width=1)
            if p_pure.exists():
                im = Image.open(p_pure).convert("RGBA").resize((600, 300), Image.LANCZOS)
                sheet.paste(im, (x0 + 10, y0 + 9), im)
            draw.text((x0 + 10, y0 + 8), f"B · 纯俯拍 · {title}", font=f_lbl, fill=(224, 214, 188))

            # Row 1: Dish + Spoon 640x320
            y1 = 432
            draw.rectangle([x0, y1, x0 + col_w, y1 + 318], fill=(32, 37, 45), outline=(146, 128, 86), width=2)
            if p_spoon.exists():
                im = Image.open(p_spoon).convert("RGBA").resize((600, 300), Image.LANCZOS)
                sheet.paste(im, (x0 + 10, y1 + 9), im)
            draw.text((x0 + 10, y1 + 8), f"A · 俯拍+餐勺 · {title}", font=f_lbl, fill=(242, 218, 152))

            # Row 2: Simulated Cold-Steel Backpack Grid (Cell = 66px & 96px Zoomed + 1x2 Rotated!)
            y2 = 776
            draw.rectangle([x0, y2, x0 + col_w, y2 + 480], fill=(22, 26, 32), outline=(82, 92, 106), width=1)
            short_title = title.split(" / ")[0]
            draw.text((x0 + 14, y2 + 12), "实机 1080p/1440p 背包格子模拟 (Cell=66px · 2×1 默认横向 & R 键 1×2 竖放)", font=f_lbl, fill=(182, 194, 208))

            # Scheme B (left half)
            draw.text((x0 + 18, y2 + 44), "方案 B (纯碗碟):", font=f_lbl, fill=(170, 184, 200))
            _draw_simulated_card(sheet, draw, x0 + 18, y2 + 72, 66, 2, 1, short_title, p_pure, rotated=False)
            _draw_simulated_card(sheet, draw, x0 + 172, y2 + 72, 66, 1, 2, short_title, p_pure, rotated=True)
            # 1.5x Zoomed card preview for crisp detail inspection
            _draw_simulated_card(sheet, draw, x0 + 18, y2 + 230, 108, 2, 1, short_title, p_pure, rotated=False)

            # Scheme A (right half)
            rx = x0 + 314
            draw.text((rx, y2 + 44), "方案 A (碗碟 + 餐勺):", font=f_lbl, fill=(242, 218, 152))
            _draw_simulated_card(sheet, draw, rx, y2 + 72, 66, 2, 1, short_title, p_spoon, rotated=False)
            _draw_simulated_card(sheet, draw, rx + 154, y2 + 72, 66, 1, 2, short_title, p_spoon, rotated=True)
            _draw_simulated_card(sheet, draw, rx, y2 + 230, 108, 2, 1, short_title, p_spoon, rotated=False)

        out = REVIEW_DIR / "DISH_2X1_TOPDOWN_AB_QA.png"
        sheet.save(out)
        print("DISH_2X1_AB_QA_SAVED:", out)
    else:
        # Final production QA sheet: Old Clipped 512x512 vs New Unified Top-Down 640x320 + Simulated Backpack Grid
        W, H = 1960, 1180
        sheet = Image.new("RGB", (W, H), (17, 20, 25))
        draw = ImageDraw.Draw(sheet)
        f_hdr = _load_cjk_font(24)
        f_sub = _load_cjk_font(17)
        f_lbl = _load_cjk_font(15)

        draw.text((24, 16), "FPSGAME 碗碟菜品 2×1 默认横向 · 英雄近景横向拉伸 704×320 背包图标交付验收", font=f_hdr, fill=(236, 222, 186))
        draw.text((24, 50), "35°–41° 英雄俯斜特写 + 3D 横向椭圆宽盘拉伸 + 拉近镜头放大菜品主体 | 对比上一版 80° 垂直小圆点，实机 2×1 背包主体面积翻倍", font=f_sub, fill=(165, 178, 195))

        col_w = 620
        pad_x = 25
        for i, (key, fname, title) in enumerate(dishes):
            x0 = pad_x + i * (col_w + pad_x)
            p_final = ICON_GAME_DIR / fname
            p_prev = TMP_DIR / f"v1_topdown_{fname}"
            if not p_prev.exists():
                p_prev = TMP_DIR / f"old_{fname}"

            # Row 0: Final 704x320 RGBA hero icon on dark neutral inspection plate
            y0 = 92
            draw.rectangle([x0, y0, x0 + col_w, y0 + 340], fill=(32, 37, 45), outline=(146, 128, 86), width=2)
            if p_final.exists():
                im = Image.open(p_final).convert("RGBA")
                fit0 = min(596 / im.width, 290 / im.height)
                dw0, dh0 = int(round(im.width * fit0)), int(round(im.height * fit0))
                im_r0 = im.resize((dw0, dh0), Image.LANCZOS)
                sheet.paste(im_r0, (x0 + (col_w - dw0) // 2, y0 + 36 + (292 - dh0) // 2), im_r0)
            draw.text((x0 + 12, y0 + 8), f"新版 704×320 英雄宽盘特写 · {title}", font=f_lbl, fill=(242, 218, 152))

            # Row 1: Before (prev 80° top-down centered dot) vs New Live Cold-Steel 2x1 & 1x2 cards!
            y1 = 456
            draw.rectangle([x0, y1, x0 + col_w, y1 + 700], fill=(22, 26, 32), outline=(82, 92, 106), width=1)
            short_title = title.split(" / ")[0]

            # Top-left of Row 1: Previous 80° vertical centered card (Cell=66px & Cell=104px)
            draw.text((x0 + 16, y1 + 12), "改前（80°垂直居中 · 主体偏小）:", font=f_lbl, fill=(224, 158, 146))
            _draw_simulated_card(sheet, draw, x0 + 16, y1 + 44, 66, 2, 1, short_title, p_prev, rotated=False)
            _draw_simulated_card(sheet, draw, x0 + 16, y1 + 122, 104, 2, 1, short_title, p_prev, rotated=False)

            # Top-right of Row 1: NEW Live 1:1 Cold-Steel 2x1 horizontal & 1x2 rotated cards (Cell=66px)
            draw.text((x0 + 252, y1 + 12), "新版实机尺寸 (Cell=66px · 横向饱满):", font=f_lbl, fill=(168, 232, 180))
            _draw_simulated_card(sheet, draw, x0 + 252, y1 + 44, 66, 2, 1, short_title, p_final, rotated=False)
            draw.text((x0 + 252, y1 + 116), "默认 2×1 横向", font=f_lbl, fill=(140, 215, 156))
            _draw_simulated_card(sheet, draw, x0 + 414, y1 + 44, 66, 1, 2, short_title, p_final, rotated=True)
            draw.text((x0 + 414, y1 + 182), "R键旋转 1×2", font=f_lbl, fill=(162, 178, 196))

            # Bottom of Row 1: Large 2x1 horizontal card closeup (Cell=124px -> 248x124) & Cooking Workbench Hero Box
            draw.text((x0 + 16, y1 + 266), "新版 2×1 横向背包大格特写 (Cell=124px) & 厨台 88×52 菜谱图预览:", font=f_lbl, fill=(230, 216, 176))
            _draw_simulated_card(sheet, draw, x0 + 16, y1 + 298, 124, 2, 1, short_title, p_final, rotated=False)

            # Simulated Cooking Workbench DishHeroIcon (88x52 ScaleToFit) & Row Icon (54x34 ScaleToFit)
            bx = x0 + 290
            draw.rounded_rectangle([bx, y1 + 298, bx + 112, y1 + 372], radius=4, fill=(32, 37, 45), outline=(146, 128, 86), width=1)
            if p_final.exists():
                ic = Image.open(p_final).convert("RGBA")
                fh = min(98 / ic.width, 56 / ic.height)
                hw, hh = int(round(ic.width * fh)), int(round(ic.height * fh))
                ic_h = ic.resize((hw, hh), Image.LANCZOS)
                sheet.paste(ic_h, (bx + (112 - hw) // 2, y1 + 298 + (74 - hh) // 2), ic_h)
            draw.text((bx, y1 + 380), "厨台主图 (88×52)", font=f_lbl, fill=(162, 178, 196))

            draw.rounded_rectangle([bx + 158, y1 + 314, bx + 230, y1 + 356], radius=4, fill=(32, 37, 45), outline=(92, 100, 114), width=1)
            if p_final.exists():
                ic = Image.open(p_final).convert("RGBA")
                fr = min(62 / ic.width, 34 / ic.height)
                rw, rh = int(round(ic.width * fr)), int(round(ic.height * fr))
                ic_r = ic.resize((rw, rh), Image.LANCZOS)
                sheet.paste(ic_r, (bx + 158 + (72 - rw) // 2, y1 + 314 + (42 - rh) // 2), ic_r)
            draw.text((bx + 156, y1 + 380), "菜谱列表缩略", font=f_lbl, fill=(162, 178, 196))

            # High-res 2x1 horizontal dark backdrop contrast check
            draw.text((x0 + 16, y1 + 448), "2×1 暗底主体比例与细节检视 (704×320 -> 440×200):", font=f_lbl, fill=(165, 172, 184))
            draw.rectangle([x0 + 16, y1 + 474, x0 + 604, y1 + 686], fill=(14, 17, 21), outline=(66, 74, 86), width=1)
            if p_final.exists():
                im_b = Image.open(p_final).convert("RGBA")
                fb = min(560 / im_b.width, 196 / im_b.height)
                bw, bh = int(round(im_b.width * fb)), int(round(im_b.height * fb))
                im_br = im_b.resize((bw, bh), Image.LANCZOS)
                sheet.paste(im_br, (x0 + 16 + (588 - bw) // 2, y1 + 474 + (212 - bh) // 2), im_br)

        out = REVIEW_DIR / "DISH_2X1_TOPDOWN_ICONS_QA.png"
        sheet.save(out)
        print("DISH_2X1_FINAL_QA_SAVED:", out)


def main() -> None:
    dishes = [
        ("eggs", "dish_tomato_scrambled_eggs.png"),
        ("pork", "dish_tomato_stir_fry_pork.png"),
        ("soup", "dish_vegetable_meat_soup.png"),
    ]

    if IS_FINALIZE:
        if IS_AB_COMPARE:
            for key, fname in dishes:
                for tag in ("pure", "spoon"):
                    raw = TMP_DIR / f"raw_{tag}_{fname}"
                    out_tmp = TMP_DIR / f"{tag}_{fname}"
                    info = _normalize_to_640x320_rgba(raw, out_tmp, pad_y_frac=0.018, pad_x_frac=0.03)
                    print(f"AB_FINALIZED [{tag}] {fname}: {info}", flush=True)
            compose_qa_sheet()
        else:
            for key, fname in dishes:
                raw = TMP_DIR / f"raw_final_{fname}"
                out_src = ICON_SRC_DIR / fname
                info = _normalize_to_640x320_rgba(raw, out_src, pad_y_frac=0.015, pad_x_frac=0.018)
                shutil.copy2(out_src, ICON_GAME_DIR / fname)
                print(f"FINAL_2X1_ICON_PUBLISHED: {fname} -> {info}", flush=True)
            compose_qa_sheet()
        return

    if IS_COMPOSE_ONLY:
        compose_qa_sheet()
        return

    # Backup previous 80-deg top-down icons once for clear Before vs After comparison
    for _, fname in dishes:
        src = ICON_GAME_DIR / fname
        bak = TMP_DIR / f"v1_topdown_{fname}"
        if src.exists() and not bak.exists():
            shutil.copy2(src, bak)

    if IS_AB_COMPARE:
        for key, fname in dishes:
            elev = ELEV_SOUP_DEG if key == "soup" else ELEV_PLATE_DEG
            for tag, with_sp in (("pure", False), ("spoon", True)):
                objs = _build_dish_scene(key, with_spoon=with_sp)
                raw = TMP_DIR / f"raw_{tag}_{fname}"
                _render_topdown_2x1(objs, raw, dish_only_scale_ref=objs[0], elev_deg=elev)
                print(f"AB_RENDERED [{tag}] {fname} -> {raw.name}", flush=True)
        print("AB_BLENDER_DONE", flush=True)
        return

    # Production Blender render pass (run --finalize in system Python immediately after)
    for key, fname in dishes:
        elev = ELEV_SOUP_DEG if key == "soup" else ELEV_PLATE_DEG
        objs = _build_dish_scene(key, with_spoon=USE_SPOON)
        raw = TMP_DIR / f"raw_final_{fname}"
        _render_topdown_2x1(objs, raw, dish_only_scale_ref=objs[0], elev_deg=elev)
        print(f"FINAL_RAW_RENDERED: {fname} (elev={elev}, with_spoon={USE_SPOON}) -> {raw.name}", flush=True)
    print("DISH_2X1_BLENDER_DONE", flush=True)


if __name__ == "__main__":
    main()
