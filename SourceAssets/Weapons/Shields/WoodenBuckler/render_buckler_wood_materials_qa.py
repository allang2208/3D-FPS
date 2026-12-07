"""Render Blender 5.1 Cycles 3D QA sheets (with true surface micro-bump/displacement + local-space planar mapping)
and compose Cold-Steel Riveted Medallion attachment icons for the wood_material slot:
  - ue_wooden_buckler_wood_material_false.png               (原装风干橡木)
  - ue_wooden_buckler_wood_material_tanned_leather_wrap.png (熟牛皮包覆)
  - ue_wooden_buckler_wood_material_ironwood_inlay.png      (铁木镶嵌)
"""
import math
import sys
from pathlib import Path

import numpy as np

COMPOSE_ONLY = "--compose-only" in sys.argv
if not COMPOSE_ONLY:
    import bpy
    from mathutils import Vector
else:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler")
MOD_DIR = ROOT / "Modules"
TEX_DIR = ROOT / "Textures"
MAT_TEX_DIR = TEX_DIR / "Materials"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerWoodMaterials20261206")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)
ICON_OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913")
MEDALLION_DONOR = ICON_OUT_DIR / "ue_kukri_blade_1_false.png"


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_fbx_single(filepath: Path, name: str):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(filepath))
    added = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
    obj = added[0]
    obj.name = name
    obj.data.name = name
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    return obj


def build_base_buckler_material(name: str = "M_WoodenBuckler_Base"):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    img_bc = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_BaseColor.png"), check_existing=True)
    img_bc.colorspace_settings.name = "sRGB"
    t_bc.image = img_bc
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    img_orm = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_ORM.png"), check_existing=True)
    img_orm.colorspace_settings.name = "Non-Color"
    t_orm.image = img_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    img_nrm = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_Normal.png"), check_existing=True)
    img_nrm.colorspace_settings.name = "Non-Color"
    t_nrm.image = img_nrm
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nrm_map = nt.nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = 0.90
    nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nt.links.new(comb_n.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def write_planar_front_back_uvs(obj):
    """Assign exact 2:1 front/back planar UV channel onto a mesh copy matching our UE5 local-space projection!
    (Blender Cycles uses UV + true Bump/Displacement so our QA render mirrors UE5 POM + Normal 1:1!)"""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        sgn = 1.0 if f.normal.x >= 0.0 else -1.0
        u_center = 0.25 if sgn > 0.0 else 0.75
        for l in f.loops:
            co = l.vert.co  # meters!
            y_cm = co.y * 100.0
            z_cm = co.z * 100.0
            u = u_center + (sgn * y_cm / 48.0) * 0.48
            # Blender UV V=0 is bottom, V=1 is top -> invert vs image top-down V!
            v_img = 0.50 - (z_cm / 48.0) * 0.96
            v_bl = 1.0 - v_img
            u_min, u_max = (0.005, 0.495) if sgn > 0.0 else (0.505, 0.995)
            l[uv_layer].uv = (max(u_min, min(u_max, u)), max(0.005, min(0.995, v_bl)))
    bm.to_mesh(obj.data)
    bm.free()


def build_wood_variant_material(variant: str, disp_scale: float = 0.0065):
    """Build Cycles PBR + Normal + True Displacement/Bump material for TannedHide or Ironwood."""
    mat = bpy.data.materials.new(name=f"M_WoodenBuckler_{variant}")
    mat.use_nodes = True
    mat.displacement_method = "BOTH"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_tex(suffix: str, cspace: str):
        node = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(MAT_TEX_DIR / f"T_WoodenBuckler_{variant}_{suffix}.png"), check_existing=True)
        img.colorspace_settings.name = cspace
        node.image = img
        return node

    t_bc = load_tex("BaseColor", "sRGB")
    t_orm = load_tex("ORM", "Non-Color")
    t_nrm = load_tex("Normal", "Non-Color")
    t_hgt = load_tex("Height", "Non-Color")

    # Multiply subtle AO into BaseColor for crisp Cycles preview
    sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep_orm.inputs["Color"])
    nt.links.new(sep_orm.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep_orm.outputs["Blue"], bsdf.inputs["Metallic"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.55
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep_orm.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    # DirectX -> OpenGL green flip for Blender Cycles normal map
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nrm_map = nt.nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = 1.15
    nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nt.links.new(comb_n.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])

    # Height -> Displacement node (true micro-relief depth in Cycles!)
    disp = nt.nodes.new("ShaderNodeDisplacement")
    disp.inputs["Midlevel"].default_value = 0.45
    disp.inputs["Scale"].default_value = disp_scale
    nt.links.new(t_hgt.outputs["Color"], disp.inputs["Height"])
    nt.links.new(disp.outputs["Displacement"], out.inputs["Displacement"])

    return mat


def setup_studio():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.00

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.050, 0.060, 1.0)
        bg.inputs["Strength"].default_value = 0.35

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    # Balanced studio raking light matching UE5 Blacksmith workbench exposure (no highlight blowout!)
    add_area("KeyLight", (0.95, 1.15, 0.92), (0.07, 0.0, 0.0), 68.0, 0.85, (1.0, 0.96, 0.90))
    add_area("FillLight", (1.10, -1.05, 0.35), (0.07, 0.0, 0.0), 24.0, 1.25, (0.78, 0.88, 1.0))
    add_area("RimLight", (-0.85, 0.35, 1.15), (0.07, 0.0, 0.0), 48.0, 0.85, (0.90, 0.94, 1.0))
    add_area("BackLight", (-1.15, -0.5, -0.35), (0.0, 0.0, 0.0), 42.0, 1.05, (1.0, 0.93, 0.85))


