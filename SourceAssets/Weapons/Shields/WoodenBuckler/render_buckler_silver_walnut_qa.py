"""Render Blender 5.1 Cycles 3D displaced + restrained icy-blue emissive QA sheets for
Conductive Silver-Inlaid Black Walnut (导魔银纹胡桃木) and compose its Cold-Steel Riveted Medallion icon:
  - ue_wooden_buckler_wood_material_conductive_silver_walnut.png
  - silver_walnut_4view_qa.png  (Front, 3/4 Raking Light, Rune+Bronze Stud Closeup, Back)
  - wood_materials_icons_4up_qa.png (all 4 wood_material icons side-by-side)
"""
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


def write_planar_front_back_uvs(obj):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        sgn = 1.0 if f.normal.x >= 0.0 else -1.0
        u_center = 0.25 if sgn > 0.0 else 0.75
        for l in f.loops:
            co = l.vert.co
            y_cm, z_cm = co.y * 100.0, co.z * 100.0
            u = u_center + (sgn * y_cm / 48.0) * 0.48
            v_img = 0.50 - (z_cm / 48.0) * 0.96
            v_bl = 1.0 - v_img
            u_min, u_max = (0.005, 0.495) if sgn > 0.0 else (0.505, 0.995)
            l[uv_layer].uv = (max(u_min, min(u_max, u)), max(0.005, min(0.995, v_bl)))
    bm.to_mesh(obj.data)
    bm.free()


def build_base_buckler_material():
    mat = bpy.data.materials.new(name="M_WoodenBuckler_Base")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_BaseColor.png"), check_existing=True)
    t_bc.image.colorspace_settings.name = "sRGB"
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_ORM.png"), check_existing=True)
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_Normal.png"), check_existing=True)
    t_nrm.image.colorspace_settings.name = "Non-Color"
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


def build_silver_walnut_material(disp_scale: float = 0.0065):
    mat = bpy.data.materials.new(name="M_WoodenBuckler_SilverWalnut")
    mat.use_nodes = True
    mat.displacement_method = "BOTH"
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_tex(suffix: str, cspace: str):
        node = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(MAT_TEX_DIR / f"T_WoodenBuckler_SilverWalnut_{suffix}.png"), check_existing=True)
        img.colorspace_settings.name = cspace
        node.image = img
        return node

    t_bc = load_tex("BaseColor", "sRGB")
    t_orm = load_tex("ORM", "Non-Color")
    t_nrm = load_tex("Normal", "Non-Color")
    t_hgt = load_tex("Height", "Non-Color")  # R = Height, G = Emissive Mask!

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

    # Height (R) -> True Cycles Displacement, Emissive Mask (G) -> subtle restrained icy-blue arcane gleam!
    sep_he = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_hgt.outputs["Color"], sep_he.inputs["Color"])

    disp = nt.nodes.new("ShaderNodeDisplacement")
    disp.inputs["Midlevel"].default_value = 0.44
    disp.inputs["Scale"].default_value = disp_scale
    nt.links.new(sep_he.outputs["Red"], disp.inputs["Height"])
    nt.links.new(disp.outputs["Displacement"], out.inputs["Displacement"])

    bsdf.inputs["Emission Color"].default_value = (0.24, 0.70, 1.00, 1.0)
    em_mul = nt.nodes.new("ShaderNodeMath")
    em_mul.operation = "MULTIPLY"
    em_mul.inputs[1].default_value = 1.65
    nt.links.new(sep_he.outputs["Green"], em_mul.inputs[0])
    nt.links.new(em_mul.outputs["Value"], bsdf.inputs["Emission Strength"])

    # DirectX -> OpenGL green flip for Blender Cycles normal
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nrm_map = nt.nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = 1.25
    nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nt.links.new(comb_n.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])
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
        bg.inputs["Color"].default_value = (0.042, 0.048, 0.060, 1.0)
        bg.inputs["Strength"].default_value = 0.34

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    add_area("KeyLight", (0.95, 1.15, 0.92), (0.07, 0.0, 0.0), 68.0, 0.85, (1.0, 0.96, 0.90))
    add_area("FillLight", (1.10, -1.05, 0.35), (0.07, 0.0, 0.0), 24.0, 1.25, (0.78, 0.88, 1.0))
    add_area("RimLight", (-0.85, 0.35, 1.15), (0.07, 0.0, 0.0), 48.0, 0.85, (0.90, 0.94, 1.0))
    add_area("BackLight", (-1.15, -0.5, -0.35), (0.0, 0.0, 0.0), 42.0, 1.05, (1.0, 0.93, 0.85))


