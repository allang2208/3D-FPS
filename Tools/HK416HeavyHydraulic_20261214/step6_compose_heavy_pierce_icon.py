"""HK416 Heavy Hydraulic G-key skill icon ("重穿模式") AAA Cycles generator & Cold Steel bezel composer.

Usage:
  1. Render 3D Cycles hero emblem (Blender 5.1):
     "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --factory-startup --python-exit-code 1 --python D:/FPS3D/FPSGAME/Tools/HK416HeavyHydraulic_20261214/step6_compose_heavy_pierce_icon.py -- --render
  2. Composite into pixel-exact Cold Steel brushed-silver bezel + review sheet (Python):
     python D:/FPS3D/FPSGAME/Tools/HK416HeavyHydraulic_20261214/step6_compose_heavy_pierce_icon.py --compose
"""

import math
import sys
from pathlib import Path

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HK416HeavyHydraulic_20261214")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HK416HeavyHydraulic_20261214")
SKILLS_DIR = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\Skills")

REF_RUNE_ICON = SKILLS_DIR / "rune_orb_blades_cold_steel.png"
OUT_SKILL_ICON = SKILLS_DIR / "hk416_heavy_pierce_cold_steel.png"
RAW_EMBLEM = PROD_DIR / "HeavyPierceSkillIcon_CyclesRaw.png"
OUT_REVIEW = REV_DIR / "Sheet4_HeavyPierce_Icons_Preview.png"