def add_camera(name: str, loc, target, lens: float = 54.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.01
    cd.clip_end = 50.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return co


def render_view(cam, out_path: Path, rx: int = 640, ry: int = 640):
    scene = bpy.context.scene
    scene.camera = cam
    scene.render.resolution_x = rx
    scene.render.resolution_y = ry
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def get_font(size: int = 22):
    for p in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\segoeui.ttf"):
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def build_clean_cold_steel_medallion():
    donor = Image.open(MEDALLION_DONOR).convert("RGBA").resize((1024, 1024), Image.Resampling.LANCZOS)
    arr = np.asarray(donor, dtype=np.float32)
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.hypot(xx - 511.5, yy - 511.5)
    patch = arr[220:360, 335:690, :3]
    tile_x = np.concatenate([patch, patch[:, ::-1, :]], axis=1)
    tile_xy = np.concatenate([tile_x, tile_x[::-1, :, :]], axis=0)
    tiled = np.tile(tile_xy, (4, 2, 1))[:h, :w, :]
    slate_weight = np.clip((390.0 - dist) / 6.0, 0.0, 1.0)[:, :, None]
    clean = arr.copy()
    clean[:, :, :3] = arr[:, :, :3] * (1.0 - slate_weight) + tiled * slate_weight
    vig = np.clip((dist - 210.0) / 172.0, 0.0, 1.0)
    clean[:, :, :3] *= (1.0 - 0.28 * (vig[:, :, None] ** 1.6) * slate_weight)
    return Image.fromarray(np.clip(clean, 0, 255).astype(np.uint8), "RGBA")


def composite_circular_swatch_icon(medallion, swatch_rgb_path: Path, out_path: Path):
    """Composite a circular close-up material swatch (matching the reference bottom medallions!) into the cold-steel frame."""
    src = Image.open(swatch_rgb_path).convert("RGBA").resize((660, 660), Image.Resampling.LANCZOS)
    arr = np.asarray(src, dtype=np.float32)
    # Preserve authentic deep oiled leather / dark charcoal ironwood tonal contrast (no washout)
    arr[:, :, :3] = np.clip(arr[:, :, :3] * 1.06 + 2.0, 0, 255)
    yy, xx = np.mgrid[0:660, 0:660]
    dist = np.hypot(xx - 329.5, yy - 329.5)
    # Crisp bevelled circular coin swatch (radius = 314px) with subtle dark forged rim ring
    alpha = np.clip((314.0 - dist) / 3.0, 0.0, 1.0)
    rim_ring = np.exp(-(((dist - 309.0) / 4.5) ** 2))
    arr[:, :, :3] = arr[:, :, :3] * (1.0 - 0.45 * rim_ring[:, :, None]) + np.array([150, 155, 165], dtype=np.float32) * (0.45 * rim_ring[:, :, None])
    arr[:, :, 3] = alpha * 255.0
    disc = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

    canvas = medallion.copy()
    px = (1024 - 660) // 2
    py = (1024 - 660) // 2
    shadow = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    sh_layer = Image.new("RGBA", (660, 660), (0, 0, 0, 195))
    shadow.paste(sh_layer, (px + 8, py + 12), disc.split()[3])
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))
    canvas.alpha_composite(shadow)
    canvas.alpha_composite(disc, (px, py))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)
    print(f"SAVED_SWATCH_ICON {out_path}")
    return canvas


