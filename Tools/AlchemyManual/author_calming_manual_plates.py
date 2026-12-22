"""Author the 2 new formal 《炼金手记》 V2 plates for 「定神熏香油 (calming_incense_oil)」:
  1) T_AlchPotion_calming_incense_oil.png    (512x1024 RGBA lossless — from formal V2 jade-wax bottle icon)
  2) T_AlchIllust_sunken_spring_iris.png     (512x512 RGBA lossless — Renaissance sepia pen-and-watercolor botanical etching
                                              synthesized directly from our exact 3D sculpted SM_HM_T3_SpringIris_V2_Master.blend!)

Outputs -> F:/FPSGAMEData/ArtProduction/AlchemyManual20261221/Textures/
QA Sheet -> F:/FPSGAMEData/ArtReviews/AlchemyManual20261221/CALMING_INCENSE_MANUAL_PLATES_QA.png

Modes:
  blender --background --python author_calming_manual_plates.py -- --mode render_passes
  python author_calming_manual_plates.py --mode compose
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

REPO_ROOT    = Path(r"D:/FPS3D/FPSGAME")
ICONS_DIR    = REPO_ROOT / "Content/ColdSteelData/Icons"
MASTER_BLEND = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/SunkenSpringIris/SM_HM_T3_SpringIris_V2_Master.blend")
TEX_DIR      = Path(r"F:/FPSGAMEData/ArtProduction/AlchemyManual20261221/Textures")
WORK_DIR     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/AlchemyManual20261221/SpringIrisEtching")
REV_DIR      = Path(r"F:/FPSGAMEData/ArtReviews/AlchemyManual20261221")

PASS_COLOR   = WORK_DIR / "pass_color.png"
PASS_SHADE   = WORK_DIR / "pass_shade.png"
PASS_NORMAL  = WORK_DIR / "pass_normal.png"
PASS_DEPTH   = WORK_DIR / "pass_depth.png"

OUT_IRIS     = TEX_DIR / "T_AlchIllust_sunken_spring_iris.png"
OUT_POTION   = TEX_DIR / "T_AlchPotion_calming_incense_oil.png"
OUT_QA       = REV_DIR / "CALMING_INCENSE_MANUAL_PLATES_QA.png"

for d in (TEX_DIR, WORK_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Stage 1 (Blender 5.1): Render 4 Aligned 1024x1024 Botanical Passes (Color, Shade, Normal, Depth)
# ---------------------------------------------------------------------------

def render_passes():
    import bpy
    from mathutils import Euler, Matrix, Vector

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    scene = bpy.context.scene
    ob = bpy.data.objects["SpringIris_V2_Hero"]

    # Gentle classic 11-deg diagonal herbalist specimen tilt so the bouquet fills a harmonious 1:1 square!
    ob.rotation_euler = Euler((0.0, math.radians(-11.0), math.radians(6.0)), "XYZ")
    bpy.context.view_layer.update()

    # Cycles GPU setup
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = True
        scene.cycles.device = "GPU"
    except Exception:
        pass

    scene.render.resolution_x = 1024
    scene.render.resolution_y = 1024
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    world = bpy.data.worlds.new("EtchingWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs["Strength"].default_value = 0.55
    scene.world = world

    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    lo = Vector([min(v[i] for v in pts) for i in range(3)])
    hi = Vector([max(v[i] for v in pts) for i in range(3)])
    ctr = (lo + hi) * 0.5
    span = hi - lo

    def add_light(name, pos, energy, sx, sy, rgb):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy; ld.color = rgb; ld.shape = "RECTANGLE"; ld.size = sx; ld.size_y = sy
        lo_o = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo_o)
        lo_o.location = ctr + Vector(pos)
        lo_o.rotation_euler = (ctr - lo_o.location).to_track_quat("-Z", "Y").to_euler()

    # Soft classic north-window studio lighting (carves gentle botanical forms for sepia cross-hatching!)
    add_light("KeyNW", (-1.1, -1.2, 0.9), 52.0, 0.9, 1.1, (1.00, 0.98, 0.94))
    add_light("FillE", ( 1.2, -1.0, -0.2), 18.0, 1.1, 1.1, (0.94, 0.96, 1.00))

    cam_d = bpy.data.cameras.new("EtchCam")
    cam_d.type = "ORTHO"
    cam_o = bpy.data.objects.new("EtchCam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o
    cam_o.location = Vector((ctr.x, lo.y - 1.50, ctr.z))
    cam_o.rotation_euler = (ctr - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    cam_d.ortho_scale = max(span.x, span.z) / 0.88

    # Pass 1: Lit Color RGBA (true botanical albedo + soft lighting)
    scene.render.filepath = str(PASS_COLOR)
    bpy.ops.render.render(write_still=True)

    # Pass 2: Neutral matte clay shading pass (pure form lighting for crisp Renaissance hatching!)
    orig_mat = ob.data.materials[0]
    m_clay = bpy.data.materials.new("EtchClay")
    m_clay.use_nodes = True
    nt_c = m_clay.node_tree
    nt_c.nodes.clear()
    out_c = nt_c.nodes.new("ShaderNodeOutputMaterial")
    bsdf_c = nt_c.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf_c.inputs["Base Color"].default_value = (0.88, 0.88, 0.88, 1.0)
    bsdf_c.inputs["Roughness"].default_value = 0.92
    nt_c.links.new(bsdf_c.outputs["BSDF"], out_c.inputs["Surface"])
    ob.data.materials[0] = m_clay
    scene.cycles.samples = 64
    scene.render.filepath = str(PASS_SHADE)
    bpy.ops.render.render(write_still=True)

    # Pass 3: World/Camera-Space Smooth Normal Pass (drives razor-sharp interior petal-fold & keel ink lines!)
    m_nrm = bpy.data.materials.new("EtchNormal")
    m_nrm.use_nodes = True
    nt = m_nrm.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    vtf = nt.nodes.new("ShaderNodeVectorTransform")
    vtf.vector_type = "NORMAL"
    vtf.convert_from = "WORLD"
    vtf.convert_to = "CAMERA"
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "MULTIPLY_ADD"
    mul.inputs[1].default_value = (0.5, 0.5, 0.5)
    mul.inputs[2].default_value = (0.5, 0.5, 0.5)
    nt.links.new(geo.outputs["Normal"], vtf.inputs["Vector"])
    nt.links.new(vtf.outputs["Vector"], mul.inputs[0])
    nt.links.new(mul.outputs["Vector"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    ob.data.materials[0] = m_nrm
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.render.filepath = str(PASS_NORMAL)
    bpy.ops.render.render(write_still=True)

    # Pass 4: Normalized Camera-Space Depth Pass (separates overlapping white petals cleanly!)
    m_dep = bpy.data.materials.new("EtchDepth")
    m_dep.use_nodes = True
    nt2 = m_dep.node_tree
    nt2.nodes.clear()
    out2 = nt2.nodes.new("ShaderNodeOutputMaterial")
    em2 = nt2.nodes.new("ShaderNodeEmission")
    cd = nt2.nodes.new("ShaderNodeCameraData")
    mr = nt2.nodes.new("ShaderNodeMapRange")
    # Camera is at lo.y - 1.50 looking +Y; object spans depth ~[1.50 .. 1.50 + span.y]
    mr.inputs["From Min"].default_value = 1.46
    mr.inputs["From Max"].default_value = 1.56 + max(span.y, 0.25)
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    nt2.links.new(cd.outputs["View Z Depth"], mr.inputs["Value"])
    nt2.links.new(mr.outputs["Result"], em2.inputs["Color"])
    nt2.links.new(em2.outputs["Emission"], out2.inputs["Surface"])
    ob.data.materials[0] = m_dep
    scene.render.image_settings.color_depth = "16"
    scene.render.filepath = str(PASS_DEPTH)
    bpy.ops.render.render(write_still=True)

    ob.data.materials[0] = orig_mat
    print(f"ETCHING_PASSES_OK=1 work={WORK_DIR}", flush=True)


# ---------------------------------------------------------------------------
# Stage 2 (System Python): Synthesize Authentic Renaissance Sepia Pen-and-Watercolor Plate
# ---------------------------------------------------------------------------

def smoothstep(e0: float, e1: float, x):
    import numpy as np
    t = np.clip((x - e0) / max(e1 - e0, 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def compose_plates():
    import numpy as np
    import cv2
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    # 1. Formal V2 Potion Plate: T_AlchPotion_calming_incense_oil.png (512x1024 RGBA)
    src_potion = ICONS_DIR / "calming_incense_oil.png"
    if not src_potion.exists():
        raise FileNotFoundError(f"Missing formal calming_incense_oil icon: {src_potion}")
    im_pot = Image.open(src_potion).convert("RGBA")
    if im_pot.size != (512, 1024):
        im_pot = im_pot.resize((512, 1024), Image.Resampling.LANCZOS)
    im_pot.save(OUT_POTION, compress_level=3)

    # 2. Load 1024x1024 aligned Blender passes for Sunken Spring Iris Renaissance Etching
    col_rgba = np.asarray(Image.open(PASS_COLOR).convert("RGBA"), dtype=np.float32) / 255.0
    shd_rgba = np.asarray(Image.open(PASS_SHADE).convert("RGBA"), dtype=np.float32) / 255.0
    nrm_rgba = np.asarray(Image.open(PASS_NORMAL).convert("RGBA"), dtype=np.float32) / 255.0
    dep_raw  = cv2.imread(str(PASS_DEPTH), cv2.IMREAD_UNCHANGED)
    if dep_raw is None:
        raise FileNotFoundError(f"Missing depth pass: {PASS_DEPTH}")
    dep = dep_raw[:, :, 0].astype(np.float32) / (65535.0 if dep_raw.dtype == np.uint16 else 255.0)

    H, W = col_rgba.shape[:2]
    alpha = col_rgba[:, :, 3]
    col   = col_rgba[:, :, :3]
    shade = (0.299 * shd_rgba[:, :, 0] + 0.587 * shd_rgba[:, :, 1] + 0.114 * shd_rgba[:, :, 2])
    nrm   = nrm_rgba[:, :, :3]

    # --- A. Warm Antique Renaissance Botanical Watercolor Wash ---
    # Gently soften micro-CG highlights via edge-preserving bilateral filter (simulates translucent pigment washes!)
    col_u8 = np.clip(col * 255.0, 0, 255).astype(np.uint8)
    wash = cv2.bilateralFilter(col_u8, d=9, sigmaColor=24, sigmaSpace=14).astype(np.float32) / 255.0

    # Harmonize palette to match T_AlchIllust_alchemy_silverleaf_essence / compound_stabilizer:
    # Airy luminous parchment-ivory petals, fresh muted herbal sage-green leaves, warm sunlit honey-gold beards!
    lum = 0.299 * wash[:, :, 0] + 0.587 * wash[:, :, 1] + 0.114 * wash[:, :, 2]
    # Keep vibrant translucent botanical watercolor pigment (brighten dark leaves into fresh sage watercolor!)
    wash = np.power(np.clip(wash, 0.0, 1.0), 0.78)
    wash = wash * 0.90 + lum[:, :, None] * 0.10
    warm_glaze = np.array([1.03, 1.01, 0.925], dtype=np.float32)
    wash = np.clip(wash * warm_glaze[None, None, :], 0.0, 1.0)
    wash = np.clip(wash * 0.84 + 0.14, 0.0, 1.0)

    # Subtle watercolor paper granulation & wet-edge pigment pooling
    rng = np.random.default_rng(20261221)
    gran_lo = cv2.resize(rng.random((64, 64), dtype=np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    gran_hi = cv2.resize(rng.random((220, 220), dtype=np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    gran = 0.65 * gran_lo + 0.35 * gran_hi
    wash *= (0.93 + 0.11 * gran[:, :, None])

    # Wet-edge slight pigment concentration right inside petal/leaf edges
    a_blur = cv2.GaussianBlur(alpha, (11, 11), 2.8)
    edge_pool = np.clip((alpha - a_blur) * 2.2, 0.0, 1.0)
    wash *= (1.0 - 0.10 * edge_pool[:, :, None])
    wash = np.clip(wash, 0.0, 1.0)

    # --- B. Razor-Sharp Hand-Drawn Dark Sepia Dip-Pen Outlines (Silhouette + Depth Jump + Normal Creases!) ---
    # 1. Outer silhouette ink outline (clean, continuous, ~2.2px at 1024 -> crisp ~1.2px at 512!)
    a_mask = (alpha > 0.35).astype(np.float32)
    dil = cv2.dilate(a_mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    ero = cv2.erode(a_mask,  cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    sil_edge = np.clip(dil - ero, 0.0, 1.0)
    sil_edge = cv2.GaussianBlur(sil_edge, (3, 3), 0.7)

    # 2. Interior Depth-Jump edges (separates front fall from stem, inner standards from falls, bud from bracts!)
    d_gx = cv2.Sobel(dep, cv2.CV_32F, 1, 0, ksize=3)
    d_gy = cv2.Sobel(dep, cv2.CV_32F, 0, 1, ksize=3)
    d_mag = np.sqrt(d_gx * d_gx + d_gy * d_gy) * a_mask
    depth_edge = smoothstep(0.022, 0.095, d_mag)

    # 3. Interior Normal-Crease edges (petal ruffles, central keels, golden beard border, spathe folds!)
    n_mag = np.zeros((H, W), dtype=np.float32)
    for c in range(3):
        nx = cv2.Sobel(nrm[:, :, c], cv2.CV_32F, 1, 0, ksize=3)
        ny = cv2.Sobel(nrm[:, :, c], cv2.CV_32F, 0, 1, ksize=3)
        n_mag += nx * nx + ny * ny
    n_mag = np.sqrt(n_mag) * cv2.erode(a_mask, np.ones((3, 3), np.float32))
    normal_edge = smoothstep(0.24, 0.72, n_mag)

    # 4. Subtle Botanical Petal Vein & Leaf Midrib Hairline Ink (from color luminance gradient inside petals/leaves!)
    c_lum = 0.299 * col[:, :, 0] + 0.587 * col[:, :, 1] + 0.114 * col[:, :, 2]
    c_gx = cv2.Sobel(c_lum, cv2.CV_32F, 1, 0, ksize=3)
    c_gy = cv2.Sobel(c_lum, cv2.CV_32F, 0, 1, ksize=3)
    c_mag = np.sqrt(c_gx * c_gx + c_gy * c_gy) * cv2.erode(a_mask, np.ones((5, 5), np.float32))
    vein_ink = smoothstep(0.055, 0.22, c_mag) * 0.58

    # Combine all pen ink contours with organic slight dip-pen pressure modulation
    pen_pressure = 0.80 + 0.30 * gran_lo
    contour_ink = np.clip(np.maximum.reduce([sil_edge * 0.96, depth_edge * 0.92, normal_edge * 0.78, vein_ink]) * pen_pressure, 0.0, 1.0)

    # --- C. Authentic Renaissance Copperplate Diagonal Sepia Cross-Hatching in Shadows ---
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    # Slight organic hand-drawn wobble along hatching lines
    wob = (cv2.resize(rng.random((48, 48), dtype=np.float32), (W, H), interpolation=cv2.INTER_CUBIC) - 0.5) * 4.5
    # Primary hatching at ~36 deg (spacing ~7.5 px at 1024 -> fine crisp hairlines at 512!)
    coord1 = (xx * math.cos(math.radians(36)) + yy * math.sin(math.radians(36)) + wob) / 7.2
    hatch1 = np.power(np.maximum(0.0, np.cos(coord1 * math.tau)), 14.0)
    # Secondary cross-hatch at ~-48 deg ONLY in deepest core shadows!
    coord2 = (xx * math.cos(math.radians(-48)) + yy * math.sin(math.radians(-48)) - wob * 0.8) / 8.0
    hatch2 = np.power(np.maximum(0.0, np.cos(coord2 * math.tau)), 16.0)

    # Darkness from clean clay shading pass: keep bright white petals CLEAN & AIRY watercolor;
    # apply crisp Renaissance pen hatching ONLY in true recessed shadows & leaf troughs!
    shadow_mid  = smoothstep(0.46, 0.22, shade) * a_mask
    shadow_deep = smoothstep(0.28, 0.10, shade) * a_mask
    hatch_ink = np.clip((hatch1 * shadow_mid * 0.50 + hatch2 * shadow_deep * 0.36) * pen_pressure, 0.0, 0.62)

    # --- D. Composite Sepia Ink over Watercolor Wash ---
    # Antique iron-gall / sepia ink color matching existing Alchemy Manual etchings (#312114)!
    sepia_ink = np.array([0.192, 0.132, 0.082], dtype=np.float32)
    total_ink = np.clip(np.maximum(contour_ink, hatch_ink), 0.0, 0.96)
    final_rgb = wash * (1.0 - total_ink[:, :, None]) + sepia_ink[None, None, :] * total_ink[:, :, None]

    # Output alpha = union of botanical silhouette + outer contour ink stroke
    final_a = np.clip(np.maximum(alpha, sil_edge * 0.95), 0.0, 1.0)

    # Tight bounding-box crop & center cleanly inside 512x512 RGBA (92% fill matching companion 512x512 etchings!)
    ys, xs = np.where(final_a > 0.06)
    pad = 12
    x0, x1 = max(0, int(xs.min()) - pad), min(W, int(xs.max()) + pad)
    y0, y1 = max(0, int(ys.min()) - pad), min(H, int(ys.max()) + pad)
    rgba_u8 = np.dstack([
        np.clip(np.round(final_rgb[y0:y1, x0:x1] * 255.0), 0, 255),
        np.clip(np.round(final_a[y0:y1, x0:x1] * 255.0), 0, 255),
    ]).astype(np.uint8)
    pil_crop = Image.fromarray(rgba_u8, mode="RGBA")
    cw, ch = pil_crop.size
    sc = (512 * 0.93) / max(cw, ch)
    nw, nh = max(1, int(round(cw * sc))), max(1, int(round(ch * sc)))
    resized = pil_crop.resize((nw, nh), Image.Resampling.LANCZOS)
    # Gentle unsharp mask matching author_alchemy_manual_assets.py line 142!
    r_rgb = resized.convert("RGB").filter(ImageFilter.UnsharpMask(radius=0.9, percent=75, threshold=3))
    sharpened = Image.merge("RGBA", (*r_rgb.split(), resized.split()[3]))
    out_512 = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    out_512.paste(sharpened, ((512 - nw) // 2, (512 - nh) // 2))
    out_512.save(OUT_IRIS, compress_level=3)

    # 3. Side-by-Side Parchment Style Cohesion QA Board!
    # Compare: [High-Pure Base] | [NEW Sunken Spring Iris Etching] | [Compound Stabilizer] | [NEW Calming Incense Oil V2 Bottle]
    W_qa, H_qa = 1660, 560
    sheet = Image.new("RGB", (W_qa, H_qa), (24, 22, 20))
    draw = ImageDraw.Draw(sheet)
    font_p = REPO_ROOT / "Content/UI/CookingManual/Fonts/LXGWWenKai-Medium.ttf"
    f_hdr = ImageFont.truetype(str(font_p), 28) if font_p.exists() else ImageFont.load_default()
    f_lbl = ImageFont.truetype(str(font_p), 21) if font_p.exists() else ImageFont.load_default()
    draw.text((28, 16), "《炼金手记》V2 定神熏香油新增插画与药瓶版画风格一致性审片板", font=f_hdr, fill=(238, 208, 138))

    cards = [
        (TEX_DIR / "T_AlchIllust_alchemy_pure_base_fluid.png",     "既有：高纯调配基液", (360, 360)),
        (OUT_IRIS,                                                  "新增：圣泉白鸢尾（钢笔水彩）", (360, 360)),
        (TEX_DIR / "T_AlchIllust_alchemy_compound_stabilizer.png",  "既有：复合稳定剂", (360, 360)),
        (OUT_POTION,                                                "新增：定神熏香油（V2 药瓶）", (220, 420)),
    ]
    x_cur = 28
    for p_img, lbl, (tw, th) in cards:
        cw_box = 380 if tw > 250 else 320
        card = Image.new("RGB", (cw_box, 440), (242, 230, 204))
        if p_img.exists():
            im_c = Image.open(p_img).convert("RGBA")
            im_c.thumbnail((tw, th), Image.Resampling.LANCZOS)
            card.paste(im_c, ((cw_box - im_c.width) // 2, (440 - im_c.height) // 2), im_c)
        sheet.paste(card, (x_cur, 64))
        draw.rectangle((x_cur, 64, x_cur + cw_box, 504), outline=(120, 96, 60), width=2)
        draw.text((x_cur + cw_box // 2, 528), lbl, font=f_lbl, fill=(224, 214, 196), anchor="mm")
        x_cur += cw_box + 22
    sheet.save(OUT_QA, compress_level=3)
    print(f"CALMING_MANUAL_PLATES_OK=1 iris={OUT_IRIS} potion={OUT_POTION} qa={OUT_QA}", flush=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    mode = args[args.index("--mode") + 1] if "--mode" in args else "compose"
    if mode == "render_passes":
        render_passes()
    elif mode == "compose":
        compose_plates()
    else:
        raise ValueError(f"Unknown mode: {mode}")


if __name__ == "__main__":
    main()