def run_blender_render():
    import bpy
    import bmesh
    from mathutils import Euler, Matrix, Vector

    PROD_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for dev in prefs.devices:
            dev.use = (dev.type in ("OPTIX", "CUDA"))
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.render.resolution_x = 1254
    scene.render.resolution_y = 1254
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.view_settings.exposure = 0.05

    world = bpy.data.worlds.new("IconWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.012, 0.014, 0.018, 1.0)
        bg.inputs["Strength"].default_value = 0.45

    def make_metal(name, col, metal=0.92, rough=0.22, coat=0.45):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*col, 1.0)
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.10
        return m

    def make_emissive(name, col, strength):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*col, 1.0)
        em.inputs["Strength"].default_value = strength
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        return m

    m_tungsten = make_metal("M_Tungsten", (0.42, 0.45, 0.50), metal=0.95, rough=0.18, coat=0.55)
    m_armor = make_metal("M_ShieldArmor", (0.11, 0.13, 0.16), metal=0.88, rough=0.25, coat=0.60)
    m_ochre = make_metal("M_Ochre", (0.86, 0.55, 0.12), metal=0.76, rough=0.22, coat=0.55)
    m_chrome = make_metal("M_Chrome", (0.88, 0.90, 0.94), metal=0.98, rough=0.08, coat=0.65)
    m_heatblue = make_metal("M_HeatBlue", (0.16, 0.34, 0.78), metal=0.96, rough=0.16, coat=0.65)
    m_ap_nose = make_metal("M_APNose", (0.95, 0.68, 0.24), metal=0.96, rough=0.14, coat=0.70)
    m_gold_core = make_emissive("M_MoltenGold", (1.0, 0.58, 0.08), 2.4)
    m_molten_ora = make_emissive("M_MoltenOrange", (1.0, 0.24, 0.012), 2.6)
    m_hot_white = make_emissive("M_HotCore", (1.0, 0.78, 0.22), 3.0)

    def add_mesh(name, bm, mat, loc=(0, 0, 0), rot_deg=(0, 0, 0)):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me); bm.free()
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        ob.location = loc
        ob.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
        scene.collection.objects.link(ob)
        return ob

    def add_prism(name, pts_2d, depth, mat, loc=(0, 0, 0), rot_deg=(0, 0, 0), bev=0.025):
        bm = bmesh.new()
        v_front = [bm.verts.new(Vector((x, -depth * 0.5, z))) for x, z in pts_2d]
        v_back = [bm.verts.new(Vector((x, +depth * 0.5, z))) for x, z in pts_2d]
        bm.faces.new(v_front)
        bm.faces.new(list(reversed(v_back)))
        n = len(pts_2d)
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((v_front[i], v_back[i], v_back[j], v_front[j]))
        if bev > 0:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bev, segments=2, affect="EDGES", clamp_overlap=True)
        return add_mesh(name, bm, mat, loc=loc, rot_deg=rot_deg)

    # 1) Shattered Heavy Industrial Bastion Armor Plate (split cleanly into Upper-Left & Lower-Right halves!)
    #    Centered behind the piercing kinetic penetrator so even at 48x48px the "BREACHING ARMOR" metaphor is instant!
    top_plate = [
        (-0.78, +0.62), (-0.18, +0.86), (+0.48, +0.76),
        (+0.18, +0.34), (-0.06, +0.16), (-0.42, -0.02), (-0.72, +0.20),
    ]
    bot_plate = [
        (+0.78, -0.46), (+0.52, -0.78), (-0.18, -0.84),
        (-0.34, -0.52), (+0.02, -0.26), (+0.38, -0.04), (+0.74, +0.12),
    ]
    add_prism("Shield_TopHalf", top_plate, 0.18, m_armor, loc=(-0.05, 0.16, 0.08), rot_deg=(0, -4, 0), bev=0.032)
    add_prism("Shield_BotHalf", bot_plate, 0.18, m_armor, loc=(+0.07, 0.16, -0.08), rot_deg=(0, +4, 0), bev=0.032)

    # Glowing molten fracture edges lining the shattered armor gap!
    top_crack = [(-0.42, -0.02), (-0.06, +0.16), (+0.18, +0.34), (+0.12, +0.24), (-0.12, +0.08), (-0.40, -0.09)]
    bot_crack = [(-0.34, -0.52), (+0.02, -0.26), (+0.38, -0.04), (+0.42, -0.12), (+0.06, -0.34), (-0.28, -0.58)]
    add_prism("Crack_TopGlow", top_crack, 0.21, m_molten_ora, loc=(-0.03, 0.14, 0.05), rot_deg=(0, -4, 0), bev=0.01)
    add_prism("Crack_BotGlow", bot_crack, 0.21, m_molten_ora, loc=(+0.05, 0.14, -0.05), rot_deg=(0, +4, 0), bev=0.01)

    # Flying shattered tungsten armor shards around exit point
    for idx, (sx, sz, sc, ang) in enumerate([
        (+0.62, +0.58, 0.15, 22), (+0.80, +0.26, 0.12, -18),
        (+0.22, +0.78, 0.11, 55), (+0.74, -0.12, 0.10, -42),
    ]):
        shard = [(-sc, -sc * 0.4), (sc * 0.9, -sc * 0.2), (sc * 0.4, sc * 0.7), (-sc * 0.6, sc * 0.5)]
        add_prism(f"Shard_{idx}", shard, 0.09, m_tungsten, loc=(sx, -0.10, sz), rot_deg=(0, ang, 0), bev=0.012)

    # 2) Hero Diagonal Heavy Kinetic AP Penetrator + Twin Ochre Hydraulic Piston Rams (42 deg diagonal!)
    #    Parented to an axis Empty tilted at -42 deg around Y so local +Z points UP-RIGHT!
    pivot = bpy.data.objects.new("PenetratorPivot", None)
    pivot.rotation_euler = Euler((0.0, math.radians(42.0), 0.0), "XYZ")
    pivot.location = (0.0, -0.14, 0.0)
    scene.collection.objects.link(pivot)

    def make_lathe(name, profile_rz, segs, mat, loc=(0, 0, 0)):
        bm = bmesh.new()
        rings = []
        for r, z in profile_rz:
            if r < 1e-4:
                rings.append([bm.verts.new(Vector((0.0, 0.0, z)))])
            else:
                rings.append([bm.verts.new(Vector((r * math.cos(2 * math.pi * k / segs),
                                                   r * math.sin(2 * math.pi * k / segs), z))) for k in range(segs)])
        for i in range(len(rings) - 1):
            ra, rb = rings[i], rings[i + 1]
            if len(ra) == 1 and len(rb) > 1:
                for k in range(segs):
                    bm.faces.new((ra[0], rb[(k + 1) % segs], rb[k]))
            elif len(ra) > 1 and len(rb) == 1:
                for k in range(segs):
                    bm.faces.new((ra[k], ra[(k + 1) % segs], rb[0]))
            else:
                for k in range(segs):
                    kn = (k + 1) % segs
                    bm.faces.new((ra[k], ra[kn], rb[kn], rb[k]))
        ob = add_mesh(name, bm, mat, loc=loc)
        ob.parent = pivot
        return ob

    # Sculpted 3D metallic tungsten-gold AP spearhead + heat-blued banded body + molten plasma core!
    make_lathe("AP_NoseTip", [
        (0.0, +1.00), (0.085, +0.76), (0.168, +0.44), (0.195, +0.24), (0.0, +0.24)
    ], 8, m_ap_nose)
    # Glowing molten seam ring between AP nose and heat-blued sabot core
    make_lathe("AP_MoltenCollar", [
        (0.188, +0.25), (0.205, +0.21), (0.205, +0.14), (0.188, +0.12), (0.0, +0.12)
    ], 24, m_hot_white)
    make_lathe("AP_HeatBlueBody", [
        (0.192, +0.13), (0.202, +0.08), (0.202, -0.26), (0.175, -0.32), (0.0, -0.32)
    ], 12, m_heatblue)
    make_lathe("AP_MoltenTail", [
        (0.165, -0.32), (0.125, -0.62), (0.065, -0.92), (0.0, -1.04)
    ], 24, m_gold_core)

    # Twin parallel Industrial Ochre-Yellow Hydraulic Ram Pistons flanking the penetrator body!
    for sx in (-0.34, +0.34):
        make_lathe(f"Hyd_ChromeRod_{sx:+.2f}", [
            (0.0, +0.24), (0.056, +0.22), (0.056, -0.80), (0.0, -0.82)
        ], 18, m_chrome, loc=(sx, -0.02, 0.0))
        make_lathe(f"Hyd_OchreBlock_{sx:+.2f}", [
            (0.0, -0.04), (0.105, -0.06), (0.105, -0.52), (0.0, -0.54)
        ], 8, m_ochre, loc=(sx, -0.02, 0.0))

    # 2 Swept 3D Perspective Elliptical Molten Mach Shock Rings (tilted 28 deg so full 3D ellipse reads cleanly!)
    for idx, (z_ring, r_maj, r_min, mat_r) in enumerate([
        (+0.22, 0.50, 0.032, m_gold_core),
        (-0.18, 0.62, 0.026, m_molten_ora),
    ]):
        bpy.ops.mesh.primitive_torus_add(
            major_segments=64, minor_segments=14,
            major_radius=r_maj, minor_radius=r_min,
            location=(0.0, 0.0, z_ring),
            rotation=(math.radians(32.0), 0.0, 0.0),
        )
        tor = bpy.context.active_object
        tor.name = f"ShockRing_{idx}"
        tor.data.materials.append(mat_r)
        tor.parent = pivot

    # Studio Lights
    def add_light(name, loc, rot_deg, energy, size, col):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.size = size; ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")
        scene.collection.objects.link(lo)

    add_light("Key_TopSilver", (-0.9, -1.8, 2.5), (38, 0, -22), 140.0, 1.5, (0.94, 0.96, 1.0))
    add_light("Rim_Molten", (+2.2, 0.5, 1.2), (65, 0, 115), 180.0, 1.4, (1.0, 0.52, 0.10))
    add_light("Fill_Blue", (-2.2, -1.2, -1.2), (112, 0, -52), 75.0, 1.8, (0.45, 0.68, 1.0))

    cam_d = bpy.data.cameras.new("IconCam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 2.42
    cam_o = bpy.data.objects.new("IconCam", cam_d)
    cam_o.location = (0.0, -4.0, 0.0)
    cam_o.rotation_euler = Euler((math.radians(90), 0.0, 0.0), "XYZ")
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    scene.render.filepath = str(RAW_EMBLEM)
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED_HEAVY_PIERCE_RAW: {RAW_EMBLEM}", flush=True)


def run_compose():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    assert REF_RUNE_ICON.exists(), f"Missing reference icon: {REF_RUNE_ICON}"
    assert RAW_EMBLEM.exists(), f"Missing Cycles render: {RAW_EMBLEM}"
    REV_DIR.mkdir(parents=True, exist_ok=True)

    ref = Image.open(REF_RUNE_ICON).convert("RGBA")
    W, H = ref.size
    ref_np = np.array(ref, dtype=np.float32)

    # Pixel-exact Cold Steel brushed-silver bezel inner mask
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = (W - 1) * 0.5, (H - 1) * 0.5
    inner_half = (W * 0.5) - 96.0
    inner_r = 142.0
    qx = np.abs(xx - cx) - (inner_half - inner_r)
    qy = np.abs(yy - cy) - (inner_half - inner_r)
    sdf_inner = np.sqrt(np.maximum(qx, 0.0) ** 2 + np.maximum(qy, 0.0) ** 2) + np.minimum(np.maximum(qx, qy), 0.0) - inner_r
    art_mask = np.clip((-sdf_inner + 1.5) / 4.5, 0.0, 1.0)

    # Forged dark heavy-industry tungsten charcoal backdrop + blazing warm ochre-molten kinetic diagonal aura
    dist_norm = np.sqrt(((xx - cx) / (W * 0.44)) ** 2 + ((yy - cy) / (H * 0.44)) ** 2)
    rng = np.random.default_rng(777)
    coarse = rng.normal(0.0, 1.0, (H // 8, W // 8)).astype(np.float32)
    coarse_im = Image.fromarray(np.clip((coarse * 30 + 128), 0, 255).astype(np.uint8)).resize((W, H), Image.Resampling.BILINEAR)
    weave = (np.array(coarse_im, dtype=np.float32) - 128.0) / 128.0
    diag = 0.5 * np.sin((xx + yy) * 0.14) + 0.5 * np.sin((xx - yy) * 0.14)
    grain = weave * 4.0 + diag * 1.3

    bg_r = np.clip(24.0 - dist_norm * 13.0 + grain, 6.0, 42.0)
    bg_g = np.clip(22.0 - dist_norm * 12.0 + grain, 6.0, 38.0)
    bg_b = np.clip(23.0 - dist_norm * 12.0 + grain, 6.0, 40.0)

    glow_core = np.exp(-(((xx - (cx + 45)) / 320.0) ** 2 + ((yy - (cy - 45)) / 320.0) ** 2))
    glow_tail = np.exp(-(((xx - (cx - 190)) / 270.0) ** 2 + ((yy - (cy + 190)) / 270.0) ** 2))
    bg_r = np.clip(bg_r + glow_core * 110.0 + glow_tail * 82.0, 0, 255)
    bg_g = np.clip(bg_g + glow_core * 52.0 + glow_tail * 30.0, 0, 255)
    bg_b = np.clip(bg_b + glow_core * 12.0 + glow_tail * 10.0, 0, 255)

    inner_shadow = np.clip(1.0 - np.exp(sdf_inner / 26.0) * 0.68, 0.32, 1.0)
    bg_rgb = np.stack([bg_r, bg_g, bg_b], axis=-1) * inner_shadow[..., None]

    # Composite 3D emblem + chromatic molten-gold/orange bloom
    emb = Image.open(RAW_EMBLEM).convert("RGBA").resize((W, H), Image.Resampling.LANCZOS)
    emb_np = np.array(emb, dtype=np.float32)
    emb_a = emb_np[..., 3:4] / 255.0
    emb_rgb = emb_np[..., :3]

    warm_score = np.clip((emb_rgb[..., 0] - emb_rgb[..., 2] - 45.0) / 140.0, 0.0, 1.0) * emb_a[..., 0]
    warm_src = np.stack([warm_score * 255.0, warm_score * 128.0, warm_score * 16.0], axis=-1)
    w_im = Image.fromarray(np.clip(warm_src, 0, 255).astype(np.uint8), "RGB")
    bloom = (
        np.array(w_im.filter(ImageFilter.GaussianBlur(radius=10)), dtype=np.float32) * 0.58
        + np.array(w_im.filter(ImageFilter.GaussianBlur(radius=28)), dtype=np.float32) * 0.48
    )

    inner_rgb = bg_rgb * (1.0 - emb_a) + emb_rgb * emb_a
    inner_rgb = np.clip(inner_rgb + bloom, 0.0, 255.0)

    out_rgb = ref_np[..., :3] * (1.0 - art_mask[..., None]) + inner_rgb * art_mask[..., None]
    out_a = ref_np[..., 3:4]
    out_rgba = np.concatenate([np.clip(out_rgb, 0, 255), out_a], axis=-1).astype(np.uint8)
    out_img = Image.fromarray(out_rgba, "RGBA")
    out_img.save(OUT_SKILL_ICON)
    print(f"WROTE_HEAVY_PIERCE_SKILL_ICON: {OUT_SKILL_ICON} ({out_img.size}, {out_img.mode})", flush=True)

    # Save review sheet comparing Gunsmith Medallion + G-Slot Skill Icon (512 + 48x48 HUD scale!) + Rune Blades ref
    med_path = REV_DIR / "ue_hk416_receiver_hk416_heavy_hydraulic_system.png"
    sheet = Image.new("RGBA", (1520, 620), (18, 20, 24, 255))
    draw = ImageDraw.Draw(sheet)
    if med_path.exists():
        med = Image.open(med_path).convert("RGBA").resize((460, 460), Image.Resampling.LANCZOS)
        sheet.alpha_composite(med, (40, 80))
        draw.text((40, 40), "GUNSMITH MEDALLION (1254x1254)", fill=(232, 211, 154, 255))
    sk_big = out_img.resize((460, 460), Image.Resampling.LANCZOS)
    sheet.alpha_composite(sk_big, (540, 80))
    draw.text((540, 40), "G-SLOT SKILL ICON: 重穿模式 (1254x1254)", fill=(232, 211, 154, 255))

    ref_big = ref.resize((220, 220), Image.Resampling.LANCZOS)
    sheet.alpha_composite(ref_big, (1050, 80))
    draw.text((1050, 40), "COLD STEEL REF (RUNE BLADES)", fill=(160, 175, 195, 255))

    # 48x48 HUD scale check side-by-side!
    draw.text((1050, 340), "48x48px HUD SCALE CHECK:", fill=(232, 232, 232, 255))
    sk_48 = out_img.resize((48, 48), Image.Resampling.LANCZOS)
    ref_48 = ref.resize((48, 48), Image.Resampling.LANCZOS)
    sheet.alpha_composite(sk_48, (1060, 385))
    sheet.alpha_composite(ref_48, (1140, 385))
    # 2x magnified 48px check (nearest neighbor) to inspect pixel readability
    sheet.alpha_composite(sk_48.resize((96, 96), Image.Resampling.NEAREST), (1230, 385))

    sheet.convert("RGB").save(OUT_REVIEW)
    print(f"SAVED_ICON_REVIEW: {OUT_REVIEW}", flush=True)


if __name__ == "__main__":
    if "--compose" in sys.argv:
        run_compose()
    else:
        run_blender_render()