def render_view(name: str, loc, target, lens: float, out_path: Path, rx: int = 640, ry: int = 640):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.01
    cd.clip_end = 50.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene = bpy.context.scene
    scene.camera = co
    scene.render.resolution_x = rx
    scene.render.resolution_y = ry
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def render_blender_passes():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_studio()

    mat_base = build_base_buckler_material()
    mat_sw = build_silver_walnut_material(disp_scale=0.0065)

    wood = import_fbx_single(MOD_DIR / "SM_WoodenBuckler_WoodBody.fbx", "WoodBody")
    sub = wood.modifiers.new("SubdPreview", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 2
    sub.render_levels = 2
    write_planar_front_back_uvs(wood)
    wood.data.materials.clear()
    wood.data.materials.append(mat_sw)

    boss = import_fbx_single(MOD_DIR / "SM_WoodenBuckler_Boss_Factory.fbx", "BossFac")
    rim = import_fbx_single(MOD_DIR / "SM_WoodenBuckler_Rim_Factory.fbx", "Rim")
    grip = import_fbx_single(MOD_DIR / "SM_WoodenBuckler_GripStrap_Factory.fbx", "Grip")
    for o in (boss, rim, grip):
        o.data.materials.clear()
        o.data.materials.append(mat_base)

    render_view("sw_front", (0.95, 0.0, 0.0), (0.06, 0.0, 0.0), 52.0, REVIEW_DIR / "_sw_front.png")
    render_view("sw_34", (0.76, 0.50, 0.14), (0.06, 0.0, 0.0), 52.0, REVIEW_DIR / "_sw_34.png")
    render_view("sw_back", (-0.88, 0.28, 0.10), (0.02, 0.0, 0.0), 52.0, REVIEW_DIR / "_sw_back.png")
    # Crisp closeup on upper-right rune sector + radial silver diamond node + bronze grounding stud!
    render_view("sw_close", (0.36, 0.125, 0.110), (0.08, 0.125, 0.110), 56.0, REVIEW_DIR / "_sw_closeup.png", 768, 768)
    # Icon swatch: centered cleanly on Algiz/Othala silver rune + double conduit ring + bronze stud (zero boss clipping!)
    render_view("sw_swatch", (0.31, 0.132, 0.095), (0.08, 0.132, 0.095), 56.0, REVIEW_DIR / "_swatch_silver_walnut.png", 768, 768)
    print("SILVER_WALNUT_BLENDER_RENDERS_DONE")


def get_font(size: int = 20):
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
    src = Image.open(swatch_rgb_path).convert("RGBA").resize((660, 660), Image.Resampling.LANCZOS)
    arr = np.asarray(src, dtype=np.float32)
    arr[:, :, :3] = np.clip(arr[:, :, :3] * 1.06 + 2.0, 0, 255)
    yy, xx = np.mgrid[0:660, 0:660]
    dist = np.hypot(xx - 329.5, yy - 329.5)
    alpha = np.clip((314.0 - dist) / 3.0, 0.0, 1.0)
    rim_ring = np.exp(-(((dist - 309.0) / 4.5) ** 2))
    arr[:, :, :3] = arr[:, :, :3] * (1.0 - 0.45 * rim_ring[:, :, None]) + np.array([150, 165, 185], dtype=np.float32) * (0.45 * rim_ring[:, :, None])
    arr[:, :, 3] = alpha * 255.0
    disc = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

    canvas = medallion.copy()
    px, py = (1024 - 660) // 2, (1024 - 660) // 2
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


def compose_sheets_and_icons():
    tiles = [
        ("_sw_front.png",   "1. 导魔银纹胡桃木 — 正面 (秘银双环导魔阵 + 8 符文 + 16 暗铜钉)"),
        ("_sw_34.png",      "2. 导魔银纹胡桃木 — 3/4 侧光 (胡桃木油光、银纹凸起与微光层次)"),
        ("_sw_closeup.png", "3. 导魔银纹胡桃木 — 阴刻银纹符文、菱形节点与暗铜钉特写"),
        ("_sw_back.png",    "4. 导魔银纹胡桃木 — 背面 (深胡桃木横板 + 外环导魔银圈)"),
    ]
    sh = Image.new("RGB", (1316, 1366), (18, 20, 24))
    dr = ImageDraw.Draw(sh)
    dr.text((18, 12), "木质小圆盾 · 导魔银纹胡桃木（conductive_silver_walnut）3D 位移法线与微光验收", fill=(235, 224, 196), font=get_font(22))
    for i, (fn, lbl) in enumerate(tiles):
        r, c = divmod(i, 2)
        x, y = 12 + c * 652, 54 + r * 652
        im = Image.open(REVIEW_DIR / fn).convert("RGB").resize((640, 640), Image.Resampling.LANCZOS)
        sh.paste(im, (x, y))
        dr.rectangle((x, y, x + 640, y + 34), fill=(12, 14, 18))
        dr.text((x + 10, y + 6), lbl, fill=(230, 232, 238), font=get_font(17))
    sh.save(REVIEW_DIR / "silver_walnut_4view_qa.png")

    medallion = build_clean_cold_steel_medallion()
    ic_sw = composite_circular_swatch_icon(
        medallion,
        REVIEW_DIR / "_swatch_silver_walnut.png",
        ICON_OUT_DIR / "ue_wooden_buckler_wood_material_conductive_silver_walnut.png",
    )

    # 4-up wood_material icon gallery
    ic_paths = [
        (ICON_OUT_DIR / "ue_wooden_buckler_wood_material_false.png", "原装风干橡木", (215, 205, 185)),
        (ICON_OUT_DIR / "ue_wooden_buckler_wood_material_tanned_leather_wrap.png", "熟牛皮包覆", (235, 190, 145)),
        (ICON_OUT_DIR / "ue_wooden_buckler_wood_material_ironwood_inlay.png", "铁木镶嵌", (180, 205, 225)),
        (ICON_OUT_DIR / "ue_wooden_buckler_wood_material_conductive_silver_walnut.png", "导魔银纹胡桃木", (140, 215, 255)),
    ]
    qa = Image.new("RGB", (1740, 500), (18, 20, 24))
    qd = ImageDraw.Draw(qa)
    qd.text((20, 14), "铁匠改造台 · 木面材质槽全四款冷钢样本图标对比", fill=(235, 224, 196), font=get_font(22))
    for idx, (p, lbl, col) in enumerate(ic_paths):
        x = 20 + idx * 430
        im = Image.open(p).convert("RGB").resize((410, 410), Image.Resampling.LANCZOS)
        qa.paste(im, (x, 56))
        qd.text((x + 95, 472), lbl, fill=col, font=get_font(18))
    qa.save(REVIEW_DIR / "wood_materials_icons_4up_qa.png")
    print("SILVER_WALNUT_QA_AND_ICON_DONE")


if __name__ == "__main__":
    if COMPOSE_ONLY:
        compose_sheets_and_icons()
    else:
        render_blender_passes()
