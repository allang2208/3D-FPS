"""Render transparent RGBA hero left-profile of M4 Frost Arcane Receiver+Handguard ONLY in Blender Cycles,
then composite the native 1254x1254 FramedFirearms Gunsmith medallion icon + 512x512 raw part icon!
Run part 1 with Blender: blender -b --python-exit-code 1 Master.blend -P render_framed_icon.py -- --render
Run part 2 with Python:  python render_framed_icon.py --compose
"""
import sys
from pathlib import Path

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213")
TEX_DIR = PROD / "Textures"
REVIEWS = Path(r"F:\FPSGAMEData\ArtReviews\M4FrostArcane_20261213")
REVIEWS.mkdir(parents=True, exist_ok=True)
RAW_ICON = REVIEWS / "BlenderPreview" / "07_icon_transparent_left.png"

ROOT = Path(r"D:\FPS3D\FPSGAME")
ICON_BASE_DIR = ROOT / "Content/ColdSteelData/AttachmentIcons20260913"
ICON_FRAMED_DIR = ICON_BASE_DIR / "FramedFirearms"
TEMPLATE_FRAME = ICON_FRAMED_DIR / "ue_akm_receiver_iron_sturgeon_red_ridge.png"

if "--render" in sys.argv:
    import bpy
    from mathutils import Vector

    scene = bpy.context.scene

    def load_img(path: Path, colorspace: str):
        im = bpy.data.images.load(str(path), check_existing=True)
        im.colorspace_settings.name = colorspace
        return im

    def build_pbr(short_name: str):
        mat = bpy.data.materials.new(f"IconPBR_{short_name}")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        t_bc = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = load_img(TEX_DIR / f"T_M4Frost_{short_name}_BC.png", "sRGB")
        t_r = nt.nodes.new("ShaderNodeTexImage"); t_r.image = load_img(TEX_DIR / f"T_M4Frost_{short_name}_R.png", "Non-Color")
        t_n = nt.nodes.new("ShaderNodeTexImage"); t_n.image = load_img(TEX_DIR / f"T_M4Frost_{short_name}_N.png", "Non-Color")
        t_m = nt.nodes.new("ShaderNodeTexImage"); t_m.image = load_img(TEX_DIR / f"T_M4Frost_{short_name}_Mask.png", "Non-Color")
        sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_m.outputs["Color"], sep.inputs["Color"])
        sep_n = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_n.outputs["Color"], sep_n.inputs["Color"])
        inv_g = nt.nodes.new("ShaderNodeMath"); inv_g.operation = "SUBTRACT"; inv_g.inputs[0].default_value = 1.0
        nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
        comb_n = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
        nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
        nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
        nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 1.15
        nt.links.new(comb_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Metallic"])
        nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        bsdf.inputs["Emission Color"].default_value = (0.14, 0.78, 1.00, 1.0)
        em_mul = nt.nodes.new("ShaderNodeMath"); em_mul.operation = "MULTIPLY"; em_mul.inputs[1].default_value = 2.4
        nt.links.new(t_m.outputs["Alpha"], em_mul.inputs[0])
        nt.links.new(em_mul.outputs["Value"], bsdf.inputs["Emission Strength"])
        return mat

    m_body = build_pbr("Body")
    m_hg = build_pbr("Handguard")

    m_emit = bpy.data.materials.new("Icon_Emit"); m_emit.use_nodes = True
    nt = m_emit.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.34, 0.85, 1.0)
    bsdf.inputs["Emission Color"].default_value = (0.08, 0.56, 1.00, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 4.2
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    m_crys = bpy.data.materials.new("Icon_Crys"); m_crys.use_nodes = True
    nt = m_crys.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    t_fr = nt.nodes.new("ShaderNodeTexImage"); t_fr.image = load_img(TEX_DIR / "T_M4Frost_Crystal_Fracture.png", "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t_fr.outputs["Color"], sep.inputs["Color"])
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.42
    add_v = nt.nodes.new("ShaderNodeMath"); add_v.operation = "ADD"
    nt.links.new(lw.outputs["Facing"], add_v.inputs[0]); nt.links.new(sep.outputs["Green"], add_v.inputs[1])
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.08; cr.color_ramp.elements[0].color = (0.02, 0.22, 0.78, 1.0)
    cr.color_ramp.elements[1].position = 0.88; cr.color_ramp.elements[1].color = (0.42, 0.92, 1.00, 1.0)
    nt.links.new(add_v.outputs["Value"], cr.inputs["Fac"])
    bsdf.inputs["Base Color"].default_value = (0.02, 0.20, 0.68, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.28; bsdf.inputs["Roughness"].default_value = 0.05
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 3.2
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        sl = ob.get("slot", "")
        ob.data.materials.clear()
        if sl == "M_M4Frost_Emissive":
            ob.data.materials.append(m_emit)
        elif sl == "M_M4Frost_Crystal":
            ob.data.materials.append(m_crys)
        elif sl == "Keymod_material_001":
            ob.data.materials.append(m_hg)
        else:
            ob.data.materials.append(m_body)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -1.05

    world = bpy.data.worlds.new("IconStudio")
    scene.world = world
    world.use_nodes = True
    wn, wl = world.node_tree.nodes, world.node_tree.links
    wn.clear()
    w_out = wn.new("ShaderNodeOutputWorld")
    w_bg = wn.new("ShaderNodeBackground")
    w_tc = wn.new("ShaderNodeTexCoord")
    w_wave = wn.new("ShaderNodeTexWave"); w_wave.wave_type = "BANDS"; w_wave.bands_direction = "Z"; w_wave.inputs["Scale"].default_value = 3.0
    wl.new(w_tc.outputs["Generated"], w_wave.inputs["Vector"])
    w_ramp = wn.new("ShaderNodeValToRGB")
    w_ramp.color_ramp.elements[0].position = 0.25; w_ramp.color_ramp.elements[0].color = (0.04, 0.06, 0.10, 1.0)
    w_ramp.color_ramp.elements[1].position = 0.85; w_ramp.color_ramp.elements[1].color = (0.65, 0.78, 0.95, 1.0)
    wl.new(w_wave.outputs["Fac"], w_ramp.inputs["Fac"])
    wl.new(w_ramp.outputs["Color"], w_bg.inputs["Color"])
    w_bg.inputs["Strength"].default_value = 0.85
    wl.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA"); ld.energy = energy; ld.size = size; ld.color = color
        lo = bpy.data.objects.new(name, ld); lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(lo)

    ctr = Vector((0.0, -0.18, 0.055))
    add_area("Key", (0.48, -0.62, 0.54), ctr, 34, 0.72, (0.86, 0.94, 1.0))
    add_area("RimTop", (0.10, -0.18, 0.82), ctr, 68, 0.90, (0.72, 0.90, 1.0))
    add_area("FillLow", (0.48, 0.25, -0.42), ctr, 16, 0.85, (0.55, 0.80, 1.0))

    cam_d = bpy.data.cameras.new("IconCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 0.50
    cam_o = bpy.data.objects.new("IconCam", cam_d)
    cam_o.location = Vector((0.85, -0.185, 0.058))
    cam_o.rotation_euler = (Vector((0.0, -0.185, 0.052)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o
    RAW_ICON.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(RAW_ICON)
    bpy.ops.render.render(write_still=True)
    print("RENDERED_TRANSPARENT_ICON:", RAW_ICON)

elif "--compose" in sys.argv:
    import numpy as np
    from PIL import Image, ImageFilter

    rgba = Image.open(RAW_ICON).convert("RGBA")
    arr = np.array(rgba)
    ys, xs = np.nonzero(arr[..., 3] > 24)
    if len(xs) == 0:
        raise RuntimeError("Empty alpha mask on transparent icon render!")
    pad = 12
    crop = rgba.crop((max(0, int(xs.min()) - pad), max(0, int(ys.min()) - pad),
                      min(rgba.width, int(xs.max()) + pad), min(rgba.height, int(ys.max()) + pad)))

    # 1) Save 512x512 raw transparent part icon
    raw_canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    sc_r = min(470.0 / crop.width, 470.0 / crop.height)
    cw, ch = max(1, int(crop.width * sc_r)), max(1, int(crop.height * sc_r))
    raw_fit = crop.resize((cw, ch), Image.Resampling.LANCZOS)
    raw_canvas.paste(raw_fit, ((512 - cw) // 2, (512 - ch) // 2), raw_fit)
    raw_out = ICON_BASE_DIR / "ue_m4a1_receiver_m4a1_frost_arcane_system.png"
    raw_canvas.save(raw_out)

    # 2) Composite native 1254x1254 FramedFirearms medallion with deep sapphire-frost woven backdrop!
    tpl = Image.open(TEMPLATE_FRAME).convert("RGBA")
    W, H = tpl.size
    cx, cy = W * 0.5, H * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    rr = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    inner_r = W * 0.378

    plate = np.zeros((H, W, 4), dtype=np.float32)
    t_rad = np.clip(rr / inner_r, 0.0, 1.0)
    diag = np.sin((xx + yy) * 0.35) * 2.5 + np.sin((xx - yy) * 0.12) * 1.5
    # Deep glacial cryo-sapphire circular background matching Frost Arcane theme!
    plate[..., 0] = np.clip(14.0 + (1.0 - t_rad ** 1.5) * 20.0 + diag, 8, 48)
    plate[..., 1] = np.clip(26.0 + (1.0 - t_rad ** 1.5) * 34.0 + diag, 14, 78)
    plate[..., 2] = np.clip(44.0 + (1.0 - t_rad ** 1.4) * 58.0 + diag, 22, 120)
    plate[..., 3] = 255.0

    tpl_arr = np.array(tpl, dtype=np.float32)
    inside_mask = np.clip((inner_r - rr) / 4.0, 0.0, 1.0)[..., None]
    base_med = tpl_arr * (1.0 - inside_mask) + plate * inside_mask
    med_im = Image.fromarray(np.clip(base_med, 0, 255).astype(np.uint8), "RGBA")

    target_w = int(inner_r * 1.88)
    sc_m = min(target_w / crop.width, (inner_r * 1.32) / crop.height)
    mw, mh = max(1, int(crop.width * sc_m)), max(1, int(crop.height * sc_m))
    fit_im = crop.resize((mw, mh), Image.Resampling.LANCZOS).rotate(-4.5, resample=Image.Resampling.BICUBIC, expand=True)

    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = (W - fit_im.width) // 2
    py = (H - fit_im.height) // 2

    alpha_ch = fit_im.split()[3]
    aura = Image.new("RGBA", fit_im.size, (56, 195, 255, 130))
    aura.putalpha(alpha_ch.point(lambda v: int(v * 0.44)))
    aura = aura.filter(ImageFilter.GaussianBlur(radius=18))
    shadow = Image.new("RGBA", fit_im.size, (0, 0, 0, 215))
    shadow.putalpha(alpha_ch.point(lambda v: int(v * 0.72)))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))

    layer.paste(aura, (px, py), aura)
    layer.paste(shadow, (px, py + 12), shadow)
    layer.paste(fit_im, (px, py), fit_im)

    la = np.array(layer, dtype=np.float32)
    la[..., 3] *= inside_mask[..., 0]
    layer_clipped = Image.fromarray(np.clip(la, 0, 255).astype(np.uint8), "RGBA")

    final_med = Image.alpha_composite(med_im, layer_clipped)
    framed_out = ICON_FRAMED_DIR / "ue_m4a1_receiver_m4a1_frost_arcane_system.png"
    final_med.save(framed_out)
    final_med.save(REVIEWS / "ue_m4a1_receiver_m4a1_frost_arcane_system.png")
    print("SAVED_RAW_ICON:", raw_out)
    print("SAVED_FRAMED_MEDALLION:", framed_out)