def render_blender_passes():
    clear_scene()
    setup_studio()

    mat_base = build_base_buckler_material()
    mat_leather = build_wood_variant_material("TannedHide", disp_scale=0.0058)
    mat_ironwood = build_wood_variant_material("Ironwood", disp_scale=0.0072)

    wood = import_fbx_single(MOD_DIR / "SM_WoodenBuckler_WoodBody.fbx", "WoodBody")
    # Subdivide wood body smoothly (simple) in QA preview so Cycles displacement shows real relief
    sub = wood.modifiers.new("SubdPreview", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 2
    sub.render_levels = 2
    write_planar_front_back_uvs(wood)

    wood_orig = import_fbx_single(MOD_DIR / "SM_WoodenBuckler_WoodBody.fbx", "WoodBodyOrig")
    wood_orig.data.materials.clear()
    wood_orig.data.materials.append(mat_base)
    wood_orig.hide_render = True

    boss_fac = import_fbx_single(MOD_DIR / "SM_WoodenBuckler_Boss_Factory.fbx", "BossFac")
    boss_lat = import_fbx_single(MOD_DIR / "SM_WoodenBuckler_Boss_Lattice.fbx", "BossLat")
    rim = import_fbx_single(MOD_DIR / "SM_WoodenBuckler_Rim_Factory.fbx", "Rim")
    grip = import_fbx_single(MOD_DIR / "SM_WoodenBuckler_GripStrap_Factory.fbx", "Grip")
    for o in (boss_fac, boss_lat, rim, grip):
        o.data.materials.clear()
        o.data.materials.append(mat_base)

    # ---- 1. Render Tanned Hide (熟牛皮包覆) views + close-up swatch ----
    wood.data.materials.clear()
    wood.data.materials.append(mat_leather)
    boss_fac.hide_render = False
    boss_lat.hide_render = True

    render_view(add_camera("lh_front", (0.95, 0.0, 0.0), (0.06, 0.0, 0.0), 52.0), REVIEW_DIR / "_lh_front.png")
    render_view(add_camera("lh_34", (0.76, 0.50, 0.14), (0.06, 0.0, 0.0), 52.0), REVIEW_DIR / "_lh_34.png")
    render_view(add_camera("lh_back", (-0.88, 0.28, 0.10), (0.02, 0.0, 0.0), 52.0), REVIEW_DIR / "_lh_back.png")
    render_view(add_camera("lh_close", (0.36, 0.06, -0.145), (0.08, 0.0, -0.155), 58.0), REVIEW_DIR / "_lh_closeup.png", 768, 768)
    render_view(add_camera("lh_swatch", (0.30, 0.0, -0.156), (0.08, 0.0, -0.156), 58.0), REVIEW_DIR / "_swatch_leather.png", 768, 768)

    # ---- 2. Render Ironwood Inlay (铁木镶嵌) views (with Lattice Boss like Ref. 3!) + close-up swatch ----
    wood.data.materials.clear()
    wood.data.materials.append(mat_ironwood)
    boss_fac.hide_render = True
    boss_lat.hide_render = False

    render_view(add_camera("iw_front", (0.95, 0.0, 0.0), (0.06, 0.0, 0.0), 52.0), REVIEW_DIR / "_iw_front.png")
    render_view(add_camera("iw_34", (0.76, 0.50, 0.14), (0.06, 0.0, 0.0), 52.0), REVIEW_DIR / "_iw_34.png")
    render_view(add_camera("iw_back", (-0.88, 0.28, 0.10), (0.02, 0.0, 0.0), 52.0), REVIEW_DIR / "_iw_back.png")
    render_view(add_camera("iw_close", (0.36, -0.125, 0.065), (0.08, -0.142, 0.060), 56.0), REVIEW_DIR / "_iw_closeup.png", 768, 768)
    render_view(add_camera("iw_swatch", (0.30, -0.146, 0.058), (0.08, -0.146, 0.058), 58.0), REVIEW_DIR / "_swatch_ironwood.png", 768, 768)

    # ---- 3. Render Factory Oak Wood Swatch for ue_wooden_buckler_wood_material_false.png ----
    wood.hide_render = True
    wood_orig.hide_render = False
    boss_lat.hide_render = True
    boss_fac.hide_render = False
    render_view(add_camera("oak_swatch", (0.29, 0.152, 0.015), (0.08, 0.152, 0.015), 62.0), REVIEW_DIR / "_swatch_oak.png", 768, 768)
    print("WOOD_MATERIAL_BLENDER_RENDERS_DONE")


def compose_sheets_and_icons():

    # ---- 4. Compose 6-View Material QA Sheet ----
    tiles = [
        ("_lh_front.png",   "1. 熟牛皮包覆 — 正面 (亚麻缝线 · 周边系绳 · 黄铜铆钉)"),
        ("_lh_34.png",      "2. 熟牛皮包覆 — 3/4 侧光 (皮革皱褶与凹凸位移光影)"),
        ("_lh_closeup.png", "3. 熟牛皮包覆 — 亚麻绳十字缝合与刀痕细节特写"),
        ("_iw_front.png",   "4. 铁木镶嵌 — 正面 (四道锻铁铆条 + 镂空盾芯实搭)"),
        ("_iw_34.png",      "5. 铁木镶嵌 — 3/4 侧光 (铁条凸阶与铆钉高光层次)"),
        ("_iw_closeup.png", "6. 铁木镶嵌 — 锻铁条、铁锈包浆与劈裂木纹特写"),
    ]
    tw, th, pad, header = 640, 640, 12, 54
    sheet = Image.new("RGB", (3 * tw + 4 * pad, 2 * th + 3 * pad + header), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    draw.text((18, 12), "木质小圆盾 · 木面材质双改造（熟牛皮包覆 / 铁木镶嵌）3D 位移法线验收", fill=(235, 224, 196), font=get_font(25))
    for idx, (fn, lbl) in enumerate(tiles):
        rr, cc = divmod(idx, 3)
        x = pad + cc * (tw + pad)
        y = header + pad + rr * (th + pad)
        im = Image.open(REVIEW_DIR / fn).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y))
        draw.rectangle((x, y, x + tw, y + 36), fill=(12, 14, 18))
        draw.text((x + 10, y + 6), lbl, fill=(228, 232, 238), font=get_font(19))
    sheet.save(REVIEW_DIR / "wood_materials_6view_qa.png")

    # Back-side 2-up verification sheet
    bsheet = Image.new("RGB", (1316, 706), (18, 20, 24))
    bd = ImageDraw.Draw(bsheet)
    bd.text((18, 12), "背面材质一致性验收：熟牛皮包覆背面(左) vs 铁木镶嵌背面(右)", fill=(235, 224, 196), font=get_font(22))
    bsheet.paste(Image.open(REVIEW_DIR / "_lh_back.png").convert("RGB").resize((640, 640), Image.Resampling.LANCZOS), (12, 54))
    bsheet.paste(Image.open(REVIEW_DIR / "_iw_back.png").convert("RGB").resize((640, 640), Image.Resampling.LANCZOS), (664, 54))
    bsheet.save(REVIEW_DIR / "wood_materials_back_qa.png")

    # ---- 5. Compose Cold-Steel Riveted Medallion Swatch Icons (3-up!) ----
    medallion = build_clean_cold_steel_medallion()
    ic_oak = composite_circular_swatch_icon(medallion, REVIEW_DIR / "_swatch_oak.png", ICON_OUT_DIR / "ue_wooden_buckler_wood_material_false.png")
    ic_lh  = composite_circular_swatch_icon(medallion, REVIEW_DIR / "_swatch_leather.png", ICON_OUT_DIR / "ue_wooden_buckler_wood_material_tanned_leather_wrap.png")
    ic_iw  = composite_circular_swatch_icon(medallion, REVIEW_DIR / "_swatch_ironwood.png", ICON_OUT_DIR / "ue_wooden_buckler_wood_material_ironwood_inlay.png")

    qa = Image.new("RGB", (1620, 610), (18, 20, 24))
    qd = ImageDraw.Draw(qa)
    qd.text((24, 14), "铁匠改造台 · 木面材质槽三款冷钢材质样本图标验收", fill=(235, 224, 196), font=get_font(24))
    for idx, (im, lbl, col) in enumerate([
        (ic_oak, "原装风干橡木 (false)", (215, 205, 185)),
        (ic_lh,  "熟牛皮包覆 (tanned_leather_wrap)", (235, 190, 145)),
        (ic_iw,  "铁木镶嵌 (ironwood_inlay)", (180, 205, 225)),
    ]):
        x = 30 + idx * 530
        qa.paste(im.convert("RGB").resize((500, 500), Image.Resampling.LANCZOS), (x, 68))
        qd.text((x + 55, 574), lbl, fill=col, font=get_font(18))
    qa.save(REVIEW_DIR / "wood_materials_icons_qa.png")
    print("WOOD_MATERIAL_QA_AND_ICONS_DONE")


if __name__ == "__main__":
    if COMPOSE_ONLY:
        compose_sheets_and_icons()
    else:
        render_blender_passes()
