"""Step 10A: Extract M16A2 Astral Orrery Star-Sapphire Core + 3 Concentric Gyroscope Rings
into a unified 3D pickup/ammo StaticMesh (SM_M16Astral_CoreAmmo.fbx) + 1x1 Cold Steel inventory icon
(astral_orrery_core.png) + Cycles QA contact sheet.

Sources (F: production):
  F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/Exports/AnimRings/
    - SM_M16Astral_OrbCore.fbx
    - SM_M16Astral_Ring1_InnerGold.fbx
    - SM_M16Astral_Ring2_MidPlatinum.fbx
    - SM_M16Astral_Ring3_OuterHalo.fbx

Outputs:
  - Blend:  F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/Source/SM_M16Astral_CoreAmmo.blend
  - FBX:    F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/Exports/SM_M16Astral_CoreAmmo.fbx
  - Icon:   D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/astral_orrery_core.png (512x512 RGBA transparent)
  - QA:     F:/FPSGAMEData/ArtReviews/M16AstralOrrery_20261215/Sheet_AstralCoreAmmo_BlenderQA.png
  - Receipt:F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/astral_core_ammo_blender_receipt.json
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

try:
    import bpy
    from mathutils import Euler, Vector
except ImportError:
    bpy = None

PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
RINGS_DIR = PROD / "Exports" / "AnimRings"
OUT_BLEND = PROD / "Source" / "SM_M16Astral_CoreAmmo.blend"
OUT_FBX = PROD / "Exports" / "SM_M16Astral_CoreAmmo.fbx"
OUT_RECEIPT = PROD / "astral_core_ammo_blender_receipt.json"
OUT_ICON = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\astral_orrery_core.png")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\M16AstralOrrery_20261215")
TMP_DIR = REV_DIR / "_core_ammo_tmp"

# Iconic three-axis celestial armillary attitude (matches M16AstralOrreryComponent resting gyroscope angles)
PARTS = [
    ("SM_M16Astral_OrbCore.fbx",         (0.0,   0.0,   0.0),  "M_M16Astral_StarCore"),
    ("SM_M16Astral_Ring1_InnerGold.fbx", (-28.0, -58.0, 14.0), "M_M16Astral_RingGold"),
    ("SM_M16Astral_Ring2_MidPlatinum.fbx",(16.0,  74.0, 22.0), "M_M16Astral_RingPlatinum"),
    ("SM_M16Astral_Ring3_OuterHalo.fbx", ( 8.0,    4.0,  0.0), "M_M16Astral_RingPlatinum"),
]

# Scale up 1.50x from rifle cavity core (~6.26 cm -> ~9.40 cm outer diameter) for clear ground-pickup visibility
PICKUP_SCALE = 1.50


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_render_materials():
    """Rich Cycles shaders matching UE 5.8 M_M16Astral_{StarCore,RingGold,RingPlatinum} for icon + QA renders."""
    mats = {}

    # 1. M_M16Astral_StarCore: deep midnight-sapphire galaxy jewel with electric-cyan nebula filaments (matches UE M_M16Astral_StarCore!)
    m_core = bpy.data.materials.new("M_M16Astral_StarCore")
    m_core.use_nodes = True
    nt = m_core.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.001, 0.008, 0.06, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Roughness"].default_value = 0.08
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.85
        bsdf.inputs["Coat Roughness"].default_value = 0.04

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 58.0
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.62
    noise.inputs["Distortion"].default_value = 2.6
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.32

    ramp_neb = nt.nodes.new("ShaderNodeValToRGB")
    ramp_neb.color_ramp.elements[0].position = 0.36
    ramp_neb.color_ramp.elements[0].color = (0.001, 0.012, 0.14, 1.0)
    e1 = ramp_neb.color_ramp.elements.new(0.56)
    e1.color = (0.004, 0.11, 0.62, 1.0)
    e2 = ramp_neb.color_ramp.elements.new(0.72)
    e2.color = (0.02, 0.56, 1.00, 1.0)
    ramp_neb.color_ramp.elements[1].position = 0.86
    ramp_neb.color_ramp.elements[1].color = (0.55, 0.94, 1.00, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp_neb.inputs["Fac"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs["B"].default_value = (0.04, 0.66, 1.00, 1.0)
    nt.links.new(lw.outputs["Fresnel"], mix_col.inputs["Factor"])
    nt.links.new(ramp_neb.outputs["Color"], mix_col.inputs["A"])

    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.15
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mats["M_M16Astral_StarCore"] = m_core

    # 2. M_M16Astral_RingGold: rich champagne-gold brushed titanium alloy
    m_gold = bpy.data.materials.new("M_M16Astral_RingGold")
    m_gold.use_nodes = True
    nt = m_gold.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.90, 0.64, 0.22, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.97
    bsdf.inputs["Roughness"].default_value = 0.20
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (0.95, 0.68, 0.22, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.05
    mats["M_M16Astral_RingGold"] = m_gold

    # 3. M_M16Astral_RingPlatinum: crisp gunmetal-platinum machined aerospace rings with subtle blue rim highlight
    m_plat = bpy.data.materials.new("M_M16Astral_RingPlatinum")
    m_plat.use_nodes = True
    nt = m_plat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.64, 0.74, 0.86, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.95
    bsdf.inputs["Roughness"].default_value = 0.19
    if "Emission Color" in bsdf.inputs:
        bsdf.inputs["Emission Color"].default_value = (0.18, 0.56, 0.95, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.06
    mats["M_M16Astral_RingPlatinum"] = m_plat

    return mats


def import_and_merge(mats):
    imported_objs = []
    for fbx_name, euler_deg, mat_name in PARTS:
        fp = RINGS_DIR / fbx_name
        assert fp.exists(), f"Missing source ring FBX: {fp}"
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(fp), use_custom_normals=True)
        added = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        assert added, f"No mesh imported from {fp}"

        # Join if FBX had multiple submeshes
        bpy.ops.object.select_all(action="DESELECT")
        for o in added:
            o.select_set(True)
        bpy.context.view_layer.objects.active = added[0]
        if len(added) > 1:
            bpy.ops.object.join()
        obj = bpy.context.view_layer.objects.active
        obj.name = f"Part_{fbx_name[:-4]}"

        # Apply existing import transform, then orient in iconic 3-axis gyroscope attitude & uniform pickup scale
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        obj.rotation_euler = Euler(
            (math.radians(euler_deg[0]), math.radians(euler_deg[1]), math.radians(euler_deg[2])),
            "XYZ",
        )
        obj.scale = (PICKUP_SCALE, PICKUP_SCALE, PICKUP_SCALE)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        # Assign exact named material slot
        obj.data.materials.clear()
        obj.data.materials.append(mats[mat_name])
        imported_objs.append(obj)

    # Merge all 4 parts into single clean StaticMesh: SM_M16Astral_CoreAmmo
    bpy.ops.object.select_all(action="DESELECT")
    for o in imported_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = imported_objs[0]
    bpy.ops.object.join()
    merged = bpy.context.view_layer.objects.active
    merged.name = "SM_M16Astral_CoreAmmo"
    merged.data.name = "SM_M16Astral_CoreAmmo"

    # Center bounding box cleanly at origin (0, 0, 0)
    verts_w = [merged.matrix_world @ v.co for v in merged.data.vertices]
    bb_min = Vector((min(v.x for v in verts_w), min(v.y for v in verts_w), min(v.z for v in verts_w)))
    bb_max = Vector((max(v.x for v in verts_w), max(v.y for v in verts_w), max(v.z for v in verts_w)))
    center = (bb_min + bb_max) * 0.5
    merged.location = -center
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Verify exact material slot order: 0=StarCore, 1=RingGold, 2=RingPlatinum
    slot_names = [m.name for m in merged.data.materials]
    print("MERGED_MAT_SLOTS:", slot_names)
    return merged


def setup_studio_and_render(merged):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = True
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"

    # Subtle studio world HDRI lighting (cool studio wrap so brushed platinum & gold read crisp!)
    world = bpy.data.worlds.new("AstralCoreStudio")
    scene.world = world
    world.use_nodes = True
    wn = world.node_tree.nodes
    wl = world.node_tree.links
    wn.clear()
    wout = wn.new("ShaderNodeOutputWorld")
    wbg = wn.new("ShaderNodeBackground")
    wbg.inputs["Color"].default_value = (0.14, 0.19, 0.28, 1.0)
    wbg.inputs["Strength"].default_value = 0.85
    wl.new(wbg.outputs["Background"], wout.inputs["Surface"])

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        direction = Vector(target) - lo.location
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lo

    # Three-point aerospace jewelry studio lighting
    add_area("KeyLight",  ( 0.24, -0.26,  0.22), (0, 0, 0), 16.0, 0.22, (1.00, 0.97, 0.92))
    add_area("FillLight", (-0.26, -0.18,  0.08), (0, 0, 0),  8.5, 0.30, (0.76, 0.88, 1.00))
    add_area("RimLight",  (-0.08,  0.28,  0.18), (0, 0, 0), 14.0, 0.22, (0.55, 0.82, 1.00))
    add_area("UnderBounce",(0.00, -0.06, -0.24), (0, 0, 0),  4.0, 0.28, (0.65, 0.82, 1.00))

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 68.0
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def aim_cam(loc, tgt=(0, 0, 0)):
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - cam.location).to_track_quat("-Z", "Y").to_euler()

    # Measure bounding radius so framing fills ~82% of the 1x1 icon frame cleanly
    verts = [merged.matrix_world @ v.co for v in merged.data.vertices]
    max_r = max(v.length for v in verts)
    dist = max_r * 4.55

    # 1. Render crisp 512x512 transparent RGBA 1x1 icon (hero 3/4 view showing all 3 rings + sapphire core!)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    OUT_ICON.parent.mkdir(parents=True, exist_ok=True)
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    aim_cam((dist * 0.52, -dist * 0.80, dist * 0.34))
    raw_icon = TMP_DIR / "icon_raw.png"
    scene.render.filepath = str(raw_icon)
    bpy.ops.render.render(write_still=True)

    # 2. Render 4 turntable QA angles on dark studio slate (512x512 each)
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    wbg.inputs["Color"].default_value = (0.04, 0.055, 0.085, 1.0)
    wbg.inputs["Strength"].default_value = 0.70

    angles = [
        ("qa_01_hero34.png",  ( dist * 0.52, -dist * 0.80,  dist * 0.34)),
        ("qa_02_front.png",   ( 0.0,         -dist * 0.98,  dist * 0.14)),
        ("qa_03_side.png",    ( dist * 0.96, -dist * 0.12,  dist * 0.22)),
        ("qa_04_top34.png",   (-dist * 0.45, -dist * 0.45,  dist * 0.80)),
    ]
    for fn, pos in angles:
        aim_cam(pos)
        scene.render.filepath = str(TMP_DIR / fn)
        bpy.ops.render.render(write_still=True)

    return raw_icon, max_r


def postprocess_icon_and_sheet(raw_icon: Path):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    im = Image.open(raw_icon).convert("RGBA")
    # Crop tight around non-transparent pixels & center cleanly at 84% of 512x512 square
    alpha = im.split()[3]
    bbox = alpha.getbbox()
    if bbox:
        cropped = im.crop(bbox)
        w, h = cropped.size
        target = int(512 * 0.84)
        scale = target / float(max(w, h))
        nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
        resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        ox = (512 - nw) // 2
        oy = (512 - nh) // 2

        # Add a soft luminous sapphire aura behind the orb core (stays strictly within 512x512 with clean alpha!)
        glow = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow)
        gdraw.ellipse([136, 136, 376, 376], fill=(28, 155, 255, 95))
        gdraw.ellipse([180, 180, 332, 332], fill=(120, 225, 255, 110))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=34))
        canvas = Image.alpha_composite(canvas, glow)
        canvas.alpha_composite(resized, (ox, oy))
        canvas.save(OUT_ICON)
    else:
        im.save(OUT_ICON)
    print(f"Wrote 1x1 RGBA icon: {OUT_ICON}")

    # Compose 3x2 QA sheet: 4 turntable angles + 1x1 icon on Cold Steel cell mockup (64px + 256px)
    def get_font(sz: int):
        for fp in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\arialbd.ttf"):
            if Path(fp).exists():
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    ft = get_font(22)
    fl = get_font(15)
    tw, th, pad, hdr = 384, 384, 12, 42
    sheet = Image.new("RGB", (3 * tw + 4 * pad, hdr + 2 * (th + 26) + 3 * pad), (12, 16, 22))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 9), "M16A2 星陨核心弹药 · SM_M16Astral_CoreAmmo 3D模型 & 1×1 背包图标验收", fill=(115, 215, 255), font=ft)

    icon_img = Image.open(OUT_ICON).convert("RGBA")
    # Tile 5: Cold Steel dark 1x1 inventory slot preview (large + realistic 64px cell with stack "100")
    slot_preview = Image.new("RGB", (tw, th), (18, 22, 29))
    sdr = ImageDraw.Draw(slot_preview)
    sdr.rounded_rectangle([24, 24, 256, 256], radius=8, fill=(24, 30, 40), outline=(82, 148, 212), width=2)
    slot_preview.paste(icon_img.resize((216, 216), Image.Resampling.LANCZOS), (32, 32), icon_img.resize((216, 216), Image.Resampling.LANCZOS))
    sdr.text((196, 224), "100", fill=(235, 244, 255), font=get_font(22))
    # Actual 64x64 1x1 bag cell scale check
    sdr.rounded_rectangle([280, 192, 344, 256], radius=4, fill=(24, 30, 40), outline=(82, 148, 212), width=1)
    ic64 = icon_img.resize((58, 58), Image.Resampling.LANCZOS)
    slot_preview.paste(ic64, (283, 195), ic64)
    sdr.text((314, 236), "100", fill=(235, 244, 255), font=get_font(12))
    sdr.text((28, 276), "1x1 Bag Cell (Large & 64px Actual Scale)", fill=(165, 195, 225), font=get_font(14))
    sdr.text((28, 302), "Max Stack: 100 | Not in Ammo Pouch", fill=(120, 215, 165), font=get_font(14))
    sdr.text((28, 328), "Recipe: 魔法粉尘x10 + 高密度魔晶锭x1", fill=(230, 200, 125), font=get_font(14))
    slot_preview.save(TMP_DIR / "qa_05_bagcell.png")

    # Tile 6: Clean alpha icon on light checkerboard (verify zero dark matte halo)
    checker = Image.new("RGB", (tw, th), (210, 216, 224))
    cdr = ImageDraw.Draw(checker)
    for gy in range(0, th, 24):
        for gx in range(0, tw, 24):
            if ((gx // 24) + (gy // 24)) % 2 == 0:
                cdr.rectangle([gx, gy, gx + 23, gy + 23], fill=(182, 190, 202))
    ic_fit = icon_img.resize((tw - 16, th - 16), Image.Resampling.LANCZOS)
    checker.paste(ic_fit, (8, 8), ic_fit)
    checker.save(TMP_DIR / "qa_06_alpha.png")

    tiles = [
        ("qa_01_hero34.png",  "01 Hero 3/4 (Core + 3 Rings Merged)"),
        ("qa_02_front.png",   "02 Front Profile (Gyro Attitude)"),
        ("qa_03_side.png",    "03 Side Profile (9.4cm Pickup Scale)"),
        ("qa_04_top34.png",   "04 Top 3/4 (Ground Drop View)"),
        ("qa_05_bagcell.png", "05 Cold Steel 1x1 Bag Cell Mockup"),
        ("qa_06_alpha.png",   "06 512x512 Transparent Alpha Check"),
    ]
    for idx, (fn, label) in enumerate(tiles):
        r, c = divmod(idx, 3)
        x = pad + c * (tw + pad)
        y = hdr + pad + r * (th + 26 + pad)
        im_t = Image.open(TMP_DIR / fn).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(im_t, (x, y))
        dr.rectangle([x, y + th, x + tw, y + th + 24], fill=(20, 26, 36))
        dr.text((x + 8, y + th + 3), label, fill=(234, 242, 252), font=fl)
    out_sheet = REV_DIR / "Sheet_AstralCoreAmmo_BlenderQA.png"
    sheet.save(out_sheet)
    print(f"Wrote QA sheet: {out_sheet}")


def export_fbx_cm(merged):
    bpy.ops.object.select_all(action="DESELECT")
    merged.select_set(True)
    bpy.context.view_layer.objects.active = merged
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
        bake_anim=False,
    )


def export_only():
    bpy.ops.wm.open_mainfile(filepath=str(OUT_BLEND))
    merged = bpy.data.objects["SM_M16Astral_CoreAmmo"]
    export_fbx_cm(merged)
    verts = [merged.matrix_world @ v.co for v in merged.data.vertices]
    dims_cm = [
        round((max(v.x for v in verts) - min(v.x for v in verts)) * 100.0, 2),
        round((max(v.y for v in verts) - min(v.y for v in verts)) * 100.0, 2),
        round((max(v.z for v in verts) - min(v.z for v in verts)) * 100.0, 2),
    ]
    print(f"EXPORT_ONLY_OK: {OUT_FBX} ({OUT_FBX.stat().st_size:,} bytes) dims_cm={dims_cm}")


def main():
    clear_scene()
    mats = make_render_materials()
    merged = import_and_merge(mats)

    # Save editable .blend and export FBX BEFORE adding studio lights/cameras
    OUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    OUT_FBX.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    export_fbx_cm(merged)

    verts = [merged.matrix_world @ v.co for v in merged.data.vertices]
    dims_cm = [
        round((max(v.x for v in verts) - min(v.x for v in verts)) * 100.0, 2),
        round((max(v.y for v in verts) - min(v.y for v in verts)) * 100.0, 2),
        round((max(v.z for v in verts) - min(v.z for v in verts)) * 100.0, 2),
    ]
    tris = sum(max(0, len(p.vertices) - 2) for p in merged.data.polygons)

    raw_icon, max_r = setup_studio_and_render(merged)

    receipt = {
        "mesh_name": "SM_M16Astral_CoreAmmo",
        "blend_path": str(OUT_BLEND),
        "fbx_path": str(OUT_FBX),
        "fbx_bytes": OUT_FBX.stat().st_size,
        "icon_path": str(OUT_ICON),
        "qa_sheet": str(REV_DIR / "Sheet_AstralCoreAmmo_BlenderQA.png"),
        "pickup_scale_vs_rifle": PICKUP_SCALE,
        "dimensions_cm": dims_cm,
        "bounding_radius_cm": round(max_r * 100.0, 2),
        "vertices": len(merged.data.vertices),
        "triangles": tris,
        "material_slots": [m.name for m in merged.data.materials],
    }
    OUT_RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STEP10A_ASTRAL_CORE_AMMO_RECEIPT:", json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    if "--compose" in sys.argv:
        postprocess_icon_and_sheet(TMP_DIR / "icon_raw.png")
    elif "--export-only" in sys.argv:
        export_only()
    else:
        main()
